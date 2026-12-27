/* Entered from the E108 interval switch with d1 = ISP mode, d2 =
   kind. Only the three slow films have redirected entries. Keep the
   stock return frame and the caller's subsequent interval adjustments. */
	.text
	.global preview
preview:
	cmp 6,d2
	bne native
	movbu (44,sp),d0
	cmp 0,d0
	bne native
	movbu (0x605ea208),d0
	cmp 0,d0
	bne native
	mov (0x605e9528),d0
	cmp 0,d0
	bne native
	movhu (0x605e952c),d0
	cmp 0,d0
	bne native
	mov (0x605e9524),d0
	cmp 69,d1
	bne grain
	cmp 69,d0
	bne native
	movbu (0x605ea1e3),d0
	cmp 101,d0
	bne native
	bra double_pass
grain:
	/* The first Grainy Film and Pin Hole variants use 74 and 73.
	   Soft Focus has no variant. Check the saved selection as well
	   as the processing mode during a change of Picture Mode. */
	movbu (0x605ea1e5),d0
	cmp 1,d0
	bne native
	mov (0x605e9524),d0
	cmp 74,d1
	bne pinhole
	cmp 330,d0
	bne native
	movbu (0x605ea1e3),d0
	cmp 104,d0
	bne native
	movbu (0xa087d1ad),d0
	cmp 1,d0
	beq fast
	bra native
pinhole:
	cmp 329,d0
	bne native
	movbu (0x605ea1e3),d0
	cmp 105,d0
	bne native
double_pass:
	movbu (0xa087d1ad),d0
	cmp 2,d0
	bne native
fast:
	jmp interval30
native:
	cmp 69,d1
	beq soft
	jmp interval55
soft:
	jmp interval85
