/* What the C tests share, in the simulator and on the host (-DHOST, gcov only). check(ok, n): the exit code is 100 + the
 * first failing n (5 = the simulator's cycle cap, a hang). The fakes' logs are FKL / FKR (generated: fw_gen.h FK_*). */
#ifndef T_COMMON_H
#define T_COMMON_H
#include "sdk.h"

#ifdef HOST
extern unsigned fk_log[], fk_ret[], fk_tab[];
#define FKL fk_log
#define FKR fk_ret
#define FKT fk_tab
#else
#define FKL ((volatile unsigned *)0x60310000)
#define FKR ((volatile unsigned *)0x60318000)
#define FKT ((volatile unsigned *)0x60319000)
#endif
#define LOGW ((volatile unsigned *)0x60300000)

#define FK_COUNT(n) FKL[FK_##n * 8]
#define FK_D0(n)    FKL[FK_##n * 8 + 1]
#define FK_D1(n)    FKL[FK_##n * 8 + 2]
#define FK_A0(n)    FKL[FK_##n * 8 + 3]
#define FK_A1(n)    FKL[FK_##n * 8 + 4]
#define FK_RETV(n)  FKR[FK_##n]

/* what the replayed hook bytes leave in d0 on the way back into the wait wrapper */
#ifdef SDK_BODY_E068
#define LV_REPLAYED 0x0AD7D861u           /* the event-flag id */
#else
#define LV_REPLAYED RW(MOV_TIMEOUT)       /* the time-out */
#endif

static int fails;
static void check(int ok, int code)
{
	if (!ok && !fails)
		fails = 100 + code;
}

static void fk_reset(void)
{
	unsigned i;

	for (i = 0; i < FW_ROWS * 8; i++)
		FKL[i] = 0;
	for (i = 0; i < FW_ROWS; i++)
		FKR[i] = 0;
	for (i = 0; i < FW_ROWS * 32; i++)
		FKT[i] = 0;
}

/* script the result of the stock function `row` for first argument `arg` (16 pairs per row) */
static void fk_script(unsigned row, unsigned arg, unsigned value)
{
	unsigned k;

	for (k = 0; k < 16; k++)
		if (FKT[row * 32 + 2 * k] == 0) {
			FKT[row * 32 + 2 * k] = ~arg;
			FKT[row * 32 + 2 * k + 1] = value;
			return;
		}
}
#define FK_SCRIPT(n, arg, v) fk_script(FK_##n, arg, v)

/* the digit a passing self-check answers in this suite's build (canary.c, #179) */
#ifdef SDK_DIGIT
#define PASS_DIGIT ('0' + SDK_DIGIT)
#else
#define PASS_DIGIT '6'
#endif

#ifdef HOST
static unsigned call0(void *fn) { return ((unsigned (*)(void))fn)(); }
static void regs_ok(int code) { (void)code; }
#else
extern unsigned run_c(void) __asm__("_run_c");
extern unsigned run_lv(void) __asm__("_run_lv");
extern unsigned run_start(void) __asm__("_run_start");

static unsigned call0(void *fn)
{
	LOGW[0x120 / 4] = (unsigned)fn;
	return run_c();
}

/* the four callee-saved registers came back with the caller's values and sp is where it was */
static void regs_ok(int code)
{
	check(LOGW[0x100 / 4] == 0x11111111 && LOGW[0x104 / 4] == 0x22222222 && LOGW[0x108 / 4] == 0x33333333 &&
	      LOGW[0x10C / 4] == 0x44444444, code);
	check(LOGW[0xF0 / 4] == LOGW[0xF4 / 4], code + 1);
}
#endif
#endif
