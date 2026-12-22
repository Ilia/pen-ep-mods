/* #42 stage A: the battery diagnostic widget (docs/specs/issue-42-battery-percentage.md 4.2). The capture stub
 * (batt_cap.S) records every stock battery sample; the compositor (features/ov built with OV_WITH_BATT) draws one line
 * `RRRRR M SSS LLL C` in the BATT rect: raw A/D (u16, decimal), mode, sample counter, stock level (100 / 75 / 50 / 1),
 * class (1 = 256, 2 = 512, - = anything else). Each value is right-aligned in its field; a mode over 9 shows '-'.
 * Nothing here writes stock state. */
#include "../ov/ov.h"

/* written only by the capture stub, in the battery task; the image's values mean "no sample yet" */
volatile unsigned short batt_raw = 0xFFFF;
volatile unsigned char batt_mode = 0, batt_seq = 0;

static unsigned drawn = 0xFFFFFFFF;   /* key() of the line on the plane */
static char line[18] = "";            /* in .data, not on the live-view task's stack */

static unsigned cls(void)
{
	return RB(BATT_CLASS) | RB(BATT_CLASS + 1) << 8;
}

static unsigned key(void)
{
	return batt_seq | RB(BATT_LEVEL) << 8 | cls() << 16;
}

int batt_stale(void)
{
	return key() != drawn;
}

/* v right-aligned in w characters, then a space. Only the one-character fields (mode, class) can be too narrow: raw is a
 * u16 in 5, the counter and the level are u8 in 3; such a field shows '-' */
static char *field(char *p, unsigned v, unsigned w)
{
	unsigned i = w;

	do {
		p[--i] = '0' + v % 10;
		v /= 10;
	} while (v && i);
	while (i)
		p[--i] = ' ';
	if (v)
		p[0] = '-';
	p[w] = ' ';
	return p + w + 1;
}

void batt_line(char *s)
{
	unsigned c = cls();

	s = field(s, batt_raw, 5);
	s = field(s, batt_mode, 1);
	s = field(s, batt_seq, 3);
	s = field(s, RB(BATT_LEVEL), 3);
	s = field(s, c == 256 ? 1 : c == 512 ? 2 : 10, 1);
	s[-1] = 0;
}

/* the key first: a sample that lands while the line is formatted is drawn again on the next pass */
void batt_draw(const struct ov_rect *r)
{
	drawn = key();
	batt_line(line);
	sdk_text(r->x, r->y, 2, 1, line);
}
