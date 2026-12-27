/* E108 1.8. The pass-four caller saved its input at sp+16. It reloads
   a0 at 0x7E402936. Keep the original call frame and return address. */
	.text
	.global blend
blend:
	mov (16,sp),a0
	movhu (a0),d0
	cmp 1,d0
	beq single
	cmp 2,d0
	bne original
single:
	movhu (6,a0),d0
	cmp 69,d0
	bne original
	mov 218,d0
	retf [],0
original:
	jmp stock_weight
