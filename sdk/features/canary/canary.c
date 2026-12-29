/* Start-up canary of the shared build layer, extending stage 0's: returns the FIRMWARE minor digit, SDK_DIGIT ('6' unless the
 * recipe has `digit`, #179) if C code, .rodata (a table and a multiply), .data (a written-back byte), the three RAM windows and
 * the registry all work. The digit is a sum over .rodata, never a constant in the code: it stays the sign that the code ran.
 * The windows are the bytes of layout.toml canary_bytes: each is written with two patterns, read back, and restored
 * to 0xFF. The registry check calls the first init and the first pre-tick entry through the sorted tables. */
#include "sdk.h"

/* volatile, or GCC folds the sum to a constant and keeps the toggled byte in a register (stage 0, first version) */
static volatile unsigned char probe = 0xA5;
#ifndef SDK_DIGIT
#define SDK_DIGIT 6
#endif
#if SDK_DIGIT < 0 || SDK_DIGIT > 9
#error "SDK_DIGIT is one character of the FIRMWARE screen: 0 to 9"
#endif
/* The first weight carries the digit (6: 1, 7: 2), so builds that differ only in it differ in this one byte; the fourth is what
 * a runaway loop would add */
static const volatile unsigned char weights[4] = {(SDK_DIGIT + 5) % 10, 1, 1, 0x40};
static volatile unsigned char init_ran = 0, tick_ran = 0;

static void canary_init(void)
{
	init_ran = 1;
}

static void canary_tick(void)
{
	tick_ran = 1;
}

SDK_INIT(00_canary, canary_init);
SDK_PRE_TICK(00_canary, canary_tick);

static int window_ok(unsigned addr)
{
	RB(addr) = 0xA5;
	if (RB(addr) != 0xA5)
		return 0;
	RB(addr) = 0x5A;
	if (RB(addr) != 0x5A)
		return 0;
	RB(addr) = 0xFF;
	return RB(addr) == 0xFF;
}

static int empty(const sdk_fn *begin, const sdk_fn *end)
{
	return begin == end;
}

static int registry_ok(void)
{
	if (empty(sdk_init_start, sdk_init_end) || empty(sdk_tick_start, sdk_tick_end))
		return 0;
	sdk_init_start[0]();
	sdk_tick_start[0]();
	return init_ran && tick_ran;
}

unsigned char sdk_canary(void)
{
	unsigned i, sum = 0;

	for (i = 0; i < 3; i++)
		sum += weights[i] * (i + 1);        /* SDK_DIGIT+5 + 2+3: 6 is 1+2+3, 7 is 2+2+3 */
	probe ^= 0xFF;
	if (probe != 0x5A)
		return '?';
	if (!window_ok(SDK_CANARY_BYTE_0) || !window_ok(SDK_CANARY_BYTE_1) || !window_ok(SDK_CANARY_BYTE_2))
		return '?';
	if (!registry_ok())
		return '?';
	return (unsigned char)('0' + sum % 10);
}
