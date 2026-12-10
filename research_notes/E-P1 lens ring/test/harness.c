/* Simulator test of the ring probe (see ../README.md, "Tests"): runs the script in script.h (written by scenarios.py)
 * against the real ring.c, s0.c, fw.S and entry.S with the fakes of fake.S. Exit code 0 = pass, 100 + n = op n of the
 * script failed first (5 = the simulator's cycle cap: a hang). */
#include "font5x7.h"
#define LOG ((volatile unsigned int *)0x60300000)
#define RB(a) (*(volatile unsigned char *)(a))
#define RH(a) (*(volatile unsigned short *)(a))
#define RW(a) (*(volatile unsigned int *)(a))
#define PLANE ((volatile unsigned char *)0xAEE20000)

extern unsigned int run_lv(void) __asm__("_run_lv");
extern unsigned int run_reply(unsigned buf, unsigned mode) __asm__("_run_reply") __attribute__((weak));     /* VARIANT=5 (fake5.S) */
extern void run_cb(unsigned msg, unsigned status) __asm__("_run_cb") __attribute__((weak));

#ifndef REPORT
#define REPORT 0
#endif
/* exit code on a failure: 100 + 7 bits of the failing op index i: bits 0-6 (REPORT 0) or 7-13 (REPORT 1); scenarios.run() runs it twice */
enum { P8 = 1, P16, P32, PRM, RUN, SCR, E8, E16, E32, WIPE, LIVE, REPLY, CB };
struct op { unsigned char t; unsigned a, b; };
#include "script.h"          /* script[], nscript, SROWS (12, ringprobe3: 15), scr[][SROWS][27] */

/* the character drawn in the 12 x 14 cell at plane pixel (x, y), '?' when no glyph fits (decoded here, not by ring.c) */
static char decode(unsigned x, unsigned y)
{
	unsigned g, r, c;

	for (g = 0; FONT_CHARS[g]; g++) {
		for (r = 0; r < 14; r++)
			for (c = 0; c < 12; c++)
				if (PLANE[(y + r) * 320 + x + c] != ((font5x7[g][r >> 1] & (0x10 >> (c >> 1))) ? 1 : 0))
					goto next;
		return FONT_CHARS[g];
	next:;
	}
	return '?';
}

/* screen idx matches: every cell reads as the expected character and nothing else is lit except the marker pixel */
static int screen_ok(unsigned idx)
{
	unsigned x, y, r, c;

	for (r = 0; r < SROWS; r++)
		for (c = 0; c < 26; c++)
			if (decode(4 + 12 * c, 8 + 14 * r) != scr[idx][r][c])
				return 0;
	for (y = 0; y < 240; y++)
		for (x = 0; x < 320; x++)
			if ((x < 4 || x >= 316 || y < 8 || y >= 8 + 14 * SROWS) && PLANE[y * 320 + x] != (x == 0 && y == 0))
				return 0;
	return 1;
}

static int regs_ok(void)
{
	return LOG[0x100 / 4] == 0x11111111 && LOG[0x104 / 4] == 0x22222222 && LOG[0x108 / 4] == 0x33333333 &&
	       LOG[0x10C / 4] == 0x44444444 && LOG[0xF0 / 4] == LOG[0xF4 / 4] && LOG[17] == 0x0AD7D861;
}

int main(void)
{
	unsigned i, n;

	for (i = 0; i < nscript; i++) {
		const struct op *o = &script[i];
		int ok = 1;

		switch (o->t) {
		case P8:  RB(o->a) = o->b; break;
		case P16: RH(o->a) = o->b; break;
		case P32: RW(o->a) = o->b; break;
		case PRM: LOG[0x200 / 4 + o->a] = o->b; break;
		case RUN:
			for (n = 0; n < o->a; n++) {
				run_lv();
				ok &= regs_ok();
			}
			break;
		case SCR: ok = screen_ok(o->a); break;
		case E8:  ok = RB(o->a) == o->b; break;
		case E16: ok = RH(o->a) == o->b; break;
		case E32: ok = RW(o->a) == o->b; break;
		case REPLY: run_reply(o->a, o->b); ok &= LOG[0x3F8 / 4] == 1; break;
		case CB:    run_cb(o->a, o->b); ok &= LOG[0x3F8 / 4] == 1; break;
		case WIPE: for (n = 0; n < 320 * 240; n++) PLANE[n] = 0; break;
		case LIVE:  /* the cells stage 0 needs for "live view, plane free" */
			RW(0x6025D328) = 60; RB(0x60266769) = 1; RB(0x601F79AD) = 1; RB(0x601F79A5) = 0; LOG[8] = 0; LOG[9] = 0;
			break;
		}
		if (!ok)
			return 100 + ((i >> (7 * REPORT)) & 127);
	}
	return 0;
}
