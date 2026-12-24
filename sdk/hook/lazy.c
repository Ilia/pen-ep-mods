/* Start-up work for a body without a start-up hook (E-P3, #147 D2): the canary and every SDK_INIT entry run once, in the
 * first live-view pass, as the second pre-tick (00_canary must stay the first: the canary calls it to test the table). */
#include "sdk.h"

volatile unsigned char sdk_digit = 0;     /* what the canary answered: '6' passed, '?' failed, 0 not run yet */
static unsigned char ran = 0;

static void lazy(void)
{
	if (ran)
		return;
	ran = 1;
	sdk_digit = sdk_init();
}

SDK_PRE_TICK(01_lazy, lazy);
