	.text
# J: open handler of LC state 0 (replaces 0x6F3E33C1). Same frame as stock: add -4,sp ... ret [],4 inside the stock body.
J:	add	-4,sp
	movhu	(0x6F4775B4),d0
	cmp	13,d0
	bne	nofn
	mov	174,d0
	jmp	OPEND1
nofn:	call	REMGET,[],4
	cmp	174,d0
	bne	stock
	mov	2000,d0
	jmp	OPEND1
stock:	jmp	OPENCB
