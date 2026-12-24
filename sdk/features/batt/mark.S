/* #42: the stock battery icon gives way to our percentage. The GUI battery mark 0x6F37CFD2 (no arguments; returns 100 /
 * 75 / 50 / 1, or 255 = no icon, as stock does on mains power and for a full pack once its power-on display is over) is
 * read only by the GUI status routine, which stores it in 0x60244873 and redraws when it changes. That routine runs on GUI
 * events, not every frame: at power-on it asks once and then not for about 30 s (camera, overlays12), so the answer must
 * not wait for our first reading. Its first instruction, `call 0x6F351CD4,[],4` (7 bytes), becomes `jmp batt_mark; nop; nop`.
 * The stub answers 255 while the stock level is not 1 and the BATTERY % row (info 7040) is ON, in every screen: at power-on the
 * GUI builds its status line before live view sets its flag, so a live-view condition kept the icon (camera, overlays13). With
 * the row ON the icon is therefore also gone in playback and the menus at levels 75 and 50 (owner's choice). Anything else runs
 * stock exactly. The warning band (level 1, the blinking icon) is always stock. It reads the row through the stock
 * info getter, as the menu does; d0, d1, a0 and a1 are scratch here (the replayed call clobbers them too); no write. */
	.include "body_gen.inc"			/* BATT_LEVEL: the stock 4-step level, 100 / 75 / 50 / 1 (low byte); CALL_FW_INFO */
	.set	ROW,       7040			/* BATTERY % (ov.h OV_INFO_BATT) */
	.section .battmark,"ax",@progbits
	.global	batt_mark_hook
batt_mark_hook:
	jmp	batt_mark
	nop
	nop

	.section .text.batt_mark,"ax",@progbits
	.global	batt_mark
batt_mark:
	movbu	(BATT_LEVEL),d0
	cmp	1,d0
	beq	1f
	mov	ROW,d0
	CALL_FW_INFO				/* d0 = info id -> d0; ids 7040-7047 are the rows' (rows.S): 1 = ON */
	cmp	1,d0
	bne	1f
	mov	255,d0
	ret	[],4
1:	call	BATT_MARK_CLASS,[],4		/* replay */
	jmp	BATT_MARK_BACK

/* The icon itself (camera, overlays15): drawn from a second battery-level function, BATT_MARK2 0x6F37E369 (frame [d2,d3],12,
 * d0 = mode). Its two drawing callers come here instead: the image picker (0x6F36351E, a 7-byte `call`, replaced in place) and
 * the icon bits (0x6F37FEA4, a 5-byte short `call`, replaced by a jump to a trampoline that makes the call and returns behind
 * it). batt_mark2 answers 255 (no icon, as stock on mains power) on the same condition as batt_mark, else enters the stock
 * function with the frame and argument its caller set up. The third caller, 0x6F35FDF7, sets the battery-state flags from the
 * true level and stays stock. */
	.section .battpic,"ax",@progbits
	.global	batt_pic_hook
batt_pic_hook:
	call	batt_mark2,[d2,d3],12

	.section .batticn,"ax",@progbits
	.global	batt_icn_hook
batt_icn_hook:
	jmp	batt_icn_tramp

	.section .text.batt_mark2,"ax",@progbits
	.global	batt_icn_tramp, batt_mark2
batt_icn_tramp:
	call	batt_mark2,[d2,d3],12
	jmp	BATT_ICON_BACK

batt_mark2:				/* entered as BATT_MARK2 is: d2, d3 saved by the call, d0 = mode */
	mov	d0,d2			/* the mode, kept across the info call (the stock function moves it to d2 too) */
	movbu	(BATT_LEVEL),d0
	cmp	1,d0
	beq	2f
	mov	ROW,d0
	CALL_FW_INFO				/* d2 survives: the call saves and restores it */
	cmp	1,d0
	bne	2f
	mov	255,d0
	ret	[d2,d3],12
2:	mov	d2,d0			/* the mode back */
	jmp	BATT_MARK2

