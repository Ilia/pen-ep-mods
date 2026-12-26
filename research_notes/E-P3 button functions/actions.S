/* E085 1.6. Install the application event callback, then chain the
   original constructor with the caller's return address in MDR. */
	.text
	.globl init
init:
	add -4,sp
	mov on_key,a0
	call SET_HOOK,[],0
	call ENABLE,[],0
	add 4,sp
	mov (sp),d0
	mov d0,mdr
	jmp STOCK_INIT

on_key:
	mov pair1,a0
	cmp 0x0201000b,d0
	beq release
	mov 72,d1
	cmp 0x0200000b,d0
	beq press
	mov pair2,a0
	cmp 0x0201120a,d0
	beq release
	mov 74,d1
	cmp 0x0200120a,d0
	beq press
out:	rets
release:
	/* Pair across GUI changes. The other button has its own flag. */
	movbu (a0),d1
	cmp 0,d1
	beq out
	clr d0
	movbu d0,(a0)
	cmp 1,d1
	bne out
	mov 0x02010004,d0
	rets
press:
	add -16,sp
	mov d0,(4,sp)
	mov a0,(8,sp)
	mov d1,(12,sp)
	movbu (0x607147a8),d0
	cmp 2,d0
	bne pass
	movbu (0x607147a9),d0
	cmp 3,d0
	beq ready
	cmp 4,d0
	beq ready
	cmp 9,d0
	bne pass
ready:
	movbu (0x605aed0d),d0
	cmp 0,d0
	bne pass
	movbu (0x60551932),d0
	cmp 0,d0
	bne pass
	/* The UI_IN service maps P, A, S, M to 1..4. It returns zero
	   before the first dial sample. Never infer a dial from the GUI. */
	call DIAL,[d2,d3,a2],16
	cmp 1,d0
	blt pass
	cmp 4,d0
	bgt pass
	mov (12,sp),d0
	call INFO_GET,[d2,d3],16
	exthu d0
	cmp 169,d0
	beq picture
	cmp 392,d0
	beq aspect
pass:	mov (4,sp),d0
	add 16,sp
	rets
picture:
	/* Set both Live Control cursor memories before posting OK. */
	mov 0x3162,d0
	clr d1
	mov 0,a0
	mov 169,a1
	call PRM_SET,[d2,d3,a2],16
	mov 0x92b2,d0
	clr d1
	mov 0,a0
	mov 169,a1
	call PRM_SET,[d2,d3,a2],16
	mov 1,d1
	mov 0x02000004,d0
	bra pair
aspect:
	/* Step the actual mode-controller list, including portrait.
	   The GUI getter aliases the extended codes on BODY 1.A. */
	mov 392,d0
	call INFO_GET,[d2,d3],16
	mov (0x6ea170a4),a0
	movhu (0x6ea170ac),d1
	cmp 9,d1
	bhi pass
	cmp 0,d1
	beq pass
	mov d1,a1
find:
	movbu (a0),d1
	add 1,a0
	cmp d0,d1
	beq found
	add -1,a1
	cmp 0,a1
	bne find
	bra pass
found:
	cmp 1,a1
	bne next
	mov (0x6ea170a4),a0
next:
	movbu (a0),d1
	mov 392,d0
	/* Use the same setter as Live Control. A raw INFO_SET write
	   disappears on the next mode-controller update. */
	call GUI_SET,[d2,d3,a2],32
#ifdef REFRESH_ASPECT
	/* Only the normal shooting display has the aspect column.
	   Use the stock item-44 update, keeping the other 31 bytes. */
	movbu (0x607147a9),d0
	cmp 3,d0
	bne hidden
	clr d0
	call REFRESH,[d2,a2],12
hidden:
#endif
	mov 2,d1
	clr d0
pair:	mov (8,sp),a0
	movbu d1,(a0)
	add 16,sp
	rets
pair1: .byte 0
pair2: .byte 0
