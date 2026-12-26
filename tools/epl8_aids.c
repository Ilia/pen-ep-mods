/* Lab input: a normalised 320x240 luma plane, not a camera DMA address.
 * One output byte per 2x2 cell. Tokens are not E126 palette indices. */
typedef unsigned char byte;
struct frame {
    unsigned best, level;
    byte colour, sensitivity, zebra, mf;
    byte y[240][320], marks[120][160];
};

static unsigned gap(unsigned a, unsigned b) {
    return a>b ? a-b : b-a;
}

static unsigned contrast(const byte *p) {
    return gap(*p,p[1])+gap(*p,p[320]);
}

static void scale(struct frame *f, unsigned raw) {
    unsigned best=f->best-(f->best>>5);
    if (best<raw) best=raw;
    if (best<24) best=24;
    f->best=best;
    f->level=raw*96/best;
}

static byte mark(const struct frame *f, unsigned x, unsigned y, unsigned edge) {
    static const unsigned edges[]={40,64,24}, highlights[]={256,250,235,220};
    if (f->zebra<4 && f->y[y*2][x*2]>=highlights[f->zebra] && ((x+y)&2))
        return 5;
    if (f->mf==1 && f->colour<=4 && f->sensitivity<3 && edge>=edges[f->sensitivity])
        return f->colour;
    return 0;
}

void analyse(struct frame *f) {
    unsigned sum=0;
    for (unsigned y=0; y<120; ++y)
        for (unsigned x=0; x<160; ++x) {
            unsigned edge=contrast(&f->y[y*2][x*2]);
            if (x-48<64 && y-36<48) sum+=edge;
            f->marks[y][x]=mark(f,x,y,edge);
        }
    if (f->mf==1) scale(f,sum>>10);
    else f->best=f->level=0;
}
