/* LUT1, E-P1 2.7. The E108 is little endian. Never use the SD
   contents as an address, count or index into the firmware. */
typedef unsigned char byte;
typedef unsigned short word;
extern byte sd_recipes[12][576], enabled[121], scratch[1024];
extern word labels[12][22];
extern volatile byte loaded;
extern unsigned read_lut(const char *, byte *);

static unsigned get(const byte *p) {
    return p[0] | (p[1] << 8);
}

static int range(const byte *p, unsigned count, int low, int high) {
    for (; count; --count, p += 2) {
        int v = (short)get(p);
        if (v < low || v > high) return 0;
    }
    return 1;
}

static int setting(signed char v, int low, int high) {
    return v == -128 || (low <= v && v <= high);
}

static int name_ok(const byte *p) {
    for (unsigned i = 0; i < 16; ++i) {
        if (!p[i]) return i != 0;
        if (p[i] < 32 || p[i] > 126) return 0;
    }
    return 0;
}

static int sections(const byte *p, byte flags) {
    if ((flags & 1) && !range(p+528,12,-128,127)) return 0;
    if ((flags & 2) && !range(p+552,9,-1024,1023)) return 0;
    if ((flags & 4) && !range(p+570,2,64,1023)) return 0;
    if ((flags & 8) && !range(p+574,64,0,1024)) return 0;
    if ((flags & 16) && !(setting(p[702],-4,4) && setting(p[703],-5,4)
                          && setting(p[704],-2,1))) return 0;
    return !(flags & 32) || name_ok(p+706);
}

static int valid(const byte *p, unsigned n) {
    static const word ends[] = {552,570,574,702,705,722};
    if (n < 528 || n > 1024) return 0;
    if (get(p) != 0x554c || get(p+2) != 0x3154) return 0;
    unsigned flags = p[6];
    for (unsigned i = 0; i < 6; ++i)
        if ((flags & (1u << i)) && n < ends[i]) return 0;
    unsigned last = 0;
    for (unsigned i = 16; i < 528; i += 2) {
        unsigned y = get(p+i);
        if (y < last || y > 1023) return 0;
        last = y;
    }
    return sections(p,flags);
}

static void decode(byte *r, const byte *p) {
    unsigned flags = p[6];
    for (unsigned i = 0; i < 512; ++i) r[i] = p[16+i];
    for (unsigned i = 0; i < 24; ++i) r[512+i] = flags & 1 ? p[528+i] : 0;
    int mono = 1;
    for (unsigned i = 512; i < 524; i += 2)
        if (get(r+i) != 0xff80) mono = 0;
    for (unsigned i = 0; i < 4; ++i) {
        r[536+i] = mono ? 0 : (i & 1);
        r[540+i] = flags & 4 ? p[570+i] : (i & 1);
    }
    for (unsigned i = 0; i < 18; ++i)
        r[544+i] = flags & 2 ? p[552+i] : (i == 1 || i == 9 || i == 17);
    for (unsigned i = 562; i < 576; ++i) r[i] = 0;
}

static void label(word *dest, unsigned slot, const byte *p) {
    static const char icons[][7] = {
        "@A03F@", "@A041@", "@A042@", "@A043@", "@A044@", "@A045@",
        "@A046@", "@A047@", "@A048@", "@A040@", "@A072@", "@A077@"
    };
    for (unsigned i = 0; i < 6; ++i) dest[i] = icons[slot][i];
    for (unsigned i = 0; i < 16; ++i)
        if (!(dest[6+i] = p[706+i])) break;
}

void stage(void) {
    static const char paths[][19] = {
#define ART(n) "C:\\LOOKS\\ART" #n ".LUT"
        ART(1), ART(2), ART(3), ART(4), ART(5), ART(6),
        ART(7), ART(8), ART(9), ART(10), ART(11), ART(12)
    };
    loaded = 0;
    for (unsigned i = 0; i < 12; ++i) {
        unsigned mode = i < 10 ? 100+i : 109+i;
        enabled[mode] = 0;
        labels[i][6] = 0;
        unsigned n = read_lut(paths[i],scratch);
        if (!valid(scratch,n)) continue;
        decode(sd_recipes[i],scratch);
        if (scratch[6] & 32) label(labels[i],i,scratch);
        enabled[mode] = 1;
        loaded = 1;
    }
}
