/* #92 stage C0 (`e-p1-v26-cfg0`): does a value that our code stores in the settings array survive power-off with no
 * menu action? Once per boot, from the first live-view pass: read indices 4310-4999 (spare tail of tag 0x85D4), then
 * walk the two probe cells P0 = 4936 and P1 = 4999 through 1 -> 2 -> 5 -> 1 ... and show the result as the FIRMWARE
 * minor digit (BODY 2.N). Digits: 1 cells were 0, written C0DE0001 / C0DE0002; 2 found those, wrote C0DE0003 into P0
 * (kept across power-off); 5 found C0DE0003 (kept again), cleared both; 3 any other value in the two cells; 4 a
 * non-zero entry elsewhere in 4310-4999 (nothing written). */
#include "cfg.h"

#define P0 4936u
#define P1 4999u

static unsigned char done CFG_SECTION = 0;

unsigned char probe(void)
{
	unsigned i, p0, p1;

	for (i = 4310; i <= 4999; i++)
		if (i != P0 && i != P1 && fw_cfg_rd(i))
			return '4';
	p0 = fw_cfg_rd(P0);
	p1 = fw_cfg_rd(P1);
	if (!p0 && !p1) {
		fw_cfg_wr(P0, 0xC0DE0001u);
		fw_cfg_wr(P1, 0xC0DE0002u);
		return '1';
	}
	if (p0 == 0xC0DE0001u && p1 == 0xC0DE0002u) {
		fw_cfg_wr(P0, 0xC0DE0003u);
		return '2';
	}
	if (p0 == 0xC0DE0003u && p1 == 0xC0DE0002u) {
		fw_cfg_wr(P0, 0);
		fw_cfg_wr(P1, 0);
		return '5';
	}
	return '3';
}

int hook_tick(void)
{
	if (!done) {
		done = 1;
		VERSION_DIGIT = probe();
	}
	return 0;
}
