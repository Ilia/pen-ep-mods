/* Test double for the camera: stands in for the stock functions the #92 code calls or hooks. Each is entered the way stock
 * is (`call F,[regs],N`), forwards to C in the harness, CLOBBERS every register its stock caller saved (so a thunk or hook
 * that fails to save them shows), and leaves with the matching `ret [regs],N`. */
	.set	LOG, 0x60300000
	.set	JUNK, 0x0BADF00D

	.macro	CLOB
	mov	JUNK,d2
	mov	JUNK,d3
	.endm

	.text
/* settings getter 0x6F1C0401 (d0 tag, d1 index, a0 0); [d2,d3],12 -> d0 */
	.global	FW_PRM_GET
FW_PRM_GET:
	mov	a0,d2
	mov	d2,(_fake_a0)
	call	_fake_get,[],0
	CLOB
	ret	[d2,d3],12

/* settings setter 0x6F1C044E (d0 tag, d1 index, a0 0, a1 value); [d2,d3,a2],16 */
	.global	FW_PRM_SET
FW_PRM_SET:
	mov	a0,d2
	mov	d2,(_fake_a0)
	mov	a1,d2
	mov	d2,(_fake_val)
	call	_fake_set,[],0
	CLOB
	mov	JUNK,a2
	ret	[d2,d3,a2],16

/* the stock function ALL RESET calls at 0x6F38D507 (`call ...,[],4`): records the four registers it was entered with */
	.global	FW_RESET_STOCK
FW_RESET_STOCK:                 /* touches only d0, d1 (the stock function saves nothing: frame 4) */
	mov	d0,(LOG+0x60)
	mov	d1,(LOG+0x64)
	mov	a0,d0
	mov	d0,(LOG+0x68)
	mov	a1,d0
	mov	d0,(LOG+0x6C)
	mov	(LOG+0x70),d0
	inc	d0
	mov	d0,(LOG+0x70)
	mov	0x7777,d0
	ret	[],4

	.global	SD_BODY
SD_BODY:
	mov	(LOG+0x74),d2
	inc	d2
	mov	d2,(LOG+0x74)
	CLOB
	mov	JUNK,a2
	mov	JUNK,a3
	ret	[d2,d3,a2,a3],20

	.global	PEAK_BODY
PEAK_BODY:
	mov	(LOG+0x78),d2
	inc	d2
	mov	d2,(LOG+0x78)
	CLOB
	mov	JUNK,a2
	mov	JUNK,a3
	ret	[d2,d3,a2,a3],20

	.global	LV_BACK
LV_BACK:                        /* the rest of 0x6F52FB4E: its own ret [a2],12; the replayed bytes must have run */
	mov	a0,d1
	mov	d1,(LOG+0x7C)      /* a0 = a2 + 4 after the replay (a2 = sp+4) */
	mov	d0,(LOG+0x80)      /* the event-flag id */
	ret	[a2],12

	.global	UPDATE_CHECK_NEXT
UPDATE_CHECK_NEXT:
	mov	(LOG+0x84),d0
	inc	d0
	mov	d0,(LOG+0x84)
	ret	[],4

/* _run_*: run a call with sentinels in d2 d3 a2 a3 the way its caller would, store the registers after it at
 * LOG+0x100.. and sp before/after at LOG+0xF0/0xF4, return the callee's d0 (d0, d1 are the C arguments, passed on). */
	.macro	PRO
	movm	[d2,d3,a2,a3],(sp)
	add	-4,sp                 /* the free word a caller owes a callee at (0,sp) */
	mov	sp,a0
	mov	a0,d2
	mov	d2,(LOG+0xF0)
	mov	0x11111111,d2
	mov	0x22222222,d3
	mov	0x33333333,a2
	mov	0x44444444,a3
	.endm
	.macro	EPI
	mov	sp,a0
	mov	a0,d1
	mov	d1,(LOG+0xF4)
	add	4,sp
	mov	d2,(LOG+0x100)
	mov	d3,(LOG+0x104)
	mov	a2,d1
	mov	d1,(LOG+0x108)
	mov	a3,d1
	mov	d1,(LOG+0x10C)
	ret	[d2,d3,a2,a3],16
	.endm

	.global	_run_get
_run_get:
	PRO
	call	_cfg_get,[],0
	EPI
	.global	_run_set
_run_set:
	PRO
	call	_cfg_set,[],0
	EPI
	.global	_run_reset
_run_reset:
	PRO
	call	_cfg_reset,[],0
	EPI
	.global	_run_tick
_run_tick:
	PRO
	call	_hook_tick,[],0
	EPI

/* the start-up stub and the live-view hook, entered as in the camera */
	.global	_run_start
_run_start:
	PRO
	call	s0_startup,[],4
	EPI
	.global	_run_lv
_run_lv:
	PRO
	call	s0_lv,[a2],12
	EPI

/* the ALL RESET stub, entered by `call cfg_reset_hook,[],4` with d0, d1, a0, a1 set; returns the stock fake's 0x7777 */
	.global	_run_stub
_run_stub:
	PRO
	mov	0xA0A0A0A0,d0
	mov	0xB1B1B1B1,d1
	mov	0xC2C2C2C2,a0
	mov	0xD3D3D3D3,a1
	call	cfg_reset_hook,[],4
	EPI

