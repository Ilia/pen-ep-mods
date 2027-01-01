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

/* Pass 13 submits asynchronously. Wait for the normal completion path,
   before it clears the line YC and live YC pointers. Do not interpret
   or write the four-byte intermediate used by the blend. */
colour:
	mov 32,a2
	add d3,a2
	mov (a3),d0
	cmp 0x80002,d0
	bne resume
	movhu (6,a3),d0
	cmp 188,d0
	bne resume
	mov d3,a1
	mov (12,a1),d0
	cmp 0x07ffffff,d0
	bne resume
	mov (36,a1),d0
	mov (0xa087d1b0),d1
	cmp d0,d1
	bne resume
	mov (a2),a0
	mov (a0),d1
	cmp d0,d1
	bne resume
	mov (8,a0),d1
	cmp d0,d1
	bne resume
	mov d0,a1
	mov (12,a0),d0
	mov (0x605e919c),d1
	cmp d0,d1
	bne resume
	mov 0x01e00280,d1
	mov (24,a0),d0
	cmp d1,d0
	bne resume
	mov (28,a0),d0
	cmp d1,d0
	bne resume
	mov (36,a0),d0
	cmp d1,d0
	bne resume
	mov (40,a0),d0
	cmp d1,d0
	beq buffers
resume:
	mov 32,a2
	add d3,a2
	movhu (a3),d0
	mov (a2),a0
	jmp cleanup
buffers:
	/* Include the 64-byte heap header in the non-overlap check.
	   Reject distances from -0x9603f to +0x9603f, inclusive. */
	mov (12,a0),d0
	mov a1,d1
	sub d0,d1
	add 0x9603f,d1
	cmp 0x12c07e,d1
	bls resume
	/* Check the line allocation, then the output. Bound the entire
	   span in the observed MOV pool before reading either header. */
allocation:
	mov d0,d1
	sub 0xb3118240,d1
	cmp 0x3031a80,d1
	bhi resume
	btst 63,d0
	bne resume
	mov d0,a2
	add -64,a2
	mov (a2),d1
	cmp 0x12345678,d1
	bne resume
	mov (24,a2),d1
	cmp d0,d1
	bne resume
	movhu (30,a2),d1
	cmp 2,d1
	blt resume
	movhu (32,a2),d1
	cmp 1,d1
	bne resume
	mov a1,d1
	cmp d1,d0
	beq tint
	mov a1,d0
	bra allocation
tint:
	movbu (0x6042e4cd),d0
	add -3,d0
	cmp 9,d0
	bhi resume
	btst 2,d0
	bne resume
	/* Y0 Cb Y1 Cr, from the stock RGB fill at 0x7e3baa9e. */
	mov 0xff4c544c,d1
	btst 1,d0
	beq 1f
	mov 0x94e100e1,d1
	/* Add 256 minus the curve onset to each isolated luma byte.
	   Either carry selects the pair, which shares its chroma. */
1:	mov 0x00e100e1,d2
	cmp 4,d0
	blt 2f
	mov 0x00d300d3,d2
	cmp 8,d0
	blt 2f
	mov 0x00ef00ef,d2
2:	mov (12,a0),a0
	mov a1,a2
	add 0x96000,a2
	jmp paint

/* Private IDs cover ten menu names and the two new help strings. */
label:
	cmp 0x1c000,d2
	blt original
	cmp 0x1c030,d2
	bge original
	mov labels-0x1c000,a0
original:
	mov (d2,a0),a0
	ret [d2],8

/* Tail routine. A 640-pixel row has exactly 40 groups. Keep every
   luma test and only write the pairs that meet the threshold. */
paint:
pair:
	.irp offset,0,4,8,12,16,20,24,28
	mov (\offset,a0),d0
	and 0x00ff00ff,d0
	add d2,d0
	btst 0x01000100,d0
	beq 1f
	mov d1,(\offset,a1)
1:
	.endr
	add 32,a0
	add 32,a1
	cmp a2,a1
	beq 2f
	jmp pair
2:
	mov a3,d2
	add 2,d2
	jmp resume
