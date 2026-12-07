# Spec: issue #65 (AR-12) aspect ratio and film combination, build `e-p1-v26-arfilm`

Written 2026-12-08 from static research. Nothing here is built or camera-tested. Labels: **V** read from the bytes (address given) or from a
camera-passed / Opus-verified research note, **I** inferred, **U** needs a camera measurement. "Decide before build" items are open
choices, not guesses. Block-0 offset = address - 0x6F191420. Stock = `OLY_E_068_1402_0000_0000.BIN`.
Prior art: `research_notes/E-P1 aspect ratios/README.md` (stages 1-5), `research_notes/E-P1 art filters in PASM/`, `research_notes/E-P1 SD loader/`
(`vignette.md`, `buffered-path.md`), `research_notes/E-P1 art filter live view/pin-hole.md`. The 65:24 live-view freeze is being tested
(`e-p1-v26-ar5i`, `e-p1-v26-ar5p`); this spec works on top of either (section 4).

## 1. Goal and acceptance (from the issue, AR-12, plus the AR-11 criterion folded in)

Each film look (ART 1-6, in the ART dial and as Picture Mode 7-12 in P/A/S/M) must work with 5:4, 21:9 and 65:24 and the stock aspects.

| Id | Criterion | Pass if |
|---|---|---|
| AT1 | Cross product film x aspect, including ART 2 (glow), ART 5 (mono), a vignette slot and an ordinary slot | live view framed right, JPEG has the aspect's pixel size, ORF full frame, playback right, no hang |
| AT2 | Negative / fallback | stock aspects unchanged; stock Picture Mode unchanged; invalid file / no look file = built-in look; no partial state, no hang |
| AT3 | Regression: `docs/camera-checklist.md` rows 1-13 | all pass; `tools/photo_check.py` 0 errors |
| AT4 | Evidence | sha256 of stock and build, photos, expected v actual, open items |
| AR-11 | RAW stays 4032x3024, same size and layout as at 4:3 | ORF of a new aspect decodes with photo_check; pixel size = 4:3 ORF; (maker-note aspect tags may differ, as at stock 16:9) |
| Burst | No burst bypass | sequential stays blocked with a film look at every aspect |

Non-goals: new aspects or sizes (AR-01..03 own them), Fn assignment (#66), new settings. FR2: no new persistent setting.

## 2. How stock works (facts to reuse, do not re-derive)

### 2.1 Which code path each film takes

| Slot (code) | Still path | LV path | Label |
|---|---|---|---|
| ART 1 (70), 3 (71), 4 (72) | **direct** one-pass develop+encode (0x6F572495 / 0x6F574BDE / 0x6F57668D), the same as P-mode; **buffered** (Pin Hole post-pass 0x6F56F8A3 via stub TA 0x6F1B3EFA) only if the slot has a vignette table (look file bit 3) | flags 8 only: normal LV (0x6F532B33) | V (`vignette.md`; jump table 0x6F595A98 entries read in ar5p: 70, 71, 72 -> 0x6F531DAD) |
| ART 2 (69) | **always buffered** (dispatcher 0x6F56EB62 -> 0x6F56F72A; 4032x3024 buffer, crop at JPEG time) | codes 69/78 -> 0x6F531DEA = flags 8,16,**32**: **art-task path** 0x6F532D4E -> 0x6F532BEB | V |
| ART 5 (74) | **always buffered** (0x6F56FA08, grain; 4032x3024 buffer) | LV code 83 -> 0x6F531DEA flags 8,16,**32** art-task path; code 74 (0x6F531ED3 path, use unknown) -> 0x6F531DC8 flags 8,16 | V (table), U (which path normal LV uses; pin-hole.md says 78..83) |
| ART 6 (73) | **buffered** (Pin Hole post-pass 0x6F56F8A3) if vignette on (VH), else direct | v22 reroute: codes 73 and 82 -> 0x6F531DAD: normal LV, no vignette | V (ar5p table: 73, 82 -> 0x6F531DAD) |
| P/A/S/M + Picture Mode 7-12 | same as the slot, via the v25 getter stub 0x6F1B2200 (returns the art code for tags 0xC011 and 0x9481 only) | same | V (`E-P1 art filters in PASM` Q5) |

The film stub reads prm 0xC011 and 0x9481 and passes every other tag to the stock getter (V, stub disassembly in the PASM note). The aspect is prm
0x3081 (setting 396) read at 12 other sites. So **film and aspect are independent in the setting layer** (V) and meet only in the pipeline below.

### 2.2 Aspect handling in the buffered still path (the part the ar2 edits cover, never camera-tested at 21:9 / 65:24)

| Step | Where | What it does with the aspect | Label |
|---|---|---|---|
| Develop to buffer | 0x6F56F446 | buffer = 4032x3024 for codes 69/74/78/83, else the **4:3 row** of the chosen size (`0x6F57533D(1, ctx[28220])` / `0x6F575351(1, ...)`); no crop here | V |
| Soft Focus / Grainy JPEG crop | 0x6F56EBAF, branch at 0x6F56EC2D | crop size = W/H table row of the code, column 0 (W 0x6F5ADCB0, H 0x6F5ADDF4), centre = buffer centre (98,100 = w/2, h/2). Rows 8, 9 patched by ar2: 4032x1728, 4032x1488 | V |
| Pin Hole / vignette-slot JPEG crop | 0x6F56EBAF (non-69/74 branch), chain 0x6F56EC85-0x6F56ECF8 | `cmp 2,3,8,4,5,6,7,9` on ctx[28274]; code 8: `3w/7` (ar2), code 9: `jmp 0x6F1B4B0C` stub = `24w/65` (`udf00 24,d1; mov 65,d0; jmp 0x6F56ECBB`, read in ar5p) | V |
| Second encode | 0x6F56EF53, chain 0x6F56EFEF; code 9 -> stub 0x6F1B4B1C | same | V |
| Vignette radius | 0x6F56F967 chain; code 9 -> stub 0x6F1B4B2C (`24w/65`, tail 0x6F56F9A4) | map built for the crop (cw, ch) of the 4:3 buffer: index 24 = crop corner at any aspect (`vignette.md`); the builder 0x6F1ED58F refuses cw > w or ch > h (V, 0x6F1ED5D9-0x6F1ED609) | V |
| Map cache key | 0x6F56F408 stores code / size / aspect (ctx[28274]) at 0x602682F0/F2/F4; compare at 0x6F56F8CC-0x6F56F8E4; also the map header (w,h,cw,ch) is compared by the builder | an aspect change rebuilds the map | V |
| Preview 640x480, thumbnail 160x120, rec-view | 0x6F56F682, 0x6F56F146 | sizes from the W/H rows (keys 5, 2) and obj fields; table driven | V (reads), I (that the result is cropped right) |

Crop arithmetic stays inside the 4:3 buffer for every new code: 21:9 `3w/7` <= h = `3w/4` (V), 65:24 `24w/65`, 5:4 `5h/4` = 3780 for h = 3024 <= 4032 (V).
The chain result differs from the output row by 1-2 rows (e.g. 2560: 1097 vs 1096), a resize, same kind as stock 3:2 (1706 vs 1696; stage 2 note).

**These chains run only in the buffered group** (callers 0x6F56EBAF, 0x6F56EDDD, 0x6F56EF53, 0x6F56F8A3). P-mode and direct ART shots use the
other ar2 sites (sensor crop 0x6F5567xx, size rows, class list), which the owner has shot at 21:9 and 65:24. So the buffered chains and their three
code-9 stubs (0x6F1B4B0C, 0x6F1B4B1C, 0x6F1B4B2C) have **never run on a camera** (I, strong: no other caller).

### 2.3 Live view: two readers of the LCD rectangle table

The table at 0x6F595288 has **4** records `{code, w, h, x, y}` (u16 each, 10 B): `(1,320,240,0,0) (2,320,212,0,14) (3,320,180,0,30) (4,240,240,40,0)` (V).
Indexes 4..8 read bytes behind it. In stock the records are the **destination rectangle on the 320x240 LCD canvas**: 3:2 = 320x212, y 14; 16:9 = 320x180, y 30 (V).

| Reader | Address | Used by | What `w,h` does | Label |
|---|---|---|---|---|
| normal LV | 0x6F532B33, `mov 0x6F595288,a3` at 0x6F532B62 (op offset 0x3A1744 in ar5p) | ART 1, 3, 4, 6 and P/A/S/M | fields 124/126 of the LV struct (window size) | V |
| art-task LV | 0x6F532BEB (called from 0x6F532D4E at 0x6F532DB8), `mov 0x6F595288,a2` at 0x6F532CB7 (op offset 0x3A1899 in ar5p) | **ART 2 and ART 5 only** (flag 32) | job fields 132/134 = **destination size of a crop-and-scale job whose output canvas is 320x240** (fields 120/122), source = 640x480 art frame cropped by the ratio table (height class: 640 x 1920*den/(3*num) = 274 rows for 21:9; width class 608 x 480 for 19:15) | V reads, I semantics |

Records for the new indexes in ar5p's copy (0x6F33A230, `(0-7 as read, 8 := 7)`): idx 4 `(960,240,640,436,640)`, idx 7 `(392,800,450,640,360)`, idx 8 = idx 7.
**800x450 and 240x640 are larger than the 320x240 canvas** (V numbers, I consequence: a scaler writing outside its canvas). The normal LV path has run idx 7 and idx 4
on the camera with these values (21:9 and 5:4 "work", README stage 3); the art-task path has not. The globals x, y, code
(0x6025D25C/58/5A) are written and only copied on (0x6F535835); no reader found (V: raw scan of all aliases).

### 2.4 Other facts

| Fact | Address | Label |
|---|---|---|
| The art-task LV path is taken when message flags 8, 16 and 32 are all set (0x6F532EA4-0x6F532EBF); flag 4 or 32 clear = normal path | 0x6F532E85-0x6F532EBF | V |
| LV jump table by code 69..84: 69, 78, 83 -> 0x6F531DEA (flag 32); 74 -> 0x6F531DC8; 70-72, 79-81, 84 and (v22) 73, 82 -> 0x6F531DAD | 0x6F595A98 (offset 0x404678) | V (ar5p) |
| Both LV class jump tables put idx 1, 2, 7, 8 in the height class (art path 0x6F595AD8, normal 0x6F595B28) | read in ar5p | V |
| No burst-rule condition reads setting 396 (conditions use 0, 5, 35, 36, 41, 42, 50, 65, 90, 146, 168, 170, 174, 218, ... 408, 411, 415, 429, ...) | rule table 0x6F48F7E0, 52 items scanned | V |
| RAW keeps the full sensor: job code = 1 when RAW (`movhu d0,(138,a0)` at 0x6F573A58); ORF has the full frame, the aspect only lives in tags 0x1112/0x1113 | 0x6F573A2A-0x6F573A5C, 0x6F572320 | V (code), U (ORF tags with a film) |
| Pin Hole LV has a stale ratio-table copy 0x6F595B98 read only by 0x6F534A7C; unreachable while 73 and 82 stay rerouted | `aspect ratios` stage 3 | V |
| Free runs (read every spec in `docs/specs/`, 2026-12-08): aspect owns 0x6F33A100-0x6F33B800 (stage 1 uses 0x6F33A100-0x6F33A224, ar5p 0x6F33A230-0x6F33A289) and 0x6F1B4B00-0x6F1B5F00 (stubs end 0x6F1B4B52). 0x6F33A290-0x6F33A300 is 0xFF in stock and in ar5p, no `builds/*.json` op touches it, no 32-bit word (0x6F or 0xAF alias) points into it | scanned 2026-12-08 | V |

## 3. Plan in two stages

**Stage A: validation only, no new build.** Flash the winner of ar5i / ar5p and run the matrix in section 6. It tells which of the risks below is real.
**Stage B: build `e-p1-v26-arfilm`** (contingency, section 4), made only if stage A shows an ART 2 / ART 5 live-view fault, or as the first flash if the owner
prefers to avoid the risk of a stuck camera (D1). Everything else (buffered JPEG chains) is already built; if it fails on the camera the fix is a
bisect build, not planned here (section 8).

## 4. Build `e-p1-v26-arfilm` (stage B)

Starts from `builds/e-p1-v26-ar5p.json` (352 ops) or `builds/e-p1-v26-ar5i.json` (350 ops), whichever passes the 65:24 test (D2). New spec, the old files stay.

| # | Address / offset | Stock bytes -> new | Size | Why |
|---|---|---|---|---|
| 1 | new data 0x6F33A290 / 0x1A8E70, budget 96 B (0x6F33A290-0x6F33A2EF) | 0xFF x 90 -> 9 records below | 90 B | art-task LV rectangle table with proper records |
| 2 | 0x6F532CB9 / 0x3A1899 (imm32 of `mov 0x6F595288,a2`) | ar5p: `30a2336f` -> `90a2336f`; ar5i / stock: `8852596f` -> `90a2336f` | 4 B | repoint the **art-task reader only** |

New code: none. Records (u16 LE x 5, all 9 = 90 B):

| idx | aspect | code, w, h, x, y | bytes | Label |
|---|---|---|---|---|
| 0-3 | 4:3, 3:2, 16:9, 6:6 | stock values | `0100 4001 f000 0000 0000` `0200 4001 d400 0000 0e00` `0300 4001 b400 0000 1e00` `0400 f000 f000 2800 0000` | V |
| 4 | 5:4 | `5, 304, 240, 8, 0` (ratio entry 19:15 = 76 of 80 cells = 304 px, 8 px pillars as ar3) | `0500 3001 f000 0800 0000` | I |
| 5, 6 | 7:6, 6:5 (unreachable from the menu) | as read today | `0c02 2003 5802 8002 e001` `c003 b400 8002 4601 8002` | V |
| 7 | 21:9 | `8, 320, 138, 0, 51` (bars 51/189, AF row, ar1) | `0800 4001 8a00 0000 3300` | I |
| 8 | 65:24 | `9, 320, 138, 0, 51` (same window as 21:9, as ar5i/ar5p) | `0900 4001 8a00 0000 3300` | I |

Full 90 B: `01004001f0000000000002004001d40000000e0003004001b40000001e000400f000f0002800000005003001f000080000000c02200358028002e001c003b400800246018002080040018a0000003300090040018a0000003300`
(generated from the table above and checked against the stock records; the builder must regenerate it, not paste it).
The normal-LV reader (offset 0x3A1744) keeps the camera-passed ar5p table (or stock under ar5i), so the working P-mode live view does not change (D3).
Stock mapping: 21:9 = 7:5 slot, so idx 7 is the code-8 row; idx 8 = code 9.

Fallback edits if stage A shows the art-task path itself fails (not in `arfilm`; D4): send LV codes 69, 78, 83 to the normal path like v22 did for 73 and 82:
`ea` -> `ad` at 0x6F595A98 / 0x404678, 0x6F595ABC / 0x40469C, 0x6F595AD0 / 0x4046B0 (3 B, V stock bytes `ea1d536f`). Cost: ART 2 / ART 5 live view shows no
glow / grain preview (photos unchanged, I), no 85 ms throttle (U effect on AF/UI).

Builder: `research_notes/E-P1 aspect ratios/build_arfilm.py` (copy the structure of `build_ar5_opus.py`: read the base op list, assert every `expect`, assert 0x6F33A290-0x6F33A2EF
is 0xFF in stock and in every op of the base, refuse overlap, `make.apply` + `verify`). Reuse: `tools/make.py`, the ar5p op list. Output spec `builds/e-p1-v26-arfilm.json`,
version digit as the next free after the base (decide with the owner, D5).

## 5. Tests for the builder (before any flash)

- pytest `test_arfilm.py`: the op list = base + exactly 1 new op + 1 changed op; the 90 bytes decode back to the records in section 4; reader immediate = 0x6F33A290 (disassemble the patched site: `mov 0x6F33A290,a2`);
  the other reader unchanged; no op outside offsets 0x1A8E70-0x1A8EC9 and 0x3A1899; refusal if the range is not 0xFF; refusal on another base; CLI test.
- Mutation: AST mutator as in the stage 4/5 notes (ints +1, hex digit, arithmetic/compare swaps); expect >= 95 %; survivors triaged one by one (known equivalent: `sys.path.insert(0 -> 1)`, `json.dumps(indent)`, CLI `argv` under `__main__` if untested).
- CRAP: threshold 30; builder functions are tiny (expect <= 5). Report numbers with the build.
- Whole-image check: `python3 -I tools/release_check.py` style `apply` + `verify` clean; diff against the base = the 4 + 90 bytes only.

## 6. Camera test checklist

Flash order: set aspect 4:3, Picture Mode Natural, shooting mode P before every flash. Power off on 4:3 between risky tests. Look files: ship the six built-ins plus one SD look with a
vignette table in ART 1 (so ART 1 takes the buffered path) and no file for ART 3 / 4. Card with RAW+JPEG. Record each row.

| # | Do this | Pass if |
|---|---|---|
| 0 | ART dial, MENU > IMAGE ASPECT | the row exists and the 7 values can be chosen in ART (U: stock may hide it); the value is kept when turning ART <-> P |
| 1 | Direct slots first: ART 3, then ART 4 (no vignette), aspects 5:4, 21:9, 65:24: live view, half-press, one shot L, one shot 640 | LV shape as in P mode; JPEG sizes 3776x3024 / 4032x1728 / 4032x1488 and 640x(512/272/240); content centred, round circle; rec-view ends |
| 2 | ART 6 (buffered, vignette off or on) at the same three aspects | as row 1; if the vignette is on, corners darker at the crop corners, no band, no stripe; shot time about as stock Pin Hole |
| 3 | ART 1 with the vignette look file | as row 2; **colour** (checklist row 4); ART 5, ART 2, ART 6, ART 1 order kept |
| 4 | **ART 2 (Soft Focus / glow) and ART 5 (grainy mono) live view at 5:4, 21:9, 65:24** (stage A on ar5i/ar5p: only after rows 1-3 pass) | LV runs, picture is the right shape and centred, no tear, no freeze, no black frame; if not: stop, note which aspect and flash `arfilm` |
| 5 | ART 2 and ART 5 stills at each aspect, L and 640 | JPEG size as row 1; glow / grain visible over the whole crop; no hang or busy bar > 2x the 4:3 time; rec-view ends |
| 6 | RAW+JPEG at each film x aspect | ORF 4032x3024 decodes (photo_check), size within 1 % of the 4:3 ORF of the same film; `exiftool -a -G1 -s -AspectRatio -AspectFrame x.ORF` as the stage 2 note (U what it shows with a film) |
| 7 | Playback of every file: single, index, zoom, info page | right frame, "21:9" / "65:24" text where the icon is, no "cannot play" |
| 8 | P/A/S/M with Picture Mode 7-12 at the three aspects (one film is enough per slot class) | same result as the ART dial slot of that film |
| 9 | Burst: hold the shutter with a film look at 21:9 | still only one photo (ST-07 block holds) |
| 10 | Regression: 4:3, 3:2, 16:9, 6:6 with every film (LV + one shot), checklist rows 1-13, photo_check on the card | 0 errors; same sizes as before; film looks unchanged |
| 11 | Power-off with 21:9 / 65:24 and a film look, power on | camera starts, LV runs; set 4:3 before downgrading to stock |

Pass/fail per cell goes into a 6 x 4 grid (film x aspect) with columns LV, JPEG L, JPEG 640, ORF, playback.

## 7. Regression list

Direct-path ART JPEG (checklist 4), P/A/S/M shots, menu + LC + SCP aspect display (ar1 stage), peaking and zebra (LV overlay untouched), film name in EXIF (fl08, if merged), burst block (ST-07), SD looks (loader stage 5: ART 1 colour after ART 5 -> ART 2 -> ART 6), movie mode (aspect ignored, index forced 0/2 by 0x6F533D6C).

## 8. Rollback and risks

| Risk | Label | Mitigation |
|---|---|---|
| Buffered chains / the three code-9 stubs misbehave (wrong crop, hang) | U | first run in row 2/3; if it fails, bisect build: route code 9 chains to code 8's blocks (as ar5s did for the direct path) |
| ART 2 / ART 5 LV with 800x450 / 240x640 rectangles overflows the 320x240 canvas | I | stage A row 4 with the camera ready for a battery pull; `arfilm` records; fallback D4 |
| 65:24 LV window = 21:9 window (bars only) | V | already the ar5 design |
| 21:9 / 65:24 in the stored setting and an old firmware | I | set 4:3 before flashing stock; stock values 5/8/9 are out of range for the stock list |
| Vignette cost at 21:9 (CPU pass over the whole 4:3 buffer, as at 4:3) | I | no change; stock 16:9 does the same |
| Files from buffered shots have the thumbnail of the 4:3 buffer (EXIF 160x120) | U | check in row 7 / photo_check; same as stock 16:9 if so |

Recovery: the updater; holding OK at power-on. Nothing writes the card.

## 9. Decide before build

| # | Decision | Options |
|---|---|---|
| D1 | Run stage A on ar5i/ar5p first, or flash `arfilm` for the first ART 2 / ART 5 live-view test | recommended: stage A rows 1-3 first, row 4 on `arfilm` |
| D2 | Base build | the ar5i or ar5p that unfreezes 65:24; the spec text works on both |
| D3 | Should the normal-LV reader also get the proper records (cleaner geometry, but touches the camera-passed path) | recommended: not now |
| D4 | If row 4 fails on `arfilm`: fallback reroute of 69/78/83 to 0x6F531DAD, or fix the art-task geometry | owner / next research |
| D5 | Version digit, and whether it is merged with fl08 / s0 (free runs are separate: this build uses 0x6F33A290-0x6F33A2EF only) | owner |
| D6 | Real 65:24 live window (ratio entry 8 back to (65,24), record 8 `(9,320,118,0,61)`) | after ar5 passes, separate test |
| D7 | ORF tag expectations (`AspectRatio` byte pair, AspectFrame) with a film active | measure in row 6 |
