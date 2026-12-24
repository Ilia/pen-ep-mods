/* #17 active film name (docs/specs/issue-17-film-name-screen.md): the name of the look that live view and the JPEG use,
 * read from the same text entry as the menus, so a name from the card (LOOKS/ARTn.LUT) shows as it does there.
 * The active look follows the rule of v25's mode stub 0x6F1B2200, through the stock settings getter: an ART code is the
 * look itself; in P / A / S / M a Picture Mode from PICTURE_FIRST on selects one. Stills only: movie codes 78..83 show no name.
 * Only while the camera's language is English (#164): FILM_TEXTS is the English pack's table, and another language's pack is
 * loaded over the same RAM, where those entries hold pack data (the emulator faulted in Japanese and Chinese). The loaded pack's
 * header word FILM_PACK is its own table, FILM_TEXTS only for English (all 34 packs, research_notes/E-P1 language audit/); a
 * body without one (FILM_PACK 0) never shows a name.
 * Writes only its own state and, in film_draw, its layout rect. */
#include "../ov/ov.h"
#include "film.h"

#define PRM_MODE    0xC011u           /* shooting mode code: 3..6 = P A S M, 69..74 = ART */
#define PRM_PICTURE 0x9481u           /* Picture Mode, PICTURE_FIRST.. = the six looks */

static const unsigned char by_picture[6] = {70, 69, 71, 72, 74, 73};     /* the table at 0x6F1B2260 */
static const unsigned char text_id[6] = {FILM_TEXT_ID0, FILM_TEXT_ID0 + 3, FILM_TEXT_ID0 + 2, FILM_TEXT_ID0 + 4, FILM_TEXT_ID0 + 1, FILM_TEXT_ID0 + 5};   /* codes 69..74 (E-P1 film name EXIF/README.md) */

static unsigned char shown = 0;       /* code of the name on the plane, 0 = none */

static unsigned half(unsigned a)
{
	return RB(a) | RB(a + 1) << 8;
}

/* the English pack is loaded */
static int english(void)
{
	return FILM_PACK && RW(FILM_PACK) == FILM_TEXTS;
}

/* 69..74 while a look is active and the language is English, else 0 */
unsigned film_code(void)
{
	unsigned c;

	if (!english())
		return 0;
	c = fw_get(PRM_MODE) & 0xFF;

	if (c >= 3 && c <= 6) {
		unsigned p = (fw_get(PRM_PICTURE) & 0xFF) - PICTURE_FIRST;

		return p < 6 ? by_picture[p] : 0;
	}
	return c >= 69 && c <= 74 ? c : 0;
}

/* the text record {u16 n, u16 1, n x UTF-16} as at most FILM_MAX characters, as in the menu: '&' becomes '+' (the
 * camera's live-view fonts have no '&'), a..z capitals (font 9 has none), any other non-ASCII character '?'; one the
 * font lacks is a gap. Returns the length, 0 for a record that is not one */
unsigned film_name(unsigned code, char *out)
{
	unsigned rec, n, i;

	if (!english())
		return 0;
	rec = RW(FILM_TEXTS + 16 * text_id[code - 69]);
	n = half(rec);
	if (n - 1 >= 31)
		return 0;
	if (n > FILM_MAX)
		n = FILM_MAX;
	for (i = 0; i < n; i++) {
		unsigned c = half(rec + 4 + 2 * i);

		out[i] = c == '&' ? '+' : c >= 'a' && c <= 'z' ? c - 32 : c >= 0x20 && c < 0x7F ? c : '?';
	}
	out[n] = 0;
	return n;
}

void film_reset(void)
{
	shown = 0;
}

int film_stale(void)
{
	return film_code() != shown;
}

void film_draw(const struct ov_rect *r)
{
	char name[FILM_MAX + 1];
	unsigned y, code = film_code();

	for (y = 0; y < r->h; y++) {                        /* the box is even for the marks body, the text FILM_INDENT columns in */
		PLANE[(r->y + y) * PLANE_PITCH + r->x] = 0;
		PLANE[(r->y + y) * PLANE_PITCH + r->x + 1] = 0;
	}
	osd_text(r->x + FILM_INDENT, r->y, r->w - FILM_INDENT, r->h, FILM_FONT, FILM_ADV, code && film_name(code, name) ? name : "");
	shown = code;
}
