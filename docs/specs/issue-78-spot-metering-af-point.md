# Spec: issue #78 (EX-03), spot metering at the active AF point: `e-p1-v26-spotaf`

Issue: https://github.com/Ilia/pen-ep-mods/issues/78 (P2, enhancement, research). Date 2026-12-08. Static research, nothing built, nothing flashed, nothing written to `builds/` or `build/`.
Labels: **V** read from the bytes or code (address given), **I** inferred, **U** needs a camera measurement.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Base spec for the new build: `builds/e-p1-v25.json` (never edit it). Stock file sha256 `5d132d84...cbe654`; the unpacked `build/OLY_E_068_1402_0000_0000/b0.bin` (sha256 starts `e9530ead`) was the source of every byte below.
Prior art: the E-PM2 build `spot-af-2` of EPM2Mod, **camera-passed on 2026-11-24** (`third_party/EPM2Mod/experiments/2026-11-24-af-spot-metering/NOTES.md`, `docs/guide/spot-metering.md`). The E-P1 has the same exposure code family: same tables, same constant 266, same settings. That is the strongest fact in this spec.

## 1. Goal and acceptance (from the issue)

Spot metering follows the selected AF point where geometry and metering support it. The native centre spot stays the default. No new persistent setting unless needed. Unsupported AF modes fall back clearly.

| ID | Criterion | Pass if |
|---|---|---|
| AT1 | Split bright/dark chart. Metering SPOT. AF mode single target. Move the AF point between a bright and a dark area (arrow keys in the AF target screen) | Exposure (live view brightness and shutter in P, and the photo) follows the point. Centre spot baseline unchanged when the point is the centre |
| AT1b | Same for SPOT HI and SPOT SH | Same follow; the offsets (HI brighter, SH darker) still apply |
| AT2 | Negative and fallback | ESP, centre-weighted, all-targets AF, face priority on, non-4:3 aspect, MF, movie: exposure as in v25. No hang, no setting change |
| AT3 | Regression | `docs/camera-checklist.md` rows 1-13; P/A/S/M, ART, playback, burst, power cycle |
| AT4 | Evidence | sha256 of stock and build, per-point results of section 8, open items |

Done when: the host tests (section 7) pass, the build verifies (`make.py`), and AT1-AT4 pass on the camera. If the photo does not follow the live view (section 8 step 6), stop and write the still-path design; do not tune the hook.

## 2. Facts

### 2.1 Metering in stock

| Fact | Where | Label |
|---|---|---|
| Metering = setting 2, prm **0x80A1**, default 2 (record `{0x80A1, 1, default 2}` at 0x6F2D4B24). 0 = centre-weighted, 1 = spot, 2 = ESP (same values as the E-PM2; the live-view pick 0x6F5630C8 gives 1 -> block +0, 2 -> +2, 0 -> +6) | 0x6F2D4B24, 0x6F5630DE..0x6F563102 | V (record, pick), I (names) |
| SPOT HI / SPOT SH = prm **0x9699** (1 = HI, 2 = SH). In a scene mode the builder reads prm 0x97A9 and 0x8E81 instead (same branch as the E-PM2) | 0x6F20B453, 0x6F20B466, 0x6F20B46E..0x6F20B481 | V |
| Live-view context builder 0x6F20AB61.. fills: +7 HI/SH, +9 metering (0x80A1), +25 prm **0x84D1**, +26 prm **0x88B2** (AF target) | 0x6F20ACD3..0x6F20ACFB, 0x6F20AE58, 0x6F20AE6B | V |
| Still builder 0x6F20B3xx: +4 HI/SH, +5 metering (same prms) | 0x6F20B453..0x6F20B491 | V |
| **Result block P** (5 u16, the "W+1336" block of #116): +0 spot BV, +2 ESP BV, +6 CW BV, +8 (other). `0x6F5630C8` and `0x6F56312F` choose among them by metering | 0x6F562598 (`mov 1336`), 0x6F5630C8 | V (offsets), I (names: matches the E-PM2 result struct) |
| HI / SH offset: 0x6F563243 reads prm 0x40CA (HI) or 0x40DA (SH) and is called only when ctx metering == 1 (spot). It adds to the spot result, so a moved window moves HI / SH with it | 0x6F563152..0x6F563158, 0x6F563243 | V |

### 2.2 Where the spot window is (the hook point)

| Fact | Where | Label |
|---|---|---|
| **Zone builder 0x6F55AC8B** (block-0 0x3C986B): `mov a2<-a0; a3 = (140,a2) = P; a0 = (120,a3)` (the 18 x 18 s16 BV grid pointer), calls 0x6F55B1D0 (+8), **0x6F55ACCE (spot, +0)**, 0x6F55AD96 (+6), 0x6F55AF1C. Its three callers are all in the live-view AE engine: 0x6F5625A1, 0x6F563B2B, 0x6F566549 | 0x6F55AC8B..0x6F55ACCB | V |
| The call to the spot routine is `cd 32 00 f0 30` = `call 0x6F55ACCE,[d2,d3,a2,a3],48` at **0x6F55AC9C** (block-0 0x3C987C), preceded by `mov a2,a0` (0x6F55AC9B). After it: `mov d0,d1; exthu d1; cmp 0` at 0x6F55ACA1 | 0x6F55AC9C | V (bytes read) |
| **Spot routine 0x6F55ACCE**: loops i, j = 0..3 over the 4 x 4 byte map at **0x6F5A4AB0** (`00 04 04 00 / 04 05 05 04 / 04 05 05 04 / 00 04 04 00`). Cells with value 5 (centre 2 x 2) and 4 (ring of 8) are summed per zone and counted. Cell address = grid + 2 x (18 i + j) **+ 266** (`fa 60 0a 01` = `movhu (266,a0),d0` at **0x6F55AD25**, block-0 0x3C9905). 266 = 2 x (7 x 18 + 7): the window is grid rows 7-10, columns 7-10, fixed in code, no table | 0x6F55ACF8..0x6F55AD36 | V |
| Spot BV = (zone5 average x 230 + zone4 average x 26 + 128) >> 8, weights `e6 00 1a 00` at **0x6F5A4A90**; written to `(0,P)` (`movhu d0,(a0)` at 0x6F55AD90). So the spot is 90 % the 2 x 2 core and 10 % the ring. There is no second map or weight set (the E-PM2 tele-converter variant B has no twin: 0x6F5A4AA0.. is zero) | 0x6F55AD45..0x6F55AD92 | V |
| One call site serves live view, THROUGH_UPDATE (1285), ONCE (1282), the pre-still messages (1290 / 1291 reach 0x6F5630C8 at 0x6F561AC9) and HI / SH | callers above | V (calls), I (still path) |
| The 18 x 18 grid: row stride 18 (`udf00 18` at 0x6F55ACF3). Aspect rows shrink it (ar2 notes: T1/T2 (18,14), (18,13) for 21:9 / 65:24), so a window moved by rows is only safe at 4:3 | `research_notes/E-P1 aspect ratios/README.md` | V (stride), I (rows vs aspect) |

### 2.3 The AF point

| Fact | Where | Label |
|---|---|---|
| Selected AF target = prm **0x88B2** (u8, record default 0 at 0x6F2D9DA8). AF target mode = prm **0x84D1** (record default 0 at 0x6F2D4D94). Code tests `0x84D1 == 2` at 0x6F20EB4F (E-PM2: 2 = all targets, 0 = single) | records, 0x6F20EB3E..0x6F20EB51 | V (reads), I (meaning 2 = all) |
| **11 AF areas** (E-PM2 has 35). Key -> area index: 15-byte key list 0x6F30F62C `0e 01 02 03 0f 10 04 00 05 11 12 06 07 08 13` -> 0x6F30F5E0 values 0..14, looked up by 0x6F24F77E (called at 0x6F240037 from the area-to-centre function 0x6F240017) | 0x6F24F77E | V |
| Area index 1..13 -> jump table **0x6F30E35C** -> centre (x, y) u16 pairs at **0x6F30CC62**: (1411,908) (2016,908) (2621,908) / (806,1513) (1411,1513) (2016,1513) (2621,1513) (3226,1513) / (1411,2118) (2016,2118) (2621,2118) in a **4032 x 3024** frame; indices 4 and 10 and 0 and 14 are invalid (fall back to the centre 0x6F240113). Pitch 605 | 0x6F240017..0x6F24011F, 0x6F30CC60 | V |
| So the key -> point map is: k=1,2,3 top row; **k=16, 4, 0, 5, 17** middle row (0 = centre = the default); k=6,7,8 bottom row. Keys 9-15, 18, 19 are not valid points (centre) | derived | V |
| "Special frame" (the magnify / zoom frame position): s16 x, y at 0x60214994 / 0x60214996, -100..+100, turned into sensor units `(v+100) x 4032/200` by 0x6F251CF1; "active" test 0x6F251C5E (af type word 0x60214970 == 0x1600 / 0x1202, flag (20,a0)) | 0x6F251C5E, 0x6F251CF1 | V (code), I (meaning) |
| The AF-point value that the AF code reads at 0x6F240034 (`movbu (4,a1)`) is the same setting 0x88B2 (the packet builder 0x6F253098..0x6F2530BB writes 0x84D1 and 0x88B2 next to each other) | 0x6F2530AB | I |

### 2.4 Unknown that only the camera settles

- **U1 field alignment.** Which part of the frame the 18 x 18 grid covers. With full-frame coverage the cell pitch is 224 x 168 sensor units and the stock window (cells 7-10) is centred on AF area (2016, 1513) exactly. On the E-PM2 the grid covered 93.75 % and the same formula was off by under one cell (camera-passed). Test: step 4 below.
- **U2 meaning of 0x84D1 values on the E-P1** (2 = all targets is I).
- **U3 whether the photo follows the live view** (the still AE takes the pre-still result of the same engine: I; the E-PM2 photos did follow).
- **U4 relation of the 80 x 60 hardware statistics grid to the 18 x 18 BV grid** (not traced; the zone builder only sees the 18 x 18 s16 grid, which is all the hook needs).

## 3. Design

One hook, one stub, one 20-byte table. Stock code and tables are not edited. The stub runs only on the live-view AE engine path, and keeps the stock call whenever any guard fails.

Idea: before calling the stock spot routine, move the grid pointer `(120,P)` by the cell delta of the selected AF point, call the stock routine, put the pointer back. The window then reads the cells under the point. Cell delta = (r0 - 7) x 18 + (c0 - 7) with `c0 = round(X / 224) - 2`, `r0 = round(Y / 168) - 2` for the area centre (X, Y) (I: full-frame grid, U1).

Guards (all must hold, else the stock call): metering == 1 (0x80A1), aspect code == 1 (prm 0x3081, 4:3 only in v1), AF target mode != 2 (0x84D1), key < 20, delta != 0.

### 3.1 Patch sites

| # | Address | Block-0 offset | Stock -> new | Meaning | Label |
|---|---|---|---|---|---|
| 1 | 0x6F55AC9C (5 B) | 0x3C987C | `cd3200f030` -> `dc6432deff` | `call 0x6F55ACCE,[d2,d3,a2,a3],48` -> `jmp 0x6F33DF00`. The stub makes the same call itself and jumps back to 0x6F55ACA1 | V (bytes read; the rel32 is for the stub at 0x6F33DF00, builder recomputes) |
| 2 | 0x6F33DF00-0x6F33DF98 (153 B incl. 20 B table; budget 256 B to 0x6F33DFFF) | 0x1ACAE0 | 0xFF -> `spot_stub` + `tab` | new code and data | V (size from `mn10300-elf-as` in scratch; call/jmp targets resolved by the builder) |

State: none. Settings, menu rows, texts, element ids, Fn values: none. Exif keeps MeteringMode Spot.

### 3.2 Stub source (assembled in scratch, not committed; the builder re-assembles it)

```
	.set FW_GET,0x6F1C0401   .set ACCE,0x6F55ACCE   .set BACK,0x6F55ACA1
spot_stub:                       ; a0 = a2 = ctx, a3 = P, in the frame of 0x6F55AC8B
	getter 0x80A1 ; extbu ; cmp 1 ; bne keep      ; metering: 1 = spot
	getter 0x3081 ; extbu ; cmp 1 ; bne keep      ; aspect 4:3 only
	getter 0x84D1 ; extbu ; cmp 2 ; beq keep      ; all targets: centre
	getter 0x88B2 ; extbu ; cmp 20 ; bcc keep     ; unknown key: centre
	mov tab,a0 ; movbu (d0,a0),d1 ; extb d1 ; beq keep   ; delta 0: centre
	add d1,d1                    ; cells -> bytes
	mov (120,a3),d0 ; mov d0,(sp)                ; save the grid pointer in the frame's 4-byte local
	add d1,d0 ; mov d0,(120,a3)
	mov a2,a0 ; call ACCE,[d2,d3,a2,a3],48
	mov (sp),a0 ; mov a0,(120,a3)                ; put it back
	jmp BACK
keep:	mov a2,a0 ; call ACCE,[d2,d3,a2,a3],48 ; jmp BACK
tab:	.byte 0,-75,-72,-69,-3,3,69,72,75,0,0,0,0,0,0,0,-5,5,0,0
```
`getter X` = `mov X,d0 ; mov 0,a0 ; clr d1 ; call FW_GET,[d2,d3],12` (the form used at 0x6F20ACD3 etc.).
Why it is safe (V from the code): the getter's `ret [d2,d3],12` keeps a2 / a3; the caller `call 0x6F55AC8B,[a2,a3],12` leaves 12 - 8 = 4 bytes of local at `(sp)` that 0x6F55AC8B never uses (it uses no `sp` slot); `call ACCE,[d2,d3,a2,a3],48` restores a2 / a3, returns the status in d0, and `mov d0,d1; exthu d1; cmp 0` at BACK needs d0 intact (the stub uses only a0 after the call).

### 3.3 Table `tab` (key -> cell delta; I for the geometry, V for the keys and centres)

| k | point (X, Y) | c0, r0 | delta cells |
|---|---|---|---|
| 1 / 2 / 3 | (1411,908) / (2016,908) / (2621,908) | (4,3) / (7,3) / (10,3) | -75 / -72 / -69 |
| 16 / 4 / **0** / 5 / 17 | (806,1513) / (1411,1513) / centre / (2621,1513) / (3226,1513) | (2,7) (4,7) (7,7) (10,7) (12,7) | -5 / -3 / **0** / +3 / +5 |
| 6 / 7 / 8 | (1411,2118) / (2016,2118) / (2621,2118) | (4,11) (7,11) (10,11) | +69 / +72 / +75 |
| 9-15, 18, 19 | not valid points | - | 0 |

Every window stays in the grid (columns 2-15, rows 3-14). Reading is by the stock routine itself.

### 3.4 Variants (decide before build)

| Variant | Change | Use |
|---|---|---|
| A (this spec) | pointer shift, stack local | first camera test |
| B | copy 0x6F55ACCE (200 B) into free space with the window offset in a register | if A shows a race or a wrong frame (U); about +200 B, no shared pointer is touched |
| C | "special frame" as second source (like `spot-af-2`): while 0x6F251C5E says active, use `(0x60214994 / 6)` -> X, Y | after A passes; +about 70 B |

## 4. Free space and clashes

- Claimed: **0x6F33DF00-0x6F33DFFF (256 B, 153 B used)**, no RAM. It is 0xFF in stock (V) and in every `builds/*.json` (no op covers block-0 0x1ACAE0-0x1ACBDF or 0x3C987C-0x3C9880: scanned 2026-12-08). No 32-bit word with a 0x?F alias points into the range (V, scan of block 0).
- Checked against every file in `docs/specs/` after `git pull` (2026-12-08): #52 ends at 0x6F33DEFF (0x6F33DC00-0x6F33DEFF); #35's old fallback 0x6F33DC00-0x6F33DFFF is shrunk by #52 and #35 now uses 0x6F340100-0x6F3403FF, so 0x6F33DF00-0x6F33DFFF is free; #69 starts at 0x6F33E000. If #35 still wants its fallback, move this spec to 0x6F33B100-0x6F33B1FF (also 0xFF; between #57's 0x6F33B000-0x6F33B0FF and the screen-aids row run from 0x6F33B800, **decide before build**).
- Hook site 0x6F55AC9C: no other spec touches the zone builder 0x6F55AC8B. #116 hooks 0x6F5631A4 in the same engine (different function, no overlap; the two merge as is).
- No element ids, settings, Fn values, RAM, text.
- Aspect specs (#57, #58, #59) add codes 6, 7, 9 (and 5, 8): the stub tests code == 1 only, so they need no change. If an aspect later gets a correct grid, widen the test.

## 5. Build spec

`builds/e-p1-v26-spotaf.json`, new, from `builds/e-p1-v25.json` (ops by reference or by the helper the other v26 builders use; `expect` bytes asserted). Two new ops (3.1) plus the version-digit ops of the other v26 builds if the owner wants FIRMWARE to read 2.6 (copy from `builds/e-p1-v26-sa-sens2.json`). Builder: `research_notes/E-P1 spot AF/build_spotaf.py` (new folder, source `spot.S`, test `test_build_spotaf.py`); reuse `parts_from`, `Plan`, `assemble`, `elf_ops` of `build_sa.py` and `tools/elf_ops.py`. `make.py` pins the sha256 only after the camera pass.
Merge: add the two ops to any v26 build; nothing else to share. Order independent.

## 6. Decide before build

1. Free-space address: 0x6F33DF00 (default) or 0x6F33B100 (4).
2. Variant A, B or C (3.4).
3. Always on, or behind a setting. The issue says no new setting unless needed; default here is always on whenever metering is SPOT / HI / SH and a single AF point is chosen (stock behaviour changes only for those users). A menu row would need a spare setting (none checked): owner to decide.
4. Aspect gate: 4:3 only (default) or also 3:2 / 16:9 after a grid-row check.
5. What `0x84D1 == 2` means (U2): read the value on the camera (section 8 step 2) before trusting guard 3.
6. Table geometry: full-frame (224 x 168 per cell, default) or 93.75 % like the E-PM2 (cell 210 x 157 from x 252, y 189): decide after step 4.
7. ST-10 (named prerequisite in the issue): not looked up; no code dependency was found.

## 7. Tests and quality gates

| Layer | What |
|---|---|
| Builder | `make.py` verifies expect bytes (0x6F55AC9C `cd3200f030`, 0xFF over 0x6F33DF00-0x6F33DFFF), size 153 <= 256, rel32 of the jmp, block layout, checksums. One test per assertion in `tools/test_tools.py` style; one that re-assembles `spot.S` and compares the bytes |
| Host model | 20-line Python model of the stub: inputs metering 0..3, aspect 0..9, mode 0..3, key 0..255, grid pointer; outputs the pointer passed to ACCE (or "stock"). Vectors: all 20 keys x guards, k = 20, 255, delta 0, and the table equals `round(X/224)-2`, `round(Y/168)-2` for the 11 centres |
| Simulator | Run the assembled stub in `mn10300-elf-run` (harness as `research_notes/E-P1 screen aids/test/run.sh`): fake getter, the real 0x6F55ACCE copied from stock into the fake image, a 324-cell grid with a unique value per cell. For each key check the 2 x 2 core reads cells (r0+1..r0+2, c0+1..c0+2). Check: `(120,P)` restored, d0 status unchanged, a2 / a3 / sp preserved, guards each force the centre |
| Mutation | The stub is assembler; there is no mutation tool for MN10300. Mutate `spot.S` with the text mutator used for `sa.S` (constants +-1, branch senses, table values), target >= 95 % killed by the simulator vectors, list every survivor as a missing test or equivalent. Mutate the host model and the builder with mutmut; report score and survivors |
| CRAP | Builder functions <= 10 complexity; stub branch count 5 (guards) |

## 8. Camera test (owner; one build, nothing else combined)

| Step | Do | Pass if / record |
|---|---|---|
| 0 | Flash `e-p1-v26-spotaf`. Language English, empty card, P mode | FIRMWARE shows the build; normal start-up |
| 1 | Metering ESP, centre point, then each of the 11 points (LEFT / AF target screen) | Exposure as v25 (not spot) |
| 2 | Metering SPOT. AF area all targets, then single target | Record what the AF area screen shows. All targets: spot stays at the centre (expected). Single: see step 3 |
| 3 | Dark room, one small bright lamp or a bright / dark split chart on a tripod. SPOT, single target. Put the point on the lamp, then on dark | Shutter (P) or live view brightness differs by several EV, lamp darker picture than dark; centre point = v25 value |
| 4 | Corners and ends: k=1, 3, 6, 8, 16, 17 (top / bottom row, left / right end) | Each follows its point. If a point meters beside the target by one cell, record the direction: that fixes U1 (decision 6) |
| 5 | SPOT HI and SPOT SH on the same scene | Same follow; HI brighter than SPOT, SH darker, by the stock amounts |
| 6 | Shoot at the lamp point and at the dark point, 3 shots each. `tools/photo_check.py` on the card | Photos differ by the same EV as the preview (U3); 0 errors. EXIF MeteringMode still Spot |
| 7 | Face priority on, a face at the edge | Meters at the AF point, not the face (as E-PM2) |
| 8 | 16:9, 3:2, 6:6, 21:9, 65:24: SPOT at an off-centre point | Centre spot, no hang (4:3-only gate) |
| 9 | MF, C-AF, movie, ART 1..6, burst, magnify | No hang; exposure as v25 |
| 10 | Regression: checklist rows 1-13, power cycle, hold OK at power-on | all pass |

## 9. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| Grid does not span the AF frame as assumed | spot lands a cell beside the point | U1 (retune `tab`, no code change) |
| `(sp)` local is not free in 0x6F55AC8B | corrupt return or wrong pointer restore: first live view hangs or reboots | I (0x6F55AC8B uses no sp slot; the simulator test must run the real `call [a2,a3],12` frame); use variant B if in doubt |
| Another task reads the grid pointer during the 200-cycle window | one wrong BV once | U (no other reader found in the engine) |
| 0x84D1 values differ from the E-PM2 | all-targets mode would follow a point, or single target would not | U2 |
| Photo does not follow the preview | feature half works | U3 |
| Hook on the live-view path: a bad byte freezes live view | camera hang | same class as #116 |

Rollback: power off, flash the stock file or `e-p1-v25` (`bodies/e-p1/NOTES.md` flow). Hold OK at power-on for the updater if the camera does not start; the hook runs only in live view, after the updater. Set Picture Mode to a stock entry first (README).

## 10. Regression list

Rows 1-13 of `docs/camera-checklist.md`; ESP / centre-weighted metering unchanged; all-targets AF; face detection; AE lock; exposure compensation; auto ISO; ART live view speed; movie. Also #116 if merged (same engine).
