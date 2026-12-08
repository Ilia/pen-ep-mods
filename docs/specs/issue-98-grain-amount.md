# Spec: issue #98 (AP-01), exported grain amount on the ART 5 grain path; builds `e-p1-v26-grainp` (probe) and `e-p1-v26-grain`

Issue: https://github.com/Ilia/pen-ep-mods/issues/98 (AP-01, P2, "Apply exported film grain parameters"). Date 2026-12-08. Static research: nothing built, nothing flashed.
Labels: **V** read from bytes or code (address given) or from a camera-passed note (cited), **I** inferred, **U** needs a camera measurement. Block-0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Stock = `OLY_E_068_1402_0000_0000.BIN`. Base = `builds/e-p1-v25.json` (193 ops, release 2.5).
Read for this spec: every file in `docs/specs/` (pulled 2026-12-08, repo at 7d0b3a5), notably #90 (the seam, PX table, section 3.6 row AP-01), #119 (card standard, `KNOWN[]`), #25 (L8), #27, #88, #92; `research_notes/E-P1 SD loader/` (`vignette.md`, `buffered-path.md`, `picture-params.md`), `E-P1 art filter live view/pin-hole.md`; PENluts `docs/recipe-contract.json` and `docs/SPEC.md` (read only; they define the exported grain property).
Owner rule (2026-12-07): features are built into the firmware, no runtime plugins. This spec adds no loaded code.

## 0. Verdict

**Partly feasible.**

- **ART 5 (the one slot that already has grain): feasible, effort S to build, M with the camera probe.** Two tiny patches replace the fixed blend weight of the stock Grainy path by a value read from RAM. No record = the stock weight, byte for byte. The one thing that decides the whole feature is what the hardware blend does with that weight (U, camera step G1).
- **Every other slot (grain on a look that has none): not decided, effort L, separate step.** Needs a new GRAIN stage at the #90 seam that replays the hardware recipe of the stock Grainy tail with the image size taken from the buffer. Memory ownership, colour behaviour and time cost are all U. Section 6 lists what to measure; no code or range is claimed for it now.
- **Software noise generator (CPU pass) is rejected:** about 12 million pixels, uncached loads and stores, several times the cost of the stock vignette (#90 F16). Not worth building before the hardware route is measured.

## 1. Goal and acceptance (from the issue)

| Id | Criterion (AP-01) | How this spec meets it |
|---|---|---|
| FR1 | Apply the exported grain amount to a supported film render path; neutral / off keeps the baseline; no camera recipe editing | ART 5 weight patch (section 3); amount 0 / no record = stock; the amount comes from a card file, never from a menu |
| FR2 | Keep native behaviour and stored settings when disabled; no new persistent setting unless necessary | no setting, no menu row, no element, no Fn value, no palette entry; RAM cell only (value comes from the card at start-up) |
| FR3 | Validate before changing state; bad input = safe fallback | the loader handler (`grain_h`, section 4.3) rejects the whole file on a bad value (#119 rule 5); the stub sees only 0..100 |
| AT1 | Uniform and textured target at several amounts: grain variance changes predictably; neutral unchanged; RAW decodes; save latency measured; no-go if unsafe | camera steps G0-G6 (section 8); `tools/photo_check.py`; stopwatch busy time |
| AT2 | Negative and fallback | G7 (bad value, missing section, no card), simulator cases |
| AT3 | Regression | section 9 |
| AT4 | Evidence | camera table in section 8 records each row; failed or unrun rows stay open |

Prerequisites named in the issue: FL-04 (#15, closed: LUT1 format), ST-06 (#7, closed: `photo_check.py`), ST-07 (#8, closed: bursts blocked with a look; ART 5 is blocked in stock too).

What is exported (V, PENluts `docs/recipe-contract.json`, id `grain`): `[amount, size]`, each percent 0-100, default `[0, 30]`. PENluts writes a section only when it is not neutral, so **amount 0 is never in a file**: amount 0 = "no section" = baseline. This spec reads **amount only**. `size` is stored, range-checked and ignored (it belongs to #99, AP-02).

## 2. How stock works (facts to reuse, do not re-derive)

| # | Fact | Address / source | Label |
|---|---|---|---|
| F1 | Grainy still path: `0x6F56FA08` (art code 74 / 83 via dispatcher `0x6F56EB62`, #90 F7). Order: expand texture `call 0x6F56FB20` (0x6F56FA18) and tile / resize it into scratch `0xA33E4A60` `call 0x6F56FB83` (0x6F56FA1E); vignette-style develop calls; **blend** `call 0x6F5666E1` (0x6F56FAC2); copy back `call 0x6F572BE0` (0x6F56FAFE); free the heap temp `call 0x6F200224` (0x6F56FB07); previews `call 0x6F56F682` (0x6F56FB15) | disassembled this session | V |
| F2 | Blend struct on the stack at `sp+4` (a0 = d2 = sp+4 at 0x6F56FAAE): +0 image `0xA1C0D260`, +4 texture scratch `0xA33E4A60`, +8 heap temp, +12 ctx field, +18 / +20 width 4032 / height 3024, copied to +22 / +24 (0x6F56FA6B-0x6F56FA85). **Weights: +26 and +28**, written at `0x6F56FAB0 2c0001` (mov 256,d0), `0x6F56FAB3 f8931e` (movhu d0,(30,sp)), `0x6F56FAB6 f89320` (movhu d0,(32,sp)); `0x6F56FAB9 8010` (mov 16,d0), `0x6F56FABB f89222` (movbu d0,(34,sp), struct +30), `0x6F56FABE 00`, `0x6F56FABF f89223` (struct +31 = 0). Bytes at 0x6F56FAA9-0x6F56FAC2: `ff c0 18 42 0c f1 e8 2c 00 01 f8 93 1e f8 93 20 80 10 f8 92 22 00 f8 92 23 dd 1f 6c ff ff a0` | bytes read from block 0 | V |
| F3 | Blend builder `0x6F5666E1` -> `0x6F566747`: `movhu (26,a1) -> job+80`, `movhu (28,a1) -> job+82` (0x6F56674A-0x6F566757). With struct +31 == 0 (both Grainy and Soft Focus) it rescales several job fields (doubles +74, +76, +82, +108, +120) and sets job byte 153 = 8 (0x6F5666F9-0x6F566733); struct +30 (the "flag 16") is then unused. The job goes to the hardware through `0x6F1ECD84` | disassembled this session | V |
| F4 | **What the weights mean is not in the code.** Soft Focus passes 150 / 106 (stock; v25 218 / 38, #25 L7): sum 256, so a normal mix. Grainy passes 256 / 256: sum 512. The texture has chroma 0x80 (the expander ORs 0x80008000, 0x6F56FB4E / 0x6F56FB69) and ART 5 output has chroma 0 (v23 camera note, NOTES 2026-12-05), so the engine is not a plain `A*wA + B*wB >> 8` (chroma would clip). Candidates: normalised average, or signed offset on B | F3, `NOTES.md` | I; semantics **U** |
| F5 | LV Grainy: `0x6F534C64`; texture built once by `0x6F534D79` (hardware, 640 x 480 or 1280 x 720); each frame the blend struct at `sp+40`: `0x6F534D20 2d0001` (mov 256,d1), weights stored at `0x6F534D2F f89742` (movhu d1,(66,sp)) and `0x6F534D32 f89744` (movhu d1,(68,sp)); `0x6F534D35 8010` (mov 16,d0), call 0x6F534D3E | bytes read from block 0 | V |
| F6 | Texture asset: 2,359,296 B (0x240000, `mov 2359296,d0` at 0x6F56FB32), read by `call 0x6F293250` with d0 = 10 (0x6F56FB40) to `0xA4FA6260`, expanded 4 B -> 8 B (Y 0x80 Y 0x80) to `0xA4B26260` by the loop 0x6F56FB47-0x6F56FB80. **The first 0x240000 B of block 2 of the E068 container (b2.bin, 2,490,304 B) match it:** values 0-63 (6 bit), mean 25.8, std 19.6, no spatial correlation at lag 1-16 (|r| < 0.01, width 1536), row 0 pixels 8-991 = 255. So the grain is **white noise (I: about one texel per pixel after the tiling)**; its look cannot be tuned by the weight, only its strength | scanned this session; link to service 10 is by size and content | I (V for the statistics) |
| F7 | `0x6F56FB83` builds the resize / tile job: source 1536 x 768 (0x6F56FBD1-0x6F56FBED), destination 4032 x 3024 hard-coded (0x6F56FBFE, 0x6F56FC04), a loop of up to 3 job submissions (0x6F56FC10-0x6F56FC4F; I: tiles of the 1536-wide source across 4032). Size of the function about 0x130 B | disassembled this session | V |
| F8 | Scratch: heap temp `w x h x 2` = 24,385,536 B from `0x6F2001A6` (0x6F56FAA5), freed at 0x6F56FB07; `0xA33E4A60` is also the vignette map: Grainy clobbers it, the map key is dropped by `0x6F56F429` (#90 F10) | #90 F10, F11 | V |
| F9 | ART 5 is always mono in stock: job byte 153 = 1 for the Grainy still develop; chroma 0 measured on a v23 camera (PC050680-683) | `buffered-path.md`, NOTES 2026-12-05 | V |
| F10 | Bursts: stock blocks sequential for 69 / 73 / 74; v25 blocks it for every look (burst-block.md) | `burst-block.md` | V |
| F11 | RAW (ORF) never passes the Grainy blend: separate job code 1; the blend runs on the JPEG buffer | #90 F6 | V code, U on the camera (AT1 asks for it) |
| F12 | The ART 5 slot index is 4 (C2S `0x6F1B3980`: 74 -> 4), PX row base = 0x6F1B2C00 + 32 x 4 (#90 3.2) | #90 F4 | V |
| F13 | **Neutral store**: 0x6F1B2CF0-0x6F1B2CFF is `0xFF` in stock (read this session, 16 B); in #90's range 0x6F1B2C00-0x6F1B2FFF it lies between STAB (ends 0x6F1B2CEF) and PIPE (0x6F1B2D00): not assigned by #90. No `builds/*.json` op (63 files, scanned 2026-12-08) overlaps 0x6F1B2CF0-0x6F1B2CFB, 0x6F1B2F80-0x6F1B2FFF, 0x6F56FAB0-0x6F56FABA or 0x6F534D2F-0x6F534D34 | scanned this session | V |

## 3. Design (ART 5 amount, "Part 1")

One byte per slot says how strong the grain is. Two stubs read it and set the blend weight. Everything else is stock.

### 3.1 Data: `GRN`, 12 B at 0x6F1B2CF0 (block-0 offset 0x218D0), RAM

`GRN[s] = { u8 amount, u8 size }` for slot s = 0..5, at `0x6F1B2CF0 + 2 s`. Image bytes **0x00** (neutral). Read and written through the uncached alias `0xAF1B2CF0` (rule A2 of #90; two tasks touch it). Written by the loader handler to both aliases (rule A1). Amount 0 = baseline: ART 5 keeps its stock grain, every other slot has none. 1..100 = percent. The stub only reads slot 4 in Part 1; the table has six rows so that Part 2 (stage 6) reuses it.

### 3.2 Weight mapping

`wB = (amount x 41) >> 4`, so 100 -> 256 (the stock weight), 50 -> 128, 1 -> 2. `wA` stays 256 in the release stub. 41/16 is one build constant (decision D2: 82 gives 100 -> 512 if the owner wants stronger-than-stock). Which of `wA`, `wB` or both must change to give a clean grain-only scale is the G1 measurement (decision D1).

### 3.3 Stubs (assembled and disassembled this session with `build/toolchain/bin/mn10300-elf-as`; the builder recomputes the rel32 jumps)

Release stub, at 0x6F1B2F80, 71 B (`gr_still` 38 B at 0x6F1B2F80, `gr_lv` 33 B at 0x6F1B2FA6; ends 0x6F1B2FC6):

```
gr_still:                      # entered by jmp from 0x6F56FAB0, returns to 0x6F56FABB
  mov 256,d0 ; movhu d0,(30,sp)      # weight A as stock
  movbu (0xAF1B2CF8),d0              # GRN[4].amount (ART 5)
  cmp 0,d0 ; beq S0
  mov 41,d1 ; mulu d1,d0 ; lsr 4,d0  # amount*41>>4
  bra S1
S0: mov 256,d0                       # no record = stock
S1: movhu d0,(32,sp)                 # weight B
  mov 16,d0 ; jmp 0x6F56FABB         # the two instructions the site replaced, then back
gr_lv:                         # entered by jmp from 0x6F534D2F, returns to 0x6F534D35
  movhu d1,(66,sp)                   # weight A = 256 (d1 from 0x6F534D20)
  movbu (0xAF1B2CF8),d0 ; cmp 0,d0 ; beq L0
  mov 41,d1 ; mulu d1,d0 ; lsr 4,d0 ; bra L1
L0: mov 256,d0
L1: movhu d0,(68,sp) ; jmp 0x6F534D35
```

Registers: d0, d1 and mdr are dead at both sites (V: the next use of d0 is `mov 16,d0`; d1 is next written at 0x6F56FACA `mov d2,d1`; in LV d1 is not read after 0x6F534D32, and d0 is overwritten at 0x6F534D35). The stubs are entered by `jmp`, so `sp` is the stock `sp`.

Probe stub (`e-p1-v26-grainp`): same sites, 112 B (ends 0x6F1B2FF0): weight A is read the same way from `GRN[4].size` (0xAF1B2CF9; 0 = 256) so one image byte pair sets (wA, wB). Used only for the sweep G1; removed in the release build.

### 3.4 Where the data comes from (the chain, and who owns each link)

| Link | Owner | State |
|---|---|---|
| PENluts writes a GRAIN section `{u8 amount, u8 size}` into `LOOKS/Lnnnn.LUT` (PLX1 extension) | PENluts `docs/FORMAT.md` | **U: layout not published** (#119 D0) |
| Loader validates and routes the section: one row in `KNOWN[]` `{type GRAIN, max version 1, handler grain_h}` | #119 loader7 | row is added by this issue; #119 itself ships `KNOWN[]` empty |
| `grain_h`: amount 0..100 else reject the whole file (#119 rule 5); `size` 0..100 else reject; writes `GRN[slot]`; **writes 0 for a file with no GRAIN section** (no stale grain from the previous look) | this issue (about 40 B in `loader7`) | I |
| Look change at run time (#27 `APPLY`, #26 reload) rewrites `GRN[slot]` from the picked look, 0 when it has none | #27 / #26 | add one store to `APPLY` (decision D6) |
| ART 5 stubs read `GRN[4].amount` | this issue | section 3.3 |

Until #119 has a layout, the probe and the first release candidate carry the amount as an **image byte** (one build per value), like #90's `pipec`.

## 4. Patch sites (release `e-p1-v26-grain`; the probe differs by the stub bytes and the GRN image bytes)

| # | Address | Block-0 offset | Stock -> new | Size |
|---|---|---|---|---|
| 1 | 0x6F56FAB0 (still weights) | 0x3DE690 | `2c0001f8931ef893208010` (mov 256,d0; movhu d0,(30,sp); movhu d0,(32,sp); mov 16,d0) -> `dc d0 34 c4 ff` (jmp 0x6F1B2F80) + `cb` x 6 | 11 B (5 + 6 nop) |
| 2 | 0x6F534D2F (LV weights) | 0x3A390F | `f89742f89744` (movhu d1,(66,sp); movhu d1,(68,sp)) -> `dc 77 e2 c7 ff cb` (jmp 0x6F1B2FA6) | 6 B (5 + 1 nop) |
| 3 | 0x6F1B2F80 | 0x21B60 | `0xFF` x 71 -> `gr_still` + `gr_lv` (3.3) | 71 B inside a 128 B budget 0x6F1B2F80-0x6F1B2FFF |
| 4 | 0x6F1B2CF0 | 0x218D0 | `0xFF` x 12 -> `0x00` x 12 (neutral GRN) | 12 B |
| 5 | version digit | 0x205E0 | v25 `mov 0x35,d0` -> next digit (owner, D10) | 1 B |

Stock bytes of 1 and 2 were read from the block-0 image this session; `expect` of 3 and 4 is `0xFF` x length (V: all 0xFF in stock, no v25 op overlaps, no `builds/*.json` op overlaps). The probe adds image bytes at 0x6F1B2CF8 / 0x6F1B2CF9 (amount, size = A code). The builder asserts: every `expect`; the instruction boundaries at 0x6F56FAB0 (3 + 3 + 3 + 2 B) and 0x6F534D2F (3 + 3 B); rel32 recomputed from the final stub addresses; stub bytes equal the assembler output; no overlap with any other op or README range.

## 5. Build

New spec `builds/e-p1-v26-grain.json` and `builds/e-p1-v26-grainp.json` (never edit another). Base `builds/e-p1-v25.json`. Builder `research_notes/E-P1 art grain/build_grain.py` (pattern of `E-P1 screen aids/build_sa.py`: read base ops, assert `expect`, append ops, `make.apply`); stub source `grain.s` + `grain_probe.s` assembled with the repo toolchain. Standalone: needs neither #90 nor #119 (the ranges are `0xFF` in v25). In a merged build it sits beside `e-p1-v26-pipe` (same 1,024 B range, section 7 row 1-2) and `e-p1-v26-lutcard`.

## 6. Part 2: grain on the other five slots (not built; go / no-go after G1)

A look in ART 1-4 or 6 (or ART 2) has no grain path. #90 reserves **stage 6 GRAIN** at the seam 0x6F56F9F0 for it (#90 3.4 S8, 3.6). Plan: the stage replays the hardware recipe of F1 inside the seam, **hardware only**:

1. expand the texture (`0x6F56FB20`, no change, size independent), 2. tile / resize it into scratch with the size taken from the `pipe_img_t` (a copy of `0x6F56FB83`, about 0x130 B, with the 4032 / 3024 immediates at 0x6F56FBFE / 0x6F56FC04 replaced by `w`, `h`), 3. heap temp `w x h x 2` (`0x6F2001A6`, null test: D12 of #90), 4. blend `0x6F5666E1` with weights from `GRN[slot]` (same mapping as 3.2), 5. copy back (`0x6F572BE0`), 6. free, 7. `call 0x6F56F429` (drop the vignette map key, #90 S4).

| Open fact | Why it matters | Measure |
|---|---|---|
| U-a Are `0xA4FA6260` (2.36 MB) and `0xA4B26260` (4.7 MB) free in a non-ART-5 shot? | the stage reuses stock's fixed buffers | camera probe: a still in ART 6 with the canary writing a pattern there, then a normal shot and playback; or find the owner of the range statically (not done) |
| U-b Colour slots: does the blend keep chroma? | ART 5 is mono, so chroma 0x80 + 0x80 may be tolerated only there (F4, F9) | G1 grey card in ART 5, then the stage on an ART 6 look: chroma cast on a grey card |
| U-c Cost | stock Grainy shot time unknown; the look then goes through R0 (flat vignette, #90 3.2) too | stopwatch: ART 5 vs ART 6 vs ART 1 with a vignette, same size |
| U-d JPEG sizes below 4032 x 3024 | the buffer follows the JPEG size (#90 S2) | M / S / 640 shots in G9 |
| U-e ART 2 and ART 5 do not reach the seam until #113 patches 0x6F56F89A / 0x6F56FB15 | grain on ART 2 | not in scope; ART 5 already has Part 1 |

Rejected: a CPU noise pass (about 12 M pixels, #90 F16 scale, several times the vignette), and any LV stage (rule L1 of #90: ART 5 LV is the only LV grain and uses Part 1).

Effort of Part 2: L; own spec when G1 and G9 have answers.

## 7. Dependencies and merge

| With | Effect |
|---|---|
| #90 (`e-p1-v26-pipe`) | **Range:** GRN 0x6F1B2CF0-0x6F1B2CFB and stub 0x6F1B2F80-0x6F1B2FFF are inside #90's 1,024 B block. #90's canary (0x6F1B2E00, about 120 B) must stay below 0x6F1B2F80; its gap 0x6F1B2CF0-0x6F1B2CFF must stay free. Both need #90's owner to agree (D5). Stage 6 (Part 2) uses the same `GRN` table and PX row 4 flag bit 6 |
| #119 | `KNOWN[]` row for GRAIN (type id U); handler `grain_h`; **write 0 to `GRN[slot]` for a file without the section** |
| #27 / #26 | `APPLY` / reload must rewrite `GRN[slot]` on every look change and test `busy` (#90 G5) |
| #25 | L8 ("ART 5 grain strength fixed, U") is answered by this spec; D8 of #25 sends the grain field here. #25 L5's ART 5 sharpness stub lives at 0x6F1B2400-0x6F1B24FF: no clash. #25 does not edit 0x6F56FAB0 or 0x6F534D2F |
| #99 (AP-02, grain size) | same sites; size needs a resize of the texture (F6 / F7: white noise, tiled). One stub, two fields: #99 extends `grain_h` / the stub, no second hook |
| #113 (vignette in ART 2 / 5) | patches 0x6F56F89A and 0x6F56FB15, not these sites |
| #116 | ART live-view EV hook 0x6F5631A4: no relation |
| #87 / #88 / #89 / #92 / #86 | none: no key, SD access, menu, setting or overlay (the card read is #119's). No persistent store is written |
| ST-07 | ART 5 bursts stay blocked (F10) |

## 8. Camera test checklist (owner; Picture Mode to a stock entry, shooting mode P before every flash; flash with OK held; one build at a time)

Set up: English, RAW+JPEG, tripod, MF, fixed light. Targets: **(1) a uniform grey card** filling the frame, slightly defocused; **(2) a textured target** (printed text page). Aspect 4:3, JPEG L. Shoot 3 frames per cell. Compare numbers with `tools/photo_check.py` (integrity) and a throwaway script (centre 1000 x 1000 patch: mean Y, std Y, mean Cb / Cr) kept in `research_notes/E-P1 art grain/`.

| # | Do | Pass if |
|---|---|---|
| G0 | On **v25**: ART 5, targets 1 and 2, 3 shots each; record mean / std of Y, Cb, Cr; busy time with a stopwatch; LV video of the grey card | baseline table; chroma ~ 0 (V from v23) |
| G1 | Flash `e-p1-v26-grainp` with amount = 100, A code 0 (equal to stock). ART 5, same targets | numbers equal G0 within shot-to-shot noise (proves the stub is neutral); LV the same |
| G2 | **Sweep wB.** Probe builds with amount = 1, 25, 50, 150, 200 (A code 0): target 1 and 2, 3 shots each | one table: wB (2, 64, 128, 256, 384, 512) vs mean Y, std Y, mean Cb / Cr. **Decision D1:** std(Y) rises with wB and mean Y moves less than 3 levels = linear grain gain, use `wB` alone; mean Y falls as wB rises = normalised mix: change both weights (wA = 512 - wB), re-measure |
| G3 | **Sweep wA** (only if G2 shows a mean shift): amount 100, A code = 25, 50, 150 | tells whether wA compensates the shift |
| G4 | The best probe value in **LV**: phone video at 240 fps, grey card, amounts 1, 50, 100 | grain visibly weaker / equal / equal to stock; one scale for LV and still (U: if not, give LV its own constant) |
| G5 | Busy time: amount 1 vs 100 vs v25 | no difference beyond stopwatch noise (the weight does not change the work) |
| G6 | RAW: `photo_check.py` on every G2 file; compare ORF luma mean / std between amount 1 and 200 | 0 errors; ORF statistics equal across amounts (the RAW never passes the blend) |
| G7 | Out-of-range probe: amount 255 (wB 653) once, at the end | no hang. If the camera hangs, that is the limit: set the loader maximum to 100 (mapping 41) and note it; pull the battery |
| G8 | Flash `e-p1-v26-grain` (release stub, record 0): ART 5 and ART 1-4, 6, P with a film look, one still each | ART 5 as v25; the others unchanged (`std` of the flat patch as v25); `photo_check` 0 errors |
| G9 | Only for Part 2: probes U-a to U-d | answers recorded in the Part 2 spec |
| G10 | Flash v25 back with OK held | updater works; v25 behaves as before |

Release-candidate extras once #119 has the section (the loader build, not this one): `L0005.LUT` with amounts 10 / 50 / 100 in ART 5 gives std(Y) in the ratio the G2 curve predicts (within 15 %); a file with amount 101 or a bad size is rejected whole; a file without the section gives stock grain; change look in the ART 5 slot (#27) and the grain follows it.

## 9. Regression list

Rows 1-13 of `docs/camera-checklist.md`; ART 5 stock look and its black-and-white output; ART 5 live-view speed (same as v25); Soft Focus blend (0x6F56F88C: not touched); the Grainy dispatch and the vignette map cache across an ART 5 shot; bursts blocked; film name (FL-08); peaking and zebra; `photo_check.py` 0 errors on every file; stock restoration.

## 10. Test plan before the camera

1. Builder `build_grain.py` + pytest `test_build_grain.py`: op list = v25 ops + 4 new ops (+ digit); every `expect` asserted; stub bytes equal the assembler output; rel32 recomputed; the instruction-boundary check at both sites; `python3 -I tools/make.py builds/e-p1-v26-grain.json` differs from v25 only at the listed ranges; refusal on another base; CLI test.
2. **Simulator** (`mn10300-elf-run`, rig of `E-P1 screen aids/test/`): load each stub with `sp` pointing at a 128 B frame and `GRN[4]` set to 0, 1, 50, 100, 255. Expected stores: still (30,sp) = 256 always; (32,sp) = 256, 2, 128, 256, 653; d0 = 16 on exit; the jump lands on 0x6F56FABB; LV: (66,sp) = 256 (d1 in), (68,sp) as above; lands on 0x6F534D35; no other memory written; `sp`, d2, d3, a2, a3 unchanged. Probe stub: A code 0 -> 256, 25 -> 64.
3. **Mutation**: throwaway text mutator over `grain.s` and `grain_probe.s` (flip `beq`, change 41, 4, 256, 16, 30, 32, 66, 68, the cell address, drop the `cmp`), run against the simulator test; `mutmut` over `build_grain.py` as in `tools/pyproject.toml` (expect >= 95 %). Report the score and each survivor (missing test or equivalent mutant, with the reason; a stack-offset mutant is killed by the exact store check).
4. **CRAP**, threshold 30: stub complexity 2 per entry, builder functions <= 5; derived from the simulator coverage map (no maintained CRAP tool for asm).
5. `python3 -I tools/release_check.py` for the new build; read GRN back through the uncached alias before flashing.

## 11. Decide before build

| # | Decision | What decides it |
|---|---|---|
| D1 | Weight semantics: wB alone, or both weights with a fixed sum (G2) | camera G2 / G3; nothing else can settle it (F4) |
| D2 | Scale: 100% = stock (41/16) or 100% = twice stock (82/16), or a table | owner after G2: what amount PENluts' model (`b + noise x amount/100 x 50 x ...`, SPEC.md) should map to |
| D3 | Amount 0 = baseline only. ART 5 cannot be switched off by a file (PENluts never writes amount 0). Add a sentinel (e.g. 0xFF = off, wB = 0, +6 B)? | owner |
| D4 | One scale for LV and still, or a separate LV constant | G4 |
| D5 | Ranges inside #90's block: GRN 0x6F1B2CF0-0x6F1B2CFB and stub 0x6F1B2F80-0x6F1B2FFF (the canary must end below 0x6F1B2F80). Alternative if #90 refuses: PX row 4 reserved u16 (0x6F1B2C82) for `{amount, size}` and the stub in `core_cold` of #84 | coordinator / #90 |
| D6 | #27 `APPLY` and #26 write `GRN[slot]` on every look change (or `grain_h` only at start-up) | #27 owner |
| D7 | Section type id and byte layout of GRAIN in the PLX1 directory; whether `size` is carried now | PENluts FORMAT.md (#119 D0) |
| D8 | Part 2 go / no-go | G2, U-a to U-d |
| D9 | Version digit | owner |
| D10 | ART 5 "grain" in colour slots is out of scope (ART 5 stays mono, #25 D14) | owner |

## 12. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| The blend engine misbehaves for a weight other than 256 / 256 (clipped chroma, hang) | colour cast or a hung still task on ART 5 only | U (G2, G7); weights are in the job, no memory is touched |
| Weight changes brightness as well as grain (normalised mix) | ART 5 tone shifts with the amount | U (G2); fix = two-weight rule |
| Stub bug: wrong register or return address | crash at the first ART 5 shot or LV start | simulator + disassembly check; d0 / d1 / mdr dead at both sites (V) |
| Stale `GRN` after a look change | wrong grain | rule: loader and `APPLY` always write the cell |
| #90's block used by another spec | corrupted data | V today (F13), D5 |
| RAW changed | corrupt RAW | design: blend is on the JPEG buffer; G6 |

Rollback: hold OK at power-on with v25 (or stock) alone in `DCOLYMP`; the patches are in the still and LV art paths, not the updater (0x6F1BB018, V). Set Picture Mode to a stock entry before flashing other firmware.

## 13. Effort

Part 1: S to build (two sites, 71 B of asm, a 12 B data cell, builder, simulator test), M with the camera sweep G0-G7. Part 2: L. The loader row and `APPLY` store add about 60 B to #119 / #27.

## 14. For `docs/specs/README.md` (the coordinator adds these; this spec writes no other file)

Clash index:
- **Grain blend weights (#98, AP-01):** the still sites 0x6F56FAB0 (block-0 0x3DE690, 11 B) and the LV site 0x6F534D2F (0x3A390F, 6 B) are written only by #98 (stubs at 0x6F1B2F80 / 0x6F1B2FA6). #99 (grain size) extends the same stub, no second hook. #25 L8 is answered by `issue-98-grain-amount.md`; #25 D8 sends the grain field to #98.
- **`GRN` table 0x6F1B2CF0-0x6F1B2CFB (6 x `{u8 amount, u8 size}`, image bytes 0, read through 0xAF1B2CF0):** inside #90's 0x6F1B2C00-0x6F1B2FFF block, in the gap between STAB (ends 0x6F1B2CEF) and PIPE (0x6F1B2D00). #90 must keep it free; #119 `grain_h` and #27 `APPLY` / #26 write it (0 when the look has no grain section); Part 2 (stage 6) reads it.
- **#98 stub range 0x6F1B2F80-0x6F1B2FFF (128 B, 71 used; probe 112 B)** inside #90's canary region (0x6F1B2E00-0x6F1B2FFF): the canary must stay below 0x6F1B2F80.
- **Grain section is read by the E-P1 loader only for amount** (`size` stored, ignored until #99). The section type id is U (#119 D0).

Claimed free space (add to the table):

| Range | Spec |
|---|---|
| 0x6F1B2CF0-0x6F1B2CFB (12 B, GRN, RAM through 0xAF1B2CF0), 0x6F1B2F80-0x6F1B2FFF (128 B, 71 used; probe 112 B: stubs `gr_still`, `gr_lv`); patch sites 0x6F56FAB0 (11 B) and 0x6F534D2F (6 B); no element, setting, Fn value or palette entry | #98 grain amount (`e-p1-v26-grainp`, `e-p1-v26-grain`) |
