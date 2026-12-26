/* E126 LCD trial. Never address the sensor, face or shade buffers. */
#include "font5x7.h"
typedef unsigned char byte;
extern volatile unsigned pending;
extern const unsigned short labels[6][22];
enum { STRIDE=896, LEFT=168, TOP=14, HEIGHT=16 };

static const byte *glyph(unsigned c) {
    static const byte amp[] = {12,18,20,8,21,18,13};
    if (c=='&') return amp;
    if (c>='a' && c<='z') c -= 32;
    for (unsigned i=0; i<sizeof(FONT_CHARS)-1; ++i)
        if (FONT_CHARS[i]==c) return font5x7[i];
    return 0;
}

static int clear_area(const byte *p, unsigned width) {
    for (unsigned y=0; y<HEIGHT; ++y)
        for (unsigned x=0; x<width; x+=4)
            if (*(const unsigned *)(p+y*STRIDE+x)!=0xffffffffu) return 0;
    return 1;
}

static void draw(byte *p, const byte **letters, unsigned n) {
    for (unsigned y=0; y<HEIGHT; ++y) {
        for (unsigned i=0; i<n; ++i) {
            unsigned bits = (y==0 || y==15) ? 0 : letters[i][(y-1)>>1];
            for (unsigned x=0; x<6; ++x) {
                byte ink = (bits & (16u>>x)) ? 4 : 17;
                p[i*12+x*2] = p[i*12+x*2+1] = ink;
            }
        }
        p += STRIDE;
    }
}

void present(byte *plane) {
    unsigned slot = pending-8;
    pending = 0;
    if (slot>=6) return;
    if ((unsigned long)plane!=0xbd63da00 && (unsigned long)plane!=0xbd6c0e00) return;
    /* Reject stale HUD requests on transitions. The visible white ART
       glyph must already be present in the pending LCD plane. */
    if (plane[111*STRIDE+581]!=4 || plane[111*STRIDE+601]!=4) return;
    const byte *letters[15];
    const unsigned short *name = labels[slot]+6;
    unsigned n=0;
    while (n<15 && name[n]) {
        letters[n]=glyph(name[n]);
        if (!letters[n]) return;
        ++n;
    }
    byte *p=plane+TOP*STRIDE+LEFT;
    if (n && !name[n] && clear_area(p,n*12)) draw(p,letters,n);
}
