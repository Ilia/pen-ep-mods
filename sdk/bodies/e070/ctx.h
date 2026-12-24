/* E-P2: the E-P1's cells and calls, and one more condition: fw_plane_show(2) does nothing while either guard byte is 1
 * (#136 2.3), so nothing is drawn for a show that would be dropped. */
#define PLANE_MAY_SHOW() (fw_plane_gate() == 0 && RB(PLANE_GUARD_A) != 1 && RB(PLANE_GUARD_B) != 1)
#include "ctx_truepic5.h"
