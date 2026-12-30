/* E085 channel 4. The stock table at 0x6e934434 starts with a
   warning threshold of 138 (raw >> 2). Full is provisional until
   measured on a charged E-P3, not the AC classifier's cutoff. */
#define LOW_RAW  (138u * 4)
#define FULL_RAW 745u

extern volatile word adc;
extern volatile byte percent_enabled, percent_visible;
extern struct battery_state {
    unsigned short sequence, last[3];
    byte count, percent;
} battery;

static unsigned median(unsigned a, unsigned b, unsigned c)
{
    if (a > b) {
        unsigned tmp = a;
        a = b;
        b = tmp;
    }
    return c < a ? a : c > b ? b : c;
}

static void update_percent(unsigned raw)
{
    if (!raw || raw > 1023) return;
    battery.last[0] = battery.last[1];
    battery.last[1] = battery.last[2];
    battery.last[2] = raw;
    if (battery.count < 3) battery.count++;
    if (battery.count == 2) return;
    if (battery.count == 3) raw = median(battery.last[0], battery.last[1], raw);
    unsigned value = raw <= LOW_RAW ? 1 : raw >= FULL_RAW ? 100 :
        1 + (raw - LOW_RAW) * 99 / (FULL_RAW - LOW_RAW);
    if (!battery.percent || value < battery.percent) battery.percent = value;
}

static unsigned percentage(void)
{
    word reading = adc;
    unsigned source = H(0x6055f46c);
    unsigned sequence = reading >> 16;
    if (source != 512 && source != 1024) {
        battery.sequence = sequence;
        battery.count = 0;
        return 0;
    }
    if (battery.sequence != sequence) {
        battery.sequence = sequence;
        update_percent(reading & 65535);
    }
    if (percent_enabled != 1 || B(0x6055f46a) <= 1 || !battery.count) return 0;
    return battery.percent;
}

#ifdef FRAME_METER
/* E085 format-9 numerals, reduced to ten rows and adjusted for the
   doubled TFT pixels. Bit zero is the left edge. Keep the 1 narrow. */
static const unsigned short figures[11][10] = {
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
};

static volatile byte *figure(volatile byte *out, unsigned digit)
{
    unsigned above = 0, row = 0;
    for (unsigned y = 0; y < 12; y++) {
        unsigned below = y < 10 ? figures[digit][y] << 1 : 0;
        unsigned edge = above | below | (row << 1) | (row >> 1);
        for (unsigned x = 0; x < 12; x++) {
            unsigned bit = 1u << x;
            if ((row | edge) & bit) out[y * PITCH + x] = row & bit ? 1 : 4;
        }
        above = row;
        row = below;
    }
    return out + (digit == 1 ? 5 : 8);
}

static void draw_percent(word plane, unsigned value)
{
    /* Align the ink with MF and ISO, below any lingering stock icon. */
    volatile byte *out = (volatile byte *)plane + 31 * PITCH + 12;
    if (value == 100) out = figure(out, 1);
    if (value >= 10) out = figure(out, value / 10 % 10);
    out = figure(out, value % 10);
    figure(out, 10);
}
#else
static void draw_percent(word plane, unsigned value)
{
#ifdef WITH_MENU
    /* A previously drawn stock icon can remain above img3 until the
       next GUI repaint. Leave its full LCD width clear, including at boot. */
    volatile byte *start = (volatile byte *)plane + 6 * PITCH + 24;
#else
    volatile byte *start = (volatile byte *)plane + 6 * PITCH + 6;
#endif
    for (unsigned y = 0; y < 18; y++)
        for (unsigned x = 0; x < 52; x++) start[y * PITCH + x] = 4;
    volatile byte *out = start + 2 * PITCH + 3;
    if (value == 100) letter(out, '1');
    if (value >= 10) letter(out + 12, '0' + value / 10 % 10);
    letter(out + 24, '0' + value % 10);
    letter(out + 36, '%');
}
#endif
