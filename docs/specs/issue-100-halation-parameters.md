# Spec: issue #100 (AP-03), halation from the look file as stage 1 (HALA) of the #90 pipeline; builds `e-p1-v26-halap` (probe) and `e-p1-v26-hala`

Issue: https://github.com/Ilia/pen-ep-mods/issues/100 (AP-03, P2, "Apply exported halation parameters"; feasibility investigation, implementation conditional on evidence). Date 2026-12-08. Static research: nothing built, nothing flashed.
Labels: **V** read from bytes, code or a cited camera-passed note (address given), **I** inferred, **U** needs a camera measurement or an owner decision. Block-0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Stock = `OLY_E_068_1402_0000_0000.BIN`. Base = **`builds/e-p1-v26-pipe.json`** (#90, itself v25 + 6 ops); never edit it.
Read for this spec: README (`git pull` 2026-12-08), TODO, `bodies/e-p1/NOTES.md`, every file in `docs/specs/` (notably README "Cross-spec clashes" and "Claimed free space", #84, #86, #87, #88, #89, #90, #91, #92, #97, #98, #83, #85, #119, #27, #29), `research_notes/E-P1 SD loader/` (`vignette.md`, `buffered-path.md`), PENluts `docs/SPEC.md`, `docs/FORMAT.md` and `docs/recipe-contract.json` (read only). Bytes re-read today from stock block 0 (`build/OLY_E_068_1402_0000_0000/b0.bin`) are marked "V (re-read)".
Owner rule (2026-12-07): features are built into the firmware, no runtime plugins. This spec adds no loaded code and no new setting.

## 0. Verdict

**Feasible, as a CPU stage on the #90 seam, for stills that use a film look. Effort L** (the stage is M; #90, #84 and a #119 file section come first).

- Stock has no halation (no threshold anywhere; the nearest is Soft Focus glow, a plain blur-and-mix). So the stage is new code, not a patch of stock constants (V, section 2).
- It adds **no hook**: it is stage id 1 (HALA) of #90's pipeline (`avail` bit 1, `STAB[1]`, PX flag bit 1).
- It works on a **small grid**, so the cost is one sparse read of the crop plus one add pass, bounded by the stock vignette (section 4.3). The CPU clock is the one number that decides go / no-go (U, step H7).
- Not in scope, by the issue and by #90 L1: live view, the RAW, plain P/A/S/M photos with no look (they never reach the seam), bursts.

## 1. Goal and acceptance (from the issue)

| Id | Criterion (AP-03) | How this spec meets it |
|---|---|---|
| FR1 | Halation parameters for still JPEG highlights; RAW untouched; no live preview | stage on the JPEG buffer after the develop (V, F6 of #90); RAW never passes the seam; no LV stage |
| FR2 | Native behaviour and stored settings kept when disabled; no new persistent setting | `amount` 0 or no record = flag clear = PIPE does not call the stage (bit-identical to `pipe`); records are RAM, image bytes 0; no setting, menu row, element, Fn value, palette entry |
| FR3 | Validate before changing state; bad input = safe fallback | loader handler rejects the whole file on a bad value (#119 rule 5); stage returns 1 on alloc failure or bad dims and leaves the buffer as the stock apply left it |
| AT1 | Bright target: controlled halo at a supported setting; neutral = baseline; no whole-frame tint or buffer corruption; record cost / no-go | camera H3-H7 |
| AT2 | Negative / fallback | H8, simulator cases (section 6) |
| AT3 | Regression: COMMON.md gates, P/A/S/M, ART, menu, playback, capture, power cycle, file decoding | section 8; `tools/photo_check.py` on every file |
| AT4 | Evidence: hashes, inputs, expected vs actual | camera table in section 7 records each row; unrun rows stay open |

Prerequisites named in the issue: FL-04 (#15, LUT1 format), ST-06 (#7, `photo_check.py`), ST-07 (#8, bursts blocked with a look): all closed (#98 spec).
What is exported (V, PENluts `recipe-contract.json`, id `halation`): `[amount, red, from]`, each 0-100, default `[0, 0, 80]`: percent of glow, percent of red, percent of the range above which highlights glow. PENluts model (SPEC.md 5.8, V): "highlights above the threshold, blurred (radius 25), tinted from white to red, added x amount/100". PENluts writes a section only when it is not neutral, so **amount 0 is never in a file** (= baseline). There is no radius field. **#90 section 3.6 sketched `{threshold, radius, strength, r, g, b}`: the real export is `[amount, red, from]`; this spec replaces the sketch.**

## 2. Facts the design stands on

| # | Fact | Address / source | Label |
|---|---|---|---|
| F1 | Seam: the stock vignette apply call, `dd 0adfc7fff048` = `call 0x6F1ED8FA,[d2,d3,a2,a3],72`, a0 = the vignette struct (image at +4 = 0xA1C0D260, w +8, h +10, cw +12, ch +14, stride +16, cancel pointer +20). Next: `0x6F56F9FD` previews `call 0x6F56F682`, then `ret [d2,d3,a2,a3],48`. Same bytes in stock and v25 | 0x6F56F9F0 (block-0 0x3DE5D0); #90 F8 | V (re-read) |
| F2 | Buffer: YCbCr 4:2:2, bytes Y0 Cb Y1 Cr, 2 B/px, uncached, stride 2w, 4032 x 3024 = 24,385,536 B for the biggest JPEG (the size follows the JPEG size). Chroma neutral 0x80: the Grainy expander writes `Y 0x80 Y 0x80` with `or 0x80008000` | 0xA1C0D260; loop 0x6F56FB47-0x6F56FB80, `or d3` at 0x6F56FB4E / 0x6F56FB69 | V (re-read); luma = bytes 0 and 2 by the vignette apply (#90 F6) |
| F3 | Main JPEG, second encode, rec-view, 640x480 preview and 160x120 thumbnail are made from this buffer after the seam, so halation shows in all of them. The RAW (job code 1) is a separate path and never touched | #90 F6 | V code; ORF tags U |
| F4 | Soft Focus recipe: develop 4032x3024 into 0xA1C0D260; shrink to 160 x 120 (dims words 0x6F2F7AC8 = 160, 0x6F2F7ACA = 120, re-read); grow back into 0xA33E4A60 (the vignette-map scratch); blend `0x6F5666E1` with weights 150 and 106 (`mov 150` at 0x6F56F878, `mov 106` at 0x6F56F87E) | 0x6F56F765-0x6F56F88C | V (re-read) |
| F5 | The blend struct builder copies two images, a size, two u16 weights and two flag bytes into the hardware job (`0x6F566747-0x6F5667CE`); with struct +31 = 0 it doubles six job fields and sets job byte 153 = 8. **No threshold, curve or mask input.** What the two weights mean (mix, add, offset) is not in the code (#98 F4) | 0x6F5666E1, 0x6F566747 | V (re-read); semantics U |
| F6 | Heap: `0x6F2001A6(d0 = bytes)` returns a pointer in d0 or 0; sizes above 44,013,280 (0x29F96E0) or a failed pool call log an error through 0x6F1E23E9 and return 0 (`clr d0` at 0x6F200220). `0x6F200224(d0 = ptr, d1 = 0)` frees. Stock Grainy holds 24,385,536 B from it at the same time (so a 0.2 MB request is small) | 0x6F2001A6-0x6F20025E | V (re-read) |
| F7 | CPU cost scale: the stock vignette apply is about 130-150 M instr at 12 MP (about 12 instr per word when the gain is 1024); loads and stores on 0xA... buffers are uncached; no purge entry exists, so a stage never copies rows through cached RAM | #90 F15, F16, A3 | V counts, U time |
| F8 | PX tables (#90): row s at 0x6F1B2C00 + 32 s = `{u16 flags, u16 res, u32 ptr[7]}`; header 0x6F1B2CC0 (`avail` u16 at +2); `STAB` 0x6F1B2CD0 (8 x u32); `busy` 0xAF1B2CC4; stage id 1 = HALA. Stage ABI `int stage(pipe_img_t *img, const void *rec)`, C ABI (d0, d1), result 0 ok / 1 bad / 2 cancelled | `issue-90` 3.2, 3.4 | V (spec) |
| F9 | Free space in the reset-copied range is nearly gone: an interval scan of the stock 0xFF runs against every README row, every spec range and every `builds/*.json` op (2026-12-08) leaves only **0x6F1B6CF1-0x6F1B6EFF (527 B)** and 0x6F1B9000-0x6F1B9FFF (4,096 B, but stock code uses 0xAF1B9F1C at 0x6F36C5EB: not used here). **0x6F5CC830-0x6F625200 is not image-loaded** (the seg-B copy ends at 0x6F5CC82C, #83 2.1): bytes placed there never reach RAM, so it is scratch space only, not a code home | scan 2026-12-08; #83 2.4 | V |
| F10 | No literal reference to 0x6F1B6CF0-0x6F1B6FFF exists in block 0 (the two scan hits at 0x6F362F84 and 0x6F1C5B5F are instruction bytes, disassembled); 0x6F33F800-0x6F33FFFF is 0xFF in stock and no `builds/*.json` op touches it | scan 2026-12-08 | V (re-read) |
| F11 | The camera has no halation-specific hardware; E-P7 / OM-3 mods (Caduceus) do the tinted halation as a CPU pass on a reduced buffer because their blend combiner is diagonal in YCbCr. Same shape as this design | `third_party/EPM2Mod/experiments/2026-11-11-caduceus-review/02-features-portability.md` line 50 | V (cited), I (E-P1 equivalent) |

## 3. Design

### 3.1 Record and mapping

`HALR[s]` = `{u8 amount, u8 red, u8 from, u8 radius}`, s = slot 0..5 (ART 1..6, #90 3.2). Image bytes 0. `radius` is reserved: 0 = default 4 grid cells; a file never sets it (the loader writes 0); the probe sets it by image byte. Read and written to both aliases (#90 A1).

Per shot, once, the stage derives (all fixed point):
- `T = from x 255 / 100`; mask table `M[Y]` (256 B on the stack) = 0 for Y <= T, else `(Y - T) x 255 / (255 - T)`; `from` = 100 gives an all-zero table, the stage returns 0 at once.
- gains Q8: `kY = amount x (1 - 0.701 red/100) x 256/100`, `kCb = -amount x 0.1687 red/100 x 256/100`, `kCr = amount x 0.5 red/100 x 256/100` (red 0 = white glow, red 100 = pure red glow; the add is `(1, 1 - red, 1 - red)` in RGB and the matrix is BT.601 full range, **U: colour space and range of the buffer**).

### 3.2 The stage `hala_stage(img, rec)` (C via #84; section 5 for the asm fallback)

1. Return 0 if `amount == 0` or `from == 100` or the crop is smaller than 32 x 32. Return 1 if `w, h, cw, ch` are 0 or exceed 4032 x 3024.
2. Crop origin `x0 = ((w - cw)/2) & ~1`, `y0 = (h - ch)/2` (word aligned; I, the same convention as the vignette struct). Grid `gw = ceil(cw/16)`, `gh = ceil(ch/16)`, at most 253 x 190.
3. `buf = alloc(2 x gw x gh x 2)` (at most 192,280 B; budget 0x30000). 0 = return 1 and touch nothing.
4. **Reduce:** for each cell, 8 rows (every 2nd) x 4 words (every 2nd) = 32 sample words; per word `M[Y0] + M[Y1]`; cell value = sum (max 32 x 2 x 255 = 16,320, u16). Poll `*cancel` once per cell row; 2 -> free, return 2.
5. **Blur:** two box passes (horizontal, vertical) of radius R on the u16 grid, divisor by a Q16 reciprocal; run twice. Edge cells clamp.
6. **Apply:** for each crop row `y`, build the row of vertically interpolated grid values (gw entries); for each word, step the horizontally interpolated halo `h` (8 words per cell, one add per word); if `h == 0` skip; else `Y0 += (h x kY) >> 16`, `Y1` likewise, `Cb += (h x kCb) >> 16`, `Cr += (h x kCr) >> 16`, each clamped 0..255 (`red = 0` leaves bytes 1 and 3 untouched). Cells whose four corners are 0 are skipped without a read. Poll `*cancel` once per row; 2 -> free, return 2 (the shot is discarded as in stock).
7. Free the buffer on **every** exit path; return 0.

Rules inherited from #90: stages touch only the crop (S2), never 0xA33E4A60 (S4: no map-key call needed), scratch from the stock heap (S4), cancel per row (S6), `busy` is set by PIPE (S1), the stage keeps no pointer after return (A8). Halation runs after the stock vignette (S1) and before stage 6 GRAIN (S8): the grain is not blurred.

### 3.3 Why this shape, and the alternative (hardware)

The Soft Focus recipe (F4) shows a free hardware reduce (4032x3024 to 160x120) and enlarge. A hardware version would do: reduce, CPU threshold + tint on 19,200 pixels, enlarge, hardware blend. It needs (a) the blend to be additive with a signed chroma offset (U, #98 G2 decides), (b) the fixed buffers 0xA4B26260 and 0xA33E4A60 to be free in a non-ART-5 shot (U, #98 U-a) and (c) a threshold the blend cannot apply (F5), so the threshold must still be a CPU pass. **Rejected for v1**: two U blockers; the CPU route has neither. Revisit only if step H7 shows the CPU apply pass is too slow (the apply is then the only full-frame pass; a hardware enlarge + add does not remove it unless the blend is additive).
Rejected: a dense full-frame read for the reduce (6.1 M uncached loads, about a vignette in itself). The 32-samples-per-cell pattern reads 25 % of the words and catches a 4 x 2 pixel highlight (I; D3).

## 4. Implementation: builds `e-p1-v26-hala`, `e-p1-v26-halap`

New specs `builds/e-p1-v26-hala.json` and `builds/e-p1-v26-halap.json`, written by `research_notes/E-P1 halation/build_hala.py` (pattern of `build_sa.py` and #90's `build_pipe.py`): read the `e-p1-v26-pipe` ops, assert every `expect`, replace or append ops, `make.apply`. Starts from `e-p1-v26-pipe`, so the seam hook, PX, STAB and PIPE are #90's bytes. Probe `halap` = release + image bytes of an ART 6 record + PX row 5 flags, as #90's `pipec` does for the canary.

### 4.1 Patch sites

| # | Address | Block-0 offset | Base (`pipe`) -> new | Size |
|---|---|---|---|---|
| 1 | 0x6F1B2CC2 (`avail`) | 0x218A2 | `0100` -> `0300` (bit 1 = HALA; `0100` stays if the canary is dropped, D11 of #90: then `0200`) | 2 B |
| 2 | 0x6F1B2CD4 (`STAB[1]`) | 0x218B4 | `00000000` -> `00f8336f` (0x6F33F800) | 4 B |
| 3 | 0x6F1B2C08 + 32 s, s = 0..5 (PX stage-1 pointer) | 0x217E8 + 32 s | `00000000` -> LE32(0x6F1B6D00 + 4 s) | 6 x 4 B (6 ops or one 164 B op) |
| 4 | 0x6F1B6D00 `HALR` | 0x258E0 | `ff` x 32 -> `00` x 32 (stock 0xFF; V re-read) | 32 B |
| 5 | 0x6F33F800 `hala_stage` | 0x1AE3E0 | `ff` x budget -> code | <= 1,536 B (0x6F33F800-0x6F33FDFF); expected 1.0-1.3 KB |
| 6 | version digit | 0x205E0 | previous digit -> next (owner, D9) | 1 B |
| **probe only** | 0x6F1B2CA0 (PX row 5 flags) | 0x21880 | `0000` -> `0200` | 2 B |
| **probe only** | 0x6F1B6D14 (`HALR[5]`) | 0x258F4 | `00000000` -> `3c 32 50 04` (amount 60, red 50, from 80, radius 4); the sweep builds change these 4 bytes | 4 B |

`expect` of ops 4 and 5 = `ff` x length; ops 1-3 and the probe ops quote the `pipe` base bytes (the builder takes them from `e-p1-v26-pipe`, not from stock). The builder asserts: every `expect`; code <= 1,536 B and ends <= 0x6F33FDFF; no overlap with any other op, any README range or the #90 / #98 ranges; the stage entry equals the STAB bytes; PIPE and the stage disassemble to the listing; result differs from `pipe` only at the listed ranges. **Not built here: the stage bytes come from `sdk/build.py` (#84) or `mn10300-elf-as`.**

### 4.2 Release path (with #119 and #27)

- #119 `KNOWN[]` row `{type HALATION, max version 1, handler hala_h}` (type id U: PENluts FORMAT.md does not publish the section, #119 D0). `hala_h`: `amount, red, from` each 0..100 else reject the **whole file**; writes `HALR[slot] = {amount, red, from, 0}`; sets PX flags bit 1 if amount > 0 else clears it; a file **with no HALATION section writes 0** (no stale halation from the previous look); if the slot has no vignette and flags != 0, sets the slot record `enable = 1` with a flat 64 x 1024 table (#90 R0). About 60 B in `loader7`.
- #27 `APPLY` and #26 reload must do the same stores on every look change and test `busy` (#90 G5).
- ART 2 and ART 5 reach the seam only after #113 patches 0x6F56F89A and 0x6F56FB15 (#90 F9). ART 5 is mono (job byte 153 = 1): a red halo on it is out of scope (#90 D14).
- Until #119 has a layout the probe carries the record as image bytes, one build per value (as #90's `pipec`, #98's `grainp`).

### 4.3 Cost (I, instructions; the clock is U)

| Pass | Work at 4032 x 3024, 4:3 L | Instr | Notes |
|---|---|---|---|
| Reduce | 47,628 cells x 32 samples = 1.52 M uncached loads x about 14 | about 21 M | runs for every shot with the record on |
| Blur | 4 box passes x 47,628 x about 10 | about 2 M | RAM only |
| Apply, typical (20 % of cells lit) | 1.2 M words x about 28 | about 35 M | uncached load + store per word |
| Apply, worst (all cells lit) | 6.1 M words x about 28 | about 171 M | stock vignette: 130-150 M (V) |
| Flat vignette apply (R0, any buffered slot) | 1.52 M map entries x about 12 instr (#90 F16) | about 18 M | paid by every buffered slot, not by this stage |

Smaller JPEG sizes scale with the buffer (#90 S2); a 16:9 or XPAN crop is cheaper.

## 5. Dependencies and merge order

| With | Effect |
|---|---|
| #90 | seam, PX, `busy`, stage ABI; this spec derives from `e-p1-v26-pipe`. HALA is stage 1 (#90 S8). **#90 section 3.6 record sketch is replaced** by section 3.1 here |
| #84 | the stage is C in a **satellite region** (own link at 0x6F33F800, thunks for `0x6F2001A6` / `0x6F200224` as `fw_api.toml` rows `alloc`, `free`); the shared `.text` (0x1E00) is full and is not extended. If #84 is late: write the stage in asm (about 600 B); the algorithm in 3.2 is the contract |
| #119 | `KNOWN[]` row and handler (4.2); `maxFile` 4,096 B has room (3 bytes of payload) |
| #27 / #26 | APPLY / reload write `HALR[slot]` and PX flag bit 1 (4.2) |
| #98 / #99 (AP-01 / AP-02, grain) | **overlap:** same seam, same PX table, same R0 flat-vignette routing, same heap. **No shared byte:** #98 holds 0x6F1B2CF0-0x6F1B2CFB and 0x6F1B2F80-0x6F1B2FFF, this uses 0x6F1B6D00-0x6F1B6D1F and 0x6F33F800-0x6F33FDFF. #98's blend-meaning probe (G2) is not needed here (CPU add). #98 Part 2 (stage 6 GRAIN) runs after halation. When both are in a slot, the look pays the R0 flat vignette once |
| #113 | ART 2 / ART 5 only |
| #29 | **clash (decide D1):** this takes 0x6F33F800-0x6F33FDFF out of #29's step-8 menu-row budget 0x6F33F000-0x6F33FFFF ("not in v1", #29 line 112). #29 v1 code ends 0x6F33EEFF |
| #86, #87, #88, #89, #91, #92 | none: no overlay, key, SD access, menu row, EXIF field or persistent setting (the file read is #119's) |
| #97 (emulator harness) | host tests: simulator for the stage, L2 for the patched seam (section 6) |
| ST-07 | bursts stay blocked with a look |

## 6. Tests before the camera

1. **Reference model** `halation_ref.py` (pure Python, integer, same fixed point as 3.2): the single source of expected output. A second, float model compares it with PENluts' description (threshold, blur radius, tint) on a synthetic image: only a sanity check (max difference reported), not a pass gate.
2. **Simulator** (`mn10300-elf-run`, rig of `E-P1 screen aids/test/`, #84 fakes, small buffers: `w x h` 64..256, the stage reads size from the struct): fake `alloc` (bump allocator with a call counter and a forced-fail mode) and `free`. Cases: amount 0, from 100, crop under 32 px: return 0, buffer byte-identical; amount 60 red 0 from 80 on a black frame with one white 8 x 4 patch: output equals `halation_ref` byte for byte, bytes 1 and 3 unchanged, bytes outside the crop unchanged, halo symmetric about the patch; red 100: Cr up, Cb down, nowhere else; all-white frame: Y clamps at 255, Cb/Cr clamp; crops 4:3, 3:2, 16:9, 1:1, 5:4, 21:9, XPAN with odd `(w - cw)/2`; `w` or `h` 0 or oversize: return 1; alloc fails: return 1 and the buffer is unchanged; **alloc / free counts equal on every path** (0, 1, 2, cancel); cancel word set before the reduce, mid-reduce and mid-apply: return 2 within one cell row / one row and the buffer is a prefix-consistent partial or untouched; d2, d3, a2, a3, sp preserved; a 4032 x 3024 run at a reduced stride proves the grid never exceeds 253 x 190 (no write beyond 0x30000 B).
3. **L2 (#97)** on the real built b0 (`e-p1-v26-halap`): run PIPE with fakes for `0x6F1ED8FA` (returns 0, 1, 2) and the heap; PX row 5 flags 2: the stage at 0x6F33F800 is entered with `d1 = 0x6F1B6D14` and the struct; flags 0 or `avail` bit clear: not entered; the write set of the run is inside the image buffer and the scratch only.
4. **Mutation:** throwaway text mutator over the stage source or asm (flip each compare and branch, change 16, 32, 4, 8, 255, 100, 0x30000, the clamps, the skip test, drop each free) against the simulator tests; `mutmut` over `build_hala.py` as in `tools/pyproject.toml`. Expect >= 95 %; report the score and every survivor as a missing test or an equivalent mutant (say why).
5. **CRAP**, threshold 30: stage complexity about 9 in `apply`, 6 in `reduce`, 5 in `blur`, 7 in the entry, builder functions <= 5; derived from the simulator coverage map (no maintained CRAP tool for asm / C here). A function over 30 is split.
6. Builder tests: pytest `test_build_hala.py`: op list = `pipe` ops + the listed changes; every `expect`; code size assert; no overlap; refusal on another base; CLI. `python3 -I tools/make.py builds/e-p1-v26-halap.json` differs from `pipe` only at the listed ranges. `python3 -I tools/release_check.py` for the release build. Read `HALR` and PX back through the uncached alias before flashing.

## 7. Camera test checklist (owner; Picture Mode to a stock entry, aspect 4:3, shooting mode P before every flash; flash with OK held; one build at a time)

Set up: English, RAW+JPEG, tripod, MF, dark room. Card: `LOOKS/ART6.LUT` with a flat vignette table (#90 card C) so ART 6 takes the buffered path. Target: a small bright lamp, or a white card with a lit pinhole. Throwaway script (kept in `research_notes/E-P1 halation/`): Y / Cb / Cr profile along a line through the lamp and mean of a patch far from it.

| # | Do | Pass if |
|---|---|---|
| H0 | Flash `e-p1-v26-halap` (ART 6 record `amount 0`); MENU > FIRMWARE | new digit; starts |
| H1 | 3 shots of the lamp, ART 6, on `e-p1-v26-pipe` | baseline profile |
| H2 | 3 shots on H0 (amount 0) | equal to H1 within shot noise (neutral); busy time equal |
| H3 | `halap` amount 60, red 0, from 80 | a halo around the lamp, fading over about 64 px (4032 wide); far patch mean Y, Cb, Cr equal to H2 within 1 level; `photo_check` 0 errors |
| H4 | sweeps: red 100; from 50 / 80 / 95; amount 30 / 60 / 100; radius 2 / 4 / 8 | red halo (Cr up, Cb down near the lamp only); halo area shrinks as `from` rises; strength rises with amount; width follows radius. A table of the profile per value is the record |
| H5 | aspects 4:3, 3:2, 16:9, 1:1, 5:4, 21:9, XPAN; JPEG L, M, S, 640 | halo on the lamp each time, no stripe or step at the crop edge, rec-view and playback thumbnail show it |
| H6 | grey card, clipped white card, halation on | Y of the clipped area (255 or about 235) and Cb / Cr near 128 away from lights: settles luma range and colour matrix (U) |
| H7 | **timing**, stopwatch or 240 fps video of the busy bar: v25; `pipe` with the flat vignette; `halap` on (a) a frame with no highlights, (b) the lamp scene, (c) a mostly white frame; also at JPEG S | three numbers per size recorded. Go / no-go line is the owner's (D4); no-go if more than about 10 s extra (watchdog U) |
| H8 | 50 single shots alternating ART 6 and ART 1 (vignette), power cycle, card out at start, bad `ART6.LUT`; with #119: file with amount 101, red 120, from 101 | no hang, no slowdown trend over the 50 shots (a heap leak shows here), built-in look kept; each bad file rejected whole, no halo |
| H9 | RAW of H3-H5: `photo_check.py`; ORF luma mean and std halation on vs off | 0 errors; ORF statistics equal (the RAW never reaches the seam) |
| H10 | Same scene through PENluts' preview of the same look | recorded; decides radius default, gain, `amount` scale (D5) |
| H11 | Flash v25 back with OK held | updater works; v25 behaves as before |
| H12 | `docs/camera-checklist.md` rows 1-13 on the release build | all pass |

## 8. Regression list

Rows 1-13 of `docs/camera-checklist.md`; ART 1-6 and P/A/S/M looks with halation off are bit-identical to `pipe` (flag clear: PIPE never calls the stage); the stock vignette on ART 6 and ART 1; map cache across aspect changes; getter stubs and VH untouched; film name (FL-08); peaking, zebra; Fn menu; aspects (#65: 5:4, 21:9, XPAN); bursts blocked; `photo_check.py` 0 errors on every new file; stock restoration.

## 9. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| CPU slower than assumed | slow save | U; H7 first, canary modes 2 / 3 of #90 predict it |
| Heap alloc fails (error log 0x6F1E23E9 then 0) or a path forgets to free | stage returns 1; a leak shows over many shots | V (F6); H8, simulator count check |
| Luma range or matrix wrong | halo too strong or tinted | U; H6 |
| Sparse sampling misses a point light | uneven halo | I; D3 |
| 0x6F33F800 claimed by #29 later | corrupted code | D1; the builder asserts against the README table |
| A bug in the stage | hang or crash at the first save | simulator + disassembly + L2 before flashing |
| RAW changed | corrupt RAW | design: the seam is after the JPEG develop; H9 |

Rollback: hold OK at power-on with v25 (or stock) alone in `DCOLYMP`; the stage is pipeline code, not the updater path (0x6F1BB018, V). Set Picture Mode to a stock entry before flashing other firmware.

## 10. Decide before build

| # | Decision | What decides it |
|---|---|---|
| D1 | **Code home.** No unclaimed run of 1.5 KB exists (F9). Proposed 0x6F33F800-0x6F33FDFF, carved from #29's "not in v1" menu-row budget. Fallbacks: 0x6F340400-0x6F3407FF (#33, if merged into #32, #33 D2), or raise #84's shared `.text` assert | coordinator + #29 owner |
| D2 | Record location 0x6F1B6D00-0x6F1B6D1F inside the 527 B gap 0x6F1B6CF1-0x6F1B6EFF (after #10 / #41 / #45's ring 0xAF1B6CDF, before #119's buffer 0x6F1B7000) | coordinator |
| D3 | Sampling: 32 samples per 16 x 16 cell (proposed), or dense (6.1 M loads) | H5 / H7 |
| D4 | Go / no-go line for the extra save time | owner after H7 |
| D5 | Gain and scale: `amount` 100 = PENluts model exactly (add = halo x amount/100) or capped; default radius (4 cells = 64 px at 4032 wide), and what preview width PENluts' radius 25 refers to | owner, H10 |
| D6 | Section type id and layout of HALATION in the PLX1 directory | PENluts FORMAT.md (#119 D0) |
| D7 | Scope: halation only on slots with a look (buffered path). A plain P/A/S/M photo would need every still routed through the buffered path | owner |
| D8 | ART 2 (glow) and ART 5 need #113 first | owner / #113 |
| D9 | Version digit | owner |
| D10 | Red halo on ART 5 (mono): out of scope (#90 D14) | owner |
| D11 | Luma range (full or 16-235) and colour matrix | H6 |

## 11. Effort

L overall. The stage is about 1.0-1.3 KB of C (M); the builder, simulator rig and reference model copy #25 / #90 / #98; the work is the verification, the H7 timing and the three dependencies (#90, #84, #119 section).

## 12. For `docs/specs/README.md` (the coordinator adds these; this spec writes no other file)

Clash index:
- **Halation stage (#100, AP-03):** stage id 1 (HALA) of #90's pipeline; no hook of its own. The record is **`[amount, red, from]`** (PENluts export), not #90 3.6's `{threshold, radius, strength, r, g, b}`. `avail` bit 1, `STAB[1]` 0x6F1B2CD4, PX stage-1 pointers (row + 8) are edited only by `e-p1-v26-hala` / `halap`, derived from `e-p1-v26-pipe`.
- **`HALR` 0x6F1B6D00-0x6F1B6D1F (6 x `{u8 amount, u8 red, u8 from, u8 radius}`, image bytes 0, both aliases):** written by #119 `hala_h`, #27 `APPLY`, #26; read by the stage. Gap 0x6F1B6CF1-0x6F1B6EFF otherwise free (527 B).
- **0x6F33F800-0x6F33FDFF is taken out of #29's step-8 menu-row budget (0x6F33F000-0x6F33FFFF, "not in v1").** #29 v1 code ends 0x6F33EEFF.
- **0x6F5CC830-0x6F625200 is not a code home:** the seg-B copy ends at 0x6F5CC82C (#83 2.1), so image bytes there never reach RAM. It is scratch only (#90 D4 "record-body RAM" must not put code or initialised data there).
- **Stage order:** halation (1) before grain (6). Both inherit #90 R0 (a slot with a PX stage takes the buffered path with a flat vignette), so a look with halation and grain pays that flat apply once.

Claimed free space (add to the table):

| Range | Spec |
|---|---|
| 0x6F33F800-0x6F33FDFF (1,536 B budget, about 1.0-1.3 KB used: `hala_stage`; no RAM; heap scratch up to 192,280 B per shot, freed), 0x6F1B6D00-0x6F1B6D1F (32 B, `HALR`, RAM through 0xAF1B6D00); edits to #90's `avail` 0x6F1B2CC2, `STAB[1]` 0x6F1B2CD4 and PX stage-1 pointers 0x6F1B2C08 + 32 s; no hook, element, setting, Fn value or palette entry | #100 halation (`e-p1-v26-halap`, `e-p1-v26-hala`) |
