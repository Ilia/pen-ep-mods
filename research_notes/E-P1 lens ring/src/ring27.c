/* #117: passive, cross-maker comparison of stock live-view replies.
 * LV owns the prompts. The dispatcher alone writes the measurements. */
#define ROWS 14
#include "private.h"

enum { WAIT, ARM, SETTLE, REST, GAP1, CW, GAP2, CCW, GAP3, AF, DONE, STOP };
enum { WIDTH = 30 };
static volatile struct {
	unsigned phase, ticks, ack, length, other, busy, move, focus;
	unsigned count[4], changed[4];
	unsigned activity[4];
	byte base[WIDTH], bits[4][WIDTH];
#ifdef CONTACT
	unsigned keys;
#endif
} st = {0};

void info_reply(const volatile byte *p, unsigned len)
{
	/* Fresh lens information during a trial invalidates the comparison. */
	(void)p;
	(void)len;
	unsigned phase = st.phase;
	if (phase >= SETTLE && phase <= AF)
		st.other++;
}

static void reset(void)
{
	unsigned i, j;
	st.other = st.busy = st.move = st.focus = 0;
#ifdef CONTACT
	st.keys = 0;
#endif
	for (i = 0; i < 4; i++) {
		st.count[i] = st.changed[i] = st.activity[i] = 0;
		for (j = 0; j < WIDTH; j++)
			st.bits[i][j] = 0;
	}
}

static void record(const volatile byte *p, unsigned slot)
{
	unsigned i, active = 0;
	if (H(0x6023EC70) || H(0x6023EC74) || RB(0x6023EC76))
		st.busy |= 1u << slot;
	if (!st.count[0] && !slot) {
		for (i = 0; i < WIDTH; i++)
			st.base[i] = p[i];
	}
	/* One common baseline also catches motion between the prompts. */
	st.focus = p[28] | p[29] << 8;
	if (p[28] != st.base[28] || p[29] != st.base[29])
		st.move |= 1u << slot;
	for (i = 0; i < WIDTH; i++) {
		unsigned diff = p[i] ^ st.base[i];
		if (diff) {
			active = 1;
			st.bits[slot][i] |= diff;
			st.changed[slot] |= 1u << i;
		}
	}
	st.activity[slot] += active;
	st.count[slot]++;
}

void poll_reply(const volatile byte *p, unsigned len)
{
	unsigned phase = st.phase;
	if (phase == ARM && st.ack != ARM)
		reset();
	if (phase >= REST && phase <= AF) {
#ifdef CONTACT
		/* Cached, active-low shutter contacts. Keep polling during
		 * AF even if a half-press temporarily hides the compositor. */
		unsigned keys = (RB(0x601E5D5C) & 2) | (RB(0x601E5D48) & 1);
		if (keys != 3)
			st.keys |= phase == AF && keys == 1 ? 1 : 2;
#endif
		/* 0601: 30 data bytes and a checksum. Never infer the layout
		 * of a different reply or include its checksum as sensor data. */
		if (len != WIDTH + 1 || (p[28] == 0 && p[29] == 0x80) ||
		    (phase != REST && !st.count[0]))
			st.other++;
		else if (phase & 1)
			record(p, (phase - REST) >> 1);
		else if (p[28] != st.base[28] || p[29] != st.base[29])
			st.move |= 16;
	}
	st.length = len;
	st.ack = phase;
}

static void ring_sample(void)
{
	unsigned mode = (half)fw_get(0xC011);
	if (mode == 3) {
		st.phase = ARM;
		st.ticks = 0;
	} else if (st.phase >= ARM && st.phase <= AF) {
		if (mode != 4 || (half)fw_get(0xC021) || (half)fw_get(0x8DE1) ||
		    H(0x601E9B30) != 1 || H(0x601E9B36))
			st.phase = STOP;
		else if (st.phase == ARM && st.ack == ARM)
			st.phase = SETTLE;
	}
}

/* Exclude bits also seen at rest or during AF, not entire noisy bytes.
 * These are candidates for follow-up, never exposure commands. */
static unsigned unique(unsigned a, unsigned b)
{
	unsigned i, mask = 0;
	for (i = 0; i < WIDTH; i++)
		if (st.bits[a][i] & ~(st.bits[b][i] | st.bits[0][i] | st.bits[3][i]))
			mask |= 1u << i;
	return mask;
}

static void ring_draw(void)
{
	static const char prompts[][7] = {
		"GO P  ", "GO A  ", "WAIT  ", "REST  ", "STOP  ", "CW    ",
		"STOP  ", "CCW   ", "STOP  ", "AF NOW", "DONE  ", "RETRY "
	};
	unsigned phase = st.phase;
	clear_shadow();
	/* The stock mode icon can cover the first three labels. */
	line(0, "MM FW ", RW(0x601E77F4), H(0x601E7804));
#ifdef CONTACT
	line(1, "P28 LN", st.ack, st.length);
#else
	line(1, "P27 LN", st.ack, st.length);
#endif
	line(2, "ID MK ", H(0x601E9B52), H(0x601E77C8));
	line(3, prompts[phase == ARM && st.ack != ARM ? WAIT : phase], phase, st.ticks);
	line(4, "REST N", st.count[0], st.changed[0]);
	line(5, "CW N  ", st.count[1], st.changed[1]);
	line(6, "CCW N ", st.count[2], st.changed[2]);
	line(7, "AF N  ", st.count[3], st.changed[3]);
	line(8, "AF MOV", st.busy, st.move);
	line(9, "ERR FC", st.other, st.focus);
	line(10,"CW CC ", unique(1, 2), unique(2, 1));
#ifdef CONTACT
	line(11,"KEY GT", st.keys, H(0x601E9B36));
#else
	line(11,"CAP GT", RW(0x601E77C4), H(0x601E9B36));
#endif
	line(12,"C6 DR ", H(0x601E75C6), RB(0x601E9B3A));
	line(13,"ON REV", st.activity[1], st.activity[2]);
	/* Count only visible passes. Don't outrun the reply dispatcher. */
	if (phase >= SETTLE && phase <= AF && st.ack == phase &&
#ifdef CONTACT
	    (phase != AF || (st.keys & 1)) && ++st.ticks == 60) {
#else
	    ++st.ticks == ((phase & 1) ? 150 : 60)) {
#endif
		st.ticks = 0;
		st.phase++;
	}
}

/* Wrap beta 1's ov_tick. Its BATTERY % box starts at x=280, just
 * past our last column. Let the compositor own all clears and shows. */
extern int ov_tick(void);
int __attribute__((section(".beta"))) ring_tick(void)
{
	int result = ov_tick();
	if (RB(0xAF339E03) == 4) {
		ring_sample();
		ring_draw();
	} else if (st.phase >= REST && st.phase < AF)
		st.phase = STOP;
	return result;
}
