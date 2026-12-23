# E-P2 #131: a look's vignette in all six art slots. The E-P1 module (research_notes/E-P1 SD loader/stage5/vig.s) and the #113
# gates (research_notes/E-P1 art vignette/src/artvig.S) written for the E-P2 post-passes: docs/specs/issue-131-e-p2-film-looks.md s8.
# Site sections (.hXX) replace stock bytes; .text is 0x6F33C500-0x6F33C6FF, free space next to the per-slot descriptor. Addresses come from vig_ep2.ld.
	.am33
	CODE = 28416			# ctx: art code (u16); size 28420, aspect 28474
	W = 4032			# Soft Focus and Grainy always work on 4032 x 3024
	H = 3024

	.section .ha,"ax"		# dispatcher, `cmp 73 ; beq ; cmp 82 ; beq`: d1 = code, a0 = obj, a1 = ctx, a2 = flag, d2 = 256, d0 = 0
	jmp	ta
	.org	8, 0xcb
	.section .hp,"ax"		# Pin Hole's map key test, with the `mov a1,(32,sp)` that sits inside it: d0 = last still's code, d3 = ctx
	jmp	pk
	.org	10, 0xcb
	.section .hs,"ax"		# Soft Focus' preview call (a0 = obj)
	jmp	ss
	.section .hg,"ax"		# Grainy's preview call (a0 = obj)
	jmp	gs
	.section .hk,"ax"		# Grainy's "texture still there" test: d0 = last still's code, a2 = obj, d2 = 0
	jmp	gk
	.org	8, 0xcb
	.section .ht,"ax"		# the map builder's table getter
	mov	(VPTR),a0
	.section .hu1,"ax"		# setting 37: heavy = the busy screen
	call	vh,[a2],4
	cmp	0,d0
	bne	U1_ON
	jmp	U1_OFF
	.org	32, 0xcb
	.section .hu2,"ax"
	call	vh,[a2],4
	cmp	0,d0
	beq	U2_OFF
	.org	16, 0xcb
	.section .hu3,"ax"		# setting 412 (in-camera edit, new on the E-P2)
	call	vh,[a2],4
	cmp	0,d0
	beq	U3_OFF
	.org	16, 0xcb
	.section .hc1,"a"		# class table, codes 70-73 and 79-82: the slot decides between 1 (light) and 2 (buffered)
	.long	cls, cls, cls, cls
	.section .hc2,"a"
	.long	cls, cls, cls, cls

	.section .text,"ax"
	.global vh, sel, cls, ta, pk, vig, ts, tg, ss, gs, gk
# d0 = code -> d0 = 1 if the still takes the buffered path. Only d0 changes
vh:	cmp	69,d0
	beq	yes
	cmp	74,d0
	beq	yes
	cmp	78,d0
	beq	yes
	cmp	83,d0
	beq	yes
	cmp	86,d0			# Diorama
	beq	yes
	cmp	88,d0
	beq	yes
# d0 = code -> d0 = 1 if the slot's look has a vignette, and VPTR = its table. Only d0 changes
sel:	add	-69,d0
	cmp	15,d0
	bcc	no
	asl2	d0
	mov	RECTAB,a2
	mov	(d0,a2),a2
	cmp	0,a2
	beq	no
	movhu	(a2),d0
	cmp	0,d0
	beq	no
	add	2,a2
	mov	a2,(VPTR)
yes:	mov	1,d0
	ret	[a2],4
no:	clr	d0
	ret	[a2],4

# class predicate, from its jump table: d0 = 4 x (code - 69). Its callers expect only d0 and a0 to change
cls:	mov	RECTAB,a0
	add	d0,a0
	mov	(a0),a0
	movhu	(a0),d0
	cmp	0,d0
	bne	1f
	jmp	CLS1
1:	jmp	CLS2

# dispatcher: a slot with a vignette goes to Pin Hole's post-pass, every other code back to the stock tests with d0 = 0
ta:	cmp	74,d1
	beq	1f
	cmp	83,d1
	beq	1f
	mov	d1,d0
	call	sel,[a2],4
	cmp	0,d0
	beq	1f
	jmp	TO_PINHOLE
1:	clr	d0
	jmp	TO_REST

# the map is reused only after a still of the same slot code (and, in stock, size and aspect)
pk:	mov	a1,(32,sp)
	mov	d3,a0
	movhu	(CODE,a0),d1
	cmp	d1,d0
	beq	1f
	mov	d1,d0
	call	sel,[a2],4
	jmp	KEY_NEW
1:	mov	d1,d0
	call	sel,[a2],4
	jmp	KEY_SAME

# the vignette after Soft Focus or Grainy: call vig,[d2,d3,a2,a3],52 with a0 = obj. Pin Hole's frame, then its own tail
vig:	mov	a0,(4,sp)
	mov	(76,a0),d3
	mov	(4,a0),a1
	mov	a1,(32,sp)
	mov	VIGMAP,a1
	mov	a1,(12,sp)
	mov	sp,a1
	add	12,a1
	mov	a1,(8,sp)
	mov	d3,a0
	movhu	(CODE,a0),d0
	call	sel,[a2],4
	cmp	0,d0
	beq	1f
	mov	(8,sp),a0
	call	MAP_CLEAR,[],0		# the map area was their scratch
	mov	W,d0
	movhu	d0,(20,sp)
	movhu	d0,(24,sp)
	mov	H,d0
	movhu	d0,(22,sp)
	mov	sp,a2
	add	20,a2
	mov	sp,a1
	add	24,a1
	jmp	TAIL			# ch = d0, stride, aspect crop, build, apply, cache write-back, preview, ret
1:	jmp	TAIL_OFF		# preview, ret

ts:	call	vig,[d2,d3,a2,a3],52
	jmp	SF_RET
tg:	call	vig,[d2,d3,a2,a3],52
	jmp	GR_RET

# #113: a slot without a vignette runs the stock preview call
ss:	movhu	(REC2),d1
	cmp	0,d1
	bne	ts
	call	PREVIEW,[d2,d3,a2,a3],60
	jmp	SF_RET
gs:	movhu	(REC5),d1
	cmp	0,d1
	bne	tg
	call	PREVIEW,[d2,d3,a2,a3],60
	jmp	GR_RET

# Grainy keeps its texture from one still to the next, in the map's memory: with a vignette in ART 5, make it every time
gk:	cmp	74,d0
	beq	1f
	cmp	83,d0
	bne	2f
1:	movhu	(REC5),d1
	cmp	0,d1
	bne	2f
	jmp	GK_SKIP
2:	jmp	GK_MAKE
