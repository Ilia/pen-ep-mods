/* The two read-only GUI lookups consume a setting ID in d0 and a
   composite value pointer in d1. Only substitute the stock OFF record
   for Face Priority in MF. Keep the original pair for edits and saves. */
	.am33_2
	.text
	.global face_pair
face_pair:
	mov d0,d2
	cmp 358,d2
	bne stock
	mov 0xc021,d0
	mov 0,a0
	clr d1
	call GETTER,[d2,d3],12
	cmp 1,d0
	bne stock
	mov 0x6ea14dd8,a0
	bra ready
stock:
	mov d2,d0
	call COMPOSITE,[d2,d3,a2,a3],88
ready:
	mov a0,d1
	mov d2,d0
	ret [d2],8
