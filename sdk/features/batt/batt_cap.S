/* #42 stage A capture (docs/specs/issue-42-battery-percentage.md 4.1). The 6 entry bytes of the stock battery check
 * 0x6F1E0FA5 (d0 raw A/D u16, d1 mode; both callers enter it with `call 0x6F1E0FA5,[d2],8`) become `jmp batt_cap; nop`.
 * The stub replays them exactly and records raw, mode and a sample counter (batt.c). Rules (the battery task runs it, and
 * the kernel range also holds it on the updater path): only d0, d1, d2 (the call saved d2; d0 is reloaded at both exits
 * before it is read: 0x6F1E09B9 starts with `mov 11,d0`, 0x6F1E1CB0 with `movhu (0x601F34A8),d0`), no call, no write
 * outside its own four bytes, and the replayed `cmp 1,d1` is the last instruction that sets the flags of the `bne`. */
	.section .battcap,"ax",@progbits
	.global	batt_hook
batt_hook:
	jmp	batt_cap
	nop

	.section .text.batt_cap,"ax",@progbits
	.global	batt_cap
batt_cap:
	mov	d0,d2                      /* replay */
	movhu	d0,(_batt_raw)
	extbu	d1                         /* replay */
	movbu	d1,(_batt_mode)
	movbu	(_batt_seq),d0
	inc	d0
	movbu	d0,(_batt_seq)
	cmp	1,d1                       /* replay */
	bne	1f
	jmp	BATT_CHK_EQ1               /* 0x6F1E0FAB */
1:	jmp	BATT_CHK_NE1               /* 0x6F1E0FB3, the replayed bne's target */
