/* #117: original 17/1.8 v1.1. Two read-only C1 02 inquiries per boot.
 * Page 1 describes the ring counter; neither page enables it. */
#define ROWS 10
#include "private.h"

enum { WAIT, QUEUED, SENT, ERROR, MISSING, INVALID, OTHER, READY, MATCH, INTERRUPTED };
#define INFO RW(0x601E77C4)
#define FOCAL RW(0x601E77F4)
#define SERIAL ((volatile unsigned *)0x601E77F8)
#define VERSION H(0x601E7804)
#define C6 H(0x601E75C6)
#define CAP17 0x20000001u

static volatile struct {
	struct message msg;
	unsigned state, next, error, dwell, stop, submitted, cap, data;
	unsigned ack, length, serial[3], start;
} st = {0};

static unsigned active(void)
{
	return eligible() && INFO == 0x34100 && FOCAL == 0x00110011 &&
	       VERSION == 0x1100 && !(RW(0x601E75A4) & 0x10010000);
}

static unsigned unchanged(void)
{
	unsigned i;
	for (i = 0; i < 3; i++)
		if (SERIAL[i] != st.serial[i])
			return 0;
	return !st.stop && active() && st.start == C6;
}

/* Only completion releases the message, even on immediate rejection. */
static void done(unsigned status)
{
	st.error = status;
	st.state = status ? ERROR : st.next;
}

void ring_sample(void)
{
	unsigned i, state = st.state;
	if (state == WAIT) {
		if (!active()) {
			st.dwell = 0;
			return;
		}
		if (++st.dwell != 12)
			return;
		for (i = 0; i < 3; i++)
			st.serial[i] = SERIAL[i];
		st.start = C6;
	} else if (state == READY) {
		if (!unchanged()) {
			st.state = INTERRUPTED;
			return;
		}
	} else {
		if ((state == QUEUED || state == SENT) && !unchanged())
			st.stop = 1;
		return;
	}
	st.msg.done = done;
	st.msg.type = 5;
	st.msg.one = 1;
	st.msg.mode = 0x50;
	st.next = MISSING;
	st.state = QUEUED;
	cap_enqueue(&st.msg);
}

unsigned prepare(struct request *l)
{
	unsigned page = st.submitted;
	if (l->work->message != &st.msg)
		return 0;
	l->buf = 0;
	if (st.state != QUEUED || st.msg.done != done || l->work->data != &st.msg.mode ||
	    st.msg.param || !unchanged() || page > 1 || (page && st.cap != CAP17)) {
		st.msg.done = done;
		return 0x7001;
	}
	l->buf = cap_alloc(8224);
	if (!l->buf)
		return 0x7002;
	l->reply = cap_reply;
	l->phase = 0;
	l->command = 0xC1;
	l->page = 2;
	l->param = page;
	l->ack = 0xFFFF;
	l->length = 0;
	st.submitted++;
	st.state = SENT;
	return 1;
}

static unsigned parse(const struct request *l)
{
	const byte *p = l->buf;
	unsigned i, page = st.submitted - 1, len = l->length;
	byte sum = 0;
	if (l->link || l->command != 0xC1 || l->page != 2 || l->param != page ||
	    l->ack != 0xC3 + page || len != (page ? 5 : 6))
		return INVALID;
	for (i = 0; i < len - 1; i++)
		sum += p[i];
	if (sum != p[i])
		return INVALID;
	if (page) {
		st.data = word(p);
		return st.data == 0x01040B0Bu ? MATCH : OTHER;
	}
	if (p[0] != 1)
		return INVALID;
	st.cap = word(p + 1);
	return st.cap == CAP17 ? READY : OTHER;
}

void capture(unsigned status, const struct request *l)
{
	if (status)
		return;
	st.ack = l->ack;
	st.length = l->length;
	st.next = unchanged() ? parse(l) : INTERRUPTED;
}

void ring_draw(void)
{
	clear_shadow();
	line(0, "P11 GT", st.state, H(0x601E9B36));
	line(1, "FW FL ", VERSION, FOCAL);
	line(2, "ID IN ", H(0x601E9B52), INFO);
	line(3, "TX ER ", st.submitted, st.error);
	line(4, "AK LN ", st.ack, st.length);
	line(5, "W1 P1 ", st.cap, st.data);
	line(6, "LO HI ", st.data & 0xFFFF, st.data >> 16);
	line(7, "C6 C0 ", C6, st.start);
	line(8, "LK LI ", H(0x601E9B30), H(0x601E77C8));
	line(9, "A4 DW ", RW(0x601E75A4), st.dwell);
}
