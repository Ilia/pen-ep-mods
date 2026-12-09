/* The stage-0 overlay demo as a feature of the shared layer: white "2.6" at the left edge of live view. It is the plane's
 * owner (SDK link owner = s0_tick, same logic as research_notes/E-P1 2.6 stage 0/src/s0.c, camera-passed). #49's
 * compositor (features/ov) replaces it. */
#include "sdk.h"

#define TEXT       "2.6"
#define TEXT_X     8                 /* plane pixels (320x240 = the LCD) */
#define TEXT_Y     108
#define TEXT_SCALE 2

/* owner of the plane: 1 = this code drew and showed it, 0 = not ours (or not shown) */
static unsigned char owned = 0;

/* One pass: 1 when this code owns the plane (the chain then skips the v25 peaking body), 0 to let peaking run: in MF
 * with a PEAKING colour, and whenever there is nothing to show (peaking's off path then hides a plane still shown). */
int s0_tick(void)
{
	if (RW(MOV_TIMEOUT) != 60 || RB(TAKEFCS_LV) != 1 || RB(FACE_OWNER) == 0 || fw_display_lcd() != 0) {
		owned = 0;
		return 0;
	}
	if (RB(TAKEFCS_MF) == 1 && (unsigned char)(fw_get(PRM_PEAKING) - 1) < 3) {
		owned = 0;
		return 0;
	}
	if (fw_plane_gate() != 0) {
		owned = 0;
		return 0;
	}
	if (!owned || RB(SHOWN_KIND) != 2) {
		fw_plane_clear(PLANE_ID, 1);
		sdk_text(TEXT_X, TEXT_Y, TEXT_SCALE, 1, TEXT);
		fw_plane_show(2, PLANE_ID);
		owned = 1;
	}
	return 1;
}
