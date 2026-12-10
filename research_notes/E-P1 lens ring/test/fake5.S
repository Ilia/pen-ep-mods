/* Test double for ringprobe5 (VARIANT=5): the stock pool allocator, the lens queue and the lens task's reply dispatcher, around the REAL hook bytes (askcmd.S .askhook, linked
 * at its real address 0x6F1D8B91 with the dispatcher's two neighbours 0x6F1D8B81 and 0x6F1D8BA9 faked at theirs).
 *   FW_ASK_ALLOC 0x6F1DBFF6: counts calls (LOG+0x380), logs the size (LOG+0x384); a0 = 0x60310000, or 0 if LOG+0x388 is not 0
 *   FW_ASK_ENQ   0x6F1CF2F8: n = LOG+0x390 (calls); call n (< 16) logs at LOG+0x3A0 + 32 n: message, 1 if the callback (+4) is _ask_cb, type | one << 16 (+8, +10), mode | param << 16 (+12, +14), ctx (+0)
 *   _run_reply(buf, mode)  C: runs the dispatcher compare chain into the hook with d3 = the lens request L = FAKE_L (the script pokes its +20, the received length);
 *                          the status stored by 0x6F1D8B81 / 0x6F1D8BA9 is at LOG+0x3F4; LOG+0x3F8 = 1 if d2 d3 a2 a3 survived
 *   _run_cb(msg, status)   C: the lens task calling the completion callback `calls (a1)` with a0 = message, d0 = status; LOG+0x3F8 = 1 if d2 d3 a2 a3 survived */
	.set	LOG, 0x60300000
	.set	JUNK, 0x0BADF00D
	.set	FAKE_L, 0x60322000

	.text
	.global	FW_ASK_ALLOC
FW_ASK_ALLOC:
	mov	(LOG+0x380),d2
	inc	d2
	mov	d2,(LOG+0x380)
	mov	d0,(LOG+0x384)
	mov	0x60310000,a0
	mov	(LOG+0x388),d2
	cmp	0,d2
	beq	1f
	mov	0,a0
1:	mov	JUNK,d2
	mov	JUNK,d3
	mov	JUNK,a2
	ret	[d2,d3,a2],16

	.global	FW_ASK_ENQ
FW_ASK_ENQ:
	mov	(LOG+0x390),d0
	mov	d0,d1
	inc	d1
	mov	d1,(LOG+0x390)
	cmp	16,d0
	bge	9f
	asl	5,d0
	add	LOG+0x3A0,d0
	mov	d0,a1
	mov	a0,(a1)
	mov	(4,a0),d1
	mov	_ask_cb,d0
	cmp	d0,d1
	beq	2f
	mov	0,d1
	bra	3f
2:	mov	1,d1
3:	mov	d1,(4,a1)
	movhu	(8,a0),d1
	movbu	(10,a0),d0
	asl	16,d0
	or	d0,d1
	mov	d1,(8,a1)
	movhu	(12,a0),d1
	movhu	(14,a0),d0
	asl	16,d0
	or	d0,d1
	mov	d1,(12,a1)
	mov	(a0),d1
	mov	d1,(16,a1)
9:	ret	[],4

/* d2 d3 a2 a3 as a stock dispatcher / lens task would hold them (a2 / a3 as given): checked after the hook / callback */
	.macro	SENT a2v, a3v, d3v=0x22222222
	mov	0x11111111,d2
	mov	\d3v,d3
	mov	\a2v,a2
	mov	\a3v,a3
	.endm
	.macro	CHECK a2v, a3v, d3v=0x22222222
	mov	1,d0
	mov	0x11111111,d1
	cmp	d1,d2
	beq	1f
	clr	d0
1:	mov	\d3v,d1
	cmp	d1,d3
	beq	2f
	clr	d0
2:	mov	\a2v,d1
	cmp	d1,a2
	beq	3f
	clr	d0
3:	mov	\a3v,d1
	cmp	d1,a3
	beq	4f
	clr	d0
4:	mov	d0,(LOG+0x3F8)
	.endm

	.global	_run_cb
_run_cb:
	movm	[d2,d3,a2,a3],(sp)
	mov	d0,a0
	mov	d1,d0
	SENT 0x33333333, 0x44444444
	add	-4,sp
	mov	(4,a0),a1
	calls	(a1)
	add	4,sp
	CHECK 0x33333333, 0x44444444
	ret	[d2,d3,a2,a3],16

	.section .fakehead,"ax",@progbits
	.global	_run_reply
_run_reply:
	movm	[d2,d3,a2,a3],(sp)
	mov	d0,(LOG+0x3F0)
	mov	d1,d0
	mov	0xBAD,d1
	mov	d1,(LOG+0x3F4)
	SENT LOG+0x3F0, LOG+0x3F4, FAKE_L
	add	-8,sp
	jmp	ask_hook
reply_end:
	add	8,sp
	CHECK LOG+0x3F0, LOG+0x3F4, FAKE_L
	ret	[d2,d3,a2,a3],16

	.section .fakedone,"ax",@progbits         /* 0x6F1D8B81: movhu d0,(a3) */
	movhu	d0,(a3)
	jmp	reply_end

	.section .fakedef,"ax",@progbits          /* 0x6F1D8BA9: the default for any other mode */
	mov	0x0DEF,d0
	movhu	d0,(a3)
	jmp	reply_end
