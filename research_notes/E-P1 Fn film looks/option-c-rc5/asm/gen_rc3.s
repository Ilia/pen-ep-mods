	.set	SD39, 1866955860
	.set	FN_N, 2
	.set	FN_TMPL, 1865623064
	.set	FN_STATES, 1865623120
	.set	FN_P3, 1865623224
	.set	ST_N, 13
	.set	ST_TMPL, 1866954172
	.set	ST_STATES, 1866953380
	.set	ST_P3, 1866954224
	.text
# R: Fn RELEASE handler 0x6F3B7A3C, code-0 path (entered by jmp from 0x6F3B7A67, replaying mov d0,d2 / cmp 0,d2 / beq 0x6F3B7A9C).
# Frame = stock handler frame (movm [d2] + add -4,sp): ctx at (12,sp).
R:	mov	d0,d2
	cmp	0,d2
	beq	zero
	jmp	CODEPATH
zero:	mov	(12,sp),a0
	call	SUB,[d2,d3,a2,a3],40
	mov	d0,d2
	jmp	TAIL0
	.balign	4
# SUB(a0 = ctx) -> d0 = result of the stock OK handler (0 when nothing is done).
# Gates as option B (Opus). Then: save the three remembered-item settings (387, 391, 430) and the current-item word 0x60244C16,
# write 174 into the three, swap screen 39's descriptor words (state count, template, state table, item->state list) to the Fn menu,
# run the stock OK handler, put the stock descriptor words back, restore the settings and the current item.
# Locals: (4)=387 (8)=391 (12)=430 (16)=0x60244C16.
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
	mov	387,d0
	call	GETRAW,[d2,d3],12
	exthu	d0
	mov	d0,(4,sp)
	mov	391,d0
	call	GETRAW,[d2,d3],12
	exthu	d0
	mov	d0,(8,sp)
	mov	430,d0
	call	GETRAW,[d2,d3],12
	exthu	d0
	mov	d0,(12,sp)
	movhu	(0x60244C16),d0
	mov	d0,(16,sp)
	mov	387,d0
	mov	174,d1
	call	SET,[d2,d3,a2,a3],20
	mov	391,d0
	mov	174,d1
	call	SET,[d2,d3,a2,a3],20
	mov	430,d0
	mov	174,d1
	call	SET,[d2,d3,a2,a3],20
	mov	FN_N,d0
	mov	d0,(SD39)
	mov	FN_TMPL,d0
	mov	d0,(SD39+4)
	mov	FN_STATES,d0
	mov	d0,(SD39+8)
	mov	FN_P3,d0
	mov	d0,(SD39+12)
	mov	a2,a0
	calls	OKH
	mov	d0,d3
	mov	ST_N,d0
	mov	d0,(SD39)
	mov	ST_TMPL,d0
	mov	d0,(SD39+4)
	mov	ST_STATES,d0
	mov	d0,(SD39+8)
	mov	ST_P3,d0
	mov	d0,(SD39+12)
	mov	387,d0
	mov	(4,sp),d1
	call	SET,[d2,d3,a2,a3],20
	mov	391,d0
	mov	(8,sp),d1
	call	SET,[d2,d3,a2,a3],20
	mov	430,d0
	mov	(12,sp),d1
	call	SET,[d2,d3,a2,a3],20
	mov	(16,sp),d0
	movhu	d0,(0x60244C16)
done:	mov	d3,d0
	ret	[d2,d3,a2,a3],40
