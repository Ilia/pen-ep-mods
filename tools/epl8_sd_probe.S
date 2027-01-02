/* Lab only. Intercept the existing album's read open, never its write.
   No writable globals: discard up to 1 KiB in a 64-byte stack buffer. */
	.text
	.global entry
entry:
	add -20,sp
	mov a0,(12,sp)
	mov a1,(16,sp)
	call probe,[d2,a2],84
	mov (12,sp),a0
	mov (16,sp),a1
	add 20,sp
	jmp fw_open

probe:
	mov path,a0
	mov mode,a1
	call fw_open,[],4
	mov a0,a2
	cmp 0,a2
	beq done
	mov 16,d2
next:
	mov sp,a0
	add 12,a0
	mov a2,a1
	mov 1,d0
	mov 64,d1
	call fw_read,[d2,d3,a2,a3],24
	cmp 64,d0
	bne close
	add -1,d2
	bne next
close:
	mov a2,a0
	call fw_close,[d2,a2,a3],16
done:
	ret [d2,a2],84
mode:
	.asciz "rd"
path:
	.asciz "C:\\LOOKS\\ART5.LUT"
