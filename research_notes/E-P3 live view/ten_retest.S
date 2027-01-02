/* The task sending through-start can yield before posting the first
   request. MOV itself never waits or reads files. The caller reloads
   d1 and a0; keep its request pointer in a2 and restore mdr. */
	.global request
request:
	mov (0xaea71900),d0
	cmp 0xaea71a00,d0
	bne send
	add -24,sp
	mov mdr,d0
	mov d0,(16,sp)
	mov a1,(20,sp)
	mov 16,d0
again:
	mov d0,(12,sp)
	mov (0xaea7190c),d1
	cmp 1,d1
	beq complete
	mov 5,d0
	call delay,[d2],8
	cmp 0,d0
	bne timeout
	mov (12,sp),d0
	add -1,d0
	bne again
timeout:
	mov 49,d0
	bra report
complete:
	mov 50,d0
report:
	movbu d0,(0xaea760e6)
	mov (20,sp),a1
	mov (16,sp),d0
	mov d0,mdr
	add 24,sp
send:
	movhu (0x6e697d34),d0
	jmp send_back

/* The collector keeps the zero-based slot in d2 across fw_open.
   Report the ART10 open result before replaying the stream check. */
	.org 0x80
opened:
	mov a0,a3
	cmp 9,d2
	bne check
	mov 49,d0
	cmp 0,a3
	beq status
	inc d0
status:
	movbu d0,(0xaea760e8)
check:
	clr d2
	cmp 0,a3
	beq missing
	jmp read_stream
missing:
	jmp finish

/* Both MOV preview paths call the same timer. Keep the original
   quality in d0 and replay the prologue for all native routes. */
	.org 0xc0
timer:
	mov d1,d2
	clr d3
	extbu d2
	mov (12,sp),d1
	cmp 0x6e89d1d4,d1
	beq standby
	cmp 0x6e89d294,d1
	bne native
standby:
	movhu (0x607147a8),d1
	cmp 0xf02,d1
	bne native
	movbu (0x60605de8),d1
	cmp 0,d1
	bne native
	cmp 78,d2
	blt native
	cmp 83,d2
	ble preview
	cmp 87,d2
	beq preview
	cmp 88,d2
	beq preview
	cmp 93,d2
	beq preview
	cmp 97,d2
	bne native
preview:
	jmp timer_return
native:
	cmp 69,d2
	jmp timer_back
