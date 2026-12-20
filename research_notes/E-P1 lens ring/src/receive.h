/* Observe the wake at UI receive, before the optional event filter. */
#define UI_RECEIVE
#include "aperture.h"

enum { OTHER_UI = 9, FOCUS_CHANGED, INELIGIBLE, OTHER_TABLE, DEADLINE = 16 };

static CONTROL unsigned interruption(void)
{
	if (!continuing())
		return C6 != st.start ? FOCUS_CHANGED : INELIGIBLE;
	return st.age >= DEADLINE ? EXPIRED : NONE;
}

static CONTROL void av_expire(void)
{
	if (!pending(st.ticket))
		return;
	st.age++;
	unsigned reason = interruption();
	if (reason && pending(st.ticket))
		st.ticket = reason;
}

/* Only the 04020060 event returning to the ordinary shooting loop.
 * A menu or half-press receiver can report its PC but cannot step.
 * Claim before any stock call; let the original event pass through. */
CONTROL void av_receive(unsigned caller)
{
	unsigned direction = st.ticket;
	if (!pending(direction) || st.state != FINISHED)
		return;
	st.ticket = BLOCKED;
	st.caller = caller;
	unsigned context = H(0x6023FDCC);
	st.context = context;
	if (caller != SHOOTING_RETURN) {
		st.ticket = OTHER_UI;
		return;
	}
	if ((context != 2000 && context != 4) || RW(0x601E5994) != 0x02030040)
		return;
#ifdef SHOOTING_TABLE
	unsigned table = av_table();
	if (table != SHOOTING_TABLE) {
		st.result = table;
		st.ticket = OTHER_TABLE;
		return;
	}
#endif
	unsigned reason = interruption();
	if (reason) {
		st.ticket = reason;
		return;
	}
	st.result = av_step(direction);
#ifdef REPEAT_WINDOWS
	if (!st.result) {
		if (direction == NEXT)
			st.clockwise++;
		else
			st.reverse++;
	}
#endif
	st.ticket = direction == NEXT ? DID_NEXT : DID_PREV;
}
