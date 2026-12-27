/* E085: change the current shot and the ART branch of MOV's parameter
   block, never the user's stored settings. A byte of 128 means keep.
   Still: d2 = shot, d0 = Picture Mode. Resume with a0 = 0, a2 = mode
   address, as before. The shot takes signed halfwords for the first
   two values but a single byte for the noise filter. */
	.am33_2
	.text
	.global still,live
still:
	mov 0,a0
	mov 14947,a2
	add d2,a2
	movbu d0,(a2)
	extbu d0
	add -100,d0
	cmp 6,d0
	bcc end_still
	asl2 d0
	mov table,a1
	add d0,a1
	mov d2,a0
	movbu (a1),d0
	cmp 128,d0
	beq 1f
	extb d0
	movhu d0,(14918,a0)
1:	movbu (1,a1),d0
	cmp 128,d0
	beq 2f
	extb d0
	movhu d0,(14944,a0)
2:	movbu (2,a1),d0
	cmp 128,d0
	beq 3f
	movbu d0,(14936,a0)
3:	mov 0,a0
end_still:
	jmp shot_return
	.balign 4
/* Live: a2 = parameter block. All three fields are bytes. The ART branch
   flattens Picture Mode to Natural (2) immediately after this point,
   so use the same Picture Mode getter that chose the branch. */
live:
	movbu d0,(80,a2)
	mov 0x9481,d0
	mov 0,a0
	clr d1
	call getter,[d2,d3],12
	extbu d0
	add -100,d0
	cmp 6,d0
	bcc end_live
	asl2 d0
	mov table,a1
	add d0,a1
	movbu (a1),d0
	cmp 128,d0
	beq 1f
	movbu d0,(76,a2)
1:	movbu (1,a1),d0
	cmp 128,d0
	beq 2f
	movbu d0,(80,a2)
2:	movbu (2,a1),d0
	cmp 128,d0
	beq end_live
	movbu d0,(81,a2)
end_live:
	mov 83,a0
	add a2,a0
	jmp live_return
