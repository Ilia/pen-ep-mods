/* E068 type-5 queue ABI, eligibility and diagnostic plane (probes 7–10). */
#include "fw.h"
#include "font5x7.h"
#define H(a) (*(volatile unsigned short *)(a))
typedef unsigned char byte;
typedef unsigned short half;

struct message {
	unsigned context;
	void (*done)(unsigned);
	half type;
	byte one, pad;
	half mode, param;
	byte reserved[56];
};
struct work {
	struct message *message;
	unsigned fields[3];
	half *data;
};
struct request {
	struct work *work;
	void (*reply)(void);
	half link, transport, phase;
	byte command, page;
	half param, ack, length, pad;
	byte *buf;
	half tx_length, unused;
	byte *tx;
};
_Static_assert(sizeof(struct message) == 72 && __builtin_offsetof(struct request, buf) == 24, "lens ABI");
extern void cap_enqueue(volatile struct message *);
extern byte *cap_alloc(unsigned);
extern void cap_reply(void);

static volatile byte shadow[ROWS][23] __attribute__((section(".shadow")));

#ifdef TRACE_GATES
/* Keep the short-circuit order of the pinned predicates below. Return
 * the failed check directly: rereading these cells can miss a transient. */
static unsigned idle_fault(void)
{
	if (RW(MOV_TIMEOUT) != 60) return 1;
	if (RB(TAKEFCS_LV) != 1) return 2;
	if (RB(TAKEFCS_MF)) return 3;
	if (RB(0x601F79A6)) return 4;
	if (RB(0x601F79AA)) return 5;
	if (H(0x601E9B36)) return 6;
	if (H(0x6023EC70)) return 7;
	if (H(0x6023EC74)) return 8;
	if (RB(0x6023EC76)) return 9;
	return 0;
}

static unsigned idle(void)
{
	return !idle_fault();
}

static unsigned active_fault(void)
{
	unsigned fault = idle_fault();
	if (fault) return fault;
	if (H(0x601E9B30) != 1 || H(0x601E9B52) != 0x110A || H(0x601E77C8)) return 10;
	if ((half)fw_get(0xC011) != 4) return 11;
	if ((half)fw_get(0xC021)) return 12;
	if ((half)fw_get(0x8DE1)) return 13;
	unsigned flags = RW(0x601E75A4);
	if (flags & 0x10000) return 14;
	if (flags & 0x10000000) return 15;
	return 0;
}
#else
static unsigned idle(void)
{
	return RW(MOV_TIMEOUT) == 60 && RB(TAKEFCS_LV) == 1 &&
	       !RB(TAKEFCS_MF) && !RB(0x601F79A6) && !RB(0x601F79AA) &&
	       !H(0x601E9B36) && !H(0x6023EC70) && !H(0x6023EC74) && !RB(0x6023EC76);
}

#ifdef ANY_LENS
/* Read-only capability probe: any native lens with the primary link up.
 * Keep the shooting gates; the 17mm model and focal checks do not apply. */
static inline unsigned eligible(void)
{
	return idle() && H(0x601E9B30) == 1 && !H(0x601E77C8) &&
	       (half)fw_get(0xC011) == 4 &&
	       !(half)fw_get(0xC021) && !(half)fw_get(0x8DE1);
}
#else
static inline unsigned eligible(void)
{
	return idle() && H(0x601E9B30) == 1 && H(0x601E9B52) == 0x110A &&
	       !H(0x601E77C8) && (half)fw_get(0xC011) == 4 &&
	       !(half)fw_get(0xC021) && !(half)fw_get(0x8DE1);
}
#endif
#endif

static unsigned word(const byte *p)
{
	return p[0] | p[1] << 8 | p[2] << 16 | (unsigned)p[3] << 24;
}

/* Only repaint changed glyphs on the stage-0 plane. */
static void cell(unsigned r, unsigned c, byte ch)
{
	unsigned g = 0, x, y;
	volatile byte *p = PLANE + (8 + 14 * r) * PLANE_W + 4 + 12 * c;
	if (shadow[r][c] == ch)
		return;
	shadow[r][c] = ch;
	while (FONT_CHARS[g] != ch)
		g++;
	for (y = 0; y < 14; y++, p += PLANE_W)
		for (x = 0; x < 12; x++)
			p[x] = !!(font5x7[g][y >> 1] & (16 >> (x >> 1)));
}

static void line(unsigned r, const char *name, unsigned a, unsigned b)
{
	const char *hex = "0123456789ABCDEF";
	unsigned i;
	for (i = 0; i < 6; i++)
		cell(r, i, name[i]);
	cell(r, 14, ' ');
	for (i = 0; i < 8; i++) {
		cell(r, 13 - i, hex[a & 15]);
		cell(r, 22 - i, hex[b & 15]);
		a >>= 4;
		b >>= 4;
	}
}

static inline void clear_shadow(void)
{
	unsigned r, c;
	if (PLANE[0] != 1) {
		PLANE[0] = 1;
		for (r = 0; r < ROWS; r++)
			for (c = 0; c < 23; c++)
				shadow[r][c] = 0;
	}
}
