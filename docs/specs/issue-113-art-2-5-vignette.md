# Spec: issue #113 (FL-18b) vignette for looks in ART 2 and ART 5, build `e-p1-v26-artvig`

Written 2026-12-09 from static research. Nothing here is built or camera-tested. Labels: **V** read from the bytes (address given) or from a camera-passed
research note (cited), **I** inferred, **U** needs a camera measurement. "Decide before build" items (section 4) are open choices, not guesses.
Block-0 offset = address - 0x6F191420. Stock = `OLY_E_068_1402_0000_0000.BIN`. Base = `builds/e-p1-v25.json` (193 ops, pinned 2.5; the part convention for
`tools/merge_specs.py`). Applied with `tools/make.py`'s `apply` in memory (2026-12-09) on v25, v26, `ar6bx`, `artmenu2`, `sa-both2` and `v27-probe1`: every `expect` matches,
no byte is written twice, `verify` is clean, and v25 + the three ops of 3.1 differs from v25 in 58 bytes. Nothing was written to `builds/`.
Prior art: `research_notes/E-P1 SD loader/vignette.md` (the design and the stubs), `buffered-path.md`, `bodies/e-p1/NOTES.md` (2026-12-05 rows rc2, rc4, rc5),
`issue-25-art-slot-limits.md` (L3, stage B), `issue-112-wb-tint-art-slots.md` and `issue-111-art-matrix.md` (siblings; same shared builder), `issue-90-image-pipeline-api.md`
(F7-F10, seam 0x6F56F9F0, R0), `issue-119-lut-card-standard.md` (DESC), `issue-98-grain-amount.md`, `docs/look-files.md`. #24 (closed) delivered the 2.3 vignette for ART 1, 3, 4, 6.

## 0. Verdict

**Feasible for single frames, effort S for the build and M for the camera proof.** v25 already carries everything except the two switches: the vignette stubs TS 0x6F1B3F7E
and TG 0x6F1B3F88 (which run Pin Hole's own vignette tail on a Soft Focus or Grainy frame), the slot records for ART 2 and ART 5 (0x6F1B3AC0, 0x6F1B3D00), the loader path
(DESC vignette field set for all six slots) and RECTAB. The two call sites S 0x6F56F89A and G 0x6F56FB15 are stock in v25 (V, bytes). The 2.3 builds rc1-rc3 had plain
`jmp TS` / `jmp TG` there; rc4 took them out because TRI-X bursts hung and burst RAWs were truncated (NOTES 2026-12-05, cause **U**).

This spec patches S and G through two **gated** stubs (54 B in a free pocket). With no vignette in the slot, the stub runs the stock call, so a slot without a vignette file is
stock again (not rc2's "vignette off" exit). Only a slot whose file sets flag bit 3 enters the vignette tail. Bursts stay blocked (#8, ST-07), so the 2.3 hang does not apply
to this build, but a camera proof of single frames with the vignette **on** in ART 2 and ART 5 has never been made (U, section 6). The vignette is **photos only**; live view
never shows it (L10, unchanged).

This is #25 stage B's L3 and the `--vignette` flag of the shared ART builder `research_notes/E-P1 SD loader/artslots/build_artslots.py` (not written yet; #111 and #112 define
`--matrix` / `--wb`). It is not a competing op: it adds three ops (stub, S, G) and does **not** touch the 264 B DESC op at block-0 0x22CE0.

## 1. Goal and acceptance (issue text and #25 AT1-AT4)

Issue: "The per-look vignette works in ART 1, 3, 4 and 6. In ART 2 (Soft Focus) and ART 5 (Grainy) it is ignored ... Needs a vignette apply inside their own post-pass, proven
safe in single frames (bursts stay blocked, #8)."

| Id | Criterion | Pass if |
|---|---|---|
| FR1 | A look's vignette (flag bit 3, 64 x u16 Q10 at +574) applies in ART 2 and ART 5 stills, also for Picture Mode 7-12 in P/A/S/M | corner / centre luma ratio with the file, divided by the ratio without it, is within 0.05 of the same quotient in ART 1 or ART 6 with the same table (AT1) |
| FR2 | A slot without a vignette is **stock** | ART 2 and ART 5 with no file or no bit 3: patch means within 2 levels of v25 shots, same save time (stopwatch within 0.3 s), no busy-bar change (AT2) |
| FR3 | Single frames only; bursts stay blocked | sequential drive with a look still takes one photo (checklist row 6) |
| FR4 | ART 2 keeps its glow, ART 5 keeps grain and black and white | ART 5 chroma 0; ART 2 glow measurable as in v25 (AT3) |
| FR5 | No hang, no truncated file | 20 alternating single shots, `tools/photo_check.py` 0 errors on the new files (AT4) |
| FR6 | No new setting, menu entry, file field, flag or loader change | `docs/look-files.md` byte layout unchanged; legacy files load as before |

Non-goals: live-view vignette (L10), bursts (#8, #118), the ART 2 / ART 5 matrix, WB (#111, #112), the ART 5 colour probe and sharpness (#25 stage B L4, L5), more slots (#27).

## 2. How stock and v25 work (V unless marked)

| Fact | Address / value |
|---|---|
| Post-pass dispatcher | 0x6F56EB62: 69/78 -> Soft Focus 0x6F56F72A, 73/82 -> Pin Hole 0x6F56F8A3, 74/83 -> Grainy 0x6F56FA08. Developed image: 0xA1C0D260, YCbCr 4:2:2, **always 4032 x 3024 for Soft Focus and Grainy** (`vignette.md` Q1) |
| Soft Focus end | 0x6F56F893 `bne 0x6F56F89F` (status in d0), 0x6F56F899 `mov a2,a0` (a0 = obj), **site S 0x6F56F89A** `cde8fdf03c` = `call 0x6F56F682,[d2,d3,a2,a3],60` (preview, thumbnail), 0x6F56F89F `exthu d0`, 0x6F56F8A0 `ret [d2,a2],80`. Stock = v25 bytes |
| Grainy end | 0x6F56FB12 `bne 0x6F56FB1B`, 0x6F56FB14 `mov a2,a0`, **site G 0x6F56FB15** `cd6dfbf03c` (same call), 0x6F56FB1A `mov d0,d2`, 0x6F56FB1D `ret [d2,a2],80`. Stock = v25 bytes |
| Preview function | 0x6F56F682 takes only a0 = obj (reads (76,a0) and nothing else from registers; V disassembly), so d1 and a1 are free at S and G |
| Pin Hole tail (the vignette) | 0x6F56F95A aspect crop -> 0x6F56F9D9 `call 0x6F1ED58F` (map build, header cache) -> 0x6F56F9F0 `call 0x6F1ED8FA` (apply, **#90 seam**) -> 0x6F56F9FD preview `call 0x6F56F682` only if status 0 -> `ret [d2,d3,a2,a3],48` |
| v25 vignette module | VH 0x6F1B3EC0, SEL 0x6F1B3ED0 (sets VPTR 0x6F1B3E80 to the slot table when the slot record's enable word is non-zero), TA 0x6F1B3EFA, P 0x6F1B3F0E, **VIG 0x6F1B3F2D**, **TS 0x6F1B3F7E** = `call VIG,[d2,d3,a2,a3],48 ; jmp 0x6F56F89F`, **TG 0x6F1B3F88** = `call VIG,...,48 ; jmp 0x6F56FB1A` (bytes `cdaffff030dc1cb93b00`, `cda5fff030dc8dbb3b00`). VIG sets the struct on its own frame, rebuilds the map every time (the map area is Soft Focus / Grainy scratch), writes w = cw = 4032, h = ch = 3024, applies the aspect crop of ctx[28274], builds, applies, previews, returns d0 (`vignette.md` Q3) |
| Slot records | 0x6F1B3A00 + 192 s, `{u16 enable, u16 table[64]}`, image bytes 0. ART 2 = 0x6F1B3AC0, ART 5 = 0x6F1B3D00 (v25 bytes: all six enable words 0). RECTAB 0x6F1B3E84 maps codes 69/78 -> 0x6F1B3AC0 and 74/83 -> 0x6F1B3D00 (V) |
| Loader | v25 DESC (0x6F1B4100 + 44 s + 28) holds the record pointer for **all six** slots: ART 2 0x6F1B3AC0, ART 5 0x6F1B3D00 (V, v25 bytes). A file with flag bit 3 and a table valid for `chk 574, 64, 0, 1024` sets enable = 1 and copies the table to both aliases (`loader6.s` `DONE`). So **no loader change** |
| UI tests | VH is called by U1 0x6F3D2650 and U2 0x6F3DFB16 and by the three JPEG sites; VH returns 1 for 69/74/78/83 already, so ART 2 and ART 5 already take the buffered UI and encode paths (V) |
| Free pocket | **0x6F1B3F92-0x6F1B3FFF (110 B)** is 0xFF in stock and v25; no op of any `builds/*.json` touches it; no spec names it; no 32-bit word in block 0 points into it in either alias (scan 2026-12-09); the getter stub 0x6F1B4000 follows (V) |
| Stack | the new path nests Soft Focus (frame 80) -> TS -> VIG (48) -> build (80) / apply (72); that is about 80 B deeper than Pin Hole's path (I from the `call` frame sizes). The task's stack size is **not found** (U) |

Evidence from the camera (NOTES 2026-12-05): rc2 (plain TS / TG, vignette off in ART 2 and ART 5) made correct single frames in all slots, ART 1 in colour. TRI-X bursts hung and
the second RAW of every burst was truncated at 1,449,472 B, **also for ART 1 with its vignette** (the full Pin Hole path), so that failure belongs to the buffered path in bursts, not
to the Soft Focus / Grainy exit. rc5 blocks bursts with a film look. **Never tested: a vignette switched on in ART 2 or ART 5.**

## 3. Implementation

### 3.1 Build `e-p1-v26-artvig` (new spec; starts from `builds/e-p1-v25.json`)

| # | Address | Block-0 offset | Stock (v25) -> new | Size |
|---|---|---|---|---|
| 1 | 0x6F1B3F92 (SS, GS) | 0x22B72 | 0xFF -> `fcadc03a1b6fa500c90edde6b63b00f03cdcfcb83b00dcd6fffffffcad003d1b6fa500c90eddcbb63b00f03cdc5cbb3b00dcc5ffffff` | 54 B (budget 62 B to 0x6F1B3FCF) |
| 2 | 0x6F56F89A (site S) | 0x3DE47A | `cde8fdf03c` -> `dcf846c4ff` (`jmp SS`, rel32 = 0x6F1B3F92 - 0x6F56F89A = 0xFFC446F8) | 5 B |
| 3 | 0x6F56FB15 (site G) | 0x3DE6F5 | `cd6dfbf03c` -> `dc9844c4ff` (`jmp GS`, rel32 = 0x6F1B3FAD - 0x6F56FB15 = 0xFFC44498) | 5 B |

Op 1 is the only new code. DESC, loader, RECTAB, VIG, TS, TG are unchanged. The builder computes every rel32 and asserts every `expect`.

**SS** (0x6F1B3F92, 27 B; GS at 0x6F1B3FAD is the same with the ART 5 record and the Grainy return). Entry by `jmp` from S with a0 = obj, sp as stock; only d1 is changed (V, disassembled
on a patched copy with `mn10300-elf-objdump -m am33-2`):
```
SS: movhu (0x6F1B3AC0),d1        ; ART 2 enable word (GS: 0x6F1B3D00, ART 5)
    cmp   0,d1
    bne   ON
    call  0x6F56F682,[d2,d3,a2,a3],60   ; the stock call, 7-byte dd form
    jmp   0x6F56F89F                    ; GS: 0x6F56FB1A
ON: jmp   TS 0x6F1B3F7E                 ; GS: TG 0x6F1B3F88; TS / TG: call VIG, jmp back to the same return point
```
Bytes SS: `fcadc03a1b6f a500 c90e dde6b63b00 f03c dcfcb83b00 dcd6ffffff`. Behaviour: enable = 0 -> the stock call and the stock return point, so the slot is stock (d1 is dead at both
return points: V, 0x6F56F89F and 0x6F56FB1A read only d0 and d2). Enable != 0 -> TS / TG -> VIG, which re-runs SEL for the same code (69/78 and 74/83 map to these two records) and
sets VPTR. The enable test and SEL read the same word through the cached alias (V; the loader writes both aliases).

**Plain variant (D1 = plain):** sites S and G jump straight to TS and TG (`dc` + rel32(0x6F1B3F7E) = `dce446c4ff` at S; `dc` + rel32(0x6F1B3F88) = `dc7344c4ff` at G) and op 1 is dropped.
Those are the rc1-rc3 bytes (V, `builds/e-p1-v23-rc2.json` ops 0x3DE47A, 0x3DE6F5). Zero new bytes, but a slot without a vignette then takes VIG's "off" exit, which is the rc2 suspect (I).

### 3.2 Data formats and text

No change. File layout: `docs/look-files.md` (+574, 64 x u16 Q10 gains, 0..1024, non-increasing, entry 0 = centre, entry 24 = the crop corner at every aspect; V). No setting, no menu entry,
no element id, no Fn value, no text, no palette entry, no RAM. After the camera pass (not before): `docs/look-files.md` slot table rows ART 2 and ART 5 lose "(vignette ignored)",
README note "ART 2 and ART 5 ignore a vignette" and the 2.3 line "vignette (ART 1, 3, 4, 6)" change, and the PENluts capability list.

### 3.3 Merge with the siblings

| Shared item | Rule |
|---|---|
| Builder | `--vignette` flag of `build_artslots.py` next to `--matrix`, `--wb`, `--art5`: it emits ops 1-3 only. `artvig` = base v25 + `--vignette`, for the isolated camera test; `artslots` = all flags. Merge order as #112 3.3: #119's loader op first, then the DESC fields (this part needs none) |
| Sites | S 0x6F56F89A and G 0x6F56FB15 (5 B each) are written only by #113 / #25 stage B. #98 (site 0x6F56FAB0, 11 B, `gr_still`) and #99 (hook 0x6F56FB20, 6 B) are inside Grainy but do not overlap 0x6F56FB15-0x6F56FB19 (README, V). #90 writes only the seam 0x6F56F9F0, which ART 2 / ART 5 reach once S / G are patched (F9); **#90 R0 then also routes ART 2 / ART 5 stages through this path** (a look with a stage and no vignette sets enable = 1 and a flat table), so #113 is the prerequisite of #90 D8 |
| Free space | pocket **0x6F1B3F92-0x6F1B3FCF** (62 B budget, 54 used). **Does not use** #25's 0x6F1B2300-0x6F1B25FF (#111 / #112 / L5 stub), nor 0x6F1B2400-0x6F1B24FF (held for #25 L5) |
| #65 aspects | the crop switch in the tail covers ctx[28274] = 2-9 as stock (V); what 5:4 / 21:9 / XPAN do there is **U** and is the same for ART 1, 3, 4, 6 (step 11) |
| #105 | the in-camera RAW edit reaches the same dispatcher (0x6F575334), so an edited ORF with ART 2 / 5 gets the vignette (I; informational) |
| #26 / #27 | a reload or APPLY writes the same slot records (V, `loader6.s`); nothing to change |

README lines for the coordinator (not edited here):
- "Claimed free space": `| 0x6F1B3F92-0x6F1B3FCF (62 B budget, 54 B used: SS / GS gate stubs; no RAM, no element, setting, text, Fn value or palette entry); sites 0x6F56F89A and 0x6F56FB15 (5 B each, block-0 0x3DE47A, 0x3DE6F5) | #113 vignette for ART 2 and ART 5 (`e-p1-v26-artvig`, `--vignette` of the shared ART builder) |`
- Clash index: "**#113** writes only the two jmp sites S 0x6F56F89A and G 0x6F56FB15 and the 54 B pocket 0x6F1B3F92-0x6F1B3FC7; it calls v25's TS 0x6F1B3F7E / TG 0x6F1B3F88 unchanged, and does not touch #25's 0x6F1B2300-0x6F1B25FF (incl. the held 0x6F1B2400-0x6F1B24FF), the DESC op 0x22CE0, #90's seam 0x6F56F9F0, #98's 0x6F56FAB0 or #99's 0x6F56FB20. #90 R0 depends on it for ART 2 / ART 5."

## 4. Decide before build

| # | Decision | What decides it |
|---|---|---|
| D1 | Gated stubs (recommended: vignette-off slots are stock, so a user with no vignette file carries no new risk) or plain `jmp TS` / `jmp TG` (rc1-rc3 behaviour, 0 new bytes) | owner; the camera step 3 compares both only if the gated build hangs |
| D2 | Pocket 0x6F1B3F92-0x6F1B3FCF (recommended, next to VIG) or a sub-range of the held 0x6F1B2400-0x6F1B24FF (e.g. 0x6F1B2480-0x6F1B24FF; leaves 0x6F1B2400-0x6F1B247F for #25 L5) | coordinator; the pocket has no other claimant (scan) |
| D3 | Ship in 2.8 only after the "on" proof (steps 3-9), or ship the code with the README still saying "ART 2 and ART 5 ignore a vignette" | owner after the camera pass |
| D4 | Time per shot: ART 5 (grain, mono) and ART 2 (glow) already take the longest saves; a vignette adds the map build (about 95 M instr) and the apply (about 130-150 M instr) at **12 MP always** (`vignette.md` Q4; clock U) | measured in step 8; if above the owner's limit, document "ART 2 and ART 5 vignette saves slowly" (as ART 1 / 6 today) |
| D5 | Version digit (v25 start-up stub op 3 at 0x6F1B1A00, block-0 0x205E0, #25 D5) | owner |
| D6 | Base: v25 (part convention) or v26 (released); both apply (V) | coordinator |
| D7 | What the vignette radius does for #65's aspects (5:4, 21:9, XPAN) in all slots | U, step 11; not a blocker |
| D8 | Whether to enlarge the check to a stack canary (#90 canary region) if a hang appears | only if step 9 fails |

## 5. Tests for the builder (before any flash)

1. Builder (pattern of `build_arfilm` in #65, flag `--vignette` of `build_artslots.py`): reads `builds/e-p1-v25.json` (or the chosen base), asserts the 0xFF run of the pocket in stock and in every base op, asserts `expect` of S and G, computes the rel32 values and the two enable-word addresses from the DESC bytes (not constants), refuses overlap with #25 / #111 / #112 ranges, writes `builds/e-p1-v26-artvig.json` (no pin).
2. pytest `test_build_artslots.py` additions: op list = base + 3 ops; stub disassembles (`mn10300-elf-objdump -m am33-2`) to the listing in 3.1; S lands on SS, G on GS; SS / GS exits land on 0x6F56F89F / 0x6F56FB1A / TS / TG; the call target is 0x6F56F682 with frame 60 and regs `d2 d3 a2 a3`; `tools/make.py` output differs from the base only at the three runs; applies on v25, v26 and the v26 parts; refusal on another base; `merge_specs.py` of `artvig` + `artwb` (+ `artmat`) gives `artslots` byte for byte; CLI test; the plain variant differs only in ops 1-3.
3. **Simulator** (`mn10300-elf-run`, rig as #112 section 5 item 3): enter SS and GS with the enable word 0 and 1 and every other value 0..0xFFFF (the test is `cmp 0`); recorders at 0x6F56F682, TS and TG; check which one runs, that d2 d3 a2 a3 and sp are as on entry, and that the return label is the right one. The simulator traps on `call ..,[d2],N` in this setup (#112 finding b): use stubs for the recorders and a harness label for the return.
4. **Mutation:** builder with `mutmut` as in `tools/pyproject.toml`, expect >= 95 %. Stubs: text mutator over the `.s` (drop each instruction, flip `bne` to `beq`, change each address and the compare constant, swap SS / GS addresses). Expect no survivor; any survivor is classified as missing test or equivalent in the report.
5. **CRAP**, threshold 30: builder functions <= 5 each (they only splice and assert); SS and GS complexity 2 (one test), full coverage by the simulator cases. Report the numbers with the build.
6. Whole-image check: `python3 -I tools/release_check.py` style apply + verify; diff against the base = the three runs in 3.1.

## 6. Camera test checklist (owner)

Set up: English, RAW+JPEG, L, tripod, fixed light, a flat evenly lit wall (so the corner / centre luma ratio reads the vignette), flash from v25 with OK held. Make the files with the snippet in `docs/look-files.md`, neutral linear curve, flag bit 3 only, named by slot:
**T1** = the stock Pin Hole table (`1024 1024 1024 1023 1012 994 967 931 888 840 786 729 668 605 540 474 409 347 288 233 184 140 102 71 47 31 20 15 12 11 10 9 8 8 7 7 6 6 5 5 5 4 4 4 3 3 3 3 2 2 2 2 2 2 1 1 1 1 1 1 1 1 1 1`, corner 47, strong); **T2** = a gentle table (entry 24 = 512, linear in r^2 from 1024). Same table in ART 6 (the reference, V on camera in 2.3) and ART 1. Measure corner (mean of a 5 % patch in each corner) / centre (5 % patch) luma with Pillow. **Q** = ratio with file / ratio without file, same scene.

| # | Do | Pass if |
|---|---|---|
| 0 | MENU > FIRMWARE | BODY shows the new digit |
| 1 | **No files.** One shot each in ART 1-6, in P with Natural, and in P with the TRI-X look | each slot as v25: patch means within 2 levels; **save time within 0.3 s of v25** for ART 2 and ART 5 (stopwatch); ART 1 in colour; no hang (FR2) |
| 2 | **T1** in ART 6 and ART 1 (reference), shoot the wall | Q recorded for each; equal within 0.05 (2.3 behaviour) |
| 3 | **T1** in ART 2, single frame, 4:3 | photo, rec view and playback thumbnail show the vignette; **Q within 0.05 of the ART 1 value** (the lens falloff cancels in Q); the glow is still there (edge of a high-contrast patch as soft as in step 1); colour as step 1 (HSV saturation within 3) |
| 4 | **T1** in ART 5, single frame | ART 5 stays mono (chroma 0, R = G = B within 2 levels); **Q within 0.05** of the reference; grain visible (std of a flat patch at the centre within 25 % of step 1); no hang |
| 5 | **T2** in ART 2 and ART 5 | Q follows the gentler table (about the table's corner gain, luma not linear: compare with ART 1 + T2) |
| 6 | ART 2 and ART 5 at L, M, S (RAW+JPEG) | JPEG and ORF complete; `tools/photo_check.py` 0 errors; Q within 0.05 at every size |
| 7 | ART 2 and ART 5 at 4:3, 3:2, 16:9, 1:1 | Q within 0.07 of the ART 1 value at the same aspect (the corner is entry 24 at every aspect, V) |
| 8 | Stopwatch: ART 2 and ART 5 with T1, shutter to lamp off, three shots each; and ART 6 for scale | times recorded (**U** gives the CPU cost, D4); no watchdog reset; compare to ART 6 |
| 9 | **Order test** (checklist row 4 with files): ART 5, ART 2, ART 6, ART 1, ART 2, ART 5, ART 1, ART 3, ART 4, then 20 alternating shots ART 2 / ART 5 / ART 1 / ART 6 | every slot keeps its own look and its own Q; ART 1 in colour; **no stale vignette** (an ART 3 shot after an ART 2 shot has Q of ART 3's file); no hang, no frozen screen; `photo_check` 0 errors on all files |
| 10 | Picture Mode TRI-X and the ART 2 look in P, A, S, M with the files | same Q as the slots; same save behaviour |
| 11 | With `e-p1-v26-ar6x`'s aspects merged (if available): 5:4, 21:9, XPAN in ART 1 and in ART 5 with T1 | record where the corner falls; informational (D7) |
| 12 | Burst / sequential in ART 2 and ART 5 with files, and with a film look in P | still one photo per press (FR3) |
| 13 | Live view in ART 2 and ART 5 with files | unchanged from v25: no vignette, same frame rate, no flicker |
| 14 | In-camera RAW edit of an ART 2 / ART 5 shot; power off and on | note whether the edit applies the vignette (I); slots kept after restart |
| 15 | `docs/camera-checklist.md` rows 1-13 and `tools/photo_check.py` | all pass; row 4 order ART 5, ART 2, ART 6, ART 1: **ART 1 in colour** |

If step 3 or 4 hangs or truncates: record the shot, battery pull, and test the plain variant (D1) only to see whether the gate matters; do not ship either.

## 7. Regression list

Rows 1-13 of `docs/camera-checklist.md`; ART 1, 3, 4, 6 vignette (Q unchanged against v25, TA / P / VIG / SEL untouched); stock Pin Hole look; ART 2 glow and ART 5 grain / mono without a file; bursts blocked
with looks and working with stock picture modes; vignette map cache across aspect and size changes (P stub); film-name EXIF (FL-08); WB / matrix slots (#111 / #112 sites untouched); peaking and Fn menu (2.5 / 2.6);
aspects; in-camera RAW edit; live view in every slot (no change). Not modified here: VH, SEL, TA, P, VIG, TS, TG, the loader, DESC, the route-A stub 0x6F1B2200, the settings getter stub 0x6F1B4000, the pipeline seam 0x6F56F9F0.

## 8. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| Vignette "on" path in ART 2 / ART 5 never camera-tested | hang or corrupt image on the first shot with a file | I; rc2 proved the Pin Hole tail in ART 1 / 3 / 4 / 6 and the preview-only exit of TS / TG for Soft Focus and Grainy; steps 3-4 are the proof |
| Stack about 80 B deeper than Pin Hole's path | overflow in the still task | U (stack size not found); step 9 (20 alternating shots) |
| 12 MP map build + apply on every ART 2 / ART 5 shot with a file | slow save (more than ART 6 at M / S because the buffer is always 4032 x 3024), watchdog | U; step 8 |
| Map area (0xA33E4A60, 3 MB) is Soft Focus / Grainy scratch; cached map lines may write back over the next scratch | glow or grain artefacts in the next ART 2 / ART 5 shot | I (the same pattern as stock Pin Hole -> Soft Focus, which works); step 9 checks Q and the glow after a vignette shot |
| Cache key 0x602682F0 / F2 / F4 | a Pin Hole / ART 1 shot after an ART 2 vignette shot reuses a stale map | I: key = last code (69 / 74), differs from 70 / 73 / 71 / 72, P rebuilds; step 9 |
| Burst with a vignette | hang, truncated RAW (rc2) | blocked by 2.3 (rc5) and by stock in the ART dial; do not unblock bursts with this build |
| Stub bytes wrong | hang on the first ART 2 / ART 5 shot, with or without a file | I; disassembly + simulator before flashing; FR2 step 1 |
| #90 R0 sets enable = 1 for ART 2 / ART 5 looks with a stage | cost of a flat vignette in those slots | by design; #90 C4 measures it |

Rollback: hold OK at power-on with v25 / v26 alone in `DCOLYMP`; the sites are pipeline code, not the updater path (0x6F1BB018, V). Set Picture Mode to a stock entry before flashing other firmware.

## 9. Effort

S to build (54 B, two 5-byte sites, one builder flag, one simulator test, no loader, no menu, no text). M for the camera proof (steps 3-9; the "on" path has never run). Starts from `builds/e-p1-v25.json`; shares the builder with #111 / #112 / #25; depends on nothing; #90 D8 depends on it.
