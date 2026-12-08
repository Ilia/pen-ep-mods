# Spec: issue #103 (AP-06), exported extended colour-wheel parameters (12 sectors, lightness) as stage 4 (WHEEL2) of the #90 pipeline; builds `e-p1-v26-wheel2p` (probe) and `e-p1-v26-wheel2`

Issue: https://github.com/Ilia/pen-ep-mods/issues/103 (AP-06, P2, "Apply exported extended colour-wheel parameters", feasibility investigation, implementation conditional on evidence). Date 2026-12-08. Static research: nothing built into the repo, nothing flashed. One C sketch was compiled in a scratch directory for a size figure (section 3.5); it was not run.
Labels: **V** read from bytes, code or a cited spec / camera-passed note (address given), **I** inferred, **U** needs a camera measurement. Block-0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Stock = `OLY_E_068_1402_0000_0000.BIN`. Base = `builds/e-p1-v26-pipe.json` (#90; not built yet).
Read for this spec: `docs/specs/README.md` (pulled 2026-12-08 at 796f599) and #84, #86, #87, #88, #89, #90 (whole), #91, #92, #97, #98, #99 (draft), #100, #101, #102, #119, #25, #27; `research_notes/E-P1 SD loader/picture-params.md`, `buffered-path.md`; PENluts `docs/recipe-contract.json`, `docs/SPEC.md` 5.2 and 5.8b, `docs/FORMAT.md`, `resources/js/preview/extras.ts`, `resources/js/core/bake.ts` (read only).
Owner rule (2026-12-07): features are built into the firmware, no runtime plugins. This spec adds no loaded code.

## 0. Verdict

**Partly feasible. Effort M to build; the go / no-go is a camera measurement of save time, plus the shared M0 step for code space.**

- What PENluts exports (V): `wheel6` = per colour **saturation, hue and brightness** (6 colours), and `wheel12` = the same three numbers for **12 colours** (anchors every 30 degrees: Red, Orange, Yellow, Lime, Green, Spring green, Cyan, Azure, Blue, Violet, Magenta, Rose). The E-P1 hardware loads only `wheel6` saturation and hue (file bytes 528-551). Everything else (all 12-colour values, all brightness values) has "No such step" on the E-P1 (PENluts SPEC.md 5.2).
- **The hardware wheel has no lightness field and no 12 sectors (V for the firmware parameter path):** the parameter block holds exactly 6 x s16 saturation at +136 and 6 x s16 hue at +148, then the global saturation pair at +160 (section 2, F1-F3). Whether the ISP itself has more is **U** (register map not traced); no firmware path can reach it.
- **So the only native route is a software stage on the buffered still**: stage 4 WHEEL2 at #90's seam 0x6F56F9F0. It works on stills that take the buffered path (ART 1/3/4/6 through #90 R0, ART 2 / ART 5 after #113). **Not in live view** (#90 L1), **not on the RAW**, **not in bursts**. ART 5 is monochrome: the stage is a no-op there.
- Design: one per-shot **cell table** (64 x 64 cells over (Cb, Cr), 8 B each, 32 KB from the stock heap, built in about 1 M instructions) turns the 36-byte look record into a 2 x 2 chroma matrix and a lightness factor per cell. The pixel loop is one table lookup and a few multiplies per 32-bit word (two pixels). A compiled `-Os` sketch is 939 B (I).
- **Code home: only the seg A tail 0x6F4C8B10-0x6F4C8FFF (1,264 B), which exists only after the shared M0 step raises the seg A copy end** (same condition as #102). In the reset-copied range **no run is left** (section 2 F9); #99 holds 0x6F1B6D40-0x6F1B6EFF. If M0 fails, #103 has no home.
- **U that decides it:** CPU time (about 1.5-3 x the stock vignette pass by instruction count, I), M0, whether the hue unit and the sector positions fit PENluts' model.

## 1. Goal and acceptance (from the issue)

| Id | Criterion (AP-06) | How this spec meets it |
|---|---|---|
| FR1 | Investigate exported expanded colour-wheel parameters beyond six-axis saturation / hue, including lightness where supported; no on-camera editor | sections 2-3; no menu, no editor |
| FR2 | Keep native behaviour and stored settings when disabled; no new persistent setting unless necessary | no setting, element, Fn value, text or palette entry; record is RAM filled from the look file; flag clear or record all zero = stage not run / no change |
| FR3 | Validate before changing state; unsupported or malformed input uses a safe fallback | loader handler rejects the whole file on a value outside its range (#119 rule 5); the stage returns 0 on an all-zero record and 1 on heap failure with the stock result kept; unsupported slot = flag clear |
| AT1 | Isolated sector / lightness fixtures, measure adjacent-sector effects, unsupported fields reported in PENluts, legacy wheel unchanged | camera steps W2-W5; simulator cases S1-S9; PENluts: profile state for `wheel12` and `wheel6.bri` becomes `native` only for slots the build supports (ART 5: off) |
| AT2 | Negative and fallback | W9; simulator cases S10-S14 |
| AT3 | Regression | section 8 |
| AT4 | Evidence | each camera row is recorded with build hash; unrun rows stay open |

Prerequisites named in the issue: FL-04 (#15, LUT1 format, closed) and FL-14 (#20, wheel sat / hue, closed, 2.3). Also needed: #90 (seam), #119 (card standard, section type), #27 / #26 (`APPLY`, `busy`).

## 2. Facts the spec stands on

| # | Fact | Address / source | Label |
|---|---|---|---|
| F1 | **Hardware wheel = 6 + 6 s16.** `0x6F1FA141` (saturation) copies 6 x s16 into parameter block +136..+147, `0x6F1FA1A1` (hue) 6 x s16 into +148..+159, each from a table pointer chosen by art index c27 (`*(0x6018A41C + 76 c36 + 4 c27)` / `0x6018A4DC`) or by c37 when c27 = 0. Art tables: 0x6F302D08 + 0x18 k (k = 0 SOFT, 1 POP at 0x6F302D20, 2 PALE 0x6F302D38, 3 LIGHT 0x6F302D50, 4 PIN 0x6F302D68). Stock Pop Art row: sat 64 80 112 48 0 32, hue 2 0 16 8 24 -8 (read from block 0 this session) | `picture-params.md` Q2; disassembled 0x6F1FA141-0x6F1FA1FE | V |
| F2 | Callers: the parameter kernel 0x6F1F9770 calls both only when c36, c37 or c27 changed (cache bytes 15 / 16 / 7 of 0x601F665C). The default path at 0x6F1F9551 zeroes +136..+156 and writes +160 = 0x00B60090 (Cb gain 144, Cr gain 182, the unity pair) | `buffered-path.md`; 0x6F1F9551-0x6F1F9570 | V |
| F3 | **No lightness or extra-sector field in the parameter block.** Block +160 is the saturation pair (0x6F1FA201: `udf00 144` / `udf00 182` on a u16 pair); +176..+223 are sharpness / noise tables; +224 the Y-curve pointer. The only Y-path is the stage-2 curve (luma only, same for every colour) and the 3 x 3 matrix (linear, 0x6F1F98C2). No per-hue luma table found. ISP register mapping of the wheel values: **not traced** | pb.dis scan 0x6F1F7E00-0x6F1FB000 (writes to +136..+172: only the two wheel functions, the default path and an unrelated ctx copy 0x6F1F36BB-0x6F1F36FA); `picture-params.md` | V (code), I (conclusion), U (ISP) |
| F4 | Wheel file section: 6 x s16 saturation then 6 x s16 hue, order **R Y B G C M**, each -128..127; flag bit 0; loaded in ART 1, 2, 3, 4, 6 (not ART 5, no art wheel, c27 = 0) | `docs/look-files.md`, #90 3.2 | V |
| F5 | **What PENluts exports for AP-06.** `wheel6`: `{sat[6], hue[6], bri[6]}` (sat and bri -100..100 percent, hue -128..127 "camera hue units"); `wheel12`: `{sat[12], hue[12], bri[12]}`, same ranges. Neither is in `docs/FORMAT.md` (no section is published; **section type id and layout are U**, #119 D0). The E-P1 profile marks them "No such step" | `docs/recipe-contract.json` properties wheel6 / wheel12; `SPEC.md` 5.2 | V |
| F6 | **PENluts' preview model (first guess, "to be refitted when a firmware build loads the property"):** anchors every 30 degrees (12) or 60 degrees (6) from HSV hue 0 = red, blended linearly between the two nearest. Saturation s: colour distance from grey x (1 + s / 100). Hue h: rotate 0.7 degrees per unit about the grey axis (`HUE_UNIT` 0.7). Brightness b: pixel x (1 + 0.5 b / 100 x HSV saturation). The six-colour brightness and the twelve-colour wheel are summed in one operation | `resources/js/preview/extras.ts` lines 114-160, `SPEC.md` 5.8b | V (read) |
| F7 | **wheel6.bri folds into 12 anchors exactly.** A 6-anchor piecewise-linear function sampled at the 12 anchors (even anchors = the six values, odd anchors = the mean of their two neighbours) is the same function. So the camera record needs only 12 sat, 12 hue, 12 bri (36 B); the exporter (or loader) adds `wheel6.bri` into `bri[12]` and clamps to -127..127 | arithmetic | V |
| F8 | HSV hue depends on the **chroma vector only** (R-G, G-B differences carry no luma), so the sector of a pixel is a function of (Cb, Cr). HSV saturation needs luma too | arithmetic | V |
| F9 | **Free space.** The reset-copied range 0x6F1A0000-0x6F34A000 has no unclaimed run (re-scanned 2026-12-08: README table, every `docs/specs/*.md` range, every `builds/*.json` v25 op). Unclaimed after #102: 0x6F1B6D38-0x6F1B6EFF (456 B), of which **#99 uses 0x6F1B6D40-0x6F1B6EFF** (its spec, not yet in the README table), leaving 8 B; and the seg A tail **0x6F4C8B10-0x6F4C8FFF (1,264 B)**, all 0xFF in stock (read), image bytes that reach RAM only if the seg A copy end is raised. 0x6F5CC830-0x6F625200 is scratch RAM, **not** a code home | README, #99, #102 F12, #83 2.1 | V |
| F10 | Seg A copy end = immediate 0x6F4BE850 at 0x6F1BB0C3 (block-0 0x29CA3, bytes `50 e8 4b 6f`, re-read). #27 D12, #35, #83, #89 and #102 share the one camera step (M0) that shows whether data above it is used. **Code running there is not tested by M0** (U) | #89 D1 / M0, #102 D1 | V (bytes), U |
| F11 | Seam, PX table, `avail`, `STAB`, `busy`, stage ABI, scratch and cancel rules: #90 3.2-3.5. Stage 4 = WHEEL2 (S8: 0 CANARY, 1 HALA, 2 LUT3D, 3 RGBC, 4 WHEEL2, 5 CHROME, 6 GRAIN). PX stage-4 pointer = row + 20 = 0x6F1B2C14 + 32 s; `avail` bit 4 (0x0010) at 0x6F1B2CC2; `STAB[4]` = 0x6F1B2CE0. All 0xFF in stock (re-read) | `issue-90-image-pipeline-api.md` | V |
| F12 | Buffered still: 0xA1C0D260, YCbCr 4:2:2, bytes **Y0 Cb Y1 Cr**, uncached, stride 2w, crop centred; bytes 1 and 3 are chroma (neutral 0x80). Colour space and range of the buffer are **U** (#100 D11, #101 D6: one camera answer) | #90 F6, #101 F4 / F5 | V (code), I (order), U (space) |
| F13 | Heap: `0x6F2001A6(bytes, 0)` allocates, `0x6F200224(ptr, 0)` frees; stock does not test the result, the stage must (#90 D12). Grainy allocates 24 MB at the same time | #90 S4, F11 | V |

## 3. Design

### 3.1 The record and the model (exactly what the stage computes)

Record `wheel2_rec_t` (36 B, s8, anchors in PENluts display order Red, Orange, ... Rose = HSV hue 0, 30, ... 330 degrees):

```c
typedef struct { s8 sat[12]; s8 hue[12]; s8 bri[12]; } wheel2_rec_t;   /* units: sat, bri percent; hue camera units */
```

All 36 bytes zero = neutral = the stage returns 0 without allocating. The range check is `-100..100` for sat and bri, `-128..127` for hue (loader).

Per cell (centre (Cb', Cr') = (Cb - 128, Cr - 128)): `(dR, dG, dB) = (1.402 Cr', -0.344 Cb' - 0.714 Cr', 1.772 Cb')`; HSV hue position `pos` in 1/16 anchor steps from the usual six-sector formula (one integer divide per cell, F8); `i = pos >> 4`, `t = pos & 15`; `sat_c`, `hue_c`, `bri_c` = linear blend of anchors `i` and `i + 1` (index 11 wraps to 0). Then:

| Quantity | Cell value | Applied to a word |
|---|---|---|
| chroma gain `g` | `256 + 256 sat_c / 100` (Q8) | |
| rotation `phi` | `hue_c x 0.7 degrees` (polynomial sine / cosine, Q8) | `Cb' = (p Cb' - q Cr') >> 8`, `Cr' = (q Cb' + p Cr') >> 8`, `p = g cos(phi)`, `q = g sin(phi)` |
| lightness `kb` | `0.5 bri_c / 100` (Q8) | `Y' = Y + Y kb S`, `S = nn / (Y + nd)` with the cell's `nn = max - min`, `nd = max` of the (dR, dG, dB) of the cell centre (clamped 0..255) |
| dead zone | `|Cb'| + |Cr'| < 4` | word left alone (grey stays exact) |

Notes (I): rotation is in the (Cb, Cr) plane, not about the RGB grey axis; the hue unit 0.7 degrees is PENluts' figure for the camera's own wheel (U, calibrated by W4). The lightness factor approximates PENluts' `1 + 0.5 b/100 x HSV saturation` with the saturation computed per pixel from the cell's chroma and the pixel's own Y. The two pixels of a word share chroma, so one cell lookup serves both; their Y differ. Both approximations are what PN-18 calibration (PENluts SPEC section 6) is for; this spec only fixes the contract: 12 anchors, linear blending, units as exported.

### 3.2 Stage code (`wheel2`)

`int wheel2(const pipe_img_t *im, const wheel2_rec_t *rec)`, C ABI of #90 (d0 = img, d1 = rec, result d0: 0 ok, 1 bad dims / heap failure, 2 cancelled). Order: record all zero -> return 0; allocate `64 x 64 x 8` bytes from the heap (null -> return 1); build the cell table; crop in words as #101 3.2 (`x0 = ((w - cw)/2) & ~1`, `x1 = min(w, (x0 + cw + 1) & ~1)`, `y0`, `y1`); per row poll `*im->cancel` (free and return 2); per word: skip dead zone, one cell lookup, matrix, lightness only if `kb != 0`, clamp, store (uncached, A3); free; return 0. No RAM state, no stock call except the two heap entries.

### 3.3 Where the data comes from (the chain)

| Link | Owner | State |
|---|---|---|
| PENluts writes a `WHEEL2` section `{s8 sat[12], s8 hue[12], s8 bri[12]}` into the look file (PLX1 extension), only when not all zero | PENluts FORMAT.md | **U: layout and type id not published** (#119 D0) |
| Loader row `{type WHEEL2, max version 1, handler wheel2_h}`: whole-file range check, write `WHL2R[slot]` (both aliases), **write zeros for a file without the section**, set or clear PX flag bit 4 and pointer 4 of the slot, set R0 routing when any PX flag is set and the look has no vignette | this issue (about 40 B in the loader) + #119 + #90 | I |
| `APPLY` / reload (#27, #26) rewrites `WHL2R[slot]` and the flag on each look change and tests `busy` | #27 / #26 | add one store |
| Until #119 has a layout: the probe builds carry the record as image bytes | this issue | I |
| `wheel6` sat / hue (hardware, unchanged) and `wheel6.bri` (folded into `bri[12]`, F7) travel as today / in the new section | PENluts exporter | I |

### 3.4 Data and where it lives

| What | Address | Size | Block-0 offset | Stock -> new | Label |
|---|---|---|---|---|---|
| Stage code `wheel2` (entry = first byte) | **0x6F4C8B10-0x6F4C8FFF** | 1,264 B budget (939 used in the sketch; probe build 1,228 B + record) | 0x3376F0 | 0xFF -> code. **Seg A tail; only after M0 raises the copy end** (F10). Right after #102's 0x6F4C8400-0x6F4C8B0F | V (0xFF), decide D1 |
| Record RAM `WHL2R[6]`, 36 B each, RAM only, through both aliases 0x6F5CE800 / 0xAF5CE800 | 0x6F5CE800-0x6F5CE8FF | 216 B used of 256 | none (not image-backed) | scratch RAM above #102's `RGBR` (ends 0x6F5CE7FF), below #83's pool 0x6F5D0000; **RAM-backed is U** (#83 T0, #90 D4) | V (0xFF in file), U |
| Cell table (per shot) | stock heap, 32,768 B (cell shift 2) or 8,192 B (shift 3) | | none | allocated and freed in the stage | I |
| `avail` bit 4 | 0x6F1B2CC2 | 2 B | 0x218A2 | `pipe` `0100` -> OR 0x0010 (`1100` alone; merged builds OR all stages) | V (0xFF in stock, #90), I |
| `STAB[4]` | 0x6F1B2CE0 | 4 B | 0x218C0 | `00000000` -> `10 8b 4c 6f` | I |
| PX stage-4 pointers | 0x6F1B2C14 + 32 s | 6 x 4 B | 0x217F4 + 32 s | stay `00000000` in the release image; the loader writes them (as #102); release flags stay 0 until the loader sets them | I |
| version digit | 0x6F1B1A00 start-up stub, digit at block-0 0x205E0 | 1 B | 0x205E0 | previous -> next (owner, D9) | I |
| **probe only** PX row 5 flags | 0x6F1B2CA0 | 2 B | 0x21880 | `0000` -> `1000` (OR with other probes) | I |
| **probe only** PX row 5 pointer 4 | 0x6F1B2CB4 | 4 B | 0x21894 | `00000000` -> LE32(0x6F4C8FDC) | I |
| **probe only** record `WHL2P` (image bytes) | 0x6F4C8FDC-0x6F4C8FFF | 36 B | 0x337BBC | 0xFF -> 36 B of the case under test | I |

No hook of its own: seam, PX table, `STAB`, `avail`, `busy` are #90's. No element, setting, Fn value, text or palette entry. The seg A copy-end immediate (0x6F1BB0C3) is **not** written here: the M0 owner raises it to at least 0x6F4C9000 (#89's table already needs 0x6F4CFFFF).

### 3.5 Size and cost (sketch, I)

A C sketch (builder + stage, `mn10300-elf-gcc -Os -mno-mult-bug`, scratch `research/103/proto/wheel2.c`, **compiled, not run, maths not final**) is **939 B**. Inner loop (disassembled, not counted exactly): about 35-45 instructions per word without lightness, plus two integer divides per word with lightness; 6.1 M words at 12 MP = 210-400 M instructions, **about 1.5-3 times the stock vignette apply** (130-150 M, #90 F16). Builder: 4,096 cells x about 200 instructions = about 1 M, per shot. The CPU clock is not known (#90 M5 / C7 measures it first). Reduction levers if too slow: cell shift 3 (8 KB table, 1,024 cells), lightness off when all `bri` are 0 (already the default branch), hand assembly, fusing with #101 / #102 (D11 of #101).

## 4. Build

`builds/e-p1-v26-wheel2p.json` (probe) and `builds/e-p1-v26-wheel2.json` (release): **new specs**, base `e-p1-v26-pipe` (never edit another). Builder `research_notes/E-P1 colour wheel2/build_wheel2.py` (pattern of `build_sa.py`, #90 `build_pipe.py`, #101 `build_chrome.py`): read the pipe ops, assert every `expect` (`ff` x length for the code range, `pipe` bytes for `avail` and `STAB[4]`), append the ops of 3.4, compile / assemble the stage and assert size <= 1,264 B (probe <= 1,228 B) and entry = the `STAB[4]` bytes; asserts also: no overlap with any `builds/*.json` op, README range, or the #90 / #98 / #99 / #100 / #101 / #102 ranges; result differs from `pipe` only at the listed ranges; refusal on another base. **Not built here.** The stage is C, linked as a satellite section at 0x6F4C8B10 with `sdk/build.py` (#84; the shared `.text` is full).

Probe variants (one image record each, all on ART 6 with the #90 card C flat vignette): `wheel2p-neutral` (all 0), `-sat-red` (sat[0] = +60), `-sat-cyan` (sat[6] = +60), `-hue-green` (hue[4] = +40), `-bri-blue` (bri[8] = -60), `-bri-yellow` (bri[2] = +60), `-sat-all` (all sat +30, comparable to the hardware master saturation). Merge order in a combined build: pipe, then hala, rgbc, wheel2, chrome, grain; each stage owns its own `avail` bit, `STAB` word and PX pointer.

## 5. Decide before build

| # | Decision | What decides it |
|---|---|---|
| D1 | **Code home 0x6F4C8B10-0x6F4C8FFF needs M0 (copy end raised) and code must run from the seg A tail.** In the reset-copied range nothing is left; #99 holds 0x6F1B6D40-0x6F1B6EFF. If M0 fails #103 has no home. Also decide who raises 0x6F1BB0C3 | M0 camera step (#27 D12, #89 M0, #102 D1); coordinator |
| D2 | `WHL2R` in scratch RAM 0x6F5CE800-0x6F5CE8FF (RAM-backed U), or the loader keeps the 36-byte records inside one persistent heap block | #83 T0 / one-line probe |
| D3 | Cell shift 2 (32 KB heap, finer hue) or 3 (8 KB, coarser) | W2 (banding), W7 (time) |
| D4 | Section type id and layout of `WHEEL2` (36 B proposed; sat / bri as percent s8, hue s8, display order) | PENluts FORMAT.md, #119 D0 |
| D5 | Where `wheel6.bri` goes: PENluts folds it into `bri[12]` (F7, proposed) or sends a second 6-byte field | owner / PENluts |
| D6 | Rotation plane and hue unit: (Cb, Cr) plane at 0.7 degrees per unit (proposed) or about the RGB grey axis | W4; PN-18 calibration |
| D7 | Lightness law: `1 + kb S` with per-pixel S (proposed) vs a per-cell constant (no divide, cheaper, wrong in dark and bright areas) | W3, W7 |
| D8 | Time limit for the extra save time (no number is known) | owner after W7 |
| D9 | Version digit | owner |
| D10 | Slots in scope: colour slots (ART 1, 3, 4, 6; ART 2 after #113); ART 5 stays off (mono, #90 D14) | owner |
| D11 | Colour space and range of the buffer (JFIF full range BT.601 assumed): the dead zone and dR/dG/dB constants assume it | W1 grey card, same answer as #100 D11 / #101 D6 |
| D12 | Fuse WHEEL2 with RGBC (#102), CHROME (#101) into one pass later | when all three have camera cost numbers |
| D13 | If #104 (3D LUT, stage 2) is ever built, bake `wheel12` into the LUT and drop this stage | #104 outcome |

## 6. Camera test checklist (owner; Picture Mode to a stock entry, shooting mode P before every flash; flash with OK held; one build at a time)

Gate: #90 `pipe` / `pipec` C0-C7 passed, and the shared M0 step passed. Set up: English, RAW+JPEG, tripod, fixed light, JPEG L, 4:3. Card C of #90 (`LOOKS/ART6.LUT` with a flat vignette table: routes ART 6 to the buffered path). Targets: (a) a printed or screen chart of 12 flat hue patches at the anchor hues plus the six midpoints, mid brightness, (b) a grey card and a white patch, (c) a natural scene. Throwaway script `research_notes/E-P1 colour wheel2/patch_check.py` (to write): per patch mean R, G, B of the JPEG and its HSV hue / saturation / value, difference to the `neutral` shot of the same framing.

| # | Do | Pass if |
|---|---|---|
| W0 | Flash `wheel2p-neutral`, MENU > FIRMWARE; shoot ART 6 on target (b) | BODY digit; camera starts; photo_check 0 errors; image equals the `pipe` shot within 1 level (the stage returns 0 on a zero record) |
| W1 | `wheel2p-sat-all` on (b) and (a) | **code ran** (the chart patches differ from `neutral`); grey card Cb / Cr within 1 level of `neutral`; white level recorded for D11 |
| W2 | `wheel2p-sat-red`, then `-sat-cyan`, on (a) | anchor patch chroma rises by at least 20 %; the patches at +-30 degrees change by less than 60 % of that, at +-60 degrees by less than 15 %; patches at +-90 degrees and greys by less than 2 levels; no step or banding in a smooth red gradient (D3) |
| W3 | `wheel2p-bri-blue`, `-bri-yellow` on (a) and (c) | blue patch value falls, yellow patch value rises; size within 15 % of `1 + 0.5 b/100 S` for the measured S; neutral and pale patches change less than saturated ones; no clipping artefact |
| W4 | `wheel2p-hue-green` on (a) | the green patch hue turns in a fixed direction by 28 degrees +- 8 (40 units x 0.7), neighbours turn less; the measured degrees per unit are recorded for D6 |
| W5 | ART 6 with a hardware `wheel6` file (e.g. sat red +60) and no stage vs `neutral`; then wheel6 + `-sat-red` | wheel6 alone equals today's 2.3 behaviour; with both, the effects add (record both numbers) |
| W6 | 3:2, 16:9, 6:6, 5:4, 21:9, XPAN and JPEG L, M, S, 640 with `-sat-all` | the effect covers the whole crop; no band or stripe at the crop edge (odd offsets); same patch values at every size; rec-view, playback and the 160 x 120 thumbnail show it |
| W7 | Stopwatch busy time, 5 shots each: `neutral`, `-sat-all`, `-bri-blue`, ART 6, same size | extra time recorded for stage without / with lightness; compare with #90 C7 for instructions per second; go / no-go against D8 |
| W8 | RAW of W1-W4 | decodes (photo_check); patch values equal the `neutral` RAW (the RAW never passes the seam) |
| W9 | No card; bad `ART6.LUT` (once #119 exists: a `WHEEL2` value of 101 or a truncated section); card out at start | normal start; look rejected whole; no hang; no partial change; built-in look |
| W10 | 20 shots alternating ART 6 (stage on) and ART 1 with a vignette; sequential drive | no hang, no stale vignette (map key), no truncated file; sequential stays greyed |
| W11 | Power off with the slot selected, power on | settings kept; no change |
| W12 | Flash v25 back with OK held | updater works; v25 behaves as before |
| W13 | `docs/camera-checklist.md` rows 1-13 on `wheel2` | all pass |

## 7. Tests before the camera

1. **Builder** `build_wheel2.py` + pytest `test_build_wheel2.py`: op list = pipe ops + 3.4 ops; every `expect`; code size <= 1,264 B (probe <= 1,228 B); entry equals the `STAB[4]` bytes; probe record is 36 B and inside 0x6F4C8FDC-0x6F4C8FFF; no overlap with any `builds/*.json` op, README range or other spec range; refusal on another base; `python3 -I tools/make.py builds/e-p1-v26-wheel2.json` differs from `pipe` only at the listed ranges; CLI test.
2. **Reference model** `wheel2_ref.py` (integer, the maths of 3.1): the single source of expected output; a float model of PENluts' per-pixel formula (F6) reports the error table (sanity, not a gate).
3. **Simulator** (`mn10300-elf-run`, rig of #101 / #90, heap entries faked): S1 all-zero record returns 0 with the buffer and heap untouched; S2 each single anchor alone against the reference over a Cb / Cr sweep (cells at every anchor and midpoint); S3 adjacent-sector falloff linear within one cell; S4 sat / hue / bri sign and size per anchor; S5 grey and dead zone unchanged; S6 chroma and luma clamps (0 and 255) never wrap; S7 crop at every aspect's (cw, ch) at a scaled-down 4032 x 3024, odd and even offsets, bytes outside untouched; S8 cancel at row 0 and mid-image returns 2 within one row and frees; S9 d2, d3, a2, a3, sp preserved (call through `STAB` as PIPE does); S10 heap null returns 1 with the buffer unchanged; S11 `bri` all 0 never divides; S12 record extremes (+-100, hue +-128) do not overflow the Q8 tables; S13 anchor wrap (index 11 to 0); S14 cell shift constants. **L2 (#97):** PIPE + stage on the real built block 0 with a fake `0x6F1ED8FA`.
4. **Mutation:** a throwaway mutator over `wheel2.c` (flip each comparison, change each constant including 12, 16, 192, 1152, 256, 1600, 4, 128, 64, 255, `CS`, drop each clamp, the dead zone, the cancel poll and the null check) against the simulator tests; `mutmut` over `build_wheel2.py` as in `tools/pyproject.toml` (expect >= 95 %). Report the score and every survivor as a missing test or an equivalent mutant (say why). Known candidate equivalent: the `x1 > w` clamp (dead for even w, as #101).
5. **CRAP**, threshold 30: `build()` complexity about 14 and `wheel2()` about 12 (the clamps count as branches unless compiled to tables); with simulator coverage 100 % CRAP = complexity; split `build()` if the count passes 30; builder functions <= 5. No maintained CRAP tool for C / asm: derive from the simulator coverage map and the branch count, and say so in the report.
6. `python3 -I tools/release_check.py` for the new build; read the written file back through the uncached alias before flashing.

## 8. Regression list

Rows 1-13 of `docs/camera-checklist.md`; #90 C1-C10; hardware wheel6 (sat / hue) on ART 1, 2, 3, 4, 6 as 2.3; Pin Hole stock look and vignette slots with the stage off; ART 2 / ART 5 unchanged; map cache across aspect changes; getter stubs and VH untouched; film name (FL-08); peaking and zebra; aspects (#65); bursts blocked; `tools/photo_check.py` 0 errors on every new file; stock restoration.

## 9. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| No code space: M0 fails, or code does not run from the seg A tail | stage cannot be built; no other home exists | U (D1); the first thing to settle |
| Save time too long (about 1.5-3 x the vignette by count) | slow shot, busy bar; stage off by default (flag clear) | U; W7, D8 |
| Heap allocation of 32 KB fails | stage returns 1; stock result kept | D13 of #90; S10 |
| Buffer colour space / byte order differ from the assumption | sector positions or grey axis off; byte order wrong = colour shift, no corruption | U / I (D11; #90 C3 checks luma bytes) |
| Hue unit and rotation plane differ from PENluts | hue off by a scale; sat and lightness unaffected | U; W4, D6 |
| Scratch RAM 0x6F5CE800 is not RAM-backed | records read back as garbage; stage not entered while flags are 0 | U; D2 |
| Another spec uses 0x6F4C8B10-0x6F4C8FFF | corrupted code | V today (README, #102); builder asserts |
| #99 or #102 outgrow their ranges | overlap | builder asserts against the README table |
| PIPE or #90 flaws | see #90 section 10 | |

Rollback: hold OK at power-on with v25 (or stock) alone in `DCOLYMP`; the stage runs in the still task, not in the updater path (0x6F1BB018, V). Set Picture Mode to a stock entry before flashing other firmware.

## 10. Effort

M. The stage is about 0.9 KB of C (sketched), the builder and simulator rig are copies of #90 / #101 / #102; the loader row and the PENluts section are small. The cost gate (W7) and M0 decide it.

## 11. For `docs/specs/README.md` (the coordinator adds these; this spec writes no other file)

Clash index:
- **WHEEL2 stage (#103, AP-06):** stage id 4 of #90's pipeline; no hook of its own. The record is **`{s8 sat[12], s8 hue[12], s8 bri[12]}`** (PENluts export `wheel12`, with `wheel6.bri` folded in), replacing #90 3.6's `{12 x (sat, hue, light)}` sketch only in order of fields. `avail` bit 4 (0x6F1B2CC2), `STAB[4]` 0x6F1B2CE0 and PX stage-4 pointers (row + 20 = 0x6F1B2C14 + 32 s) are edited only by `e-p1-v26-wheel2` / `wheel2p`, derived from `e-p1-v26-pipe`; with #100, #101, #102 the stages share `avail`, `STAB` and the PX rows: one merged op per word.
- **Record `WHL2R` 0x6F5CE800-0x6F5CE8FF (6 x 36 B, RAM only, no image bytes):** written by #119 `wheel2_h`, #27 `APPLY`, #26 through both aliases; read by the stage. Directly above #102's `RGBR` (0x6F5CD000-0x6F5CE7FF), below #83's pool (0x6F5D0000).
- **Stage code 0x6F4C8B10-0x6F4C8FFF in the seg A tail:** valid only after the seg A copy end is raised (#27 D12 / #89 M0), and only if code runs from there. After this spec the seg A tail gap 0x6F4C8400-0x6F4C8FFF is full; **no unclaimed run is left** in the image outside 0x6F1B6D38-0x6F1B6D3F (8 B).
- **The hardware wheel (0x6F1FA141 / 0x6F1FA1A1, block +136..+159) is untouched.** `wheel6` sat / hue stay a hardware section; WHEEL2 adds lightness and 12-sector sat / hue on top.
- **#103, #101 and #100 share the buffer-colour-space question** (#100 D11, #101 D6): one camera answer.

Claimed free space (add to the table):

| Range | Spec |
|---|---|
| 0x6F4C8B10-0x6F4C8FFF (1,264 B, seg A tail, needs the seg A copy end raised: `wheel2` 0x6F4C8B10, about 940 B used; probe record 0x6F4C8FDC-0x6F4C8FFF, probe build only); RAM 0x6F5CE800-0x6F5CE8FF (256 B, `WHL2R`, no image bytes); edits to #90's `avail` bit 4, `STAB[4]`, PX stage-4 pointers; no hook, element, setting, Fn value or palette entry | #103 extended wheel (`e-p1-v26-wheel2p`, `e-p1-v26-wheel2`) |
