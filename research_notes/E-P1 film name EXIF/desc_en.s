# FL-08 with the English-pack guard (#164, e-p1-v27-overlays17 on): write the active film look's menu name into the Exif
# ImageDescription (JPEG and ORF), only while the camera's language is English. The text table below is the English pack's; in
# any other language the camera loads that pack over the same RAM (0xAFE5F100 on), so the entries hold pack data (#164 emulator
# check: faults in Japanese and Chinese). The loaded pack's header word at 0xAFE5F110 is its own table: 0xAFE8F234 only for
# English (all 34 packs of block 1, research_notes/E-P1 language audit/). Otherwise nothing is written: the stock text stays.
# Entered by a jmp from 0x6F567151 (the Exif serialiser, called as call ...,[d2,d3,a2,a3],36; a0 = shot ctx, a1 = output).
# d2,d3,a2,a3 are saved by that call; d0 is reloaded at the end; d1 and a0/a1 are never touched.
	.text
	.am33_2
	.set	CODE, 28216		# ctx: u16 shooting mode (route A: art code 69-74/78-83 also for Picture Mode 7-12)
	.set	TAB, 0x6F33A080
	.set	DESC, 1384		# ctx: ImageDescription (IFD0 tag 0x10E, count 32, TIFF offset 0x568)
	.set	PACK, 0xAFE5F110	# loaded language pack: its text table
	.set	ENGLISH, 0xAFE8F234	# the English pack's
S:	mov	a0,(12,sp)		# replay of the 5 patched bytes: 43 0c / 2c 49 49
	mov	(PACK),d2
	cmp	ENGLISH,d2
	bne	OUT			# not English: the stock text
	movhu	(CODE,a0),d2
	add	-69,d2
	cmp	15,d2
	bcc	OUT			# not an art code
	cmp	9,d2
	bcs	1f
	add	-9,d2			# 78..83 -> 0..5
1:	cmp	6,d2
	bcc	OUT
	asl2	d2
	mov	TAB,a2
	add	d2,a2
	mov	(a2),a2			# English text-table entry in RAM (SD names repoint it)
	mov	(a2),a2			# its record {u16 n, u16 1, UTF-16 chars, 0}
	movhu	(a2),d3			# n
	cmp	0,d3
	beq	OUT
	cmp	31,d3
	bhi	OUT
	mov	a0,a3
	add	DESC,a3
	add	4,a2
L1:	movhu	(a2),d0
	cmp	0x20,d0
	bcs	Q
	cmp	0x7E,d0
	bls	K
Q:	mov	0x3F,d0			# not printable ASCII (another language): '?'
K:	movbu	d0,(a3)
	add	2,a2
	add	1,a3
	add	-1,d3
	bne	L1
	mov	a0,d2
	add	DESC+31,d2
	mov	0x20,d0
P:	cmp	d2,a3
	beq	PE
	movbu	d0,(a3)
	add	1,a3
	bra	P
PE:	clr	d0
	movbu	d0,(a3)			# NUL at byte 31, as the stock copy does
OUT:	mov	0x4949,d0
J:	.byte	0xdc,0,0,0,0		# jmp 0x6F567156
	.org	0x80
TAB2:	.long	0xAFE8F5D4,0xAFE8F604,0xAFE8F5F4,0xAFE8F614,0xAFE8F5E4,0xAFE8F624	# text 58 61 60 62 59 63 (code - 69: SOFT FOCUS, POP ART, PALE, LIGHT TONE, PIN HOLE, GRAINY)
