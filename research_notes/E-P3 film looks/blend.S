/* Replace only the two calls to the E085 sharp-weight getter.
   The original callers compute the complementary blur weight. */
	.text
	.global live
live:
	movbu (0x606062a8),d0
	cmp 69,d0
	beq promist
	cmp 78,d0
	beq promist
stock:
	mov 150,d0
	retf [],0
promist:
	mov 218,d0
	retf [],0

	.org 32
still:
	/* 6e8e1181 also admits other modes with shot byte 15591 set.
	   At 6e8dea17 d3 is the job; the caller reloads a0 after return. */
	mov d3,a0
	mov (76,a0),a0
	movbu (14947,a0),d0
	cmp 101,d0
	beq promist
	bra stock
