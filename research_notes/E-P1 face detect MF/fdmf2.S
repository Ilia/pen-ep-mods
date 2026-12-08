/* fdmf2 (issue #122, e-p1-v26-fdmf2): FACE DETECT is OFF while the focus mode is MF, and greyed.  Two stubs.
 *
 * "MF" = the stored AF mode (setting 36, prm 0xC021) is 1; S-AF and C-AF are 0 and 2; S-AF+MF is prm 0x8DE1 and leaves 0xC021 at 0, so it stays stock.
 * It is read live through the info getter 0x6F34CA1E(36), not from the TakeFcs copy 0x601F79A5, so the menu and Live Control change at the moment the mode changes.
 *
 * fdget2: replaces the target of 5 `call 0x6F1C0401,[d2,d3],12` (the 4 face-engine / exposure-packet reads of fdmf and the info getter's own
 *   call 0x6F34CEEE, through which the menu row, Live Control, the info icon and the face frame code read setting 362).
 *   d0 = prm, d1 = index, a0 = descriptor or 0.  prm != 0x9111: the stock getter, nothing touched.
 *   prm == 0x9111: if info(36) == 1 return 0 (the stored value is not touched), else the stock getter with the same d0 / d1 / a0.
 *   Entered by `call ...,[d2,d3],12`, so d2 and d3 are saved by the call and free; the getter's own `ret [d2,d3],12` returns to the site.
 * cnd16: the grey-rule condition number 16 of item 362 (function table 0x6F3E7780 slot 16, stock 0x6F35DB34: "setting 35 == 67"). Entered by
 *   `calls (a0)` from 0x6F35D789 / 0x6F35D84C; 1 = the item is greyed. Now also 1 when setting 36 (AF MODE) == 1; otherwise the stock function.
 *   Entered by `calls`, it makes a call itself, so it has the frame shape of every stock non-leaf function (`add -4,sp ... ret [],4`): a bare `rets`
 *   after a nested call does not return (found in the simulator). */
	.text
	.global	fdget2
fdget2:
	cmp	0x9111,d0
	bne	stock
	mov	d1,d3
	mov	a0,d2
	mov	36,d0
	call	info,[d2,d3],12
	cmp	1,d0
	beq	off
	mov	0x9111,d0
	mov	d3,d1
	mov	d2,a0
stock:	jmp	getter
off:	clr	d0
	ret	[d2,d3],12

	.global	cnd16
cnd16:
	add	-4,sp
	mov	36,d0
	call	info,[d2,d3],12
	cmp	1,d0
	beq	out
	mov	cond16,a0
	calls	(a0)
out:	ret	[],4
