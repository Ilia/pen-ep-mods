/* #136 BATTERY % RAW: the panel's redraw key (features/batt/diag.c), from a fresh state, in the simulator and on the host. The
 * panel on the plane is the one to show only while nothing it shows changed: every reading and every maximum or minimum changes
 * the key alone, so do two readings that change together, and so does a field's top bit while the next field's lowest bit is
 * set. The first checks need the power-on state (no sample yet, the gate's minimum still 0xFF), hence a suite of their own.
 *
 * A mutation run (2026-12-25) found that the highest display value going from even to odd (4 -> 5) left the panel stale:
 * the key was the mixed word with bit 0 forced on (`k | 1`), so it lost bit 0 of the last field mixed in (check 5).
 *
 * The exact-value checks 1-4 need the mix itself: mix() below restates diag.c's key() (four rounds of k * 31 + the next word),
 * and the key is the mix, or 1 for a mix of 0 (0 = nothing drawn). Exit 0 = pass, 100 + n = check n first. */
#include "t_common.h"
#include "../features/ov/ov.h"
#include "../features/batt/pct.h"
#include "../features/batt/diag.h"

extern volatile unsigned short batt_raw;            /* the capture stub's cells (pct.c) */
extern volatile unsigned char batt_mode, batt_seq;

static unsigned level = 75, cls = 256, out = 1, ga = 0, gb = 0, gate = 0xFF;   /* class 256: not on battery power, no percentage */

static void cells(void)
{
	RB(BATT_LEVEL) = level;
	RB(BATT_CLASS) = cls & 0xFF;
	RB(BATT_CLASS + 1) = cls >> 8;
	RB(OUTPUT_KIND) = out;
	RB(PLANE_GUARD_A) = ga;
	RB(PLANE_GUARD_B) = gb;
	RB(PLANE_GATE_BYTE) = gate;
}

/* the first word: raw sample, mode, sequence number */
static void first(unsigned v)
{
	batt_raw = v & 0xFFFF;
	batt_mode = v >> 16 & 0xFF;
	batt_seq = v >> 24;
}

/* before any sample: the maxima 0, the gate's minimum 0xFF, no percentage */
static unsigned mix(unsigned k)
{
	k = k * 31 + (level | cls << 8);
	k = k * 31 + (out | gate << 16 | 0xFFu << 24);
	k = k * 31 + (ga | gb << 16);
	return k * 31;
}

/* the first word whose mix is t: mix(k) = k * 31^4 + mix(0), and 31^4 is odd, so it has an inverse mod 2^32 (Newton) */
static unsigned with_mix(unsigned t)
{
	unsigned a = 31u * 31u * 31u * 31u, inv = a, i;

	for (i = 0; i < 5; i++)
		inv *= 2 - a * inv;
	return (t - mix(0)) * inv;
}

static void sample(unsigned display)
{
	cells();
	FK_RETV(fw_display_lcd) = display;
	diag_sample();
	FK_RETV(fw_display_lcd) = 0;
}

/* drawn, then `change` must make the panel stale and `undo` (if any) bring back the drawn one */
#define CHANGES(n, change, undo) do { diag_draw(); check(!diag_stale(), n); change; cells(); check(diag_stale(), n); \
	undo; cells(); check(!diag_stale(), n); } while (0)
/* drawn, then a maximum or minimum moved by a sample: there is no way back */
#define SAMPLED(n, before, display, after) do { diag_draw(); check(!diag_stale(), n); before; sample(display); after; \
	cells(); check(diag_stale(), n); } while (0)

int main(void)
{
	unsigned d = 0;

	fk_reset();
	FK_RETV(fw_display_lcd) = 0;
	cells();
	first(with_mix(0));                                      /* a mix of 0 is key 1, never the 0 of "nothing drawn" */
	check(diag_stale(), 1);
	diag_draw();
	check(!diag_stale(), 2);
	first(with_mix(2));
	check(diag_stale(), 3);
	first(with_mix(1));                                      /* the one pair the never-0 rule joins: mix 0 and mix 1 (keys 1, 1) */
	diag_draw();
	first(with_mix(0));
	check(!diag_stale(), 4);                                 /* (also proves mix() is the key's) */
	diag_reset();
	check(diag_stale(), 4);

	first(712 | 1 << 16 | 1 << 24);                          /* raw 712, mode 1, sequence 1 */
	sample(d = 4);                                           /* the highest display value 4 */
	SAMPLED(5, , d = 5, );                                   /* 4 -> 5 alone: the panel shows D0/4 until redrawn */

	CHANGES(10, batt_raw++, batt_raw--);
	CHANGES(11, batt_raw ^= 0x8000, batt_raw ^= 0x8000);
	CHANGES(12, batt_mode++, batt_mode--);
	CHANGES(13, batt_mode ^= 0x80, batt_mode ^= 0x80);       /* top bit of the mode, the sequence odd */
	CHANGES(14, batt_seq++, batt_seq--);
	CHANGES(15, batt_seq ^= 0x80, batt_seq ^= 0x80);         /* bit 31 of the first word: kept by every round */
	CHANGES(16, level++, level--);
	CHANGES(17, level ^= 0x80, level ^= 0x80);
	CHANGES(18, cls++, cls--);
	CHANGES(19, cls ^= 0x8000, cls ^= 0x8000);
	CHANGES(20, out++, out--);
	CHANGES(21, out ^= 0x80, out ^= 0x80);
	CHANGES(22, gate--, gate++);
	CHANGES(23, gate ^= 0x80, gate ^= 0x80);                 /* top bit of the gate, its minimum (0xFF) odd */
	CHANGES(24, ga++, ga--);
	CHANGES(25, ga ^= 0x80, ga ^= 0x80);
	CHANGES(26, gb++, gb--);

	SAMPLED(30, out = 2, d, out = 1);                        /* the output's maximum 1 -> 2 */
	SAMPLED(31, out = 0x82, d, out = 1);                     /* ... its top bit, the gate odd */
	diag_draw();
	gb = 1;
	cells();
	check(diag_stale(), 32);
	SAMPLED(33, , d, );                                      /* guard B's maximum 0 -> 1 */
	SAMPLED(34, ga = 1, d, ga = 0);                          /* guard A's maximum 0 -> 1 */
	SAMPLED(35, ga = 0x81, d, ga = 0);                       /* ... its top bit, guard B odd */
	CHANGES(36, gb ^= 0x80, gb ^= 0x80);                     /* top bit of guard B, its maximum odd */
	SAMPLED(37, gb = 0x81, d, gb = 1);                       /* guard B's maximum: its top bit */
	SAMPLED(38, gate = 0x7F, d, gate = 0xFF);                /* the gate's minimum 0xFF -> 0x7F: its top bit */
	SAMPLED(39, gate = 0x7E, d, gate = 0xFF);
	SAMPLED(40, , d = 6, );                                  /* the display's maximum 5 -> 6 */

	ga = 1;                                                  /* two readings at once, each pair one that would cancel */
	cells();
	CHANGES(41, (batt_raw++, level += 31), (batt_raw--, level -= 31));
	CHANGES(42, (batt_raw++, level--), (batt_raw--, level++));
	CHANGES(43, (level++, out += 31), (level--, out -= 31));
	CHANGES(44, (level++, out--), (level--, out++));
	CHANGES(45, (out++, ga += 31), (out--, ga -= 31));
	CHANGES(46, (out++, ga--), (out--, ga++));
	SAMPLED(47, ga++, d += 31, );                            /* guard A + 1 and the display's maximum + 31 */
	SAMPLED(48, ga--, d += 1, );                             /* guard A - 1 and the display's maximum + 1 */
	return fails;
}
