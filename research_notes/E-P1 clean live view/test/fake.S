/* Test double for the camera: stands in for the stock functions s0 calls. Each one is entered the way stock is
 * (`call F,[regs],N` from a thunk or hook), logs its registers to LOG, CLOBBERS every register its stock caller
 * saved (so a thunk or hook that fails to save them shows), and leaves with the matching `ret [regs],N`. */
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
FW_PLANE_DRAW:                  /* (d0 id, d1 count, a0 boxes, a1 colour); frame 68 */
	mov	(LOG+0),d2
	inc	d2
	mov	d2,(LOG+0)         /* draw count */
	mov	d0,(LOG+4)
	mov	d1,(LOG+8)
	mov	a0,d2
	mov	d2,(LOG+12)
	mov	a1,d2
	mov	d2,(LOG+16)
	/* The real zero-box draw clears 19,200 words before drawing. */
	mov	0xAEE20000,a0
	mov	-19200,d1
	clr	d0
	setlb
	mov	d0,(a0)
	inc4	a0
	inc	d1
	lne
	CLOB
	ret	[d2,d3,a2,a3],68

	.global	FW_PLANE_SHOW
FW_PLANE_SHOW:                  /* (d0 kind, d1 id); frame 16 */
	mov	(LOG+20),d2
	inc	d2
	mov	d2,(LOG+20)        /* show count */
	mov	d0,(LOG+24)
	mov	d1,(LOG+28)
	CLOB
	ret	[d2,d3,a2],16

	.global	FW_PLANE_GATE
FW_PLANE_GATE:
	mov	(LOG+32),d0        /* gate result set by the test */
	mov	JUNK,d2
	ret	[d2],8

	.global	FW_DISPLAY_LCD
FW_DISPLAY_LCD:
	mov	(LOG+36),d0
	retf	[],0

	.global	FW_GET
FW_GET:                         /* (d0 prm, a0 0, d1 index) -> LOG+40 */
	mov	d0,(LOG+44)
	mov	d1,(LOG+48)
	mov	a0,d2
	mov	d2,(LOG+52)
	mov	(LOG+40),d0
	CLOB
	ret	[d2,d3],12

	.global	FW_INFO
FW_INFO:                        /* d0 = info id -> 3*id + 1 + LOG[24] */
	mov	d0,(LOG+80)
	mov	(LOG+84),d2
	inc	d2
	mov	d2,(LOG+84)
	mov	d0,d2
	asl	1,d2
	add	d2,d0
	inc	d0
	mov	(LOG+96),d2
	add	d2,d0
	CLOB
	ret	[d2,d3],12

	.section .keyzero,"ax",@progbits
	.global	KEY_ZERO
KEY_ZERO:
	mov	(LOG+88),d2
	inc	d2
	mov	d2,(LOG+88)
	ret	[d2,a2],44

	.section .keynext,"ax",@progbits
	.global	KEY_NEXT
KEY_NEXT:
	mov	(LOG+92),d2
	inc	d2
	mov	d2,(LOG+92)
	ret	[d2,a2],44

	.text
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
	mov	d1,(LOG+64)        /* a0 = a2 + 4 after the replay (a2 = sp+4) */
	mov	d0,(LOG+68)        /* the event-flag id */
	ret	[a2],12

	.global	UPDATE_CHECK_NEXT
UPDATE_CHECK_NEXT:
	mov	(LOG+72),d0
	inc	d0
	mov	d0,(LOG+72)
	ret	[],4

/* _run_*: run a call with sentinels in d2 d3 a2 a3 the way its caller would, store the registers after it at
 * LOG+0x100.. and sp before/after at LOG+0xF0/0xF4, return the callee's d0. */
	.global	_run_tick
_run_tick:
	movm	[d2,d3,a2,a3],(sp)
	mov	0x11111111,d2
	mov	0x22222222,d3
	mov	0x33333333,a2
	mov	0x44444444,a3
	add	-4,sp                 /* the free word a caller owes a callee at (0,sp) */
	mov	sp,a0
	mov	a0,d0
	mov	d0,(LOG+0xF0)
	call _s0_tick,[],0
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

	.global	_run_canary
_run_canary:
	movm	[d2,d3,a2,a3],(sp)
	mov	0x11111111,d2
	mov	0x22222222,d3
	mov	0x33333333,a2
	mov	0x44444444,a3
	add	-4,sp                 /* the free word a caller owes a callee at (0,sp) */
	mov	sp,a0
	mov	a0,d0
	mov	d0,(LOG+0xF0)
	call _s0_canary,[],0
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

	.global	_run_lv
_run_lv:
	movm	[d2,d3,a2,a3],(sp)
	mov	0x11111111,d2
	mov	0x22222222,d3
	mov	0x33333333,a2
	mov	0x44444444,a3
	add	-4,sp                 /* the free word a caller owes a callee at (0,sp) */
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

	.global	_run_start
_run_start:
	movm	[d2,d3,a2,a3],(sp)
	mov	0x11111111,d2
	mov	0x22222222,d3
	mov	0x33333333,a2
	mov	0x44444444,a3
	add	-4,sp                 /* the free word a caller owes a callee at (0,sp) */
	mov	sp,a0
	mov	a0,d0
	mov	d0,(LOG+0xF0)
	call s0_startup,[],4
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

	.global	_run_key
_run_key:
	movm	[d2,d3,a2,a3],(sp)
	mov	0x11111111,d2
	mov	0x22222222,d3
	mov	0x33333333,a2
	mov	0x44444444,a3
	add	-4,sp
	mov	sp,a0
	mov	a0,d1
	mov	d1,(LOG+0xF0)
	/* d0 still holds the caller's event. */
	call	KEY_HOOK,[d2,a2],44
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
