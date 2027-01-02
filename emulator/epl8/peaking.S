/* E126 lab only. Keep both startMFAssist callers on legal API values.
   The fixture supplies the setting reply and owns the private byte. */
	.text
	.global entry
entry:
	call get_setting,[d2,a2],24
	cmp 3,d0
	beq red
	cmp 4,d0
	beq yellow
	clr d1
	movbu d1,(selection)
	ret [],4
red:
	movbu d0,(selection)
	mov 1,d0
	ret [],4
yellow:
	movbu d0,(selection)
	mov 2,d0
	ret [],4

/* FF00: keep the E126 offsets already set up by each branch. PEN-F
   uses the positive gains for both packed colours. Only the red path
   needs to change which stock tail stores the gains. */
	.global white,black
white:
	movbu (selection),d0
	cmp 3,d0
	beq packed_red
	mov 0xffffff,d0
	jmp white_resume
packed_red:
	mov 0xff,d0
	jmp black_resume
black:
	movbu (selection),d0
	cmp 4,d0
	beq packed_yellow
	mov 0xffffff,d0
	jmp black_resume
packed_yellow:
	mov 0xffff,d0
	jmp black_resume
