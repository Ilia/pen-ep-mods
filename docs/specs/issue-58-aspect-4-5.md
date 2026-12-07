# Spec: issue #58 (AR-05) vertical portrait 4:5, build `e-p1-v26-ar45`

Issue: https://github.com/Ilia/pen-ep-mods/issues/58. Related: #57 (AR-04, 2:1: asks the same code question), #59 (AR-06 custom aspect), #65 / #66 (aspect and film, aspect on Fn).
Written 2026-12-08 from static research. Nothing here is built or camera-tested. Labels: **V** read from the bytes (address given) or from a
camera-passed / Opus-verified note, **I** inferred, **U** needs a camera measurement. "Decide before build" (section 11) items are open choices, not guesses.
Block-0 offset = address - 0x6F191420. Stock = `OLY_E_068_1402_0000_0000.BIN`. Prior art: `research_notes/E-P1 aspect ratios/README.md` stages 1-6
(`build_ar1.py`, `build_ar2.py`, `build_ar6.py`), `docs/specs/issue-65-aspect-film-combination.md`, `issue-66-aspect-fn.md`.

## 1. Goal and acceptance (from the issue, AR-05, plus the AR-11 criterion folded in)

Add 4:5 portrait framing as a native IMAGE ASPECT value. Sensor-coordinate and EXIF orientation behaviour is defined (section 3.3), not a forced rotation.

| Id | Criterion | Pass if |
|---|---|---|
| AT1 | Shoot horizontal and vertical with the grid | displayed orientation and ratio match section 3.3; RAW full sensor; thumbnails right |
| AT2 | Negative / fallback | stock aspects, 5:4, 21:9, XPAN unchanged; no partial state, no hang; with another aspect selected nothing of 4:5 shows |
| AT3 | Regression: `docs/camera-checklist.md` rows 1-13 plus section 9 | all pass; `tools/photo_check.py` 0 errors |
| AT4 | Evidence | sha256 of stock and build, photos, expected v actual, open items |
| AR-11 | RAW stays 4032x3024 (+ border), same size and layout as a 4:3 ORF | ORF decodes with photo_check; same pixel size as a 4:3 ORF |
| FR2 | No new persistent setting | setting 396 (prm 0x3081) only |

Non-goals: other aspects, Fn assignment (#66), orientation-aware crop (section 3.3, option C).

## 2. Verdict

**Feasible, effort M, almost all table and data edits. One new aspect code is used: 7 (stock 6:5).** New code about 0 B (one optional 24 B stub, D3).
A 4:5 crop of the 4:3 sensor is a **pillarbox (width class)**, like stock 5:4 / 6:5 / 3:4: crop 4032 x 0.6 = 2419 wide, 3024 tall, output 2416 x 3024 (7.3 MP).
It reuses the camera-proven 5:4 path (code 5) with other numbers. The stock firmware already had portrait-pixel output (code 9, 3:4, 2272 x 3024; now repurposed for XPAN), so a W < H output is a stock design (V), but has never run on this camera (U).

**Is it different from 5:4 shot vertically? Yes, and it is worth less than it looks (I, with one free camera test deciding, T0).**

| | 5:4 (code 5) with the camera turned upright | native 4:5 (this spec) with the camera held normally |
|---|---|---|
| File | 3776 x 3024 sensor crop; Orientation tag rotates it, so it displays 3024 x 3776 = exactly 4:5 (I: tag written by the accelerometer, T0) | 2416 x 3024 portrait pixels; Orientation 1 |
| Pixels | 11.4 MP, 94 % of the sensor width | 7.3 MP, 60 % of the sensor width |
| Live view | pillar 304 x 240 on the landscape LCD, scene sideways | pillar 192 x 240, scene upright |
| Held upright, the 4:5 file | already 4:5 | shows 5:4 landscape (the tag rotates it): wrong for the purpose |
| Cost | none today | M, one aspect code, one text slot |

So 4:5 only wins when the photographer wants to compose a portrait **without turning the camera** (tripod, grip, wide lens). The Instagram use (1080 x 1350) is
served better by 5:4 upright. Recommendation: run T0 first; build `ar45` only if the owner wants the no-rotate framing (D1).

## 3. Facts

### 3.1 Aspect codes and classes (V unless marked)

| Fact | Where |
|---|---|
| Setting 396, prm 0x3081, value = code; value list record 0x6F4A5408; ar6x list `[1,3,2,4,5,8,9]` at 0x6F33A100 | ar1 / ar6x |
| Ratio table 10 x `{num,den}` at 0x6F595270: `(4,3)(3,2)(16,9)(6,6)(19,15 in ar3+)(7,6)(6,5)(21,9)(65,24)(16,9)`; **code 7 = idx 6 = (6,5), width class, unused by the UI** | 0x6F59527C |
| Width class lists: still class list {4,5,6,7,9 (ar2: 9 moved)} at 0x6F5767D3; LV jump tables 0x6F595B28 / 0x6F595AD8 idx 6 = width handler (0x6F533C93 / 0x6F532C7C); AspectFrame jump table 0x6F5ADB58 idx 6 = 0x6F572391 (width) | read |
| Codes used: 1-4 stock, 5 5:4, 8 21:9, 9 XPAN. **6 (7:6) and 7 (6:5) are free.** #57 (2:1) needs one of them; 2:1 is height class, so it needs the class flip that 8 / 9 got in ar1/ar2 | I |
| Stock code 9 (3:4) row = 2272 x 3024: portrait output exists in the size tables | 0x6F5ADCB0 row 9 |
| EXIF: tag 0x1112 (code, RAW flag) = image params +0x15A2; AspectFrame 0x1113 = +0x15A4 from the W/H rows (width handler), so L = centred (808,0,3223,3023) | README stage 2 |
| An accelerometer exists (3-axis, tasks PER_ROTATE / PER_SLOPE) and stock writes EXIF orientation | `third_party/EPM2Mod/.../hardware.md` (V driver, I populated) |

### 3.2 What the width class needs, and why 7 is the cheapest code

Chains read the code and compute the crop from the full frame. For code 7 the `*6/5` immediates are one byte each away from `*4/5` (V, disassembled):

| Chain | Code 7 stock | 4:5 |
|---|---|---|
| sensor crop 0x6F5567E8 | `mov 10,d1; udf00 9,d0` = w*9/10 | `mov 5,d1; udf00 3,d0` = w*3/5 = 2419 |
| scaled-frame chains 0x6F56EC85 / 0x6F56EFEF / 0x6F56F967 | `udf00 6` with `mov 5` already present = h*6/5 | `udf00 4` = h*4/5 |
| playback caps 0x6F54FEF4 | w > 2304 -> 2304 x 1920 | w > 1536 -> 1536 x 1920 |

Code 6 (7:6, `/6`) would need an extra `mov 5` (no room in place), so 7 is the code.

### 3.3 Orientation behaviour (definition; I until T2)

Stock aspects are defined in **sensor coordinates**; the orientation tag is added by the accelerometer on top and never changes the crop. 4:5 follows the same rule:
2416 x 3024 portrait pixels, tag from the accelerometer. Camera held normally: 4:5 portrait displays as 4:5. Camera upright: the file is rotated to 5:4 landscape.
Option C (not specified, U): crop by orientation (upright = 5:4 crop, tag rotates it to 4:5). It needs the accelerometer read in the crop chain and in live view; do not build.

### 3.4 Live view, the part that can freeze (V)

The LCD rect table (ar5p copy, 9 records of 10 B at 0x6F33A230) is read by the normal LV (0x6F532B33) and the art-task LV (0x6F532BEB, ART 2 / 5) with index = code - 1.
**Record 6 in ar6x / ar6bx is the stock garbage `(960,180,640,326,640)`** (V). A garbage record caused the 65:24 freeze (ar5i note). It must be replaced:
`(code 7, w 192, h 240, x 64, y 0)`. The record's code field must equal the aspect code (face task compares it with prm 0x3081 at 0x6F56C548; ar6 Opus note).
Window numbers for (4,5): width cells `60*4/5 = 48` of 80 (even), 384 of 640, 1152 of 1920, 192 of 320: all even and 16-aligned, so none of the odd-width shear of 5:4 (ar2, fixed by 19:15) applies (V, formulas of 0x6F5322A7 / 0x6F532417 / 0x6F5331EE / 0x6F53372E).
U: the hardware accepts a 48-cell-wide window (stock never ran below 60 wide; 65:24 runs 29 tall).

## 4. Start point and patch strategy

Start from `builds/e-p1-v26-ar6bx.json` (352 ops; its rect records 4 and 7 are Opus-confirmed but **not yet camera-tested**) if ar6b has passed, else `e-p1-v26-ar6x` (camera-passed, 352 ops). Never edit either. New builder
`research_notes/E-P1 aspect ratios/build_ar7.py` (name free) reads the base op list, **replaces** 20 of its ops (section 6) and **adds** the ops of section 5. Every stock byte is asserted (`expect`), no byte touched twice.

## 5. Patch sites, code 7 (all V from the stock image; `new` = 4:5)

| Address | Block-0 offset | Stock -> new | What |
|---|---|---|---|
| 0x6F5567EA (7 B) | 0x3C53CA | `850af063f90009` -> `8505f063f90003` | sensor crop w*9/10 -> w*3/5 |
| 0x6F56ECF1 | 0x3DD8D1 | `06` -> `04` | chain 1 `udf00 6,d1` -> 4 |
| 0x6F56F05F | 0x3DDC3F | `06` -> `04` | chain 2 `udf00 6,d0` -> 4 |
| 0x6F56F9C6 | 0x3DE5A6 | `06` -> `04` | chain 3 (vignette radius) -> 4 |
| 0x6F54FEFC | 0x3BEADC | `0009` -> `0006` | playback cap compare 2304 -> 1536 |
| 0x6F54FF01 | 0x3BEAE1 | `0009` -> `0006` | playback cap width 2304 -> 1536 (height tail 1920 stays) |
| 0x6F4054AA | 0x27408A | `9804` -> `5202` | op 161 playback icon, code 7: 1176 -> text GUI 594 |
| 0x6F59527C | 0x403E5C | `0605` -> `0405` | LV ratio idx 6 (6,5) -> (4,5). Note ar6 op 0x403E5E / ar3 op 0x403E58 are neighbours, not overlapping |
| 0x6F33A26C (10 B, inside the rect-table op) | 0x1A8E4C | (960,180,640,326,640) -> `0700 c000 f000 4000 0000` | rect record 6 = (7,192,240,64,0); **replace the whole 90 B rect-table op** (ar6bx op 349 at 0x1A8E10, or the ar5p / ar6 op) |
| 0x6F5AD374 | 0x41BF54 | `100030010000f000` -> `400000010000f000` | AF area row 7 (64,256,0,240) |
| 0x6F5AD49C (8 B) | 0x41C07C | `0f0000002001f000` -> `3f000000c000f000` | face-frame row 7 first quad (63,0,192,240); clamp pair 39,0,279,239 stays (D5) |
| 0x6F410C8C | 0x27F86C | `1000` -> `4000` | bars element 3205 rect 1 width 64 |
| 0x6F410CA0 | 0x27F880 | `30010000` -> `00010000` | rect 2 x 256 |
| 0x6F410CA4 | 0x27F884 | `1000` -> `4000` | rect 2 width 64 |
| 0x6F401B9C | 0x27077C | `da02` -> `5202` | menu value element 776 (code 7) text blank -> GUI 594 |
| 0x6F4437BE | 0x2B239E | `da02` -> `5202` | SCP value element 2559 -> 594 |
| 0x6F458020 | 0x2C6C00 | `9804` -> `5202` | icon element 4588 (code 7) icon 1176 -> text 594 |
| 0x6F439D82 | 0x2A8962 | `da04` -> `da02` | help picture element 2143 (6:5 picture) -> blank |
| block 1 0x21EFF4 (12 B) | block 1 | `00 x12` -> `0300 0100 3400 3a00 3500 0000` | English text "4:5" in the spare tail of the XPAN slot (slot 0x21EFE6, 28 B, record 14 B) |
| block 1 0x221AB4 (4 B) | block 1 | `58e9e8af` -> `14e9e8af` | text 538 (GUI 594, was print size "A0") pointer -> 0xAFE8E914 = 0x21EFF4 |

Size, list and table edits for code 7 (index 6 of each; the builder reads them, `new` from the rule in section 5.1):

| Table | Address | Stock -> new |
|---|---|---|
| W row 7 (18 x u16) | 0x6F5ADCB0 + 36*6 = 0x6F5ADD88 | cols 0,4,17 3632 -> 2416; 2: 144 -> 96; 3: 1728 -> 1152; 5: 576 -> 384; 6: 912 -> 608; 7: 1152 -> 768; 8: 1440 -> 928; 11: 2304 -> 1536; 13: 2880 -> 1920 |
| H row 7 | 0x6F5ADDF4 + 36*6 = 0x6F5ADECC | cols 3: 1440 stays; 6: 760 stays; 8: 1200 -> 1160; 13: 2400 stays (others 3024 / 480 / 960 / 1920 / 120 stay) |
| size lists `{code,0,w,h}` keys 0, 4, 5, 6, 7, 8, 11, 13, 17 (key 1 = 1920x1080 stays) | 0x6F3EEB8C table; records of code 7 at 0x6F3EE6B4, 0x6F3EEB1C (key 4), 0x6F3EEACC, 0x6F3EEA7C, 0x6F3EEA2C, 0x6F3EE9DC, 0x6F3EE8EC, 0x6F3EE84C, 0x6F3EE70C (w,h at +4) | same numbers as the rows; key 4 (320 set) 288x240 -> 192x240 |
| RAM size sets (ROM images, entry = base + 4*code) | 1920: 0x6F34494C; 1280: 0x6F344974, 0x6F344A40; 640: 0x6F344A14, 0x6F344A68; 320: 0x6F34499C, 0x6F344A90; 160: 0x6F3449C4, 0x6F3449EC, 0x6F344AB8 | (1728,1440) -> (1152,1440); (1152,960) -> (768,960); (576,480) -> (384,480); (288,240) -> (192,240); (144,120) -> (96,120) |
| A grid width 0x6F5AE076 | | 72 -> 48 |
| C frame width 0x6F5AE09A | | 280 -> 192 |
| E full width 0x6F5AE0BE | | 3632 -> 2416 |
| G thumb x offset 0x6F5AE158 | | 8 -> 32 |
| T1 crop box width 0x6F5AD8F2 (u8) | | 18 -> 14 (I, extrapolated: 3:4 = 14; U) |
| crop-box pair 0x6F5A3520 | | (18,18) -> (14,18) |
| area % 0x6F5ADFCE + 9*r, 18 rows (u8) | | 90 -> 60, 88 -> 59 (x 2/3) |
| unchanged for code 7 | B 60, D 240, F 3024, H 0, T2 18, jump tables, class list, AspectFrame jump table | |

### 5.1 Size rule (I)

Stock rows keep W a multiple of 16 and H a multiple of 8 and pick H near the 4:3 height so that W is exact (6:5: 3632x3024, 912x760, 1440x1200). For 4:5 that means H = 40 j, W = 32 j:
**2416x3024 (L, the sensor height; 0.15 % off), 1920x2400, 1536x1920, 1152x1440, 928x1160, 768x960, 608x760, 384x480, thumbnail 96x120**, all exact except L. Menu size order maps columns 0/4/17 = L, 13 = 3200, 11 = 2560, 8 = 1536, 7 = 1280, 6 = 1024, 5 = 640 (README stage 2). Playback caps 1536 x 1920 (V formula, I result). AspectFrame at L: (808,0,3223,3023).

## 6. New data and replaced ops

Value list, strip lists, strip element: the ar1 data (ar6bx ops 193-198, 292 B at 0x6F33A100-0x6F33A224) has no room for one more entry (12 B slack before the rect table 0x6F33A230). Re-emit them at **0x6F33A300-0x6F33A47F** (this spec's claim, 312 B used):

| Data | Address | Size | Content |
|---|---|---|---|
| value list | 0x6F33A300 | 12 | `[1,3,2,4,5,7,8,9,0xFF]` (menu order; 4:5 after 5:4) |
| LC strip list (189 / 191) | 0x6F33A30C | 36 | `{51,22}` + 8 pairs {code, icon-or-text GUI} |
| LC value text list (185) | 0x6F33A330 | 36 | `{51,0}` + 8 pairs {code, text} |
| icon list (194 / 207) | 0x6F33A354 | 32 | 8 pairs |
| icon list of element 3313 (no 4:3) | 0x6F33A374 | 28 | 7 pairs (codes 2,3,4,5,7,8,9) |
| element 2773 (LC aspect strip) | 0x6F33A390 | 168 | WB geometry copy, list pointers and counts as ar1 with 9 (header + 8) |

Text / icon GUIs: 4:5 = **594** (text 538). Others as in ar1 (5:4 593, 21:9 591, XPAN 590); icons 4:3 1389, 16:9 1172, 3:2 1173, 6:6 1177, 5:4 1175.
Replaced ops (the stock fields now point to the new data; counts +1): value record 0x6F4A5408 +4 ptr and +12 n 7 -> 8; element-table slot 2773 (0x6F45AA0C + 4*2773); element 3045 (n 8 -> 9, list); element 4667 (n 7 -> 8, list); icon elements 2756, 3312 (n 8) and 3313 (n 7), lists; the 6 data ops themselves are dropped or re-emitted. Test: no word of the final image points into 0x6F33A100-0x6F33A224 (dropped) or is left dangling.
The Live Control strip scrolls: stock WB has 11 values in the same 7-slot strip 2784 (V, list 0x6F42CF14), so 8 values are fine (I).

## 7. Build spec, builder, tests

- Spec: `builds/e-p1-v26-ar45.json` (new). Starts from `e-p1-v26-ar6bx` (or `ar6x`), D2. Version string unchanged (shows 2.6).
- Builder: `build_ar7.py` (structure of `build_ar6.py`: base op list, `Edit`/`finish`, assert every `expect`, `make.apply` + `verify`). Optional stub D3 goes at **0x6F1B4B60-0x6F1B4B7F** (32 B; ar2's stubs end 0x6F1B4B52, #27 starts 0x6F1B4C00).
- Unit tests `test_ar7.py` (pytest, as `test_ar6.py`): (1) the diff against the base is exactly the section 5 sites (byte-exact, decode back by hand); (2) record 6 = (7,192,240,64,0) and every other record equals the base; (3) code 8 / 9 / 5 rows and chains untouched (diff test); (4) the size rows are 16 / 8 aligned and W/H within 0.2 % of 0.8 (except L, 0.15 %); (5) the value list decodes to 8 codes and every list pair / count matches; (6) no pointer into the dropped range, stock 0xFF + pointer scan of 0x6F33A300-0x6F33A47F (as `test_no_new_space_and_no_pointer_into_the_table`); (7) text record decodes to "4:5" and the entry points at it, the neighbours (XPAN, 21:9) intact; (8) refusal of another base; CLI.
- Mutation: the repo's AST mutator (ints +1, hex digits, arithmetic / compare swaps) over `build_ar7.py`, expect >= 95 % killed. Known-equivalent survivors from ar6: `sys.path.insert(0 -> 1)`, `json.dumps(indent)`, `sys.argv[1:]` under `__main__` (killed by the CLI test when run). Every other survivor is a missing test: write it.
- CRAP: threshold 30; the builder is flat (functions of complexity <= 5 in ar6); report coverage from the pytest run. Any function over 30: split it.
- `tools/release_check.py` for the build before flashing. `tools/photo_check.py` needs no change: `aspect_name` uses max / min so 2416x3024 reads as "5:4" (V; it cannot tell portrait from landscape, so check pixel width < height by hand or add a `4:5` portrait test).

## 8. Camera test checklist (set 4:3 before each flash; do not leave 4:5 selected at power-off)

| # | Do this | Pass if |
|---|---|---|
| T0 | **On ar6x (no new build):** 5:4, RAW+JPEG, shoot camera held normally and turned upright (both ways). Read Orientation with exiftool or the Photos app | upright file displays 3024x3776 (Orientation 6 / 8); normal file displays 3776x3024. Decides D1 |
| T1 | ar45: MENU > IMAGE ASPECT | 8 entries incl. "4:5" after 5:4; row value, SCP value and LC strip show "4:5" |
| T2 | OK (Live Control) aspect row, scroll across all 8 | cursor and label follow; no stuck strip |
| T3 | 4:5 live view in P, with a moving hand | picture moves (no freeze), 192 x 240 window, 64 px bars each side, no diagonals; AF frame and face frame inside the picture |
| T4 | Shoot L and S, camera held normally | JPEG 2416x3024 and 384x480, centred; rec-view ends; LV continues; second shot works |
| T5 | Same, camera held upright | file saved; orientation per section 3.3; no hang |
| T6 | ORF of the L shot | pixel size and file size as a 4:3 ORF (AR-11) |
| T7 | All 7 JPEG sizes at 4:5 | sizes as section 5.1; `photo_check.py` 0 errors |
| T8 | Playback, zoom, INFO | shown fully inside the 1536x1920 cap; icon / label "4:5" in INFO |
| T9 | ART 2 and ART 5 (art-task LV) and ART 6 (vignette) at 4:5 | LV moves, shot completes, framing right |
| T10 | Centre check | crop is centred (compare a shot of a ruler or chart; AspectFrame (808,0,3223,3023)); no colour fringe or Bayer shift (odd width 2419, D3) |

Pass criteria are exact: no hang, no freeze, sizes as listed, ORF unchanged.

## 9. Regression list

4:3, 3:2, 16:9, 6:6, 5:4, 21:9, XPAN: LV moves and one shot each, same sizes as in ar6x; menu, LC strip and SCP with each value; power-cycle keeps the value; checklist rows 1-13; #65 film x aspect run (ART 1-6 each at 4:5 only after #65 AT1 ran at 5:4); burst with a film look still blocked.

## 10. Rollback

Reflash the stock or previous release with the updater; holding OK at power-on enters the updater if the build does not boot. Before downgrading set the aspect to 4:3: a stored 7 is a stock code (6:5) the stock list does not offer (I, as the ar1 note says for 5/8/9). The build only changes ROM data and one 1-byte family of immediates; no RAM, no settings layout.

## 11. Decide before build

| Id | Decision | Default |
|---|---|---|
| D1 | Build at all? 5:4 upright already gives 4:5 (11.4 MP). Run T0 first | build only if the owner wants the no-rotate framing |
| D2 | Base: `ar6bx` (rect records 4 / 7 fixed, untested) or `ar6x` (passed). Flash order ar6b then ar6bx first if ar6bx is the base | ar6x until ar6b passes |
| D3 | Odd crop width 2419 (stock 5:4 3780, 6:5 3628, 3:4 2268 are even). Option: 24 B stub after the multiply (`and -16` on the width) at 0x6F1B4B60. No small `N/D` gives 2416 (searched) | in-place immediates; add the stub only if T10 shows an offset or fringe |
| D4 | Text: reuse print-size slot 538 "A0" (other languages keep "A0" in that slot), or icon 1174 (3:4 picture, wrong ratio) | text 594 |
| D5 | Face-frame clamp pair for row 7: keep 39,0,279,239 (every stock pillar row except 3:4) or inset like 3:4 (about 82..238) | keep |
| D6 | Drop ar1's 6 data ops (frees 292 B) or keep them as dead data | drop, with the pointer test |
| D7 | **Code 7 is claimed by #58; #57 (2:1) should take code 6.** Both need the owner's word; there is no code 10 | 4:5 = 7, 2:1 = 6 |
| D8 | T1 / T2 values (14) for the crop box; U which job consumes them | 14 |
| D9 | #59 (custom aspect) would have no code left (all 9 used) | out of scope here |

## 12. Free space and clashes (read all docs/specs/*.md and README, 2026-12-08)

Claimed here: **0x6F33A300-0x6F33A47F** (inside the aspect run 0x6F33A100-0x6F33B800; #65 holds 0x6F33A290-0x6F33A2EF, rect table 0x6F33A230-0x6F33A289 is the base's), optional stub **0x6F1B4B60-0x6F1B4B7F** (aspect run 0x6F1B4B00-0x6F1B5F00, below #27's 0x6F1B4C00), block 1 text bytes 0x21EFF4-0x21EFFF and table entry 0x221AB4. No RAM, no 0x6F334200 s0 run, no 0x6F1B5F00 screen-aids body.
Clashes: (1) code 7 vs #57; (2) the rect table op is replaced by this spec (and by #65 if it is built); (3) #66 / #28 value-list order gets one more entry (`[1,3,2,4,5,7,8,9]`); (4) text 538 is taken (#30 holds 536, ar1 534 / 535 / 537).
