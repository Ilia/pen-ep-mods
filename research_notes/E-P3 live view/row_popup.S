	.am33_2
	.text
	.global show, _value
	/* The show routine has already initialised the full model and
	   saved both pointers. Keep its locals out of the C call frame. */
show:
	mov (8,sp),d0
	clr d1
	add -12,sp
	call _redraw,[],0
	add 12,sp
	mov (8,sp),a0
	mov (12,sp),a1
	call context,[],4
	jmp after_show

up:
	mov -1,d1
	bra move_pick
down:
	mov 1,d1
move_pick:
	mov a0,a2
	mov a0,d0
	mov d1,d2
	call _redraw,[],0
	mov a2,a0
	cmp 0,d0
	bne changed
	cmp 0,d2
	blt original_up
	jmp stock_down
original_up:
	jmp stock_up
changed:
	mov a0,a1
	mov 168,d2
	add a1,d2
	jmp notify

save:
	add -16,sp
	mov a0,(12,sp)
	mov a0,d0
	call _selection,[],0
	mov (12,sp),a0
	add 16,sp
	cmp 0,d0
	bne custom
	jmp stock_save
custom:
	cmp -1,d0
	beq done
	mov d0,d1
	lsr 16,d0
	exthu d1
	call gui_set,[d2,d3,a2],32
done:
	ret [],4
_value:
	add -12,sp
	call info_get,[d2,d3],16
	ret [],12

	/* Each displaced short call has a different return address. */
	.org 0xd0,0xff
	call up,[d2,a2,a3],16
	jmp after_up
	.org 0xe0,0xff
	call down,[d2,a2,a3],16
	jmp after_down
	.org 0xf0,0xff
	call save,[],4
	jmp after_save
