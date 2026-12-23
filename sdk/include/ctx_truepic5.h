/* What the shared C asks the camera, on the TruePic V bodies (E-P1, E-P2): the same cells and calls at different addresses.
 * Included through the body's ctx.h (sdk/bodies/<code>/ctx.h). See sdk/README.md, "Bodies". */
#ifndef CTX_TRUEPIC5_H
#define CTX_TRUEPIC5_H

#define LV_RUNS()        (RW(MOV_TIMEOUT) == LV_THROUGH)     /* the mov task shows live view */
#define LV_IS_ON()       (RB(TAKEFCS_LV) == 1)               /* ... and so says the focus side */
#define FOCUS_IS_MF()    (RB(TAKEFCS_MF) == 1)
#define OUTPUT_IS_LCD()  (fw_display_lcd() == 0)
#define PICTURE_ONLY()   (fw_info(OV_INFO_STYLE) == 0)       /* #51: INFO style 0, the picture alone (ov.h) */
#define LIVE_CONTROL()   (RB(LV_LAYOUT) == LV_CONTROL)       /* Live Control or the Fn picker */

/* the plane: the face-detection plane, shared with the face task */
#define PLANE_IS_FREE()  (RB(FACE_OWNER) != 0)
#define PLANE_IS_SHOWN() (RB(SHOWN_KIND) == 2)
#ifndef PLANE_MAY_SHOW
#define PLANE_MAY_SHOW() (fw_plane_gate() == 0)
#endif
#define plane_clear()    fw_plane_clear(PLANE_ID, 1)
#define plane_show()     fw_plane_show(2, PLANE_ID)
#define plane_hide()     fw_plane_show(4, 0)

#endif
