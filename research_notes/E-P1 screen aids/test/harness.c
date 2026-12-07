/* Behaviour test of sa_body (src/sa.S) in mn10300-elf-run: the real code at its real address, the stock functions
 * replaced by fakes at their stock addresses, the real RAM addresses mapped. Exit 0 = pass, 100 + n = check n failed
 * first, 5 = the simulator's cycle cap (a hang). The model below is the specification, written from the comment at the
 * top of sa.S, not from its instructions. */
#define LOG ((volatile unsigned int *)0x60300000)
#define RB(a) (*(volatile unsigned char *)(a))
#define RW(a) (*(volatile unsigned int *)(a))
#define PLANE ((volatile unsigned char *)0xAEE20000)
#define SHOWN 0x6025B909
#define FRAME 0xAE637000u
static unsigned base = FRAME;   /* the buffer the model reads */

extern unsigned int run_body(void) __asm__("_run_body");
static int fails, n_check;
static int where;   /* a code for the check that failed first: 1 regs/sp, 2 pass count, 3 show args, 4 plane, 5 palette 2, 6 palette 3 */
static void check_w(int ok, int w) { n_check++; if (!ok && !fails) { fails = 1; where = w; } }
#define check(ok) check_w((ok), __LINE__)

static unsigned rng = 12345;
static unsigned next(void) { rng ^= rng << 13; rng ^= rng >> 17; rng ^= rng << 5; return rng; }

/* a frame with flat areas, noise, steps and a bright patch, in the Y0 Y1 Cb Cr layout: luma sample s of a line is at
 * byte 4*(s/2) + s%2, bytes 2 and 3 of each group are chroma (the code must never read them as luma) */
static void fill_frame(unsigned at, unsigned shift)
{
	volatile unsigned char *f = (volatile unsigned char *)at;
	unsigned s, y;
	for (y = 0; y < 240; y++)
		for (s = 0; s < 1920; s++) {
			unsigned v = 100 + (s / 120) * 3 + shift;
			if (y > 40 && y < 90) v = (next() & 63) + 100;          /* texture: edges */
			if (s > 1500 && y > 120) v = 215 + (s % 41);             /* 215..255: the zebra levels */
			if (s == 900) v = 250;
			if (y == 230 && s % 6 == 3) v = 255; else if (y == 230) v = 0;       /* d = 510: the largest gradient */
			if (y == 231) v = s % 6 == 0 ? 255 : 0;
			if (y == 234 && s < 60) v = 255;                                       /* Y = 255 cells */
			if (y == 236 && s % 6 == 0 && s / 6 >= 100 && s / 6 < 108) { static const unsigned char L[8] = { 219, 220, 234, 235, 249, 250, 255, 0 }; v = L[s / 6 - 100]; }   /* each zebra level's edge, both sides */
			f[3840 * y + 4 * (s / 2) + s % 2] = v;
			f[3840 * y + 4 * (s / 2) + 2] = 0x80; f[3840 * y + 4 * (s / 2) + 3] = 0x80;
		}
}

static int model_plane_ok(unsigned pk, unsigned zb, unsigned sn)
{
	int th = pk == 0 ? 511 : sn == 1 ? 64 : sn == 2 ? 24 : 40;
	unsigned k = zb == 1 ? 6 : zb == 2 ? 21 : zb == 3 ? 36 : 0;
	unsigned cx, cy, bad = 0;
	for (cy = 0; cy < 120; cy++)
		for (cx = 0; cx < 160; cx++) {
			unsigned a = base + 7680 * cy + 12 * cx;
			int y0 = RB(a), y1 = RB(a + 5), y2 = RB(a + 3840);
			int d = (y1 > y0 ? y1 - y0 : y0 - y1) + (y2 > y0 ? y2 - y0 : y0 - y2);
			unsigned e = d >= th, z = ((y0 + k) >> 8) & 1, want = z ? 3 : e ? 2 : 0;
			unsigned p = 640 * cy + 2 * cx;
			if (PLANE[p] != want || PLANE[p + 1] != want || PLANE[p + 320] != want || PLANE[p + 321] != want) bad++;
		}
	return bad == 0;
}

static void set(unsigned pk, unsigned zb, unsigned sn, unsigned mf)
{
	LOG[0x10 / 4] = pk; LOG[0x14 / 4] = zb; LOG[0x18 / 4] = sn;
	RB(0x601F79A5) = mf; RB(0x601F79AD) = 1;
}
static void clear_plane(unsigned v) { unsigned i; for (i = 0; i < 76800; i++) PLANE[i] = v; }
static void regs_ok(void)
{
	check(LOG[0x100 / 4] == 0x11111111);
	check(LOG[0x104 / 4] == 0x22222222);
	check(LOG[0x108 / 4] == 0x33333333);
	check(LOG[0x10C / 4] == 0x44444444);
	check(LOG[0xF0 / 4] == LOG[0xF4 / 4]);
	check(LOG[0x40 / 4] == 0);                                  /* the getter was always called with a0 = 0, d1 = 0, a known tag */
}
static void reset_state(void)
{
	RB(0xAF1B1F10) = 0xFF; RB(0xAF1B1F11) = 0xFF; RB(0xAF1B1F12) = 0xFF;
	RB(SHOWN) = 0; RW(0x6025D328) = 60; RB(0x60266769) = 1; LOG[0x30 / 4] = 0; LOG[0x34 / 4] = 0;
	LOG[0x20 / 4] = 0; LOG[0x40 / 4] = 0; RW(0x6025D664) = 0; RW(0x6F595BE0) = FRAME;
	RW(0x6F595BE4) = FRAME; RW(0x6F595BE8) = FRAME;
	clear_plane(0);
}

/* run passes until the plane has been drawn and shown, return the number of passes */
static int settle(void)
{
	int i;
	for (i = 1; i < 8; i++) { run_body(); regs_ok(); if (RB(SHOWN) == 2) return i; }
	return -1;
}

int main(void)
{
	unsigned pk, zb, sn, shows;
	int i, n;
	fill_frame(FRAME, 0);
	fill_frame(FRAME + 0x100000, 7);
	fill_frame(FRAME + 0x200000, 13);

	/* every combination: first pass hides (the key changed), then the draw + show; the plane equals the model */
	for (pk = 0; pk < 4; pk++)
		for (zb = 0; zb < 4; zb++)
			for (sn = 0; sn < 3; sn++) {
				if (sn && (pk == 0 || zb == 2)) continue;                 /* a thinner sweep: sn only where it matters */
				reset_state(); set(pk, zb, sn, 1);
				n = settle();
#ifdef QUICK
				return n < 0 ? 50 : n;
#endif
				if (pk == 0 && zb == 0) { check(n == -1 && LOG[0x20 / 4] == 0); continue; }   /* nothing wanted: nothing shown */
				check(n == 2);                                            /* pass 1 hides/remembers, pass 2 draws */
				check(LOG[0x24 / 4] == 2 && LOG[0x28 / 4] == 0x1F01);      /* shown with kind 2 id 0x1F01 */
				check(model_plane_ok(pk, zb, sn));
				check(RB(0x6025D1D4) == 255 && RB(0x6025D1D5) == (pk >= 2 ? 255 : 0) && RB(0x6025D1D6) == (pk == 3 ? 255 : 0));
				check(RB(0x6025D1D8) == 255 && RB(0x6025D1D9) == 0 && RB(0x6025D1DA) == 255);
				if (fails) return 100 + pk * 16 + zb * 4 + sn;
			}

	/* once shown: redraw every second pass; the sensitivity applies without a re-show */
	reset_state(); set(1, 0, 0, 1); settle();
	clear_plane(9); shows = LOG[0x20 / 4];
	run_body(); regs_ok(); check(PLANE[0] != 9 && model_plane_ok(1, 0, 0));   /* counter 0xFF -> 0: draws */
	clear_plane(9);
	run_body(); regs_ok(); check(PLANE[0] == 9);                         /* counter 1: skipped */
	set(1, 0, 2, 1);
	run_body(); regs_ok(); check(PLANE[0] != 9 && model_plane_ok(1, 0, 2));   /* counter 2: draws, with the new sensitivity */
	check(LOG[0x20 / 4] == shows);                                        /* no show / hide in between */

	/* turning peaking off while zebra stays: key changes, hide, then the zebra-only plane */
	set(0, 3, 0, 1); n = 0; i = 0;
	run_body(); check(LOG[0x24 / 4] == 4 && RB(SHOWN) == 4);               /* hidden with kind 4 */
	check(settle() >= 1 && model_plane_ok(0, 3, 0));

	/* MF off: peaking not wanted even when set; zebra still is */
	reset_state(); set(2, 1, 0, 0); settle(); check(model_plane_ok(0, 1, 0));
	reset_state(); set(2, 0, 0, 0); check(settle() == -1);
	/* live-view flag 0: same */
	reset_state(); set(2, 0, 0, 1); RB(0x601F79AD) = 0; check(settle() == -1);
	/* values >= 4 mean off (4 is the first) */
	reset_state(); set(7, 9, 0, 1); check(settle() == -1);
	reset_state(); set(4, 4, 0, 1); check(settle() == -1);
	reset_state(); set(3, 4, 0, 1); check(settle() == 2 && model_plane_ok(3, 0, 0));
	reset_state(); set(4, 3, 0, 1); check(settle() == 2 && model_plane_ok(0, 3, 0));

	/* refusals: through-run off, face task holds the plane, display not LCD, gate closed */
	reset_state(); set(1, 1, 0, 1); settle();
	RW(0x6025D328) = 0; run_body(); check(RB(SHOWN) == 4);               /* hidden */
	reset_state(); set(1, 1, 0, 1); RB(0x60266769) = 0; check(settle() == -1 && LOG[0x20 / 4] == 0);
	reset_state(); set(1, 1, 0, 1); LOG[0x34 / 4] = 1; check(settle() == -1 && LOG[0x20 / 4] == 0);
	reset_state(); set(1, 1, 0, 1); LOG[0x30 / 4] = 1; check(settle() == -1 && LOG[0x20 / 4] == 0);
	reset_state(); set(1, 1, 0, 1); RW(0x6025D664) = 3; run_body(); run_body(); run_body(); check(RB(SHOWN) != 2);   /* bad index: nothing drawn */
	/* buffer choice: the displayed buffer is table[(idx + 2) mod 3] */
	for (i = 0; i < 3; i++) {
		reset_state(); set(1, 2, 1, 1);
		RW(0x6F595BE0) = FRAME; RW(0x6F595BE4) = FRAME + 0x100000; RW(0x6F595BE8) = FRAME + 0x200000;
		RW(0x6025D664) = i;
		base = FRAME + 0x100000 * ((i + 2) % 3);
		check(settle() == 2 && model_plane_ok(1, 2, 1));
	}
	return fails ? where : 0;
}
