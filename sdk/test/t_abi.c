/* T10: the generic ABI check over every generated thunk (fw_api.toml row), in the simulator against the generated fakes.
 * For each row: the C caller's d2 d3 a2 a3 and sp come back, exactly that stock function ran once, its argument registers
 * hold what the row says (the C arguments moved, the constants loaded), the scripted result reaches d0, and a pointer
 * result also reaches a0 (GCC reads pointers from a0). */
#include "t_common.h"
#include "fw_tab.h"

#define A_VAL 0xA1A1A1A1u
#define B_VAL 0xB2B2B2B2u

static void want_reg(unsigned exp, unsigned got, int code)
{
	if (exp == FWT_A)
		check(got == A_VAL, code);
	else if (exp == FWT_B)
		check(got == B_VAL, code);
	else if (exp != FWT_ANY)
		check(got == exp, code);
}

int main(void)
{
	unsigned r, k, other;

	for (r = 0; r < sizeof fwt / sizeof fwt[0]; r++) {
		const struct fwt *t = &fwt[r];

		fk_reset();
		FKR[r] = 0x5EED0000u + r;
		LOGW[0x124 / 4] = A_VAL;
		LOGW[0x128 / 4] = B_VAL;
		LOGW[0x120 / 4] = (unsigned)t->fn;
		LOGW[0x110 / 4] = 0;
		run_c();
		regs_ok(1);
		check(FKL[r * 8] == 1, 3);
		for (other = 0; other < FW_ROWS; other++)
			if (other != r)
				check(FKL[other * 8] == 0, 4);
		for (k = 0; k < 4; k++)
			want_reg(t->exp[k], FKL[r * 8 + 1 + k], 5);
		check(LOGW[0x110 / 4] == 0x5EED0000u + r, 6);                    /* d0 is the stock result */
		if (t->ptr)
			check(LOGW[0x114 / 4] == 0x5EED0000u + r, 7);                /* and a0 too for a pointer */
	}
	check(sizeof fwt / sizeof fwt[0] == FW_ROWS, 8);
	return fails;
}
