/* E108: the GUI maps direct mode 10 to Image Aspect even when the
   application requested Picture Mode. Use the active press and its
   resolved assignment. Leave ordinary Aspect and other modes alone. */
	.text
	.global row
row:
	cmp 10,d3
	bne store
	cmp 271,d0
	bne store
	mov (0x606e48b8),d1
	cmp 0x01000032,d1
	beq selection
	cmp 0x01000036,d1
	bne store
selection:
	mov (0x606e48b4),d1
	cmp 271,d1
	beq show
	cmp 111,d1
	bne store
	mov 111,d0
show:
	/* Ask the stock selector for an immediate first frame. */
	clr d1
	mov d1,(0x602c06b0)
store:
	movhu d0,(0x602c06ac)
	jmp resume_row
