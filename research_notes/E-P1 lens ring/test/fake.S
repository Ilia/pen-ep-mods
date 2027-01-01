/* Test double for the camera: stands in for the stock functions the ring probe and stage 0 call. Each one is entered
 * the way stock is (`call F,[regs],N`), CLOBBERS every register its stock caller saved, and leaves with the matching
 * `ret [regs],N`. Like research_notes/E-P1 2.6 stage 0/test/fake.S, except: the draw really clears the plane, the show
 * sets the "plane shown" byte like stock, and the settings getter answers per parameter from LOG+0x200. */
	.set	LOG, 0x60300000
	.set	JUNK, 0x0BADF00D

	.macro	CLOB
	mov	JUNK,d2
	mov	JUNK,d3
	mov	JUNK,a2
	mov	JUNK,a3
	.endm

	.text
	.global	FW_PLANE_DRAW
FW_PLANE_DRAW:                  /* (d0 id, d1 count, a0 boxes, a1 colour); frame 68. LOG+0 = count of clears, LOG+4 = id, LOG+8 = colour of the last */
	mov	d0,(LOG+4)
	mov	a1,d2
	mov	d2,(LOG+8)
	mov	(LOG+0),d2
	inc	d2
	mov	d2,(LOG+0)
	mov	0xAEE20000,a0
	mov	19200,d1
	clr	d2
1:	mov	d2,(a0)
	add	4,a0
	add	-1,d1
	bne	1b
	CLOB
	ret	[d2,d3,a2,a3],68

	.global	FW_PLANE_SHOW
FW_PLANE_SHOW:                  /* (d0 kind, d1 id); frame 16. LOG+20 = count of shows, LOG+24 = kind, LOG+28 = id of the last; stock sets 0x6025B909 = 2 */
	mov	d0,(LOG+24)
	mov	d1,(LOG+28)
	mov	(LOG+20),d2
	inc	d2
	mov	d2,(LOG+20)
	mov	2,d2
	movbu	d2,(0x6025B909)
	CLOB
	ret	[d2,d3,a2],16

	.global	FW_PLANE_GATE
FW_PLANE_GATE:
	mov	(LOG+32),d0
	mov	JUNK,d2
	ret	[d2],8

	.global	FW_DISPLAY_LCD
FW_DISPLAY_LCD:
	mov	(LOG+36),d0
	retf	[],0

	.global	FW_GET
FW_GET:                         /* (d0 prm, a0 0, d1 0): 0xC011 LOG+0x200, 0xC021 +0x204, 0x8DE1 +0x208, 0x9A21 +0x20C */
	mov	(LOG+0x1F0),d2
	inc	d2
	mov	d2,(LOG+0x1F0)         /* count of getter calls */
	mov	JUNK,d2
	cmp	0xC011,d0
	bne	2f
	/* Optional one-shot UI preemption during the LV mode check. */
	mov	(LOG+0x554),a1
	cmp	0,a1
	beq	1f
	clr	d0
	mov	d0,(LOG+0x554)
	calls	(a1)
1:
	mov	(LOG+0x200),d0
	bra	9f
2:	cmp	0xC021,d0
	bne	3f
	mov	(LOG+0x204),d0
	bra	9f
3:	cmp	0x8DE1,d0
	bne	4f
	mov	(LOG+0x208),d0
	bra	9f
4:	cmp	0x9A21,d0
	bne	5f
	mov	(LOG+0x20C),d0
	bra	9f
5:	cmp	0x8481,d0             /* the FOCUS RING direction (ringprobe2): LOG+0x210 */
	bne	6f
	mov	(LOG+0x210),d0
	bra	9f
6:	mov	0x0BADBAD0,d0         /* any other parameter: a value that fails every check */
9:	mov	JUNK,d3
	ret	[d2,d3],12

/* the stock lens-command sender 0x6F23D886 (ringprobe2): a0 -> {u16 cmd, u8 dir}; entered `call F,[a2],52`, clobbers a2 (restored by its ret).
 * LOG+0x300 = number of calls; call n (< 16) leaves cmd | dir << 16 | (TakeFcs +6 at the call) << 24 at LOG+0x340 + 4 n; d0 = LOG+0x30C */
	.global	FW_LENS_CMD
FW_LENS_CMD:
	mov	(LOG+0x300),d0
	asl	2,d0
	add	LOG+0x340,d0
	mov	d0,a1
	movhu	(a0),d1
	movbu	(2,a0),d0
	asl	16,d0
	or	d0,d1
	movbu	(0x601F79AA),d0
	asl	24,d0
	or	d0,d1
	mov	d1,(a1)
	mov	(LOG+0x300),d0
	inc	d0
	mov	d0,(LOG+0x300)
	mov	JUNK,a2
	mov	(LOG+0x30C),d0
	ret	[a2],52

	.global	SD_BODY
SD_BODY:
	mov	(LOG+56),d2
	inc	d2
	mov	d2,(LOG+56)
	CLOB
	ret	[d2,d3,a2,a3],20

	.global	PEAK_BODY
PEAK_BODY:
	mov	(LOG+60),d2
	inc	d2
	mov	d2,(LOG+60)
	CLOB
	ret	[d2,d3,a2,a3],20

	.global	LV_BACK
LV_BACK:                        /* the rest of 0x6F52FB4E: its own ret [a2],12; the replayed bytes must have run */
	mov	a0,d1
	mov	d1,(LOG+64)
	mov	d0,(LOG+68)
	ret	[a2],12

	.global	UPDATE_CHECK_NEXT
UPDATE_CHECK_NEXT:
	ret	[],4

/* _run_lv: the live-view hook entered the way the wait wrapper enters it, sentinels in d2 d3 a2 a3; registers after it
 * at LOG+0x100.., sp before / after at LOG+0xF0 / 0xF4 */
	.global	_run_lv
_run_lv:
	movm	[d2,d3,a2,a3],(sp)
	mov	0x11111111,d2
	mov	0x22222222,d3
	mov	0x33333333,a2
	mov	0x44444444,a3
	add	-4,sp
	mov	sp,a0
	mov	a0,d0
	mov	d0,(LOG+0xF0)
	call s0_lv,[a2],12
	mov	sp,a0
	mov	a0,d1
	mov	d1,(LOG+0xF4)
	add	4,sp
	mov	d2,(LOG+0x100)
	mov	d3,(LOG+0x104)
	mov	a2,d1
	mov	d1,(LOG+0x108)
	mov	a3,d1
	mov	d1,(LOG+0x10C)
	ret	[d2,d3,a2,a3],16
