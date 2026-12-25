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
struct ov_rect { unsigned short x, y, w, h; unsigned char bit; };   /* plane pixels */

#ifdef OV_WIDGETS                         /* 2.7: the film name (#17), the focus meter (#41) and the battery (#42), each switched by its own menu row (#50) */
#ifdef OV_DIAG_ROW                       /* #136, E-P2: BATTERY % RAW shows the probe panel (features/batt/diag.c) */
#define OV_DIAG  0x20
#define OV_BUILT (OV_LABEL | OV_METER | OV_BATT | OV_DIAG)
#else
#define OV_BUILT (OV_LABEL | OV_METER | OV_BATT)
#endif
#define OV_INFO_BATT  7040u              /* info ids of the rows' own storage: 0 or never written = OFF, 1 = ON */
#define OV_INFO_METER 7041u
#define OV_INFO_FILM  7042u
#define OV_ROW(id) (fw_info(id) == 1)
/* what the camera shows (probe e-p1-v27-cleanp, owner's photos 2026-12-23): info 40 is the INFO style, 0 = the picture only,
 * 1 = information, histogram or grid, 11 = level gauge, the same in MF and AF (PICTURE_ONLY of ctx.h); LV_LAYOUT is 5 or 6 in live view, 8 in Live
 * Control and the Fn picker (LIVE_CONTROL), whose help text lies where the meter is */
#define OV_INFO_STYLE 40u               /* asked by PICTURE_ONLY() where the body has it (sdk/include/ctx_truepic5.h) */
#define OV_CELLS (PLANE_W / 2)          /* the marks body's cells a row, 2 x 2 pixels each */
/* the name: top left, on the battery's row in the same 12 x 12 font, 5 pixels right of the stock mode icon, whose M ends at
 * x 36 (owner's photos of overlays10, 2026-12-23). Two clear columns, x 40 and 41, the text from 42. The marks body works in
 * 2 x 2 cells and leaves out exactly this box (ov_holes): a cell of the hole that the widget did not write would keep the marks
 * of a pass without holes (Live Control with peaking). 151 columns hold the longest name */
#define OV_LABEL_RECT {40, 6, 154, 12, OV_LABEL}
#define OV_METER_RECT {PLANE_W / 2 - 60, 192, 124, 14, OV_METER}
/* the battery: "100%" in the 12 x 12 font, 35 pixels and a clear column, then one more to end on a whole cell; top right, in
 * the place of the stock battery icon (about x 295..318, rows 5..17, owner's photos 2026-12-23), which gives way while the
 * BATTERY % row is ON, out of the warning band (features/batt/mark.S); the number's middle row is the icon's. In the warning band the number gives way to
 * the stock blinking icon. Its cells for the marks body are this box, x 280..315 of 320 */
#define OV_BATT_RECT  {PLANE_W - 40, 6, 36, 12, OV_BATT}
#else
#define OV_LABEL_RECT {8, 108, 36, 14, OV_LABEL}
#define OV_METER_RECT {PLANE_W / 2 - 60, 216, 120, 14, OV_METER}
#ifdef OV_WITH_BATT   /* #42 stage A (sdk/features/batt): the BATT widget, a 17-character line at scale 2, top right */
#define OV_BUILT (OV_LABEL | OV_PROBE | OV_BATT)
#define OV_BATT_RECT {PLANE_W - 212, 8, 204, 14, OV_BATT}
int batt_stale(void);                       /* 1 = what the widget shows has changed since it was drawn */
void batt_draw(const struct ov_rect *r);
#else
#define OV_BUILT (OV_LABEL | OV_PROBE)   /* bits the compositor can draw today */
#define OV_BATT_RECT {PLANE_W - 64, 8, 56, 14, OV_BATT}
#endif
#endif

#ifndef OV_DEFAULT
#define OV_DEFAULT OV_LABEL              /* the persistent default is baked in (D2a); builds override with -DOV_DEFAULT */
#endif
#define OV_LABEL_TEXT "2.6"

#define OV_NRECT 3
extern const struct ov_rect ov_layout[OV_NRECT];

#ifdef OV_WIDGETS
/* what the marks body leaves out (sa.S, HOLES): kind of each of the PLANE_H / 2 cell rows, times 8; cells to draw / skip per set of
 * widgets (1 name, 2 meter) and kind. sa_body reads the table's address and the set's offset from its two RAM cells, and a
 * row's list at table + OV_CROWS + kind + set. With the battery shown the table is row_b: its kinds are OV_CROWS more, so they reach the
 * same lists past row[], and its battery rows reach kind 5 instead of 0 */
#define OV_KINDS 6
#define OV_CROWS (PLANE_H / 2)
struct ov_holes { unsigned char row_b[OV_CROWS], row[OV_CROWS], span[4][OV_KINDS][8]; };
extern const struct ov_holes ov_holes;
#endif

extern unsigned char ov_user, ov_last;

unsigned ov_effective(void);          /* the byte of the bits above wanted this pass */
void ov_set(unsigned bits, int on);   /* the one writer of ov_user (#50, #51); bits 0 and 1 are ignored */
int ov_tick(void);                    /* 0 = the marks body (sa_body) owns the plane this pass, 1 = the compositor drew or hid it */
#ifndef OV_WIDGETS
void ov_post(void);                   /* after the marks body: stamp the widgets over the marks */
#endif

#endif
