# E-P1 #50: the saved on / off rows' own storage and value records. Three hooks into stock code (docs/specs/issue-50 section 0):
#   info getter 0x6F34CA1E and setter 0x6F34CA65: ids 7040-7047 live in the spare entries 4928-4935 of the saved array 0x85D4
#   value-record hash builder 0x6F39BB98: after stock's 275 records, two more (static nodes: stock's node array is full)
# The records and their nodes sit here, in a section loaded with the code: the builder runs early at start-up, when the raised
# end of section A (#89, where the rows' tables are) may not be loaded yet.
# Each hook is a jmp over whole instructions; the stub replays them.
	.am33
	ID0 = 7040
	IDS = 8
	SLOT0 = 4928
	STORE = 0x85D4
	BUCKETS = 0x60242AB4		# 128 heads; a node is {record, next}

	.section .text
	.global rows_get, rows_set, rows_link
rows_get:				# d0 = id; frame [d2,d3],12 is up. Returns 1 only for a stored 1, so an entry never written is OFF
	mov	d0,d3
	exthu	d3
	mov	d3,d1
	add	-ID0,d1
	cmp	IDS,d1
	bcc	1f
	add	SLOT0,d1
	mov	STORE,d0
	mov	0,a0
	call	PRM_GET,[d2,d3],12
	cmp	1,d0
	beq	2f
	clr	d0
2:	ret	[d2,d3],12
1:	mov	6000,d1
	jmp	GET_BACK

rows_set:				# d0 = id, d1 = value; frame [d2,d3,a2],16 is up
	mov	d1,d3
	mov	d0,d2
	exthu	d2
	mov	d2,d1
	add	-ID0,d1
	cmp	IDS,d1
	bcc	1f
	add	SLOT0,d1
	mov	STORE,d0
	mov	0,a0
	mov	d3,a1
	call	PRM_SET,[d2,d3,a2],16
	ret	[d2,d3,a2],16
1:	mov	d3,d1			# stock uses d1 = value after the test
	cmp	9,d2			# stock branches on these flags next
	jmp	SET_BACK

rows_link:				# the tail of stock's loop over its records: d1 = count so far
	cmp	275,d1
	bcc	1f
	jmp	LINK_LOOP
1:	mov	nodes,a2
2:	mov	(a2),a0
	cmp	0,a0
	beq	3f
	movhu	(a0),d0
	and	127,d0
	asl2	d0
	mov	d0,a0
	add	BUCKETS,a0
	mov	(a0),d0
	mov	d0,(4,a2)
	mov	a2,(a0)
	add	8,a2
	bra	2b
3:	retf	[d2,a2,a3],12

# value records as BULB FOCUSING's (item 267): {item, 128}, value list, 0, {count 2, step 1}, kind bytes 0 1, 0 0
	.balign	4
rec_meter:
	.hword	7041, 128
	.long	values, 0
	.hword	2, 1
	.byte	0, 1, 0, 0
rec_film:
	.hword	7042, 128
	.long	values, 0
	.hword	2, 1
	.byte	0, 1, 0, 0
values:	.byte	0, 1			# OFF, ON

	.section .data,"aw"		# written once at start-up, through the uncached name
nodes:	.long	rec_meter, 0
	.long	rec_film, 0
	.long	0

	.section .hget,"ax"
	jmp	rows_get
	.section .hset,"ax"
	jmp	rows_set
	.section .hlink,"ax"
	jmp	rows_link
	nop
