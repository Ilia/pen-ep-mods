/* #49 overlay compositor: one enable state, one drawing order, one owner of the live-view plane (docs/specs/issue-49). */
#ifndef OV_H
#define OV_H

#include "sdk.h"

/* effective-state bits (spec section 3.1). 0 and 1 come from the settings, never from ov_user */
#define OV_PEAK  0x01    /* PEAKING row 1..3, in MF, in live view */
#define OV_ZEBRA 0x02    /* ZEBRA row 1..3 */
#define OV_BATT  0x04    /* #42, built only with OV_WITH_BATT (sdk/features/batt) */
#define OV_METER 0x08    /* #41, not built */
#define OV_LABEL 0x10    /* #17 film name; until then stage 0's "2.6" */
#define OV_PROBE 0x40    /* layout probe: an outline round every rect of the table (diagnostic builds) */
#define OV_CLEAN 0x80    /* #51: nothing is drawn, the plane is hidden */
#ifndef OV_DEFAULT
#define OV_DEFAULT OV_LABEL              /* the persistent default is baked in (D2a); builds override with -DOV_DEFAULT */
#endif
#define OV_LABEL_TEXT "2.6"

struct ov_rect { unsigned short x, y, w, h; unsigned char bit; };   /* plane pixels, 320x240 */

#ifdef OV_WITH_BATT   /* #42 stage A (sdk/features/batt): the BATT widget, a 17-character line at scale 2, top right */
#define OV_BUILT (OV_LABEL | OV_PROBE | OV_BATT)
#define OV_BATT_RECT {108, 8, 204, 14, OV_BATT}
int batt_stale(void);                       /* 1 = what the widget shows has changed since it was drawn */
void batt_draw(const struct ov_rect *r);
#else
#define OV_BUILT (OV_LABEL | OV_PROBE)   /* bits the compositor can draw today */
#define OV_BATT_RECT {256, 8, 56, 14, OV_BATT}
#endif
#define OV_NRECT 3
extern const struct ov_rect ov_layout[OV_NRECT];

extern unsigned char ov_user, ov_last;

unsigned ov_effective(void);          /* the byte of the bits above wanted this pass */
void ov_set(unsigned bits, int on);   /* the one writer of ov_user (#50, #51); bits 0 and 1 are ignored */
int ov_tick(void);                    /* 0 = the marks body (sa_body) owns the plane this pass, 1 = the compositor drew or hid it */
void ov_post(void);                   /* after the marks body: stamp the widgets over the marks */

#endif
