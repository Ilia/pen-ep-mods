	.set	SD39, 1866955860
	.set	FN_N, 2
	.text
# rc4 experiment: class-5 pre-draw 0x6F3C9687 (element 321 fade-in, called from 0x6F3B8604 with call [d2,a2],16)
# is skipped while screen 39's descriptor is the one-row Fn menu (state count word == 2; stock count is 13).
SK:	mov	(SD39),d0
	cmp	FN_N,d0
	bne	real
	ret	[d2,a2],16
real:	jmp	PREDRAW
