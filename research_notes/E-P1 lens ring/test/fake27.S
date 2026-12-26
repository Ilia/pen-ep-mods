/* Exercise beta 1's real compositor decision, including its hide path.
 * Leave battery measurement, widget painting and stock calls to fakes. */
	.section .text.entry,"ax",@progbits
	.global s0_lv, _ov_tick, _fw_get
s0_lv:
	call	SD_BODY,[d2,d3,a2,a3],20
	call	nop_tick,[],0
	call	_ring_tick,[],0
	cmp	0,d0
	bne	1f
	call	PEAK_BODY,[d2,d3,a2,a3],20
	call	nop_tick,[],0
1:	mov	sp,a2
	inc4	a2
	mov	a2,a0
	mov	0x0AD7D861,d0
	jmp	LV_BACK
	.org 0x35
	add	-4,sp
	call	FW_PLANE_DRAW,[d2,d3,a2,a3],68
	add	4,sp
	rets
	.org 0x49
	movbu	d0,(0x6025B909)
	rets
	.org 0x58
	add	-4,sp
	call	FW_PLANE_GATE,[d2],8
	add	4,sp
	rets
	.org 0x67
	add	-4,sp
	call	FW_DISPLAY_LCD,[],0
	add	4,sp
	rets
	.org 0x76
_fw_get:
	add	-4,sp
	clr	d1
	mov	0,a0
	call	FW_GET,[d2,d3],12
	add	4,sp
	rets
	.org 0x4ee
nop_tick:
	rets
	.org 0x55a
	rets
	.org 0x5d6
	.incbin "beta.text",0x5d6,0x40
	movbu	(0x60300320),d0
	rets
	.org 0x6f2
_ov_tick:
	.incbin "beta.text",0x6f2,0x147
	.org 0x8fa
	rets
	.org 0x9be
	rets
	.org 0xd17
	rets
	.global _abort
_abort:
	mov	99,d1
	mov	1,d0
	syscall
