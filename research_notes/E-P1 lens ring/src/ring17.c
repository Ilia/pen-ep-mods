/* One P -> A session. Recheck both pages for every window. */
#define PROBE_LABEL "P17 GT"
#define SHOOTING_RETURN 0x6F3BA231
#define SHOOTING_TABLE 0x6F4B1988
#define REPEAT_WINDOWS 8
extern unsigned av_table(void);
#include "receive.h"

/* Only LV can start a new inquiry. Keep the original serial and focus
 * and never reset a latched stop. The previous clear, post-clear reads
 * and any UI request have all completed before counters can be reused. */
static CONTROL void restart(void)
{
	st.sent = st.count = st.pos = st.neg = 0;
	st.zero = st.absent = st.up = st.down = 0;
	st.cap = st.params = st.on = st.off = 0;
	st.passes = st.post = st.submitted = 0;
	st.ticket = st.age = st.caller = st.context = 0;
	queue(INQUIRE);
}

static CONTROL void repeat_window(void)
{
	unsigned ticket = st.ticket;
	if (st.windows >= REPEAT_WINDOWS)
		return;
	/* BLOCKED also means a UI handler still owns the ticket. */
	if (ticket != NONE && ticket != DID_NEXT && ticket != DID_PREV)
		return;
	if (st.result)
		return;
	if (!continuing()) {
		st.state = INTERRUPTED;
		return;
	}
	if (++st.dwell == 4)
		restart();
}
