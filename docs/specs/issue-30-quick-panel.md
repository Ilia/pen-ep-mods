# Spec: issue #30, customisable quick-access panel (CT-03): `e-p1-v26-qpanel`

Issue: https://github.com/Ilia/pen-ep-mods/issues/30 (CT-03, with the acceptance criterion folded in from #37 / CT-10). Prerequisites in the issue: CT-01 (#28, `issue-28-fn-builder.md`) and CT-10 (#37).
Related: #66 (`issue-66-aspect-fn.md`, its L mode is a one-row panel of the same kind), #28 (shared Fn builder), #31 / #32 / #29 (other buttons), #67 (card text-file loader, stage 2).
Date 2026-12-08. Static research, nothing built, nothing flashed. Labels: **V** read from the bytes (address given) or a verified note, **I** inferred, **U** needs a camera measurement or an owner choice.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. "ar5p op N" = index N in `builds/e-p1-v26-ar5p.json` (352 ops). Prototype (scratch, not in the repo; the rules are written out in 3.3): `gen_panel.py`, `build_qp.py`, `check_qp.py`, `asm/qp.s` under `/private/tmp/claude-501/-Users-ilia-Source-shuttertime-marketing/5869423d-1ecb-4f20-98bf-3f8149e0a18a/scratchpad/research/30/`.

## 1. Goal and acceptance (from the issue)

Fn opens a short panel of shooting actions chosen from a bounded list. ▲ ▼ move, ◀ ▶ change the value, OK confirms, half-press / MENU / mode change / playback leave. No film editor, no LUT actions, no new unsafe state.

| ID | Criterion (CT-03-AT) | Pass if |
|---|---|---|
| AT1 | Open with Fn, first / last, select, cancel, half-press, mode change, playback; disabled actions omitted or explained; shutter response preserved | panel shows the configured rows in order; ▲ on the first row reaches the last and ▼ on the last reaches the first; ◀ ▶ change the value at once and the stock menu / SCP show the same value; OK closes; half-press, MENU, 8 s idle, mode dial and playback close it with no hang; a greyed row looks and behaves as in the stock OK Live Control (explained by the stock grey, D6); the next half-press + shutter takes a photo as on stock |
| AT1b | Cancel | decided in D3 (default: live apply, every exit keeps the values, as the stock Live Control) |
| AT2 | Negative / fallback | Fn set to any stock value, PICTURE MODE or an unbuilt value behaves as in ar5p; in iAUTO, ART, SCN, movie, menu, playback, Live Control, magnify, during half-press: Fn does nothing, no hang, no other setting changed; a bad / missing list falls back to the default list (stage 2) |
| AT3 | Regression | `docs/camera-checklist.md` rows 1-13; stock OK Live Control opens normally after a panel session (no stale PICTURE MODE row); `tools/photo_check.py` 0 errors |
| AT4 | Evidence | sha256 of stock and build, readings, open items in `research_notes/E-P1 quick panel/README.md` |
| CT-10 | (folded in from #37) | with the panel unassigned every button and dial acts as stock; the panel is one opt-in Fn value, no stock function replaced |

Non-goals: film editor, LUT authoring actions, new menu rows, a new persistent setting (FR2), other buttons (#29 / #31 / #32), actions that have no Live Control row (exposure compensation, peaking, zebra, lens: each needs its own strip elements).

## 2. Facts (reuse, do not re-derive)

| Fact | Where | Label |
|---|---|---|
| Stock Live Control (LC) is screen 39: descriptor 0x6F477C54 `{13, template 0x6F4775BC, states 0x6F4772A4, p3 0x6F4775F0, 0x6F4775EC, 0}`; group `{0x851, items 0x6F47757C, 12, flags 0x6F477594}`; items `35 12 2053 429 396 14 24 9 2 36 362 122` | stock bytes | V |
| States are 52 B (13 u32): `{ev,h}` x6 = up, down, left, right, catch-all, end, then element 0x140. Row r (r = 2..11) = up `0x200000|r-1` / down `0x200000|r+1` with 0x6F3E346A, left / right `0x200000|r` with 0x6F3E355D / 0x6F3E34E8, catch-all `FFFF -> 0x6F3E36B2` (OK: returns 2 = leave). Only row 1 (item 35: 0x6F3E3642 / 0x6F3E35D2) and row 12 (item 122: OK = 0x6F3E36D1) differ. State 0 = open, field [6] = target row, handler 0x6F3E33C1 | stock dump, disassembly | V |
| The handlers work on the **item of the current row** (0x6F3E33B8 / 0x6F391BAF), not on the row number; the only item special cases are 35, 14, 36 and 122 (0x6F3E3413 / 0x6F3E346A). So a group made of generic items in any order works | disassembly | V |
| Column cell, strip and background are looked up by **item id**: table 43 (0x6F36CEFA imm32 -> ar5p copy 0x6F3326C4), lists of elements 4645 / 4648. ar5p has entries for 12, 2053, 429, 396, 14, 9, 24, 2, 36, 362 (stock) and 174 (v25). Checked on the prototype image: every item of the default list resolves in all three | ar5p b0 | V |
| v25 / ar5p Fn path: hook 0x6F3B7A67 -> R 0x6F1B4900 (value code != 0: stock; code 0: GATE 0x6F332B00; non-zero -> flag 0xAF1B4AA0 = 0x5A + post OK 0x02000004). OK hook 0x6F3C6DC7 -> H 0x6F1B494C: flag 0x5A -> GATE again, then BODY 0x6F332B88 with d0 = GATE's return, else stock. R and H only test d0 != 0 and pass d0 on (so a pointer is a valid return) | disassembled from ar5p | V |
| BODY 0x6F332B88-0x6F332C6D: saves 387 / 391 / 430 and (0x60244C16), writes the item into the three with 0x6F39524F, swaps descriptor words +0 (count), +4 (template), +8 (states), +12 (p3), `calls 0x6F3C6DC7`, restores all with no branch between the call and `ret [d2,d3,a2,a3],40`. Camera-passed for PICTURE MODE (rc6, v25) incl. power-off with the menu open | ar5p; NOTES 2026-12-07 | V |
| One-row v25 data at 0x6F332600 (ar5p op 169): items `{174}` 0x6F332602, group 0x6F332608, template 0x6F332618 (word 0 = group, word 9 = 1, word 10 = state map), state map 0x6F332648, states 0x6F332650 (state 0: field [6] = 1; row 1: up / down `FFFF`, left / right stay), p3 0x6F3326B8 | dumped | V |
| Engine exit: the row handler 0x6F3E36B2 returns 2 (OK); the LC mode table 0x6F4BE360 maps events 3, 0x3010005, 0x2000083, 0x2000085 to 0x6F3D853A = return 1. The engine loop ends on 1 or 2 (0x6F391785) and returns it; OKH returns the modal result in d0 (0x6F3C6F8B-0x6F3C6FDB). **Which physical key gives which exit value is not decoded** | disassembly | V (code), U (key mapping) |
| Right column: page size 6, paging `(count + 5) div 6`, count read live from the template copy (group +8); strip shows 7 values (5 for item 14) | live-control.md | V |
| Fn value ids absent from the function table 0x6F3E94B0: 174, 175, 176, 388, 396, **177** (52 records re-read). 178 is stock | table read | V |
| #28 (shared Fn builder): hook 0x6F3B7A67 -> `DISP`; a value **not in FNTAB chains to R** (`jmp 0x6F1B4900`), so a modal value needs no FNTAB row; handlers must not open a modal screen, so the panel stays on the R / GATE / BODY path | `issue-28-fn-builder.md` s3.2 | V |
| #28 vetted donors: R 337, 343, 712, 334 (taken by #50 / #51 / #66 / #71); **335 (dead value 0) spare**; B donors 2262, 2263, 1565, 1564 (taken). No B donor is left | #28 s2.2 | V |
| Dormant elements 600 / 601 = `{8,45,220,16,730,0xFF00,266,1}` (setting 266's never-shown row; slots 0x6F45B36C / 0x6F45B370, stock `38ea3f6f` / `68ea3f6f`). #66 asked for 600 only after #28 (its 601 is not needed) | #66 s2, #28 s5; dump | V (bytes), I (dormant) |
| Texts: English text 536 (GUI 592) is `4"x6"` (print size), record at block-1 0x21F016, 16 B, 5 chars. Not claimed by any spec (aspect uses 534 / 535 / 537, #50 / #51 use 456). "PANEL" fits (record `0500 0100 'PANEL' 0000` = 16 B) | block 1 decode | V (bytes), I (unreferenced by UI beyond the print menu) |
| Free space: 0x6F331800-0x6F331FFF (2,048 B) is 0xFF in stock; **no op of any `builds/*.json` touches it**; no 32-bit word (0x6F / 0xAF / 0x2F / 0xEF alias) and no `dc` / `dd` rel32 points into it; no spec claims it (#28 owns 0x6F331400-0x6F3317FF, #76 0x6F3310C0-0x6F3313FF, #66 0x6F332B00-0x6F3331FF, #71 0x6F333500+) | scans 2026-12-08 | V |
| Card text file read: `fw_read_file` = `call 0x6F1BC9E7,[d2,d3,a2,a3],76` (cmd 0x72) at the second mounted pass of the mov-task wrapper 0x6F52FB4E; an 8.3 file in a new folder is the pattern of `LOOKS/` and `LENS/` | #67 s3.1, s5 | V (as #67 cites it), I (stage 2) |

## 3. Design

### 3.1 What the panel is

The stock Live Control with **its own item list**, opened by Fn, reusing the camera-passed v25 mechanism (Fn release -> R -> GATE -> posted OK -> H -> BODY -> stock OK handler -> modal run). Every key, redraw, grey rule and exit is the stock one. Only the data changes: items, flags, group, template, state map, 52-byte states, p3 (3.3).

| Piece | Choice |
|---|---|
| Trigger | new Fn FUNCTION value **177** "PANEL" (opt-in; D4). Not in the function table, so stock code 0; #28's DISP chains it to R |
| Bounded action list | the items that already have a full strip: **ISO 9, WB 12, DRIVE 2053, METERING 2, PICTURE MODE 174, ASPECT 396, QUALITY 14, FLASH 24, AF 36, FACE 362, IS 429**. Not allowed: 35 and 122 (special rows), 157 (movie). The builder rejects anything else |
| Default list (6 rows, one page) | ISO, WB, METERING, DRIVE, PICTURE MODE, ASPECT (D2) |
| Rows | 1..11 (one page of 6, then pages with the stock arrows) |
| Opens on | row 1 (BODY writes the first item as the remembered item and restores the three settings after the run: v25 behaviour) |
| Configure | stage 1: the list is a builder parameter (new spec file per list). Stage 2: `PANEL/PANEL.TXT` on the card (3.6). An on-camera editor is rejected: no spare persistent setting (only 265 / 279 as one byte each, #50 uses 265) and no editing UI |
| Persistence | none added (FR2). The Fn assignment is setting 71. Stage 2: the card file is the persistence |
| Cancel | D3 |

### 3.2 Records and the two hooks

A record `REC` (20 B) says what BODY swaps in: `{u32 states_count, u32 template, u32 states, u32 p3, u16 item0, u16 0}`. GATE returns a **pointer to REC** (or 1 for PICTURE MODE, mapped to REC_PM), 0 = refuse.

| Piece | Where | What |
|---|---|---|
| Hook G | 0x6F332B37 (GATE: `cmp 174,d0; bne 0x6F332B82`, 6 B `fac8ae00c947`) | `jmp EXT` + nop (`dc09edffffcb`). EXT: 174 -> `jmp 0x6F332B3D` (stock path, returns 1); 177 -> settings 65 and 168 == 0 (0x6F394668), `0x6F3BA35A() == 0x6F4B1988`, return REC_QP (no grey test: rows grey themselves); else `jmp 0x6F332B82` (refuse). The depth / ctx / top-table checks above the hook still run (V) |
| Hook B | 0x6F332B88 (BODY entry: `mov a0,a2; clr d3; mov 387,d0`, 5 B `920c2c8301`) | `jmp BODYX` (`dc04edffff`). BODYX = BODY re-written record-driven: `cmp 1,d0; bne +; mov REC_PM,d0; mov d0,a3`, `movhu (16,a3),d1` before each of the three `0x6F39524F(387 / 391 / 430, item)`, descriptor words loaded from `(a3) / (4,a3) / (8,a3) / (12,a3)`; the rest (saves, `calls 0x6F3C6DC7`, restore constants 13 / 0x6F4775BC / 0x6F4772A4 / 0x6F4775F0, restores, `ret [d2,d3,a2,a3],40`) is unchanged and still has no branch between the call and the `ret` |
| Check | the diff of ar5p BODY against BODYX is exactly: 4 new instructions at the start, 3 x (`mov 174,d1` -> `movhu (16,a3),d1`, moved before the `mov imm,d0`), 4 descriptor immediates -> loads (V, run on the prototype) | V |
| a3 | free in BODY, saved and restored by the `call [d2,d3,a2,a3],40` frame and by every callee that uses it (the same assumption BODY makes for a2 / d3) | I |

REC_PM = `{2, 0x6F332618, 0x6F332650, 0x6F3326B8, 174}` (the v25 one-row data, untouched). So PICTURE MODE runs the same bytes as before except the two entry jumps (regression test, simulator).

### 3.3 Panel data (builder rule, N = 1..11, items unique and in the bounded list)

All 4-aligned, one 0xFF-run blob, order: items, flags, group, state map, template, states, p3.

| Part | Content |
|---|---|
| items | pad u16 0 (0x6F391BAF reads items[-1] at state 0), then N x u16 |
| flags | N x u16 = 1 |
| group (16 B) | `{0x851, &items[0], N, &flags}` |
| state map | (N+1) x u32: `0x10000 | (r << 8)`, r = 0..N |
| template (48 B) | stock template 0x6F4775BC with word 0 = group, word 9 = 1, word 10 = state map |
| states | (N+1) x 52 B. State 0 = stock state 0 with field [6] = 1. Row r = stock row 2 (WB) with up = `0x200000 | (N if r == 1 else r-1)`, down = `0x200000 | (1 if r == N else r+1)`, left = right = `0x200000 | r` |
| p3 | u16 pairs `{2129,0}`, `{item_r, r}` for r = 1..N, `{2000,0}` |
| REC_QP | `{N+1, template, states, p3, item_1}` |

Default list (V on the prototype, built on the v25 image): 516 B at 0x6F331980: items 0x6F331980, flags 0x6F33198E, group 0x6F33199C, state map 0x6F3319AC, template 0x6F3319C8, states 0x6F3319F8, p3 0x6F331B64. REC_QP = `07000000 c819336f f819336f 641b336f 09000000`. A 11-row panel is 836 B. Budget: 0x6F331980-0x6F331CFF (896 B).
Checked on the prototype (`check_qp.py`): the walk from state 0 reaches row 1; ▼ visits 1..6 and wraps to 1; ▲ wraps 1 -> 6; every row's left / right / OK / element fields equal stock row 2's; p3 maps each item to its row; every item resolves in table 43 and the 4645 / 4648 lists. The same generator with the stock items minus 35 / 122 reproduces stock rows 2..11 field by field.

### 3.4 Fn value, name and row (consumer of #28)

| Piece | Content |
|---|---|
| Value | 177, last before OFF in #28's list (`... 174 175 396 388 176 177 2000`). #28's list has 15 slots; 177 makes 16 (the size / list builder must allow it, D1) |
| Descriptor for #28's builder | `{"value":177, "handler":null, "modal":"qpanel", "item":0, "name_gui":592, "row_gui":592}`: no FNTAB row (DISP chains to R), R pair `{1,177,335}` (donor element 335, spare), B pair `{177,601}`, no A, no C |
| Row value (R donor 335) | element 335 (0x6F3F4F88): GUI word at 0x6F3F4F90 `da02` -> `5002` (592). Its dead pair `{1,0,335}` is deleted by #28's rule |
| Name (B) | element id **601** (dormant, slot 0x6F45B370): new 48 B element `{3, 592, 178, 71, ...}` = ar5p element 594 with GUI 424 -> 592, at 0x6F331E00; slot `68ea3f6f` -> `001e336f` |
| Text | block 1 0x21F016, 16 B: `0500010034002200d700360022000000` -> `05000100500041004e0045004c000000` ("PANEL"). English only: other languages show `4"x6"`'s own word in that slot, as with the other in-place texts |
| Icon / help | none (D5, D9) |

### 3.5 Stages

| Stage | Build | Content | Use |
|---|---|---|---|
| Q0 | `e-p1-v26-qpanel0` | ar5p + panel ops (4.1) + the two Fn ops of 4.3 (value list 12 entries in place, size 0x16 -> 0x18). Value 177 has no name or row text (blank) | first camera test of the panel itself, before #28 exists |
| Q1 | `e-p1-v26-qpanel` | `e-p1-v26-fnb` (#28 F0) + panel ops + descriptor 177 + text 536 + element 601 | the owner-facing build |
| Q2 | `e-p1-v26-qpanelc` | Q1 + `PANEL/PANEL.TXT` parser and run-time table builder (3.6) | configure from the card |

### 3.6 Stage 2: list from the card (outline, built only after Q1 passes)

| Piece | Design |
|---|---|
| File | `PANEL/PANEL.TXT`, 8.3, upper case. One token per line or comma separated: `ISO WB DRIVE METERING PICTURE ASPECT QUALITY FLASH AF FACE IS`, `#` comments, CRLF / BOM tolerated. Unknown token = skipped; duplicates dropped; more than 11 = rest ignored; 0 valid = keep the baked default |
| Read | #67's whole-file read at its second mounted pass of the wrapper 0x6F52FB4E (the "one dispatcher" of `docs/specs/README.md`), once per power-on, 1 sector |
| Build | `qp_build(items, n)`: the rule of 3.3 in C (about 350-450 B) writing the tables **in place** in 0x6F331980.. through the 0xAF alias, then REC_QP words, `n` word written **last**. Pointers stay 0x6F (cached) as in the baked case (U: cache lines of the 0xAF writes; the run is untouched before, so I: no stale line) |
| Greyed rows | D6 option B: items with `0x6F35D71F(item,1,1,1) != 0` at open time are skipped (needs a per-open rebuild, about 120 B more) |
| Size | about 0.6-0.8 KB of C, in the s0 `.text` run (0x6F334200+) or #67's `.text`; sub-range chosen at that time (**decide before build**) |

## 4. Patch sites

### 4.1 Panel ops (all stages; base ar5p or `e-p1-v26-fnb`)

| # | Address / block-0 offset | Stock / base bytes -> new | Size |
|---|---|---|---|
| 1 | 0x6F332B37 / 0x1A1717 (inside ar5p op 170, 368 B @0x1A16E0; **patch op 170's bytes, add no overlapping op**) | `fac8ae00c947` -> `dc09edffffcb` | 6 B |
| 2 | 0x6F332B88 / 0x1A1768 (inside op 170) | `920c2c8301` -> `dc04edffff` | 5 B |
| 3 | 0x6F331800 / 0x1A03E0 (new) | 0xFF -> REC_PM `02000000 1826336f 5026336f b826336f ae000000` + REC_QP (3.3) | 40 B |
| 4 | 0x6F331840 / 0x1A0420 (new) | 0xFF -> EXT (0x6F331840, 76 B) + BODYX (0x6F33188C, 232 B), assembled from `asm/qp.s` with `mn10300-elf-as` and the PC-relative fix of `research_notes/E-P1 Fn film looks/option-c/asmfix.py`; external symbols: GETDISP 0x6F394668, PTAB 0x6F3BA35A, GETRAW 0x6F34CA1E, SET 0x6F39524F, OKH 0x6F3C6DC7, GCONT 0x6F332B3D, GNO 0x6F332B82 | 312 B (sha256 prefix 4151db51, prototype) |
| 5 | 0x6F331980 / 0x1A0560 (new) | 0xFF -> panel tables (3.3) | 516 B default, budget 896 B |

Hooks 1 and 2 are the only edits of existing bytes besides section 4.2 / 4.3. No byte of R, H, SK, the one-row data or the stock Live Control tables changes.

### 4.2 Fn name / row (Q1 only, with #28)

| # | Address / block-0 offset | Stock -> new | Size |
|---|---|---|---|
| 6 | 0x6F3F4F90 / 0x263B70 (element 335 GUI) | `da02` -> `5002` | 2 B |
| 7 | 0x6F331E00 / 0x1A09E0 (new) | 0xFF -> `0300 5002 b200 4700 0000 0000 2200 0000 ffff ff06 0000 0000` + 24 x 00 | 48 B |
| 8 | 0x6F45B370 / 0x2C9F50 (slot 601) | `68ea3f6f` -> `001e336f` | 4 B |
| 9 | block 1 0x21F016 (text 536) | `0500010034002200d700360022000000` -> `05000100500041004e0045004c000000` | 16 B |
| 10 | #28's value list, R list, B list, counts / pointers | emitted by `build_fnb.py --feature qpanel.json` (value 177, R `{1,177,335}`, B `{177,601}`) | by #28 |

### 4.3 Q0 only (no #28)

| # | Address / block-0 offset | ar5p -> new | Size |
|---|---|---|---|
| 11 | 0x6F330F60 / 0x19FB40 (replace ar5p op 153) | 22 B list + 2 pad -> `6a01 a200 7900 4b08 8100 2100 3108 b200 a201 ae00 b100 d007` | 24 B (next data starts 0x6F330F78: exactly full) |
| 12 | 0x6F4A480C / 0x3133EC (replace ar5p op 165) | `1600` -> `1800` | 2 B |

### 4.4 Free space claimed

| Range | Use |
|---|---|
| **0x6F331800-0x6F331FFF** (2,048 B) | 0x6F331800 RECs (40 B), 0x6F331840-0x6F331977 code, 0x6F331980-0x6F331CFF panel tables (896 B budget), 0x6F331D00-0x6F331DFF spare (256 B; a #66-L record could go here), 0x6F331E00 element 601 (48 B), 0x6F331E30-0x6F331FFF spare |
| RAM | none in stage 1. Stage 2 rewrites the table area in place |

Clashes: **GATE / BODY (ar5p op 170)**: #66 L replaces the whole op, #71's old EXT hook at 0x6F332B37 is withdrawn by #28. This spec patches the same op in two places; #66 L should become a second REC (one-row data + `cmp 396` case in EXT) instead of its own GATE' / BODY'. Fn value 177, element 601 (also named by #66 as optional), text 536: listed in `docs/specs/README.md`.

## 5. Build and tests before any flash

1. `research_notes/E-P1 quick panel/build_qpanel.py <out-dir> [--items ISO,WB,...] [--stage q0|q1]`: loads the base op list, patches op 170 in two places, adds ops 3-5 (and 6-9 or 11-12), asserts every `expect`, every claimed range 0xFF in stock and in all base ops, no byte touched twice, then `make.apply` + `make.verify` (hard stop). `gen_panel(items, base)` is the rule of 3.3 (reject unknown / duplicate / 0 or > 11 items).
2. pytest `test_qpanel.py`: op list = base minus the replaced ops plus the named ones; generator: ring order and wrap for N = 1, 2, 6, 11, p3 pairs, group count = N, state map, template words 0 / 9 / 10, rows equal stock row 2 outside the event words, stock-order fixture (35 / 122 removed) equals stock rows 2..11, rejection of 35, 122, 157, duplicates, 0 and 12 items; every item resolves in table 43 and the 4645 / 4648 lists of the image; hook rel32 resolves to EXT / BODYX; BODYX equals ar5p BODY except the diffs of 3.2 (disassembly diff test); descriptor restore constants equal stock; REC_PM equals the v25 one-row data; no op in another spec's range.
3. Simulator (`mn10300-elf-run`, harness of `E-P1 2.6 stage 0/test/`): EXT and BODYX against C models with stubs for 0x6F34CA1E, 0x6F394668, 0x6F3BA35A, 0x6F39524F, 0x6F3C6DC7. Cases: Fn = 174 (same stub call sequence as ar5p BODY with the 174 record: value written to 387 / 391 / 430 then restored, descriptor words swapped and restored), 177, 362, 2000; 65 or 168 != 0; wrong default table; GATE return 1 -> REC_PM; the stub OKH returns 1 / 2 / 0 and BODYX returns it unchanged; d2 / d3 / a2 / a3 / sp preserved; restores run on every OKH return value.
4. Mutation: AST mutator over `build_qpanel.py` (ints +1, hex last digit, arithmetic and compare swaps; prior builders 91.7-97.8 %), text mutator over `qp.s` (cmp immediates, branch senses, offsets 4 / 8 / 12 / 16). Target: every survivor a written test or a stated equivalent mutant. Report score and survivors with the change.
5. CRAP (threshold 30; coverage.py branch + radon) over `build_qpanel.py`; every function complexity <= 10. No CRAP tool exists for the assembly; it is branch-covered by the simulator cases (4 branches in EXT, 1 in BODYX).
6. `python3 -I tools/make.py builds/e-p1-v26-qpanel0.json` differs from ar5p only at the listed sites.

## 6. Camera test checklist (Q0 first, one build at a time; set Fn = FACE DETECT before flashing)

| # | Do | Pass if |
|---|---|---|
| 1 | Flash Q0; FIRMWARE > BODY | 2.6, normal start |
| 2 | Custom Menu B > Fn FUNCTION: step to the 12th value | exists, name and icon blank (Q0), stock values and PICTURE MODE as before (**U**: blank 12th entry) |
| 3 | Assign it. P mode, live view, Fn | the panel opens with no full-LC flash: 6 rows ISO, WB, METERING, DRIVE, PICTURE MODE, ASPECT; row 1 highlighted, strip and value text for the row (**U**: geometry with 6 rows, blank slots below) |
| 4 | ▲ on row 1, ▼ on row 6 | wraps to the other end |
| 5 | ◀ ▶ on each row | value changes at once; leave, MENU shows the same value; PICTURE MODE row greys / refuses as in stock LC |
| 6 | OK | closes, values kept; Fn again opens at row 1 |
| 7 | Half-press, then a full press | panel closes on half-press; a photo is taken as without the panel |
| 8 | MENU, mode dial, playback button, 8 s idle | each closes, no hang, no other setting changed |
| 9 | Power off with the panel open | normal shutdown (as rc6) |
| 10 | After each of 6-9 press OK in live view | the **stock** Live Control opens (12 rows, correct column, no PICTURE MODE row, no empty column) |
| 11 | Fn in iAUTO, ART, SCN, movie, MENU, playback, magnify, during half-press | nothing happens, no hang, no setting changed |
| 12 | Fn = PICTURE MODE, FACE DETECT, MF, RAW, OFF | exactly as ar5p (PICTURE MODE one-row menu works) |
| 13 | Shoot RAW+JPEG after changes; `cd tools && uv run --no-project --with pillow --with rawpy python -I photo_check.py "<card>/DCIM"` | 0 errors |
| 14 | `docs/camera-checklist.md` rows 1-13; hold OK at power-on with the card | all pass; the updater runs |
| 15 (Q1) | Fn FUNCTION list with #28 + 177 | 16 values, "PANEL" name in the picker and as the row value |
| 16 (D3 B / C only) | read which exit value each of OK / half-press / MENU / 8 s gives | needs a readout (the s0 overlay digits or a diag build); decides cancel |

## 7. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| Group of 6 rows draws wrong (column / strip geometry) | cosmetic; the LC code is generic by item | U (step 3) |
| Writing the first item into 387 / 391 / 430 and restoring leaves stock LC memory wrong | stock LC opens on a wrong row | V for 174 (rc6); I for other items; step 10 |
| a3 not preserved by a callee | wrong REC read after SET | I (simulator uses a3-clobbering fakes) |
| #28 list of 16 values exceeds its 15-slot / 30 B layout | list / size op wrong | U (D1) |
| Element 601 / text 536 referenced elsewhere | wrong text in another screen (print menu) | I (scan before build, D4) |
| Greyed rows (flash with no flash, PICTURE MODE in a film-look mode) | row visible, ◀ ▶ do nothing | I (stock LC behaviour) |
| 0xAF-alias writes read stale through 0x6F (stage 2) | wrong table | U |
| Downgrade with Fn = 177 | stock: code 0 = no function | V |
| Stuck camera | recover | hold OK at power-on with the previous file alone in `DCOLYMP`; all edits are segment-A data or segment-B code after the card-update decision (V, stage 0 README) |

Rollback: flash ar5p or stock from the card; set Fn to FACE DETECT first if the camera is usable.

## 8. Decide before build

| ID | Decision | Options / default |
|---|---|---|
| D1 | How the list is configured | stage 1: builder parameter (default); stage 2: card file `PANEL/PANEL.TXT`; or fixed presets as extra Fn values (rejected: each value costs a name, a row and an element). Also: 16 values in #28's list |
| D2 | Default rows and order | ISO, WB, METERING, DRIVE, PICTURE MODE, ASPECT (owner to confirm; any of the 11 allowed items) |
| D3 | Cancel | A live apply, all exits keep (default; as stock LC). B revert on every exit except OK and half-press. C revert only on MENU. B / C need the snapshot and the exit value of OKH per key (U, step 16): half-press must keep, or a photographer loses the ISO he just set |
| D4 | Ids | value 177; element 601 (fallback 599 / 597-598); text 536 "PANEL" (fallback: stock GUI 702 "LENS" is wrong meaning; GUI 424 is PICTURE MODE). Run #28 D6's full reference scan for 601 and for text 536 before build |
| D5 | Icon and help line | none (blank); an icon needs the owner's photos of the picker (U) |
| D6 | Greyed rows | A show as stock LC (default); B omit at open (stage 2 only) |
| D7 | Who owns op 170 | this spec's two hooks + REC table; #66 L becomes a REC. Needs the owner's OK; the coordinator edits #66 |
| D8 | Row cap and paging | 11, default 6 (one page). Pages use the stock arrows (U) |
| D9 | Open on the last used row | no (default: row 1); a RAM byte could remember it |
| D10 | Stage 2 code home | s0 `.text` (0x6F334200+) or #67's `.text`; one wait-hook dispatcher |
| D11 | Base for Q0 | ar5p (default) or v25 (no aspect ops; the ASPECT row then has the stock 4 values) |

## 9. Dependencies and effort

- Hard: ar5p (v25's R / GATE / BODY / H and Fn PICTURE MODE are inside it). Q1 needs #28 F0 (`e-p1-v26-fnb`). Q2 needs #67's loader. No dependency on #49 / #50 / #51 code.
- Soft: #66 (merge its L mode into the REC table), #31 / #32 / #29 (other buttons cannot open the panel: they call `fn_act`, which handles direct actions only).
- Effort: **M** for Q0 / Q1 (312 B of code, 516 B of data, 5 ops + the Fn ops); **M-L** for Q2. Camera work: steps 1-14 on Q0, then 15 on Q1.
