# Spec: issue #41 (SA-04) focus contrast meter, build `e-p1-v26-meter`

Written 2026-12-08 from static research. Nothing here is built or camera-tested. Labels: **V** read from the bytes or from an
Opus-verified research note (cited), **I** inferred, **U** needs a camera measurement. "Decide before build" items are open choices,
not guesses: the implementer must settle each one (with the owner) before writing code.

## 1. Goal and acceptance (from the issue, SA-04)

Show a contrast meter for a centre region in MF live view. It rises towards best focus. It is **relative** (not a distance) and says so.

| Id | Criterion | Pass if |
|---|---|---|
| AT1 | Sweep MF on a fixed chart | Bar peaks at the same ring position on 5 sweeps (+-1 click of the ring); a flat wall stays below 20 % of the bar; no overflow glitch (bar never wraps or jumps to full on a flat scene); also run at 2 brightness levels |
| AT1b | Disable / clean view | Meter gone in AF live view, menu, playback, Live Control. Full "disable" switch and clean view belong to #49 / #51 (see section 3.4) |
| AT2 | Negative | Face detection on: no meter, no hang. HDMI/EVF: none. Magnify x7/x10 and movie button: no hang. No setting changes (no new setting in v1) |
| AT3 | Regression | docs/camera-checklist.md rows 1-13 on the build; peaking colours and cadence as v25; `tools/photo_check.py` on the shots: 0 errors, no meter in any JPEG/RAW |
| AT4 | Evidence | sha256 of stock and build, test chart, bar readings, limits recorded in `research_notes/E-P1 focus meter/README.md` |

Non-goals: absolute distance, AF-unit statistics (see 2.4), new menu rows, a label font beyond 3 glyphs.

## 2. How stock works (facts to reuse)

### 2.1 The hook and the draw primitive (all V, from `research_notes/E-P1 screen aids/` and `E-P1 focus peaking/overlay.md`, both Opus-verified)

| Item | Value |
|---|---|
| Peaking body entry (v25 / sa) | 0x6F1B1F35 (block-0 offset 0x20B15), inside v25's stub op at 0x20B00 (op 38 in `builds/e-p1-v25.json`); stock bytes 0xFF; v25 bytes `fc cc 21 9a 00 00` (mov 0x9A21,d0) |
| Called by | v25 trampoline 0x6F1B1F20: `call 0x6F1B1F35,[d2,d3,a2,a3],20`; the trampoline is entered from the mov-task wait wrapper 0x6F52FB4E (once per pass, at least every 60 ms in live view) |
| Contract | body leaves with `ret [d2,d3,a2,a3],20`; d0-d3, a0-a3 are free inside it |
| Existing 2.6 body | `research_notes/E-P1 screen aids/src/sa.S`, 559 B at 0x6F1B5F00-0x6F1B612E, entered by `jmp 0x6F1B5F00` (5 B `dc cb 3f 00 00`) written over the first instruction of v25's body |
| Plane | 0xAEE20000, 320x240, 1 byte per pixel, index 0 transparent, index 1 white (palette set at start-up), palette at 0x6025D1CC. The cell loop of sa.S writes **every** plane pixel on each redraw (2x2 per cell, 160x120 cells), so anything else drawn must be drawn after it in the same pass |
| Show / hide | `FW_SHOW` 0x6F520F17 (d0 = 2, d1 = 0x1F01 show; d0 = 4 hide), gate 0x6F5220CB, display size 0x6F5342AD, settings getter 0x6F1C0401 |
| Guards | MF flag byte 0x601F79A5 == 1, live-view flag 0x601F79AD == 1, wait time-out 0x6025D328 == 60, face plane byte 0x60266769 != 0, display size 0 (LCD), gate 0 |
| Redraw cadence | sa.S `MASK` = 1: every 2nd pass once shown |

### 2.2 The live-view image (V, frame-format.md / sa.S, Opus-verified)

Displayed buffer = `table[(idx + 2) mod 3]`, table 0x6F595BE0 (stock words 0xAE637000, 0xAEA2B800, 0xAE242800; read by me: V), index u32 at
0x6025D664 (must be < 3). Luma sample s of a line is at byte `4*(s/2) + s%2`; stride 3840 B; 240 lines (960 samples, 921,600 B). The
peaking cell grid reads Y at `base + 7680*cy + 12*cx`, the right neighbour at +5, the lower one at +3840.

### 2.3 Free space (V, checked again from the stock bytes)

| Range | Stock | Use |
|---|---|---|
| 0x6F1B6130-0x6F1B6CF0 (offset 0x24D10-0x25900, 3,008 B) | all 0xFF; sa.S ends 0x6F1B612E; the screen-aids run is 0x6F1B5F00-0x6F1B6CF0 | meter code (~350 B) |
| 0xAF1B1F16-0xAF1B1F1F (offset 0x20AF6-0x20AFF, 10 B) | all 0xFF; next to sa's state bytes 0xAF1B1F10-15; v25's stub starts 0x6F1B1F20 | meter state (4 B used) |

RAM at 0xAF1B1F16 is the uncached alias of the same flash-copied run, as sa's bytes are (camera-proven for v22-v25 state bytes: I for 0x16+, same page).

### 2.4 Why not the AF contrast unit (I, from focus-af.md, fenykl)

The contrast statistics unit (0x9AE00000, ISR 0x6F272D7F) is fed only while an AF client is attached; in MF stock attaches none. An own client is medium-hard
and can stall AF. Not used. The CPU sum is the only practical source. Decided in the issue text as well.

## 3. Design

### 3.1 Measurement (the "meter value")

Window: 64 x 48 cells = cx 48..111, cy 36..83 (centre 40 % x 40 % of the frame; build constants `WX0,WY0,WW,WH`). Per cell:
`d = |Y(x+1) - Y(x)| + |Y(y+1) - Y(x)|` exactly as the peaking loop (same reads). `SUM = sum d` (max 3072 x 510 = 1,566,720, fits 32 bits and 21 bits: **no overflow**).
`RAW = SUM >> 10` (0..1530). Start address `base + 7680*36 + 12*48 = base + 277,056`; last read `base + 642,617` < 921,600 (V by arithmetic).
Cost: 3,072 cells x about 20 instructions = about 61 k instructions, about +10 % on a redraw of the existing 19,200-cell loop (I; **U** cadence).

### 3.2 Normalisation and display (relative, no division by zero)

State (u16 at 0xAF1B1F16 `REF`, byte at 0xAF1B1F18 `HOLD`, boot value 0xFF.. = unset):
1. `REF` unset (0xFFFF) -> `REF = FLOOR`.
2. `RAW > REF` -> `REF = RAW`; else `REF -= REF >> DECAY` (DECAY 5: halves in about 22 redraws); then `REF = max(REF, FLOOR)`.
3. `LEN = min(BARW, RAW * BARW / REF)` with `BARW = 40`. REF >= FLOOR > 0, so no division by zero. A flat scene has RAW << FLOOR, so the bar stays short (relative to FLOOR, not to itself).
4. Optional peak tick: `HOLD = max(LEN, HOLD)`, `HOLD` drops 1 px every 4th redraw; draw one white column at HOLD.
5. Reset `REF`/`HOLD` to unset when the meter is hidden, and when the magnify state changes (prm 0x98D1 / 0x9812 idx 1: absolute level differs under the 1:1 window; I).

Constants to tune after the first flash (all `.set` in the source, so a tuning build is a rebuild, not a redesign): `FLOOR` default 24 (mean gradient about 8 per cell: **U**, measure flat wall and chart), `DECAY` 5, `BARW` 40, `WX0..WH`.
Decide before build: division by `divu` (MDR set, stage 0's canary used `divu` in the simulator only, not on a camera) or a division-free form (`REF` kept as a power of two, `LEN = (RAW * BARW) >> k`). Recommended: `divu`, with the division-free form as the fallback if the camera shows a hang or a wrong bar.

### 3.3 Drawing (plane coordinates)

After the cell loop and before the show: outline box x 140, y 216, 42 x 8 px, index 1; fill columns x 141 .. 141+LEN-1, rows y 217..222, index 1; bytes written with `movbu`
(plane base 0xAEE20000 + 320*y + x). Max writes: 2*42 + 2*6 + 40*6 = 336 bytes. Bounds: y 216..223 < 240, x < 182 < 320 (V by arithmetic).
**U**: whether y 216..223 collides with the stock bottom info row / Live Control; plane z-order against the stock OSD is **U** (stage 0 check 5). `BAR_X`, `BAR_Y` are constants; if it collides, move the bar up or to a side.
Caption: v1 draws a 3-glyph "REL" (5x7 bitmap, 21 B table, scale 1) at x 140, y 207, index 1, to mark the value as relative (FR1). Decide before build: "REL" caption (recommended), or no caption and the wording only in README / menu documentation.

### 3.4 Gating and settings (decide before build)

No dormant setting is left: 30 and 399 go to ZEBRA and PEAKING LVL (screen aids), 264 is PEAKING. The issue says no new persistent setting unless needed.
Prerequisites in the issue are #38 (SA-01, closed, peaking, v25) and #49 (SA-12, configurable overlays, open, no design built).
Options for the first build:

| Option | Meter shows when | Pros / cons |
|---|---|---|
| A (recommended for the test build) | MF + live-view flag + the normal guards, always | No setting, no menu work; cannot be turned off except by leaving MF. Test-candidate only |
| B | as A and PEAKING != OFF | Owner can switch it off with the existing row; but the meter cannot be tested without peaking marks |
| C | by an `ov_mask` bit from #49's SCREEN AIDS row | The release form; blocked until #49 exists |

Build with A and a build constant `GATE_PEAKING` (0 = A, 1 = B) so B is a rebuild; fold into #49's row later (set the `MT` bit from its value). Meter must not need peaking: with PEAKING OFF the existing loop runs with threshold -511 (no marks) so it still clears the plane (V: `sa.S` draw path).
The `LAST` key becomes `pk | zb << 2 | mt << 4` so a change hides once and re-shows (sa.S logic). If key == 0 the body hides, as now.

## 4. Patch sites and new code (build spec `e-p1-v26-meter`)

Start from `builds/e-p1-v25.json` (never modified). New spec = v25 ops with these changes:

| # | Where (RAM / block 0 offset) | Stock | v25 | New | Note |
|---|---|---|---|---|---|
| 1 | 0x6F1B1F35 / 0x20B15, inside v25 op 38 (stub op, offset 0x20B00, 400 B) | 0xFF x6 | `fc cc 21 9a 00 00` | `dc cb 3f 00 00` (jmp 0x6F1B5F00) + leave the 6th byte | same edit as `build_sa.py` line 295-302; reuse `plan.ops` replace of op 38 |
| 2 | 0x6F1B5F00 / 0x24AE0, about 900 B (sa.S 559 B + meter about 350 B) | 0xFF | - | `meter.S` assembled with `build/toolchain` at the sa.ld origin; run end 0x6F1B6CF0 | `assert` all 0xFF in stock and v25 and not referenced (as `build_sa.py`) |
| 3 | state 0xAF1B1F16-1F / 0x20AF6-0x20AFF | 0xFF | 0xFF | none (runtime writes only) | REF u16 at 16, HOLD at 18; sa uses 10-15 |
| 4 | version digits: 0x1DC646 and 0x205E0 | - | - | copy the two ops from `builds/e-p1-v26-sa-sens2.json` so FIRMWARE shows BODY 2.6 | no other version op |
| - | menu, texts, settings | - | - | **none in v1** | no new strings: none possible (menu.md) |

`meter.S` = `sa.S` with `.set WITH_TAGS 0` (reads only PEAKING 0x9A21; threshold fixed 40 = v25; zebra off, `a2 = 0`; no 0x30C1 / 0x81F1 reads) plus the meter block, so the build behaves
as v25 for peaking and is not dependent on rows that do not exist (the 399 default of 1 = LOW would otherwise change peaking: Opus C3 in the screen-aids notes). `WITH_TAGS 1` is the merge with `e-p1-v26-sa-both2`.
Insert point in sa.S: after the `row` loop's `bne row` (just before `movbu (SHOWN),d0`): `meter_sum`, `meter_norm`, `meter_draw`, then fall through to the existing show code.
Insert the `MT` computation next to the key computation (`4:` label) and extend `same:`/`first:` unchanged.
Pass-state: the MT bit is true when MFFLAG == 1 and LVFLAG == 1.

Pseudocode of the block (registers free after the loop: d0-d3, a0-a3; the `ret [d2,d3,a2,a3],20` frame restores d2, d3, a2, a3):
```
a0 = FRAMES[(IDX+2)%3] + 277056;  d3 = 0 (SUM);  a2 = 48 (rows)
rowm: d1 = -64; setlb
  d0 = Y(a0); dx = |Y(a0+5) - d0|; dy = |Y(a0+3840) - d0|; d3 += dx + dy; a0 += 12; d1++; lne
  a0 += 7680 - 768;  a2--; bne rowm
d3 >>= 10 (RAW); ... REF update; LEN = divu; draw
```
Loop overhead: the inner loop is 64 cells; use `setlb`/`lne` as sa.S does (V, camera-proven form in v25 peaking).

## 5. Tests before any flash

1. `research_notes/E-P1 focus meter/build_meter.py <dir>` builds the op list, then `tools/make.py` `apply` + `verify` must pass; every stock byte asserted with `expect` / `expect_sha256`; the free runs asserted 0xFF and unreferenced (reuse the checks in `build_sa.py`, import its helpers: `parts_from`, `Plan`, `assemble`, `elf_ops`).
2. pytest for the builder (new `test/test_build_meter.py`): list = v25 ops + the 3 named changes only; jmp bytes; code inside 0x6F1B5F00-0x6F1B6CF0; state bytes untouched; digit ops; no op in the ranges reserved by other agents (0x6F1B4210-0x6F1B4AAF, 0x6F1B4B00-0x6F1B5F00, 0x6F33A000-0x6F33C800, s0's 0x6F334200-0x6F339E00).
3. Simulator test (`mn10300-elf-run`, harness as `research_notes/E-P1 screen aids/test/run.sh`: the real `meter.S` at its address, fakes of the four stock functions entered the stock way): a C model of RAW, REF, LEN, bar pixels. Cases: flat buffer (LEN 0 or tiny), all-edge buffer (Y alternating 0/255: RAW max 1530, LEN == BARW), single edge, window edges (read only inside the window: put sentinel garbage outside and in the first/last read bytes), REF decay and floor, REF unset, unset after hide, plane bytes outside the bar unchanged by the meter, no write outside 0xAEE20000 + 76,800, bad IDX >= 3, every refusal path of sa.S (face plane, non-LCD, gate, through-run != 60), d2/d3/a2/a3/sp preserved, `WITH_TAGS 0` peaking identical to v25 at threshold 40.
4. Mutation: no tool wired for assembly. Run the text mutator used for sa.S (constants +-1, branch senses, add/sub, shifts, window bounds, every `.set` digit) over `meter.S`: target >= 95 % killed on the meter block; list every survivor as missing test (write it) or equivalent (say why). Python builder: mutmut or the AST mutator of build_sa, same rule.
5. CRAP (threshold 30) over `build_meter.py` functions (branch coverage from coverage.py, radon complexity); `build_rows`-style long functions are not expected here (no menu code). Report numbers.
6. `python3 -I tools/release_check.py` is for pinned builds; run it only after a pin.

## 6. Camera test checklist (first flash: stock or v25; one build, nothing else combined)

1. Flash `e-p1-v26-meter`. FIRMWARE > BODY shows 2.6 (2.5 means the body did not start, hang means see rollback). Pass: BODY 2.6, normal start-up time.
2. P mode, MF, live view, PEAKING OFF: the bar (and "REL") appears bottom centre; a lens cap on / flat wall: bar short. Pass/fail: visible, inside the screen, not clipped, not over a stock info row (**U** z-order).
3. Chart on a tripod, rotate the ring through focus slowly and back, 5 times. Pass: bar peaks at the sharp position every time, falls both sides; note the bar at best focus, +-1 click, and the flat wall level. This fixes `FLOOR`.
4. Same at dim light, normal light, bright light. Pass: peak still reaches at least 70 % of the bar at each; flat scene stays under 20 %. If the bar saturates or sits low, record RAW-level guesses and retune `FLOOR` / `BARW`.
5. PEAKING ON (R, Ye, W): peaking marks as v25 and the bar together, no overlap with the centre window marks hiding the bar.
6. AF (S-AF, C-AF), face detection on, iAUTO: no meter, no hang, face frames as stock.
7. Magnify x7 and x10 in MF: no hang; record whether the bar is stable (**U**).
8. MENU, playback, Live Control (OK), half-press, shoot, burst, rec view, sleep and wake, movie button, HDMI: no bar outside MF live view, no hang.
9. Cadence: compare live-view smoothness with v25 (peaking on) by eye, and a 10 s count of the frame updates if possible (**U**).
10. Shoot 10 JPEG+RAW with the meter on, copy the card, `cd tools && uv run --no-project --with pillow --with rawpy python -I photo_check.py "<card>/DCIM"`: `0 errors`, no bar in any image.
11. Regression: docs/camera-checklist.md rows 2-12 (P/A/S/M, ART, looks, burst, Live Control, peaking colours, playback, power cycle). Row 13 = step 10 above.
12. Hold OK at power-on with the card: updater runs.

## 7. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| Bar collides with stock bottom OSD or is under it | bar hidden or messy | U (move `BAR_Y`) |
| Redraw cost with the second loop and the bar | live view stutters | U (raise `MASK` to 3, or compute the meter every 4th redraw) |
| `divu` encoding or MDR use wrong on silicon | wrong or stuck bar, hang | I (simulator-tested only; use the division-free fallback) |
| State bytes 0xAF1B1F16-1F not kept | bar reset each pass (jumpy) | U |
| REF floor wrong for a given lens / light | bar saturates or never rises | U (tune constants) |
| Gradient depends on scene brightness (absolute luma differences scale with exposure) | different peak height by light | I (relative display; optional later: divide RAW by the window's mean luma) |
| Plane left shown when the meter hides | bar over menus | I (the existing hide path handles it, check step 8) |

Rollback: power off, flash the previous file (stock or v25) from the card; holding OK at power-on starts the updater, which runs before segment B is loaded, so the new code cannot block it (V, code-space-hooks.md and overlay.md).

## 8. Dependencies and merges

- Base: `e-p1-v25` (peaking, #38, #39). Can merge with `e-p1-v26-sa-both2` (#40, #43): same body, set `WITH_TAGS 1`; the ZEBRA and PEAKING LVL rows are untouched.
- Stage 0 (`e-p1-v26-s0`): if merged, set `PEAK_BODY = 0x6F1B5F00`; the meter then draws only on passes where `s0_tick` returns 0 (stage 0 text owns the plane otherwise). M6 (C compositor) may later own the loop.
- #49 / #50 (overlay toggles) provide the real on/off; #51 (clean view) must hide the bar too (it hides the whole plane via `FW_SHOW(4)`).
- #48 (PiP magnifier) is NO-GO in the screen-aids notes; not a dependency.

## 9. Decide before build (summary)

1. Gating: A, B or C (3.4). 2. Division form (3.2). 3. "REL" caption yes/no (3.3). 4. Window size and position (3.1; default 64x48 centre). 5. Peak tick yes/no. 6. Bar position after the first look (3.3).

## Built 2026-12-23 (supersedes sections 3-5 where they differ)

`sdk/features/meter/meter.c`, C on the #49 compositor; `sa.S` is unchanged. Same window, sum and reference rule as 3.1-3.2 (floor
24, 1/32 decay, sampled every second pass), caption "REL", bar 96 pixels. The division is the plain `divu` that the camera-passed
canary already uses. Position (100,192): the spec's y 216 lies on the stock shutter and aperture fields. MF only. The window is
inside the picture of all eight aspect ratios. Measured on the host CPU: about 160k instructions per sampled pass alone.

## Builds: reproduce and rebuild

| Spec | SHA-256 | State |
|---|---|---|
| `builds/e-p1-v27-overlays8.json` | `d74c5a3d61587d81549fc7c8dee8adb0b8b908c99691b31927e17c2e06e7664d | `overlays7` plus clean view (#51) and no name or meter in Live Control; 10/10 host checks, **passed on a camera 2026-12-23** (owner: "pass"); plan `docs/releases/e-p1-v2.7-overlays8-test.md` |
| `builds/e-p1-v27-overlays7.json` | `dae74bd1cfb485c2b1e72c4be5de21ee3ec2fc390935dc43e18d6d110be9130f | no flicker with peaking (#49), clean crop edges (#163), PEAKING LVL back under PEAKING; 10/10 host checks; sources in commit 98817c4; **passed on a camera 2026-12-23** (owner: every changed step passes); plan `docs/releases/e-p1-v2.7-overlays7-test.md` |
| `builds/e-p1-v27-overlays6.json` | `b335918a06469e50fa9bc121c27e6c4846393da6fcec93ec944d129b86f1bd70 | superseded by overlays7 before any flash; sources in commit ccb72de |
| `builds/e-p1-v27-overlays5.json` | `bac62345850126d3c4b7f101d68ed64eaae9b01588d149554a35bc6885373324 | **passed on a camera 2026-12-23** (owner: ok; rows switch and are saved, marks gone in AF; live view shudders a little when moving, accepted); superseded by overlays6 (name position); sources in commit 070d2ef |
| `builds/e-p1-v27-overlays4.json` | `b7dfea9b18b5efce501f3b2e03a34b72715c6f6c2c9a749d29681dc46b0953f2 | superseded by overlays5 (corner marks for the meter) before any flash; sources in commit 3c82d2d |
| `builds/e-p1-v27-overlays8.json` | `fc79de94decf9cb2b879df1d6dfb733806bd7f60f08f81ae7b1882c3671f1541 | camera 2026-12-23: both rows switch, name and meter show; superseded by overlays4 (the owner wanted the camera's own font); sources in commit 5b46a19 |
| `builds/e-p1-v27-overlays2.json` | `6c5cce61580f38edc355a422c727e978b1d03ce59d14207326897345f872354f | superseded: on the camera (2026-12-23) the pop-up did not move off OFF (no working copy for ids outside stock's ranges); sources in commit f2926e8 |
| `builds/e-p1-v27-overlays.json` | `313918901afb21151db76b02ca9a63f6cead936701984a10dcc6e4ee66ad4da9 | superseded: on the camera (2026-12-23) the rows did not move off OFF, so neither overlay showed (value records in the raised section A tail, not yet loaded when the camera builds its lookup at start-up). Sources changed in place in the next commit; commit 53d7b6c holds them |
| `builds/e-p1-v27-widgets2.json` | `00844779783f9b954bec46207ad37f3008785f1e40f4810deabe87d110dd4f70` | Trial with the film name and focus meter always on, over `e-p1-v27-fnar`; 9/9 host checks, camera pending |
| `builds/e-p1-v27-widgets.json` | `5ffebb5347298d7d7373764fbc61e1265d40be0d0d485a68be4f3d11dc73354b` | Superseded before any camera result: the meter redrew a steady full bar and both widgets blanked their rect before drawing (possible flicker). Its sources were changed in place, so only the spec rebuilds it |

```sh
python3 -I tools/fetch.py e-p1
python3 -I tools/make.py builds/e-p1-v27-widgets2.json                                  # firmware from the spec
git checkout 070d2ef^ -- sdk && python3 -I sdk/build.py sdk/specs/widgets.toml <ABSOLUTE scratch dir>  # recipe removed since                    # the spec from its sources: same sha256
python3 -I sdk/test/run_all.py <ABSOLUTE scratch dir>                                    # simulator and host suites
```

Needs the C toolchain of `sdk/VERSIONS`; the base is `builds/e-p1-v27-fnar.json`. The builder checks the toolchain, the stock
bytes, the free regions and the hook. Camera steps: `docs/releases/e-p1-v2.7-widgets-test.md`.

Checks, 2026-12-23: simulator and host suites pass, 222 SDK pytest pass. Mutation: `meter.c` 99 of 108 killed. The nine left cannot
change what is seen: comparisons that agree when equal, start values below the floor or never drawn, the parity of the pass
counter, and the frame-table address, which the tests replace and the candidate replay (`emulator/ep1/widgets.mjs`) covers.
`ov.c` 228 of 238 in the host suites; the ten left are array sizes, corner pixels drawn twice, non-zero flags and one bound that the
simulator suite kills. `text.c` 71 of 74, all equivalent. Replay: 14 of 14 test changes and 6 of 6 faulty images caught. CRAP at most 10.

**Camera font (2026-12-23, `e-p1-v27-overlays4`).** Owner: the 5 x 7 plane font looks blocky; use the camera's own, the name under MF.
`sdk/rt/osd.c` reads the camera's fixed live-view fonts where the camera itself draws from them (table 0xAFC9AD5C in the common bank,
11 x {LCD, large} descriptors: u16 crop width, u16 height, 96 glyph addresses for 0x20..0x7F; glyphs are 2-bit run coded, value 1 outline,
3 fill). No Olympus bitmap is in the sources. The name uses font 7 (12 x 20, one glyph every 10 pixels, the font of most live-view text),
box {11, 168, 180, 20}: its fill starts at x 12, MF's left edge as measured on the camera photo (the emulator never draws MF: no lens).
REL uses font 9 (12 x 12, 8 apart). The fonts have no '&': the name shows '+'. Every pixel of a box is written once (a row buffer
in `data_b`). Cost with peaking and both widgets: about 870k instructions per redraw (overlays3: 779k; the camera-passed crop build 617k).
Research scripts: `build/font-research/` (not in git). Mutation: `osd.c` 142 of 154 (survivors: the font-table address the tests replace,
initial values always overwritten, a space already blank, an edge that clamps the same, a deleted statement whose uninitialised value
the compiler fills the same way, a hand-made version of which check 74 kills, and widths of glyphs that do not exist), `film.c` 91 of 97,
`meter.c` 94 of 106 (survivors as before, plus two bounds the rect never reaches). CRAP at most 10. `sdk/specs/widgets.toml` gained
`rt/osd.c`, so it no longer rebuilds the pinned `e-p1-v27-widgets2`; commit 5b46a19 holds the sources that do.

**Corner marks (2026-12-23, `e-p1-v27-overlays5`).** Owner: show where the measurement is made. Four 14-pixel corners (a white line between two
outline lines) on the inner edge of the window, plane x 96-223, y 72-167 (40 % of the frame each way, inside the picture of all eight ratios),
computed from the same `WIN_*` constants as the measurement. Drawn with the meter, so they need no switch or clean-up of their own. The replay
checks them pixel by pixel, over peaking too, that detail only inside fills the bar and detail only outside leaves it at 0, and that none is left
in AF. Cost: about 6k instructions per redraw. Mutation: `meter.c` 150 of 162, no survivor in the new code. CRAP at most 10. The window's size is
the owner's to judge on the camera.
