/* Stock E-P1 1.4 functions as C-callable thunks (research_notes/E-P1 2.6 stage 0/README.md, "Calling stock").
 *
 * CALL stores the return address at (0,sp) WITHOUT moving sp (and in MDR), then pushes the saved registers below it and
 * takes the frame; `rets` jumps to (0,sp). So the caller owns a free word at (0,sp), and a function that calls
 * anything itself must open a new one first (a nested call otherwise overwrites its own return address: the first
 * version of these thunks looped in the simulator). GCC code is entered with `call f,[],0` and leaves with `rets`.
 * A stock function is entered with `call F,[regs],N` by its caller, which saves exactly `regs` and reserves N bytes
 * (the registers included), and leaves with the matching `ret [regs],N`. So each thunk opens a word, makes the stock
 * call with that function's own register list and frame (the ones its stock callers use), closes the word and
 * returns to C. GCC passes only the first two arguments in d0/d1 (the rest go on the stack), so a thunk takes at
 * most two and sets the stock function's other registers. Result d0. The FW_* addresses are defined in s0.ld.
 * Labels: V = bytes and callers read (research_notes/E-P1 focus peaking/overlay.md).
 */
/* clear: C (d0 buffer id, d1 palette index) -> stock draw 0x6F52F2C5 with 0 boxes (d0 id, d1 count, a0 boxes, a1 colour),
   which clears the whole 320x240 buffer first. V */
	.section .text.fw_plane_clear,"ax",@progbits
	.global	_fw_plane_clear
_fw_plane_clear:
	add	-4,sp
	mov	d1,a1
	clr	d1
	mov	0,a0
	call	FW_PLANE_DRAW,[d2,d3,a2,a3],68
	add	4,sp
	rets

/* show 0x6F520F17: (d0 kind: 2 show, 4 hide+restore; d1 buffer id). Does nothing unless the gate passes. V */
	.section .text.fw_plane_show,"ax",@progbits
	.global	_fw_plane_show
_fw_plane_show:
	add	-4,sp
	call	FW_PLANE_SHOW,[d2,d3,a2],16
	add	4,sp
	rets

/* gate 0x6F5220CB: () -> 0 when the display task is in state 5/6 and the display flag is set. V */
	.section .text.fw_plane_gate,"ax",@progbits
	.global	_fw_plane_gate
_fw_plane_gate:
	add	-4,sp
	call	FW_PLANE_GATE,[d2],8
	add	4,sp
	rets

/* display size index 0x6F5342AD: () -> 0 on the LCD. V */
	.section .text.fw_display_lcd,"ax",@progbits
	.global	_fw_display_lcd
_fw_display_lcd:
	add	-4,sp
	call	FW_DISPLAY_LCD,[],0
	add	4,sp
	rets

/* settings getter 0x6F1C0401: C (d0 parameter) -> stock (d0 parameter, a0 0, d1 index 0) -> value. V */
	.section .text.fw_get,"ax",@progbits
	.global	_fw_get
_fw_get:
	add	-4,sp
	clr	d1
	mov	0,a0
	call	FW_GET,[d2,d3],12
	add	4,sp
	rets

/* Raw info getter 0x6F34CA1E: C (d0 info id) -> value, frame [d2,d3],12. */
	.section .text.fw_info,"ax",@progbits
	.global	_fw_info
_fw_info:
	movm	[a2,a3],(sp)       /* save first: the stock call writes (0,sp) */
	add	-4,sp              /* then reserve its return slot above the save area */
	call	FW_INFO,[d2,d3],12
	add	4,sp
	movm	(sp),[a2,a3]
	rets
