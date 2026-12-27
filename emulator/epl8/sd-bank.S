/* E126 private SD bank trial. The second allocator word covers slots
   32..42. The top byte is unused by the stock bitmap operations.
   All transitions run inside the stock allocator lock (+22c7).
   0 idle, 1 loading, 2 complete, 3 selected, 4 built-ins for this boot. */
	.text
	.global _load,through
	.equ tail,0xa0ab04ac
	.equ phase,tail+3
	.equ bank,0xa0362fc0

claim:
	mov (tail),d0
	/* FAT16 held slot 34; exFAT held 34 and 40. Require slot 42 and
	   state bits clear, then count use without assuming a cursor. */
	cmp 0x3ff,d0
	bhi unavailable
	mov d0,a0
	/* Clear up to three set bits. A fourth leaves fewer than seven
	   spare blocks in slots 32..41 after claiming the bank. */
	.rept 3
	mov d0,d1
	add -1,d1
	and d1,d0
	.endr
	cmp 0,d0
	bne unavailable
	mov a0,d0
	or 0x01000400,d0
	mov d0,(tail)
	mov bank,a0
	ret [],0
unavailable:
	mov 0,a0
	ret [],0

complete:
	mov (tail),d0
	btst 0x400,d0
	beq sealed
	movbu (phase),d0
	cmp 1,d0
	bne discard
	movbu (_accepted),d0
	cmp 0,d0
	beq discard
	mov 2,d0
	movbu d0,(phase)
	ret [],0
discard:
	mov 4,d0
	movbu d0,(phase)
	mov bank,a0
	jmp release_slot

seal:
	mov (tail),d0
	btst 0x400,d0
	beq fallback
	movbu (phase),d0
	cmp 2,d0
	bhi sealed
	beq activate
fallback:
	mov 4,d0
	bra store
activate:
	mov 3,d0
store:
	movbu d0,(phase)
sealed:
	ret [],0

/* The existing album wrapper preserves both original fopen arguments.
   Never hold the pool lock over a file service or a table copy. */
_load:
	add -12,sp
	mov claim,a0
	call locked,[d2,d3,a2],16
	cmp 0,a0
	beq done
	mov builtins,a1
	mov 0xc90,d0
	call copy,[],0
	mov _matrix,a0
	mov builtin_matrix,a1
	mov 20,d0
	call copy,[],0
	mov _labels,a0
	mov builtin_labels,a1
	mov 264,d0
	call copy,[],0
	mov path_ram,a0
	mov path_rom,a1
	mov 20,d0
	call copy,[],0
	/* copy exhausts the byte count in d0. */
	movhu d0,(_started)
	call _stage,[],0
	mov complete,a0
	call locked,[d2,d3,a2],16
done:
	ret [],12

copy:
	mov (a1),d1
	mov d1,(a0)
	inc4 a1
	inc4 a0
	add -4,d0
	bne copy
	ret [],0

/* Replace the first six bytes at Start_Through. Replay its arguments. */
through:
	mov seal,a0
	call locked,[d2,d3,a2],16
	mov 1,d0
	mov 0x7dcd108b,a0
	jmp resume

/* Read selection and ownership together. A stale phase alone must never
   expose a block returned to the stock allocator. */
	.macro selected reg
	mov (tail),\reg
	and 0xfffffc00,\reg
	cmp 0x03000400,\reg
	.endm

/* Enter only from the baseline's first-variant return sites. Keep the
   native selector and the two different Grainy Film return frames. */
	.macro curve slot, second=0
curve\slot\second:
	selected d0
	bne 1f
	mov bank+512*\slot,a0
	bra 2f
1:	mov builtins+512*\slot,a0
2:
	.if \second
	retf [a2],4
	.else
	ret [d2,d3,a2,a3],24
	.endif
	.endm
	.irp slot,0,1,2,3,4,5
	curve \slot
	.endr
	curve 4,1

	.macro wheel slot
wheel\slot:
	selected d0
	bne 1f
	mov _wheels+24*\slot,a1
	bra 2f
1:	mov builtins+0xc00+24*\slot,a1
2:	mov a1,d0
	add 12,d0
	jmp wheel_resume
	.endm
	.irp slot,0,1,2,3,5
	wheel \slot
	.endr

matrix:
	/* The first instruction at matrix_resume reloads d0 from a2. */
	selected d0
	bne builtin
	mov _matrix,a1
	jmp matrix_resume
builtin:
	mov builtin_matrix,a1
	jmp matrix_resume

/* The baseline has already validated the shot and the user's description.
   Keep d0 (44 * slot); d1 is scratch until the first character read. */
exif_labels:
	selected d1
	bne builtin_name
	mov _labels,a1
	jmp exif_resume
builtin_name:
	mov builtin_labels,a1
	jmp exif_resume

/* Last five bytes of the stock string lookup. Only English record 8
   uses this table base. The selected bank includes the built-in names
   for missing, rejected and unnamed files. */
menu_label:
	cmp 0xbfd26c68,a0
	bne menu_index
	add d2,a0
	selected d2
	bne menu_original
	mov a0,d2
	add -0xbfd26d68,d2
	cmp 20,d2
	bls menu_plain
	add -0x854,d2
	cmp 20,d2
	bls menu_icon
menu_original:
	mov (a0),a0
	ret [d2],8
menu_index:
	mov (d2,a0),a0
	ret [d2],8
menu_plain:
	mov menu_plain_slots,a0
	bra menu_slot
menu_icon:
	mov menu_icon_slots,a0
menu_slot:
	mov (d2,a0),a0
	ret [d2],8
	.balign 4
menu_plain_slots:
	.irp slot,4,3,2,0,1,5
	.long _labels+44*\slot+12
	.endr
menu_icon_slots:
	.irp slot,0,1,2,3,4,5
	.long _labels+44*\slot
	.endr
