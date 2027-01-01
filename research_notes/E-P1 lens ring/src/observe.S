/* Only replace argument setup. The stock calls, save masks, return addresses
 * and completion path remain in place. d3=request, a2=&buffer, a3=&status. */
	.section .infohook,"ax",@progbits
	.global info_hook
info_hook:
	jmp	info
	nop
	.section .pollhook,"ax",@progbits
	.global poll_hook
poll_hook:
	jmp	poll
	nop
	nop
	nop
	nop
	nop

	.text
	/* The dispatcher keeps W at sp+4 and the caller's a3 at sp+8.
	 * GCC may spill both arguments there. Legacy is for reproducing
	 * the pinned 6 and withdrawn 27 only. */
	.macro observe fn
	.ifndef LEGACY
	add	-12,sp
	.endif
	call	\fn,[],0
	.ifndef LEGACY
	add	12,sp
	.endif
	.endm
info:
	mov	d3,a0
	movhu	(20,a0),d1
	mov	(a2),d0
	observe	_info_reply
	mov	(a2),d0
	mov	d3,a0
	movhu	(20,a0),d1
	jmp	INFO_CALL
poll:
	mov	d3,a0
	movhu	(20,a0),d1
	mov	(a2),d0
	observe	_poll_reply
	mov	(a2),d0
	mov	d3,a0
	movbu	(16,a0),d1
	mov	0,a0
	jmp	POLL_CALL
