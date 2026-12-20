/* E068 6F34A98C: d0 = event from (52,sp), 84-byte receiver frame.
 * Replay the displaced normalizer and resume at the optional filter. */
	.section .rxhook,"ax",@progbits
	jmp	av_rx

	.text
av_rx:
	cmp	0x04020060,d0
	bne	1f
	mov	(84,sp),d0
	call	_av_receive,[],0
	mov	(52,sp),d0
1:	call	AV_NORMALIZE,[d2],8
	jmp	AV_FILTER
