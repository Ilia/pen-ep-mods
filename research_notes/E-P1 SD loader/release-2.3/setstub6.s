# E-P1 1.4: per-ART-slot overrides of sharpness, saturation and noise filter, set by the SD loader.
# Entered with the caller's `call ...,[d2,d3],12` in place of the settings getter 0x6F1C0401 at the 11 read sites.
# If the shooting mode (prm 0xC011) is an art code (69-74 stills, 78-83 movie) and the slot's override byte is not
# 0x80, return the override; else the stored value.
	.text
	.am33_2
	.set	SETU, 0xAF1B3960	# 6 x {sharpness, saturation, noise, 0}, 0x80 = keep the camera setting
	.set	C2S, 0x6F1B3980		# art code - 69 -> slot index (ART1 = 0)
S:	mov	d0,d2			# tag
g0:	.byte 0xdd,0,0,0,0,0xc0,0x0c	# call 0x6F1C0401,[d2,d3],12 (a0, d1 passed through)
	mov	d0,d3			# stored value
	mov	0xC011,d0
	mov	0,a0
	clr	d1
g1:	.byte 0xdd,0,0,0,0,0xc0,0x0c	# shooting mode, through the P/A/S/M art-mapping stub 0x6F1B2200 (Picture Mode 7-12 -> art code)
	extbu	d0
	mov	d0,d1
	add	-69,d1
	cmp	6,d1
	bcs	S1
	mov	d0,d1
	add	-78,d1
	cmp	6,d1
	bcc	RET
S1:	mov	C2S,a0
	movbu	(d1,a0),d1
	asl2	d1
	cmp	0x8119,d2		# sharpness
	beq	F0
	cmp	0x9CC9,d2		# sharpness (Picture Mode CUSTOM)
	beq	F0
	cmp	0x8889,d2		# saturation
	beq	F1
	cmp	0x9CD9,d2		# saturation (CUSTOM)
	beq	F1
	cmp	0x9719,d2		# noise filter
	bne	RET
	add	1,d1
F1:	add	1,d1
F0:	mov	SETU,a0
	movbu	(d1,a0),d0
	cmp	0x80,d0
	beq	RET
	extb	d0
	ret	[d2,d3],12
RET:	mov	d3,d0
	ret	[d2,d3],12
