/* #17 active film name. See film.c; the compositor (features/ov) decides when it is shown. */
#ifndef FILM_H
#define FILM_H

struct ov_rect;

#define FILM_MAX 15                   /* longest card name (docs/look-files.md): 150 pixels in the camera font */
#ifndef FILM_TEXTS
#define FILM_TEXTS 0xAFE8F234u        /* live text table: 16 bytes per text, word 0 = record address */
#endif
#define FILM_FONT 7                   /* the camera's 12 x 20 live-view font (rt/osd.c), one glyph every 10 pixels */
#define FILM_ADV  10

unsigned film_code(void);
unsigned film_name(unsigned code, char *out);
void film_reset(void);
int film_stale(void);
void film_draw(const struct ov_rect *r);

#endif
