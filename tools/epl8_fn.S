/* E126 normal custom-key release, after the stock classifier. */
	.text
	.global entry
entry:
	mov	d0,d2
	cmp	0,d2
	beq	unhandled
	jmp	resume
unhandled:
	cmp	0x100002f,d3
	bne	done
	mov	47,d0
	call	get_value,[],4
	cmp	111,d0
	beq	picture
	cmp	270,d0
	bne	done
	mov	270,d0
	call	get_value,[],4
	mov	(0x7dcad114),a0
	movhu	(0x7dcad11c),d2
	mov	a0,a2
next:
	movbu	(a0),d1
	inc	a0
	add	-1,d2
	cmp	d1,d0
	beq	found
	cmp	0,d2
	bne	next
	bra	done
found:
	cmp	0,d2
	bne	select
	mov	a2,a0
select:
	movbu	(a0),d1
	mov	270,d0
	call	set_value,[d2,a2],20
	bra	done
picture:
	mov	294,d0
	mov	111,d1
	call	set_value,[d2,a2],20
	mov	262,d0
	mov	111,d1
	call	set_value,[d2,a2],20
	mov	0x02000004,d0
	clr	d1
	mov	0,a0
	call	queue,[d2,d3],12
	mov	0x02010004,d0
	clr	d1
	mov	0,a0
	call	queue,[d2,d3],12
done:
	ret	[d2,d3,a2,a3],48

/* Preserve the original availability test for every other pair. */
	.org 0xc0,0xff
available:
	cmp	47,d0
	bne	stock
	cmp	270,d1
	beq	allow
	cmp	111,d1
	bne	stock
allow:
	mov	1,d0
	ret	[d2],8
stock:
	jmp	check_value
