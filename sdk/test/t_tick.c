/* T8: the registry in the simulator. Three pre-ticks registered out of order (names 10_a, 20_b, 30_c in the source order
 * b, c, a) run in the order of the names; one of them clobbers d0 and d1; the chain's owner and post are the test's own
 * (_sdk_owner = t_owner): the owner's result decides whether the peaking body and post run; a table without entries is
 * walked without a call (t_tick0 links no entries); the init table runs after the canary and returns its digit. */
#include "t_common.h"

#define ORDER ((volatile unsigned *)0x60300200)         /* ids of the ticks in the order they ran */

#ifndef NO_ENTRIES
static void tick_b(void) { ORDER[ORDER[16]++] = 2; asm volatile("mov 0x77,d0\n\tmov 0x88,d1" ::: "d0", "d1"); }
static void tick_c(void) { ORDER[ORDER[16]++] = 3; }
static void tick_a(void) { ORDER[ORDER[16]++] = 1; }
SDK_PRE_TICK(20_b, tick_b);
SDK_PRE_TICK(30_c, tick_c);
SDK_PRE_TICK(10_a, tick_a);
static void init_x(void) { ORDER[20] += 1; }
SDK_INIT(10_x, init_x);
#endif

unsigned char sdk_canary(void) { ORDER[21] = ORDER[20]; return 'x'; }       /* the digit; records what ran before it */
int t_owner(void) { LOGW[0x90 / 4]++; return LOGW[0x94 / 4]; }
void t_post(void) { LOGW[0x98 / 4]++; LOGW[0x9C / 4] = LOGW[0x80 / 4]; }

#ifdef DEFAULTS
/* no owner and no post linked: the chain's defaults never own the plane (peaking runs), post does nothing */
int main(void)
{
	RW(MOV_TIMEOUT) = LV_THROUGH;
	check(call0(sdk_zero) == 0, 1);
	regs_ok(2);
	call0(sdk_nop);
	regs_ok(4);
	run_lv();
	regs_ok(6);
	check(LOGW[0x40 / 4] == 1 && LOGW[0x44 / 4] == 1 && LOGW[0x50 / 4] < LOGW[0x54 / 4], 8);
	check(LOGW[0x110 / 4] == LV_REPLAYED, 9);
	return fails;
}
#else
int main(void)
{
	unsigned i;

	for (i = 0; i < 32; i++)
		ORDER[i] = 0;
	call0(sdk_pre);
	regs_ok(1);
#ifdef NO_ENTRIES
	check(ORDER[16] == 0, 3);
	check(sdk_tick_start == sdk_tick_end && sdk_init_start == sdk_init_end, 4);
#else
	check(ORDER[16] == 3 && ORDER[0] == 1 && ORDER[1] == 2 && ORDER[2] == 3, 3);       /* sorted by name */
	check(sdk_tick_end - sdk_tick_start == 3 && sdk_init_end - sdk_init_start == 1, 4);
#endif
	check(call0(sdk_init) == 'x', 5);
	regs_ok(6);
#ifdef NO_ENTRIES
	check(ORDER[20] == 0, 8);
#else
	check(ORDER[20] == 1 && ORDER[21] == 0, 8);                        /* the init entry ran after the canary */
#endif
	LOGW[0x94 / 4] = 1;                                                /* owner says 1: peaking and post skipped */
	run_lv();
	regs_ok(9);
	check(LOGW[0x90 / 4] == 1 && LOGW[0x40 / 4] == 1 && LOGW[0x44 / 4] == 0 && LOGW[0x98 / 4] == 0, 11);
	LOGW[0x94 / 4] = 0;                                                /* owner says 0: peaking, then post */
	run_lv();
	regs_ok(12);
	check(LOGW[0x90 / 4] == 2 && LOGW[0x40 / 4] == 2 && LOGW[0x44 / 4] == 1 && LOGW[0x98 / 4] == 1, 14);
	check(LOGW[0x9C / 4] == LOGW[0x54 / 4], 15);                       /* post ran right after the peaking body */
	check(LOGW[0x50 / 4] < LOGW[0x54 / 4], 16);                        /* SD body before peaking */
	return fails;
}
#endif
