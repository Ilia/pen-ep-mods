/* Called instead of album fopen with the original [],4 frame.
   Reserve the GCC argument area separately from the two saved pointers. */
	.text
	.global entry
entry:
	add -20,sp
	mov a0,(12,sp)
	mov a1,(16,sp)
	call _load,[],0
	mov (12,sp),a0
	mov (16,sp),a1
	add 20,sp
	jmp fw_open

	.global _read_lut
_read_lut:
	movm [d2,a2,a3],(sp)
	add -12,sp
	mov d1,a2
	mov d0,a0
	.ifdef lut_phase
	/* The private bank is useful only while the guest is still loading.
	   A pending open may finish after the stream selected built-ins. */
	clr d2
	movbu (lut_phase),d0
	cmp 1,d0
	bne finish
	.endif
	mov mode,a1
	call fw_open,[],4
	mov a0,a3
	.ifndef lut_phase
	clr d2
	.endif
	cmp 0,a3
	beq finish
	.ifdef lut_phase
	movbu (lut_phase),d0
	cmp 1,d0
	bne close_lut
	.endif
	mov a3,a1
	mov a2,a0
	.ifndef lut_phase
	/* With lut_phase the comparison already established d0 == 1. */
	mov 1,d0
	.endif
	mov 1025,d1
	call fw_read,[d2,d3,a2,a3],24
	mov d0,d2
close_lut:
	mov a3,a0
	call fw_close,[d2,a2,a3],16
	cmp 0,d0
	beq finish
	clr d2
finish:
	mov d2,d0
	ret [d2,a2,a3],24
mode:
	.asciz "rd"
