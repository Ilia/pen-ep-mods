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

/* _run_body: call sa_body the way the v25 trampoline does (`call S,[d2,d3,a2,a3],12`), sentinels in d2 d3 a2 a3,
 * registers and sp after it stored at LOG+0x100... */
	.set	LOG, 0x60300000
	.global	_run_body
_run_body:
	movm	[d2,d3,a2,a3],(sp)
	mov	0x11111111,d2
	mov	0x22222222,d3
	mov	0x33333333,a2
	mov	0x44444444,a3
	add	-4,sp
	mov	sp,a0
	mov	a0,d0
	mov	d0,(LOG+0xF0)
	call	sa_body,[d2,d3,a2,a3],20
	mov	sp,a0
	mov	a0,d1
	mov	d1,(LOG+0xF4)
	add	4,sp
	mov	d2,(LOG+0x100)
	mov	d3,(LOG+0x104)
	mov	a2,d1
	mov	d1,(LOG+0x108)
	mov	a3,d1
	mov	d1,(LOG+0x10C)
	ret	[d2,d3,a2,a3],16
