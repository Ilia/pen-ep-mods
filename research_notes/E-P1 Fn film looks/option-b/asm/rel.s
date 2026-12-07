	.text
# R: Fn RELEASE handler 0x6F3B7A3C, code-0 path. Entered by jmp from 0x6F3B7A67, replaying
# mov d0,d2 / cmp 0,d2 / beq 0x6F3B7A9C. Frame = stock handler frame (movm [d2] + add -4,sp; the dispatcher 0x6F3D81C2
# keeps ctx at (4,S) and `calls` from S): sp = S-8, ctx at (12,sp).
R:	mov	d0,d2
	cmp	0,d2
	beq	zero
	jmp	CODEPATH
zero:	mov	(12,sp),a0
	call	SUB,[d2,d3,a2,a3],24
	mov	d0,d2
	jmp	TAIL0
	.balign	4
# SUB(a0 = ctx) -> d0 = result of the stock OK handler (or 0 when nothing is done).
# Fn assigned 174, P/A/S/M, PICTURE MODE not greyed, shooting state 11 idle (its own table 0x6F4B18A0 on top of the
# ctx table stack: no modal, no nested state), default shooting table (OK -> 0x6F3C6DC7): run the stock OK handler
# with the LC group count 13, then restore 12 and the remembered item.
SUB:	mov	a0,a2
	clr	d3
	cmp	0x60244248,a2
	bne	done
	movhu	(6,a2),d1
	cmp	1,d1
	blt	done
	cmp	40,d1
	bgt	done
	asl	3,d1
	mov	a2,a1
	add	d1,a1
	mov	(a1),d0
	cmp	0x6F4B18A0,d0
	bne	done
	mov	71,d0
	call	GETRAW,[d2,d3],12
	exthu	d0
	cmp	174,d0
	bne	done
	mov	65,d0
	call	GETDISP,[d2,d3,a2,a3],20
	exthu	d0
	cmp	0,d0
	bne	done
	mov	168,d0
	call	GETDISP,[d2,d3,a2,a3],20
	exthu	d0
	cmp	0,d0
	bne	done
	mov	174,d0
	mov	1,d1
	mov	1,a0
	mov	a0,a1
	call	GREY,[d2,d3,a2,a3],24
	exthu	d0
	cmp	0,d0
	bne	done
	call	PTAB,[],4
	cmp	0x6F4B1988,a0
	bne	done
	call	REMGET,[],4
	mov	d0,(4,sp)
	mov	13,d0
	movhu	d0,(0x6F4775B4)
	mov	a2,a0
	calls	OKH
	mov	d0,d3
	mov	12,d0
	movhu	d0,(0x6F4775B4)
	call	REMGET,[],4
	cmp	174,d0
	bne	done
	mov	(4,sp),d0
	call	REMSET,[d2],8
done:	mov	d3,d0
	ret	[d2,d3,a2,a3],24
