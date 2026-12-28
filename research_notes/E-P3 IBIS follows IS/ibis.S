/* #139: the stabiliser follows the IS setting (setting 425, prm 0x3151; 0 = OFF, I) on the E-P3.
 * S1 (boot): the Usr0 call of BC_INIT (0x6E7094A5) is re-pointed here. IS OFF: stabiliser type 0 (the camera-tested
 *    v17 state: no start-up check, no blinking). IS ON: stock type 1. Then BC_INIT as before.
 * S2 (blink mask): the UI status wrapper's call of BC_STATUS (0x6E867583) jumps here. IS OFF: clear the damage bit
 *    0x8000 that makes the IS icon blink red. IS ON: unchanged.
 * S3 (request 30): the handler's damage-byte load (0x6E738FCE) jumps here. Type 0: answer as damage == 2, the stock
 *    'unavailable' path (what v17's bne->nop edit forces). Type 1: the stock load. */
	.text
s1:	mov	0x3151,d0
	mov	0,a0
	clr	d1
	call	PRM_GET,[d2,d3],12
	cmp	0,d0
	bne	1f
	clr	d0
	movhu	d0,(TYPE)
1:	jmp	BC_INIT

	.org	0x20
s2:	call	BC_STATUS,[],4
	mov	d0,d2
	mov	0x3151,d0
	mov	0,a0
	clr	d1
	call	PRM_GET,[d2,d3],12
	cmp	0,d0
	bne	1f
	and	0xFFFF7FFF,d2
1:	mov	d2,d0
	jmp	UI_BACK

	.org	0x50
s3:	call	TYPE_GET,[],0
	cmp	0,d0
	bne	1f
	mov	2,d0
	jmp	R30_BACK
1:	movbu	(0x6055F505),d0
	jmp	R30_BACK
