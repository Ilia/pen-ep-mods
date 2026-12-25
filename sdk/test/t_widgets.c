/* #17 film name, #41 focus meter, #42 battery percentage and the compositor that shows them (features/ov with OV_WIDGETS), in the simulator and on
 * the host. The models here are written from the specs, not from the sources. Exit 0 = pass, 100 + n = check n first. */
#include "t_common.h"
#include "../features/ov/ov.h"
#include "../features/film/film.h"
#include "../features/meter/meter.h"
#include "../features/batt/pct.h"
#ifdef OV_DIAG_ROW
#include "../features/batt/diag.h"
#endif

extern volatile unsigned short batt_raw;            /* the capture stub's cells (pct.c) */
extern volatile unsigned char batt_seq;

#define FRAME_A 0x60000000u + 0x100000u
#define TEXTS   FILM_TEXTS
#define RECS    (FILM_TEXTS + 0x2000u)

static void poke32(unsigned a, unsigned v) { RW(a) = v; }

/* ---- the camera's fonts, as rt/osd.c finds them (fake ones: patterned glyphs, written with the camera's run coding) ---- */
#define GLYPHS (OSD_FONTS + 0x1000u)
static unsigned glyph_at;

static unsigned cell_w(unsigned f, unsigned ch) { return f == 9 ? 12 - ch % 3 : ch == 'M' ? 20 : ch % 3 == 0 ? 16 : 12; }   /* cropped to 12 */
static unsigned cell_h(unsigned f, unsigned ch) { return f == 9 ? 12 : ch == 'Q' ? 14 : 20; }

/* value 0..3 of pixel (row, col) of the glyph of ch in font f: runs of up to 4; the first and last column are fill, so runs
 * cross from one row into the next; 2 is never drawn. In font 9 every fourth glyph starts two columns in (as the real I) */
static unsigned gpix(unsigned f, unsigned ch, unsigned row, unsigned col)
{
	unsigned k = (row * 7 + col * 3 + ch + f) % 11, lead = f == 9 && ch % 4 == 1 ? 2 : 0;

	if (col < lead)
		return 0;
	if (col == lead || col == cell_w(f, ch) - 1)
		return 3;

	return k < 4 ? 3 : k < 6 ? 1 : k == 6 ? 2 : 0;
}

static int in_table(unsigned f, unsigned ch)       /* a glyph of its own in the table: not ? _ } % (no live-view font has '%'); font 9 no lower case */
{
	if (ch == '?' || ch == '_' || ch == '}' || ch == '%')
		return 0;
	return f != 9 || !(ch >= 'a' && ch <= 'z');
}

static int covered(unsigned f, unsigned ch)        /* drawn: in the table, and printable but not '`' (the camera's rule) */
{
	return ch > 0x20 && ch < 0x7F && ch != '`' && in_table(f, ch);
}

static unsigned put_glyph(unsigned f, unsigned ch, unsigned w, unsigned h, int blank)
{
	unsigned a = glyph_at, k = 0, pos = 0;

	RB(a) = (h - 1) & 255; RB(a + 1) = ((w - 1) & 15) << 4 | (h - 1) >> 8; RB(a + 2) = (w - 1) >> 4; RB(a + 3) = 1;
	while (pos < w * h) {
		unsigned v = blank ? 0 : gpix(f, ch, pos / w, pos % w), n = 1, nib;

		while (n < 4 && pos + n < w * h && (blank ? 0 : gpix(f, ch, (pos + n) / w, (pos + n) % w)) == v)
			n++;
		nib = v << 2 | (n - 1);
		if (k & 1)
			RB(a + 4 + k / 2) |= nib << 4;
		else
			RB(a + 4 + k / 2) = nib;
		k++;
		pos += n;
	}
	for (pos = 0; pos < 8; pos++)                   /* fill runs behind each glyph: one read too far shows */
		RB(a + 4 + (k + 1) / 2 + pos) = 0xFF;
	glyph_at = (a + 4 + (k + 1) / 2 + 8 + 3) & ~3u;
	return a;
}

static void fonts(void)
{
	unsigned f, c, i;

	glyph_at = GLYPHS;
	for (i = 0; i < 11; i++) {
		poke32(OSD_FONTS + 8 * i, OSD_FONTS + 0x600);       /* fonts we do not use: an empty descriptor */
		poke32(OSD_FONTS + 8 * i + 4, 0);
	}
	for (f = 7; f <= 9; f += 2) {
		unsigned d = OSD_FONTS + 0x100 + 0x200 * (f == 9), blank = put_glyph(f, ' ', 12, f == 9 ? 12 : 20, 1);

		poke32(OSD_FONTS + 8 * f, d);
		RB(d) = 12; RB(d + 1) = 0; RB(d + 2) = f == 9 ? 12 : 20; RB(d + 3) = 0;
		for (c = 0x20; c < 0x80; c++)
			poke32(d + 4 + 4 * (c - 0x20), c > 0x20 && in_table(f, c) ? put_glyph(f, c, cell_w(f, c), cell_h(f, c), 0) : blank);
	}
	RB(RW(RW(OSD_FONTS + 8 * 7) + 4 + 4 * ('{' - 0x20)) + 3) = 2;      /* a glyph that is not one: drawn blank */
}

/* our '%' (# fill, o outline, . nothing), 10 x 12, for every font that lacks one */
static const char *const pct_rows[12] = {
	"oooo..oooo", "o##o.oo##o", "o##o.o##oo", "o##ooo##o.", "ooooo##oo.", "...o##oo..",
	"..oo##o...", ".oo##oooo.", ".o##oo##o.", "oo##oo##o.", "o##ooo##o.", "oooo.oooo.",
};

static unsigned pct_pix(unsigned row, unsigned col)
{
	char c = row < 12 && col < 10 ? pct_rows[row][col] : '.';

	return c == '#' ? 1 : c == 'o' ? PAL_OUTLINE : 0;
}

/* ink spacing (adv 0): each glyph's first drawn column on the previous glyph's last; a space or a glyph the font does not
 * draw moves the pen 5 columns */
static unsigned model_ink(const char *s, unsigned f, unsigned row, unsigned col)
{
	unsigned i, v = 0, pen = 0;

	for (i = 0; s[i] && i < 16; i++) {
		unsigned ch = (unsigned char)s[i], lo = 99, hi = 0, r, c, at, p;

		if (!covered(f, ch) || (ch == '{' && f == 7)) {
			pen += 5;
			continue;
		}
		for (r = 0; r < cell_h(f, ch); r++)
			for (c = 0; c < cell_w(f, ch) && c < 12; c++)
				if (gpix(f, ch, r, c) & 1) {
					lo = c < lo ? c : lo;
					hi = c > hi ? c : hi;
				}
		at = pen - lo;
		pen = at + hi;
		c = col - at;
		if (c >= cell_w(f, ch) || c >= 12 || row >= cell_h(f, ch))
			continue;
		p = gpix(f, ch, row, c);
		if (p == 3 || p == 1)
			v = p == 3 ? 1 : PAL_OUTLINE;
	}
	return v;
}

/* where the pen ends after s with ink spacing: the last drawn column */
static unsigned pen_of(const char *s, unsigned f)
{
	unsigned i, pen = 0;

	for (i = 0; s[i] && i < 16; i++) {
		unsigned ch = (unsigned char)s[i], lo = 99, hi = 0, r, c;

		if (!covered(f, ch) || (ch == '{' && f == 7)) {
			pen += 5;
			continue;
		}
		for (r = 0; r < cell_h(f, ch); r++)
			for (c = 0; c < cell_w(f, ch) && c < 12; c++)
				if (gpix(f, ch, r, c) & 1) {
					lo = c < lo ? c : lo;
					hi = c > hi ? c : hi;
				}
		pen = pen - lo + hi;
	}
	return pen;
}

/* the plane colour of (row, col) of a box with s in font f, one glyph every adv pixels: a later glyph covers an earlier one */
static unsigned model(const char *s, unsigned f, unsigned adv, unsigned row, unsigned col)
{
	unsigned i, v = 0;

	if (!adv)
		return model_ink(s, f, row, col);

	for (i = 0; s[i] && i < 16; i++) {
		unsigned ch = (unsigned char)s[i], c = col - i * adv, p;

		if (ch == '%') {
			if (pct_pix(row, c))
				v = pct_pix(row, c);
			continue;
		}
		if (!covered(f, ch) || (ch == '{' && f == 7) || c >= cell_w(f, ch) || c >= 12 || row >= cell_h(f, ch))
			continue;
		p = gpix(f, ch, row, c);
		if (p == 3 || p == 1)
			v = p == 3 ? 1 : PAL_OUTLINE;
	}
	return v;
}

/* the box at x, y, w, h holds s; the pixels round it still hold `around` */
static int box_is(unsigned x, unsigned y, unsigned w, unsigned h, const char *s, unsigned f, unsigned adv, unsigned around)
{
	unsigned r, c;

	for (r = 0; r < h + 2; r++)
		for (c = 0; c < w + 2; c++) {
			unsigned in = r && c && r <= h && c <= w, v = PLANE[(y + r - 1) * PLANE_PITCH + x + c - 1];

			if (in ? v != model(s, f, adv, r - 1, c - 1) : v != around)
				return 0;
		}
	return 1;
}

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

static const struct ov_rect mr = {100, 192, 124, 14, OV_METER};

static int bar(void)                       /* length of the drawn bar, -1 = the rect is not a well-formed meter */
{
	unsigned x, y, n = 0, b0 = 100 + 26;             /* "REL" in 26 columns, then the bar's frame and 96 columns */

	for (x = b0 + 1; x < b0 + 97 && PLANE[199 * PLANE_PITCH + x] == 1; x++)
		n++;
	for (y = 0; y < 14; y++) {
		for (x = 0; x < 98; x++) {
			unsigned want = y == 0 || y == 13 || x == 0 || x == 97 || x <= n;
			if (PLANE[(192 + y) * PLANE_PITCH + b0 + x] != want)
				return -1;
		}
		if (PLANE[(192 + y) * PLANE_PITCH + 99] != 9 || PLANE[(192 + y) * PLANE_PITCH + b0 + 98] != 9)
			return -1;
		for (x = 0; x < 26; x++)                       /* the caption one row down: font 9, 8 apart */
			if (PLANE[(192 + y) * PLANE_PITCH + 100 + x] != (y ? model("REL", 9, 8, y - 1, x) : 0))
				return -1;
	}
	for (x = 100; x < b0 + 98; x++)
		if (PLANE[191 * PLANE_PITCH + x] != 9 || PLANE[206 * PLANE_PITCH + x] != 9)
			return -1;
	return n;
}

static void paint(unsigned v)
{
	unsigned i;

	for (i = 0; i < 76800; i++)
		PLANE[i] = v;
}

/* what the corner marks put at plane pixel (x, y), NOT_MARK = nothing. The window is x 96..223, y 72..167 */
#define NOT_MARK 99
static unsigned mark(unsigned x, unsigned y)
{
	unsigned dx, dy;

	if (x < 96 || x > 223 || y < 72 || y > 167)
		return NOT_MARK;
	dx = x < 160 ? x - 96 : 223 - x;
	dy = y < 120 ? y - 72 : 167 - y;
	if (dx > 13 || dy > 13 || (dx > 3 && dy > 3))
		return NOT_MARK;
	if (dx > 2 && dy > 2)
		return 0;                                      /* one clear line inside the arms, to whole cells */
	return (dx == 1 && dy >= 1 && dy <= 12) || (dy == 1 && dx >= 1 && dx <= 12) ? 1 : PAL_OUTLINE;
}

static int marks_are(unsigned around)      /* the marks, and nothing else above the meter's rect */
{
	unsigned x, y;

	for (y = 0; y < 192; y++)
		for (x = 0; x < 320; x++)
			if (PLANE[y * PLANE_PITCH + x] != (mark(x, y) != NOT_MARK ? mark(x, y) : around))
				return 0;
	return 1;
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
	check(marks_are(9), 81);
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
#define ID0 FILM_TEXT_ID0              /* the six looks' texts */
#define P0  PICTURE_FIRST              /* and Picture Mode values */
static int name_is(const char *s)          /* columns 40 and 41 clear, the text from 42 to the end of the box, font 9 by ink */
{
	unsigned y, n = 0;

	for (y = 6; y < 18; y++) {
		n += (PLANE[y * PLANE_PITCH + 40] == 0) + (PLANE[y * PLANE_PITCH + 41] == 0);
		PLANE[y * PLANE_PITCH + 40] = PLANE[y * PLANE_PITCH + 41] = 9;
	}
	return n == 24 && box_is(42, 6, 152, 12, s, 9, 0, 9);
}

static void name(unsigned id, unsigned n, const unsigned short *s)
{
	unsigned i, rec = RECS + 128 * (id - ID0);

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
	case P0: return 70; case P0 + 1: return 69; case P0 + 2: return 71; case P0 + 3: return 72; case P0 + 4: return 74; case P0 + 5: return 73;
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
	static const unsigned char ids[] = {ID0, ID0 + 3, ID0 + 2, ID0 + 4, ID0 + 1, ID0 + 5};
	static const unsigned short odd[40] = {'a', 'z', '&', '`', '{', 0x3042, 0x141, '\'', '(', ')', ' ', 0x7F, 0x1F, '~', 0x20AC, 'Q'};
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
	fk_reset(); scene(0x103, 0x200 + P0);                  /* only the low byte of a setting counts */
	check(call0(film_code) == 70, 21);
	for (i = ID0; i < ID0 + 6; i++)
		name(i, 5, 0);
	for (i = 0; i < 6; i++) {                         /* each code reads its own text */
		check(film_name(69 + i, out) == 5 && out[0] == (char)('A' + ids[i] % 26) && out[4] == (char)('A' + (ids[i] + 4) % 26) && !out[5], 22);
	}
	for (i = 0; i < 40; i++) {
		unsigned want = i == 0 || i > 31 ? 0 : i > 15 ? 15 : i;

		name(ID0, i, 0);
		out[15] = out[16] = 'x';
		check(film_name(69, out) == want && out[16] == 'x' && (!want || !out[want]), 23);
	}
	name(ID0, 0x105, 0);
	check(film_name(69, out) == 0, 24);
	name(ID0, 15, odd);
	check(film_name(69, out) == 15, 25);
	for (i = 0; i < 15; i++)
		check(out[i] == "AZ+`{??'() ??~?"[i], 26);
	/* drawn once per look, inside its rect only, which it clears */
	{
		static const struct ov_rect r = {40, 6, 154, 12, OV_LABEL};
		char want[16];

		name(ID0, 15, 0);
		film_draw(&r);                                  /* code 70 of the script above is on the plane */
		fk_reset(); scene(69, 0);
		paint(9); film_draw(&r);
		check(call0(film_stale) == 0, 27);
		for (i = 0; i < 15; i++)
			want[i] = 'A' + (ID0 + i) % 26;
		want[15] = 0;
		check(name_is(want), 28);        /* 15 glyphs by their ink, the rest of the box cleared */
		name(ID0, 3, 0);                                 /* a short name clears the rest of the box, all 12 rows of it */
		paint(9); film_draw(&r);
		want[3] = 0;
		check(name_is(want), 67);
		name(ID0, 5, odd + 2);                           /* '&' as '+'; ones the font lacks ('`', '?'): gaps */
		paint(9); film_draw(&r);
		check(name_is("+`{" "?" "?"), 66);
		name(ID0, 4, odd + 10);                          /* a space, then the next glyph 5 columns on */
		paint(9); film_draw(&r);
		check(name_is(" ??~"), 144);
		name(ID0, 2, odd);                               /* small letters as capitals */
		paint(9); film_draw(&r);
		check(name_is("AZ"), 145);
		film_reset();
		check(call0(film_stale) == 1, 29);
		fk_reset(); scene(0, 0);
		check(call0(film_stale) == 0, 58);
	}
}

/* ---- the cells left out for the marks body ---- */
static int owns(unsigned set, unsigned x, unsigned y)      /* a widget of the set (1 name, 2 meter, 4 battery) writes this pixel */
{
	return (set & 1 && x >= 40 && x < 194 && y >= 6 && y < 18) || (set & 4 && x >= 280 && x < 316 && y >= 6 && y < 18) ||
	       (set & 2 && ((x >= 100 && x < 224 && y >= 192 && y < 206) || mark(x, y) != NOT_MARK));
}

/* what the set's widgets write: every cell they own, so no mark of an earlier pass stays in a hole */
static int drawn(unsigned set, unsigned x, unsigned y)
{
	return owns(set, x, y);
}

/* the marks body, as sa.S walks the table: v on the pixels of every cell it draws; -1 = a list that does not add up */
static int body(unsigned set, unsigned v)
{
	unsigned r, i;

	for (r = 0; r < 120; r++) {
		const unsigned char *t = set & 4 ? ov_holes.row_b : ov_holes.row, *s = t + 120 + 48 * (set & 3) + t[r];
		unsigned c = 0, n;

		for (;;) {
			if (!(n = *s++))
				return -1;                               /* the loop draws at least one cell */
			for (i = 0; i < n; i++, c++)
				PLANE[2 * r * PLANE_PITCH + 2 * c] = PLANE[2 * r * PLANE_PITCH + 2 * c + 1] = PLANE[(2 * r + 1) * PLANE_PITCH + 2 * c] = PLANE[(2 * r + 1) * PLANE_PITCH + 2 * c + 1] = v;
			if (!(n = *s++))
				break;
			c += n;
		}
		if (c != 160)
			return -1;
	}
	return 0;
}

static void test_holes(void)
{
	unsigned set, x, y, bad = 0;

	for (set = 0; set < 8; set++) {
		paint(9);
		check(body(set, 2) == 0, 83);
		for (y = 0; y < 240; y++)
			for (x = 0; x < 320; x++)
				bad += PLANE[y * PLANE_PITCH + x] != (owns(set, x, y) ? 9 : 2);
	}
	check(bad == 0, 84);
}

/* ---- the battery percentage ---- */
/* the battery rect {280, 6, 36, 12} holds s (four characters, right-aligned by spaces); round it 9 */
static int batt_is(const char *s)
{
	unsigned x, y;

	for (y = 5; y < 19; y++)
		for (x = 279; x < 317; x++) {
			unsigned in = x >= 280 && x < 316 && y >= 6 && y < 18;

			if (PLANE[y * PLANE_PITCH + x] != (in ? model(s, 9, 8, y - 6, x - 280) : 9))
				return 0;
		}
	return 1;
}

static void dirty(void)                        /* the stack below the caller full of digits: an unterminated text would show them */
{
	volatile char junk[96];
	unsigned i;

	for (i = 0; i < sizeof junk; i++)
		junk[i] = '8';
}

static void sample(unsigned raw)               /* what the capture stub does with a stock sample */
{
	batt_raw = raw;
	batt_seq++;
}

static unsigned draw_batt(void)
{
	bpct_draw(&ov_layout[1]);
	return 0;
}

static void test_batt(void)
{
	static const unsigned short raw[] = {0, 552, 553, 648, 716, 740, 744, 745, 800, 1023, 0xFFFF};
	static const unsigned char want[] = {1, 1, 1, 50, 85, 97, 99, 100, 100, 100, 100};
	unsigned i, prev = 1, bad = 0;

	for (i = 0; i < 11; i++)
		check(bpct_of(raw[i]) == want[i], 94);
	for (i = 0; i < 1100; i++) {                      /* 1..100, never down as the raw value goes up */
		unsigned p = bpct_of(i);

		bad += p < prev || p > 100;
		prev = p;
	}
	check(bad == 0, 95);
	RB(BATT_CLASS) = 0; RB(BATT_CLASS + 1) = 2; RB(BATT_LEVEL) = 100;
	check(call0(bpct_now) == 0 && !bpct_stale(), 96);  /* no sample yet */
	sample(0xFFFF);
	check(bpct_now() == 0, 97);
	sample(0);
	check(bpct_now() == 0, 98);
	sample(1024);
	check(bpct_now() == 0, 99);
	sample(760);                                       /* the first sample shows at once */
	check(call0(bpct_now) == 100 && bpct_stale(), 100);
	paint(9);
	dirty();
	check(call0(draw_batt) == 0 && batt_is("100%") && !bpct_stale(), 101);
	regs_ok(102);
	sample(600);                                       /* the second waits for a third */
	check(bpct_now() == 100 && !bpct_stale(), 103);
	sample(740);                                       /* the median of 760 600 740 */
	check(bpct_now() == 97 && bpct_stale(), 104);
	paint(9);
	dirty();
	draw_batt();
	check(batt_is(" 97%"), 105);
	sample(738);                                       /* 600 740 738 */
	check(bpct_now() == 96, 106);
	sample(745);                                       /* 740 738 745 is 97: never up */
	check(bpct_now() == 96, 107);
	sample(500);                                       /* 738 745 500: one low sample does not count */
	check(bpct_now() == 96, 108);
	batt_raw = 560;                                    /* no new sample */
	check(bpct_now() == 96, 109);
	sample(0);                                         /* no reading: the last three stay 745 500 700 */
	bpct_now();
	sample(700);
	check(bpct_now() == 76, 110);
	sample(1023);                                      /* the top of the range is a reading: 500 700 1023 */
	check(bpct_now() == 76, 111);
	sample(690);                                       /* 700 1023 690 */
	check(bpct_now() == 76, 112);
	sample(650);                                       /* 1023 690 650 */
	check(bpct_now() == 71, 113);
	sample(570); bpct_now();                           /* two digits down to 10, then one: 690 650 570, 650 570 570 */
	sample(570);
	check(bpct_now() == 10, 139);
	paint(9);
	dirty();
	draw_batt();
	check(batt_is(" 10%"), 140);
	sample(568); bpct_now();                           /* 570 570 568, 570 568 568 */
	sample(568);
	check(bpct_now() == 9, 141);
	paint(9);
	dirty();
	draw_batt();
	check(batt_is("  9%"), 142);
	RB(BATT_LEVEL) = 1;                                /* the stock warning: at most 5. 568 568 700 */
	sample(700);
	check(bpct_now() == 5, 114);
	paint(9);
	draw_batt();
	check(batt_is("  5%"), 115);
	sample(552);                                       /* below the cap it is the estimate: 568 700 552, then 700 552 552 */
	check(bpct_now() == 5, 116);
	sample(552);
	check(bpct_now() == 1, 136);
	RB(BATT_CLASS + 1) = 1;                            /* not on battery power: nothing */
	check(bpct_now() == 0, 117);
	RB(BATT_CLASS + 1) = 2; RB(BATT_CLASS) = 1;
	check(bpct_now() == 0, 118);
	RB(BATT_CLASS) = 0;
	check(bpct_now() == 1 && bpct_stale(), 119);
	draw_batt();
	check(!bpct_stale(), 120);
	bpct_reset();
	check(bpct_stale(), 121);
	RB(BATT_LEVEL) = 100;
	for (i = 0; i < 3; i++) {                          /* never up within a power-on */
		sample(700);
		bpct_now();
	}
	check(bpct_now() == 1, 122);
}

/* ---- the compositor with all three widgets ---- */
static void env(unsigned mf, unsigned pk, unsigned meter, unsigned film, unsigned mode, unsigned shown)
{
	fk_reset();
	RW(MOV_TIMEOUT) = LV_THROUGH; RB(TAKEFCS_LV) = 1; RB(TAKEFCS_MF) = mf; RB(FACE_OWNER) = 1; RB(SHOWN_KIND) = shown;
	FK_SCRIPT(fw_get, PRM_PEAKING, pk);
	FK_SCRIPT(fw_get, PRM_ZEBRA, 0);
	RB(LV_LAYOUT) = 5; RB(LV_LAYOUT + 1) = 0;
	FK_SCRIPT(fw_info, 40, 1);
	FK_SCRIPT(fw_info, 7041, meter);
	FK_SCRIPT(fw_info, 7042, film);
	scene(mode, 1);
}

static void fk_info40(unsigned v)                  /* another INFO style: the first script of fw_info is info 40's */
{
	FKT[FK_fw_info * 32 + 1] = v;
}

static unsigned lit(const struct ov_rect *r)       /* pixels drawn in a rect */
{
	unsigned x, y, n = 0;

	for (y = r->y; y < (unsigned)r->y + r->h; y++)
		for (x = r->x; x < (unsigned)r->x + r->w; x++)
			n += PLANE[y * PLANE_PITCH + x] == 1;
	return n;
}

static void test_compositor(void)
{
	unsigned mf, a, b, k, i, bad;
	static const unsigned vals[] = {0, 1, 2, 0xFFFFFFFF};

	for (mf = 0; mf < 3; mf++)
		for (a = 0; a < 4; a++)
			for (b = 0; b < 4; b++)
				for (k = 0; k < 2; k++) {
					env(mf, 0, vals[a], vals[b], k ? 71 : 3, 0);
					check(call0(ov_effective) == (unsigned)((mf == 1 && a == 1 ? OV_METER : 0) | (b == 1 && k ? OV_LABEL : 0)), 30);
				}
	{                                                  /* INFO styles 0..12: 0 alone is clean, marks included; Live Control: marks only */
		unsigned style, lay, pk;

		for (style = 0; style < 13; style++)
			for (lay = 0; lay < 24; lay++) {
				pk = lay >= 12;                                 /* each layout with peaking off and on */
				env(1, pk, 1, 1, 71, 0);
				RB(LV_LAYOUT) = lay % 12;
				fk_info40(style);
				check(call0(ov_effective) == (unsigned)(!style ? 0 : (pk ? OV_PEAK : 0) | (lay % 12 == 8 ? 0 : OV_METER | OV_LABEL)), 90);
			}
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
	for (i = ID0; i < ID0 + 6; i++)
		name(i, 15, 0);

	env(0, 0, 0, 0, 71, 0);                            /* everything off: the plane is never touched */
	check(call0(ov_tick) == 1 && FK_COUNT(fw_plane_show) == 0 && FK_COUNT(fw_plane_clear) == 0, 32);
	paint(0);                                          /* one row on: the other widget is not drawn */
	env(1, 0, 0, 1, 71, 0);
	call0(ov_tick);
	check(lit(&ov_layout[0]) > 100 && lit(&ov_layout[2]) == 0 && !PLANE[73 * PLANE_PITCH + 97], 61);
	env(0, 0, 0, 0, 71, 2); call0(ov_tick);
	paint(0);
	env(1, 0, 1, 0, 71, 0);
	call0(ov_tick);
	check(lit(&ov_layout[0]) == 0 && lit(&ov_layout[2]) > 1000 && marks_are(0), 62);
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
	check(FK_COUNT(fw_plane_clear) == 0 && FK_COUNT(fw_plane_show) == 0 && lit(&ov_layout[2]) < 400, 38);
	{                                                  /* another look: only the name's rect changes */
		unsigned before = lit(&ov_layout[2]);

		name(ID0 + 4, 1, 0);
		env(1, 0, 1, 1, 72, 2);
		call0(ov_tick);
		check(FK_COUNT(fw_plane_clear) == 0 && lit(&ov_layout[0]) < 160 && lit(&ov_layout[0]) > 0 && lit(&ov_layout[2]) == before, 39);
	}
	env(1, 0, 1, 1, 3, 2);                             /* stock Picture Mode: the name goes, the meter stays */
	paint(0);
	call0(ov_tick);
	check(FK_COUNT(fw_plane_clear) == 1 && lit(&ov_layout[0]) == 0 && lit(&ov_layout[2]) > 200, 40);
	env(0, 0, 1, 1, 3, 2);                             /* AF: nothing left, hidden */
	check(call0(ov_tick) == 1 && FK_COUNT(fw_plane_show) == 1 && FK_D0(fw_plane_show) == 4, 41);
	/* peaking wanted: sa_body owns the plane and leaves the widgets' cells out. The next show brings the plane as it is, so
	 * they are drawn before it; then only when they change */
	for (k = 0; k < 4; k++) {
		env(1, 2, k >> 1, k & 1, 71, 4);
		paint(9);
		check(call0(ov_tick) == 0 && RB(SA_SET) == 48 * k && RW(SA_HOLES) == (unsigned)(unsigned long)ov_holes.row, 42);
		regs_ok(43);
		for (a = b = i = 0; i < 76800; i++) {
			a += drawn(k, i % 320, i / 320) && PLANE[i] == 9;
			b += !drawn(k, i % 320, i / 320) && PLANE[i] != 9;
		}
		check(a == 0 && b == 0, 45);
	}
	RB(SHOWN_KIND) = 2;
	paint(5);                                          /* steady: not one pixel is written, on any pass */
	for (k = 0; k < 6; k++)
		call0(ov_tick);
	for (bad = i = 0; i < 76800; i++)
		bad += PLANE[i] != 5;
	check(bad == 0 && FK_COUNT(fw_plane_show) == 0 && FK_COUNT(fw_plane_clear) == 0, 46);
	env(1, 2, 1, 1, 72, 2);                            /* another look: its box alone */
	call0(ov_tick);
	check(lit(&ov_layout[0]) > 0 && lit(&ov_layout[2]) == 0 && PLANE[73 * PLANE_PITCH + 97] == 5, 85);
	env(1, 2, 0, 1, 72, 2);                            /* the meter off, then on again while the marks show */
	call0(ov_tick);
	check(RB(SA_SET) == 48 && PLANE[73 * PLANE_PITCH + 97] == 5, 86);
	env(1, 2, 1, 1, 72, 2);
	call0(ov_tick);
	check(RB(SA_SET) == 144 && lit(&ov_layout[2]) > 200 && PLANE[73 * PLANE_PITCH + 97] == 1, 87);
	env(1, 2, 1, 1, 72, 4);                            /* the plane is someone else's: nothing drawn; drawn once it is free */
	FK_RETV(fw_plane_gate) = 1;
	paint(5);
	check(call0(ov_tick) == 0 && lit(&ov_layout[0]) == 0 && lit(&ov_layout[2]) == 0, 88);
	env(1, 2, 1, 1, 72, 2);
	call0(ov_tick);
	check(lit(&ov_layout[0]) > 0 && lit(&ov_layout[2]) > 200, 89);
	/* the battery: its own row, only on battery power, hidden in Live Control and in the picture-only style */
	env(0, 0, 0, 0, 71, 0);
	FK_SCRIPT(fw_info, 7040, 1);
	check(call0(ov_effective) == OV_BATT, 123);
	RB(BATT_LEVEL) = 1;                                /* the warning band: the stock blinking icon, not the number */
	check(call0(ov_effective) == 0, 149);
	RB(BATT_LEVEL) = 75;
	check(call0(ov_effective) == OV_BATT, 150);
	RB(BATT_LEVEL) = 100;
	RB(BATT_CLASS + 1) = 1;
	check(call0(ov_effective) == 0, 124);
	RB(BATT_CLASS + 1) = 2;
	RB(LV_LAYOUT) = 8;
	check(call0(ov_effective) == 0, 125);
	env(0, 0, 0, 0, 71, 0);
	FK_SCRIPT(fw_info, 7040, 1);
	fk_info40(0);
	check(call0(ov_effective) == 0, 126);
	env(0, 0, 0, 0, 71, 0);
	FK_SCRIPT(fw_info, 7040, 0xFFFFFFFF);
	check(call0(ov_effective) == 0, 127);
	env(0, 0, 0, 0, 71, 0);                            /* drawn alone: one clear, one show */
	FK_SCRIPT(fw_info, 7040, 1);
	paint(0);
	check(call0(ov_tick) == 1 && FK_COUNT(fw_plane_show) == 1 && lit(&ov_layout[1]) > 20 && lit(&ov_layout[0]) == 0 && lit(&ov_layout[2]) == 0, 128);
	env(0, 0, 0, 0, 71, 2);                            /* steady: not drawn again */
	FK_SCRIPT(fw_info, 7040, 1);
	paint(5);
	call0(ov_tick);
	check(lit(&ov_layout[1]) == 0, 129);
	sample(400);                                       /* a sample comes in: no redraw while the value stays */
	call0(ov_tick);
	check(lit(&ov_layout[1]) == 0, 137);
	bpct_reset();                                      /* hidden and shown again: drawn, its rect alone, no clear */
	call0(ov_tick);
	check(FK_COUNT(fw_plane_clear) == 0 && lit(&ov_layout[1]) > 20 && lit(&ov_layout[0]) == 0 && PLANE[100 * PLANE_PITCH + 100] == 5, 130);
	env(0, 0, 0, 0, 71, 2);                            /* nothing wanted: hidden, the plane not ours */
	check(call0(ov_tick) == 1 && FK_D0(fw_plane_show) == 4, 138);
	env(1, 2, 0, 0, 71, 4);                            /* with the marks: its cells are left out, and it is drawn before the show */
	FK_SCRIPT(fw_info, 7040, 1);
	paint(9);
	check(call0(ov_tick) == 0 && RB(SA_SET) == 0 && RW(SA_HOLES) == (unsigned)(unsigned long)ov_holes.row_b, 131);
	for (a = b = i = 0; i < 76800; i++) {                /* its rect written, the column after it left alone */
		a += drawn(4, i % 320, i / 320) && PLANE[i] == 9;
		b += !drawn(4, i % 320, i / 320) && PLANE[i] != 9;
	}
	check(a == 0 && b == 0, 132);
	env(1, 2, 1, 1, 71, 2);                            /* all three with the marks */
	FK_SCRIPT(fw_info, 7040, 1);
	call0(ov_tick);
	check(RB(SA_SET) == 144 && RW(SA_HOLES) == (unsigned)(unsigned long)ov_holes.row_b, 133);
	env(1, 2, 1, 1, 71, 2);                            /* the battery row off: back to the table without it */
	call0(ov_tick);
	check(RB(SA_SET) == 144 && RW(SA_HOLES) == (unsigned)(unsigned long)ov_holes.row, 134);
	check(ov_layout[1].x == 280 && ov_layout[1].y == 6 && ov_layout[1].w == 36 && ov_layout[1].h == 12 && ov_layout[1].bit == OV_BATT, 135);
	check(ov_layout[1].x + ov_layout[1].w <= 318 && ov_layout[1].x + ov_layout[1].w > 295, 143);   /* in the stock icon's place (about x 295..318) */
	check(ov_layout[0].x == 40 && ov_layout[0].y == 6 && ov_layout[0].w == 154 && ov_layout[0].h == 12, 82);   /* right of the mode icon */
	check(ov_layout[0].x + FILM_INDENT >= 42 && ov_layout[0].y == ov_layout[1].y && ov_layout[0].x + ov_layout[0].w <= ov_layout[1].x &&
	      ov_layout[0].y + ov_layout[0].h <= 72 && ov_layout[2].y + ov_layout[2].h < 211, 47);   /* the battery's row, left of it, above the AF window */
}

/* ---- ink spacing on hand-made glyphs (font 3): the patterned fonts above always have fill in their first and last column ---- */
static unsigned put_rows(const char *const *rows, unsigned w, unsigned h)    /* '.' none, 'o' outline, '#' fill, run coded */
{
	unsigned a = glyph_at, k = 0, pos = 0;
#define PIX(q) (rows[(q) / w][(q) % w] == '#' ? 3u : rows[(q) / w][(q) % w] == 'o' ? 1u : 0u)

	RB(a) = h - 1; RB(a + 1) = (w - 1) << 4; RB(a + 2) = 0; RB(a + 3) = 1;
	while (pos < w * h) {
		unsigned v = PIX(pos), n = 1, nib;

		while (n < 4 && pos + n < w * h && PIX(pos + n) == v)
			n++;
		nib = v << 2 | (n - 1);
		if (k & 1)
			RB(a + 4 + k / 2) |= nib << 4;
		else
			RB(a + 4 + k / 2) = nib;
		k++;
		pos += n;
	}
#undef PIX
	for (pos = 0; pos < 8; pos++)
		RB(a + 4 + (k + 1) / 2 + pos) = 0xFF;
	glyph_at = (a + 4 + (k + 1) / 2 + 8 + 3) & ~3u;
	return a;
}

static void test_ink(void)
{
	static const char *const o[4] = {"o####o", "o#..#o", "o#..#o", "o####o"};    /* ink 0..5, its edges outline */
	static const char *const j[4] = {"..#..", "..#..", "..#..", "..#.."};        /* ink in column 2 only */
	static const char *const l[4] = {"#...", "#...", "#...", "#..."};            /* ink in column 0 only */
	static const char *const e[4] = {"....", "....", "....", "...."};            /* a glyph without ink */
	unsigned d = OSD_FONTS + 0x700, c, blank = put_rows(e, 4, 4), x = 10, y = 150;

	poke32(OSD_FONTS + 8 * 3, d);
	RB(d) = 12; RB(d + 1) = 0; RB(d + 2) = 4; RB(d + 3) = 0;
	for (c = 0x20; c < 0x80; c++)
		poke32(d + 4 + 4 * (c - 0x20), blank);
	poke32(d + 4 + 4 * ('O' - 0x20), put_rows(o, 6, 4));
	poke32(d + 4 + 4 * ('J' - 0x20), put_rows(j, 5, 4));
	poke32(d + 4 + 4 * ('L' - 0x20), put_rows(l, 4, 4));
	poke32(d + 4 + 4 * ('E' - 0x20), put_rows(e, 4, 4));
	paint(9);
	check(osd_text(x, y, 60, 4, 3, 0, "OJ") == x + 6, 160);              /* the outline counts as ink: O 0..5, J on its column 5 */
	check(osd_text(x, y, 60, 4, 3, 0, "LO") == x + 6, 161);              /* L ends at column 0, O starts there */
	check(osd_text(x, y, 60, 4, 3, 0, "EO") == x + 6, 162);              /* no ink: the pen stays */
	check(osd_text(x, y, 60, 4, 3, 0, "J") == x + 1, 163);
	check(PLANE[y * PLANE_PITCH + x] == 1 && PLANE[y * PLANE_PITCH + x + 2] == 0, 164);   /* J's one column is the box's first */
	check(osd_text(x, y, 60, 4, 3, 0, "O") == x + 6 && PLANE[y * PLANE_PITCH + x] == PAL_OUTLINE && PLANE[(y + 1) * PLANE_PITCH + x + 1] == 1, 165);
}

/* ---- the camera-font text itself ---- */
static unsigned osd_case(void) { return osd_text(20, 30, 190, 20, 7, 10, "AzQ9+-./:@|"); }

static void test_osd(void)
{
	static const char *texts[] = {"", "A", "Ag0", "QQQQ", "a b", "AzQ9+-./:@|", "ABCDEFGHIJKLMNOPQRS", "!~\x7F\x1F`?!"};
	unsigned i, d7 = RW(OSD_FONTS + 8 * 7);

	check(osd_glyph(7, 'A') == RW(d7 + 4 + 4 * ('A' - 0x20)) && osd_glyph(7, 'A'), 70);
	check(!osd_glyph(7, ' ') && !osd_glyph(7, 0x1F) && !osd_glyph(7, 0x7F) && !osd_glyph(7, 0xC4) && !osd_glyph(7, '`'), 71);
	check(!osd_glyph(7, '?') && !osd_glyph(9, 'a') && osd_glyph(7, 'a') && !osd_glyph(7, '{') && osd_glyph(7, '|'), 72);
	check(osd_glyph(7, '!') && osd_glyph(7, '~') && !osd_glyph(7, 0x7F) && RW(d7 + 4 + 4 * 0x5F) != RW(d7 + 4), 80);
	for (i = 0; i < 8; i++) {                         /* every pixel of the box, nothing round it; 16 glyphs at most */
		char cut[17];
		unsigned n;

		for (n = 0; texts[i][n] && n < 16; n++)
			cut[n] = texts[i][n];
		cut[n] = 0;
		paint(9);
		check(osd_text(20, 30, 190, 20, 7, 10, texts[i]) == 20 + 10 * n, 73);
		check(box_is(20, 30, 190, 20, cut, 7, 10, 9), 74);
		paint(9);
		osd_text(5, 100, 40, 12, 9, 8, texts[i]);        /* a narrow box cuts the text off */
		check(box_is(5, 100, 40, 12, cut, 9, 8, 9), 75);
	}
	paint(9);                                         /* no wider than 192: the columns past it keep their value */
	osd_text(0, 50, 250, 3, 7, 12, "ABCDEFGHIJKLMNOPQ");
	check(box_is(0, 50, 192, 3, "ABCDEFGHIJKLMNOP", 7, 12, 9), 76);
	check(!osd_glyph(9, '%') && !osd_glyph(7, '%'), 91);   /* ours is drawn, but it is not the font's */
	{                                                 /* ink spacing: E starts two columns in, so it begins left of the box */
		static const char *ink_texts[] = {"EIA", "A E", "MW?QI", "IIII", "Ea`b A", "ABCDEFGHIJKLMNO"};

		for (i = 0; i < 6; i++) {
			paint(9);
			check(osd_text(5, 100, 180, 12, 9, 0, ink_texts[i]) == 5 + pen_of(ink_texts[i], 9) + 1, 146);
			check(box_is(5, 100, 180, 12, ink_texts[i], 9, 0, 9), 147);
			paint(9);
			osd_text(5, 100, 180, 20, 7, 0, ink_texts[i]);
			check(box_is(5, 100, 180, 20, ink_texts[i], 7, 0, 9), 148);
		}
	}
	paint(9);
	check(osd_text(5, 100, 40, 12, 9, 8, "85%") == 5 + 24 && box_is(5, 100, 40, 12, "85%", 9, 8, 9), 92);
	paint(9);
	osd_text(5, 100, 40, 20, 7, 10, "%A%");
	check(box_is(5, 100, 40, 20, "%A%", 7, 10, 9), 93);
	paint(9);                                         /* through the simulator's register check */
	check(call0(osd_case) == 20 + 110 && box_is(20, 30, 190, 20, "AzQ9+-./:@|", 7, 10, 9), 79);
	regs_ok(77);
}

#ifdef OV_DIAG_ROW
/* ---- #136 BATTERY % RAW through the compositor: the row's third value shows the panel (diag.c) and nothing of the percentage or
 * the marks; it is drawn again when a reading changes; its maxima are taken on every pass, also while nothing can be drawn ---- */
static unsigned diag_lit(void)                     /* ink of the panel's three lines */
{
	unsigned x, y, n = 0;

	for (y = DIAG_Y; y < DIAG_Y + 2 * DIAG_LINE + 14; y++)
		for (x = DIAG_X; x < DIAG_X + 12 * DIAG_CHARS; x++)
			n += PLANE[y * PLANE_PITCH + x] == 1;
	return n;
}

static int has(const char *s, const char *t)
{
	unsigned i, j;

	for (i = 0; s[i]; i++) {
		for (j = 0; t[j] && s[i + j] == t[j]; j++)
			;
		if (!t[j])
			return 1;
	}
	return 0;
}

static void raw_env(unsigned mf, unsigned pk, unsigned meter, unsigned film, unsigned shown)
{
	env(mf, pk, meter, film, 71, shown);
	FK_SCRIPT(fw_info, 7040, OV_BATT_RAW);
}

static void test_diag(void)
{
	static char got[3][DIAG_BUF];

	raw_env(0, 0, 0, 0, 0);
	check(call0(ov_effective) == OV_DIAG, 151);               /* the panel alone: no percentage */
	raw_env(1, 2, 1, 1, 0);                                   /* peaking wanted too: no marks, the rows stay */
	check(call0(ov_effective) == (OV_DIAG | OV_METER | OV_LABEL), 152);
	raw_env(0, 0, 0, 0, 0);
	paint(0);
	check(call0(ov_tick) == 1 && FK_COUNT(fw_plane_show) == 1 && diag_lit() > 100, 153);
	raw_env(0, 0, 0, 0, 2);                                   /* steady: not drawn again */
	paint(5);
	call0(ov_tick);
	check(diag_lit() == 0, 154);
	RB(BATT_LEVEL) ^= 1;                                      /* a reading changes: the panel is drawn again, no clear */
	call0(ov_tick);
	check(FK_COUNT(fw_plane_clear) == 0 && diag_lit() > 100, 155);
	RB(BATT_LEVEL) ^= 1;
	FK_RETV(fw_display_lcd) = 7;                              /* off the LCD: nothing drawn, the maximum still taken */
	paint(5);
	check(call0(ov_tick) == 1 && diag_lit() == 0, 35);
	FK_RETV(fw_display_lcd) = 0;
	diag_lines(got);
	check(has(got[1], " D0/7 "), 44);
}
#endif

int main(void)
{
	fonts();
	test_osd();
	test_ink();
	test_meter();
	test_film();
	test_holes();
	test_batt();
	test_compositor();
#ifdef OV_DIAG_ROW
	test_diag();
#endif
	return fails;
}
