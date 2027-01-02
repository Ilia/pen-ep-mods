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

#ifdef SMOOTH_METER
	/* The caller at 6f013471 has already saved d2,d3,a2,a3. Its
	   (36,sp) points to the layout's bitmap rows. Restrict this to
	   the shooting bracket, not the same graphic in target selection. */
	.section .bracket,"ax"
	cmp 0xaf989e5c,a1
	bne native_draw
	mov (76,sp),a2
	mov (a2),d2
	cmp 0x6f16dc40,d2
	beq shooting_row
	cmp 0x6f176f5c,d2
	beq shooting_row
	cmp 0x6f17ba48,d2
	bne native_draw
shooting_row:
	mov (0x60575e04),a2
	cmp 0,a2
	beq native_draw
	movbu (5,a2),d2
	cmp 1,d2
	bne native_draw
	mov d0,d2
	mov d1,d3
	mov a0,a2
	mov a1,a3
	mov 7041,d0
	call info_get,[d2,d3],16
	cmp 1,d0
	beq omit_bracket
	mov d2,d0
	mov d3,d1
	mov a2,a0
	mov a3,a1
native_draw:
	jmp stock_bitmap
omit_bracket:
	ret [d2,d3,a2,a3],40

	/* The stock null test at 6e8904be skips commit and the layer
	   enable together. Keep its normal path for every native buffer. */
	.org 0x60,0xff
	mov (a0),d0
	cmp 0,d0
	beq no_native
	jmp native_store
no_native:
	add -28,sp
	mov d1,(12,sp)
	mov a0,(16,sp)
	mov a1,(20,sp)
	mov mdr,d1
	mov d1,(24,sp)
	call _held_frame,[],0
	mov (24,sp),d1
	mov d1,mdr
	mov (20,sp),a1
	mov (16,sp),a0
	mov (12,sp),d1
	add 28,sp
	cmp 0,d0
	beq withdrawn
	mov d0,(0x9a900040)
	jmp resume
withdrawn:
	jmp skip_frame
#endif

#ifdef NATIVE_LABELS
	/* After the stock palette upload, before DISPLAY releases its hold.
	   The caller returns with retf. Restore its MDR and displaced load. */
	.section .osd_entry,"ax"
	/* Avoid a call on the stock path. After the last active frame,
	   still service dirty[0..1] and the palette until both are clear. */
	mov (_active),d0
	cmp 0,d0
	bne labels_active
	mov (0x6ea75038),d0
	cmp 0,d0
	beq labels_done
labels_active:
	add -16,sp
	mov mdr,d0
	mov d0,(12,sp)
	/* DISPLAY saved the palette upload record at its original (sp). */
	mov (16,sp),d0
	call _publish_labels,[],0
	mov (12,sp),d0
	mov d0,mdr
	add 16,sp
labels_done:
	mov (0x6034cbe8),d0
	jmp after_labels
#endif
