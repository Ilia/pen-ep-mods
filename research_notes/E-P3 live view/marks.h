/* E085. MOV samples only the three known live buffers. DISPLAY owns the
   palette and still gives every visible native AF or face mark priority. */
extern struct marks_state {
    volatile word config;
    byte skip, coloured;
} marks;

static word options(word frame)
{
    if (frame != 0xada76300 && frame != 0xadb66300 && frame != 0xad986300) return 0;
    word focus = W(0x60575e04);
    unsigned colour = focus && B(focus + 5) == 1 ? setting(7043) : 0;
    unsigned zebra = setting(7045);
    if (!colour && !zebra) return 0;
    unsigned level = colour ? setting(7044) : 0;
    unsigned aspect = setting(392);
    if (aspect < 1 || aspect > 9) return 0;
    return colour | (zebra << 2) | (level << 4) | (aspect << 8);
}

/* Keep static widgets until their values change. Marks follow the video
   every other MOV pass, with an immediate update on any setting change. */
static int reuse(word key, word config)
{
    if (!active || previous != key || marks.config != config) {
        marks.skip = 0;
        return 0;
    }
    if (!config) return 1;
    marks.skip ^= 1;
    return marks.skip;
}

/* Starting at the first complete 4x4 cell inside the crop, leave two
   more cells clear on each side. The LCD and AF tables round separately. */
static void draw_marks(word plane, word frame, word config)
{
    static const byte clip[] = {0, 250, 235, 220};
    static const byte edge[] = {40, 64, 24};
    unsigned zebra = clip[(config >> 2) & 3];
    unsigned peak = (config & 3) ? edge[(config >> 4) & 3] : 0;
    word rect = 0x6e9e1e78 + 10 * ((config >> 8) - 1);
    unsigned w = H(rect + 2), h = H(rect + 4);
    if (!w || w > 640 || !h || h > 480) return;
    unsigned left = ((720 - w) / 2 + 3) / 4 + 2;
    unsigned top = ((480 - h) / 2 + 3) / 4 + 2;
    for (unsigned y = top; y < 120 - top; y++) {
        const volatile byte *p = (const volatile byte *)(frame + y * 6400 + left * 8);
        volatile unsigned short *out = (volatile unsigned short *)(plane + y * 2 * PITCH + left * 2);
        for (unsigned x = left; x < 180 - left; x++, p += 8, out++) {
            unsigned value = p[0];
            unsigned ink;
            if (zebra && value >= zebra) ink = 0x0606;
            else if (peak && gap(value, p[2]) + gap(value, p[1600]) >= peak) ink = 0x0505;
            else continue;
            out[0] = out[PITCH / 2] = ink;
        }
    }
}

/* The stock img3 writer packs Y, Cb, Cr at 0x6e8906f6. Entries 5 and 6
   start black. Restore them when DISPLAY returns to a native plane. */
static void palette(word config)
{
    static const word colours[] = {0x808000, 0xff544c, 0x9400e1, 0x8080ff};
    if (!config && !marks.coloured) return;
    *(volatile word *)0x9a900394 = colours[config & 3];
    *(volatile word *)0x9a900398 = (config & 12) ? 0xead469 : 0x808000;
    marks.coloured = config != 0;
}
