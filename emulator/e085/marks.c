/* E085 emulator probe, not a firmware hook. The caller supplies a private
 * overlay and a 720 x 480 view into an 800-pixel-pitch YUYV frame. */
typedef unsigned char byte;
struct view {
    const byte *frame;
    byte *plane;
    const byte *af;
    unsigned left, top, right, bottom; /* exclusive ends, in TFT pixels */
    unsigned peak, zebra;             /* luma thresholds; 0 disables */
};

static unsigned difference(unsigned a, unsigned b)
{
    return a > b ? a - b : b - a;
}

static byte mark(const byte *p, unsigned peak, unsigned zebra)
{
    if (zebra && *p >= zebra) return 6;
    if (peak && difference(*p, p[2]) + difference(*p, p[1600]) >= peak) return 5;
    return 0;
}

/* An enabled AF layer can be transparent. Yield the entire layer to any
 * visible AF mark, ignoring the 88 bytes of padding at the end of each row. */
static int occupied(const byte *af)
{
    for (unsigned y = 0; y < 240; y++)
        for (unsigned x = 0; x < 360; x++)
            if (af[448 * y + x]) return 1;
    return 0;
}

int marks(const struct view *v)
{
    if (v->af && occupied(v->af)) return 0;
    for (unsigned y = 0; y < 480; y += 4) {
        byte *out = v->plane + (y / 2) * 448;
        const byte *row = v->frame + y * 1600;
        for (unsigned x = 0; x < 720; x += 4) {
            byte ink = 0;
            /* Two guard cells at each edge keep the bars out of the
             * derivative, including on crops not aligned to a cell. */
            if (x >= v->left + 8 && x + 12 <= v->right &&
                y >= v->top + 8 && y + 12 <= v->bottom)
                ink = mark(row + x * 2, v->peak, v->zebra);
            out[0] = out[1] = out[448] = out[449] = ink;
            out += 2;
        }
    }
    return 1;
}
