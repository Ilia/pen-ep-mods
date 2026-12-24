/* The host side of the gcov build (-DHOST): RAM model with the camera's addresses, an access-fault hook, and the registry
 * tables. Four regions: RAM, the plane, the page of the data windows, the page of the FIRMWARE digit. */
#include "sdk.h"

static unsigned char ram[0x800000], plane[0x20000], data[0x10000], ver[0x10000], scratch;
sdk_fn host_tick[8], host_init[8];
unsigned host_tick_n, host_init_n;
unsigned hw_fault_addr, hw_fault_nth, hw_fault_count;   /* the nth access to hw_fault_addr reads 0 / loses its write */

unsigned char *hw_ptr(unsigned a)
{
	if (a == hw_fault_addr && ++hw_fault_count == hw_fault_nth) {
		scratch = 0;
		return &scratch;
	}
	if (a >= 0x60000000u && a < 0x60000000u + sizeof ram)
		return ram + (a - 0x60000000u);
	if (a - PLANE_ADDR < sizeof plane)
		return plane + (a - PLANE_ADDR);
	if (a >> 16 == SDK_DATA_A_ORIGIN >> 16)
		return data + (a & 0xFFFF);
#ifdef VERSION_DIGIT
	if (a >> 16 == VERSION_DIGIT >> 16)
		return ver + (a & 0xFFFF);
#endif
	__builtin_trap();
}
