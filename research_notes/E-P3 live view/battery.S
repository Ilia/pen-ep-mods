/* Both channel-4 reads return an unsigned halfword. Publish it and a
   sequence number in one aligned store, then replay the displaced code.
   Use only the register the original instruction is about to overwrite. */
	.macro sample scratch
	mov (_adc),\scratch
	and 0xffff0000,\scratch
	add 0x10000,\scratch
	or d0,\scratch
	mov \scratch,(_adc)
	.endm

	.org 0x80,0xff
	sample d2
	movbu (8,sp),d2
	mov d0,a3
	jmp after_start

	.org 0xb0,0xff
	sample d3
	mov d0,d3
	call get_source,[],0
	jmp after_tick

	/* Never hide the stock low-battery warning. In the absence of a
	   reading, retain the native icon even with the percentage enabled. */
	.org 0xe0,0xff
	movbu (0x6055f46a),d0
	cmp 1,d0
	bls native
	movbu (_percent_visible),d0
	cmp 1,d0
	bne native
	clr d0
	ret [d2],8
native:
	clr d2
	call get_class,[],4
	jmp after_mark
