/* hook/lazy.c, the start-up work of a body without a start-up hook: the chain's first pass runs the canary and the init
 * entries once, later passes never again, and the hook keeps the wrapper's registers, stack and replayed bytes. */
#include "t_common.h"

extern volatile unsigned char sdk_digit;
static unsigned inits = 0;
static void init_x(void) { inits++; }
SDK_INIT(10_x, init_x);

int main(void)
{
	RW(MOV_TIMEOUT) = LV_THROUGH;
	check(sdk_digit == 0 && inits == 0, 1);
	run_lv();
	regs_ok(2);
	check(sdk_digit == PASS_DIGIT && inits == 1, 4);          /* C, .rodata, .data, the three windows, the tables */
	check(LOGW[0x4C / 4] == LV_THROUGH && LOGW[0x48 / 4] == 1, 5);
	check(LOGW[0x40 / 4] == 1 && LOGW[0x44 / 4] == 1, 6);
	run_lv();
	run_lv();
	regs_ok(7);
	check(sdk_digit == PASS_DIGIT && inits == 1 && LOGW[0x40 / 4] == 3, 9);
	check(RB(SDK_CANARY_BYTE_0) == 0xFF && RB(SDK_CANARY_BYTE_1) == 0xFF && RB(SDK_CANARY_BYTE_2) == 0xFF, 10);
	return fails;
}
