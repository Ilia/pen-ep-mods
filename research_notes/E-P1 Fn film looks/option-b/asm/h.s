	.text
# H: transition handler for the two moves INTO row 13 (PICTURE MODE): row 12 down, row 1 up.
# Fn mode (group count 13): the stock up/down handler. Otherwise the row is hidden: return 4 = repeat the key (as stock does for item 35).
H:	movhu	(0x6F4775B4),d0
	cmp	13,d0
	beq	stock
	mov	4,d0
	retf	[],0
stock:	jmp	STOCKUD
