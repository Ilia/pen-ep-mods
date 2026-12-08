/* E-P1 2.7 stage P: the hooks of stage 0 (research_notes/E-P1 2.6 stage 0/src/entry.S) with two calls added to the
 * live-view hook: ring_sample before the tick (every pass), ring_draw in the branch where stage 0 owns the plane
 * (the tick returned non-zero, so peaking is skipped). The start-up stub and the 9-byte hook are the same bytes. */
	.set	VERSION_DIGIT, 0xAF36DA73 /* imm of `mov 0x35,d0` at 0x6F36DA72 (FIRMWARE minor digit), uncached alias */

	.section .startup,"ax",@progbits
	.global	s0_startup
s0_startup:
	call	_s0_canary,[],0
	movbu	d0,(VERSION_DIGIT)         /* the digit the C code computed: FIRMWARE shows BODY 2.6, or 2.? if it failed */
	call	UPDATE_CHECK_NEXT,[],4
	ret	[],4

	.section .lvhook,"ax",@progbits
	jmp	s0_lv
	nop
	nop
	nop
	nop

	.section .text.entry,"ax",@progbits
	.global	s0_lv
s0_lv:
	call	SD_BODY,[d2,d3,a2,a3],20      /* v25: SD loader */
	call	_ring_sample,[],0              /* C: reads the lens cells, updates the counters */
	call	_s0_tick,[],0                  /* C: d0 = 1 when it owns the plane this pass */
	cmp	0,d0
	bne	2f
	call	PEAK_BODY,[d2,d3,a2,a3],20    /* v25: peaking */
	bra	1f
2:	call	_ring_draw,[],0                /* C: the numbers on the plane stage 0 owns */
1:	mov	sp,a2                         /* the 9 bytes the hook replaced */
	inc4	a2
	mov	a2,a0
	mov	0x0AD7D861,d0
	jmp	LV_BACK
