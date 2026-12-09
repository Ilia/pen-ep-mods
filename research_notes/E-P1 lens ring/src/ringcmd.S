/* E-P1 2.7 ringprobe2: the stock lens-command sender as a C-callable thunk (conventions as in stage 0's fw.S: the caller owns a free
 * word at (0,sp) for the return address, so a function that calls opens one first).
 *
 * 0x6F23D886 (V): a0 -> packet {u16 cmd at +0, u8 direction at +2}; cmd 256 = ring on (lens command 0x60 sub 1), 257 = off (sub 2),
 * 259 = update (sub 3), else error 10017. Queues a type-17 message and blocks on the reply (timeout -1); returns the reply's u16
 * in d0 (0 = ok). take_focus_manual (0x6F20ED53) builds the packet at (20,sp) of its own frame and calls it
 * `call 0x6F23D886,[a2],52` (0x6F20EDBC, 0x6F20EE1E, 0x6F20EE7C, 0x6F20EF13); this thunk does the same.
 * C: unsigned ring_cmd(unsigned cmd, unsigned dir) */
	.section .text.ring_cmd,"ax",@progbits
	.global	_ring_cmd
_ring_cmd:
	add	-8,sp                  /* (0,sp) the return slot of the call, (4..6,sp) the packet */
	movhu	d0,(4,sp)
	movbu	d1,(6,sp)
	mov	sp,a0
	add	4,a0
	call	FW_LENS_CMD,[a2],52
	add	8,sp
	rets
