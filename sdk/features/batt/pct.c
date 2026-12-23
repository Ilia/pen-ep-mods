/* #42 stage B: the battery percentage (docs/specs/issue-42-battery-percentage.md 4.3), from the samples the capture stub
 * (batt_cap.S) records, about one every 2.5 minutes in live view. An estimate, until a full discharge log exists:
 *   - a straight line from BATT_LOW (1 %) to BATT_FULL (100 %). The owner's camera, live view on (2026-12-23): 740 just
 *     charged, 716 about 20 minutes later, which this line reads as 97 % and 85 %: about two hours of live view a charge;
 *   - the first sample shows at once; from the third on, the median of the last three, so one low reading (the flash
 *     charging) does not count;
 *   - never higher than what was shown since power-on, and at most BATT_WARN while the stock level is 1, so the number never
 *     contradicts the camera's own warning. Shown only on battery power (class 512).
 * This build has no batt.c: the stub's three cells are defined here. Reads them and two stock cells; writes only its own
 * state and, in bpct_draw, its rect. */
#include "../ov/ov.h"
#include "pct.h"

/* written only by the capture stub, in the battery task; the image's values mean "no sample yet" */
volatile unsigned short batt_raw = 0xFFFF;
volatile unsigned char batt_mode = 0, batt_seq = 0;
/* 1 while our number is on the plane: the stock icon gives way (mark.S); every other state of the widget clears it */
volatile unsigned char batt_hide = 0;

static unsigned short last[3] = {0, 0, 0};
static unsigned char got = 0, seq = 0, pct = 0, shown = 0;

unsigned bpct_of(unsigned raw)
{
	if (raw >= BATT_FULL)
		return 100;
	if (raw <= BATT_LOW)
		return 1;
	return 1 + (raw - BATT_LOW) * 99 / (BATT_FULL - BATT_LOW);
}

static unsigned median3(unsigned a, unsigned b, unsigned c)
{
	if (a > b) {
		unsigned t = a;

		a = b;
		b = t;
	}
	return c < a ? a : c > b ? b : c;
}

static void take(unsigned raw)
{
	unsigned p;

	last[0] = last[1];
	last[1] = last[2];
	last[2] = raw;
	if (got < 3)
		got++;
	if (got == 2)                                   /* the first value stays until there are three */
		return;
	p = bpct_of(got == 1 ? raw : median3(last[0], last[1], last[2]));
	if (RB(BATT_LEVEL) == 1 && p > BATT_WARN)
		p = BATT_WARN;
	if (!pct || p < pct)
		pct = p;
}

unsigned bpct_now(void)
{
	unsigned raw = batt_raw;

	if (batt_seq != seq) {
		seq = batt_seq;
		if (raw - 1 < 0x3FF)                    /* 1..1023: 0 and the image's 0xFFFF are no reading */
			take(raw);
	}
	return (RB(BATT_CLASS) | RB(BATT_CLASS + 1) << 8) == 512 ? pct : 0;
}

int bpct_stale(void)
{
	return pct != shown;
}

void bpct_reset(void)
{
	shown = 0;
	batt_hide = 0;
}

/* "NN%" right-aligned by leading spaces, in one call: every pixel of the rect written once */
void bpct_draw(const struct ov_rect *r)
{
	char s[5];
	unsigned v = pct;

	s[0] = v >= 100 ? '1' : ' ';
	s[1] = v >= 10 ? '0' + v / 10 % 10 : ' ';
	s[2] = '0' + v % 10;
	s[3] = '%';
	s[4] = 0;
	osd_text(r->x, r->y, r->w, r->h, BATT_FONT, BATT_ADV, s);
	shown = v;
	batt_hide = 1;
}
