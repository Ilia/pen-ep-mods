/* E-P1 2.6 screen aids: the peaking body of v25 (0x6F1B1F35) extended with a sensitivity setting and a zebra, as one
 * live-view pass. Entered by `jmp` from the v25 body's first byte, inside the frame of the caller's
 * `call S,[d2,d3,a2,a3],20`, and leaves with the matching `ret [d2,d3,a2,a3],20` (so both the v25 trampoline and
 * stage 0's `call PEAK_BODY` work unchanged). a2/a3 are saved by that frame, so the loop owns them.
 *
 * Settings (prm tags, read with the stock getter each pass):
 *   PEAKING   0x9A21  (v25 row, 264)  0 off, 1 red, 2 yellow, 3 white           (unchanged)
 *   PK LVL    0x30C1  (new row, 399)  raw 0 NORMAL (TH 40, v25 behaviour), 1 LOW (TH 64), 2 HIGH (TH 24)
 *   ZEBRA     0x81F1  (new row, 30)   0 off, 1 LOW (Y >= 250), 2 NORMAL (Y >= 235), 3 HIGH (Y >= 220)
 * Plane (0xAEE20000, 320x240, one byte per pixel): index 2 = peaking edge, index 3 = zebra, 0 = clear. One 2x2 plane
 * block per 160x120 cell, as v25 (the cell samples Y(x,y), Y(x+1,y), Y(x,y+1) of the displayed 960x240 buffer).
 *
 * Every absolute number is a `.set` constant (a data operand); stock functions are linker symbols (FW_*).
 *
 * E070 (E-P2 1.3, #129 #130, --defsym E070=1, linked by sa_e070.ld): the same body with the E-P2 cells (docs/specs/
 * issue-129-e-p2-focus-peaking.md section 2), the through-run time-out 30000, fw_display_lcd entered `[d2],16`, and the
 * colours in palette entries 4 (peaking) and 6 (zebra): the E-P2 face task draws its frames with 2 and 3. Without E070
 * every byte is the E-P1's.
 */
	.ifndef	E070
	.set	LAST,      0xAF1B1F10   /* key of the last pass (pk | zb << 2), 0xFF at boot: v25's byte */
	.set	CNT,       0xAF1B1F11   /* pass counter, 0xFF at boot: v25's byte */
	.set	ROWC,      0xAF1B1F12   /* rows left in the pass (set before use) */
	.set	PK,        0xAF1B1F13   /* this pass: peaking value 0..3 (0 when not MF/live-view) */
	.set	ZB,        0xAF1B1F14   /* this pass: zebra value 0..3 */
	.set	SN,        0xAF1B1F15   /* this pass: PK LVL raw value */
	.set	MFFLAG,    0x601F79A5   /* focus mode copy: 1 = MF */
	.set	LVFLAG,    0x601F79AD   /* focus task: live view */
	.set	THROUGH,   0x6025D328   /* mov wait time-out: 60 = through-run active */
	.set	FACEPLANE, 0x60266769   /* 0 = the face task holds the plane */
	.set	SHOWN,     0x6025B909   /* kind of the last plane call: 2 = shown */
	.set	IDX,       0x6025D664   /* live-view buffer index */
	.set	PAL2,      0x6025D1D4   /* palette entry 2 (R, G, B) */
	.set	PAL3,      0x6025D1D8   /* palette entry 3 (R, G, B) */
	.set	FRAMES,    0x6F595BE0   /* table of the three live-view buffers */
	.set	PLANE,     0xAEE20000   /* face plane 0x1F01 */
	.set	TAG_PK,    0x9A21
	.set	TAG_SN,    0x30C1
	.set	TAG_ZB,    0x81F1
	.set	MASK,      1            /* redraw every (MASK+1)th pass once shown */
	.set	THROUGH_ON, 60          /* its value then */
	.set	PAL_PEAK,  2            /* plane index of an edge */
	.set	PAL_ZEBRA, 3            /* plane index of a clipped cell (PAL_PEAK | PAL_ZEBRA = PAL_ZEBRA) */
	.set	LV_Y,      0x6025D25A   /* LCD picture top, u16, written by normal and ART LV setup */
	.set	STATE,     0xAF1B1F10   /* the state bytes below */
	.else
	.set	LAST,      0xAF354E10   /* E-P2: the same 16 state bytes, 0xFF in stock, copied at reset (#129 2) */
	.set	CNT,       0xAF354E11
	.set	ROWC,      0xAF354E12
	.set	PK,        0xAF354E13
	.set	ZB,        0xAF354E14
	.set	SN,        0xAF354E15
	.set	MFFLAG,    0x603F85E1   /* TakeFcs mode_focus */
	.set	LVFLAG,    0x603F85EA   /* TakeFcs focus_lv */
	.set	THROUGH,   0x60470930   /* mov wait time-out: 30000 = through-run active (#136 2.2) */
	.set	THROUGH_ON, 30000
	.set	FACEPLANE, 0x6046D1C5
	.set	SHOWN,     0x6046F5C6
	.set	IDX,       0x60470E64
	.set	PAL_PEAK,  4
	.set	PAL_ZEBRA, 6
	.set	PAL2,      0x604707AC + 4 * PAL_PEAK
	.set	PAL3,      0x604707AC + 4 * PAL_ZEBRA
	.set	FRAMES,    0x6F5CC004
	.set	PLANE,     0xAEDF0400
	.set	TAG_PK,    0x9A21       /* setting 266 on the E-P2: the tags are the E-P1's */
	.set	TAG_SN,    0x30C1       /* 401 */
	.set	TAG_ZB,    0x81F1       /* 30 */
	.set	MASK,      1
	.set	LV_Y,      0x60470836
	.set	STATE,     0xAF354E10
	.endif

	.ifdef	HOLES
	/* The cells the overlay widgets occupy are left out (#49: a widget drawn over by the marks and stamped again flickers).
	 * HOLES -> {u8 row[120]: span list offset per cell row; lists at +120 + SET}: cells to draw, cells to skip, ..., cells to
	 * draw, 0 (160 cells in all, every count to draw at least 1). The compositor writes both cells before every pass; -1 (the
	 * image's initial value) = no holes. */
	.set	ZT,        STATE + 6    /* 256 - zebra threshold, u8 */
	.set	SET,       STATE + 7    /* offset of the list set for the widgets shown now, u8 */
	.set	HOLES,     STATE + 8    /* table address */
	.set	SPAN,      STATE + 12   /* next byte of this row's list */
	.endif
	.section .text,"ax",@progbits
	.global	sa_body
	.type	sa_body,@function
sa_body:
	/* ---- read the three settings (each: d0 tag, a0 0, d1 0 -> d0 value), as the v25 body does ---- */
	mov	TAG_PK,d0
	mov	0,a0
	clr	d1
	call	FW_GET,[d2,d3],12
	extbu	d0
	cmp	4,d0
	bcs	1f
	clr	d0
1:	movbu	d0,(PK)
	mov	TAG_ZB,d0
	mov	0,a0
	clr	d1
	call	FW_GET,[d2,d3],12
	extbu	d0
	cmp	4,d0
	bcs	2f
	clr	d0
2:	movbu	d0,(ZB)
	mov	TAG_SN,d0
	mov	0,a0
	clr	d1
	call	FW_GET,[d2,d3],12
	movbu	d0,(SN)
	/* peaking only in MF live view (the v25 conditions) */
	movbu	(MFFLAG),d0
	cmp	1,d0
	bne	3f
	movbu	(LVFLAG),d0
	cmp	1,d0
	beq	4f
3:	clr	d0
	movbu	d0,(PK)
4:	/* key = pk | zb << 2; nothing wanted -> hide */
	movbu	(ZB),d1
	asl2	d1
	movbu	(PK),d0
	add	d1,d0
	cmp	0,d0
	beq	off
	movbu	(LAST),d1
	cmp	d0,d1
	beq	same
	movbu	d0,(LAST)          /* changed: remember and hide, the next pass shows with the new colours */
off:	movbu	(SHOWN),d0
	cmp	2,d0
	bne	done
	movbu	(FACEPLANE),d0
	cmp	0,d0
	beq	done
	mov	4,d0
	clr	d1
	call	FW_SHOW,[d2,d3,a2],16 /* hide + restore */
done:	ret	[d2,d3,a2,a3],20

same:	mov	(THROUGH),d0
	cmp	THROUGH_ON,d0
	bne	off
	.ifndef	E070
	call	FW_DISP,[],0       /* 0 = 960x240 (LCD) */
	.else
	call	FW_DISP,[d2],16    /* the E-P2's is not a leaf (#136 2.3) */
	.endif
	cmp	0,d0
	bne	off
	movbu	(FACEPLANE),d0
	cmp	0,d0
	beq	done
	movbu	(SHOWN),d0
	cmp	2,d0
	bne	first
	movbu	(CNT),d0           /* shown: redraw every (MASK+1)th pass */
	inc	d0
	movbu	d0,(CNT)
	and	MASK,d0
	bne	done
	bra	sa_draw

first:	call	FW_GATE,[d2],8
	extbu	d0
	cmp	0,d0
	bne	done
	mov	255,d0             /* palette 2: red, + green for yellow, + blue for white */
	movbu	d0,(PAL2)
	movbu	(PK),d1
	clr	d0
	cmp	2,d1
	bcs	5f
	mov	255,d0
5:	movbu	d0,(PAL2+1)
	clr	d0
	cmp	3,d1
	bne	6f
	mov	255,d0
6:	movbu	d0,(PAL2+2)
	mov	255,d0             /* palette 3 (zebra): magenta */
	movbu	d0,(PAL3)
	clr	d0
	movbu	d0,(PAL3+1)
	mov	255,d0
	movbu	d0,(PAL3+2)

	.size	sa_body,.-sa_body

	/* Tail routine: redraw jumps here; first show falls through after
	 * palette setup. No register inputs: PK, SN, ZB are the snapshot.
	 * Inherits the caller's saved-register frame and shares `done` for
	 * early returns. No extra call or stack space on the live-view path. */
	.type	sa_draw,@function
sa_draw:
	/* a3 = -threshold (-511: no edges when peaking is off) */
	movbu	(PK),d0
	cmp	0,d0
	bne	7f
	mov	-511,a3
	bra	8f
7:	movbu	(SN),d0
	cmp	1,d0
	bne	9f
	mov	-64,a3
	bra	8f
9:	cmp	2,d0
	bne	10f
	mov	-24,a3
	bra	8f
10:	mov	-40,a3
8:	/* a2 = 256 - zebra threshold (0: no zebra) */
	movbu	(ZB),d0
	mov	0,a2
	cmp	1,d0
	bne	11f
	mov	6,a2
11:	cmp	2,d0
	bne	12f
	mov	21,a2
12:	cmp	3,d0
	bne	13f
	mov	36,a2
13:
	.ifdef	HOLES
	mov	a2,d0
	movbu	d0,(ZT)
	.endif
	mov	(IDX),d0           /* the displayed buffer: table[(idx+2) mod 3] */
	cmp	3,d0
	bcc	done
	add	2,d0
	cmp	3,d0
	bcs	14f
	add	-3,d0
14:	asl2	d0
	mov	FRAMES,a0
	mov	(d0,a0),a0
	mov	PLANE,a1
	mov	120,d0
	movbu	d0,(ROWC)
	/* CROP: boundary cells have just one picture row. Sample vertically
	 * towards the picture, and clear the other half (including stale marks).
	 * Specialize at assembly time: no new branches in the pixel loop. */
	.macro	pixels dy, half
	.ifdef	HOLES
50:	mov	(SPAN),a2          /* cells to draw */
	movbu	(a2),d1
	inc	a2
	mov	a2,(SPAN)
	not	d1
	inc	d1
	movbu	(ZT),d0
	mov	d0,a2
	.else
	mov	-160,d1
	.endif
	setlb
	movbu	(a0),d0            /* Y(x,y) */
	movbu	(5,a0),d3          /* Y(x+1,y): the layout is Y0 Y1 Cb Cr */
	sub	d0,d3
	mov	d3,d2
	asr	31,d2
	xor	d2,d3
	sub	d2,d3              /* d3 = |dx| */
	movbu	(\dy,a0),d2
	sub	d0,d2
	mov	d2,d0
	asr	31,d0
	xor	d0,d2
	sub	d0,d2              /* d2 = |dy| */
	add	d3,d2
	add	a3,d2              /* d - TH */
	asr	31,d2
	not	d2                 /* -1 where d >= TH */
	and	PAL_PEAK * 0x101,d2   /* two pixels of the peaking index */
	movbu	(a0),d0            /* zebra: (Y + 256 - T) >> 8 is 1 where Y >= T */
	mov	a2,d3
	add	d0,d3
	lsr	8,d3
	clr	d0
	sub	d3,d0
	and	PAL_ZEBRA * 0x101,d0  /* two pixels of the zebra index */
	or	d0,d2
	.if	\half == 1
	clr	d0
	movhu	d0,(a1)
	.else
	movhu	d2,(a1)
	.endif
	.if	\half == 2
	clr	d0
	movhu	d0,(320,a1)
	.else
	movhu	d2,(320,a1)
	.endif
	add	12,a0
	add	2,a1
	inc	d1
	lne
	.ifdef	HOLES
	mov	(SPAN),a2          /* cells to skip, 0 = the row is done */
	movbu	(a2),d0
	inc	a2
	mov	a2,(SPAN)
	cmp	0,d0
	beq	51f
	add	d0,d0
	add	d0,a1              /* 2 plane bytes and 12 picture bytes a cell */
	mov	d0,d1
	add	d0,d0
	add	d1,d0
	add	d0,d0
	add	d0,a0
	jmp	50b
51:
	.endif
	.endm
row:
	.ifdef	HOLES
	mov	(HOLES),a2         /* d0 = rows left */
	mov	a2,d2
	cmp	-1,d2
	bne	60f
	mov	full_row,d1
	bra	61f
60:	mov	120,d1
	sub	d0,d1
	add	d1,a2
	movbu	(a2),d1
	movbu	(SET),d3
	add	d3,d1
	add	120,d1
	add	d2,d1
61:	mov	d1,(SPAN)
	/* GUARD: nothing is marked on the bars nor within 2 rows of the crop table's edge. 21:9 is 137.1 rows high in a 138-row
	 * window: its real edge is not the table's (camera, 2026-12-23), and any sample across an edge is a false line.
	 * first cell row = (y + 3) / 2, and as many are left out at the bottom */
	movhu	(LV_Y),d1
	cmp	0,d1
	beq	62f
	cmp	120,d1
	bcc	62f
	add	3,d1
	lsr	1,d1
	cmp	d1,d0              /* rows left <= first: bottom */
	bls	blank_row
	add	d0,d1
	cmp	120,d1             /* rows left > 120 - first: top */
	bhi	blank_row
62:
	.endif
	.ifdef	CROP
	/* d0 = rows left. The split inside this pair is at LCD y = 241 - 2*d0.
	 * Only odd margins can bisect a pair; the supported x margins are even.
	 * Ignore invalid margins rather than sampling beyond the frame. */
	movhu	(LV_Y),d1
	cmp	120,d1
	bcc	whole
	add	d0,d0
	add	-1,d0
	cmp	d1,d0
	beq	bottom_pair
	add	d1,d0
	cmp	240,d0
	beq	top_pair
whole:
	.endif
	pixels	3840,0
next_row:
	add	5760,a0            /* down two lines */
	add	320,a1
	movbu	(ROWC),d0
	add	-1,d0
	movbu	d0,(ROWC)
	cmp	0,d0
	bne	row
	movbu	(SHOWN),d0
	cmp	2,d0
	beq	done
	mov	2,d0
	mov	0x1F01,d1
	call	FW_SHOW,[d2,d3,a2],16 /* show 0x1F01 (loads the palette on the first show) */
	ret	[d2,d3,a2,a3],20
	.ifdef	CROP
top_pair:
	add	3840,a0
	pixels	3840,1
	add	-3840,a0
	jmp	next_row
bottom_pair:
	pixels	-3840,2
	jmp	next_row
	.endif
	.ifdef	HOLES
blank_row:                         /* clear this row's cells but for the holes */
	mov	(SPAN),a2
	movbu	(a2),d1
	inc	a2
	mov	a2,(SPAN)
	not	d1
	inc	d1
	clr	d0
	setlb
	movhu	d0,(a1)
	movhu	d0,(320,a1)
	add	2,a1
	inc	d1
	lne
	mov	(SPAN),a2
	movbu	(a2),d0
	inc	a2
	mov	a2,(SPAN)
	cmp	0,d0
	beq	70f
	add	d0,d0
	add	d0,a1
	bra	blank_row
70:	add	1920,a0
	jmp	next_row
full_row:
	.byte	160, 0
	.endif
	.size	sa_draw,.-sa_draw
