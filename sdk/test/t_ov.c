/* #49 compositor scenarios, in the simulator (the real thunks against the generated fakes) and on the host (-DHOST, gcov).
 * Every behaviour of features/ov/ov.c has a scenario here: the effective state (exhaustive against a model written from
 * spec section 3.1), ov_set, the layout table, every refusal, the widgets-only path, the marks path, ov_post, the palette.
 * Exit code 0 = pass, 100 + n = check n failed first. */
#include "t_common.h"
#include "ov.h"

/* "2.6" at scale 2 from (8,108): three cells of 6 columns (5 + 1 gap), 7 rows, written out from the glyph shapes */
static const char *art[7] = {
	"011100" "000000" "001100",
	"100010" "000000" "010000",
	"000010" "000000" "100000",
	"000100" "000000" "111100",
	"001000" "000000" "100010",
	"010000" "011000" "100010",
	"111110" "011000" "011100",
};

/* ---- the model of section 3.1 / 3.2, independent of ov.c ---- */
static unsigned model_effective(unsigned user, unsigned pk, unsigned zb, unsigned mf, unsigned lv)
{
	unsigned m = user & 0xFC;

	if (m & 0x80)
		return 0;
	if ((pk & 0xFF) >= 1 && (pk & 0xFF) <= 3 && mf == 1 && lv == 1)
		m |= 1;
	if ((zb & 0xFF) >= 1 && (zb & 0xFF) <= 3)
		m |= 2;
	return m;
}

/* the pixel the widgets of `mask` leave at (x, y) over a cleared plane: text 1, outline of a layout rect PAL_OUTLINE, else 0 */
static unsigned model_px(unsigned x, unsigned y, unsigned mask)
{
	unsigned i;

	if ((mask & OV_LABEL) && x >= 8 && x < 8 + 36 && y >= 108 && y < 108 + 14) {
		unsigned col = (x - 8) / 2, row = (y - 108) / 2;
		if (col < 18 && art[row][col] == '1')
			return 1;
	}
	if (mask & OV_PROBE)
		for (i = 0; i < OV_NRECT; i++) {
			const struct ov_rect *r = &ov_layout[i];
			int inside_outer = x + 1 >= r->x && x <= (unsigned)r->x + r->w && y + 1 >= r->y && y <= (unsigned)r->y + r->h;
			int inside_rect = x >= r->x && x < (unsigned)r->x + r->w && y >= r->y && y < (unsigned)r->y + r->h;
			if (inside_outer && !inside_rect)
				return PAL_OUTLINE;
		}
	return 0;
}

static unsigned marks_bg(unsigned x, unsigned y)          /* what sa_body left: peaking and zebra in a pattern */
{
	return (x / 3 + y / 5) % 3 == 0 ? PAL_PEAK : (x / 3 + y / 5) % 3 == 1 ? PAL_ZEBRA : 0;
}

static void plane_fill(int marks)
{
	unsigned x, y;

	for (y = 0; y < PLANE_H; y++)
		for (x = 0; x < PLANE_W; x++)
			PLANE[y * PLANE_PITCH + x] = marks ? marks_bg(x, y) : 0;
}

/* the plane equals bg (+ widgets of `mask`): every pixel in a 3-pixel band round each rect, a sparse grid elsewhere */
static int plane_is(unsigned mask, int marks)
{
	unsigned i, x, y, bad = 0;

	for (i = 0; i < OV_NRECT; i++) {
		const struct ov_rect *r = &ov_layout[i];
		for (y = r->y - 3; y < (unsigned)r->y + r->h + 3u; y++)
			for (x = r->x - 3; x < (unsigned)r->x + r->w + 3u; x++) {
				unsigned want = model_px(x, y, mask);
				if (!want && marks)
					want = marks_bg(x, y);
				bad += PLANE[y * PLANE_PITCH + x] != want;
			}
	}
	for (y = 0; y < PLANE_H; y += 3)
		for (x = (y / 3) % 7; x < PLANE_W; x += 7) {
			unsigned want = model_px(x, y, mask);
			if (!want && marks)
				want = marks_bg(x, y);
			bad += PLANE[y * PLANE_PITCH + x] != want;
		}
	return bad == 0;
}

/* one scene: contexts and settings the stock cells and getters show (the fakes are scripted by parameter) */
static void env(unsigned lv, unsigned mf, unsigned face, unsigned shown, unsigned pk, unsigned zb, unsigned gate, unsigned lcd)
{
	fk_reset();
	RW(MOV_TIMEOUT) = lv ? LV_THROUGH : 0xFFFFFFFF;
	RB(TAKEFCS_LV) = lv;
	RB(TAKEFCS_MF) = mf;
	RB(FACE_OWNER) = face;
	RB(SHOWN_KIND) = shown;
	FK_SCRIPT(fw_get, PRM_PEAKING, pk);
	FK_SCRIPT(fw_get, PRM_ZEBRA, zb);
	FK_RETV(fw_plane_gate) = gate;
	FK_RETV(fw_display_lcd) = lcd;
}

static void pal_scribble(void)                            /* palette RAM with a pattern no code writes */
{
	unsigned i;

	for (i = 0; i < 40; i++)
		RB(PALETTE + i) = 0xEE;
}

static int pal_is(unsigned n, unsigned r, unsigned g, unsigned b)
{
	return RB(PALETTE + 4 * n) == r && RB(PALETTE + 4 * n + 1) == g && RB(PALETTE + 4 * n + 2) == b;
}

static int pal_untouched(void)
{
	unsigned i, ok = 1;

	for (i = 0; i < 40; i++)
		ok &= RB(PALETTE + i) == 0xEE;
	return ok;
}

/* a refused pass leaves a known state: owned cleared, the plane hidden if it was shown */
static void forget(void)
{
	env(0, 0, 1, 0, 0, 0, 0, 0);
	call0(ov_tick);
}

static void test_effective(void)
{
	static const unsigned pks[] = {0, 1, 2, 3}, zbs[] = {0, 1, 2, 3};
	unsigned u, p, z, bad = 0, saved = ov_user;

	for (u = 0; u < 256; u++)
		for (p = 0; p < 4; p++)
			for (z = 0; z < 4; z++) {
				env(1, 1, 1, 0, pks[p], zbs[z], 0, 0);
				ov_user = u;
				bad += call0(ov_effective) != model_effective(u, pks[p], zbs[z], 1, 1);
			}
	check(bad == 0, 1);
	/* out-of-range setting values: only the low byte counts (sa.S extbu), 4..255 and 0 are off */
	{
		static const unsigned vals[] = {4, 7, 255, 256, 257, 258, 259, 260, 0x301};
		unsigned i, j;

		ov_user = 0;
		for (i = 0; i < 9; i++)
			for (j = 0; j < 9; j++) {
				env(1, 1, 1, 0, vals[i], vals[j], 0, 0);
				bad += call0(ov_effective) != model_effective(0, vals[i], vals[j], 1, 1);
			}
		check(bad == 0, 2);
	}
	/* MF and the live-view flag each gate PEAK (and nothing else) */
	{
		unsigned mf, lv;

		for (mf = 0; mf < 3; mf++)
			for (lv = 0; lv < 3; lv++)
				for (p = 0; p < 4; p++)
					for (z = 0; z < 4; z++) {
						env(1, mf, 1, 0, p, z, 0, 0);
						RB(TAKEFCS_LV) = lv;
						ov_user = 0x14;
						bad += call0(ov_effective) != model_effective(0x14, p, z, mf, lv);
					}
		check(bad == 0, 3);
	}
	regs_ok(4);
	ov_user = saved;
}

static void test_set(void)
{
	unsigned bit, saved = ov_user;

	ov_user = 0;
	for (bit = 0; bit < 8; bit++) {
		ov_set(1u << bit, 1);
		check(ov_user == ((bit < 2) ? 0 : 1u << bit), 6);          /* bits 0 and 1 are the settings', never stored */
		ov_set(1u << bit, 0);
		check(ov_user == 0, 7);
	}
	ov_set(0xFF, 1);
	check(ov_user == 0xFC, 8);
	ov_set(OV_LABEL | OV_PROBE, 0);
	check(ov_user == (0xFC & ~(OV_LABEL | OV_PROBE)), 9);
	ov_set(0, 1);
	check(ov_user == (0xFC & ~(OV_LABEL | OV_PROBE)), 10);
	ov_user = saved;
	check(ov_user == OV_DEFAULT, 11);                              /* the baked-in default is what the image starts with */
}

static void test_layout(void)
{
	unsigned i, j;

	check(ov_layout[0].x == 8 && ov_layout[0].y == 108 && ov_layout[0].w == 36 && ov_layout[0].h == 14 &&
	      ov_layout[0].bit == OV_LABEL, 12);
	check(ov_layout[1].x == 256 && ov_layout[1].y == 8 && ov_layout[1].w == 56 && ov_layout[1].h == 14 &&
	      ov_layout[1].bit == OV_BATT, 13);
	check(ov_layout[2].x == 100 && ov_layout[2].y == 216 && ov_layout[2].w == 120 && ov_layout[2].h == 14 &&
	      ov_layout[2].bit == OV_METER, 14);
	for (i = 0; i < OV_NRECT; i++) {
		const struct ov_rect *a = &ov_layout[i];
		check(a->x >= 1 && a->y >= 1 && a->x + a->w + 1 <= PLANE_W && a->y + a->h + 1 <= PLANE_H, 15);   /* inside, outline too */
		check(!(a->x < 220 && a->x + a->w > 100 && a->y < 160 && a->y + a->h > 80), 16);                  /* off the AF zone */
		for (j = i + 1; j < OV_NRECT; j++) {
			const struct ov_rect *b = &ov_layout[j];
			check(a->x + a->w + 2 <= b->x || b->x + b->w + 2 <= a->x || a->y + a->h + 2 <= b->y || b->y + b->h + 2 <= a->y, 17);
		}
	}
}

/* every condition of the safe context, one at a time: the pass hides (only a shown plane, only if the face task is not the
 * owner), returns 1, and forgets what was drawn */
static void test_refusals(void)
{
	unsigned c, shown, face;

	for (c = 0; c < 5; c++)
		for (shown = 0; shown < 3; shown += 2)
			for (face = 0; face < 2; face++) {
				env(1, 0, 1, shown, 0, 0, 0, 0);
				RB(FACE_OWNER) = face;
				switch (c) {
				case 0: RW(MOV_TIMEOUT) = LV_THROUGH - 1; break;
				case 1: RW(MOV_TIMEOUT) = 0xFFFFFFFF; break;
				case 2: RB(FACE_OWNER) = 0; break;
				case 3: RB(TAKEFCS_LV) = 0; break;
				case 4: FK_RETV(fw_display_lcd) = 1; break;
				}
				{
					int hide = shown == 2 && RB(FACE_OWNER) != 0;
					check(call0(ov_tick) == 1, 18);
					regs_ok(19);
					check(FK_COUNT(fw_plane_show) == (unsigned)hide, 21);
					if (hide)
						check(FK_D0(fw_plane_show) == 4 && FK_D1(fw_plane_show) == 0, 22);
					check(FK_COUNT(fw_plane_clear) == 0 && FK_COUNT(fw_plane_gate) == 0, 23);
					check(FK_COUNT(fw_get) == 0, 24);                           /* no setting read before the context is safe */
				}
			}
	/* the gate refuses with everything else fine, and only a drawable mask asks it */
	ov_user = OV_LABEL | OV_PROBE;
	env(1, 0, 1, 0, 0, 0, 1, 0);
	check(call0(ov_tick) == 1 && FK_COUNT(fw_plane_gate) == 1 && FK_COUNT(fw_plane_clear) == 0 && FK_COUNT(fw_plane_show) == 0, 25);
	env(1, 0, 1, 2, 0, 0, 1, 0);
	check(call0(ov_tick) == 1 && FK_COUNT(fw_plane_show) == 1 && FK_D0(fw_plane_show) == 4, 26);   /* shown: hidden */
#ifdef PLANE_GUARD_A                                          /* E-P2: a show would be dropped while either guard is 1 */
	for (c = 0; c < 2; c++) {
		env(1, 0, 1, 0, 0, 0, 0, 0);
		RB(c ? PLANE_GUARD_B : PLANE_GUARD_A) = 1;
		check(call0(ov_tick) == 1 && FK_COUNT(fw_plane_clear) == 0 && FK_COUNT(fw_plane_show) == 0, 82);
		RB(PLANE_GUARD_A) = RB(PLANE_GUARD_B) = 0;
	}
#endif
}

static void test_widgets(void)
{
	unsigned i;

	ov_user = OV_LABEL | OV_PROBE;
	forget();
	plane_fill(0);
	pal_scribble();
	env(1, 0, 1, 0, 0, 0, 0, 0);                                  /* first pass: palette, clear, widgets, show */
	check(call0(ov_tick) == 1, 27);
	regs_ok(28);
	check(FK_COUNT(fw_plane_clear) == 1 && FK_D0(fw_plane_clear) == PLANE_ID && FK_A1(fw_plane_clear) == 1, 30);
	check(FK_COUNT(fw_plane_show) == 1 && FK_D0(fw_plane_show) == 2 && FK_D1(fw_plane_show) == PLANE_ID, 31);
	check(FK_COUNT(fw_plane_gate) == 1, 32);
	check(plane_is(OV_LABEL | OV_PROBE, 0), 33);
#ifdef SDK_BODY_E068
	check(pal_is(1, 255, 255, 255) && pal_is(2, 255, 0, 0) && pal_is(3, 255, 0, 255) && pal_is(4, 16, 16, 16) &&
	      pal_is(5, 255, 32, 32) && pal_is(6, 32, 224, 32) && pal_is(7, 255, 224, 32), 34);
	check(RB(PALETTE) == 0xEE && RB(PALETTE + 3) == 0xEE && RB(PALETTE + 7) == 0xEE && RB(PALETTE + 31) == 0xEE, 35);   /* only the entries, not the pads */
#else                                                         /* E-P2: 1-3 are stock's white and face-frame colours */
	check(pal_is(4, 255, 0, 0) && pal_is(5, 16, 16, 16) && pal_is(6, 255, 0, 255) && pal_is(7, 0, 0, 0), 34);
	for (i = 0; i < 16; i++)
		check(RB(PALETTE + i) == 0xEE, 35);
	check(RB(PALETTE + 19) == 0xEE && RB(PALETTE + 31) == 0xEE, 35);
#endif
	check(RB(PALETTE + 32) == 0xEE, 36);                          /* nothing past entry 7 */
	RB(SHOWN_KIND) = 2;                                           /* steady state: nothing to do */
	pal_scribble();
	check(call0(ov_tick) == 1 && FK_COUNT(fw_plane_clear) == 1 && FK_COUNT(fw_plane_show) == 1 && pal_untouched(), 37);
	ov_set(OV_PROBE, 0);                                          /* the widgets changed: redraw, no palette (still shown) */
	plane_fill(1);
	check(call0(ov_tick) == 1 && FK_COUNT(fw_plane_clear) == 2 && FK_COUNT(fw_plane_show) == 2 && pal_untouched(), 38);
	plane_fill(0);
	call0(ov_post);                                               /* (post is for the marks path; here it stamps the widgets too) */
	check(plane_is(OV_LABEL, 0), 39);
	RB(SHOWN_KIND) = 0;                                           /* our plane was hidden elsewhere: redraw with the palette */
	check(call0(ov_tick) == 1 && FK_COUNT(fw_plane_clear) == 3 && FK_COUNT(fw_plane_show) == 3 && !pal_untouched(), 40);
	ov_set(OV_LABEL | OV_PROBE, 1);
	/* someone else's plane (shown, not ours): hidden first, drawn on the next pass */
	forget();
	env(1, 0, 1, 2, 0, 0, 0, 0);
	check(call0(ov_tick) == 1 && FK_COUNT(fw_plane_show) == 1 && FK_D0(fw_plane_show) == 4 && FK_COUNT(fw_plane_clear) == 0, 41);
	RB(SHOWN_KIND) = 4;
	check(call0(ov_tick) == 1 && FK_COUNT(fw_plane_clear) == 1 && FK_COUNT(fw_plane_show) == 2 && FK_D0(fw_plane_show) == 2, 42);
	/* nothing drawable (no bits, BATT / METER which are not built, CLEAN): hidden, never drawn, even with PEAKING in AF */
	for (i = 0; i < 4; i++) {
		static const unsigned users[] = {0, OV_BATT, OV_METER | OV_BATT, OV_CLEAN | OV_LABEL | OV_PROBE};
		ov_user = users[i];
		env(1, 0, 1, 2, 0, 0, 0, 0);
		check(call0(ov_tick) == 1 && FK_COUNT(fw_plane_clear) == 0 && FK_COUNT(fw_plane_show) == 1 && FK_D0(fw_plane_show) == 4, 43);
		check(FK_COUNT(fw_plane_gate) == 0, 44);                   /* the gate is only asked when something is to be drawn */
	}
	ov_user = OV_LABEL | OV_PROBE;
	for (i = 0; i < 3; i++) {                                     /* LABEL alone, PROBE alone */
		static const unsigned users[] = {OV_LABEL, OV_PROBE, OV_LABEL | OV_BATT};
		static const unsigned drawn[] = {OV_LABEL, OV_PROBE, OV_LABEL};
		ov_user = users[i];
		forget();
		plane_fill(0);
		env(1, 0, 1, 0, 0, 0, 0, 0);
		check(call0(ov_tick) == 1 && plane_is(drawn[i], 0), 45);
	}
	/* the marks bits CLEAN: PEAKING in MF would want marks, CLEAN hides everything */
	ov_user = OV_CLEAN | OV_LABEL;
	env(1, 1, 1, 2, 2, 2, 0, 0);
	check(call0(ov_tick) == 1 && FK_COUNT(fw_plane_show) == 1 && FK_D0(fw_plane_show) == 4, 46);
	ov_user = OV_LABEL | OV_PROBE;
}

static void test_marks(void)
{
	unsigned pk;

	ov_user = OV_LABEL | OV_PROBE;
	/* PEAKING in MF live view: marks wanted: sa_body owns the plane; palette 2 follows the colour (when not shown) */
	for (pk = 0; pk < 6; pk++) {
		static const unsigned g[] = {0, 0, 255, 255, 0, 0}, b[] = {0, 0, 0, 255, 0, 0};
		forget();
		pal_scribble();
		env(1, pk >= 1 && pk <= 3, 1, 0, pk, pk == 0 ? 2 : 0, 0, 0);          /* pk 1..3 in MF; pk 0 and 4, 5: zebra only / off */
		check(call0(ov_tick) == (pk == 4 || pk == 5 ? 1u : 0u), 47);
		if (pk == 4 || pk == 5)
			continue;
		regs_ok(48);
		check(FK_COUNT(fw_plane_clear) == 0 && FK_COUNT(fw_plane_show) == 0 && FK_COUNT(fw_plane_gate) == 0, 50);
		check((PAL_FIRST > 1 || pal_is(1, 255, 255, 255)) && pal_is(PAL_PEAK, 255, g[pk], b[pk]) && pal_is(PAL_ZEBRA, 255, 0, 255), 51);
		check(ov_last == ((pk ? OV_PEAK : OV_ZEBRA) | OV_LABEL | OV_PROBE), 52);
	}
	/* AF with only a PEAKING colour: no marks (they are MF-only): the widgets path, whatever the colour, palette 2 follows */
	forget();
	pal_scribble();
	env(1, 0, 1, 0, 2, 0, 0, 0);
	check(call0(ov_tick) == 1 && FK_COUNT(fw_plane_show) == 1 && pal_is(PAL_PEAK, 255, 255, 0), 53);
	/* pk 0x102 counts as 2; 4 and up keep the fixed default red */
	forget();
	env(1, 0, 1, 0, 0x103, 0, 0, 0);
	pal_scribble();
	call0(ov_tick);
	check(pal_is(PAL_PEAK, 255, 255, 255), 54);
	forget();
	env(1, 0, 1, 0, 4, 0, 0, 0);
	pal_scribble();
	call0(ov_tick);
	check(pal_is(PAL_PEAK, 255, 0, 0), 55);
	/* zebra alone, plane already shown (by sa_body): no palette, no draw */
	forget();
	pal_scribble();
	env(1, 0, 1, 2, 0, 3, 0, 0);
	check(call0(ov_tick) == 0 && pal_untouched() && FK_COUNT(fw_plane_show) == 0, 56);
	/* our widgets are on the plane when marks are wanted: they go first (hide, owned cleared); the next pass hands over */
	forget();
	env(1, 0, 1, 0, 0, 0, 0, 0);
	call0(ov_tick);                                                /* widgets drawn, owned */
	env(1, 0, 1, 2, 0, 2, 0, 0);
	check(call0(ov_tick) == 1 && FK_COUNT(fw_plane_show) == 1 && FK_D0(fw_plane_show) == 4, 57);
	RB(SHOWN_KIND) = 4;
	check(call0(ov_tick) == 0 && FK_COUNT(fw_plane_show) == 1, 58);
	/* CLEAN with marks wanted: the compositor owns the pass (hide), sa_body does not run */
	ov_user = OV_CLEAN;
	env(1, 1, 1, 2, 1, 2, 0, 0);
	check(call0(ov_tick) == 1 && FK_COUNT(fw_plane_show) == 1 && ov_last == 0, 59);
	ov_user = OV_LABEL | OV_PROBE;
}

static void test_post(void)
{
	/* after sa_body: the widgets of the last effective mask over its marks; only on a shown plane the face task does not hold */
	ov_user = OV_LABEL | OV_PROBE;
	forget();
	env(1, 1, 1, 0, 1, 0, 0, 0);
	call0(ov_tick);                                                /* marks wanted: ov_last = PEAK | LABEL | PROBE */
	env(1, 1, 1, 2, 1, 0, 0, 0);
	plane_fill(1);
	call0(ov_post);
	regs_ok(60);
	check(plane_is(OV_LABEL | OV_PROBE, 1), 62);
	RB(SHOWN_KIND) = 4;                                            /* hidden by sa_body: untouched */
	plane_fill(1);
	call0(ov_post);
	check(plane_is(0, 1), 63);
	env(1, 1, 0, 2, 1, 0, 0, 0);                                   /* the face task holds the plane: untouched */
	plane_fill(1);
	call0(ov_post);
	check(plane_is(0, 1), 64);
	ov_user = 0;                                                   /* only marks: nothing to stamp */
	env(1, 1, 1, 0, 1, 0, 0, 0);
	call0(ov_tick);
	env(1, 1, 1, 2, 1, 0, 0, 0);
	plane_fill(1);
	call0(ov_post);
	check(plane_is(0, 1), 65);
	ov_user = OV_LABEL;                                            /* LABEL only: no outline */
	env(1, 1, 1, 0, 1, 0, 0, 0);
	call0(ov_tick);
	env(1, 1, 1, 2, 1, 0, 0, 0);
	plane_fill(1);
	call0(ov_post);
	check(plane_is(OV_LABEL, 1), 66);
	ov_user = OV_LABEL | OV_PROBE;
}

#ifndef HOST
/* the chain and the start-up in this image: SD body, owner, peaking only when the owner says 0, post after peaking */
static void test_chain(void)
{
	forget();
	ov_user = OV_LABEL;
	env(1, 0, 1, 0, 0, 0, 0, 0);
	LOGW[0x40 / 4] = LOGW[0x44 / 4] = LOGW[0x80 / 4] = 0;
	plane_fill(0);
	run_lv();
	regs_ok(67);
	check(LOGW[0x40 / 4] == 1 && LOGW[0x44 / 4] == 0 && FK_COUNT(fw_plane_show) == 1, 69);    /* the compositor owned the pass */
	check(LOGW[0x110 / 4] == LV_REPLAYED, 70);
	forget();
	env(1, 1, 1, 0, 2, 0, 0, 0);
	plane_fill(1);
	run_lv();
	regs_ok(71);
	check(LOGW[0x40 / 4] == 2 && LOGW[0x44 / 4] == 1 && LOGW[0x50 / 4] < LOGW[0x54 / 4], 73);  /* marks: SD, then peaking */
	check(FK_COUNT(fw_plane_show) == 0, 74);                       /* the compositor drew nothing itself ... */
	RB(SHOWN_KIND) = 2;
	plane_fill(1);
	run_lv();
	check(plane_is(OV_LABEL, 1), 75);                              /* ... but post stamped the label over the marks */
	ov_user = OV_LABEL | OV_PROBE;
	LOGW[0x58 / 4] = 0;
	RB(VERSION_DIGIT) = 0;
	run_start();
	check(RB(VERSION_DIGIT) == PASS_DIGIT && LOGW[0x58 / 4] == 1, 76);
	regs_ok(77);
}
#endif

/* the image starts with nothing of ours on the plane: a shown plane is someone else's and is hidden, not drawn over */
static void test_initial(void)
{
	check(ov_last == 0, 78);
	env(1, 0, 1, 2, 0, 0, 0, 0);
	check(call0(ov_tick) == 1 && FK_COUNT(fw_plane_show) == 1 && FK_D0(fw_plane_show) == 4 && FK_COUNT(fw_plane_clear) == 0, 79);
}

/* rt/text.c: a character the font lacks is skipped but takes its cell, the scale multiplies dots, the colour is the index */
static void test_text(void)
{
	static const char *g2[7] = {"011100", "100010", "000010", "000100", "001000", "010000", "111110"};   /* the glyph "2" */
	unsigned x, y, bad = 0;

	plane_fill(0);
	sdk_text(20, 30, 3, 5, "?2");
	for (y = 28; y < 54; y++)
		for (x = 18; x < 60; x++) {
			unsigned want = 0;
			if (x >= 38 && x < 38 + 15 && y >= 30 && y < 30 + 21)
				want = g2[(y - 30) / 3][(x - 38) / 3] == '1' ? 5 : 0;
			bad += PLANE[y * PLANE_PITCH + x] != want;
		}
	check(bad == 0, 80);
	plane_fill(0);
	sdk_text(0, 0, 1, 1, "a");
	check(plane_is(0, 0), 81);
}

/* sdk_text_solid: every pixel of the 6 x 7 cells is written (dots 1, background and the gap column 0), a missing character is a
 * blank cell, nothing outside the cells changes, and the column after the text comes back. The plane starts at 9 to see both */
static void test_text_solid(void)
{
	static const char *g2[7] = {"011100", "100010", "000010", "000100", "001000", "010000", "111110"};   /* the glyph "2" */
	unsigned x, y, bad = 0;

	for (y = 0; y < 80; y++)
		for (x = 0; x < 100; x++)
			PLANE[y * PLANE_PITCH + x] = 9;
	check(sdk_text_solid(20, 30, 3, "?22") == 20 + 3 * 18, 86);
	for (y = 26; y < 58; y++)
		for (x = 14; x < 82; x++) {
			unsigned want = 9;
			if (x >= 20 && x < 74 && y >= 30 && y < 51)
				want = x < 38 ? 0 : g2[(y - 30) / 3][(x - 38) / 3 % 6] == '1';
			bad += PLANE[y * PLANE_PITCH + x] != want;
		}
	check(bad == 0, 87);
	plane_fill(0);
}

int main(void)
{
	test_initial();
	test_text();
	test_text_solid();
	test_layout();
	test_set();
	test_effective();
	test_refusals();
	test_widgets();
	test_marks();
	test_post();
#ifndef HOST
	test_chain();
#endif
	return fails;
}
