/* E085 only. Use the same validator as the archived synchronous loader.
   All mutable bank data is accessed through its uncached alias. */
#define PRIVATE_BANK
#include "loader.c"

enum { INITIAL = 0xaea71a00u, PRIVATE = 0xaea71b00u, DEFAULT = 0xaea71c00u };
#define ACTIVE  (*(volatile addr *)0xaea71900u)
#define ATTEMPT (*(volatile addr *)0xaea71904u)
#define READY   (*(volatile addr *)0xaea71908u)
#define MOUNT   (*(volatile const word *)0x6059c92c)
#define COUNTER (*(volatile const unsigned *)0x98900074)
/* Y[6], wheels[10], chroma[5], WB[2], matrix, names, vignette, settings. */
#define TAB   ((volatile addr *)PRIVATE)
#define ROW   ((byte (*)[736])0xaea72000u)
#define NAMES ((byte (*)[16])0xaea73200u)
#define VIG   ((volatile addr *)0xaea73300u)
#define PARAM ((byte (*)[4])0xaea73340u)
#define LABEL ((word (*)[22])0xaea73400u)

#ifdef TEN_SLOTS
/* Keep the first six rows at the reviewed addresses. The next four
   live beyond the menu strings, not over the names at 0xaea73200. */
#define EXTRA ((byte (*)[736])0xaea76200u)
#define SLOTS 10
#else
#define SLOTS 6
#endif

static void stage(unsigned s, const byte *p) {
    static const byte order[] = {1, 0, 2, 3, 5, 4
#ifdef TEN_SLOTS
        , 27, 28, 29, 30
#endif
    };
    unsigned code = order[s], flags = p[6];
#ifdef TEN_SLOTS
    byte *dest = s < 6 ? ROW[s] : EXTRA[s - 6];
#else
    byte *dest = ROW[s];
#endif
    for (unsigned i = 16; i < 528; i++) dest[i] = p[i];
    TAB[code] = (addr)(dest + 16);
#ifdef TEN_SLOTS
    /* Dramatic Tone has two native Y loads. Neither shared table is writable. */
    if (s == 9) TAB[31] = (addr)(dest + 16);
#endif
    if (s < 6 && s != 4) {
        for (unsigned i = 528; i < 552; i++) dest[i] = flags & 1 ? p[i] : 0;
        TAB[6 + 2*code] = (addr)(dest + 528);
        TAB[7 + 2*code] = (addr)(dest + 540);
        TAB[16 + code] = (addr)(dest + 724);
        for (unsigned i = 724; i < 728; i++) dest[i] = i & 1;
    }
    if (s == 0) {
        for (unsigned i = 552; i < 570; i++)
            dest[i] = flags & 2 ? p[i] : (i % 8 == 1);
        TAB[23] = (addr)(dest + 552);
    }
    if (s == 2 || s == 5) {
        for (unsigned i = 570; i < 574; i++) dest[i] = flags & 4 ? p[i] : i & 1;
        TAB[s == 2 ? 21 : 22] = (addr)(dest + 570);
    }
    if ((flags & 8) || s == 5) {
        for (unsigned i = 574; i < 702; i++) dest[i] = flags & 8 ? p[i] : 4*(i & 1);
        VIG[s] = (addr)(dest + 574);
    }
    if (flags & 16)
        for (unsigned i = 0; i < 3; i++) PARAM[s][i] = p[702+i];
    if (flags & 32) {
        static const byte icons[][7] = {"@A03F@", "@A041@", "@A042@", "@A043@", "@A044@", "@A045@",
#ifdef TEN_SLOTS
            "@A046@", "@A047@", "@A048@", "@A040@",
#endif
        };
        word *text = LABEL[s];
        for (unsigned i = 0; i < 6; i++) text[i] = icons[s][i];
        byte c = 1;
        for (unsigned i = 0; i < 16; i++) {
            if (c) c = p[706+i];
            NAMES[s][i] = c;
            text[i+6] = c;
        }
    }
}

static int cancelled(unsigned start) {
    return ACTIVE != INITIAL || MOUNT != 1 || ((start - COUNTER) & 0x3fffffffu) >= 100000u;
}

/* Task 82 owns all file calls, including close after a late read. A
   timeout discards the whole attempt, never just the unfinished slot. */
void collect(void) {
#ifdef TEN_SLOTS
    static const char files[][19] = {
#else
    static const char files[][18] = {
#endif
        "C:\\LOOKS\\ART1.LUT", "C:\\LOOKS\\ART2.LUT", "C:\\LOOKS\\ART3.LUT",
        "C:\\LOOKS\\ART4.LUT", "C:\\LOOKS\\ART5.LUT", "C:\\LOOKS\\ART6.LUT",
#ifdef TEN_SLOTS
        "C:\\LOOKS\\ART7.LUT", "C:\\LOOKS\\ART8.LUT", "C:\\LOOKS\\ART9.LUT", "C:\\LOOKS\\ART10.LUT",
#endif
    };
    if (ATTEMPT || ACTIVE != INITIAL) return;
    ATTEMPT = 1;
    unsigned start = COUNTER, mask = 0;
    for (unsigned i = 0; i < SLOTS; i++) {
        if (cancelled(start)) return;
        unsigned size = read_lut(files[i], file);
        if (cancelled(start)) return;
        if (!valid(file, size)) continue;
        stage(i, file);
        mask |= 1u << i;
    }
    if (!cancelled(start)) {
        __asm__ volatile ("" ::: "memory");
        READY = mask;
    }
}

/* MOV is the sole writer of ACTIVE. The initial and final default
   directories have distinct addresses but identical stock entries. */
void choose(void) {
    if (ACTIVE == INITIAL)
        ACTIVE = READY && MOUNT == 1 ? PRIVATE : DEFAULT;
}

addr resolve(unsigned id, const addr *dir) {
#ifdef TEN_SLOTS
    static const byte plain[] = {67, 68, 66, 65, 64, 69, 61, 60, 63, 62};
    static const word decorated[] = {597, 598, 599, 600, 601, 602, 603, 582, 650, 583};
    static const addr normal[] = {0xaff7d2fc, 0xaff7d30c, 0xaff7d2da, 0xaff7d2c4, 0xaff7d2ac,
                                  0xaff7d322, 0xaff7d266, 0xaff7d24a, 0xaff7d292, 0xaff7d276};
    static const addr icon[] = {0xaff829b4, 0xaff829d0, 0xaff829f2, 0xaff82a20, 0xaff82a42,
                                0xaff82a66, 0xaff82a84, 0xaff82702, 0xaff8310c, 0xaff8272a};
#else
    static const byte plain[] = {67, 68, 66, 65, 64, 69};
    static const addr normal[] = {0xaff7d2fc, 0xaff7d30c, 0xaff7d2da, 0xaff7d2c4, 0xaff7d2ac, 0xaff7d322};
    static const addr icon[] = {0xaff829b4, 0xaff829d0, 0xaff829f2, 0xaff82a20, 0xaff82a42, 0xaff82a66};
#endif
    if ((addr)dir == 0xaff8a974 && ACTIVE == PRIVATE) {
        for (unsigned s = 0; s < SLOTS; s++) {
#ifdef TEN_SLOTS
            unsigned rich = decorated[s];
#else
            unsigned rich = 597+s;
#endif
            if (id != plain[s] && id != rich) continue;
            if (LABEL[s][6] && dir[plain[s]] == normal[s] && dir[rich] == icon[s])
                return (addr)&LABEL[s][id == plain[s] ? 6 : 0];
        }
    }
    return dir[id];
}

/* The native initialiser copied these fields before mount. Only the
   private still record gets the refresh. RAW Data Edit has its own data. */
static void refresh(byte *d, const addr *t, unsigned count, unsigned n) {
    for (unsigned i = 0; i < count; i++) {
        const byte *p = (const byte *)t[i];
        for (unsigned j = 0; j < n; j++) *d++ = p[j];
    }
}

void colour_record(byte *cmio) {
    const addr *t = (const addr *)ACTIVE;
    if ((addr)t != PRIVATE) return;
    refresh(cmio + 44, t + 21, 2, 4);
    refresh(cmio + 898, t + 23, 1, 18);
    refresh(cmio + 1324, t + 6, 10, 12);
    refresh(cmio + 1684, t + 16, 5, 4);
}
