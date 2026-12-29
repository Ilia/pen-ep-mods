/* E085 1.6 Live Control. The stock renderer has five slots (items
   2..6). Rebuild those five rows from a read-only nine-row table. */
	.text
	.globl lookup
/* d0: item or aspect code; d1: 1 means code. Only code lookups
   initialise the five visible slots. Retain a1 (requested field). */
lookup:
	cmp 1,d1
	bne original
	add -16,sp
	mov d0,(4,sp)
	mov a1,(8,sp)
	mov mdr,d1
	mov d1,(12,sp)
	mov source,a0
	clr d2
find:
	movhu (2,a0),d1
	cmp d0,d1
	beq enter
	add 14,a0
	inc d2
	cmp 9,d2
	bne find
	clr d2
enter:
	mov d2,d0
	call select,[d2,d3,a2],12
	mov (12,sp),d0
	mov d0,mdr
	mov (8,sp),a1
	mov (4,sp),d0
	mov 1,d1
	add 16,sp
original:
	mov d0,a2
	clr d0
	exthu d1
	cmp d0,d1
	jmp LOOKUP_BACK

	.org 0x70
primary:
	mov (20,sp),a3
	add 9,a3
	movbu (a3),d0
	add -4,sp
	call slide,[d2,d3,a2],12
	add 4,sp
	movbu d0,(a3)
	jmp PRIMARY_BACK
	.org 0x90
secondary:
	mov (16,sp),a3
	add 9,a3
	movbu (a3),d0
	add -4,sp
	call slide,[d2,d3,a2],12
	add 4,sp
	movbu d0,(a3)
	jmp SECONDARY_BACK
slide:
	/* The stock handler has already stepped modulo five. A wrap
	   out of the first or last window must wrap the entire list. */
	movbu (window+70),d1
	cmp 4,d0
	bne left
	cmp 0,d1
	bne normal
	mov 8,d0
	bra select
left:
	cmp 0,d0
	bne normal
	cmp 4,d1
	beq select
normal:
	add d1,d0
select:
	/* Window origin = clamp(index - 2, 0, 4). Return a local index. */
	cmp 8,d0
	bls valid
	clr d0
valid:
	mov d0,d3
	cmp 2,d0
	bgt move
	clr d0
	bra ready
move:
	add -2,d0
	cmp 4,d0
	ble ready
	mov 4,d0
ready:
	movbu d0,(window+70)
	sub d0,d3
	mov source,a0
	cmp 0,d0
	beq copy
seek:
	add 14,a0
	add -1,d0
	bne seek
copy:
	mov window,a2
	mov 2,d2
row:
	movhu d2,(a2)
	add 2,a2
	add 2,a0
	mov 6,d0
cell:
	movhu (a0),d1
	movhu d1,(a2)
	add 2,a0
	add 2,a2
	add -1,d0
	bne cell
	inc d2
	cmp 7,d2
	bne row
	mov d3,d0
	ret [d2,d3,a2],12
	.org 0x140
getter:
	/* Only these Live Control callers and Image Aspect understand
	   the extended values. ALIAS retains the menu row text check. */
	mov (12,sp),a0
	cmp 0x6effbbe3,a0
	beq real
	cmp 0x6f0ac53e,a0
	beq real
	cmp 0x6f0ac558,a0
	beq real
	cmp 0x6f0ac57d,a0
	beq real
	cmp 0x6f0b0c95,a0
	beq real
	cmp 0x6f0b0c75,a0
	beq real
	cmp 0x6f0b8db4,a0
	beq real
	cmp 0x6f0ae0d6,a0
	beq real
	cmp 0x6f0f19a7,a0
	beq real
#ifdef SCP
	/* All four Super Control Panel layouts pass the result to
	   the aspect bitmap lookup with field 2 (the grid icon). */
	cmp 0x6f098ca8,a0
	beq real
	cmp 0x6f0993cd,a0
	beq real
	cmp 0x6f099a9e,a0
	beq real
	jmp last_grid
#else
	jmp ALIAS
#endif
real:
	ret [d2,a2],12

	.org 0x1b0
/* Shooting display uses item numbers, not aspect codes. Pass extra
   codes 5..8 to the display task as 7..10, leaving 0..6 to stock. */
shooting:
	mov (4,sp),d0
	cmp 1,d0
	bne check
	jmp NATIVE_43
check:
	cmp 5,d0
	blt native
	cmp 8,d0
	bgt native
	add 2,d0
	jmp SAVE_ITEM
native:
	jmp NATIVE_CODE
#ifdef SCP
last_grid:
	cmp 0x6f09a02c,a0
	beq real
	jmp ALIAS
#endif

	.org 0x1e0
icon:
	cmp 2,d0
	beq first
	cmp 7,d0
	blt stock
	cmp 10,d0
	bgt stock
	mov d0,d2
	add -2,d2
first:
	jmp SHOW_ITEM
stock:
	cmp 4,d0
	jmp NATIVE_ITEM
