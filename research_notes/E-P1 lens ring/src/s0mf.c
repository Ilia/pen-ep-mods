/* E-P1 2.7 ringprobe2: stage 0's s0.c with ONE clause removed (the "MF with a PEAKING colour: yield to peaking" return in s0_tick),
 * so the readout is also drawn in MF with PEAKING set. For this probe only; test_build_ring2.py proves the rest is s0.c byte for byte.
 * Original header: E-P1 2.6 stage 0: the canary and the overlay demo. Freestanding C, base MN10300, linked by s0.ld into the free
 * block-0 space 0x6F334200-0x6F33A000. No .bss (nothing zeroes it): state is initialised .data, written through
 * the uncached alias (s0.ld puts .data at 0xAF..). */
#include "fw.h"
#include "font5x7.h"

#define TEXT      "2.6"
#define TEXT_X    8                 /* plane pixels (320x240 = the LCD) */
#define TEXT_Y    108
#define TEXT_SCALE 2

/* canary data: a mutable byte (.data) and a table (.rodata). volatile, or GCC folds the sum to a constant and keeps
 * the toggled byte in a register instead of reading it back (the first version tested neither) */
static volatile unsigned char probe = 0xA5;
static const volatile unsigned char weights[3] = {1, 1, 1};

/* owner of the plane: 1 = this code drew and showed it, 0 = not ours (or not shown) */
static unsigned char owned = 0;

/* Start-up canary: returns the ASCII minor-version digit, '6' if C code, .rodata, .data and the multiplier work,
 * '?' if not. The start-up stub writes it into the FIRMWARE screen's version digit. */
unsigned char s0_canary(void)
{
	unsigned i, sum = 0;

	for (i = 0; i < 3; i++)
		sum += weights[i] * (i + 1);        /* 1+2+3 = 6 */
	probe ^= 0xFF;
	if (probe != 0x5A)
		return '?';
	return (unsigned char)('0' + sum % 10);
}

static void text(unsigned x, unsigned y, unsigned scale, unsigned colour, const char *s)
{
	for (; *s; s++, x += 6 * scale) {
		const char *p = FONT_CHARS;
		unsigned g = 0, row, col, dy, dx;

		while (*p && *p != *s)
			p++, g++;
		if (!*p)
			continue;
		for (row = 0; row < 7; row++)
			for (col = 0; col < 5; col++)
				if (font5x7[g][row] & (0x10 >> col))
					for (dy = 0; dy < scale; dy++)
						for (dx = 0; dx < scale; dx++)
							PLANE[(y + row * scale + dy) * PLANE_W + x + col * scale + dx] = colour;
	}
}

/* One pass of the live-view hook (about every frame, at least every 60 ms). Returns 1 when this code owns the
 * plane this pass: the caller then skips the v25 peaking stub (which would hide a plane it did not draw). Returns 0
 * to let peaking run: whenever there is nothing to show (peaking's off path then hides a plane still shown, ours too). */
int s0_tick(void)
{
	if (RW(MOV_TIMEOUT) != 60 || RB(TAKEFCS_LV) != 1 || RB(FACE_OWNER) == 0 || fw_display_lcd() != 0) {
		owned = 0;
		return 0;
	}
	if (fw_plane_gate() != 0) {
		owned = 0;
		return 0;
	}
	if (!owned || RB(SHOWN_KIND) != 2) {
		fw_plane_clear(PLANE_ID, 1);
		text(TEXT_X, TEXT_Y, TEXT_SCALE, 1, TEXT);
		fw_plane_show(2, PLANE_ID);
		owned = 1;
	}
	return 1;
}
