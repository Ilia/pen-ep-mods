/* E085 TFT overlays. Use the actual displayed image, never the next
   buffer index. Keep the firmware's own AF/face buffers read-only. */
#define FONT_EXTRA
#include "../../sdk/rt/font5x7.h"

typedef unsigned char byte;
typedef unsigned int word;
#define B(a) (*(volatile const byte *)(a))
#define H(a) (*(volatile const unsigned short *)(a))
#define W(a) (*(volatile const word *)(a))
#define PITCH 448
#define HEIGHT 240
#define FRONT 0xaea80000u
#define BACK (FRONT + PITCH * HEIGHT)

extern unsigned picture(void);
#ifdef WITH_MENU
extern unsigned setting(unsigned id);
#endif
extern volatile word active;
extern word previous;

static int shooting(void)
{
    if (B(0x60604754) != 1 || B(0x60604755) != 2) return 0;
    if (W(0x60605e70) != 1000) return 0;
    byte mechanism = B(0x605aed0d);
#ifdef LIVE_CONTROLS
    /* The normal live AE packet selects HSSC after the IDLE startup. */
    if (mechanism != 0 && mechanism != 4) return 0;
#else
    if (mechanism != 0) return 0;
#endif
    if (B(0x607147a8) != 2) return 0;
    byte state = B(0x607147a9);
    return state == 3 || state == 4;
}

#ifdef DISPLAY_BUS
/* Allow LCD readback of the low 30 DRAM address bits. Compare aliases
   only at the register boundary. Never dereference a readback. */
static word lcd_address(word reg)
{
    return (W(reg) & 0x3fffffffu) | 0x80000000u;
}
#else
#define lcd_address(reg) W(reg)
#endif

static int displayed(void)
{
    word image = W(0x6034cb10);
    if (!image || image != lcd_address(0x9a900038)) return 0;
    for (unsigned i = 0; i < 3; i++)
        if (image == W(0x606065b0 + 16 * i)) return 1;
    return 0;
}

/* Stock white (1), black (4). Never borrow green or orange. */
#ifdef NATIVE_LABELS
#include "native_labels.h"
#elif defined(FRAME_METER)
#include "caption.h"
#else
static void letter(volatile byte *out, unsigned c)
{
    if (c >= 'a' && c <= 'z') c -= 'a' - 'A';
    unsigned glyph = 0;
    while (FONT_CHARS[glyph] && FONT_CHARS[glyph] != c) glyph++;
    if (!FONT_CHARS[glyph]) return;
    for (unsigned y = 0; y < 7; y++) {
        unsigned bits = font5x7[glyph][y];
        for (unsigned x = 0; x < 5; x++) {
            if (bits & (16 >> x)) {
                volatile byte *p = out + 2 * (y * PITCH + x);
                p[0] = p[1] = p[PITCH] = p[PITCH + 1] = 1;
            }
        }
    }
}

#endif

#ifdef WITH_METER
#ifdef TFT_ORIGIN
/* MOV writes the scaled image at (0, 0). DISPLAY centres it later.
   The two halfwords are in video columns and full LCD rows. */
#define ORIGIN W(0x6034cb7c)
static const word origins[] = {
    0, 36, 0, 38u << 16, 106, 50, 60u << 16, 108u << 16, 86u << 16, 160
};

static word displacement(word origin)
{
    return 2 * (origin & 65535) + 1600 * (origin >> 16);
}
#endif
#include "meter.h"
#endif
#ifdef WITH_BATTERY
#include "battery.h"
#endif
#ifdef WITH_MARKS
#include "marks.h"
#endif

#ifndef FRAME_METER
static void label(word plane, const byte *name)
{
#ifndef WITH_MARKS
    volatile word *p = (volatile word *)plane;
    for (unsigned i = 0; i < PITCH * HEIGHT / 4; i++) p[i] = 0;
#endif
#ifdef WITH_METER
    if (!name) return;
#endif
    unsigned n = 0;
    while (n < 15 && name[n]) n++;
    /* Centre below the face and microphone icons on the top row. */
    volatile byte *start = (volatile byte *)plane + 28 * PITCH + 178 - 6 * n;
    for (unsigned y = 0; y < 18; y++)
        for (unsigned x = 0; x < 12 * n + 4; x++) start[y * PITCH + x] = 4;
    for (unsigned i = 0; i < n; i++) letter(start + 2 * PITCH + 3 + 12 * i, name[i]);
}
#endif

void prepare(void)
{
#if defined(WITH_BATTERY) && !defined(WITH_MENU)
    unsigned percent = percentage();
#endif
    if (!shooting() || !displayed()) {
#ifdef WITH_METER
        meter.best = meter.skip = 0;
#endif
        active = 0;
        return;
    }
    unsigned slot = picture() - 100;
#ifdef PRIVATE_BANK
    word bank = W(0xaea71900);
    const byte *name = (const byte *)W(bank + 96);
#else
    const byte *name = (const byte *)0x6e87a780;
#endif
#ifdef WITH_MENU
    /* Read the same validated values as the popup, only on MOV's
       shooting path. DISPLAY never calls the parameter service. */
    percent_enabled = setting(7040) == 1;
    unsigned percent = percentage();
    if (setting(7042) != 1) slot = 10;
#endif
#ifndef WITH_METER
    if (slot >= 10 || !name[16 * slot]) {
        active = 0;
        return;
    }
#else
    word frame = W(0x6034cb10);
#ifdef TFT_ORIGIN
    /* Take one snapshot for both samplers. A nonzero offset belonging
       to the previous aspect must never become a frame address. */
    word origin = ORIGIN;
    unsigned aspect = origin ? setting(392) : 0;
    if (origin && (aspect > 9 || origins[aspect] != origin)) {
        active = 0;
        return;
    }
    unsigned gauge = sample_meter(frame, origin);
    word config = options(frame, aspect);
    if (config && origin) config |= 0x80;
#else
    unsigned gauge = sample_meter(frame);
#ifdef WITH_MARKS
    word config = options(frame);
#endif
#endif
    if (slot >= 10 || !name[16 * slot]) {
#ifdef WITH_MARKS
        if (!gauge && !percent && !config) {
#elif defined(WITH_BATTERY)
        if (!gauge && !percent) {
#else
        if (!gauge) {
#endif
            active = 0;
            return;
        }
        slot = 10;
    }
#endif
    /* The first MOV tick can precede card mount, even when the camera
       restored the same ART slot. Redraw once its name is published. */
#ifdef PRIVATE_BANK
    word key = slot | ((bank == 0xaea71b00u) << 8);
#else
    word key = slot | ((B(0x6ea78812) & (1u << slot)) << 8);
#endif
#ifdef WITH_METER
    key |= gauge << 16;
#endif
#ifdef WITH_BATTERY
    key |= percent << 24;
#endif
#if defined(FRAME_METER) && !defined(NATIVE_LABELS)
    /* Invalidate a cached name even if only the stock display changed. */
    int blocked = slot != 10 && obstructed();
    key |= (word)blocked << 15;
#endif
#ifdef WITH_MARKS
    if (reuse(key, config)) return;
#else
    if (active && previous == key) return;
#endif
    word pending = active;
#ifdef STEADY_MARKS
    /* DISPLAY can interrupt this draw. Keep the last complete plane
       available unless its palette or crop would now be wrong. */
    if (marks.config != config) active = 0;
#else
    active = 0;
#endif
    word shown = lcd_address(0x9a900040);
    word plane = shown == FRONT || (shown != BACK && pending == FRONT) ? BACK : FRONT;
#ifdef STEADY_MARKS
    /* If one plane is scanned and the other awaits DISPLAY, neither
       is writable. Retry on the next MOV tick instead of skipping two. */
    if (plane == active) {
        marks.skip = 1;
        return;
    }
#endif
#ifdef WITH_MARKS
    volatile word *p = (volatile word *)plane;
    for (unsigned i = 0; i < PITCH * HEIGHT / 4; i++) p[i] = 0;
#ifdef TFT_ORIGIN
    frame -= displacement(origin);
#endif
    if (config) draw_marks(plane, frame, config);
    marks.config = config;
#endif
#ifdef WITH_METER
#ifdef NATIVE_LABELS
    prepare_labels(plane, key, slot == 10 ? 0 : name + 16 * slot);
#elif defined(FRAME_METER)
    label(plane, slot == 10 ? 0 : name + 16 * slot, blocked);
#else
    label(plane, slot == 10 ? 0 : name + 16 * slot);
#endif
    if (gauge) draw_meter(plane, gauge - 1);
#if defined(WITH_BATTERY) && !defined(NATIVE_LABELS)
    if (percent) draw_percent(plane, percent);
#endif
#else
    label(plane, name + 16 * slot);
#endif
    previous = key;
    active = plane;
}

/* Recheck at commit time. An AF frame may have arrived since MOV ran.
   Only the first 360 bytes of each 448-byte row reach the LCD. */
#ifdef WITH_BATTERY
static word candidate(word stock)
#else
word choose(word stock)
#endif
{
    word plane = active;
    if (plane != FRONT && plane != BACK) return stock;
    if (!shooting() || !displayed()) return stock;
#ifdef TFT_ORIGIN
    if (!current_origin()) return stock;
#endif
    if (H(0x6067c59a) != 360 || stock != W(0x6034cb18)) return stock;
    if (!stock || (stock & 3)) return stock;
    const volatile word *row = (const volatile word *)stock;
    for (unsigned y = 0; y < HEIGHT; y++, row += PITCH / 4)
        for (unsigned x = 0; x < 360 / 4; x++)
            if (row[x]) return stock;
    return active == plane ? plane : stock;
}

#ifdef SMOOTH_METER
/* During HALF the GUI can remove the AF buffer entirely. Keep an
   already visible MF frame only while MOV still publishes a meter.
   Let DISPLAY perform its normal size and enable checks. */
__attribute__((section(".held"))) word held_frame(void)
{
    word plane = active;
    if (plane != FRONT && plane != BACK) return 0;
    if (B(0x60551932) != 1 || W(0x6034cb18)) return 0;
    word focus = W(0x60575e04);
    if (!focus || B(focus + 5) != 1) return 0;
    unsigned gauge = (previous >> 16) & 255;
    if (!gauge || gauge > METER_BAR + 1) return 0;
    if (!shooting() || !displayed() || H(0x6067c59a) != 360) return 0;
#ifdef TFT_ORIGIN
    if (!current_origin()) return 0;
#endif
    word shown = lcd_address(0x9a900040);
    if (shown != FRONT && shown != BACK) return 0;
    if (active != plane) return 0;
    /* A null native buffer bypasses choose(). The LCD can already
       have restored the two mark colours to black on this update. */
    palette(marks.config);
    return plane;
}
#endif

#ifdef WITH_BATTERY
word choose(word stock)
{
    word out = candidate(stock);
#ifdef WITH_MARKS
    palette(out == stock ? 0 : marks.config);
#endif
#ifndef NATIVE_LABELS
    percent_visible = out != stock && (previous >> 24) != 0;
#endif
    return out;
}
#endif
