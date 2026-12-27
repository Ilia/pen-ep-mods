/* Replay an E068 deferred completion followed by a second entry.
 * Use the image's dispatcher, observer, stock poll parser and return.
 * Stop on a damaged queue base before dereferencing the next entry. */
	.set BASE,0x6F191420
	.set W,0x60321000
	.set L,0x60322000
	.set B,0x60323000
	.set M,0x60324000
	.set SP0,0x60380000
	.set Q,0x60233958
	.text
	.global _start
_start:
	mov	SP0,a0
	mov	a0,sp
	mov	W,d0
	mov	d0,(L)
	mov	M,d0
	mov	d0,(W+16)
	mov	MODE,d0
	movhu	d0,(M)
	mov	B,d0
	mov	d0,(L+24)
	mov	0x721,d0
	movhu	d0,(B+28)
	mov	1,d0
	movbu	d0,(L+16)
	movhu	d0,(0x601E9B30)
	mov	LENGTH,d0
	movhu	d0,(L+20)
	mov	3,d0
	mov	d0,(0xAF33D900)
	mov	Q,a3
	mov	dispatch,d0
	mov	d0,(Q+12)
	mov	L,d0
	mov	d0,(Q+16)
	mov	second,d0
	mov	d0,(Q+24)
	mov	0x1234,d0
	mov	d0,(Q+28)
	mov	2,d3
	mov	1,d2
next:
	/* Supply index * 12 in place of the camera's custom instruction. */
	mov	d2,d0
	add	d0,d0
	add	d2,d0
	asl2	d0
	.incbin "body",0x6F29A3BB-BASE,0x6F29A3C8-0x6F29A3BB
	mov	7,d1
	cmp	Q,a3
	beq	intact
	cmp	LENGTH,a3
	beq	exit
	mov	8,d1
	bra	exit
intact:
	inc	d2
	add	-1,d3
	bne	next
	mov	1,d1
	mov	sp,a0
	cmp	SP0,a0
	bne	exit
	mov	2,d1
	.if MODE == 0x45
	movhu	(0x601E75C6),d0
	cmp	0x721,d0
	bne	exit
	mov	3,d1
	mov	(0xAF33D920),d0
	cmp	OBSERVED,d0
	bne	exit
	.else
	mov	(0xAF33D910),d0
	cmp	OBSERVED,d0
	bne	exit
	.endif
	mov	4,d1
	cmp	3,d2
	bne	exit
	mov	5,d1
	cmp	0,d3
	bne	exit
	mov	6,d1
	mov	(W+8),d0
	cmp	0x1234,d0
	bne	exit
	clr	d1
exit:	mov	1,d0
	syscall
second:
	mov	a0,(W+8)
	rets
	.section .stock,"ax",@progbits
	.set FIRST,0x6F1BD30A
	.incbin "body",FIRST-BASE,0x6F1BD33F-FIRST
	.org	0x6F1D14F4-FIRST
	clr	d0
	ret	[d2,d3,a2,a3],48
	.org	0x6F1D200D-FIRST
	.incbin "body",0x6F1D200D-BASE,0x6F1D2157-0x6F1D200D
	.org	0x6F1D73B2-FIRST
	cmp	W,a0
	beq	1f
	mov	9,d1
	jmp	exit
1:
	ret	[],4
	.org	0x6F1D89CE-FIRST
dispatch:
	.incbin "body",0x6F1D89CE-BASE,0x6F1D8C70-0x6F1D89CE
	.org	0x6F1DC07C-FIRST
	ret	[d2,a2],12
	.section .probe,"ax",@progbits
	.incbin "body",0x6F33D000-BASE,0x900
