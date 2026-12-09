	.text
	.global	_start
_start:
	mov	0x60380000,a0
	mov	a0,sp
	call	_main,[],0
	mov	d0,d1
	mov	1,d0
	syscall
1:	bra	1b
