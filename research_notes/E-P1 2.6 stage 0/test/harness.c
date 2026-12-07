/* ABI and logic test of the stage-0 C code in mn10300-elf-run (see ../README.md, "Tests"). Exit code 0 = pass, 100 + n = check n failed first (5 = the simulator's cycle cap: a hang). */
#define LOG ((volatile unsigned int *)0x60300000)
#define RB(a) (*(volatile unsigned char *)(a))
#define RW(a) (*(volatile unsigned int *)(a))
#define PLANE ((volatile unsigned char *)0xAEE20000)

extern unsigned int run_tick(void) __asm__("_run_tick");
extern unsigned int run_canary(void) __asm__("_run_canary");
extern unsigned int run_lv(void) __asm__("_run_lv");
extern unsigned int run_start(void) __asm__("_run_start");

static int fails;
static void check(int ok, int code) { if (!ok && !fails) fails = 100 + code; }   /* exit code = 100 + the first failing check */

static void regs_ok(int code)
{
	check(LOG[0x100 / 4] == 0x11111111 && LOG[0x104 / 4] == 0x22222222 && LOG[0x108 / 4] == 0x33333333 &&
	      LOG[0x10C / 4] == 0x44444444, code);
	check(LOG[0xF0 / 4] == LOG[0xF4 / 4], code + 1);       /* sp balanced */
}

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

int main(void)
{
	unsigned i, x, y, bad = 0;

	/* canary: '6' once (it toggles its .data byte), registers kept; the byte really was written back */
	check(run_canary() == '6', 0); regs_ok(1);
	check(RB(0xAF339E01) == 0x5A, 43);

	/* start-up stub: canary already used its probe, so only check what the stub does around it */
	RW(0x60300000 + 72) = 0;
	run_start();
	check(RW(0x60300000 + 72) == 1, 3);                   /* re-issued the replaced call */
	check(RB(0xAF36DA73) == '?', 4);                      /* second canary run: probe toggled back -> '?' (stub writes d0) */

	/* not in live view */
	LOG[10] = 0; LOG[5] = 0; LOG[8] = 0; LOG[9] = 0;
	RW(0x6025D328) = 0xFFFFFFFF; RB(0x60266769) = 1; RB(0x601F79A5) = 0; RB(0x601F79AD) = 0; RB(0x6025B909) = 0;
	check(run_tick() == 0, 5); regs_ok(6);
	check(LOG[0] == 0 && LOG[5] == 0, 8);

	/* live view, plane free: draws and shows */
	RW(0x6025D328) = 60; RB(0x601F79AD) = 1;
	check(run_tick() == 1, 9); regs_ok(10);
	check(LOG[0] == 1 && LOG[1] == 0x1F01 && LOG[2] == 0 && LOG[3] == 0 && LOG[4] == 1, 12);   /* clear: id, 0 boxes, colour 1 */
	check(LOG[5] == 1 && LOG[6] == 2 && LOG[7] == 0x1F01, 13);                                  /* show(2, 0x1F01) */
	for (y = 0; y < 14; y++)
		for (x = 0; x < 3 * 6 * 2 + 10; x++) {
			unsigned col = x / 2, row = y / 2, want = 0;
			if (col < 18)
				want = art[row][col] == '1';
			if (PLANE[(108 + y) * 320 + 8 + x] != want)
				bad++;
		}
	check(bad == 0, 14);
	check(PLANE[0] == 0 && PLANE[107 * 320 + 8] == 0 && PLANE[122 * 320 + 8] == 0, 15);        /* nothing outside the box */

	/* already shown by us: nothing more per pass; plane flag cleared elsewhere: redraw */
	RB(0x6025B909) = 2;
	check(run_tick() == 1 && LOG[0] == 1 && LOG[5] == 1, 16);
	RB(0x6025B909) = 0;
	check(run_tick() == 1 && LOG[0] == 2 && LOG[5] == 2, 17);

	/* MF with a PEAKING colour: yields (0), asks the getter for prm 0x9A21 index 0 */
	RB(0x601F79A5) = 1; RB(0x601F79AD) = 1; LOG[10] = 2;
	check(run_tick() == 0, 18);
	check(LOG[11] == 0x9A21 && LOG[12] == 0 && LOG[13] == 0, 19);
	LOG[10] = 0;                                   /* PEAKING off: ours again (drawn again: owned was dropped) */
	check(run_tick() == 1 && LOG[0] == 3, 20);
	LOG[10] = 4;                                   /* 4 and up = off for the stub too */
	check(run_tick() == 1, 21);
	RB(0x601F79A5) = 0;                            /* AF: the getter is not even needed */
	LOG[10] = 2;
	check(run_tick() == 1, 22);

	/* every refusal drops ownership: when the conditions return, the plane (maybe overwritten meanwhile by the
	 * peaking stub or the face task) is drawn again even if its "shown" flag still reads 2 */
	for (i = 0; i < 5; i++) {
		unsigned before;

		RW(0x6025D328) = 60; RB(0x60266769) = 1; LOG[8] = 0; LOG[9] = 0; LOG[10] = 0; RB(0x601F79A5) = 0;
		RB(0x601F79AD) = 1; RB(0x6025B909) = 0;
		check(run_tick() == 1, 23);
		RB(0x6025B909) = 2; before = LOG[0];
		check(run_tick() == 1 && LOG[0] == before, 24);        /* shown and ours: nothing to do */
		switch (i) {
		case 0: RW(0x6025D328) = 0xFFFFFFFF; break;
		case 1: RB(0x60266769) = 0; break;
		case 2: LOG[9] = 1; break;
		case 3: RB(0x601F79A5) = 1; RB(0x601F79AD) = 1; LOG[10] = 3; break;
		case 4: LOG[8] = 1; break;
		}
		check(run_tick() == 0, 25 + i);
		RW(0x6025D328) = 60; RB(0x60266769) = 1; LOG[8] = 0; LOG[9] = 0; LOG[10] = 0; RB(0x601F79A5) = 0;
		RB(0x601F79AD) = 1;
		check(run_tick() == 1 && LOG[0] == before + 1, 30 + i);
	}

	/* focus-side live-view flag off (0x601F79AD, peaking's second live-view guard): refuses even with the time-out at 60 */
	RB(0x601F79AD) = 0;
	check(run_tick() == 0, 41);
	RB(0x601F79AD) = 1;
	check(run_tick() == 1, 42);

	/* the live-view hook: SD body, C, then peaking only when C returns 0, then the replayed bytes and LV_BACK */
	LOG[14] = 0; LOG[15] = 0; RB(0x6025B909) = 0;
	run_lv();
	check(LOG[14] == 1 && LOG[15] == 0, 36); regs_ok(37);        /* owned: peaking skipped */
	check(LOG[0x100 / 4] == 0x11111111, 39);
	check(LOG[17] == 0x0AD7D861, 38);                                /* replayed mov 0x0AD7D861,d0 reached LV_BACK */
	LOG[9] = 1; run_lv(); LOG[9] = 0;
	check(LOG[14] == 2 && LOG[15] == 1, 40);                         /* not owned: peaking runs */
	return fails;
}
