/* The host side of the gcov build (-DHOST): RAM model with the camera's addresses, an access-fault hook, and the registry
 * tables. Four regions as the simulator maps them. */
#include "sdk.h"

static unsigned char ram[0x400000], plane[0x20000], data[0x10000], ver[0x20000], scratch;
sdk_fn host_tick[8], host_init[8];
unsigned host_tick_n, host_init_n;
unsigned hw_fault_addr, hw_fault_nth, hw_fault_count;   /* the nth access to hw_fault_addr reads 0 / loses its write */

unsigned char *hw_ptr(unsigned a)
{
	if (a == hw_fault_addr && ++hw_fault_count == hw_fault_nth) {
		scratch = 0;
		return &scratch;
	}
	if (a >= 0x60000000u && a < 0x60400000u)
		return ram + (a - 0x60000000u);
	if (a >= 0xAEE20000u && a < 0xAEE40000u)
		return plane + (a - 0xAEE20000u);
	if (a >= 0xAF330000u && a < 0xAF340000u)
		return data + (a - 0xAF330000u);
	if (a >= 0xAF360000u && a < 0xAF380000u)
		return ver + (a - 0xAF360000u);
	__builtin_trap();
}
