/* Host scenarios of the canary and the registry loops (features/canary, hook/tick.c): the failure paths the simulator cannot
 * reach (a RAM window that does not hold, a table that is empty or whose first entry is not the canary's). One scenario per
 * process (argv[1]): the canary's probe byte toggles per call, so each scenario starts from a fresh image.
 *   0 happy path, 1 init entry replaced, 2 tick entry replaced, 3 no init entries, 4 no tick entries,
 *   5..22 window w = (n-5)/6 faults at access (n-5)%6+1, 23 sdk_init, 24 sdk_pre, 25 sdk_pre with an empty table, 26 the defaults */
#include <stdlib.h>
#include "t_common.h"

extern unsigned hw_fault_addr, hw_fault_nth, hw_fault_count;
static unsigned ran_init, ran_tick[3], order;
static void init_x(void) { ran_init++; }
static void tick_x(void) { ran_tick[0] = ++order; }
static void tick_y(void) { ran_tick[1] = ++order; }
static void noop(void) { }
SDK_INIT(10_x, init_x);
SDK_PRE_TICK(10_x, tick_x);
SDK_PRE_TICK(20_y, tick_y);

int main(int argc, char **argv)
{
	static const unsigned wins[] = {SDK_CANARY_BYTE_0, SDK_CANARY_BYTE_1, SDK_CANARY_BYTE_2};
	int n = argc > 1 ? atoi(argv[1]) : 0;
	unsigned i;

	for (i = 0; i < 3; i++)
		RB(wins[i]) = 0xFF;                                       /* the image's fill */
	switch (n) {
	case 0:
		check(sdk_canary() == PASS_DIGIT, 1);
		check(RB(wins[0]) == 0xFF && RB(wins[1]) == 0xFF && RB(wins[2]) == 0xFF, 2);
		check(sdk_canary() == '?', 3);                               /* the second run: the probe byte is back */
		break;
	case 1: host_init[0] = noop; check(sdk_canary() == '?', 1); break;
	case 2: host_tick[0] = noop; check(sdk_canary() == '?', 1); break;
	case 3: host_init_n = 0; check(sdk_canary() == '?', 1); break;
	case 4: host_tick_n = 0; check(sdk_canary() == '?', 1); break;
	case 23:
		check(sdk_init() == PASS_DIGIT, 1);                                 /* the canary's digit, then every init entry */
		check(ran_init == 1, 2);                                     /* the entry of this test, once */
		break;
	case 24:
		sdk_pre();
		check(ran_tick[0] == 1 && ran_tick[1] == 2, 1);              /* in table order, each once */
		check(ran_tick[2] == 0, 2);
		break;
	case 25:
		host_tick_n = 0;
		sdk_pre();
		check(order == 0, 1);                                        /* an empty table calls nothing */
		break;
	case 26:
		check(sdk_zero() == 0, 1);
		sdk_nop();
		break;
	default:
		hw_fault_addr = wins[(n - 5) / 6];
		hw_fault_nth = (n - 5) % 6 + 1;
		check(sdk_canary() == '?', 1);
		check(hw_fault_count >= hw_fault_nth, 2);                    /* the fault was really reached */
	}
	return fails;
}
