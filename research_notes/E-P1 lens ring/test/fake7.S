/* Use the actual stock enqueue, type-5 builder, cleanup and callback
 * instructions from local E068 block 0. Fake scheduling, pool and wire. */
	.set	BASE,0x6F191420
	.set	LOG,0x60300300
	.set	W,0x60321000
	.set	L,0x60322000
	.set	HAS_TIMER,(VARIANT == 9) || (VARIANT == 10) || (VARIANT >= 12)
	.if HAS_TIMER
	.section .readers,"ax",@progbits
	.incbin "b0.bin",0x6F1BD30A-BASE,0x6F1BD33F-0x6F1BD30A
	.endif
	.section .queue,"ax",@progbits
	.incbin "b0.bin",0x6F1CF2F8-BASE,0x6F1CF403-0x6F1CF2F8
	.if HAS_TIMER
	.org	0x6F1CF652-0x6F1CF2F8
	.incbin "b0.bin",0x6F1CF652-BASE,13
	.org	0x6F1CFEA2-0x6F1CF2F8
	mov	d0,(LOG+68)
	ret	[d2],8
	.org	0x6F1D200D-0x6F1CF2F8
	.incbin "b0.bin",0x6F1D200D-BASE,0x6F1D2157-0x6F1D200D
	.endif
	.org	0x6F1D6D2D-0x6F1CF2F8
	mov	a0,d0
	mov	d0,(LOG+4)
	mov	(LOG+8),d0
	inc	d0
	mov	d0,(LOG+8)
	ret	[d2,d3,a2,a3],28
	.org	0x6F1D73B2-0x6F1CF2F8
	.incbin "b0.bin",0x6F1D73B2-BASE,16
	.org	0x6F1D8742-0x6F1CF2F8
	.if HAS_TIMER
	.incbin "b0.bin",0x6F1D8742-BASE,0x6F1D895F-0x6F1D8742
	.section .after45,"ax",@progbits
	.incbin "b0.bin",0x6F1D8964-BASE,0x6F1D8985-0x6F1D8964
	.else
	.incbin "b0.bin",0x6F1D8742-BASE,0x6F1D8985-0x6F1D8742
	.endif

	.section .table,"a",@progbits
	.incbin "b0.bin",0x6F2F3258-BASE,332
	.section .tail,"ax",@progbits
	.incbin "b0.bin",0x6F1D898C-BASE,0x6F1D8C70-0x6F1D898C
	.org	0x6F1D95C5-0x6F1D898C
	mov	(LOG+12),d0
	inc	d0
	mov	d0,(LOG+12)
	ret	[],4
	.org	0x6F1DBFF6-0x6F1D898C
	mov	W,a0
	cmp	24,d0
	beq	1f
	mov	L,a0
	cmp	40,d0
	beq	1f
	mov	d0,(LOG+16)
	mov	(LOG+20),a0
1:	ret	[d2,d3,a2],16
	.org	0x6F1DC07C-0x6F1D898C
	mov	(LOG+24),d0
	mov	d0,a1
	add	LOG+32,a1
	add	4,d0
	mov	d0,(LOG+24)
	mov	a0,(a1)
	ret	[d2,a2],12
	.if HAS_TIMER
	.org	0x6F1DC30C-0x6F1D898C
	mov	d0,(LOG+72)
	mov	a0,(LOG+76)
	rets
	.endif
	.org	0x6F1DD1A7-0x6F1D898C
	mov	a0,d0
	mov	d0,(LOG+48)
	mov	(4,a0),d0
	cmp	_cap_reply,d0
	beq	1f
	clr	d0
	bra	2f
1:	mov	1,d0
2:	mov	d0,(LOG+56)
	mov	(LOG+52),d0
	inc	d0
	mov	d0,(LOG+52)
	.if VARIANT >= 13
	/* Execute E068's payload accumulator on the real TX descriptor.
	 * Skip interrupt, clock and UART calls. A simulated peer echoes
	 * the resulting byte into the stock store/compare. */
	mov	(LOG+48),a0
	movbu	(14,a0),d0
	cmp	0x60,d0
	beq	tx_data
	ret	[d2,a2],12
tx_data:
	mov	a0,(0x601F31DC)
	mov	0x61,d0
	movbu	d0,(0x601F31FA)
	.incbin "b0.bin",0x6F1DE4EF-BASE,0x6F1DE50B-0x6F1DE4EF
	cmp	5,d0
	beq	tx_next
	jmp	_abort
tx_next:
	.incbin "b0.bin",0x6F1DE577-BASE,0x6F1DE584-0x6F1DE577
	beq	tx_last
	.incbin "b0.bin",0x6F1DE5CE-BASE,0x6F1DE5F2-0x6F1DE5CE
	/* The embedded beq at E5D6 lands here for the length byte. */
	.incbin "b0.bin",0x6F1DE5F8-BASE,0x6F1DE605-0x6F1DE5F8
	bra	tx_next
tx_last:
	.incbin "b0.bin",0x6F1DE5AC-BASE,0x6F1DE5CC-0x6F1DE5AC
	movbu	(0x601F31FA),d0
	.incbin "b0.bin",0x6F1DD97A-BASE,0x6F1DD994-0x6F1DD97A
	beq	tx_done
	jmp	_abort
tx_done:
	.endif
	ret	[d2,a2],12

	.text
	/* Bounds sanitizer for mutant runs only. */
	.global _abort
_abort:
	mov	99,d1
	mov	1,d0
	syscall
	.global _run_reply
_run_reply:
	add	-4,sp
	mov	STATE_SIZE,d1
	mov	d1,(LOG+60)
	mov	SHADOW_SIZE,d1
	mov	d1,(LOG+64)
	mov	d0,a0
	call	BUILDER,[d2,d3,a2,a3],32
	bra	check
	.global _run_cb
_run_cb:
	add	-4,sp
	.if HAS_TIMER
	/* A jump into the stock dispatcher must create its exact frame.
	 * A bad return can exit the simulator before the post-call check. */
	mov	d0,(LOG+84)
	mov	d1,(LOG+88)
	mov	_timer_reply,a0
	mov	0x6F1D89CE,a1
1:	movbu	(a0),d0
	movbu	(a1),d1
	cmp	d0,d1
	bne	_abort
	inc	a0
	inc	a1
	cmp	DISPATCH,a1
	bne	1b
	mov	(LOG+84),d0
	mov	(LOG+88),d1
	mov	sp,a0
	mov	a0,(LOG+80)
	.endif
	mov	d0,a0
	mov	(4,a0),a1
	mov	d1,d0
	calls	(a1)
	.if HAS_TIMER
	mov	sp,a0
	mov	(LOG+80),a1
	cmp	a1,a0
	bne	_abort
	.endif
check:
	mov	1,d0
	mov	d0,(LOG+0xF8)
	add	4,sp
	rets

	.if VARIANT >= 14
	.set	AV,0x60300500
	.global AV_SEND,AV_NEXT,AV_PREV,AV_CHANGED
	.section .avsend,"ax",@progbits
AV_SEND:
	mov	d0,(AV)
	mov	(4,a0),d0
	mov	d0,(AV+4)
	mov	(8,a0),d0
	mov	d0,(AV+8)
	mov	(a0),a0
	mov	(a0),d0
	mov	d0,(AV+12)
	mov	(4,a0),d0
	mov	d0,(AV+16)
	mov	(8,a0),d0
	mov	d0,(AV+20)
	mov	(AV+24),d0
	inc	d0
	mov	d0,(AV+24)
	mov	(AV+60),d0
	cmp	0,d0
	beq	1f
	/* The UI can consume the request before the sender resumes. */
	mov	(0x6F4B3BE4),a1
	calls	(a1)
1:
	mov	(AV+28),d0
	ret	[d2],8

	.macro	step dir
	mov	d0,(AV+32)
	mov	\dir,d0
	mov	d0,(AV+36)
	mov	(AV+40),d0
	inc	d0
	mov	d0,(AV+40)
	mov	(AV+44),d0
	ret	[d2,d3,a2,a3],92
	.endm
	.section .avnext,"ax",@progbits
AV_NEXT:
	step	1
	.section .avprev,"ax",@progbits
AV_PREV:
	step	2
	.section .avchanged,"ax",@progbits
AV_CHANGED:
	mov	d0,(AV+48)
	mov	(AV+52),d0
	inc	d0
	mov	d0,(AV+52)
	ret	[d2,d3],16
	.if VARIANT == 14
	.global AV_STOCK
	.section .avstock,"ax",@progbits
AV_STOCK:
	add	-4,sp
	mov	(AV+56),d0
	inc	d0
	mov	d0,(AV+56)
	ret	[],4
	.else
	/* Harness entry only: choose the real shooting or half-press CALL.
	 * The CALL itself supplies the return PC seen by receive.S. */
	.section .avhook,"a",@progbits
	.long	rx_test
	/* A fixed entry for injection from the mode getter. */
	.section .rxinject,"ax",@progbits
	jmp	rx_test
	.text
rx_test:
	add	-4,sp
	mov	(AV+64),d0
	.if VARIANT >= 16
	cmp	2,d0
	bne	2f
	jmp	shooting_ui
2:
	.endif
	cmp	0,d0
	beq	1f
	jmp	other_ui
1:
	.if VARIANT >= 16
	jmp	observed_ui
	.else
	jmp	shooting_ui
	.endif
rx_done:
	mov	d0,(AV+68)
	mov	(AV+56),d0
	inc	d0
	mov	d0,(AV+56)
	ret	[],4
	.section .shooting,"ax",@progbits
shooting_ui:
	.incbin "b0.bin",0x6F3C114C-BASE,7
	jmp	rx_done
	.section .other,"ax",@progbits
other_ui:
	.incbin "b0.bin",0x6F3C192D-BASE,7
	jmp	rx_done
	.if VARIANT >= 16
	.section .observed,"ax",@progbits
observed_ui:
	.incbin "b0.bin",0x6F3BA22A-BASE,7
	jmp	rx_done
	/* Execute the stock selector through both early returns. */
	.global AV_TABLE
	.section .tables,"ax",@progbits
AV_TABLE:
	.incbin "b0.bin",0x6F3BA35A-BASE,0x6F3BA385-0x6F3BA35A
	.section .raw,"ax",@progbits
	mov	d0,(AV+96)
	.if VARIANT == 18
	/* Observe ownership and optionally simulate LV closing the
	 * window during the UI's stock table lookup. */
	mov	(0xAF33DA80),d0
	mov	d0,(AV+100)
	mov	(AV+104),d0
	cmp	0,d0
	beq	1f
	mov	d0,(0xAF33DA08)
1:
	.endif
	mov	(AV+92),d0
	ret	[d2,d3],12
	.section .alternate,"ax",@progbits
	mov	1,d0
	ret	[],0
	.endif

	/* Stock receive, real normalizer, optional filter and return. Stub
	 * scheduling and supply the two words from the internal queue. */
	.section .rx,"ax",@progbits
	.incbin "b0.bin",0x6F34A98C-BASE,0x6F34AA96-0x6F34A98C
	.section .rxafter,"ax",@progbits
	.incbin "b0.bin",0x6F34AA9B-BASE,0x6F34AB05-0x6F34AA9B
	.org	0x6F34AF8F-0x6F34AA9B
	ret	[d2,d3,a2,a3],72
	.org	0x6F34B0A4-0x6F34AA9B
	.incbin "b0.bin",0x6F34B0A4-BASE,0x6F34B0BD-0x6F34B0A4
	.org	0x6F34B3FE-0x6F34AA9B
	mov	(44,sp),a0
	mov	(AV+72),d0
	mov	d0,(a0)
	mov	(AV+76),d0
	mov	d0,(4,a0)
	ret	[],40
	.org	0x6F34BE1E-0x6F34AA9B
	ret	[d2],8
	.org	0x6F34BE40-0x6F34AA9B
	mov	d0,(AV+80)
	mov	0x04020061,d0
	rets
	.section .dialgate,"ax",@progbits
	mov	d0,(AV+88)
	mov	1,d0
	ret	[d2,d3,a2],16
	.endif
	.endif
