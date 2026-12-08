/* Behaviour test of fdmf2.S (fdget2 and cnd16) in mn10300-elf-run. Exit 0 = pass, 100 + n = check n failed first.
 * fdget2: prm 0x9111 reads 0 while info(36) == 1 and never reaches the getter for 0x9111; every other mode value reaches the getter with
 *   d0 = 0x9111 and the site's a0 / d1 and returns its value; any other prm goes straight to the getter with nothing changed and never asks info.
 * cnd16: setting 36 (info getter) == 1 -> 1 without the stock condition; otherwise the stock condition's value; the info getter is asked only for 36.
 * d2, d3 and sp are the caller's in every case. The fakes change d2 / d3 themselves (their frames restore them). */
	.set	LOG, 0x60300000
	.set	L_PRM, 0x60300008		/* d0 of the last other getter call */
	.set	L_A0, 0x6030000C
	.set	L_D1, 0x60300010
	.set	L_OTH, 0x60300014		/* other getter calls */
	.set	L_SP, 0x60300020
	.set	L_RET, 0x60300024
	.set	V_MODE, 0x60300030		/* what info(36) returns */
	.set	V_STORED, 0x60300034		/* what any other getter read returns */
	.set	L_INFO, 0x60300038		/* info getter calls */
	.set	L_IARG, 0x6030003C		/* d0 of the last info call */
	.set	V_COND, 0x60300040		/* what the stock condition 16 returns */
	.set	L_COND, 0x60300044		/* stock condition calls */
	.set	L_PRMIN, 0x60300050		/* the prm the case passes */
	.set	L_BAD, 0x60300028		/* the getter was asked for 0xC021 */
	.text
	.global	_start
_start:
	mov	0x60380000,a0
	mov	a0,sp
	mov	1,a3			/* check number */
	mov	_fcases,a2
2:	mov	(a2),d0			/* prm; 0x100 ends the table */
	cmp	0x100,d0
	beq	8f
	mov	(a2),d0
	mov	d0,(L_PRMIN)
	mov	(4,a2),d0
	mov	d0,(V_MODE)
	mov	(8,a2),d0
	mov	d0,(V_STORED)
	clr	d0
	mov	d0,(L_INFO)
	mov	d0,(L_OTH)
	mov	d0,(L_BAD)
	mov	0x11111111,d2
	mov	0x22222222,d3
	mov	sp,a1
	mov	a1,d0
	mov	d0,(L_SP)
	mov	0x1234,a0
	mov	5,d1
	mov	(L_PRMIN),d0
	call	fdget2,[d2,d3],12
	mov	d0,(L_RET)
	mov	sp,a1
	mov	a1,d0
	mov	(L_SP),d1
	cmp	d1,d0
	bne	fail
	mov	(L_RET),d0
	mov	(12,a2),d1		/* wanted return */
	cmp	d1,d0
	bne	fail
	mov	(L_OTH),d0
	mov	(16,a2),d1		/* wanted: other getter calls */
	cmp	d1,d0
	bne	fail
	mov	(L_INFO),d0
	mov	(20,a2),d1		/* wanted: info calls */
	cmp	d1,d0
	bne	fail
	mov	(20,a2),d0
	cmp	0,d0
	beq	7f
	mov	(L_IARG),d0		/* asked for setting 36 */
	cmp	36,d0
	bne	fail
7:	mov	(L_BAD),d0
	cmp	0,d0
	bne	fail
	mov	d2,d0
	cmp	0x11111111,d0
	bne	fail
	mov	d3,d0
	cmp	0x22222222,d0
	bne	fail
	mov	(16,a2),d0
	cmp	0,d0
	beq	3f
	mov	(L_PRM),d0		/* the other getter call saw the caller's d0, a0, d1 */
	mov	(L_PRMIN),d1
	cmp	d1,d0
	bne	fail
	mov	(L_A0),d0
	cmp	0x1234,d0
	bne	fail
	mov	(L_D1),d0
	cmp	5,d0
	bne	fail
3:	add	24,a2
	inc	a3
	bra	2b
8:	mov	_ccases,a2
4:	mov	(a2),d0			/* setting-36 value; 0x100 ends */
	cmp	0x100,d0
	beq	9f
	mov	d0,(V_MODE)
	mov	(4,a2),d0
	mov	d0,(V_COND)
	clr	d0
	mov	d0,(L_INFO)
	mov	d0,(L_COND)
	mov	0x11111111,d2
	mov	0x22222222,d3
	mov	sp,a1
	mov	a1,d0
	mov	d0,(L_SP)
	mov	cnd16,a0
	calls	(a0)
	mov	d0,(L_RET)
	mov	sp,a1
	mov	a1,d0
	mov	(L_SP),d1
	cmp	d1,d0
	bne	fail
	mov	(L_RET),d0
	mov	(8,a2),d1
	cmp	d1,d0
	bne	fail
	mov	(L_INFO),d0
	cmp	1,d0
	bne	fail
	mov	(L_IARG),d0
	cmp	36,d0
	bne	fail
	mov	(L_COND),d0
	mov	(12,a2),d1
	cmp	d1,d0
	bne	fail
	mov	d2,d0
	cmp	0x11111111,d0
	bne	fail
	mov	d3,d0
	cmp	0x22222222,d0
	bne	fail
	add	16,a2
	inc	a3
	bra	4b
9:	clr	d1
	bra	done
fail:	mov	a3,d1
	add	100,d1
done:	mov	1,d0
	syscall
1:	bra	1b

	.balign	4
/* prm, info(36), stored value, wanted return, wanted other getter calls, wanted info calls */
_fcases:
	.long	0x9111, 1, 7, 0, 0, 1		/* MF: 0, the getter is not asked for 0x9111, even though the stored value is 7 */
	.long	0x9111, 1, 0, 0, 0, 1
	.long	0x9111, 0, 1, 1, 1, 1		/* S-AF */
	.long	0x9111, 0, 0, 0, 1, 1
	.long	0x9111, 2, 1, 1, 1, 1		/* C-AF */
	.long	0x9111, 2, 0, 0, 1, 1
	.long	0x9111, 3, 1, 1, 1, 1		/* no other value is MF */
	.long	0x9111, 255, 1, 1, 1, 1
	.long	0x8de1, 1, 5, 5, 1, 0		/* another prm: straight to the getter, 0xC021 not read, MF does not matter */
	.long	0x8de1, 0, 6, 6, 1, 0
	.long	0x9112, 1, 4, 4, 1, 0		/* neighbours of 0x9111 */
	.long	0x9110, 1, 4, 4, 1, 0
	.long	0x100
/* setting 36 value, stock condition 16 value, wanted return, wanted stock calls */
_ccases:
	.long	1, 0, 1, 0			/* MF greys even when the stock condition says no, and the stock condition is not called */
	.long	1, 1, 1, 0
	.long	0, 0, 0, 1			/* S-AF / C-AF: the stock condition decides */
	.long	0, 1, 1, 1
	.long	2, 0, 0, 1
	.long	2, 1, 1, 1
	.long	3, 0, 0, 1
	.long	0x100

/* the stock getter at its stock address (stands in for 0x6F1C0401 in the image) */
	.section .t_get,"ax"
	.global	getter
getter:
	cmp	0xc021,d0			/* the getter is never asked for the mode: fdmf2 uses info(36) */
	bne	5f
	mov	1,d1
	mov	d1,(L_BAD)
5:	mov	d0,(L_PRM)
	mov	a0,d0
	mov	d0,(L_A0)
	mov	d1,d0
	mov	d0,(L_D1)
	mov	(L_OTH),d0
	add	1,d0
	mov	d0,(L_OTH)
	mov	0x99999999,d2
	mov	0x88888888,d3
	mov	(V_STORED),d0
	ret	[d2,d3],12

	.section .t_info,"ax"
	.global	info
info:
	mov	d0,(L_IARG)
	mov	(L_INFO),d1
	add	1,d1
	mov	d1,(L_INFO)
	mov	0x99999999,d2
	mov	0x88888888,d3
	mov	0x7777,a0			/* the real info getter leaves a0 and d1 anywhere */
	mov	0x6666,d1
	mov	(V_MODE),d0
	ret	[d2,d3],12

	.section .t_cond,"ax"
	.global	cond16
cond16:
	mov	(L_COND),d0
	add	1,d0
	mov	d0,(L_COND)
	mov	(V_COND),d0
	rets
