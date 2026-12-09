/* Test doubles of the v25 / stock code the hooks call (SD_BODY, PEAK_BODY, LV_BACK, UPDATE_CHECK_NEXT), entered the stock
 * way. Each logs to LOG (0x60300000) + 0x40.. and clobbers the registers its caller saved. The stock functions the C code
 * calls are generated: fake_gen.S. */
	.set	LOG, 0x60300000
	.set	JUNK, 0x0BADF00D

	.macro	CLOB
	mov	JUNK,d2
	mov	JUNK,d3
	mov	JUNK,a2
	mov	JUNK,a3
	.endm

	.text
	.global	SD_BODY
SD_BODY:                        /* count at +0x40, order stamp at +0x50 */
	mov	(LOG+0x40),d2
	inc	d2
	mov	d2,(LOG+0x40)
	mov	(LOG+0x80),d2          /* global step counter: the order the hook calls things in */
	inc	d2
	mov	d2,(LOG+0x80)
	mov	d2,(LOG+0x50)
	CLOB
	ret	[d2,d3,a2,a3],20

	.global	PEAK_BODY
PEAK_BODY:                      /* count at +0x44, order stamp at +0x54 */
	mov	(LOG+0x44),d2
	inc	d2
	mov	d2,(LOG+0x44)
	mov	(LOG+0x80),d2
	inc	d2
	mov	d2,(LOG+0x80)
	mov	d2,(LOG+0x54)
	CLOB
	ret	[d2,d3,a2,a3],20

	.global	LV_BACK
LV_BACK:                        /* the rest of 0x6F52FB4E: its own ret [a2],12; the replayed bytes must have run */
	mov	a0,d1
	mov	d1,(LOG+0x48)          /* a0 = a2 + 4 after the replay (a2 = sp+4) */
	mov	d0,(LOG+0x4C)          /* the event-flag id */
	ret	[a2],12

	.global	UPDATE_CHECK_NEXT
UPDATE_CHECK_NEXT:
	mov	(LOG+0x58),d0
	inc	d0
	mov	d0,(LOG+0x58)
	ret	[],4
