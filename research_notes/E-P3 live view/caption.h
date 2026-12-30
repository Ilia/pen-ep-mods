/* E085 format-9 shapes reduced to ten rows and adjusted for doubled
   TFT pixels. Bit zero is the left edge. Advances include both outlines. */
static const char alphabet[] = "0123456789%ABCDEFGHIJKLMNOPQRSTUVWXYZ&?'+-./:(),!_";
static const byte advance[] = {
    8,5,8,8,8,8,8,8,8,8,12,
    10,9,10,10,8,8,10,9,4,7,9,8,11,9,10,9,10,9,9,10,9,10,11,10,10,9,
    10,8,4,9,7,4,7,4,5,5,4,4,8
};
static const unsigned short figures[][10] = {
    { 30, 51, 33, 33, 33, 33, 33, 33, 51, 30 },
    { 4, 6, 7, 4, 4, 4, 4, 4, 4, 4 },
    { 30, 51, 33, 32, 16, 24, 12, 6, 3, 63 },
    { 30, 51, 32, 16, 28, 16, 32, 33, 51, 30 },
    { 16, 24, 28, 20, 18, 17, 63, 16, 16, 16 },
    { 63, 1, 1, 15, 31, 48, 32, 33, 51, 30 },
    { 30, 51, 1, 13, 31, 51, 33, 33, 51, 30 },
    { 63, 32, 16, 16, 8, 8, 4, 4, 2, 2 },
    { 30, 51, 33, 51, 30, 51, 33, 33, 51, 30 },
    { 30, 51, 33, 33, 51, 62, 44, 32, 51, 30 },
    { 262, 137, 73, 73, 38, 400, 584, 584, 580, 386 },
    { 24, 24, 60, 36, 102, 66, 126, 66, 195, 195 }, /* A */
    { 31, 51, 99, 51, 63, 99, 99, 99, 115, 63 },
    { 124, 230, 3, 3, 3, 3, 3, 3, 198, 124 },
    { 31, 115, 99, 195, 195, 195, 195, 99, 115, 31 },
    { 63, 3, 3, 3, 31, 3, 3, 3, 3, 63 },
    { 63, 3, 3, 3, 31, 3, 3, 3, 3, 3 },
    { 124, 206, 3, 3, 3, 243, 195, 195, 198, 124 },
    { 99, 99, 99, 99, 127, 99, 99, 99, 99, 99 },
    { 3, 3, 3, 3, 3, 3, 3, 3, 3, 3 },
    { 24, 24, 24, 24, 24, 24, 24, 24, 27, 14 },
    { 99, 51, 27, 15, 7, 15, 27, 51, 51, 99 },
    { 3, 3, 3, 3, 3, 3, 3, 3, 3, 63 },
    { 387, 455, 455, 495, 427, 443, 403, 387, 387, 387 }, /* M */
    { 99, 103, 103, 111, 107, 123, 123, 115, 115, 99 },
    { 60, 102, 195, 195, 195, 195, 195, 195, 102, 60 },
    { 31, 51, 99, 99, 99, 63, 3, 3, 3, 3 },
    { 60, 102, 195, 195, 195, 195, 195, 211, 102, 188 },
    { 31, 51, 99, 99, 51, 31, 27, 51, 51, 99 },
    { 62, 99, 3, 6, 28, 56, 96, 96, 99, 62 },
    { 255, 24, 24, 24, 24, 24, 24, 24, 24, 24 },
    { 99, 99, 99, 99, 99, 99, 99, 99, 99, 62 },
    { 195, 195, 66, 102, 102, 36, 36, 60, 24, 24 },
    { 273, 273, 273, 313, 313, 427, 427, 198, 198, 198 },
    { 195, 195, 102, 60, 24, 24, 60, 102, 195, 195 },
    { 195, 195, 102, 102, 60, 24, 24, 24, 24, 24 },
    { 127, 96, 48, 16, 24, 12, 12, 6, 3, 127 },
    { 30, 18, 18, 12, 14, 91, 113, 99, 115, 222 }, /* & */
    { 30, 51, 33, 48, 24, 12, 12, 0, 12, 12 },
    { 3, 3, 1 },
    { 0, 0, 8, 8, 8, 127, 8, 8, 8, 0 },
    { 0, 0, 0, 0, 0, 31 },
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

static void label(word plane, const byte *name)
{
    if (!name) return;
    /* Keep this row fixed even when the percentage is hidden. */
    volatile byte *out = (volatile byte *)plane + 44 * PITCH + 12;
    for (unsigned i = 0; i < 15 && name[i]; i++) {
        unsigned c = name[i];
        if (c >= 'a' && c <= 'z') c -= 'a' - 'A';
        unsigned index = 0;
        while (alphabet[index] && alphabet[index] != c) index++;
        out = alphabet[index] ? figure(out, index) : out + 5;
    }
}
