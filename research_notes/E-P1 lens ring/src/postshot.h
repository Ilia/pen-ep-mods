/* E068 scanner groups 1 and 2: key 100 at index 1, 101 at index
 * zero, both active low. Read the cached levels, never post keys. */
static CONTROL unsigned shutter_keys(void)
{
	return (RB(0x601E5D5C) & 2) | (RB(0x601E5D48) & 1);
}

static CONTROL unsigned shooting_idle(void)
{
	unsigned context = H(0x6023FDCC);
	return shutter_keys() == 3 && (context == 2000 || context == 4) &&
	       RW(0x601E5994) == 0x02030040 && RW(0x601E5988);
}

/* Called only after DISABLE completion. An active release may span
 * several passes; a mode change or a fault cancels the automatic path.
 * Return zero to leave the existing deliberate P restart available. */
static CONTROL unsigned resume_release(void)
{
	if (!st.release_wait)
		return 0;
	/* Check mode and lens faults independently: the release cells can
	 * still be busy while a later predicate changes. */
	unsigned gate = idle_fault();
	if (!cleared() || st.rejected || !same_lens() || (half)fw_get(0xC011) != 4 ||
	    (half)fw_get(0xC021) || (half)fw_get(0x8DE1) || (RW(0x601E75A4) & 0x10010000) ||
	    (gate && gate != 1 && gate != 2 && gate != 7 && gate != 8 && gate != 9)) {
		st.release_wait = 0;
		st.stable = 0;
		return 0;
	}
#ifdef WAKE_HALF
	/* Loss of live view alone does not identify sleep. Require the
	 * half-only contact after LV returns. No requests while asleep,
	 * and the length of sleep cannot consume the wake budget. */
	if (st.need_half) {
		if (RB(TAKEFCS_LV) == 1) {
			st.release_wait--;
			if (shutter_keys() == 1)
				st.need_half = 0;
		}
		return 1;
	}
#endif
	st.release_wait--;
	if (gate || !shooting_idle()) {
		st.stable = 0;
		return 1;
	}
	unsigned focus = C6;
	if (st.release_focus != focus) {
		st.release_focus = focus;
		st.stable = 0;
	}
	if (++st.stable == 16) {
		/* Keep session limits and successful step counts. The new
		 * inquiry discards all motion and checks focus again at send. */
		st.start = focus;
		st.gate = st.stop_focus = 0;
		st.reason = st.stop = 0;
		restart();
	}
	return 1;
}
