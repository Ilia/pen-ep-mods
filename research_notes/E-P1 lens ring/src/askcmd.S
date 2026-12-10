/* E-P1 2.7 ringprobe5: the stock pool / queue / reply-dispatch pieces the private-status ask needs (conventions as in ringcmd.S and stage 0's fw.S: the caller owns a free
 * word at (0,sp) for the return address, so a function that calls opens one first).
 *
 * ask_alloc  C: unsigned ask_alloc(unsigned size)   stock 0x6F1DBFF6 (d0 = size -> a0 = block), entered `call F,[d2,d3,a2],16` as 0x6F1CDC25 does
 * ask_enq    C: void ask_enq(unsigned msg)          stock 0x6F1CF2F8 (a0 = message), entered `call F,[],4` as 0x6F1CDC4F does
 * ask_cb     the message's callback, entered by the lens task with `calls (a1)`: a0 = message, d0 = status (stock 0x6F1CF3F6); C: ask_done(message, status) by a tail jump
 * .askhook   24 bytes at 0x6F1D8B91 in the stock reply dispatcher (0x6F1D89D3), which compared d0 (the mode) with 0x50 and 0x51 and called the stubs 0x6F1D2157 /
 *            0x6F1D215B (`clr d0; retf`) with d0 = the reply buffer (`mov (a2),d0`), then jumped to 0x6F1D8B81 (`movhu d0,(a3)`: the status). Now both modes call
 *            ask_reply(buffer, L) (C, d0 / d1; d3 = the lens request L, whose +20 is the received length) and go on to 0x6F1D8B81 with its return value 0; every other mode reaches 0x6F1D8BA9 (the default) as before. The
 *            old code at these 24 bytes is reached only by modes 0x50 / 0x51, which no stock E-P1 code sends (README 14.2). */
	.section .text.ask_alloc,"ax",@progbits
	.global	_ask_alloc
_ask_alloc:
	add	-4,sp
	call	FW_ASK_ALLOC,[d2,d3,a2],16
	mov	a0,d0
	add	4,sp
	rets

	.section .text.ask_enq,"ax",@progbits
	.global	_ask_enq
_ask_enq:
	add	-4,sp
	mov	d0,a0
	call	FW_ASK_ENQ,[],4
	add	4,sp
	rets

	.section .text.ask_cb,"ax",@progbits
	.global	_ask_cb
_ask_cb:
	mov	d0,d1
	mov	a0,d0
	jmp	_ask_done

	.section .askhook,"ax",@progbits
	.global	ask_hook
ask_hook:
	cmp	0x50,d0
	beq	1f
	cmp	0x51,d0
	bne	ASK_DEFAULT
1:	mov	d3,d1
	mov	(a2),d0
	call	_ask_reply,[],0
	jmp	ASK_DONE
	nop
	nop
