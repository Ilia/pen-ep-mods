/* #42: the stock battery icon gives way to our percentage. The GUI battery mark 0x6F37CFD2 (no arguments; returns 100 /
 * 75 / 50 / 1, or 255 = no icon, as stock does on mains power and for a full pack once its power-on display is over) is
 * read only by the GUI status routine, which stores it in 0x60244873 and redraws when it changes. Its first instruction,
 * `call 0x6F351CD4,[],4` (7 bytes), becomes `jmp batt_mark; nop; nop`. The stub answers 255 while the compositor shows our
 * number (batt_hide, pct.c), in live view, and the stock level is not 1; anything else runs stock exactly. The warning band
 * (level 1, the blinking icon) is always stock. Uses d0 only, which the replayed call returns anyway; no write. */
	.set	LV_FLAG,   0x601F79AD		/* TAKEFCS_LV (fw_api.toml): 1 = live view */
	.set	LEVEL,     0x601F349E		/* BATT_LEVEL: the stock 4-step level, 100 / 75 / 50 / 1 (low byte) */
	.section .battmark,"ax",@progbits
	.global	batt_mark_hook
batt_mark_hook:
	jmp	batt_mark
	nop
	nop

	.section .text.batt_mark,"ax",@progbits
	.global	batt_mark
batt_mark:
	movbu	(_batt_hide),d0
	cmp	1,d0
	bne	1f
	movbu	(LV_FLAG),d0
	cmp	1,d0
	bne	1f
	movbu	(LEVEL),d0
	cmp	1,d0
	beq	1f
	mov	255,d0
	ret	[],4
1:	call	BATT_MARK_CLASS,[],4		/* replay */
	jmp	BATT_MARK_BACK
