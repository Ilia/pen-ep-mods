/* One stock aperture step per boot, after the lens trial is over. */
#define APERTURE_TRIAL
#define SET_SUM 0x12
#define CLEAR_SUM 0x02
#define PROBE_LABEL "P14 GT"
static void av_expire(void);
static void av_request(void);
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
static CONTROL void av_request(void)
{
	unsigned queue = RW(0x601E5988);
	unsigned message[] = {0, 0x04020060, 0};
	struct { unsigned *data; unsigned length, timeout; } req = {message, sizeof message, 0};
	unsigned direction;
	if (st.neg >= 8 && st.pos <= 1)
		direction = NEXT;
	else if (st.pos >= 8 && st.neg <= 1)
		direction = PREV;
	else
		return;
	if (!queue || RW(0x601E5994) != 0x02030040) {
		st.ticket = NO_QUEUE;
		return;
	}
	st.ticket = direction;
	if (av_wake(queue, &req) < 0 && pending(st.ticket))
		st.ticket = SEND_FAILED;
}

static CONTROL void av_expire(void)
{
	if (pending(st.ticket) && (++st.age >= 8 || !continuing()))
		st.ticket = EXPIRED;
}

/* Only the main shooting UI's 04020060 handler can consume a ticket.
 * Claim before calling stock. Do not touch either physical jog counter. */
CONTROL void av_apply(void)
{
	unsigned direction = st.ticket;
	if (!pending(direction) || st.state != FINISHED)
		return;
	st.ticket = BLOCKED;
	unsigned context = H(0x6023FDCC);
	if ((context != 2000 && context != 4) || RW(0x601E5994) != 0x02030040 ||
	    !continuing() || st.age >= 8)
		return;
	st.result = av_step(direction);
	st.ticket = direction == NEXT ? DID_NEXT : DID_PREV;
}
