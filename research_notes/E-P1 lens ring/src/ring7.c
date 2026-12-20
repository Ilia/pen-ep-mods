/* #117: one private-function inquiry, no status poll. See README §16. */
#define ROWS 16
#include "private.h"

enum { WAIT, QUEUED, SENT, ERROR, MISSING, INVALID, NO_DIAL, DIAL, EXTRA };
/* Caller owns the 72-byte message for the entire boot. Stock allocates
 * and frees the wrapper and descriptor; never give the pool this message. */
static volatile struct {
	struct message msg;
	unsigned state, error, dwell, passes, submitted, header, link;
	unsigned ack, length, n, extra, index, words[15];
} st = {0};

/* Both the queue's immediate rejection and normal completion call M+4
 * with status in d0. A zero status without a transport reply is not data. */
static void done(unsigned status)
{
	st.error = status;
	if (status)
		st.state = ERROR;
	else if (st.state == QUEUED)
		st.state = MISSING;
}

void ring_sample(void)
{
	st.passes++;
	if (st.state != WAIT)
		return;
	if (!eligible()) {
		st.dwell = 0;
		return;
	}
	if (++st.dwell != 12)
		return;
	st.msg.done = done;
	st.msg.type = 5;
	st.msg.one = 1;
	st.msg.mode = 0x50;
	st.state = QUEUED;
	cap_enqueue(&st.msg);
}

/* 0: replay unowned stock arm; 1: submit; otherwise finish locally.
 * L+12 influences timeout handling, L+18 is not valid until ACK. */
unsigned prepare(struct request *l)
{
	if (l->work->message != &st.msg)
		return 0;
	l->buf = 0;
	if (st.state != QUEUED || st.msg.done != done || l->work->data != &st.msg.mode ||
	    st.msg.param || !eligible()) {
		st.msg.done = done; /* stock completion calls this even on rejection */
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
	l->page = 2;
	l->param = 0;
	l->ack = 0xFFFF;
	l->length = 0;
	st.submitted++;
	st.state = SENT;
	return 1;
}

static unsigned parse(const byte *p, unsigned len)
{
	unsigned i, n, need;
	byte sum = 0;
	if (len < 2 || len > 8224)
		return INVALID;
	for (i = 0; i < len - 1; i++)
		sum += p[i];
	if (sum != p[i])
		return INVALID;
	st.n = n = p[0];
	need = 2 + 4 * n;
	if (n > 15 || len < need)
		return INVALID;
	for (i = 0; i < n; i++)
		st.words[i] = word(p + 1 + 4 * i);
	st.extra = len - need;
	if (st.extra)
		return EXTRA;
	return st.words[0] & 1 ? DIAL : NO_DIAL;
}

void capture(unsigned status, const struct request *l)
{
	if (st.state != SENT)
		return;
	st.link = l->link;
	st.header = (unsigned)l->command << 24 | l->page << 16 | l->param;
	st.index = H(0x601F31E0);
	st.ack = l->ack;
	st.length = l->length;
	if (!status) {
		if (!st.link && st.header == 0xC1020000u && st.ack == 0xC3)
			st.state = parse(l->buf, st.length);
		else
			st.state = INVALID;
	}
}

void ring_draw(void)
{
	unsigned r;
	clear_shadow();
	line(0, "P7 ID ", H(0x601E9B52), st.passes);
	line(1, "LK LI ", H(0x601E9B30), H(0x601E77C8));
	line(2, "GT C6 ", H(0x601E9B36), H(0x601E75C6));
	line(3, "DW TX ", st.dwell, st.submitted);
	line(4, "ST ER ", st.state, st.error);
	line(5, "HD LK ", st.header, st.link);
	line(6, "AK IX ", st.ack, st.index);
	line(7, "LN N  ", st.length, st.n);
	for (r = 0; r < 7; r++)
		line(8 + r, "W1 W2 W3 W4 W5 W6 W7 W8 W9 WA WB WC WD WE " + 6 * r,
		     st.words[2 * r], st.words[2 * r + 1]);
	line(15, "WF EX ", st.words[14], st.extra);
}
