/* MOV_TASK calls the wait wrapper with [],12. The loader owns a separate
   GCC argument area. Replay all nine displaced bytes before returning. */
	.am33_2
	.text
	.ifndef PRIVATE_BANK
	.global entry
entry:
	movhu (0x6059c92c),d0
	cmp 1,d0
	bne resume
	add -12,sp
	call _load,[],0
	add 12,sp
resume:
	clr d0
	mov d0,(8,sp)
	mov (0x60605e70),d0
	jmp lv_back
	.endif

/* GCC passes path and destination in d0/d1. The E085 file services
   take pointers in a0/a1 and return the stream in a0. Read one byte
   beyond the largest allowed file so truncation cannot pass. */
	.global _read_lut
_read_lut:
	movm [d2,a2,a3],(sp)
	add -12,sp
	mov d1,a2
	mov d0,a0
	mov 0x6e9735b8,a1
	call fw_open,[],16
	mov a0,a3
	clr d2
	cmp 0,a3
	beq finish
	mov a3,a1
	mov a2,a0
	mov 1,d0
	mov 1025,d1
	call fw_read,[],24
	mov d0,d2
	mov a3,a0
	call fw_close,[],12
	cmp 0,d0
	beq finish
	clr d2
finish:
	mov d2,d0
	ret [d2,a2,a3],24
