/* #17 active film name. See film.c; the compositor (features/ov) decides when it is shown. */
#ifndef FILM_H
#define FILM_H

struct ov_rect;

#define FILM_MAX 15                   /* longest card name (docs/look-files.md): at most 151 pixels in font 9 (M, V, W are 11 wide) */
#ifndef FILM_TEXTS
#define FILM_TEXTS 0xAFE8F234u        /* live text table: 16 bytes per text, word 0 = record address */
#endif
#define FILM_FONT 9                   /* the camera's 12 x 12 live-view font (rt/osd.c), as REL and the battery (owner, 2026-12-23) */
#define FILM_ADV  0                   /* ink spacing: font 9's I is 4 columns, M 11 */
#define FILM_INDENT 2                 /* clear columns before the text: the box starts on a whole cell, the text 5 pixels after the mode icon */

unsigned film_code(void);
unsigned film_name(unsigned code, char *out);
void film_reset(void);
int film_stale(void);
void film_draw(const struct ov_rect *r);

#endif
