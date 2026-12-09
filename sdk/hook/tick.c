/* The live-view chain's C side and the start-up chain's: registered work, owner, canary. The sorted tables are built by
 * the linker (gen_ld.py: .sdk_tick.* / .sdk_init.*). Every function here is void f(void) or int f(void): the hook calls
 * it from inside a stock frame and GCC may spill d0/d1 into the caller's slots otherwise (stage 0 README, discrepancy 4). */
#include "sdk.h"

int sdk_zero(void)
{
	return 0;
}

void sdk_nop(void)
{
}

void sdk_pre(void)
{
	const sdk_fn *p;

	for (p = sdk_tick_start; p < sdk_tick_end; p++)
		(*p)();
}

unsigned char sdk_init(void)
{
	const sdk_fn *p;
	unsigned char digit = sdk_canary();

	for (p = sdk_init_start; p < sdk_init_end; p++)
		(*p)();
	return digit;
}
