/* E085. MOV prepares the next private plane; DISPLAY decides whether
   the current native AF plane is blank before it writes the register.
   The stock shadows, allocator and layer-enable logic stay in charge. */
	.am33_2
	.text
	.global tick,commit
tick:
	add -12,sp
	call _prepare,[],0
	add 12,sp
	jmp loader

/* Replaces just the store at 6e8904c3. The following instruction reloads
   d0. Save the other call-clobbered registers and the return address. */
	.balign 4
commit:
	add -28,sp
	mov d1,(12,sp)
	mov a0,(16,sp)
	mov a1,(20,sp)
	mov mdr,d1
	mov d1,(24,sp)
	call _choose,[],0
	mov d0,(0x9a900040)
	mov (24,sp),d1
	mov d1,mdr
	mov (20,sp),a1
	mov (16,sp),a0
	mov (12,sp),d1
	add 28,sp
	jmp resume

	.global _picture
_picture:
	add -12,sp
	mov 0x9481,d0
	mov 0,a0
	clr d1
	call getter,[d2,d3],12
	extbu d0
	ret [],12

#ifdef WITH_BATTERY
#include "battery.S"
#endif

#ifdef WITH_MENU
	.global _setting
_setting:
	add -12,sp
	call info_get,[d2,d3],16
	ret [],12
#endif
