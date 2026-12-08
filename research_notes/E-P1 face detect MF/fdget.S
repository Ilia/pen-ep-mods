/* fdget: FACE DETECT value for the face start / draw predicate, 0 while the focus mode is MF (issue #120, e-p1-v26-fdmf).
 *
 * Linked at 0x6F32E3D0 (25 B). Entered by `call fdget,[d2,d3],12` from four sites that stock sends to the settings getter
 * 0x6F1C0401 with d0 = 0x9111 (FACE DETECT), a0 = 0, d1 = 0 (the site's own `mov 37137,d0 / mov 0,a0 / clr d1` is kept).
 * The frame is the getter's own, so `jmp getter` is a tail call: the getter's `ret [d2,d3],12` returns to the site.
 *   focus mode copy 0x601F79A5 (TakeFcs +1 = prm 0xC021: 0 S-AF, 1 MF, 2 C-AF; S-AF+MF is 0 here) == 1 -> d0 = 0, getter not called
 *   anything else                                                                                  -> stock getter, same arguments
 * d0 is the only register it changes before the tail call. The stored FACE DETECT value (prm 0x9111) is never written. */
	.text
	.global	fdget
fdget:
	movbu	(0x601f79a5),d0
	cmp	1,d0
	beq	1f
	mov	37137,d0
	jmp	getter
1:	clr	d0
	ret	[d2,d3],12
