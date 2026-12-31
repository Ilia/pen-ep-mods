/* E108 1.8, normal live view and single exposures. Each entry replaces
   complete instructions. The stock menu and settings banks keep the ART
   selection. The last two families are 119 and 120, not 110 and 111. */
	.text
	.global preview
	.macro route reg,other
	cmp 100,\reg
	blt \other
	cmp 109,\reg
	ble 1f
	cmp 119,\reg
	blt \other
	cmp 120,\reg
	bgt \other
1:	mov 2,\reg
	.endm

preview:
	route d2,2f
2:	cmp 0,a3
	beq 3f
	movbu d2,(a3)
3:	jmp preview_return

	.org 48
display:
	mov 3,a1
	add a3,a1
	movbu (a1),d0
	route d0,2f
2:	jmp display_return

	.org 96
interval:
	movbu (3,a0),d0
	route d0,2f
2:	mov d3,(20,sp)
	jmp interval_return

	.org 144
balance:
	movbu (3,a3),d1
	route d1,2f
	movhu d1,(426,sp)
	clr d1
	bra 3f
2:	movhu d1,(426,sp)
	movbu (5,a3),d1
3:	jmp balance_return

	.org 192
colour:
	movbu (a0),d0
	route d0,2f
2:	add 91,a2
	movbu d0,(a2)
	jmp colour_return

	.org 240
capture:
	/* Work on the exposure's own copy, after the Custom mode lookup.
	   Use the original variant on the non-ART path. */
	mov d2,a0
	movbu d0,(18147,a0)
	movbu (17471,a0),d0
	route d0,2f
	movbu d0,(17471,a0)
	clr d0
	movbu d0,(18147,a0)
2:	movbu (18147,a0),d0
	jmp capture_return
