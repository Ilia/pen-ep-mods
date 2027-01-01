/* #117: original 17/1.8 v1.1. One P -> A session per boot. Require both
 * probe-11 pages before the masked control, then observe after clearing.
 * LV owns queueing, completion releases each message. The serial lens
 * task owns sample counts; its timer callback never writes the LV state. */
#define ROWS 13
#include "private.h"

enum { WAIT_P, QUEUED, SENT, ERROR, MISSING, INVALID, OTHER, READY, FINISHED,
       INTERRUPTED, ARM, CLOSE, UNCERTAIN, CHECK, AFTER, WAIT_A };
enum { INQUIRE, PARAMS, ENABLE, DISABLE };
#define C6 H(0x601E75C6)
#define SERIAL ((volatile unsigned *)0x601E77F8)
#define FOCAL RW(0x601E77F4)
#define VERSION H(0x601E7804)
#define CAP17 0x20000001u
#define RING17 0x01040B0Bu
#define CONTROL __attribute__((section(".p10")))
#ifndef ACTIVE_READS
#define ACTIVE_READS 128
#define PASS_LIMIT 512
#endif
extern void timer_reply(void);
_Static_assert(__builtin_offsetof(struct request, tx) == 32, "E068 TX");

static volatile struct {
	struct message msg;
	unsigned state, next, error, dwell, action, sent, cap, status, ack, length;
	unsigned count, pos, neg, zero, absent;
#ifdef AFTER_RELEASE
	/* Reuse the two unused magnitude counters; keep the remaining ABI. */
#ifdef WAKE_HALF
	half release_wait, need_half;
#else
	unsigned release_wait;
#endif
	half release_focus, stable;
#else
	unsigned up, down;
#endif
	unsigned start, changes, stop;
	unsigned serial[3], lost, on, off, passes, cleanup, params;
	half post;
	byte present, submitted;
#ifdef APERTURE_TRIAL
	unsigned ticket, result, age;
#ifdef UI_RECEIVE
	unsigned caller, context;
#ifdef LIVE_STEPS
	unsigned clockwise, reverse, seen_pos, seen_neg, streak, sign, cooldown, posted;
#ifdef REPEAT_WINDOWS
	unsigned windows, last_motion, reason, dropped, burst;
#ifdef TRACE_GATES
	half gate, stop_focus, rejected_focus;
	byte rejected, p_dwell;
	unsigned rejected_flags;
#endif
#endif
#elif defined(REPEAT_WINDOWS)
	unsigned windows, clockwise, reverse;
#endif
#endif
#endif
} st = {0};

static unsigned model(void)
{
	return H(0x601E9B30) == 1 && H(0x601E9B52) == 0x110A && !H(0x601E77C8) &&
	       RW(0x601E77C4) == 0x00034100 && FOCAL == 0x00110011 && VERSION == 0x1100;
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
#ifdef TRACE_GATES
	return !active_fault();
#else
	return eligible() && !(RW(0x601E75A4) & 0x10010000);
#endif
}

static unsigned continuing(void)
{
#ifdef TRACE_GATES
	/* Check identity even after a stop: loss also blocks a pending clear. */
	unsigned same = same_lens();
	unsigned gate = same ? active_fault() : 0;
	unsigned focus = C6;
	unsigned reason = !same ? 1 : gate ? 2 : focus != st.start ? 3 : 0;
	if (reason && !st.stop) {
		st.gate = gate;
		st.stop_focus = focus;
#ifdef AFTER_RELEASE
#ifdef WAKE_HALF
		if ((gate == 2 || gate == 9) && st.state == READY && focus == st.start) {
			st.need_half = gate == 2;
			st.release_wait = 240;
		}
#else
		if (gate == 9 && st.state == READY && focus == st.start)
			st.release_wait = 240;
#endif
#endif
		st.reason = reason;
		st.stop = 1;
	}
#elif defined(LIVE_STEPS) && defined(REPEAT_WINDOWS)
	unsigned reason = !same_lens() ? 1 : !active() ? 2 : C6 != st.start ? 3 : 0;
	if (reason && !st.stop) {
		st.reason = reason;
		st.stop = 1;
	}
#else
	if (!same_lens() || !active() || C6 != st.start)
		st.stop = 1;
#endif
	return !st.stop;
}

static CONTROL void done(unsigned status)
{
	if (st.action == DISABLE) {
		st.cleanup = status;
		st.state = status ? UNCERTAIN : st.next;
	} else {
		st.error = status;
		/* A lost set reply still requires a clear on the same lens. */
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

#ifdef MANUAL_RESTART
static CONTROL void restart(void);

/* Only a completed clear can return ownership to the user. Do not
 * recycle a pending/claimed UI ticket, a failed step or a raw lens fault. */
static CONTROL unsigned cleared(void)
{
	unsigned ticket = st.ticket;
	return st.submitted && st.on == SET_SUM && st.off == CLEAR_SUM &&
	       !st.error && !st.cleanup && !st.present && !st.changes &&
	       !(st.rejected_flags & 0x10010000) && !st.result &&
	       (ticket == NONE || ticket == DID_NEXT || ticket == DID_PREV);
}

static CONTROL void wait_for_p(void)
{
	unsigned gate = st.gate;
	/* Live view, AF/release, or leaving A; no other early stop qualifies. */
	if (st.state == INTERRUPTED && (st.reason != 2 ||
	    !(gate == 1 || gate == 2 || gate == 7 || gate == 8 || gate == 9 || gate == 11)))
		return;
	if (!cleared() || !same_lens() || !idle() || (half)fw_get(0xC011) != 3) {
		st.p_dwell = 0;
		return;
	}
	if (++st.p_dwell == 12) {
		st.p_dwell = 0;
		st.dwell = 0;
		st.state = WAIT_A;
	}
}

static CONTROL void new_session(void)
{
	/* Preserve the original serial. AF in P may have established a
	 * new focus baseline. Re-read both pages before setting the bit. */
	st.start = C6;
	st.windows = st.clockwise = st.reverse = st.dropped = 0;
	st.gate = st.stop_focus = st.rejected_focus = st.rejected = 0;
	st.rejected_flags = st.reason = st.stop = 0;
	restart();
}
#endif

#ifdef AFTER_RELEASE
#include "postshot.h"
#endif

static CONTROL void settle(void)
{
	unsigned i;
#ifdef MANUAL_RESTART
	if (st.submitted && !same_lens()) {
		st.state = INTERRUPTED;
		return;
	}
#endif
	if (!active() || !model()) {
		st.dwell = 0;
		return;
	}
	if (++st.dwell != 12)
		return;
#ifdef MANUAL_RESTART
	if (st.submitted) {
		new_session();
		return;
	}
#endif
	for (i = 0; i < 3; i++)
		st.serial[i] = SERIAL[i];
	st.start = C6;
	queue(INQUIRE);
}

static CONTROL void finish_window(void);
#ifdef LIVE_STEPS
static void live_tick(void);
#endif
#ifdef APERTURE_TRIAL
#ifdef REPEAT_WINDOWS
static void repeat_window(void);
#endif
static inline void finished_tick(void)
{
	av_expire();
#ifdef REPEAT_WINDOWS
	repeat_window();
#endif
}
#endif

#ifdef LIVE_STEPS
#ifdef REPEAT_WINDOWS
static CONTROL void sample_guard(void)
#else
static inline void sample_guard(void)
#endif
{
	if (!continuing() || ++st.passes >= PASS_LIMIT)
		st.stop = 1;
	live_tick();
}
#else
/* Preserve the inline branch layout of pinned probes 12 through 17. */
#define sample_guard() do { if (!continuing() || ++st.passes >= PASS_LIMIT) st.stop = 1; } while (0)
#endif

CONTROL void ring_sample(void)
{
	unsigned state = st.state;
#ifdef MANUAL_RESTART
	if (state == INTERRUPTED) {
#ifdef AFTER_RELEASE
		if (resume_release())
			return;
#endif
		wait_for_p();
		return;
	}
#endif
#ifdef APERTURE_TRIAL
	if (state == FINISHED) {
		finished_tick();
		return;
	}
#endif
	if (state == WAIT_P) {
		if (idle() && (half)fw_get(0xC011) == 3)
			st.state = WAIT_A;
		return;
	}
	if (state == WAIT_A) {
		settle();
		return;
	}
	if (state != CHECK && state != ARM && state != READY && state != AFTER &&
	    state != CLOSE && state != QUEUED && state != SENT)
		return;
	sample_guard();
	if (state == CHECK || state == ARM) {
		if (st.stop)
			st.state = INTERRUPTED;
		else
			queue(state == CHECK ? PARAMS : ENABLE);
	} else if (state == CLOSE || (state == READY && (st.stop || st.count == ACTIVE_READS))) {
		if (st.lost)
			st.state = UNCERTAIN;
		else
			queue(DISABLE);
	} else if (state == AFTER) {
		if (st.error || st.present)
			st.state = ERROR;
		else if (st.stop)
			st.state = INTERRUPTED;
		else if (st.post == 32)
			finish_window();
	}
}

static CONTROL void finish_window(void)
{
#ifdef REPEAT_WINDOWS
	st.windows++;
	st.dwell = 0;
#endif
	st.state = FINISHED;
#if defined(APERTURE_TRIAL) && !defined(LIVE_STEPS)
	av_request();
#endif
}

static CONTROL unsigned allowed(unsigned action)
{
	if (action > DISABLE || !same_lens())
		return 0;
	if (action != INQUIRE && st.cap != CAP17)
		return 0;
	if (action >= ENABLE && st.params != RING17)
		return 0;
	/* Leaving A, AF, or a focus change may stop reads but must not
	 * prevent cleanup. Never clear without a preceding submitted set. */
	if (action == DISABLE)
		return st.submitted;
#ifdef AFTER_RELEASE
	/* A new press may precede the AF/release cells after settling. */
	if (shutter_keys() != 3)
		return 0;
#endif
	return !st.stop && active() && C6 == st.start;
}

CONTROL unsigned prepare(struct request *l)
{
	unsigned action = st.action;
	if (l->work->message != &st.msg)
		return 0;
	l->buf = 0;
	if (st.state != QUEUED || st.msg.done != done || l->work->data != &st.msg.mode ||
	    st.msg.param || !allowed(action)) {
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
	if (action <= PARAMS) {
		l->command = 0xC1;
		l->page = 2;
		l->param = action;
	} else {
		l->command = 0x60;
		l->page = 1;
		l->tx = l->buf;
		l->tx_length = 5;
		l->tx[0] = action == ENABLE ? 0x11 : 0x01;
		l->tx[1] = 1;
		l->tx[2] = l->tx[3] = l->tx[4] = 0;
		if (action == ENABLE) {
			st.submitted = 1;
			st.next = CLOSE;
		}
	}
	st.state = SENT;
	return 1;
}

/* All reads have one of four exact frame lengths, including checksum. */
static unsigned valid(const struct request *l, unsigned len)
{
	unsigned i;
	byte sum = 0;
	st.ack = l->ack;
	st.length = l->length;
	if (l->link || l->command != 0xC1 || st.length != len)
		return 0;
	for (i = 0; i < len - 1; i++)
		sum += l->buf[i];
	return sum == l->buf[i];
}

static CONTROL unsigned inquiry(const struct request *l, unsigned page)
{
	if (!valid(l, page ? 5 : 6) || l->page != 2 || l->param != page || l->ack != 0xC3 + page)
		return INVALID;
	if (page) {
		st.params = word(l->buf);
		return st.params == RING17 ? ARM : OTHER;
	}
	if (l->buf[0] != 1)
		return INVALID;
	st.cap = word(l->buf + 1);
	return st.cap == CAP17 ? CHECK : OTHER;
}

CONTROL void capture(unsigned status, const struct request *l)
{
	if (!same_lens()) {
		if (st.action <= PARAMS)
			st.next = INTERRUPTED;
		return;
	}
	if (status)
		return;
	if (st.action <= PARAMS) {
		st.next = inquiry(l, st.action);
		return;
	}
	if (l->link || l->command != 0x60 || l->page != 1 || l->param)
		return;
	if (st.action == ENABLE) {
		st.on = l->ack;
		if (st.on == SET_SUM)
			st.next = READY;
	} else {
		st.off = l->ack;
		if (st.off == CLEAR_SUM) {
			if (st.error || st.on != SET_SUM)
				st.next = ERROR;
			else
				st.next = !st.stop && st.count == ACTIVE_READS ? AFTER : INTERRUPTED;
		}
	}
}

unsigned timer_page(struct request *l)
{
	unsigned state = st.state;
	if ((state != READY && state != AFTER) || l->work != (struct work *)0x601F3024 ||
	    l->work->data != (half *)0x601F3054 || *l->work->data != 0x45 || l->param != 0x0601)
		return 0x80;
	if (!continuing() || (state == READY ? st.count == ACTIVE_READS : st.post == 32))
		return 0x80;
	if (state == READY)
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
	if ((p[28] | (unsigned)p[29] << 8) != st.start) {
		st.changes++;
		st.stop = 1;
		return;
	}
	if (st.state == AFTER) {
		/* Publish a completed window only after checking its final frame.
		 * LV could otherwise see post == 32 before present is latched. */
		if (st.status & 1) {
			st.present = 1;
			st.stop = 1;
		} else
			st.post++;
		return;
	}
	if (!(st.status & 1))
		st.absent++;
	else {
		delta = (short)(p[34] | p[35] << 8);
		if (delta > 0) {
			st.pos++;
#ifndef AFTER_RELEASE
			st.up += delta;
#endif
		} else if (delta < 0) {
			st.neg++;
#ifndef AFTER_RELEASE
			st.down -= delta;
#endif
		} else
			st.zero++;
	}
	st.count++;
}

unsigned timer_result(unsigned status, struct request *l)
{
	if (!status) {
		status = 0x6C18;
		if (l->length >= 35 && valid(l, l->buf[30] & 1 ? 37 : 35) &&
		    !l->page && l->param == 0x0600 && l->ack == 0xC7) {
			st.status = word(l->buf + 30);
			status = 0;
		}
	}
	l->reply = (void (*)(void))0x6F1D89CE;
	l->page = 0x80;
	l->param = 0x0601;
	if (status) {
		st.error = status;
		st.stop = 1;
	} else if (!continuing() || (word(l->buf) & 0x10010000)) {
		st.stop = 1;
#ifdef TRACE_GATES
		/* Only a validated frame. Keep this distinct from the cached
		 * C6 above and from the live reading after stock parsing. */
		st.rejected_focus = l->buf[28] | (unsigned)l->buf[29] << 8;
		st.rejected_flags = word(l->buf);
		st.rejected = 1;
#endif
	} else
		sample(l->buf);
	return status;
}

CONTROL void ring_draw(void)
{
	clear_shadow();
	line(0, PROBE_LABEL, st.state, H(0x601E9B36));
	line(1, "ON OFF", st.on, st.off);
	line(2, "ER CL ", st.error, st.cleanup);
	line(3, "TX N  ", st.sent, st.count);
#ifdef TRACE_GATES
	if (st.rejected)
		line(4, "RF FL ", st.rejected_focus, st.rejected_flags);
	else
#endif
		line(4, "+  -  ", st.pos, st.neg);
#if defined(LIVE_STEPS) && defined(REPEAT_WINDOWS)
	line(5, "DR BR ", st.dropped, st.burst);
	line(6, "WN RS ", st.windows, st.reason);
#else
	line(5, "ZE NA ", st.zero, st.absent);
	line(6, "UP DN ", st.up, st.down);
#endif
#ifdef TRACE_GATES
	if (st.reason)
		line(7, "FG FS ", st.gate, st.stop_focus);
	else
#endif
		line(7, "PN PX ", st.post, st.present);
	line(8, "C6 CH ", C6, st.changes);
#ifdef APERTURE_TRIAL
	line(9, "AV RC ", st.ticket, st.result);
#else
	line(9, "W1 P1 ", st.cap, st.params);
#endif
#ifdef UI_RECEIVE
#ifdef AFTER_RELEASE
#ifdef WAKE_HALF
	if (st.state == INTERRUPTED && st.gate == 2) {
		if (st.need_half)
			line(10, "KY WT ", shutter_keys(), st.release_wait);
		else
			line(10, "KY ST ", shutter_keys(), st.stable);
	} else
#endif
	if (st.state == INTERRUPTED && st.gate == 9)
		line(10, "KY ST ", shutter_keys(), st.stable);
	else
#endif
		line(10, "UI CT ", st.caller, st.context);
#else
	line(10, "AK LN ", st.ack, st.length);
#endif
#ifdef LIVE_STEPS
	line(11, "CW CC ", st.clockwise, st.reverse);
	line(12, "AT C0 ", st.posted, st.start);
#elif defined(REPEAT_WINDOWS)
	line(11, "CW CC ", st.clockwise, st.reverse);
	line(12, "WN C0 ", st.windows, st.start);
#else
	line(11, "FW FL ", VERSION, FOCAL);
#ifdef UI_RECEIVE
	line(12, "AG C0 ", st.age, st.start);
#else
	line(12, "SW C0 ", st.status, st.start);
#endif
#endif
}
