/* E-P1 2.6 stage 0: the two hooks that enter the C code. Hand-written, in the style of the v25 stubs. */

/* SD_BODY, PEAK_BODY, LV_BACK, UPDATE_CHECK_NEXT: stock and v25 addresses, defined in s0.ld (a call to an absolute
 * number would be assembled relative to the section start). */
	.set	VERSION_DIGIT, 0xAF36DA73 /* imm of `mov 0x35,d0` at 0x6F36DA72 (FIRMWARE minor digit), uncached alias */

/* ---- Start-up: v25's stub site. Entered by `call 0x6F1B1A00,[],4` at 0x6F1BB0EA (after both segment copies) ---- */
	.section .startup,"ax",@progbits
	.global	s0_startup
s0_startup:
	call	_s0_canary,[],0
	movbu	d0,(VERSION_DIGIT)         /* the digit the C code computed: FIRMWARE shows BODY 2.6, or 2.? if it failed */
	call	UPDATE_CHECK_NEXT,[],4
	ret	[],4

/* ---- Live view: jumped to from 0x6F52FB4E, inside that function's `call ...,[a2],12` frame ---- */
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
	call	_s0_tick,[],0                  /* C: d0 = 1 when it owns the plane this pass */
	cmp	0,d0
	bne	1f
	call	PEAK_BODY,[d2,d3,a2,a3],20    /* v25: peaking */
1:	mov	sp,a2                         /* the 9 bytes the hook replaced */
	inc4	a2
	mov	a2,a0
	mov	0x0AD7D861,d0
	jmp	LV_BACK

/* Key post: log through C, return the original event, replay both stock exits. */
	.section .keyhook,"ax",@progbits
	jmp	clean_key

	.section .text.key,"ax",@progbits
	.global	clean_key
clean_key:
	add	-12,sp
	mov	d0,d2
	call	_clean_key_event,[],0
	add	12,sp
	mov	d2,d0
	cmp	0,d2
	beq	1f
	jmp	KEY_NEXT
1:	jmp	KEY_ZERO
