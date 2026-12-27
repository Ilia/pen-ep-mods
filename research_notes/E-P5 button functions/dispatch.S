/* E108 shooting press, after the native effective assignment lookup.
   a2 holds the event, a3 the original receiver. Leave every other
   combination to the stock classifier, including directional keys
   assigned to Image Aspect. */
	.text
	.global dispatch
dispatch:
	mov d0,d2
	cmp 111,d2
	beq check_key
	cmp 271,d2
	bne original
check_key:
	mov (a2),d1
	cmp 0x01000032,d1
	beq check_mode
	cmp 0x01000036,d1
	bne original
check_mode:
	call dial,[d2,d3,a2],16
	cmp 1,d0
	blt ignore
	cmp 4,d0
	bgt ignore
	/* Both physical switches are active low. */
	movbu (0x60523da0),d0
	and 2,d0
	beq ignore
	movbu (0x60523d80),d0
	and 1,d0
	beq ignore
	jmp direct
ignore:
	jmp finish
original:
	call classify,[d2,a2],8
	jmp resume
