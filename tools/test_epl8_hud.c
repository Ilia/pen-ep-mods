/* Exercise glyph bounds and warning priority without mapping an LCD. */
#include <assert.h>
#include <string.h>
#define BATTERY_DIAG
static unsigned char screen[480*896], back[480*896];
#define LCD_FIRST ((unsigned long)screen)
#define LCD_SECOND ((unsigned long)back)
#include "epl8_hud.c"

volatile unsigned pending, sample;
volatile byte switches;
const unsigned short labels[6][22] = {
    {[6]='A'}, {[6]=127}, {[6 ... 21]='B'}, {0}, {[6 ... 20]='M'}, {[6]='Z'}
};

int main(void) {
    assert(glyph('a')==glyph('A') && glyph('&') && !glyph(127));
    memset(screen,255,sizeof screen);
    byte *start = screen+TOP*STRIDE+52;
    assert(clear_area(start,96));
    start[15*STRIDE+95]=1;
    sample=1023;
    diagnostic(screen);
    assert(start[0]==255 && start[15*STRIDE+95]==1);
    start[15*STRIDE+95]=255;
    for (unsigned i=0; i<2; ++i) {
        sample=i ? 1024 : 0;
        diagnostic(screen);
        assert(clear_area(start,96));
    }
    sample=512;
    diagnostic(screen);
    const char text[]="ADC 0512";
    for (unsigned y=0;y<480;++y) {
        for (unsigned x=0;x<STRIDE;++x) {
            byte want=255;
            if (x>=52 && x<148 && y>=14 && y<30) {
                unsigned col=(x-52)/2;
                want=17;
                if (y>14 && y<29 && glyph(text[col/6])[(y-15)/2] & (16>>(col%6))) want=4;
            }
            assert(screen[y*STRIDE+x]==want);
        }
    }
    for (unsigned mode=0;mode<=14;mode++) {
        for (unsigned mask=0;mask<=3;mask++) {
            memset(back,255,sizeof back);
            back[111*STRIDE+581]=back[111*STRIDE+601]=4;
            switches=mask;
            pending=mode;
            present(back);
            assert(!pending);
            assert((back[TOP*STRIDE+LEFT]==17)==((mode==8 || mode==12 || mode==13) && (mask&1)));
            assert((back[TOP*STRIDE+LEFT+179]==17)==(mode==12 && (mask&1)));
            assert(back[TOP*STRIDE+LEFT+180]==255);
            assert((back[TOP*STRIDE+52]==17)==(mode && (mask&2)));
        }
    }
    pending=8;
    present(screen);
    assert(screen[TOP*STRIDE+LEFT]==255);
    pending=8;
    present(screen+1);
    assert(!pending);
}
