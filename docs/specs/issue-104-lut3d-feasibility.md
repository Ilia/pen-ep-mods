# Spec: issue #104 (AP-07), on-camera 3D LUT feasibility; conditional build `e-p1-v26-lut3d` (recommendation: DEFER)

Issue: https://github.com/Ilia/pen-ep-mods/issues/104 (AP-07, P3, "feasibility investigation; implementation conditional on evidence"). Date 2026-12-09. Static research plus host experiments and a simulator prototype kept in scratch (not in the repo). Nothing built, nothing flashed.
Labels: **V** read from bytes, code, a golden file or a measured host / simulator run (address or file given), **I** inferred, **U** needs a camera measurement. Block-0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Stock = `OLY_E_068_1402_0000_0000.BIN`. Base = `builds/e-p1-v26-pipe.json` (#90, not yet written; `builds/e-p1-v25.json` + #90's ops).
Read for this spec: every file in `docs/specs/` (pulled 2026-12-09, repo at cb48e04), notably #90, #98-#103, #111, #114, #119, #88, #83, README "Cross-spec clashes" and "Claimed free space"; `research_notes/E-P1 performance/README.md`; PENluts (`/Users/ilia/Source/firmware/camera/code/penluts`, commit 42e2195) `docs/FORMAT.md`, `profiles/*.json`, `resources/js/core/{fit,cube,plx}.ts`, `tests/fixtures/plx/`, `tests/golden/`.

## 0. Verdict

| Question | Answer | Label |
|---|---|---|
| Can a genuine 3D LUT run on the 12 MP JPEG path? | **Yes in principle, as stage 2 of #90's seam on the buffered path. Not at an acceptable time at 12 MP with any plan that fits the camera's code space today.** Compiled per-pixel tetrahedral: 360 simulator cycles per 32-bit word (2 pixels), 2.2 G instructions per 12 MP shot, **about 14 times the stock vignette pass** (150 M). Hand assembly maybe 1.3 G (about 9 times). At an effective 100 M instr/s that is 13-22 s per shot, on top of develop, encode and write | V (prototype), U (CPU rate) |
| Memory? | Table 1.4-19.7 KB per slot (N = 7 / 17, one 32-bit word per node); no line buffer (the stage works in place, one uncached load and one store per word, same as the vignette); no heap | V |
| Live view? | **No.** 55 M instr per 640 x 480 frame against about 3 M for a 30 fps frame at 100 M instr/s; Pin Hole's 2 M instr/frame already limits LV to 5 fps. #90 L1 / #25 L10 forbid CPU stages in LV. LV shows the hardware fit (PENluts "Fit to this camera") | V counts, U rate |
| Cheaper approximations? | **Matrix + per-channel curves (#102) + 12-zone HSL (#103)** removes 90-99 % of the error on looks that are mostly tone and saturation (golden `filmish`: mean dE 2.06 -> 0.04), but leaves mean dE 2-3.4 on hue-selective looks. The hardware-only fit (v25 slots) reaches mean dE 0.8-1.2 on the golden look. A **block-delta** LUT (one LUT evaluation per 4 x 2 pixels) costs 3.4 times less than the full stage and keeps mean dE 0.4-0.6 but shows edge halos (worst dE 20+) | V (host runs) |
| Recommendation | **DEFER the build; NO for live view.** Build #102 first (cost number, covers most looks). Un-defer only through the gates in section 4 | I |

## 1. Goal and acceptance (from the issue)

| Id | Criterion (AP-07) | How this spec meets it |
|---|---|---|
| FR1 | Genuine 3D LUT, not a LUT1 approximation; expose only if safe JPEG stage, interpolation, memory and throughput are verified | sections 3.2-3.5: stage, interpolation (tetrahedral, 8-bit fraction), memory, throughput (static + simulator); exposure gated by section 4 |
| FR2 | Native behaviour and stored settings kept when disabled; no new persistent setting | no setting; stage flag bit clear = seam calls only the stock apply (#90 S1, S9) |
| FR3 | Validate before changing state; safe fallback | loader `check` rejects the whole file (#114 5.1); the slot keeps its built-in look; stage returns 1 on bad record |
| AT1 | Identity, basis channel, nonlinear grid match a host reference within a measured tolerance; bounds / size rejection, RAW untouched, save latency, memory documented | section 7 (host reference, simulator), section 8 (L1-L8); tolerances from the host runs in 3.6 |
| AT2 | Negative and fallback | L6 (bad N, truncated, wrong CRC, no card), section 7 |
| AT3 | Regression: normal P/A/S/M, ART, menu, playback, capture, power cycle, file decoding | section 9; `tools/photo_check.py` on every file |
| AT4 | Evidence: hashes, inputs, expected v actual, limits | the camera table in section 8; unrun rows stay open |

Non-goals: LV processing, bursts (blocked, ST-07), RAW (never touched, #90 F6), external LUT management, 33-point tables (the standard stops at 17).

## 2. Facts (collected, cited; new ones marked)

| # | Fact | Source | Label |
|---|---|---|---|
| F1 | The PLX1 standard already **reserves and defines** the section: type **12 LUT3D**, version 1: `size` u8 (2-17), then u16[3 x size^3], red fastest, then green, then blue, each channel 0-65535, the output for the input at grid point i/(size-1). "The loader applies the table to the picture after the other steps." The file carries the look's strength already mixed in. A profile declares it only with the `lut3d` property native; **no real profile turns it on**; E-P1 profiles have it `off` | PENluts `docs/FORMAT.md` (row 12), `profiles/e-p1-fl22.json`; #114 s2.1, s4.3 | V |
| F2 | File size: 1,024 legacy + 16 header + 16 per directory entry + section. N = 7: section 2,059 B, file 3,115 B (the golden `test-lut3d-7-half.LUT` is exactly 3,115 B); N = 9: 4,375 / 5,431 B; N = 17: 29,479 / 30,535 B (golden `test-lut3d-17.LUT`). E-P1 `maxFile` = 4,096, so **only N <= 7 fits today**. N = 8 would be 4,129 B | computed from the golden files | V |
| F3 | #119's loader has an **empty `KNOWN[]`** and rejects every unknown section whole; type 12 therefore rejects the file until a row `{12, 1, check, commit}` exists (#114 5.2). #114 lists LUT3D as "not declared (needs maxFile > 4096, D6)" | #119 s3.3; #114 s4.3, D6 | V (specs) |
| F4 | Card read: `sd_get` (cmd 0x72) reads a whole file into the **4,096-byte `SD_BUF`**; a larger file is cut at 4,096 and flagged `SD_TRUNC`. The request has a sector-count limit field (+24); reading 30 KB into scratch RAM needs a request variant | #88 s2, s4 (0x6F225C9D-0x6F225CB3) | V (code), U (large read) |
| F5 | Buffered still image: 0xA1C0D260, uncached, YCbCr 4:2:2 `Y0 Cb Y1 Cr`, 2 B/px, 4032 x 3024 at L (6,096,384 words); JPEG, rec-view, 640 preview and thumbnail are made **from it after the seam**; RAW never passes it | #90 F6 | V |
| F6 | Seam = the stock vignette apply call at **0x6F56F9F0** (block-0 0x3DE5D0, `dd 0a df c7 ff f0 48`, re-read this session in stock block 0: V). #90 owns it; stages are `STAB[i]` (0x6F1B2CD0 + 4 i), enabled by `flags & avail`, record pointer at PX row + 4 + 4 i (row = 0x6F1B2C00 + 32 slot). **LUT3D = stage 2**: `STAB[2]` 0x6F1B2CD8 (block-0 0x218B8), PX pointer 0x6F1B2C0C + 32 s (block-0 0x217EC + 32 s), `avail` bit 2 at 0x6F1B2CC2. These ranges are 0xFF in stock block 0 (read) | #90 s3.2, s3.4, s4.1 | V |
| F7 | A slot with a software stage must take the buffered path (#90 R0: loader sets the slot's vignette `enable` and a flat table, about 18 M instr extra). ART 1, 3, 4, 6 are "direct" otherwise; ART 2 / 5 reach the seam only after #113. Bursts stay blocked | #90 s3.2, s3.3; #102 F7 | V (spec) |
| F8 | The ISP has **no 3D table**: only the two 256-entry u16 curves (A 0x9B610000, B 0x9B612800) and four small tables (128 / 128 / 64 / 64 entries at 0x9B611000-0x9B611C00); the 6-axis wheel and 3 x 3 matrix are parameters. No third curve or per-channel layout was found (the #102 `rgbhw` probe asks the one open question). The E-P3 and E-P5 research also found no 3-D stage | #90 F12, F13; #102 F2; #114 s4.2; #149 fact 21 | V (code), U (hidden tables) |
| F9 | Cost reference: stock vignette apply = 1,524,096 entries x about 100 instr (8 multiplies, 4 uncached loads, 4 stores) = about 25 instr per 32-bit word, 130-150 M instr per 12 MP shot. #102 (RGB curves, exact, compiled) = 193 cycles/word, about 8x; #101 compiled about 83 / 44 per word; #103 about 35-45 per word. #90 S7 budget: one stage <= the vignette, the sum <= 3x until M5 gives the CPU clock | #90 F16, S7; #101, #102, #103 | V counts |
| F10 | The CPU clock, multiply latency, D-cache size and write policy are **unknown** (U): every time in this spec is "instructions / assumed rate" | #90 F15, `E-P1 performance` s5 | U |
| F11 | Free space: the reset-copied range has **no unclaimed run of 1.1 KB**. Unclaimed: 0x6F1B6D38-0x6F1B6EFF (456 B, #99 takes most), seg A tail 0x6F4C8B10-0x6F4C8FFF is #103's. 0x6F4BE850-0x6F4CFFFF is under the M0 camera probe and not claimed here. 0x6F5CC830-0x6F625200 (362,960 B) is **scratch RAM, not image-loaded** (data only, filled at run time), RAM-backed U | README, #100 F9, #102 F12, #83 s2.4 | V (specs), U |

## 3. Findings

### 3.1 What a 3D LUT needs on the E-P1

Per pixel: YCbCr to RGB, three table indices and fractions, 4 node loads (tetrahedral) or 8 (trilinear), 3 channel interpolations, RGB back to YCbCr, and for 4:2:2 the chroma of the pair is averaged. The hardware cannot do it (F8). The only place a CPU pass can run is the buffered post-pass seam (F5, F6), so a slot with a LUT is a buffered, burst-blocked, vignette-flat slot (F7). The table is read-only data in cached RAM; the image is read and written once per word in uncached RAM.

### 3.2 The stage (prototype, scratch `research/104/proto/lut3d.c`, `mn10300-elf-gcc -Os -mno-mult-bug`, `mn10300-elf-run`)

Stage ABI of #90 (`int lut3d(const pipe_img_t *, const lut3d_rec_t *)`, 0 ok / 1 bad / 2 cancelled, crop rules and cancel poll as `rgbc` in #102). RGB-domain, tetrahedral, 8-bit fraction, node = one u32 `R | G << 8 | B << 16`, index `(b N + g) N + r` (the file's order), `t = v * sc >> 8` with `sc = ((N-1) * 65536 + 254) / 255` (N = 17: 4112; v = 255 maps to cell 15, fraction 255), BT.601 full-range 10-bit coefficients as #102. Checked against identity (max difference 1 level on in-gamut smooth data), an inverting table (1 level), the cancel word (returns 2) and `w = 0` (returns 1). **Not yet checked against an independent integer reference** (that is test 7.2).

| Variant (12 MP = 6,096,384 words) | Size | Cycles per word | Cycles per shot | x vignette (152 M) | Label |
|---|---|---|---|---|---|
| Full per-pixel, `-Os`, default arch (as #102's 193) | 1,070 B (-mam33-2) | **538** | 3.28 G | 22x | V |
| Full per-pixel, `-Os -mam33-2` | 1,070 B | **360** | 2.19 G | 14x | V |
| Full per-pixel, hand-assembled (guess: 1.5-2x, as #102) | about 700 B | 180-240 | 1.1-1.5 G | 7-10x | I |
| **Block-delta** (one tetra per 4 x 2 pixels, delta added to all 8), `-Os -mam33-2` | about 1,100 B | **106** (133 default arch) | 0.65 G | 4.3x | V |
| Block-delta, hand-assembled | about 700 B | 55-70 | 0.35-0.43 G | 2.3-2.8x | I |
| #102 `rgbc` same compile, for scale | 597 B | 135 (am33-2) / 193 | 0.82 G | 5.4x | V |

The simulator counts one cycle per instruction (calibrated with a 3-instruction loop: 30,012 cycles for 10,000 iterations). A real multiply, branch and uncached access cost more (U). The loop has 15 static multiplies; the rest are shifts and adds.

**Time per shot** (instructions / an assumed effective rate; the vignette's own 152 M is the yardstick the canary modes of #90 measure):

| Stage | 50 M instr/s | 100 M instr/s | 200 M instr/s |
|---|---|---|---|
| Stock vignette (152 M) | 3.0 s | 1.5 s | 0.8 s |
| Full, compiled (2.19 G) | 44 s | 22 s | 11 s |
| Full, hand (1.3 G) | 26 s | 13 s | 6.5 s |
| Block, compiled (0.65 G) | 13 s | 6.5 s | 3.3 s |
| Block, hand (0.4 G) | 8 s | 4 s | 2 s |

Scale by pixel count for smaller JPEGs (E-P1 sizes from public specs, not read from the bytes: I): 3200 x 2400 = x0.63, 1600 x 1200 = x0.16, 1024 x 768 = x0.065. Full compiled at 100 M instr/s and 1600 x 1200 = 3.5 s. **The 12 MP full stage fails #90 S7 (one stage <= 1x, the sum <= 3x the vignette) by 9-14 times (hand / compiled); block-delta by 2.3-4.3 times.**

### 3.3 Memory (V arithmetic)

| N | Nodes | Record (16 B header + u32 nodes) | Six slots | File section (u16, F2) |
|---|---|---|---|---|
| 7 | 343 | 1,388 B | 8.3 KB | 2,059 B (fits `maxFile` 4,096) |
| 9 | 729 | 2,932 B | 17.6 KB | 4,375 B |
| 17 | 4,913 | 19,668 B (stride 19,680) | 118,080 B | 29,479 B |

A packed 3-byte node would save 25 % but needs unaligned loads. D-cache size unknown (U): a 17-point table (19.6 KB) probably does not fit a typical 8-16 KB cache; a 9-point table (2.9 KB) does. Line buffers: none. Do not copy rows into cached RAM and write back: no purge exists (#90 A3). The loader converts u16 to u8 nodes at load: `(v * 255 + 32767) / 65535`, about 15 instr per entry, 74 k instr per N = 17 table (V arithmetic), once per start.

### 3.4 Live view (answer: no)

A 640 x 480 frame is 153,600 words: full compiled = 55 M instr/frame, block = 16 M. One 30 fps frame is 33 ms = 3.3 M instr at 100 M instr/s, shared with AF, AE, UI and the overlay task. Stock Pin Hole's 2 M instr/frame CPU vignette already holds LV at about 5 fps (V counts, #25 / pin-hole.md). A 160 x 120 side evaluation (3.5 M instr) alone uses the whole budget. The LV frames are uncached and shared with hardware (#90 A3). So LV keeps the hardware parameter stages only; the closest preview is the hardware fit (curve, wheel, matrix, gains) that PENluts "Fit to this camera" computes.

### 3.5 Quality of the LUT itself (host model, `research/104/run2.py`, V computed)

Target = the analytic look; input = 1,033 colours (PENluts' check set). dE = CIEDE2000, mean (worst), RGB-domain tetrahedral, 8-bit nodes, 8-bit fraction:

| N | filmish | teal-orange | cross-process | bleach | hue-twist | red B&W | kodak-ish |
|---|---|---|---|---|---|---|---|
| 5 | 0.60 (2.4) | 0.93 (4.0) | 1.03 (3.5) | 1.59 (4.4) | 1.00 (6.0) | 0.36 (1.4) | 1.16 (5.7) |
| 7 | 0.30 (1.4) | 0.50 (2.6) | 0.49 (2.9) | 0.74 (2.7) | 0.61 (4.1) | 0.18 (0.6) | 0.61 (3.9) |
| 9 | 0.21 (0.9) | 0.33 (2.5) | 0.31 (1.8) | 0.46 (3.5) | 0.42 (3.1) | 0.13 (0.5) | 0.43 (3.1) |
| 17 | 0.15 (0.8) | 0.18 (1.4) | 0.15 (0.7) | 0.22 (1.3) | 0.22 (2.3) | 0.09 (0.4) | 0.21 (1.9) |
| 17, u16 nodes | 0.04 | 0.09 | 0.08 | 0.12 | 0.13 | 0.02 | 0.13 |
| 33 | 0.15 | 0.14 | 0.14 | 0.18 | 0.16 | 0.09 | 0.16 |

N = 9 is under dE 0.5 mean (below a visible difference) for all seven looks (worst 0.5-3.5); N = 7 (the only size that fits `maxFile` 4,096) is 0.2-0.75 mean with worst 0.6-4.1. N = 33 buys nothing at u8. A **YCC-domain table** (input grid on Y, Cb, Cr; no per-pixel colour conversion, about 25 % fewer instructions) needs about N = 33 for the accuracy of RGB N = 17 (mean 0.2-0.67 at N = 17, 0.15-0.37 at N = 33) and a load-time resample: not worth it (I).

On two real photos (Apple stock JPEGs 960 x 540, 4:2:2 chroma pair handling emulated; scratch only, files not kept), mean dE (p99) over both photos, full stage vs the float look: filmish 0.31 (1.0) at N = 17, 0.48 (1.1) at 9, 0.54 (1.3) at 7; teal-orange 0.44 (1.5) / 0.59 (1.9) / 0.76 (2.4); kodak-ish 0.51 (1.6) / 0.75 (2.1) / 1.24 (3.2); bleach 0.24 (1.1) / 0.36 (1.4) / 0.52 (1.8). About 0.03-0.09 of that is the 4:2:2 pair rounding that no table size removes.

### 3.6 Cheaper approximations: how much of a 3D LUT they reach (host fits, `research/104/run1.py`, `run3.py`, V computed; looks are synthetic stand-ins, see the note)

Models: **HW** = PENluts' own `fit` (coordinate descent on its preview model of the camera: luma curve + 6-axis wheel + matrix + WB gains; `ART 1` has the matrix and no gains, `ART 3 / 6` the gains and no matrix in v25; #111 / #112 would add them to all slots); **M3x4** = 3 x 4 affine matrix; **RGBC** = matrix + 3 per-channel curves, 33 knots each (#102 has 256 entries); **HSL12** = RGBC then a 12-anchor hue / saturation / lightness stage in the (Cb, Cr) plane (my emulation of #103's contract, not its exact maths). dE2000 mean on the same 1,033 colours; the target is the 17-point cube (the golden file for `filmish`):

| Look | none | HW (ART 1 / ART 3, 6) | M3x4 | RGBC | RGBC + HSL12 | LUT 17 (3.5) |
|---|---|---|---|---|---|---|
| golden `test-lut3d-17` (= `filmish`) | 2.06 | 0.8 / 1.2 | 1.56 | **0.04** | **0.04** | 0.15 |
| teal-orange | 3.90 | 1.9 / 2.8 | 2.31 | 1.82 | 1.51 (p95 3.9) | 0.18 |
| cross-process | 8.99 | 5.0 / 7.7 | 2.99 | 1.07 | 0.99 | 0.15 |
| bleach bypass | 12.49 | 6.7 / 9.9 | 4.49 | 1.10 | 0.87 | 0.22 |
| hue-twist (hue-selective) | 4.41 | 2.3 / 2.5 | 4.06 | 5.09 | 0.99 | 0.22 |
| red-filter B&W | 29.61 | 8.8 / 12.0 | 0.87 | 0.02 | 0.02 | 0.09 |
| kodak-ish (hue-selective) | 4.25 | 2.5 / 3.6 | 3.70 | 3.53 | 2.03 (p95 3.8, worst 5.7) | 0.21 |

Reading: where the look is a tone curve, a saturation change, a per-channel curve or a channel mix (golden, cross-process, bleach, B&W) **RGBC removes 88-99.9 % of the error** and is under dE 1.1. Looks that move particular hues independently (hue-twist, kodak-ish, the orange / teal saturation boost) need the HSL stage and still leave mean dE 1-2 (worst 5-10). On the four real-photo looks the removed share of the mean error is (RGBC / RGBC + HSL12): filmish 99 / 99 %, bleach 87 / 88 %, teal-orange 43 / 46 %, kodak-ish 1 / 10 %. **Honest limit:** no real third-party film LUT exists in either repo, I downloaded none, and the golden 3D file is a test cube separable by construction, so the golden files cannot argue for LUT3D; the six extra looks are my stress tests.

**The 12 golden files** (`tests/fixtures/plx/*.LUT`, V) are PLX1 format fixtures: neutral and crop files for E-P1/2/3/5, `every-section.LUT` (13 sections) and the two LUT3D files above. The 11 files in `tests/golden/stage2-5` are LUT1 looks (curve, wheel, settings, vignette): they hold **no 3D data and the existing path reproduces them exactly**, so their approximation error is 0 by construction.

**Block-delta** (a stage variant, 3.2): one tetra at the mean colour of each 4 x 2 block, the (Y, Cb, Cr) difference added to its eight pixels. Real photos, mean dE (p99, worst): filmish 0.40 (2.0), teal-orange 0.56 (2.6), kodak-ish 0.62 (2.5), bleach 0.58 (5.1, worst 24 on a high-contrast edge). A 2 x 2 block (same cost class) is slightly better (bleach p99 3.5). Weakness: where the LUT's slope is far from 1 the local contrast of a block is lost or doubled, visible as halos on edges. It is a quality-for-time trade the owner would have to accept by eye.

## 4. Decision gates (the rule for un-deferring)

Needed first, none of it is #104 work: **#90 canary** (`e-p1-v26-pipec`, C7: busy time off / mode 2 / mode 3 gives the CPU rate), **#102 camera numbers** (R7: the exact RGBC stage costs 135-193 cycles per word, about 37 % of the full LUT's cost, the same class), M0 (copy end) for code space.

| Gate | Test | Result |
|---|---|---|
| G0 | The owner names the extra time per shot he accepts, and the JPEG size it applies to (proposed: <= 5 s at the size he shoots) | owner |
| G1 | Rate R from C7. Predicted full-stage time = 360 cycles x words / R (compiled) | build full stage **only if** it is <= G0 at the shooting size. At 12 MP that needs R >= 440 M instr/s (compiled) or 260 M (hand): unlikely for this CPU (I) |
| G2 | If G1 fails and block-delta (106 cycles/word) fits G0 and the owner accepts the halos on his own looks | build the block-delta variant only |
| G3 | If #102 + #103 (RGBC + HSL12) were built and the owner still finds a look he needs they cannot reach | then G1 / G2 |
| No | none of the above | do not build; keep "Fit to this camera" (PENluts), hardware stages, #102 / #103 |

## 5. Implementation plan (only if a gate opens)

Build `e-p1-v26-lut3d`: a **new** spec `builds/e-p1-v26-lut3d.json`, derived from `e-p1-v26-pipe` by `tools/merge_specs.py` like #101-#103; builder `research_notes/E-P1 image pipeline/build_lut3d.py` (pattern of #102's `build_rgbc.py`), probe-free (no hardware probe needed). Never edit another spec.

| # | Address | Block-0 offset | Stock -> new | Size |
|---|---|---|---|---|
| 1 | 0x6F1B2CD8 `STAB[2]` | 0x218B8 | 0x00000000 (in #90 op 4) -> address of `lut3d` (code home, D1) | 4 B |
| 2 | 0x6F1B2CC2 `avail` | 0x218A2 | #90: 0x0001 -> OR bit 2 (merged word with #100 / #101 / #102 / #103: one op per word) | 2 B |
| 3 | stage code `lut3d` (entry = first byte) | per D1 | 0xFF -> code (1,070 B compiled, budget 1,280 B with a run-time N) | 1,280 B |
| 4 | loader handlers `lut3d_check`, `lut3d_commit` | per D1 | 0xFF -> code; `KNOWN[]` row `{12, 1, check, commit}` in #114's table 0x6F1B37A0 (12 B per row; **no room in the loader op**, its margin is 37 B, so the handlers live with op 3) | about 200 B |
| 5 | PX pointers 0x6F1B2C0C + 32 s | 0x217EC + 32 s | image bytes 0 (neutral, #90 A7); the loader writes the record address at run time through both aliases | 0 B image |
| 6 | record store RAM **0x6F5E0000-0x6F5FFFFF** | not in the image | scratch RAM filled at every start; 6 x 19,680 B = 118,080 B at N = 17 | 131,072 B reserved |

Record (RAM, little endian): `+0 u8 N (2-17)`, `+1 u8 0`, `+2 u16 sc`, `+4 u32 0 x3 (reserved)`, `+16 u32 node[N^3]`. `commit(NULL)` (section absent) writes pointer 0 and clears flag bit 2 for the slot (#114 R4). A slot with flag bit 2 set gets the flat vignette record (#90 R0). `check` (before any write): section length = 1 + 6 N^3, N in 2-17 (a profile may narrow it), whole file CRC already checked by #114 5.1. Nothing else in the loader changes. PENluts side (`profiles/e-p1-lut3d.json`, owner task, not in this repo): `lut3d` native, section `lut3d` version 1, `ranges.size`, `maxFile` as decided in D4; the firmware name in the profile as the other builds.

Other edits: the stage reads the record, never the card; heap not used; `busy` rules of #90 apply; ART 5 mono makes colour stages meaningless (#90 D14). Version digit by the owner (D10 of #90).

## 6. Decide before build

| # | Decision | What decides it |
|---|---|---|
| D1 | **Code home for about 1.3 KB + 0.2 KB.** No unclaimed run exists in the reset-copied range (F11). Candidates: seg A tail above 0x6F4D0000 if M0 shows the copy end can be raised further (U; not claimed here, the range is under the camera probe); the #84 shared `.text` (assert 0x1E00, full); freeing space by moving #100 / #101 / #102 / #103 code. Hand assembly (about 700 B) fits in less | coordinator, after M0 |
| D2 | Record RAM 0x6F5E0000-0x6F5FFFFF clashes with #83's pool 0x6F5D0000-0x6F61FFFF (plugin loader, "kept for later" by the owner rule 2026-12-07); #102 / #103 sit below 0x6F5CE900. RAM-backed, uninitialised at start, unused by stock: U (#90 D4 T0 probe: write, power cycle, read) | owner / T0 |
| D3 | **Stage order.** PENluts applies the LUT as the last colour step ("after the other steps"); #90 S8 puts LUT3D (id 2) before RGBC (3), WHEEL2 (4), CHROME (5). Either #90 S8 changes (LUT after CHROME) or PENluts stops writing other colour sections with a cube | #90 owner + PENluts |
| D4 | `maxFile`: 4,096 keeps N <= 7 (dE 0.3-0.75, worst 3-4). N = 9 needs 5,431 B, N = 17 30,535 B: a read larger than `SD_BUF` (F4, U) into scratch RAM and a profile `maxFile` above 4,096 | owner, #88 / #119 |
| D5 | Which variant: full per-pixel or block-delta (3.2); fixed N or run-time N | gates G1 / G2 |
| D6 | Compiled (`-Os -mam33-2`, 1,070 B, 360 cycles/word) or hand assembly (about 700 B, 180-240) | gates, code space D1 |
| D7 | Interpolation: tetrahedral (4 loads, proposed) or trilinear (8 loads, about +60 % cycles, I) | proposed tetrahedral |
| D8 | Processing budget S7 of #90 (stage <= 1x, sum <= 3x the vignette) cannot hold for LUT3D at 12 MP; amend or restrict the stage to JPEG sizes where it fits | owner, #90 D7 |
| D9 | ART 2 / ART 5 slots: only after #113; ART 5 is mono (#90 D14) | owner |

## 7. Tests before the camera (when un-deferred)

1. Host reference `research_notes/E-P1 image pipeline/lut3d_ref.py` (standard library, integer, independent of the C): identity, one channel at a time (red ramp, green ramp, blue ramp through a table that maps only that channel), a swap table (R <-> B), a nonlinear table (golden `test-lut3d-17.LUT` parsed by the same `plx.py` as #114), N = 2, 7, 9, 17; tolerance: **bit-exact** to the C / asm stage; versus the float look: mean dE <= 0.6 and p99 <= 2 at N = 17, mean <= 0.8 at N = 9 on the two test photos (the numbers of 3.5, with margin).
2. Builder `build_lut3d.py` + pytest: op list = `pipe` + the ops of section 5; every `expect` asserted; ranges 0xFF in stock and every base op; no overlap with any `builds/*.json` op or README row; `STAB[2]` points into the stage; merged `avail`; the build differs from `pipe` only at the listed ranges.
3. Simulator (`mn10300-elf-run`, rig of #90 / #102): the stage on a 64 x 32 image with odd crop offsets, all aspects (4:3, 3:2, 16:9, 6:6, 5:4, 21:9, XPAN); whole buffer equal to the reference outside the crop (untouched); cancel word returns 2 within one row; `w = 0` returns 1; N = 1 and N = 18 return 1; table at the address limits; **cycle count per word recorded** and compared with 3.2 (regression guard: +/- 10 %).
4. Loader `check` / `commit` with the fixture set of #114 (bad size byte, section length +/- 1, N = 17 with a 4,096 `maxFile`, the golden files): accepted and rejected as the PENluts `readExtension`.
5. **Mutation:** Python builder / reference with `mutmut` (expect >= 95 %); the C stage with the throwaway text mutator of #90 (flip each of the six tetra branches and the three clamps, change `sc`, 128, 255, 17, 289, drop the pair-average), against the simulator tests. Report the score and each survivor as a missing test or an equivalent mutant (why).
6. **CRAP**, threshold 30: `tet` about 8 (six cases + the clamp branches), the loop about 10; keep the clamp branch-free or in a table so the total stays under 30; coverage from the simulator map.
7. `python3 -I tools/release_check.py` for the build; read the record store back through both aliases after the loader ran.

## 8. Camera test checklist (owner; Picture Mode to a stock entry and mode P before every flash; flash with OK held; one build at a time)

Set up: tripod, grey card, fixed light, RAW+JPEG, a card with `LOOKS/L0001.LUT` = identity table (N = 9), `L0002.LUT` = golden `test-lut3d-17.LUT` (N = 17), `L0003.LUT` = R<->B swap, `L0004.LUT` = bad (N = 18).

| # | Do | Pass if |
|---|---|---|
| G0 | `e-p1-v26-pipec` (#90) C7, stopwatch / 240 fps phone | rate R recorded; predicted LUT time written next to the busy time (this opens or closes the gates of section 4) |
| L0 | Flash `e-p1-v26-lut3d`; MENU > FIRMWARE | BODY shows the digit; starts |
| L1 | Identity table slot vs a shot with no look file, same scene | per-pixel difference <= 2 levels, mean <= 0.8 (see #102 F11 for the 4:2:2 rounding floor); RAW identical |
| L2 | Swap table: red, green, blue patches | red patch renders blue and the reverse, green unchanged |
| L3 | Golden 17-point look, a colour chart | host render of the same SOOC input (`lut3d_ref.py` + `tools/photo_check.py` decode) within mean dE 1.0 |
| L4 | Busy time at L, M, S, 640 and at 4:3 / 16:9 / XPAN | within +/- 30 % of the section 3.2 prediction at the measured R; recorded in the table; no hang; JPEG decodes |
| L5 | Rec-view, playback, thumbnail | all show the look (the previews are made after the seam) |
| L6 | Bad file (N = 18), truncated file, wrong CRC, no card, card pulled at start | file rejected, slot keeps its built-in look, no hang |
| L7 | 20 alternating shots (LUT slot, plain slot); sequential drive | no truncated file, bursts stay blocked, no stale record |
| L8 | Power off with the LUT slot selected, power on | starts; the table is back (reloaded) |
| L9 | Regression: `docs/camera-checklist.md` rows 1-13; ART 1-6 stock looks; vignette slots | all pass |
| L10 | Flash v25 / stock back with OK held | updater works |

## 9. Regression list

`docs/camera-checklist.md` rows 1-13; #90 canary-off behaviour (flags 0 = bit-identical to v25); Pin Hole and vignette slots; getter stubs (F2, F3 of #90) untouched; film name (FL-08); peaking, zebra; Fn menu; aspects (#65); bursts blocked; `tools/photo_check.py` 0 errors on every new file; stock restoration.

## 10. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| Save time far above the owner's limit at 12 MP | the feature is unusable at L; gates G1 / G2 exist for this | V counts, U rate |
| Table does not fit the D-cache | slower than the instruction count says | U |
| Scratch RAM 0x6F5E0000+ is in use or not RAM | corrupt record, wrong colours, crash | U (T0 probe) |
| Large read into scratch RAM not possible with the stock request | N > 7 impossible | U |
| Code space (D1) | cannot build | V (F11) |
| Edge halos of block-delta | visible on high-contrast edges | V (3.6) |
| Gamut clamp at the 4:2:2 stage | colours outside RGB clip as in #102 | I |

Rollback: hold OK at power-on with v25 (or stock) alone in `DCOLYMP`; the seam is pipeline code, not the updater path. Set Picture Mode to a stock entry before flashing other firmware.

## 11. Effort

Research gate: S (done). Build if a gate opens: L (stage + loader handlers + simulator rig + the quality tests + camera timing), after #90, #119 / #114 and M0.

## 12. For `docs/specs/README.md` (the coordinator adds these; this spec writes no other file)

Clash index:
- **LUT3D = #90 stage id 2 (#104, AP-07, deferred):** no hook of its own. Would edit `avail` bit 2 (0x6F1B2CC2), `STAB[2]` 0x6F1B2CD8 and PX stage-2 pointers (0x6F1B2C0C + 32 s) only in `e-p1-v26-lut3d`, merged one op per word with #100-#103. PENluts order is LUT last; #90 S8 has it before RGBC / WHEEL2 / CHROME (D3).
- **Record store 0x6F5E0000-0x6F5FFFFF (scratch RAM, runtime-filled, no image bytes):** clashes with #83's pool 0x6F5D0000-0x6F61FFFF (not built since the owner rule of 2026-12-07); #102 (0x6F5CD000-0x6F5CE7FF) and #103 (0x6F5CE800-0x6F5CE8FF) lie below.
- **PLX1 type 12 LUT3D needs a `KNOWN[]` row (#114 5.2) and a read above the 4,096-byte `SD_BUF` (#88) for N > 7;** `maxFile` 4,096 allows N = 7 only.
- **No code range is claimed:** a 1.3-1.5 KB home does not exist today (D1).

Claimed free space (add to the table):

| Range | Spec |
|---|---|
| RAM 0x6F5E0000-0x6F5FFFFF (131,072 B scratch, 118,080 B used at N = 17: 6 records x 19,680 B, runtime-filled, no image bytes); edits to #90's `avail` bit 2 (0x6F1B2CC2), `STAB[2]` (0x6F1B2CD8), PX stage-2 pointers (0x6F1B2C0C + 32 s); **no image range claimed (stage about 1.3 KB, home is D1)**; no hook, element, setting, Fn value or palette entry | #104 3D LUT (deferred, conditional `e-p1-v26-lut3d`) |
