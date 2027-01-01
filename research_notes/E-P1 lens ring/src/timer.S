/* #117 E068 shared 45/4B arm. Stock has set selector and copied the
 * parameter. Keep the original allocation, submission and dispatcher. */
	.section .timerhook,"ax",@progbits
	jmp	build45

	.text
/* Use linker symbols: a numeric jmp operand is a displacement. */
build45:
	mov	193,d0
	movbu	d0,(a2)
	mov	d2,d0
	call	_timer_page,[],0
	jmp	PAGE

	.global _timer_reply
_timer_reply:
	movm	[d2,d3,a2,a3],(sp)
	add	-8,sp
	mov	a0,d3
	mov	d3,d1
	call	_timer_result,[],0
	mov	d3,a0
	jmp	DISPATCH
