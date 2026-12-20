/* E068 6F3BA2B9 calls this selector; stock returns its pointer in a0. */
	.section .selector,"ax",@progbits
	.global _av_table
_av_table:
	add	-4,sp
	call	AV_TABLE,[],4
	mov	a0,d0
	add	4,sp
	rets
