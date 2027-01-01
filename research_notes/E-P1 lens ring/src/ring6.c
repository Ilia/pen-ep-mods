/* #117. Single writer per field: dispatcher accumulates full replies;
 * live view requests a fresh window by changing the mode key. */
#include "fw.h"
#include "font5x7.h"
#define H(a) (*(volatile unsigned short *)(a))
#define W(a) (*(volatile unsigned *)(a))
#define ROWS 12
#define COLS 23

static volatile struct {
	unsigned capability, infos, key, window, polls, short_rx;
	unsigned up, down, rise, fall, idle_edges, busy_edges, busy_polls;
	unsigned last;
	unsigned char prev[30];
	unsigned char valid;
} st = {0};
static volatile unsigned char shadow[ROWS][COLS] __attribute__((section(".shadow")));

static unsigned word(const volatile unsigned char *p)
{
	return p[0] | p[1] << 8 | p[2] << 16 | (unsigned)p[3] << 24;
}

void info_reply(const volatile unsigned char *p, unsigned len)
{
	/* Received length includes the checksum. */
	if (len >= 5) {
		st.capability = word(p);
		st.infos++;
		st.valid = 0;
	}
}

static void reset_window(unsigned key)
{
	st.window = key;
	st.polls = st.busy_polls = 0;
	st.up = st.down = st.rise = st.fall = 0;
	st.idle_edges = st.busy_edges = 0;
	st.valid = 0;
}

void poll_reply(const volatile unsigned char *p, unsigned len)
{
	unsigned key = st.key, i, up = 0, down = 0, now, changed, busy;

	if (len < 31) {
		st.short_rx++;
		return;
	}
	if (key != st.window || !st.valid)
		reset_window(key);
	now = word(p);
	busy = H(0x6023EC70) | H(0x6023EC74) | RB(0x6023EC76);
	if (busy)
		st.busy_polls++;
	/* Bit i records an unsigned increase/decrease in wire byte i.
	 * Keep both polarities even for pulses between two display frames. */
	for (i = 0; i < 30; i++) {
		unsigned b = p[i], old = st.prev[i];
		if (b > old)
			up |= 1u << i;
		if (b < old)
			down |= 1u << i;
		st.prev[i] = b;
	}
	if (st.valid) {
		st.up |= up;
		st.down |= down;
		changed = st.last ^ now;
		st.rise |= changed & now;
		st.fall |= changed & st.last;
		if (changed & 0x10000) {
			if (busy)
				st.busy_edges++;
			else
				st.idle_edges++;
		}
	}
	st.last = now;
	st.valid = 1;
	st.polls++;
}

void ring_sample(void)
{
	st.key = fw_get(0xC011) << 16 | fw_get(0xC021) << 8 | fw_get(0x8DE1);
}

/* Fixed-width label and two hex words. Use the stage-0 plane only when owned. */
static void cell(unsigned row, unsigned col, char ch)
{
	unsigned g = 0, y, x;
	volatile unsigned char *dst = PLANE + (8 + row * 14) * PLANE_W + 4 + col * 12;
	if (shadow[row][col] == ch)
		return;
	shadow[row][col] = ch;
	while (FONT_CHARS[g] && FONT_CHARS[g] != ch)
		g++;
	for (y = 0; y < 14; y++, dst += PLANE_W)
		for (x = 0; x < 12; x++)
			dst[x] = FONT_CHARS[g] && (font5x7[g][y >> 1] & (16 >> (x >> 1))) ? 1 : 0;
}

static void line(unsigned r, const char *label, unsigned a, unsigned b)
{
	const char *hex = "0123456789ABCDEF";
	unsigned i;
	for (i = 0; i < 6; i++)
		cell(r, i, label[i]);
	cell(r, 14, ' ');
	for (i = 0; i < 8; i++) {
		cell(r, 13 - i, hex[a & 15]);
		cell(r, 22 - i, hex[b & 15]);
		a >>= 4;
		b >>= 4;
	}
}

void ring_draw(void)
{
	unsigned r, c;
	if (PLANE[0] != 1) {
		PLANE[0] = 1;
		for (r = 0; r < ROWS; r++)
			for (c = 0; c < COLS; c++)
				shadow[r][c] = 0;
	}
	line(0, "ID MD ", H(0x601E9B52), st.key);
	line(1, "CAP N ", st.capability, st.infos);
	line(2, "RAM L ", W(0x601E77C4), H(0x601E77C8));
	line(3, "WIN N ", st.window, st.polls);
	line(4, "AF SH ", st.busy_polls, st.short_rx);
	line(5, "A4 C6 ", st.last, H(0x601E75C6));
	line(6, "RI FA ", st.rise, st.fall);
	line(7, "UP DN ", st.up, st.down);
	line(8, "ID AF ", st.idle_edges, st.busy_edges);
	line(9, "GT DR ", H(0x601E9B36), RB(0x601E9B3A));
	line(10,"70 74 ", H(0x6023EC70), H(0x6023EC74));
	line(11,"76 72 ", RB(0x6023EC76), RB(0x6023EC72));
}
