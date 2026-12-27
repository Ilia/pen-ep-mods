/* E085 LUT1: validate a whole slot before changing any of its tables.
   All multibyte fields are little-endian. The file buffer is reused. */
typedef unsigned char byte;
typedef unsigned short word;
typedef unsigned int addr;
extern unsigned read_lut(const char *, byte *);
extern byte file[1028];
#ifndef PRIVATE_BANK
extern volatile byte started, accepted, named;
extern word labels[6][22];
static char path[] = "C:\\LOOKS\\ART1.LUT";
#endif

static unsigned get(const byte *p) {
    return p[0] | (p[1] << 8);
}

static int range(const byte *p, unsigned n, int lo, int hi) {
    for (; n; n--, p += 2) {
        int v = (short)get(p);
        if (v < lo || v > hi) return 0;
    }
    return 1;
}

static int setting(signed char v, int lo, int hi) {
    return v == -128 || (lo <= v && v <= hi);
}

static int name_ok(const byte *p) {
    for (unsigned i = 0; i < 16; i++) {
        if (!p[i]) return i != 0;
        if (p[i] < 32 || p[i] > 126) return 0;
    }
    return 0;
}

static int sections(const byte *p, unsigned flags) {
    if ((flags & 1) && !range(p + 528, 12, -128, 127)) return 0;
    if ((flags & 2) && !range(p + 552, 9, -1024, 1023)) return 0;
    if ((flags & 4) && !range(p + 570, 2, 64, 1023)) return 0;
    if ((flags & 8) && !range(p + 574, 64, 0, 1024)) return 0;
    if ((flags & 16) && !(setting(p[702], -4, 4) && setting(p[703], -5, 4)
                          && setting(p[704], -2, 1))) return 0;
    return !(flags & 32) || name_ok(p + 706);
}

static int valid(const byte *p, unsigned n) {
    static const word ends[] = {552, 570, 574, 702, 705, 722};
    if (n < 528 || n > 1024) return 0;
    if (get(p) != 0x554c || get(p + 2) != 0x3154) return 0;
    unsigned flags = get(p + 6);
    if (flags > 63) return 0;
    for (unsigned i = 0; i < 6; i++)
        if ((flags & (1u << i)) && n < ends[i]) return 0;
    unsigned last = 0;
    for (unsigned i = 16; i < 528; i += 2) {
        unsigned y = get(p + i);
        if (y < last || y > 1023) return 0;
        last = y;
    }
    return sections(p, flags);
}

#ifndef PRIVATE_BANK
/* The processing core and the UI can read different aliases. */
static void put(addr at, word v) {
    *(volatile word *)at = v;
    *(volatile word *)(at + 0x40000000u) = v;
}

static void words(addr at, const byte *p, unsigned count, word fallback) {
    for (unsigned i = 0; i < count; i++)
        put(at + i * 2, p ? get(p + 2 * i) : fallback);
}

static void colour(unsigned slot, unsigned code, const byte *p, unsigned flags) {
    if (slot != 4) {
        words(0x6e950bc2 + 24 * code, flags & 1 ? p + 528 : 0, 12, 0);
        // LEICA M normally suppresses both chroma channels.
        words(0x6e950d30 + 4 * code, 0, 2, 256);
    }
    if (slot == 0) {
        for (unsigned i = 0; i < 9; i++)
            put(0x6e9506fa + 2 * i, flags & 2 ? get(p + 552 + 2 * i) : (i % 4 ? 0 : 256));
    }
    if (slot == 2 || slot == 5)
        words(slot == 2 ? 0x6e95056c : 0x6e950570, flags & 4 ? p + 570 : 0, 2, 256);
}

static void vignette(unsigned slot, const byte *p, unsigned flags) {
    if (!(flags & 8) && slot != 5) return;
    addr at = 0x6ea7f740 + 128 * slot;
    words(at, flags & 8 ? p + 574 : 0, 64, 1024);
    ((volatile addr *)0x6ea7f728)[slot] = at;
    ((volatile addr *)0xaea7f728)[slot] = at;
}

static void name(unsigned slot, const byte *p) {
    static const char icons[][7] = {"@A03F@", "@A041@", "@A042@", "@A043@", "@A044@", "@A045@"};
    for (unsigned i = 0; i < 6; i++) put((addr)&labels[slot][i], icons[slot][i]);
    byte c = 1;
    for (unsigned i = 0; i < 16; i++) {
        if (c) c = p[i];
        put((addr)&labels[slot][i + 6], c);
        ((volatile byte *)0x6e87a780)[slot * 16 + i] = c;
        ((volatile byte *)0xae87a780)[slot * 16 + i] = c;
    }
    named |= 1u << slot;
}

/* The language table can be loaded after card mount. Never redirect a
   translated string. Only publish when both English pointers match. */
static void english(unsigned slot) {
    static const byte plain[] = {67, 68, 66, 65, 64, 69};
    static const addr names[] = {0xaff7d2fc, 0xaff7d30c, 0xaff7d2da, 0xaff7d2c4, 0xaff7d2ac, 0xaff7d322};
    static const addr icons[] = {0xaff829b4, 0xaff829d0, 0xaff829f2, 0xaff82a20, 0xaff82a42, 0xaff82a66};
    volatile addr *dir = (volatile addr *)0xaff8a974;
    if (dir[plain[slot]] == names[slot] && dir[597 + slot] == icons[slot]) {
        dir[plain[slot]] = (addr)&labels[slot][6] + 0x40000000u;
        dir[597 + slot] = (addr)&labels[slot][0] + 0x40000000u;
    }
}

static void publish(unsigned slot, const byte *p) {
    static const byte order[] = {1, 0, 2, 3, 5, 4};
    unsigned code = order[slot], flags = p[6];
    words(slot == 4 ? 0x6ea7f200 : 0x6e948a64 + 512 * code, p + 16, 256, 0);
    colour(slot, code, p, flags);
    vignette(slot, p, flags);
    if (flags & 32) name(slot, p + 706);
#ifdef WITH_SETTINGS
    if (flags & 16)
        for (unsigned i = 0; i < 3; i++) {
            ((volatile byte *)0x6ea78a10)[slot * 4 + i] = p[702 + i];
            ((volatile byte *)0xaea78a10)[slot * 4 + i] = p[702 + i];
        }
#endif
    accepted |= 1u << slot;
}

void load(void) {
    if (!started) {
        started = 1;
        for (unsigned i = 0; i < 6; i++) {
            path[12] = '1' + i;
            unsigned size = read_lut(path, file);
            if (valid(file, size)) publish(i, file);
        }
    }
    if (named)
        for (unsigned i = 0; i < 6; i++)
            if (named & (1u << i)) english(i);
}
#endif
