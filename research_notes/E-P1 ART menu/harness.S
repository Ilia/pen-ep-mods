/* Simulator harness for e-p1-v26-artmenu2 (issue #123): runs the REAL block-0 code of the image under test, with only the settings getter 0x6F34CA1E
 * replaced (by `jmp fake_get`, written by the test) so every setting is a value the case table gives.
 *   variant function 0x6F3E1F60(d0 = item 2107, d1 = mask 8)  -> d0 = variant (0 = screen 5, 1 = SCN screen 6, 2 = screen 7)
 *   condition engine 0x6F35D71F(d0 = item, d1 = 1, a0 = 1, a1 = 1) -> d0 != 0: the row is greyed (the first true predicate of its list)
 * cases.inc (written by the test) holds `vcases:` rows {s168, s408, s35, s65, expected variant} and `ccases:` rows {item, s168, s408, s35, s65, expected greyed 0/1},
 * each table ended by a row of -1. Exit 0 = every case passed, 100 + n = case n (1-based, variant cases first) failed first, 5 = hang. */
	.set	SET, 0x60300000		/* fake setting values: +0 s168, +4 s408, +8 s35, +12 s65 */
	.text
	.global	_start
_start:
	mov	0x60380000,a0
	mov	a0,sp
	mov	1,a3			/* case number */
	mov	vcases,a2
1:	mov	(a2),d0
	cmp	-1,d0
	beq	5f
	mov	d0,(SET)
	mov	(4,a2),d0
	mov	d0,(SET+4)
	mov	(8,a2),d0
	mov	d0,(SET+8)
	mov	(12,a2),d0
	mov	d0,(SET+12)
	mov	2107,d0
	mov	8,d1
	call	fn_variant,[d2,d3],12
	mov	(16,a2),d1
	cmp	d1,d0
	bne	fail
	add	20,a2
	inc	a3
	bra	1b
5:	mov	ccases,a2
6:	mov	(a2),d0
	cmp	-1,d0
	beq	9f
	mov	(4,a2),d1
	mov	d1,(SET)
	mov	(8,a2),d1
	mov	d1,(SET+4)
	mov	(12,a2),d1
	mov	d1,(SET+8)
	mov	(16,a2),d1
	mov	d1,(SET+12)
	mov	1,d1
	mov	1,a0
	mov	a0,a1
	call	fn_cond,[d2,d3,a2,a3],24
	exthu	d0
	cmp	0,d0
	beq	7f
	mov	1,d0
7:	mov	(20,a2),d1
	cmp	d1,d0
	bne	fail
	add	24,a2
	inc	a3
	bra	6b
9:	clr	d1
	bra	done
fail:	mov	a3,d1
	add	100,d1
done:	mov	1,d0
	syscall
1:	bra	1b

	.balign	4
	.include "cases.inc"

/* the settings getter: d0 = setting id -> d0 = the case's value (0 for any other id); the frame is the callers' `call ...,[d2,d3],12` */
	.section .fake,"ax"
	.global	fake_get
fake_get:
	exthu	d0
	cmp	168,d0
	bne	1f
	mov	(SET),d0
	ret	[d2,d3],12
1:	cmp	408,d0
	bne	2f
	mov	(SET+4),d0
	ret	[d2,d3],12
2:	cmp	35,d0
	bne	3f
	mov	(SET+8),d0
	ret	[d2,d3],12
3:	cmp	65,d0
	bne	4f
	mov	(SET+12),d0
	ret	[d2,d3],12
4:	clr	d0
	ret	[d2,d3],12
