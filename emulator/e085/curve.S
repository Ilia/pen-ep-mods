# E085 lab only. Read one 528-byte, curve-only LUT1 fixture from the
# virtual card. Scratch addresses belong to the emulator, not the camera.
	.text
	.globl probe
probe:
	movhu (0x6059c92c),d0
	cmp 1,d0
	bne done
	mov (0x30600),d0
	cmp 0,d0
	bne done
	call load,[d2,d3,a2,a3],20
done:
	clr d0
	mov d0,(8,sp)
	mov (0x60605e70),d0
	jmp LV_BACK
load:
	mov 1,d0
	mov d0,(0x30600)
	mov path,a0
	mov 0x6e9735b8,a1
	call OPEN_FILE,[],16
	cmp 0,a0
	beq end
	mov a0,a2
	mov a2,a1
	mov 0x31000,a0
	mov 1,d0
	mov 529,d1
	call READ_FILE,[],24
	mov d0,d2
	mov a2,a0
	call CLOSE_FILE,[],12
	cmp 0,d0
	bne end
	cmp 528,d2
	bne end
	mov (0x31000),d0
	cmp 0x3154554c,d0
	bne end
	movhu (0x31006),d0
	cmp 0,d0
	bne end
	mov 0x31010,a0
	mov 256,d1
	clr d2
check:
	movhu (a0),d0
	cmp 1023,d0
	bhi end
	cmp d2,d0
	bcs end
	mov d0,d2
	add 2,a0
	add -1,d1
	bne check
# ART2 is mode 69 (still) / 78 (live). Check the entire file before
# changing the first sample: a bad last sample must leave the slot intact.
	mov 0x31010,a0
	mov 0x6e948a64,a1
	mov 256,d1
copy:
	movhu (a0),d0
	movhu d0,(a1)
	add 2,a0
	add 2,a1
	add -1,d1
	bne copy
end:
	ret [d2,d3,a2,a3],20
path:	.asciz "C:\\LOOKS\\ART2.LUT"
