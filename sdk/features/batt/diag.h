/* #136: BATTERY % RAW, the readings the dropped E-P2 probe (e-p2-v27-sdk0) was to take, shown by the candidate itself. See diag.c. */
#ifndef DIAG_H
#define DIAG_H

#define OV_BATT_RAW 2u                /* the value of the BATTERY % row (info 7040) that shows the panel: OFF 0, ON 1, RAW 2 */
#define DIAG_X      8u                /* three lines of 5 x 7 text at scale 2 (12 x 14 a character), left edge */
#define DIAG_Y      140u              /* first line; the next two 16 pixels down: clear of the top row and of the meter (y 192) */
#define DIAG_LINE   16u
#define DIAG_CHARS  25u               /* characters a line, every one written on each draw: 25 x 12 = 300 pixels */
#define DIAG_BUF    (DIAG_CHARS + 8u)    /* a line as formatted: the longest is 28 (R60000 M255 S255 L255 C65535), cut to DIAG_CHARS */

void diag_sample(void);               /* every pass, whatever the screen: the maxima and minima since power-on */
int diag_stale(void);                 /* 1 = the panel on the plane is not the one to show */
void diag_reset(void);                /* the panel is hidden */
void diag_draw(void);
void diag_lines(char out[3][DIAG_BUF]);          /* the three lines, padded with spaces and cut to DIAG_CHARS (tests) */

#endif
