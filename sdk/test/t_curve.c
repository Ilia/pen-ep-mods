/* The battery curve with this body's own BATT_LOW / BATT_FULL (t_widgets.c runs with the E-P1's, its samples are written for
 * them): 1 % up to the stock warning, 100 % from a just-charged pack, a straight line between. */
#include "t_common.h"
#include "../features/ov/ov.h"
#include "../features/batt/pct.h"

int main(void)
{
	unsigned i, prev = 1;

	check(bpct_of(0) == 1 && bpct_of(BATT_LOW - 1) == 1 && bpct_of(BATT_LOW) == 1, 1);
	check(bpct_of(BATT_FULL - 1) == 99 && bpct_of(BATT_FULL) == 100 && bpct_of(1023) == 100, 2);
	check(bpct_of((BATT_LOW + BATT_FULL) / 2) == 50, 3);
	for (i = BATT_LOW; i <= BATT_FULL; i++) {
		check(bpct_of(i) >= prev && bpct_of(i) <= prev + 1, 4);
		prev = bpct_of(i);
	}
	return fails;
}
