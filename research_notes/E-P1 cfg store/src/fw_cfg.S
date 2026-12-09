/* The two stock settings-array functions as C-callable thunks (stage 0's convention, research_notes/E-P1 2.6 stage 0/
 * README.md "Calling stock"): the caller owns a free word at (0,sp), so the thunk opens one before the stock call,
 * calls with the register list and frame of the stock callers and closes it. The tag is fixed here: this store can
 * only ever touch tag 0x85D4. FW_PRM_GET / FW_PRM_SET are defined by the link script. */
	.set	CFG_TAG, 0x85D4

/* unsigned fw_cfg_rd(unsigned idx): stock getter 0x6F1C0401 (d0 tag, d1 index, a0 0) -> d0; stock callers use [d2,d3],12. V */
	.section .text.fw_cfg_rd,"ax",@progbits
	.global	_fw_cfg_rd
_fw_cfg_rd:
	add	-4,sp
	mov	d0,d1
	mov	CFG_TAG,d0
	mov	0,a0
	call	FW_PRM_GET,[d2,d3],12
	add	4,sp
	rets

/* void fw_cfg_wr(unsigned idx, unsigned val): stock setter 0x6F1C044E (d0 tag, d1 index, a0 0, a1 value); [d2,d3,a2],16. V */
	.section .text.fw_cfg_wr,"ax",@progbits
	.global	_fw_cfg_wr
_fw_cfg_wr:
	add	-4,sp
	mov	d1,a1
	mov	d0,d1
	mov	CFG_TAG,d0
	mov	0,a0
	call	FW_PRM_SET,[d2,d3,a2],16
	add	4,sp
	rets
