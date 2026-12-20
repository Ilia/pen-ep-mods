/* Post a wake to the shooting UI; the LV task never steps an item. */
#define APERTURE_TRIAL
#define SET_SUM 0x12
#define CLEAR_SUM 0x02
static void av_expire(void);
#ifndef LIVE_STEPS
static void av_request(void);
#endif
#include "rotation.h"

enum { NONE, NEXT, PREV, DID_NEXT, DID_PREV, NO_QUEUE, SEND_FAILED, EXPIRED, BLOCKED };
extern int av_wake(unsigned queue, const void *request);
extern unsigned av_step(unsigned direction);

static unsigned pending(unsigned ticket)
{
	return ticket == NEXT || ticket == PREV;
}

/* MOV task. Only count separate signed replies, never delta magnitude.
 * Allow the isolated positive sample seen at rest, reject mixed turns. */
#ifdef LIVE_STEPS
static CONTROL void av_post(unsigned direction)
#else
static CONTROL void av_request(void)
#endif
{
	unsigned queue = RW(0x601E5988);
	unsigned message[] = {0, 0x04020060, 0};
	struct { unsigned *data; unsigned length, timeout; } req = {message, sizeof message, 0};
#ifndef LIVE_STEPS
	unsigned direction;
	if (st.neg >= 8 && st.pos <= 1)
		direction = NEXT;
	else if (st.pos >= 8 && st.neg <= 1)
		direction = PREV;
	else
		return;
#endif
	if (!queue || RW(0x601E5994) != 0x02030040) {
		st.ticket = NO_QUEUE;
		return;
	}
	st.ticket = direction;
	if (av_wake(queue, &req) < 0 && pending(st.ticket))
		st.ticket = SEND_FAILED;
}
