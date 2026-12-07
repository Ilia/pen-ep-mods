
	.text
# IS blink mask, UI status wrapper 0x6F350C34 (hook: first 5 bytes -> jmp here).
# The stock call is moved here; d0 = status word (bit15 = damage/blink, bit14 = overheat).
#   IS (429, prm 0x3151) == 0                      -> clear bit15 (as before: no blink while OFF)
#   IS != 0 and stabiliser type 0x60191E2C == 0    -> not started this boot: set bit15 (blink) unless overheat (bit14) is set
# UI only: the shot path reads 0x6F1E60A8 directly.
S:	call	GETSTAT,[d2],8
	mov	d0,d2
	mov	12625,d0
	mov	0,a0
	clr	d1
	call	GETPRM,[d2,d3],12
	cmp	0,d0
	bne	on
	and	-32769,d2
	bra	fin
on:	movhu	(0x60191E2C),d0
	cmp	0,d0
	bne	fin
	mov	d2,d0
	and	0x4000,d0
	bne	fin
	or	0x8000,d2
fin:	mov	d2,d0
	jmp	BACK
