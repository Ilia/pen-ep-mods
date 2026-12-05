	.text
	.am33_2
tramp:
c0:	.byte 0xdd,0,0,0,0,0xf0,20	# call C,[d2,d3,a2,a3],20
j0:	.byte 0xdc,0,0,0,0		# jmp 0x6F1B1F20 (peaking trampoline)
C:
	movbu	(0xaf1b31f0),d0		# run-once flag (0xFF at boot)
	cmp	0,d0
	bne	G1
	ret	[d2,d3,a2,a3],20
G1:	movhu	(0x602090cc),d0		# card mounted?
	cmp	0,d0
	bne	G2
	ret	[d2,d3,a2,a3],20
G2:	clr	d0
	movbu	d0,(0xaf1b31f0)		# never twice
	add	-52,sp
	mov	sp,a0
	add	4,a0
	mov	12,d1
Z:	mov	d0,(a0)
	inc4	a0
	add	-1,d1
	bne	Z
	mov	1,d0
	movhu	d0,(8,sp)		# R+4 op read
	mov	-1,d0
	mov	d0,(12,sp)		# R+8 start dir: current (root)
	mov	0x6F1B3180,d0
	mov	d0,(16,sp)		# R+12 "LOOKS"
	mov	0x6F1B31A0,d0
	mov	d0,(20,sp)		# R+16 "ART6    LUT"
	mov	0xAF1B3400,d0
	mov	d0,(24,sp)		# R+20 buffer (uncached)
	mov	2,d0
	mov	d0,(28,sp)		# R+24 2 sectors
	mov	1024,d0
	mov	d0,(32,sp)		# R+28 1024 bytes; out: file size
	mov	sp,a0
	add	4,a0
	mov	114,d1
	mov	0x22660EA5,d0
c1:	.byte 0xdd,0,0,0,0,0xf0,76	# call 0x6F1BC9E7,[d2,d3,a2,a3],76
	exthu	d0
	mov	0x4e,d3			# 'N' no file / read error
	cmp	0,d0
	bne	OUT
	mov	0x48,d3			# 'H' bad header or size
	mov	(32,sp),d0
	cmp	528,d0
	bcs	OUT
	mov	0xAF1B3400,a0
	mov	(a0),d0
	cmp	0x3154554C,d0		# "LUT1"
	bne	OUT
	movhu	(4,a0),d0
	cmp	6,d0			# target 6 = ART 6 tone curve
	bne	OUT
	mov	0x56,d3			# 'V' bad values
	add	16,a0
	mov	256,d1
	clr	d2
VL:	movhu	(a0),d0
	cmp	1023,d0
	bhi	OUT
	cmp	d2,d0
	bcs	OUT			# falls
	mov	d0,d2
	add	2,a0
	add	-1,d1
	bne	VL
	mov	0xAF1B3410,a0
	mov	0xAF2FEB74,a1		# table, uncached
	mov	0x6F2FEB74,a2		# table, cached
	mov	256,d1
CL:	movhu	(a0),d0
	movhu	d0,(a1)
	movhu	d0,(a2)
	add	2,a0
	add	2,a1
	add	2,a2
	add	-1,d1
	bne	CL
	mov	0x4c,d3			# 'L' curve loaded
	movhu	(0xaf1b3406),d0		# flags
	and	1,d0			# bit 0: a colour wheel follows the curve
	bne	COL
OUT:	mov	d3,d0
	movbu	d0,(0xaf36da73)		# FIRMWARE minor digit
	add	52,sp
	ret	[d2,d3,a2,a3],20
COL:	mov	0x48,d3			# 'H' file too short for the colour wheel
	mov	(32,sp),d0
	cmp	552,d0
	bcs	OUT
	mov	0x56,d3			# 'V' a value outside -128..127
	mov	0xAF1B3610,a0		# 6 saturation + 6 hue, int16, after the curve (16 + 512)
	mov	12,d1
CV:	movhu	(a0),d0
	exth	d0
	add	128,d0
	cmp	255,d0
	bhi	OUT
	add	2,a0
	add	-1,d1
	bne	CV
	mov	0xAF1B3610,a0
	mov	0xAF302D68,a1		# ART 6 (PIN HOLE slot) saturation then hue, uncached
	mov	0x6F302D68,a2		# and cached
	mov	12,d1
CC:	movhu	(a0),d0
	movhu	d0,(a1)
	movhu	d0,(a2)
	add	2,a0
	add	2,a1
	add	2,a2
	add	-1,d1
	bne	CC
	mov	0x43,d3			# 'C' curve and colour loaded
	bra	OUT
