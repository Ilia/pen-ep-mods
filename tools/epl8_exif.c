/* Use the shot's own ART fields and the boot-time LUT1 labels. */
typedef unsigned char byte;
#ifdef ART14
typedef unsigned short word;
extern const word labels[14][22], builtin_labels[6][22];
extern volatile word accepted;
extern volatile unsigned ownership;

static int active(void) {
    return (ownership & 0xfffffc00u) == 0x03000400;
}

static const word *label(unsigned slot) {
    if (active() && (accepted & (1u << slot)) && labels[slot][6])
        return labels[slot];
    return slot < 6 ? builtin_labels[slot] : 0;
}

/* Called only for the English resource table. Keep alternate variant
   captions, other icons and unnamed extended slots on their stock rows. */
const word *menu(unsigned offset, const word *original) {
    static const word plain[] = {67,68,66,65,64,69,61,60,63,62,1584,1849,1161,1162};
    static const word icon[] = {597,598,599,600,601,602,603,582,650,583,1585,1850,1163,1164};
    unsigned id = offset >> 2;
    for (unsigned i=0; i<14; ++i) {
        if (id != plain[i] && id != icon[i]) continue;
        if (!active() || !(accepted & (1u << i)) || !labels[i][6]) break;
        return labels[i] + (id == plain[i] ? 6 : 0);
    }
    return original;
}
#else
extern const unsigned short labels[6][22];
#endif

static unsigned get(const byte *p) {
    return p[0] | (p[1] << 8);
}

#ifdef ART14
static const word *shot_label(const byte *shot) {
    static const byte art[] = {2,1,3,4,6,5,9,10,14,20,25,33,36,39};
    static const word detail[] = {1280,4352,1280,1280,1280,4352,4352,1280,
                                  4352,4352,4352,4352,4352,4352};
    unsigned id = shot[18187], type = get(shot+18084);
    if (id < 100 || (id > 109 && id < 119) || id > 122 || type > 2) return 0;
    unsigned slot = id < 110 ? id-100 : id-109;
    /* +49ca6d normalises zero to I. Only the three fixed-effect
       families omit the variant test in the MakerNote writer. */
    if (shot[18889] != 1 &&
        (shot[18889] || (id != 101 && id != 103 && id != 108))) return 0;
    if (get(shot+3754) != art[slot] || get(shot+3756) != detail[slot]) return 0;
    if (get(shot+3554) != art[slot] &&
        (type != 2 || get(shot+3554) || get(shot+3556))) return 0;
    return label(slot);
}
#endif

void describe(const byte *shot, byte *out) {
#ifndef ART14
    static const byte art[] = {2,1,3,4,6,5};
#endif
    static const char original[32] = "OLYMPUS DIGITAL CAMERA         ";
#ifdef ART14
    const word *row = shot_label(shot);
    if (!row) return;
    const word *name = row+6;
#else
    unsigned slot = (unsigned)shot[18187] - 100;
    if (slot >= 6 || shot[18889] != 1 || get(shot+18084) > 2) return;
#ifdef ORF_EFFECT
    /* The type 2 path at +4a75ba clears the ART pair, not the effect.
       Only accept that exact state and the first variant's full effect. */
    if (get(shot+3754) != art[slot]) return;
    if (get(shot+3554) != art[slot]) {
        static const unsigned short variant[] = {1280,4352,1280,1280,1280,4352};
        if (get(shot+18084) != 2 || get(shot+3554) || get(shot+3556) ||
            get(shot+3756) != variant[slot]) return;
    }
#else
    if (get(shot+3554) != art[slot] || get(shot+3754) != art[slot]) return;
#endif
#endif
    for (unsigned i=0; i<32; ++i)
        if (out[i] != original[i]) return;
#ifndef ART14
    const unsigned short *name = labels[slot]+6;
#endif
    unsigned n = 0;
    while (n<16 && name[n]) {
        if (name[n]<32 || name[n]>126) return;
        ++n;
    }
    if (!n || n==16) return;
    for (unsigned i=0; i<31; ++i) out[i] = i<n ? name[i] : ' ';
}
