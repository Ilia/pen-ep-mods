/* Test doubles of the stock functions sa_body calls, entered the stock way, clobbering every register their stock
 * caller saved. Placed at the stock addresses by test.ld. */
	.set	LOG, 0x60300000
	.set	JUNK, 0x0BADF00D
	.macro	CLOB
	mov	JUNK,d2
	mov	JUNK,d3
	.endm

	.section .t_get,"ax"
	.global	FW_GET
FW_GET:                         /* (d0 tag, a0 0, d1 0) -> value from SETTINGS[tag index]; logs a bad call */
	mov	a0,d2
	cmp	0,d2
	beq	1f
	mov	1,d2
	mov	d2,(LOG+0x40)      /* a0 != 0 */
1:	cmp	0,d1
	beq	2f
	mov	1,d2
	mov	d2,(LOG+0x40)
2:	mov	(LOG+0x44),d2
	inc	d2
	mov	d2,(LOG+0x44)      /* getter calls */
	mov	0x9A21,d2
	cmp	d2,d0
	bne	3f
	mov	(LOG+0x10),d0
	bra	9f
3:	mov	0x81F1,d2
	cmp	d2,d0
	bne	4f
	mov	(LOG+0x14),d0
	bra	9f
4:	mov	0x30C1,d2
	cmp	d2,d0
	bne	5f
	mov	(LOG+0x18),d0
	bra	9f
5:	mov	1,d2
	mov	d2,(LOG+0x40)      /* unknown tag */
	clr	d0
9:	CLOB
	ret	[d2,d3],12

	.section .t_show,"ax"
	.global	FW_SHOW
FW_SHOW:                        /* (d0 kind, d1 id): logs, sets SHOWN = kind like the stock one */
	mov	(LOG+0x20),d2
	inc	d2
	mov	d2,(LOG+0x20)
	mov	d0,(LOG+0x24)
	mov	d1,(LOG+0x28)
	.ifndef	E070
	movbu	d0,(0x6025B909)
	.else
	movbu	d0,(0x6046F5C6)
	.endif
	CLOB
	mov	JUNK,a2
	ret	[d2,d3,a2],16

	.section .t_gate,"ax"
	.global	FW_GATE
FW_GATE:
	mov	(LOG+0x30),d0
	mov	JUNK,d2
	ret	[d2],8

	.section .t_disp,"ax"
	.global	FW_DISP
FW_DISP:
	.ifndef	E070
	mov	(LOG+0x34),d0
	retf	[],0
	.else				/* E-P2: entered `call ...,[d2],16` (not a leaf); a caller of the E-P1 form loses its frame */
	mov	(LOG+0x34),d0
	mov	JUNK,d2
	ret	[d2],16
	.endif
