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
	.ifdef lut_phase
	/* Require loading, ownership, and two free blocks among 32..41.
	   Clear the lowest free bit and check that another remains. */
	.macro check_space skip
	mov (lut_phase-3),d0
	mov d0,d1
	and 0xfffffc00,d1
	cmp 0x01000400,d1
	bne \skip
	not d0
	and 0x3ff,d0
	mov d0,d1
	add -1,d1
	and d1,d0
	bne 1f
	mov 9,d0
	movbu d0,(_progress)
	bra \skip
1:
	.endm
	.endif
_read_lut:
	movm [d2,a2,a3],(sp)
	add -12,sp
	mov d1,a2
	mov d0,a0
	.ifdef lut_phase
	/* Skip optional work after loss of ownership or under pressure. */
	clr d2
	check_space finish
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
	check_space close_lut
	/* Remember the furthest stage even if later files are missing. */
	movbu (_progress),d0
	cmp 7,d0
	bge 1f
	mov 7,d0
	movbu d0,(_progress)
1:
	/* E126 buffered read (+51e241) uses length +268 and position
	   +308. A short read can otherwise look like a valid smaller LUT. */
	mov (308,a3),d0
	cmp 0,d0
	bne close_lut
	mov (268,a3),d1
	cmp 528,d1
	bcs close_lut
	cmp 1024,d1
	bhi close_lut
	.endif
	mov a3,a1
	mov a2,a0
	mov 1,d0
	.ifdef lut_phase
	/* Keep the open-time length across fw_read. */
	mov d1,a2
	.else
	mov 1025,d1
	.endif
	call fw_read,[d2,d3,a2,a3],24
	.ifdef lut_phase
	cmp a2,d0
	bne close_lut
	mov (308,a3),d1
	cmp d0,d1
	bne close_lut
	mov (268,a3),d1
	cmp d0,d1
	bne close_lut
	.endif
	mov d0,d2
close_lut:
	mov a3,a0
	call fw_close,[d2,a2,a3],16
	cmp 0,d0
	.ifdef lut_phase
	bne failed
	cmp 0,d2
	beq finish
	mov (lut_phase-3),d0
	and 0xfffffc00,d0
	cmp 0x01000400,d0
	bne failed
	mov 8,d0
	movbu d0,(_progress)
	bra finish
failed:
	.else
	beq finish
	.endif
	clr d2
finish:
	mov d2,d0
	ret [d2,a2,a3],24
mode:
	.asciz "rd"
