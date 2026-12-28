/* E085 info services. Keep the original call frames and parameter
   service. The six words precede the proposed 64-word SDK store. */
	.am33_2
	.text
	.global row_get, row_set, row_link
	FIRST = 7040
	SLOT = 10728
	TAG = 0x85d4
	COUNT = 6

row_get:
	mov d0,d3
	clr d0
	mov d0,(4,sp)
	exthu d3
	mov d3,d1
	add -FIRST,d1
	cmp COUNT,d1
	bcc stock_get
	mov d1,d2
	add SLOT,d1
	mov TAG,d0
	mov 0,a0
	call prm_get,[d2,d3],12
	mov limits,a0
	movbu (d2,a0),d1
	cmp d1,d0
	bcs valid
	clr d0
valid:
	ret [d2,d3],16
stock_get:
	jmp get_back

	.org 0x50,0xff
row_set:
	mov d1,a2
	mov d0,d2
	clr d0
	mov d0,(4,sp)
	exthu d2
	mov d2,d3
	add -FIRST,d3
	cmp COUNT,d3
	bcc stock_set
	mov limits,a0
	movbu (d3,a0),d0
	cmp d0,d1
	bcc rejected
	mov d1,a1
	mov d3,d1
	add SLOT,d1
	mov TAG,d0
	mov 0,a0
	call prm_set,[d2,d3,a2],16
rejected:
	ret [d2,d3,a2],20
stock_set:
	jmp set_back

	/* Do not extend the native node array. Prepend six private nodes
	   only after the stock loop has linked its last record. */
	.org 0xa0,0xff
row_link:
	cmp 402,d1
	bcc append
	jmp link_loop
append:
	mov nodes,a2
	mov records,a3
	clr d1
next:
	movhu (a3),d0
	and 127,d0
	asl2 d0
	mov d0,a0
	add 0x60610b74,a0
	mov (a0),d0
	mov d0,(4,a2)
	mov a3,(a2)
	mov a2,(a0)
	add 8,a2
	add 20,a3
	inc d1
	cmp COUNT,d1
	blt next
	retf [d2,a2,a3],12

	/* Battery, focus meter, film name, peaking, sensitivity, zebra.
	   A damaged or uninitialised entry reads as OFF or NORMAL. */
limits:	.byte 2,2,2,4,3,4
values:	.byte 0,1,2,3
	.balign 4
records:
	.macro record id,n
	.hword \id,128
	.long values,0
	.hword \n,1
	.byte 0,1,0,0
	.endm
	record 7040,2
	record 7041,2
	record 7042,2
	record 7043,4
	record 7044,3
	record 7045,4
