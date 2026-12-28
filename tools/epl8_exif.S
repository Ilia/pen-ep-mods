/* The stock loop has copied the first 2644 bytes to output + [sp+20].
   Only touch the copy. The original context can serve another output. */
	.text
	.ifdef ART14
	.global photo
photo:
	.else
	.global entry
entry:
	.endif
	mov (12,sp),d0
	mov (20,sp),d1
	mov a3,a0
	add d1,a0
	add 1448,a0
	mov a0,d1
	add -12,sp
	call _describe,[],0
	add 12,sp
	mov (12,sp),a0
	mov (16,sp),d0
	add 2648,a0
	.ifdef ART14
	jmp photo_resume
	.else
	jmp resume
	.endif
