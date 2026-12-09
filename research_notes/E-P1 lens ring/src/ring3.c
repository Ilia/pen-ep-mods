/* E-P1 2.7 stage P3 (issue #117, e-p1-v27-ringprobe3): ring2.c with a different mf_flg byte (packet byte 22) in the ring-on command, by mode:
 * A sends get(0x8481) + 2 (2 / 3), S sends 0x80, M sends 0xFF; P sends nothing (ring off, the control). The question (README section 8): does the
 * lens still report the ring (C6) while NOT moving focus for a value stock never sends (stock: 0 / 1)? The value sent (SV) and the lens record
 * cells of README 8.3 are on the screen.
 * Changes against ring2.c: the value, M wanted too, done reset on any mode change (the A -> S bug), TakeFcs +6 written after the ring-on returns,
 * the command on the 12th pass, the A -> S / S -> M value change is off then on, and the readout (SV, lens ID, record cells; 15 rows).
 * Original header (ring2.c): the lens ring probe of ring.c plus fallback D1: the stock ring-on command.
 * ring_sample() runs every live-view pass, keeps the numbers and (ring_ctl) sends the lens command 0x60 sub 1 / 2 the way stock does
 * in MF, but in A or S with S-AF; ring_draw() paints the numbers on the stage-0 overlay plane when stage 0 owns it.
 * Freestanding C, linked by ring2.ld; no .bss (state is initialised .data through the 0xAF.. alias).
 * The stock model (V = bytes read; take_focus_manual 0x6F20ED53, mode_start 0x6F20C80A, mode_end 0x6F20C8CD, mode_update 0x6F20C905):
 * TakeFcs struct 0x601F79A4: +1 focus mode copy, +2 S-AF+MF copy, +5 state (1 = started), +6 "manual" = ring-on sent. In MF /
 * S-AF+MF: cmd 256 if +6 == 0 (sets +6 = 1, then sends {256, get(0x8481)}), cmd 259 if +6 == 1; otherwise cmd 257 if +6 == 1 (clears
 * +6, sends {257, get(0x8481)}). mode_end (live view over) sends 257 itself. This code sends 256 / 257 in the cases stock does not
 * (S-AF in A / S, and S-AF in P / M for the off), with the same flag order and the same argument, and leaves MF and C-AF to stock. */
#include "fw.h"
#include "font5x7.h"

#define RH(a) (*(volatile unsigned short *)(a))
#define RL(a) (*(volatile unsigned int *)(a))

/* lens poll cells (V, spec section 2.1) */
#define LENS_CNT  0x601E75C6u   /* u16: ring count or focus position (U) */
#define LENS_FLG  0x601E75A8u   /* u8: change posts event 0x04060051 */
#define LENS_WORD 0x601E75A4u   /* u32: the lens record, the cells below are its words +8 .. +28 (README 8.1) */
#define LENS_C4   0x601E75C4u   /* u8: record byte +32 */
#define LENS_ID   0x601E9B52u   /* u16: lens ID (table of 0x6F1D0DBB; 0x0B0A = no lens) */
#define GATE      0x601E9B36u   /* u16: ring reporting gate, 1 posts 0x04060053 */
#define DIRB      0x601E9B3Au   /* u8: direction byte */
#define LASTC     0x601E9B40u   /* u16: last count the stock poll handler kept */
/* release / AF state candidates (I, spec section 2.2) */
#define REL70     0x6023EC70u   /* u16 take_ready_mode */
#define REL72     0x6023EC72u   /* u8 mf operation flag */
#define REL74     0x6023EC74u   /* u16 af status */
#define REL76     0x6023EC76u   /* u8 take_ready exec flag */
#define TAKEFCS   0x601F79A4u   /* struct: +1 MF, +2 S-AF+MF, +9 live view */
#define PRM_MODE  0xC011u       /* 3 P, 4 A, 5 S, 6 M */
#define PRM_FOCUS 0xC021u       /* 0 S-AF, 1 MF, 2 C-AF */
#define PRM_AFMF  0x8DE1u       /* 1 = S-AF+MF */
#define PRM_DIR   0x8481u       /* FOCUS RING direction, 0 / 1: the byte stock puts into the lens packet */
#define T5        0x601F79A9u   /* TakeFcs +5 state (1 = started) */
#define T6        0x601F79AAu   /* TakeFcs +6 manual = ring-on sent */
#define DWELL     12            /* the pass of the state on which the command is sent: stock's mode_update has long finished */

#define COLS 26
#define ROWS 15
extern unsigned ring_cmd(unsigned cmd, unsigned dir);   /* ringcmd.S: stock 0x6F23D886({cmd, dir}), d0 = its error code, 0 = ok */
#define X0   4
#define Y0   8
#define CW   12                 /* glyph 5x7 at scale 2 in a 6x7 cell: 12 x 14 px */
#define CH   14

struct st {
	unsigned short last, md, fc, am;                  /* count at the previous pass, mode, focus mode, S-AF+MF */
	unsigned short chg, n53, n51, nbusy, maxi, maxb;  /* changes, |d| > 1, flag changes, changes in AF, max |d| idle / AF */
	unsigned short pass;
	short dlast, sum;                                 /* last non-zero delta, signed sum of deltas */
	unsigned char a8, valid;
	unsigned char dw, done, non, noff, er;             /* dwell passes, ring-on handled in this state entry, ON / OFF acked, errors (ER shows a nibble) */
	unsigned char val;                                /* the mf_flg byte of the ring-on last sent (0 after a ring-off): SV */
};
static struct st st = {0};                            /* all zero, but explicit: .data, never .bss */
static volatile unsigned char shadow[ROWS * COLS] __attribute__((section(".shadow")));

/* one change of the count: d != 0. busy = the release / AF cells say AF or release is running */
static void note(struct st *s, int d, unsigned busy)
{
	unsigned a = d < 0 ? -d : d;

	s->chg++;
	s->dlast = d;
	s->sum += d;
	if (a > 1)
		s->n53++;
	if (busy) {
		s->nbusy++;
		if (a > s->maxb)
			s->maxb = a;
	} else if (a > s->maxi)
		s->maxi = a;
}

/* one lens command: the packet {cmd, b} where b is the mf_flg byte (256) or the direction byte (257, as stock). Stock's flag order: the +6 flag is cleared
 * BEFORE a 257; here +6 is set AFTER the 256 has returned (stock sets it before), so TakeFcs cannot see "ring on" while this blocking send is in flight. */
static void ring_send(struct st *s, unsigned cmd, unsigned b)
{
	if (cmd == 257)
		RB(T6) = 0;
	s->val = cmd == 256 ? b : 0;
	if (ring_cmd(cmd, b))
		s->er++;
	else if (cmd == 256)
		s->non++;
	else
		s->noff++;
	if (cmd == 256)
		RB(T6) = 1;
}

/* The ring-on / ring-off control, once per live-view pass. "Settled S-AF" = the settings and TakeFcs's copies of them agree on
 * S-AF, plain (not +MF), and TakeFcs is started and in live view: then the stock send in mf_start / mode_update has run (or has none).
 *   want (A, S or M): the ring on with this mode's mf_flg byte (A: direction + 2, S: 0x80, M: 0xFF), once per entry and mode,
 *     only while TakeFcs has not sent it (+6 == 0); with the ring on and another byte in the lens: off first, the on follows one pass later;
 *   settled S-AF in P with +6 == 1: ring-off.
 * Anything else (MF, S-AF+MF, C-AF, not started) is stock's: nothing is sent, and the entry is forgotten. Waits until the DWELLth pass, and
 * while AF or a release runs (E70 / E74 / E76), so the command does not queue behind or race the stock ones. */
static void ring_ctl(struct st *s, unsigned md, unsigned fc, unsigned am)
{
	unsigned ok = fc == 0 && am == 0 && RB(TAKEFCS + 1) == 0 && RB(TAKEFCS + 2) == 0 && RB(T5) == 1 && RB(TAKEFCS + 9) == 1;
	unsigned want = ok && (md == 4 || md == 5 || md == 6);
	unsigned on = RB(T6) == 1;
	unsigned char d, v;

	if (!ok || (!want && !on)) {
		s->dw = s->done = 0;
		return;
	}
	if (s->dw < DWELL && ++s->dw < DWELL)
		return;
	if (RH(REL70) | RH(REL74) | RB(REL76))
		return;
	d = fw_get(PRM_DIR);
	v = md == 4 ? d + 2 : md == 5 ? 0x80 : 0xFF;
	if (!want || (on && s->val != v))
		ring_send(s, 257, d);
	else {
		if (!on && !s->done)
			ring_send(s, 256, v);
		s->done = 1;
	}
}

/* Every live-view pass, before the stage-0 tick. Counters restart when the mode / focus mode / S-AF+MF triple changes. */
void ring_sample(void)
{
	struct st *s = &st;
	unsigned cur, a8, md, fc, am;

	if (RL(MOV_TIMEOUT) != 60) {
		s->valid = 0;                                 /* not live view: the next delta would span the gap */
		s->dw = s->done = 0;                          /* and the next live view is a new entry (stock's mode_end has sent the off) */
		return;
	}
	md = (unsigned short)fw_get(PRM_MODE);
	fc = (unsigned short)fw_get(PRM_FOCUS);
	am = (unsigned short)fw_get(PRM_AFMF);
	if (md != s->md || fc != s->fc || am != s->am) {
		s->md = md, s->fc = fc, s->am = am;
		s->chg = s->n53 = s->n51 = s->nbusy = s->maxi = s->maxb = 0;
		s->dlast = s->sum = 0;
		s->valid = 0;
		s->dw = s->done = 0;                          /* a new mode is a new entry: the on is sent again with its value (ringprobe2 left an A -> S off) */
	}
	cur = RH(LENS_CNT);
	a8 = RB(LENS_FLG);
	s->pass++;
	if (s->valid) {
		if (cur != s->last)
			note(s, (short)(cur - s->last), (RH(REL70) | RH(REL74) | RB(REL76)) != 0);
		if (a8 != s->a8)
			s->n51++;
	}
	s->last = cur;
	s->a8 = a8;
	s->valid = 1;
	ring_ctl(s, md, fc, am);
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

/* the values live in a block of their own, so the twelve arrays share one stack slot */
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
	LINE(3, "A4 #8 T5 #2 T6 #2", RL(LENS_WORD), RB(T5), RB(T6));
	LINE(4, "GT #4 DR #2 SV #2 ER #1", RH(GATE), RB(DIRB), s->val, s->er);
	LINE(5, "E70 #4 E72 #2", RH(REL70), RB(REL72));
	LINE(6, "E74 #4 E76 #2", RH(REL74), RB(REL76));
	LINE(7, "D #s S #s", s->dlast, s->sum);
	LINE(8, "MAX I #4 B #4", s->maxi, s->maxb);
	LINE(9, "CHG #4 N53 #4", s->chg, s->n53);
	LINE(10, "N51 #4 NBUSY #4", s->n51, s->nbusy);
	LINE(11, "PASS #4 ON #2 OFF #2", s->pass, s->non, s->noff);
	LINE(12, "ID #4 C4 #2", RH(LENS_ID), RB(LENS_C4));
	LINE(13, "#8 #8 #8", RL(LENS_WORD + 8), RL(LENS_WORD + 12), RL(LENS_WORD + 16));
	LINE(14, "#8 #8 #8", RL(LENS_WORD + 20), RL(LENS_WORD + 24), RL(LENS_WORD + 28));
}
