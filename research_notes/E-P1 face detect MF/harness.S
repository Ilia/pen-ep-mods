/* Behaviour test of fdget (fdget.S) in mn10300-elf-run. Exit 0 = pass, 100 + n = check n failed first.
 * The model is the comment at the top of fdget.S: MF (0x601F79A5 == 1) gives 0 and never calls the getter; every other
 * mode reaches the getter with d0 = 0x9111 and the site's a0 / d1 untouched, and the getter's value comes back; d2, d3
 * and sp are the caller's in every case. The fake getter changes d2 / d3 itself (its frame restores them). */
	.set	MODE, 0x601f79a5
	.set	LOG, 0x60300000
	.text
	.global	_start
_start:
	mov	0x60380000,a0
	mov	a0,sp
	mov	1,a3			/* check number */
	mov	_cases,a2
2:	mov	(a2),d0			/* mode; 0x100 ends the table */
	cmp	0x100,d0
	beq	9f
	movbu	d0,(MODE)
	mov	(4,a2),d0		/* the getter's value */
	mov	d0,(LOG+8)
	clr	d0
	mov	d0,(LOG)		/* getter called? */
	mov	0x11111111,d2
	mov	0x22222222,d3
	mov	sp,a1
	mov	a1,d0
	mov	d0,(LOG+0x20)
	mov	0x1234,a0
	mov	5,d1
	call	fdget,[d2,d3],12
	mov	d0,(LOG+0x10)
	mov	sp,a1
	mov	a1,d0
	mov	(LOG+0x20),d1
	cmp	d1,d0			/* sp unchanged */
	bne	fail
	mov	(LOG+0x10),d0
	mov	(8,a2),d1		/* wanted return value */
	cmp	d1,d0
	bne	fail
	mov	(LOG),d0
	mov	(12,a2),d1		/* wanted: getter called */
	cmp	d1,d0
	bne	fail
	mov	d2,d0
	cmp	0x11111111,d0
	bne	fail
	mov	d3,d0
	cmp	0x22222222,d0
	bne	fail
	mov	(12,a2),d0
	cmp	0,d0
	beq	3f
	mov	(LOG+4),d0		/* getter saw d0 = 0x9111, a0 = 0x1234, d1 = 5 */
	cmp	37137,d0
	bne	fail
	mov	(LOG+0xC),d0
	cmp	0x1234,d0
	bne	fail
	mov	(LOG+0x14),d0
	cmp	5,d0
	bne	fail
3:	add	16,a2
	inc	a3
	bra	2b
9:	clr	d1
	bra	done
fail:	mov	a3,d1
	add	100,d1
done:	mov	1,d0
	syscall
1:	bra	1b

	.balign	4
/* mode, getter value, wanted return, getter called */
_cases:
	.long	1, 7, 0, 0		/* MF: 0, getter not called, even though the stored value is 7 */
	.long	1, 0, 0, 0
	.long	0, 1, 1, 1		/* S-AF */
	.long	0, 0, 0, 1
	.long	2, 1, 1, 1		/* C-AF */
	.long	2, 0, 0, 1
	.long	3, 1, 1, 1		/* no other value is MF */
	.long	255, 1, 1, 1
	.long	0x100

/* the stock getter at its stock address (stands in for 0x6F1C0401 in the image) */
	.section .t_get,"ax"
	.global	getter
getter:
	mov	d0,(LOG+4)
	mov	a0,d0
	mov	d0,(LOG+0xC)
	mov	d1,d0
	mov	d0,(LOG+0x14)
	mov	1,d0
	mov	d0,(LOG)
	mov	0x99999999,d2
	mov	0x88888888,d3
	mov	(LOG+8),d0
	ret	[d2,d3],12
