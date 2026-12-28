/* LUT1 input is little-endian, like the E126 CPU. */
typedef unsigned char byte;
typedef unsigned short word;
extern unsigned read_lut(const char *, byte *);
#ifdef ART14
extern word labels[14][22];
extern byte files[1028], curves[14][512], wheels[14][24], matrix[18];
extern volatile word accepted;
extern volatile byte started;
static char path[] = "C:\\LOOKS\\ART10.LUT";
#else
extern word labels[6][22];
extern byte files[6][1028], curves[6][512], wheels[6][24], matrix[18];
extern volatile byte started, accepted;
static char path[] = "C:\\LOOKS\\ART1.LUT";
#endif
static unsigned get(const byte *p) {
    return p[0] | (p[1] << 8);
}

#ifdef HUD_CONFIG
extern volatile byte switches;
extern byte config[1028];

static void read_switches(void) {
    if (read_lut("C:\\LOOKS\\HUD.CFG",config)!=7) return;
    if (get(config)!=0x5548 || get(config+2)!=0x3144 || config[4]!=':') return;
    unsigned name = config[5]-'0', adc = config[6]-'0';
    if (name<=1 && adc<=1) switches = name | (adc<<1);
}
#endif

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
    if ((flags & 1) && !range(p+528,12,-128,127)) return 0;
    if ((flags & 2) && !range(p+552,9,-1024,1023)) return 0;
    if ((flags & 4) && !range(p+570,2,64,1023)) return 0;
    if ((flags & 8) && !range(p+574,64,0,1024)) return 0;
    if ((flags & 16) && !(setting(p[702],-4,4) && setting(p[703],-5,4)
                          && setting(p[704],-2,1))) return 0;
    return !(flags & 32) || name_ok(p+706);
}

static void publish(unsigned slot, const byte *p) {
    for (unsigned i = 0; i < 512; ++i) curves[slot][i] = p[16+i];
    if (slot != 4)
        for (unsigned i = 0; i < 24; ++i)
            wheels[slot][i] = (p[6] & 1) ? p[528+i] : 0;
    if (!slot)
        for (unsigned i = 0; i < 18; ++i)
            matrix[i] = (p[6] & 2) ? p[552+i] : (i == 1 || i == 9 || i == 17);
#ifdef ART14
    /* The extra rows have no built-in private label. Preserve the
       original pointers for unnamed files, even on a reused block. */
    if (slot >= 6) {
        static const char icons[][7] = {"@A03B@","@A03C@","@A03D@","@A035@",
                                        "@A066@","@A06C@","@A07E@","@A07F@"};
        for (unsigned j=0; j<6; ++j) labels[slot][j] = icons[slot-6][j];
        labels[slot][6] = 0;
    }
#endif
    if (p[6] & 32)
        for (unsigned i = 0; i < 16; ++i)
            if (!(labels[slot][6+i] = p[706+i])) break;
    accepted |= 1u << slot;
}

void load(void) {
    if (started) return;
    started = 1;
#ifdef HUD_CONFIG
    read_switches();
#endif
#ifdef ART14
    /* read_lut closes the handle before returning. Copy validated fields
       before reusing this one buffer, never the previous read's tail. */
    for (unsigned i=0; i<14; ++i) {
        unsigned digit = i < 9 ? 12 : 13;
        path[12] = '1';
        path[digit] = '0' + (i < 9 ? i+1 : i-9);
        path[digit+1] = '.';
        path[digit+2] = 'L';
        path[digit+3] = 'U';
        path[digit+4] = 'T';
        path[digit+5] = 0;
        unsigned n = read_lut(path,files);
        if (valid(files,n)) publish(i,files);
    }
#else
    for (unsigned i = 0; i < 6; ++i) {
        path[12] = '1' + i;
        unsigned n = read_lut(path,files[i]);
        if (valid(files[i],n)) publish(i,files[i]);
    }
#endif
}
