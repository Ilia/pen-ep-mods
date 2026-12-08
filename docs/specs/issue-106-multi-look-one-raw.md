# Spec: issue #106 (AP-09), several JPEG looks from one exposure / one RAW; recommended as "set mode" of #107's frame-loop hook; builds `e-p1-v26-lset-probe` (stage P), `e-p1-v26-lset` (stage 1)

Issue: https://github.com/Ilia/pen-ep-mods/issues/106 (AP-09, P3, "Feasibility investigation; implementation conditional on evidence"; prerequisites AP-08 = #105, ST-06 = #7). Date 2026-12-09. Static research: nothing built, nothing flashed, no repo file written except this one.
Labels: **V** read from the bytes / disassembly (address given) or a cited camera-passed note, **I** inferred, **U** needs a camera measurement. Block-0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Stock = `OLY_E_068_1402_0000_0000.BIN`. Base = `builds/e-p1-v25.json` (193 ops, release 2.5).
Read for this spec: the issue; `README.md`, `TODO.md`, `bodies/e-p1/NOTES.md`; every file in `docs/specs/` (pulled 2026-12-09 at cb48e04) incl. the README clash index and claim table, notably #105, #107 (the mechanism this spec extends), #90, #25, #27, #111-#113, #114, #119, #89, #92, #118, #66, #71; `research_notes/E-P1 SD loader/` (`buffered-path.md`, `vignette.md`), `E-P1 performance/README.md`. Disassembly: the repo's `build/OLY_E_068_1402_0000_0000/b0.bin` through `mn10300-elf-objdump -m am33-2` (scratch in `scratchpad/research/106/`).
Owner rule (2026-12-07): features are built into the firmware. This spec adds no loaded code and no runtime plugin.

## 0. Verdict

**Feasible, but not as a separate feature: merge into #107 as its "set mode" (effort S on top of #107). Do not claim a second hook. Build order: #107 stage P and camera test E0/E1 first, then this. The after-capture form (b) comes almost free from the same hook, if camera test G4 passes; a separate RAW-edit looper (E-PM2 style, route R) is not recommended (effort L, GUI not traced).**

- **V (new):** the **RAW DATA EDIT job goes through the same frame loop as a capture.** The REC task handler 0x6F574EF7 handles message 0x1001 (capture, posted by command 134, `a0 == 2`) and 0x1003 (RAW edit, posted by command 130) in its default branch, then forwards the message block to the frame-loop task through queue 0x23228C7C (`mov 589466748,d0` at 0x6F574E75, `call 0x6F56DD17`); the frame loop 0x6F571A70 reads that queue (0x6F571A86, `call 0x6F56DC6C`) and its init 0x6F570A9A tests the message type at msg+80 against 4097 **and** 4099 (0x6F570AE3, 0x6F570AED). So #107's hook at 0x6F570B85 sees edit frames too.
- **V (new):** stock RAW DATA EDIT never brackets. The edit's context builder 0x6F55305E (one caller, 0x6F552897) **zeroes** the bracket fields (ctx+28240 = 0, +28242 = 0, +28252 = 1 at 0x6F5532F0-0x6F5532FA), so the frame count is 1 (init 0x6F570AF7-0x6F570B3D). The capture twin reads them from the settings (0x6F21821B-0x6F218285). An override of the last-frame index F[6] in the hook (section 3.2) is therefore the only thing needed to develop N times in the edit path.
- **V (new, resolves #107 F11):** the **buffered post-pass runs once per message, not once per frame.** Dispatcher 0x6F56EB62 has one caller (0x6F575334, inside 0x6F5752CD, called from the REC handler at 0x6F574F5E, before the message is forwarded). It is guarded by ctx[28192] bit 0x100 (test at 0x6F56EB6B-0x6F56EB72, set at 0x6F56EBA5-0x6F56EBA9). The frame loop only picks, per frame, between "encode the buffer" (art code 69 / 73 / 74 / 78 / 82 / 83: call 0x6F56EBAF at 0x6F572152) and the direct develop (0x6F572495 at 0x6F57217B) by reading ctx[28216] (0x6F57212A-0x6F572144). **So a frame whose code is a buffered look re-encodes whatever the one post-pass left in 0xA1C0D260, or an empty buffer.** Stage 1 therefore allows direct-path codes only (70 / 71 / 72 = ART 1 / 3 / 4 without a vignette) plus the current look in frame 0; this is a requirement, not only a precaution.
- **V:** the hook thunk, the site, the 256 B of 0x6F333700 and the per-frame writer `film_step` belong to #107. This spec adds **one more run (0x6F333200-0x6F33327F, 128 B)** for `film_set` and a few bytes in #107's thunk, and no hook of its own.
- **U (decides everything):** #107's E0 (stock WB BKT = one exposure, N files; very likely, the Olympus WB BKT is documented as one shot and the loop shows no second exposure), plus G1 and G4 below (does the edit job keep its RAW in memory and open a new file name per frame).

## 1. Goal and acceptance (from the issue)

| Id | Criterion (AP-09) | How this spec meets it |
|---|---|---|
| FR1 | Develop several selected installed looks from one ORF as separate JPEGs, serially, clear completion / cancel, no library editing | (a) capture: one press, N frames of the stock loop (serial, each a stock develop + save). (b) edit: RAW DATA EDIT > Current with the set on: the same loop develops the loaded RAW N times. "Installed" = the six slot looks of #25 / #119. Cancel: the loop has none (stock WB BKT neither, **U**, G7); completion = the camera leaves BUSY |
| FR2 | Native behaviour and stored settings unchanged when disabled; no new persistent setting unless necessary | set mask 0 = off = stock. Stage P: constant byte. Stage 1: one `cfg` byte through #92 (shared with #107 stage 1), no stock setting |
| FR3 | Validate before changing state; safe fallback; no partial mutation | the hook writes only the frame's own still context; N < 2, a frame that is not a JPEG frame, an unknown message type, sequential drive, a buffered code = skip (stock). No prm is written (nothing to restore after a power cut) |
| AT1 | two / three looks, outputs match the selected identities, source hash unchanged, cancel / full card keeps completed files, no partial file | G1-G5, G9 |
| AT2 | negative / fallback | G6, G8, G10 |
| AT3 | regression | section 9; `tools/photo_check.py` on every new file |
| AT4 | evidence | section 8 table; unrun rows stay open |

## 2. Facts the design stands on (reuse, do not re-derive)

Facts of #107 (F1-F13) and #105 (F1-F13) apply unchanged. New or sharpened ones:

| # | Fact | Address / source | Label |
|---|---|---|---|
| S1 | Frame loop `0x6F571A70` (task row 0x6F5AD7B8): gets the message by `0x6F56DC6C` (queue 0x23228C7C); a3 = the frame struct **F** (sp+156), a2 = the message block (sp+8); (84,sp) = ctx = msg+76. Calls init **0x6F570A9A** (0x6F571AA1) once, then per frame prep **0x6F570B40** (0x6F571AA8), job set-up 0x6F571F0D, develop 0x6F57205D, save 0x6F56FDB8 / 0x6F56FED4, done test 0x6F570BAA (`F[4] <= F[6]` = continue, 0x6F571C01-0x6F571C0A) | disassembled | V |
| S2 | **F layout:** +0 ctx pointer; **+4 u16 frame index F4**; **+6 u16 last index F6**; +8 / +10 / +12 saved ctx fields (28208, 28220, 3316); +16..+28 saved pairs of ctx+28 / +36. Init sets (0x6F570AF7-0x6F570B3D): no bracket and no RAW+JPEG: **F4 = 1, F6 = 0**; RAW+JPEG request (ctx[28146] == 5 and type 4097 / 4099): **F4 = 0, F6 = 1**, and msg+140 = 1 (0x6F570AF1); bracket: F4 = 0, F6 = (d0 x ctx+28244 x +28246 x +28252) - 1, d0 = 2 with RAW+JPEG | disassembled | V |
| S3 | Prep 0x6F570B40: calls 0x6F570C73 (frame mode, returns k), then **the hook site 0x6F570B85**, then 0x6F570E38 (called with d0 = k), then `F4 = F4 + 1` and returns the done flag `F4 > F6` computed from the **current** F6 (0x6F570B92-0x6F570BA6). **A write to F4 / F6 inside the hook therefore takes effect on this very frame's done flag** | disassembled | V |
| S4 | 0x6F570C73: with msg+140 == 0 it returns `k = F4` and sets msg+104 = 1 (JPEG) (0x6F570CC4-0x6F570CD8; RAW only, ctx[28146] == 2: msg+104 = 3, msg+138 = 1). With msg+140 != 0 (RAW+JPEG) it alternates: **F4 even = RAW frame** (msg+138 = 1, 0x6F570BB9 with d0 = 0: msg+104 = 3, ctx[28144] = 2), **F4 odd = JPEG frame** (0x6F570BB9 with d0 = 1: msg+104 = 1, ctx[28144] = 0, saved fields restored from F); returns `k = F4 / 2` (0x6F570C9A-0x6F570CA2). So in RAW+JPEG each step is a RAW frame then a JPEG frame, **N RAWs (identical) for N steps** (stock WB BKT does the same) | disassembled | V code; N RAWs is I until E0 / G2 |
| S5 | File number counter ctx+3308 is incremented once per RAW or non-RAW+JPEG frame (0x6F570B68-0x6F570B7E: `msg+140 == 0 or msg+104 == 3`): each step gets the next file number, RAW and JPEG of a step share it. Names are therefore distinct per look automatically | disassembled | V |
| S6 | The hook must act on **JPEG frames only (msg+104 == 1)**: on a RAW frame 0x6F570BB9 has just written the RAW-mode fields (and, for art codes, ctx[28218] = 3), and a look write there would change the RAW | 0x6F570BC5-0x6F570C04 | V code, I effect |
| S7 | Edit builder 0x6F55305E has one caller, 0x6F552897 (from 0x6F552574 = job body of command 130). It forces ctx[28144] == 5 to 0 (JPEG only) (#105 F5), so in an edit msg+140 stays 0: **F4 = 1, F6 = 0, mult = 1** | #105 F5, callers scan | V |
| S8 | Sequential flag: capture reads prm 0x8391 at 0x6F218536 (#107 F3). Set mode skips when it is set (drive menu forces single with a look, v25 burst op 0x1A23E0, but Natural may still burst) | #107 F3 | V site, U value semantic (G8) |
| S9 | The post-pass is once per message (section 0). Buffer 0xA1C0D260-0xA334EA60 and map 0xA33E4A60 are fixed addresses, so the buffered look needs no per-frame allocation; the cost is the CPU pass: 1,524,096 map entries at about 12-100 instructions, map rebuild about 95 M instructions on a code change (perf README, vignette.md) | perf README, vignette.md | V counts, U time |
| S10 | In RAW+JPEG bursts the second and later RAWs were truncated at 1,449,472 B when a buffered post-pass had run (NOTES 2026-12-05; a complete RAW is about 12.4 MB). A duplicate RAW written after a buffered post-pass of the same press could be truncated the same way | NOTES, #107 F4 | V camera (bursts), U (this path) |
| S11 | Per-frame fields a look needs: ctx[28216] / [28218] (art code, maker note), sharpness 28206, saturation 28232, noise 28224, WB step bytes 28238 / 28239 (#107 F8-F10). The WB tint (`0x6F2028BE`, #112) reads ctx[28216] inside 0x6F570CDF per frame (0x6F570DE2); the parameter caches re-key on the art index (buffered-path.md Q1), so a code change per frame recomputes wheel / saturation tables | #107, buffered-path.md | V |

## 3. Design

### 3.1 What differs from #107

| | #107 film bracketing | #106 look set (this spec) |
|---|---|---|
| Intent | a bracket around the **current** look (frame 0 = the look you shot with) | a **user-chosen set** of installed looks; the current look is not special |
| Frame count | from the stock WB BKT menu (3F, 3F x 3F ...): the user must set WB BKT | **N = number of selected looks**, independent of any BKT menu; hook writes F6 (S3) |
| Frame 0 | untouched | first member of the set (F4 reset in single mode, S2) |
| Contexts | capture only (WB BKT is a capture setting; the edit builder zeroes it) | capture **and** RAW DATA EDIT (message 0x1003, S7); needs no BKT setting at all |
| Per-frame look writer | `film_step(code)` | **the same `film_step(code)`** (shared 100 %) |
| Look list | constant / `cfg` list, 6 B, order = list | `cfg` mask, bit s = slot s; the j-th set bit gives the code through TBL 0x6F1B2260 (70 69 71 72 74 73); #107's list is the same data in another encoding |
| Extra code | none | `film_set`: count, F6 / F4 override, j-th bit pick, guards: about 110 B |
| Buffer limit | direct-path looks only | **the same**, and for the same reason (S9 / section 0) |

Everything else (thunk, site 0x6F570B85, `film_step`, the direct-path filter, the slot tables, EXIF name, burst guard) is #107's. The merged builder takes `--mode bkt|set`.

### 3.2 Algorithm (`film_set`, called by #107's thunk before `film_step`)

Entry from the thunk (registers of the stolen call preserved): a2 = ctx, a3 = msg, d3 = F, d2 = k. Writes only F4, F6 and the register that carries `code` into `film_step`.

1. `if msg+80 not in {4097, 4099}: return` (4105 and other types are not stills).
2. `if msg+104 != 1: return` (S6; RAW frames and RAW-only shots).
3. `mask = cfg & 0x3F & allowed` where `allowed` drops buffered slots (codes 69 / 73 / 74, and slots with a vignette, D4); `N = popcount(mask)`; `if N < 2: return`. (N = 1 would be a plain look shot: stock.)
4. `if sequential flag prm 0x8391 != 0: return` (S8; capture only, harmless in an edit).
5. `mult = 2 if msg+140 != 0 else 1`.
6. First-call fix: `if F4 == 1 and F6 == 0 and mult == 1: F4 = 0` (the single-frame init, S2). It cannot fire twice: after this call F6 = N - 1 >= 1.
7. `F6 = N * mult - 1` (idempotent on every call).
8. `j = F4 >> (mult - 1)`; `code = TBL[position of the j-th set bit of mask]`; hand `code` to `film_step` (its steps 4-6: write ctx[28216], ctx[28218], sharpness, saturation, noise, zero step bytes), skipping its own "k == 0 / equals current" rules in set mode.
9. Return; the thunk makes the stolen call `0x6F570CDF` and jumps to 0x6F570B8A. The prep then increments F4 and computes the done flag from our F6 (S3).

With WB BKT also on in set mode, the set wins (F6 is replaced, WB steps are zeroed by `film_step`). AE / FL BKT are separate exposures and are untouched: N looks per exposure (D8).

### 3.3 (a) during capture

Single drive, JPEG or RAW+JPEG, set mask with N >= 2, any still mode where the stock capture loop runs. JPEG only: N JPEGs with consecutive file numbers. RAW+JPEG: N RAW + N JPEG (S4), the first RAW intact; D2 decides whether to keep that or to drop the duplicate RAWs (option RAWONCE: for even F4 and j > 0 call 0x6F570BB9 with d0 = 1 and clear msg+138; **U**, not specified, +about 40 B, only after G2).

### 3.4 (b) after capture

RAW DATA EDIT > Current (stock screens, #105) with the set on: the edit message (0x1003) enters the same loop with F4 = 1, F6 = 0 (S7), `film_set` makes N frames, each develops the loaded RAW with another look. No GUI trace, no re-posting of the job, no #105 stage 1 `rawlook` stub (its 7 B site 0x6F55227A stays free). **U (G4):** whether the edit job keeps the RAW in memory for frames 2..N, and whether each frame opens a new file name or the edit job reserved one name. If either fails, route R below.

**Route R (fallback, not recommended):** #105 stage 1 `rawlook` around the job body plus a loop that re-posts command 130 once per look, as the E-PM2 ART BKT does (V on E-PM2, 13 JPEGs from one RAW). Needs a completion signal for each job (not found), the RAW DATA EDIT list (not found, #105 D2), and a long BUSY with no cancel. Effort L.

### 3.5 (c) cost and buffer limits

| Item | Number / rule | Label |
|---|---|---|
| Extra time per extra JPEG, direct-path look | one hardware develop + main JPEG + thumbnails + EXIF + SD write: the same as one stock WB BKT frame (loop per frame = 0x6F571F0D + 0x6F57205D + save). Seconds, not measured | I; U (E0 / G1 stopwatch) |
| Extra time per extra RAW (capture RAW+JPEG) | one ORF write (about 12.4 MB) per step; SD bus is 4-bit 50 MHz (V), real MB/s U | V size, U time |
| Buffered look in the set | **not possible in stage 1** (S9). Stage 2 would call 0x6F56EB62 per frame after clearing ctx[28192] bit 0x100: per frame the buffered pass (develop to 0xA1C0D260, CPU pass over 12 MP uncached, second encode; about 95 M instructions of map rebuild per code change plus the apply loop) and a deeper stack in the frame task (row stack 0x1600, **U**) | V counts, U time and stack |
| Memory | no per-frame growth: buffers are fixed (S9), the loop frees per-frame jobs as in WB BKT; N is limited by the six slots (max 6, stage 1: **3 direct slots** ART 1 / 3 / 4 without a vignette) and by the card, not by RAM | I |
| Lock-out | the shutter / menu are busy until the last frame; no cancel found | I |
| Card space | N x JPEG (+ N x 12.4 MB RAW in capture RAW+JPEG); the stock card-space pre-check uses the bracket counts and is bypassed by F6 override: a card that fills mid-set must show the stock error, G9 | U |

## 4. Patch sites

No new hook. Everything below is in #107's merged builder (`research_notes/E-P1 film bracketing/build_fbkt.py`, `--mode set`).

| # | Address | Block-0 offset | Stock bytes | New | Size | Label |
|---|---|---|---|---|---|---|
| 1 | 0x6F570B85 (`call 0x6F570CDF,[d2,d3,a2,a3],76`) | 0x3DF765 | `cd 5a 01 f0 4c` (V, #107) | #107's `jmp 0x6F333700`; **not written by this spec** | 5 B | V |
| 2 | 0x6F333700 thunk `FBK` (#107's 256 B run) | 0x1A22E0 | 0xFF | #107's thunk, plus one `call film_set` (5-7 B) before its `call film_step`; both rel32 recomputed by the builder | +7 B inside #107's budget | I |
| 3 | `film_set`, `SETMASK` | 0x6F333200-0x6F33327F (block-0 0x1A1DE0) | 0xFF (V, scanned: no `builds/*.json` op touches it) | code about 110 B + 1 B data (stage P constant mask 0b001101 = ART 1, 3, 4; stage 1 reads `cfg`) | **budget 128 B** | I |
| 4 | stage 1 only: `cfg` byte bits and one menu row | per #92 / #89 | n/a | #107 stage 1's `cfg` byte: bits 0-5 slot mask, bit 7 = on; set mode adds bit 6 = "set mode" (0 = bracket mode). Row data through #89 | 0 B code | decide D3 |

Anchors that stay read-only: the whole frame loop (S1), 0x6F570A9A, 0x6F570B40, 0x6F570C73, 0x6F570CDF, 0x6F570E38, 0x6F56EB62 (post-pass dispatcher), 0x6F572495, 0x6F56EBAF, job entry 0x6F552247 / 0x6F552299, builder 0x6F55305E.

## 5. Free space and clashes

**Free-space check (2026-12-09, after `git pull` at cb48e04; README clash notes and claim table, and every file in `docs/specs/` read):** a scan of stock block 0 and every block-0 op of every `builds/*.json` shows **0x6F333200-0x6F33327F is 0xFF in stock and untouched by any op**. It lies inside two proposals, not claims: #66 D7 ("0x6F333200-0x6F3337FF not claimed, proposed home for the other Fn-value runs") and #71 ("leaves 0x6F333200-0x6F3334FF for #50 / #51 / #28"; #28 has since moved its lists to 0x6F331400-0x6F3317FF and withdrawn #50 / #51 rows, so the proposal is unused). #71 claims 0x6F333500-0x6F3336FF, #107 claims 0x6F333700-0x6F3337FF; this spec takes **128 B at the bottom of the 768 B proposal**, leaving 0x6F333280-0x6F3334FF (640 B). No RAM. Not claimed: the seg A tail 0x6F4BE850-0x6F4CFFFF (under camera probe), the s0 free run 0x6F334200, the screen-aids body 0x6F1B5F00, 0x6F332340-0x6F33243F (#105 stage 1 proposal, stays free: no `rawlook` stub needed).

**Element ids, settings, Fn values, palette entries:** none claimed (stage P); stage 1 adds nothing but one `cfg` bit and the #89 row. `cfg` field number: from the #92 owner (shared with #107).

If #107 is not built, the same code can stand alone with its own thunk (+about 40 B, one more claim on 0x6F570B85): **do not do that**; the site is #107's.

## 6. Decide before build

| # | Decision | What decides it |
|---|---|---|
| D0 | Merge into #107 (recommended) or keep a separate build that still reuses #107's site, thunk and `film_step` | owner |
| D1 | Is the loop alive: #107 E0 (WB BKT is one exposure) and E1 | camera |
| D2 | RAW+JPEG capture in set mode: N RAWs (stock bracket behaviour, S4), skip set mode when quality includes RAW, or RAWONCE (+40 B, U) | G2; owner |
| D3 | How the set is chosen: (i) constant (stage P), (ii) "all installed direct slots" (no UI beyond on / off; the #119 loader knows which slots have a file), (iii) six on / off rows via #89 (data only, more element ids), (iv) a `LOOKS/SET.TXT` read by #88 J8 like #44 `ZEBRA.TXT` | owner; (ii) is the smallest |
| D4 | Direct-path test of a slot: v25 slot record enable word (0x6F1B3A00 + 192 s) or the VH predicate 0x6F1B3EC0 (calling convention not read) | static, before the builder (same as #107 D4) |
| D5 | Does the set include "no look" (Natural) as a member? Needs the ctx[28216] value of a plain P shot (not read here) | read it at 0x6F2181A5 / the route-A getter, or G11 |
| D6 | Order inside the set: slot order ART 1, 3, 4 (fixed) or by bit order; with stage 2 buffered looks last | owner |
| D7 | Stage 2 (buffered looks per frame by calling 0x6F56EB62): in or out | after G1-G4 and #118 timings |
| D8 | WB BKT / AE BKT on together with a set: ignore WB BKT (this spec), leave AE BKT (N looks per exposure) | owner |
| D9 | Version digit and the build names | owner |
| D10 | #107 must (a) act only on JPEG frames (S6), (b) record that the post-pass is once per message (section 0), (c) export `film_step(code)` as a callable with `code` in a register | #107 owner, before its builder |

## 7. Tests before the camera

1. **Builder:** the #107 builder gains `--mode set`; pytest in `test_build_fbkt.py`: op list = v25 + #107's rows + rows 2-3 here; every `expect` asserted (the 5 stock bytes at 0x6F570B85, 0xFF over 0x6F333200-0x6F33327F and 0x6F333700-0x6F3337FF in stock and every base op); no overlap with any `builds/*.json` op or README range; rel32s recomputed; refusal on another base; CLI test; `python3 -I tools/make.py builds/e-p1-v26-lset-probe.json` differs from the #107 probe only at the listed ranges.
2. **Simulator** (`mn10300-elf-run`, the rig of `E-P1 screen aids/test/`): fakes of `0x6F570CDF` (records a0, a1, d0, the ctx bytes, F4, F6 it sees), the getter `0x6F1C0401`, the slot tables. Cases: (i) type 4097 single, mask {70, 71, 72}: first call F4 = 1, F6 = 0 -> after the call F4 = 0, F6 = 2, ctx[28216] = 70; second call (F4 = 1) -> 71; third -> 72; (ii) RAW+JPEG (msg+140 = 1): F4 = 0, F6 = 1 -> F6 = 5; RAW frames (msg+104 = 3) write nothing; JPEG frames F4 = 1, 3, 5 give j = 0, 1, 2; (iii) edit, type 4099, same as (i); (iv) N = 1, N = 0, type 4105, sequential flag, msg+104 = 3 (RAW only): no write to F4, F6 or ctx, registers and sp unchanged, stolen call runs; (v) a buffered bit (69 / 73 / 74) is dropped from N; (vi) idempotence: the same call twice leaves F unchanged after the first-call fix; (vii) WB BKT fields set (28240 / 28242 non-zero, F6 = 8): F6 replaced, step bytes zero; (viii) d2 / d3 / a2 / a3 / sp preserved; thunk returns to 0x6F570B8A with the call's registers as stock.
3. **Mutation:** throwaway text mutator over `film_set.s` (every branch flipped, every constant changed: 4097, 4099, 104, 140, 0x3F, the F4 / F6 offsets 4 and 6, the `mult` shift, 0x8391) against the simulator tests, plus `mutmut` over the builder as in `tools/pyproject.toml` (expect >= 95 %). Report every survivor as a missing test or an equivalent mutant with the reason.
4. **CRAP**, threshold 30: `film_set` complexity about 12 (guards 7, popcount loop, pick loop), builder functions <= 5; coverage from the simulator (no maintained CRAP tool for asm).
5. `python3 -I tools/release_check.py`; read the file back through the uncached alias before flashing (A1 of #90). Merge check with `tools/merge_specs.py` against `e-p1-v26-fbkt` (0 conflicts expected: same builder), `fl08`, `sa-both2`, `ar6bx`.

## 8. Camera test checklist (owner)

Set up: tripod, fixed scene, card with `LOOKS/ART1.LUT`-`ART6.LUT` (**no vignette** in ART 1 / 3 / 4, three clearly different looks), language English; after every step copy the card back and run `tools/photo_check.py`. E0-E1 are #107's (stock WB BKT); do them first, they decide route W. G0 runs on **`e-p1-v25` as shipped**.

| # | Do | Pass if |
|---|---|---|
| G0 | Stock edit baseline: shoot RAW+JPEG, WB BKT 3F; play back, RAW DATA EDIT > Current | **one** new JPEG (the edit builder zeroes bracket fields, S7). Note the screen path and the new file name |
| G1 | `e-p1-v26-lset-probe` (constant set ART 1 / 3 / 4), P, Natural, quality JPEG, single drive, WB BKT off, one press | **one** shutter sound, 3 JPEGs with consecutive numbers; each equals a single shot of that look (mean RGB, `exiftool -ArtFilter -ImageDescription`); no hang. Stopwatch: press to lamp off |
| G2 | Same, RAW+JPEG | note RAW count and sizes (expect 3 RAW of about 12.4 MB, not 1,449,472 B); first RAW intact (`photo_check` 0 errors); decides D2 |
| G3 | Set off / N = 1 (stage 1) | byte-identical behaviour to `e-p1-v25` (one file, same size class) |
| G4 | **After capture:** play back a RAW from G2, RAW DATA EDIT > Current with the set on | 3 new JPEGs from one ORF, ORF sha256 unchanged, three different looks, three new names (no overwrite). If one JPEG only, or names reused: route R, stop |
| G5 | Set of 2 (ART 1 and 4) and of 3, JPEG only and RAW+JPEG | N frames exactly; order as D6 |
| G6 | WB BKT 3F on at the same time; AE BKT 3F on | WB BKT ignored (N looks, equal WB); AE BKT: 3 presses or N x 3 files as D8 says, no hang |
| G7 | Half-press / key during the loop; battery cover stays closed | no half file; record whether the keys are ignored |
| G8 | Sequential drive with Natural; the dial on ART 2 / 5 / 6 (buffered current look) and on SCN, iAUTO | sequential: stock single frame / stock burst, no set; buffered current look: frame 0 correct (post-pass), other frames direct looks, no stale buffer (D4 filter) |
| G9 | Fill the card (30 MB left), one 3-look capture, then the same in RAW DATA EDIT | stock "card full" handling, earlier files intact, no hang |
| G10 | Photo then power cycle, Picture Mode / drive / BKT unchanged; stock firmware restore | settings unchanged; restore works |
| G11 | (D5) a set with "no look" as member, if built | frame matches a plain P shot |

Stage P passes if G1, G2, G3, G4, G10 pass. Record stock / build sha256, file lists, exiftool lines, times.

## 9. Regression list

Rows 1-13 of `docs/camera-checklist.md`; film looks in P/A/S/M and ART unchanged; single shots with and without a look; stock WB BKT / AE BKT with the set off; stock RAW DATA EDIT (one JPEG); bursts blocked with a look; peaking, zebra, Fn menu; playback, JPEG edit (command 129); `tools/photo_check.py` 0 errors; stock restoration.

## 10. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| WB BKT is not one exposure (#107 E0) | route W dead for (a); (b) untouched by E0 but G4 decides | U |
| Edit job frees the RAW or reuses the output name after frame 0 | one JPEG, or an overwritten JPEG (data loss on the edit copies, never the ORF: the loop has no write path to the source, I) | U (G4); test on a scratch card first |
| F6 override bypasses a card-space pre-check | a set can run into "card full" mid-way | U (G9) |
| Duplicate RAWs after a buffered post-pass truncated (S10) | corrupt duplicate RAWs only when the current look is buffered | U (G8); the first RAW is written before any JPEG |
| Hook runs on RAW frames (S6 not honoured) | wrong RAW tags | I; simulator case (ii) |
| Wrong register frame in the stolen call | crash at the first shot | I; simulator, disassembly of the patched copy |
| Stage 2 only: post-pass called per frame from the frame task overflows its 0x1600 stack | freeze | U; out of scope here |

Rollback: hold OK at power-on with `e-p1-v25` or the stock file alone in `DCOLYMP` (updater path 0x6F1BB018 untouched; the hook is in the capture task). Set the set mask to off before flashing other firmware.

## 11. Overlap with other issues

| Issue | Overlap |
|---|---|
| #107 | **same hook, thunk, `film_step`**; merge (D0). Amend #107: JPEG frames only (S6), F11 resolved (post-pass once per message), cross-reference |
| #105 | stage 0 (RAW edit with the current look) is the baseline for G0 / G4; its stage 1 `rawlook` is not needed; #105 F5 "same builder as capture" is sharpened: the edit builder is the seg B twin (S7) |
| #110 | independent; the burst guard stays; the post-pass fact (S9) is input for it |
| #25 / #112 / #113 / #27 | slot tables and tints follow the art code per frame (S11); #113 turns ART 2 / 5 with a vignette into buffered slots: excluded by D4; #27 (30 looks) needs APPLY per frame: out of scope |
| #90 | `film_set` writes F4 / F6 (not pipeline state) and, through `film_step`, ctx[28216]: already a #107 writer |
| #91 / FL-08 | per-frame ImageDescription and maker note |
| #92 / #89 / #28 | stage 1: one `cfg` bit, one row or Fn value |
| #98-#103 | stages at the #90 seam run only on the frame the dispatcher processed (S9): not per set frame; add one set run to their camera steps |
| #114 / #119 | PENluts looks are the installed slot looks; no set concept in the recipe contract (D3 (iv) would be a card file) |
| #118 | timing of a buffered frame (stage 2 decision) |

## 12. For `docs/specs/README.md` (the coordinator adds these; this spec writes no other file)

Clash index:
- **Look set on #107's hook (#106, `issue-106-multi-look-one-raw.md`):** no new hook. `film_set` runs inside #107's thunk at 0x6F333700 and **writes the frame struct fields F4 / F6 (u16 at F+4 / F+6, d3 inside 0x6F570B40)** besides #107's ctx fields. The RAW DATA EDIT job (message 0x1003) runs through the same frame loop (queue 0x23228C7C, init test of msg+80 = 4097 / 4099): #107's hook also sees edit frames. The buffered post-pass dispatcher 0x6F56EB62 runs once per message (REC task, 0x6F575334): a per-frame look write cannot select a buffered look.
- **#105 F5 correction:** the capture path does not use builder 0x6F55305E (one caller, 0x6F552897, the edit job); its bracket fields are forced to 0 / 0 / 1.

Claimed free space (add to the table):

| Range | Spec |
|---|---|
| 0x6F333200-0x6F33327F (128 B budget, about 110 used: `film_set`, 1-byte `SETMASK`; no RAM; no hook, element, setting, text, Fn value or palette entry; stage 1 adds one `cfg` bit via #92; carved from the unused #66 / #71 proposal 0x6F333200-0x6F3334FF) | #106 look set (`e-p1-v26-lset-probe`, `e-p1-v26-lset`; **conditional on #107 camera tests E0 / E1**) |

## 13. Effort

Static research done. Camera G0 on the shipped build: S. Stage P (`lset-probe`) on top of #107's stage P: S (about 110 B asm, a builder mode, five simulator cases more). Stage 1 (`cfg` bit, one row): S more, #92 / #89 plumbing shared with #107. Stage 2 (buffered looks) and route R: L, not recommended. **Total if merged into #107: M (as #107), plus one camera session.**
