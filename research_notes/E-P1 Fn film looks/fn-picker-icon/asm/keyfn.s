	.text
# Key function of the op-52 table entry for setting 71 (Fn FUNCTION) at 0x6F460FCC, replacing 0x6F36331E ("65535 = default key").
# Called by the op-52 handler 0x6F3633C4 as calls (entry+12) with a0 = the element record, d0 = its argument; d0 = key out
# (65535 = the handler reads the setting itself, as for every stock value). Same frame as the stock key function 0x6F363327
# (movm [d2] / add -4,sp ... ret [d2],8) and the same raw getter call as there (0x6F34CA1E, 12 byte frame).
# Fn FUNCTION == 174 (PICTURE MODE): key 35, whose list record {1,35,711} draws element 711 (stock: blank, GUI 730; now the
# Picture Mode icon bound to item 71). Key 35 is not a selectable Fn value on the E-P1, so no stock value is affected.
K:	movm	[d2],(sp)
	add	-4,sp
	mov	71,d0
	call	GETRAW,[d2,d3],12
	exthu	d0
	mov	65535,d2
	cmp	174,d0
	bne	out
	mov	35,d2
out:	mov	d2,d0
	ret	[d2],8
