/* #117: substitute only the stock periodic status request. One trial
 * per boot, in user-selected MF or plain S-AF. No focus commands. */
#define ROWS 9
#include "private.h"

enum { WAIT, QUEUED, SENT, ERROR, MISSING, INVALID, OTHER, READY, FINISHED, INTERRUPTED, POLLING };
#define GATE H(0x601E9B36)
#define C6 H(0x601E75C6)
extern void timer_reply(void);

static volatile struct {
	struct message msg;
	unsigned state, next, error, dwell, mf, sent, cap, status, ack, length;
	unsigned count, pos, neg, zero, absent, up, down, start, changes, stop;
} st = {0};

/* Require the selected focus mode and both stock ring flags to agree.
 * E72 (MF operation) may change while turning in MF. */
static unsigned active(void)
{
	unsigned mf = st.mf;
	return !st.stop && RW(MOV_TIMEOUT) == 60 && RB(TAKEFCS_LV) == 1 &&
	       RB(TAKEFCS_MF) == mf && !RB(0x601F79A6) && RB(0x601F79AA) == mf &&
	       GATE == mf && !H(0x6023EC70) && !H(0x6023EC74) && !RB(0x6023EC76) &&
	       H(0x601E9B30) == 1 && H(0x601E9B52) == 0x110A && !H(0x601E77C8) &&
	       (half)fw_get(0xC011) == 4 && (half)fw_get(0xC021) == mf && !(half)fw_get(0x8DE1);
}

static void done(unsigned status)
{
	st.error = status;
	st.state = status ? ERROR : st.next;
}

void ring_sample(void)
{
	unsigned state = st.state;
	if (state != WAIT) {
		if ((state == QUEUED || state == SENT || state == READY || state == POLLING) && !active()) {
			st.stop = 1;
			if (state == READY)
				st.state = INTERRUPTED;
		}
		return;
	}
	if (!st.dwell)
		st.mf = GATE == 1;
	if (!active()) {
		st.dwell = 0;
		return;
	}
	if (++st.dwell != 12)
		return;
	st.start = C6;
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
	if (l->work->message != &st.msg)
		return 0;
	l->buf = 0;
	if (st.state != QUEUED || st.msg.done != done || l->work->data != &st.msg.mode ||
	    st.msg.param || !active()) {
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
	l->ack = 0xFFFF;
	l->length = 0;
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

void capture(unsigned status, const struct request *l)
{
	if (status)
		return;
	st.next = INVALID;
	if (!valid(l) || l->page != 2 || l->param || l->ack != 0xC3)
		return;
	if (l->length == 2 && !l->buf[0])
		st.next = OTHER;
	if (l->length != 6 || l->buf[0] != 1)
		return;
	st.cap = word(l->buf + 1);
	st.next = st.cap == 0x20000001u ? READY : OTHER;
}

/* Do not edit the static work item. Even a retry must be ordinary 45. */
unsigned timer_page(struct request *l)
{
	if (st.state != READY || l->work != (struct work *)0x601F3024 ||
	    l->work->data != (half *)0x601F3054 || *l->work->data != 0x45 || l->param != 0x0601)
		return 0x80;
	if (!active()) {
		st.state = INTERRUPTED;
		return 0x80;
	}
	st.state = POLLING;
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
	if ((p[28] | (unsigned)p[29] << 8) != st.start)
		st.changes++;
	st.state = ++st.count == 128 ? FINISHED : READY;
}

/* The first 30 bytes match 45/0601. Validate before stock sees them.
 * Restore the ordinary descriptor BEFORE dispatch: stock retries errors
 * directly on L, without going through the builder again. */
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
	l->reply = (void (*)(void))0x6F1D89CE;
	l->page = 0x80;
	l->param = 0x0601;
	if (status) {
		st.error = status;
		st.state = ERROR;
	} else if (!active())
		st.state = INTERRUPTED;
	else
		sample(l->buf);
	return status;
}

void ring_draw(void)
{
	clear_shadow();
	line(0, "P9 MF ", st.state, st.mf);
	line(1, "TX N  ", st.sent, st.count);
	line(2, "ER GT ", st.error, GATE);
	line(3, "W1 SW ", st.cap, st.status);
	line(4, "AK LN ", st.ack, st.length);
	line(5, "+  -  ", st.pos, st.neg);
	line(6, "ZE NA ", st.zero, st.absent);
	line(7, "UP DN ", st.up, st.down);
	line(8, "C6 CH ", C6, st.changes);
}
