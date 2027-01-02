/* Enter only from the effect 83 delay table. The original prologue
   saved d2/d3 and cleared d3. Keep d0 (movie quality) for stock. */
	.global standby
standby:
	mov (12,sp),d1
	cmp 0x6e89d1d4,d1
	bne original
	movhu (0x607147a8),d1
	cmp 0xf02,d1
	bne original
	movbu (0x60605de8),d1
	cmp 0,d1
	bne original
	/* The secondary table would force 470 ms even for zero delay. */
	jmp timer_return
original:
	jmp effect83
