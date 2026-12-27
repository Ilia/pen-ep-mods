/* E126 EVT_REQ_SCP_SHIFT, immediately before the layout switch.
   The native input history at +298b60 has 100 records of 12 bytes.
   Look only at the newest record. An intervening event leaves the
   camera in charge of opening the normal panel. */
	.section .panel,"ax"
	.global entry
	.equ fn_tag,0x464e006f
entry:
	cmp	0,d2
	bne	layout
	movhu	(0x60726cc8),d0
	cmp	100,d0
	bcc	layout
	mov	d0,d1
	asl	1,d0
	add	d1,d0
	asl2	d0
	mov	0x60726818,a0
	add	d0,a0
	mov	(a0),d1
	and	0xfffeffff,d1
	cmp	0x02000004,d1
	bne	layout
	mov	(8,a0),d1
	cmp	fn_tag,d1
	bne	layout
	mov	(20,sp),d0
	cmp	2,d0
	beq	check
	cmp	5,d0
	bne	layout
check:
	/* Use the same availability check as a physical OK on the tile. */
	call	availability,[],4
	mov	(a0),a1
	mov	111,d0
	mov	(a1),a1
	calls	(a1)
	cmp	1,d0
	bne	layout
	mov	111,d0
	movhu	d0,(0x604a2408)
	mov	4,a3
	mov	7,d3
	jmp	transition
layout:
	mov	(20,sp),d0
	cmp	5,d0
	bne	other
	jmp	strip
other:
	jmp	panels

/* Replace the Picture Mode arm only. Leave both saved cursors alone.
   Tag each edge so either can be the latest when the GUI runs. */
	.text
picture:
	mov	0x02000004,d0
	mov	fn_tag,d1
	mov	0,a0
	call	queue,[d2,d3],12
	mov	0x02010004,d0
	mov	fn_tag,d1
	mov	0,a0
	call	queue,[d2,d3],12
	bra	done
	.org 0x38,0xff
	/* Original common return at +37cf58, also used by Image Aspect. */
done:
	ret	[d2,d3,a2,a3],48
