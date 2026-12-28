/* E085 1.6: after the serialiser copies 623 words at 0x6E8D7FFD.
   a2 now points 1044 bytes past the output description. Do not change
   the source: bracketing and RAW Data Edit can reuse the same record. */
	.am33_2
	.text
	.global output
output:
	mov	(0x8050),d0
	cmp	0,d0
	bne	finish
	mov	(12,sp),a0
	movbu	(14947,a0),d0
	add	-100,d0
	cmp	8,d0
	bcc	finish
	movhu	(14856,a0),d1
	cmp	2,d1
	bhi	finish
	bne	format
	/* RAW clears the first pair. Require the full effect and strength
	   to match the recorded mode before choosing a name. */
	movhu	(3398,a0),d1
	cmp	0,d1
	bne	finish
	movhu	(3400,a0),d1
	cmp	0,d1
	bne	finish
	mov	effects,a1
	asl2	d0
	mov	(d0,a1),d1
	mov	(3540,a0),d2
	cmp	d1,d2
	bne	finish
	lsr	2,d0
format:
	/* Only 100, 102, 104 and 105 have alternate full effect IDs. */
	mov	0x35,d1
	lsr	d0,d1
	btst	1,d1
	beq	slot
	movbu	(15596,a0),d1
	cmp	1,d1
	bne	finish
slot:
	asl2	d0
	asl2	d0
	mov	0x6e87a780,a0
	add	d0,a0
	movbu	(a0),d1
	cmp	0,d1
	beq	finish
	jmp	replace
finish:
	/* The next copy loop expects d2 = 1. Replay the six displaced
	   bytes at 0x6E8D8007 before rejoining it. */
	mov	1,d2
	mov	(12,sp),a0
	add	d3,a3
	mov	(16,sp),d3
	jmp	resume

	.section .tail,"ax",@progbits
effects:
	.short	2,1280, 1,2304, 3,1280, 4,1280
	.short	6,1280, 5,2304, 9,2304, 10,1280
replace:
	add	-1044,a2
	mov	0x6e87a820,a1
	mov	32,d2
check:
	movbu	(a1),d0
	movbu	(a2),d1
	cmp	d0,d1
	bne	leave
	inc	a1
	inc	a2
	add	-1,d2
	bne	check
	add	-32,a2
	mov	31,d2
copy:
	movbu	(a0),d1
	cmp	0,d1
	beq	pad
	movbu	d1,(a2)
	inc	a0
	inc	a2
	add	-1,d2
	cmp	15,d2		/* At most one 16-byte name row. */
	bne	copy
pad:
	mov	32,d1
space:
	movbu	d1,(a2)
	inc	a2
	add	-1,d2
	bne	space
	clr	d1
	movbu	d1,(a2)
leave:
	jmp	finish
