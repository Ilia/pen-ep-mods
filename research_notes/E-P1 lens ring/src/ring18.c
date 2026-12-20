/* Live, bounded A-mode session for the original 17mm 1.1. */
#define PROBE_LABEL "P18 GT"
#define SHOOTING_RETURN 0x6F3BA231
#define SHOOTING_TABLE 0x6F4B1988
#define LIVE_STEPS
#define ACTIVE_READS 1024
#define PASS_LIMIT 1024
extern unsigned av_table(void);
#include "receive.h"

/* Reject a reversal, stale wake, or teardown while the UI checked
 * its table. Only the UI task calls the stock stepper. */
static CONTROL unsigned fresh(unsigned direction)
{
	unsigned count = st.count;
	if (st.state != READY || st.stop || count >= ACTIVE_READS || count - st.posted > 4)
		return 0;
	return direction == NEXT ? st.pos == st.seen_pos : st.neg == st.seen_neg;
}

/* LV consumes differences, never signed magnitude. A quiet or mixed
 * pass breaks a run. Spend the whole run on one step: no catch-up. */
static CONTROL void motion(unsigned pos, unsigned neg)
{
	unsigned up = pos - st.seen_pos, down = neg - st.seen_neg;
	unsigned direction = down ? NEXT : PREV;
	st.seen_pos = pos;
	st.seen_neg = neg;
	if ((!up && !down) || (up && down)) {
		st.streak = 0;
		return;
	}
	if (st.sign != direction)
		st.streak = 0;
	st.sign = direction;
	st.streak += up + down;
	if (st.streak < 8 || st.cooldown)
		return;
	st.streak = 0;
	st.cooldown = 4;
	st.age = 0;
	st.posted = st.count;
	av_post(direction);
}

static CONTROL void live_tick(void)
{
	if (st.state != READY || st.stop || st.count >= ACTIVE_READS)
		return;
	av_expire();
	unsigned ticket = st.ticket;
	if (pending(ticket) || ticket == CLAIMED)
		return;
	if (ticket >= NO_QUEUE || st.result || st.clockwise + st.reverse >= 12) {
		st.stop = 1;
		return;
	}
	if (st.cooldown)
		st.cooldown--;
	motion(st.pos, st.neg);
}
