/* E-P1 2.7 stage P (issue #117): lens ring probe. Reads only: no write to the camera's state, no event, no lens command.
 * ring_sample() runs every live-view pass and keeps the numbers; ring_draw() paints them on the stage-0 overlay plane
 * when stage 0 owns it. Freestanding C, linked by ring.ld; no .bss (state is initialised .data through the 0xAF.. alias). */
#include "fw.h"
#include "font5x7.h"

#define RH(a) (*(volatile unsigned short *)(a))
#define RL(a) (*(volatile unsigned int *)(a))

/* lens poll cells (V, spec section 2.1) */
#define LENS_CNT  0x601E75C6u   /* u16: ring count or focus position (U) */
#define LENS_FLG  0x601E75A8u   /* u8: change posts event 0x04060051 */
#define LENS_WORD 0x601E75A4u   /* u32 */
#define GATE      0x601E9B36u   /* u16: ring reporting gate, 1 posts 0x04060053 */
#define JUST      0x601E9B38u   /* u16: just switched */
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

#define COLS 26
#define ROWS 12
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

/* Every live-view pass, before the stage-0 tick. Counters restart when the mode / focus mode / S-AF+MF triple changes. */
void ring_sample(void)
{
	struct st *s = &st;
	unsigned cur, a8, md, fc, am;

	if (RL(MOV_TIMEOUT) != 60) {
		s->valid = 0;                                 /* not live view: the next delta would span the gap */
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
	LINE(3, "A4 #8", RL(LENS_WORD));
	LINE(4, "GT #4 JS #4 DR #2", RH(GATE), RH(JUST), RB(DIRB));
	LINE(5, "E70 #4 E72 #2", RH(REL70), RB(REL72));
	LINE(6, "E74 #4 E76 #2", RH(REL74), RB(REL76));
	LINE(7, "D #s S #s", s->dlast, s->sum);
	LINE(8, "MAX I #4 B #4", s->maxi, s->maxb);
	LINE(9, "CHG #4 N53 #4", s->chg, s->n53);
	LINE(10, "N51 #4 NBUSY #4", s->n51, s->nbusy);
	LINE(11, "PASS #4", s->pass);
}
