# Spec: issue #107 (AP-10), film simulation bracketing: one exposure, several film looks, in the stock bracket frame loop; builds `e-p1-v26-fbkt-probe` (stage P), `e-p1-v26-fbkt` (stage 1)

Issue: https://github.com/Ilia/pen-ep-mods/issues/107 (AP-10, P2, "Feasibility investigation; implementation conditional on evidence"). Date 2026-12-09. Static research: nothing built, nothing flashed, no repo file written except this one.
Labels: **V** read from the bytes / code (address given) or a cited camera-passed note, **I** inferred, **U** needs a camera measurement. Block-0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Stock = `OLY_E_068_1402_0000_0000.BIN`. Base = `builds/e-p1-v25.json` (193 ops, release 2.5; the same ops apply on v26).
Read for this spec: `README.md`, `TODO.md`, `bodies/e-p1/NOTES.md`, `docs/camera-checklist.md`, every file in `docs/specs/` (pulled 2026-12-09 at 127224d) with the README clash index and claim table, notably #25, #27, #28, #66, #71, #83, #89, #90, #91, #92, #105, #111-#113, #119; `research_notes/E-P1 art filters in PASM/` (`burst-block.md`, `README.md`), `E-P1 SD loader/` (`buffered-path.md`, `release-2.3/setstub6.s`), `E-P1 performance/`, `E-P1 ART menu/`; `third_party/EPM2Mod/experiments/2026-11-20-raw-edit-art-bkt/` and `2026-11-24-artbkt-production/` (E-PM2, a different generation: sibling evidence only).
Owner rule (2026-12-07): features are built into the firmware. This spec adds no loaded code and no runtime plugin.

## 0. Verdict

**Partly feasible. Most likely buildable as a small hook (effort M) on the camera's own WB BKT frame loop, if one stock camera test (E0) says the stock WB BKT is one exposure developed several times. Not buildable as true multi-exposure bracketing (and it must not be).**

- **V:** the E-P1 has **no ART BKT**. Blocks 0 and 1 contain no "ART BKT" string (UTF-16 and ASCII scan); the Bracketing page (element 802, setting 2215) lists AE BKT (text 671), WB BKT (672), FL BKT (673), ISO BKT (674) only. The Bracketing row is greyed in the ART modes (predicate 19, `E-P1 ART menu/README.md`). The ART BKT of the E-PM2 / PEN-F is therefore not present to be re-pointed.
- **V:** the REC side has a **frame loop** inside the still-capture task. Task table row 0x6F5AD7B8 `{1, 10, 0x1600, entry 0x6F571A70}`; the loop at 0x6F571AA6-0x6F571C0A calls the per-frame prep **0x6F570B40** (call at 0x6F571AA8), builds the job (0x6F571F0D), develops (0x6F57205D) and saves (0x6F56FDB8 / 0x6F56FED4), and repeats until the frame index F[4] exceeds the frame count F[6] (0x6F570BAA). The frame count is set in 0x6F570A9A-0x6F570B3D from the bracket settings copied into the still context: prm 0x8991 (WB BKT) -> ctx+28240, 0x9751 -> +28242, 0x9771 -> +28244, 0x9781 -> +28246, 0x9DD1 (ISO BKT) -> +28252 (0x6F21821B-0x6F218285 and 0x6F5532F0-0x6F5532FA).
- **V:** the per-frame prep computes **WB offsets per frame** (0x6F570CDF, tables 0x6F5AD93C / 0x6F5AD94E / 0x6F5AD960 = nine `(0,0) (0,-1) (0,1) (-1,0) ...` steps) and the frame's WB gains (0x6F2027DA, then the WB tint 0x6F2028BE, which reads the **art code ctx[28216] per frame**, 0x6F570DE2). **I (strong):** WB BKT is one exposure developed N times, which is exactly the shape film bracketing needs: replace "WB offset k" by "film look k". **U (E0):** that it really is one exposure on the camera, and what RAW+JPEG does (the loop doubles the count when ctx[28146] == 5, 0x6F570AD7-0x6F570AF5).
- **I:** one hook site, **0x6F570B85** (the `call 0x6F570CDF`, 5 B), a thunk of about 180-230 B in 0x6F333700-0x6F3337FF, and a one-byte list/flag. Direct-path looks only in the first build (ART 1 / 3 / 4 slots without a vignette: codes 70 / 71 / 72), which keeps clear of the buffered-path RAW truncation that made the burst guard (#8 / ST-07, v25 op 0x1A23E0) necessary.
- **U (decides the issue):** E0 (stock WB BKT: one exposure? how many files?) and E1 (stock WB BKT with a film look in P: valid files, RAW sizes). If E0 says "three exposures", route W is dead and only route R (below, needs #105 stage 1 and #106) is left.

## 1. Goal and acceptance (from the issue)

| Id | Criterion (AP-10) | How this spec meets it |
|---|---|---|
| FR1 | Investigate film bracketing via one capture plus serial RAW redevelopment where feasible; never bypass the film burst guard | Route W: one capture, the camera's own frame loop develops it N times (the in-capture form of "serial redevelopment"). Route R: the same by re-posting the stock RAW-edit job (#105 / #106) after the shot. Neither opens a sequential drive: the guard (v25 op 0x1A23E0) is untouched |
| FR2 | Native behaviour and stored settings unchanged when disabled; no new persistent setting unless needed | Stage P: no setting at all (a constant byte in the build). Stage 1: **one** `cfg` byte through #92 (not a stock setting), 0 = off = stock WB BKT |
| FR3 | Validate before changing state; safe fallback; no partial mutation | The hook only writes the still context of the current frame; an empty or invalid list, frame 0, a buffered-path look, or a missing slot = skip (stock). No prm is written (no restore needed) |
| AT1 | Single trigger gives the original RAW and valid JPEG variants, coherent metadata; cancel / card limit safe; drive and guard preserved | Camera steps F1-F6 (section 8) |
| AT2 | Negative / fallback | F5, F7-F9 |
| AT3 | Regression | Section 9; `tools/photo_check.py` on every new file |
| AT4 | Evidence | Section 8 table records each row; unrun rows stay open |

Prerequisites named in the issue: AP-08 (#105), AP-09 (#106), ST-07 (#8, closed). **Route W does not need #105 or #106**; it needs only v25 (route A getter, per-slot stub, burst guard).

## 2. How stock works (facts to reuse, do not re-derive)

| # | Fact | Address / source | Label |
|---|---|---|---|
| F1 | No ART BKT text or code in the E-P1. Rows: element 2370 AE BKT (setting 6, prm 0x8281), 2381 WB BKT (132, 0x8991), 2391 FL BKT (218, 0x96C1), 2402 ISO BKT (331, 0x9DD1); id -> prm table 0x6F3E4850 (4 B per id). Page element 802 (`{8,45,6,16,456,...,2215}`); text 456 BRACKETING. No rule entry 2215 in the settings rule table 0x6F48F7E0 | blocks 0 and 1 read | V |
| F2 | Bracketing in ART is greyed by row predicate 19; in P/A/S/M it is available. A film look picked in P (Picture Mode 7-12) does **not** grey it | `E-P1 ART menu/README.md` (V), predicate 19's test itself not read | V / U |
| F3 | The burst guard is rule data on item 2053 (drive) only: sequential and anti-shock sequential map to single when a film look is active (P/A/S/M pm 7-12 and ART 69 / 73 / 74 stock, 70-72 added in v25). Capture reads the stored sequential flag (prm 0x8391) at 0x6F218536. **Bracketing is not in the guard** | `burst-block.md`, v25 op 0x1A23E0 | V |
| F4 | Why the guard exists: the buffered post-pass (ART 2, ART 5, any slot with a vignette) works in 0xA1C0D260-0xA334EA60 and the 12 MP vignette map 0xA33E4A60; **RAWs of a burst after the first were truncated at 1,449,472 B** and TRI-X bursts hung (v23-rc2, camera). Direct-path looks (ART 1/3/4, no vignette) are developed by the hardware; direct-path bursts are **untested** | NOTES 2026-12-05, `E-P1 performance/README.md`, #90 F6 / F17 | V camera / U |
| F5 | Frame-loop task: row 0x6F5AD7B8 `{1, 10, 0x1600, 0x6F571A70}` (REC main loop row 0x6F5AD7A0 -> 0x6F574E41, handler 0x6F574EF7). Loop body 0x6F571AA6: `mov a3,a0; mov a2,a1; call 0x6F570B40` (**0x6F571AA8**, stock `cd98f0f014`), then 0x6F571F0D (job and develop set-up, art-code reads at 0x6F571C38 -> 0x6F5737CB), 0x6F57205D (develop), 0x6F56FDB8 / 0x6F56FED4 (save), 0x6F570BAA (`F[4] > F[6]`, done). a2 = the still context (`ctx`), a3 = the message block, d3 = the frame struct F in 0x6F570B40 | disassembled | V |
| F6 | Frame count (0x6F570AF7-0x6F570B3D): if ctx+28240 == 0 and +28242 == 0 and +28252 == 1 -> F[6] = d0 - 1 (one frame, or two with RAW+JPEG); else F[6] = d0 x ctx+28244 x ctx+28246 x ctx+28252 - 1, with d0 = 2 when ctx[28146] == 5 (RAW+JPEG request) and the message is 4097 / 4099, else 1 (`udf00` read as multiply, I) | 0x6F570AD7-0x6F570B3D | V code, I meaning |
| F7 | Per-frame prep 0x6F570B40: `0x6F570C73` (frame mode, returns k in d0), then **`0x6F570B85: call 0x6F570CDF,[d2,d3,a2,a3],76`** (stock `cd5a01f04c`, block-0 0x3DF765; return 0x6F570B8A), then 0x6F570E38 (ISO / WB gain), F[4]++ and the done flag. a0 = ctx, a1 = message block, d0 = k at the call | disassembled | V |
| F8 | 0x6F570CDF per-frame WB: step bytes ctx+28238 / +28239 (from prm 0x8C01 / 0x9761 at 0x6F2181F5 / 0x6F218209) x the table entry for `k mod 9` (0x6F5AD93C, 0x6F5AD94E, 0x6F5AD960) + the base offsets ctx+28248 / +28250 (zeroed at message 0x1001, 0x6F574F42-0x6F574F47) -> frame WB shift at ctx+3160 / +3162; then `0x6F2027DA` and, when ctx+104 == 1, the WB tint `0x6F2028BE` (art pair for 71 / 80 and 73 / 82; #112 extends it) with the **art code from ctx[28216]** (0x6F570DE2). Zero step bytes give zero shift | disassembled | V |
| F9 | Still context fields a look sets, written by the builders at capture start (seg B 0x6F55305E and seg A 0x6F2181xx): sharpness prm 0x8119 -> u16 ctx+28206 (0x6F55319B; seg A 0x6F2181E2), **art code prm 0xC011 -> u16 ctx+28216** (0x6F5531D7 -> route-A stub), noise prm 0x9719 -> u8 ctx+28224 (0x6F55321E), saturation prm 0x8889 -> u16 ctx+28232 (0x6F55324C), Picture Mode prm 0x9481 -> u8 ctx+28235 (0x6F553274). The frame prep copies ctx[28216] to ctx[28218] (the maker-note ArtFilter) at 0x6F570C2B, **before** the hook point; the ctx is a fresh copy of the template per shot (refill 0x6F567136) | disassembled | V |
| F10 | Route-A getter stub 0x6F1B2200 (P/A/S/M pm 7-12 -> art code by `TBL` 0x6F1B2260 = 70 69 71 72 74 73; 9481 reads give NATURAL) and per-slot stub 0x6F1B4000: overrides `SETU` 0xAF1B3960 + 4 s = {sharp, sat, noise, 0}, 0x80 = keep the camera value; `C2S` 0x6F1B3980 maps code - 69 (or - 78) to slot s. The slot tables (curve, wheel, matrix, WB tint, vignette) are keyed by the **art code**, so changing the code per frame selects the slot's tables in the hardware develop (no APPLY in v25) | #90 F2-F5, `setstub6.s` | V |
| F11 | WB gains of an art still come from `0x6F5752CD` -> `0x6F2028BE` (message default branch, 0x6F574F5E) **and** from 0x6F570DFF inside the frame prep (F8); the art dispatcher 0x6F56EB62 is reached from 0x6F575334 (REC handler) and the main-JPEG job 0x6F56EBAF from 0x6F572152. Whether the dispatcher / post-pass runs once per message or once per frame is **U** (matters only for buffered looks) | #105 F7, disassembled | V sites, U order |
| F12 | Film name and EXIF: FL-08 hook 0x6F567151 reads ctx[28216] when it serialises; the maker note records ArtFilter from ctx[28218] (0x6F569186). With a per-frame write of both, each frame's JPEG should carry its own look name; E-PM2 needed a hook for this because its template is not refilled per job (not the case here, #105 F12) | FL-08 note, #91 | I |
| F13 | Sibling precedent (not E-P1 evidence): E-PM2 stock ART BKT builds a frame list in the REC IMAGE layer (composer 0x7E5A7591) and copies each frame's Picture Mode into the take (0x7E71099C); EPM2Mod re-uses the same list in RAW Data Edit and a camera test gave 13 JPEGs from one RAW (2026-11-27). The E-P1 has the loop (F5) but no art entries in the list | third_party notes | V (E-PM2) |

## 3. Design

### 3.1 Route W (recommended): film steps inside the stock WB BKT frame loop

Trigger: **WB BKT on** (the user's existing menu: Bracketing > WB BKT > 3F or more) **and FILM BKT on** (stage P: a constant byte; stage 1: the #92 `cfg` byte, 0 = off). With FILM BKT on the WB steps are ignored and the looks are stepped instead. Frames:

| Frame k | Look | WB |
|---|---|---|
| 0 | the current look, untouched (the hook returns at once) | stock (zero step) |
| 1 .. F[6] | `LIST[k-1]` (art codes of the chosen slots, skipping the current code and any buffered-path slot) | step bytes forced to 0, so the WB is the base WB; the WB tint of the frame's own art code applies (F8) |

`film_step` (about 150 B of asm), entered from the thunk with a0 = ctx, a1 = message block, d0 = k, and all of d2 / d3 / a2 / a3 preserved:

1. `if FBKT == 0 or k == 0: return`.
2. `code = LIST[k-1]`; `0` (end) or `code == ctx[28216]`: return.
3. Reject buffered slots: `code in {69, 73, 74}` or the slot has a vignette (v25 slot record 0x6F1B3A00 + 192 s, `u16 enable`; or the VH predicate 0x6F1B3EC0 if its convention allows, D4). Rejection = return (that frame keeps the current look; **decide before build** D6: skip the frame or keep).
4. Write `ctx[28216] = ctx[28218] = code` (u16 each).
5. `s = C2S[code - 69]`; sharpness u16 ctx+28206, saturation u16 ctx+28232, noise u8 ctx+28224: `SETU[4 s + j]` if it is not 0x80, else the stock getter `0x6F1C0401` for the tag (0x8119 / 0x8889 / 0x9719), exactly as the per-slot stub does (same sign extension).
6. `ctx[28238] = ctx[28239] = 0` (u8).
7. Return to the thunk, which makes the stock `call 0x6F570CDF` and jumps back to 0x6F570B8A.

No prm is written, so there is nothing to restore after the shot or on a power cut; the ctx is rebuilt for the next shot (F9).

### 3.2 Route R (fallback): post-capture re-development

If E0 shows WB BKT is not one exposure, the only other native way to get N looks from one exposure is the stock RAW-edit job re-posted after the shot (#105 stage 1 `rawlook`, loop of #106). It needs: a hook at "RAW file closed" (not found), the playback context for the job (not found: #105 D2), a long BUSY, and has no cancel. Effort L, mostly unknowns. Do not start it before #105 stage 0 and E0.

### 3.3 Why not true bracketing (several exposures)

AE / ISO / FL BKT are separate exposures (I). A film bracket made of N exposures needs N develops of a buffered or hardware path back to back: that is a burst, and the burst guard exists for it (F3 / F4). Stock drive: BKT frames are shot one per press in single drive, so the guard already forces that for looks; this spec adds nothing there. **#110 (bursts with film looks) is the issue that would lift the guard**, and nothing here depends on it.

### 3.4 Sibling issues (what is shared)

| Issue | Mechanism | Shared with #107 | Recommendation |
|---|---|---|---|
| #106 (several looks from one RAW, playback) | one stored exposure developed several times: stock RAW-edit job, loop in the GUI (command 130, #105 stage 1) | the look list, `C2S` / slot logic, the direct-path filter, the film name check; **not code**: #106 swaps prm 0x9481 around a posted job, #107 writes the context inside the frame loop | **Build #107 first** (route W, no GUI trace, one hook). #106 after #105 stage 0 passes |
| #110 (bursts with film looks) | several exposures, each developed with a look | only the F4 buffer facts | last: needs the buffered-path memory fix; E1 / F6 here give data for it |
| #105 (RAW redevelopment) | stage 0 is a test | the RAW-edit path also uses the look getters (F9) | run its stage 0 in the same camera session |

## 4. Patch sites

| # | Address | Block-0 offset | Stock bytes | New | Size | Label |
|---|---|---|---|---|---|---|
| 1 | 0x6F570B85 (`call 0x6F570CDF,[d2,d3,a2,a3],76` in 0x6F570B40) | 0x3DF765 | `cd 5a 01 f0 4c` (V) | `dc 7b 2b dc ff` (`jmp 0x6F333700`; the rel32 recomputed by the builder from the final thunk address) | 5 B | V bytes, I effect |
| 2 | 0x6F333700 thunk `FBK` | 0x1A22E0 | 0xFF (V, no `builds/*.json` op overlaps; the burst op starts at 0x6F333800) | `movm [d2,d3,a2,a3],(sp)` ... `call film_step` ... `movm` restore; the stolen `call 0x6F570CDF,[d2,d3,a2,a3],76` (7 B `dd rel32 f0 4c`); `jmp 0x6F570B8A` (`dc rel32`) | about 40 B | I (assembled by the builder, re-checked on the patched copy) |
| 3 | `film_step`, `LIST`, `FBKT` | after the thunk (about 0x6F333730, block-0 0x1A2310) | 0xFF | code, 6-byte list, 1-byte flag | about 150 B code + 8 B data; **budget 256 B total for rows 2-3** | I |
| 4 | stage 1 only: `cfg` field and menu row | per #92 / #89 | n/a | data through the #92 and #89 builders | 0 B code | decide D3 |

Anchors that stay read-only (V): the frame loop 0x6F571AA6-0x6F571C0A, 0x6F570A9A (frame init), 0x6F570C73, 0x6F570CDF, 0x6F570E38, 0x6F571F0D, 0x6F57205D, task row 0x6F5AD7B8, burst op 0x1A23E0 (0x6F333800-0x6F333F78). **Nobody else may hook 0x6F570B85 or 0x6F571AA8**.

## 5. New code, data, free space, clashes

**Free-space check (2026-12-09, after `git pull` at 127224d; README clash notes and claim table, and every file in `docs/specs/` read):** a scan of stock block 0 and every op of every `builds/*.json` shows **0x6F333700-0x6F3337FF (256 B) is 0xFF in stock and untouched by any build op** (the next op starts at 0x6F333800, the v25 burst rules). It lies inside two *proposals*, not claims: #66 D7 ("0x6F333200-0x6F3337FF not claimed, proposed home for other Fn-value runs") and #83 D1 ("largest unclaimed run 0x6F333700-0x6F3353FF"; its loader is already judged "too small and too contested"). #71 ends at 0x6F3336FF. **No claimed range is used.** RAM: none (stage P); stage 1 uses #92's `cfg` byte.

| Item | Address | Size |
|---|---|---|
| `FBK` thunk + `film_step` + `LIST` + `FBKT` | 0x6F333700-0x6F3337FF | budget 256 B (about 200 B expected) |

Not claimed: the seg A tail (0x6F4BE850-0x6F4CFFFF, under camera probe), the s0 free run 0x6F334200, the screen-aids body 0x6F1B5F00. If the owner prefers a different home, 0x6F333200-0x6F3334FF (768 B, #66 / #71 note) is the alternative.

## 6. Decide before build

| # | Decision | What decides it |
|---|---|---|
| D0 | Is route W alive? | Camera E0 (stock WB BKT: one exposure, N files) and E1 |
| D1 | The trigger: WB BKT + FILM BKT flag (this spec), or a new "FILM BKT" row that sets the frame count itself (needs a patch of 0x6F570AF7-0x6F570B25 and a menu element) | owner; the first is smaller and uses the existing menu |
| D2 | RAW+JPEG: the loop doubles the frame count (F6). Does each bracket step write its own RAW (N identical RAWs) or one RAW? AT1 asks for "the original full RAW" | camera F2; if N RAWs, decide whether to leave it (stock WB BKT does the same) |
| D3 | Persistence and UI of the list: stage P constant list (70, 71, 72); stage 1 one `cfg` byte (bit s = slot s, bit 7 = on) plus one Custom Menu row via #89 / #92, or an Fn value via #28 | owner; FR2 prefers no stock setting |
| D4 | Buffered-path test: the v25 slot record enable word, or VH 0x6F1B3EC0 (calling convention not read here) | read VH's prologue before the builder; static |
| D5 | With #27 (more than six looks) a frame needs the slot refilled (APPLY + cache clear 0x6F1F74F7) per frame; **out of scope**, the list holds the six slot looks only | #27 |
| D6 | A rejected (buffered) list entry: skip the frame (keep the current look) or end the list | owner; skipping makes duplicates of frame 0 |
| D7 | Where the hook runs relative to the second file of a RAW+JPEG step (k repeated for RAW and JPEG, or doubled) | camera F2 plus a static trace of 0x6F570C73 |
| D8 | Version digit and the build names `e-p1-v26-fbkt-probe` / `e-p1-v26-fbkt` | owner |

## 7. Tests before the camera

1. **Builder** `research_notes/E-P1 film bracketing/build_fbkt.py` + pytest `test_build_fbkt.py` (pattern of `build_sa.py` and the #90 builder): op list = v25 ops + rows 1-3 only (and row 4 in stage 1); every `expect` asserted (the 5 stock bytes at 0x6F570B85, 0xFF over 0x6F333700-0x6F3337FF in stock and every base op); no overlap with any `builds/*.json` op or README range; both rel32 recomputed from the final thunk address; refusal on another base; CLI test; `python3 -I tools/make.py builds/e-p1-v26-fbkt-probe.json` differs from v25 only at the listed ranges.
2. **Simulator** (`mn10300-elf-run`, rig of `E-P1 screen aids/test/`): fakes of `0x6F570CDF` (records a0, a1, d0 and the ctx bytes it sees), the getter `0x6F1C0401`, the slot tables (`SETU`, `C2S`). Cases: `FBKT = 0` or k = 0: the stolen call runs with registers and ctx unchanged (byte-identical); k = 1..6 writes ctx 28216 / 28218 / 28206 / 28232 / 28224 / 28238 / 28239 exactly; override byte 0x80 falls back to the getter value; an unknown or buffered code writes nothing; list end; d2 / d3 / a2 / a3 / sp preserved; the thunk returns to 0x6F570B8A with the call's result registers as stock.
3. **Mutation**: throwaway text mutator over `fbkt.s` (flip every branch, change every constant: 28216, 28218, 28206, 28232, 28224, 28238, 28239, 69, 0x80, the list index math) against the simulator tests; `mutmut` over `build_fbkt.py` as in `tools/pyproject.toml` (expect >= 95 %). Report the score and every survivor as a missing test or an equivalent mutant (say why).
4. **CRAP**, threshold 30: `film_step` complexity about 8, builder functions <= 5 (derived from simulator coverage; no maintained CRAP tool for asm).
5. `python3 -I tools/release_check.py` on the build; read the file back through the uncached alias before flashing (A1 of #90).
6. Merge check with `tools/merge_specs.py` against `e-p1-v26-fl08` + `sa-both2` + `ar6bx`: 0 conflicts expected (no shared byte).

## 8. Camera test checklist (owner)

Set up: tripod, fixed scene, card with `LOOKS/ART1.LUT`-`ART6.LUT` (**no vignette** in the looks under test: ART 1, 3, 4 with distinct colour), quality RAW+JPEG and later JPEG only, language English. After every step copy the card back and run `tools/photo_check.py`. Steps E0-E3 run on **`e-p1-v25` or v26 as shipped** (no build) and decide D0.

| # | Do | Pass if |
|---|---|---|
| E0 | P, Natural, quality JPEG, drive single, MENU > Bracketing > WB BKT = 3F; one shutter press; note shutter sounds and time; list the files | **one** exposure (one shutter sound and mirrorless readout), 3 JPEGs with different white balance. Repeat with RAW+JPEG: count RAW and JPEG files (answers D2). If it is three exposures, stop: route W is dead |
| E1 | Same, Picture Mode = a direct-path look (pm 7 = ART 1 code 70), then pm 9 / 10; JPEG only, then RAW+JPEG | 3 valid JPEGs per press; RAW sizes normal (not 1,449,472 B); no hang. With a buffered look (pm 8, 11, 12) note what happens (expected risk, F4) and **do not repeat if it hangs** |
| E2 | Bracketing with a film look: drive menu | sequential still greyed (guard), BKT available in P/A/S/M, greyed in ART (F2) |
| E3 | AE BKT 3F with a film look in single drive: three presses | normal files; one exposure per press (confirms AE BKT = exposures) |
| F1 | `e-p1-v26-fbkt-probe`, constant list 70 / 71 / 72, P, Natural, WB BKT 3F, JPEG only: one press | 3 JPEGs: frame 0 Natural, frame 1 and 2 with ART 1 / 3 look (compare with single shots of those looks); WB equal across the three; `exiftool -ArtFilter -ImageDescription` per file shows the frame's own look |
| F2 | RAW+JPEG, same | note files; the RAW is intact (`photo_check` 0 errors, size normal); no truncation |
| F3 | Current look = pm 7 (ART 1), WB BKT 3F | frame 0 = ART 1, frames 1, 2 = the other list entries (not a duplicate of ART 1) |
| F4 | WB BKT 5F and 3F x 3F (9 frames) | list wraps or stops as designed; no hang; time noted |
| F5 | FILM BKT off (stage 1 flag 0 / stock build), WB BKT 3F | stock WB steps, byte-identical behaviour to E0 |
| F6 | Time and memory: a 9-frame bracket, then immediately a normal photo, a burst in Natural, then power off and on | no hang, normal files, drive and Picture Mode unchanged after the power cycle |
| F7 | Cancel / half-press during the bracket; battery cover is not to be opened | no half file; if a keypress during BUSY is ignored, record it |
| F8 | Card full (fill file, 30 MB left), one 3-frame bracket | stock "card full" handling, no hang, earlier frames intact |
| F9 | Dial to ART 1-6 and SCN, iAUTO, movie, with FILM BKT on | stock behaviour (Bracketing greyed in ART; the hook never changes a frame there because WB BKT is unavailable); nothing else changes |

Record in the issue: stock / build sha256, file lists, exiftool lines, times, anything that failed. Stage P passes if F1, F3, F5, F6 pass.

## 9. Regression list

Rows 1-13 of `docs/camera-checklist.md`; film looks in P/A/S/M and ART unchanged; stock WB BKT and AE BKT with stock looks; bursts blocked with a look, allowed with Natural; peaking, zebra, Fn menu; playback, RAW DATA EDIT (command 130 untouched); RAW+JPEG; `tools/photo_check.py` 0 errors on every new file; stock restoration.

## 10. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| WB BKT is not one exposure | route W dead | U (E0) |
| The frame loop develops buffered looks from a buffer the RAW write also uses (F4) | truncated RAW, hang | U (E1); the build lists direct-path looks only |
| **Existing hole:** stock WB / AE BKT with a **buffered** look in P (pm 8, 11, 12) is not covered by the burst guard and may truncate RAWs the same way | corrupt RAW on a stock-feature path | U (E1); if confirmed, a Bracketing rule (data, like 2053) is a separate fix |
| Stub reads a stale ctx field a look also sets (maker-note / ImageDescription copies) | wrong look name on a frame | I (F1 reads exiftool) |
| RAW+JPEG doubles frames (F6): the hook sees k twice | duplicate looks or a skipped look | U (E0, D7) |
| Register frame of the stolen call wrong | crash on the first bracket | I; simulator + disassembly of the patched copy |
| Camera freezes in the REC task | needs battery out | stock recovery |

Rollback: hold OK at power-on with `e-p1-v25` or the stock file alone in `DCOLYMP` (the updater path 0x6F1BB018 is untouched). The hook is in the capture task, not the boot or updater code. Set WB BKT to OFF before flashing other firmware.

## 11. Overlap with other issues

| Issue | Overlap |
|---|---|
| #25 / #112 / #113 (slot limits, WB tint, vignette for ART 2 / 5) | more slots become direct-path and tinted; the buffered test (D4) must follow #113's gates; WB tint applies per frame (F8) |
| #27 / #119 / #26 | more than six looks need a slot refill per frame (D5); out of scope |
| #90 | `film_step` is a pipeline-adjacent writer of ctx[28216]; it must be listed in the #90 contract (G1) as the third writer after seg A 0x6F2181A5 and seg B 0x6F5531E5 |
| #91 / FL-08 (#16) | per-frame ImageDescription and maker note (F12) |
| #92 / #89 / #28 | stage 1 only: one `cfg` byte and one row or Fn value |
| #98-#103 | stages at the #90 seam run in the frame develop for the stepped code (if the post-pass runs per frame: U, F11); add one bracket run to their camera steps |
| #105 / #106 | siblings (section 3.4); share nothing in code |
| #110 | independent; the guard stays |
| #82 / #81 (focus bracketing, interval) | a different bracket type; no shared site |

## 12. For `docs/specs/README.md` (the coordinator adds these; this spec writes no other file)

Clash index:
- **Still frame loop hook (#107, `issue-107-film-bracketing.md`):** the capture task's per-frame prep 0x6F570B40 calls `0x6F570CDF` at **0x6F570B85** (5 B, block-0 0x3DF765); #107 replaces it with a `jmp` to a thunk at 0x6F333700 that makes the same call. Nobody else may hook 0x6F570B85 or the loop call 0x6F571AA8. **`film_step` writes ctx[28216] / ctx[28218] / ctx+28206 / +28224 / +28232 / +28238 / +28239 per frame**: add it to #90's list of ctx[28216] writers.
- **Bracketing is not covered by the burst guard (#107 F3 / F4):** stock WB / AE BKT with a buffered film look in P may truncate RAWs like the 2.3 bursts; camera E1 decides whether a rule for item 2215 is needed.
- **Free run 0x6F333700-0x6F3337FF** is inside #66's D7 and #83's D1 proposals: #107 takes 256 B of it.

Claimed free space (add to the table):

| Range | Spec |
|---|---|
| 0x6F333700-0x6F3337FF (256 B budget, about 200 used: `FBK` thunk, `film_step`, 6-byte `LIST`, 1-byte `FBKT`; no RAM; 5 B patch at 0x6F570B85; no element, setting, text, Fn value or palette entry in stage P; stage 1 adds one `cfg` byte via #92) | #107 film bracketing (`e-p1-v26-fbkt-probe`, `e-p1-v26-fbkt`; **conditional on camera test E0**) |

## 13. Effort

Static research done. Camera E0-E3 on the shipped build: S. Stage P (`fbkt-probe`): M (about 200 B of asm, builder, simulator rig, one camera session). Stage 1 (list in `cfg`, one menu row): M more, mostly #92 / #89 plumbing. Route R: L, not recommended until E0.
