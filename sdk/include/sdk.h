/* Entry points of the layer (hook/tick.c, rt/text.c, features/canary). See sdk/README.md. */
#ifndef SDK_H
#define SDK_H

#include "fw.h"

/* hook/tick.c */
void sdk_pre(void);                    /* runs every registered pre-tick (SDK_PRE_TICK), in the order of the names */
unsigned char sdk_init(void);          /* canary, then every SDK_INIT entry; returns the FIRMWARE minor digit */
int sdk_zero(void);                    /* default owner: never owns the plane */
void sdk_nop(void);                    /* default post */
#ifdef HOST
#define sdk_tick_start host_tick
#define sdk_tick_end   (host_tick + host_tick_n)
#define sdk_init_start host_init
#define sdk_init_end   (host_init + host_init_n)
#else
extern const sdk_fn sdk_tick_start[], sdk_tick_end[], sdk_init_start[], sdk_init_end[];   /* linker symbols */
#endif

/* features/canary: '0' + SDK_DIGIT (6, or the recipe's `digit`) when C code, .rodata, .data, the three RAM windows and the registry work, '?' if not */
unsigned char sdk_canary(void);

/* rt/text.c: 5x7 text on the plane, `scale` pixels per dot, `colour` = palette index */
void sdk_text(unsigned x, unsigned y, unsigned scale, unsigned colour, const char *s);
/* the same in white with its background: every pixel of the 6 x 7 cells is written once, 1 or 0, so a redraw over itself
 * does not blink. Returns the x after the last cell */
unsigned sdk_text_solid(unsigned x, unsigned y, unsigned scale, const char *s);
#ifdef HOST
#define SDK_DATA_B                    /* the host build has one data section */
#else
#define SDK_DATA_B __attribute__((section(".data_b")))   /* the larger RAM window (layout.toml data_b) */
#endif
/* text in the camera's own live-view font `font` (rt/osd.c; 7 = the 12 x 20 font of most live-view text, 9 = the
 * 12 x 12 one of its small labels), one glyph every `adv` pixels, filling the whole box x, y, w, h (w <= 192): every
 * pixel written once, 0 where no glyph is. adv 0 = ink spacing, as the camera sets REL: each glyph's first drawn column
 * on the previous glyph's last one, a space or a missing glyph 5 columns. Returns the x after the last glyph */
unsigned osd_text(unsigned x, unsigned y, unsigned w, unsigned h, unsigned font, unsigned adv, const char *s);
unsigned osd_glyph(unsigned font, unsigned c);   /* the glyph's address, 0 for a character the font lacks */

#endif
