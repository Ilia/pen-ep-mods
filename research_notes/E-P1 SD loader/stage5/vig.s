# Per-slot still vignette stubs, 0x6F1B3EC0 (sketch, scratch only)
	.text
	.am33_2
	.set	VPTR, 0x6F1B3E80
	.set	RECTAB, 0x6F1B3E84
	.set	MAP, 0x633E4A60
# VH: d0 = mode code -> d0 = 1 if the still takes the buffered art path. Enter: call VH,[a2],4
VH:	cmp	69,d0
	beq	Y
	cmp	74,d0
	beq	Y
	cmp	78,d0
	beq	Y
	cmp	83,d0
	beq	Y
# SEL: d0 = mode code -> d0 = slot vignette enable; if on, VPTR = slot table. Enter: call SEL,[a2],4
SEL:	add	-69,d0
	cmp	15,d0
	bcc	N
	asl2	d0
	mov	RECTAB,a2
	mov	(d0,a2),a2
	cmp	0,a2
	beq	N
	movhu	(a2),d0
	cmp	0,d0
	beq	N
	add	2,a2
	mov	a2,(VPTR)
Y:	mov	1,d0
	ret	[a2],4
N:	clr	d0
	ret	[a2],4
# TA: from dispatcher 0x6F56EB88 (d1 = code, a0 = obj, d0 = 0)
TA:	mov	d1,d0
	call	VH,[a2],4
	cmp	0,d0
	beq	1f
ja1:	.byte	0xdc,0,0,0,0		# jmp 0x6F56EB99 (Pin Hole post-pass)
1:
ja2:	.byte	0xdc,0,0,0,0		# jmp 0x6F56EBA5 (none, d0 = 0)
# P: from 0x6F56F8C2 in the Pin Hole post-pass (d0 = last code, d2 = ctx)
P:	mov	d2,a0
	movhu	(28216,a0),d1
	cmp	d1,d0
	beq	1f
	mov	d1,d0
	call	SEL,[a2],4
jp1:	.byte	0xdc,0,0,0,0		# jmp 0x6F56F8E6 (invalidate map)
1:	mov	d1,d0
	call	SEL,[a2],4
jp2:	.byte	0xdc,0,0,0,0		# jmp 0x6F56F8CA (stock size/aspect test)
# VIG: vignette after Soft Focus / Grainy. Enter: call VIG,[d2,d3,a2,a3],48 with a0 = obj
VIG:	mov	a0,(4,sp)
	mov	(76,a0),d2
	mov	(4,a0),a1
	mov	a1,(28,sp)
	mov	MAP,a1
	mov	a1,(8,sp)
	mov	sp,a1
	mov	a1,d3
	add	8,d3
	mov	d2,a0
	movhu	(28216,a0),d0
	call	SEL,[a2],4
	cmp	0,d0
	beq	OFF
	mov	d3,a0
cv1:	.byte	0xdd,0,0,0,0,0,0	# call 0x6F1ED57E,[],0 (invalidate: map area is their scratch)
	mov	4032,d0
	movhu	d0,(16,sp)
	movhu	d0,(20,sp)
	mov	3024,d0
	movhu	d0,(18,sp)
	movhu	d0,(22,sp)
	mov	sp,a2
	add	16,a2
	mov	sp,a1
	add	20,a1
jv1:	.byte	0xdc,0,0,0,0		# jmp 0x6F56F95A (stock aspect crop, build, apply, previews, ret)
OFF:
jv2:	.byte	0xdc,0,0,0,0		# jmp 0x6F56F9FD (previews, ret)
TS:	call	VIG,[d2,d3,a2,a3],48
jt1:	.byte	0xdc,0,0,0,0		# jmp 0x6F56F89F
TG:	call	VIG,[d2,d3,a2,a3],48
jt2:	.byte	0xdc,0,0,0,0		# jmp 0x6F56FB1A
# encodings used at the sites
SITE:	call	VH,[a2],4
	cmp	0,d0
	nop
GET:	mov	(VPTR),a0
	retf	[],0
