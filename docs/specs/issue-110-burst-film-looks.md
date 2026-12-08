# Spec: issue #110 (AP-13), bursts with film looks: lift the guard for direct-path looks only; build `e-p1-v26-burst` (stage 1); buffered looks stay blocked (stage 2 = defer)

Issue: https://github.com/Ilia/pen-ep-mods/issues/110 (AP-13, P3, "Feasibility investigation; implementation conditional on evidence"). Date 2026-12-09. Static research: nothing built, nothing flashed, no repo file written except this one.
Labels: **V** read from the bytes / code (address given) or a cited camera-passed note, **I** inferred, **U** needs a camera measurement or an owner decision.
Block-0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Stock = `OLY_E_068_1402_0000_0000.BIN`. Base = `builds/e-p1-v26.json` (release 2.6, 406 ops, pinned; it contains the v25 burst op). New spec, never an edit of an existing one.
Read for this spec: `README.md`, `TODO.md`, `bodies/e-p1/NOTES.md` (2026-12-05 rows), `docs/camera-checklist.md`, every file in `docs/specs/` (pulled 2026-12-09 at 4ba2a8c) and the README clash index, notably #25, #90, #105-#107, #113, #118; `research_notes/E-P1 art filters in PASM/burst-block.md`, `E-P1 SD loader/vignette.md` + `buffered-path.md`, `E-P1 performance/README.md`. Stock re-disassembled for the memory map and the sequential flag.

## 0. Verdict

**Partly feasible. Direct-path looks (ART 1 / 3 / 4 slots without a vignette, and the P/A/S/M Picture Modes that map to them) can burst: build stage 1 (effort S-M), gated by one no-build camera test. Buffered looks (Soft Focus, Grainy / TRI-X, Pin Hole, and any slot with a vignette) must stay blocked: their work buffer is a fixed address inside the burst frame pool. Lifting that needs a RAM-map probe first: defer.**

- **V:** stock itself blocks sequential only for art codes 69 / 73 / 74 (rule table, scan of all 48 rules of item 2053). Codes 70 / 71 / 72 have no rule. Those are exactly the three codes that use the buffered post-pass in stock. The v25 / v26 guard is wider than stock: it adds 12 P/A/S/M rules and 6 ART rules for 70-72.
- **V:** the buffered post-pass writes at **0xA1C0D260**, which is exactly the start of frame buffer 1 of an 8-buffer image pool (section 2, F3-F5). No direct-path code uses that address.
- **I:** the 2.3 truncated RAWs are buffer contention (deterministic: same length in 4 files), not timing. The exact reason for the length 1,449,472 B is **U**.
- **Narrower guard:** "block only buffered looks" is safe in principle and mostly data (stage 1). "Cap the burst depth" is **not** a fix: frame 2 was already hit (section 3).

## 1. Goal and acceptance (from the issue)

| Id | Criterion (AP-13) | How this spec meets it |
|---|---|---|
| FR1 | Research safe sequential capture with film looks; keep the guard until every affected buffer path is proven safe, including vignette | Stage 1 lifts the guard only where the path has no fixed buffer (direct path, no vignette) and keeps it for every buffered path; a vignette slot is caught at capture time (section 4.2). Stage 2 (buffered looks) is not built |
| FR2 | Stock behaviour and stored settings kept; no new persistent setting | No new setting, menu row, element, text or Fn value. Natural / stock modes unchanged |
| FR3 | Validate before changing state; safe fallback | The capture stub only ever turns a sequential request into single; on any doubt (code not buffered-listed, VH says 0) it passes the stock value through |
| AT1 | Small controlled sequences with each supported look; full decode of every ORF / JPEG; repeated bursts and cancellation; restore the guard on any failure | Camera steps B0-B6, F1-F10 (section 9). Failure = ship v26's guard (rollback is the pinned v26, section 11) |
| AT2 | Negative / fallback | F3-F5 (buffered looks still blocked, vignette slot gives single) |
| AT3 | Regression | Section 10; `tools/photo_check.py` on every new file |
| AT4 | Evidence | Section 9 table; unrun rows stay open |

Prerequisites named in the issue: ST-06 / ST-07 (#8, closed: the guard), FL-18. Nothing here depends on #105 / #106 / #107.

## 2. Facts

| # | Fact | Address / source | Label |
|---|---|---|---|
| F1 | Drive is composite item 2053. Stock rules 0-2 and 22-24 map sequential (1) and anti-shock sequential (13) to single when `168 == 1` (SCN / ART group) and `35 == 69 / 73 / 74`. A scan of all 48 stock rules finds `35 ==` only for codes 8, 9, 11, 12, 14, 17, 18, 20, 21, 23, 26, 29, 31, 40, 41, 46, 47, 49, 67, 69, 73, 74. **No rule for 70, 71, 72** | rule list 0x6F47D418 (48 x 16 B), entry 0x6F48F808 | V |
| F2 | v26 adds op `0x1A23E0` (block 0; 0x6F333800-0x6F334097, 2,200 B): rules 0-45 stock, 12 new rules (pm 7-12 x anti-shock 0 / 1, conds `[168 == 0, 65 == 0, 261 == a, 174 == pm]`), 6 new ART rules (35 == 70 / 71 / 72 x a), rules 46-47, a 47-entry dependency table (`174 -> 2053`), plus 5 small field edits (0x2FE3EC, 0x2FE3F0, 0x204393, 0x2043A7, 0x2043AA). 66 rules. The 12 + 6 new rules are the whole difference from stock | `builds/e-p1-v26.json`, `burst-block.md` | V |
| F3 | The fixed memory map is built at boot by 0x6F1FFB86. **Group 0 = 8 buffers x 20,231,040 B (0x134B380) from 0xA08C1EE0**, ids 0x0001-0x0008, each with a partner of 129,024 B in group 1 (8 x at 0xADB7A400). Other groups overlay the same base: group 4 (1 x 20.2 MB), group 8 (3 x 12,632,064 B), group 10 (3 x 25,264,128 B). Buffer starts of group 0: 0xA08C1EE0, **0xA1C0D260**, 0xA2F585E0, 0xA42A3960, 0xA55EECE0, 0xA693A060, 0xA7C853E0, 0xA8FD0760 (end 0xAA31BAE0) | disassembly 0x6F1FFB86-0x6F1FFFFF, arithmetic | V |
| F4 | Image handles (1-25) are allocated by `0x6F215151` (by type): types 0, 3, 5 take a group-0 buffer plus its group-1 partner, type 1 takes groups 10 + 11 (3 x 25 MB), type 2 groups 8 + 1. Stock chooses the type from a setting (0x6F350134: setting 0xC222 == 2 gives type 1, else 0). Which type a still capture uses, and in which order group-0 buffers are handed out, is not traced | 0x6F215126, 0x6F215151-0x6F2151FB, 0x6F2155DB | V code, **U** order and type for stills |
| F5 | **The buffered post-pass works in fixed memory.** 0x6F56F47D `mov 0xA1C0D260,d0; mov d0,(0x60268308)` = develop output. It is the start of group-0 buffer 1 (0xA08C1EE0 + 20,231,040, V arithmetic). The 4032 x 3024 x 2 = 24,385,536 B image ends at 0xA334EA60, i.e. **4,154,496 B into buffer 2**. The vignette map 0xA33E4A60 (3,048,200 B, to 0xA36CCD68) is in buffer 2. Grainy's texture 0xA4FA6260 (2,359,296 B) and its expansion 0xA4B26260 (4,718,592 B) are in buffer 3. 0xA1C0D260 appears in exactly 9 `mov` immediates, all in the buffered code: 0x6F56EBD0, 0x6F56EF5E, 0x6F56F47D, 0x6F56F68B, 0x6F56F765, 0x6F56F844, 0x6F56F9E6, 0x6F56FA88, 0x6F56FAE4 (scan of the whole stock image). The direct path (0x6F572495 / 0x6F571C38 / 0x6F574BDE) has none | `vignette.md` Q1-Q2, scan of `p1.dis` | V |
| F6 | v25's `VH` (0x6F1B3EC0, stub in op 0x22AA0) returns 1 for codes 69 / 74 / 78 / 83 and for any art code whose slot record has `enable` (word at 0x6F1B3A00 + 192 s, set by the loader from file bit 3). Only d0 changes; it stores the slot table pointer in VPTR 0x6F1B3E80 as a side effect (harmless: set per shot anyway). Codes 70-72 with the vignette **off** take the direct path; with it **on** the buffered path | v26 op 0x22AA0 (V re-read), `vignette.md` | V |
| F7 | Route-A getter 0x6F1B2200 (drop-in for `call 0x6F1C0401`): `d0 = 0xC011` returns the art code (70 / 69 / 71 / 72 / 74 / 73 for Picture Mode 7-12 in P/A/S/M, the stock code otherwise) | v26 op 0x20DE0 | V |
| F8 | Capture reads the sequential flag at **0x6F218536** (block-0 0x87116): `mov 0x8391,d0; mov 0,a0; clr d1; call 0x6F1C0401,[d2,d3],12` = bytes `dd cb 7e fa ff c0 0c`. Value 1 sets ctx+2388 = 2 and ctx+3306 = 1 (continuous); otherwise both are 0. No art test there. No build op or spec patches this site (#106 / #107 only read it) | 0x6F2184E3-0x6F21857E, scan of every `builds/*.json` (v25 / v26) | V |
| F9 | Camera, 2.3 rc2 (bursts picked with a film look in A mode): **the 2nd and later RAW of every burst is truncated at exactly 1,449,472 B** (0x161E00 = 2831 x 512): PC050687 / 688 / 690 (TRI-X) and PC050692 (ART1 with vignette, 2-frame burst), each after a complete first RAW; the JPEGs have normal sizes (not said whether the pixels were valid). TRI-X bursts of 5-6 frames hung (the Grainy exit bug, fixed in rc4). The first RAW is always complete | NOTES 2026-12-05 | V camera |
| F10 | Same camera rows: single frames in every slot are correct, direct path (ART 3 / 4 / 6 without vignette, ART 1 colour) included. **No camera burst on the direct path with our tables exists.** A stock ART burst on 70-72 was never run either (the row "burst cannot be selected in ART mode", v22, did not say which slot) | NOTES 2026-12-05, `burst-block.md` check 1 | V / **U** |
| F11 | Row predicate 62 for item 2053 (0x6F35E7AA) tests a status bit from 0x6F37BCF5, nothing about the art code; predicate 4 greys the whole row only if every value maps to one (so a row with sequential removed but timers kept stays enabled) | disassembly | V |
| F12 | Free-running timer `get_time()` 0x6F2A4326 exists (#118) and file times have 1 s (EXIF) / 2 s (FAT) resolution; burst rate has to be measured as (N-1) / span over spans of 10 s or more (#118 M6) | `issue-118-performance-probe.md` | V |

## 3. Answers to the four questions

1. **Which looks can burst, at what rate and depth?**
   - Safe in principle (I): codes 70 / 71 / 72 (ART 1 / 3 / 4, and Picture Modes 7, 9, 10 in P/A/S/M) **with the vignette off**. They go through one hardware develop and one encode (F5, F6), the path stock allows sequential on (F1). Our look data changes tables only (curve, wheel, matrix, WB tint, sharpness / saturation / noise), never a buffer (`buffered-path.md` Q1). Our per-shot cost is tens of instructions (#118).
   - ART 6 (code 73) with the vignette off is also on the direct path in v25 / v26 but stock blocks it (it was buffered in stock). Treat as a stage-2 test, keep blocked (D3).
   - Never (until stage 2): 69 (Soft Focus), 74 (Grainy, TRI-X), any slot with a vignette (F5, F6).
   - **Rate and depth: U.** There is no number in the code to read. Expect the stock ART 1 / 3 / 4 rate and depth (I); the measurement is B0 / F1-F2 (section 9). The pool has 8 frame buffers and the stock RAW burst depth is smaller than that (U, B0 measures it).
2. **What truncated the RAWs?** Buffer contention, not timing (I). V: the post-pass writes buffers 1-3 of the 8-frame pool at fixed addresses (F5). I: a burst gives frame 1, 2 ... the next buffers (F4 order not traced), so the post-pass of frame 0 overwrites frames that are still waiting for their RAW write. The first RAW is complete because frame 0 sits in buffer 0, which nothing overwrites (F9). Same length in four files of two looks argues against random timing. **U:** why the cut is at 1,449,472 B (the overlap alone predicts garbage at the start of a buffer, not a cut at 1.4 MB) and whether the JPEG pixels of frame 2+ were valid. Stock Soft Focus / Pin Hole / Grainy single shots work because the pool is otherwise idle; stock blocks their bursts (F1), the same reason.
3. **Is a narrower guard safe?**
   - **Block only buffered looks: yes**, with one runtime part. Codes 69 / 73 / 74 are static (the stock rules plus pm 8 / 11 / 12). Whether a 70-72 slot is buffered depends on the SD look file (vignette bit), which a rules table cannot see. Stage 1 therefore adds a capture-side stub at 0x6F218536 (section 4.2).
   - **Cap the depth: no.** Frame 2 is already truncated (F9), so only "1 frame" is safe, which is no burst. A cap also cannot help the hang of the Grainy exit (fixed).
   - **Buffered looks in bursts (stage 2): not now.** Options, all U: (a) take buffers 0-3 of group 0 out of the pool at boot, which halves the pool and may cut burst depth; (b) move the fixed buffers (9 + about 20 immediates, >= 31 MB free outside the heap needed; the fixed map shows a gap after group 0 but heap use is unknown). Both need a RAM-map dump or a probe build. Defer.
4. **Camera tests:** section 9. B0 needs no build.

## 4. Design (stage 1, `e-p1-v26-burst`)

### 4.1 Rules (data): narrow the v26 op

Rebuild op `0x1A23E0` with the existing builder logic (`research_notes/E-P1 art filters in PASM/burst/burst_block.py`, option `--pm=8,11,12`, `ART_EXTRA = []`): stock 0-45, **6** new rules (pm 8, 11, 12 x a 0 / 1: Soft Focus, Grainy, Pin Hole), stock 46-47, the same dependency table. 54 rules.

| Part | Address | Size |
|---|---|---|
| rules (54 x 16 B) | 0x6F333800 | 864 B |
| conds (6 x 4 x 8 B) | 0x6F333B60 | 192 B |
| dependency table (47 x 12 B) | 0x6F333C20 | 564 B |
| list `{2053, 0}` | 0x6F333E54 | 4 B |
| end | 0x6F333E58 | total 1,624 B (V, `burst-block.md`) |

Effect: Picture Mode 7 / 9 / 10 and ART 70 / 71 / 72 allow sequential again (as stock for ART). Picture Mode 8 / 11 / 12 and ART 69 / 73 / 74 stay greyed (stock rules plus the 6 new). Stock `174 -> 2053` dependency kept, so picking a blocked look in P/A/S/M forces a stored sequential to single at once.

### 4.2 Capture-side stub (code, about 55 B): vignette slots

A vignette slot on 70 / 71 / 72 is buffered (F6). The UI cannot know, so the capture turns sequential into single (D2). The stub also covers 69 / 74 (VH) and 73, so the rules of 4.1 only keep the drive menu honest for the always-buffered looks; the stub is the real guard and is the only part that survives #27 (D7).

```
SEQG (0x6F333E60), entered with the stolen call's frame [d2,d3],12 and d0 = 0x8391, a0 = 0, d1 = 0
  call 0x6F1C0401,[d2,d3],12     ; the stolen read, d0 = sequential flag
  cmp 1,d0 ; bne out             ; only a sequential request is looked at
  mov 0xC011,d0 ; mov 0,a0 ; clr d1
  call 0x6F1B2200,[d2,d3],12     ; art code through route A (F7)
  mov d0,d3
  call 0x6F1B3EC0,[a2],4         ; VH(code): 1 = buffered path (F6)
  cmp 0,d0 ; bne single
  cmp 73,d3 ; beq single         ; Pin Hole stays blocked in stage 1 (D3)
  mov 1,d0 ; bra out
single: clr d0
out: ret [d2,d3],12
```
Natural / stock modes: route A returns the stock code 3-6, VH returns 0, the flag passes through (byte-identical result).

### 4.3 Patch sites

| # | Address | Block-0 offset | Stock -> new | Size | Label |
|---|---|---|---|---|---|
| 1 | op 0x1A23E0 (0x6F333800) | 0x1A23E0 | v26's 2,200 B op -> 1,624 B op of 4.1 (new layout, so every pointer is recomputed; `expect_sha256` recomputed for the new length) | 1,624 B | V layout, I effect |
| 2 | 0x6F48F810 rule count | 0x2FE3F0 | `3000` -> `3600` (v26 had `4200`; stock 48 -> 54) | 2 B | V |
| 3 | 0x6F3957B3 dependency table pointer | 0x204393 | `18aa476f` -> `203c336f` (0x6F333C20; v26 had 0x6F333E60 from its own layout, recompute) | 4 B | V |
| 4 | 0x6F3957C7, 0x6F3957CA (`cmp 46,d2` -> 47) | 0x2043A7, 0x2043AA | `2e` -> `2f`, as v26 | 2 x 1 B | V |
| 5 | 0x6F48F80C rule pointer | 0x2FE3EC | `18d4476f` -> `0038336f`, as v26 | 4 B | V |
| 6 | 0x6F218536 (stolen call) | 0x87116 | `dd cb 7e fa ff c0 0c` -> `dd 2a b9 11 00 c0 0c` (`call SEQG`, rel32 = 0x6F333E60 - 0x6F218536 = 0x11B92A, recomputed by the builder) | 7 B | V bytes, I effect |
| 7 | SEQG | 0x1A2A40 (0x6F333E60) | 0xFF -> code of 4.2 | budget 96 B (about 55 expected) to 0x6F333EC0 | I |

Rows 2-5 repeat v26's field edits with the new count and pointers; the builder asserts every stock byte. Everything else is v26 byte for byte.

## 5. Free space and clashes

Checked 2026-12-09 after `git pull` (4ba2a8c), every file in `docs/specs/` and the README read.

- **No new range is claimed.** The new code sits in the tail of the burst op's own range (0x6F333800-0x6F334097, owned by the v25 / v26 burst block, V from `builds/e-p1-v26.json`). The op shrinks by 576 B (0x6F333E58-0x6F334097); stage 1 uses at most 96 B of that (0x6F333E60-0x6F333EBF) and **returns 0x6F333EC0-0x6F334097 (472 B) as free** (0xFF after the build; check no `builds/*.json` op starts there: the next op starts at 0x6F334100).
- Not touched: 0x6F333700-0x6F3337FF (#107), 0x6F333200-0x6F3336FF (#66 / #71 / #50 / #106 split), 0x6F1B5F00 screen aids, 0x6F334200 s0 run, the seg A tail 0x6F4BE850-0x6F4CFFFF, RAM 0x6F5CC830+. No RAM, setting id, element id, text id, Fn value or palette entry.
- **#27 clash (D7):** both rebuild the burst op and the five rule fields; #27's text says it frees 0x6F333800-0x6F334097. If #27 lands, SEQG moves to a 96 B claim in that freed range (same offset is fine: nobody else claims it).
- **Hook sites:** 0x6F218536 (new, only #110). The frame-loop hook 0x6F570B85 and the loop call 0x6F571AA8 are #107's; #110 does not touch them. Rule-table edits are the same five fields v26 already edits (#110 only changes their values), so a merge with #28 / #89 / #66 must carry the new values, not v26's.

## 6. Decide before build

| # | Decision | What decides it |
|---|---|---|
| D0 | Is stage 1 worth building? | Camera B0 (no build, `e-p1-v22`: ART 1 / 3 / 4 stock sequential: selectable, RAWs full size, rate and depth) and the #118 rule (S3: only if M6 shows a gain worth it) |
| D1 | Scope: ART 1 / 3 / 4 and pm 7 / 9 / 10 only (this spec) | owner |
| D2 | A vignette slot on 70-72: silent single shots (stub; the UI still offers sequential) vs. the loader greying the drive rule (loader pokes the 6 cond words of the 70-72 rules when the vignette is off; 40 B in a loader that is near its limit; failure-safe polarity). Default: the stub | owner |
| D3 | ART 6 / pm 12 (code 73) without vignette: direct path, stock-blocked. Allow after a camera burst test (stage 1b: 2 rules fewer) | camera F6 |
| D4 | Stub side effect of VH on VPTR (harmless, F6) vs. an inline slot-enable read through RECTAB 0x6F1B3E84 (18 B more) | implementer; read VH's frame first |
| D5 | Bracketing and quick successive single shots with a buffered look are **not** covered by the guard (same root cause; #107 F3 / F4). Out of scope; B5 below measures it | owner after B5 |
| D6 | Stage 2 (buffered looks) | needs a RAM-map dump (heap base, free ranges) and F9's cut length explained; defer |
| D7 | **#27 (more film looks) also rebuilds op 0x1A23E0 and the same five rule fields** (count 66 -> 114, dependency table moved to static data at 0x6F4BF000, "nobody else may edit them"). Under #27 the Picture Mode -> art code table `TBL[30]` is filled at run time, so no static pm rule can tell a direct-path look from a buffered one. Merge rule proposed: #27 builds the rule table; #110 gives it the policy (no pm rules, no 70-72 ART rules; stock ART rules only) and contributes SEQG, which then is the only guard for P/A/S/M looks (UI keeps offering sequential, capture gives single). If #110 lands first, #27 must start from #110's 54-rule layout, not v26's | owner / #27 implementer |

## 7. Tests before the camera

1. **Builder** `research_notes/E-P1 burst film looks/build_burst.py` + pytest `test_build_burst.py` (pattern of `burst_block.py`, whose model already runs on the patched image): every stock byte asserted (the 5 field edits, 0x6F218536, 0xFF over 0x6F333800-0x6F334097 in stock and in every base op except the v26 op it replaces); no overlap with any `builds/*.json` op; rel32 recomputed from the final SEQG address; refusal on another base; `python3 -I tools/make.py builds/e-p1-v26-burst.json` differs from v26 only at the listed ranges.
2. **Rule-engine model (extend the builder's):** for every `(168, 65, 261, 35, 174)` in P/A/S/M, ART, SCN, iAUTO, movie: sequential allowed for pm 1-7, 9, 10 and codes 70-72; blocked for pm 8, 11, 12 and codes 69, 73, 74; anti-shock 13 -> 12 where blocked; bulb rules first; `deps(174) == [2053]`; a v26-versus-new diff test (only pm 7 / 9 / 10 and ART 70-72 change).
3. **Stub simulator** (`mn10300-elf-run`, rig of `E-P1 screen aids/test/`): fakes for `0x6F1C0401` (returns 0 / 1 / 2), `0x6F1B2200` (art code), `0x6F1B3EC0` (0 / 1). Cases: flag 0 passes, VH not called; flag 1 + VH 0 returns 1; flag 1 + VH 1 returns 0; flag 1 + VH 0 + code 73 returns 0; flag 2 passes unchanged; the code passed to VH equals the fake route-A answer; d2, d3, a2, sp preserved; the stolen call's arguments reach the stock getter unchanged.
4. **Mutation:** throwaway text mutator over `seqg.s` (flip each branch, change 1, 0xC011 and the register moves) against the simulator tests; `mutmut` over `build_burst.py` (`tools/pyproject.toml`, expect >= 95 %). Report every survivor as a missing test or an equivalent mutant with the reason.
5. **CRAP**, threshold 30: stub complexity about 5; builder functions <= 6; derived from simulator and pytest coverage (no maintained CRAP tool for asm).
6. `python3 -I tools/release_check.py` on the build; read the file back through the uncached alias before flashing; merge check with `tools/merge_specs.py` against `e-p1-v26-fl08`, `sa-both2`, `ar6bx` (expect only the five rule-table fields to clash with other specs that change them: none today).

## 8. New settings, menu, text, data formats

None. The look file format is unchanged (the vignette bit decides VH, F6).

## 9. Camera test checklist (owner)

Set up: tripod, a fixed bright scene, a fast UHS card **and** an old class-4/6 card (the burst depth depends on the card), LOOKS on the card with the vignette bit **off** in ART 1 / 3 / 4, quality RAW+JPEG (the hard case) and later JPEG only, a phone filming at 240 fps pointing at the card lamp with the sound on. After every step copy the card back and run `tools/photo_check.py` (fully decodes ORF and JPEG). Look at the pixels of frames 2+ of every burst, not just the file list. Any file of exactly 1,449,472 B is a failure.

| # | Build | Do | Pass if |
|---|---|---|---|
| B0 | **`e-p1-no-ibis-peaking-films-v22`** (stock rules, no build needed) | ART dial: ART 1, ART 3, ART 4 in turn: open the drive menu, select sequential, hold the shutter 3 s (RAW+JPEG), then 10 s. Also ART 2, 5, 6 | Sequential is selectable in ART 1 / 3 / 4 and greyed in 2 / 5 / 6 (confirms F1). Every RAW and JPEG decodes, no 1,449,472 B file. Record frames per burst, frames before the slowdown, lamp time. **Decides D0** |
| B1 | v26 as shipped | P, RAW+JPEG, Picture Mode NATURAL, sequential, same two holds | Baseline rate and depth (EXIF spans of >= 10 s, #118 M6) |
| B2 | v26 as shipped | A mode, Picture Mode 7 (ART 1 look), set drive to sequential first, then pick the look | Drive forced to single at once (the guard works) |
| B3 | v26 as shipped, only the existing hole | A mode, Picture Mode 11 (TRI-X, buffered), single drive, press the shutter 4 times as fast as the camera allows (RAW+JPEG) | Record RAW sizes and whether any is 1,449,472 B. If one is, the guard misses quick single shots too (D5); no change to this spec |
| F1 | `e-p1-v26-burst` | P, Picture Mode 7, 9, 10 (no vignette), sequential selectable, hold 3 s then 10 s, RAW+JPEG | Every file decodes (0 errors), no cut RAW, JPEG pixels of frame 2+ equal a single shot of the same look; frames, rate, depth recorded against B1 / B0 |
| F2 | same | ART dial 1, 3, 4, same | Same as F1; rate and depth within the B0 figures |
| F3 | same | Picture Mode 8, 11, 12 and ART 2, 5, 6: open the drive menu; with sequential stored, pick Picture Mode 11 | Sequential greyed; a stored sequential drops to single at once |
| F4 | same, ART 1 look file with the vignette bit **on** | P Picture Mode 7 and the ART 1 dial position: select sequential (allowed), hold the shutter | **One** photo per press, a full RAW, no hang. Drive icon still shows sequential (D2). Record |
| F5 | same, vignette bit off again (edit the file, reboot) | F1 | Bursts work again (no stale state) |
| F6 | same | ART 6 / Picture Mode 12 without vignette | Still greyed (D3). Only if the owner wants D3: an extra build, 20-frame hold |
| F7 | same | JPEG only, RAW only, anti-shock sequential, 2 s / 12 s timers, sequential until the buffer stops; release, wait for the lamp, take a normal photo, power-cycle | Stock behaviour for each; no hang; no half file; Picture Mode and drive as set after the power cycle |
| F8 | same | Natural: burst of 20+ | As stock (checklist row 7) |
| F9 | same | Cancel: half-press and release during a burst; open the card door only after the lamp is off | No half-written file that `photo_check` flags beyond the cut frame |
| F10 | same | Dial through ART 1-6, SCN, iAUTO, movie with a film look stored in Picture Mode | Stock drive behaviour, nothing else changed |

Record in the issue: sha256 of every build and card, file lists, sizes, `photo_check` output, times, anything that failed. Stage 1 passes if B0 (precondition), F1-F5, F7, F8 pass. A failure of F1 or F2 means: ship v26's guard (rollback below) and record the sizes; that is the evidence for stage 2.

## 10. Regression list

Rows 1-13 of `docs/camera-checklist.md`; row 6 changes: with a film look on **in a buffered slot or with a vignette**, one photo per press; with ART 1 / 3 / 4 and Picture Mode 7 / 9 / 10 without vignette, bursts work. Film looks in P/A/S/M and ART unchanged for single shots; peaking, zebra, Fn menu, RAW+JPEG, playback, RAW DATA EDIT, stock restoration. Update README "Notes" and `docs/releases` text for the guard at release time (not in this spec).

## 11. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| A direct-path burst also corrupts RAWs (a second fixed buffer or the writer) | truncated RAWs on 3 more looks | U (B0, F1); the pinned v26 guard is the fix |
| Group-0 buffer order puts frame 1 in a place the direct path also writes | none seen: the direct path has no fixed buffer (F5) | I |
| A vignette slot is enabled while the stub fails to see it (route A returns a non-70-72 code) | buffered burst | I; F4 tests it for ART dial and Picture Mode |
| UI shows sequential but captures single for vignette slots | confusion | by design, D2 |
| Stub frame wrong | crash at the first sequential shot | I; simulator + disassembly of the patched copy |
| Stored sequential + film look from an older build | next dial turn / Picture Mode change fixes it (U whether start-up applies the rules) | U |
| Camera freezes in the REC task | battery out | stock recovery |

Rollback: hold OK at power-on with the pinned `e-p1-v26` (or stock) alone in `DCOLYMP` (updater path 0x6F1BB018 untouched; no boot or kernel code is edited; the stub is in the capture path). Set drive to single before flashing other firmware.

## 12. For `docs/specs/README.md` (the coordinator adds these; this spec writes no other file)

Clash index:
- **Burst guard (#110, `issue-110-burst-film-looks.md`):** rebuilds the v25 / v26 burst op `0x1A23E0` (0x6F333800) from 2,200 B / 66 rules to 1,624 B / 54 rules and patches the sequential-flag read at **0x6F218536** (7 B, block-0 0x87116) to call a stub at 0x6F333E60. Nobody else may patch 0x6F218536. The five rule-table fields (0x2FE3EC, 0x2FE3F0, 0x204393, 0x2043A7, 0x2043AA) change their values in `e-p1-v26-burst`; any merge must use #110's values. #106 / #107 only read the flag.
- **#27 and #110 both rebuild burst op `0x1A23E0` and its five rule fields** (see #110 D7): one builder, #27's table, #110's policy and stub.
- **Buffered post-pass memory (#110 F3-F5):** 0xA1C0D260-0xA334EA60 (YC image), 0xA33E4A60 (vignette map) and 0xA4B26260-0xA51E6260 (Grainy texture) lie inside frame buffers 1-3 of the 8-buffer pool at 0xA08C1EE0 (20,231,040 B each). Any feature that keeps a frame in flight while a buffered look is active (bursts, bracketing, quick single shots, #106 duplicate RAWs) shares this hole.

Claimed free space (add to the table):

| Range | Spec |
|---|---|
| 0x6F333E60-0x6F333EBF (96 B budget, about 55 used: `SEQG` capture stub; inside the burst op's own range 0x6F333800-0x6F334097; the op shrinks, 0x6F333EC0-0x6F334097 = 472 B returned free; no RAM, no setting, element, text or Fn value; one 7 B patch at 0x6F218536) | #110 burst with film looks (`e-p1-v26-burst`; **conditional on camera test B0**) |

## 13. Effort

Static research done. B0 (camera, no build): S. Stage 1 build (rules rebuild, stub, builder, simulator, one camera session): S-M. Stage 2 (buffered looks): L and unproven; needs a RAM-map probe first; defer.
