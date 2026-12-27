/* E085 pStringsList lookup, after the stock selector has computed
   the directory offset in d0. The next 74 bytes after the directory
   belong to pFontsList. Do not put pointers there, even in English. */
	.am33_2
	.text
	.global row_text
row_text:
	exthu d2
	cmp 1341,d2
	bcs original
	cmp 1355,d2
	bhi original
	add -1341,d2
	asl 6,d2
	mov 0xaea75e00,a0
	add d2,a0
	ret [d2],8
original:
	mov 0x60351790,a0
	jmp stock_string
