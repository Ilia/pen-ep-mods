/* #17 film name, #41 focus meter and the compositor that shows them (features/ov with OV_WIDGETS), in the simulator and on
 * the host. The models here are written from the specs, not from the sources. Exit 0 = pass, 100 + n = check n first. */
#include "t_common.h"
#include "../features/ov/ov.h"
#include "../features/film/film.h"
#include "../features/meter/meter.h"

#define FRAME_A 0x60000000u + 0x100000u
#define TEXTS   FILM_TEXTS
#define RECS    (FILM_TEXTS + 0x2000u)

static void poke32(unsigned a, unsigned v) { RW(a) = v; }

/* ---- meter ---- */
/* every cell of the window differs from its right neighbour by dx and from the lower one by dy; the cells round it are wild */
static void frame(unsigned base, unsigned y, unsigned dx, unsigned dy)
{
	unsigned cx, cy;

	for (cy = 35; cy < 85; cy++)
		for (cx = 47; cx < 113; cx++) {
			unsigned p = base + 7680 * cy + 12 * cx, in = cx >= 48 && cx < 112 && cy >= 36 && cy < 84;

			RB(p) = in ? y : 0;
			RB(p + 5) = in ? y + dx : 255;
			RB(p + 3840) = in ? y + dy : 255;
			RB(p + 1) = RB(p + 4) = RB(p + 6) = 77;
		}
}

static void table(unsigned a, unsigned b, unsigned c, unsigned idx)
{
	poke32(FRAMES, a); poke32(FRAMES + 4, b); poke32(FRAMES + 8, c);
	RW(LV_BUF_IDX) = idx;
}

static const struct ov_rect mr = {100, 192, 120, 14, OV_METER};

static const char *rel[7] = {              /* "REL" at scale 1, written out from the glyph shapes */
	"111100" "111110" "100000", "100010" "100000" "100000", "100010" "100000" "100000", "111100" "111100" "100000",
	"101000" "100000" "100000", "100100" "100000" "100000", "100010" "111110" "111110",
};

static int bar(void)                       /* length of the drawn bar, -1 = the rect is not a well-formed meter */
{
	unsigned x, y, n = 0;

	for (x = 122; x < 218 && PLANE[199 * 320 + x] == 1; x++)
		n++;
	for (y = 0; y < 14; y++) {
		for (x = 0; x < 98; x++) {
			unsigned want = y == 0 || y == 13 || x == 0 || x == 97 || x <= n;
			if (PLANE[(192 + y) * 320 + 121 + x] != want)
				return -1;
		}
		if (PLANE[(192 + y) * 320 + 219] != 0 || PLANE[(192 + y) * 320 + 99] != 9 || PLANE[(192 + y) * 320 + 220] != 9)
			return -1;
		for (x = 0; x < 21; x++)
			if (PLANE[(192 + y) * 320 + 100 + x] != (unsigned)(y >= 3 && y <= 9 && x < 18 && rel[y - 3][x] == '1'))
				return -1;
	}
	for (x = 100; x < 220; x++)
		if (PLANE[191 * 320 + x] != 9 || PLANE[206 * 320 + x] != 9)
			return -1;
	return n;
}

static void paint(unsigned v)
{
	unsigned i;

	for (i = 0; i < 76800; i++)
		PLANE[i] = v;
}

static int sampled(void)                   /* one sampling pass and one idle pass, then draw */
{
	call0(meter_stale); call0(meter_stale);
	paint(9);
	meter_draw(&mr);
	return bar();
}

static void test_meter(void)
{
	static const unsigned d[] = {0, 1, 2, 4, 7, 8, 9, 40, 255};
	unsigned i, ref;

	/* the state the image starts with: nothing drawn yet, level 0, the first pass samples */
	frame(FRAME_A, 0, 255, 0);
	table(FRAME_A, FRAME_A, FRAME_A, 3);
	check(call0(meter_stale) == 1, 17);
	paint(9); meter_draw(&mr);
	check(bar() == 0, 18);
	table(FRAME_A, 0x60000004, 0x60000004, 1);         /* index 1 -> entry 0 */
	call0(meter_stale); meter_draw(&mr);
	check(bar() == 96, 19);
	/* rising and falling edges on a grey picture: raw 12 of the floor's 24 */
	frame(FRAME_A, 100, 4, 0); meter_reset();
	check(sampled() == 48, 51);
	frame(FRAME_A, 100, (unsigned)-4, 0); meter_reset();
	check(sampled() == 48, 52);
	RB(FRAME_A + 7680 * 60 + 12 * 80 + 5) = 97;        /* one cell less: 12287 >> 10 = 11 */
	meter_reset();
	check(sampled() == 44, 53);
	/* a reset forgets the drawn level and starts with a sampling pass */
	frame(FRAME_A, 0, 0, 0); meter_reset();
	check(sampled() == 0 && call0(meter_stale) == 0, 54);
	frame(FRAME_A, 0, 255, 0); meter_reset(); call0(meter_stale); meter_draw(&mr);
	check(bar() == 96, 55);
	frame(FRAME_A, 0, 0, 0); meter_reset(); call0(meter_stale); meter_draw(&mr);
	check(bar() == 0, 56);
	meter_reset();
	check(call0(meter_stale) == 1, 57);
	for (i = 0; i < 9; i++) {
		unsigned raw = 3072 * d[i] >> 10, r = raw < 24 ? 24 : raw;

		frame(FRAME_A, 0, d[i], 0);
		meter_reset();
		check(sampled() == (int)(raw * 96 / r), 1);
		frame(FRAME_A, 0, 0, d[i]);
		meter_reset();
		check(sampled() == (int)(raw * 96 / r), 2);
	}
	frame(FRAME_A, 200, (unsigned)-200, (unsigned)-200);   /* falling edges count the same: |-200| twice = raw 1200 */
	meter_reset();
	check(sampled() == 96, 3);
	/* the reference: 1200, then 1/32 less per sample down to the floor, while the picture stays at raw 60 */
	frame(FRAME_A, 0, 20, 0);
	for (ref = 1200, i = 0; i < 150; i++) {
		ref -= ref >> 5;
		if (ref < 60)
			ref = 60;
		check(sampled() == (int)(60 * 96 / ref), 4);
	}
	check(sampled() == 96, 5);
	frame(FRAME_A, 0, 0, 0);
	check(sampled() == 0, 6);
	/* a steady picture at its best value: drawn once, then never again */
	frame(FRAME_A, 0, 255, 0); meter_reset();
	check(sampled() == 96, 64);
	for (i = 0; i < 80; i++)
		check(call0(meter_stale) == 0, 65);
	/* every second pass samples; the level stays between; stale only while the plane shows another one */
	meter_reset();
	frame(FRAME_A, 0, 255, 255);
	check(call0(meter_stale) == 1, 7);
	regs_ok(8);
	paint(9); meter_draw(&mr);
	check(bar() == 96, 10);
	frame(FRAME_A, 0, 0, 0);
	check(call0(meter_stale) == 0, 11);
	check(call0(meter_stale) == 1, 12);
	paint(9); meter_draw(&mr);
	check(bar() == 0 && call0(meter_stale) == 0, 13);
	/* the displayed buffer is entry (index + 2) % 3; an index over 2 is never followed */
	for (i = 0; i < 3; i++) {
		unsigned e[3] = {0x60000004, 0x60000004, 0x60000004};

		e[(i + 2) % 3] = FRAME_A;
		frame(FRAME_A, 0, 255, 0);
		table(e[0], e[1], e[2], i);
		meter_reset();
		check(sampled() == 96, 14);
	}
	table(FRAME_A, FRAME_A, FRAME_A, 3);
	meter_reset();
	check(sampled() == 0, 15);
	table(FRAME_A, FRAME_A, FRAME_A, 0xFFFFFFFF);
	check(sampled() == 0, 16);
}

/* ---- film ---- */
static void name(unsigned id, unsigned n, const unsigned short *s)
{
	unsigned i, rec = RECS + 128 * (id - 58);

	poke32(TEXTS + 16 * id, rec);
	RB(rec) = n; RB(rec + 1) = n >> 8; RB(rec + 2) = 1; RB(rec + 3) = 0;
	for (i = 0; i < 40; i++) {
		RB(rec + 4 + 2 * i) = s ? s[i] : 'A' + (id + i) % 26;
		RB(rec + 5 + 2 * i) = s ? s[i] >> 8 : 0;
	}
}

static unsigned model_code(unsigned mode, unsigned pic)
{
	switch (mode & 0xFF) {
	case 69: case 70: case 71: case 72: case 73: case 74: return mode & 0xFF;
	case 3: case 4: case 5: case 6: break;
	default: return 0;
	}
	switch (pic & 0xFF) {
	case 7: return 70; case 8: return 69; case 9: return 71; case 10: return 72; case 11: return 74; case 12: return 73;
	}
	return 0;
}

static void scene(unsigned mode, unsigned pic)
{
	FK_SCRIPT(fw_get, 0xC011, mode);
	FK_SCRIPT(fw_get, 0x9481, pic);
}

static void test_film(void)
{
	static const unsigned char ids[] = {58, 61, 60, 62, 59, 63};
	static const unsigned short odd[40] = {'a', 'z', '&', '`', '{', 0x3042, 0x141, '\'', '(', ')', ',', '!', '_', '?', '~', 'Q'};
	char out[FILM_MAX + 2];
	unsigned m, p, i, bad = 0;

	fk_reset(); scene(0, 0);
	check(call0(film_stale) == 0, 59);                 /* nothing drawn at start, no look: nothing to do */
	for (m = 0; m < 256; m++)
		for (p = 0; p < 16; p++) {
			fk_reset(); scene(m, p);
			bad += call0(film_code) != model_code(m, p);
		}
	check(bad == 0, 20);
	fk_reset(); scene(0x103, 0x207);                  /* only the low byte of a setting counts */
	check(call0(film_code) == 70, 21);
	for (i = 58; i < 64; i++)
		name(i, 5, 0);
	for (i = 0; i < 6; i++) {                         /* each code reads its own text */
		check(film_name(69 + i, out) == 5 && out[0] == (char)('A' + ids[i] % 26) && out[4] == (char)('A' + (ids[i] + 4) % 26) && !out[5], 22);
	}
	for (i = 0; i < 40; i++) {
		unsigned want = i == 0 || i > 31 ? 0 : i > 15 ? 15 : i;

		name(58, i, 0);
		out[15] = out[16] = 'x';
		check(film_name(69, out) == want && out[16] == 'x' && (!want || !out[want]), 23);
	}
	name(58, 0x105, 0);
	check(film_name(69, out) == 0, 24);
	name(58, 15, odd);
	check(film_name(69, out) == 15, 25);
	for (i = 0; i < 15; i++)
		check(out[i] == "AZ&????'(),!_??"[i], 26);
	/* drawn once per look, inside its rect only, which it clears */
	{
		static const struct ov_rect r = {8, 170, 180, 14, OV_LABEL};
		unsigned x, y;

		name(58, 15, 0);
		film_draw(&r);                                  /* code 70 of the script above is on the plane */
		fk_reset(); scene(69, 0);
		paint(9); film_draw(&r);
		check(call0(film_stale) == 0, 27);
		for (y = 160; y < 200; y++)
			for (x = 0; x < 200; x++) {
				int in = x >= 8 && x < 188 && y >= 170 && y < 184;
				check(in ? PLANE[y * 320 + x] <= 1 : PLANE[y * 320 + x] == 9, 28);
			}
		check(PLANE[170 * 320 + 9] == 0 && PLANE[170 * 320 + 14] == 1, 66);      /* "G..." of text 58, not a blank */
		name(58, 3, 0);                                 /* a short name clears the rest of the rect, all 14 rows of it */
		paint(9); film_draw(&r);
		for (y = 160; y < 200; y++)
			for (x = 0; x < 200; x++) {
				int in = x >= 8 && x < 188 && y >= 170 && y < 184;
				unsigned v = PLANE[y * 320 + x];
				check(!in ? v == 9 : x >= 8 + 36 ? v == 0 : v <= 1, 67);
			}
		film_reset();
		check(call0(film_stale) == 1, 29);
		fk_reset(); scene(0, 0);
		check(call0(film_stale) == 0, 58);
	}
}

/* ---- the compositor with both widgets ---- */
static void env(unsigned mf, unsigned pk, unsigned meter, unsigned film, unsigned mode, unsigned shown)
{
	fk_reset();
	RW(MOV_TIMEOUT) = 60; RB(TAKEFCS_LV) = 1; RB(TAKEFCS_MF) = mf; RB(FACE_OWNER) = 1; RB(SHOWN_KIND) = shown;
	FK_SCRIPT(fw_get, PRM_PEAKING, pk);
	FK_SCRIPT(fw_get, PRM_ZEBRA, 0);
	FK_SCRIPT(fw_info, 7041, meter);
	FK_SCRIPT(fw_info, 7042, film);
	scene(mode, 1);
}

static unsigned lit(const struct ov_rect *r)       /* pixels drawn in a rect */
{
	unsigned x, y, n = 0;

	for (y = r->y; y < (unsigned)r->y + r->h; y++)
		for (x = r->x; x < (unsigned)r->x + r->w; x++)
			n += PLANE[y * 320 + x] == 1;
	return n;
}

static void test_compositor(void)
{
	unsigned mf, a, b, k, i;
	static const unsigned vals[] = {0, 1, 2, 0xFFFFFFFF};

	for (mf = 0; mf < 3; mf++)
		for (a = 0; a < 4; a++)
			for (b = 0; b < 4; b++)
				for (k = 0; k < 2; k++) {
					env(mf, 0, vals[a], vals[b], k ? 71 : 3, 0);
					check(call0(ov_effective) == (unsigned)((mf == 1 && a == 1 ? OV_METER : 0) | (b == 1 && k ? OV_LABEL : 0)), 30);
				}
	ov_set(OV_LABEL | OV_PROBE | OV_BATT, 1);          /* old toggle bits say nothing here: the rows do */
	env(1, 0, 0, 0, 71, 0);
	check(call0(ov_effective) == 0, 60);
	ov_set(0xFF, 0);
	ov_set(OV_CLEAN, 1);
	env(1, 1, 1, 1, 71, 0);
	check(call0(ov_effective) == 0, 31);
	ov_set(OV_CLEAN, 0);
	table(FRAME_A, FRAME_A, FRAME_A, 0);
	frame(FRAME_A, 0, 255, 0);
	for (i = 58; i < 64; i++)
		name(i, 15, 0);

	env(0, 0, 0, 0, 71, 0);                            /* everything off: the plane is never touched */
	check(call0(ov_tick) == 1 && FK_COUNT(fw_plane_show) == 0 && FK_COUNT(fw_plane_clear) == 0, 32);
	paint(0);                                          /* one row on: the other widget is not drawn */
	env(1, 0, 0, 1, 71, 0);
	call0(ov_tick);
	check(lit(&ov_layout[0]) > 100 && lit(&ov_layout[2]) == 0, 61);
	env(0, 0, 0, 0, 71, 2); call0(ov_tick);
	paint(0);
	env(1, 0, 1, 0, 71, 0);
	call0(ov_tick);
	check(lit(&ov_layout[0]) == 0 && lit(&ov_layout[2]) > 1000, 62);
	env(0, 0, 0, 0, 71, 2); call0(ov_tick);
	paint(0);
	env(1, 0, 1, 1, 71, 0);                            /* both on: one clear, one show */
	check(call0(ov_tick) == 1 && FK_COUNT(fw_plane_clear) == 1 && FK_COUNT(fw_plane_show) == 1, 33);
	regs_ok(34);
	check(lit(&ov_layout[0]) > 100 && lit(&ov_layout[2]) > 1000, 36);
	env(1, 0, 1, 1, 71, 2);                            /* steady: nothing drawn */
	for (i = 0; i < 4; i++)
		call0(ov_tick);
	check(FK_COUNT(fw_plane_clear) == 0 && FK_COUNT(fw_plane_show) == 0, 37);
	paint(5);                                          /* unchanged values are not drawn again */
	call0(ov_tick); call0(ov_tick);
	check(lit(&ov_layout[0]) == 0 && lit(&ov_layout[2]) == 0, 63);
	frame(FRAME_A, 0, 0, 0);                           /* the bar falls without a clear or a second show */
	call0(ov_tick); call0(ov_tick);
	check(FK_COUNT(fw_plane_clear) == 0 && FK_COUNT(fw_plane_show) == 0 && lit(&ov_layout[2]) < 300, 38);
	{                                                  /* another look: only the name's rect changes */
		unsigned before = lit(&ov_layout[2]);

		name(62, 1, 0);
		env(1, 0, 1, 1, 72, 2);
		call0(ov_tick);
		check(FK_COUNT(fw_plane_clear) == 0 && lit(&ov_layout[0]) < 100 && lit(&ov_layout[0]) > 0 && lit(&ov_layout[2]) == before, 39);
	}
	env(1, 0, 1, 1, 3, 2);                             /* stock Picture Mode: the name goes, the meter stays */
	paint(0);
	call0(ov_tick);
	check(FK_COUNT(fw_plane_clear) == 1 && lit(&ov_layout[0]) == 0 && lit(&ov_layout[2]) > 200, 40);
	env(0, 0, 1, 1, 3, 2);                             /* AF: nothing left, hidden */
	check(call0(ov_tick) == 1 && FK_COUNT(fw_plane_show) == 1 && FK_D0(fw_plane_show) == 4, 41);
	env(1, 2, 1, 1, 71, 0);                            /* peaking wanted: sa_body owns the plane, both widgets over its marks */
	check(call0(ov_tick) == 0, 42);
	RB(SHOWN_KIND) = 2;
	paint(2);
	call0(ov_post);
	regs_ok(43);
	check(lit(&ov_layout[0]) > 100 && lit(&ov_layout[2]) > 200 && PLANE[0] == 2 && PLANE[180 * 320 + 200] == 2, 45);
	paint(2);                                          /* sa_body draws the plane again: stamped again, changed or not */
	call0(ov_post);
	check(lit(&ov_layout[0]) > 100 && lit(&ov_layout[2]) > 200, 46);
	check(ov_layout[0].y + ov_layout[0].h < ov_layout[2].y && ov_layout[2].y + ov_layout[2].h < 211 && ov_layout[0].x + ov_layout[0].w < 279 &&
	      ov_layout[0].y > 160, 47);                       /* apart, above stock's bottom row, left of its right column, below the AF zone */
}

#ifdef OV_ALWAYS_ON
static void test_always_on(void)                   /* the trial: no row is read, MF and an active look still decide */
{
	unsigned mf, k;

	for (mf = 0; mf < 3; mf++)
		for (k = 0; k < 2; k++) {
			env(mf, 0, 0, 0, k ? 71 : 3, 0);
			check(call0(ov_effective) == (unsigned)((mf == 1 ? OV_METER : 0) | (k ? OV_LABEL : 0)) && FK_COUNT(fw_info) == 0, 50);
		}
}
#endif

int main(void)
{
#ifdef OV_ALWAYS_ON
	test_always_on();
	return fails;
#endif
	test_meter();
	test_film();
	test_compositor();
	return fails;
}
