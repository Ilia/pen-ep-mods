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
#ifdef DIRECT_PICTURE
	/* Only carry the shortcut through its key-up. A new physical
	   press (including OK, HALF and MENU) cancels a rejected request. */
	mov d0,d1
	and 0xffff0000,d1
	cmp 0x02000000,d1
	bne not_ok
	clr d1
	movbu d1,(pending)
not_ok:
#endif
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
#ifdef LIVE_CONTROLS
	/* Normal preview AE reports HSSC. Keep the half-press check. */
	cmp 4,d0
	beq check_shutter
#endif
	cmp 0,d0
	bne pass
check_shutter:
	movbu (0x60551932),d0
	cmp 0,d0
	bne pass
	/* The UI_IN service maps P, A, S, M to 1..4. */
	call DIAL,[d2,d3,a2],16
#ifdef LIVE_CONTROLS
	/* Before the first dial sample use the mode controller's active
	   exposure program (P..M = 3..6). A sampled dial always wins. */
	cmp 0,d0
	bne sampled
	mov 36,d0
	call INFO_GET,[d2,d3],16
	add -2,d0
sampled:
#endif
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
#ifdef DIRECT_PICTURE
	/* Let shooting handle the same two edges as OK. Do not overwrite
	   either cursor: both panels cache their selection after first use. */
	mov 1,d1
	movbu d1,(pending)
#else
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
#endif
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

#ifdef DIRECT_PICTURE
	/* GUI 4/1 event 0x9abf normally selects layout 0..6. Only the
	   shortcut posts 16, outside the 1..11 overrides in state 4/5. */
	.org 0x170
dispatch:
	cmp 16,a1
	beq choices
	jmp LAYOUT
choices:
	/* Same item 35 and selector 16 as OK on the Picture Mode tile
	   at 0x6f09c89a. Leave the grid record (51) alone. */
	add -48,sp
	mov sp,a0
	inc4 a0
	mov 35,d0
	mov 36,d1
	call GUI_READ,[],4
	mov 16,d0
	movbu d0,(5,sp)
	clr d0
	mov d0,(40,sp)
	mov sp,a0
	add 40,a0
	mov sp,a1
	inc4 a1
	call CHOICES,[d2,a2,a3],80
	mov sp,a0
	inc4 a0
	mov 35,d0
	mov 36,d1
	mov 1,a1
	call GUI_WRITE,[d2,a2],16
	mov 5,d0
	ret [],48
pending: .byte 0

	.org 0x1c0
route:
	movbu (pending),d0
	cmp 1,d0
	bne normal
	clr d0
	movbu d0,(pending)
	/* Same availability predicate as SCP OK at 0x6f09c82f.
	   If unavailable, keep the native layout choice. */
	call AVAILABLE,[],4
	mov (a0),a1
	mov 169,d0
	mov (a1),a1
	calls (a1)
	cmp 0,d0
	bne direct
normal:
	/* Displaced layout test at 0x6f06f42b. */
	mov (4,sp),d0
	cmp 5,d0
	beq standard
	jmp OTHER
standard:
	jmp LIVE
direct:
	mov 16,d2
	mov 1,d3
	jmp POST
#endif
