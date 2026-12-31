/* The original IMGSHARE existence test is on the file task after
   mount. Keep its frame and path; execute it even if no slot loads. */
	.text
	.global startup, menu, _read_lut, claim, finish, publish
startup:
	add -16,sp
	mov a0,(12,sp)
	mov claim,a0
	call locked,[d2,a2],12
	cmp 0,a0
	beq resume
	call _stage,[],0
	mov finish,a0
	call locked,[d2,a2],12
resume:
	mov (12,sp),a0
	add 16,sp
	jmp exists

/* Slots 0..26 of the uncached 16 KiB pool use bits 0..26.
   Reserve the last slot only with at least eight other slots free.
   The upper five bits belong to this boot: 1 busy, 2 ready, 3 skipped.
   Only the short transitions run inside the allocator lock. */
claim:
	mov (pool),d0
	btst 0xf8000000,d0
	bne unavailable
	btst 0x04000000,d0
	bne skip
	mov d0,a0
	mov d0,d1
	not d1
	and 0x03ffffff,d1
	.rept 7
	mov d1,d0
	add -1,d1
	and d0,d1
	.endr
	mov a0,d0
	cmp 0,d1
	beq skip
	or 0x0c000000,d0
	mov d0,(pool)
	mov sd_recipes,a0
	ret [],0
skip:
	or 0x18000000,d0
	mov d0,(pool)
unavailable:
	mov 0,a0
	ret [],0
finish:
	mov (pool),d0
	mov d0,d1
	and 0xfc000000,d1
	cmp 0x0c000000,d1
	bne unavailable
	movbu (_loaded),d1
	and 0x03ffffff,d0
	cmp 0,d1
	beq skip
	or 0x14000000,d0
publish:
	mov d0,(pool)
	ret [],0

/* GCC passes (path, buffer) in d0,d1. Unlike E126 the file task
   uses [a2,a3],28 for fopen and [d2,d3,a2,a3],40 for fread. */
_read_lut:
	movm [d2,d3,a2,a3],(sp)
	add -12,sp
	mov d1,a2
	mov d0,a0
	clr d2
	mov mode,a1
	call fw_open,[a2,a3],28
	mov a0,a3
	cmp 0,a3
	beq done
	mov (308,a3),d0
	cmp 0,d0
	bne close
	mov (268,a3),d3
	cmp 528,d3
	bcs close
	cmp 1024,d3
	bhi close
	mov (312,a3),d0
	btst 16,d0
	bne close
	mov a2,a0
	mov a3,a1
	mov 1,d0
	mov d3,d1
	call fw_read,[d2,d3,a2,a3],40
	cmp d3,d0
	bne close
	mov (308,a3),d1
	cmp d3,d1
	bne close
	mov (268,a3),d1
	cmp d3,d1
	bne close
	mov d3,d2
close:
	mov a3,a0
	call fw_close,[a2],16
	cmp 0,d0
	beq done
	clr d2
done:
	mov d2,d0
	ret [d2,d3,a2,a3],28
mode:
	.asciz "r"

/* English only. Match an original directory offset before consulting
   the corresponding name. Other languages and unnamed files use ROM. */
menu:
	cmp 0xbff44784,a0
	bne original
	add d2,a0
	mov (pool),d2
	and 0xfc000000,d2
	cmp 0x14000000,d2
	bne stock
	mov names,d2
	add -4,sp
	mov a1,(sp)
next:
	mov d2,a1
	mov (a1),d2
	cmp a0,d2
	beq found
	mov a1,d2
	add 12,d2
	cmp end_names,d2
	bne next
	bra keep
found:
	mov (8,a1),a0
	movhu (a0),d2
	cmp 0,d2
	beq unnamed
	mov (4,a1),a0
	mov (sp),a1
	add 4,sp
	ret [d2],8
unnamed:
	mov (a1),a0
keep:
	mov (sp),a1
	add 4,sp
	bra stock
original:
	mov (d2,a0),a0
	ret [d2],8
stock:
	mov (a0),a0
	ret [d2],8
	.balign 4
names:
	.macro pair i,plain,icon
	.long 0xbff44784+4*\plain, _labels+44*\i+12, _labels+44*\i+12
	.long 0xbff44784+4*\icon, _labels+44*\i, _labels+44*\i+12
	.endm
	pair 0,67,597
	pair 1,68,598
	pair 2,66,599
	pair 3,65,600
	pair 4,64,601
	pair 5,69,602
	pair 6,61,603
	pair 7,60,582
	pair 8,63,650
	pair 9,62,583
	pair 10,1452,1453
	pair 11,1717,1718
end_names:
