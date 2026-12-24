/* E-P3 (TruePic VI): the same questions as sdk/include/ctx_truepic5.h, asked of other cells (#147 sections 2.3-2.5: V
 * addresses, I values; probe P0 confirms them). The plane is img3, shown from a buffer of our own: which way it is shown is
 * the P0 build's decision, so the plane calls are functions that build supplies (#147: plane_e085.c). */
#ifndef CTX_E085_H
#define CTX_E085_H

#define LV_RUNS()        (RW(MOV_TIMEOUT) == LV_THROUGH)
#define LV_IS_ON()       (RB(GUI_SUPER) == 2)
#define FOCUS_IS_MF()    (RW(TAKE_FOCUS) != 0 && RB(RW(TAKE_FOCUS) + 5) == 1)      /* a pointer: 0 before the task runs */
#define OUTPUT_IS_LCD()  (fw_disp_dev() == 1)
#define PICTURE_ONLY()   (RB(GUI_STATE) == 0x09)
#define LIVE_CONTROL()   (!((1u << (RB(GUI_STATE) & 31)) & (1u << 3 | 1u << 4 | 1u << 5 | 1u << 9 | 1u << 11)))   /* no still live-view state */

#define PLANE_IS_FREE()  (RW(IMG3_SHADOW) == 0 || RW(IMG3_SHADOW) == PLANE_ADDR)
#define PLANE_MAY_SHOW() (RB(DISP_GATE) == 2)
int plane_shown(void);                 /* 1 = our buffer is on img3 */
void plane_clear(void);
void plane_show(void);
void plane_hide(void);
#define PLANE_IS_SHOWN() (plane_shown())

#endif
