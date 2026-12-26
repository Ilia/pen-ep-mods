	.text
	.global entry
entry:
	/* Normal shooting HUD just read Picture Mode (setting 111). */
	mov (28,sp),d0
	mov d0,(_pending)
	mov (20,sp),d0
	mov a3,a1
	mov d0,(4,sp)
	jmp resume_mode

	.org 0x40,0xff
	/* Preserve volatile registers across the extra GCC call. */
	add -32,sp
	mov d0,(12,sp)
	mov d1,(16,sp)
	mov a0,(20,sp)
	mov a1,(24,sp)
	mov mdr,d1
	mov d1,(28,sp)
	call _present,[],0
	mov (28,sp),d1
	mov d1,mdr
	mov (12,sp),d0
	mov (16,sp),d1
	mov (20,sp),a0
	mov (24,sp),a1
	add 32,sp
	mov d0,(0x9c00004c)
	jmp resume_plane

	.ifdef sample
	.org 0x80,0xff
	mov d0,(sample)
	mov d0,a3
	movbu (12,sp),d0
	jmp resume_start
	.org 0xa0,0xff
	mov d0,(sample)
	mov d0,d3
	call get_source,[],0
	jmp resume_tick
	.endif
