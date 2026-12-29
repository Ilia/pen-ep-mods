/* The two hooks that enter the C code, for builds that use the registry (stage 0's entry.S is frozen in ref/s0/).
 * SD_BODY, PEAK_BODY, LV_BACK, UPDATE_CHECK_NEXT: stock and v25 addresses, rows [[sym]] of the body's fw_api.toml (fw_syms.ld) or
 * [default_sym] of its layout.toml. VERSION_DIGIT and LV_REPLAY (the 9 stock bytes the hook replaces): body_gen.inc. The
 * layout says which of the two sections the image has: a body without a start-up region (E-P3) runs hook/lazy.c instead. */
	.include "body_gen.inc"

/* ---- Start-up: entered by `call s0_startup,[],4` from the start-up task, after both segment copies (E-P1: v25's stub
 * site 0x6F1B1A00, called at 0x6F1BB0EA; E-P2: op startcall) ---- */
	.ifdef	HAVE_STARTUP
	.section .startup,"ax",@progbits
	.global	s0_startup
s0_startup:
	call	_sdk_init,[],0
	movbu	d0,(VERSION_DIGIT)         /* the digit the C code computed: FIRMWARE shows BODY 2.6 (the recipe's `digit`), or 2.? if it failed */
	call	UPDATE_CHECK_NEXT,[],4
	ret	[],4
	.endif

/* ---- Live view: jumped to from the entry of the mov task's wait wrapper, inside that function's frame (E-P1 `[a2],12`,
 * E-P2 and E-P3 `[],12`). The chain keeps d2 d3 a2 a3 and sp; d0 d1 a0 a1 are dead there ---- */
	.ifdef	HAVE_LVHOOK
	.section .lvhook,"ax",@progbits
	.global	s0_lvhook
s0_lvhook:
	jmp	s0_lv
	nop
	nop
	nop
	nop

	.section .text.entry,"ax",@progbits
	.global	s0_lv
s0_lv:
	call	SD_BODY,[d2,d3,a2,a3],20      /* v25: SD loader */
	call	_sdk_pre,[],0                  /* C: every registered pre-tick */
	call	_sdk_owner,[],0                /* C: d0 = 1 when the owner drew or hid the plane this pass */
	cmp	0,d0
	bne	1f
	call	PEAK_BODY,[d2,d3,a2,a3],20    /* v25: peaking (sa_body in a screen-aids build) */
	call	_sdk_post,[],0                 /* C: after the marks, e.g. text over them */
1:	LV_REPLAY                     /* the 9 bytes the hook replaced, at the entry sp */
	jmp	LV_BACK
	.endif
