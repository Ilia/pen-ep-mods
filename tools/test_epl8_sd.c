/* Host-side boundary tests. The FAT16 and ABI tests run on the guest. */
#include <assert.h>
#include <string.h>
#define HUD_CONFIG
#include "epl8_sd.c"

byte files[6][1028], curves[6][512], wheels[6][24], matrix[18];
word labels[6][22];
volatile byte started, accepted;
volatile byte switches;
byte config[1028];
static const char *settings = "HUD1:01";
static unsigned reads;

static void put(byte *p, int v) {
    p[0] = v;
    p[1] = (unsigned)v >> 8;
}

unsigned read_lut(const char *name, byte *p) {
    if (!strcmp(name,"C:\\LOOKS\\HUD.CFG")) {
        assert(p==config);
        strcpy((char *)p,settings);
        return strlen(settings);
    }
    assert(reads < 6 && p == files[reads]);
    assert(!strncmp(name,"C:\\LOOKS\\ART",12) && name[12] == '1'+reads);
    assert(!strcmp(name+13,".LUT"));
    memcpy(p,"LUT1",4);
    for (int j=0; j<256; ++j) put(p+16+j*2,reads+3*j);
    p[6] = reads == 1 ? 0 : 35;
    put(p+528,123);
    put(p+552,256);
    memcpy(p+706,"123456789ABCDEF",16);
    return reads++ == 2 ? 721 : 722;
}

int main(void) {
    memset(wheels,99,sizeof wheels);
    memset(curves,99,sizeof curves);
    load();
    load();
    assert(switches==2);
    settings="HUD1:10"; read_switches(); assert(switches==1);
    settings="HUD1:00"; read_switches(); assert(switches==0);
    settings="HUD1:11"; read_switches(); assert(switches==3);
    const char *bad[]={"HUD1:10\n","XUD1:00","HUD2:00","HUD1=00","HUD1:20","HUD1:02"};
    for (unsigned i=0;i<6;i++) {
        settings=bad[i];
        read_switches();
        assert(switches==3);
    }
    assert(reads == 6 && accepted == 59);
    assert(!memcmp(curves[5],files[5]+16,512) && curves[2][0] == 99);
    assert(wheels[0][0] == 123 && wheels[4][0] == 99 && wheels[1][0] == 0);
    assert(labels[0][20]=='F' && labels[0][21]==0 && !labels[1][6] && !labels[2][6]);
    assert(!memcmp(matrix,files[0]+552,18));
    publish(0,files[1]);
    for (int i=0;i<18;i++) assert(matrix[i] == (i==1 || i==9 || i==17));
    byte p[1025] = "LUT1";
    assert(!valid(p,527) && valid(p,528) && valid(p,1024) && !valid(p,1025));
    p[0] = 0; assert(!valid(p,528)); p[0] = 'L';
    p[3] = 0; assert(!valid(p,528)); p[3] = '1';
    put(p+526,1023); assert(valid(p,528));
    put(p+526,1024); assert(!valid(p,528));
    put(p+526,0); put(p+16,1); assert(!valid(p,528)); put(p+16,0);
    put(p+570,64); put(p+572,1023); p[706]='X';
    const unsigned ends[] = {552,570,574,702,705,722};
    for (unsigned i=0;i<6;i++) {
        p[6] = 1<<i;
        assert(valid(p,ends[i]) && !valid(p,ends[i]-1));
    }
    p[6]=63;
    const int bounds[][3]={{550,-128,127},{568,-1024,1023},{572,64,1023},{700,0,1024},
                           {702,-4,4},{703,-5,4},{704,-2,1}};
    for (unsigned i=0;i<7;i++) {
        byte *field = p+bounds[i][0];
        for (int v=bounds[i][1]-1;v<=bounds[i][2]+1;v++) {
            if (i<4) put(field,v); else *field=v;
            assert(valid(p,722)==(v>=bounds[i][1] && v<=bounds[i][2]));
        }
        if (i<4) put(field,bounds[i][1]); else *field=128;
    }
    for (int c=0;c<=255;c++) {
        p[706]=c;
        assert(valid(p,722)==(c>=32 && c<=126));
    }
    memset(p+706,'X',16);
    assert(!valid(p,722));
}
