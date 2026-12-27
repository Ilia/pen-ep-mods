/* #143: the film look's name in the EXIF ImageDescription (tag 0x010E, record + 0x5A8, 32 B) of JPEG and ORF.
 * Entered by a jmp from exif_serialize 0x6E8D7B5D (callers: call [d2,d3,a2,a3],36; a0 = record, a1 = output).
 * Picture Mode prm 0x9481 = 100..109 for the ten ART entries (mcon record 0x6EA15C50). Entry value - 100 of TAB:
 * 16 ASCII bytes, NUL padded; an empty entry (first byte 0) leaves "OLYMPUS DIGITAL CAMERA" as stock.
 * d2, d3, a2, a3 are saved by the serializer's call and written by it before use; a1 is kept in a3 across the
 * getter call and restored; a0 is reloaded by the serializer at 0x6E8D7B64. On CPU1 (unproven caller, as fovea's
 * hook) nothing is written. */
	.text
s:	mov	a0,(12,sp)		/* replay 43 0c */
	mov	a0,a2			/* record */
	mov	a1,a3			/* output */
	mov	(0x8050),d0		/* core id (fovea core_id; the crash handler reads it): CPU1 keeps the stock text */
	cmp	0,d0
	bne	out
	mov	0x9481,d0
	mov	0,a0
	clr	d1
	call	PRM_GET,[d2,d3],12
	exthu	d0
	add	-100,d0
	cmp	10,d0
	bcc	out			/* not an ART entry */
	asl2	d0
	asl2	d0			/* x 16 */
	mov	TAB,a0
	add	d0,a0
	movbu	(a0),d1
	cmp	0,d1
	beq	out			/* no film in this entry */
	add	0x5A8,a2		/* ImageDescription */
#ifdef KEEP_DESCRIPTION
	/* Only replace the exact 32-byte result of the stock template copy.
	   The caller's record need not be word aligned. */
	mov	0x6E87A820,a1
	mov	32,d2
check:	movbu	(a1),d0
	movbu	(a2),d1
	cmp	d0,d1
	bne	out
	inc	a1
	inc	a2
	add	-1,d2
	bne	check
	add	-32,a2
#endif
	mov	31,d2			/* characters before the NUL */
	mov	16,d3			/* name bytes at most */
copy:	movbu	(a0),d1
	cmp	0,d1
	beq	pad
	movbu	d1,(a2)
	inc	a0
	inc	a2
	add	-1,d2
	add	-1,d3
	bne	copy
pad:	mov	0x20,d1
1:	cmp	0,d2
	beq	end
	movbu	d1,(a2)
	inc	a2
	add	-1,d2
	bra	1b
end:	clr	d1
	movbu	d1,(a2)			/* NUL at byte 31, as the stock copy */
out:	mov	a3,a1
	mov	0x4949,d0		/* replay 2c 49 49 */
	jmp	SER_BACK

	.section .tab,"a",@progbits
TAB:	/* value 100..109: Pop Art, Soft Focus, Pale&Light Color, Light Tone, Grainy Film, Pin Hole, Diorama,
	   Cross Process, Gentle Sepia, Dramatic Tone. Example = the films of v110 (102 Velvia, 103 Tri-X) and v18
	   (107 Portra 400); the #142 builder writes its own slot names here. */
	.fill	32,1,0
	.ascii	"Velvia"
	.fill	10,1,0
	.ascii	"Tri-X"
	.fill	11,1,0
	.fill	48,1,0
	.ascii	"Portra 400"
	.fill	6,1,0
	.fill	32,1,0
