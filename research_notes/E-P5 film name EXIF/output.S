/* E108 1.8, after the 661-word copy. a2 is 2644 bytes beyond the
   first copied byte. Leave the source record, d2, d3 and a3 alone. */
	.text
	.global output
output:
	mov (12,sp),a0
	movbu (17471,a0),d0
	add -100,d0
	cmp 6,d0
	bcc finish
	mov 0x35,d1
	lsr d0,d1
	btst 1,d1
	beq variant_ok
	movbu (18147,a0),d1
	cmp 1,d1
	bne finish
variant_ok:
	asl2 d0
	mov effects,a1
	add d0,a1
	/* Both pairs start on half-word boundaries, not word boundaries. */
	movhu (3722,a0),d0
	movhu (a1),d1
	cmp d0,d1
	bne finish
	movhu (3724,a0),d0
	movhu (2,a1),d1
	cmp d0,d1
	bne finish
	movhu (17376,a0),d0
	cmp 2,d0
	bhi finish
	beq raw
	movhu (3554,a0),d0
	movhu (a1),d1
	cmp d0,d1
	bne finish
	movhu (3556,a0),d0
	movhu (2,a1),d1
	cmp d0,d1
	beq compare
	bra finish
raw:
	/* 0x7E3EFC7B clears the first pair for job type 3. */
	movhu (3554,a0),d0
	movhu (3556,a0),d1
	or d1,d0
	beq compare
finish:
	mov (12,sp),a0
	mov (16,sp),d0
	add 2648,a0
	jmp resume
compare:
	add -1196,a2
	/* Derive the name from the validated pair index, without
	   sampling the recorded mode a second time. */
	mov effects,a0
	mov a1,d0
	sub a0,d0
	asl 3,d0
	mov names,a0
	add d0,a0
	mov original,a1
check:
	movbu (a1),d0
	movbu (a2),d1
	cmp d0,d1
	bne finish
	inc a1
	inc a2
	cmp names,a1
	bne check
	mov a0,a1
	add -32,a2
	mov 32,d1
copy:
	movbu (a1),d0
	movbu d0,(a2)
	inc a1
	inc a2
	add -1,d1
	bne copy
	bra finish
	.balign 2
effects:
	.short 2,1280, 1,2304, 3,1280, 4,1280, 6,1280, 5,2304
original:
	.ascii "OLYMPUS DIGITAL CAMERA         \0"
names:
	.ascii "LEICA M                        \0"
	.ascii "PRO-MIST                       \0"
	.ascii "ORANGE & TEAL                  \0"
	.ascii "EVERYTHING                     \0"
	.ascii "TRI-X 400                      \0"
	.ascii "CINE 800                       \0"
