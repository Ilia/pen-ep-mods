# Spec: issue #99 (AP-02), exported grain size on the ART 5 grain path (intensity is #98); build `e-p1-v26-grainsz`

Issue: https://github.com/Ilia/pen-ep-mods/issues/99 (AP-02, P2, "Render exported grain size and intensity"). Date 2026-12-08. Static research: nothing built in the repo, nothing flashed. One throwaway assembler sketch and its simulator test ran in a scratch directory (section 7).
Labels: **V** read from bytes or code (address given) or from a cited spec / camera-passed note, **I** inferred, **U** needs a camera measurement. Block-0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Stock = `OLY_E_068_1402_0000_0000.BIN`. Base = `builds/e-p1-v25.json` (193 ops, release 2.5).
Read for this spec: every file in `docs/specs/` (pulled 2026-12-08, repo at 1504fb0), notably #90 (seam, PX), #98 (grain amount, the sister spec), #100 / #101 (their free-space claims), #119, #25, #27, #84, #91, #92; `research_notes/E-P1 SD loader/` (`vignette.md`, `buffered-path.md`), `E-P1 art filter live view/pin-hole.md`; PENluts `docs/recipe-contract.json`, `docs/SPEC.md` 5.8b and `resources/js/preview/spatial.ts` (read only).
Owner rule (2026-12-07): features are built into the firmware, no runtime plugins. This spec adds no loaded code.

## 0. Verdict

**Partly feasible. Effort M.**

- **Size, ART 5 stills (also TRI-X and any look that uses art code 74 in P/A/S/M): feasible in whole pixels, k x k cells with k = 2 to 18.** The stock grain texture is white noise with one texel per pixel (V, section 2). So grain can only get coarser. One new texture expander (211 B) replaces the stock one at its single call site; the tile job, the blend and every buffer stay as they are.
- **Intensity: #98's weights.** The two controls act on different stages (size on the texture, intensity on the blend weight), so they are independent by construction. Whether the grain amplitude is linear in the weight is #98's open question (G2).
- **Not supported, stated up front:** live view (the LV grain is a linear window with a random offset, not a tile), every slot except ART 5 (no grain path; #98 Part 2), smooth cells (this makes flat squares), PENluts' midtone weighting and signed noise (the hardware blend has two weights only).
- **No-go for none of it; U for cost** (CPU clock unknown) and for the look of square cells.

## 1. Goal and acceptance (from the issue)

| Id | Criterion (AP-02) | How this spec meets it |
|---|---|---|
| FR1 | Apply exported grain size and intensity independently where processing supports them; document quantisation and supported combinations | section 3.2 (17 sizes, 6 percent per step), 3.5 (supported combinations table); size by `gx`, intensity by #98 |
| FR2 | Keep native behaviour and stored settings when disabled; no new persistent setting | amount 0 or no record = the stock function (jump to 0x6F56FB26); no setting, element, text, Fn value or palette entry |
| FR3 | Validate before changing state; safe fallback | size > 100 or k <= 1 = stock path; the loader already rejects a file with size > 100 (#98 `grain_h`); the expander reads one byte pair, writes only its own output buffer |
| AT1 | Flat patch over size / intensity combinations: spatial autocorrelation and variance, default unchanged; repeated capture and file integrity | camera steps S2-S5, host script `grain_stats.py` (section 7) |
| AT2 | Negative and fallback | S9, simulator cases (amount 0, size 101, KTAB corrupted) |
| AT3 | Regression | section 9 |
| AT4 | Evidence | camera table in section 8; failed or unrun rows stay open |

Prerequisites named in the issue: AP-01 (#98) and FL-04 (#15, closed: LUT1). #99 starts from #98's `GRN` table and card handler; it adds one expander and no loader code.

## 2. How stock works (facts to reuse, do not re-derive)

| # | Fact | Address / source | Label |
|---|---|---|---|
| F1 | Grainy still path 0x6F56FA08 (art 74; 83 is the LV code and skips): `call 0x6F56FB20` (expander, at 0x6F56FA18) then `call 0x6F56FB83` (tile job, at 0x6F56FA1E), develop, blend `0x6F5666E1` (weights at 0x6F56FAB0, #98), copy back, previews | disassembled this session; #98 F1 | V |
| F2 | **Expander 0x6F56FB20-0x6F56FB82 (99 B, block-0 0x3DE700).** First instruction `mov 0xA4FA6260,a3` (`fcdf6062faa4`, 6 B), then `mov 0xA4B26260,a2`, `mov 0x80008000,d3`, `mov 2359296,d0 ; mov d0,(4,sp)`, `mov 10,d0 ; clr d1 ; mov a3,a0 ; mov 0,a1 ; call 0x6F293250,[d2,d3],24`, then a `setlb` loop 0x6F56FB47-0x6F56FB7F that turns each source word (4 texels) into two words `texel0 \| texel1 << 16 \| 0x80008000` (Y 0x80 Y 0x80), `ret [d2,d3,a2,a3],24` at 0x6F56FB80. Called with `call ...,[d2,d3,a2,a3],24` from **one** place: no other `cd` / `dd` call and no pointer word to 0x6F56FB20 in block 0 (scanned) | disassembled and scanned this session | V |
| F3 | Frame of a `call f,[d2,d3,a2,a3],24`: locals (0..7,sp), saved a3 at 8, a2 12, d3 16, d2 20, return address 24. The stock expander uses only (4,sp) (service argument). A jumped-to routine may take its own locals with `add -N,sp` and must restore sp before the stock `ret` | measured in the simulator this session | V (simulator) |
| F4 | Service 10 (`0x6F293250`): case 10 at 0x6F2932A6 -> 0x6F29370B; asset table = first 1,024 B of block 2 "ARTFIL" read from flash 0x41500000 (0x6F2931B9, table base +32 in RAM). **Entry 0 = `{size 0x00240000, addr 0x41500400}`**; entries 1.. are 0xFF. The texture is `b2.bin[0x400:0x240400]` (b2.bin = 2,490,304 B; tail 129,984 B all 0xFF). **#98 F6 read b2 from offset 0**: its "row 0 = 255" run is the table's padding, and the range is 0-59, not 0-63 | disassembled and read from `build/OLY_E_068_1402_0000_0000/b2.bin` this session | V |
| F5 | **Texture:** 2,359,296 B = 1536 x 1536 8-bit (1536 and 1488 = 3024 - 1536 are the constants of the tile job, F6). Values 0..59, mean 25.70, std 19.09, 91,910 zeros (3.9 %); autocorrelation at lags 1, 2, 3, 4, 6, 8, 16, 64 in x and y all within +-0.005 (white noise); wrap-around correlation 0.02 / 0.04. **The last 32 bytes (row 1535, columns 1504-1535) are 0xFF**: filler, not noise | computed this session | V |
| F6 | Tile job 0x6F56FB83-0x6F56FCBC: stores 1536, 1536, 1536, 0, 1536, 1536, 768, 768 into the job (0x6F56FBD1-0x6F56FBED), destination frame 4032 x 3024 (0x6F56FBFE, 0x6F56FC04), loop `d2` = 0..2 of `call 0x6F1ECD84` with x offset `d2 x 1536` and width `min(1536, 4032 - offset)` (0x6F56FC10-0x6F56FC4F), then a last job with 1488 rows at row 1536 of the plane, 0xA33E4A60 + 1536 x 8064 B (0x6F56FC57-0x6F56FCB2). Reading: the 1536 x 1536 tile is laid in three stripes and the band is copied down; field meanings are not documented | disassembled this session | V code, I meaning |
| F7 | Buffers: texture raw 0xA4FA6260 (2.36 MB), expanded 0xA4B26260 (4,718,592 B, ends exactly at the raw buffer: 0xA4B26260 + 0x480000 = 0xA4FA6260), grain plane 0xA33E4A60 (24,385,536 B, ends at 0xA4B26260). All uncached (0xA4.. / 0xA3..). The still buffer for art 74 is always 4032 x 3024 and is downscaled to the JPEG size afterwards | disassembled; #90 F6 | V |
| F8 | LV grain: texture = first 1,049,600 B of the same asset, expanded **once** by 0x6F534D79 (cached by 0x6025D504 != 0), a random start offset per frame (xorshift 0x6F534DF4, `mod 128000 x 2`), blend per frame. A linear window of the texture, not a 2-D tile | disassembled | V |
| F9 | **What is exported (PENluts):** `grain: [amount, size]`, each 0-100, default [0, 30] (`docs/recipe-contract.json`). Preview model (`spatial.ts` line 218): `cell = max(1, round(src(0.5 + size / 25)))` where `src(v)` = v per 1000 pixels of the long side; amplitude `amount / 100 x 50 x (0.3 + 2.8 y (1 - y))`, hash noise in cells, the same noise in every channel. At the 4032 px stills buffer: cell = round((0.5 + size / 25) x 4.032) = **2 px (size 0) to 18 px (size 100); size 30 = 7 px**. Stock is 1 px: no exported size reaches it | PENluts files read this session | V |
| F10 | Free space: the reset-copied range is full. #100 / #101 name **0x6F1B6CF1-0x6F1B6EFF (527 B)** as the last gap; #100 takes 0x6F1B6D00-0x6F1B6D1F (`HALR`), #101 takes 0x6F1B6D20-0x6F1B6D37 (`DEEP`); **0x6F1B6D38-0x6F1B6EFF (456 B) stays free**. No 32-bit word in block 0 points into it (the scan hit at 0x6F362F84 is instruction bytes); no `builds/*.json` op overlaps; 0xFF in stock (read this session) | #100 F9 / F10, #101 F10 | V |
| F11 | The sites of #98 (0x6F56FAB0, 0x6F534D2F) and #113's G site (0x6F56FB15, 5 B) do not overlap 0x6F56FB20-0x6F56FB25. No v25 op and no `builds/*.json` op of any pinned v25-based build touches 0x6F56FB20-0x6F56FB82 (v23 builds touch 0x6F56FB15-0x6F56FB19 only) | scanned this session | V |

## 3. Design

### 3.1 Data (all from #98, nothing new)

`GRN[4] = {u8 amount, u8 size}` at 0xAF1B2CF8 / 0xAF1B2CF9 (RAM, image 0, `GRN` = 0x6F1B2CF0 + 2 s, #98 section 3.1). `size` is the exported percent 0-100. #98's loader handler `grain_h` writes it (range 0-100, whole file rejected otherwise; 0 for a file with no GRAIN section) and #98 stores it "ignored until #99". **#99 adds no loader code and no new RAM.** Amount 0 means baseline (stock texture, k = 1).

### 3.2 Size mapping and quantisation

`k = KTAB[size]`, a 101-byte table in the image: `k = (165 size + 2576) >> 10`, equal to `max(1, round((0.5 + size / 25) x 4.032))` for all 101 values (checked). The builder writes the table from the exact formula and asserts both agree.

| k | size | k | size | k | size |
|---|---|---|---|---|---|
| 2 | 0-3 | 8 | 35-40 | 14 | 72-77 |
| 3 | 4-9 | 9 | 41-46 | 15 | 78-83 |
| 4 | 10-15 | 10 | 47-52 | 16 | 84-89 |
| 5 | 16-21 | 11 | 53-58 | 17 | 90-96 |
| 6 | 22-27 | 12 | 59-65 | 18 | 97-100 |
| 7 | 28-34 | 13 | 66-71 | | |

17 sizes, about 6 percent per step. Cell size is in pixels of the 4032 x 3024 buffer; the JPEG is a downscale of that buffer (F7), so the grain stays the same fraction of the picture width at JPEG M, S and 640 (PENluts "per 1000 px of the long side"). 6:6 crops have a 3024 px long side in PENluts: cells there would be 25 % smaller than the table (accepted, D9).

### 3.3 Patch sites (build `e-p1-v26-grainsz`)

| # | Address | Block-0 offset | Stock -> new | Size |
|---|---|---|---|---|
| 1 | 0x6F56FB20 | 0x3DE700 | `fcdf6062faa4` (`mov 0xA4FA6260,a3`) -> `dc 20 72 c4 ff cb` (`jmp 0x6F1B6D40` + nop) | 6 B |
| 2 | 0x6F1B6D40-0x6F1B6E3F | 0x25920 | 0xFF x 256 -> `gx` (section 3.4, 211 B assembled, rest 0xFF) | 256 B budget |
| 3 | 0x6F1B6E40-0x6F1B6EA4 | 0x25A20 | 0xFF x 101 -> `KTAB` (3.2) | 101 B |
| 4 | 0x6F1B2CF0 | 0x218D0 | 0xFF x 12 -> 0x00 x 12 (`GRN`): **the same op as #98's**; identical bytes merge, so it is added only when #98's build is not in the list | 12 B |
| 5 | version digit | 0x205E0 | v25 `mov 0x35,d0` -> next digit (owner, D10) | 1 B |

`expect` of 2 and 3 is 0xFF x length (V: all 0xFF in stock, no v25 op overlaps). The jump target and `rel32` are recomputed by the builder from the final address of `gx` (rel32 = 0x6F1B6D40 - 0x6F56FB20 = `20 72 c4 ff`). The builder asserts: every `expect`; the instruction boundary at 0x6F56FB20 (one 6 B instruction); the three `FW_*` linker symbols resolve to 0x6F293250, 0x6F56FB26, 0x6F56FB80 and the bytes there are `dd..`, the second stock instruction `mov 0xA4B26260,a2` and `df f0 18`; ranges do not overlap any README row or spec range; code <= 256 B; the variant `e-p1-v26-grainsz-sNN` differs from the main build by the `GRN[4].size` image byte only (amount 100).

### 3.4 `gx`: what it does (full listing: appendix A)

Entered by `jmp` after the stock `call` frame (F3). In order:

1. Read `amount` (0xAF1B2CF8) and `size` (0xAF1B2CF9). Amount 0, size > 100, or `k = KTAB[size]` <= 1: `mov 0xA4FA6260,a3 ; jmp 0x6F56FB26`, i.e. the stock function from its second instruction. This is the baseline path and is byte-identical in behaviour to v25 (V by construction).
2. `add -16,sp` for four locals (rows left, rows of this source row left, source row pointer, k).
3. The stock service read (`call 0x6F293250,[d2,d3],24`, d0 = 10, d1 = 0, a0 = 0xA4FA6260, a1 = 0, (4,sp) = 2,359,296).
4. **Filler fix:** copy the 32 texels one row above over the last 32 texels (row 1535, columns 1504-1535, 0xFF in the asset, F5). Without it each 0xFF texel becomes a k x k white block, a dash 32 k px wide at k = 18. In stock the same 32 texels are a 32 px white dash (I; step S1 looks for it).
5. For each of 1536 output rows: write 768 words, each `texel(x) \| texel(x + 1) << 16 \| 0x80008000`, with `texel(x) = raw[(y / k) x 1536 + x / k]`, advancing the source pointer every k pixels with a down-counter (no division) and the source row every k output rows.
6. `add 16,sp ; jmp 0x6F56FB80` (the stock `ret [d2,d3,a2,a3],24`).

The output buffer, its format (Y 0x80 Y 0x80, 2 B/px, stride 3072) and its end (0xA4FA6260) are exactly the stock ones (F7); the tile job and the blend read it unchanged. Registers: d0, d1, a0, a1 scratch; d2, d3, a2, a3 are saved by the site's call frame and restored by the stock `ret`.

Cost (I): about 17 instructions per output word, 1.18 M words = about 20 M instructions plus 2.36 M uncached byte loads (the sketch loads a texel per pixel; keeping it in a register until the pointer advances cuts the loads by k, D11). Stock expander about 15 M instructions with 0.59 M uncached word loads; stock vignette 130-150 M (#90 F16). Time is U (CPU clock). At k >= 2 the unique texels read per shot fall as 1 / k^2.

### 3.5 Supported combinations

| Combination | Result | Label |
|---|---|---|
| ART 5 (code 74) still, amount > 0, size 0-100 | cells k x k, k = 2-18, strength by #98 | I (look), V (data path) |
| ART 5 still, amount 0 | stock (1 px grain, weight 256) | V by construction |
| TRI-X and other looks routed to art 74 in P/A/S/M (route A, #90 F2) | same path, same effect | V (route) |
| Size changes with amount fixed: variance of the cell values equals the texture's (replicating does not change it); after JPEG L the coarser grain survives better, so the measured std can rise slightly with k | independent | I, U (S3) |
| Amount changes with size fixed: strength follows the weight (#98), cell size unchanged | independent | I, U (S4) |
| LV (code 83) | stock LV grain; size not applied | V (no hook) |
| ART 1-4, 6, ART 2 glow | no grain path: unchanged. A look in these slots with a GRAIN section is range-checked and ignored (#98 Part 2 would add stage 6, which calls 0x6F56FB20 and so gets the size for free) | V |
| RAW (ORF) | never passes the blend (#90 F6): unchanged | V code, U camera |
| Bursts | blocked with any look (v25) | V |

## 4. Build

New spec `builds/e-p1-v26-grainsz.json` (never edit another) and sweep variants `builds/e-p1-v26-grainsz-s000.json`, `-s030`, `-s060`, `-s100` (k = 2, 7, 12, 18; amount 100; one image byte differs). Base `builds/e-p1-v25.json`. Builder `research_notes/E-P1 art grain/build_grainsz.py` (pattern of `build_sa.py`), source `gx.S` and a linker-symbol file for `FW_SVC`, `FW_STOCK`, `FW_RET`; assembled with `build/toolchain/bin/mn10300-elf-as`. Standalone (needs neither #90 nor #119). In a merged build with #98 the `GRN` op is shared and #98's weight stubs apply on top. Merge order #98, then #99.

## 5. Dependencies and merge

| With | Effect |
|---|---|
| #98 | Same feature family. #98 owns `GRN`, the weight sites 0x6F56FAB0 / 0x6F534D2F, its stubs 0x6F1B2F80-0x6F1B2FFF and `grain_h`. #99 owns 0x6F56FB20, `gx` and `KTAB`. **No shared byte** except the identical `GRN` op. #98's `size` byte is the one #99 reads. The probe stub of #98 (`grainp`) repurposes `GRN[4].size` as a weight code: never combine `grainp` with `grainsz` |
| #90 | none for ART 5 (no seam use). #98 Part 2 (stage 6) would call 0x6F56FB20 and inherit size. #90's PX row 4 flag bit 6 stays #98's |
| #119 | the GRAIN section type id and layout are U (#119 D0); until then size comes from image bytes (the sweep builds) |
| #27 / #26 | `APPLY` / reload must rewrite `GRN[slot]` on every look change (#98 D6); nothing else |
| #113 / #25 stage B | patch 0x6F56FB15 and 0x6F56F89A; no overlap with 0x6F56FB20 |
| #100 / #101 | their records sit at 0x6F1B6D00-0x6F1B6D37; `gx` starts at 0x6F1B6D40. Their stage code is elsewhere. No shared byte |
| #84 / #86 / #87 / #88 / #89 / #91 / #92 | none: no C image, overlay, key, SD access, menu, EXIF field or setting |

## 6. Decide before build

| # | Decision | What decides it |
|---|---|---|
| D1 | Follow PENluts' size curve (2-18 px; a file with the default size 30 gives 7 px cells, stock 1 px unreachable) or add a sentinel (size 0 = stock 1 px, costs one table entry) | owner |
| D2 | Flat square cells or smoother cells. Options: (a) accept squares; (b) a 2 x 2 box blur of the output rows (about 25 B, +1 uncached load per pixel); (c) hardware resize in the tile job (zero CPU; the job fields at 0x6F56FBD1-0x6F56FBED are not traced; probe build `grainsz-hw`) | camera step S5 |
| D3 | Free range: `gx` 0x6F1B6D40-0x6F1B6E3F, `KTAB` 0x6F1B6E40-0x6F1B6EA4, reserve 0x6F1B6EA5-0x6F1B6EFF (91 B), all inside the 456 B gap #100 / #101 leave. No other range is claimed. **Clash to settle:** #102 (RGB curves) names the same gap 0x6F1B6D38-0x6F1B6EFF as its fallback home for the grey stage (262 B, only if its M0 step fails); with #99 in place only 0x6F1B6EA5-0x6F1B6EFF (91 B) is left, which does not fit it. #103 already lists #99 as holding 0x6F1B6D40 onwards | coordinator |
| D4 | `GRN` op: #98's. If #99 is built alone it carries the identical 12 B op | builder |
| D5 | Intensity unit (what 100 percent amount means) is #98 D2 and needs #98 G2 | #98 |
| D6 | Filler fix: the texel one row above (proposed) or zero | owner (invisible either way) |
| D7 | Cost limit for the expander: proposed busy time <= stock + 0.5 s (**a decision value, not a measurement**) | camera step S7 |
| D8 | LV size: none (F8). If the owner wants it, LV needs its own spec (linear window; the texture is rebuilt only once per power cycle, 0x6025D504) | owner |
| D9 | 6:6 aspect (long side 3024): ignore (proposed) or scale k by 3/4 for aspect code 4 | owner |
| D10 | Version digit | owner |
| D11 | Keep the texel in a register and reload only when the pointer advances (fewer uncached loads) | implement if S7 fails |
| D12 | Stack: `gx` takes 16 B on top of the 24 B frame and the 24 B of the service call, in the still task (stock Grainy takes 308 B a moment later, V) | I; a simulator stack-depth check |
| D13 | Tile repetition at large k: 85 x 85 distinct cells per 1536 px tile at k = 18, repeated 2.6 x 2 times across the frame | camera step S5 |

## 7. Tests before the camera

1. **Builder** `build_grainsz.py` + pytest `test_build_grainsz.py`: op list = v25 ops + the new ones; every `expect`; `gx` bytes equal the assembler output; `KTAB` equals the exact formula and the integer formula for all 101 values; `rel32` recomputed; instruction boundary at 0x6F56FB20; `python3 -I tools/make.py builds/e-p1-v26-grainsz.json` differs from v25 only at the listed ranges; refusal on another base; CLI test. Mutation: `mutmut` as in `tools/pyproject.toml`, expect >= 95 %; report every survivor as a missing test or an equivalent mutant.
2. **Simulator** (`mn10300-elf-run`, rig of `E-P1 screen aids/test/`: `crt0.S` with a sentinel-register runner, `fake.S` with fakes at 0x6F293250 / 0x6F56FB26 / 0x6F56FB80, `harness.c`). **A sketch of this ran in the scratch directory** `.../scratchpad/research/99/asm/` (gx.S, crt0.S, fake.S, harness.c, test.ld, run.sh, mutate.py), with `gx` linked at its final address 0x6F1B6D40 (region length 256 B, so the size budget is enforced by the linker) and `KTAB` at 0x6F1B6E40: 211 B, final rc 77 (success code; a run that crashes or skips a case cannot return it: the harness counts 14 completed cases). Cases: a non-stock case first (a mis-restored stack shows only on a non-stock return); amount 0 -> stock marker, service not called, output untouched, `a3` on entry to the stock function equals 0xA4FA6260; size 101 with `KTAB[101]` = 0xFF as in the image -> stock; corrupted `KTAB[30]` = 1 and = 0 -> stock; `KTAB[100]` = 1 -> stock; `KTAB[30]` forced to 2 -> k = 2 output; sizes 0, 3, 30, 50, 99, 100 with amounts 1, 21, 41, 61, 81, 101 -> every one of the 1536 x 768 output words equals the reference model (appendix B) computed from the raw buffer as left by the run; the 32 filler texels equal the texel one row above; service called once with d0 = 10, d1 = 0, a0 = 0xA4FA6260, a1 = 0 (the caller registers are set to non-zero junk before the call, so a dropped `clr d1` or `mov 0,a1` is seen), size 2,359,296; d2, d3, a2, a3 and sp equal the sentinels; 48 words above the entry sp unchanged; 16 bytes just past the raw buffer unchanged; no byte of the raw buffer changed except the filler.
3. **Mutation of the asm** (throwaway text mutator, `mutate.py`: swap each `bne / beq / bls / bhi`, change each numeric operand by +-1, drop each instruction): see the result at the end of this section.
4. **CRAP**, threshold 30: `gx` has 3 guard branches and 6 loops, complexity about 10 (one routine). With every branch covered by the simulator cases CRAP = 10; the unreachable `bls` (k <= 1) needs the corrupted-KTAB case. Builder functions <= 5. Derived from the simulator coverage map (no maintained CRAP tool for asm).
5. **Host tool** `tools/grain_stats.py` (new, host only, `uv run --with pillow --with numpy`): crop a centre patch of a JPEG, convert to Y, print mean, std and the normalised autocorrelation at lags 1-24 (x and y) and the row-1535 dash test. Fixtures: synthetic flat images with replicated noise of k = 1, 2, 7, 18 (expected r(j) = max(0, 1 - j / k) over a random phase); a bad crop; a grey JPEG. `mutmut` on the tool as for `photo_check.py`.
6. `python3 -I tools/release_check.py` for the build; read `GRN` and `KTAB` back through the uncached alias before flashing.

**120 of 120 killed** (final harness). The first run with the first harness killed 110 of 120; the 10 survivors were all missing checks, none equivalent, and each became a test: `cmp 100` -> 101 (no `KTAB[101]` = 0xFF case: read past the table gives k = 255), `cmp 1` -> 0 (no k = 1 entry), dropped `add -16,sp` (undetected when it ran after stock cases: a non-stock case now runs first and a case counter is required), dropped `clr d1`, dropped `mov 0,a1` and `mov 0,a1` -> 1 (the fake service did not look at d1 / a1, caller registers were zero), filler count 32 -> 33 (no sentinel past the raw buffer), the three mutants of the stock-path `mov 0xA4FA6260,a3` (the stock stub did not record `a3`). Surviving mutants now: none. Cost: the mutator drops or changes 120 single instructions and operands (branch swaps, constants +-1, dropped instructions) and takes about 15 minutes on 8 threads. **Not covered by it:** the builder, the hook bytes and the real CPU timing (U).

**CRAP:** `gx` is one routine with 9 conditional branches (complexity 10). Every branch-swap mutant is killed, so both directions of every branch are exercised by the simulator cases; coverage is taken as 100 percent of instructions and branches, CRAP = 10 (threshold 30). Derived from the mutation result, not from a coverage tool (none exists for this simulator). The builder functions are still to be written and measured with `pytest --cov` and `mutmut`.

## 8. Camera test checklist (owner; Picture Mode to a stock entry, mode P before every flash; flash with OK held; one build at a time)

Set up: English, RAW+JPEG, tripod, MF, fixed light, a uniform grey card filling the frame slightly defocused (target 1) and a printed text page (target 2); 4:3, JPEG L. Shoot 3 frames per cell. Cards: no `LOOKS/` (sizes come from the build's image bytes). Analysis: `tools/grain_stats.py` on a 1000 x 1000 centre patch; `tools/photo_check.py` on every file.

| # | Do | Pass if |
|---|---|---|
| S0 | Flash `e-p1-v26-grainsz-s030`; MENU > FIRMWARE | BODY shows the new digit; camera starts |
| S1 | **On v25 first:** ART 5, target 1, 3 shots; also stopwatch busy time (3 shots), and look at a 100 % crop of row 1535 at x 1504-1535 and 3040-3071 | baseline table of mean / std of Y and autocorrelation lags 1-24 (the texture itself has none, F5; JPEG may add some); records whether the 32 px dash is visible |
| S2 | `grainsz-s030` (k = 7), target 1 | autocorrelation falls from lag 1 to about 0 at lag 7-8 (box model r(j) = 1 - j / 7, within 0.15); no white dash |
| S3 | Sweep `grainsz-s000`, `-s030`, `-s060`, `-s100` (k = 2, 7, 12, 18), amount 100 | correlation length grows with k (the lag where r < 0.2 is within +-1 of k); std(Y) between sizes within 25 % (JPEG L may raise it with k); no hang |
| S4 | Independence: with #98 built, size 30 and amounts 25 / 50 / 100 | std(Y) follows the #98 G2 curve; the correlation length does not move by more than 1 px |
| S5 | Target 2, all four sizes, 100 % view and print-size view | no banding, no visible repeat at x = 1536 or 3072 (D13), no dash. Decide D2 (squares acceptable or not) |
| S6 | JPEG M, S, 640; aspects 3:2, 16:9, 6:6 | grain size relative to the picture width stays the same (correlation length in pixels scales with width / 4032); no hang |
| S7 | Busy time, stopwatch, 5 shots each: v25 / k = 2 / k = 18 | extra time <= 0.5 s (D7 decision value). If more, D11 |
| S8 | RAW of S2-S6 | `photo_check` 0 errors; ORF luma mean / std equal across sizes |
| S9 | Amount 0 build (`GRN` 0 0) and size-101 build | ART 5 equals S1 numbers (stock path); LV the same as v25; bursts still blocked |
| S10 | TRI-X in P, A, S, M (film look using art 74) and ART 1-4, 6 | TRI-X shows the size; the others as v25 (std of the flat patch within shot noise) |
| S11 | `docs/camera-checklist.md` rows 1-13 on the build | all pass |
| S12 | Flash v25 back with OK held | updater works; v25 behaves as before |

## 9. Regression list

Rows 1-13 of `docs/camera-checklist.md`; ART 5 stock look and its black and white output; ART 5 LV speed; Soft Focus (blend 0x6F56F88C untouched); the Grainy dispatch and the vignette map cache across an ART 5 shot (the plane at 0xA33E4A60 is rewritten as in stock); bursts blocked; film name (FL-08); peaking and zebra; Fn menu; aspects; `tools/photo_check.py` 0 errors on every file; stock restoration.

## 10. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| CPU cost of the expander | slower ART 5 save | U (S7); D11 |
| Squares look blocky; large cells repeat | image quality | I; U (S5, D2, D13) |
| Blend law unknown: grain strength may depend on the texel mean (25.7) differently than PENluts assumes | std(Y) not constant across k, tone shift | U (#98 G2, S3) |
| A stack overflow in the still task | crash at the first ART 5 shot | I (D12) |
| Another spec writes 0x6F1B6D40-0x6F1B6EFF | corrupted code | V today (F10) |
| 0xFF filler is not what the stock path shows (the dash is invisible or absent) | none; the fix is harmless | I |
| RAW changed | corrupt RAW | design: the expander feeds the JPEG blend only; S8 |

Rollback: hold OK at power-on with v25 (or stock) alone in `DCOLYMP`; the hook is in the still art path, not the updater (0x6F1BB018, V). Set Picture Mode to a stock entry before flashing other firmware (README).

## 11. Effort

M. About 210 B of asm and a 101 B table, one 6 B hook, a builder that copies #98's, a simulator rig that exists in sketch form, one new host script, and a camera sweep of four builds plus the #98 weight sweep.

## 12. For `docs/specs/README.md` (the coordinator adds these; this spec writes no other file)

Clash index:
- **Grain texture expander 0x6F56FB20 (block-0 0x3DE700, 6 B `fcdf6062faa4` -> `dc 20 72 c4 ff cb`):** written only by #99 (`jmp 0x6F1B6D40`); the single caller is 0x6F56FA18. Any later stage that replays the stock Grainy recipe (#98 Part 2, stage 6) calls 0x6F56FB20 and inherits the size. Nobody else patches inside 0x6F56FB20-0x6F56FB82.
- **`GRN[s].size` is read by #99** (percent 0-100 -> k = 2-18 by `KTAB`); #98's probe stub repurposes the byte: `grainp` and `grainsz` must never be combined.
- **Texture facts (V, correcting #98 F6):** the asset is `b2.bin[0x400:0x240400]`, 1536 x 1536, values 0-59, white noise; the first 0x400 bytes of block 2 are the asset table; the last 32 texels are 0xFF filler.
- **PENluts export grain size = cells of 2-18 px at 4032 px long side** (default 30 = 7 px); stock 1 px is not reachable by any exported size (D1).
- **`gx` 0x6F1B6D40-0x6F1B6E3F, `KTAB` 0x6F1B6E40-0x6F1B6EA4, reserve to 0x6F1B6EFF** are taken from the gap 0x6F1B6D38-0x6F1B6EFF that #100 / #101 left free.

Claimed free space (add to the table):

| Range | Spec |
|---|---|
| 0x6F1B6D40-0x6F1B6E3F (256 B, 211 used: `gx`), 0x6F1B6E40-0x6F1B6EA4 (101 B, `KTAB`), reserve 0x6F1B6EA5-0x6F1B6EFF (91 B); hook 0x6F56FB20 (6 B); no RAM (reads #98's `GRN`); no element, setting, Fn value or palette entry | #99 grain size (`e-p1-v26-grainsz`, `-s000/-s030/-s060/-s100`) |

## Appendix A. `gx` listing (assembled with `mn10300-elf-as`, 211 B; simulator-tested in scratch, section 7)

```
/* Linker symbols (stock addresses): FW_SVC 0x6F293250, FW_STOCK 0x6F56FB26, FW_RET 0x6F56FB80. */
	.set	GRN_AMT,  0xAF1B2CF8
	.set	GRN_SIZE, 0xAF1B2CF9
	.set	KTAB,     0x6F1B6E40
	.set	RAW,      0xA4FA6260
	.set	OUT,      0xA4B26260
gx:
	movbu	(GRN_AMT),d0 ; cmp 0,d0 ; beq stock
	movbu	(GRN_SIZE),d0 ; cmp 100,d0 ; bhi stock
	mov	KTAB,a0 ; movbu (d0,a0),d3 ; cmp 1,d3 ; bls stock       /* d3 = k */
	add	-16,sp ; mov d3,(16,sp)                                 /* locals: (4) rows left, (8) rows of this source row left, (12) source row, (16) k */
	mov	2359296,d0 ; mov d0,(4,sp) ; mov 10,d0 ; clr d1 ; mov RAW,a0 ; mov 0,a1
	call	FW_SVC,[d2,d3],24                                       /* the stock read */
	mov	RAW+2359264-1536,a0 ; mov RAW+2359264,a1 ; mov 32,d0    /* filler fix */
fill:	movbu (a0),d1 ; movbu d1,(a1) ; add 1,a0 ; add 1,a1 ; add -1,d0 ; bne fill
	mov	1536,d0 ; mov d0,(4,sp) ; mov (16,sp),d0 ; mov d0,(8,sp)
	mov	RAW,d0 ; mov d0,(12,sp) ; mov OUT,a2
row:	mov	(12,sp),a0 ; mov (16,sp),d3 ; mov 768,d2
word:	movbu (a0),d0 ; add -1,d3 ; bne n1 ; add 1,a0 ; mov (16,sp),d3
n1:	movbu (a0),d1 ; add -1,d3 ; bne n2 ; add 1,a0 ; mov (16,sp),d3
n2:	asl 16,d1 ; or d1,d0 ; or 0x80008000,d0 ; mov d0,(a2) ; add 4,a2 ; add -1,d2 ; bne word
	mov	(8,sp),d0 ; add -1,d0 ; bne same
	mov	(12,sp),d1 ; add 1536,d1 ; mov d1,(12,sp) ; mov (16,sp),d0     /* next source row */
same:	mov	d0,(8,sp) ; mov (4,sp),d0 ; add -1,d0 ; mov d0,(4,sp) ; bne row
	add	16,sp ; jmp FW_RET
stock:	mov	-1527094688,a3 ; jmp FW_STOCK                           /* the replaced instruction, then stock from its second instruction */
```
One instruction per line in the real source; the three `jmp / call` targets are linker symbols (a `.set` constant would assemble a wrong relative displacement).

## Appendix B. Reference model for the tests

`out_word(x, y)` for even x = `0x80008000 | t(x, y) | t(x + 1, y) << 16`, `t(x, y) = raw[(y // k) * 1536 + x // k]` with `raw` the 1536 x 1536 buffer after the service read **and the filler fix** (`raw[2359264 + i] = raw[2359264 + i - 1536]`, i = 0..31), `k = KTAB[size]`. Autocorrelation of replicated white noise over a random grid phase: `r(j) = max(0, 1 - j / k)` (before JPEG).
