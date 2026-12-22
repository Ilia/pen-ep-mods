/* Only LV can start a new inquiry. Keep the original serial and focus
 * and never reset a latched stop. The previous clear, post-clear reads
 * and any UI request have all completed before counters can be reused. */
static CONTROL void restart(void)
{
	st.sent = st.count = st.pos = st.neg = 0;
#ifdef AFTER_RELEASE
#ifdef WAKE_HALF
	st.need_half = 0;
#endif
	st.zero = st.absent = st.release_wait = 0;
	st.release_focus = st.stable = 0;
#else
	st.zero = st.absent = st.up = st.down = 0;
#endif
	st.cap = st.params = st.on = st.off = 0;
	st.passes = st.post = st.submitted = 0;
	st.ticket = st.age = st.caller = st.context = 0;
#ifdef LIVE_STEPS
	st.seen_pos = st.seen_neg = st.streak = 0;
	st.cooldown = st.posted = st.last_motion = 0;
	st.burst = 0;
#endif
	queue(INQUIRE);
}

static CONTROL void repeat_window(void)
{
#ifdef LIVE_STEPS
	if (st.ticket == EXPIRED)
		discard_expired();
#endif
	unsigned ticket = st.ticket;
#if REPEAT_WINDOWS
	if (st.windows >= REPEAT_WINDOWS) {
#ifdef MANUAL_RESTART
		wait_for_p();
#endif
		return;
	}
#endif
	/* Reject pending, claimed and failed requests. */
	if (ticket != NONE && ticket != DID_NEXT && ticket != DID_PREV)
		return;
	if (st.result)
		return;
#if defined(LIVE_STEPS) && SESSION_LIMIT
	if (st.clockwise + st.reverse >= SESSION_LIMIT)
		return;
#endif
	if (!continuing()) {
		st.state = INTERRUPTED;
		return;
	}
	if (++st.dwell == 4)
		restart();
}
