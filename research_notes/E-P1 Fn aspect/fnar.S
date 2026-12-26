/* E068, step trial. Keep the camera-tested Fn context gates, suppression
 * checks and Picture Mode BODY at their original addresses. gate.bin is
 * the complete 0x170-byte GATE/BODY from the pinned crop control. */
	.text
	.incbin "gate.bin",0,0x37
	/* d0 = getraw(71), zero extended. */
	jmp	choose
	.org	0x3d
check:
	.incbin "gate.bin",0x3d,0x1d
	mov	d2,d0		/* greyed check for the selected item */
	nop
	nop
	.incbin "gate.bin",0x5d,0x20
	jmp	allowed
	.org	0x82
no:
	.incbin "gate.bin",0x82

choose:
	cmp	174,d0
	beq	known
	cmp	396,d0
	bne	no
known:
	mov	d0,d2
	jmp	check
allowed:
	cmp	174,d2
	bne	aspect
	mov	1,d0
	ret	[d2,d3,a2,a3],20
aspect:
	/* Same stepper and frame as Live Control Right. Its byte-list
	 * walker wraps when record[16] == 0. Never force another write. */
	mov	d2,d0
	call	STEP,[d2,d3,a2,a3],92
	jmp	no

	.section .key,"ax",@progbits
	/* Fn assignment row: select two otherwise unused op-52 keys.
	 * All other values use the stock default (65535). */
	movm	[d2],(sp)
	add	-4,sp
	mov	71,d0
	call	GETRAW,[d2,d3],12
	exthu	d0
	mov	65535,d2
	cmp	174,d0
	bne	1f
	mov	35,d2
1:	cmp	396,d0
	bne	2f
	mov	150,d2
2:	mov	d2,d0
	ret	[d2],8
