/* #49 overlay compositor, stage 1 (docs/specs/issue-49-overlay-compositor.md sections 3.1-3.5). The live-view chain
 * (hook/entry.S) calls ov_tick as the owner and ov_post after the marks body. Rules:
 *  - marks (peaking, zebra) are drawn by the screen-aids body sa_body; the compositor draws text widgets;
 *  - ov_tick returns 0 only when marks are wanted in a safe context: sa_body then owns the plane, and ov_post stamps
 *    the widgets over its marks (with OV_WIDGETS sa_body leaves their cells out instead, and nothing is stamped); in every other state the compositor owns the plane: widgets only, or hide;
 *  - hide = plane kind 4, only when the plane is shown and the face task does not hold it (the v25 rule);
 *  - `owned` = the widgets on the plane (0: not ours), so someone else's plane is hidden before ours is drawn. */
#include "ov.h"
#ifdef OV_WIDGETS
#include "../film/film.h"
#include "../meter/meter.h"
#include "../batt/pct.h"
#ifdef OV_DIAG_ROW
#include "../batt/diag.h"
#endif

/* The cells (2 x 2 pixels) the widgets own, left out by the marks body (sa.S, HOLES): it would draw over them on every
 * second pass, and stamping them again afterwards flickers (camera, 2026-12-23). row[] = the kind of each cell row times 8;
 * span[] = per set of widgets shown and per kind: cells to draw, to skip, ..., to draw, 0. The rects of ov_layout and the
 * meter's corner marks, in cells; t_widgets.c checks that the two agree */
#define MIDDLE (OV_CELLS / 2 - 32)       /* first cell of the meter's window */
#define NONE   {OV_CELLS}
#define NAME   {20, 77, OV_CELLS - 97}   /* x 40..193 */
#define BAR    {MIDDLE + 2, 62, MIDDLE}  /* 124 pixels from x PLANE_W / 2 - 60 */
#define THICK  {MIDDLE, 7, 50, 7, MIDDLE}   /* the corner marks' horizontal arms, 14 pixels at each end of the window */
#define THIN   {MIDDLE, 2, 60, 2, MIDDLE}   /* their vertical ones, 4 pixels */
#define BATT   {OV_CELLS - 20, 18, 2}    /* 36 pixels from x PLANE_W - 40 */
#define NAMEBATT {20, 77, OV_CELLS - 117, 18, 2}   /* both, on the same rows */
#define KIND(k) (8 * (k))
#define ROWS(b, top) {                                                                                         \
		[0 ... OV_CROWS - 1] = (b), [3 ... 8] = (b) + KIND(top), [36 ... 37] = (b) + KIND(3), [38 ... 42] = (b) + KIND(4),    \
		[77 ... 81] = (b) + KIND(4), [82 ... 83] = (b) + KIND(3), [96 ... 102] = (b) + KIND(2) }
const struct ov_holes ov_holes = {                /* the top rows (name, battery): kind 1 without the battery, 5 with it */
	ROWS(OV_CROWS, 5),
	ROWS(0, 1),
	{
		{NONE, NONE, NONE, NONE, NONE, BATT},
		{NONE, NAME, NONE, NONE, NONE, NAMEBATT},
		{NONE, NONE, BAR, THICK, THIN, BATT},
		{NONE, NAME, BAR, THICK, THIN, NAMEBATT},
	},
};

static void ov_leave_out(unsigned m)
{
	RB(SA_SET) = sizeof ov_holes.span[0] * ((m & OV_LABEL ? 1 : 0) + (m & OV_METER ? 2 : 0));
	RW(SA_HOLES) = (unsigned)(unsigned long)(m & OV_BATT ? ov_holes.row_b : ov_holes.row);
}
#endif

/* section 3.3: starting rects, to be fixed by the camera probe (D3). Disjoint, a pixel clear of the plane edge, off the AF zone */
const struct ov_rect ov_layout[OV_NRECT] = {
	OV_LABEL_RECT,                   /* "2.6" at scale 2: stage 0's camera-passed place */
	OV_BATT_RECT,                    /* top right */
	OV_METER_RECT,                   /* bottom centre */
};

unsigned char ov_user = OV_DEFAULT;
unsigned char ov_last = 0;
static unsigned char owned = 0;

/* palette entry 0 is at PALETTE, entry n at +4n, bytes R G B (sa.S). The entries from PAL_FIRST to 7 are ours; what stock
 * draws with (white, and the frame colours of the later bodies) lies below it and is written by stock only once, at start-up */
static const unsigned char pal_fixed[8 - PAL_FIRST][3] = {
#if PAL_FIRST <= PAL_WHITE
	[PAL_WHITE - PAL_FIRST] = {255, 255, 255},
#endif
	[PAL_PEAK - PAL_FIRST] = {255, 0, 0},
	[PAL_ZEBRA - PAL_FIRST] = {255, 0, 255},
	[PAL_OUTLINE - PAL_FIRST] = {16, 16, 16},          /* not 0,0,0: it must not read as transparent, U */
#ifdef PAL_WARN
	[PAL_WARN - PAL_FIRST] = {255, 32, 32},
#endif
#ifdef PAL_GREEN
	[PAL_GREEN - PAL_FIRST] = {32, 224, 32},
#endif
#ifdef PAL_YELLOW
	[PAL_YELLOW - PAL_FIRST] = {255, 224, 32},
#endif
};

static void ov_palette(void)
{
	unsigned i, pk = fw_get(PRM_PEAKING) & 0xFF;

	for (i = 0; i < 8 - PAL_FIRST; i++) {
		RB(PALETTE + 4 * PAL_FIRST + 4 * i) = pal_fixed[i][0];
		RB(PALETTE + 4 * PAL_FIRST + 1 + 4 * i) = pal_fixed[i][1];
		RB(PALETTE + 4 * PAL_FIRST + 2 + 4 * i) = pal_fixed[i][2];
	}
	if (pk < 4) {                               /* as sa.S: red, + green for yellow, + blue for white */
		RB(PALETTE + 4 * PAL_PEAK + 1) = pk >= 2 ? 255 : 0;
		RB(PALETTE + 4 * PAL_PEAK + 2) = pk == 3 ? 255 : 0;
	}
}

#ifdef OV_WIDGETS
static unsigned ov_rows(void)                    /* the widgets whose menu row is on and that have something to say */
{
	unsigned m = 0, pct = bpct_now();                   /* every pass: the battery's samples are taken as they come */

	if (LIVE_CONTROL())
		return 0;
	if (OV_ROW(OV_INFO_BATT) && pct && RB(BATT_LEVEL) != 1)    /* the warning band is the stock blinking icon's */
		m |= OV_BATT;
	if (FOCUS_IS_MF() && OV_ROW(OV_INFO_METER))
		m |= OV_METER;
	if (OV_ROW(OV_INFO_FILM) && film_code())
		m |= OV_LABEL;
#ifdef OV_DIAG_ROW
	if (fw_info(OV_INFO_BATT) == OV_BATT_RAW)
		m |= OV_DIAG;
#endif
	return m;
}
#endif

unsigned ov_effective(void)
{
	unsigned m = ov_user & ~(OV_PEAK | OV_ZEBRA);

	if (m & OV_CLEAN)
		return 0;
#ifdef OV_WIDGETS
	if (PICTURE_ONLY())                 /* #51: the picture-only style is clean of ours too, marks included */
		return 0;
	m = ov_rows();
#ifdef OV_DIAG_ROW
	if (m & OV_DIAG)                    /* the panel is read with the marks off: they would draw over it */
		return m;
#endif
#endif
	if ((unsigned char)(fw_get(PRM_PEAKING) - 1) < 3 && FOCUS_IS_MF() && LV_IS_ON())
		m |= OV_PEAK;
	if ((unsigned char)(fw_get(PRM_ZEBRA) - 1) < 3)
		m |= OV_ZEBRA;
	return m;
}

void ov_set(unsigned bits, int on)
{
	bits &= ~(OV_PEAK | OV_ZEBRA);
	if (on)
		ov_user |= bits;
	else
		ov_user &= ~bits;
}

static void px(unsigned x, unsigned y)
{
	PLANE[y * PLANE_PITCH + x] = PAL_OUTLINE;
}

static void outline(const struct ov_rect *r)
{
	unsigned i;

	for (i = 0; i <= r->w + 1u; i++) {
		px(r->x - 1 + i, r->y - 1);
		px(r->x - 1 + i, r->y + r->h);
	}
	for (i = 0; i <= r->h + 1u; i++) {
		px(r->x - 1, r->y - 1 + i);
		px(r->x + r->w, r->y - 1 + i);
	}
}

#ifdef OV_WIDGETS
/* each widget clears and draws its own rect: a new value needs no clear of the whole plane, so nothing blinks */
static void ov_refresh(unsigned m, int all)
{
	if (!(m & OV_METER))
		meter_reset();
	else if (meter_stale() || all)
		meter_draw(&ov_layout[2]);
	if (!(m & OV_LABEL))
		film_reset();
	else if (film_stale() || all)
		film_draw(&ov_layout[0]);
	if (!(m & OV_BATT))
		bpct_reset();
	else if (bpct_stale() || all)
		bpct_draw(&ov_layout[1]);
#ifdef OV_DIAG_ROW
	if (!(m & OV_DIAG))
		diag_reset();
	else if (diag_stale() || all)
		diag_draw();
#endif
}

static void ov_draw(unsigned m)
{
	ov_refresh(m, 1);
}
#else
/* drawing order: probe outlines under the text widgets */
static void ov_draw(unsigned m)
{
	unsigned i;

	if (m & OV_PROBE)
		for (i = 0; i < OV_NRECT; i++)
			outline(&ov_layout[i]);
	if (m & OV_LABEL)
		sdk_text(ov_layout[0].x, ov_layout[0].y, 2, PAL_WHITE, OV_LABEL_TEXT);
#ifdef OV_WITH_BATT
	if (m & OV_BATT)
		batt_draw(&ov_layout[1]);
#endif
}
#endif

#ifdef OV_WITH_BATT
#define OV_STALE(want) ((want) & OV_BATT && batt_stale())    /* a new battery sample: redraw */
#else
#define OV_STALE(want) 0
#endif

static int ov_context_ok(void)
{
	return LV_RUNS() && LV_IS_ON() && PLANE_IS_FREE() && OUTPUT_IS_LCD();
}

static int ov_hide(void)
{
	owned = 0;
#ifdef OV_WIDGETS
	ov_refresh(0, 0);
#endif
	if (PLANE_IS_SHOWN() && PLANE_IS_FREE())
		plane_hide();
	return 1;
}

static int ov_show_widgets(unsigned want)
{
	if (PLANE_IS_SHOWN() && !owned)             /* marks or someone else's: hide now, draw on the next pass */
		return ov_hide();
	if (owned != want || !PLANE_IS_SHOWN() || OV_STALE(want)) {
		if (!PLANE_IS_SHOWN())
			ov_palette();
		plane_clear();
		ov_draw(want);
		plane_show();
		owned = want;
	}
#ifdef OV_WIDGETS
	else
		ov_refresh(want, 0);
#endif
	return 1;
}

int ov_tick(void)
{
	unsigned m;

#ifdef OV_DIAG_ROW
	if (fw_info(OV_INFO_BATT) == OV_BATT_RAW)    /* every pass, whatever the screen: the panel's maxima */
		diag_sample();
#endif
	if (!ov_context_ok())
		return ov_hide();
	m = ov_last = ov_effective();
	if (m & (OV_PEAK | OV_ZEBRA)) {
		if (owned)                                  /* our widgets go first: sa_body shows the marks with a fresh palette */
			return ov_hide();
		if (!PLANE_IS_SHOWN())
			ov_palette();
#ifdef OV_WIDGETS
		ov_leave_out(m);
		if (PLANE_IS_SHOWN())
			ov_refresh(m, 0);
		else                                        /* the next show brings the plane as it is now: draw all, if it is free */
			ov_refresh(PLANE_MAY_SHOW() ? m : 0, 1);
#endif
		return 0;
	}
	if (!(m & OV_BUILT) || !PLANE_MAY_SHOW())
		return ov_hide();
	return ov_show_widgets(m & OV_BUILT);
}

#ifndef OV_WIDGETS
void ov_post(void)
{
	if (PLANE_IS_SHOWN() && PLANE_IS_FREE())
		ov_draw(ov_last & OV_BUILT);
}
#endif
