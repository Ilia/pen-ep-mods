/* The sdk0 image in the simulator: the start-up chain with the extended canary, the stage-0 demo (ported from the
 * camera-passed stage-0 harness: same rules, same pixels), and the live-view chain (SD body, pre-ticks, owner, peaking,
 * post, the replayed hook bytes). Exit code 0 = pass. */
#include "t_common.h"

int s0_tick(void);

/* "2.6" at scale 2 from (8,108), written out here from the glyph shapes, not read from the font table:
 * three cells of 6 columns (5 + 1 gap), 7 rows */
static const char *art[7] = {
	"011100" "000000" "001100",
	"100010" "000000" "010000",
	"000010" "000000" "100000",
	"000100" "000000" "111100",
	"001000" "000000" "100010",
	"010000" "011000" "100010",
	"111110" "011000" "011100",
};

static void live(unsigned lv, unsigned mf, unsigned face, unsigned shown)
{
	RW(MOV_TIMEOUT) = lv ? LV_THROUGH : 0xFFFFFFFF;
	RB(TAKEFCS_LV) = lv;
	RB(TAKEFCS_MF) = mf;
	RB(FACE_OWNER) = face;
	RB(SHOWN_KIND) = shown;
}

#ifndef HOST
static void startup_chain(void)
{
	LOGW[0x58 / 4] = 0;
	RB(VERSION_DIGIT) = 0;
	run_start();
	check(LOGW[0x58 / 4] == 1, 1);                       /* re-issued the replaced call */
	check(RB(VERSION_DIGIT) == PASS_DIGIT, 2);                     /* first canary run: C, .rodata, .data, three windows, tables */
	regs_ok(3);
	check(RB(SDK_CANARY_BYTE_0) == 0xFF && RB(SDK_CANARY_BYTE_1) == 0xFF && RB(SDK_CANARY_BYTE_2) == 0xFF, 5);   /* windows restored */
	check(call0(sdk_canary) == '?', 6);                  /* the probe byte toggled back: the second run reports a fault */
	regs_ok(7);
}
#endif

static void demo_text(void)
{
	unsigned x, y, bad = 0;

	check(PLANE[0] == 0 && PLANE[107 * PLANE_PITCH + 8] == 0 && PLANE[122 * PLANE_PITCH + 8] == 0, 9);        /* nothing outside the box */
	for (y = 0; y < 14; y++)
		for (x = 0; x < 3 * 6 * 2 + 10; x++) {
			unsigned col = x / 2, row = y / 2, want = 0;
			if (col < 18)
				want = art[row][col] == '1';
			if (PLANE[(108 + y) * PLANE_PITCH + 8 + x] != want)
				bad++;
		}
	check(bad == 0, 10);
}

static void demo_owner(void)
{
	unsigned i, before;

	fk_reset();
	live(1, 0, 1, 0);                                    /* the very first pass: whatever is shown is not ours, draw our own */
	RB(SHOWN_KIND) = 2;
	check(call0(s0_tick) == 1 && FK_COUNT(fw_plane_clear) == 1 && FK_COUNT(fw_plane_show) == 1, 9);
	fk_reset();
	live(0, 0, 1, 0);
	check(call0(s0_tick) == 0, 11); regs_ok(12);
	check(FK_COUNT(fw_plane_clear) == 0 && FK_COUNT(fw_plane_show) == 0, 14);
	live(1, 0, 1, 0);                                    /* live view, plane free: draws and shows */
	check(call0(s0_tick) == 1, 15); regs_ok(16);
	check(FK_COUNT(fw_plane_clear) == 1 && FK_D0(fw_plane_clear) == PLANE_ID && FK_D1(fw_plane_clear) == 0 &&
	      FK_A0(fw_plane_clear) == 0 && FK_A1(fw_plane_clear) == 1, 18);
	check(FK_COUNT(fw_plane_show) == 1 && FK_D0(fw_plane_show) == 2 && FK_D1(fw_plane_show) == PLANE_ID, 19);
	demo_text();
	RB(SHOWN_KIND) = 2;                                  /* already shown by us: nothing more per pass */
	check(call0(s0_tick) == 1 && FK_COUNT(fw_plane_clear) == 1 && FK_COUNT(fw_plane_show) == 1, 20);
	RB(SHOWN_KIND) = 0;                                  /* plane flag cleared elsewhere: redraw */
	check(call0(s0_tick) == 1 && FK_COUNT(fw_plane_clear) == 2 && FK_COUNT(fw_plane_show) == 2, 21);

	live(1, 1, 1, 0);                                    /* MF with a PEAKING colour: yields, asks for prm 0x9A21 */
	FK_RETV(fw_get) = 2;
	check(call0(s0_tick) == 0, 22);
	check(FK_D0(fw_get) == 0x9A21 && FK_D1(fw_get) == 0 && FK_A0(fw_get) == 0, 23);
	FK_RETV(fw_get) = 0;                                 /* PEAKING off: ours again (drawn again: owned was dropped) */
	check(call0(s0_tick) == 1 && FK_COUNT(fw_plane_clear) == 3, 24);
	FK_RETV(fw_get) = 4;                                 /* 4 and up = off for the stub too */
	check(call0(s0_tick) == 1, 25);
	live(1, 0, 1, 0);                                    /* AF: the getter is not even needed */
	FK_RETV(fw_get) = 2;
	check(call0(s0_tick) == 1, 26);

	/* every refusal drops ownership: when the conditions return, the plane is drawn again even if "shown" still reads 2 */
	for (i = 0; i < 5; i++) {
		live(1, 0, 1, 0);
		FK_RETV(fw_plane_gate) = 0;
		FK_RETV(fw_display_lcd) = 0;
		FK_RETV(fw_get) = 0;
		check(call0(s0_tick) == 1, 27);
		RB(SHOWN_KIND) = 2;
		before = FK_COUNT(fw_plane_clear);
		check(call0(s0_tick) == 1 && FK_COUNT(fw_plane_clear) == before, 28);   /* shown and ours: nothing to do */
		switch (i) {
		case 0: RW(MOV_TIMEOUT) = 0xFFFFFFFF; break;
		case 1: RB(FACE_OWNER) = 0; break;
		case 2: FK_RETV(fw_display_lcd) = 1; break;
		case 3: RB(TAKEFCS_MF) = 1; FK_RETV(fw_get) = 3; break;
		case 4: FK_RETV(fw_plane_gate) = 1; break;
		}
		check(call0(s0_tick) == 0, 29 + i);
		live(1, 0, 1, 2);
		FK_RETV(fw_plane_gate) = 0;
		FK_RETV(fw_display_lcd) = 0;
		FK_RETV(fw_get) = 0;
		check(call0(s0_tick) == 1 && FK_COUNT(fw_plane_clear) == before + 1, 34 + i);
	}
	live(1, 0, 1, 2);                                    /* the focus-side live-view flag: refuses with the time-out right */
	RB(TAKEFCS_LV) = 0;
	check(call0(s0_tick) == 0, 40);
	RB(TAKEFCS_LV) = 1;
	check(call0(s0_tick) == 1, 41);
}

#ifndef HOST
static void chain(void)
{
	live(1, 0, 1, 0);
	LOGW[0x40 / 4] = LOGW[0x44 / 4] = LOGW[0x80 / 4] = 0;
	run_lv();
	check(LOGW[0x40 / 4] == 1 && LOGW[0x44 / 4] == 0, 42);        /* owned: peaking skipped */
	regs_ok(43);
	check(LOGW[0x110 / 4] == LV_REPLAYED, 45);                     /* the replayed mov reached LV_BACK in d0 ... */
	check(LOGW[0x4C / 4] == LV_REPLAYED, 46);
#ifdef SDK_BODY_E068
	check(LOGW[0x48 / 4] != 0, 47);                               /* ... and a0 = a2 + 4 */
#else
	check(LOGW[0x48 / 4] == 1, 47);                               /* ... and the wrapper's local (8,sp) is 0 */
#endif
	RB(FACE_OWNER) = 0;                                           /* not ours: peaking runs, after the SD body */
	run_lv();
	check(LOGW[0x40 / 4] == 2 && LOGW[0x44 / 4] == 1 && LOGW[0x50 / 4] < LOGW[0x54 / 4], 48);
	regs_ok(49);
}
#endif

int main(void)
{
#ifndef HOST
	startup_chain();
#endif
	demo_owner();
#ifndef HOST
	chain();
#endif
	return fails;
}
