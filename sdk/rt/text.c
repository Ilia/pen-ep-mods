/* 5x7 text on the live-view plane (research_notes/E-P1 2.6 stage 0: the text() of s0.c, camera-passed). */
#include "sdk.h"
#include "font5x7.h"

void sdk_text(unsigned x, unsigned y, unsigned scale, unsigned colour, const char *s)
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
							PLANE[(y + row * scale + dy) * PLANE_PITCH + x + col * scale + dx] = colour;
	}
}

unsigned sdk_text_solid(unsigned x, unsigned y, unsigned scale, const char *s)
{
	for (; *s; s++, x += 6 * scale) {
		const char *p = FONT_CHARS;
		unsigned g = 0, row, col;

		while (*p && *p != *s)
			p++, g++;
		for (row = 0; row < 7 * scale; row++) {
			unsigned bits = *p ? font5x7[g][row / scale] << 1 : 0;     /* the gap column is bit 0 */

			for (col = 0; col < 6 * scale; col++)
				PLANE[(y + row) * PLANE_PITCH + x + col] = bits >> (5 - col / scale) & 1;
		}
	}
	return x;
}
