/* #117: read-only private status on any native lens, for the 45/25mm.
 * No identity whitelist and no 60 01 enable: the only requests are
 * C1 02 00 00 (capability) then C1 00 00 06 (private status) while
 * A + plain S-AF is idle. An empty list stops the trial. */
#define ANY_LENS
#define ROWS 10
#include "private.h"

enum { WAIT, QUEUED, SENT, ERROR, MISSING, INVALID, OTHER, READY, FINISHED, INTERRUPTED };
#define C6 H(0x601E75C6)

static volatile struct {
	struct message msg;
	unsigned state, next, error, dwell, passes, submitted, cap, status, ack, length;
	unsigned count, pos, neg, zero, absent, last, up, down, start, changes, stop;
} st = {0};

/* Only the message completion can release the busy state. A missing reply
 * or transport error terminates the window; no retry, including on timeout. */
static void done(unsigned status)
{
	st.error = status;
	st.state = status ? ERROR : st.next;
}

void ring_sample(void)
{
	unsigned state = st.state;
	st.passes++;
	if (state == QUEUED || state == SENT) {
		if (!eligible())
			st.stop = 1;
		if (C6 != st.start)
			st.changes++;
		return;
	}
	if (state != WAIT && state != READY)
		return;
	if (st.stop || !eligible()) {
		st.dwell = 0;
		if (state == READY)
			st.state = INTERRUPTED;
		return;
	}
	if (state == READY && C6 != st.start)
		st.changes++;
	if (++st.dwell != (state == WAIT ? 12 : 4))
		return;
	st.dwell = 0;
	if (state == WAIT)
		st.start = C6;
	st.msg.done = done;
	st.msg.type = 5;
	st.msg.one = 1;
	st.msg.mode = 0x50;
	st.next = MISSING;
	st.state = QUEUED;
	cap_enqueue(&st.msg);
}

/* Reuse only our tagged mode-50 arm. The queue message parameter stays
 * zero: the private parameter is set in the wire descriptor alone. */
unsigned prepare(struct request *l)
{
	if (l->work->message != &st.msg)
		return 0;
	l->buf = 0;
	if (st.state != QUEUED || st.msg.done != done || l->work->data != &st.msg.mode ||
	    st.msg.param || st.stop || !eligible()) {
		st.msg.done = done;
		return 0x7001;
	}
	l->buf = cap_alloc(8224);
	if (!l->buf)
		return 0x7002;
	l->reply = cap_reply;
	l->link = 0;
	l->transport = 0;
	l->phase = 0;
	l->command = 0xC1;
	l->page = st.cap ? 0 : 2;
	l->param = st.cap ? 0x0600 : 0;
	l->ack = 0xFFFF;
	l->length = 0;
	st.submitted++;
	st.state = SENT;
	return 1;
}

/* Any nonzero single function word earns one private status window.
 * The 45mm's empty list and a zero word end here without a poll. */
static unsigned capability(const byte *p, unsigned len)
{
	if (len == 2 && !p[0])
		return OTHER;
	if (len != 6 || p[0] != 1)
		return INVALID;
	st.cap = word(p + 1);
	return st.cap ? READY : OTHER;
}

/* Fixed 0600, N=1 only. Absent is distinct from a reported zero.
 * Keep independent magnitudes so a return turn cannot erase motion. */
static unsigned sample(const byte *p, unsigned len)
{
	int delta;
	if (len < 35)
		return INVALID;
	st.status = word(p + 30);
	if (!(st.status & 1))
		st.absent++;
	else {
		if (len < 37)
			return INVALID;
		delta = (short)(p[34] | p[35] << 8);
		if (delta)
			st.last = delta;
		if (delta > 0) {
			st.pos++;
			st.up += delta;
		} else if (delta < 0) {
			st.neg++;
			st.down -= delta;
		} else
			st.zero++;
	}
	return ++st.count == 64 ? FINISHED : READY;
}

static unsigned parse(const struct request *l)
{
	const byte *p = l->buf;
	unsigned i, len = l->length;
	byte sum = 0;
	if (l->link || l->command != 0xC1 || len < 2 || len > 8224)
		return INVALID;
	for (i = 0; i < len - 1; i++)
		sum += p[i];
	if (sum != p[i])
		return INVALID;
	if (st.cap) {
		if (l->page || l->param != 0x0600 || l->ack != 0xC7)
			return INVALID;
		return sample(p, len);
	}
	if (l->page != 2 || l->param || l->ack != 0xC3)
		return INVALID;
	return capability(p, len);
}

void capture(unsigned status, const struct request *l)
{
	if (st.state != SENT)
		return;
	st.ack = l->ack;
	st.length = l->length;
	if (!status)
		st.next = !st.stop && eligible() ? parse(l) : INTERRUPTED;
}

void ring_draw(void)
{
	clear_shadow();
	line(0, "P25 ID", H(0x601E9B52), st.passes);
	line(1, "ST ER ", st.state, st.error);
	line(2, "TX N  ", st.submitted, st.count);
	line(3, "W1 SW ", st.cap, st.status);
	line(4, "AK LN ", st.ack, st.length);
	line(5, "+  -  ", st.pos, st.neg);
	line(6, "ZE NA ", st.zero, st.absent);
	line(7, "UP DN ", st.up, st.down);
	line(8, "NZ GT ", st.last, H(0x601E9B36));
	line(9, "C6 CH ", C6, st.changes);
}
