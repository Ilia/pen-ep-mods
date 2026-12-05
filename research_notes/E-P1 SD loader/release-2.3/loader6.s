# E-P1 1.4 SD loader for release 2.3 (stage 5, version digit left alone): LOOKS/ART1.LUT .. ART6.LUT, any look file in any ART slot (the file name picks the slot).
# File (little endian):
#   +0 'LUT1'  +4 u16 reserved  +6 u16 flags  +8 reserved
#   +16  256 u16 tone curve 0..1023, never falling                     (required)
#   +528 6 int16 saturation + 6 int16 hue, -128..127 (R Y B G C M)       (flags bit 0)
#   +552 9 int16 colour matrix Q8, -1024..1023                          (flags bit 1)
#   +570 2 u16 white-balance gains R, B, Q8, 64..1023                   (flags bit 2)
#   +702 s8 sharpness -4..4, s8 saturation -5..4, s8 noise filter -2..1; -128 = keep the camera setting (flags bit 4)
#   +574 64 u16 vignette gains Q10 0..1024, centre first (flags bit 3); without it the slot has no vignette
#   +706 16 B ASCII menu name, 1-15 printable characters then NUL (flags bit 5); English text table only
# A section the file leaves out is set to neutral (wheel 0, matrix identity, gains 256), so a loaded slot shows
# the file's look only. Slots without a table ignore that section. A file is checked whole before anything is copied.
# An invalid file leaves that slot's built-in look. The FIRMWARE version is not changed.
	.text
	.am33_2
	.set	BUF, 0xAF1B4400		# 2-sector buffer, uncached
	.set	FLAG, 0xAF1B3920	# run-once flag, 0xFF at boot
	.set	DESC, 0x6F1B4100	# 6 x {file, curve, curve2|0, wheel|0, matrix|0, wb|0, settings row, vignette record,
				#      name buffer (uncached), text table entry (uncached), its stock pointer}
	.set	DESCEND, 0x6F1B4208
	.set	NWHEEL, 0x6F1B3930	# 12 x 0
	.set	NMAT, 0x6F1B3948	# identity Q8
	.set	NWB, 0x6F1B395A		# 256, 256
	.set	NSET, 0x6F1B397C	# 0x80 0x80 0x80: keep the camera settings
	.set	UNC, 0x40000000		# 0x6F.. + UNC = uncached 0xAF..
.macro	copyd dst, n			# copy \n halfwords from a0 to \dst (cached) and its uncached alias
	mov	\dst,a1
	mov	a1,a2
	add	UNC,a2
	mov	\n,d1
.Lc\@:	movhu	(a0),d0
	movhu	d0,(a1)
	movhu	d0,(a2)
	add	2,a0
	add	2,a1
	add	2,a2
	add	-1,d1
	bne	.Lc\@
.endm
.macro	chk off, n, bias, max		# each of \n int16 at BUF+\off: (v + \bias) must be 0..\max, else BAD
	mov	BUF+\off,a0
	mov	\n,d1
.Lv\@:	movhu	(a0),d0
	exth	d0
	add	\bias,d0
	cmp	\max,d0
	bhi	BAD1
	add	2,a0
	add	-1,d1
	bne	.Lv\@
.endm
.macro	copyb dst, n			# copy \n bytes from a0 to \dst (cached) and its uncached alias
	mov	\dst,a1
	mov	a1,a2
	add	UNC,a2
	mov	\n,d1
.Lb\@:	movbu	(a0),d0
	movbu	d0,(a1)
	movbu	d0,(a2)
	add	1,a0
	add	1,a1
	add	1,a2
	add	-1,d1
	bne	.Lb\@
.endm
.macro	chkb off, bias, max		# s8 at BUF+\off: -128 or (v + \bias) in 0..\max, else BAD
	movbu	(BUF+\off),d0
	cmp	0x80,d0
	beq	.Lk\@
	extb	d0
	add	\bias,d0
	cmp	\max,d0
	bhi	BAD1
.Lk\@:
.endm
.macro	need bit, size			# if flags has \bit: file must be at least \size bytes
	movhu	(BUF+6),d0
	and	\bit,d0
	beq	.Ln\@
	mov	(32,sp),d0
	cmp	\size,d0
	bcs	BAD1
.Ln\@:
.endm
tramp:
c0:	.byte 0xdd,0,0,0,0,0xf0,20	# call C,[d2,d3,a2,a3],20
j0:	.byte 0xdc,0,0,0,0		# jmp 0x6F1B1F20 (peaking trampoline)
C:	movbu	(FLAG),d0
	cmp	0,d0
	bne	G1
	ret	[d2,d3,a2,a3],20
G1:	movhu	(0x602090cc),d0		# card mounted?
	cmp	0,d0
	bne	G2
	ret	[d2,d3,a2,a3],20
G2:	clr	d0
	movbu	d0,(FLAG)		# never twice
	add	-60,sp			# (0) nested return, (4..51) request, (52) loaded, (56) error
	mov	d0,(52,sp)
	mov	d0,(56,sp)
	mov	DESC,a3
SLOT:	clr	d0
	mov	sp,a0
	add	4,a0
	mov	12,d1
Z:	mov	d0,(a0)
	inc4	a0
	add	-1,d1
	bne	Z
	mov	1,d0
	movhu	d0,(8,sp)		# R+4 read
	mov	-1,d0
	mov	d0,(12,sp)		# R+8 current dir (root)
	mov	0x6F1B3800,d0
	mov	d0,(16,sp)		# R+12 "LOOKS"
	mov	(a3),d0
	mov	d0,(20,sp)		# R+16 "ARTn    LUT"
	mov	BUF,d0
	mov	d0,(24,sp)		# R+20 buffer
	mov	2,d0
	mov	d0,(28,sp)		# R+24 2 sectors
	mov	1024,d0
	mov	d0,(32,sp)		# R+28 1024 B; out: size
	mov	sp,a0
	add	4,a0
	mov	114,d1
	mov	0x22660EA5,d0
c1:	.byte 0xdd,0,0,0,0,0xf0,76	# call 0x6F1BC9E7,[d2,d3,a2,a3],76 (a3 kept)
	exthu	d0
	cmp	0,d0
	beq	CHK
	jmp	NEXT			# no file: not an error
CHK:	mov	(32,sp),d0
	cmp	528,d0
	bcs	BAD1
	mov	(BUF),d0
	cmp	0x3154554C,d0		# "LUT1"
	bne	BAD1
	mov	BUF+16,a0
	mov	256,d1
	clr	d2
VL:	movhu	(a0),d0
	cmp	1023,d0
	bhi	BAD1
	cmp	d2,d0
	bcs	BAD1
	mov	d0,d2
	add	2,a0
	add	-1,d1
	bne	VL
	need	1, 552
	need	2, 570
	need	4, 574
	need	16, 705
	need	8, 702
	need	32, 722
	movhu	(BUF+6),d0
	and	1,d0
	beq	V2
	chk	528, 12, 128, 255
V2:	movhu	(BUF+6),d0
	and	2,d0
	beq	V3
	chk	552, 9, 1024, 2047
V3:	movhu	(BUF+6),d0
	and	4,d0
	beq	V4
	chk	570, 2, -64, 959
V4:	movhu	(BUF+6),d0
	and	16,d0
	beq	V5
	chkb	702, 4, 8
	chkb	703, 5, 9
	chkb	704, 2, 3
V5:	movhu	(BUF+6),d0
	and	8,d0
	beq	V6
	chk	574, 64, 0, 1024
V6:	movhu	(BUF+6),d0
	and	32,d0
	beq	COPY
	mov	BUF+706,a0		# name: 1..15 printable ASCII, then NUL
	clr	d1
NL:	movbu	(a0),d0
	cmp	0,d0
	beq	NE
	cmp	0x20,d0
	bcs	BAD1
	cmp	0x7E,d0
	bhi	BAD1
	inc	d1
	add	1,a0
	cmp	15,d1
	bls	NL
	jmp	BAD			# no NUL within 16 bytes
NE:	cmp	0,d1
	beq	BAD1
	bra	COPY
BAD1:	jmp	BAD
COPY:	mov	BUF+16,a0
	copyd	"(4,a3)", 256
	mov	(8,a3),d0
	cmp	0,d0
	beq	W
	mov	BUF+16,a0
	copyd	"(8,a3)", 256
W:	mov	(12,a3),d0		# colour wheel
	cmp	0,d0
	beq	M
	mov	NWHEEL,a0
	movhu	(BUF+6),d0
	and	1,d0
	beq	W1
	mov	BUF+528,a0
W1:	copyd	"(12,a3)", 12
M:	mov	(16,a3),d0		# matrix
	cmp	0,d0
	beq	WB
	mov	NMAT,a0
	movhu	(BUF+6),d0
	and	2,d0
	beq	M1
	mov	BUF+552,a0
M1:	copyd	"(16,a3)", 9
WB:	mov	(20,a3),d0		# white-balance gains
	cmp	0,d0
	beq	SETS
	mov	NWB,a0
	movhu	(BUF+6),d0
	and	4,d0
	beq	B1
	mov	BUF+570,a0
B1:	copyd	"(20,a3)", 2
SETS:	mov	NSET,a0			# settings overrides
	movhu	(BUF+6),d0
	and	16,d0
	beq	S2
	mov	BUF+702,a0
S2:	copyb	"(24,a3)", 3
	mov	(28,a3),a0		# vignette record {u16 enable, u16 table[64]}
	mov	a0,a1
	add	UNC,a1
	clr	d0
	movhu	(BUF+6),d1
	and	8,d1
	beq	VE
	mov	1,d0
VE:	movhu	d0,(a0)
	movhu	d0,(a1)
	cmp	0,d0
	beq	NAM
	mov	(28,a3),d0
	add	2,d0
	mov	BUF+574,a0
	copyd	d0, 64
NAM:	movhu	(BUF+6),d0
	and	32,d0
	beq	DONE
	mov	(36,a3),a1		# text table entry (uncached)
	mov	(a1),d0
	mov	(40,a3),d1
	cmp	d1,d0			# only over the stock English pointer
	bne	DONE
	mov	(32,a3),a2		# name buffer: u16 n, u16 1, UTF-16, u16 0
	mov	BUF+706,a0
	clr	d1
NC:	movbu	(a0),d0
	cmp	0,d0
	beq	NZ
	movhu	d0,(4,a2)
	add	2,a2
	add	1,a0
	inc	d1
	bra	NC
NZ:	clr	d0
	movhu	d0,(4,a2)		# terminator
	mov	(32,a3),a2
	movhu	d1,(a2)			# n
	mov	1,d0
	movhu	d0,(2,a2)
	mov	a2,(a1)			# point the text at the new record
DONE:	mov	(52,sp),d0
	inc	d0
	mov	d0,(52,sp)
	bra	NEXT
BAD:	mov	1,d0
	mov	d0,(56,sp)
NEXT:	add	44,a3
	cmp	DESCEND,a3
	beq	FIN
	jmp	SLOT
FIN:
c2:	.byte 0xdd,0,0,0,0,0x00,0x04	# call 0x6F1F74F7,[],4: clear the three pipeline parameter caches (0x601F665C/70/84),
					# filled before the loader ran (research_notes/E-P1 SD loader/buffered-path.md)
	add	60,sp			# release: the FIRMWARE version is not changed (names show what loaded)
	ret	[d2,d3,a2,a3],20
