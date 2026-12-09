/* Host build of the same scenarios (scen.c) for coverage: cfg.c and the hook C file are included into this translation unit
 * (so the test can reset their static state), the thunks are C, the stock functions are the fakes of scen.c.
 *   cc -DCFG_HOST -DMAIN_C='"cfg_main.c"' ... glue_host.c scen.c   (or "cfg0.c"); argument 1 = vectors.bin (core run only). */
#include <stdio.h>
#include <stdlib.h>
#include "scen.h"
#include "cfg.h"

volatile unsigned char host_digit;
static int fail_at;

unsigned fw_cfg_rd(unsigned idx) { fake_a0 = 0; return fake_get(TAG, idx); }
void fw_cfg_wr(unsigned idx, unsigned val) { fake_a0 = 0; fake_val = val; fake_set(TAG, idx); }

#include "../src/cfg.c"
#include MAIN_C

void fail(int line) { if (!fail_at) fail_at = line; }
void say(const char *s) { fputs(s, stdout); }
void reboot(void) { s.base = NOT_INITED; s.seq = 0; s.spare = 0; done = 0; }
unsigned T_get(unsigned id) { return cfg_get((unsigned char)id); }
unsigned T_set(unsigned id, unsigned v) { return cfg_set((unsigned char)id, v); }
void T_reset(void) { cfg_reset(); }
unsigned T_tick(void) { return (unsigned)hook_tick(); }
unsigned char digit_get(void) { return host_digit; }
void digit_set(unsigned char c) { host_digit = c; }

int main(int argc, char **argv)
{
#ifdef WANT_CORE
	unsigned *v = 0, n = 0;
	FILE *f = argc > 1 ? fopen(argv[1], "rb") : 0;

	if (f) {
		fseek(f, 0, SEEK_END);
		n = (unsigned)(ftell(f) / 520);
		fseek(f, 0, SEEK_SET);
		v = malloc(520u * n);
		if (fread(v, 520, n, f) != n)
			return 2;
		fclose(f);
	}
	scen_core(v, n);
	scen_selftest();
#else
	(void)argc; (void)argv;
	scen_probe();
#endif
	if (fail_at) {
		printf("FAIL line %d\n", fail_at);
		return 1;
	}
	return 0;
}
