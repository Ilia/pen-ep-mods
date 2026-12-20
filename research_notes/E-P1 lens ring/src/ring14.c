/* One stock aperture step per boot, after the lens trial is over. */
#define PROBE_LABEL "P14 GT"
#include "aperture.h"

static CONTROL void av_expire(void)
{
	if (pending(st.ticket) && (++st.age >= 8 || !continuing()))
		st.ticket = EXPIRED;
}

/* Only the main shooting UI's 04020060 handler can consume a ticket.
 * Claim before calling stock. Do not touch either physical jog counter. */
CONTROL void av_apply(void)
{
	unsigned direction = st.ticket;
	if (!pending(direction) || st.state != FINISHED)
		return;
	st.ticket = BLOCKED;
	unsigned context = H(0x6023FDCC);
	if ((context != 2000 && context != 4) || RW(0x601E5994) != 0x02030040 ||
	    !continuing() || st.age >= 8)
		return;
	st.result = av_step(direction);
	st.ticket = direction == NEXT ? DID_NEXT : DID_PREV;
}
