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
	.set	LEVEL,     0x601F349E		/* BATT_LEVEL: the stock 4-step level, 100 / 75 / 50 / 1 (low byte) */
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
	movbu	(LEVEL),d0
	cmp	1,d0
	beq	1f
	mov	ROW,d0
	call	FWA_fw_info,[d2,d3],12		/* 0x6F34CA1E: d0 = info id -> d0; ids 7040-7047 are the rows' (rows.S): 1 = ON */
	cmp	1,d0
	bne	1f
	mov	255,d0
	ret	[],4
1:	call	BATT_MARK_CLASS,[],4		/* replay */
	jmp	BATT_MARK_BACK
