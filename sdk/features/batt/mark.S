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
	call	batt_hide,[],4
	cmp	1,d0
	bne	1f
	mov	255,d0
	ret	[],4
1:	call	BATT_MARK_CLASS,[],4		/* replay */
	jmp	BATT_MARK_BACK

/* The one condition of all three hooks: d0 = 1 when the stock icon gives way (BATTERY % row ON, stock level not 1). */
	.global	batt_hide
batt_hide:
	movbu	(BATT_LEVEL),d0
	cmp	1,d0
	beq	1f
	mov	ROW,d0
	CALL_FW_INFO				/* d0 = info id -> d0; ids 7040-7047 are the rows' (rows.S): 1 = ON */
	ret	[],4
1:	clr	d0
	ret	[],4

/* The icon itself (camera, overlays15: it still showed at power-on). The mark above only makes the status routine redraw; the
 * icon is drawn in two other places, which never ask it:
 *
 * 1. GUI op 8/1, the battery element (elements 5-9: one per display layout), handler BATT_OP 0x6F3634D3. It draws image 1390 or
 *    1391 whatever the level is: a level of 255 only leaves the colours at their defaults, so the level cannot hide it. Its one
 *    pointer, entry 1 of the op table (0x6F461F9C), points to batt_op instead. Hidden: nothing is drawn, no background is saved,
 *    and the "level 50 not drawn yet" flag is cleared as the handler does at its end, so the stock flag sequence goes on.
 * 2. The icon bits of the second plane's display record (+85), set by 0x6F37FE90 from a second battery level, BATT_MARK2
 *    0x6F37E369 (frame [d2,d3],12, d0 = mode). Its 5-byte short `call` at 0x6F37FEA4 becomes a jump to a trampoline that calls
 *    batt_mark2 and returns behind it. Hidden: 255, no bits, as stock on mains power.
 *
 * The third caller of BATT_MARK2, 0x6F35FDF7, sets the battery-state flags from the true level and stays stock. */
	.section .battop,"ax",@progbits
	.global	batt_op_hook
batt_op_hook:
	.long	batt_op

	.section .batticn,"ax",@progbits
	.global	batt_icn_hook
batt_icn_hook:
	jmp	batt_icn_tramp

	.section .text.batt_op,"ax",@progbits
	.global	batt_op
batt_op:				/* entered by `calls (a1)`: d0 = page, a0 = the element record; returns 0 */
	movm	[d2,a2],(sp)
	add	-4,sp
	mov	d0,d2
	mov	a0,a2
	call	batt_hide,[],4
	cmp	1,d0
	beq	1f
	mov	d2,d0
	mov	a2,a0
	add	4,sp			/* everything back as it was at entry: the stock handler makes its own frame */
	movm	(sp),[d2,a2]
	jmp	BATT_OP
1:	call	BATT_OP_DONE,[],0
	clr	d0
	ret	[d2,a2],12

	.section .text.batt_mark2,"ax",@progbits
	.global	batt_icn_tramp, batt_mark2
batt_icn_tramp:
	call	batt_mark2,[d2,d3],12
	jmp	BATT_ICON_BACK

batt_mark2:				/* entered as BATT_MARK2 is: d2, d3 saved by the call, d0 = mode */
	mov	d0,d2			/* the mode (the stock function moves it to d2 too) */
	call	batt_hide,[],4
	cmp	1,d0
	bne	1f
	mov	255,d0
	ret	[d2,d3],12
1:	mov	d2,d0			/* the mode back */
	jmp	BATT_MARK2
