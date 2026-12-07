# E-P1 Fn film looks, option B: Fn opens Live Control on a PICTURE MODE row (issue #18), design, 2026-12-07

Static design on top of `builds/e-p1-v24.json` (fw 1.4, block 0, runtime 0x6F191420 + offset). Nothing built into `builds/`, flashed or
committed. **V** = read from bytes or disassembly, **I** = inferred, **U** = unknown (camera). Builder, assembler sources and outputs
(scratch, not in the repo): `$SCRATCH/fnb/` with `$SCRATCH` = `/private/tmp/claude-501/-Users-ilia-Source-shuttertime-marketing/5869423d-1ecb-4f20-98bf-3f8149e0a18a/scratchpad`:
`build.py` (applies everything to v24 block 0, asserts every stock byte and every 0xFF range, writes `b0_fnb.bin` and `ops_fnb.json`),
`asm/h.s asm/j.s asm/fn.s` + `asmfix.py` (mn10300-elf-as plus PC-relative relocation fix, as `E-P1 SD loader/stage3/fix3.py`),
`test_nav.py` (simulates the Live Control up/down skip rule on the old and new state tables). `ops_fnb.json` (29 ops, `block` 0,
`expect` / `expect_sha256` = stock bytes) appended to the v24 op list applies with `tools/make.apply` and passes `tools/make.verify`
(block 0 equals `b0_fnb.bin`, sha256 `ad8be39a7640...`).

Owner's choice: Fn, when its assignment is the new value PICTURE MODE (174), opens Live Control with the cursor on a PICTURE MODE row
(bottom strip = the stock modes and the six film looks, value text = the names); ◀ ▶ changes Picture Mode; leaving Live Control returns to
shooting. Live Control opened with OK is **exactly stock** (no extra row, slot, page or arrow). Only in P/A/S/M.

## Short answer

1. **Row presence = the Live Control group count.** The PICTURE MODE row is the 13th item (row 13, after 122); the group record
   `{0x851, items, 12, flags}` at 0x6F4775AC keeps count 12 (u16 at **0x6F4775B4**). Every stock reader takes the count live from that record
   (V: right column 0x6F36CD7D `movhu (8,a0)`, page arrows 0x6F37656A `movhu (8,a0)`), so with 12 the column, the pages (2) and the arrows are exactly
   stock. The Fn stub writes **13** just before it opens Live Control and **12** right after the modal call returns. No RAM flag, no op-193 gate, no
   element 594 gate. (Rejected: the rc1 design with PICTURE MODE in row 3. Hidden by an op-193 gate it leaves a blank slot in the middle of page 1 and a
   third page, so Live Control would no longer look stock.)
2. **Clearing is deterministic.** Live Control is a *blocking* modal: 0x6F3B720E calls 0x6F3CF9E2 -> 0x6F3CFADE, which runs its own event loop and
   returns when the screen closes (OK/back, half-press, menu, the 8 s timer `0x6F351C97(5, 8000)` re-armed on each key, mode change). The stub restores the
   count on the instruction after that call, whatever the exit. Power-off with 13 set: the value is in segment A (0x6F34A000-0x6F4BE850, DMA-copied from flash
   by `uS2_2` at every normal start, `E-P1 focus peaking/code-space-hooks.md`), so it is 12 again at boot. It is **not** zero or 0xFF: the image value is 12.
3. **Navigation / open** (new state table, 14 states): row 13 is reached only from row 12 (down) and row 1 (up, the hidden ART selector). Both
   transitions use handler **H**: count 13 -> the stock up/down handler 0x6F3E346A, else return 4 = "repeat the key" (the mechanism stock uses for the hidden item
   35). Open handler **J** (state 0): count 13 -> go to item 174; else a remembered item 174 (left by the Fn session or by a power-off) -> 2000 = default row WB; else
   the stock body. `test_nav.py`: with count 12 the visit order is identical to stock in both directions; with 13 the cursor goes 122 -> PICTURE MODE -> WB.
4. **The Fn stub** replaces the code-0 return point 0x6F3B7938 of the Fn press handler (as the Opus-corrected hook). With setting 71 == 174 in P/A/S/M it
   calls `0x6F3B720E(a0 = ctx)`, the very routine the OK handler 0x6F3B7203 calls, from a subroutine that saves/restores everything. Everything else
   leaves through the stock "no function" tail 0x6F3B79CA, so stock values and OFF behave as before.
5. **Element ids:** 4003 = column cell, 593 = strip + value text (both as camera-tested in 2.3), **594** = the new Fn-screen name element (second pop-up
   of the dormant row 265). The candidates 827, 959, 1085 are NOT free: their slots point at real elements (0x6F4036E0, 0x6F419894, 0x6F41E11C). The only empty
   slots are 0, 3884-3934 (referenced by the shooting-mode table 0x6F4619BA), 4003, 4005, 4014 (4005/4014 have code references); 4003 cannot serve both the
   Live Control cell and the Fn name (different records).
6. Size: 2,534 B (1,832 B Live Control data + 338 B Fn data + 287 B code + 77 B of pointer/count fields and the 5-byte hook, 21 small ops), all in 0xFF space verified in
   stock and v24, no overlap with v24 ops, the IBIS stub 0x6F1B4800-0x6F1B481D (code ends 0x6F1B44DC), or the burst block 0x6F333800-0x6F334098 (data
   ends 0x6F332D28 / 0x6F3310B8).

## Unknown that decides option B: the Fn handler opens Live Control without the OK path's prelude (U)

Stock reaches 0x6F3B7203 only through a longer chain (the OK handler of the live-view state, e.g. 0x6F3C6DC7 -> `0x6F3557CE` UI-state change ->
0x6F3B6A9D -> 0x6F3B6B68 -> the loop of state 61, whose primary table 0x6F4B10A8 holds the OK->0x6F3B7203 record). Those handlers also test `0x6F354310(0x020000BF)`
(a held-key query), so a synthetic OK event (the Fn handler returning 0x02000004) would very likely be refused; that route was rejected. The stub instead calls the
last step directly. What it skips is the UI-state setting (0x6023E8E2 = 24 around the panel, 0x6F3557CE), display-page words 0x60243E48/4A and the state-61
loop. Unknown whether Live Control draws and behaves right without them. First camera check, and the fallback if it fails: replicate the prelude of
0x6F3B6B68 (UI state 24, `0x6F3CCE81(0)`) around the call, or open from the OK-handler continuation instead.

## What the stub reads (V)

* **ctx.** 0x6F3B720E needs `a0` = the dispatch context of the state loop (the OK handler passes its own `a0` through 0x6F3B7206). The Fn record sits in an
  8-byte event table, found by 0x6F3D81C2, which calls the handler with `calls (a2)` (0x6F3D8268) and a0 = the record. The context was saved by 0x6F3D81C2 at
  `(4,sp)` of its own frame, and that sp is unchanged at the `calls`. ABI (V, from the callee reads `(N+4,sp)` of 0x6F3CFADE and the `add -4,sp ... ret [],4`
  handlers): `call`/`calls` store the return PC in the slot `(0,sp)` of the caller, they do not push. So at the hook, sp = S - 4 (`movm [d2]`) - 8 (`add -8,sp`)
  = S - 12 and **ctx = `(16,sp)`**. The stub range-checks it (non-zero, `u16 (ctx+6)` in 1..40) and scans the context's table stack (`ctx+8+8*i`) for the
  generic modal table **0x6F4B9548** (pushed by 0x6F3CFADE for every modal screen): a screen is already open (Fn pressed inside Live Control) -> do nothing.
* **a0/args of 0x6F3B720E**: `a0` = ctx only. It also reads setting 34 (display style), calls 0x6F3B72C7, and if `(0x60243E4C) == 1` runs the modal
  `0x6F3CF9E2(0x02000085, item 39, a0 = ctx, a1 = 0)` (registry record 2 `{39, 30,34,33,32}` / `{39, 0, 0x6F4B717C, 0}`).
* **0x60243E4C != 1** (I): 0x6F3B72C7 sets it to 1 when the display-page words 0x60243E48/4A differ, or, when already non-zero, keeps it when the display-style
  predicate `0x6F34DE85(setting 34)` is non-zero (else clears it). With 4C != 1, 0x6F3B720E skips Live Control and opens the other panel
  (`0x6F37C4B9(13)`, `0x6F34DEE6(style)`, `0x6F34AD3A`, `0x6F37C4B9(14)`: the control-panel/display-style flow). The stub saves 4C, presets 1, calls
  0x6F3B72C7, and **bails out if it is not 1 after that** (no panel, no Live Control); it restores the saved value on every exit.
* **Remembered item** (setting 387 / 430 / 391, chosen by `0x6F3B823A` from `setting 412 & 15`: 3 -> 391, 5 -> 430, else 387; written by `0x6F3B8274` and by
  the up/down handler 0x6F3E346A): the stub does not set it (J goes to 174 when the count is 13). Opening writes 174 into it (0x6F3E3413 -> 0x6F3B8274), so the stub
  saves it before and writes it back after the modal if it is still 174 (if the user moved the cursor away, the new row stays remembered, as stock).
* **Fn handler tail**: `jmp 0x6F3B79CA` (pending word 0x60243E58 = 2000, `0x6F34AB05`, return d2 = 0 = no event), as the Opus hook. The Fn release (0x6F3B7A3C) then runs
  as for OFF.

## Edits on top of v24 (every row asserted by `build.py`; stock = v24 bytes)

| Address (block-0 offset) | Bytes | Stock / free | New | What |
|---|---|---|---|---|
| 0x6F1B4300 (0x0022EE0) | 20 | `ff x20` | `sha256 3a565fc3c50e..` | stub H (research_notes/E-P1 Fn film looks/option-b.md): handler of the moves into LC row 13 (row 12 down, row  |
| 0x6F1B4330 (0x0022F10) | 47 | `ff x47` | `sha256 925494c3d18b..` | stub J: Live Control open handler: count 13 -> go to PICTURE MODE; remembered item 174 otherwise -> default ro |
| 0x6F1B4400 (0x0022FE0) | 220 | `ff x220` | `sha256 409d950ae5fd..` | stub FN + SUB: Fn press, function code 0 path, Fn assigned 174 in P/A/S/M: open Live Control (0x6F3B720E, ctx  |
| 0x6F330F60 (0x019FB40) | 22 | `ff x22` | `sha256 cb212eddb539..` | Fn assignment (setting 71): value list with 174 (PICTURE MODE) before OFF, 11 entries |
| 0x6F330F78 (0x019FB58) | 204 | `ff x204` | `sha256 11af90a8b5b4..` | Fn assignment: op-52 current-value list of setting 71, 17 records (16 stock + {1,174,366}) |
| 0x6F331048 (0x019FC28) | 64 | `ff x64` | `sha256 d39e04c127fe..` | Fn assignment screen (element 1539): name list B copy, 16 entries (stock 15 + {174,594}) |
| 0x6F331088 (0x019FC68) | 48 | `ff x48` | `sha256 813102a39d83..` | element 594 data: name of the new Fn value on the assignment screen = text GUI 424 PICTURE MODE at 178,71 |
| 0x6F332600 (0x01A11E0) | 1832 | `ff x1832` | `sha256 8dfe783935c5..` | Live Control PICTURE MODE as row 13 (hidden by the group count 12), 1832 B: items, flags, 14 states (open hand |
| 0x6F36CEFA (0x01DBADA) | 4 | `621e466f` | `8429336f` | sub-op 103 (LC right column) item->element table -> copy + {174,4003} |
| 0x6F3B7938 (0x0226518) | 5 | `82aa00c905` | `dcc8cadfff` | Fn press handler 0x6F3B78E1, return point of call 0x6F361C5E: mov d0,d2 / cmp 0,d2 / bne -> jmp FN (the stub r |
| 0x6F429AE8 (0x02986C8) | 2 | `0f00` | `1000` | element 1539 list B: count 15 -> 16 |
| 0x6F429AF0 (0x02986D0) | 4 | `349a426f` | `4810336f` | element 1539 list B: pointer -> copy + {174,594} |
| 0x6F458C58 (0x02C7838) | 2 | `0d00` | `0e00` | element 4645 kind-11 list count 13 -> 14 |
| 0x6F458C60 (0x02C7840) | 4 | `188c456f` | `c029336f` | element 4645 kind-11 list -> copy + {174,4646} |
| 0x6F458DC4 (0x02C79A4) | 2 | `0d00` | `0e00` | element 4648 kind-11 list count 13 -> 14 |
| 0x6F458DCC (0x02C79AC) | 4 | `0a8d456f` | `f829336f` | element 4648 kind-11 list -> copy + {174,593} |
| 0x6F45B350 (0x02C9F30) | 4 | `d8e63f6f` | `a82b336f` | element 593 (pop-up of dormant row 265) -> PICTURE MODE strip + value text |
| 0x6F45B354 (0x02C9F34) | 4 | `b0e73f6f` | `8810336f` | element 594 (second pop-up of dormant row 265) -> the Fn name element |
| 0x6F45E898 (0x02CD478) | 4 | `f0a2456f` | `002b336f` | element 4003 (free) -> PICTURE MODE right-column cell |
| 0x6F460FC4 (0x02CFBA4) | 4 | `f0f9456f` | `780f336f` | op-52 entry 22 (setting 71): list pointer -> 17-record copy |
| 0x6F460FC8 (0x02CFBA8) | 4 | `10000000` | `11000000` | op-52 entry 22: count 16 -> 17 |
| 0x6F4775B0 (0x02E6190) | 4 | `7c75476f` | `0026336f` | LC group: items -> copy with 174 as the 13th item (the group count stays 12) |
| 0x6F4775B8 (0x02E6198) | 4 | `9475476f` | `1c26336f` | LC group: flags -> copy with 13 entries |
| 0x6F4775E4 (0x02E61C4) | 4 | `4875476f` | `1029336f` | screen 39 template: state map -> copy with row 13 |
| 0x6F477C54 (0x02E6834) | 4 | `0d000000` | `0e000000` | screen 39 (Live Control): 13 -> 14 states |
| 0x6F477C5C (0x02E683C) | 4 | `a472476f` | `3826336f` | screen 39: state table -> copy with row 13 (PICTURE MODE) |
| 0x6F477C60 (0x02E6840) | 4 | `f075476f` | `4829336f` | screen 39: item->state list (p3) -> copy + {174,13} |
| 0x6F4A4804 (0x03133E4) | 4 | `7afa496f` | `600f336f` | value record 71: list pointer -> 11-entry copy |
| 0x6F4A480C (0x03133EC) | 2 | `1400` | `1600` | value record 71: size 20 -> 22 bytes |

Stubs (source `asm/*.s`, assembled with `build/toolchain/bin/mn10300-elf-as`, relocations by `asmfix.py`; final bytes in `ops_fnb.json`):

H, 20 B at 0x6F1B4300:
```
.text
# H: transition handler for the two moves INTO row 13 (PICTURE MODE): row 12 down, row 1 up.
# Fn mode (group count 13): the stock up/down handler. Otherwise the row is hidden: return 4 = repeat the key (as stock does for item 35).
H:	movhu	(0x6F4775B4),d0
	cmp	13,d0
	beq	stock
	mov	4,d0
	retf	[],0
stock:	jmp	STOCKUD
```
J, 47 B at 0x6F1B4330:
```
.text
# J: open handler of LC state 0 (replaces 0x6F3E33C1). Same frame as stock: add -4,sp ... ret [],4 inside the stock body.
J:	add	-4,sp
	movhu	(0x6F4775B4),d0
	cmp	13,d0
	bne	nofn
	mov	174,d0
	jmp	OPEND1
nofn:	call	REMGET,[],4
	cmp	174,d0
	bne	stock
	mov	2000,d0
	jmp	OPEND1
stock:	jmp	OPENCB
```
FN + SUB, 220 B at 0x6F1B4400 (SUB at 0x6F1B4458):
```
.text
# FN: entered by jmp from 0x6F3B7938 (return point of call 0x6F361C5E = function code of key 13), replaying
# mov d0,d2 / cmp 0,d2 / bne 0x6F3B7940. Frame = stock handler frame (movm [d2] + 8 locals; `calls` stores the return PC in the slot (0,S)
# of 0x6F3D81C2, whose arg a0 = ctx was saved at (4,S)); sp = S-12, ctx at (16,sp).
FN:	mov	d0,d2
	cmp	0,d2
	beq	zero
	jmp	CODEPATH
zero:	mov	71,d0
	call	GETRAW,[d2,d3],12
	exthu	d0
	cmp	174,d0
	bne	out
	mov	65,d0
	call	GETDISP,[d2,d3,a2,a3],20
	exthu	d0
	cmp	0,d0
	bne	out
	mov	168,d0
	call	GETDISP,[d2,d3,a2,a3],20
	exthu	d0
	cmp	0,d0
	bne	out
	mov	174,d0
	mov	1,d1
	mov	1,a0
	mov	a0,a1
	call	GREY,[d2,d3,a2,a3],24
	exthu	d0
	cmp	0,d0
	bne	out
	mov	(16,sp),a0
	call	SUB,[d2,d3,a2,a3],24
out:	jmp	NOFN
	.balign	4
# SUB(a0 = ctx): open Live Control with the PICTURE MODE row.
SUB:	mov	a0,a2
	cmp	0,a2
	beq	done
	movhu	(6,a2),d1
	cmp	1,d1
	blt	done
	cmp	40,d1
	bgt	done
	mov	a2,a1
	add	8,a1
scan:	mov	(a1),d0
	cmp	0x6F4B9548,d0
	beq	done
	add	8,a1
	add	-1,d1
	bne	scan
	movhu	(0x60243E4C),d0
	mov	d0,d3
	mov	1,d0
	movhu	d0,(0x60243E4C)
	call	C72,[],4
	movhu	(0x60243E4C),d0
	cmp	1,d0
	bne	rest
	call	REMGET,[],4
	mov	d0,(4,sp)
	mov	13,d0
	movhu	d0,(0x6F4775B4)
	mov	a2,a0
	call	LCOPEN,[d2,d3,a2],16
	mov	12,d0
	movhu	d0,(0x6F4775B4)
	call	REMGET,[],4
	cmp	174,d0
	bne	rest
	mov	(4,sp),d0
	call	REMSET,[d2],8
rest:	mov	d3,d0
	movhu	d0,(0x60243E4C)
done:	ret	[d2,d3,a2,a3],24
```
Hook: 0x6F3B7938 `82aa00c905` (`mov d0,d2; cmp 0,d2; bne 0x6F3B7940`) -> `dcc8cadfff` = `jmp 0x6F1B4400` (rel32 from the instruction start). No branch or word targets
0x6F3B7938-0x6F3B793F (V); the 3-byte `jmp 0x6F3B79CA` at 0x6F3B793D becomes dead. The stub replays the three instructions; the same frame as stock.

Live Control data (1,832 B at 0x6F332600) is `lc/lc_pm.py` of the 2.3 study with PICTURE MODE last: items = stock 12 + 174, 14 states (row r = copy of its
item's stock state, links rebuilt, row 13 = a copy of WB's generic state, wrap 13 <-> 1, row 1 up and row 12 down -> row 13 with handler H, state 0 handler J), p3
`{174,13}`, table 43 `{174,4003}`, 4645 `{174,4646}`, 4648 `{174,593}`, icon/text lists, elements 4003 and 593 (same bytes as 2.3 apart from the state table). The group count
edit of lc_pm.py (12 -> 13) is NOT made.

Registers and frames: FN runs in the stock handler frame and uses d0/d1/a0/a1/d2 only (d2 saved by the prologue, restored by the stock tail's `ret [d2],12`); all its `call`s save
`[d2,d3,a2,a3]` as the stock call sites do. 0x6F3D81C2 needs a3 (event) and d2 (count) intact after the handler: SUB's frame (`[d2,d3,a2,a3],24`) saves a2/a3/d3. H uses d0 only
(the stock handler it jumps to reads no register input); J keeps the stock frame (`add -4,sp`, the stock body ends `ret [],4`).

## Camera checks (in this order)

1. Custom Menu B > Fn FUNCTION: ◀▶ reaches 11 values; the 11th draws "PICTURE MODE" at the name position (icon and description blank); select it; the row shows the Picture Mode icon. Every stock value still works (#37).
2. P mode, live view, Fn = PICTURE MODE: Fn opens Live Control with the cursor on PICTURE MODE (page 3 of the column: one icon in the first slot, up arrow), the strip lists the stock modes and the six looks, the name above the strip follows ◀▶, the live view/JPEG follows.
3. Leaving: OK or back, half-press, MENU, 8 s timeout: all return to live view. Then OK: **Live Control is stock** (2 pages, blank first slot, no PICTURE MODE; ▲▼ from 122 and from WB skip it without flicker or a page-3 flash; the cursor starts on the item remembered before the Fn session).
4. Fn in A, S, M. Fn in iAUTO, ART, SCN, movie: nothing. Fn pressed inside Live Control (opened with OK or with Fn): nothing. Fn held through the whole session, then released inside Live Control: no stray action.
5. States with the Fn handler but not plain live view (half-pressed, MF magnify, AF-frame move, the other two Fn states 0x6F4B3B7C / 0x6F4B3ED8): Fn must not open a broken screen. Display style with `0x60243E4C != 1` (INFO cycle): Fn does nothing.
6. Power-off with Live Control open: next start, OK gives the stock screen (count 12 from the image; remembered 174 -> default row WB).
7. If Fn misdraws or hangs: see the Unknown above (prelude).

Mutation testing and CRAP do not apply: no repository code changed; the builder and the stubs are scratch firmware bytes (the nav simulation and the `make.apply`/`make.verify` run are the checks).

## Independent verification (Opus)

2026-12-07, a second reader checked the design against the bytes: stock block 0 and the v24 / v25-ibis block 0 rebuilt in scratch with `tools/make.apply`.
Nothing was built into `builds/`, flashed or committed. Scratch: `$SCRATCH/fnb-opus/` (`build.py` builds the corrected set, `asm/rel.s` is the new
stub, `asmfix.py` now also handles the assembler's relaxation labels and ALIGN relocs, `test_nav.py` is extended, and `ops_25.json` holds the combined list).

**Verdict: CONFIRMED WITH CHANGES.** The Live Control data, the group-count design, H, J and the Fn-screen edits hold. Two things change. The code moves
out of the SD loader's runtime buffers. Live Control is also no longer opened by a direct call of 0x6F3B720E from the Fn press: the Fn **release** now runs
the stock OK handler, so the camera takes exactly the path OK takes.

### Discrepancies

| # | Design says | Bytes say | Fix |
|---|---|---|---|
| D1 | FN + SUB at 0x6F1B4400 (free) | 0x6F1B4400-0x6F1B4800 is the loader's 2-sector buffer `BUF` (loader6.s `.set BUF, 0xAF1B4400`; reads at 0x6F1B3090, 0x6F1B30C3 ...). H at 0x6F1B4300 sits right after the six name buffers 0xAF1B4210 + 40·i (descriptor table 0x6F1B4100, last one ends 0x6F1B4300) | All code moves to **0x6F1B4900** (H), **0x6F1B4920** (J) and **0x6F1B4960** (R + SUB, 212 B). This keeps it clear of 0x6F1B4800-0x6F1B4870 (IBIS stub and the IS-blink-mask stub 0x6F1B4840-0x6F1B4864). A sweep of every v25 stub for absolute writes found only 0xAF1B1BF0, 0xAF1B1D40, 0xAF1B1F10/11, 0xAF1B3920, 0xAF1B3960 (op), 0x6F1B3E80 (op), the names and BUF. No u32 or immediate anywhere in block 0 points into 0x6F1B4800-0x6F1B7000, 0x6F330F60-0x6F333800 or 0x6F334098-0x6F336000 (V) |
| D2 | Stock reaches 0x6F3B7203 through 0x6F3C6DC7 → 0x6F3557CE → ... with "UI state 24 around the panel" | 0x6F3C6DC7 (OK, shooting table 0x6F4B1988) runs the nested UI state 46 (or 1) through 0x6F3557CE. That state's entry is 0x6F3B6A2D (event 0x0200FFFF record 0x6F4AF25C): display style, 0x6F362814 save/clear, LV overlay calls 0x6F3B2782/2794/27B4. Then 0x6F3B6B68 runs. UI state 24 is set only around a **different** modal, 0x6F3D4BB2(ctx, 0x02000085, 14), and is restored before the state-61 loop. After the nested state returns, 0x6F3C6DC7 runs a long re-initialisation block (0x6F385F10, 0x6F3C5155, 0x6F398220 ... 0x6F3B859B). A direct 0x6F3B720E call skips all of this, so the UI state would still be the shooting state while LC is open, and the display would not be re-initialised after it closes | Use the stock path (below) |
| D3 | SUB ignores 0x6F3B720E's return | The return is an event: 1, or 0x04020060 for close codes 2/3. The dispatchers re-dispatch a non-zero handler return as the next event (0x6F3BA2C3 loop; 0x6F3D81C2: 1 = exit to that level) | R returns the OK handler's result through the stock tail |
| D4 | ctx at (16,sp), range check | V. In addition, the UI context is the singleton **0x60244248** (created by 0x6F3D817F, called once at 0x6F3D7F4D; debug dump 0x6F3D8548). The stub now requires equality | — |

### Live Control opening: decision

The OK handler cannot run from the Fn **press**: 0x6F3C6DC7 returns 0 while Fn is down (0x6F354310(0x0200000D) = 0 → 0x6F3B9141 gate), V. At the Fn
**release** that gate no longer applies. So the Fn release (0x6F3B7A3C), on its function-code-0 path, calls the stock OK handler 0x6F3C6DC7(a0 = ctx).
The group count is 13 around the call, and LC, SCP, UI state 46, display set-up and the re-init afterwards are all stock. The press stays fully stock
(174 → code 0 → 0x6F3B79CA: pending = 2000), so the hook at 0x6F3B7938 is dropped.

Hook **0x6F3B7A67** `82aa00c832` (`mov d0,d2; cmp 0,d2; beq 0x6F3B7A9C`) → `dcf9cedfff` (`jmp 0x6F1B4960`). Nothing branches into 0x6F3B7A67-6B (V).
R replays the three instructions (code ≠ 0 → 0x6F3B7A6C), else `d2 = SUB((12,sp))` and `jmp 0x6F3B7A9C`, the stock code-0 tail: pending 2000 → skip,
0x6F34AB05(0x6F4B11DC), 0x6F34ABFA(0x04020060), return d2. Frame: release handler = `movm [d2]` + `add -4,sp` after the dispatcher's `calls` at S,
so ctx (4,S) = (12,sp).

SUB(a0 = ctx) returns 0 (nothing done) unless all of the following hold:
1. ctx == 0x60244248, and depth (u16 ctx+6) is 1..40.
2. The **top** table (ctx + 8·depth) is **0x6F4B18A0**. Only the shooting state 11 function 0x6F3BA079 pushes it (registry 0x6F4BBE88 + 4·11, single reference
   0x6F3BA0A7). So no modal (0x6F4B9548) and no nested state is open. This also means a Fn release inside LC, which the 8-byte search can reach through the
   stack, does nothing.
3. Setting 71 = 174, 65 = 0 and 168 = 0 (P/A/S/M), and 0x6F35D71F(174,1,1,1) = 0.
4. The state's primary table 0x6F3BA35A() is **0x6F4B1988**, whose OK record is `{0x02000004, 1, 0x6F3C6DC7}` at 0x6F4B19E8. The other shooting tables
   (MF, AF frame ...) have other OK handlers.

Then: save REMGET (0x6F3B823A); count 13 → `calls 0x6F3C6DC7` → count 12 → if REMGET is still 174, write the saved value back with 0x6F3B8274; return the
handler's d0. Every call uses the stock call sites' register lists and frames. 0x60243E4C needs no handling: the stock path picks LC or SCP. If the
display style gives SCP, Fn opens SCP, the same as OK.

Source `fnb-opus/asm/rel.s`; bytes in `fnb-opus/ops_fnb.json`; disassembled at 0x6F1B4960-0x6F1B4A33 (V).

### Group count (V)

These readers take the count live from `(template[g])+8` (template from 0x6F362716): 0x6F36CD7D (column), 0x6F37656A (arrows), 0x6F391B4A and 0x6F3920D8
(group enable scans), 0x6F365BEE, 0x6F3687A6, 0x6F36CAC1, 0x6F3BCA7F, 0x6F3E1FFE and 0x6F3E1DD6. All of them loop `i < count` over items/flags, and
the new arrays equal stock in entries 0-11, so with 12 they behave as stock. 0x6F391BAF (item of the current state) indexes `items[row-1]` without the
count; the 13-entry copies cover row 13. 0x6F3E1DD6 snapshots `count + 1` entries of 8 B into 96-B slots (0x601... + 96·level). Stock LC (12) would already
exceed 96 B, so it is not used for screen 39 (I: callers are the state-116 function 0x6F3E1C8B and 0x6F3E3A28).
Transition handlers are called with `calls (a1)` (0x6F3912DC), so H's `retf [],0` is valid; stock 0x6F3D853A does the same. REMGET zero-extends (0x6F3B8270),
so J's `cmp 174` is valid. J's targets 0x6F3E33CB / 0x6F3E33D1 sit in the stock frame (`add -4,sp ... ret [],4`). `test_nav.py`, extended to every
start row and to item 35 shown (ART/SCN) as well as hidden: with count 12, every walk equals stock (pass).

### Element ids (I, as before)

594 is free as an element. Its only element use is the pop-up field of the dormant row 592 (0x6F3FE680). `mov 594,d2` at 0x6F37E2A8 is a bit-mask constant
for 0x6F37E24F, not an element. The other u16 594s are text ids in op-72 / type-3 records. 4003 and 593 are as shipped in 2.3 (camera-tested). The Fn
screen list B copy has 16 entries ({174,594}), and the value list has 11 (9 functions, 174, OFF).

### Combined list

`$SCRATCH/fnb-opus/ops_25.json` = `builds/e-p1-v25-ibis.json` ops (153) + the corrected option B (29) = 182 ops. `tools/make.apply` + `make.verify`:
no failures. Block 0 = v25 + option B exactly. File sha256 `8ea94039ac0c01e0...` (scratch only, not pinned). It does not touch 0x6F350C34 (IS-blink hook) or
0x6F1B4800-0x6F1B4870.

### Camera checks (priority order)

1. P, live view, Fn = PICTURE MODE: **press and release** Fn. LC opens on PICTURE MODE (page 3 of the column). If nothing happens, either the OK handler still
   sees Fn as down at release (0x6F3545A6), or the top table is not 0x6F4B18A0. Fallback: the design's direct 0x6F3B720E call, from R.
2. Leave LC with OK, half-press, MENU and the 8 s timeout: each returns to a clean live view. Then OK: LC is stock (2 pages, no PICTURE MODE; ▲▼ wrap as
   stock; it opens on the item remembered before).
3. With the display set to SCP: Fn does what OK does.
4. Fn inside LC / SCP / menus, in MF magnify or AF-frame mode, and in iAUTO / ART / SCN / movie: nothing happens. Stock Fn values are unchanged.
5. Custom Menu B > Fn FUNCTION: 11 values, the 11th named PICTURE MODE.
6. Power off with LC open (Fn-opened): next start, OK gives stock LC.

No repository code changed. Mutation testing and CRAP do not apply (firmware bytes; the checks are `build.py` asserts, `test_nav.py` and make.apply/verify).
