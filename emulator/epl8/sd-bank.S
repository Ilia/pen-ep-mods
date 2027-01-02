/* E126 private SD bank trial. The second allocator word covers slots
   32..42. The top byte is unused by the stock bitmap operations.
   All transitions run inside the stock allocator lock (+22c7).
   0 no album yet, 1 loading, 2 legacy ready, 3 selected. Terminal failures:
   4 no file, 5 busy, 6 lost, 7 read error, 8 invalid, 9 low memory. */
	.text
	.global _load,through
	.equ tail,0xa0ab04ac
	.equ phase,tail+3
	.equ bank,0xa0362fc0

claim:
	mov (tail),d0
	/* FAT16 held slot 34; exFAT held 34 and 40. Require slot 42 and
	   state bits clear, then count use without assuming a cursor. */
	cmp 0x7ff,d0
	bhi unavailable
	btst 0x400,d0
	bne busy
	mov d0,a0
	/* Clear up to three set bits. A fourth leaves fewer than seven
	   spare blocks in slots 32..41 after claiming the bank. */
	.rept 3
	mov d0,d1
	add -1,d1
	and d1,d0
	.endr
	cmp 0,d0
	bne busy
	mov a0,d0
	or 0x01000400,d0
	mov d0,(tail)
	mov bank,a0
	ret [],0
busy:
	mov 5,d0
	movbu d0,(phase)
unavailable:
	mov 0,a0
	ret [],0

complete:
	mov (tail),d0
	and 0xfffffc00,d0
	cmp 0x01000400,d0
	bne lost
	.ifdef ART14
	movhu (_accepted),d0
	.else
	movbu (_accepted),d0
	.endif
	cmp 0,d0
	beq discard
	/* Publish once under the pool lock, after the last close and all
	   table copies. Hardware need not start another stream after load. */
	mov 3,d0
	movbu d0,(phase)
	ret [],0
discard:
	movbu (_progress),d0
	movbu d0,(phase)
	mov bank,a0
	jmp release_slot

seal:
	/* Keep the revision 3 stream hook byte-identical for this trial.
	   A normal load now goes from loading to selected without phase 2. */
	mov (tail),d0
	and 0xfffffc00,d0
	cmp 0x02000400,d0
	beq activate
	/* Latch a missing reservation before stock can reuse the slot. */
	movbu (phase),d0
	cmp 0,d0
	beq sealed
	cmp 3,d0
	bhi sealed
	mov (tail),d0
	and 0x00fffc00,d0
	cmp 0x400,d0
	beq sealed
lost:
	mov 6,d0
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
	.ifdef ART14
	mov 0xc00,d0
	call copy,[],0
	mov _wheels,a0
	mov 144,d0
	.else
	mov 0xc90,d0
	.endif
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
	.ifdef ART14
	movhu d0,(_accepted)
	.endif
	mov 4,d0
	movbu d0,(_progress)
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

	.ifdef ART14
	/* Keep the packed request intact through the stock hash lookup on
	   every miss. Only d2 (Y) or d0 (colour) is dead at these hooks. */
	.ifndef ART_PASSES
	.set ART_PASSES,0
	.endif
	.macro extra slot,id,reg,colour
	cmp 0x01010000+\id,d1
	bne 1f
	selected \reg
	bne 1f
	movhu (_accepted),\reg
	btst 1<<\slot,\reg
	beq 1f
	.if \colour
	mov _wheels+24*\slot,a1
	mov a1,d0
	add 12,d0
	jmp wheel_resume
	.elseif ART_PASSES && (\slot == 10 || \slot == 11)
	/* Keep each return block nine bytes long. Do not move other
	   handlers, the loader or the album wrapper between trials. */
	jmp pass\slot
	.rept 4
	nop
	.endr
	.else
	mov bank+512*\slot,a0
	ret [d2,d3,a2,a3],24
	.endif
1:
	.endm

	.macro extended reg,colour
	extra 6,106,\reg,\colour
	extra 7,107,\reg,\colour
	extra 8,108,\reg,\colour
	extra 9,109,\reg,\colour
	extra 10,119,\reg,\colour
	extra 11,120,\reg,\colour
	extra 12,121,\reg,\colour
	extra 13,122,\reg,\colour
	.endm
extra_curves:
	extended d2,0
	mov -16842851,d2
	jmp curve_lookup
extra_wheels:
	extended d0,1
	mov d1,d0
	and 127,d0
	asl 3,d0
	jmp wheel_lookup

menu_label:
	cmp 0xbfd26c68,a0
	bne original
	mov (d2,a0),a0
	mov a0,d1
	mov d2,d0
	add -12,sp
	call _menu,[],0
	add 12,sp
	ret [d2],8
original:
	mov (d2,a0),a0
	ret [d2],8

	.if ART_PASSES
	.section .passes,"ax"
	/* The native +47713f branch sets the caller's bypass byte and
	   returns a constant-white table. Preserve both for mask passes.
	   +476e2e supplies a1 = request+12; +14 is a different field. */
pass10:
	movhu (a1),d2
	cmp 0x501,d2
	beq white
	mov bank+512*10,a0
	ret [d2,d3,a2,a3],24
pass11:
	movhu (a1),d2
	cmp 0x601,d2
	beq colour_pass
	movhu (14,a0),d2
	and 0xf00,d2
	cmp 0x100,d2
	beq colour_pass
	movhu (14,a0),d2
	and 0xf0,d2
	cmp 0x40,d2
	beq colour_pass
white:
	jmp stock_white
colour_pass:
	mov bank+512*11,a0
	ret [d2,d3,a2,a3],24

	.ifdef ART_SINGLE
	/* d0 = colour ID. Scratch d0,d1 only. Never read a stale mask,
	   or alias the nine non-ART IDs between Dramatic Tone and Key Line. */
	.macro require_file miss
	add -100,d0
	cmp 9,d0
	bls 1f
	add -19,d0
	cmp 3,d0
	bhi \miss
	add 10,d0
1:	selected d1
	bne \miss
	movhu (_accepted),d1
	lsr d0,d1
	btst 1,d1
	beq \miss
	.endm

	/* +49ca65: a0 is dead after the class store. Preserve the colour
	   destination in d1 and the leaf routine's return register. */
request_variant:
	mov 1,d0
	movbu d0,(a0)
	mov d1,a0
	movbu (a3),d0
	require_file saved_variant
	mov a0,d1
	jmp variant_one
saved_variant:
	mov a0,d1
	add 18889,a2
	jmp variant_read

	/* +4aceda: the second request builder has already handled its
	   non-ART exceptions. Keep the later output-mode checks too. */
output_variant:
	mov a1,a3
	mov d3,a0
	movbu (a0),d0
	require_file saved_output
	mov 1,d0
	jmp output_store
saved_output:
	mov (8,sp),a0
	movbu (18889,a0),d0
	jmp output_store

	/* +44e38a: use the private job's effect word. Stock has just
	   cleared bits 17/18. Remove Add Effects (6..13,15) and skip
	   automatic focus, toy, miniature and Vintage flags. Keep the
	   Grainy Film monochrome route and the pass-specific cleanup. */
job_effects:
	mov d2,d0
	exthu d0
	require_file stock_effects
	.ifdef ART_LIVE
	/* Picture Mode also submits jobs without either shot builder.
	   a0 points to job+11952. Keep the packed key and the private
	   copy at job+12 in sync, leaving the submitting record alone. */
	exthu d2
	or 0x01010000,d2
	mov d2,(a0)
	mov 1,d0
	movbu d0,(13,a3)
	.endif
	mov (a2),d0
	and 0xfff7403f,d0
	mov d0,(a2)
	cmp 0x01010068,d2
	bne no_effects
	jmp mono
no_effects:
	jmp cleanup
stock_effects:
	cmp 0x01010065,d2
	jmp effects_resume

	/* +4a620e: the MakerNote writer takes its own shot record.
	   Normalise it before stock writes the family and effect pairs,
	   including the pair retained by ORF. Never write parameters. */
shot_effects:
	mov (8,sp),a0
	movbu (18187,a0),d0
	require_file shot_resume
	clr d0
	.irp offset,18879,18880,18881,18882,18883,18884,18885,18886,18887,18888
	movbu d0,(\offset,a0)
	.endr
	mov 1,d0
	movbu d0,(18889,a0)
shot_resume:
	mov a0,d0
	add 18187,d0
	jmp shot_colour

	/* These late selectors operate independently of the effect word.
	   Only bypass the matching family, including all three types. */
	.macro family id,bit,miss
	cmp 0x01010000+\id,d0
	beq 1f
	cmp 0x01020000+\id,d0
	beq 1f
	cmp 0x01030000+\id,d0
	bne \miss
1:	selected d0
	bne \miss
	movhu (_accepted),d0
	btst 1<<\bit,d0
	beq \miss
	.endm
partial:
	family 122,13,partial_stock
	jmp partial_return
partial_stock:
	mov (48,a0),d0
	cmp 0x0101007a,d0
	jmp partial_resume
vintage_matrix:
	mov d3,d0
	family 121,12,matrix_stock
	jmp matrix_clear
matrix_stock:
	cmp 0x01010079,d3
	jmp vintage_resume
vintage_tone:
	family 121,12,tone_stock
	jmp ordinary_tone
tone_stock:
	mov (48,a0),d0
	cmp 0x01010079,d0
	jmp tone_resume
partial_two:
	cmp 0x0102007a,d0
	bne ordinary
	selected d0
	bne secondary
	movhu (_accepted),d0
	btst 0x2000,d0
	bne ordinary
secondary:
	mov (48,a0),d0
	jmp partial_filter
ordinary:
	mov (48,a0),d0
	jmp ordinary_filter
	.endif
	.text
	.endif
	.else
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
	bne menu_status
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

/* Diagnostic trial only: use the English ART5 row while built-ins
   are in use. Never put diagnostic text into a photograph. */
menu_status:
	cmp 0xbfd26d68,a0
	beq status_plain
	cmp 0xbfd275cc,a0
	bne menu_original
	mov status_icons,a0
	bra status_index
status_plain:
	mov status_names,a0
status_index:
	movbu (phase),d2
	cmp 9,d2
	bls status_known
	mov 6,d2
status_known:
	asl2 d2
	jmp menu_slot
	.balign 4
status_icons:
	.irp n,0,1,2,6,4,5,6,7,8,9
	.long status\n
	.endr
status_names:
	.irp n,0,1,2,6,4,5,6,7,8,9
	.long status\n+12
	.endr
	.macro status n, text
status\n:
	.short 64,65,48,51,57,64
	.string16 "\text"
	.endm
	status 0,"SD NO ALBUM"
	status 1,"SD READING"
	status 2,"SD READY"
	status 4,"SD NO FILE"
	status 5,"SD BUSY"
	status 6,"SD LOST"
	status 7,"SD READ ERR"
	status 8,"SD INVALID"
	status 9,"SD LOW MEM"
	.endif
