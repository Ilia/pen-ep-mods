/* E108 BODY 1.Y. Based on the 1.X routing at 9a2b828.
   A record is 512 bytes of Y and 64 bytes of colour.
   The mode tag travels in the last two bytes of the 112-byte preview
   context, or between the six effect bytes and variant in the shot. */
	.text
	.global exposure, live_tag, live_mode, display_mode, balance, weight
	.global y_curve, wheel, gains, matrix, cache, y_key, wheel_key, gain_key

	.macro film other
	cmp 100,d0
	blt \other
	cmp 109,d0
	ble 1f
	cmp 119,d0
	blt \other
	cmp 120,d0
	bgt \other
1:
	.endm

/* Only CPU 0 consults its allocator bitmap. Pass the selected source
   along with the mode to CPU 1 and the recording jobs. */
	.macro source
	add -8,sp
	mov a0,(sp)
	mov d1,(4,sp)
	mov (pool),d1
	and 0xfc000000,d1
	cmp 0x14000000,d1
	bne 8f
	mov d0,a0
	movbu (enabled,a0),d1
	cmp 0,d1
	beq 8f
	or 0xb600,d0
	bra 7f
8:	or 0xb500,d0
7:	mov (sp),a0
	mov (4,sp),d1
	add 8,sp
	.endm

	.macro mist fallback
	mov (pool),d0
	and 0xfc000000,d0
	cmp 0x14000000,d0
	bne 8f
	movbu (enabled+101),d0
	cmp 0,d0
	bne \fallback
8:
	.endm

exposure:
	mov d2,a0
	movbu d0,(18147,a0)
	movbu (18146,a0),d0
	cmp 0xb5,d0
	beq 5f
	cmp 0xb6,d0
	bne 4f
5:	clr d0
	movbu d0,(18145,a0)
	movbu d0,(18146,a0)
4:
	movbu (17471,a0),d0
	film 3f
	source
	movbu d0,(18145,a0)
	lsr 8,d0
	movbu d0,(18146,a0)
	movbu (17471,a0),d0
	cmp 101,d0
	bne 5f
	movbu (18146,a0),d0
	cmp 0xb5,d0
	beq 2f
5:	mov 2,d0
	movbu d0,(17471,a0)
2:	clr d0
	movbu d0,(18139,a0)
	movhu d0,(18140,a0)
	movhu d0,(18142,a0)
	movbu d0,(18144,a0)
	movbu d0,(18147,a0)
3:	movbu (18147,a0),d0
	jmp exposure_return

/* Only PRO-MIST requests the camera's two-input Soft Focus pass.
   Keep the 1.V timing, colour, variant and Add Effects guards. */
live_mode:
	cmp 101,d2
	bne 3f
	add -4,sp
	mov d0,(sp)
	mist 4f
	mov (sp),d0
	add 4,sp
	bra 1f
4:	mov (sp),d0
	add 4,sp
3:	jmp neutral_preview
1:	cmp 0,a3
	beq 2f
	movbu d2,(a3)
2:	jmp live_mode_return
display_mode:
	movbu (3,a3),d0
	cmp 101,d0
	bne 3f
	mist 3f
	mov 101,d0
	bra 1f
3:	jmp neutral_display
1:	mov 3,a1
	add a3,a1
	jmp display_mode_return
weight:
	mov (16,sp),a0
	movhu (a0),d0
	cmp 1,d0
	beq 1f
	cmp 2,d0
	bne 2f
1:	movhu (6,a0),d0
	cmp 69,d0
	bne 2f
	mov 218,d0
	jmp weight_return
2:	call stock_weight,[],0
	jmp weight_return

live_tag:
	mov (8,sp),a0
	clr d0
	movbu d0,(109,a0)
	movhu d0,(110,a0)
	movbu (0x605ea1e3),d0
	film 2f
	source
	movhu d0,(110,a0)
2:	clr d0
	jmp live_tag_return

/* Resolve one job, with no fallback from a still to a live setting.
   Only the MOV source and its second-core copy use the preview tag. */
lookup:
	mov (20,a0),d0
	btst 0x30000,d0
	bne none
	movbu (87,a0),d0
	/* A translated Natural job retains the shooting programme:
	   3=P, 4=A, 5=S, 6=M. The RAW preparation can still use 3. */
	cmp 3,d0
	blt none
	cmp 6,d0
	ble 1f
	cmp 69,d0
	bne none
1:	cmp 0x605e8c18,a0
	beq video
	cmp 0xa087ac8c,a0
	beq video
	mov (a0),a0
shot:
	cmp 0xb0000000,a0
	bcs none
	cmp 0xbffff000-18147,a0
	bcc none
	movbu (18146,a0),d0
	cmp 0xb5,d0
	beq 3f
	cmp 0xb6,d0
	bne none
	mov (pool),d0
	and 0xfc000000,d0
	cmp 0x14000000,d0
	bne none
	movbu (18145,a0),d0
	bra custom
3:
	movbu (18145,a0),d0
	bra builtin
video:
	movbu (111,a0),d0
	cmp 0xb5,d0
	beq 3f
	cmp 0xb6,d0
	bne none
	movbu (110,a0),d0
	bra custom
3:	movbu (110,a0),d0
builtin:
	mov recipes,a0
	bra index
custom:
	mov sd_recipes,a0
index:
	film none
	cmp 119,d0
	blt 2f
	add -9,d0
2:	add -100,d0
	asl 6,d0
	add d0,a0
	asl 3,d0
	add d0,a0
	retf [],0
none:
	mov 0,a0
	retf [],0

/* The inline sites are not call boundaries. Preserve the caller's
   return register, stack word and both scratch registers. */
	.macro save
	add -16,sp
	mov a0,(4,sp)
	mov d0,(8,sp)
	mov mdr,d0
	mov d0,(12,sp)
	.endm
	.macro restore
	mov (12,sp),d0
	mov d0,mdr
	mov (8,sp),d0
	mov (4,sp),a0
	add 16,sp
	.endm
	.macro find offset
	save
	mov (\offset+16,sp),a0
	call lookup,[],0
	.endm

/* The native WB routine scales and clamps both channels. Its three
   recording callers keep the exposure in a2 until entry. */
balance:
	mov a0,a3
	save
	cmp wb_live,d0
	beq 1f
	cmp wb_record,d0
	beq 2f
	cmp wb_raw,d0
	beq 2f
	cmp wb_still,d0
	bne 4f
2:	mov a2,a0
	call shot,[],0
	bra 3f
1:	movhu (10,a3),d0
	cmp 2,d0
	bne 4f
	movbu (0x605ea1e3),d0
	film 4f
	source
	btst 0x200,d0
	beq 5f
	extbu d0
	call custom,[],0
	bra 3f
5:	extbu d0
	call builtin,[],0
3:	cmp 0,a0
	beq 4f
	add 540,a0
	mov a0,(4,sp)
	restore
	jmp scale_wb
4:	restore
	mov 8,a1
	add a3,a1
	jmp balance_return

y_curve:
	call stock_y,[d2,d3],12
	cmp 0x7e4488c0,a0
	beq 1f
	cmp 0x7e448ac0,a0
	beq 1f
	cmp 0x7e44b6c0,a0
	bne 3f
1:	find 44
	cmp 0,a0
	beq 2f
	mov a0,(4,sp)
2:	restore
3:	jmp y_curve_return

wheel:
	find 4
	cmp 0,a0
	beq 1f
	mov a0,a3
	add 512,a3
	mov a3,a2
	add 12,a2
	restore
	jmp store_wheel
1:	restore
	movbu (16,sp),d3
	cmp 9,d3
	jmp wheel_return

gains:
	/* sp+16 in the caller holds the ISP context. */
	save
	cmp gain_caller,d0
	bne 1f
	mov (48,sp),a0
	call lookup,[],0
	cmp 0,a0
	beq 1f
	mov a0,a3
	add 536,a3
	restore
	jmp scale_gains
1:	restore
	mov 0x7e457612,a3
	jmp gains_return

matrix:
	/* Enter before the two bypass branches. Both target the original
	   cmp at 0x7e2304e9, which must remain executable. */
	mov 20,a0
	add a3,a0
	mov (a0),d1
	save
	mov a3,a0
	call lookup,[],0
	cmp 0,a0
	beq 1f
	mov a0,a1
	add 544,a1
	restore
	mov d3,a0
	jmp multiply
1:	restore
	jmp matrix_return

/* The stock cache knows only the translated mode. Reject a hit when
   entering a film and use the native invalid key on exit. */
cache:
	save
	mov d3,a0
	call lookup,[],0
	cmp 0,a0
	beq 1f
	mov 255,d0
	mov d0,(8,sp)
1:	restore
	movbu d0,(170,a3)
	mov d3,a0
	jmp cache_return

	.macro key offset,miss
	find \offset
	cmp 0,a0
	beq 1f
	restore
	jmp \miss
1:	restore
	.endm
y_key:
	key 44,y_miss
	movbu (70,sp),d0
	movbu (170,a0),d1
	jmp y_key_return
wheel_key:
	key 4,wheel_miss
	movbu (16,sp),d3
	movbu (170,a3),d0
	jmp wheel_key_return
gain_key:
	key 16,gain_miss
	movbu (30,sp),d3
	movbu (170,a2),d0
	jmp gain_key_return
