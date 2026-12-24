/* #42 stage A: the capture stub (simulator only: the real hook site against a copy of the stock entry bytes) and the BATT
 * widget of the compositor built with OV_WITH_BATT (simulator and host): the line's fields, the rect, redraw only when
 * the sample counter, level or class change, the stamp over marks. Exit code 0 = pass, 100 + n = check n failed first. */
#include "t_common.h"
#include "ov.h"

extern volatile unsigned short batt_raw;
extern volatile unsigned char batt_mode, batt_seq;
void batt_line(char *s);

#define DATA_A SDK_DATA_A_ORIGIN
#define BX 108
#define BY 8
#define BW 204
#define BH 14

static void env(unsigned shown, unsigned pk, unsigned zb, unsigned mf)
{
	fk_reset();
	RW(MOV_TIMEOUT) = LV_THROUGH;
	RB(TAKEFCS_LV) = 1;
	RB(TAKEFCS_MF) = mf;
	RB(FACE_OWNER) = 1;
	RB(SHOWN_KIND) = shown;
	FK_SCRIPT(fw_get, PRM_PEAKING, pk);
	FK_SCRIPT(fw_get, PRM_ZEBRA, zb);
}

static void forget(void)                         /* a refused pass: owned cleared */
{
	fk_reset();
	RW(MOV_TIMEOUT) = 0;
	call0(ov_tick);
}

static void sample(unsigned raw, unsigned mode, unsigned seq, unsigned level, unsigned cls)
{
	batt_raw = raw;
	batt_mode = mode;
	batt_seq = seq;
	RB(BATT_LEVEL) = level;
	RB(BATT_LEVEL + 1) = 0;
	RB(BATT_CLASS) = cls & 0xFF;
	RB(BATT_CLASS + 1) = cls >> 8;
}

static void plane_wipe(void)
{
	unsigned i;

	for (i = 0; i < PLANE_W * PLANE_H; i++)
		PLANE[i] = 0;
}

/* the BATT rect holds exactly sdk_text(want) at scale 2, and nothing of the line is outside it (the plane was cleared
 * before the pass; the label is the only other drawing) */
static unsigned char snap[BH * BW];
static int batt_shows(const char *want)
{
	unsigned x, y, bad = 0;

	for (y = 0; y < PLANE_H; y++)
		for (x = 0; x < PLANE_W; x++) {
			int in_b = x >= BX && x < BX + BW && y >= BY && y < BY + BH, in_l = x >= 8 && x < 44 && y >= 108 && y < 122;
			if (in_b)
				snap[(y - BY) * BW + x - BX] = PLANE[y * PLANE_W + x], PLANE[y * PLANE_W + x] = 0;
			else if (!in_l)
				bad += PLANE[y * PLANE_W + x] != 0;
		}
	sdk_text(BX, BY, 2, 1, want);
	for (y = 0; y < BH; y++)
		for (x = 0; x < BW; x++)
			bad += PLANE[(BY + y) * PLANE_W + BX + x] != snap[y * BW + x];
	return bad == 0;
}

static int line_is(const char *want)
{
	char got[24];
	unsigned i;

	for (i = 0; i < sizeof got; i++)
		got[i] = 'x';
	batt_line(got);
	for (i = 0; want[i]; i++)
		if (got[i] != want[i])
			return 0;
	return i == 17 && got[17] == 0 && got[18] == 'x';
}

/* the image's values: no sample yet, the compositor's default has BATT and no PROBE */
static void test_initial(void)
{
	check(batt_raw == 0xFFFF && batt_mode == 0 && batt_seq == 0, 1);
	check(ov_user == (OV_LABEL | OV_BATT), 2);
	check(OV_BUILT == (OV_LABEL | OV_PROBE | OV_BATT), 3);
}

static void test_line(void)
{
	static const struct { unsigned raw, mode, seq, level, cls; const char *s; } t[] = {
		{0, 0, 0, 100, 512,       "    0 0   0 100 2"},
		{1023, 1, 7, 75, 256,     " 1023 1   7  75 1"},
		{0xFFFF, 0, 255, 50, 512, "65535 0 255  50 2"},
		{812, 9, 10, 1, 0,        "  812 9  10   1 -"},
		{1, 10, 99, 0, 0x201,     "    1 -  99   0 -"},
		{10, 255, 100, 255, 0x100 | 0x1000, "   10 - 100 255 -"},
		{99999 & 0xFFFF, 1, 1, 9, 1,          "34463 1   1   9 -"},
		{100, 0, 0, 10, 2,        "  100 0   0  10 -"},
		{9, 0, 0, 0, 0x200,       "    9 0   0   0 2"},
		{0, 0, 0, 0, 0xFFFF,      "    0 0   0   0 -"},
		{0, 0, 0, 0, 0x300,       "    0 0   0   0 -"},
	};
	unsigned i;

	for (i = 0; i < sizeof t / sizeof t[0]; i++) {
		sample(t[i].raw, t[i].mode, t[i].seq, t[i].level, t[i].cls & 0xFFFF);
		check(line_is(t[i].s), 10 + i);
	}
	sample(0, 0, 0, 100, 0);
	RB(BATT_LEVEL + 1) = 1;                                 /* the level is the low byte (u8) */
	check(line_is("    0 0   0 100 -"), 31);
}

static void test_layout(void)
{
	unsigned i, j;

	check(ov_layout[1].x == BX && ov_layout[1].y == BY && ov_layout[1].w == BW && ov_layout[1].h == BH &&
	      ov_layout[1].bit == OV_BATT, 32);
	check(17 * 6 * 2 == BW, 33);                                /* 17 cells of 6 dots at scale 2 */
	for (i = 0; i < OV_NRECT; i++) {
		const struct ov_rect *a = &ov_layout[i];
		check(a->x >= 1 && a->y >= 1 && a->x + a->w + 1 <= PLANE_W && a->y + a->h + 1 <= PLANE_H, 34);
		check(!(a->x < 220 && a->x + a->w > 100 && a->y < 160 && a->y + a->h > 80), 35);
		for (j = i + 1; j < OV_NRECT; j++) {
			const struct ov_rect *b = &ov_layout[j];
			check(a->x + a->w + 2 <= b->x || b->x + b->w + 2 <= a->x || a->y + a->h + 2 <= b->y || b->y + b->h + 2 <= a->y, 36);
		}
	}
}

/* widgets only: the line is drawn on the first pass, then again only when the counter, level or class change */
static void test_redraw(void)
{
	static const struct { unsigned what, v; int redraw; const char *s; } steps[] = {
		{0, 0, 0, 0},                                          /* nothing changed */
		{1, 600, 0, 0},                                        /* raw alone: it only changes with the counter */
		{2, 1, 0, 0},                                          /* mode alone: same */
		{3, 4, 1, "  600 1   4  75 2"},                        /* counter */
		{4, 50, 1, "  600 1   4  50 2"},                       /* level */
		{5, 0x100, 1, "  600 1   4  50 1"},                    /* class high byte */
		{5, 0x101, 1, "  600 1   4  50 -"},                    /* class low byte */
		{3, 4, 0, 0},                                          /* the same counter written again */
		{3, 255, 1, "  600 1 255  50 -"},
		{3, 0, 1, "  600 1   0  50 -"},                        /* wrap */
		{5, 0, 1, "  600 1   0  50 -"},
		{5, 0x8000, 1, "  600 1   0  50 -"},                   /* the class's top bit */
		{6, 128, 1, "  600 1   0 128 -"},                      /* level 128, class 0 ... */
		{6, 0x10000, 1, "  600 1   0   0 -"},                  /* ... to level 0, class 1 together: still a new key */
	};
	unsigned i, n = 1;

	ov_user = OV_LABEL | OV_BATT;
	sample(700, 0, 3, 75, 512);
	forget();
	plane_wipe();
	env(0, 0, 0, 0);
	check(call0(ov_tick) == 1 && FK_COUNT(fw_plane_clear) == 1 && FK_COUNT(fw_plane_show) == 1, 40);
	regs_ok(41);
	check(batt_shows("  700 0   3  75 2"), 43);
	RB(SHOWN_KIND) = 2;
	for (i = 0; i < sizeof steps / sizeof steps[0]; i++) {
		switch (steps[i].what) {
		case 1: batt_raw = steps[i].v; break;
		case 2: batt_mode = steps[i].v; break;
		case 3: batt_seq = steps[i].v; break;
		case 4: RB(BATT_LEVEL) = steps[i].v; break;
		case 5: RB(BATT_CLASS) = steps[i].v & 0xFF; RB(BATT_CLASS + 1) = steps[i].v >> 8; break;
		case 6: RB(BATT_LEVEL) = steps[i].v & 0xFF; RB(BATT_CLASS) = steps[i].v >> 16; RB(BATT_CLASS + 1) = 0; break;
		}
		plane_wipe();
		check(call0(ov_tick) == 1, 44);
		n += steps[i].redraw;
		check(FK_COUNT(fw_plane_clear) == n && FK_COUNT(fw_plane_show) == n, 45 + i);
		if (steps[i].redraw)
			check(batt_shows(steps[i].s), 60 + i);
	}
	/* BATT off (#50 would do this): a new sample does not redraw the label */
	ov_set(OV_BATT, 0);
	plane_wipe();
	call0(ov_tick);                                            /* the widgets changed: one redraw, label only */
	check(FK_COUNT(fw_plane_clear) == n + 1 && batt_shows("                 "), 90);
	batt_seq = 9;
	call0(ov_tick);
	check(FK_COUNT(fw_plane_clear) == n + 1, 91);
	ov_set(OV_BATT, 1);
}

/* marks wanted (ZEBRA): sa_body owns the plane, post stamps the line over the marks on every pass, changed or not */
static void test_post(void)
{
	ov_user = OV_LABEL | OV_BATT;
	sample(512, 0, 20, 100, 512);
	forget();
	env(0, 0, 2, 0);
	check(call0(ov_tick) == 0 && ov_last == (OV_ZEBRA | OV_LABEL | OV_BATT), 92);
	RB(SHOWN_KIND) = 2;
	plane_wipe();
	call0(ov_post);
	regs_ok(93);
	check(batt_shows("  512 0  20 100 2"), 95);
	plane_wipe();
	call0(ov_post);
	check(batt_shows("  512 0  20 100 2"), 96);
	RB(SHOWN_KIND) = 4;                                        /* hidden: untouched */
	plane_wipe();
	call0(ov_post);
	check(batt_shows("                 "), 97);
}

#ifndef HOST
#define CL ((volatile unsigned *)0x60300300)
extern void run_cap(void) __asm__("_run_cap");
extern void run_ref(void) __asm__("_run_ref");

static void enter(unsigned d0, unsigned d1, int real, unsigned *out)
{
	unsigned i;

	for (i = 0; i < 0x48 / 4; i++)
		CL[i] = 0;
	LOGW[0x124 / 4] = d0;
	LOGW[0x128 / 4] = d1;
	if (real)
		run_cap();
	else
		run_ref();
	for (i = 0; i < 0x48 / 4; i++)
		out[i] = CL[i];
}

/* the stub against the stock entry bytes: same exit, same registers there, same caller state after; it records raw, mode
 * and counter, and writes no other byte of the data window */
static void test_capture(void)
{
	static const unsigned d0s[] = {0, 1, 0x3FF, 0x400, 0xFFFF, 0x12345678};
	static const unsigned d1s[] = {0, 1, 2, 0xFF, 0x100, 0x101, 0xFFFFFF01, 0x80000000};
	static unsigned char before[0x60];
	unsigned i, j, k, ref[0x48 / 4], got[0x48 / 4];

	for (i = 0; i < 6; i++)
		for (j = 0; j < 8; j++) {
			unsigned seq0 = batt_seq, bad = 0;
			for (k = 0; k < 0x60; k++)
				before[k] = RB(DATA_A + k);
			enter(d0s[i], d1s[j], 0, ref);
			enter(d0s[i], d1s[j], 1, got);
			check(ref[0] == ((d1s[j] & 0xFF) == 1 ? 1u : 2u), 80);        /* the copy is right: the reference */
			check(got[0] == ref[0], 81);                                  /* the same exit: the replayed flags */
			for (k = 1; k <= 8; k++)
				bad += got[k] != ref[k];
			check(bad == 0, 82);                                          /* d1 d2 d3 a0 a1 a2 a3 sp at the exit */
			check(got[2] == d0s[i] && got[1] == (d1s[j] & 0xFF) && got[3] == 0x22222222 && got[4] == 0x55555555 &&
			      got[5] == 0x66666666 && got[6] == 0x33333333 && got[7] == 0x44444444, 83);
			check(got[12] == 0x11111111 && got[13] == 0x22222222 && got[14] == 0x33333333 && got[15] == 0x44444444 &&
			      got[16] == got[17] && got[8] == ref[8], 84);              /* the caller's state after the ret */
			check(batt_raw == (d0s[i] & 0xFFFF) && batt_mode == (d1s[j] & 0xFF) && batt_seq == ((seq0 + 1) & 0xFF), 85);
			for (k = 0; k < 0x60; k++) {
				unsigned a = DATA_A + k;
				if (a != (unsigned)&batt_raw && a != (unsigned)&batt_raw + 1 && a != (unsigned)&batt_mode && a != (unsigned)&batt_seq)
					bad += RB(a) != before[k];
			}
			check(bad == 0, 86);
		}
	batt_seq = 254;                                                       /* the counter wraps */
	enter(5, 0, 1, got);
	check(batt_seq == 255, 87);
	enter(5, 0, 1, got);
	check(batt_seq == 0 && batt_raw == 5 && got[0] == 2, 88);
	check(RB(SDK_BATTCAP_ORIGIN) == 0xDC && RB(SDK_BATTCAP_ORIGIN + 5) == 0xCB, 89);         /* the hook site: jmp rel32, nop */
}
#endif

int main(void)
{
	test_initial();
	test_line();
	test_layout();
	test_redraw();
	test_post();
#ifndef HOST
	test_capture();
#endif
	return fails;
}
