/* E-P1 INFO/key diagnostic probe. No CLEAN state, no stored-setting writes.
 * Based on the camera-tested stage-0 canary, plane gates and calling rules. */
#include "fw.h"
#include "font5x7.h"

#define CLEAN_KEY 0u       /* probe only: never match or toggle */
#define SYNC_ENABLED 0u    /* probe only: no native-style synchronization */
#define ROWS 10
#define RH(a) (*(volatile unsigned short *)(a))

static unsigned char owned __attribute__((section(".data.owned"))) = 0;
static volatile unsigned char probe __attribute__((section(".data.probe"))) = 0xA5;
static volatile unsigned int last_event = 0;
static unsigned short last_drawn[ROWS] = {0};
static const volatile unsigned char weights[3] = {1, 1, 1};
static const char labels[ROWS] = {'K','P','T','D','E','F','S','M','I','J'};
static const char hex[] = "0123456789ABCDEF";

unsigned char s0_canary(void)
{
	unsigned i, sum = 0;

	for (i = 0; i < 3; i++)
		sum += weights[i] * (i + 1);
	probe ^= 0xFF;
	if (probe != 0x5A)
		return '?';
	return (unsigned char)('0' + sum % 10);
}

/* Called on every key path, including the updater. Only our own RAM changes. */
void clean_key_event(unsigned event)
{
	last_event = event;
}

static void text(unsigned x, unsigned y, unsigned colour, const char *s)
{
	for (; *s; s++, x += 6) {
		const char *p = FONT_CHARS;
		unsigned g = 0, row, col;

		while (*p && *p != *s)
			p++, g++;
		if (!*p)
			continue;
		for (row = 0; row < 7; row++)
			for (col = 0; col < 5; col++)
				if (font5x7[g][row] & (0x10 >> col))
					PLANE[(y + row) * PLANE_W + x + col] = colour;
	}
}

static void sample(unsigned short v[ROWS])
{
	v[0] = (unsigned short)last_event;
	v[1] = RH(0x602435F2u);
	v[2] = RH(0x60240464u);
	v[3] = RH(0x60243E4Cu);
	v[4] = RH(0x60243E48u);
	v[5] = RH(0x60243E4Au);
	v[6] = (unsigned short)fw_info(154);
	v[7] = (unsigned short)fw_info(40);
	v[8] = (unsigned short)fw_info(4);
	v[9] = (unsigned short)fw_info(11);
}

int s0_tick(void)
{
	unsigned short v[ROWS];
	unsigned i, changed = 0;

	if (RW(MOV_TIMEOUT) != 60 || RB(TAKEFCS_LV) != 1 || RB(FACE_OWNER) == 0 || fw_display_lcd() != 0) {
		owned = 0;
		return 0;
	}
	if (RB(TAKEFCS_MF) == 1 && (unsigned char)(fw_get(PRM_PEAKING) - 1) < 3) {
		owned = 0;
		return 0;
	}
	if (fw_plane_gate() != 0) {
		owned = 0;
		return 0;
	}

	sample(v);
	for (i = 0; i < ROWS; i++)
		if (v[i] != last_drawn[i])
			changed = 1;
	if (!owned || RB(SHOWN_KIND) != 2)
		changed = 1;
	if (!changed)
		return 1;

	fw_plane_clear(PLANE_ID, 1);
	for (i = 0; i < ROWS; i++) {
		char row[6];
		unsigned n = v[i];

		row[0] = labels[i];
		row[1] = hex[(n >> 12) & 15];
		row[2] = hex[(n >> 8) & 15];
		row[3] = hex[(n >> 4) & 15];
		row[4] = hex[n & 15];
		row[5] = 0;
		text(8, 40 + 8 * i, 1, row);
		last_drawn[i] = v[i];
	}
	fw_plane_show(2, PLANE_ID);
	owned = 1;
	return 1;
}
