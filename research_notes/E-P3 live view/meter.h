/* E085 MF contrast meter. The 64 x 48 cells are inside the common
   centre of all nine LCD crops, including portrait and 65:24. */
#include "../../sdk/features/meter/meter.h"

struct sample {
    unsigned short best;
    byte level, skip;
};
extern struct sample meter;

static unsigned gap(unsigned a, unsigned b)
{
    return a > b ? a - b : b - a;
}

/* YUYV, 800 pixels per line. Compare each sample with its right and
   lower neighbours. At most 3,072 * 510, as in the E-P1 meter. */
static unsigned contrast(word frame)
{
    unsigned sum = 0;
    for (unsigned y = 144; y < 336; y += 4) {
        const volatile byte *p = (const volatile byte *)(frame + 1600 * y + 232 * 2);
        for (unsigned x = 0; x < 64; x++, p += 8) {
            unsigned value = p[0];
            sum += gap(value, p[2]) + gap(value, p[1600]);
        }
    }
    return sum >> 10;
}

/* Return zero for hidden. A visible empty bar has key 1. */
static unsigned sample_meter(word frame)
{
    word focus = W(0x60575e04);
    if (!focus || B(focus + 5) != 1 ||
#ifdef WITH_MENU
        setting(7041) != 1 ||
#endif
        (frame != 0xada76300 && frame != 0xadb66300 && frame != 0xad986300)) {
        meter.best = meter.skip = 0;
        return 0;
    }
    meter.skip ^= 1;
    if (meter.skip) {
        unsigned raw = contrast(frame);
        unsigned best = meter.best - (meter.best >> 5);
        if (best < raw) best = raw;
        if (best < METER_FLOOR) best = METER_FLOOR;
        meter.best = best;
        meter.level = raw * METER_BAR / best;
    }
    return 1 + meter.level;
}

static void corners(volatile byte *plane)
{
    for (unsigned y = 0; y < METER_ARM; y++) {
        for (unsigned x = 0; x < (y < 3 ? METER_ARM : 3); x++) {
            byte ink = (x == 1 && y && y < METER_ARM - 1) ||
                       (y == 1 && x && x < METER_ARM - 1) ? 1 : 4;
            unsigned l = 116 + x, r = 243 - x;
            volatile byte *top = plane + (72 + y) * PITCH;
            volatile byte *bottom = plane + (167 - y) * PITCH;
            top[l] = top[r] = bottom[l] = bottom[r] = ink;
        }
    }
}

static void draw_meter(word plane, unsigned level)
{
    volatile byte *out = (volatile byte *)plane;
    corners(out);
#ifdef COMPACT_METER
    /* E085 format-9 R, E and L sampled offline. Each bit
       covers two LCD columns. Keep the full 96 steps of the bar. */
    static const word rel[] = {
        0xf87e30, 0xcc6030, 0xc66030, 0xc66030, 0xfc7e30,
        0xfc7e30, 0xc86030, 0xcc6030, 0xc46030, 0xc67f3f
    };
    volatile byte *start = out + 24 * PITCH + 116;
    for (unsigned y = 0; y < 12; y++) {
        volatile byte *row = start + y * PITCH;
        for (unsigned x = 0; x < 128; x++) row[x] = 4;
        if (y == 0 || y == 11) continue;
        for (unsigned x = 0; x < 24; x++)
            if (rel[y - 1] & (0x800000u >> x)) row[2 + x] = 1;
        if (y == 1 || y == 10) continue;
        for (unsigned x = 0; x < METER_BAR + 2; x++)
            if (y == 2 || y == 9 || x <= level || x == METER_BAR + 1) row[28 + x] = 1;
    }
#else
    /* Above the measuring window, below the name, clear of the histogram. */
    volatile byte *start = out + 50 * PITCH + 110;
    for (unsigned y = 0; y < 18; y++) {
        volatile byte *row = start + y * PITCH;
        for (unsigned x = 0; x < 140; x++) row[x] = 4;
        if (y < 2 || y >= 16) continue;
        for (unsigned x = 0; x < METER_BAR + 2; x++)
            if (y == 2 || y == 15 || x <= level || x == METER_BAR + 1) row[40 + x] = 1;
    }
    for (unsigned i = 0; i < 3; i++) letter(start + 2 * PITCH + 3 + 12 * i, "REL"[i]);
#endif
}
