/* #117: original 17/1.8, one cold-start encoder subscription. See §23.
 * Only LV queues work. Only completion releases a queued message.
 * The stock lens task serializes timer and control descriptors. */
#define ROWS 11
#include "private.h"

enum { WAIT, QUEUED, SENT, ERROR, MISSING, INVALID, OTHER, READY, FINISHED,
       INTERRUPTED, ARM, CLOSE, UNCERTAIN };
enum { INQUIRE, ENABLE, DISABLE };
#define C6 H(0x601E75C6)
#define SERIAL ((volatile unsigned *)0x601E77F8)
#define FOCAL RW(0x601E77F4)
#define VERSION H(0x601E7804)
#define CONTROL __attribute__((section(".p10")))
extern void timer_reply(void);
_Static_assert(__builtin_offsetof(struct request, tx) == 32, "E068 TX");

static volatile struct {
	struct message msg;
	unsigned state, next, error, dwell, action, sent, cap, status, ack, length;
	unsigned count, pos, neg, zero, absent, up, down, start, changes, stop;
	unsigned serial[3], lost, on, off, passes, cleanup;
} st = {0};

static unsigned model(void)
{
	return H(0x601E9B30) == 1 && H(0x601E9B52) == 0x110A && !H(0x601E77C8) &&
	       RW(0x601E77C4) == 0x00034100 && FOCAL == 0x00110011 && VERSION == 0x1200;
}

static unsigned same_lens(void)
{
	unsigned i;
	if (!model())
		st.lost = 1;
	for (i = 0; i < 3; i++)
		if (SERIAL[i] != st.serial[i])
			st.lost = 1;
	return !st.lost;
}

static unsigned active(void)
{
	/* Ordinary clutch and MF activity bits, distinct from private W1. */
	return eligible() && !(RW(0x601E75A4) & 0x10010000);
}

static CONTROL void done(unsigned status)
{
	if (st.action == DISABLE) {
		st.cleanup = status;
		st.state = status ? UNCERTAIN : st.next;
	} else {
		st.error = status;
		/* Even an unacknowledged enable might have reached the lens. */
		st.state = status && st.next != CLOSE ? ERROR : st.next;
	}
}

static CONTROL void queue(unsigned action)
{
	st.action = action;
	st.msg.done = done;
	st.msg.type = 5;
	st.msg.one = 1;
	st.msg.mode = 0x50;
	st.next = action == DISABLE ? UNCERTAIN : MISSING;
	st.state = QUEUED;
	cap_enqueue(&st.msg);
}

CONTROL void ring_sample(void)
{
	unsigned state = st.state, i;
	if (state == WAIT) {
		if (!active() || !model()) {
			st.dwell = 0;
			return;
		}
		if (++st.dwell == 12) {
			for (i = 0; i < 3; i++)
				st.serial[i] = SERIAL[i];
			st.start = C6;
			queue(INQUIRE);
		}
		return;
	}
	if (state != ARM && state != READY && state != CLOSE && state != QUEUED && state != SENT)
		return;
	if (!same_lens() || !active() || C6 != st.start || ++st.passes >= 512)
		st.stop = 1;
	if (state == ARM) {
		if (st.stop)
			st.state = INTERRUPTED;
		else
			queue(ENABLE);
	} else if (state == CLOSE || (state == READY && st.stop)) {
		if (st.lost)
			st.state = UNCERTAIN;
		else
			queue(DISABLE);
	}
}

/* The same allocation backs RX or TX, released once at 6F1D8C5C.
 * Standalone 60 01 has no actuation bytes. Never use action 2 (replace). */
CONTROL unsigned prepare(struct request *l)
{
	unsigned action = st.action;
	if (l->work->message != &st.msg)
		return 0;
	l->buf = 0;
	if (st.state != QUEUED || st.msg.done != done || l->work->data != &st.msg.mode ||
	    st.msg.param || !same_lens() || action > DISABLE ||
	    (action != INQUIRE && st.cap != 0x20000001u) ||
	    (action != DISABLE && (st.stop || !active() || C6 != st.start))) {
		st.msg.done = done;
		return 0x7001;
	}
	l->buf = cap_alloc(8224);
	if (!l->buf)
		return 0x7002;
	l->reply = cap_reply;
	l->phase = 0;
	l->ack = 0xFFFF;
	l->length = 0;
	if (action == INQUIRE) {
		l->command = 0xC1;
		l->page = 2;
	} else {
		l->command = 0x60;
		l->page = 1;
		l->tx = l->buf;
		l->tx_length = 5;
		l->tx[0] = action == ENABLE ? 0x11 : 0x01;
		l->tx[1] = 1;
		l->tx[2] = l->tx[3] = l->tx[4] = 0;
		if (action == ENABLE)
			st.next = CLOSE;
	}
	st.state = SENT;
	return 1;
}

static unsigned valid(const struct request *l)
{
	unsigned i, len = l->length;
	byte sum = 0;
	st.ack = l->ack;
	st.length = len;
	if (l->link || l->command != 0xC1 || len < 2 || len > 8224)
		return 0;
	for (i = 0; i < len - 1; i++)
		sum += l->buf[i];
	return sum == l->buf[i];
}

CONTROL void capture(unsigned status, const struct request *l)
{
	if (status)
		return;
	if (st.action == INQUIRE) {
		st.next = INVALID;
		if (!valid(l) || l->page != 2 || l->param || l->ack != 0xC3)
			return;
		if (l->length == 2 && !l->buf[0])
			st.next = OTHER;
		if (l->length != 6 || l->buf[0] != 1)
			return;
		st.cap = word(l->buf + 1);
		st.next = st.cap == 0x20000001u ? ARM : OTHER;
		return;
	}
	if (l->link || l->command != 0x60 || l->page != 1 || l->param)
		return;
	if (st.action == ENABLE) {
		st.on = l->ack;
		if (st.on == 0x73)
			st.next = READY;
	} else {
		st.off = l->ack;
		if (st.off == 0x63)
			st.next = st.error || st.on != 0x73 ? ERROR : st.count == 128 ? FINISHED : INTERRUPTED;
	}
}

unsigned timer_page(struct request *l)
{
	if (st.state != READY || l->work != (struct work *)0x601F3024 ||
	    l->work->data != (half *)0x601F3054 || *l->work->data != 0x45 || l->param != 0x0601)
		return 0x80;
	if (!same_lens() || !active() || st.stop || C6 != st.start) {
		st.stop = 1;
		return 0x80;
	}
	/* Never overwrite a concurrent LV teardown. The timer may only
	 * latch stop; any disable queued now runs after this request. */
	st.sent++;
	l->reply = timer_reply;
	l->param = 0x0600;
	l->phase = 0;
	l->ack = 0xFFFF;
	l->length = 0;
	return 0;
}

static void sample(const byte *p)
{
	int delta;
	if (!(st.status & 1))
		st.absent++;
	else {
		delta = (short)(p[34] | p[35] << 8);
		if (delta > 0) {
			st.pos++;
			st.up += delta;
		} else if (delta < 0) {
			st.neg++;
			st.down -= delta;
		} else
			st.zero++;
	}
	if ((p[28] | (unsigned)p[29] << 8) != st.start) {
		st.changes++;
		st.stop = 1;
	}
	if (++st.count == 128)
		st.stop = 1;
}

unsigned timer_result(unsigned status, struct request *l)
{
	if (!status) {
		status = 0x6C18;
		if (valid(l) && !l->page && l->param == 0x0600 && l->ack == 0xC7 && l->length >= 35) {
			st.status = word(l->buf + 30);
			if (!(st.status & 1) || l->length >= 37)
				status = 0;
		}
	}
	/* Stock retries directly on this descriptor. Restore before dispatch. */
	l->reply = (void (*)(void))0x6F1D89CE;
	l->page = 0x80;
	l->param = 0x0601;
	if (status) {
		st.error = status;
		st.stop = 1;
	} else if (!same_lens() || !active() || st.stop || (word(l->buf) & 0x10010000))
		st.stop = 1;
	else
		sample(l->buf);
	return status;
}

CONTROL void ring_draw(void)
{
	clear_shadow();
	line(0, "P10 GT", st.state, H(0x601E9B36));
	line(1, "ON OFF", st.on, st.off);
	line(2, "ER CL ", st.error, st.cleanup);
	line(3, "TX N  ", st.sent, st.count);
	line(4, "W1 SW ", st.cap, st.status);
	line(5, "AK LN ", st.ack, st.length);
	line(6, "+  -  ", st.pos, st.neg);
	line(7, "ZE NA ", st.zero, st.absent);
	line(8, "UP DN ", st.up, st.down);
	line(9, "C6 CH ", C6, st.changes);
	line(10, "FW FL ", VERSION, FOCAL);
}
