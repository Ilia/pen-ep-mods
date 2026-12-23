# E-P1 #113: a look's vignette in ART 2 (Soft Focus, codes 69 / 78) and ART 5 (Grainy, codes 74 / 83).
# Both post-passes end with the preview call `call 0x6F56F682,[d2,d3,a2,a3],60` (a0 = obj), sites S 0x6F56F89A and G 0x6F56FB15.
# Each site becomes a 5-byte jmp to a gate. A slot whose record has enable 0 (no file, or a file without flag bit 3) runs the
# stock call and goes back to the stock return point; any other value goes to v25's tail stub TS / TG, which calls VIG (Pin
# Hole's vignette tail on the 4032 x 3024 buffer; it ends with the same preview call) and jumps to the same return point.
# Only d1 changes, and d1 is dead at both return points (0x6F56F89F reads d0, 0x6F56FB1A d0 and d2).
# REC2 / REC5 (the enable words), PREVIEW, SF_RET, GR_RET, TS and TG come from the link (artvig.ld and the builder's --defsym).
	.am33

	.section .hs,"ax"		# site S, replaces the 5-byte preview call of Soft Focus
	jmp	ss

	.section .hg,"ax"		# site G, replaces the 5-byte preview call of Grainy
	jmp	gs

	.section .text,"ax"
	.global ss, gs
ss:	movhu	(REC2),d1
	cmp	0,d1
	bne	1f
	call	PREVIEW,[d2,d3,a2,a3],60
	jmp	SF_RET
1:	jmp	TS

gs:	movhu	(REC5),d1
	cmp	0,d1
	bne	1f
	call	PREVIEW,[d2,d3,a2,a3],60
	jmp	GR_RET
1:	jmp	TG
