/* #146 (E-P3, E085 1.6): FACE DETECT reads OFF and is greyed while the AF mode is MF. The E-P3 form of E-P1 fdmf2 (#120, #122).
 * Placed at 0x6E87A900, in route A of the E-P3 baseline map (#138 section 12: the dead `exp` debug printers 0x6E87A677-0x6E87AB4E of
 * segment 1, copied at every reset; dead after op R0 nops their dispatcher's only call 0x6E87A518).
 *
 * "MF" = prm 0xC021 (setting 35, AF mode: 0 S-AF, 1 MF, 2 C-AF) == 1, read live through the stock settings getter. S-AF+MF is
 * prm 0x8DE1 (setting 111) and leaves 0xC021 at 0, so it stays stock.
 *
 * fdget3: the target of the two `call 0x6E630D6B,[d2,d3],12` that read FACE DETECT (prm 0x9121, setting 358) in the face
 *   predicates 0x6E78862F (the twin of E-P1 0x6F2116D3: FACE DETECT == 1 and ctx+6 != 1; 5 callers) and 0x6E788653 (E-P3 only:
 *   FACE DETECT == 1, or C-AF with prm 0x6761 == 1; 2 callers). Both sites load d0 = 0x9121, a0 = 0, d1 = 0 before the call.
 *   MF: 0, the getter is not asked for 0x9121 and the stored value is not touched. Otherwise the stock getter with the
 *   caller's d0 / a0 / d1 (its own `ret [d2,d3],12` returns to the site: the frame is the one the site built).
 * cndmf: grey-rule check number 57 (check table 0x6EE882A4 slot 57 at 0x6EE88388; stock 0x6EC0B874, in no setting's list, the
 *   slot is its only reference). Setting 358's list 0x6EE88817 [2,16,17,20,24,25,79] gets 57 in place of 79 (byte 0x6EE8881D),
 *   and cndmf answers 1 (grey) in MF, else what stock check 79 (0x6EC0BE06) answers. Entered by `calls (a0)` from the four
 *   rule readers (0x6EC0ADB4, 0x6EC0AE4E, 0x6EC0B333, 0x6EC0C3F5); a function that calls must have a frame (E-P1 fdmf2 lesson):
 *   `add -4,sp ... ret [],4`, the shape of E-P1's camera-passed cnd16. */
	/* GETTER = 0x6E630D6B (settings getter), CHK79 = 0x6EC0BE06 (stock check 79): linker symbols (--defsym), so the
	 * PC-relative call / jmp get a relocation; a `.set` constant would be encoded as the displacement itself. */
	.set	PRM_FD, 0x9121
	.set	PRM_AF, 0xC021

	.text
	.global	fdget3
fdget3:
	mov	PRM_AF,d0
	call	GETTER,[d2,d3],12      /* a0 = 0, d1 = 0 as the site set them */
	cmp	1,d0
	beq	1f
	mov	PRM_FD,d0
	mov	0,a0
	clr	d1
	jmp	GETTER
1:	clr	d0
	ret	[d2,d3],12

	.global	cndmf
cndmf:
	add	-4,sp
	mov	PRM_AF,d0
	mov	0,a0
	clr	d1
	call	GETTER,[d2,d3],12
	cmp	1,d0
	beq	2f
	mov	CHK79,a0
	calls	(a0)
	bra	3f
2:	mov	1,d0
3:	ret	[],4
