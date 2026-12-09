/* E-P1 2.7 stage P5 (issue #117, e-p1-v27-ringprobe5): the E-P5 private-status ring counter, asked of the lens through the E-P1's own queue (README section 14).
 * This code NEVER sends the stock ring-on / ring-off lens command (no ring_cmd, no 0x6F23D886 thunk is linked): the lens sees stock's traffic plus these asks.
 * Once per power-on, in live view with AF idle and the ring not on (TakeFcs +6 == 0), after DWELL passes: the private-status ASK, a type-5 message built as the E-P5
 * builds it (E-P5 0x7E1E183A): {+8: 05 00, +10: 01, +12: 50 00, +14: 00 00}, from the pool 0x6F1DBFF6 into the queue 0x6F1CF2F8. Only if word 1 of the reply has bit 0
 * set (ring-count capable): the 0x51 poll {05 00, 01, 51 00, 00 06} (E-P5 0x7E1E1E35, flags 0x0600) every POLL_GAP passes, whose reply tail holds the u16 ring count
 * (E-P5 parser 0x7E1E7763-0x7E1E77D0). The E-P1's own reply code ignores both modes (0x6F1D2157 / 0x6F1D215B are `clr d0; retf`), so the 24 bytes of its reply
 * dispatcher at 0x6F1D8B91 are replaced (askcmd.S, .askhook) by a call to ask_reply(), which copies the raw words; ask_done() is the message's completion callback.
 * Freestanding C, linked by ring5.ld; no .bss (state is initialised .data through the 0xAF.. alias).
 * Original header (ring.c .. ring3.c): the lens ring probe; ring_sample() runs every live-view pass; ring_draw() paints the numbers on the stage-0 overlay plane when
 * stage 0 owns it. */
#include "fw.h"
#include "font5x7.h"

#define RH(a) (*(volatile unsigned short *)(a))
#define RL(a) (*(volatile unsigned int *)(a))

#define LENS_CNT  0x601E75C6u   /* u16: ring count or focus position (U) */
#define LENS_FLG  0x601E75A8u   /* u8: change posts event 0x04060051 */
#define LENS_WORD 0x601E75A4u   /* u32: the lens record state (A4) */
#define LENS_C4   0x601E75C4u   /* u8: record byte +32 */
#define LENS_ID   0x601E9B52u   /* u16: lens ID (table of 0x6F1D0DBB; 0x0B0A = no lens) */
#define LASTC     0x601E9B40u   /* u16: last count the stock poll handler kept */
#define REL70     0x6023EC70u   /* u16 take_ready_mode */
#define REL72     0x6023EC72u   /* u8 mf operation flag */
#define REL74     0x6023EC74u   /* u16 af status */
#define REL76     0x6023EC76u   /* u8 take_ready exec flag */
#define TAKEFCS   0x601F79A4u   /* struct: +1 MF, +2 S-AF+MF, +9 live view */
#define T6        0x601F79AAu   /* TakeFcs +6 manual = ring-on sent (by stock: this code never sets it) */
#define PRM_MODE  0xC011u       /* 3 P, 4 A, 5 S, 6 M */
#define PRM_FOCUS 0xC021u       /* 0 S-AF, 1 MF, 2 C-AF */
#define PRM_AFMF  0x8DE1u       /* 1 = S-AF+MF */
#define DWELL     12            /* settled passes before a send: stock's mode_update has long finished (the 2 s pause rule of the owner test) */
#define POLL_GAP  24            /* eligible passes between two polls: about 2 s */
#define ASK       0x50u         /* the private-status ask (E-P5 0x7E1E185D) */
#define POLL      0x51u         /* the poll with the ring count in its tail (E-P5 0x7E1E1E35) */
#define POLL_FLAGS 0x0600u     /* E-P5's default flags: 0x0200 | 0x0400 (0x0800 only for a lens flag we do not know) */
#define TAIL      30            /* the poll reply: 30 bytes of status (E-P1 parser 0x6F1D200D, E-P5 0x7E1E7609), then `count` u32 words, then the u16 */

#define COLS 26
#define ROWS 11
#define X0   4
#define Y0   8
#define CW   12                 /* glyph 5x7 at scale 2 in a 6x7 cell: 12 x 14 px */
#define CH   14

/* the stock message, as 0x6F1CDC23 and E-P5 0x7E1E183A fill it: 72 bytes from the pool, the queue writes +68 */
struct msg {
	unsigned ctx, cb;
	unsigned short type;
	unsigned char one, pad;
	unsigned short mode, param;
};

extern unsigned ask_alloc(unsigned size);       /* askcmd.S: stock 0x6F1DBFF6, d0 = size, the block (0 = none) */
extern void ask_enq(unsigned msg);              /* askcmd.S: stock 0x6F1CF2F8, a0 = message */
extern void ask_cb(void);                       /* askcmd.S: the message's callback: a0 = message, d0 = status -> ask_done(message, status) */

struct st {
	unsigned msg;                                     /* the one message block, from the pool at the first send, then reused */
	unsigned short md, fc, am;                        /* mode, focus mode, S-AF+MF: a change restarts the dwell */
	unsigned short pass, dw, pc;                      /* live-view passes, settled passes, eligible passes since the last poll */
	unsigned short sm, rc, pl, pe;                    /* ring count sum, last count, polls answered, polls failed */
	unsigned w1, w2, tw;                              /* ask reply words 1 and 2, poll reply tail word 1 */
	unsigned char ak, er, n, ps, mode, busy;          /* ask state (0 none, 1 sent, 2 answered, 3 failed), ask status, reply count, poll status, mode in flight, in flight */
};
static struct st st = {0};                            /* all zero, but explicit: .data, never .bss */
static volatile unsigned char shadow[ROWS * COLS] __attribute__((section(".shadow")));

static unsigned le32(const volatile unsigned char *b)
{
	return b[0] | b[1] << 8 | b[2] << 16 | (unsigned)b[3] << 24;
}

/* The reply of mode 0x50 / 0x51, called from the patched dispatcher in the lens task with the reply buffer (8 KB, freed right after) and the mode: copies words only.
 * 0x50: byte 0 = count, then count u32 words. 0x51: the tail at TAIL: count words, the ring count u16 after them when both word-1 bit 0 flags say so. */
unsigned ask_reply(const volatile unsigned char *b, unsigned mode)
{
	struct st *s = &st;
	unsigned off;

	if (mode == ASK) {
		s->n = b[0];
		s->w1 = le32(b + 1);
		s->w2 = le32(b + 5);
	} else {
		s->tw = le32(b + TAIL);
		if (s->n && (s->w1 & 1) && (s->tw & 1)) {
			off = TAIL + 4 * s->n;
			s->rc = b[off] | b[off + 1] << 8;
			s->sm += s->rc;
		}
	}
	return 0;
}

/* the completion callback (lens task): the message is free again; the status is the stock completion code, 0 = ok */
void ask_done(unsigned msg, unsigned status)
{
	struct st *s = &st;

	(void)msg;
	status &= 0xFFFF;
	if (s->mode == ASK) {
		s->er = status;
		s->ak = status ? 3 : 2;
	} else {
		s->ps = status;
		if (status)
			s->pe++;
		else
			s->pl++;
	}
	s->busy = 0;
}

/* one send: fill the message the way stock does and queue it */
static void ask_send(struct st *s, unsigned mode, unsigned param)
{
	struct msg *m = (struct msg *)s->msg;

	if (!m) {
		m = (struct msg *)ask_alloc(72);
		if (!m) {
			s->ak = 3;
			s->er = 0xFF;
			return;
		}
		s->msg = (unsigned)m;
	}
	m->ctx = 0;
	m->cb = (unsigned)ask_cb;
	m->type = 5;
	m->one = 1;
	m->mode = mode;
	m->param = param;
	s->mode = mode;
	s->busy = 1;
	if (mode == ASK)
		s->ak = 1;
	ask_enq((unsigned)m);
}

/* Once per live-view pass. Settled = live view with TakeFcs in live view, the ring not on (+6 == 0), AF and release idle (E70 / E74 / E76); any other pass restarts
 * the dwell. After DWELL settled passes: the ask once; then, only if its word 1 has bit 0, a poll every POLL_GAP settled passes. Never two in flight; no retry after an error. */
static void ask_ctl(struct st *s)
{
	if (RB(TAKEFCS + 9) != 1 || RB(T6) != 0 || (RH(REL70) | RH(REL74) | RB(REL76))) {
		s->dw = 0;
		return;
	}
	if (s->dw < DWELL && ++s->dw < DWELL)
		return;
	if (s->busy)
		return;
	if (s->ak == 0)
		ask_send(s, ASK, 0);
	else if (s->ak == 2 && (s->w1 & 1) && ++s->pc >= POLL_GAP) {
		s->pc = 0;
		ask_send(s, POLL, POLL_FLAGS);
	}
}

/* Every live-view pass, before the stage-0 tick. A new mode / focus mode / S-AF+MF restarts the dwell. */
void ring_sample(void)
{
	struct st *s = &st;
	unsigned md, fc, am;

	if (RL(MOV_TIMEOUT) != 60) {
		s->dw = 0;                                    /* not live view: the next live view is a new entry */
		return;
	}
	md = (unsigned short)fw_get(PRM_MODE);
	fc = (unsigned short)fw_get(PRM_FOCUS);
	am = (unsigned short)fw_get(PRM_AFMF);
	if (md != s->md || fc != s->fc || am != s->am) {
		s->md = md, s->fc = fc, s->am = am;
		s->dw = 0;
	}
	s->pass++;
	ask_ctl(s);
}

/* Format f into o: '#n' = n hex digits of the next value, '#s' = sign and 4 hex digits of a short; the rest literal.
 * The line is padded with spaces to COLS. */
static void fmt(char *o, const char *f, const unsigned *v)
{
	unsigned i, n, x;
	char *e = o + COLS;

	for (; *f; f++) {
		if (*f != '#') {
			*o++ = *f;
			continue;
		}
		x = *v++;
		n = *++f - '0';
		if (*f == 's') {
			*o++ = (int)x < 0 ? '-' : '+';
			x = (int)x < 0 ? -x : x;
			n = 4;
		}
		for (i = n; i; i--)
			*o++ = "0123456789ABCDEF"[x >> 4 * (i - 1) & 15];
	}
	while (o < e)
		*o++ = ' ';
}

/* one 12 x 14 cell at plane pixel (x, y): the glyph at scale 2, unknown characters blank */
static void cell(unsigned x, unsigned y, char ch)
{
	const char *p = FONT_CHARS;
	unsigned g = 0, r, c;
	volatile unsigned char *o = PLANE + y * PLANE_W + x;

	while (*p && *p != ch)
		p++, g++;
	for (r = 0; r < CH; r++, o += PLANE_W)
		for (c = 0; c < CW; c++)
			o[c] = *p && (font5x7[g][r >> 1] & (0x10 >> (c >> 1))) ? 1 : 0;
}

/* line r: draw the cells that differ from the shadow of what is on the plane */
static void line(unsigned r, const char *f, const unsigned *v)
{
	char buf[COLS];
	volatile unsigned char *sh = shadow + r * COLS;
	unsigned i;

	fmt(buf, f, v);
	for (i = 0; i < COLS; i++)
		if (sh[i] != (unsigned char)buf[i]) {
			cell(X0 + i * CW, Y0 + r * CH, buf[i]);
			sh[i] = buf[i];
		}
}

/* the values live in a block of their own, so the arrays share one stack slot */
#define LINE(r, f, ...) do { unsigned v_[] = {__VA_ARGS__}; line(r, f, v_); } while (0)

/* Called only in a pass where stage 0 owns the plane. A plane stage 0 just cleared has no marker pixel: forget the shadow. */
void ring_draw(void)
{
	struct st *s = &st;
	unsigned i;

	if (PLANE[0] != 1) {
		PLANE[0] = 1;
		for (i = 0; i < ROWS * COLS; i++)
			shadow[i] = 0xFF;
	}
	LINE(0, "MD #4 FC #4 AM #4", s->md, s->fc, s->am);
	LINE(1, "TF #2 #2 #2 #2 LV #2", RB(TAKEFCS), RB(TAKEFCS + 1), RB(TAKEFCS + 2), RB(TAKEFCS + 3), RB(TAKEFCS + 9));
	LINE(2, "C6 #4 A8 #2 LC #4", RH(LENS_CNT), RB(LENS_FLG), RH(LASTC));
	LINE(3, "A4 #8 T6 #2", RL(LENS_WORD), RB(T6));
	LINE(4, "E70 #4 E72 #2", RH(REL70), RB(REL72));
	LINE(5, "E74 #4 E76 #2", RH(REL74), RB(REL76));
	LINE(6, "ID #4 C4 #2 PASS #4", RH(LENS_ID), RB(LENS_C4), s->pass);
	LINE(7, "AK #2 ER #2 N #2 PL #2", s->ak, s->er, s->n, s->pl);
	LINE(8, "W1 #8 W2 #8", s->w1, s->w2);
	LINE(9, "TW #8 RC #4", s->tw, s->rc);
	LINE(10, "SM #4 PS #2 PE #2", s->sm, s->ps, s->pe);
}
