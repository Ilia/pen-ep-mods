/* The existing F stub has six bytes between subtracting 100 and
   indexing the vignette directory. Preserve native Pin Hole (105). */
	.text
	.global vignette_slot
vignette_slot:
	cmp 9,d0
	bhi 1f
	cmp 5,d0
	beq 1f
	jmp slot_index
1:	jmp slot_return
