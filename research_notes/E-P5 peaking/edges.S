/* E108 1.8. Keep the controller on its native White or Black paths.
   570 holds six pairs of White/Black or Red/Yellow. Only Black uses
   the reverse curve and negative blend. */
	.text
	.global button, assist, live, curve, colour, label
	.macro select white,black
	cmp 1,d0
	blt \black
	cmp 12,d0
	bgt \black
	and 3,d0
	cmp 2,d0
	beq \black
	bra \white
	.endm

button:
	select 1f,2f
1:	mov 0x7ec47ca8,a0
	jmp button_white
2:	jmp button_black

assist:
	select 1f,2f
1:	mov 2,a2
	jmp assist_done
2:	mov 1,a2
	jmp assist_done

/* Live view reads E341 again, independently of the activation request. */
live:
	extbu d0
	select 1f,2f
1:	mov 201,d0
	jmp effect
2:	mov 202,d0
	jmp effect

/* Select at upload, after the native curve cache. The two table
   addresses are unique to pass 12. Never change the cached pointer. */
curve:
	mov (1452,a2),a1
	add 0x5400,a0
	cmp 0x7e4500c0,a1
	beq 1f
	cmp 0x7e4502c0,a1
	bne 4f
1:	movbu (0x6042e4cd),d0
	cmp 5,d0
	blt 4f
	cmp 12,d0
	bgt 4f
	cmp 9,d0
	blt 2f
	add high_delta,a1
	bra 4f
2:	add low_delta,a1
4:	jmp upload

/* Test the second buffer as an edge mask. Only touch the
   observed 640x480 additive live job, before the blend submission.
   RGBX is a test hypothesis. Leave non-grey and fourth bytes alone. */
colour:
	movhu (a2),d0
	cmp 188,d0
	bne resume
	movbu (0x6042e4cd),d0
	add -3,d0
	cmp 9,d0
	bhi resume
	btst 2,d0
	bne resume
	mov (4,a3),a0
	cmp 0xb58a7f00,a0
	bne resume
	mov (a3),d1
	cmp 0xb5a31400,d1
	bne resume
	mov (8,a3),d1
	cmp 0xb5a31400,d1
	bne resume
	mov (12,a3),d1
	cmp 2,d1
	bne resume
	mov (16,a3),d1
	cmp 0,d1
	bne resume
	mov (20,a3),d1
	cmp 0x02800280,d1
	bne resume
	mov (24,a3),d1
	cmp 0x028001e0,d1
	bne resume
	mov (28,a3),d1
	cmp 0x01e00280,d1
	bne resume
	mov (32,a3),d1
	cmp 0x08000800,d1
	bne resume
	mov (36,a3),d1
	cmp 0x310,d1
	bne resume
	mov 0xff0000ff,d1
	btst 1,d0
	beq 1f
	mov 0xff00ffff,d1
1:	mov 0xb59d3f00,a1
pixel:
	movbu (a0),d0
	cmp 0,d0
	beq next
	movbu (1,a0),d2
	cmp d2,d0
	bne next
	movbu (2,a0),d2
	cmp d2,d0
	bne next
	mov (a0),d0
	and d1,d0
	mov d0,(a0)
next:
	inc4 a0
	cmp a1,a0
	bne pixel
	mov (a3),d2
resume:
	mov a3,a0
	mov 0x7e559295,d0
	jmp submit

/* Private IDs are used only by the ten added menu choices. */
label:
	cmp 0x1c000,d2
	blt original
	cmp 0x1c028,d2
	bge original
	mov labels-0x1c000,a0
original:
	mov (d2,a0),a0
	ret [d2],8
