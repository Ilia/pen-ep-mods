/* Runners: enter a target the way its real caller does, with sentinels in d2 d3 a2 a3, and record what comes back:
 * sp before / after (LOG+0xF0 / 0xF4), the four registers after (LOG+0x100..0x10C), d0 and a0 of the target (LOG+0x110 /
 * 0x114). The target address and the two arguments are read from LOG+0x120 / 0x124 / 0x128. */
	.set	LOG, 0x60300000
	.include "body_gen.inc"

	.macro	RUNNER name, enter
	.global	_run_\name
_run_\name:
	movm	[d2,d3,a2,a3],(sp)
	mov	0x11111111,d2
	mov	0x22222222,d3
	mov	0x33333333,a2
	mov	0x44444444,a3
	add	-4,sp                 /* the free word a caller owes a callee at (0,sp) */
	mov	sp,a0
	mov	a0,d0
	mov	d0,(LOG+0xF0)
	mov	(LOG+0x124),d0
	mov	(LOG+0x128),d1
	mov	(LOG+0x120),a0
	\enter
	mov	d0,(LOG+0x110)
	mov	a0,d1
	mov	d1,(LOG+0x114)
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
	mov	(LOG+0x110),d0
	ret	[d2,d3,a2,a3],16
	.endm

	.weak	s0_lv, s0_startup
	.text
	RUNNER c, "calls (a0)"
	.if	SDK_BODY == 0x068
	RUNNER lv, "call s0_lv,[a2],12"
	.else                             /* junk where the wrapper keeps its local, (8,sp) after the call */
	RUNNER lv, "mov sp,a0; add -4,a0; mov 0x0BADF00D,d1; mov d1,(a0); call s0_lv,[],12"
	.endif
	RUNNER start, "call s0_startup,[],4"
