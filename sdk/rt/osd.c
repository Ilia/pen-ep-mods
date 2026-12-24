/* Text in the camera's own live-view fonts (#17, #41; owner 2026-12-23: "the camera's own font"). The glyphs are read
 * where the camera draws its own live-view text from, so no Olympus bitmap is in our sources:
 *   fonts      (OSD_FONTS, body.toml) table of 11 x {LCD size, large size} descriptor addresses (common bank, the same for every language)
 *   descriptor u16 crop width, u16 height, then 96 glyph addresses for characters 0x20..0x7F; slot 0 (space) is the
 *              blank, and a character the font lacks points at the same blank
 *   glyph      bytes 0..2 the cell size (w = 1 + (b1 >> 4) + 16 b2, h = 1 + b0 + 256 (b1 & 15)), byte 3 = 1, then
 *              4-bit runs, low nibble first: value run >> 2 (0 none, 1 outline, 3 fill), length (run & 3) + 1
 * A later glyph covers an earlier one where it is not transparent, as the camera draws them. Each row of the box is put
 * together in row_buf first, so every pixel of the box is written once: a redraw over itself does not blink. row_buf is
 * all 0 between rows: the copy to the plane clears it. Runs are taken whole, not a pixel at a time (live-view time). */
#include "sdk.h"

#define OSD_ROW   192u                /* widest box */
#define OSD_MAX   16u                 /* longest text */
#define OSD_SPACE 5u                  /* ink spacing: a space, or a character the font lacks, moves the pen this far */

struct run { unsigned short k; unsigned char left, val, w, h; };   /* where each glyph's decoding stands; its cell */
typedef const volatile unsigned char *glyph_p;

#ifdef FONT_EXTRA
/* #42: '%', which no live-view font has, drawn for font 9 (12 x 12, its 2-pixel strokes): two dots and a slash, 10 wide.
 * Our own bitmap, in the camera's glyph format. Used for every font that lacks '%' */
static const unsigned char pct_glyph[] = {
	0x0B, 0x90, 0x00, 0x01, 0x17, 0x47, 0x4D, 0x50, 0x5D, 0x4D, 0x40, 0x6D, 0x6D, 0x4D, 0x70, 0xD4, 0x35,
	0xD4, 0x35, 0xD5, 0x34, 0xD5, 0x17, 0xD4, 0xD5, 0x04, 0xD5, 0xD5, 0x04, 0xD4, 0xD6, 0x04, 0x07, 0x07,
};
#endif

static unsigned char row_buf[OSD_ROW] SDK_DATA_B = {0};
static struct run runs[OSD_MAX] SDK_DATA_B = {{0, 0, 0, 0, 0}};

static unsigned half(unsigned a)
{
	return RB(a) | RB(a + 1) << 8;
}

static unsigned word(unsigned a)
{
	return half(a) | half(a + 2) << 16;
}

unsigned osd_glyph(unsigned font, unsigned c)
{
	unsigned d = word(OSD_FONTS + 8 * font), g;

	if (c <= 0x20 || c >= 0x7F || c == '`')
		return 0;
	g = word(d + 4 + 4 * (c - 0x20));
	return g == word(d + 4) || RB(g + 3) != 1 ? 0 : g;
}

/* the glyph's bytes, 0 for none */
static glyph_p glyph_bytes(unsigned font, unsigned c)
{
	unsigned g = osd_glyph(font, c);

#ifdef FONT_EXTRA
	if (!g && c == '%')
		return pct_glyph;
#endif
	return g ? &RB(g) : 0;
}

/* the first and last column glyph g draws (outline or fill) within the crop; lo > hi: none */
static void ink(glyph_p g, unsigned w, unsigned h, unsigned crop, unsigned *lo, unsigned *hi)
{
	unsigned k = 0, pos = 0, l = 255, r = 0;

	while (pos < w * h) {
		unsigned nib = g[4 + (k >> 1)] >> (4 * (k & 1)) & 15, n = (nib & 3) + 1;

		k++;
		for (; n && (nib >> 2 & 1); n--, pos++)
			if (pos % w < crop) {
				l = pos % w < l ? pos % w : l;
				r = pos % w > r ? pos % w : r;
			}
		pos += n;
	}
	*lo = l;
	*hi = r;
}

/* one row of glyph g into row_buf from column at: values 0 none, 1 outline, 3 fill -> plane 0, PAL_OUTLINE, PAL_WHITE */
static void glyph_row(glyph_p g, struct run *s, unsigned at, unsigned crop, unsigned w)
{
	unsigned col = 0;

	while (col < s->w) {
		unsigned n, end;

		if (!s->left) {
			unsigned nib = g[4 + (s->k >> 1)] >> (4 * (s->k & 1)) & 15;

			s->k++;
			s->val = nib >> 2;
			s->left = (nib & 3) + 1;
		}
		n = s->left < s->w - col ? s->left : s->w - col;
		s->left -= n;
		end = col + n;
		if (s->val & 1) {
			unsigned v = s->val == 3 ? PAL_WHITE : PAL_OUTLINE;

			for (; col < end && col < crop && at + col < w; col++)
				row_buf[at + col] = v;
		}
		col = end;
	}
}

unsigned osd_text(unsigned x, unsigned y, unsigned w, unsigned h, unsigned font, unsigned adv, const char *s)
{
	unsigned d = word(OSD_FONTS + 8 * font), crop = half(d), n, row, col, i, pen = 0;
	glyph_p g[OSD_MAX];
	unsigned at[OSD_MAX];                      /* each glyph's first column; modulo 2^32, so a glyph may start left of the box */

	if (w > OSD_ROW)
		w = OSD_ROW;
	for (n = 0; s[n] && n < OSD_MAX; n++) {
		glyph_p a = g[n] = glyph_bytes(font, (unsigned char)s[n]);

		runs[n].k = runs[n].left = 0;
		runs[n].w = a ? 1 + (a[1] >> 4) + 16 * a[2] : 0;              /* live-view cells: at most 20 x 22 */
		runs[n].h = a ? 1 + a[0] : 0;                                  /* so the height's high nibble is 0 */
		if (adv)
			at[n] = n * adv;
		else if (!a)
			pen += OSD_SPACE;
		else {                                     /* ink spacing: this glyph's first column on the last one drawn */
			unsigned lo, hi;

			ink(a, runs[n].w, runs[n].h, crop, &lo, &hi);
			if (lo > hi)
				lo = hi = 0;
			at[n] = pen - lo;
			pen = at[n] + hi;
		}
	}
	for (row = 0; row < h; row++) {
		volatile unsigned char *p = &PLANE[(y + row) * PLANE_PITCH + x];

		for (i = 0; i < n; i++)
			if (row < runs[i].h)
				glyph_row(g[i], &runs[i], at[i], crop, w);
		for (col = 0; col < w; col++) {
			p[col] = row_buf[col];
			row_buf[col] = 0;
		}
	}
	return x + (adv ? n * adv : pen + 1);
}
