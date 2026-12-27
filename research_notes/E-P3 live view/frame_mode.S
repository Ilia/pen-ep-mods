/* E085 frame-task selection, immediately after the face predicate.
   Mode 1 follows face results. Mode 2 follows MOV events and sets up
   the same native buffers and palette without starting face detection. */
	.am33_2
	.text
	.global frame_mode
frame_mode:
	cmp 0,d0
	beq no_face
	mov (a2),d0
	jmp FACE_PATH
no_face:
	/* Keep the stock context exclusions, including shutdown and hold. */
	movhu (6,a2),d0
	cmp 0,d0
	bne off
	mov (a2),d0
	btst 0x8000,d0
	bne off
	mov (4,a3),d0
	btst 32,d0
	bne off
	mov 7040,d0
	call READ_INFO,[d2,d3],16
	cmp 0,d0
	bne video
	mov 7042,d0
	call READ_INFO,[d2,d3],16
	cmp 0,d0
	bne video
	mov 7045,d0
	call READ_INFO,[d2,d3],16
	cmp 0,d0
	bne video
	/* Meter and peaking need the layer only in manual focus. */
	mov 0xc021,d0
	clr d1
	mov 0,a0
	call GETTER,[d2,d3],12
	cmp 1,d0
	bne off
	mov 7041,d0
	call READ_INFO,[d2,d3],16
	cmp 0,d0
	bne video
	mov 7043,d0
	call READ_INFO,[d2,d3],16
	cmp 0,d0
	beq off
video:
	mov 2,d0
	jmp DONE
off:
	clr d0
	jmp DONE
