/* Menlo Bold at ten rows. Open the counters and separate the strokes
   that merge on the doubled TFT. Bit zero is left. Allow for both edges. */
static const char alphabet[] = "0123456789%ABCDEFGHIJKLMNOPQRSTUVWXYZ&?'+-./:(),!_";
static const byte advance[] = {
    8,8,8,8,9,8,9,8,8,9,10,
    10,9,8,9,8,8,9,8,8,8,9,8,9,9,9,9,8,9,8,9,9,10,10,10,10,9,
    10,8,4,9,7,4,7,4,5,5,4,4,8
};
static const byte figures[][10] = {
    { 30, 30, 51, 51, 59, 55, 51, 51, 30, 30 },
    { 14, 15, 12, 12, 12, 12, 12, 12, 63, 63 },
    { 31, 63, 48, 48, 24, 24, 12, 6, 63, 63 },
    { 31, 63, 48, 48, 28, 28, 48, 48, 63, 31 },
    { 56, 56, 60, 52, 54, 51, 127, 127, 48, 48 },
    { 63, 63, 3, 15, 31, 48, 48, 48, 63, 31 },
    { 60, 62, 3, 27, 63, 103, 99, 99, 126, 60 },
    { 63, 63, 48, 24, 24, 8, 12, 12, 6, 6 },
    { 30, 63, 51, 51, 30, 30, 51, 51, 63, 30 },
    { 30, 63, 99, 99, 119, 126, 108, 96, 62, 30 },
    { 134, 73, 73, 41, 22, 104, 148, 146, 146, 97 },
    { 24, 60, 60, 36, 102, 102, 126, 126, 195, 195 }, /* A */
    { 31, 63, 99, 99, 63, 63, 99, 99, 127, 63 },
    { 60, 62, 7, 3, 3, 3, 3, 7, 62, 60 },
    { 31, 63, 115, 99, 99, 99, 99, 115, 63, 31 },
    { 63, 63, 3, 3, 31, 31, 3, 3, 63, 63 },
    { 63, 63, 3, 3, 31, 31, 3, 3, 3, 3 },
    { 60, 126, 7, 3, 3, 115, 99, 103, 126, 60 },
    { 51, 51, 51, 51, 63, 63, 51, 51, 51, 51 },
    { 63, 63, 12, 12, 12, 12, 12, 12, 63, 63 },
    { 60, 60, 48, 48, 48, 48, 48, 48, 63, 31 },
    { 99, 51, 27, 15, 15, 31, 27, 51, 51, 99 },
    { 3, 3, 3, 3, 3, 3, 3, 3, 63, 63 },
    { 99, 119, 119, 127, 107, 107, 99, 99, 99, 99 }, /* M */
    { 99, 103, 103, 111, 111, 107, 123, 115, 115, 99 },
    { 28, 62, 99, 99, 99, 99, 99, 99, 62, 28 },
    { 63, 127, 99, 99, 119, 63, 3, 3, 3, 3 },
    { 30, 63, 51, 51, 51, 51, 51, 30, 28, 48 },
    { 31, 63, 51, 51, 63, 31, 27, 51, 51, 99 },
    { 30, 63, 3, 3, 30, 60, 48, 48, 63, 31 },
    { 127, 127, 28, 28, 28, 28, 28, 28, 28, 28 },
    { 99, 99, 99, 99, 99, 99, 99, 99, 127, 62 },
    { 195, 195, 102, 102, 102, 102, 60, 60, 24, 24 },
    { 195, 195, 195, 219, 219, 126, 126, 102, 102, 102 },
    { 195, 102, 60, 60, 24, 24, 60, 60, 102, 195 },
    { 195, 102, 102, 60, 60, 24, 24, 24, 24, 24 },
    { 127, 127, 48, 56, 24, 12, 14, 6, 127, 127 },
    { 28, 62, 54, 28, 14, 219, 243, 115, 127, 222 }, /* & */
    { 31, 63, 48, 56, 28, 12, 12, 0, 12, 12 },
    { 3, 3, 1 },
    { 0, 0, 8, 8, 8, 127, 8, 8, 8, 0 },
    { 0, 0, 0, 0, 31, 31 },
    { 0, 0, 0, 0, 0, 0, 0, 0, 3, 3 },
    { 16, 16, 8, 8, 4, 4, 2, 2, 1, 1 },
    { 0, 0, 3, 3, 0, 0, 0, 3, 3, 0 },
    { 4, 2, 2, 1, 1, 1, 1, 2, 2, 4 },
    { 1, 2, 2, 4, 4, 4, 4, 2, 2, 1 },
    { 0, 0, 0, 0, 0, 0, 0, 3, 3, 1 },
    { 3, 3, 3, 3, 3, 3, 3, 0, 3, 3 },
    { 0, 0, 0, 0, 0, 0, 0, 0, 0, 63 },
};
_Static_assert(sizeof(alphabet) - 1 == sizeof(advance), "missing advance");
_Static_assert(sizeof(advance) == sizeof(figures) / sizeof(*figures), "missing glyph");

static volatile byte *figure(volatile byte *out, unsigned index)
{
    unsigned above = 0, row = 0;
    for (unsigned y = 0; y < 12; y++) {
        unsigned below = y < 10 ? figures[index][y] << 1 : 0;
        unsigned edge = above | below | (row << 1) | (row >> 1);
        for (unsigned x = 0; x < advance[index]; x++) {
            unsigned bit = 1u << x;
            if ((row | edge) & bit) out[y * PITCH + x] = row & bit ? 1 : 4;
        }
        above = row;
        row = below;
    }
    return out + advance[index];
}

/* The two stock buffers per layer alternate independently. Only inspect
   known LCD addresses. The 4-bit planes start at x=8 to align word reads. */
static int occupied(word reg, word first, unsigned pitch, word clear)
{
    word address = lcd_address(reg);
    if (address != first && address != first + pitch * 600) return 1;
    const volatile word *row = (const volatile word *)(address + 378 * pitch + (pitch == 896 ? 12 : 4));
    unsigned count = pitch == 896 ? 75 : 38;
    for (unsigned y = 0; y < 24; y++, row += pitch / 4)
        for (unsigned x = 0; x < count; x++)
            if (row[x] != clear) return 1;
    return 0;
}

static int use_top(void)
{
    /* Histogram INFO needs the lower row even before its first repaint. */
    if (B(0x607147a9) == 4) return 1;
    word layers = W(0x9a900030);
    return ((layers & 1) && occupied(0x9a90004c, 0xae3d4600, 896, 0xffffffff)) ||
           ((layers & 2) && occupied(0x9a900048, 0xae4dae00, 448, 0xffffffff)) ||
           ((layers & 4) && occupied(0x9a900044, 0xae55e200, 448, 0x77777777));
}

static void label(word plane, const byte *name, int top)
{
    if (!name) return;
    volatile byte *out = (volatile byte *)plane + (top ? 44 * PITCH + 12 : 189 * PITCH + 6);
    for (unsigned i = 0; i < 15 && name[i]; i++) {
        unsigned c = name[i];
        if (c >= 'a' && c <= 'z') c -= 'a' - 'A';
        unsigned index = 0;
        while (alphabet[index] && alphabet[index] != c) index++;
        out = alphabet[index] ? figure(out, index) : out + 5;
    }
}
