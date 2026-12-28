/* #41 focus contrast meter (docs/specs/issue-41-focus-meter.md): a relative bar for the centre of the picture in MF.
 * The value is the sum of the same two luma differences per cell as peaking (sa.S), over 64 x 48 cells. The window lies
 * inside the picture of all eight aspect ratios (XPN, the lowest, shows cell rows 31..88). The bar is scaled to the best
 * value seen lately, so it says "sharper / softer", never a distance. Four corner marks show the window. Reads the
 * displayed frame, writes only its own state and, in meter_draw, its layout rect and the marks. */
#include "../ov/ov.h"
#include "meter.h"

#ifndef FRAMES                        /* tests put the table in their RAM model */
#define FRAMES     0x6F595BE0u        /* the three live-view buffers; the displayed one is [(index + 2) % 3] (sa.S) */
#endif
#define WIN_CX     48u
#define WIN_CY     36u
#define WIN_W      64u
#define WIN_H      48u
#define CELL_X     12u                /* bytes from cell to cell: 6 samples, Y0 Y1 Cb Cr */
#define CELL_Y     7680u              /* two lines of 3840 bytes */

static unsigned short ref = 0;        /* recent best raw value, 0 = unset */
static unsigned char level = 0, shown = 0xFF, pass = 0;

static unsigned gap(unsigned a, unsigned b)
{
	return a > b ? a - b : b - a;
}

/* mean contrast of the window, x 3: 0..1530. 3072 cells x 510 = 1,566,720 fits */
static unsigned meter_raw(unsigned frame)
{
	unsigned row, col, sum = 0;

	for (row = 0; row < WIN_H; row++) {
		unsigned p = frame + (WIN_CY + row) * CELL_Y + WIN_CX * CELL_X;

		for (col = 0; col < WIN_W; col++, p += CELL_X) {
			unsigned y = RB(p);

			sum += gap(y, RB(p + 5)) + gap(y, RB(p + 3840));
		}
	}
	return sum >> 10;
}

/* bar length 0..METER_BAR. The reference falls by 1/32 per sample, but never below this sample (so the bar is never
 * longer than full) nor below METER_FLOOR: a flat wall stays short instead of being scaled up to a full bar */
static unsigned meter_scale(unsigned raw)
{
	unsigned r = ref - (ref >> 5);

	if (r < raw)
		r = raw;
	if (r < METER_FLOOR)
		r = METER_FLOOR;
	ref = r;
	return raw * METER_BAR / r;
}

void meter_reset(void)
{
	ref = 0;
	level = 0;
	pass = 0;
	shown = 0xFF;
}

/* sample on every second pass; 1 = the bar on the plane is out of date */
int meter_stale(void)
{
	unsigned i = RW(LV_BUF_IDX);

	if (i < 3 && !(pass++ & 1))
		level = meter_scale(meter_raw(RW(FRAMES + 4 * ((i + 2) % 3))));
	return level != shown;
}

/* corner marks on the inner edge of the window, 2 x 2 plane pixels per cell as peaking (sa.S): a white line between two
 * outline lines and one clear line, so an arm is 4 pixels = 2 cells wide (ov_holes leaves these cells out of the marks).
 * They go with the plane: whatever hides the meter clears or hides it */
static void meter_corners(void)
{
	unsigned x, y;

	for (y = 0; y < METER_ARM; y++)
		for (x = 0; x < (y < 4 ? METER_ARM : 4u); x++) {
			unsigned v = x > 2 && y > 2 ? 0 : (x == 1 && y - 1 < METER_ARM - 2) || (y == 1 && x - 1 < METER_ARM - 2) ? 1 : 4;
			unsigned l = 2 * WIN_CX + x, r = 2 * (WIN_CX + WIN_W) - 1 - x;
			volatile unsigned char *top = &PLANE[(2 * WIN_CY + y) * PLANE_W];
			volatile unsigned char *end = &PLANE[(2 * (WIN_CY + WIN_H) - 1 - y) * PLANE_W];

			top[l] = top[r] = end[l] = end[r] = v;
		}
}

/* the whole rect: caption, frame, bar, background. Every pixel gets its final value directly, so a redraw does not blink */
void meter_draw(const struct ov_rect *r)
{
	unsigned x, y;

	for (x = 0; x < METER_CAPTION; x++)                 /* the caption one row down, centred on the bar's 14 rows */
		PLANE[r->y * PLANE_W + r->x + x] = 0;
	osd_text(r->x, r->y + 1, METER_CAPTION, r->h - 1u, METER_FONT, METER_ADV, "REL");
	for (y = 0; y < r->h; y++)
		for (x = METER_CAPTION; x < r->w; x++) {
			unsigned b = x - METER_CAPTION;              /* column of the bar; wraps to a large number left of it */
			unsigned on = b < METER_BAR + 2 && (y == 0 || y == r->h - 1u || b == METER_BAR + 1 || b <= level);

			PLANE[(r->y + y) * PLANE_W + r->x + x] = on;
		}
	meter_corners();
	shown = level;
}
