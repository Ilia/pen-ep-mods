/* #117, E-P1 1.4. Only the mode-50 builder arm is detoured. The builder
 * owns a 32-byte frame with a free return slot, d2=L, a2=L+14, a3=L+8. */
	.section .caphook,"ax",@progbits
	jmp	build50
	nop
	nop

	.text
build50:
	mov	d2,d0
	call	_prepare,[],0
	cmp	0,d0
	bne	1f
	mov	1,d0
	movhu	d0,(a3)
	mov	194,d0
	jmp	STOCK_50
1:	cmp	1,d0
	bne	2f
	jmp	SUBMIT
2:	mov	d2,a0
	mov	_cap_reply,a1
	calls	(a1)
	jmp	RETURN

/* Transport calls L+4 with d0=status, a0=L. Match the stock dispatcher
 * prologue at 89CE, then join its terminal path (not its retry branch).
 * This calls the wrapper once and releases both buffer and request. */
	.global _cap_reply
_cap_reply:
	movm	[d2,d3,a2,a3],(sp)
	add	-8,sp
	mov	a0,d3
	mov	d0,d2
	mov	d3,d1
	call	_capture,[],0
	jmp	TERMINAL

	.global _cap_alloc
_cap_alloc:
	add	-4,sp
	call	FW_ALLOC,[d2,d3,a2],16
	mov	a0,d0
	add	4,sp
	rets
	.global _cap_enqueue
_cap_enqueue:
	add	-4,sp
	mov	d0,a0
	call	FW_ENQ,[],4
	add	4,sp
	rets
