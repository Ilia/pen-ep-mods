# Spec: issue #91 (PL-09) the one in-firmware EXIF / maker-note write contract, build `e-p1-v26-exif` (and `e-p1-v26-exiffix`)

Issue: https://github.com/Ilia/pen-ep-mods/issues/91 (PL-09 "Shared EXIF API"). Owner rule (2026-12-07): **features are built into the firmware, no runtime plugins**, so the "service" of PL-09 is one compiled-in stub with a fixed, ordered list of field writers, not a registration table. Prerequisites named in the issue (PL-03, ST-06 = the plugin loader, #83) do not apply: #83 is P2.
Consumers: #68 lens name, #69 focal length, #70 aperture, #72 focus distance (all through the #67 profile table); FL-08 (#16 film name, pinned, camera-passed). Aspect (#57, #58, #59, #65) writes no EXIF field of its own (section 2.4).
Written 2026-12-08 from static research. Nothing here is built or camera-tested. Labels: **V** read from the stock bytes (address given), from a run of the real code in the emulator, or from a cited camera-passed note; **I** inferred; **U** needs a camera measurement or an owner choice.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Stock = `firmware/OLY_E_068_1402_0000_0000.BIN`. "Decide before build" items (section 8) are open choices, not guesses.

## 0. Verdict and the decision

**Feasible, effort M** (merge of five specs; the new code is one 172-byte stub). One hook, one stub, one writer list:

| Question | Decision |
|---|---|
| Hook | **0x6F567151, the EXIF serialiser entry** (block-0 0x3D5D31, 5 B `430c2c4949` -> `dcaf2eddff`, `jmp 0x6F33A000`). It is FL-08's hook, byte for byte: camera-passed in JPEG and ORF (NOTES 2026-12-07) and already in rc2 (394 ops) |
| Stub | FL-08's stub (0x6F33A000, unchanged except its last 5 bytes) is writer W0. Its tail `jmp 0x6F567156` becomes `jmp 0x6F33E000`, the new **`xf`** (172 B) that runs gates G1-G4 and writers W1-W4, then does the serialiser's original `jmp 0x6F567156` |
| Withdrawn | **#68's own hook (the call at 0x6F218F72, patch of its rel32 at 0x6F218F73) and its `ml` stub.** Also withdrawn: #69's 5 B hook and 70 B stub, #67's op 3 and its EXIF stub entry at 0x6F338100, #70's `exif_fno`, #72's `exif_dist`. Their field logic lives on as W1-W4 |
| Lens-present test | `u16 0x601E754E == 0` (as in #67-#72, V) |

Why the serialiser and not #68's call (V = read from bytes, I = inferred):

1. **No new patch site.** FL-08's hook is the only thing in rc2 at 0x3D5D31. The F2 call would be a second hook plus a second stub chain; #85 (E-P2) has 0x6F567151 -> 0x6F59364C in its checked list; the F2 call site is not in it. (V)
2. **Last writer wins by construction.** The serialiser runs after every filler: the lens fill 0x6F1D9B95 (sole caller 0x6F218E78), the maker-note thunk 0x6F567149 (FNumber, ArtFilter, aspect byte pair), and the aspect-frame writers. At F2 the stub would run *before* the serialiser, and nothing proves the same ctx is not rebuilt in between (seg B refills the template at 0x6F553064, U). (V for the order of the fillers, U for the rebuild)
3. **F2's one advantage (capture-only) is reproduced by two gates read from bytes.** A re-encode or template-only ctx sets the byte ctx[28335] = 1 (0x6F538352, 0x6F53859B; the maker-note filler tests it at 0x6F56A848), and its MaxApertureValue denominator is 100 (template, 0x6F567961-66) or 10 (0x6F538400-07). Only the lens fill writes **256** into ctx+2244 (0x6F1D9BBB for no lens, 0x6F1D9C09 for a lens). So `ctx[28335] == 0 && ctx[2244] == 256` means "built by the capture pipeline". (V bytes; I that the capture ctx keeps 28335 = 0, U camera C2/C4)
4. **Cost, stated plainly:** values are read at serialise time, not at the shutter. A profile switch while a burst is still being written can label a later frame with the new profile (I, U: test F3). The issue's "capture-time snapshot" is met in the sense that the write is gated to capture contexts; a true snapshot needs the F2 hook, which is rejected for reason 1.

## 1. Goal and acceptance (PL-09, mapped to this design)

| Id | Issue text | Here |
|---|---|---|
| FR1 | extension service, documented field / length encoding, capture-time snapshot, no arbitrary overwrite | Fixed writer list W0-W4; each writer has a constant ctx offset and length (table 2.2). No runtime registration, no caller-chosen offset. Input = one profile record from #67 (`lens_find`) |
| FR2 | native behaviour unchanged when disabled / unavailable | Any gate false, no profile, or an out-of-range field = no write: stock bytes stay (stub proven byte-identical by the emulator, section 6) |
| FR3 | validate input, never partial mutation | Each writer checks its own range before writing (focal 1-2000, f100 non-zero, dist 1-60000 or 0xFFFF, name forced NUL at byte 31). The name is one 32 B copy; a field is written whole or not at all |
| AT1 | register valid field, reject invalid / oversized / duplicate; JPEG + ORF; disabled leaves tags | "Register" = a line in `LENS/LENSES.TXT` (#67 rejects bad, oversized and duplicate-key lines whole); the stub re-checks ranges. Checked in JPEG and ORF (C1-C2) |
| AT2 | negative / fallback | gates G1-G4, no file, electronic lens: no write (C3-C6) |
| AT3 | regression | `docs/camera-checklist.md` rows 1-13, FL-08 name, `tools/photo_check.py` 0 errors |
| AT4 | evidence | sha256 of stock and build, exiftool dump per case in `research_notes/E-P1 manual lens EXIF/README.md`, `bodies/e-p1/NOTES.md` |

Non-goals: standard SubjectDistance 0x9206 / LensModel 0xA434 / FocalLengthIn35mmFilm (no template row; #68 tier 2 swaps FlashpixVersion for 0xA434 as pure data, no stub change), LensType / serial, MaxApertureValue, any aspect tag, movie, a new menu row or persistent setting.

## 2. Facts

### 2.1 Serialiser and callers (V)

| Fact | Address |
|---|---|
| Serialiser entry `mov a0,(12,sp)` / `mov 0x4949,d0`; `[d2,d3,a2,a3],36`; a0 = shot ctx, a1 = output; JPEG types 0/1, ORF 2 (ctx[28144]) | 0x6F567151 (function entry; previous function ends at 0x6F56714E) |
| 4 callers (all `dd ... f0 24`) | 0x6F538315 (in 0x6F5382EA, re-encode), 0x6F552908 (in 0x6F5528D9, 8 callers), 0x6F57247D (in 0x6F5722BE), 0x6F575C2C (in 0x6F575753) |
| Maker-note thunk, 4 callers | 0x6F567149 <- 0x6F218F72 (F2, capture), 0x6F53838A, 0x6F552C1E, 0x6F553440 |
| Template refill, 4 callers | 0x6F567136 <- 0x6F218016, 0x6F538324, 0x6F552BB2, 0x6F553064 |
| Lens fill, sole caller; F2 `0x6F218E82` sole caller 0x6F217B03 | 0x6F1D9B95 <- 0x6F218E78 |
| Re-encode ctx fill from a source EXIF block (writes ctx+2224, 2264, 2240, 2256 from block bytes 78-120, sets ctx[28335] = 1) | 0x6F538575 (sole caller 0x6F537CA8) |
| FL-08 stub: op at block-0 0x1A8BE0 (152 B: code 0x6F33A000-0x6F33A066, table to 0x6F33A097). Last 5 B `dc f4 d0 22 00` at 0x6F33A062 = `jmp 0x6F567156`. On exit d0 = 0x4949, a0, a1, d1, sp as on entry | `builds/e-p1-v26-fl08.json`, last op (195 ops) |
| FL-08 camera pass: ImageDescription = film name in JPEG and ORF, no stale name | NOTES 2026-12-07 |

### 2.2 The ctx field table (the contract). Offsets are into the shot ctx (a0 at entry); TIFF data region 1 = ctx[0..2360), region 2 = ctx[2368..) (V, #68 / #69 emulator runs)

| ctx off | Tag (row address) | Type, size | Stock writer(s) | `exif` writer | Unknown / skipped = |
|---|---|---|---|---|---|
| 1384 (0x568) | 0x010E ImageDescription (0x6F5A733C) | ASCII 32 | builder literal "OLYMPUS DIGITAL CAMERA" | **W0 FL-08** (in place) | stock text |
| 2240 / 2244 | 0x9205 MaxApertureValue (0x8C0) | RATIONAL | template {prm 0x6534, 100}; lens fill {n, **256**} (0x6F1D9C03-09) or {0, 256} (0x6F1D9BB5-BE) | **none; 2244 == 256 is gate G2** | stock (a manual lens shows F1.0, a stock quirk, not touched) |
| 2256 / 2260 (0x8D0) | 0x920A FocalLength (0x6F5A74C8) | RATIONAL 8 | template {0,10}; lens fill {mm,1} (0x6F1D9C37-42); re-encode copy (0x6F538646-79) | **W2** `{focal, 1}` | profile focal outside 1-2000: stock |
| 2264 / 2268 (0x8D8) | 0x829D FNumber (0x6F5A7438) | RATIONAL 8 | template {0,10}; thunk 0x6F569F27 -> 0x6F1BC0C0 writes {n,10} | **W3** `{(f100+5)/10, 10}` | f100 == 0: stock |
| 2564..2595 (0xA04) | Olympus Equipment 0x203 LensModel (0x6F5A76E4) | ASCII 32 | lens fill via 0x6F1D9756 | **W1** 32 B copy of profile name, byte 2595 = 0 | no profile: stock |
| 9344 / 9348 (0x2480) | Olympus FocusInfo 0x305 FocusDistance (0x6F5A78E8) | RATIONAL 8 | lens fill stores the numerator only (0x6F1D9BC9, 0x6F1D9C1B); template {0,0} / {0,10} | **W4** `{cm x 10, 1}` (mm), INF = `{0xFFFFFFFF, 1}` | dist 0: stock |
| 5538 / 5539 (0x15A2) | Olympus 0x1112 AspectRatio (0x6F5A7E40) | BYTE x2 {code, RAW flag} | maker-note filler 0x6F569E53 / 0x6F569E59, 0x6F572329 / 0x6F57232F | **none (reserved W5, section 2.4)** | - |
| 5540..5547 (0x15A4) | Olympus 0x1113 AspectFrame (0x6F5A7E4C) | SHORT x4 | jump table 0x6F5ADB58 -> handlers (0x6F572368 height), 0x6F5757B7, 0x6F559037 | **none** | - |
| 28144 / 28146 | file type (0/1 JPEG, 2 ORF) / job code | u16 | 0x6F538334, 0x6F55305E, 0x6F570BB9 | read-only | - |
| 28216 | art code (69-74, 78-83) | u16 | seg A 0x6F2181A5, seg B 0x6F5531E5 | read by W0 only | - |
| 28274 / 28336 | aspect code / capture flag | u8 | 0x6F218833 (28336) | read by the stock aspect writers only | - |
| 28335 | re-encode / template-only flag | u8 | set to 1 at 0x6F538352, 0x6F53859B | **read by G1** | - |

All rows V (tag table scan 0x6F5A733C-0x6F5A7914 and 0x6F5A7E40, disassembly). Nothing else in ctx may be written by `exif`: the stub's stores are exactly the rows marked W0-W4.

### 2.3 Profile record (from #67, `lens_find` 0x6F338020, V in #67's spec, I until built)

`{u16 key, u16 focal, u16 f100, u16 dist, char name[32]}` (40 B) at 0xAF339510+; `dist` is cm, 0xFFFF = infinity, 0 = unknown (#72 3.1). `lens_find()` returns the active profile in a0 or 0 and keeps d2, d3, a2, a3 (clobbers d0, d1, a0, a1).

### 2.4 Aspect tags 0x1112 / 0x1113 (V)

Both are plain ctx fields, written by stock code **before** the serialiser call: the byte pair at ctx+5538 by the maker-note filler 0x6F569E3F-0x6F569E7B (code = ctx[28274], 1 for RAW) and by 0x6F572310-0x6F572338; the frame by the jump-table handlers. The aspect specs change those writers' data tables (row 5/6 data, jump table, size rows) and need **no EXIF hook** (#57, #58, #59, #65 check). The `exif` stub never writes 5538-5547. A "writer W5" to make viewers print 21:9 / 65:24 instead of 7:5 / 3:4 is **not proposed**: playback reads the same tag 0x1112 back to choose its caps and size lists (aspect README, `{code,w,h}` lists 0x6F362DF1), so changing the byte would change in-camera playback. If ever wanted it is the last writer in the list, behind its own gate.

## 3. Design

### 3.1 The stub `xf` (0x6F33E000, assembled 172 B, not run; source skeleton in the research scratch `91/exif.s`)

Entry: from FL-08's tail with a0 = ctx, a1 = out, d0 = 0x4949, (12,sp) already stored. d2, d3, a2, a3 are dead there (saved by the callers' `call ...,[d2,d3,a2,a3],36`, V by #69's / FL-08's Opus checks). Exit restores a0, a1, d1, d0 = 0x4949 and jumps to 0x6F567156.

| Step | Test / action | If it fails |
|---|---|---|
| prologue | `mov a0,a2; mov a1,a3; mov d1,d3` | - |
| G1 | `movbu (28335,a2) == 0` (not a re-encode ctx) | skip to exit |
| G2 | `mov (2244,a2) == 256` (lens fill ran: capture pipeline) | skip |
| G3 | `movhu (0x601E754E) == 0` (no electronic lens) | skip |
| G4 | `call lens_find` returns a0 != 0 | skip |
| W1 name | copy 8 words from profile+8 to ctx+2564, then `movbu 0,(2595,a2)` | - |
| W2 focal | `focal - 1 <= 1999` (unsigned) -> ctx[2256] = focal, ctx[2260] = 1 | skip W2 |
| W3 f-number | `f100 != 0` -> ctx[2264] = (f100 + 5) / 10 (`divu`, MDR cleared), ctx[2268] = 10 | skip W3 |
| W4 distance | `dist == 0` skip; `0xFFFF` -> ctx[9344] = 0xFFFFFFFF; `<= 60000` -> `mul 10`; else skip; then ctx[9348] = 1 | skip W4 |
| exit | restore a0, a1, d1, `mov 0x4949,d0`, `jmp 0x6F567156` | - |

Order rationale: W0 (FL-08) first because it is proven and independent (ctx+1384..1415); G1-G4 before any write so a failing gate leaves every stock byte; W1-W4 are independent (disjoint bytes) and run in file order of the tags. W3 must run after the stock thunk (V: every serialiser caller on a capture ctx is later than the thunk). A writer added later goes at the end and never reads another writer's output.
Per-field gating is **only** the shared gates: no writer tests "stock numerator == 0" (the stock fill may leave junk for a no-contact lens, U M2, lesson of #70).
Withdrawn per-spec gates: #69 D1 option G0 (write the stock IS FOCAL LENGTH 388 value without a profile) is dropped; use G1 of #69 (profile only).

### 3.2 Layout

| Range | Content |
|---|---|
| 0x6F33A000-0x6F33A097 | FL-08 (pinned, op rewritten in the new spec: last 4 rel32 bytes only) |
| **0x6F33E000-0x6F33E0FF (256 B, 172 used)** | `xf` (was #69's claim; #69 withdrawn) |
| 0x6F33E100-0x6F33E19F (160 B) | held reserve for `exif` growth (W5, snapshot); was #68's `ml` budget |
| 0x6F33E1A0-0x6F33E1FF | #68's, unchanged: stand-in `lens_find` 0x6F33E1A0 (9 B), fixed profile 0x6F33E1C0 (40 B), tier-2 ORF row 0x6F33E1F0 (12 B) |

## 4. Patch sites (new spec, never edit an existing one; base `builds/e-p1-v26-fl08.json`, 195 ops, result 196 ops; `exiffix` 198)

| # | Address | Block-0 offset | Stock / base -> new | Size | Label |
|---|---|---|---|---|---|
| 1 | 0x6F567151 hook | 0x3D5D31 | FL-08's op, unchanged `430c2c4949` -> `dcaf2eddff` | 5 B | V |
| 2 | FL-08 stub 0x6F33A000 (op at 0x1A8BE0, 152 B) | tail at 0x1A8C42 | `dcf4d02200` -> `dc9e3f0000` (`jmp 0x6F33E000`, rel32 = 0x6F33E000 - 0x6F33A062 = 0x3F9E). The op keeps its `expect`; only the 4 rel32 bytes change | 4 B | V computed |
| 3 | 0x6F33E000 `xf` | 0x1ACBE0 | 0xFF x 172 -> stub bytes; two rel32 fixed by the builder: `call 0x6F338020` (or 0x6F33E1A0 in `exiffix`) and `jmp 0x6F567156` (gas cannot resolve absolute call targets; builder decodes and asserts both) | 172 B of 256 | V assembled |
| 4 (`exiffix` only) | 0x6F33E1A0 stand-in `lens_find` (`mov 0x6F33E1C0,a0` / `retf [],0`) | 0x1ACD80 | 0xFF x 9 -> bytes | 9 B | I |
| 5 (`exiffix` only) | 0x6F33E1C0 fixed profile `{key 50, focal 58, f100 200, dist 300, "TEST LENS 58/2"}` | 0x1ACDA0 | 0xFF x 40 -> bytes | 40 B | I |
| (final) | `e-p1-v26-exif` = this plus #67's loader and table at 0x6F338000+ (#67 minus its op 3 and EXIF stub) | - | - | - | I |

Start-up digit op 0x205E0 is already digit 6 in FL-08's base. **Free-space proof (V, 2026-12-08, after `git pull`):** 0x6F33E000-0x6F33E1FF is 0xFF in stock block 0; no `builds/e-p1*.json` op touches it; no 32-bit word with the 0x6F / 0xAF / 0x2F / 0xEF alias points into it (scan of the whole block). Neighbours: #47 0x6F33E200, #32 0x6F33E400. The builder re-asserts all three.

## 5. README rows for the coordinator (this spec does not edit `docs/specs/README.md`)

Cross-spec clashes, replace the lines on the serialiser hook:
- **Decided (2026-12-08, #91): one EXIF hook, the serialiser entry 0x6F567151 (FL-08's).** #68's call-site hook (0x6F218F72) is withdrawn; #67 op 3 / stub 0x6F338100, #69's hook + stub, #70 `exif_fno`, #72 `exif_dist` are replaced by writers W1-W4 of `xf` (`issue-91-shared-exif-api.md`). FNumber denominator is 10 (#70 D2), as the stock filler writes (0x6F1BC10A).
- **ctx fields written by `exif`:** 1384 (FL-08 only), 2256, 2264, 2564, 9344. Nobody else writes them. 2244 = 256 is the capture gate: never overwrite it. Aspect 5538-5547 stays stock-written.

Claimed free space:

| Range | Spec |
|---|---|
| 0x6F33E000-0x6F33E0FF (256 B, 172 used: `xf`), 0x6F33E100-0x6F33E19F held reserve; replaces #69's 0x6F33E000-0x6F33E0FF and #68's 0x6F33E100-0x6F33E19F (#68 keeps 0x6F33E1A0-0x6F33E1FF) | #91 shared EXIF stub (`e-p1-v26-exif`, `e-p1-v26-exiffix`) |

## 6. Builder and tests (before any camera)

1. `research_notes/E-P1 manual lens EXIF/build_exif.py` (pattern `E-P1 film name EXIF/fix.py`): read `builds/e-p1-v26-fl08.json`, assert every `expect`, rewrite the FL-08 stub op tail, assemble `exif.s` with `build/toolchain/bin/mn10300-elf-as`, patch the two rel32 and assert their decoded targets, assert the range is 0xFF and unreferenced, write `builds/e-p1-v26-exif[fix].json` (no pin until the camera passes). `--fixed` adds ops 4-5.
2. pytest `test_exif.py`: op list = fl08 + named ops only; FL-08 stub differs from the pinned op in exactly the 4 tail bytes; decoded `call` and `jmp` targets; `tools/make.py` output differs from stock only at the listed sites; the range checks.
3. Emulator (pattern of FL-08 `emu_serialiser.mjs` and #69's `emu_focal.mjs`, whole 32 KiB output compared with a stock run pre-filled with the expected fields): types 0/1/2 x gates (G1 ctx[28335] = 1, G2 den 100 / 10, G3 flag 1 / 0x8000, G4 no profile each block everything, stock-identical) x boundary values (focal 0, 1, 2000, 2001; f100 0, 70, 74, 75, 185, 9999; dist 0, 1, 60000, 60001, 0xFFFE, 0xFFFF; name 1 / 31 chars, no NUL in the table) x FL-08 art codes (ImageDescription still 37/37) x register test (a0, a1, d1, sp, d0 = 0x4949 at 0x6F567156) x canaries at 2252-2255, 2272-2275, 2563, 2596, 9340-9343, 9352-9355, 5536-5547. Negative controls: stock serialiser without the stub fails the write cases.
4. **Mutation** (CLAUDE.md rule): `mutmut` on the builder (>= 90 %); the stub by bit flips of every byte plus the operator mutants of the constants 28335, 2244, 256, 0x601E754E, 2564, 2595, 2256, 2260, 2264, 2268, 9344, 9348, 1999, 5, 10, 60000, 0xFFFF, branch senses (as #69: 63 / 69 killed with bit flips only). Expected equivalent survivors: upper bytes of a `movhu` absolute address that the bus ignores, displacement +1 over a no-op `mov a2,a0`; each survivor listed with its reason. The decoded-target test kills a call-target off by one.
5. **CRAP** (threshold 30): `xf` has 14 decision points (4 gates, 1 loop, 1 focal, 1 f100, 3 dist, 4 relaxed branches), straight-line otherwise: complexity about 15, CRAP = 15 at full instruction coverage (I). If a case is missing it rises steeply (coverage 0.8 gives 15^2 x 0.008 + 15 = 16.8). Builder functions <= 10 each; report numbers from coverage.py branch data plus radon.

## 7. Camera test checklist (owner; flash as always, OK-held updater)

Set up: English, RAW+JPEG, empty card, manual lens on an adapter, an electronic MFT lens, exiftool. **M0 first** (stock, no flashing): 3 manual-lens JPEG+ORF and 3 electronic-lens JPEG+ORF, `exiftool -a -G1 -s -LensModel -LensType -FocalLength -FNumber -MaxApertureValue -FocusDistance -ImageDescription -AspectRatio -AspectFrame`; keep them (they are also #67 M2 / #72 M0).

| # | Do | Pass if |
|---|---|---|
| C0 | Flash `e-p1-v26-exiffix`, MENU > Setup > FIRMWARE | BODY 2.6 |
| C1 | Manual lens, shoot as M0 | JPEG **and** ORF: LensModel `TEST LENS 58/2`, FocalLength 58 mm, FNumber 2.0, FocusDistance 3 m; **every other tag equals M0** (diff of the two dumps) |
| C2 | P, A, S, M, ART 1-6, a film look in P, a 3-shot burst, self-timer, RAW only, JPEG only, RAW+JPEG | Every file has all four; if a shot type misses them, G1 or G2 blocks a capture ctx: drop G2, then G1, and report (the gate ladder, section 8 D2) |
| C3 | Electronic lens, shoot | Native LensModel, FocalLength, FNumber, FocusDistance as M0 for that lens; remove it: the test values return |
| C4 | Re-encode an **M0 file** (shot before flashing) with RAW Data Edit and with JPEG Edit (resize) | The new file shows the **source's** lens fields (blank for a manual lens), never `TEST LENS 58/2` (G1 / G2 work) |
| C5 | ART shot, P Natural shot | ImageDescription = film name / `OLYMPUS DIGITAL CAMERA` as FL-08 (chain intact); ArtFilter and PictureMode as stock |
| C6 | Aspect 4:3, 3:2, 16:9, 1:1 (and 21:9 / 65:24 if the aspect build is merged) | AspectRatio / AspectFrame equal M0 / v25 for that aspect; the stub never touches them |
| C7 | `tools/photo_check.py` on the card; open ORF in LibRaw / Lightroom | 0 errors, ORF opens |
| C8 | Power off/on, shoot | Same result |
| C9 | Regression: `docs/camera-checklist.md` rows 1-13, playback of the new shots, RAW+JPEG burst | All pass |
| C10 | Hold OK at power-on with v25 alone in `DCOLYMP` | Updater runs (recovery) |
| F3 | (with #67 build) 4-shot burst, switch the profile while writing | Frames show either profile, never a corrupt field; note how many switched (decides D3) |
| F4 | `exiftool -v3` of one JPEG at FocusDistance | numerator 3000, denominator 1 (ExifTool prints `3 m`, I); INF profile prints `inf` |

## 8. Decide before build

| # | Decision | Options and what decides it |
|---|---|---|
| D1 | Hook | Serialiser (this spec). Reversal condition: C4 shows relabelled re-encodes that G1 / G2 cannot stop; then add #68's F2 hook as the only gate (U) |
| D2 | Gate ladder if C2 shows missed shot types | Drop G2 first (den 256), then G1; each step widens the risk of relabelling re-encodes (C4 decides). Settled by C2 / C4 |
| D3 | Serialise-time read vs snapshot | Accept (this spec, F3 measures). A true snapshot needs a second site |
| D4 | Lens-present test | `0x601E754E == 0` (as #67-#72). If M0 shows a dumb adapter sets it, use the ctx-identity test from #68 D5 (LensType 6 B == 0 and LensModel[0] == 0) in G3 |
| D5 | FNumber denominator | 10, as stock (V 0x6F1BC10A); #70 D2. #67 text "100" is wrong |
| D6 | FocusDistance unit | mm numerator, denominator 1 (ExifTool Olympus.pm comment, I). Confirm with M0 on an electronic lens at MF (#72 M0) before trusting `cm x 10` |
| D7 | `lens_find` entry | 0x6F338020 once #67 is built; `exiffix` uses the 0x6F33E1A0 stand-in. One symbol in the builder |
| D8 | Tier 2 (#68 Exif 0xA434 via FlashpixVersion) | Independent data ops; reads the same ctx+2564 bytes. Owner choice per #68 D2 |
| D9 | Writer W5 for aspect tags | Not proposed (section 2.4) |
| D10 | Build names / digit | `e-p1-v26-exif`, `e-p1-v26-exiffix`, digit 6 |

## 9. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| G1 / G2 block real shots | no lens fields in some files (stock EXIF kept, harmless) | U (C2) |
| G1 / G2 pass for a re-encode | an old photo gets the current profile | U (C4); D1 reversal |
| The second ctx region (2564, 9344) not yet proven on a camera | missing or wrong maker-note field | I: stock fills the same bytes for electronic lenses and the real serialiser run reads them back (#68 emulator 10/10); C1 decides |
| Stub clobbers a live register | crash in the writer task | I: d2, d3, a2, a3 are dead (V by Opus checks of FL-08 / #69); emulator register test |
| `divu` / `mul` mis-encoded | wrong FNumber / distance | I (assembled, not run); emulator boundary cases |
| FL-08 tail rewrite | broken ImageDescription | V by diff test; C5 |
| Other builds that still carry #68 / #69 / #67 EXIF hooks | two writers on one entry | builder refuses overlapping ops at 0x3D5D31 |
| E-P2 | ctx offsets and the 28335 / 2244 gates are E-P1 values | U; one adapter row (`0x6F567151 -> 0x6F59364C`, #85), offsets to re-check |

Rollback: hold OK at power-on with v25 (or stock) alone in `DCOLYMP`. The hook is in the still-write path, after the card-update decision 0x6F1BB018 (V, FL-08 note). No setting is written.

## 10. Effort

**M.** One 172-byte stub, a builder of the FL-08 pattern, one emulator harness (three exist in the scratch of #68 / #69 and FL-08), and the edits to five specs. Camera: M0, then C0-C10. #67's loader is needed only for real values; `exiffix` proves the whole write path without it.
