/* Use the actual stock enqueue, type-5 builder, cleanup and callback
 * instructions from local E068 block 0. Fake scheduling, pool and wire. */
	.set	BASE,0x6F191420
	.set	LOG,0x60300300
	.set	W,0x60321000
	.set	L,0x60322000
	.section .queue,"ax",@progbits
	.incbin "b0.bin",0x6F1CF2F8-BASE,0x6F1CF403-0x6F1CF2F8
	.org	0x6F1D6D2D-0x6F1CF2F8
	mov	a0,d0
	mov	d0,(LOG+4)
	mov	(LOG+8),d0
	inc	d0
	mov	d0,(LOG+8)
	ret	[d2,d3,a2,a3],28
	.org	0x6F1D73B2-0x6F1CF2F8
	.incbin "b0.bin",0x6F1D73B2-BASE,16
	.org	0x6F1D8742-0x6F1CF2F8
	.incbin "b0.bin",0x6F1D8742-BASE,0x6F1D8985-0x6F1D8742

	.section .table,"a",@progbits
	.incbin "b0.bin",0x6F2F3258-BASE,332
	.section .tail,"ax",@progbits
	.incbin "b0.bin",0x6F1D898C-BASE,0x6F1D8C70-0x6F1D898C
	.org	0x6F1D95C5-0x6F1D898C
	mov	(LOG+12),d0
	inc	d0
	mov	d0,(LOG+12)
	ret	[],4
	.org	0x6F1DBFF6-0x6F1D898C
	mov	W,a0
	cmp	24,d0
	beq	1f
	mov	L,a0
	cmp	40,d0
	beq	1f
	mov	d0,(LOG+16)
	mov	(LOG+20),a0
1:	ret	[d2,d3,a2],16
	.org	0x6F1DC07C-0x6F1D898C
	mov	(LOG+24),d0
	mov	d0,a1
	add	LOG+32,a1
	add	4,d0
	mov	d0,(LOG+24)
	mov	a0,(a1)
	ret	[d2,a2],12
	.org	0x6F1DD1A7-0x6F1D898C
	mov	a0,d0
	mov	d0,(LOG+48)
	mov	(4,a0),d0
	cmp	_cap_reply,d0
	beq	1f
	clr	d0
	bra	2f
1:	mov	1,d0
2:	mov	d0,(LOG+56)
	mov	(LOG+52),d0
	inc	d0
	mov	d0,(LOG+52)
	ret	[d2,a2],12

	.text
	/* Bounds sanitizer for mutant runs only. */
	.global _abort
_abort:
	mov	99,d1
	mov	1,d0
	syscall
	.global _run_reply
_run_reply:
	add	-4,sp
	mov	STATE_SIZE,d1
	mov	d1,(LOG+60)
	mov	SHADOW_SIZE,d1
	mov	d1,(LOG+64)
	mov	d0,a0
	call	BUILDER,[d2,d3,a2,a3],32
	bra	check
	.global _run_cb
_run_cb:
	add	-4,sp
	mov	d0,a0
	mov	(4,a0),a1
	mov	d1,d0
	calls	(a1)
check:
	mov	1,d0
	mov	d0,(LOG+0xF8)
	add	4,sp
	rets
