# Spec: issue #101 (AP-04), "deepen saturated colours" (Colour Chrome-style) as stage 5 (CHROME) of the #90 pipeline; builds `e-p1-v26-chromep` (probe) and `e-p1-v26-chrome`

Issue: https://github.com/Ilia/pen-ep-mods/issues/101 (AP-04, P2, "Apply exported Colour Chrome-style effect", feasibility investigation, implementation conditional on evidence). Date 2026-12-08. Static research: nothing built into the repo, nothing flashed. The stage C source and its simulator test were compiled and run in a scratch directory only (section 7).
Labels: **V** read from bytes, code or a cited spec / camera-passed note (address given), **I** inferred, **U** needs a camera measurement. Block-0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Stock = `OLY_E_068_1402_0000_0000.BIN`. Base = `builds/e-p1-v26-pipe.json` (#90; not built yet).
Read for this spec: README (pulled 2026-12-08 at 1504fb0) and every spec it names: #84, #86, #87, #88, #89, #90 (whole), #91, #92, #97, #98 (whole), #100 (landed during this research), #83 (free-space facts), #119; `research_notes/E-P1 SD loader/` (`vignette.md`, `buffered-path.md`, `picture-params.md`); PENluts `docs/recipe-contract.json`, `docs/SPEC.md` 5.2, `resources/js/preview/extras.ts` (read only).
Owner rule (2026-12-07): features are built into the firmware, no runtime plugins. This spec adds no loaded code.

## 0. Verdict

**Partly feasible. Effort M to build; the go / no-go is a camera measurement of save time.**

- The effect PENluts exports is one slider, `deepen` 0-100 (V). It is a pixel-by-pixel darkening of strongly saturated colours. **Nothing in the E-P1 hardware parameter path can do it** (V: wheel = saturation and hue only, global saturation = chroma gain, Y curve = luma only, matrix = linear). So the only native route is a **software stage on the buffered still**, stage 5 CHROME at #90's seam 0x6F56F9F0.
- It works on **stills that take the buffered path** (ART 1/3/4/6 through #90's R0 flat-vignette routing, ART 2 and ART 5 after #113). **Not in live view** (#90 L1), **not on the RAW** (never passes the seam), **not in bursts** (blocked). ART 5 is monochrome: the stage is a no-op there.
- A prototype of the stage was compiled with the repo toolchain (347 B, `-Os`) and run in `mn10300-elf-run` against a Python reference: bit-exact on 512 random words with an odd crop offset, plus cancel and d = 0 (section 7). Against the PENluts formula the 3.8 KB table version is within median 3 / p99 10 / max 15 levels on random RGB (round trip alone: 1), the grey axis is unchanged.
- **U that decides it:** CPU time. Compiled -Os the loop is about 83 instructions per active word and 44 per skipped word, 6.1 M words at 12 MP: about 1.9-3.4 times the stock vignette pass (130-150 M instr, #90 F16). Hand assembly should halve that. The CPU clock is not known; #90's canary modes 2 / 3 (C7) measure it first.

## 1. Goal and acceptance (from the issue)

| Id | Criterion (AP-04) | How this spec meets it |
|---|---|---|
| FR1 | Investigate exported Colour Chrome-style selective saturated-colour tonal response, no claim of film equivalence | section 3 (the exported formula, the hardware negative, the native stage); no film claim anywhere in the UI or the files |
| FR2 | Keep native behaviour and stored settings when disabled; no new persistent setting unless necessary | no setting, menu row, element, Fn value or palette entry; `DEEP` is RAM filled from the look file; 0 or flag clear = stock |
| FR3 | Validate before changing state; unsupported or malformed input uses a safe fallback | loader handler rejects the whole file on `deepen` outside 0..100 (#119 rule 5); the stage returns 0 (no change) for 0 or > 100; unsupported slot = flag clear = seam calls stock apply only |
| AT1 | Saturated chart and neutral / skin target; compare with neutral and an externally baked approximation; neutral unaffected within tolerance; reject clipping / corruption | camera steps K3-K6; tolerance numbers in 5.3; the baked approximation is the six-colour wheel (saturation only, section 2 row F9) |
| AT2 | Negative and fallback | K9; simulator cases N1-N6 |
| AT3 | Regression | section 9 |
| AT4 | Evidence | camera table records each row; unrun rows stay open |

Prerequisites named in the issue: FL-04 (#15 LUT1 format), FL-14 (the look file extension, #119), ST-06 (#7 `photo_check.py`).

## 2. Facts the spec stands on

| # | Fact | Address / source | Label |
|---|---|---|---|
| F1 | **What is exported.** PENluts property `deepen` (group colour, slider 0-100, default 0). Preview formula: pixel RGB (0-255, display values) times `1 - 0.35 d/100 s^2`, `s = (max - min) / max` of the pixel, grey left alone. Import of "Color Chrome Effect Weak / Strong" maps to `deepen` 20 / 40. SPEC.md 5.2 lists it as "No such step" on the E-P1 | PENluts `resources/js/preview/extras.ts` lines 119 and 156, `docs/SPEC.md` 323 and 397, `resources/js/editor/recipe.ts` 91 | V (read) |
| F2 | `deepen` is not in any file format yet: `docs/FORMAT.md` of PENluts publishes no section for it. Section type id and layout are U (#119 D0) | PENluts `docs/FORMAT.md`, #119 | U |
| F3 | Multiplying RGB by f multiplies Y and the signed chroma (Cb - 128, Cr - 128) by f: the stage is `Y' = Y f`, `C' = 128 + (C - 128) f` | arithmetic (YCC is linear in RGB) | V |
| F4 | **Buffered still**: the develop writes 0xA1C0D260 (uncached), YCbCr 4:2:2, **bytes Y0 Cb Y1 Cr**, 2 B/px, stride 2w, 4032 x 3024 for the largest JPEG (the size follows the JPEG size). The preview, thumbnail, rec-view and JPEG are made from it **after** the seam | #90 F6, `vignette.md` Q1 | V (code), I (byte order) |
| F5 | Byte order evidence in the stock apply 0x6F1ED8FA: per word it scales bytes 0 and 2 (`extbu`; `lsr 16` + `extbu`; gain `mul`, `lsr 10`) and keeps bytes 1 and 3 (`and 0xFF00FF00`, immediate `fc e0 00 ff` at 0x6F1ED9DF and 0x6F1EDA2C). The Grainy expander ORs 0x80008000, so chroma is offset-binary 0x80. **The live-view frame is different: Y0 Y1 Cb Cr (camera-verified, NOTES 2026-12-04). Do not reuse peaking / zebra code** | disassembled 0x6F1ED8FA-0x6F1EDB00 this session; #90 F6 | V re-read, I (reading) |
| F6 | Seam: the stock call `dd 0a df c7 ff f0 48` at 0x6F56F9F0 (block-0 0x3DE5D0), a0 = struct, frame `[d2,d3,a2,a3],72`, preceded by `mov -1581198752,d0 ; mov d0,(12,sp)` (= 0xA1C0D260). Struct: +0 map, +4 image, +8 w, +10 h, +12 cw, +14 ch, +16 stride, +20 cancel pointer (read at 0x6F1ED913) | disassembled 0x6F56F9D0-0x6F56FA10 this session | V re-read |
| F7 | #90 owns the seam (`call PIPE`), the PX table 0x6F1B2C00 (row s = 0x6F1B2C00 + 32 s: `{u16 flags, u16 res, u32 ptr[7]}`), header 0x6F1B2CC0 (`avail` u16 at +2), `STAB` 0x6F1B2CD0 (8 x u32), `busy` 0xAF1B2CC4. **Stage 5 = CHROME** (S8: order 0 canary, 1 HALA, 2 LUT3D, 3 RGBC, 4 WHEEL2, 5 CHROME, 6 GRAIN). Stage ABI `int stage(pipe_img_t *img, const void *rec)`, d0 = img, d1 = rec, result d0 (0 ok, 1 bad, 2 cancelled; non-zero skips the previews) | `issue-90-image-pipeline-api.md` 3.2, 3.4 | V (spec) |
| F8 | Routing: a slot reaches the seam only on the buffered path. ART 1/3/4/6 need #90 R0 (the loader sets the slot's vignette record enable = 1 and a flat 64 x 1024 table). ART 2 and ART 5 do not reach the seam until #113 patches 0x6F56F89A / 0x6F56FB15 | #90 F9, 3.2 | V (spec) |
| F9 | **Hardware cannot do it.** 6-axis wheel 0x6F1FA141 / 0x6F1FA1A1: table 0x6F302D08 + 0x18 k = 6 x s16 saturation + 6 x s16 hue. Global saturation 0x6F1FA201 = a Cb / Cr gain pair. Stage-2 Y curve 0x6F1FA4C6 = luma only, every pixel. Matrix 0x6F1F98C2 = linear 3 x 3. No brightness-by-saturation or per-hue luma table found. The best external bake is therefore "less saturation on the hues" (wheel), which is the chroma half of the effect and not the luma half | `picture-params.md` Q2, #90 3.6 AP-06 | V (read), I (conclusion) |
| F10 | Free space: the reset-copied range is full. Unclaimed after #100: 0x6F1B6CF1-0x6F1B6EFF (527 B, #100 takes 0x6F1B6D00-0x6F1B6D1F), 0x6F1B9000-0x6F1B9EFF, and the tail of #29's step-8 budget 0x6F33FE00-0x6F33FFBF. **0x6F5CC830-0x6F625200 is not image-loaded (seg B copy ends 0x6F5CC82C): no code, no table there** | README (1504fb0), #100 F9, #83 2.4; I re-read 0xFF at all three ranges in stock | V |
| F11 | Only one 32-bit word in block 0 points into 0x6F1B8F00-0x6F1BA0FF (either alias): **0xAF1B9F1C at 0x6F36C5EB**. A table must end by 0x6F1B9F1B | scanned this session | V |
| F12 | Seg A copy end is the immediate 0x6F4BE850 at 0x6F1BB0C3 (block-0 0x29CA3, bytes `50 e8 4b 6f`). Data above it reaches RAM only if that immediate is raised: shared open step M0 of #27 / #35 / #83 / #89 | #83 2.1, #89, re-read | V (bytes), U (M0) |

## 3. Design

### 3.1 The effect (exactly what the stage computes)

Per 32-bit word (two pixels sharing one Cb and one Cr): `k = (d * 256 + 50) / 100` (integer, d = 1..100, so 3..256). For each pixel: `l = (T[idx(Y, Cb, Cr)] * k) >> 8`, with `idx = (((Y * 15) >> 8) << 8) | ((Cb >> 4) << 4) | (Cr >> 4)` (0..3839). If `l0 | l1` = 0 the word is not written. Else `la = (l0 + l1) >> 1`, `Y0 -= (Y0 * l0) >> 8`, `Y1 -= (Y1 * l1) >> 8`, `Cb = 128 + (((Cb - 128) * (256 - la)) >> 8)` (arithmetic shift), same for Cr. Y never rises, chroma only moves toward 128: no overflow, no clipping, grey (Cb = Cr = 128) never changes (I: follows from the formula and the zero dead zone; property tests in section 7).

Table `T` (3,840 B, image bytes, read-only): `T[idx] = round(255 * sum(w * 0.35 * s^2) / sum(w))` over the RGB grid with step 3 whose JFIF full-range BT.601 YCC (rounded, clamped) lands in the cell, `w = max(R, G, B, 1)`; cells with `Cb >> 4` and `Cr >> 4` both in {7, 8} are forced to 0 (the neutral dead zone: grey and near-grey are exact). Result: 1,290 non-zero cells, maximum 89 (= 0.35 x 255, a pure primary at d = 100). sha256 of this research's generator output: `8ad13e662abd14cf7095a10b4ea304217cfd3fb2a97bba9fd16af22145e2d462` (I; the builder owns the real pin).

Measured on the reference model (host, 20,000 random RGB values; "error" = largest channel difference to the PENluts formula after converting back to RGB; a plain RGB-YCC-RGB round trip already gives 1):

| d | median | p99 | max |
|---|---|---|---|
| 100 | 3 | 10 | 15 |
| 50 | 2 | 6 | 10 |
| 20 | 2 | 4 | 5 |

Named colours at d = 100 (stage vs formula, RGB): skin (224,172,148) -> (213,166,140) vs (215,165,142); red (220,40,40) -> (167,31,31) vs (168,31,31); blue (30,60,200) -> (22,45,147) vs (22,45,149); yellow (240,220,40) -> (190,175,32) vs (182,167,30). Grey axis 0..255: change 0. (I; host model.) A 16 KB table (Y/16 x Cb/8 x Cr/8) gives median 2 / p99 7 / max 11 (I); it needs M0 (F12).

### 3.2 Stage code

`int chrome(const pipe_img_t *im, const chrome_rec_t *rec)`, `chrome_rec_t = {u8 deepen, u8 0, u8 0, u8 0}`. Order of work: `d = rec->deepen`; `d == 0 || d > 100` -> return 0 (no change, previews run). Crop in words: `x0 = ((w - cw) / 2) & ~1`, `x1 = min(w, (x0 + cw + 1) & ~1)`, `y0 = (h - ch) / 2`, `y1 = y0 + ch`. For each row: poll `*im->cancel` (non-zero: return 2, S6); loop the words of the row between `img + y * stride + 2 x0` and `img + y * stride + 2 x1` (uncached loads and stores, A3). No scratch, no heap, no stock call, no RAM state: a leaf. The `min` guard is dead for even w (proof: x0 + cw <= w, and w even); keep it as the S2 guard.

Prototype size: 347 B compiled `-Os -mno-mult-bug` (scratch `chrome4.c`); budget 448 B. Hand assembly is a later step if the camera cost needs it (decision D5).

### 3.3 Data and where it lives

| What | Address | Size | Block-0 offset | Stock -> new | Label |
|---|---|---|---|---|---|
| Stage code `chrome` (entry = first byte) | 0x6F33FE00-0x6F33FFBF | 448 B budget (347 used) | 0x1AE9E0 | 0xFF -> code. **Carved from #29's "not in v1" step-8 budget**, after #100's 0x6F33F800-0x6F33FDFF; ends before #29's RAM 0xAF33FFC0-0xAF33FFFF | V (0xFF), decide D1 |
| Table `T` | 0x6F1B9000-0x6F1B9EFF | 3,840 B | 0x27BE0 | 0xFF -> table. Ends 28 B before the stock variable 0xAF1B9F1C (F11) | V (0xFF, one reference), decide D3 |
| `DEEP[6]` records `{u8 deepen, 0, 0, 0}`, RAM through 0xAF1B6D20 | 0x6F1B6D20-0x6F1B6D37 | 24 B | 0x25900 | 0xFF -> 0x00 x 24. In the gap 0x6F1B6CF1-0x6F1B6EFF, next to #100's `HALR` | V (0xFF), decide D2 |
| `avail` bit 5 | 0x6F1B2CC2 | 2 B | 0x218A2 | base `avail` (pipe: `0100`) -> OR 0x0020 (`2100`; merged builds OR all stages) | I |
| `STAB[5]` | 0x6F1B2CE4 | 4 B | 0x218C4 | `00000000` -> `00 fe 33 6f` | I |
| PX stage-5 pointer, row s | 0x6F1B2C18 + 32 s (s = 0..5) | 6 x 4 B | 0x217F8 + 32 s | `00000000` -> LE32(0x6F1B6D20 + 4 s) | I |
| version digit | 0x6F1B1A00 start-up stub, digit at block-0 0x205E0 | 1 B | 0x205E0 | previous -> next (owner, D9) | I |
| **probe only** `DEEP[5]` | 0x6F1B6D34 | 4 B | 0x25914 | `00000000` -> `64 00 00 00` (d = 100; sweep builds 19 / 32 / 64 = 25 / 50 / 100 %) | I |
| **probe only** PX row 5 flags | 0x6F1B2CA0 | 2 B | 0x21880 | `0000` -> `2000` (OR with other probes) | I |

No hook of its own: the seam, PX table, `STAB`, `avail` and `busy` are #90's. No RAM state, no element, no setting, no Fn value, no palette entry, no text.

### 3.4 Where the data comes from (the chain)

| Link | Owner | State |
|---|---|---|
| PENluts writes a DEEPEN section `{u8 deepen}` into the look file (PLX1 extension), only when `deepen` is not 0 | PENluts FORMAT.md | **U: layout not published** (#119 D0) |
| Loader row in `KNOWN[]`: `{type DEEPEN, max version 1, handler deepen_h}`. `deepen_h`: value 0..100 else reject the **whole file**; writes `DEEP[slot]`; **writes 0 for a file without the section**; sets or clears PX flag bit 5 of the slot (flag = deepen != 0, and not a mono slot); the loader also sets R0 routing (enable = 1 + flat table) when any PX flag is set and the look has no vignette | this issue (about 30 B in the loader) + #119 + #90 R0 | I |
| `APPLY` / reload (#27, #26) rewrites `DEEP[slot]` and the flag on every look change, tests `busy` | #27 / #26 | add one store |
| Until #119 has a layout: the probe build carries d as an image byte (one build per value) | this issue | I |

## 4. Patch sites and build

`builds/e-p1-v26-chromep.json` (probe) and `builds/e-p1-v26-chrome.json` (release), new specs, base `e-p1-v26-pipe` (never edit another). Builder `research_notes/E-P1 colour chrome/build_chrome.py` (pattern of `build_sa.py` and #90's `build_pipe.py`): read the pipe ops, assert every `expect` (ops 3.3: `ff` x length for the three new areas, `pipe` bytes for `avail`, `STAB[5]` and the PX pointers), append the ops of 3.3, generate the table with `chrome_table()` (deterministic, pinned sha256), assemble / compile the stage and assert size <= 448 B and entry = the `STAB[5]` bytes. Asserts also: no overlap with any other op, any README range, the #90 / #98 / #100 ranges; the result differs from `pipe` only at the listed ranges. **Not built here.**

The stage is C, linked as a satellite section at 0x6F33FE00 with `sdk/build.py` (#84; the shared `.text` is full), as #100 does for 0x6F33F800. If #84 is late: the same function from `mn10300-elf-gcc -Os -mno-mult-bug` with a one-off link script (what the prototype used).

Starting spec: `e-p1-v26-pipe` (#90). Merge order in a combined build: pipe, then the stages (hala #100, chrome, grain #98 / #99). Dependencies: #90 seam and R0, #119 loader (`KNOWN[]`), #27 / #26 (`APPLY`, `busy`), #113 for ART 2 / ART 5, PENluts export. Overlap with #99 (AP-02): none found (it extends #98's grain stub, a different stage and range); #99 was not yet specced when this was written.

## 5. Decide before build

| # | Decision | What decides it |
|---|---|---|
| D1 | Code home 0x6F33FE00-0x6F33FFBF (448 B), tail of #29's step-8 budget, next to #100's 0x6F33F800-0x6F33FDFF. Fallbacks: 0x6F340400-0x6F3407FF (#33, if merged into #32), or raise #84's shared `.text` assert | coordinator + #29 owner |
| D2 | `DEEP` records 0x6F1B6D20-0x6F1B6D37 inside the gap 0x6F1B6CF1-0x6F1B6EFF (527 B), shared with #100 (`HALR` 0x6F1B6D00-0x6F1B6D1F); 0x6F1B6D38-0x6F1B6EFF stays free | coordinator |
| D3 | Table home: T4 (3,840 B, 0x6F1B9000, error median 3 / p99 10 / max 15, no copy-end change) **proposed**; or T16 (16 KB, median 2 / p99 7 / max 11) in the seg A tail at 0x6F4E0400 after M0 raises the copy end 0x6F4BE850 to at least 0x6F4E4400. Both are image bytes read-only at run time | owner after K4 |
| D4 | Time limit for the extra save time (no number is known). Gate: the ratio of K7 to #90 C7 | owner after K7 |
| D5 | Compiled stage (about 83 / 44 instr per active / skipped word) or hand assembly (target about 40 / 20, I) | K7 |
| D6 | Colour space of the buffer: JFIF full range BT.601 assumed (U). If the buffer is 16-235 or another matrix, the table generator changes (one constant) and the grey axis must still be exact | K2 (grey card and white patch levels), #100 D11 is the same question |
| D7 | Scale: d = 100 darkens a pure primary by 35 % (PENluts, F1). Keep exactly, or cap | owner after K3 |
| D8 | Slots in scope: colour slots (ART 1, 3, 4, 6; ART 2 after #113). ART 5 stays off (mono) | owner |
| D9 | Version digit | owner |
| D10 | DEEPEN section type id and layout | PENluts FORMAT.md, #119 D0 |
| D11 | A later single pass merging CHROME with LUT3D / RGBC / WHEEL2 (each stage is a full pass; the sum budget is 3 x the vignette, #90 S7) | when AP-05..07 are specced |
| D12 | The two pixels of a word share chroma: the chroma factor uses the mean of the two losses (proposed); alternative: the larger | K3 colour fringes |

## 6. Camera test checklist (owner; Picture Mode to a stock entry, shooting mode P before every flash; flash with OK held; one build at a time)

Gate before any of it: #90 `pipe` / `pipec` C0-C7 passed (the seam, the layout check C3 and the time probe C7 exist). Set up: English, RAW+JPEG, tripod, fixed light. Card C of #90: `LOOKS/ART6.LUT` with a flat vignette table (routes ART 6 to the buffered path). Targets: (a) a sheet of saturated patches (red, green, blue, yellow, cyan, magenta, large and flat), (b) a grey card and a white patch, (c) a skin-tone patch or a face, (d) one natural scene. Throwaway script `research_notes/E-P1 colour chrome/chart_check.py` (to write): per patch mean R, G, B of the JPEG, predicted `v (1 - 0.35 d/100 s^2)` from the d = 0 shot of the same framing.

| # | Do | Pass if |
|---|---|---|
| K0 | Flash `e-p1-v26-chromep` (d = 100, ART 6), MENU > FIRMWARE | BODY shows the new digit; camera starts |
| K1 | Card A (no `LOOKS/`): shoot P, ART 1, 3, 4, 5, 2, 6 | all as `pipe` (photo_check 0 errors); stage not entered (flag 0) |
| K2 | Card C: ART 6, targets (b), d = 100 and the d = 0 reference (`pipe`) | grey card mean R, G, B and Cb / Cr equal the d = 0 shot within 1 level; the white patch level (255 or 235) is recorded for D6 |
| K3 | Same, target (a) and (c) | every saturated patch darker than the d = 0 shot; per channel `|actual - predicted| <= 15`, median over patches <= 4; skin patch within 15; no patch lighter; no colour fringe between patches (D12) |
| K4 | Sweep d = 25, 50, 100 (three `chromep` builds) | darkening rises with d, monotone; the table variant (D3) is chosen from the error here |
| K5 | Target (d), compare with the d = 0 shot | no banding or posterised patches in smooth saturated areas (sky, a coloured wall); no noise amplification in dark areas |
| K6 | 3:2, 16:9, 6:6, 5:4, 21:9, XPAN and JPEG L, M, S, 640 | the effect covers the whole crop; no band or stripe at the crop edge (odd offsets), same patch values at every size; rec-view, playback and the 160 x 120 thumbnail show the effect |
| K7 | Stopwatch busy time, 5 shots each: d = 0 and d = 100, ART 6, same size and aspect | the extra time is recorded; compare with #90 C7 modes 2 / 3 to get instructions per second; go / no-go against D4 |
| K8 | The RAW of K2-K3 | decodes (photo_check); the patch values equal the d = 0 RAW (the RAW never passes the seam) |
| K9 | Bad `ART6.LUT` (once #119 exists: `deepen` 101, a truncated section); no card; card out at start | normal start; the look is rejected whole; no hang; no partial change; the built-in look |
| K10 | 20 shots alternating ART 6 (d = 100) and ART 1 with a vignette; sequential drive | no hang, no stale vignette (map key), no truncated file; sequential stays greyed |
| K11 | Power off with the slot selected, power on | settings kept; no change |
| K12 | Flash v25 back with OK held | updater works; v25 behaves as before |
| K13 | `docs/camera-checklist.md` rows 1-13 on `chrome` | all pass |

## 7. Tests before the camera (what was done here and what remains)

Done in scratch (not in the repo): `chrome4.c` (347 B at -Os), `ref4.py` (table generator and word model), `harness4.c` run in `mn10300-elf-run`: a 64 x 16 image, 512 random words (half derived from RGB, half arbitrary bytes), crop 50 x 10 at an odd offset (x0 = 6, x1 = 56, y0 = 3), d = 73; the whole buffer equals the reference (crop changed, outside untouched); cancel word set returns 2; d = 0 is a no-op. A deliberately flipped expected word gives exit 101, so the test can fail.

To do:
1. **Builder** `build_chrome.py` + pytest `test_build_chrome.py`: op list = pipe ops + the 3.3 ops; every `expect`; table length 3,840, max 89, grey-axis cells 0, dead zone 0, pinned sha256; code size <= 448 B; entry equals `STAB[5]` bytes; no overlap with any `builds/*.json` op, README range or #90 / #98 / #100 range; refusal on another base; `python3 -I tools/make.py builds/e-p1-v26-chrome.json` differs from `pipe` only at the listed ranges; CLI test.
2. **Simulator** (the harness above grown): cases N1-N6 and a d sweep 1..100 (every d against the reference: kills `k` rounding mutants); crop at every aspect's (cw, ch) at 4032 x 3024 scaled down (64..256 wide), odd and even offsets, cw = w, ch = h; luma bytes only move down, chroma only toward 128, grey unchanged; bytes outside the crop untouched; cancel at row 0 and mid-image returns 2 within one row; d = 0 and d = 101 return 0 with the buffer unchanged; registers d2, d3, a2, a3 and sp preserved (call through STAB as PIPE does). **L2 (#97):** run PIPE + stage on the real built b0 with a fake `0x6F1ED8FA`.
3. **Mutation:** a throwaway mutator over `chrome.c` (flip each comparison, change each constant including 15, 4, 8, 128, 256, 50, 100, `~1`, drop each branch) against the simulator tests; `mutmut` over `build_chrome.py` as in `tools/pyproject.toml` (expect >= 95 %). Report the score and every survivor as a missing test or an equivalent mutant. **Known equivalent:** the `x1 > w` clamp (dead for even w, section 3.2); mutants of the dead-zone cells if the table test pins the sha256 are not equivalent (killed).
4. **CRAP**, threshold 30: `chrome()` complexity about 9, simulator coverage 100 % -> about 9; builder functions <= 5. No maintained CRAP tool for asm / C here: derive it from the simulator coverage map and the function's branch count; say so in the report.
5. `python3 -I tools/release_check.py` for the new build; read the written file back through the uncached alias before flashing.

## 8. Regression list

Rows 1-13 of `docs/camera-checklist.md`; #90 C1-C10; Pin Hole stock look and vignette slots (ART 1, 3, 4, 6) with the stage off; ART 2 / ART 5 unchanged; map cache across aspect changes; getter stubs and VH untouched; film name (FL-08); peaking and zebra; aspects (#65); bursts blocked; `tools/photo_check.py` 0 errors on every new file; stock restoration.

## 9. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| Save time too long (compiled about 83 / 44 instr per word, 6.1 M words) | slow shot, busy bar; stage stays off by default (flag clear) | U; K7, D4, D5 |
| Buffer colour space is not full-range BT.601 | table off; grey axis still exact by construction | U; K2, D6 |
| Byte order in the still buffer is Y0 Cb Y1 Cr only by inference | wrong channel scaled: visible colour shift, no corruption | I (F5); #90 C3 checks luma bytes 0 and 2 |
| 0x6F1B9000 table clashes with a computed use of the stock variable at 0xAF1B9F1C | wrong table data | V one reference; table ends at 0x6F1B9EFF; K1 / K10 |
| #29 or #100 use 0x6F33FE00-0x6F33FFBF | corrupted code | D1; builder asserts against the README table |
| Cancel mid-image leaves rows processed | shot discarded as in stock (S6) | I |
| LV does not show the effect | live view and photo differ | by design (#90 L1); document |
| PIPE or #90 flaws | see #90 section 10 | |

Rollback: hold OK at power-on with v25 (or stock) alone in `DCOLYMP`; the stage runs in the still task, not in the updater path (0x6F1BB018, V). Set Picture Mode to a stock entry before flashing other firmware.

## 10. Effort

M. The stage is about 350 B of C (done as a prototype), the builder and simulator rig are copies of #90 / #98; the loader row and PENluts export are small. The cost gate (K7) decides whether a hand-assembled pass is also needed.

## 11. For `docs/specs/README.md` (the coordinator adds these; this spec writes no other file)

Clash index:
- **CHROME stage (#101, AP-04):** stage id 5 of #90's pipeline; no hook of its own. The record is **`{u8 deepen, 0, 0, 0}`** (PENluts export `deepen` 0-100), replacing #90 3.6's `{strength, knee, axis mask}` sketch. `avail` bit 5, `STAB[5]` 0x6F1B2CE4, PX stage-5 pointers (row + 24) 0x6F1B2C18 + 32 s are edited only by `e-p1-v26-chrome` / `chromep`, derived from `e-p1-v26-pipe`.
- **`DEEP` 0x6F1B6D20-0x6F1B6D37 (6 x `{u8 deepen, 0, 0, 0}`, image bytes 0, both aliases):** written by #119 `deepen_h`, #27 `APPLY`, #26; read by the stage. Same gap as #100's `HALR` (0x6F1B6D00-0x6F1B6D1F); 0x6F1B6D38-0x6F1B6EFF stays free.
- **Table `T` 0x6F1B9000-0x6F1B9EFF (3,840 B, read-only image bytes):** 0x6F1B9F1C is a stock variable (one literal reference at 0x6F36C5EB); nobody may take 0x6F1B9F00-0x6F1B9FFF.
- **0x6F33FE00-0x6F33FFBF is taken out of #29's step-8 budget** (after #100's 0x6F33F800-0x6F33FDFF); #29's RAM 0xAF33FFC0-0xAF33FFFF is untouched.
- **The buffer layout of the still is Y0 Cb Y1 Cr; live view is Y0 Y1 Cb Cr.** A stage reads the still buffer only through #90's struct; never reuse peaking / zebra code on it.
- **#100 D11 and #101 D6 are the same question** (colour space and luma range of the buffer): one camera answer (K2 / H6).

Claimed free space (add to the table):

| Range | Spec |
|---|---|
| 0x6F33FE00-0x6F33FFBF (448 B, 347 used: `chrome`; no RAM), 0x6F1B9000-0x6F1B9EFF (3,840 B read-only table `T`), 0x6F1B6D20-0x6F1B6D37 (24 B, `DEEP`, RAM through 0xAF1B6D20); edits to #90's `avail` 0x6F1B2CC2, `STAB[5]` 0x6F1B2CE4 and PX stage-5 pointers 0x6F1B2C18 + 32 s; no hook, element, setting, Fn value or palette entry | #101 Colour Chrome-style deepen (`e-p1-v26-chromep`, `e-p1-v26-chrome`) |
