/* E085 event 0x1006. Fn still enters via OK, but needs the single-row
   transition (3) rather than the Live Control sidebar (1). */
	.text
	.global selector
selector:
	movbu (38,sp),d0
	cmp 1,d0
	bne original
	movbu (pending),d1
	cmp 1,d1
	bne original
	/* Same availability check as the later layout dispatch. */
	call AVAILABLE,[],4
	mov (a0),a1
	mov 169,d0
	mov (a1),a1
	calls (a1)
	cmp 0,d0
	beq fallback
	mov 3,d0
	bra original
fallback:
	mov 1,d0
original:
	mov sp,a2
	mov d0,a1
	jmp resume
