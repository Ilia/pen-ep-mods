# Spec: issue #80 (EX-05), exposure compensation in M with Auto ISO: `e-p1-v26-evm`

Issue: https://github.com/Ilia/pen-ep-mods/issues/80 (EX-05, P2, feasibility first; prerequisites in the issue: EX-01 = #76, EX-02 = #77, CT-08).
Date 2026-12-08. Static research plus an assembled and disassembled patched copy of block 0 (scratch only). Nothing built, flashed or written to `builds/` or `build/`.
Labels: **V** read from the bytes (address given), **I** inferred, **U** needs a camera measurement or an owner choice.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Stock = `firmware/OLY_E_068_1402_0000_0000.BIN`, unpacked block 0 `build/OLY_E_068_1402_0000_0000/b0.bin`. Base spec for the new build: `builds/e-p1-v25.json` (never edit it).
Prior art: `third_party/EPM2Mod/experiments/2026-11-17-auto-iso-min-shutter/NOTES.md` section 6 (E-PM2: the filler gates EV in M, a 2-byte patch; **the E-P1 is different, see 2.2**), #76 (same set / mode blocks), #116 (EV facts), #79 (ISO in M), #77 (Auto ISO lists).

## 0. Verdict

**Feasible for the exposure engine, effort S** (one 6 B hook + one 41 B stub). In M with ISO AUTO and no flash, the stock still-AE ignores EV on purpose (one mode test, V). The stub makes that one case use the P/A/S path, so EV moves the ISO Auto result by the same amount as the EV step (I, from the code; U until a shot). Fixed ISO in M, flash, S/P/A: bit-identical to stock.
**What the bytes cannot show (U, decided by a 5-minute camera test, section 7 step 0):** (a) that the camera lets you choose ISO AUTO in M at all (menu ISO-AUTO = ALL; the code path exists, V), (b) how a user *enters* EV while in M (the stored EV setting 3 is kept across modes, I; the EV button/Live Control item in M was not traced), (c) whether the live view in M follows EV (it does not, V for the context builder 0x6F20AB61; the LV AE has no EV term at all, #116).

## 1. Goal and acceptance (from the issue)

Exposure compensation works in the Auto ISO modes the camera supports, in particular M + Auto ISO; fixed-ISO M keeps its semantics. Stock behaviour and stored settings stay when the feature is not used; no new persistent setting unless needed.

| ID | Criterion | Pass if |
|---|---|---|
| AT1 | Fixed aperture and shutter, ISO AUTO, EV -2 ... +2 (1/3 steps) over a steady scene | EXIF ISO changes by the same number of stops as EV (+-1/3 EV), until DEFAULT / HIGH LIMIT is hit; the limit state is the stock one (ISO sticks at the limit) |
| AT2 | Negative / fallback | M with a fixed ISO: no change for any EV; flash on: stock; EV 0: equal to stock; P / A / S equal to v25; no hang, no other setting changes |
| AT3 | Regression | `docs/camera-checklist.md` rows 1-13, `tools/photo_check.py` 0 errors, P/A/S/M, ART, menu, playback, power cycle |
| AT4 | Evidence | sha256 of stock and build, EXIF (ISO, shutter, aperture, ExposureBias, flash) of every shot, open items |

Done when: Step 0 recorded; the build verifies (`make.py`, builder tests, stub vectors); AT1-AT4 pass on the camera; stock restore checked (ST-05, #6).

## 2. Facts

### 2.1 Where EV comes from (V)

| Fact | Where | Label |
|---|---|---|
| EV = setting 3, tag 0x80BA (u16, Q8 EV, 1/256 EV, range -768 ... +768). The four `mov 0x80BA,d0` sites are all `call 0x6F1C0401` (get): 0x6F20AF2E (LV builder A, gated), 0x6F20B701 (still builder), 0x6F56073A (LV builder B, **not** gated), 0x6F56A6A4 (state flag). No site writes the setting by that tag, so no code resets EV when the mode changes | scan of block 0 | V |
| Still input block (`set`, built at 0x6F20B3C8-0x6F20B83B): +0 shutter 0x80DA, +2 **ISO 0x810A (0 = AUTO)**, +4 aperture 0x80CA, **+6 EV 0x80BA**, +8 flash comp 0x81AA, +10 0x8BEA, +12 0x8E5A. The EV is stored at +6 in every mode with no mode test (0x6F20B701-0x6F20B716). After it, 0x6F20BE8E (1 for mode 6 or 58) only decides where a bracket step goes: in M into the shutter (set+0), else into EV (set+6) (0x6F20B7C5-0x6F20B7D6) | 0x6F20B6A0-0x6F20B7DD | V |
| Mode block +3 = tag 0xC011 (mode, 6 = M), +5 metering, +6 flash on/off (`stb_onoff`), +7 flash mode | fill 0x6F20B3C8 | V |
| LV context builder A 0x6F20AB61 stores EV in ctx+42 **except in M / 58, where it stores 0** (`clr d0`, 0x6F20AF2B). (The #116 spec says "stores 1": it is 0.) Builder B 0x6F560651 stores the EV in every mode (0x6F56073A -> ctx+42). The LV AE does not use ctx+42 for brightness (#116 2.1) | 0x6F20AF1E-0x6F20AF42, 0x6F56073A | V |
| 0x6F56A69E: flag = 1 if mode == 6 **or** EV != 0, else (setting 11 test) 0 / 2. So the camera treats M like "compensation active" for that flag | 0x6F56A69E-0x6F56A6D5 | V (code), I (purpose) |

### 2.2 The stock rule that drops EV in M (V)

Still AE `0x6F55E431` (called from 0x6F20B3A9) -> `0x6F55E5F4` -> **`0x6F55EB50` (the only caller, 0x6F55E5F7; call list [d2,d3,a2,a3], so d2 is free)**. Entry: d0 = metering bias (from 0x6F55FE43), `(4,sp)` = set block, `(8,sp)` = mode block, d3 = out block X, a2 = record Z.

| Step | Address | What | Label |
|---|---|---|---|
| Mode test | 0x6F55EB67-0x6F55EB70: `movbu (a0),d1` (mode+3); `cmp 6,d1; beq 0x6F55EB71; cmp 58,d1; bne 0x6F55EB7C` (bytes `a506 c806 a53a c90d`) | M or 58 -> M branch, else the general branch | V |
| M branch 0x6F55EB71 | `X+10 = d0` (no EV), `Z+30 = 0`, then 0x6F55EBBF | EV (set+6) is **never read in M** | V |
| General branch 0x6F55EB7C | flash tests, then **0x6F55EBAD**: `X+10 = d0 + set+6 (EV)`, `Z+30 = EV`, then 0x6F55EBBF | EV added | V |
| Common 0x6F55EBBF | `X+12 = set+8`, `X+44 = d0 + Z+30`, clamp `X+10` to +-768 unless mode+26 != 0, add the calibration bias (0x6F55EBF8, prm 0x3FDA) and return | | V |
| Use | 0x6F55E5F4: `Z+0 = result`, `Z+2 = BVraw - result`. M path 0x6F55ED17 (`0x6F55ECC9` takes it for mode 6 / 58): `if set+2 == 0 (ISO AUTO)`: `Sv = X+8 + Tv - Z+2`, clamped to DEFAULT / HIGH LIMIT (0x6F55ED78-0x6F55EDF9) | M with ISO AUTO is handled by stock code, so ISO AUTO in M is a supported state | V |

So in M, `Z+2` carries only the metering bias; adding EV in the general branch gives `Sv += EV` (+1 EV = one stop more ISO), as in the E-PM2 harness (I; U on the camera). Manual ISO in M never uses `Sv` from this path, so the stub is gated on ISO AUTO.

### 2.3 ISO AUTO in M, stock (V text and code, I mapping, U behaviour)

| Fact | Where | Label |
|---|---|---|
| Menu: Custom E "ISO-AUTO" (setting 360, tag 0x9FC1, list `01 00 03 00` at 0x6F49FEB2, default 1 at 0x6F49E948, labels "P/A/S" and "ALL") with the help texts "It is effective in the P/A/S exposure modes." / "It is effective in all the exposure mode." (block 1 0x21DD6C) | #77 section 2.1, text scan | V |
| No code reads tag 0x9FC1 as an immediate (scan of b0-b3; the only hit is the tag table 0x6F3E4DF0). Where the mode rule for ISO AUTO is applied (menu list, mode change) was **not found** | scan | V (absence), U |
| The AE M path handles ISO = 0 (2.2), the program record of M carries the Sv marks (#77 2.2) | | V |

## 3. Design

Reuse the stock general branch. No new setting, text, element, Fn value, RAM or lookup.

| Case | Behaviour |
|---|---|
| mode 6, ISO AUTO (set+2 == 0), flash off (mode+6 == 0) | jump to 0x6F55EBAD (EV added, same as P/A/S) |
| mode 6 otherwise (fixed ISO, flash on) | stock M branch 0x6F55EB71 |
| mode 58 | stock M branch (mode 58 not identified; left alone) |
| every other mode | stock general branch 0x6F55EB7C |

Entering EV in M is not part of the build (see D1): the value set in P/A/S (or wherever the camera allows it) is the one used. The owner decides after Step 0.

## 4. Patch sites (block 0; `expect` = bytes read from stock and v25)

| # | Address / offset | Stock -> new | Size |
|---|---|---|---|
| 1 | 0x6F55EB69 / 0x3CD749 | `a5 06 c8 06 a5 3a` (`cmp 6,d1; beq; cmp 58,d1`) -> `dc 97 37 dd ff cb` (`jmp 0x6F332300`, nop). The `c9 0d` at 0x6F55EB6F stays (dead). No branch targets 0x6F55EB6A-0x6F55EB6F (scan) | 6 B |
| 2 | 0x6F332300 / 0x1A0EE0 | 0xFF x 41 -> `evm` (below) | 41 B |
| 3 | version digit 0x205E0 | take the single op of `e-p1-v26-sa-sens2` in place of v25's (FIRMWARE shows BODY 2.6); drop in a merge that has it | 18 B |

The 41 bytes (assembled and linked at 0x6F332300 with `build/toolchain`, patched copy disassembled, scratch `evm.S` / `patched_b0.bin` in `/private/tmp/claude-501/-Users-ilia-Source-shuttertime-marketing/5869423d-1ecb-4f20-98bf-3f8149e0a18a/scratchpad/research/80/`; copy `evm.S` to the research folder):
`a506 c91e 5c04 f868 02aa 00c9 105c 08f8 4806 aa00 c907 dc97 c822 00dc 56c8 2200 a53a c8f9 dc58 c822 00`

```
evm:    cmp   6,d1                 # d1 = mode (movbu (a0),d1 at 0x6F55EB67)
        bne   notm
        mov   (4,sp),a0            # set block
        movhu (2,a0),d2            # ISO, 0 = AUTO
        cmp   0,d2
        bne   stockm
        mov   (8,sp),a0            # mode block
        movbu (6,a0),d2            # flash on/off
        cmp   0,d2
        bne   stockm
        jmp   FW_PA                # 0x6F55EBAD  general branch: EV added
stockm: jmp   FW_M                 # 0x6F55EB71  stock M branch
notm:   cmp   58,d1
        beq   stockm
        jmp   FW_NM                # 0x6F55EB7C  stock general branch
```
Uses d1 (as stock), d2 and a0 only; entered by `jmp`, so sp and the saved list are those of 0x6F55EB50. `jmp` is `dc rel32` (relative to the instruction start; the builder computes it, the assembler does with symbols and `--defsym`).

## 5. Free space and clashes (after `git pull`, 2026-12-08, all `docs/specs/*.md`)

- **Claimed here: 0x6F332300-0x6F33233F (64 B, 41 used), no RAM.** 0xFF in stock (V); no `builds/e-p1-v1*.json` / `e-p1-v2*.json` op overlaps 0x1A0EE0-0x1A0F5F (scanned). Neighbours: #79 0x6F3322C0-0x6F3322FF, #77 0x6F332240-0x6F3322BF, #26 0x6F332200-0x6F33223F, #31 0x6F332000-0x6F3321FF, Option-C blob 0x6F332600. #35's fallback shrinks to 0x6F332340-0x6F3325FF.
- Hook 0x6F55EB69 (inside 0x6F55EB50): written by no other spec; the AE core 0x6F55E431-0x6F55FB6E is touched by none (#116 hooks 0x6F5631A4 in the LV engine).
- Shares nothing with #76 (hook 0x6F20B838), #77 (data), #79 (dial lookup), #116. #79 makes ISO a dial item in M: with a fixed ISO this stub does nothing; with ISO AUTO it adds EV.
- Version op 0x205E0 as in #76.

## 6. Build, tests, mutation, CRAP

- Spec `builds/e-p1-v26-evm.json` = v25 ops + row 3 + rows 1-2. Builder `research_notes/E-P1 ev in M/build_evm.py` (new; helpers of `build_sa.py`): asserts `expect`, asserts 0xFF in stock and v25 and unreferenced, assembles `evm.S` with `build/toolchain`, computes both `dc rel32`, runs `tools/make.py`.
- pytest `test/test_build_evm.py`: stock bytes at 0x6F55EB69; the 41 B equal the assembly; both jumps land on 0x6F55EBAD / 0x6F55EB71 / 0x6F55EB7C and the hook on 0x6F332300; only the listed ranges differ from v25; range not used by another spec.
- Stub vectors (`mn10300-elf-run`, as #76): the stub with a model of 0x6F55EB50's branch choice. Inputs mode 0..255 (focus on 5, 6, 7, 57, 58, 59), ISO 0 / 0x0600 / 0x0B00, flash 0 / 1 / 2 / 255, EV -768 / 0 / 768; the observed exit address must equal the model's (PA only for mode 6, ISO 0, flash 0). 3 x 3 x 4 x 3 x 256 modes = 27,648 vectors; registers d0, d3, a2, sp unchanged on exit.
- Mutation: a text mutator over `evm.S` (constants +-1, branch senses, deleted instructions, swapped jump targets), expected 100 % killed by the vectors, equivalents listed (e.g. `d2` vs `d3` as scratch is not equivalent: d3 is live, a mutant using it must die). `build_evm.py`: AST mutator, every survivor listed as a missing test or an equivalent mutant. Report the numbers with the build. There is no maintained mutation tool for MN10300; say so.
- CRAP (threshold 30): builder functions complexity <= 10; assembly has 4 branches.

## 7. Camera test checklist

| # | Do | Pass if |
|---|---|---|
| 0 | **Stock or v25, no build.** Custom E > ISO-AUTO = ALL; ISO = AUTO. Dial to M. Is ISO AUTO still selected and usable (ISO row, Live Control)? Is the EV button / Live Control EV item usable in M? Set EV +2 in A, switch to M, return to A: is it still +2? Same scene, M f/4 1/60: 3 shots with EV 0 and 3 shots with EV +2 carried from A | record each; if ISO AUTO cannot be chosen in M, stop and report (then the feature has no use) |
| 1 | **EXIF baseline**: `exiftool -ISO -ShutterSpeed -FNumber -ExposureCompensation -Flash` of the step-0 shots | stock ISO equal at EV 0 and EV +2 (EV ignored in M) |
| 2 | Flash `e-p1-v26-evm`; FIRMWARE | BODY 2.6 |
| 3 | M, ISO AUTO, ISO-AUTO = ALL, DEFAULT 200, HIGH LIMIT 6400, f/4 1/60, steady dim scene. EV -2, -1, 0, +1, +2 carried from A (or set in M if step 0 allows), 3 shots each | ISO tracks EV one stop per EV (+-1/3), EV 0 equals step 1; ISO stops at HIGH LIMIT / DEFAULT |
| 4 | Same with fixed ISO 800 in M, EV +2 carried | exposure unchanged against v25 |
| 5 | Flash on (if available), M, ISO AUTO, EV +2 | same as v25 |
| 6 | P, A, S, iAUTO, ART with EV -2 / +2 | same exposure as v25 (`photo_check.py`) |
| 7 | AE BKT in M with ISO AUTO | bracket still moves the shutter (stock rule), EV on top |
| 8 | Meter bar / exposure indicator in M with ISO AUTO and EV +2 | record (U) |
| 9 | Live view in M with EV +2 | record: not expected to follow EV |
| 10 | Power cycle, ALL RESET, hold OK at power-on with the card | EV kept as in v25; updater runs |
| 11 | `docs/camera-checklist.md` rows 1-13 | all pass |

## 8. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| ISO AUTO cannot be chosen in M on the E-P1 (rule applied in the menu code) | the patch is dead but harmless; stop at step 0 | U |
| EV set in P/A/S is forgotten in M, then the user is surprised by a shifted ISO | wrong exposure, no crash; mitigate with a visible EV (D1) | I |
| `Z+30` (0 in stock M) now holds EV in this case; its readers 0x6F55E946 and 0x6F55F87B / 0x6F55F8BA are in the program-shift code | same as P/A/S, read, not run | I |
| Meter bar in M shifts with EV | cosmetic | U |
| Stub or hook bytes wrong | AE task fault: no photo; recover by the updater (hold OK at power-on); the code is reached only after start-up | I |

Rollback: power off, flash the previous file; hold OK at power-on with the card (the updater runs before the AE tasks start, I as #76).

## 9. Decide before build

| ID | Decision | Options |
|---|---|---|
| D1 | How the user sets EV in M | (a) none: the value from P/A/S carries over (recommended for v1, no code); (b) open the stock EV Live Control item in M (needs a trace of the per-item "disabled" rule 0x6F37B0AF / 0x6F37A982, **not done**); (c) Fn / dial combo through #28 / #34 writing setting 3 (M) |
| D2 | Flash on in M | stock (recommended, as written) or EV also with flash (drop the mode+6 test) |
| D3 | Mode 58 | untouched (not identified) |
| D4 | Fixed ISO in M | untouched (recommended, FR1 "do not alter fixed manual exposure semantics") |
| D5 | LV in M follows EV | not in this build; needs the LV AE (#116 territory), U |
| D6 | Base | v25 only, or the merged v26 |

Dependencies: step 0 camera result; #76 / #77 are independent in code (same blocks, different sites). Effort: S for the engine; M if D1 (b) or (c) is wanted.
