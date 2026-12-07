	.set	SD39, 1866955860
	.set	FN_N, 2
	.set	FN_TMPL, 1865623064
	.set	FN_STATES, 1865623120
	.set	FN_P3, 1865623224
	.set	ST_N, 13
	.set	ST_TMPL, 1866954172
	.set	ST_STATES, 1866953380
	.set	ST_P3, 1866954224
	.set	FLAG, 2937801376
	.text
# rc5 part A (RAM-resident block-0 free space 0x6F1B4900).
# R: Fn RELEASE handler 0x6F3B7A3C, code-0 path (entered by jmp from 0x6F3B7A67, replaying mov d0,d2 / cmp 0,d2 / beq 0x6F3B7A9C).
# Frame = stock handler frame (movm [d2] + add -4,sp): ctx at (12,sp). Function code 0 and the gates hold: set the request flag, post the stock OK press.
# The flag is the byte 0xAF1B4AA0 (uncached alias of 0x6F1B4AA0): 0xFF = no request (boot value), 0x5A = requested.
R:	mov	d0,d2
	cmp	0,d2
	beq	zero
	jmp	CODEPATH
zero:	mov	0xFF,d0
	movbu	d0,(FLAG)
	mov	(12,sp),a0
	call	GATE,[d2,d3,a2,a3],20
	cmp	0,d0
	beq	fin
	mov	0x5A,d0
	movbu	d0,(FLAG)
	mov	0x02000004,d0
	clr	d1
	call	POST,[d2],8
	cmp	0,d0
	bge	fin
	mov	0xFF,d0
	movbu	d0,(FLAG)
fin:	clr	d2
	jmp	TAIL0
	.balign	4
# H: entry of the stock OK handler 0x6F3C6DC7 (its first 5 bytes, movm [d2,d3,a2],(sp) / add -16,sp, are replayed here, then jmp from the stub).
# Always clears the flag first. Only when it was 0x5A and GATE still holds: BODY (swap, stock handler, restore); else straight into stock at 0x6F3C6DCC.
H:	movm	[d2,d3,a2],(sp)
	add	-16,sp
	movbu	(FLAG),d1
	cmp	0x5A,d1
	bne	stock
	mov	0xFF,d1
	movbu	d1,(FLAG)
	mov	a0,a2
	call	GATE,[d2,d3,a2,a3],20
	mov	a2,a0
	cmp	0,d0
	beq	stock
	call	BODY,[d2,d3,a2,a3],40
	ret	[d2,d3,a2],28
stock:	jmp	OKBODY
# SK: rc4 experiment, skip class-5 pre-draw 0x6F3C9687 (call at 0x6F3B8604, call [d2,a2],16) while screen 39's state count == 2 (Fn menu)
SK:	mov	(SD39),d0
	cmp	FN_N,d0
	bne	real
	ret	[d2,a2],16
real:	jmp	PREDRAW
