/* E085. MOV samples only the three known live buffers. DISPLAY owns the
   palette and still gives every visible native AF or face mark priority. */
extern struct marks_state {
    volatile word config;
    byte skip, coloured;
} marks;

#ifdef TFT_ORIGIN
/* Bit 7 distinguishes positioned frames from full-buffer frames with
   the same aspect. Reject a late flip, including on the HALF path. */
static int current_origin(void)
{
    word config = marks.config;
    if (!config) return 1;
    return ORIGIN == (config & 0x80 ? origins[config >> 8] : 0);
}

static word options(word frame, unsigned aspect)
#else
static word options(word frame)
#endif
{
    if (frame != 0xada76300 && frame != 0xadb66300 && frame != 0xad986300) return 0;
    word focus = W(0x60575e04);
    unsigned colour = focus && B(focus + 5) == 1 ? setting(7043) : 0;
    unsigned zebra = setting(7045);
    if (!colour && !zebra) return 0;
    unsigned level = colour ? setting(7044) : 0;
#ifdef TFT_ORIGIN
    if (!aspect) aspect = setting(392);
#else
    unsigned aspect = setting(392);
#endif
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

#ifdef LCD_MARKS
/* A cell spans four LCD pixels. The TFT stretches 640 video samples
   across 720 pixels. This equals floor(cell * 32 / 9) for cells 0..179
   without a division in the inner loop. The last sample is column 636. */
static unsigned video_x(unsigned cell)
{
    return (cell * 14564u) >> 12;
}
#endif

static void draw_marks(word plane, word frame, word config)
{
    static const byte clip[] = {0, 250, 235, 220};
    static const byte edge[] = {40, 64, 24};
    unsigned zebra = clip[(config >> 2) & 3];
    unsigned peak = (config & 3) ? edge[(config >> 4) & 3] : 0;
#ifdef LCD_MARKS
    /* Insets in complete 4x4 cells on the 3:2 TFT, not the 4:3 crop
       table. Round inwards so letterbox and pillarbox bars stay clear.
       Codes: 4:3, 3:2, 16:9, square, 5:4, 2:1, 65:24, 21:9, 3:4. */
    static const byte margin_x[] = {10, 0, 0, 30, 15, 0, 0, 0, 45};
    static const byte margin_y[] = {0, 0, 10, 0, 0, 15, 27, 22, 0};
    unsigned index = (config >> 8) - 1; /* validated by options */
    unsigned left = margin_x[index], top = margin_y[index];
#ifdef TFT_ORIGIN
    /* Cell 10 samples column 35, one before the 4:3 origin. */
    if (!index && (config & 0x80)) left = 11;
#endif
#else
    /* Archived builds leave two additional cells clear at each edge. */
    word rect = 0x6e9e1e78 + 10 * ((config >> 8) - 1);
    unsigned w = H(rect + 2), h = H(rect + 4);
    if (!w || w > 640 || !h || h > 480) return;
    unsigned left = ((720 - w) / 2 + 3) / 4 + 2;
    unsigned top = ((480 - h) / 2 + 3) / 4 + 2;
#endif
    for (unsigned y = top; y < 120 - top; y++) {
#ifndef LCD_MARKS
        const volatile byte *p = (const volatile byte *)(frame + y * 6400 + left * 8);
#endif
        volatile unsigned short *out = (volatile unsigned short *)(plane + y * 2 * PITCH + left * 2);
#ifdef LCD_MARKS
        for (unsigned x = left; x < 180 - left; x++, out++) {
            const volatile byte *p = (const volatile byte *)(frame + y * 6400 + 2 * video_x(x));
#else
        for (unsigned x = left; x < 180 - left; x++, p += 8, out++) {
#endif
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
#ifdef SMOOTH_METER
/* Keep the extra HALF path in its own section so the existing MOV
   and normal DISPLAY code retain their original addresses. */
__attribute__((always_inline)) static inline void palette(word config)
#else
static void palette(word config)
#endif
{
    static const word colours[] = {0x808000, 0xff544c, 0x9400e1, 0x8080ff};
    if (!config && !marks.coloured) return;
    *(volatile word *)0x9a900394 = colours[config & 3];
    *(volatile word *)0x9a900398 = (config & 12) ? 0xead469 : 0x808000;
    marks.coloured = config != 0;
}
