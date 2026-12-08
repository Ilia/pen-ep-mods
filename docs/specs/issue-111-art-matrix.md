# Spec: issue #111 (FL-15b) colour matrix for ART 2-6 looks, build `e-p1-v26-artmat`

Written 2026-12-08 from static research. Nothing here is built or camera-tested. Labels: **V** read from the bytes (address given) or from a camera-passed
research note (cited), **I** inferred, **U** needs a camera measurement. "Decide before build" items (section 4) are open choices, not guesses.
Block-0 offset = address - 0x6F191420. Stock = `OLY_E_068_1402_0000_0000.BIN`. Base = `builds/e-p1-v25.json` (193 ops, pinned 2.5; the part convention for
`tools/merge_specs.py`). The same ops also apply on the released `builds/e-p1-v26.json`: no op of any `builds/*.json`, v26 and the v27 probes included, touches the
ranges below (scanned 2026-12-08, V).
Prior art: **`docs/specs/issue-25-art-slot-limits.md`** (the umbrella: its stage A, rows 1, 3, 5, 7 and 9 and the MSTUB listing, is this issue; this spec re-derives
and re-assembles it, adds the ART 5 option and the merge rules), `docs/specs/issue-90-image-pipeline-api.md` (per-slot table, route A), `issue-119-lut-card-standard.md`,
`issue-27-more-film-looks.md`, `research_notes/E-P1 SD loader/` (`buffered-path.md`, `picture-params.md`, `release-2.3/loader6.s`), `research_notes/E-P1 art filters in PASM/`, `docs/look-files.md`.
Siblings researched in parallel: **#112** (WB tint, the other half of #25 stage A), **#113** (vignette ART 2 / 5, #25 stage B), **#114** (recipe contract).

## 1. Goal and acceptance (from the issue)

"Find or add a matrix stage for the other five slots so a look's matrix applies in any slot." Today only ART 1 applies a file's 3x3 matrix (flag bit 1).

| Id | Criterion | Pass if |
|---|---|---|
| FR1 | A look's matrix (flag bit 1) applies in ART 2, 3, 4, 6 (and ART 5 if D1 = on), still, live view and P/A/S/M film looks | same file in ART n gives the same colour change as in ART 1 on v25 (AT1) |
| FR2 | No new setting, menu entry, file field or file flag | `docs/look-files.md` byte layout unchanged; legacy files load as before |
| FR3 | A slot without a file, a file without flag bit 1, or an invalid file is bit-identical to v25 in the pipeline inputs | identity records; AT2 |
| AT1 | Matrix `M` = R/B swap (`0 0 256 / 0 256 0 / 256 0 0`) in ART 1, 2, 3, 4, 6 | red and blue patches swap in every slot, patch means within 5 of the ART 1 shot; ART 2 keeps its glow |
| AT2 | Negative and fallback | no file / no matrix flag / invalid file: slot looks as on v25 (ART 3 and ART 6 stock tint unchanged); no hang |
| AT3 | Regression | `docs/camera-checklist.md` rows 1-13; `tools/photo_check.py` 0 errors |

Non-goals: WB tint (#112), vignette (#113), a new look-file field, per-channel curves (#102), more than six slots (#27), reload (#26).

## 2. How stock works (V unless marked)

| Fact | Address / value |
|---|---|
| Matrix function | 0x6F1F98C2, one caller (0x6F1F9777 inside 0x6F1F9770). 0x6F1F9770 has three callers: 0x6F1F7EA8 (parameter builder 0x6F1F7E00), 0x6F1F92CA, 0x6F1F948D. LV and still use it; the matrix is **recomputed every job**, no cache (`buffered-path.md`) |
| Chain | running matrix `R` in the stack buffer a2 (starts as base c4 x saturation matrix, product call 0x6F1F98E9). The product function 0x6F1F9C31: `dest = B x A`, each entry `(sum of three s16 products) asr 8`, arguments d0 = A, a1 = B, a0 = dest, called `call 0x6F1F9C31,[d2,d3,a2,a3],116`. d3 = index of the buffer that holds `R` (0 = a2, 1 = a2 + 18), d2 = the free buffer |
| Pop Art special case | 0x6F1F98F2-0x6F1F9909: `movbu (a0),d0` (art code c32 = (32,a3)); `clr d3` (0x6F1F98F4); **`cmp 70` / `mov 1,d2` / `beq` / `cmp 79` / `bne 0x6F1F990B` = 0x6F1F98F5-0x6F1F98FE (10 B)**; `mov 18,a0; add a2,a0; mov 0x6F302AB6,a1; bra 0x6F1F9921`. 0x6F1F9921: `mov a2,d0; call product; mov d2,d3; clr d2` |
| Mono path | 0x6F1F990B: `movbu (38,a3),d0` (c38) `cmp d3,d0` (d3 = 0 here) `beq 0x6F1F992A`; else mono matrix `*(0x60189FF8 + 4 * c39)` through the same join 0x6F1F9921. ART 5 (74 / 83) gets c38 = 1 (buffered: 0x6F56F653-0x6F56F664, `buffered-path.md`) |
| Tail | 0x6F1F992A: optional extra products if c49 / c48 (job-word bits 0x40000 / 0x20000 at +52, set at 0x6F1F7BD8-0x6F1F7BF7; matrices from `call 0x6F1C03DE` with 52650 / 52634). Not used by looks (I) |
| Only Pop-specific compare | a scan of 0x6F1F7000-0x6F1FB000 finds `cmp 70` / `cmp 79` only at 0x6F1F98F5 / 0x6F1F98FB. The immediate 0x6F302AB6 is read at 0x6F1F9905 and copied by the boot template builder 0x6F567F08 (maker note only) |
| Nobody branches into the 10 replaced bytes | scan of rel8 / rel16 / rel32 branches: only the `beq` at 0x6F1F98F9 targets 0x6F1F98FF (one false hit at 0x6F1F8488 is an immediate inside `mov imm32,d0`) |
| Row convention | v25 ART 1 matrix at 0x6F302AB6 = `102 128 26` three times (LEICA M, mono). Rows are outputs: `out_i = sum_j M[i][j] in_j`. So `B x A` applies B after A (I, from a working camera-tested look) |
| Identity is exact | `(256 x + 0 + 0) asr 8 = x` for every s16 x. A slot with an identity record is unchanged (V arithmetic; AT2 measures it) |
| Slot index | table C2S 0x6F1B3980 (v25 op 0x22560, 6 B): `01 00 02 03 05 04` for code - 69; codes 78..83 use code - 78. ART 5 = slot 4 (V, v25 bytes) |
| Descriptors | DESC 0x6F1B4100, 44 B per slot, matrix field at +16. v25: ART 1 = 0x6F302AB6, all others 0 (V, v25 op 0x22CE0, 264 B, `expect_sha256` ef80b44e...). The loader (`loader6.s` label `M:`) copies 9 halfwords to the cached and uncached alias if the field is non-zero: the file's matrix when flag bit 1 is set, else the identity NMAT 0x6F1B3948 (V, v25 = 256 0 0 0 256 0 0 0 256). A slot with no file is not written at all |
| Free bytes | 0x6F1B2300-0x6F1B25FF are 0xFF in stock and v25 (V); no 32-bit word in block 0 points there; no `builds/*.json` op overlaps (V scans). #25 claims the range (README table) |
| Other matrix routes rejected | saturation matrices 0x6F302990 + 18 k (k = 0..10) are all identity in stock and shared by every slot (V); writing them would change every picture. The c49 / c48 products are job flags, not per-slot |

## 3. Implementation

### 3.1 Build `e-p1-v26-artmat` (new spec; starts from `builds/e-p1-v25.json`)

Sub-ranges inside #25's claim 0x6F1B2300-0x6F1B25FF. The layout is #25's, so identical ops merge by `merge_specs.py` ("changes that are identical are kept once"):

| Range | Owner | Content |
|---|---|---|
| 0x6F1B2300-0x6F1B237F (128 B) | **#111** | MSTUB, 51 B (ART 5 off) or 88 B (ART 5 on) |
| 0x6F1B2380-0x6F1B23FF | #112 | WSTUB (67 B) |
| 0x6F1B2400-0x6F1B24FF | #25 stage B | ART 5 sharpness stub (held) |
| 0x6F1B2500-0x6F1B251F | **#111** | MATPTR 6 x u32 (24 B) |
| 0x6F1B2520-0x6F1B253F | #112 | WBPTR |
| 0x6F1B2540-0x6F1B259F (96 B) | **#111** | MATREC: 4 identity records (72 B), 5 with ART 5 on (90 B) |
| 0x6F1B25A0-0x6F1B25BF | #112 | WBREC |

| # | Address | Offset | Stock (v25) -> new | Size |
|---|---|---|---|---|
| 1 | 0x6F1F98F5 | 0x684D5 | `a0468a01c806a04fc90e` -> `dc` + rel32(0x6F1B2300 - 0x6F1F98F5) + 5 x `cb` = `dc0b8afbffcbcbcbcbcb` (V: disassembles to `jmp 0x6F1B2300; nop x5`) | 10 B |
| 2 | 0x6F1B2300 (MSTUB) | 0x20EE0 | 0xFF -> hex A or B below | 51 / 88 B |
| 3 | 0x6F1B2500 (MATPTR) | 0x210E0 | 0xFF -> `b62a306f 40251b6f 52251b6f 64251b6f 00000000 76251b6f` (ART 5 on: slot 4 = `88251b6f`) | 24 B |
| 4 | 0x6F1B2540 (MATREC) | 0x21120 | 0xFF -> 4 x identity `0001 0000 0000 0000 0001 0000 0000 0000 0001` at 0x6F1B2540 / 2552 / 2564 / 2576 (ART 5 on: a 5th at 0x6F1B2588) | 72 / 90 B |
| 5 | DESC op 0x22CE0 (264 B) | see below | change `new`, keep `expect_sha256` | 4 fields (5 with ART 5) |

Descriptor matrix fields (`0x6F1B4100 + 44 s + 16`, stock 0): ART 2 0x6F1B413C (offset 0x22D1C) -> 0x6F1B2540; ART 3 0x6F1B4168 (0x22D48) -> 0x6F1B2552; ART 4 0x6F1B4194 (0x22D74) -> 0x6F1B2564;
ART 6 0x6F1B41EC (0x22DCC) -> 0x6F1B2576; ART 5 0x6F1B41C0 (0x22DA0) -> 0 (off) or 0x6F1B2588 (on); ART 1 keeps 0x6F302AB6.
The builder computes the rel32 values and asserts every `expect` (site bytes, 0xFF runs).

**MSTUB A** (ART 5 off; **V: assembled with `build/toolchain/bin/mn10300-elf-as` + `-ld -Ttext=0x6F1B2300` on 2026-12-08 and equal to #25's bytes**):
```
MSTUB: mov 1,d2                         ; the instruction the site overwrote
       mov d0,d1 ; add -69,d1 ; cmp 6,d1 ; bcs 1f
       mov d0,d1 ; add -78,d1 ; cmp 6,d1 ; bcc ELSE
1:     mov 0x6F1B3980,a0 ; movbu (d1,a0),d1 ; cmp 4,d1 ; beq ELSE      ; slot 4 = ART 5: stock path
       asl2 d1 ; mov 0x6F1B2500,a0 ; mov (d1,a0),a1                    ; a1 = slot matrix
       mov 18,a0 ; add a2,a0 ; jmp 0x6F1F9921                          ; the stock Pop join
ELSE:  jmp 0x6F1F990B
```
`8a018129bba506c4098129b2a506c620fcdc80391b6ff414a504c81455fcdc00251b6ff3949012f178dcf8750400dcdd750400`

**MSTUB B** (ART 5 on, 88 B; assembled and disassembled the same way; the stage-5 path replaces the `beq ELSE` target):
```
       ...as A up to:  cmp 4,d1 ; beq ART5   (rest of A unchanged)
ART5:  mov (0x6F1B2510),a1              ; MATPTR[4] = user matrix
       mov a2,d0 ; mov 18,a0 ; add a2,a0
       call 0x6F1F9C31,[d2,d3,a2,a3],116  ; a2+18 = user x R
       mov 18,d0 ; add a2,d0 ; mov a2,a0 ; mov 0x6F1B3948,a1   ; NMAT identity
       call 0x6F1F9C31,[d2,d3,a2,a3],116  ; a2 = identity x (a2+18): result back in buffer 0
ELSE:  jmp 0x6F1F990B                   ; d2 = 1, d3 = 0 as stock: the mono product follows
```
`8a018129bba506c4098129b2a506c645fcdc80391b6ff414a504c81455fcdc00251b6ff3949012f178dcf8750400fca110251b6ff1d89012f178ddf7780400f0748012f15898fcdd48391b6fdde5780400f074dcb8750400`
(the final `dc b8750400` and the two `dd .. 78 04 00` calls are rel32 and are recomputed by the builder from the final addresses).
Order in ART 5: base x saturation, then the user matrix, then the stock mono matrix, so the file matrix is a channel mixer in front of the black-and-white conversion (I; same relative order as the Pop matrix before any later product).

Register use (V, from the listing): the stub changes d1, a0, a1 only (all dead at the site: the callee 0x6F1F9C31 does not restore them and the code after the site reloads d0 / a0 / a1); d2 = 1 and d3 = 0 as the stock sequence leaves them. Stack: the same `call ...,116` as stock.
Cost: 1 extra 3x3 product per job in ART 2-4 and 6 (about 100 instructions; ART 5 on: 2 more). U: LV frame rate unchanged.

### 3.2 Data formats

Unchanged. `docs/look-files.md`: flag bit 1 (9 x s16 Q8 at +552, -1024..1023) is already validated per file (V, `loader6.s` `chk 552, 9, 1024, 2047`). Update the slot table ("Tables a file can set": matrix in ART 1, 2, 3, 4, 6, and 5 if on) and README **after** the camera pass, not before.
The loader and #119 / #27 write through the descriptor fields, so they follow with no change (#27 `APPLY`, #26, #119 all write via DESC).

### 3.3 Merge with the siblings

| Shared item | Rule |
|---|---|
| DESC op 0x22CE0 (one 264-B base op) | #111 (matrix fields), #112 (WB fields) and #25 each carry the **whole** op with different `new` bytes: `merge_specs.py` refuses it (overlapping different changes). Use **one builder** `research_notes/E-P1 SD loader/artslots/build_artslots.py` with `--matrix` / `--wb` / `--art5` that emits `artmat`, `artwb` and `artslots` (= #25 stage A) from the same tables; ship `artslots` (or merge with `--take`). #111 stands alone only for its own camera test |
| C2S 0x6F1B3980 | read-only for #111 and #112; nobody may move it; #119 keeps 0x6F1B3990-39FF, not 3980-398B |
| Ranges 0x6F1B2300-0x6F1B25FF | sub-ranges in 3.1; #111 never writes the #112 / stage-B rows |
| Sites | #111 0x6F1F98F5; #112 0x6F2028C3 (WB); #113 0x6F56F89A and 0x6F56FB15; no byte shared |
| #119 | loader op first, then the descriptor fields (README "Slot descriptors") |
| #27 | `APPLY` starts at 0x6F1B2600; DESC must not move; if DESC moves, the 4-5 descriptor `new` values are regenerated |
| #90 | independent of PX; no stage needed; A5 (clear caches after a slot-table write) not needed for the matrix (recomputed per job, V) |

Line for the README table ("Claimed free space"): `0x6F1B2300-0x6F1B237F (MSTUB), 0x6F1B2500-0x6F1B251F (MATPTR), 0x6F1B2540-0x6F1B259F (MATREC); sub-ranges of #25's row; site 0x6F1F98F5 | #111 ART 2-6 matrix`.
Not claimed: 0x6F4BE850-0x6F4CFFFF (memprobe), 0x6F5CC830+ (scratch).

## 4. Decide before build

| # | Decision | What decides it |
|---|---|---|
| D1 | ART 5 matrix: **off** (as #25 D1; ART 5 is mono by design) or **on** (channel mixer before the mono product, +37 B, +2 products). The issue says "ART 2-6". Compatibility: a file made for ART 1 that sits in ART 5 carries a matrix that was ignored and would change the tone | owner; recommended: build with `--art5`, camera-test it, ship it only if step 7 passes, and say so in the release notes |
| D2 | Behaviour change for existing cards: a look file with flag bit 1 in ART 2, 3, 4, 6 now applies its matrix (it was ignored). Shipped sample files and `tools/epm2mod_luts.py` output carry no matrix (V: `epm2mod_luts.py` header) | owner: accept, note it in the release notes; check the shipped LOOKS files with `python3 -I` before the build |
| D3 | Version digit (v25 start-up stub op 3, 0x205E0) | owner; #25 D5 |
| D4 | One builder for #111 + #112 (3.3) and which spec is released: `artslots`; `artmat` only for isolated testing | coordinator |
| D5 | Base spec: v25 (part convention, merges into rc builds) or v26 (released). Both apply (V scan) | coordinator |
| D6 | Built-in matrices for slots 2-6 (e.g. a teal-orange matrix for ORANGE & TEAL): the MATREC bytes can carry them from the build, but the loader overwrites them when a file is present | out of scope; separate issue |

## 5. Tests for the builder (before any flash)

1. Builder (pattern of `build_arfilm` in #65): reads `builds/e-p1-v25.json`, asserts `expect` of every site / 0xFF run / `expect_sha256` of the DESC op, computes rel32 values and descriptor bytes from the tables in 3.1, refuses overlap with any base op and with the #112 / stage-B rows, writes `builds/e-p1-v26-artmat.json` (no pin).
2. pytest `test_build_artslots.py`: op list = v25 + 3 new ops + 1 site op + 1 changed op; stub bytes disassemble (`mn10300-elf-objdump -m am33-2`) to the listings above; the site jump lands on MSTUB; stub exits land on 0x6F1F9921 / 0x6F1F990B / 0x6F1F9C31; descriptor fields decode to the table; `tools/make.py` output differs from v25 only at the listed ranges; `merge_specs.py` of `artmat` + `artwb` with `--take artslots` gives `artslots` byte for byte; refusal on another base; CLI test.
3. **Simulator** (`mn10300-elf-run`, rig of `research_notes/E-P1 2.6 stage 0/test/` and `E-P1 screen aids/test/run.sh`): call MSTUB with d0 = 0..255, a recorder in place of 0x6F1F9C31. Expect: codes 70 / 79 -> a1 = 0x6F302AB6; 69 / 78, 71 / 80, 72 / 81, 73 / 82 -> the four identity records; 74 / 83 -> the 0x6F1F990B path (A) or the two products user x R then identity x (B); every other code -> 0x6F1F990B. Registers d2 = 1, d3 = 0, a2, a3 preserved. Run the real 0x6F1F9C31 on a test matrix to check `identity x R = R` and the order `user x R`.
4. **Mutation**: builder with `mutmut` as in `tools/pyproject.toml`, expect >= 95 %; stubs with a text mutator over the `.s` (flip each branch, change each constant, drop each instruction) run against the simulator test; report the score and classify every survivor (missing test or equivalent).
5. **CRAP**, threshold 30: builder functions <= 5 each; MSTUB A complexity 4, B 5, both tiny. Report numbers with the build.
6. Whole-image check: `python3 -I tools/release_check.py` style apply + verify; diff against v25 = the ranges in 3.1 only.

## 6. Camera test checklist (owner)

Set up: language English, RAW+JPEG, tripod, fixed light, colour chart with saturated red / green / blue patches and a grey card. Flash with OK held. Files built with the snippet in `docs/look-files.md`, neutral curve, flag bit 1 only, named by slot (`ART1.LUT` ... `ART6.LUT`):
**MSWAP** = `0 0 256 / 0 256 0 / 256 0 0`; **MGAIN** = `320 0 0 / 0 256 0 / 0 0 160`; **MMIX** = `384 0 0 / 0 256 0 / 0 0 128` (symmetric, so valid for ART 5 whatever the convention).

| # | Do | Pass if |
|---|---|---|
| 0 | MENU > FIRMWARE | BODY shows the new digit |
| 1 | No files. Shoot the chart in ART 1-6 and in P with Natural | each slot as on v25 (patch means within 2 levels of v25 shots of the same scene; ART 3 and ART 6 tint unchanged); no hang |
| 2 | **MSWAP** in ART 1 (reference), then ART 2, 3, 4, 6 (restart between) | red and blue swapped in every slot, patch means within 5 of the ART 1 shot; ART 2 keeps its glow |
| 3 | **MGAIN** in ART 4 and ART 3 | red patch redder by about 25 %, blue darker, grey card warm; same in both |
| 4 | **MSWAP** in ART 4 and ART 6, live view | the live view shows the swap, no flicker, same frame rate (U) |
| 5 | The same files with Picture Mode 7-12 in P, A, S, M | same result as the slot |
| 6 | An invalid file (curve falling) in ART 2 | built-in look kept, no hang |
| 7 | D1 on only: **MMIX** in ART 5, still and live view | still and LV stay black and white; the red patch is brighter and the blue patch darker than without the file; grain unchanged |
| 8 | D1 on only: **no file** in ART 5 | as v25 (tone unchanged) |
| 9 | A look without matrix flag (shipped samples) in ART 2-4, 6 | unchanged against v25 |
| 10 | Burst with a film look | still one photo |
| 11 | `tools/photo_check.py` on the card | 0 errors |
| 12 | `docs/camera-checklist.md` rows 1-13 | all pass; row 4 order ART 5, ART 2, ART 6, ART 1: **ART 1 in colour** |
| 13 | Switch off and on | slot looks kept (files are read at start) |

Measurements that decide U items: patch means from the JPEGs (Pillow); step 2 settles ART 2 / ART 6 buffered stills, step 4 settles LV, step 7 settles the ART 5 order and c38 in LV.

## 7. Regression list

Rows 1-13 of `docs/camera-checklist.md`; ART 1 with its LEICA M matrix and with a file; vignette slots (ART 1, 3, 4, 6); ART 2 glow, ART 5 grain / mono; peaking and Fn menu (2.5/2.6); aspects; stock Picture Modes and burst. Not modified here: the settings getter stub 0x6F1B4000, route-A stub 0x6F1B2200, loader, WB code.

## 8. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| Wrong slot index in the stub | matrix in the wrong slot | I; simulator covers all 256 codes |
| Bad stub bytes or rel32 | hang or corrupt image on the first develop (the matrix runs in every job) | I; disassembly and simulator before flashing |
| Identity product not bit-exact in hardware | tiny colour change in file-less slots | I (arithmetic exact); step 1 measures it |
| Large matrix overflows the hardware range | clipped or wrapped colours | U; loader allows -1024..1023; step 3 uses 1.25x; test a 2x file once |
| Old files change look in ART 2-4, 6 (D2) | existing look files that carry a matrix shift colour | by design; release notes |
| ART 5 mixer (D1) | tone change of existing ART 5 files with a matrix | opt-in |
| DESC op merge (3.3) | descriptor fields of one sibling lost | builder rule |

Rollback: hold OK at power-on with v25 / v26 alone in `DCOLYMP`; the site is pipeline code, not the updater path (0x6F1BB018, V). Set Picture Mode to a stock entry before flashing other firmware.

## 9. Effort

S to M: two stubs of at most 88 B, 3 data ops, 5 descriptor fields, one shared builder, one simulator test. No loader work, no menu, no text.
