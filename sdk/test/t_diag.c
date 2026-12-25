/* #136 BATTERY % RAW (features/batt/diag.c), in the simulator and on the host. The model is diag.c's head comment, not its code:
 * three lines R M S L C / P D O / A B G, the maxima and the gate's minimum since power-on, a redraw only when a reading changed,
 * every pixel of the panel's cells written. Exit 0 = pass, 100 + n = check n first. */
#include "t_common.h"
#include "../features/ov/ov.h"
#include "../features/batt/pct.h"
#include "../features/batt/diag.h"

extern volatile unsigned short batt_raw;            /* the capture stub's cells (pct.c) */
extern volatile unsigned char batt_mode, batt_seq;

static char got[3][DIAG_BUF];

static int same(const char *a, const char *b)
{
	unsigned i;

	for (i = 0; i < DIAG_CHARS; i++, b += *b != 0)
		if (a[i] != (*b ? *b : ' '))
			return 0;
	return a[DIAG_CHARS] == 0;
}

static int starts(const char *a, const char *b)
{
	while (*b)
		if (*a++ != *b++)
			return 0;
	return 1;
}

static void cells(unsigned level, unsigned cls, unsigned out, unsigned ga, unsigned gb, unsigned gate)
{
	RB(BATT_LEVEL) = level;
	RB(BATT_CLASS) = cls & 0xFF;
	RB(BATT_CLASS + 1) = cls >> 8;
	RB(OUTPUT_KIND) = out;
	RB(PLANE_GUARD_A) = ga;
	RB(PLANE_GUARD_B) = gb;
	RB(PLANE_GATE_BYTE) = gate;
}

/* the panel on the plane: only 0 / 1 in its three lines of 300 x 14, the gap rows between them and a fourth line's rows untouched (9) */
static int panel_ok(void)
{
	unsigned x, y, ink = 0;

	for (y = DIAG_Y; y < DIAG_Y + 3 * DIAG_LINE + 14; y++)           /* and no fourth line below them */
		for (x = DIAG_X; x < DIAG_X + 12 * DIAG_CHARS; x++) {
			unsigned v = PLANE[y * PLANE_PITCH + x], gap = y >= DIAG_Y + 2 * DIAG_LINE + 14 || (y - DIAG_Y) % DIAG_LINE >= 14;

			if (gap ? v != 9 : v > 1)
				return 0;
			ink += v == 1;
		}
	return ink > 100 && PLANE[(DIAG_Y - 1) * PLANE_PITCH + DIAG_X] == 9 && PLANE[DIAG_Y * PLANE_PITCH + DIAG_X - 1] == 9;
}

static void paint(void)
{
	unsigned i;

	for (i = 0; i < PLANE_PITCH * PLANE_H; i++)
		PLANE[i] = 9;
}

int main(void)
{
	fk_reset();
	cells(100, 256, 1, 0, 0, 1);
	FK_RETV(fw_display_lcd) = 0;
	diag_lines(got);                                         /* no sample yet, not on battery power: no percentage */
	check(same(got[0], "R- M0 S0 L100 C256"), 1);
	check(same(got[1], "P0 D0/0 O1/0 "), 2);
	check(same(got[2], "A0/0 B0/0 G1/255 "), 3);

	diag_sample();                                           /* the maxima from the first sample on */
	diag_lines(got);
	check(same(got[1], "P0 D0/0 O1/1 ") && same(got[2], "A0/0 B0/0 G1/1 "), 4);

	batt_raw = 712; batt_mode = 1; batt_seq = 3;             /* a sample on battery power: the estimate shows */
	cells(75, 512, 1, 0, 0, 1);
	diag_lines(got);
	check(same(got[0], "R712 M1 S3 L75 C512"), 5);
	check(starts(got[1], "P79 D0/0 O1/1 "), 6);              /* 1 + (712 - 584) * 99 / 161 = 79 with E070's 584 / 745 */

	FK_RETV(fw_display_lcd) = 3;                             /* EVF: the most stays when the LCD is back */
	cells(75, 512, 4, 1, 0, 1); diag_sample();
	cells(75, 512, 1, 0, 1, 0); diag_sample();
	cells(75, 512, 1, 0, 0, 1);
	FK_RETV(fw_display_lcd) = 0;
	diag_sample();
	diag_lines(got);
	check(same(got[1], "P79 D0/3 O1/4 ") && same(got[2], "A0/1 B0/1 G1/0 "), 7);
	FK_RETV(fw_display_lcd) = 3;                             /* the value now, as the lines give it (the low byte) */
	diag_lines(got);
	check(starts(got[1], "P79 D3/3 "), 18);
	FK_RETV(fw_display_lcd) = 0;

	batt_raw = 65535; batt_mode = 255; batt_seq = 255;       /* the widest line fits: no sample marker for 0xFFFF */
	RB(BATT_LEVEL) = 255; RB(BATT_CLASS) = 0xFF; RB(BATT_CLASS + 1) = 0xFF;
	diag_lines(got);
	check(same(got[0], "R- M255 S255 L255 C65535"), 8);
	batt_raw = 60000;
	diag_lines(got);
	check(same(got[0], "R60000 M255 S255 L255 C65"), 9);       /* 28 characters, cut to the panel's 25 */
	check(got[0][DIAG_CHARS] == 0, 10);

	cells(75, 512, 1, 0, 0, 1);                              /* drawn once, then only when a reading changes */
	diag_reset();
	check(diag_stale(), 11);
	paint();
	diag_draw();
	check(!diag_stale() && panel_ok(), 12);
	batt_seq++;
	check(diag_stale(), 13);
	diag_draw();
	check(!diag_stale(), 14);
	RB(PLANE_GUARD_B) = 1;
	check(diag_stale(), 15);
	RB(PLANE_GUARD_B) = 0;
	check(!diag_stale(), 16);
	diag_reset();
	check(diag_stale(), 17);
	return fails;
}
