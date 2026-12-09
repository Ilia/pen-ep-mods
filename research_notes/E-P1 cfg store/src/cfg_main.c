/* #92 `cfg` / `cfgr` test vehicle: once per boot, from the first live-view pass, store a marker in field F29 and count
 * boots in F28. Digit (FIRMWARE minor digit): 2 marker absent, cfg_set stored it and cfg_get reads it back; 7 marker
 * found from an earlier boot (the record survived power-off); 3 the store failed. Every boot changes F28, so every
 * boot writes the other slot (T4). A build without this file has no consumer and writes nothing. */
#include "cfg.h"

#define MARK 0x600DCAFEu

static unsigned char done CFG_SECTION = 0;

unsigned char selftest(void)
{
	unsigned char r = cfg_set(29, MARK);

	cfg_set(28, cfg_get(28) + 1);
	if (r == 2)
		return '7';
	return cfg_get(29) == MARK ? '2' : '3';
}

int hook_tick(void)
{
	if (!done) {
		done = 1;
		VERSION_DIGIT = selftest();
	}
	return 0;
}
