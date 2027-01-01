/* E068 queue send and item-4 step thunks for the aperture probes. */
	.text
	.global _av_wake
_av_wake:
	add	-4,sp
	mov	d1,a0
	call	AV_SEND,[d2],8
	add	4,sp
	rets

	.global _av_step
_av_step:
	add	-8,sp
	cmp	1,d0
	bne	1f
	mov	4,d0
	call	AV_NEXT,[d2,d3,a2,a3],92
	bra	2f
1:	mov	4,d0
	call	AV_PREV,[d2,d3,a2,a3],92
2:	mov	d0,(4,sp)
	mov	4,d0
	call	AV_CHANGED,[d2,d3],16
	mov	(4,sp),d0
	add	8,sp
	rets
