/* Simulator test of the real INFO/key probe. Exit 0 = pass, 100+n = first failure. */
#define LOG ((volatile unsigned int *)0x60300000)
#define RB(a) (*(volatile unsigned char *)(a))
#define RW(a) (*(volatile unsigned int *)(a))
#define RH(a) (*(volatile unsigned short *)(a))
#define PLANE ((volatile unsigned char *)0xAEE20000)
#include "font5x7.h"

extern unsigned int run_tick(void) __asm__("_run_tick");
extern unsigned int run_canary(void) __asm__("_run_canary");
extern unsigned int run_lv(void) __asm__("_run_lv");
extern unsigned int run_start(void) __asm__("_run_start");
extern unsigned int run_key(unsigned) __asm__("_run_key");

static int fails;
static void check(int ok,int code){if(!ok&&!fails)fails=100+code;}
static const char labels[10]={'K','P','T','D','E','F','S','M','I','J'};
static const char hex[]="0123456789ABCDEF";

static void regs_ok(int code)
{
	check(LOG[0x100/4]==0x11111111&&LOG[0x104/4]==0x22222222&&
	      LOG[0x108/4]==0x33333333&&LOG[0x10C/4]==0x44444444,code);
	check(LOG[0xF0/4]==LOG[0xF4/4],code+1);
}

static void key_ok(unsigned event,int code)
{
	unsigned draws=LOG[0],shows=LOG[5];
	check(run_key(event)==event,code);
	check(RW(0xAF339E04)==event,code+1);
	check(LOG[0x100/4]==0x11111111&&LOG[0x104/4]==0x22222222&&
	      LOG[0x108/4]==0x33333333&&LOG[0x10C/4]==0x44444444,code+2);
	check(LOG[0xF0/4]==LOG[0xF4/4],code+3);
	check(LOG[0]==draws&&LOG[5]==shows,code+4);
}

static void expected(unsigned short v[10])
{
	v[0]=(unsigned short)RW(0xAF339E04);
	v[1]=RH(0x602435F2);v[2]=RH(0x60240464);v[3]=RH(0x60243E4C);
	v[4]=RH(0x60243E48);v[5]=RH(0x60243E4A);
	v[6]=(unsigned short)(3*154+1+LOG[24]);
	v[7]=(unsigned short)(3*40+1+LOG[24]);
	v[8]=(unsigned short)(3*4+1+LOG[24]);
	v[9]=(unsigned short)(3*11+1+LOG[24]);
}

static unsigned glyph(unsigned c)
{
	unsigned g=0;
	while(FONT_CHARS[g]&&FONT_CHARS[g]!=c)g++;
	return g;
}

static int expected_pixel(unsigned x,unsigned y,const unsigned short v[10])
{
	unsigned row,col,cell,n,g,c;
	if(y<40||y>=119||x<8||x>=38)return 0;
	row=(y-40)/8;
	if((y-40)%8==7||(x-8)%6==5)return 0;
	col=(y-40)%8;cell=(x-8)/6;
	if(cell==0)c=labels[row];
	else {
		n=(v[row]>>(12-4*(cell-1)))&15;
		c=hex[n];
	}
	g=glyph(c);
	return !!(font5x7[g][col]&(0x10>>((x-8)%6)));
}

static void rows_ok(int code)
{
	unsigned short v[10];
	unsigned x,y,i,bad=0;
	expected(v);
	for(i=0;i<10;i++)check(RH(0xAF339E08+2*i)==v[i],code);
	for(y=0;y<240;y++)for(x=0;x<320;x++)
		if(PLANE[y*320+x]!=expected_pixel(x,y,v))bad++;
	check(bad==0,code+1);
}

static void live(void)
{
	RW(0x6025D328)=60;RB(0x60266769)=1;RB(0x601F79A5)=0;RB(0x601F79AD)=1;
	LOG[8]=0;LOG[9]=0;LOG[10]=0;
}

int main(void)
{
	unsigned i,before;

	check(run_canary()=='6',0);regs_ok(1);
	check(RB(0xAF339E01)==0x5A,43);
	RW(0x60300000+72)=0;run_start();
	check(RW(0x60300000+72)==1,3);
	check(RB(0xAF36DA73)=='?',4);

	/* Keys work before live view and never touch the plane or setting fakes. */
	RW(0x6025D328)=0xFFFFFFFF;RB(0x60266769)=1;RB(0x601F79A5)=0;
	RB(0x601F79AD)=0;RB(0x6025B909)=0;
	key_ok(0,50);check(LOG[22]==1&&LOG[23]==0,55);
	key_ok(0x0200000D,56);check(LOG[23]==1,61);
	key_ok(0xDEADBEEF,62);check(LOG[23]==2,67);

	check(run_tick()==0,5);regs_ok(6);check(LOG[0]==0&&LOG[5]==0,8);
	live();
	check(run_tick()==1,9);regs_ok(10);
	check(LOG[0]==1&&LOG[1]==0x1F01&&LOG[2]==0&&LOG[3]==0&&LOG[4]==1,12);
	check(LOG[5]==1&&LOG[6]==2&&LOG[7]==0x1F01,13);
	check(LOG[21]==4&&LOG[20]==11,14);
	rows_ok(70);

	RB(0x6025B909)=2;
	check(run_tick()==1&&LOG[0]==1&&LOG[5]==1&&LOG[21]==8,16);
	RH(0x602435F2)=0x1234;
	check(run_tick()==1&&LOG[0]==2,72);rows_ok(73);
	key_ok(0x02010013,75);
	check(run_tick()==1&&LOG[0]==3,80);rows_ok(81);

	/* Upper getter bits are ignored; a low-word INFO change redraws. */
	LOG[24]=0x10000;
	check(run_tick()==1&&LOG[0]==3,83);
	LOG[24]=7;
	check(run_tick()==1&&LOG[0]==4,84);rows_ok(85);
	RB(0x6025B909)=0;
	check(run_tick()==1&&LOG[0]==5,87);

	/* MF with peaking yields; AF returns to the probe. */
	RB(0x601F79A5)=1;RB(0x601F79AD)=1;LOG[10]=2;
	check(run_tick()==0,18);
	check(LOG[11]==0x9A21&&LOG[12]==0&&LOG[13]==0,19);
	/* MF with peaking off/invalid must take the non-yield branch too. */
	LOG[10]=0;check(run_tick()==1&&LOG[0]==6,90);RB(0x6025B909)=2;
	LOG[10]=4;check(run_tick()==1,92);
	LOG[10]=2;check(run_tick()==0,94);
	RB(0x601F79A5)=0;
	check(run_tick()==1&&LOG[0]==7,20);

	for(i=0;i<5;i++) {
		live();RB(0x6025B909)=0;
		check(run_tick()==1,23);
		RB(0x6025B909)=2;before=LOG[0];
		check(run_tick()==1&&LOG[0]==before,24);
		switch(i) {
		case 0:RW(0x6025D328)=0xFFFFFFFF;break;
		case 1:RB(0x60266769)=0;break;
		case 2:LOG[9]=1;break;
		case 3:RB(0x601F79A5)=1;LOG[10]=3;break;
		case 4:LOG[8]=1;break;
		}
		check(run_tick()==0,25+i);
		live();
		check(run_tick()==1&&LOG[0]==before+1,30+i);
	}
	RB(0x601F79AD)=0;check(run_tick()==0,41);
	RB(0x601F79AD)=1;check(run_tick()==1,42);

	LOG[14]=0;LOG[15]=0;RB(0x6025B909)=0;
	run_lv();check(LOG[14]==1&&LOG[15]==0,36);regs_ok(37);
	check(LOG[17]==0x0AD7D861,38);
	LOG[9]=1;run_lv();LOG[9]=0;
	check(LOG[14]==2&&LOG[15]==1,40);
	return fails;
}
