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

#ifdef SMOOTH_METER
extern unsigned short history[2];
static unsigned median(unsigned, unsigned, unsigned);

/* Reject an isolated bright or blank sample before it can move the
   reference. Seed both taps on entry so an old scene cannot leak in. */
static unsigned filtered(unsigned raw)
{
    if (!meter.best) history[0] = history[1] = raw;
    unsigned value = median(history[0], history[1], raw);
    history[0] = history[1];
    history[1] = raw;
    return value;
}

static unsigned travel(unsigned target)
{
    unsigned last = meter.best ? meter.level : 0;
    /* The end caps are especially conspicuous at 95/96. Allow the
       strokes to meet, but require a real drop before opening them. */
    if (target && target != METER_BAR && gap(last, target) <= 2) return last;
    if (target > last + 12) return last + 12;
    if (target + 12 < last) return last - 12;
    return target;
}
#endif

/* Return zero for hidden. A visible minimum reading has key 1. */
#ifdef TFT_ORIGIN
static unsigned sample_meter(word frame, word origin)
#else
static unsigned sample_meter(word frame)
#endif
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
#ifdef TFT_ORIGIN
        /* Centre the same 256-column window at video column 320
           before undoing DISPLAY's translation. Keep the original
           sampling grid when MOV supplies the full buffer. */
        if (origin) frame -= displacement(origin) + 2 * 40;
#endif
        unsigned raw = contrast(frame);
#ifdef SMOOTH_METER
        raw = filtered(raw);
#endif
        unsigned best = meter.best - (meter.best >> 5);
        if (best < raw) best = raw;
        if (best < METER_FLOOR) best = METER_FLOOR;
#ifdef SMOOTH_METER
        meter.level = travel(raw * METER_BAR / best);
        meter.best = best;
#elif defined(FRAME_METER)
        /* Limit travel on sudden changes. A new peak would otherwise
           close all four sides in one sample. Reset after MF is hidden. */
        unsigned previous = meter.best ? meter.level : 0;
        unsigned target = raw * METER_BAR / best;
        if (target > previous + 16) target = previous + 16;
        if (target + 16 < previous) target = previous - 16;
        meter.level = target;
        meter.best = best;
#else
        meter.best = best;
        meter.level = raw * METER_BAR / best;
#endif
    }
    return 1 + meter.level;
}

#ifdef FRAME_METER
static void draw_meter(word plane, unsigned level)
{
    /* One quadrant mirrored across both axes. Keep the black end caps
       until the two white strokes meet at each side's midpoint. */
    unsigned width = METER_ARM + (64 - METER_ARM) * level / METER_BAR;
    unsigned height = METER_ARM + (48 - METER_ARM) * level / METER_BAR;
    unsigned cap = level != METER_BAR;
    for (unsigned y = 0; y < height; y++) {
        volatile byte *top = (volatile byte *)plane + (72 + y) * PITCH;
        volatile byte *bottom = (volatile byte *)plane + (167 - y) * PITCH;
        for (unsigned x = 0; x < (y < 3 ? width : 3); x++) {
            byte ink = (x == 1 && y && y < height - cap) ||
                       (y == 1 && x && x < width - cap) ? 1 : 4;
            unsigned l = 116 + x, r = 243 - x;
            top[l] = top[r] = bottom[l] = bottom[r] = ink;
        }
    }
}
#else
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
}
#endif
