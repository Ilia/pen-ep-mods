/* E068: main shooting UI record for 04020060. Always tail-chain the
 * original handler, which opens a word then loads 34 into d0. */
	.section .avhook,"a",@progbits
	.long	_av_event
	.text
	.global _av_event
_av_event:
	add	-4,sp
	call	_av_apply,[],0
	add	4,sp
	jmp	AV_STOCK
