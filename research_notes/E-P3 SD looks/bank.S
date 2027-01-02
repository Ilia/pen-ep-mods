/* Called only from still preparation (0x6E794786). RAW Data Edit
   continues to enter the native routine directly. */
	.global shot,lookup,through
shot:
	add -24,sp
	mov a0,(12,sp)
	mov a1,(16,sp)
	mov mdr,d0
	mov d0,(20,sp)
	mov a0,d0
	add 9532,d0
	call _colour_record,[],0
	mov (12,sp),a0
	mov (16,sp),a1
	mov (20,sp),d0
	mov d0,mdr
	add 24,sp
	jmp native_update

/* The private menu IDs have already been handled. Resolve a stock
   language ID without ever writing to the language directory. */
lookup:
	mov 0x60351790,a0
	mov (d0,a0),d1
	mov d2,d0
	add -12,sp
	call _resolve,[],0
	add 12,sp
	mov d0,a0
	ret [d2],8

through:
	add -24,sp
	mov a0,(12,sp)
	mov a1,(16,sp)
	mov d1,(20,sp)
	call _choose,[],0
	mov (12,sp),a0
	mov (16,sp),a1
	mov (20,sp),d1
	add 24,sp
	mov 0x08000000,d0
	jmp native_through

	.section .worker,"ax",@progbits
	.global worker
/* Task 82 has finished its own work. Yield before checking mount:
   the native scan continues after the mount flag changes. A missed
   window, failed delay or absent card leaves the built-ins selected. */
worker:
	add -20,sp
	mov mdr,d0
	mov d0,(16,sp)
	mov 90,d0
	call delay,[d2],8
	cmp 0,d0
	bne exit
	movhu (0x6059c92c),d0
	cmp 1,d0
	.ifdef WAIT_MOUNT
	bne pending
collect:
	.else
	bne exit
	.endif
	call _collect,[],0
exit:
	mov (16,sp),d0
	mov d0,mdr
	add 20,sp
	jmp terminate

	.ifdef WAIT_MOUNT
/* Some cards mount after the first check. Yield only this task for
   up to 12 more ten-tick intervals. Allow a further interval for
   the native directory scan and recheck the mount before opening. */
pending:
	cmp 0,d0
	bne exit
	mov 12,d0
retry:
	mov d0,(12,sp)
	mov (0xaea71900),d1
	cmp 0xaea71a00,d1
	bne exit
	mov 10,d0
	call delay,[d2],8
	cmp 0,d0
	bne exit
	movhu (0x6059c92c),d0
	cmp 1,d0
	beq settle
	cmp 0,d0
	bne exit
	mov (12,sp),d0
	add -1,d0
	bne retry
	bra exit
settle:
	mov 10,d0
	call delay,[d2],8
	cmp 0,d0
	bne exit
	movhu (0x6059c92c),d0
	cmp 1,d0
	bne exit
	/* _collect checks ACTIVE again before setting ATTEMPT. */
	bra collect
	.endif
