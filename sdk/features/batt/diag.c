/* #136: BATTERY % RAW. The owner's plan A (2026-12-25) drops the E-P2 probe flash (e-p2-v27-sdk0), so the candidate itself shows
 * what that probe was to read, and only when asked: the BATTERY % row's third value, RAW (OFF / ON / RAW). With RAW the
 * percentage is not drawn, the stock battery icon stays (mark.S hides it only for ON), the marks are off, and three lines of white
 * 5 x 7 text stand at the left of the picture:
 *     R<raw A/D> M<mode> S<samples> L<stock level> C<class>        the battery capture (batt_cap.S) and the stock cells: the E-P2's
 *                                                                  BATT_LOW / BATT_FULL are inferred (body.toml), this calibrates them
 *     P<percentage> D<now>/<max> O<now>/<max>                      the estimate (pct.c); fw_display_lcd(): 0 = the LCD (#136 2.3);
 *                                                                  the output byte under it (1 = LCD, 2 and 4 = the other outputs, I)
 *     A<now>/<max> B<now>/<max> G<now>/<min>                       guard bytes 0x6046F5C4 / C5 (fw_plane_show(2) does nothing while
 *                                                                  either is 1; meaning U) and the gate byte 0x6046F5BC (drawing is
 *                                                                  allowed while it is not 0, #176 4)
 * Nothing is drawn while the picture goes to the EVF or HDMI, or while a guard byte is 1: so the maxima and minima are taken on
 * every pass from power-on, whatever the screen, and read on the LCD afterwards. Reads stock cells only; writes its own state
 * and, in diag_draw, the panel's rows of the plane. */
#include "../ov/ov.h"
#include "pct.h"
#include "diag.h"

extern volatile unsigned short batt_raw;            /* the capture stub's cells (pct.c) */
extern volatile unsigned char batt_mode, batt_seq;

static unsigned char d_max = 0, o_max = 0, a_max = 0, b_max = 0, g_min = 0xFF;
static unsigned drawn = 0;                          /* key() of the panel on the plane, 0 = none */
static char line[DIAG_BUF] = "";                    /* in .data, not on the live-view task's stack */

static unsigned up(unsigned char *m, unsigned v)
{
	if (v > *m)
		*m = v;
	return v;
}

void diag_sample(void)
{
	unsigned g = RB(PLANE_GATE_BYTE);

	up(&d_max, fw_display_lcd() & 0xFF);
	up(&o_max, RB(OUTPUT_KIND));
	up(&a_max, RB(PLANE_GUARD_A));
	up(&b_max, RB(PLANE_GUARD_B));
	if (g < g_min)
		g_min = g;
}

static unsigned cls(void)
{
	return RB(BATT_CLASS) | RB(BATT_CLASS + 1) << 8;
}

/* everything the panel shows, mixed into one word, never 0 (0 = nothing drawn): a mix of 0 is 1. Not `| 1`, which lost bit 0
 * of the last word, so the display's maximum going from even to odd (4 -> 5) left the panel stale (mutation run, 2026-12-25) */
static unsigned key(void)
{
	unsigned k = batt_raw | (unsigned)batt_mode << 16 | (unsigned)batt_seq << 24;

	k = k * 31 + (RB(BATT_LEVEL) | cls() << 8 | bpct_now() << 24);
	k = k * 31 + (RB(OUTPUT_KIND) | o_max << 8 | RB(PLANE_GATE_BYTE) << 16 | (unsigned)g_min << 24);
	k = k * 31 + (RB(PLANE_GUARD_A) | a_max << 8 | RB(PLANE_GUARD_B) << 16 | (unsigned)b_max << 24);
	k = k * 31 + d_max;
	return k ? k : 1;
}

int diag_stale(void)
{
	return key() != drawn;
}

void diag_reset(void)
{
	drawn = 0;
}

/* tag, then v in decimal (no leading zeros) */
static char *num(char *p, char tag, unsigned v)
{
	char d[5];
	unsigned n = 0;

	if (tag)
		*p++ = tag;
	do {
		d[n++] = '0' + v % 10;
		v /= 10;
	} while (v && n < 5);
	while (n)
		*p++ = d[--n];
	return p;
}

static char *pair(char *p, char tag, unsigned now, unsigned other)
{
	p = num(p, tag, now);
	*p++ = '/';
	p = num(p, 0, other);
	*p++ = ' ';
	return p;
}

static void pad(char *s, char *p)
{
	while (p < s + DIAG_CHARS)
		*p++ = ' ';
	s[DIAG_CHARS] = 0;                  /* a longer line is cut: the panel is DIAG_CHARS wide */
}

/* line k of the panel into s (DIAG_BUF bytes); real readings give at most 23 characters (R1023 M1 S255 L100 C512) */
static void one(unsigned k, char *s)
{
	char *p = s;

	if (k == 0) {
		if (batt_raw == 0xFFFF) {            /* no sample yet */
			*p++ = 'R';
			*p++ = '-';
		} else
			p = num(p, 'R', batt_raw);
		*p++ = ' ';
		p = num(p, 'M', batt_mode);
		*p++ = ' ';
		p = num(p, 'S', batt_seq);
		*p++ = ' ';
		p = num(p, 'L', RB(BATT_LEVEL));
		*p++ = ' ';
		p = num(p, 'C', cls());
	} else if (k == 1) {
		p = num(p, 'P', bpct_now());
		*p++ = ' ';
		p = pair(p, 'D', fw_display_lcd() & 0xFF, d_max);
		p = pair(p, 'O', RB(OUTPUT_KIND), o_max);
	} else {
		p = pair(p, 'A', RB(PLANE_GUARD_A), a_max);
		p = pair(p, 'B', RB(PLANE_GUARD_B), b_max);
		p = pair(p, 'G', RB(PLANE_GATE_BYTE), g_min);
	}
	pad(s, p);
}

void diag_lines(char out[3][DIAG_BUF])
{
	unsigned k;

	for (k = 0; k < 3; k++)
		one(k, out[k]);
}

/* the key first: a value that changes while the panel is drawn is drawn again on the next pass */
void diag_draw(void)
{
	unsigned k;

	drawn = key();
	for (k = 0; k < 3; k++) {
		one(k, line);
		sdk_text_solid(DIAG_X, DIAG_Y + DIAG_LINE * k, 2, line);
	}
}
