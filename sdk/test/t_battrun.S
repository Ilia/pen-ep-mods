/* #42 capture stub in the simulator. Two runners enter a battery-check entry the way both stock callers do
 * (`call 0x6F1E0FA5,[d2],8`), d0 / d1 from LOG+0x124 / 0x128, sentinels in d2 d3 a0 a1 a2 a3:
 *   _run_cap: the real hook site (.battcap, linked at 0x6F1E0FA5: `jmp batt_cap; nop`);
 *   _run_ref: a copy of the six stock entry bytes, the reference the stub must be indistinguishable from.
 * The two exits are fakes of what follows in stock: they log the exit (1 = 0x6F1E0FAB, 2 = 0x6F1E0FB3) and every register
 * the stock code there could read (+0x300..+0x320), then leave the stock way. After the return the runner logs the
 * caller's registers and sp (+0x330..+0x344). */
	.set	LOG, 0x60300000

	.macro	CAPRUN name, target
	.global	_run_\name
_run_\name:
	movm	[d2,d3,a2,a3],(sp)
	mov	0x11111111,d2
	mov	0x22222222,d3
	mov	0x33333333,a2
	mov	0x44444444,a3
	add	-4,sp                      /* the free word a caller owes a callee at (0,sp): the call stores the return there */
	mov	sp,a0
	mov	a0,d0
	mov	d0,(LOG+0x344)
	mov	(LOG+0x124),d0
	mov	(LOG+0x128),d1
	mov	0x55555555,a0
	mov	0x66666666,a1
	call	\target,[d2],8
	mov	d2,(LOG+0x330)
	mov	d3,(LOG+0x334)
	mov	a2,d0
	mov	d0,(LOG+0x338)
	mov	a3,d0
	mov	d0,(LOG+0x33C)
	mov	sp,a0
	mov	a0,d0
	mov	d0,(LOG+0x340)
	add	4,sp
	ret	[d2,d3,a2,a3],16
	.endm

	.text
	CAPRUN	cap, batt_hook
	CAPRUN	ref, ref_entry

ref_entry:                          /* stock 0x6F1E0FA5: 82 15 a5 01 c9 0a */
	mov	d0,d2
	extbu	d1
	cmp	1,d1
	bne	BATT_CHK_NE1
	jmp	BATT_CHK_EQ1

	.global	BATT_CHK_EQ1, BATT_CHK_NE1
BATT_CHK_EQ1:                       /* d0 is free here: stock reloads it before reading it */
	mov	1,d0
	bra	1f
BATT_CHK_NE1:
	mov	2,d0
1:	mov	d0,(LOG+0x300)
	mov	d1,(LOG+0x304)
	mov	d2,(LOG+0x308)
	mov	d3,(LOG+0x30C)
	mov	a0,d0
	mov	d0,(LOG+0x310)
	mov	a1,d0
	mov	d0,(LOG+0x314)
	mov	a2,d0
	mov	d0,(LOG+0x318)
	mov	a3,d0
	mov	d0,(LOG+0x31C)
	mov	sp,a0
	mov	a0,d0
	mov	d0,(LOG+0x320)
	mov	(LOG+0x310),a0
	ret	[d2],8
