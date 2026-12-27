/* #41 focus contrast meter. See meter.c; the compositor (features/ov) decides when it is shown. */
#ifndef METER_H
#define METER_H

struct ov_rect;

#define METER_BAR     96u     /* longest bar, plane pixels */
#define METER_CAPTION 26u     /* "REL" in the camera's 12 x 12 font (3 glyphs 8 apart) and a gap; + bar + 2 frame = the rect's 124 */
#define METER_FONT    9
#define METER_ADV     8
#define METER_ARM     14u     /* length of a corner mark, outline included */
#ifndef METER_FLOOR
#define METER_FLOOR   24u     /* smallest reference value: to be tuned on the camera (flat wall against a chart) */
#endif

void meter_reset(void);                          /* forget the reference: the meter was hidden */
int meter_stale(void);                           /* once per live-view pass; 1 = draw it again */
void meter_draw(const struct ov_rect *r);

#endif
