/* #117: one passive comparison per boot. Start with a near S-AF lock
 * in A, without sampling a mode-dial transition as part of the trial. */
#define ROWS 12
#include "private.h"

enum { CHECK, NEAR, SETTLE, REST, GAP1, CW, GAP2, CCW, GAP3, FAR, DONE, STOP };
enum { WIDTH = 30 };
static volatile struct {
	unsigned phase, ticks, ack, length, other, busy, move, focus;
	unsigned count[4], changed[4];
	unsigned near, keys, why, at;
	byte base[WIDTH], bits[4][WIDTH];
} st = {0};

void info_reply(const volatile byte *p, unsigned len)
{
	(void)p;
	(void)len;
	unsigned phase = st.phase;
	if (phase >= SETTLE && phase <= FAR)
		st.other++;
}

/* Compare all payload bytes, excluding the checksum. As in probe 28,
 * a focus departure also counts in the pauses between labelled turns. */
static void __attribute__((noinline)) record(const volatile byte *p, unsigned phase)
{
	unsigned focus = p[28] | p[29] << 8;
	unsigned slot = (phase - REST) >> 1;
	unsigned diff = 0, i;
	if (focus == 0x8000 || (phase != REST && !st.count[0])) {
		st.other++;
		return;
	}
	if (!st.count[0])
		for (i = 0; i < WIDTH; i++)
			st.base[i] = p[i];
	if (p[28] != st.base[28] || p[29] != st.base[29])
		st.move |= phase & 1 ? 1u << slot : 16;
	if (!(phase & 1))
		return;
	if (H(0x6023EC70) || H(0x6023EC74) || RB(0x6023EC76))
		st.busy |= 1u << slot;
	for (i = 0; i < WIDTH; i++) {
		byte delta = p[i] ^ st.base[i];
		if (delta) {
			st.bits[slot][i] |= delta;
			diff |= 1u << i;
		}
	}
	st.focus = focus;
	st.changed[slot] |= diff;
	st.count[slot]++;
}

void poll_reply(const volatile byte *p, unsigned len)
{
	unsigned phase = st.phase;
	unsigned keys = (RB(0x601E5D5C) & 2) | (RB(0x601E5D48) & 1);
	if (phase == CHECK)
		st.near = 0;
	else if (phase == NEAR) {
		/* Require released -> half only -> released. Ignore a shutter
		 * already held at startup. A full press cancels the sequence. */
		if (keys == 3)
			st.near = st.near >= 2 ? 3 : 1;
		else if (keys == 1 && st.near)
			st.near = 2;
		else
			st.near = 0;
	} else if (phase >= REST && phase <= FAR) {
		if (keys != 3)
			st.keys |= phase == FAR && keys == 1 ? 1 : 2;
		if (len == WIDTH + 1)
			record(p, phase);
		else
			st.other++;
	}
	st.length = len;
	st.ack = phase;
}

static unsigned __attribute__((noinline)) gate(void)
{
	if ((half)fw_get(0xC011) != 4) return 1;
	if ((half)fw_get(0xC021)) return 2;
	if ((half)fw_get(0x8DE1)) return 3;
	if (H(0x601E9B30) != 1) return 4;
	if (H(0x601E9B36)) return 5;
	return 0;
}

static void stop(unsigned why)
{
	st.why = why;
	st.at = st.phase;
	st.phase = STOP;
}

static void __attribute__((noinline)) sample(void)
{
	unsigned phase = st.phase;
	if (phase >= DONE)
		return;
	unsigned why = gate();
	if (phase <= NEAR) {
		if (!why && st.length != WIDTH + 1)
			why = 6;
		st.why = why;
		if (why)
			st.phase = CHECK;
		else if (st.ack == phase) {
			if (phase == CHECK)
				st.phase = NEAR;
			else if (st.near == 3)
				st.phase = SETTLE;
		}
	} else if (why)
		stop(why);
}

/* Only bits absent from rest, the opposite turn and the AF control. */
static unsigned unique(unsigned a, unsigned b)
{
	unsigned i, mask = 0;
	for (i = 0; i < WIDTH; i++)
		if (st.bits[a][i] & ~(st.bits[b][i] | st.bits[0][i] | st.bits[3][i]))
			mask |= 1u << i;
	return mask;
}

static void draw(void)
{
	static const char prompts[][7] = {
		"CHECK ", "NEAR  ", "WAIT  ", "REST  ", "STOP  ", "CW    ",
		"STOP  ", "CCW   ", "STOP  ", "FAR AF", "DONE  ", "HALT  "
	};
	unsigned phase = st.phase;
	clear_shadow();
	line(0, "MM FW ", RW(0x601E77F4), H(0x601E7804));
	line(1, "P29 LN", st.ack, st.length);
	line(2, "WHY AT", st.why, st.at);
	line(3, prompts[phase], phase, st.ticks);
	line(4, "REST N", st.count[0], st.changed[0]);
	line(5, "CW N  ", st.count[1], st.changed[1]);
	line(6, "CCW N ", st.count[2], st.changed[2]);
	line(7, "AF N  ", st.count[3], st.changed[3]);
	line(8, "AF MOV", st.busy, st.move);
	line(9, "ERR FC", st.other, st.focus);
	line(10,"KEY C6", st.keys, H(0x601E75C6));
	line(11,"CW CC ", unique(1, 2), unique(2, 1));
	if (phase >= SETTLE && phase <= FAR && st.ack == phase &&
	    (phase != FAR || (st.keys & 1)) && ++st.ticks == 60) {
		st.ticks = 0;
		st.phase++;
	}
}

extern int ov_tick(void);
int __attribute__((section(".beta"))) ring_tick(void)
{
	int result = ov_tick();
	if (RB(0xAF339E03) == 4) {
		sample();
		draw();
	} else if (st.phase >= REST && st.phase < FAR)
		stop(7);
	return result;
}
