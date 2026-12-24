/* #42 stage B: the battery percentage. See pct.c; the compositor (features/ov, OV_WIDGETS) decides when it is shown. */
#ifndef BPCT_H
#define BPCT_H

struct ov_rect;

/* BATT_FULL (100 %) and BATT_LOW (1 %), raw A/D: body.toml, the scale differs between bodies */
#define BATT_WARN 5u                  /* most it shows while the stock level is 1 */
#define BATT_FONT 9                   /* the camera's 12 x 12 live-view font, as REL; '%' is ours (rt/osd.c) */
#define BATT_ADV  8                   /* "100%": three digits 8 apart, then the 10-pixel '%' and a clear column = 35 pixels */

unsigned bpct_of(unsigned raw);       /* the estimate for one raw sample, 1..100 */
unsigned bpct_now(void);              /* once a pass: takes a new sample; the value to show, 0 = none */
int bpct_stale(void);                 /* 1 = the value on the plane is not the one to show */
void bpct_reset(void);                /* the widget is hidden */
void bpct_draw(const struct ov_rect *r);

#endif
