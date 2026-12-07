# Spec: issue #25 (FL-19) remove ART slot-specific limitations, build `e-p1-v26-artslots`

Written 2026-12-08 from static research. Nothing here is built or camera-tested. Labels: **V** read from the bytes (address given) or from a
camera-passed research note (cited), **I** inferred, **U** needs a camera measurement. "Decide before build" items (section 4) are open choices, not
guesses. Block-0 offset = address - 0x6F191420. Stock = `OLY_E_068_1402_0000_0000.BIN`. Base = `builds/e-p1-v25.json` (193 ops, pinned release 2.5).
Prior art: `research_notes/E-P1 SD loader/` (`vignette.md`, `buffered-path.md`, `picture-params.md`, `release-2.3/loader6.s`, `release-2.3/setstub6.s`),
`research_notes/E-P1 art filters in PASM/` (`README.md`, `live-control-modes.md`), `research_notes/E-P1 art filter live view/pin-hole.md`,
`research_notes/E-P1 performance/README.md`, `docs/look-files.md`. Sub-issues that already exist: **#111** (matrix, FL-15b), **#112** (WB tint, FL-16b),
**#113** (vignette ART 2 / 5, FL-18b). This spec is the umbrella; it builds #111 and #112 in stage A and prepares #113 and the ART 5 items in stage B.

## 1. Goal and acceptance (from the issue)

"Reduce ART-specific restrictions only where demonstrated: expose common parameters across more slots without forcing mono / glow / grain or corrupting other
modes. Preserve existing files."

| Id | Criterion | Pass if |
|---|---|---|
| FR1 | A look's matrix (flag bit 1) and WB gains (flag bit 2) apply in every slot where the processing graph allows it | see AT1 |
| FR2 | No new persistent setting; stock behaviour when a slot has no file, an invalid file, or the section is not set | a slot without a file is bit-identical to v25 in the pipeline inputs (identity records); no new menu entry |
| FR3 | Validation before state change; unsupported input falls back to the built-in look | the loader's whole-file check is unchanged (V, `loader6.s`); an invalid file leaves the descriptor targets untouched |
| AT1 | For each newly enabled parameter: same file in the same slot and in other slots, compared before / after | matrix file (R/B swap) in ART 1, 2, 3, 4, 6 gives the same colour swap as ART 1 on v25; WB file in ART 1, 2, 4, 5 gives the same R/B shift as ART 3 / 6 on v25; legacy files and fixed effects (ART 2 glow, ART 5 grain and mono) unchanged |
| AT2 | Negative and fallback | invalid / short / out-of-range file: slot keeps its built-in look; stock tint of ART 3 and ART 6 unchanged; no hang |
| AT3 | Regression | `docs/camera-checklist.md` rows 1-13; `tools/photo_check.py` 0 errors |
| AT4 | Evidence | sha256 of stock and build, photos with expected v actual, open items; PENluts capability list updated only after physical proof |

Non-goals: PENluts authoring, new sections of the PLX1 extension (#119), more than six slots (#27), reload without restart (#26), bursts (#8, #118),
live-view vignette (not reasonable, L10).

## 2. How stock and v25 work: every per-slot limitation

Slot index `s` (ART n = s + 1) comes from the art code: still 69..74, live view and movie 78..83, via the table `C2S` at 0x6F1B3980 =
`01 00 02 03 05 04 ff ff ff ff ff ff` (code - 69, or code - 78 for 78..83, gives 0..5: SOFT 69 -> ART 2 (1), POP 70 -> ART 1 (0), PALE 71 -> ART 3 (2),
LIGHT 72 -> ART 4 (3), PIN HOLE 73 -> ART 6 (5), GRAINY 74 -> ART 5 (4)) (V, v25 block 0). In P/A/S/M the route-A getter stub 0x6F1B2200 returns the same
codes for Picture Mode 7-12, so every limit below applies there too (V, `PASM/README.md`).
Slot descriptors (V, v25 op at 0x22CE0): DESC = 0x6F1B4100, 6 x 44 B `{file, curve, curve2, wheel, matrix, wb, settings row, vignette record, name buf, text entry, stock ptr}`;
loader `C` copies the file section to the cached and uncached alias of the pointer in the field if it is non-zero (`loader6.s`, labels `W:`, `M:`, `WB:`).
v25 values: matrix field = 0x6F302AB6 for ART 1 only (0x6F1B4110); WB field = 0x6F302988 for ART 3 (0x6F1B416C) and 0x6F30298C for ART 6 (0x6F1B41F0), 0 elsewhere.

| # | Limit in v25 | Evidence (V unless marked) | Lift | Issue |
|---|---|---|---|---|
| L1 | Colour matrix only in ART 1 | Matrix product 0x6F1F98C2: after the saturation matrix, `movbu (32,a3),d0; cmp 70; beq; cmp 79; bne 0x6F1F990B` (0x6F1F98F2-0x6F1F98FE), then `mov 18,a0; add a2,a0; mov 0x6F302AB6,a1; bra 0x6F1F9921` (0x6F1F98FF-0x6F1F9909). Other codes: mono matrix by job byte c38 / c39 (0x6F1F990B-0x6F1F9920) | **Yes** (stage A) | #111 |
| L2 | WB tint only ART 3 (71/80) and ART 6 (73/82) | 0x6F2028BE: `movhu (8,a0),d0; mov (a0),a1; cmp 71 -> 0x6F2028D5; cmp 80 -> 0x6F2028D5; cmp 73 -> 0x6F2028F7; cmp 82 -> 0x6F2028F7; bra 0x6F20291F`. Each branch multiplies the R gain (a1+0) and B gain (a1+6) by a Q8 pair and divides by 256. Seven callers: 0x6F1FEE4F, 0x6F206839, 0x6F206BA2, 0x6F206E57, 0x6F570DFF, 0x6F575320, 0x6F576BE1 | **Yes** (stage A) | #112 |
| L3 | Vignette ignored in ART 2 and ART 5 | Pin Hole's post-pass is the only vignette apply (0x6F56F9D9 / 0x6F56F9F0). Soft Focus 0x6F56F72A ends `call 0x6F56F682` at 0x6F56F89A (`cde8fdf03c`), Grainy 0x6F56FA08 ends at 0x6F56FB15 (`cd6dfbf03c`). v25 carries stubs TS 0x6F1B3F7E (`cdaffff030dc1cb93b00`) and TG 0x6F1B3F88 (`cda5fff030dc8dbb3b00`) but no op patches S and G (v25 bytes at S and G = stock; V). RECTAB 0x6F1B3E84 already maps codes 69/74/78/83 to the ART 2 / ART 5 records, and the loader stores their tables (V) | **Partly** (stage B) | #113 |
| L4 | ART 5 always black and white | (a) still: `mov 1,d0; movbu d0,(0x60268391)` at 0x6F56F653-0x6F56F65A for 74/83, else 0 (0x6F56F664); this is job byte 153, read as c38 by 0x6F1F7B9A. (b) hardware colour-mode nibble: 0x6F1F7ED6-0x6F1F7EEA `cmp 74; beq; cmp 83; bne 0x6F1F7EEE` then `or 3` into the word at (24,a0); the other codes take the table path at 0x6F1F7EEE. Direct-path stills use c38 from ctx[28332] (0x6F57350A), not 74/83 | **Maybe**, opt-in, **U** | new |
| L5 | ART 5 has no sharpening, the look's sharpness byte has no effect | 0x6F1F9F03 (threshold) and 0x6F1F9F67 (gain): `cmp 74; beq 0x6F1F9F11 / 0x6F1F9F85; cmp 83; bne` read zero tables 0x6F302E42 (imm at 0x6F1F9F18) and 0x6F302E4A (0x6F1F9F8C); no user term (V; `picture-params.md` Q2) | **Yes**, opt-in | new |
| L6 | ART 5 has no art colour wheel | c27 = 0 for 74 (jump table 0x6F303084, entry (74-21) = 0x6F1F7D02; V). 83 goes to 0x6F1F7D37 (not read). Wheel then comes from the Picture Mode tables (0x6F1FA141 / 0x6F1FA1A1) | only with L4; **U** | new |
| L7 | ART 2 glow strength is a build constant | still blend struct `mov 150,d0` 0x6F56F878 (imm16 at 0x6F56F879) and `mov 106,d0` 0x6F56F87E; live view 0x6F534A53 / 0x6F534A59; v25 patches them to 218 and 38 (ops 0x3DE459, 0x3DE45F, 0x3A3634, 0x3A363A) | needs a file field + stubs; not now | new |
| L8 | ART 5 grain strength fixed | Grainy blend struct weights `mov 256` at 0x6F56FAB0 and 0x6F56FAB6, flag 16 at 0x6F56FAB9; texture 0x6F56FB20 / 0x6F56FB83. Which value sets the strength: **U** | not analysed | new |
| L9 | ART 2 and ART 5 always buffered | VH 0x6F1B3EC0 returns 1 for 69/74/78/83 (`vignette.md`) | **No** (it is the glow / grain) | - |
| L10 | No live-view vignette, any slot | jump table 0x6F595A98: entries 73 (0x6F595AA8) and 82 (0x6F595ACC) rerouted to 0x6F531DAD in v22 (V: v25 ops 0x404688, 0x4046AC); Pin Hole LV would cost about 5 fps (`pin-hole.md`) | **No** | - |
| L11 | ART 2 / ART 5 live view capped at 85 ms | 0x6F531E84 (codes 69, 78, 74, 83 -> handlers 0x6F531DEA / 0x6F531DC8, entries 0x6F595A98, 0x6F595ABC, 0x6F595AAC, 0x6F595AD0) | optional (loses the preview effect) | - |
| L12 | Bursts blocked for every look | drive rules 0x6F333800 (op 0x1A23E0), entry 2053 pointer 0x6F48F80C | out of scope | #8, #118 |

Not limits (V): sharpness, saturation and noise filter are applied per slot in all six slots by the getter stub 0x6F1B4000 (ART 5 sharpness aside, L5); curve
and colour wheel per slot in all slots except ART 5's wheel; contrast / gradation settings are ignored in all six ART codes by design (fixed curves,
jump table 0x6F3031B4), so the look's curve carries them. Stage-1 curves of ART 3 / ART 4 are neutralised at build time (v25 ops 0x169B54, 0x169154, 0x169954, 0x168F54).
Matrix and WB are shared by still and live view (same kernel 0x6F1F7B0F -> 0x6F1F9770; WB function called from LV paths 0x6F1FEE4F etc.) (V for the code, I for the LV effect).

## 3. Implementation

### 3.1 Stage A: build `e-p1-v26-artslots` (L1 + L2, issues #111 and #112)

New spec `builds/e-p1-v26-artslots.json`, starts from `builds/e-p1-v25.json`; version digit: D5. No loader code change.

| # | Address | Offset | Stock (v25) -> new | Size |
|---|---|---|---|---|
| 1 | 0x6F1F98F5 | 0x684D5 | `a0468a01c806a04fc90e` -> `dc` + rel32(0x6F1B2300 - 0x6F1F98F5) + `cbcbcbcbcb` | 10 B |
| 2 | 0x6F2028C3 | 0x714A3 | `a047c810a050c80ca049c82aa052c826ca4c` -> `dc` + rel32(0x6F1B2380 - 0x6F2028C3) + 13 x `cb` | 18 B |
| 3 | 0x6F1B2300 (MSTUB) | 0x20EE0 | 0xFF -> code below | 51 B |
| 4 | 0x6F1B2380 (WSTUB) | 0x20F60 | 0xFF -> code below | 67 B |
| 5 | 0x6F1B2500 (MATPTR) | 0x210E0 | 0xFF -> `b62a306f 40251b6f 52251b6f 64251b6f 00000000 76251b6f` | 24 B |
| 6 | 0x6F1B2520 (WBPTR) | 0x21100 | 0xFF -> `a0251b6f a4251b6f 8829306f a8251b6f ac251b6f 8c29306f` | 24 B |
| 7 | 0x6F1B2540 (MATREC) | 0x21120 | 0xFF -> 4 x identity `0001 0000 0000 0000 0001 0000 0000 0000 0001` (u16 LE x 9 = 256 0 0 0 256 0 0 0 256) | 72 B |
| 8 | 0x6F1B25A0 (WBREC) | 0x21180 | 0xFF -> 4 x `0001 0001` (256, 256) | 16 B |
| 9 | descriptor op 0x22CE0 (264 B, v25 `expect_sha256` ef80b44e...) | see below | 8 four-byte fields: change `new`, keep `expect_sha256` | 32 B changed |

rel32 is relative to the instruction address (V, same convention as `vignette.md`: `jmp TS` at 0x6F56F89A = `dce446c4ff`). The builder must compute it, not paste it.

Descriptor fields (address = 0x6F1B4100 + 44 * slot + field; all stock 0 in v25, V):

| Slot | Matrix field (+16) -> | WB field (+20) -> |
|---|---|---|
| ART 1 | 0x6F1B4110 keep 0x6F302AB6 | 0x6F1B4114 -> 0x6F1B25A0 |
| ART 2 | 0x6F1B413C -> 0x6F1B2540 | 0x6F1B4140 -> 0x6F1B25A4 |
| ART 3 | 0x6F1B4168 -> 0x6F1B2552 | 0x6F1B416C keep 0x6F302988 |
| ART 4 | 0x6F1B4194 -> 0x6F1B2564 | 0x6F1B4198 -> 0x6F1B25A8 |
| ART 5 | 0x6F1B41C0 keep 0 (matrix stays ignored, D1) | 0x6F1B41C4 -> 0x6F1B25AC |
| ART 6 | 0x6F1B41EC -> 0x6F1B2576 | 0x6F1B41F0 keep 0x6F30298C |

**MSTUB** (entry from the matrix site with d0 = code, a2 = working matrix, d3 = 0; assembled with `mn10300-elf-as`, checked by disassembly on a scratch copy; I):

```
MSTUB: mov 1,d2                       ; as stock (0x6F1F98F7)
       mov d0,d1 ; add -69,d1 ; cmp 6,d1 ; bcs 1f
       mov d0,d1 ; add -78,d1 ; cmp 6,d1 ; bcc ELSE
1:     mov 0x6F1B3980,a0 ; movbu (d1,a0),d1 ; cmp 4,d1 ; beq ELSE   ; ART 5: stock mono path
       asl2 d1 ; mov 0x6F1B2500,a0 ; mov (d1,a0),a1                  ; a1 = slot matrix
       mov 18,a0 ; add a2,a0 ; jmp 0x6F1F9921
ELSE:  jmp 0x6F1F990B
```
Bytes: `8a018129bba506c4098129b2a506c620fcdc80391b6ff414a504c81455fcdc00251b6ff3949012f178dcf8750400dcdd750400`.

**WSTUB** (entry with d0 = code, a1 = gains pointer; d2 is saved by the caller's `ret [d2],4`):

```
WSTUB: mov d0,d1 ; add -69,d1 ; cmp 6,d1 ; bcs 1f
       mov d0,d1 ; add -78,d1 ; cmp 6,d1 ; bcc OUT
1:     mov 0x6F1B3980,a0 ; movbu (d1,a0),d1 ; asl2 d1
       mov 0x6F1B2520,a0 ; mov (d1,a0),a0                           ; a0 = {R, B} Q8 pair
       mov 256,d2
       movhu (a1),d1 ; movhu (a0),d0 ; udf00 d0,d1 ; mov d1,d0 ; ext d0 ; div d2,d0 ; movhu d0,(a1)
       movhu (6,a1),d1 ; movhu (2,a0),d0 ; udf00 d0,d1 ; ext d1 ; div d2,d1 ; movhu d1,(6,a1)
OUT:   jmp 0x6F20291F                                                ; stock clamp
```
Bytes: `8129bba506c4098129b2a506c632fcdc80391b6ff41455fcdc20251b6ff3842e0001f065f060f60184f2d0f268f071f86506f86002f601f2d1f269f87506dc61050500`
(the final `dc` rel32 is `dc 61 05 05 00` = 0x6F20291F - 0x6F1B23BE; the builder recomputes both stubs' jumps from the final addresses and asserts them).
Every multiply is the stock sequence of 0x6F2028D5-0x6F20291D with the pair taken from a pointer (V).

Behaviour: slot without a file keeps image values (identity matrix, 256/256 pair) = no change (matrix: `(x*256 + 0 + 0) >> 8` = x; WB: `x*256/256` = x; V arithmetic).
ART 3 and ART 6 keep their stock pairs through WBPTR, so their built-in tint and the film-mod ORANGE & TEAL / CINE 800 values (v25 ops 0x171568, 0x17156C) are untouched.
ART 5 matrix is not applied (the slot is mono by job byte; D1). ART 5 WB is applied before the mono conversion, so it acts as a colour filter on the black and white (I).

Free space (checked against every file in `docs/specs/` and the README table, 2026-12-08): **0x6F1B2300-0x6F1B25FF claimed**: code 0x6F1B2300-0x6F1B23FF (118 B used), data 0x6F1B2500-0x6F1B25FF
(136 B used). 0xFF in stock and v25 (V); no 32-bit word in v25 block 0 points into 0x6F1B2300-0x6F1B25FF in either alias (scanned, V); no op in any `builds/*.json` touches
0x6F1B2266-0x6F1B3000 (scanned, V); no spec names it (specs stop at 0x6F1B2260 below and start at 0x6F1B3000 above). No clash.

### 3.2 Stage B (separate spec, decide first): L3, L5, L4 probe

| Item | Patch | Size | Notes |
|---|---|---|---|
| L3 vignette ART 2 | 0x6F56F89A (0x3DE47A) `cde8fdf03c` -> `dc` rel32(0x6F1B3F7E) | 5 B | stub TS already in v25; VIG always rebuilds the map; cost ~95 M instr per shot (I) |
| L3 vignette ART 5 | 0x6F56FB15 (0x3DE6F5) `cd6dfbf03c` -> `dc` rel32(0x6F1B3F88) | 5 B | stub TG already in v25 |
| L5 ART 5 sharpness | 0x6F1F9F09 and 0x6F1F9F7D (8 B each) `a04ac806a053c9xx` -> `dc` rel32(GS) + 3 x `cb`; GS: `cmp 74; beq t; cmp 83; bne N; t: movbu (0xAF1B3970),d1; cmp 0x80,d1; beq grainy; jmp normal` | about 2 x 30 B at 0x6F1B2400-0x6F1B24FF | opt-in rule D3; SETU byte for ART 5 sharpness is 0xAF1B3970 (V, `setstub6.s`: 6 x {sharp, sat, noise, 0}) |
| L4 probe | 0x6F56F654 `01` -> `00` (0x3DE234), 0x6F1F7ED7 `4a` -> `ff` (0x66AB7), 0x6F1F7EDB `53` -> `ff` (0x66ABB) | 3 B | probe only: does ART 5 come out in colour (still and LV), is the grain sane. Not a feature |

L3 constraints: single frames only (bursts stay blocked). rc2 hung TRI-X bursts and truncated every second RAW at 1,449,472 B (`NOTES.md` 2026-12-05); the cause is U. rc4 reverted S and G.
Do not enable L3 together with a burst unblock.

### 3.3 Data formats

No change to `docs/look-files.md` in stage A: flag bit 1 (matrix, 18 B at +552) and bit 2 (WB, 4 B at +570) already exist and are validated for every slot by the loader (V). The README
and `docs/look-files.md` slot table ("Tables a file can set") change to: matrix ART 1, 2, 3, 4, 6; WB tint all six slots. ART 5 matrix still ignored. Update them with the camera result, not before.

## 4. Decide before build

| # | Decision | What decides it |
|---|---|---|
| D1 | ART 5 matrix: leave ignored (proposed: it is mono by design), or apply it before the mono multiply | owner; a matrix in a black-and-white slot works as a channel mixer, which the WB filter already offers |
| D2 | How a look asks for colour in ART 5 (L4): new flag bit 128, or a PLX1 section after #119 D0, or not at all | owner + PENluts; the L4 probe result decides whether it is worth it |
| D3 | ART 5 sharpness rule (L5): "file sets sharpness (byte != -128)" (proposed), or always the user value | owner |
| D4 | One build for stage A, and #113 as its own build; or merge | owner. Proposed: stage A first, #113 after |
| D5 | Version digit | owner (v25 is `mov 0x35,d0` at 0x205E0, op 3) |
| D6 | Merge with #119: both keep DESC; #119 rewrites loader code only. Merge order: take #119's loader op, then apply the 8 descriptor fields | coordinator |
| D7 | Free space: 0x6F1B2300-0x6F1B25FF (stage A), 0x6F1B2400-0x6F1B24FF is held for stage B and overlaps nothing in stage A | coordinator; add to the README table |
| D8 | ART 2 glow and ART 5 grain (L7, L8) as look-file fields | needs PENluts field definitions and an analysis of 0x6F56FAB0 / 0x6F56FB83; separate issue |

## 5. Tests for the builder (before any flash)

1. Builder `research_notes/E-P1 SD loader/artslots/build_artslots.py` (pattern of `build_arfilm` in the #65 spec): reads `builds/e-p1-v25.json`, asserts every `expect` / `expect_sha256`, computes both rel32 values and the descriptor bytes from the tables in 3.1, asserts the new ranges are 0xFF in stock and in every base op, refuses overlap, writes `builds/e-p1-v26-artslots.json` (no pin).
2. pytest `test_build_artslots.py`: op list = v25 + 7 new ops + 1 changed op (descriptor) + 2 site ops; the stub bytes disassemble (`mn10300-elf-objdump -m am33-2`) to the listings above; both site jumps land on the stub entries; both stub exits land on 0x6F1F9921 / 0x6F1F990B / 0x6F20291F; descriptor fields decode to the table; `tools/make.py` output differs from v25 only at the listed ranges; refusal on another base; CLI test.
3. **Simulator** (`mn10300-elf-run` rig as in the #119 spec and `E-P1 screen aids/test/run.sh`): harness that calls MSTUB with d0 = every code 0..255 and a2 = a scratch matrix, with the real `0x6F1F9C31` replaced by a recorder; check which pointer reaches `a1` (ART 1 -> 0x6F302AB6, ART 2/3/4/6 -> identity records, ART 5 and all other codes -> the 0x6F1F990B path), for the 69..74 and 78..83 ranges; same for WSTUB with a gains array: slot 3 and 6 multiply by the stock pairs, slots 1, 2, 4, 5 leave the gains unchanged with identity pairs and shift by the factor with a test pair; non-art codes leave the gains unchanged; d2/d3/a2/a3 preserved as the callers need; clamp reached.
4. **Mutation**: builder with `mutmut` as in `tools/pyproject.toml` (expect >= 95 %); stubs with a text mutator over the `.s` file (flip each branch condition, change each constant and compare, drop each instruction) run against the simulator test; report score and every survivor, classified as missing test or equivalent.
5. **CRAP**, threshold 30: the builder functions are small (expect <= 5 each); the two stubs have complexity 4 each (2 compares, 1 table test); report numbers with the build.
6. Whole-image check: `python3 -I tools/release_check.py` style `apply` + `verify` clean; diff against v25 = the ranges in 3.1 only.

## 6. Camera test checklist (owner)

Set up: language English, RAW+JPEG, tripod, fixed light, a colour chart and a grey card. Flash from v25 with OK held. Look files from the snippet in `docs/look-files.md`, neutral curve:
**M** = matrix `0 0 256 / 0 256 0 / 256 0 0` (red and blue swapped); **W** = WB gains R 384, B 170 (warm); **MW** = both. Name the files by slot: `ART1.LUT` ... `ART6.LUT`.

| # | Do | Pass if |
|---|---|---|
| 0 | MENU > FIRMWARE | BODY shows the new digit |
| 1 | No files in `LOOKS/`. Shoot the colour chart in ART 1-6 and in P with Natural | each slot looks as on v25 (compare mean RGB of the chart patches against v25 shots of the same scene; ART 3 warm tint and ART 6 tint unchanged); no hang |
| 2 | **M** in ART 1, then in ART 2, 3, 4, 6 (restart between) | red and blue are swapped in every slot, as in ART 1; ART 2 still has its glow; no other change. ART 5 with M: black and white as before |
| 3 | **W** in ART 3 (reference) and in ART 1, 2, 4, 5 | the grey card shifts warm by the same factor in every slot (R/B ratio within 3 % of ART 3); in ART 5 the black-and-white tone changes (filter effect) and the image stays monochrome |
| 4 | **MW** in ART 4; live view | the live view shows the swap and the warm shift, no flicker |
| 5 | The same files with Picture Mode 7-12 in P, A, S, M | same result as the slot |
| 6 | An invalid file (curve falling) in ART 2 | built-in look kept; no hang; names as before |
| 7 | Burst with a film look | still one photo |
| 8 | `tools/photo_check.py` on the card | 0 errors |
| 9 | Regression: `docs/camera-checklist.md` rows 1-13 | all pass; row 4 order ART 5, ART 2, ART 6, ART 1: **ART 1 in colour** |
| 10 | Power off and on | slot looks kept (files are read at each start) |

Stage B tests (own spec): ART 2 and ART 5 with a vignette file, single frames at 4:3 and 16:9, no hang, no truncated RAW (photo_check); the L4 probe: ART 5 still and live view colour or black and white, grain visible or not.

## 7. Regression list

Rows 1-13 of `docs/camera-checklist.md`; the five vignette slots keep their vignette (ART 1, 3, 4, 6); ART 2 glow and ART 5 grain / mono unchanged without a probe; peaking; Fn menu (2.5); aspects (separate builds);
stock Picture Modes burst. Items other specs touch: the settings getter stub 0x6F1B4000 and the route-A stub 0x6F1B2200 are not modified here.

## 8. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| Wrong slot index in a stub | tint or colour in the wrong slot | I; the simulator test covers all 256 codes |
| Stub bytes wrong (rel32, branch) | hang or corrupt image on the first develop | I; disassembly check and simulator before flashing |
| Identity multiply not bit-exact in the real hardware path | tiny colour change in slots without a file | I (arithmetic exact); AT1 step 1 measures it |
| ART 5 WB acts as a filter on mono | tone change in TRI-X when a file sets WB | by design |
| #119 merge | descriptor fields lost | D6 |

Rollback: hold OK at power-on with v25 (or stock) alone in `DCOLYMP`; the sites are pipeline code, not the updater path (0x6F1BB018, V). Set Picture Mode to a stock entry before flashing other firmware.

## 9. Effort

Stage A: M (two small stubs, one builder, one simulator harness; no loader work). Stage B: M (L3 is 10 B plus a camera proof; L5 is a stub; L4 is a probe). L7 / L8: L, own issue.
