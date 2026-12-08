# Spec: issue #105 (AP-08), in-camera RAW redevelopment with film looks; stage 0 = no build (test on `e-p1-v25`), stage 1 = conditional build `e-p1-v26-rawdev`

Issue: https://github.com/Ilia/pen-ep-mods/issues/105 (AP-08, P2, "Feasibility investigation; implementation conditional on evidence"). Date 2026-12-08. Static research: nothing built, nothing flashed, no repo file written except this one.
Labels: **V** read from bytes / code (address given) or a cited camera-passed note, **I** inferred, **U** needs a camera measurement. Block-0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Stock = `OLY_E_068_1402_0000_0000.BIN`. Base = `builds/e-p1-v25.json` (193 ops, release 2.5).
Read for this spec: `README.md`, `TODO.md`, `bodies/e-p1/NOTES.md`, `docs/camera-checklist.md`, every file in `docs/specs/` (pulled 2026-12-08, repo at b3761aa; #99 draft untracked) with the README clash index and claim table, notably #84, #86-#92, #97, #98, #100-#103, #119, #25, #27, #70, #91; `research_notes/E-P1 SD loader/` (`buffered-path.md`, `vignette.md`, `picture-params.md`), `E-P1 film name EXIF/`, `E-P1 aspect ratios/` (job engine 0x6F55217C); `third_party/EPM2Mod/experiments/2026-11-20-raw-edit-art-bkt/`, `2026-11-24-artbkt-production/`, `2026-12-01-raw-edit-film-name/` (E-PM2, a different generation: sibling evidence only).
Owner rule (2026-12-07): features are built into the firmware, no runtime plugins. This spec adds no loaded code.

## 0. Verdict

**Feasible, and most likely already working in `e-p1-v25` with no new code. Go / no-go is one camera test (stage 0). Effort S for stage 0; M for the optional stage 1 picker.**

- **V:** the stock RAW-edit job builds its shot context from the **camera's current settings** through the same context builder as a capture (0x6F55305E). That builder reads the art code (prm 0xC011) at 0x6F5531D7 and the Picture Mode (prm 0x9481) at 0x6F553274. **Both sites are already redirected to the route-A getter stub 0x6F1B2200 in `e-p1-v25`** (FL-02 / #13), and so are the sharpness, saturation and noise reads (0x6F55319B, 0x6F55324C, 0x6F55321E, per-slot stub 0x6F1B4000). So a RAW developed with RAW DATA EDIT > Current while a film look is the current look should be developed with that look. The path posts a develop message to the REC task and no code in it opens the ORF for writing (I, not proven; every camera step hashes the source ORF and the original JPEG).
- **I:** the develop path is the stock still path (REC task handler 0x6F574EF7, message 0x1003 -> art dispatcher 0x6F56EB62), so every look feature already planned (#25 slot tables, #27 30 looks, #98 grain weight, #100-#103 stages at the #90 seam 0x6F56F9F0) applies to the redeveloped JPEG without a hook of its own. #90 3.6 row AP-08 ("no new stage") is confirmed; its two open questions are answered in section 2 (F7, F8).
- **U (camera):** that the stock RAW DATA EDIT > Current screen really develops with an art look on the E-P1 (the job code handles art codes, F5, but nobody has run it with a look), what the screen flow is, and the time and memory behaviour of a buffered look (ART 2, ART 5, ART 6, vignette looks) in the edit path.
- **Not found (U):** the playback GUI side: the RAW DATA EDIT list, its rows and its OK handler. Only the texts, the popup elements and the title element were found (F10). A picker row inside that list (stage 1 option B) cannot be specified until it is traced.
- **Several looks from one RAW in one run is #106 (AP-09), not this issue.** AT1 here is two separate runs with two looks.

## 1. Goal and acceptance (from the issue)

| Id | Criterion (AP-08) | How this spec meets it |
|---|---|---|
| FR1 | Investigate native RAW redevelopment selecting an installed film look, saving a new JPEG without modifying the source ORF or original JPEG | Stage 0: choose the look as the current look, then stock RAW DATA EDIT > Current. Stage 1 (only if stage 0 fails or the owner wants a picker): a RAW-edit look override. Native development is reused, no raw decoder |
| FR2 | Keep native behaviour and stored settings when disabled / unavailable / not selected; no new persistent setting unless necessary | Stage 0 adds nothing. Stage 1 option A adds one `cfg` field in #92's store (not a stock setting) only if the owner accepts a persistent preference; option B (RAM only) adds none |
| FR3 | Validate inputs and state before changing state; safe fallback, no partial unsafe mutation | The look override is set and restored around one job; invalid index = no override (stock path); the job's own refusals (0x3901, 0x3906, 0x8B0x) are untouched (F4) |
| AT1 | One ORF, two installed looks, valid distinct JPEGs, ORF hash unchanged; cancel / full card / unsupported RAW safe | Camera steps R1-R9 (section 8) |
| AT2 | Negative / fallback | R6-R8, simulator cases (section 7) for stage 1 |
| AT3 | Regression (COMMON gates, P/A/S/M, ART, menu, playback, capture, power cycle, file decoding) | Section 9; `tools/photo_check.py` on every new file |
| AT4 | Evidence | Section 8 table records each row; failed or unrun rows stay open |

Prerequisites named in the issue: FL-02 (#13, closed: looks in P/A/S/M by route A), ST-06 (#7, closed: `photo_check.py`), ST-07 (#8, closed: bursts blocked with a look).

## 2. How stock works (facts to reuse, do not re-derive)

| # | Fact | Address / source | Label |
|---|---|---|---|
| F1 | Image-task job table: 16 slots of `{u32 command, u32 handler}` at 0x6F5A36DC (block-0 0x4122BC), looked up by `command & 15` with linear probe by the dispatcher 0x6F55217C. Commands: 1/2/12 -> 0x6F5521E3, 7 -> 0x6F5521DA, 8 -> 0x6F5521EA, 16 -> 0x6F5521F1, 129 -> 0x6F5521D3 (0x6F558A0A, playback resize / edit; #65 / aspect notes), **130 -> 0x6F5521FF**, 132 -> 0x6F5521F8, 134 -> 0x6F552206, 135 -> 0x6F55220D, 136 -> 0x6F552214 | bytes read | V |
| F2 | Command 130 handler: case at 0x6F5521FF calls **0x6F552247** (block-0 0x3C0E27). It checks the job pointer (0x6F21CEE3, I), reads prm **0x8441** (NOISE REDUCT., `picture-params.md`) at 0x6F552261, **sets it to 0** (setter 0x6F1C044E, a0 = 0, d1 = 0, a1 = value, frame `[d2,d3,a2],16`, 0x6F552273), calls the job body **0x6F552299** at 0x6F55227C, then restores prm 0x8441 (0x6F55228D). Same shape as E-PM2's `play_edit_raw_main` (0x8441 = 0 around the job, `third_party/EPM2Mod/.../2026-11-20-raw-edit-art-bkt/NOTES.md` 1.2) | disassembled | V code; **I that command 130 is RAW DATA EDIT** (no string names it; the E-PM2 shape and the art-code handling in F5 are the evidence) |
| F3 | Job body 0x6F552299 (block-0 0x3C0E79): allocates the job (0x6F1A0644 twice), sets up the request (0x6F5523A4, 0x6F55260A, 0x6F5523EC, 0x6F5523FD: ten small parameter copiers 0x6F552954-0x6F552B77), calls **0x6F552574** (0x6F5522F5), then (0x6F55234E-0x6F552367) posts the develop message to the REC task by `call 0x6F557727` with a0 = 1 | disassembled | V |
| F4 | 0x6F552574 (block-0 0x3C1154): reads prm **0x8141** (the record-mode index that also indexes the size arrays 0x8151 / 0x8161, aspect README) and **returns 14593 (0x3901) if it is 4** (0x6F55258A); allocation failure returns 14598 (0x3906); the job returns 35585 / 35587 / 35590 / 35591 (0x8B01 / 03 / 06 / 07) on later refusals. Meaning of prm 0x8141 == 4 (probably "RAW only") is **I** | disassembled | V values, I meaning |
| F5 | In 0x6F552574 the **context is built from the current settings**: `call 0x6F552895` (0x6F5525B7) -> `0x6F55305E` (the same builder the capture path uses, #90 F2). Then (0x6F5525BC-0x6F5525F9) it reads ctx[28216] (art code); for **69-74 and 78-83** (table 0x6F5A375C, 15 words, 75-77 skip) it sets ctx[2286] = 1; for every code, **ctx[28144] == 5 (RAW+JPEG request) is forced to 0 (JPEG only)** and copied to ctx[28146]. So the job explicitly anticipates art codes: stock RAW edit with an art look is a designed case | disassembled, table decoded | V |
| F6 | Context builder 0x6F55305E reads, among 29 settings: prm 0x8141, 0x8161, 0x8231, 0x14, 0x8131, 0x8A61, 0x8F22, 0x8121, **0x8119** (sharpness, 0x6F55319B), 0x82A9, 0x8EB9, **0xC011 (0x6F5531D7 -> ctx[28216])**, 0x8161, 0x8151, **0x9719** (noise, 0x6F55321E), 0x8871, **0x8889** (saturation, 0x6F55324C), 0x8BF1, **0x9481 (0x6F553274 -> ctx+28235)**, 0x84B1, 0x9D11, 0x9F01, 0x9651, 0x9661, 0x8E41, 0x9961, 0x3081, 0x9D29. It starts with the template refill `call 0x6F567136` (0x6F553064), so ImageDescription (ctx+1384) is the stock text before the FL-08 stub | disassembled; v25 ops at 0x6F5531D7, 0x6F553274, 0x6F55321E, 0x6F55324C, 0x6F55319B read from `builds/e-p1-v25.json` | V |
| F7 | **Answers #90's open questions (3.6 row AP-08):** (a) the edit path does reach the art dispatcher: REC task main loop 0x6F574E41 (block-0 0x3E3A21) -> handler **0x6F574EF7** (call at 0x6F574E5B). Messages 0x1002 / 0x1004 -> 0x6F57506C, 0x2002 -> 0x6F574FC6, **every other message (0x1001 capture, 0x1003 RAW edit) takes the default branch**: white balance from settings (0x6F575158, compares 4097 / 4103 / 4099), `0x6F56F3E6` (returns 1 for art codes 69-74 / 78-83, table 0x6F5AD900), `call 0x6F5752CD` (0x6F574F5E) -> WB tint 0x6F2028BE -> **dispatcher 0x6F56EB62** (call at 0x6F575334). (b) it is reached by the **0x1003** message: 0x6F557727 posts 0x1001 when a0 == 2 and **0x1003 otherwise** (imm at 0x6F557754); its only two callers are 0x6F552367 (job body, a0 = 1) and 0x6F556A3F (command 134, a0 = 2). (c) The settings it reads are F6. (d) The "one caller" 0x6F575334 of #90 is the same call for capture and edit | disassembled | V |
| F8 | Dispatcher 0x6F56EB62 sends 69 / 78 -> Soft Focus post-pass 0x6F56F72A, 73 / 82 -> Pin Hole 0x6F56F8A3 (its tail calls the stock vignette apply at 0x6F56F9F0, the **#90 seam**), 74 / 83 -> Grainy 0x6F56FA08; other art codes (ART 1, 3, 4) develop in hardware with the live slot tables (curve, wheel, matrix, WB) | #90 F7, `buffered-path.md` | V |
| F9 | After the develop the maker note (0x6F569186) records ArtFilter from ctx[28218]; FL-08's hook 0x6F567151 writes the look name from ctx[28216] into ImageDescription. The EXIF serialiser has four callers (0x6F538315, 0x6F552908, 0x6F57247D, 0x6F575C2C); **which one the edit JPEG uses is U** | FL-08 note, #91 | V callers, U which |
| F10 | RAW DATA EDIT in the UI: text **GUI 377 "RAW DATA EDIT"** (text index 321, record at block-1 0x21D7BE, English table 0x21F914). Elements that carry it: **1334 / 2638 / 2640** (playback OK-menu popups; each lists 377 with 514 JPEG EDIT and other rows, one per file type), title element **2854** `{3, 377, 156, 20}` (0x6F448CA0), page-id word pair `{1368, 2854}` at 0x6F3E9B6C (neighbours 1367 / 2853 JPEG EDIT, 1369 / 2855 RAW/JPEG, 1370 / 2856 RESET). The list screen itself (rows, OK handler, how Current / Custom is passed to command 130) **not found** | element and text tables read | V texts and ids, U handler |
| F11 | Parameter caches 0x601F665C (still) / 0x601F6670 (types 10-14) / 0x601F6684 (LV): the wheel, saturation, sharpness, noise tables are recomputed only when their key (c36, c37, c27 = art index) changes, so a **change of art code recomputes**; they are cleared at boot and by the loader (0x6F1F74F7). Which job type the edit develop uses (still cache or the 10-14 cache) is **U** | `buffered-path.md`, #90 F14 | V mechanism, U type |
| F12 | Precedent on a sibling body (not E-P1 evidence): E-PM2 (TruePic VI) RAW Data Edit developed film looks on the camera: ART BKT built into the firmware gave 13 JPEGs from one RAW, each with its film, ImageDescription per frame (EPM2Mod `2026-11-24-artbkt-production/NOTES.md` 7, 2026-11-27, V camera on E-PM2); the loop sets prm 0x9481 with the setter and re-posts the stock job. There, a RAW-edit JPEG kept the **source RAW's** ImageDescription until a hook fixed it (`2026-12-01-raw-edit-film-name`); on the E-P1 the template is refilled per job (F6), so I: the film name follows the current look | third_party notes | V (E-PM2), I (E-P1) |
| F13 | E-PM2 / PEN-F layout of the RAW Data Edit list (Current, Custom1, Custom2, No; PEN-F adds ART BKT) and its OK handler hook are E-PM2 addresses and **do not transfer**. The E-M10 and fenykl patterns named in the issue are not in this repo (`third_party/` has EPM2Mod only) and were not read | | U |

## 3. Design

### 3.1 Stage 0: no build (the answer if the camera says yes)

Flow: in P/A/S/M set Picture Mode to a film look (7-12; with #27, up to 36) or turn the dial to ART 1-6; press ▶; pick a RAW; OK; RAW DATA EDIT > Current (stock screens). The job reads the current look (F5, F6). A different look = leave playback, change the look, repeat.

Deliverable of stage 0 (no firmware change): the camera test of section 8 (R0-R9), a short note in `bodies/e-p1/NOTES.md` (owner / coordinator), and issue closure as "supported by the existing route A; documented". If any of R1-R3 fails, stage 1 applies.

### 3.2 Stage 1 (conditional): `e-p1-v26-rawdev`, only if stage 0 shows a gap or the owner wants a picker

New spec `builds/e-p1-v26-rawdev.json` (never edit another), base `builds/e-p1-v25.json` (later `e-p1-v26-pipe` and the look builds; merge by the clash index). Builder `research_notes/E-P1 raw redevelopment/build_rawdev.py` (pattern of `build_sa.py`, #90 `build_pipe.py`). Nothing below is written until stage 0 is run.

| Option | What | Hook | Size | Needs |
|---|---|---|---|---|
| A: persistent RAW look | one `cfg` field `RAWLOOK` (0 = off = the current look, stock; 1..N = a look). A stub `rawlook` around the job body sets the look for the duration of the job and restores it. Row in a Custom menu through #89 (data only) | **SITE-J (I):** the call to the job body inside 0x6F552247: 7 bytes at 0x6F55227A (block-0 0x3C0E5A) `mov (a2),a0` + `call 0x6F552299,[d2,a2,a3],16` (`f0 02 cd 1d 00 b0 10`, V bytes; the `cd` form is 5 B) -> `dd <rel32 RAWLOOK> f0 10`-style 7-byte call with the same register list `[d2,a2,a3],16`; RAWLOOK repeats `mov (a2),a0`, sets the look, calls 0x6F552299, restores, `ret [d2,a2,a3],16`. d2 is rewritten right after the call (0x6F552281), so it need not survive. **The exact `dd` form and the frame must be re-checked on the patched copy** | about 120-160 B code, 0 B element data beyond #89 rows | #92 (`cfg_get`), #89 (row), one `cfg` field number from the #92 owner |
| B: RAM-only picker in the RAW DATA EDIT list | a "LOOK" row or a key press on the list; no persistence | **not found (U):** the list screen and its OK handler (F10) | 150-250 B + element data | a static trace of the list (section 6, D2) |
| C: stage 0 only | nothing | none | 0 | the camera says yes |

How RAWLOOK picks the look (D3, decide before build): in P/A/S/M the route-A stub maps **prm 0x9481 = 7..12 to art codes `70 69 71 72 74 73`** (table 0x6F1B2260, #90 F2), so RAWLOOK can set prm 0x9481 with the stock setter 0x6F1C044E (call form of F2) and restore it. In an ART mode the art code comes from prm 0xC011 itself, and writing a shooting mode from playback is not safe: RAWLOOK would then keep the current art look unless a stub override cell read by 0x6F1B2200 is added (a change of the v25 stub, shared with #25 / #27: the merge must be by that stub, not by a second copy). With #27 the index goes up to 36 and `APPLY` refills the slot tables lazily in the getter; RAWLOOK must therefore set the value, **then** let the job read it (G3 of #90), and restore after.

### 3.3 What a redeveloped JPEG gets from the other look features (no work in this issue)

| Feature | In the edit path | Label |
|---|---|---|
| #25 slot tables, #27 30 looks, #119 loader, #26 reload | via the route-A getter and the per-slot stub, as for capture (F6) | I |
| #98 / #99 grain (ART 5 weight stub at 0x6F56FAB0) | same Grainy tail (F8): applies | I |
| #100-#103 stages at the seam 0x6F56F9F0 | applies if the edit path reaches the Pin Hole tail with PX flags and R0 routing; `busy`, canary and budget rules of #90 hold; **RAW edit has no known cancel (I): a slow stage means a long "BUSY"** | I |
| FL-08 film name (#16) | ImageDescription = the look's name (F9); #91 replaces the hook, same behaviour | I |
| Lens EXIF (#67-#72, #91 writers) | #70 C7 / #91 C4 already ask whether a redeveloped JPEG shows the current manual-lens profile or the source's | U |
| Aspect (#57-#59, #65) | **#58 / #65 notes: do not use RAW edit with the new aspects until tested**: the edit job reads prm 0x8141 / the aspect from current settings, and the size sets are RAM tables written for capture | U |

## 4. Patch sites

**Stage 0: none.** No byte of the camera changes; the test runs on the shipped release.

**Stage 1 (conditional, nothing assembled):**

| # | Address | Block-0 offset | Stock bytes | New | Size | Label |
|---|---|---|---|---|---|---|
| 1 | 0x6F55227A | 0x3C0E5A | `f0 02 cd 1d 00 b0 10` (V, read) | `call RAWLOOK,[d2,a2,a3],16` (7 B; the form and the saved registers re-checked on a patched copy) | 7 B | I (option A only) |
| 2 | RAWLOOK code | see section 5 | 0xFF | stub | <= 256 B budget (about 120-160 B expected) | I |
| 3 | menu row, `cfg` field | per #89 / #92 | n/a | data through the #89 builder; one field in #92 slot A | 0 B code | option A only |
| 4 | route-A stub override cell (only if D3 chooses it) | 0x6F1B2200 stub, v25 op | v25 bytes | one `movhu` from a RAM cell before the existing compare | few bytes | I |

Anchors that stay read-only (V): job entry 0x6F552247, body 0x6F552299, 0x6F552574, builder 0x6F55305E, getter sites 0x6F5531D7 / 0x6F553274 (v25 already patched), post 0x6F552367 -> 0x6F557727 (`mov 4099,d0` at 0x6F557754), REC loop 0x6F574E41, handler 0x6F574EF7, dispatcher call 0x6F575334, seam 0x6F56F9F0. **This spec writes none of them.**

## 5. New code, data, free space

Stage 0 needs none. Stage 1 option A needs one stub of at most 256 B and (through #92 / #89) no element id, setting or Fn value of its own.

**Free-space check (2026-12-08, after `git pull` at b3761aa; README table, README clash notes and every file of `docs/specs/` read):** the reset-copied range has **no unclaimed code run** (#103 F9 says the same). Candidates for the 256 B, none claimed by this spec until decided (D1):

| Candidate | Size | Status | Clash |
|---|---|---|---|
| 0x6F332340-0x6F33243F | 256 B | 0xFF in stock (V, read), no op of any of 9,635 ops in `builds/*.json` overlaps it (scanned), inside the README's "#35 fallback 0x6F332340-0x6F3325FF" (a fallback only: #35's primary data is at 0x6F4C7000) | **#35 fallback**; #35 D-row must give 256 B up |
| 0x6F33BF90-0x6F33C7FF | 2,160 B | 0xFF in stock (V), no op overlaps, no pointer into it in blocks 0-2 | **screen-aids reservation 0x6F33B800-0x6F33C800** (#49, #69, #89 list it; `sa-both2` ends at 0x6F33BF8C): needs the screen-aids owner |
| 0x6F4C8B10-0x6F4C8FFF | 1,264 B | seg A tail, only after the shared M0 raises the copy end | **taken by #103**; #102 holds 0x6F4C8400-0x6F4C8B0F |

Proposal (conditional, stage 1 only): **0x6F332340-0x6F33243F**. Unclaimed in the README table until the owner says stage 1 is wanted. RAM: none beyond `cfg` (option A) or one byte at a linker-placed cell.

## 6. Decide before build

| # | Decision | What decides it |
|---|---|---|
| D0 | Is stage 0 enough? | Camera steps R1-R3 on `e-p1-v25` |
| D1 | Code home for stage 1 (section 5): #35 fallback 256 B, the screen-aids tail, or the seg A tail after M0 | owner / coordinator; the only no-clash option is none |
| D2 | Locate the RAW DATA EDIT list (rows, OK handler, how "Current" reaches command 130). Static trace from element 2854 / page word 1368 (0x6F3E9B6C), the playback GUI around 0x6F34D5xx / 0x6F388818 (aspect README), and the callers that post command 130 to the image task (mailbox fed by 0x6F536A36) | one agent session; needed for option B and to name the screen in the test sheet |
| D3 | How RAWLOOK selects the look in an ART mode (prm 0xC011) | stub override cell vs "only P/A/S/M looks" |
| D4 | Persistent (option A, a #92 field) vs RAM-only (option B). FR2 prefers no new persistent setting | owner |
| D5 | prm 0x8141 == 4 refusal (F4): what the stock screen says, and whether RAW-only recording must be warned about in the docs | camera R7 |
| D6 | Whether a redeveloped JPEG should carry the source's lens fields or the current manual-lens profile (#70 C7, #91 C4) | camera R5 + #91 |
| D7 | Version digit | owner |

## 7. Tests before the camera (stage 1 only)

1. **Builder** `build_rawdev.py` + pytest `test_build_rawdev.py`: op list = v25 ops + the ops of section 4 only; every `expect` asserted (0xFF over the claimed range in stock and in every base op; the 7 bytes at 0x6F55227A); no overlap with any `builds/*.json` op or README range; the rel32 of op 1 recomputed from the final RAWLOOK address; refusal on another base; CLI test. `python3 -I tools/make.py builds/e-p1-v26-rawdev.json` differs from v25 only at the listed ranges.
2. **Simulator** (`mn10300-elf-run`, rig of `E-P1 screen aids/test/` and #119): fakes of 0x6F552299 (records its arguments and the prm values it sees), the getter 0x6F1C0401 and setter 0x6F1C044E (record sets), `cfg_get`. Cases: `RAWLOOK` = 0 calls the body with the registers and prm values unchanged (byte-identical to stock behaviour); 1..N sets prm 0x9481 to 6 + k before and restores the old value after, also when the body returns non-zero; out-of-range index = no override; d2 / d3 / a2 / a3 / sp preserved; the body's result returned in d0; no write to any other prm.
3. **Mutation**: throwaway text mutator over `rawlook.s` (flip every branch, change every constant: the prm ids 0x9481 / 0xC011, 7 / 12, the table index math) against the simulator tests; `mutmut` over `build_rawdev.py` as in `tools/pyproject.toml` (expect >= 95 %). Report the score and every survivor as a missing test or an equivalent mutant (say why).
4. **CRAP**, threshold 30: RAWLOOK complexity about 5, builder functions <= 5 (derived from simulator coverage; no maintained CRAP tool for asm).
5. `python3 -I tools/release_check.py` for the build; read the file back through the uncached alias before flashing (A1 of #90).

Stage 0 has no code, so no mutation or CRAP run applies; the camera table is its evidence.

## 8. Camera test checklist (owner)

Set up: build under test = **`e-p1-v25` as shipped** (stage 0). Language English, quality RAW+JPEG, tripod, fixed light, grey card or a textured scene, a card with `LOOKS/ART1.LUT`-`ART6.LUT` (two different looks, e.g. a strong colour one and a monochrome one). Shoot **two RAW+JPEG frames** of the same scene in P with Natural (`A.ORF`, `B.ORF`); copy the card to the computer; record `sha256` of both ORFs. After every step copy the card back and run `tools/photo_check.py`.

| # | Do | Pass if |
|---|---|---|
| R0 | Natural, ▶, A, OK > RAW DATA EDIT (note every screen and row, ideally a phone photo of each), choose Current, confirm | A new JPEG is written, looks like A's in-camera JPEG (baseline, stock), ORF sha256 unchanged, name differs from A's. Record the screen path and the time |
| R1 | Picture Mode = film look 1 (7), ▶, A, RAW DATA EDIT > Current | New JPEG shows look 1 (compare with a look-1 JPEG shot of the same scene); `exiftool -ArtFilter -PictureMode -ImageDescription` gives the ArtFilter of the slot; ORF unchanged. **This is the go / no-go for the issue** |
| R2 | Same RAW, Picture Mode = film look 2 (a different slot), RAW DATA EDIT > Current | A second JPEG, visibly different from R1's (mean RGB / histogram differs, `photo_check` 0 errors); ORF unchanged (AT1) |
| R3 | ART mode: dial to ART 1, then ART 3, 4 (hardware looks), then ART 6 (vignette, buffered), ART 2, ART 5 (buffered); RAW DATA EDIT > Current each time | JPEG has that slot's look; **no freeze**; busy time noted per slot; ART 5 is monochrome |
| R4 | A look with a vignette table, then one with a flat table, from `LOOKS/` | vignette visible / not visible; busy time noted |
| R5 | Film name and EXIF: build with FL-08 (`e-p1-v26-fl08`) if available | ImageDescription = the look's name, or the stock text; note whether lens fields are the source's |
| R6 | Cancel: back out at every screen before the final confirm | no file written, no state change, Picture Mode and NOISE REDUCT. unchanged (MENU) |
| R7 | Quality set to RAW only (prm 0x8141 index 4 candidate), repeat R1 | note the screen the camera shows (F4 returns 0x3901); no hang |
| R8 | Fill the card (fill file, 20 MB left), repeat R1 | stock "card full" handling, no hang, no half file; ORF intact; delete the filler |
| R9 | Power cycle after an edit; shoot a normal photo in P / Natural, then in a film look | Picture Mode, NOISE REDUCT. (prm 0x8441) and the look as before; the shot is normal; `photo_check` 0 errors |

Unsupported RAW (a truncated ORF, an ORF from another body): optional, do after R0-R9, on a copy; expect the stock "cannot be edited" style refusal (text 213 "THE IMAGE CANNOT BE EDITED" exists, V); a hang means battery-out recovery. Not required for the go / no-go.

Record in the issue: stock / build sha256, the two ORF hashes, the JPEGs, exiftool lines, busy times, every screen of R0, anything that failed. Stage 0 passes if R0-R2 and R9 pass; R3-R8 failures become stage-1 or documentation items, not blockers for R1.

## 9. Regression list

Rows 1-13 of `docs/camera-checklist.md`; film looks in P/A/S/M and ART unchanged; playback zoom; JPEG edit (resize) still works (command 129 is untouched); bursts blocked as before; peaking, zebra, Fn menu; `tools/photo_check.py` 0 errors on every new file (a redeveloped JPEG has **no ORF partner**: expect the "unpaired JPG" warning, not an error, I); source ORF and original JPEG sha256 unchanged; stock restoration.

## 10. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| Stock RAW DATA EDIT ignores the art code or refuses it on the E-P1 | no look in the edit; stage 0 fails, stage 1 cannot fix a refusal inside stock code | U (R1, R3) |
| Buffered looks (ART 2, ART 5, vignette) in the edit path: the buffer at 0xA1C0D260 / map 0xA33E4A60 may overlap the loaded RAW | corrupt JPEG, freeze | U (R3, R4); stock ART 6 / ART 5 through RAW edit is the baseline |
| Parameter caches stale after a look change (F11) | previous look's colour on the first edit | I; key includes the art index, R2 checks it |
| RAW edit has no cancel; a #100-#103 stage adds seconds | long BUSY | I |
| Power loss while prm 0x8441 is 0 (the job sets and restores it, F2) | NOISE REDUCT. stays OFF after the next boot | V code, U effect (R9 checks it); stock has the same window |
| New aspects (#57-#59, #65) in an edit | stretched JPEG | U (aspect notes) |
| Stage 1 only: wrong register frame in the replaced call | crash on the first edit | I; simulator + disassembly of the patched copy |

Rollback: stage 0 changes nothing. Stage 1: hold OK at power-on with `e-p1-v25` (or the stock file) alone in `DCOLYMP`; the hook is job code, not the updater path (0x6F1BB018). Set Picture Mode to a stock entry before flashing other firmware.

## 11. Overlap with other issues

| Issue | Overlap |
|---|---|
| #99 (AP-02 grain size) | Same Grainy tail (0x6F56FAB0 stub); no change needed for RAW redevelopment; add one R3 run with ART 5 and a grain record |
| #103 (AP-06 extended wheel) | A seam stage: runs in the edit path if PX flags are set; add one R3 run with a wheel look; code home needs the same M0 as #102 |
| #98, #100-#102 | same: ride along; their spec camera steps should include one RAW DATA EDIT run |
| #106 (AP-09, several looks per RAW) | builds on stage 1 (RAWLOOK around the job, loop re-posting command 130 in the GUI as E-PM2's ART BKT does); not before stage 0 passes |
| #27 / #119 / #26 | looks reach the edit through the same getter; `APPLY` must not run while a job is in flight (#90 `busy` rule covers only the seam) |
| #70 / #91 | C7 / C4 questions (lens fields of a redeveloped JPEG) are answered by R5 |
| #89 / #92 | stage 1 option A only |

## 12. For `docs/specs/README.md` (the coordinator adds these; this spec writes no other file)

Clash index:
- **RAW DATA EDIT job (#105, `issue-105-raw-redevelopment.md`):** the edit job is image-task command 130 (0x6F552247 -> body 0x6F552299 -> 0x6F552574 -> context builder 0x6F55305E -> REC message 0x1003, handler 0x6F574EF7, dispatcher call 0x6F575334). **It reads the same getter sites as capture (0x6F5531D7, 0x6F553274, 0x6F55319B, 0x6F55321E, 0x6F55324C), so every look feature (#25, #27, #98-#103) applies to a redeveloped JPEG with no hook.** #105 stage 0 writes nothing. Stage 1 (conditional) would write only the 7 B call at 0x6F55227A (block-0 0x3C0E5A); nobody else may hook the job entry 0x6F552247 / 0x6F552299.
- **A look feature's camera steps should include one RAW DATA EDIT > Current run** (#98-#103, #25, #27).

Claimed free space (add to the table, **conditional, stage 1 only**):

| Range | Spec |
|---|---|
| 0x6F332340-0x6F33243F (256 B, `rawlook` stub; no RAM; carved from #35's fallback; 7 B patch at 0x6F55227A) | #105 RAW redevelopment (`e-p1-v26-rawdev`, only if stage 0 fails or a picker is wanted; **no bytes claimed while stage 0 passes**) |

## 13. Effort

Stage 0: S (one camera session plus a NOTES entry). Stage 1 option A: M (about 150 B of asm, the #89 / #92 rows, simulator rig, builder). Option B: L (needs the GUI trace of D2 first). #106 builds on it later.
