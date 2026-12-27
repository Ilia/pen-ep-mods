/* Use the shot's own ART fields and the boot-time LUT1 labels. */
typedef unsigned char byte;
extern const unsigned short labels[6][22];

static unsigned get(const byte *p) {
    return p[0] | (p[1] << 8);
}

void describe(const byte *shot, byte *out) {
    static const byte art[] = {2,1,3,4,6,5};
    static const char original[32] = "OLYMPUS DIGITAL CAMERA         ";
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
    for (unsigned i=0; i<32; ++i)
        if (out[i] != original[i]) return;
    const unsigned short *name = labels[slot]+6;
    unsigned n = 0;
    while (n<16 && name[n]) {
        if (name[n]<32 || name[n]>126) return;
        ++n;
    }
    if (!n || n==16) return;
    for (unsigned i=0; i<31; ++i) out[i] = i<n ? name[i] : ' ';
}
