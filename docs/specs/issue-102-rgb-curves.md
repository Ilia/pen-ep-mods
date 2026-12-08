# Spec: issue #102 (AP-05), exported per-channel R/G/B tone curves as stage 3 (RGBC) of the #90 pipeline; builds `e-p1-v26-rgbhw` (hardware probe), `e-p1-v26-rgbcp` (stage probe) and `e-p1-v26-rgbc`

Issue: https://github.com/Ilia/pen-ep-mods/issues/102 (AP-05, P2, "Apply exported per-channel tone curves", feasibility investigation, implementation conditional on evidence). Date 2026-12-08. Static research: nothing built into the repo, nothing flashed. A prototype of the stage was compiled and run in the simulator in a scratch directory only (section 7).
Labels: **V** read from bytes, code or a cited spec / camera-passed note (address given), **I** inferred, **U** needs a camera measurement or an owner decision. Block-0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Stock = `OLY_E_068_1402_0000_0000.BIN`. Base = **`builds/e-p1-v26-pipe.json`** (#90; never edit it).
Read for this spec: README (pulled 2026-12-08 at 1504fb0) and every spec it names: #84, #86-#92, #97, #98, #100 and the in-progress #101 (untracked file, read), #83 and #119 for free-space and file facts; `research_notes/E-P1 SD loader/picture-params.md`; PENluts `docs/recipe-contract.json`, `docs/SPEC.md` 5.1 / 5.8b, `resources/js/preview/extras.ts`, `profiles/e-p1-sd-loader4.json` (read only); EPM2Mod `experiments/2026-11-14-feasibility/firmware.md` section 5.
Owner rule (2026-12-07): features are built into the firmware, no runtime plugins. This spec adds no loaded code and no new setting.

## 0. Verdict

**Partly feasible. Effort L** (the stage is M; #90, #119 and a #27 / #26 store come first).

- **Hardware route: probably not available.** The stock selector hands the hardware ONE 256-entry curve per call (V). The only table writes into the ISP's LUT area are six, and table A is one shared table (V, section 2). Whether the chip has R / G / B tables that stock never programs is not in the code: one probe build decides (section 6, step X1). Until then assume no.
- **Software route: feasible on stills that take the buffered path**, as stage 3 at #90's seam: YCbCr to RGB, three 256-byte tables, back to YCbCr, per pixel pair. No hook of its own. Not in live view (#90 L1), not on the RAW, not in bursts.
- **The cost decides it.** The compiled stage is about 193 simulator cycles per word, about 8 times the stock vignette at 12 MP (I). It will be slow at JPEG L. #90's canary modes 2 / 3 (C7) give the CPU clock first; a cheaper grey-axis variant (66 cycles per word, exact on greys only) is held in reserve (D3).
- The firmware cannot do the two things a hardware path would give for free: live view feedback and bursts.

## 1. Goal and acceptance (from the issue)

| Id | Criterion (AP-05) | How this spec meets it |
|---|---|---|
| FR1 | Apply independently exported R/G/B curves in supported still stages; keep monotonic constraints and neutral identity | stage 3 on the buffered still; the loader rejects a curve that falls (section 3.4); neutral = no section = flag clear = the stage is never called (byte-identical to `pipe`) |
| FR2 | Native behaviour and stored settings kept when disabled; no new persistent setting | no setting, menu row, element, Fn value or palette entry; tables are RAM filled from the card |
| FR3 | Validate before changing state; unsupported or malformed input = safe fallback | whole-file validation in #119's handler (rule 5); the stage returns 1 on bad dimensions and leaves the buffer as the stock apply left it |
| AT1 | Single-channel and identity fixtures on a chart: directional response, other channels and unsupported slots unaffected; old LUT1 valid | camera steps R2-R5; old files load as before (#119 AT0) |
| AT2 | Negative and fallback | R8; simulator cases N1-N6 |
| AT3 | Regression, COMMON gates | section 9; `tools/photo_check.py` on every new file |
| AT4 | Evidence | camera table records each row; unrun rows stay open |

Prerequisites named in the issue: FL-04 (#15), FL-13 (#19, the single tone curve, stage 2), ST-06 (#7): all closed.
What is exported (V): PENluts property `rgbCurves`, kind `rgbcurve`, "control points [input, output], both 0 to 1, per channel"; default is the line (0,0)-(1,1) for r, g, b. Its preview model: each channel through its own 256-entry table scaled to 0..255 (`extras.ts` lines 79-90). The E-P1 profile says `rgbCurves`: state `off`, reason `firmware`, "Only found for ART 3 and 4 so far" (V, `profiles/e-p1-sd-loader4.json`). `rgbCurves` is not in any file format yet (FORMAT.md publishes no section): section type id and layout are U (#119 D0).

## 2. Facts the design stands on

| # | Fact | Address / source | Label |
|---|---|---|---|
| F1 | Stage-1 selector `0x6F1FA30F` returns **one** pointer (to 256 x u16, 0..1023, never falling) in a0; the three callers store it at c-struct +228: 0x6F1F7E8E, 0x6F1F92B0, 0x6F1F947B. Art-specific tables exist only for **71 (ART 3) and 72 (ART 4)** (and 80 / 81 in live view): 71 -> 0x6F2FAD74 if byte 41 != 0 else 0x6F2FA374; 72 -> 0x6F2FAF74 else 0x6F2FA574. All other codes (including ART 1, 2, 6) take the general chain by byte 34 (2, 3, 4, else), byte 42 and byte 41: 16 more tables at 0x6F2F8374-0x6F2FA174, spacing 0x200. Code 74 / 83 (ART 5) adds a branch to 0x6F1EDE06 | disassembled 0x6F1FA30F-0x6F1FA4C3; table contents read | V |
| F2 | Uploader `0x6F1F47FA`: A = 256 x u16 from the pointer in 0x601F4EE0 to the ISP at **0x9B610000 + 4 i** (one 32-bit cell per entry, upper bits 0); B = from 0x601F4EE4 to **0x9B612800 + 4 i** (B is the per-ISO stage-2 curve 0x601F6898). Each is skipped when the pointer is 0 or unchanged (cache cells 0x60189FE0 / E4). Four small tables follow in 0x6F1F487B: 128-entry pairs at 0x9B611000 and 0x9B611400 (two bytes packed `lo | hi << 7`), 64 entries at 0x9B611800 and 0x9B611C00. One caller: **0x6F1F2CAA** (`call 0x6F1F47FA,[d2,d3],8`, inside a block that writes 0x9B600008 = 32 before and 0x9B600004 = 32 after) | disassembled 0x6F1F47FA-0x6F1F495D, 0x6F1F2C90-0x6F1F2CD0 | V |
| F3 | **No other 32-bit literal in block 0 points into 0x9B610000-0x9B612FFF** (scanned every aligned or unaligned word; the only hits are the six table bases of F2, plus 0x9B614000 at 0x6F1F3736 (a 636-word ROM copy) and 0x9B615000 at 0x6F1F443C). So stock never programs cells such as 0x9B610400-0x9B610FFF. Whether those cells are more LUTs, registers or unused is not in the image | scan this session | V (negative), U (meaning) |
| F4 | TruePic VI (E-PM2) has a true per-channel base gamma: 3 records x 8 variants of 256 x u16, a record of pointers per art code. The E-P1 selector has no such record (F1) | EPM2Mod `firmware.md` section 5 | V (cited), I (E-P1 has one shared table) |
| F5 | Seam, PX table, stage ABI, scratch, cancel, order and budget rules: #90 3.2-3.5 (seam 0x6F56F9F0; PX row 0x6F1B2C00 + 32 s; stage 3 pointer at row + 16; `avail` 0x6F1B2CC2; `STAB[3]` 0x6F1B2CDC; stage ids in execution order 0 CANARY, 1 HALA, 2 LUT3D, **3 RGBC**, 4 WHEEL2, 5 CHROME, 6 GRAIN) | #90 | V (spec) |
| F6 | Still buffer: 0xA1C0D260, uncached, YCbCr 4:2:2, **bytes Y0 Cb Y1 Cr** by the stock apply's byte masks (#101 F5), 2 B/px, stride 2w; 4032 x 3024 for the largest JPEG; JPEG, previews, thumbnail made from it after the seam; RAW (job code 1) never passes. The live-view plane is a different order (Y0 Y1 Cb Cr, camera-verified, NOTES 2026-12-04): never reuse peaking / zebra code | #90 F6, #101 F4-F5 | V code, I order |
| F7 | A slot reaches the seam only on the buffered path: ART 2 and ART 5 always (after #113 patches 0x6F56F89A / 0x6F56FB15), any slot with a vignette record; **ART 1, 3, 4, 6 without a vignette are "direct" and never see the buffer**, so a look with an RGBC section needs #90 R0 (loader sets `enable` = 1 with a flat 64 x 1024 table, about 18 M instr of extra work) | #90 3.2, 3.3 | V |
| F8 | ART 5 is monochrome (job byte 153 = 1, chroma 0 measured): RGB curves on it are meaningless (#90 D14) | #98 F9 | V |
| F9 | Heap `0x6F2001A6` / `0x6F200224`, cache rules (write both aliases, read cached), `0x6F1F74F7` | #90 S4, A1, A5 | V |
| F10 | Prototype (scratch only, repo toolchain `mn10300-elf-gcc -Os -mno-mult-bug`): exact stage **597 B**, grey-axis stage **262 B**. Run in `mn10300-elf-run` against an independent reference: 64 x 32 random image, crop 50 x 20 at odd offset x0 = 6, non-identity R and B tables: whole buffer equal to the reference (outside the crop untouched); cancel word set returns 2; w = 0 returns 1. Cycle cost, 128 x 64 random image (4,096 words), simulator cycles: **exact 193 per word, grey-axis 66 per word**. At 12 MP (6.1 M words): about 1.18 G and 0.40 G cycles against the stock vignette's 130-150 M instr (#90 F16): about **8 times and about 2.8 times**. The simulator's cycle is not an E-P1 cycle; hand assembly should gain 1.5-2 times | scratch `proto/` | V (size, exactness), I (E-P1 time) |
| F11 | Identity tables through the exact stage are **not** bit-identical (4:2:2 chroma average and fixed-point rounding): on 200,000 random in-gamut pixel pairs 48.5 % unchanged, 92 % within 1 level, mean 0.74, tail from clipped colours (max 17). So "neutral" must be "stage not called", never "run with identity tables" | host model of the same integer maths | I |
| F12 | Free space: no unclaimed in-image run of 600 B exists any more (re-scanned against the README table, every spec range and every `builds/*.json` op). The only unclaimed bytes are 0x6F1B6D38-0x6F1B6EFF (456 B, after #100's HALR and #101's DEEP) and the seg A tail gap 0x6F4C8400-0x6F4C8FFF (3,072 B, "not claimed, kept as a gap" in #89 section 4), which exists only if the seg A copy end is raised (#27 D12 / #89 M0: one camera step answers all). 0x6F5CC830-0x6F625200 is scratch RAM, **not** a code home (not image-loaded) | README, #89, #83 2.4 | V |

## 3. Design

### 3.1 The stage

`int rgbc(const pipe_img_t *im, const rgbc_rec_t *rec)`, C ABI of #90 S1 (d0 = img, d1 = rec, result d0: 0 ok, 1 bad dims, 2 cancelled).

```c
typedef struct { u8 mode; u8 r0[3]; u8 t[768]; } rgbc_rec_t;   /* t = R[256] G[256] B[256], u8 in, u8 out */
```
`mode` 0 = exact (this spec); 1 = grey-axis (reserved, D3).

Per call (V prototype, section 7):
1. Return 1 if `w`, `h` is 0 or above 4032 x 3024, or `cw > w` or `ch > h`.
2. Crop in words: `x0 = ((w - cw) / 2) & ~1`, `x1 = (x0 + cw + 1) & ~1`, `y0 = (h - ch) / 2` (same convention as #100 / #101).
3. For each crop row: poll `*im->cancel` once (non-zero: return 2). For each word (Y0 Cb Y1 Cr), with `cb = Cb - 128`, `cr = Cr - 128`: `ro = (1436 cr) >> 10`, `bo = (1815 cb) >> 10`, `go = (352 cb + 731 cr) >> 10` (BT.601 full range, **U**); per pixel `R = TR[clamp(Y + ro)]`, `G = TG[clamp(Y - go)]`, `B = TB[clamp(Y + bo)]`; `Y' = clamp((306 R + 601 G + 117 B + 512) >> 10)`; chroma from the mean of the pair: `Rm = (R0 + R1) >> 1` etc., `Cb' = clamp(128 + ((-173 Rm - 339 Gm + 512 Bm + 512) >> 10))`, `Cr' = clamp(128 + ((512 Rm - 429 Gm - 83 Bm + 512) >> 10))`.
4. No scratch, no heap, no stock call, no RAM state: a leaf. Touches only the crop (#90 S2); uncached loads and stores on the image (A3); tables read through the cached alias.

The stage runs after the whole hardware develop and the stock vignette (#90 S1): the curves act on the final tone-mapped image. PENluts' preview applies `rgbCurves` as a colour extra whose position relative to the tone curve is U (D6).

### 3.2 Record store (RAM, filled at run time)

| What | Where | Size | Notes |
|---|---|---|---|
| `RGBR[s]`, s = 0..5 | **0x6F5CD000 + 0x400 s** (0x6F5CD000-0x6F5CE7FF), RAM only, **no image bytes** | 6 x 1,024 B (772 used) | scratch RAM below #83's pool (0x6F5D0000-0x6F61FFFF, state 0xAF5CF000-0xAF5CF3FF); written by #119 `rgbc_h`, #27 `APPLY`, #26 through both aliases; **RAM-backed is U** (#83 T0 / #90 D4); fallback in D2 |
| PX stage-3 pointer | 0x6F1B2C10 + 32 s | 4 B each | LE32 of the `RGBR[s]` address; the loader fills it, image bytes 0 |

### 3.3 Patch sites (release build `e-p1-v26-rgbc`, base `e-p1-v26-pipe`)

| # | Address | Block-0 offset | Base -> new | Size |
|---|---|---|---|---|
| 1 | 0x6F1B2CC2 (`avail`) | 0x218A2 | `pipe` bytes (`0100`) -> `0900` (bit 3 = RGBC; a merged build ORs bits, D5) | 2 B |
| 2 | 0x6F1B2CDC (`STAB[3]`) | 0x218BC | `00000000` -> `00844c6f` (0x6F4C8400) | 4 B |
| 3 | 0x6F4C8400 `rgbc` | 0x336FE0 | `ff` x 640 -> code (597 B compiled, budget 0x6F4C8400-0x6F4C867F) | 640 B |
| 4 | 0x6F4C8680 `rgbc_grey` (optional, D3) | 0x337260 | `ff` x 320 -> code (262 B compiled, budget to 0x6F4C87BF) | 320 B |
| 5 | version digit | 0x205E0 | previous -> next (owner) | 1 B |

The PX pointers (0x6F1B2C10 + 32 s) stay 0 in the release image: the loader writes them at run time (#90 A7). `expect` of ops 3-4 = `ff` x length (V: 0x6F4C8000-0x6F4C8FFF all 0xFF in stock); ops 1-2 quote the `pipe` base bytes. The builder asserts every `expect`, code size, the STAB bytes equal the entry address, no overlap with any `builds/*.json` op, README range or #90 / #98 / #100 / #101 range, and that `python3 -I tools/make.py` differs from `pipe` only at the listed ranges.

### 3.4 Loader side (with #119, #27, #26)

- #119 `KNOWN[]` row `{type RGBC, max version 1, handler rgbc_h}` (type id U, #119 D0). Payload **768 B = R[256] G[256] B[256] u8** (the buffer is 8 bit; PENluts compiles 256 floats x 255, `extras.ts`). `rgbc_h` rejects the **whole file** if any channel falls (`t[i+1] < t[i]`); copies to `RGBR[slot]` (both aliases); sets PX flags bit 3 and pointer 3; a file with no RGBC section clears the bit (no stale curve from the previous look); if the slot has no vignette it sets the slot record `enable` = 1 with a flat table (#90 R0). About 90 B in `loader7`.
- #27 `APPLY` / #26 do the same stores on every look change and test `busy` (#90 G5).
- ART 2 / ART 5 only after #113; ART 5 is out of scope (F8).
- A file that carries both RGBC (768 B) and #104's 3D LUT (2,187 B) is about 4.0 KB against #119's `maxFile` 4,096: D7.

### 3.5 Hardware probe (decides the cheap route)

`e-p1-v26-rgbhw` (probe only, not a release): hook the uploader entry **0x6F1F47FA** (block-0 0x633DA, 6 B `fca0e04e1f60` = `mov (0x601F4EE0),a0`) with `dc <rel32 PROBE> cb` (jmp + nop). `PROBE` (about 40 B at 0x6F4C87C0, budget 64 B): write 256 test cells to the 1 KB block at an address held as an image immediate (first build 0x9B610400, then 0x9B610800, 0x9B610C00), value held as an image byte (0 = zero table), then the displaced `mov (0x601F4EE0),a0` and `jmp 0x6F1F4800`. If a block is a channel table, a colour cast appears on a grey card. Write access to unknown ISP cells is U; a power cycle restores the camera (I, the tables are re-uploaded on the next pointer change).

## 4. Implementation: builds

| Build | Differs from | Purpose |
|---|---|---|
| `e-p1-v26-rgbhw` | `e-p1-v26-pipe` + sites in 3.5 (and the seg A copy end from #27 D12 / #89 M0) | step X1: is any ISP block a per-channel table? |
| `e-p1-v26-rgbcp` | `pipe` + `avail`, `STAB[3]`, ops 3 and 5, **PX row 5 flags = `0800`** (0x6F1B2CA0, block-0 0x21880) and pointer 3 of row 5 (0x6F1B2CB0, block-0 0x21890) = LE32(0x6F4C8800); record `RGBP` as **image bytes at 0x6F4C8800-0x6F4C8B0F** (784 B, block-0 0x3373E0; `mode` 0 and the three tables of the case under test); ART 6 slot row 5 also needs `enable` = 1 and a flat table (#90 card C) | steps R1-R7 without #119 and without scratch RAM |
| `e-p1-v26-rgbc` | `pipe` + sites 1-5, with #119 and #27 for the record | release candidate |

New specs only: written by `research_notes/E-P1 image pipeline/build_rgbc.py` (pattern of #90 `build_pipe.py`, #100 `build_hala.py`). Never edit another spec. Merging with `hala` and `chrome`: #90 builds share `avail`, `STAB` and the PX rows through one merged op each (D5).

Claimed free space (for the README table; **not** overlapping any claim):

| Range | Use |
|---|---|
| 0x6F4C8400-0x6F4C8B0F (1,808 B: code 0x6F4C8400-0x6F4C87FF; probe record 0x6F4C8800-0x6F4C8B0F, probe build only) | #102; seg A tail, only after the seg A copy end is raised to at least 0x6F4C8B10 (#27 D12 / #89 M0). 0x6F4C8000-0x6F4C83FF stays #83's conditional claim, 0x6F4C8B10-0x6F4C8FFF stays a gap |
| 0x6F5CD000-0x6F5CE7FF (6,144 B, RAM through both aliases, no image bytes) | #102 `RGBR`; RAM-backed U |
| 0x6F1B2CC2 (bit 3), 0x6F1B2CDC, 0x6F1B2C10 + 32 s | #90's tables, edits by #102 (written at run time for the PX pointers) |
| 0x6F1B6D38-0x6F1B6EFF (456 B) | **not claimed.** Fallback home for the grey stage only (262 B), if M0 fails; #99 or #101 may need it |

## 5. Dependencies and merge order

| With | Effect |
|---|---|
| #90 | seam, PX, `busy`, stage ABI, R0; this spec derives from `e-p1-v26-pipe`; RGBC is stage 3 (S8) |
| #119 / #27 / #26 | section type, handler, store and `APPLY` / reload writes (3.4); #119 D0 blocks the release build |
| #100 (halation, stage 1) / #101 (Colour Chrome, stage 5) / #104 (3D LUT, stage 2) | **same seam, same R0 routing, same heap rules, same `avail` word**. Order 1 HALA, 2 LUT3D, 3 RGBC, 5 CHROME, 6 GRAIN. Cost adds: each is a full pass over the crop; the sum with #100 and #101 is the K7 / H7 / R7 timing. A fused single pass over all stages is the later fix (D4). Colour-space and byte-order unknowns (U) are one measurement for all three: #100 D11, #101 D6 and R6 here |
| #98 / #99 (grain) | stage 6 and the ART 5 stub; #99 extends #98's stub; no shared byte with this spec. #99 was being researched in parallel: no overlap found |
| #113 | ART 2 / ART 5 reach the seam only after its patches |
| #25 stage A | independent; its WB and matrix records give the linear per-channel gain cases that need no software stage |
| #83 | scratch RAM below its pool: 0x6F5CD000-0x6F5CE7FF; 2 KB guard to its state at 0xAF5CF000 |
| #84 | the stage is C in a satellite link at 0x6F4C8400; the shared `.text` is full. If #84's link is late, the 597 B C output is the starting listing for hand assembly |
| ST-07 | bursts stay blocked with a look |

## 6. Decide before build

| # | Decision | What decides it |
|---|---|---|
| D1 | Code home: seg A tail 0x6F4C8400 (needs M0). If M0 fails: only the grey stage (262 B) fits the unclaimed 0x6F1B6D38-0x6F1B6EFF; the exact stage (597 B) has no home | M0 camera step (#27 D12, #89); coordinator |
| D2 | Record RAM: scratch 0x6F5CD000 (RAM-backed U) or one persistent heap block (4,632 B, allocated once by the loader; stock heap lifetime U) | #83 T0 / a one-line probe |
| D3 | Exact stage only, or also the grey-axis fallback (`Y' = TY[Y]`, `Cb/Cr += TCb/TCr[(Y0 + Y1) / 2]`, exact on greys and for split toning of neutrals, wrong on saturated colours; 262 B, 66 cycles per word, tables derived by the loader) | R7 timing; owner |
| D4 | Fused pass (all stages in one read and write per word) if the summed stages are too slow | R7 + #100 H7 + #101 K7 |
| D5 | `avail`, `STAB`, PX rows are written by three specs: one merged op per word, merge by bit | builder (`tools/merge_specs.py`); #96 |
| D6 | Order against the tone curve: PENluts applies `rgbCurves` as an extra; the camera stage runs after the whole hardware develop. Fit through PN-18 or document | owner, R5 |
| D7 | `maxFile` 4,096 B: RGBC 768 B + legacy 1,024 B + PLX1 header and directory leaves about 2 KB for #98 / #100 / #101 and #104's 2,187 B does not fit beside it | owner, #119 D3 |
| D8 | Buffer colour space (JFIF full range BT.601 assumed) and the Y0 Cb Y1 Cr order | R6 (same as #100 H6, #101 K2) |
| D9 | Time budget: S7 says one stage <= the vignette; this one is about 8 times in the compiled form | go / no-go after R7, owner |
| D10 | Version digit | owner |

## 7. Tests before the camera

Done in scratch (not in the repo; `proto/` under the research scratch directory): `rgbc.c` (exact and grey stages), a harness in `mn10300-elf-run` (crt0 + `-Os` C, the same rig as `E-P1 screen aids/test/`), a cycle count by bisecting `--watch-cycles-int`.

To do:
1. **Builder** `build_rgbc.py` + pytest `test_build_rgbc.py`: op list = `pipe` ops + 3.3; every `expect`; code size <= 640 B (and <= 320 B for the grey stage); STAB equals the entry; no overlap with any `builds/*.json` op, README range or other spec range; refusal on another base; CLI test; `make.py` differs from `pipe` only at the listed ranges. `python3 -I tools/release_check.py` for the release build.
2. **Reference model** `rgbc_ref.py` (integer, the maths of 3.1): the single source of expected output; a float model of PENluts' per-channel curves compares it (sanity, not a gate; reports the error table of F11).
3. **Simulator** (as F10, grown): N1 identity tables: stage output within the F11 envelope, and the stage not called when the flag is clear (L2 on the real PIPE); N2 one-channel tables (R only, G only, B only) against the reference, byte for byte; N3 crops at 4:3, 3:2, 16:9, 1:1, 5:4, 21:9, XPAN with odd and even offsets and cw = w; N4 `w`, `h`, `cw`, `ch` = 0 or oversize return 1, buffer unchanged; N5 cancel before row 0 and mid-image returns 2 within one row; N6 d2, d3, a2, a3, sp preserved when called through `STAB` as PIPE does; clamps: Y = 0 and 255 with maximal Cb / Cr; loader handler: curves that fall are rejected whole, a missing section clears flag bit 3. **L2 (#97)** runs PIPE + stage on the real built b0 with a fake `0x6F1ED8FA`.
4. **Mutation:** throwaway mutator over `rgbc.c` / the final asm (flip each comparison and branch, change 1436, 1815, 352, 731, 306, 601, 117, 173, 339, 512, 429, 83, 128, 255, 1024, `~1`, `+ 1`, drop each clamp and the cancel poll) against the simulator tests; `mutmut` over `build_rgbc.py` as in `tools/pyproject.toml`. Expect >= 95 %; report the score and every survivor as a missing test or an equivalent mutant (say why).
5. **CRAP**, threshold 30: `rgbc` has about 8 decision points plus 12 clamps (each clamp is two compares: treat as branches unless compiled to a table, then about 9); with simulator coverage 100 % CRAP = complexity; if the clamps are counted and the total passes 30, split the clamp into a helper. Builder functions <= 5. No maintained CRAP tool for C / asm: derive from the coverage map and the branch count, and say so.

## 8. Camera test checklist (owner; Picture Mode to a stock entry, 4:3, shooting mode P before every flash; flash with OK held; one build at a time)

Set up: English, RAW+JPEG, tripod, fixed light, grey card and a colour chart (printed ColorChecker or a flat phone screen with red / green / blue / cyan / magenta / yellow / grey patches). Throwaway script (kept in `research_notes/E-P1 image pipeline/`): mean R, G, B per patch from the JPEG.

| # | Do | Pass if |
|---|---|---|
| X0 | #90 C0-C3 and C7 first (seam works; CPU clock from canary modes 2 / 3) | recorded; go / no-go on time (D9) |
| X1 | `rgbhw` with block 0x9B610400, value 0; then 0x9B610800, 0x9B610C00 (3 builds), grey card, LV and still | **no change**: no per-channel table there (stock route stays software). **A cast, or one channel changes**: the cell is a channel table: record which, and stop: a hardware route (zero CPU cost, live view) is then the plan. A hang or black LV: power cycle, record, stop |
| R0 | Flash `e-p1-v26-rgbcp` (record in image, `mode` 0, identity tables), ART 6 with flat vignette (#90 card C), grey card | starts; photo_check 0 errors; JPEG within the F11 envelope of a `pipe` shot (mean difference <= 1 level on a grey patch) |
| R1 | Same, R table = R + 20 (clamped), G and B identity | grey patch: R up by about 20, G and B within 1 level; chart patches: R of every patch up, G and B not |
| R2 | G only, B only (two builds) | the same for G and for B; the other two channels within 1 level |
| R3 | R falling to 255 - i is **not** a case (the loader rejects it); instead an S-curve on all three channels | shadows darker, highlights brighter, mid grey about unchanged; no banding on a gradient (a gradient card or sky) |
| R4 | Split tone: R +15 and B -15 in shadows (below 64), the reverse above 192 | shadows warm, highlights cool on the grey ramp; mid grey about unchanged |
| R5 | The same look in PENluts' preview | recorded; decides D6 |
| R6 | White patch and black patch, grey card | levels settle full range or 16-235 and the byte order (D8); a wrong order shows as a colour error on the chart |
| R7 | **timing**: stopwatch or 240 fps video of the busy bar for `pipe` (flat vignette), `rgbcp` at JPEG L, M, S and 640, 4:3 and 16:9 | three numbers per size; go / no-go (D9); no hang over 20 shots |
| R8 | 50 single shots alternating ART 6 and ART 1 (vignette), power cycle, card out at start, bad `ART6.LUT` (a falling channel) | no hang, no slowdown trend, built-in look kept, bad file rejected whole |
| R9 | Aspects 4:3, 3:2, 16:9, 1:1, 5:4, 21:9, XPAN; JPEG L, M, S, 640; rec-view and playback thumbnail | the effect on every one, no stripe at the crop edge |
| R10 | RAW of R1-R9 | `photo_check.py` 0 errors; ORF statistics equal with the stage on and off |
| R11 | Flash v25 back with OK held | updater works; v25 as before |
| R12 | `docs/camera-checklist.md` rows 1-13 on the release build | all pass |

## 9. Regression list

Rows 1-13 of `docs/camera-checklist.md`; #90 C1-C10; every slot with the stage off is byte-identical to `pipe` (flag clear); stock vignette on ART 6 and ART 1; ART 2 / ART 5 unchanged; map cache across aspect changes; getter stubs and VH untouched; film name (FL-08); peaking, zebra; Fn menu; aspects (#65); bursts blocked; the old 722 B LUT1 file loads as before (#119 AT0); `tools/photo_check.py` 0 errors on every new file; stock restoration.

## 10. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| Save time too long (about 8 times the vignette, compiled) | slow shot, busy bar; stage off unless a look has the section | U; R7, D3, D4, D9 |
| Colour space or byte order not as assumed | colour error; grey axis exact only if the matrix is right | U / I; R6, D8 |
| Seg A copy end not raised (M0 fails) | no code home for the exact stage | U; D1 |
| Scratch RAM not RAM-backed | tables read back as 0xFF: wild curve | U; D2; R0 uses image bytes, so it still tests the stage |
| Probe writes to unknown ISP cells | black LV, hang, odd image until power cycle | U; X1 one block per build, probe only, never in a release |
| Stage cancelled or bad record | stage returns 1 / 2, buffer as stock left it | by design; N4, N5 |
| Merged builds share `avail` / `STAB` | one stage lost | D5 |
| RAW or ORF changed | corrupt RAW | design: the seam is after the JPEG develop; R10 |

Rollback: hold OK at power-on with v25 (or stock) alone in `DCOLYMP`; the stage is pipeline code, not the updater path (0x6F1BB018, V). Set Picture Mode to a stock entry before flashing other firmware.

## 11. Effort

L overall: stage M (about 600 B of C, a listing exists; hand asm only if R7 asks), probe S, builder and simulator rig copy #90 / #100, loader row about 90 B, plus the dependencies (#90, #119 D0, #27 store, M0).

## 12. For `docs/specs/README.md` (the coordinator adds these; this spec writes no other file)

Clash index:
- **RGBC stage (#102, AP-05):** stage id 3 of #90's pipeline, no hook of its own. `avail` bit 3 (0x6F1B2CC2), `STAB[3]` 0x6F1B2CDC and PX stage-3 pointers (row + 16 = 0x6F1B2C10 + 32 s) are edited only by `e-p1-v26-rgbc` / `rgbcp`, derived from `e-p1-v26-pipe`; with #100 and #101 the three stages share `avail`, `STAB` and the PX rows: one merged op per word.
- **Record `RGBR` 0x6F5CD000-0x6F5CE7FF (6 x 1 KB, RAM only, no image bytes):** written by #119 `rgbc_h`, #27 `APPLY`, #26 through both aliases; read by the stage. Below #83's pool (0x6F5D0000).
- **Stage code 0x6F4C8400-0x6F4C87FF in the seg A tail:** valid only after the seg A copy end is raised (#27 D12 / #89 M0). #83's conditional 1 KB at 0x6F4C8000-0x6F4C83FF is next to it, no overlap.
- **ISP LUT area 0x9B610000-0x9B612FFF:** stock writes only table A (0x9B610000), B (0x9B612800) and four small tables (0x9B611000 / 1400 / 1800 / 1C00). Only the `rgbhw` probe build writes anywhere else, and only through the hook at 0x6F1F47FA; nobody else hooks that entry.
- **Unclaimed after this spec:** 0x6F1B6D38-0x6F1B6EFF (456 B) and 0x6F4C8B10-0x6F4C8FFF (1,264 B, seg A tail, needs M0).

Claimed free space (add to the table):

| Range | Spec |
|---|---|
| 0x6F4C8400-0x6F4C8B0F (1,808 B, seg A tail, needs the seg A copy end raised: `rgbc` 0x6F4C8400, optional `rgbc_grey` 0x6F4C8680, probe 0x6F4C87C0-0x6F4C87FF, probe record 0x6F4C8800-0x6F4C8B0F); RAM 0x6F5CD000-0x6F5CE7FF (6,144 B, `RGBR`, no image bytes); edits to #90's `avail` bit 3, `STAB[3]`, PX stage-3 pointers; probe-only hook 0x6F1F47FA (6 B); no element, setting, Fn value or palette entry | #102 per-channel curves (`e-p1-v26-rgbhw`, `e-p1-v26-rgbcp`, `e-p1-v26-rgbc`) |
