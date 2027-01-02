/* E108 1.8. Keep the controller on its native White or Black paths.
   570 holds six pairs of White/Black or Red/Yellow. Only Black uses
   the reverse curve and negative blend. */
	.text
	.global button, assist, live, curve, colour, label, cadence, panel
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
4:	jmp base_check

/* RGB upload is already pending. Only substitute for the live line
   job when its Y upload is pending too. The sole caller (0x7e211252)
   saves the job at sp+4 before allocating this 32-byte frame. */
colour:
	cmp 0x9c000000,d2
	bne stock
	mov (1452,a2),a1
	cmp 0x7e4500c0,a1
	bne stock
	mov (628,a2),d0
	cmp 0x30000102,d0
	bne stock
	mov (704,a2),d0
	cmp 0x808001,d0
	bne stock
	movbu (0xa087abba),d0
	cmp 1,d0
	bne stock
	movbu (0x605e8a20),d0
	cmp 188,d0
	bne stock
	mov (36,sp),a0
	movbu (194,a0),d0
	cmp 18,d0
	bne stock
	mov (0x605e919c),d1
	cmp 0,d1
	beq stock
	mov (a0),d0
	cmp d0,d1
	bne stock
	movbu (0x6042e4cd),d0
	add -3,d0
	cmp 9,d0
	bhi stock
	btst 2,d0
	beq tint
stock:
	mov (8,sp),d0
	mov 1496,a1
	jmp copy_rgb

/* Move the selected mask ramp into RGB. A straight Y table avoids
   applying the threshold twice. Do not change cached parameters. */
tint:
	cmp 4,d0
	blt 1f
	cmp 8,d0
	bge 2f
	add low_delta,a1
	bra 1f
2:	add high_delta,a1
1:	mov d2,a0
	add 0x5c00,a0
	mov 256,d1
	btst 1,d0
	bne yellow
red:
	.irp i,0,1,2,3,4,5,6,7
	movhu (2*\i,a1),d0
	mov d0,(4*\i,a0)
	.endr
	add 16,a1
	add 32,a0
	add -8,d1
	bne red
	bra enable
yellow:
	.irp i,0,1,2,3,4,5,6,7
	movhu (2*\i,a1),d0
	mov d0,d3
	asl 10,d3
	or d3,d0
	mov d0,(4*\i,a0)
	.endr
	add 16,a1
	add 32,a0
	add -8,d1
	bne yellow
enable:
	/* Override the neutral chroma setting and enable RGB gamma,
	   as in the native RGB table writer at 0x7e231a69. */
	mov d2,a0
	clr d0
	mov d0,(0xc84,a0)
	mov 0x30001102,d0
	mov d0,(0xc38,a0)
	call rgb_done,[],0
	mov d2,a0
	add 0x5400,a0
	mov 0x7e4482c0,a1
	jmp copy_y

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

/* White, Red and Yellow all use the positive blend. Black needs
   the native bright base and reversed mask. */
	.macro positive fallback
	movbu (0x605e8a20),d0
	cmp 188,d0
	bne \fallback
	movbu (0x6042e4cd),d0
	add -1,d0
	cmp 11,d0
	bhi \fallback
	and 3,d0
	cmp 1,d0
	beq \fallback
	.endm

/* Replace only the darkening curve for the live base input. The
   native Y loop overwrites d0 and d1 before reading either. */
base_check:
	cmp 0x7e44f8c0,a1
	bne base_done
	cmp 0x9c000000,d2
	bne base_done
	positive base_done
	mov (36,sp),a1
	movbu (194,a1),d0
	cmp 18,d0
	bne base_stock
	mov (0xa087d1b0),d1
	cmp 0,d1
	beq base_stock
	mov (a1),d0
	cmp d0,d1
	bne base_stock
	mov 0x7e4482c0,a1
	bra base_done
base_stock:
	mov (1452,a2),a1
base_done:
	jmp copy_y

/* Keep the ordinary live rate when peaking alone would raise it
   from 15 to 85. Rejoin before the native timing adjustments. */
cadence:
	extbu d0
	cmp 1,d0
	bne rate_return
	cmp 15,d2
	bne limit
	movbu (0xa087d195),d0
	cmp 188,d0
	bne limit
	positive limit
	bra rate_return
limit:
	mov 85,d2
rate_return:
	jmp rate_done

/* Copy eight entries per iteration on the two live conversions.
   Keep the width, order and address of every register write. A3 is
   saved by the native caller and reloaded before its next use. */
	.macro live_copy fallback
	cmp 0x9c000000,d2
	bne \fallback
	movbu (0x605e8a20),d1
	cmp 188,d1
	bne \fallback
	mov (36,sp),a3
	movbu (194,a3),d1
	cmp 18,d1
	bne \fallback
	.endm

copy_rgb:
	live_copy slow_rgb
	add a2,a1
	mov d2,a0
	add 0x5c00,a0
	clr d3
1:	.irp i,0,1,2,3,4,5,6,7
	mov (4*\i,a1),d0
	mov d0,(4*\i,a0)
	.endr
	add 32,a1
	add 32,a0
	add 8,d3
	cmp 256,d3
	blt 1b
	jmp rgb_exit
slow_rgb:
	jmp native_rgb

copy_y:
	live_copy slow_y
	clr d1
1:	.irp i,0,1,2,3,4,5,6,7
	movhu (2*\i,a1),d0
	mov d0,(4*\i,a0)
	.endr
	add 16,a1
	add 32,a0
	add 8,d1
	cmp 256,d1
	blt 1b
	jmp y_exit
slow_y:
	jmp upload

/* Action 26 is shared. A2 still points to the dispatcher's selected
   list. Keep the native call even on OK when peaking is already off. */
panel:
	cmp 0x7ec43de4,a2
	bne cancel
	movbu (0x605e95c2),d1
	cmp 1,d1
	beq keep
cancel:
	call disable,[],4
keep:
	jmp panel_done
