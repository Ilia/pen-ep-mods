/* #92 stage `cfgr`: the ALL RESET hook. Stock ALL RESET (0x6F38D4DC) calls 0x6F34D155 at 0x6F38D507 (`call ...,[],4`);
 * that call now enters here with the same register list and frame. Run cfg_reset, then continue into the stock
 * function exactly as if called: d0, d1, a0, a1 are preserved (it is not known whether 0x6F34D155 reads them), d2/d3/a2/a3
 * by the C ABI, and the frame is restored before the jump so the stock `ret [],4` returns to the original call site.
 * FW_RESET_STOCK is defined by the link script. */
	.section .text.cfg_reset_hook,"ax",@progbits
	.global	cfg_reset_hook
cfg_reset_hook:
	add	-20,sp                  /* (0,sp) free for the call, (4..16,sp) the four registers */
	mov	d0,(4,sp)
	mov	d1,(8,sp)
	mov	a0,(12,sp)
	mov	a1,(16,sp)
	call	_cfg_reset,[],0
	mov	(4,sp),d0
	mov	(8,sp),d1
	mov	(12,sp),a0
	mov	(16,sp),a1
	add	20,sp
	jmp	FW_RESET_STOCK
