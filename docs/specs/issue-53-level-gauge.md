# Spec: issue #53 (SA-16) enhanced electronic level gauge: numeric tilt readout

Status: research done 2026-12-08, static only, **nothing built, nothing flashed**. Issue: https://github.com/Ilia/pen-ep-mods/issues/53.
Labels: **V** read from the stock bytes (address given), **I** inferred, **U** needs a camera measurement or an owner decision.
Stock: `firmware/OLY_E_068_1402_0000_0000.BIN`, block 0 at 0x6F191420 (block-0 offset = address - 0x6F191420).
Disassembly helper: `build/toolchain/bin/mn10300-elf-objdump -D -b binary -m am33-2 --adjust-vma=0x6F191420 build/OLY_E_068_1402_0000_0000/b0.bin` (after `tools/oe.py unpack`).

## 1. Goal and acceptance (from the issue)

Audit the native E-P1 level gauge and sensor axes; enhance the readout **only if** a reliable tilt sensor and accessible data are verified. Do not invent a missing axis. Keep native behaviour and stored settings. No new persistent setting unless necessary.

| ID | Acceptance (issue) | Meaning for this build |
|---|---|---|
| AT1 | Compare readout with known horizontal / vertical references and rotations; verify calibration and unknown sensor state; native behaviour kept; no unsupported axes | Camera steps 3-5 (section 8). Only the two axes the stock gauge already has (roll, pitch) are shown |
| AT2 | Invalid / unavailable input and incompatible contexts: no partial state, no hang; baseline when disabled | `--.-` for flag != 1 or stale sequence; no text when the stock gauge is off; contexts that refuse the plane draw nothing |
| AT3 | Regression (COMMON.md gates: P/A/S/M, ART, menu, playback, capture, power cycle, file decoding) | section 9 |
| AT4 | Evidence: hashes, inputs, expected vs actual, open items | section 8 tables, sha256 of stock and build recorded |

## 2. Verdict: sensor audit

**Feasible. Effort M** (stage A diagnostic is S). The E-P1 firmware contains a complete tilt-sensor stack and a native gauge, so the answer to "does it have a level" is yes in software (V). Whether the chip is fitted and answers on this body is **U** and is the first camera step (section 8, step 1). If step 1 fails, record "not feasible on this body" and stop; nothing here is then built.

### 2.1 Stock facts

| What | Address / source | Label |
|---|---|---|
| Debug-shell text of the driver: `latest acceleration!!`, `latest acceleration MG!!`, `acc x:` / `y:` / `z:`, `offset x/y/z` and `...DOWN`, `sensitivity table`, `acc rotate`, `acc temp`, `acc temp ad:` | 0x6F3290AD, 0x6F3290DF (block-0 0x197C8D) | V |
| Debug-shell text of the angle layer: `slope init ok!`, `state:`, `roll:`, `pitch`, `roll_flg:`, `pitch_flg`, `origin:0 / 90 / 270 / DOWN`, `per slope adj com / opt / res / strct x y z temperature retrv_cycle` | 0x6F32C094 (`roll:`), 0x6F32C0A0 (`roll_flg:`) | V |
| Boot: slope init `0x6F2A2F85` is called from 0x6F1BB312 in a straight run of init calls (no model test seen) | 0x6F1BB312 | V (call), I (not model-gated) |
| Slope init: creates a task (`call 0x6F1BBAB0`, entry 0x6F2A2FCE, stack 0x600, arg 10), sets 0x6023540A = 0 (running flag), 0x60235407 = 1 | 0x6F2A2F85-0x6F2A2FCB | V |
| Driver: open 0x6F293B48, read(unit in d0) 0x6F293C46, close 0x6F293BDD; 3 units, each x / y / z halfwords, default 0x2000; offset (user `0x6F2A32C9` subtracts the stored offset) | 0x6F293A8A-0x6F294180 | V |
| Task loop: idles unless 0x6023540A == 1; takes a sample (0x6F2A3090: error 1 if any axis above 200, 2 above 600), converts with 0x6F2A3110 (clamp +-1000, float library: I asin x 180 / pi) into doubles at 0x6023540C / 0x60235414 / 0x6023541C, ring store 0x6F2A3166 | 0x6F2A2FCE-0x6F2A3166 | V / I |
| Read API `0x6F2A2DCF(a0 = 10 B buffer)`: +0 state byte, +2 roll, +4 roll_flg, +6 pitch, +8 pitch_flg (halfwords). Result x10 (multiply by 10.0, constant 0x40240000 at 0x6F2A2E15) so **0.1 degree** | 0x6F2A2DCF-0x6F2A2EC0 | V (layout), I (unit) |
| Wrapper `0x6F354670(d0 ignored, a0 = &{roll, flag}, a1 = &{pitch, flag})`, flag normalised to 1 = valid. Start 0x6F354646 (-> 0x6F2A2DA4: sets 0x6023540A = 1, posts a message with 0x6F1A0507), stop 0x6F354650 (-> 0x6F2A2DC5) | 0x6F354646-0x6F3546B1 | V |
| Gauge update `0x6F361840`: wrapper, then `0x6F362EF5(d0, a0 = &roll pair, a1 = &pitch pair)`. Calls at 0x6F361838 (before) and 0x6F36186B (after the wrapper). No direct caller and no 32-bit reference found (so called by pointer, I) | 0x6F361840-0x6F3618D5 | V / I |
| `0x6F362EF5` quantises into the gauge model: bytes 0x6023F4D9-0x6023F4E5 (accessors 0x6F362FFC-0x6F363043), step from 0x6018D58C / 0x6018D58E (setter 0x6F362EE6). The gauge icons are drawn by 0x6F3656xx / 0x6F3720xx / 0x6F382Fxx with the image primitive 0x6F37E7C9; the "level" icon test is -9..+9 on the model value | 0x6F362EF5-0x6F3630C9, 0x6F36576D | V / I |
| Stock enable: info **398** (tag 0x30A1, 1 B, default 0, prm record `{0x30A1, 1}` at 0x6F2D4A24, value-list record 0x6F4A5430), getter `0x6F34CA1E(d0 = id)`. Display item **407** (tag 0x30B1): 0x6F3DFA1C shows the gauge (`call 0x6F390034`) when 407 == 0 and 398 != 0; 0x6F39524F(407, 0 / 1 / 17) shows or hides it. "Started" flag 0x6023ECC8 (1 after 0x6F354646) | 0x6F3DFA1C, 0x6F3616F8, 0x6F3DFA6A | V |
| Stock menu rows: LEVEL GAUGE item 398 (element 759) in Custom screens 5, 6, 7 group 4; LEVEL ADJUST item 2204 (element 794) in group 9; tables 0x6F46E928, 0x6F46E9FC, 0x6F46F980, 0x6F46FA00, 0x6F471768, 0x6F471838 | menu dump (`menus.txt`, scratchpad `ep1-menu`) | V |
| Texts (block 1): 437 "LEVEL GAUGE" (GUI 493, 0x21E78A), 473 "LEVEL ADJUST" (0x21EB26), 364 "It adjust the 0 level to the current position." (0x21E09C) | text table 0x21F914 | V |
| LEVEL ADJUST handler 0x6F3BCC9A: after the confirm dialog, `mov 398,d0; mov 1,d1; call 0x6F3946E0` (turns the gauge on) | 0x6F3BCCD4 | V (code), I (meaning) |
| Same angle code exists in E-P2 (E070 1.3) and E-P3 (E085 1.6) images (`slope init ok!`, `per slope adj com`) | strings in each block 0 | V |

### 2.2 Not found (U)

How raw samples arrive (interrupt or bus); the on-screen position of the stock gauge and which INFO styles show it; whether the unit changes in portrait (state byte, `origin:` strings); the sign of roll and pitch; the sample rate of the angle task; temperature compensation effect.

## 3. Design

### 3.1 Tap (read-only)

Hook the stock gauge's own update call so the readout always equals what the stock gauge sees.

| Item | Value |
|---|---|
| Site | 0x6F362EF5, block-0 offset 0x1D1AD5 |
| Stock bytes (assert) | `47 00 f8 92 04` = `mov a1,(sp)` (2 B) + `movbu d0,(4,sp)` (3 B); next stock instruction `f0 68` at 0x6F362EFA |
| New bytes | `dc <rel32>` = `jmp lvl_tap` (5 B; rel32 = lvl_tap - 0x6F362EF5, from the linker symbol) |
| Return | `jmp 0x6F362EFA` |
| Other entries into 0x6F362EF6-0x6F362EF9 | none (rel16 / rel32 call, jmp and 32-bit pointer scan: 0 hits) |
| Registers | d1 only. The callers (0x6F361838, 0x6F36186B) save d2, d3, a2, a3 with the `call` register list, so those may be clobbered; d0, a0, a1 are arguments and must be intact at the replay |

`lvl_tap` (assembled with `build/toolchain/bin/mn10300-elf-as`, 64 B, object checked 2026-12-08):

```
lvl_tap:  mov    a1,(sp)             ; replay
          movbu  d0,(4,sp)           ; replay
          movbu  d0,(0xAF339E89)     ; orientation byte (the gauge's d0)
          movhu  (a0),d1  ; movhu d1,(0xAF339E80)   ; roll, 0.1 degree
          movhu  (2,a0),d1; movhu d1,(0xAF339E82)   ; roll flag
          movhu  (a1),d1  ; movhu d1,(0xAF339E84)   ; pitch
          movhu  (2,a1),d1; movhu d1,(0xAF339E86)   ; pitch flag
          movbu  (0xAF339E88),d1 ; add 1,d1 ; movbu d1,(0xAF339E88)   ; sequence, wraps
          jmp    0x6F362EFA
```
Rules (as the v25 stubs): no call out, no blocking, writes only to its own 10 bytes. It runs in the UI task on the stock cadence of the gauge. It never starts or stops the angle task and never writes stock state.

### 3.2 State record (RAM, uncached alias, in the s0 `.data` run)

| Offset | Size | Name | Meaning |
|---|---|---|---|
| 0xAF339E80 | s16 | `lvl_roll` | roll, 0.1 degree (I) |
| 0xAF339E82 | u16 | `lvl_rflag` | 1 = valid (I) |
| 0xAF339E84 | s16 | `lvl_pitch` | pitch, 0.1 degree |
| 0xAF339E86 | u16 | `lvl_pflag` | 1 = valid |
| 0xAF339E88 | u8 | `lvl_seq` | incremented by every tap call |
| 0xAF339E89 | u8 | `lvl_orient` | the gauge's d0 byte |
| 0xAF339E8A-8F | 6 B | stage B | `shown_roll`, `shown_pitch` (s16 each), `last_seq`, `stale` |

Initial image values: flags 0, seq 0 (explicit `.data` ops, `.bss` stays forbidden, as stage 0).

### 3.3 Stage A: diagnostic (`e-p1-v26-lvl-diag`)

`lvl_diag()` called from `s0_lv` in place of the "2.6" demo: one line, scale 2, left edge as stage 0, digits only: `RRRR rf PPPP pf SS 398 ST` = roll (signed decimal), roll flag, pitch, pitch flag, sequence (hex, 2 digits), info 398 (via a new `fw_info` thunk to 0x6F34CA1E), started flag 0x6023ECC8 (byte read). Redraw when any value changes. No claim about units or signs; the owner records them (section 8). `fw_info` thunk: `add -4,sp; call 0x6F34CA1E,[d2,d3],12; add 4,sp; rets` (the pattern of the five existing thunks).

### 3.4 Stage B: readout (`e-p1-v26-lvl`)

`lvl_draw()` (own function; **not** inside `s0_tick`, CRAP):

1. Enabled when `fw_info(398) != 0` (the stock LEVEL GAUGE row). No `ov_user` bit (D8).
2. Fresh when `lvl_seq != last_seq` within the last 30 passes (about 1 s at the 60 ms live-view pass, I); else `stale` and the text shows `--.-`.
3. Valid when `lvl_rflag == 1` and `lvl_pflag == 1`, per axis. An invalid axis shows `--.-` alone.
4. Format `R+01.2 P-00.4`: sign, two digits, point, one digit, value clamped to +-99.9. Glyphs used: `R P 0-9 + - .` (all in the stage-0 font).
5. Dead band: the shown value changes only when the new value differs by 2 (0.2 degree) or more, or the flag or stale state changes. Redraw only when the text changes, or the plane was lost (stage 0 `owned`).
6. White, scale 2, at the position of decision D1. No write to stock state.
7. Orientation: v1 shows the values as the gauge gets them. A portrait grip may swap or negate axes (U); the stage-A log decides if a swap is needed (D5).

### 3.5 What is not done

Own angle computation from raw samples (needs the unit tables and calibration, which the stock path already applies). Starting the angle task without the stock gauge (0x6F354646: needs flag and message handling shared with the UI; D2). A second gauge icon, a bar or a horizon line (the 8-colour plane could do it later). Changing LEVEL ADJUST.

## 4. Patch sites

| # | Address | Block-0 offset | Stock -> new | Size |
|---|---|---|---|---|
| 1 | 0x6F362EF5 | 0x1D1AD5 | `47 00 f8 92 04` -> `dc <rel32>` (`jmp lvl_tap`) | 5 B |
| 2 | `.text` of the s0 link | link address | 0xFF -> `lvl_tap` (64 B) + C (`lvl_diag` or `lvl_draw`, `lvl_fmt`) + thunk `fw_info` (20 B) | budget **512 B** |
| 3 | `.data` | 0xAF339E80 | 0xFF -> 16 B record (initial zero) | 16 B |

Everything else in the build is `builds/e-p1-v26-s0.json`, replayed verbatim. No menu, text, element, setting, Fn value or palette change. Nothing is written outside 0xFF runs except the 5 hook bytes.

## 5. Build spec and builder

| Item | Value |
|---|---|
| New specs | `builds/e-p1-v26-lvl-diag.json`, then `builds/e-p1-v26-lvl.json`. New files only; never edit a pinned spec |
| Starts from | `builds/e-p1-v26-s0.json` (195 ops, sha256 ed100c41...7601f) and its framework `research_notes/E-P1 2.6 stage 0/` (`build_s0.py`, `src/s0.c`, `fw.S`, `s0.ld`, `tools/elf_ops.py`). Copy into a new `research_notes/E-P1 level gauge/` (`build_lvl.py`, `src/lvl.c`, `src/lvl_tap.S`, `src/lvl.ld`); do not edit the stage-0 files |
| Merged builds | Stage B joins the #49 compositor as one widget (no `ov_user` bit, D8); `lvl_tap` and `lvl_draw` go into the same link. Standalone stage A and B use the s0 link directly |
| FIRMWARE digit | as stage 0 (BODY 2.6). **Decide before build** (D6) if the diag build gets a distinct digit |
| Dependencies | none for the diag build. Stage B: #49 for the shared plane (optional in v1; the s0 link alone works) |

## 6. Free space and clashes (checked against `docs/specs/README.md`, 2026-12-08)

| Resource | Used here | Checked against |
|---|---|---|
| Code, merged build | **0x6F335400-0x6F3355FF (512 B)** at the end of the shared s0 / #49 `.text` (#49 asserts 0x1000 = ends 0x6F335200; #51 raises it to 0x1200 = 0x6F335400; #50 adds 256 B inside). The shared assert becomes 0x1400. | #17, #42, #49, #50, #51 (same link, not overlapping); #48 starts 0x6F336000 (not touched) |
| Code, standalone diag / B | s0 link: after s0's 843 B, about 0x6F33454C-0x6F33474B (512 B). Not a claim for a merged build | s0 |
| RAM | **0xAF339E80-0xAF339E8F** (16 B) | #42 uses 0xAF339E10-5F, #48 0xAF339E00-5F, #49 0xAF339E00-0F, #52 0xAF339E60-7F, #46 0xAF339FC0-FF: no overlap. (#42 and #48 overlap each other at E20-5F: not mine to fix) |
| `ov_user` bit | **none** in v1. Bit 5 (reserved in #49 3.1) is taken by #47 depth of field; bits 0-4, 6, 7 are #49's. A toggle for the level text needs a second `ov_user` byte (decide with #50, D8) | #49 table; #47 README line |
| Hook 0x6F362EF5 | only #53 | no other spec hooks the gauge or reads 0x6023F4xx / 0x6023ECC8 |
| Setting 398 / 407, elements 759 / 794, text 437 / 473 / 364 | read only, none written | #28 and #31 list value **398 as an Fn value** (a different id space, the Fn function list); this spec does not touch the Fn lists |
| Settings, menu rows, elements, Fn values, palette | **none new** | |

README additions (clash index line and claimed-space row) were added with this spec.

## 7. Decide before build (owner)

| # | Decision | Default |
|---|---|---|
| D1 | Position of the text in the 320x240 plane | bottom-left x 8, y 200 (clear of the stage-0 demo at y 108); fix after the #49 probe shows the stock gauge position |
| D2 | Text only while the stock gauge is on (default), or also with it off (needs our own start of the angle task) | stock gauge on |
| D3 | Colour | white; green within 0.3 degree needs #49's palette |
| D4 | Dead band | 0.2 degree |
| D5 | Portrait grip: swap or negate axes | not in v1; decide from stage A |
| D6 | Distinct FIRMWARE digit for the diag build | no, the same 2.6 |
| D7 | Stale timeout | 30 passes (about 1 s), tune on the camera |
| D8 | Toggle: follow the stock row only (default), or a second `ov_user` byte through #50 (all 8 bits of the first are taken: #49 bits 0-4, 6, 7 and #47 bit 5) | follow the stock row |

## 8. Camera test plan

First flash is the unmodified stock or v25 file, as always (README). Full battery, formatted card, `DCOLYMP` holds one file.

| # | Do | Pass / record |
|---|---|---|
| 1 | **Stock firmware.** MENU > Custom > LEVEL ADJUST on a flat table, then LEVEL GAUGE ON; live view, cycle INFO | A gauge shows and moves when you tilt. If no row, no gauge, or it never leaves rest: the sensor is unusable, stop and record "not feasible" (U decided) |
| 2 | Flash `e-p1-v26-lvl-diag`; MENU > Setup > FIRMWARE | BODY 2.6; start-up time as v25; the gauge still works as in step 1 |
| 3 | Camera flat, gauge ON | roll and pitch near 0, both flags 1, sequence climbs. Record jitter over 30 s (U) and the sequence rate (U, sets D7) |
| 4 | Tilt 5, 10, 20 degrees each of left, right, up, down against a phone clinometer or a wedge; then the portrait grip | Table of readings: sign of each direction, error, which axis moves. Decides D5 and the unit (0.1 degree = 10 for 1 degree, I) |
| 5 | LEVEL GAUGE OFF, then ON | OFF: sequence frozen (stage A); ON: it counts again |
| 6 | LEVEL ADJUST on a tilted surface, then flat | Readings re-zero as the stock gauge does (calibration kept) |
| 7 | Flash `e-p1-v26-lvl`; repeat 3-6 | The text follows the tilt; changes in 0.2 degree steps; no flicker; `--.-` when the gauge is off or stale; no text in menus, playback, Live Control |
| 8 | Shoot 5 JPEG + RAW with the text on, and a burst; `cd tools && uv run --no-project --with pillow --with rawpy python -I photo_check.py "/Volumes/NO NAME/DCIM"` | 0 errors; the text is not in the images |
| 9 | Cadence: compare live view smoothness with v26-s0 (phone slow motion) | not slower |

**Regression:** P/A/S/M and ART 1-6 each take a photo; face detection on (iAUTO): no text, stock face frames; MF + PEAKING as v25 (stage 0 yields, no text there, expected); magnify x7 / x10; movie button; HDMI: no text; power cycle: LEVEL GAUGE setting kept; hold OK at power-on with the card: the updater runs (the stub is in the kernel range); `docs/camera-checklist.md` rows 1-13.

## 9. Unit and simulation tests (host)

- `build_lvl.py` tests (pytest, `uv run --no-project --with pytest`): the hook op asserts the stock 5 bytes at 0x6F362EF5 and the next instruction `f0 68`; `jmp` target equals the `lvl_tap` symbol; the stub bytes disassemble to the listing in 3.1; new ranges are 0xFF in stock and in `e-p1-v26-s0` and not referenced (stage-0 reference scan); no overlap with the ranges in section 6; the build differs from s0 only by the named ops; `tools/make.py apply` + `verify` pass.
- Simulator (`mn10300-elf-run`, harness of stage 0): the real `lvl_tap` entered the stock way with a fake `0x6F362EF5` continuation: RAM record equals the two input pairs, seq increments and wraps 255 -> 0, d0 / a0 / a1 / sp unchanged at the continuation, d2 / d3 / a2 / a3 untouched. `lvl_fmt` against a C model for every value -999..999 plus 32767 / -32768 (clamp), sign, leading zeros. `lvl_draw`: enabled / disabled, fresh / stale, flags 0 / 1 / 2, dead band edges (differ by 1 and by 2), redraw only on change.
- Mutation: no C mutation tool is wired; use the stage-0 text mutator on `lvl.c`, `lvl_tap.S` against the simulator tests, and mutmut on `build_lvl.py` and any new Python. Every survivor triaged (missing test: write it; equivalent: say why). Target: no survivor in `lvl_fmt`, the dead band, the stale test, the hook asserts.
- CRAP (threshold 30): `lvl_draw` split into `lvl_fresh`, `lvl_fmt`, `lvl_text`; keep each below complexity 12. No C coverage tool: use simulator branch coverage, or report complexity only and say coverage is not measured. Python by coverage.py branch + radon.

## 10. Risks and recovery

| Risk | Effect | Label | Recovery |
|---|---|---|---|
| Sensor not fitted or silent | flags never 1 | U | Step 1 decides before any flash |
| Tap breaks the gauge update | gauge wrong or UI hang | I, low (64 B, replayed stock bytes, no call) | OK held at power-on with the stock BIN; battery pull, same again |
| Torn or noisy values | jittering number | U | dead band, stage A numbers |
| Text over stock OSD rows | clutter | U | position D1 |
| Signs reversed or portrait differs | misleading number | U | stage A table, D5 |
| Gauge item shown in no INFO style, so no tap calls | no text | U | stage A step 5; then D2 (own start) |
| Kernel-range stub on the update path | harmless if the stub is right | I | stage-0 evidence: the range is restored at reset; OK-held updater test |

Going back: flash `e-p1-v25`, `e-p1-v26-s0` or the stock BIN the same way. Set Picture Mode to a stock entry first if film looks are on.

## 11. Not found / not done (static research limits)

- Chip, bus and sample path of the sensor; the sample rate.
- Position and style list of the stock gauge on screen.
- Units (0.1 degree is inferred from a x10 constant) and signs.
- Portrait behaviour (state byte and `origin:` strings suggest a unit orientation, not traced).
- Whether the gauge item appears in the E-P1's live-view INFO styles (the menu rows exist, V).
