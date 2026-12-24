/* The SDK's view of the stock firmware for C features. Prototypes, data-cell addresses and the thunks come from
 * the body's fw_api.toml (gen_fw.py -> fw_gen.h), its numbers from body.toml (body.py -> body_gen.h), its questions and plane
 * calls from ctx.h; this file adds the access macros. No number of one body may stand in the shared sources. See sdk/README.md. */
#ifndef FW_H
#define FW_H

#include "fw_gen.h"
#include "layout_gen.h"
#include "body_gen.h"

#ifdef HOST
/* host build (gcov only): the same code against a RAM model, see sdk/test/host_hw.c */
unsigned char *hw_ptr(unsigned addr);
#define RB(a) (*(volatile unsigned char *)hw_ptr(a))
#define RW(a) (*(volatile unsigned int *)hw_ptr(a))
#define PLANE ((volatile unsigned char *)hw_ptr(PLANE_ADDR))
_Static_assert(sizeof(int) == 4, "the camera has 32-bit int");
#else
#define RB(a) (*(volatile unsigned char *)(a))
#define RW(a) (*(volatile unsigned int *)(a))
#define PLANE ((volatile unsigned char *)PLANE_ADDR)
#endif

/* PLANE: PLANE_W x PLANE_H pixels of one byte, rows PLANE_PITCH bytes apart, palette index 0 = transparent (body.toml) */
_Static_assert(PAL_WHITE == 1, "rt/text.c and the font code write white as 1");
#include "ctx.h"

#define PRM_PEAKING 0x9A21u   /* PEAKING row: 0 off, 1 red, 2 yellow, 3 white */
#define PRM_ZEBRA   0x81F1u   /* ZEBRA row: 0..3 */
#define PRM_PKLVL   0x30C1u   /* PEAKING LVL row: raw 0 NORMAL, 1 LOW, 2 HIGH */

/* registered work (hook/tick.c): void fn(void) run every live-view pass, in the order of the names */
typedef void (*sdk_fn)(void);
#ifdef HOST   /* the registry is a table filled by constructors, in definition order (the sorted linker tables are tested in the simulator) */
extern sdk_fn host_tick[8], host_init[8];
extern unsigned host_tick_n, host_init_n;
#define SDK_PRE_TICK(name, fn) __attribute__((constructor)) static void sdk_reg_tick_##name(void) { host_tick[host_tick_n++] = fn; }
#define SDK_INIT(name, fn)     __attribute__((constructor)) static void sdk_reg_init_##name(void) { host_init[host_init_n++] = fn; }
#else
#define SDK_PRE_TICK(name, fn) static const sdk_fn sdk_tick_##name __attribute__((used, section(".sdk_tick." #name))) = fn
#define SDK_INIT(name, fn)     static const sdk_fn sdk_init_##name __attribute__((used, section(".sdk_init." #name))) = fn
#endif

#endif
