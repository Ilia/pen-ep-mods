/* The two hooks that enter the C code (stage 0's, with the probe / self-test instead of the overlay).
 * SD_BODY, PEAK_BODY, LV_BACK, UPDATE_CHECK_NEXT, FW_*: defined by the link script. */
	.set	VERSION_DIGIT, 0xAF36DA73 /* imm of `mov 0x35,d0` at 0x6F36DA72 (FIRMWARE minor digit), uncached alias */

/* Start-up: v25's stub site, entered by `call 0x6F1B1A00,[],4` at 0x6F1BB0EA (after both segment copies). The digit
 * is '0' until the first live-view pass has run the probe / self-test (hook_tick). */
	.section .startup,"ax",@progbits
	.global	s0_startup
s0_startup:
	mov	0x30,d0
	movbu	d0,(VERSION_DIGIT)
	call	UPDATE_CHECK_NEXT,[],4
	ret	[],4

/* Live view: jumped to from 0x6F52FB4E, inside that function's `call ...,[a2],12` frame */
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
	call	_hook_tick,[],0                /* C: always returns 0, so peaking runs as in v25 */
	call	PEAK_BODY,[d2,d3,a2,a3],20    /* v25: peaking */
	mov	sp,a2                         /* the 9 bytes the hook replaced */
	inc4	a2
	mov	a2,a0
	mov	0x0AD7D861,d0
	jmp	LV_BACK
