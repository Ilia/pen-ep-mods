	.set L,0x60322000
	.set BUF,0x603003F0
	.global _run_reply,INFO_CALL,POLL_CALL
_run_reply:
	movm	[d2,d3,a2,a3],(sp)
	add	-8,sp
	mov	d0,(BUF)
	mov	BUF,a2
	mov	L,d3
	mov	0x1234,d2
	mov	0x4321,a3
	cmp	0x40,d1
	bne	1f
	jmp	info_hook
1:	jmp	poll_hook
INFO_CALL:
	movhu	(L+20),d2
	cmp	d1,d2
	bne	fail
	mov	0x1234,d2
	mov	L,d1
	cmp	d1,a0
	bne	fail
	bra	check
POLL_CALL:
	cmp	0,a0
	bne	fail
	cmp	1,d1
	bne	fail
check:
	mov	(BUF),d1
	cmp	d1,d0
	bne	fail
	mov	BUF,d1
	cmp	d1,a2
	bne	fail
	mov	L,d1
	cmp	d1,d3
	bne	fail
	mov	0x1234,d1
	cmp	d1,d2
	bne	fail
	mov	0x4321,d1
	cmp	d1,a3
	bne	fail
	mov	1,d0
	bra	done
fail:	clr	d0
done:	mov	d0,(BUF+8)
	add	8,sp
	ret	[d2,d3,a2,a3],16
