/* #117: ring aperture for lenses that only report rotation as focus
 * movement (45/25mm). README section 40. In A + plain S-AF use the stock
 * MF ring-on, read direction from the focus position and post one stock
 * aperture step at a time to the shooting UI. FOCUS MOVES WITH THE RING.
 * This build never commands a focus move; a half-press refocuses.
 * LV owns everything but the claim: the UI may only consume a ticket. */
#define ROWS 12
#include "private.h"

enum { OUTSIDE, SETTLING, ACTIVE, FAILED };
enum { NONE, NEXT, PREV, CLAIMED };
#define C6 H(0x601E75C6)
#define T6 RB(0x601F79AA)
#define SHOOTING_RETURN 0x6F3BA231
#define SHOOTING_TABLE 0x6F4B1988
#define DWELL 12	/* settled passes before a lens command or baseline */
#define STEP 8		/* focus units for one aperture step */
#define QUIET 8		/* passes without movement end a turn */
#define FRESH 4		/* a UI wake older than this cannot step */
#define LOST 30		/* a wake the UI never took is abandoned */

extern unsigned ring_cmd(unsigned cmd, unsigned dir);
extern int av_wake(unsigned queue, const void *request);
extern unsigned av_step(unsigned direction);
extern unsigned av_table(void);

static volatile struct {
	unsigned state, passes, errors, on, off, dwell, base, last, quiet, cooldown;
	int acc, delta;
	unsigned up, down, ticket, posted, next, prev, dropped, result, caller;
	unsigned rearm;
} st = {0};

static unsigned shutter_keys(void)
{
	return (RB(0x601E5D5C) & 2) | (RB(0x601E5D48) & 1);
}

/* Live view, started TakeFcs, plain S-AF, primary native lens. Outside
 * this the ring belongs to stock (MF, S-AF+MF, C-AF, menus, sleep). */
static unsigned plain_saf(void)
{
	return RW(MOV_TIMEOUT) == 60 && RB(TAKEFCS_LV) == 1 && RB(0x601F79A9) == 1 &&
	       !RB(TAKEFCS_MF) && !RB(0x601F79A6) &&
	       H(0x601E9B30) == 1 && !H(0x601E77C8) &&
	       !(half)fw_get(0xC021) && !(half)fw_get(0x8DE1);
}

static unsigned busy(void)
{
	return H(0x6023EC70) || H(0x6023EC74) || RB(0x6023EC76) || shutter_keys() != 3;
}

static unsigned mode_a(void)
{
	return (half)fw_get(0xC011) == 4;
}

/* Stock clears +6 before an off. Set it only after the on returns, so
 * TakeFcs cannot start its own off while this send is waiting. */
static void ring(unsigned cmd)
{
	unsigned direction = (byte)fw_get(0x8481);
	if (cmd == 257)
		T6 = 0;
	if (ring_cmd(cmd, direction))
		st.errors++;
	else if (cmd == 256)
		st.on++;
	else
		st.off++;
	if (cmd == 256)
		T6 = 1;
}

static void forget(void)
{
	st.acc = 0;
	st.quiet = 0;
	st.dwell = 0;
}

static void post(unsigned direction)
{
	unsigned queue = RW(0x601E5988);
	unsigned message[] = {0, 0x04020060, 0};
	struct { unsigned *data; unsigned length, timeout; } req = {message, sizeof message, 0};
	if (!queue || RW(0x601E5994) != 0x02030040) {
		st.dropped++;
		return;
	}
	st.posted = st.passes;
	st.ticket = direction;
	if (av_wake(queue, &req) < 0) {
		st.ticket = NONE;
		st.dropped++;
	}
}

/* Position differences only. A turn is spent as it happens: at most one
 * step's worth is kept while the UI is behind, nothing survives a pause. */
static void motion(void)
{
	unsigned now = C6;
	int delta = (short)(now - st.last), acc;
	st.last = now;
	if (st.cooldown)
		st.cooldown--;
	if (!delta) {
		if (++st.quiet >= QUIET)
			st.acc = 0;
		return;
	}
	st.quiet = 0;
	st.delta = delta;
	if (delta > 0)
		st.up++;
	else
		st.down++;
	acc = st.acc;
	if ((acc ^ delta) < 0)
		acc = 0;	/* reversal starts afresh */
	acc += delta;
	if (acc > STEP)
		acc = STEP;
	if (acc < -STEP)
		acc = -STEP;
	st.acc = acc;
	if ((acc != STEP && acc != -STEP) || st.ticket != NONE || st.cooldown)
		return;
	st.acc = 0;
	st.cooldown = 4;
	post(acc > 0 ? NEXT : PREV);
}

/* Settled in A: replace whatever the last AF left in the lens. An off
 * goes first when stock still believes the ring is on. */
static void arm(void)
{
	if (T6 && (st.rearm || st.state != ACTIVE)) {
		ring(257);
		return;
	}
	if (!T6)
		ring(256);
	st.rearm = 0;
	st.base = st.last = C6;
	forget();
	st.state = ACTIVE;
}

void ring_sample(void)
{
	st.passes++;
	if ((st.ticket == NEXT || st.ticket == PREV) && st.passes - st.posted > LOST) {
		st.ticket = NONE;
		st.dropped++;
	}
	if (st.state == FAILED && !T6)
		return;
	if (!plain_saf()) {
		forget();
		if (st.state != FAILED)
			st.state = OUTSIDE;
		return;
	}
	if (busy()) {
		/* AF replaces the lens's ring mode. Start again afterwards. */
		forget();
		st.rearm = 1;
		return;
	}
	if (st.state == ACTIVE && T6 && !st.rearm && mode_a()) {
		motion();
		return;
	}
	if (++st.dwell < DWELL)
		return;
	if (st.errors >= 3)
		st.state = FAILED;
	if (st.state == FAILED || !mode_a()) {
		if (T6)
			ring(257);
		if (st.state != FAILED)
			st.state = OUTSIDE;
		st.dwell = 0;
		return;
	}
	if (st.state == OUTSIDE)
		st.state = SETTLING;
	arm();
}

/* UI task, inside its receive of the 04020060 wake. The wake carries no
 * direction, so a duplicate or an unrelated one finds no ticket. */
void av_receive(unsigned caller)
{
	unsigned direction = st.ticket, context = H(0x6023FDCC);
	if (direction != NEXT && direction != PREV)
		return;
	st.ticket = CLAIMED;
	st.caller = caller;
	if (caller != SHOOTING_RETURN || (context != 2000 && context != 4) ||
	    RW(0x601E5994) != 0x02030040 || av_table() != SHOOTING_TABLE ||
	    st.passes - st.posted > FRESH || st.state != ACTIVE ||
	    !plain_saf() || busy() || !mode_a()) {
		st.dropped++;
	} else {
		st.result = av_step(direction);
		if (direction == NEXT)
			st.next++;
		else
			st.prev++;
	}
	st.ticket = NONE;
}

void ring_draw(void)
{
	clear_shadow();
	line(0, "P26 ST", st.state, st.passes);
	line(1, "ID ER ", H(0x601E9B52), st.errors);
	line(2, "ON OFF", st.on, st.off);
	line(3, "C6 C0 ", C6, st.base);
	line(4, "DL AC ", st.delta, st.acc);
	line(5, "+  -  ", st.up, st.down);
	line(6, "CW CC ", st.next, st.prev);
	line(7, "AV RC ", st.ticket, st.result);
	line(8, "DR UI ", st.dropped, st.caller);
	line(9, "GT TF ", H(0x601E9B36), T6);
	line(10, "A4 KY ", RW(0x601E75A4), shutter_keys());
	line(11, "FW FL ", H(0x601E7804), RW(0x601E77F4));
}
