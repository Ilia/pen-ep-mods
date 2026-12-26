# E085 lab only. Chain the last constructor and use the guest's event slot.
# The original constructor returns via MDR. Nested calls replace it.
	.text
	.globl init
init:
	add -4,sp
	mov fn,a0
	call SET_HOOK,[],0
	call ENABLE,[],0
	add 4,sp
	mov (sp),d0
	mov d0,mdr
	jmp STOCK_INIT

# The press can move into Live Control before the release arrives.
# Pair only a translated press. Leave CUSTOM in menus alone.
fn:
	cmp 0x0200000b,d0
	beq press
	cmp 0x0201000b,d0
	bne out
	movbu (paired),d1
	cmp 1,d1
	bne out
	clr d1
	movbu d1,(paired)
	mov 0x02010004,d0
out:	rets
press:
	movbu (0x607147a8),d1
	cmp 2,d1
	bne out
	add -4,sp
	mov 0x3162,d0
	clr d1
	mov 0,a0
	mov 169,a1
	call PRM_SET,[d2,d3,a2],16
	mov 0x92b2,d0
	clr d1
	mov 0,a0
	mov 169,a1
	call PRM_SET,[d2,d3,a2],16
	add 4,sp
	mov 1,d1
	movbu d1,(paired)
	mov 0x02000004,d0
	rets
paired: .byte 0
