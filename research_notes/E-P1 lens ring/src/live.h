/* Live, bounded A-mode control for the original 17mm 1.1. */
#define SHOOTING_RETURN 0x6F3BA231
#define SHOOTING_TABLE 0x6F4B1988
#define LIVE_STEPS
#define ACTIVE_READS 1024
#ifndef PASS_LIMIT
#define PASS_LIMIT 1024
#endif
#ifndef SESSION_LIMIT
#define SESSION_LIMIT 12
#endif
extern unsigned av_table(void);
#include "receive.h"

/* Reject a reversal, stale wake, or teardown while the UI checked
 * its table. Only the UI task calls the stock stepper. */
static CONTROL unsigned fresh(unsigned direction)
{
#ifdef AFTER_RELEASE
	if (shutter_keys() != 3)
		return 0;
#endif
	unsigned count = st.count;
	if (st.state != READY || st.stop || count >= ACTIVE_READS || count - st.posted > 4)
		return 0;
	return direction == NEXT ? st.pos == st.seen_pos : st.neg == st.seen_neg;
}

/* LV consumes differences, never signed magnitude. Only a new
 * single-direction pass can spend a run: no catch-up at rest. */
static CONTROL void motion(unsigned pos, unsigned neg)
{
	unsigned up = pos - st.seen_pos, down = neg - st.seen_neg;
	unsigned direction = down ? NEXT : PREV;
	st.seen_pos = pos;
	st.seen_neg = neg;
#ifdef REPEAT_WINDOWS
	if (!up && !down)
		return;
	/* A slow turn can skip two display updates. Don't bridge a
	 * longer pause, a mixed sample or a change in direction. */
	unsigned gap = st.passes - st.last_motion;
	if (gap > 3)
		st.streak = 0;
	if (gap > 8)
		st.burst = 0;
	st.last_motion = st.passes;
	if ((up && down) || st.burst >= 12) {
#else
	if ((!up && !down) || (up && down)) {
#endif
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
#ifdef REPEAT_WINDOWS
	st.burst++;
#endif
	av_post(direction);
}

#ifdef REPEAT_WINDOWS
/* A wake carries no direction. Retire only its expired ticket and
 * discard every sample accumulated while the UI was behind. A later
 * wake must find a new, independently qualified, still fresh ticket. */
static CONTROL void discard_expired(void)
{
	st.dropped++;
	st.seen_pos = st.pos;
	st.seen_neg = st.neg;
	st.ticket = NONE;
}
#endif

static CONTROL void live_tick(void)
{
	if (st.state != READY || st.stop || st.count >= ACTIVE_READS)
		return;
	av_expire();
	unsigned ticket = st.ticket;
	if (pending(ticket) || ticket == CLAIMED)
		return;
#ifdef REPEAT_WINDOWS
	if (ticket == EXPIRED) {
		discard_expired();
		return;
	}
#endif
	if (ticket >= NO_QUEUE || st.result
#if SESSION_LIMIT
	    || st.clockwise + st.reverse >= SESSION_LIMIT
#endif
	) {
		st.stop = 1;
		return;
	}
	if (st.cooldown)
		st.cooldown--;
	motion(st.pos, st.neg);
}
