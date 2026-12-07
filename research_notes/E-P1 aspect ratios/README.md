# E-P1 2.6 aspect ratios (5:4, 21:9, 65:24 in the native IMAGE ASPECT list): findings, stage plan, stage 1 op list (2026-12-07)

Base `builds/e-p1-v25.json` (unchanged), fw 1.4 stock block 0 (runtime 0x6F191420 + offset). Nothing flashed, nothing in `builds/`, no commit.
Labels: **V** read from bytes or disassembly, **I** inferred, **U** unknown (needs the camera).
Scratch: `$S/ar/` (`$S` = `/private/tmp/claude-501/-Users-ilia-Source-shuttertime-marketing/5869423d-1ecb-4f20-98bf-3f8149e0a18a/scratchpad`):
`build_ar1.py` + `test_ar1.py` (copies here), `e-p1-ar1-oplist.json` (the stage 1 op list), `L.py`/`dis.sh` (read helpers).
Reproduce: `python3 -I build_ar1.py <out-dir>`; tests: `uv run --no-project --python cpython-3.12-macos-aarch64-none --with pytest python -m pytest test_ar1.py`.

## 1. What the bytes say

**The IMAGE ASPECT setting (V).** Setting **396**, prm **0x3081**, 1 B, default 1, saved. Value list record 0x6F4A5408 `{396, 0x80, values 0x6F49FF31, 0, n 4, w 1}` = **[1, 3, 2, 4]**
(menu order 4:3, 16:9, 3:2, 6:6). Stock has exactly these four (confirmed). Code = value (no code list): **1 4:3, 2 3:2, 3 16:9, 4 6:6**.
Texts: 396 "IMAGE ASPECT" (GUI 452); "16:9" 512, "4:3" 513, "3:2" 514, "6:6" 515 (GUI +56).
Menu: shooting menu screens 1, 2, 4 group 1 hold item 396 (row element 768, pop-up 769); the pop-up uses the op-52 list of table entry 0x6F4614D0
`{396, list 0x6F460AA0, count 9, key fn}` = **nine** records code 1-9 -> elements 770-778 (770-773 = the four texts, **774-778 = blank `{8,45,220,16,730,...}`**).

**The firmware already implements nine aspect codes (V).** The ratio table at **0x6F595270** (10 x `{num,den}` bytes) is `(4,3) (3,2) (16,9) (6,6) (5,4) (7,6) (6,5) (7,5) (3,4) (16,9)`:
code 5 = **5:4**, 6 = 7:6, 7 = 6:5, 8 = 7:5, 9 = 3:4. The output size tables (W 0x6F5ADCB0, H 0x6F5ADDF4, 9 rows x 18 u16, row = code - 1, read by 0x6F57533D/0x6F575351/0x6F575472/0x6F5754xx)
hold all nine, and **code 5 is 3776 x 3024 (L), 1840x1472, 640x512, 960x768, 1200x960, 1440x1152, 2400x1920, 3040x2432**, i.e. the owner's 5:4 numbers.
Codes 1-4 give 4032x3024, 4032x2688, 4032x2272, 3024x3024. Rounding stock uses: widths multiples of 16, heights multiples of 8 (3:2 row: 4032x2688, 3216x2144, 2544x1696, ... 624x416).
The UI also has everything for 1-9: SCP value element 2550 (codes 1-9 -> 2553-2561, 2557-2561 blank text), icon element 4583 (codes 1-9 -> 4585-4592, 4607, icons 1172-1179, 1389), help pictures (2105 -> 2138-2145).
So **5:4 needs no pipeline work, only menu text**. Codes 6-9 are bonus formats the E-P1 UI never offers.

**Design (I, from the above): re-use stock codes 8 and 9 for 21:9 and 65:24.** Codes 2, 3, 8 are the stock "height-cut" class (letterbox: width stays, height = h x 4*den/(3*num)); 4, 5, 6, 7, 9 are the "width-cut" class.
21:9 and 65:24 are letterbox, so they need the height class: code 8 (7:5) already has it; code 9 (3:4) is flipped. Every per-ratio value is a table or an immediate, so no new code is needed
and no new code number (10, 11) has to be threaded through ten switches and relocated tables.
Stock behaviour of 8 and 9 is lost (7:5 and 3:4 were unreachable from the E-P1 menu, V).

### Where each ratio lives (V unless marked)

| Part | Where | Form | Stage |
|---|---|---|---|
| Value list + menu | 0x6F4A5408 (+4 ptr, +12 n); elements 774-778, SCP 2557-2561, icon 4583 | data | 1 |
| Live Control aspect row | strip element 2773 (`{21,1086}` 4-slot background, 189/191 list 0x6F447750 `{51,22}` + 4 pairs, text 3045 list 0x6F44B390, column cell 4667 list 0x6F4591D0, info icon lists in 2756/3312/3313/4703) | data | 1 |
| Live-view mask | ratio table 0x6F595270; classes: jump tables 0x6F595B28 (0x6F533BD1) and 0x6F595AD8 (0x6F532C5B), compare chains at 0x6F5331EE, 0x6F53372E, 0x6F532470 | table + 6 bytes | 1 |
| AF / face-frame area | table 0x6F5AD33C `{x0,x1,y0,y1}` x 9 rows (row = code, 8 B), one reader 0x6F56B754 | table | 1 |
| JPEG output size | W/H tables above, row = code - 1 | table | 2 |
| JPEG crop rectangle | explicit per-code branches (constants): 0x6F5567xx (sensor crop: 5 = x 15/16, 6 = 7/8, 7 = 9/10, 8 = h 20/21, 9 = w 9/16), 0x6F56EC85 (same family), 0x6F56EFEF, 0x6F56F41C, 0x6F56F8D9, 0x6F56F967, 0x6F5767E3-EE (class lists {4,5,6,7,9} width, {2,3,8} height) | immediates, class flip for 9 | 2 |
| Preview / playback caps | 0x6F54FEB5-FF4F: clamp of an (w,h) pair per code = the size-table entry [11] of each row (1: 2560 wide, 2: 2544x1696, 3: 2560x1440, 4: 1920x1920, 5: 2400x1920, 6: 2240x1920, 7: 2304x1920, 8: 2576x1840, 9: 1440x1920) | immediates | 2 |
| Per-code special case | 0x6F5559FE: codes 8 and 9 share a branch (`btst 2,(78,a0)`), unread | read first | 2 |
| Still context | aspect stored at ctx[28274], copied to image params +0x15A2 (5538) and +1 (0x6F569E4F/73): **RAW keeps the full sensor** (byte +1 = 1 when RAW, byte +0 = the recorded code) | V (code); EXIF tag mapping U | 2 |
| Film looks | `E-P1 art filters in PASM` stub redirects 14 getter calls of 0xC011/0x9481 only; the aspect getters (12 sites, 0x6F20EFFB, 0x6F2184A3, 0x6F220632, 0x6F533DCC, 0x6F55333F, 0x6F55677D, 0x6F56B77D, 0x6F56B971, 0x6F56C548, 0x6F56CB82, 0x6F56CD65, 0x6F56CEA0) are different prm | independent (I) | 3 |

**Live view (V that it is table driven).** `0x6F533D6C` maps prm 0x3081 to index code - 1 (0-8). Three LV functions crop from the ratio table: height class (index 1, 2, 7) scales
the window height F80 by `4*den / (3*num)` (3:2 = 8/9, 16:9 = 3/4, 7:5 = 20/21, as the still crop), width class scales the width by the same ratio; two more functions use per-index jump tables and the ratio bytes. The crop is hardware windows (fields 78/80/112-126 of the LV struct),
so the mask is **real image cropping, not an overlay**; the bars are the LCD showing a smaller window. 4:3 (index 0) skips all of it.
Stage 1 edits: ratio bytes (21,9) and (65,24) (u8, fit), index 8 -> height handler in both jump tables, and `bne`->`blt` after `cmp 7` in two chains (so indices >= 7 are height class)
and `beq` target of `cmp 8` in the third. All three chains disassembled after patching (V). Other LV tables (0x6F5952B0/C4: size per display type, LV mode not aspect) are untouched.

**Free text slots (V that none exists, I for the choice).** GUI ids cannot be added (0..30 and 87..729 are the 674 table entries, >= 730 are images) and every text has a data reference.
Stage 1 overwrites **in place** three English print paper-size strings (texts 534 `100mm x 150mm`, 535 `11" x 17"`, 537 `8" x 10"`, PictBridge print-size list, same mechanism as v25's DIAL MENU / EYEPIECE SHUTTER):
"65:24" (GUI 590), "21:9" (591), "5:4" (593). The other 33 languages keep the old strings in those slots (U: do the language tables live in block 1 beside the English one; the v25 text edits are English only too).

**Free space (V).** 0x6F33A100-0x6F33B800 and 0x6F1B4B00-0x6F1B5F00: 0xFF in stock and v25; no v25 op touches them; no 32-bit word with any 0x?F alias and no dd/dc rel32 points into them
(raw hits: 0x6F1D8F37, an opcode byte of `mov 0x6F2F33A4,a1`, for the first; 0x6F2F0290 (graphic data) and 0x6F65BE91 (straddles `mov -1,d3`/`add a2,d3`) for the second);
runtime variables start at 0xAF33C800 (above); 0x6F1B4210-0x6F1B4AAF untouched. Stage 1 uses 292 B at 0x6F33A100-0x6F33A224 only.

## 2. Stage plan

**Stage 1 (built): menu + Live Control + SCP/info entries + live-view mask + AF area.** JPEGs are still stock: 5:4 is already right (stock code 5), 21:9 and 65:24 save the stock 7:5 and 3:4 crops (test build only; do not shoot).
**Stage 2: JPEG crop + EXIF + playback.** (1) rows 8 and 9 of W/H (widths as the 16:9 row, heights the nearest multiple of 8): `21:9` {4032, 3200, 2560, 1536, 1280, 1024, 640} x {1728, 1368, 1096, 656, 552, 440, 272}; `65:24` {4032, 3200, 2560, 1536, 1280, 1024, 640}x{1488, 1184, 944, 568, 472, 376, 240} (thumbnail row [2]: 160x68 / 160x60).
(2) per-switch immediates: code 8 `20/21` -> `4/7`; code 9: branch rewritten to the code 8 form with `32/65` (both are `udf00 N,d0; mov D,d1; div` on the same register, equal size) and every class list entry of 9 moved to the height list (0x6F5767E3, 0x6F56EC91+ chain, ...), preview caps (21:9 2560x1096, 65:24 2560x944). (3) read 0x6F5559FE and the EXIF/maker-note writer for the aspect code and AspectFrame crop box. (4) playback: JPEG shows as is; RAW preview from the caps.
**Stage 3: #65 / #66.** #65: the PASM stub reads 0xC011/0x9481 and nothing else in the aspect path, so film looks and the new ratios are independent in the pipeline (I); check JPEG with each look and each ratio. #66: Fn value for aspect: a second row in the Fn value list as v25 did for PICTURE MODE (`research_notes/E-P1 Fn film looks/fn-picker-icon.md`: GUI name + picker element + key function, one text for the help line).

## 3. Stage 1 ops (233 = 193 v25 + 40 new; `make.apply` + `verify` clean; patched sha256 `9e13bf655eab24ebf0b913885f1ee95fbb08b36ebf731aca6886b1b7f91d60f3`, unpinned)

Value list (ptr, n 4 -> 7, 7 B at 0x6F33A100); elements 774/777/778 (menu), 2557/2560/2561 (SCP), 4586/4590 (icons of 8 and 9 -> text), 2144/2145 (help pictures of 8 and 9 -> blank);
LC: new element 2773 (WB strip geometry, bg 1090, 7 slots, list 8 pairs), element-table slot, text 3045 (n 5 -> 8, new list), column cell 4667 (n 4 -> 7), info icon lists 2756/3312 (7) and 3313 (6);
LV: ratio bytes, 2 jump-table words, 3 branch bytes; AF rows 8 and 9 (`21:9` y 51-189, `65:24` y 61-179); block 1 texts 534/535/537. Every stock byte asserted (`expect`), no v25 byte touched twice.
Icons: 5:4 uses the stock icon 1175 (the icon the stock UI assigns to code 5, U that it is a 5:4 picture), 21:9 and 65:24 use their text GUIs everywhere an icon would go (U: width in the LC strip step 39 and column cell).

## 4. Camera checks (flash stock or v25 first)

1. MENU > IMAGE ASPECT: 7 entries 4:3 16:9 3:2 6:6 5:4 21:9 65:24 (U: the generic pop-up with 7 rows; scrolls?). Row value shows the chosen label. SCP value too.
2. OK (Live Control): aspect row strip has 7 slots, cursor moves across all, the text above shows the label, the column icon follows. Movie LC unchanged.
3. Live view per ratio: 5:4 pillarbox, 21:9 and 65:24 letterbox of the right proportion, centred; AF frame cannot leave the visible part.
4. Do not trust JPEGs of 21:9 and 65:24 (stage 2). 5:4 JPEG should be 3776x3024 (check with a viewer).
5. Power cycle keeps the value; stock values still work; menu, playback, LC with the value left on 21:9 does not hang. Before downgrading to stock set a stock ratio (stored 5/8/9 are out of range for the stock list, I).

## 5. Risks

| Risk | Label |
|---|---|
| LV windows for index 7/8 (21:9, 65:24) outside what the sensor readout allows (very short windows: 320x138, 320x118 in the 80x60 grid terms) | U (biggest) |
| Pop-up with 7 rows in the generic op-52 popup, text widths ("65:24") in the LC strip step 39 and the 36 px column cell | U, cosmetic |
| Paper-size strings lost (PictBridge print size names 100mm x 150mm, 11" x 17", 8" x 10") | I |
| Other languages show the old strings in those 3 slots | U |
| Stored 5/8/9 read by stock firmware (downgrade) | I |
| Class flip of code 9 incomplete in some still-pipeline switch (stage 2) | known work |
| `blt` after `cmp 7,d2` assumes d2 is 0-8 (V: prm map 0x6F533DCC returns 0-8) | V |

## Independent verification (Opus)

Verdict: **CONFIRMED WITH CHANGES** (7 ops added). Reproduced: `build_ar1.py` gives the same op list (233 ops, sha256 `9e13bf65…`), `test_ar1.py` 10 passed,
`make.apply` + `verify` clean. Corrected list: `$S/ar-opus/e-p1-ar1-opus-oplist.json` (240 ops = 233 + 7, `make.apply` + `verify` clean, patched sha256
`93a940730aaa26da5970e3404585e5893aa8fbea00bf123ef1cb7c71747d4d03`, unpinned), built by `$S/ar-opus/build_ar1_opus.py`, decode-back test
`$S/ar-opus/test_ar1_opus.py` (passes; 7/7 hand mutants of the new values killed). Nothing in `builds/`, nothing flashed, no commit.

**Discrepancies (V)**

1. **Sixth live-view reader missed (must fix).** The ratio table 0x6F595270 has six readers, not five: 0x6F5322B4 in **0x6F5322A7**, called as a pair with
   0x6F532417 (0x6F531FDD/0x6F531FE5 and 0x6F5321B8/0x6F5321C1, same index). Its chain at 0x6F532389 is `1,2,7 -> height (0x6F5323AB); 3,4,5,6,8 -> width
   (0x6F5323D0)`, unpatched. With index 8 = (65,24) the width branch gives width x 3*65/(4*24) = **x 2.03** and the 80-grid width 162 of 80: a window twice
   the frame passed to 0x6F1ECD84. Fix: 0x6F5323A8 `29 -> 04` (`cmp 8,a3; beq 0x6F5323AB`), the same edit as 0x6F532487. After it every LV chain and
   jump table (0x6F532389, 0x6F532468, 0x6F532C5B, 0x6F5331E6, 0x6F533726, 0x6F533BD1) puts indices 1, 2, 7, 8 in the height class; 0x6F595AFC and
   0x6F595B4C are not ratio classes (mode / code->index map). No other `cmp 7/8/9` in 0x6F531C00-0x6F536800 tests the index.
2. **The LCD bars are an overlay too (must fix for a meaningful test).** Op-193 list 0x6F40D7A8 `{0,396}` + `{2..9 -> elements 3200..3207}` draws op-7
   black rectangles per code: 3206 (code 8) = 7:5 bars y 0-6 / 234-240, **3207 (code 9) = 3:4 pillars x 0-70 / 250-320**. Unpatched, 65:24 shows a
   letterboxed window with 70 px pillars over it. Fix: 3206 -> (0,0,320,51)+(0,189,320,51), 3207 -> (0,0,320,61)+(0,179,320,61), the AF-row limits.
   Elements 3206/3207 have no other reference. (The README's "not an overlay" holds for the window crop, but both exist; 16:9 bars 30/210 = its window.)
3. **Face-frame area table not patched (should fix).** 0x6F5AD42C, 10 x 16 B `{x,y,w,h,xmin,ymin,xmax,ymax}` per code, read at 0x6F56CB9E, 0x6F56CD80,
   0x6F56CEB7 (code from prm 0x3081, face records of 26 B). Rows 8/9 kept 7:5 and 3:4 (`69,0,180,240,87,0,231,239`: face frames clamped to a portrait
   box). Set to `0,51,320,138,39,51,279,189` and `0,61,320,118,39,61,279,179` (the 7:5 row's pattern, I).

**Readers of the aspect code and what 5/8/9 do in paths stage 1 does not touch (V unless marked)**

prm 0x3081 is read at 12 sites (0x6F1F54F5/0x6F1F56A3 are an error code 12417, not the prm); the still copy ctx[28274] (written 0x6F2184B2, 0x6F55334C) is
read at 0x6F220548, 0x6F569E4F/73, 0x6F56EC85, 0x6F56EFEF, 0x6F56F41C, 0x6F56F8D9, 0x6F56F967, 0x6F572324, 0x6F573A50, 0x6F5757B7; image params
+0x15A2 at 0x6F55905A/92/B4. The firmware is a 9-code design throughout: every compare chain covers 1-9 (0x6F5567A0, 0x6F56EC89, 0x6F56EFF3, 0x6F56F96B
`cmp 2,3,8,4,5,6,7,9`), the jump table at 0x6F572357 is bounded by `cmp 9`, and every per-code table has 10 rows: W/H 0x6F5ADCB0/DDF4 (9), AF 0x6F5AD33C,
face 0x6F5AD42C, preview size tables in RAM 0x6018C104/12C/154 (stride 40 B = 10 x 4, ROM images at 0x6F34495C/0x6F344A28 with 10 entries),
`{code,w,h}` lists 0x6F3EE9FC/0x6F3EEA4C (codes 1-9), column 0x6F5ADFC8 (9 per row), overlay list 0x6F40D7A8 (2-9). prm arrays 0x8151/0x8161 (7 entries,
no bounds check in 0x6F1C053F) are indexed by prm 0x8141, not the aspect (0x6F220621). **No out-of-range index found for 5, 8 or 9.**
- Still / JPEG / RAW: codes 8 and 9 run the stock 7:5 and 3:4 paths (crop, size rows, preview caps). Expect a 7:5 or 3:4 JPEG, RAW full sensor. No crash
  found, but never executed on an E-P1 (I); 5:4 (code 5) exercises the same family first.
- EXIF: maker-note tag table 0x6F5A7E40: tag 0x1112 (BYTE x2) = image params +0x15A2/+0x15A3 (code, RAW flag), 0x1113 (SHORT x4) = +0x15A4 (frame). So
  21:9/65:24 files say 8/9, which readers show as 7:5/3:4 (stage 2 cannot fix that without new codes; harmless).
- Movie: 0x6F533D6C returns index 2 or 0 in movie mode before reading 0x3081; aspect is ignored there.
- Rule engine: 396 appears in the per-mode `{setting,flag}` tables (0x6F49B3A0…, availability, not value) only; value checks use the value list.
- Live Control: sub-ops 177 (0x6F37349B) and 207 (0x6F375D67) draw via 0x6F373392, 194 (0x6F37464E) via 0x6F3626E5 + 0x6F37E7C9, the same pair
  189/191 use with text GUIs in stock strips 2777/2779, so text ids 590/591 in icon lists draw as text (I, width U). Element 2773's copied op-217 row
  (`{1068,1069}` list 0x6F41F8B4) is the generic ◀ ▶ pager every 7-slot strip carries (2768/2781/2784/2790). Code->element maps of 4583 (9->4586,
  8->4590), 2550, 2105 (8->2144, 9->2145) match the edits.
- Texts 534/535/537 (GUI 590/591/593): the only UI users are PictBridge elements 3126/3128/3130 (op 20 at 84,136); no code immediate. Other languages
  keep the paper names in those slots (U, not checked per language).

**Live view limits (U).** The new windows: 0x6F533BDD 80x60 grid height 34 (21:9) and 28 (65:24, rounded even) of 60; 0x6F532417 34/29; 1920-based
(0x6F532C65) 274/236 of 480. Stock minimum is 45 of 60 (16:9). No minimum-height check found in the LV code; the hardware limit is unknown.

**Free space / merge (V).** New data 0x6F33A100-0x6F33A224 only; the 7 added ops are stock addresses outside every v25 op. Trial merges of the corrected
list with `builds/e-p1-v26-s0.json` and with `builds/e-p1-v26-fl08.json` each apply + verify clean (242 ops). s0 and fl08 both rewrite the start-up stub
at 0x6F1B1A00, so they conflict with each other (not with this work).

**Safe to camera-test in stage 1 (with the corrected list).** Menu/SCP/LC/info display with all 7 values; live view with 5:4 and 21:9; 5:4 shooting
(JPEG should be 3776x3024). Then 65:24 live view (shortest window). Shooting with 21:9/65:24 is allowed but gives 7:5/3:4 files (test only). No need to
block shooting. Before the first power-off on 21:9/65:24, check that live view runs; if live view hangs, set 4:3 before power-off so the camera does not
start into it. Before downgrading to stock, set a stock ratio.

## Stage 2: JPEG crop, size tables, playback, EXIF frame (2026-12-07)

Base: the Opus-corrected stage 1 list (240 ops, `$S/ar-opus/e-p1-ar1-opus-oplist.json`, = `builds/e-p1-v26-ar1.json` ops, version digit aside). Output: `$S/ar2/e-p1-ar2-oplist.json`
(**338 ops = 240 + 98, 506 bytes changed**, `make.apply` + `verify` clean, patched sha256 `6826fdeb63efa28362188787aea30ffba7aa9ba7ce20e681c195b46aecb100f9`, unpinned) and `$S/ar2/final/p0-ar2.bin` (patched block 0).
Builder `build_ar2.py` (reproduce: `python3 -I build_ar2.py <opus oplist> <out>`), tests `test_ar2.py` (23 tests; with `AR2_BASE_OPLIST=<file>` the stage 1 rebuild is skipped).
Nothing in `builds/`, nothing flashed, no commit. This README had one "Independent verification (Opus)" section (stage 1, read in full); there is no second one.

### Findings (V read from bytes/disassembly, I inferred, U needs the camera)

- **V** Codes 8 (21:9) and 9 (65:24) are the stock 7:5 and 3:4 codes. Every still/playback consumer is either a table indexed by code, an immediate crop chain or a class list. Stock classes: height cut {2,3,8}, width cut {4,5,6,7,9}; code 9 moves to the height class everywhere.
- **V** Stock size rule: widths multiples of 16, heights the **nearest multiple of 8, ties to even** (reproduces the whole stock 16:9 row: 4032 -> 2272, 3200 -> 1800, 2560 -> 1440, 1536 -> 864, 1280 -> 720, 1024 -> 576, 640 -> 360, 1920 -> 1080; test `test_stock_rounding_rule`). The 320-wide set uses 16 x 16 multiples inside 336 x 256, ratio as exact as possible, widest first: the same rule reproduces all 9 stock rows (`fit16`, test).
- **V** The W/H row is 18 u16 (row = code - 1), 11 of them filled in rows 2-9: columns 0/4/17 = 4032 (L), 2 = 160 thumbnail, 3 = 1920 preview, 5/6/7/8/11/13 = 640/1024/1280/1536/2560/3200 = the seven JPEG sizes with 4032 (the 1536 and 3200 are the 16:9 row's widths). Zero columns stay zero.
- **V** Crop arithmetic: sensor crop `h*20/21` (code 8) -> `h*4/7` (3024 -> 1728); code 9 `w*9/16` -> `h*32/65` (3024 -> 1488, `div` truncates; 1488 = 93 x 16). Scaled-frame jobs: `5w/7` -> `3w/7`, code 9 `h*3/4` -> `w*24/65`.
- **V** EXIF: tag table 0x6F5A7E40: 0x1112 (BYTE x2) = image params +0x15A2 (code, RAW flag), **0x1113 AspectFrame (SHORT x4) = +0x15A4 {x0,y0,x1,y1}**, written per code. Two writers compute it: from the W/H rows (jump table 0x6F5ADB58 chooses height or width handler; 0x6F5757B7 pure W/H rows) and from the 1280/640/320 RAM size sets (0x6F559037). Both are data driven, so with the new rows and code 9 in the height handler AspectFrame is a centred crop of the full frame: **L size 21:9 = (0,648,4031,2375), 65:24 = (0,768,4031,2255)**. The code byte stays 8 / 9 (decoders will not know the names; U what ExifTool / Lightroom print).
- **V** Playback: code read from tag 0x1112 of the file feeds (a) the cap function 0x6F54F689 (jump table 0x6F5A352C -> 0x6F54FE7B per-code caps), (b) the `{code,w,h}` lookup lists (key = size class; forward 0x6F362DF1, reverse w,h -> key 0x6F362D99 / 0x6F362E5E, so the new JPEG sizes **must** be in the lists), (c) the RAM size sets read by 0x6F55011A/30/46/5C, 0x6F558B61, 0x6F5509FB, (d) the coarse crop-box pair table 0x6F5A3508, (e) **op 161** (handler 0x6F36B560, elements 3188/3191/3450/3454, list 0x6F4054A4): the aspect icon in the playback info, 9 element ids, code 8 -> 1178 (the 7:5 picture), code 9 -> 1174 (3:4). That is the "playback crop frame" for RAW: it is an icon, not a rectangle overlay.
- **V** Nine more per-code tables the stage 1 list did not touch (all indexed code - 1, rows 8/9 held 7:5 / 3:4 values): grid width A 0x6F5AE06A, grid height B 0x6F5AE07C, frame width C 0x6F5AE08E, frame height D 0x6F5AE0A0, full-frame W E 0x6F5AE0B2 / H F 0x6F5AE0D6 (= column 0 of the size rows), thumbnail crop offsets G 0x6F5AE14C / H 0x6F5AE15E (= (160 - w)/2, (120 - h)/2 for every stock row), area % 0x6F5ADFC8 (18 rows x 9 bytes, shots-remaining estimate; 4:3 area x 4/7 and x 32/65), crop-box bytes T1 0x6F5AD8EC / T2 0x6F5AD8F5 and pairs 0x6F5A3508.
- **V** The RAM size sets at 0x6018C010... (1920, 1280, 320, 160, 160, 640 and 1280, 640, 320, 160) are never written; their only images in the firmware are at 0x6F344930... (10 `{w,h}` entries each, entry = code). The stock pattern of each is the matching W/H column, so the same numbers go in.
- **I** A-F, G/H semantics (table-pattern fits: A/B/C/D/G/H reproduce every stock row exactly, E/F equal column 0), the RAM image <-> RAM address mapping (0x6F344A24 <-> 0x6018C104, same layout and order as the RAM reads; no other copy of the bytes exists in any block), text ids 590/591 draw as text in op 161 (same draw pair 0x6F3626E5 + 0x6F37E7C9 as stage 1's op 194), 0x6F5559FE is **not** an aspect reader (it tests `(a2+4)` against 2/8/9 = a buffer-format enum; no aspect source in its function; the `cmp 3,6,8` chains next to it are the same enum).
- **U** T1/T2 crop-box values (18 x 18 grid; stock (18,18) 4:3 and 7:5, (18,17) 3:2, (18,16) 16:9, (16,18) 1:1, (14,18) 3:4; values for 21:9 (18,14) and 65:24 (18,13) are extrapolated: the stock values fall monotonically with the crop fraction (1.0 -> 18, 0.89 -> 17, 0.75 -> 16, 0.56 -> 14), 0.57 and 0.49 continue it); which job consumes them (0x6F54D2xx, 0x6F54DD7x thumbnails, LV jobs). B[9] = 29 vs 30 (60 x 1488/3024 = 29.5, stock rows fit both).

### Full reader list (what the scans found and what each does)

Scans (disassembly of block 0, all aliases): immediates 12417 (prm 0x3081), 28274 (+ neighbours 28270-28280), 5538/5539/5540..5546 (image params), 4370 (tag 0x1112), +138 (job/ctx aspect field), every `cmp 8` / `cmp 9` (97 sites in 0x6F54D000-0x6F578000; those within 80 instructions of an aspect source or table call (about 40) were classified, the rest are loop counters or the buffer-format enum), the byte patterns of every geometry handler (5w/7, 9w/16, 2w/3, 4w/3 ...), and raw 32-bit references (all aliases) to every table below. A table reader is data; a chain is edited.

| Source / table | Sites | What | Stage 2 |
|---|---|---|---|
| prm 0x3081 (14 `mov 12417`, 2 of them an error code) | 0x6F1F54F5, 0x6F1F56A3 (an error code, not the prm); 0x6F20EFFB (capture message), 0x6F2184A3, 0x6F55333F (copy to ctx); 0x6F220632 (size estimate, area % table); 0x6F533DCC (LV map), 0x6F56B77D (AF area), 0x6F56CB82 / 0x6F56CD65 / 0x6F56CEA0 (face rows) | stage 1 | - |
| | 0x6F55677D | **still crop rectangle** | edited |
| | 0x6F56B971, 0x6F56C548 | cache compares | none |
| ctx[28274] (11 reads) | 0x6F220548 (estimate), 0x6F569E4F / 0x6F569E73, 0x6F572324, 0x6F5757B7 (copies to +5538/+5539), 0x6F573A50 (copy to job +138), 0x6F56F41C / 0x6F56F8D9 (trace cache) | copies | none |
| | **0x6F56EC85, 0x6F56EFEF, 0x6F56F967** | scaled-frame crop chains (jobs for 'E','N','J','S' images, 0x6F56EBAF / 0x6F56EDDD / 0x6F56F8A3...) | edited |
| image params +5538/9 | 0x6F55905A / 0x6F559092 / 0x6F5590B4 (AspectFrame from the RAM sets), 0x6F572329 (jump table 0x6F572357), 0x6F5757BC (from W/H rows), 0x6F350BCF (tag 0x1112 accessor), writers 0x6F55065E, 0x6F55A9A1, 0x6F569E53/59 | EXIF frame | jump table edited, rest data |
| job +138 | ~85 sites; all aspect decisions are `0x6F57533D` (W) / `0x6F575351` (H) / A-F accessors `0x6F5754FE...0x6F575552` (data) or the chains 0x6F572357 (jump table) and **0x6F5767E3** (class list {4,5,6,7,9} / {2,3,8}) | | table rows, class list, jump table |
| file tag 0x1112 (21 `mov 4370` + 2 `cmp 4370`) | 0x6F54D313, 0x6F54DD67 (pair table), 0x6F54DB90, 0x6F54FC05, 0x6F551650, 0x6F558468 (set 1920), 0x6F54E030 (1280, 320), 0x6F551457, 0x6F5582A3 (160), 0x6F558FC5 (AspectFrame sets), 0x6F34F6FF (cap function), 0x6F35E6D2, 0x6F3679A0, 0x6F36C5A4, 0x6F370056 / 67 / 93 / A4 (lists 0x6F362DF1), 0x6F36B62E / 670 / 69D (**op 161**), 0x6F350BC6, 0x6F37DCEC (tag accessors) | playback | via the tables below |
| playback caps | 0x6F54FF05 (code 8), 0x6F54FF1B (code 9) | clamp per code | edited |

Tables edited (rows 8 and 9): W/H rows (4 ops), `{code,w,h}` lists keys 0, 4, 5, 6, 7, 8, 11, 13, 17 (18), RAM size sets (20), A-H / T / pairs (17), area % (18), op 161 icon list (2), jump table (1), class list (1) = 81. Code: still crop (edit + hook + stub), three chains (edit + hook + stub each), caps (3 edits + hook + stub) = 17. Stubs: 82 B at 0x6F1B4B00-0x6F1B4B52, each `jmp` back into the stock tail, reached only from the chain's own `beq` (checked: no other branch targets those blocks). New data: none (0x6F33A230-0x6F33B800 untouched).
Placement proof (`check_free`): 0x6F1B4B00-0x6F1B5F00 is 0xFF in stock and in the 240-op patched image, no 32-bit word or rel32 points into it, it is clear of the other agents' ranges and below the runtime variables (0xAF33C800).

### What the camera should produce

JPEG pixel sizes (menu size order 4032 / 3200 / 2560 / 1536 / 1280 / 1024 / 640 wide):

| | 4032 | 3200 | 2560 | 1536 | 1280 | 1024 | 640 | thumbnail |
|---|---|---|---|---|---|---|---|---|
| 21:9 | 4032 x 1728 | 3200 x 1368 | 2560 x 1096 | 1536 x 656 | 1280 x 552 | 1024 x 440 | 640 x 272 | 160 x 68 |
| 65:24 | 4032 x 1488 | 3200 x 1184 | 2560 x 944 | 1536 x 568 | 1280 x 472 | 1024 x 376 | 640 x 240 | 160 x 60 |

Ratio error against 7:3 / 65:24 is at most 0.9 % except 640 x 240 (1.6 %, the 8-row grid). Playback caps 2560 x 1096 / 2560 x 944. 320 set (quick view) 336 x 144 / 304 x 112.

### Camera checks (after the stage 1 checks)

1. Shoot JPEG at 21:9 and 65:24 in all seven sizes; compare pixel sizes with the table (viewer or `exiftool -ImageSize`). Picture content must be the centred letterbox of the 4:3 frame with no black bars, no stretch (circle stays round), no green/shifted rows.
2. Same with RAW + JPEG: ORF is full sensor (4032 x 3024 raw), `exiftool -a -G1 -s -AspectRatio -AspectFrame x.ORF` should give AspectFrame `0 648 4031 2375` (21:9) / `0 768 4031 2255` (65:24) and AspectRatio bytes starting 8 / 9. Open the ORF in Lightroom / Camera Raw: crop applied or not (U), and in Olympus Viewer.
3. Playback: single image, index, zoom and scroll on 21:9 / 65:24 JPEGs and the ORF; the info screens show text "21:9" / "65:24" where the aspect icon was; no "cannot play" and no wrong size label; rec-view right after the shot shows the right crop; histogram and delete work.
4. Regression: 4:3 4032x3024, 3:2 4032x2688, 16:9 4032x2272, 6:6 3024x3024, 5:4 3776x3024 unchanged; burst / sleep / power cycle on 21:9; the shots-remaining number is larger at 21:9 than at 4:3.
5. Downgrade check: files shot at 21:9 / 65:24 played by the stock firmware (U: its lists do not contain 4032 x 1728, so the size class is unknown).

### Risks

| Risk | Label |
|---|---|
| T1/T2 crop-box values (and B[9] = 29) are extrapolated | U |
| Sensor / readout limits for 1728 and 1488 rows, JPEG encoder with 68- and 60-row thumbnails (stock thumbnails 90/108/114 are not multiples of 8, so unaligned heights are accepted) | U |
| 640 x 240 is 1.6 % off 65:24, other sizes <= 0.9 % | V |
| Lightroom / Camera Raw may ignore AspectFrame for ORF, decoders print unknown names for codes 8/9 | U |
| Text ids in the op 161 icon slot draw as text (width unknown) | I |
| 0x6F5559FE judged not an aspect reader; the +138 field has ~85 sites of which only the chains with `cmp 8/9` near an aspect source and all accessor calls were read | I |
| New code runs from 0x6F1B4B00 (same kind of area as the v25 stubs at 0x6F1B1A00) | I |
| Stock 7:5 / 3:4 (codes 8/9) are gone, as in stage 1 | V |

### Verification of the builder

- `test_ar2.py`: 23 tests (decode-back of every table, chain and stub incl. jump targets, no byte outside the ops differs, stock rounding rule, stock 320 set reproduced, Patch / check_free boundaries, CLI). With the real tools 39 s.
- **Mutation** (`mutate.py`, an AST mutator because `mutmut` mutates the 200-line `main` into hundreds of 30 s runs; integers +1, bytes/hex last digit, compare and arithmetic swaps, 433 mutants; the 24 MB scramble is shimmed out in the sandbox): **410 killed, 23 survived (94.7 %)**. Survivors: 2 `sys.path.insert(0 -> 1)`, 5 constants/operators in `fit16` that cannot change the result (box 336/256 +1 and the range end with step 16, `/ r` vs `* r` keeps the ordering), 12 inside message strings, notes or the print line (an index in an f-string, `json indent`), 2 range ends of the reserved data area far from the code area, 1 `!= 128` -> `!= 129` in a defensive assert (still aborts), 1 `[0] -> [1]` on `make.apply(...)` that only survives with the shim (real tools raise `KeyError`, checked). **No survivor is a missing test.** A first pass (19 tests) had 29 survivors; the extra tests (adjacent-op boundaries, stub area fill, free-range neighbours, stock rounding, CLI) killed 6.
- **CRAP** (coverage 99 % lines, 97.5 % branches; the only missed line is `cli(sys.argv)` under `__main__`): highest `lists` complexity 10, CRAP 10.0; `main` was complexity 33 (over the 30 line) and was split into `sizes`, `lists`, `sets`, `tables`, `crop`, `playback`. No function over 30.

## Independent verification (Opus), stage 2

Verdict: **CONFIRMED WITH CHANGES** (2 ops added, cosmetic UI; nothing in the JPEG / EXIF / playback pipeline changed). Reproduced: `build_ar2.py` on the
Opus stage 1 list gives a byte-identical `e-p1-ar2-oplist.json` (338 ops, sha256 `6826fdeb…`), `test_ar2.py` 23 passed. Corrected list:
`$S/ar2-opus/final/e-p1-ar2-opus-oplist.json` (**340 ops = 338 + 2**, `make.apply` + `verify` clean, patched sha256
`09426b2648c111b68483ee87ad26a97ce214ce715e7344b9cf090a80437761fa`, unpinned), built by `$S/ar2-opus/build_ar2_opus.py`, tests
`$S/ar2-opus/test_ar2_opus.py` (2 passed; 13 hand mutants, 13 killed after adding the overlap-guard test; coverage 95 % lines, only the
`__main__` line missed; `main` complexity 7, CRAP < 8). Nothing in `builds/`, nothing flashed, no commit.

**Discrepancies (V unless marked)**

1. **Element 4703 missed (stage 1 reader, cosmetic, fixed).** Op-51 lists on setting 396 exist in five elements: 2756, 3312, 3313 (stage 1
   edited), 4667 (column cell, edited) and **4703** (row 0x6F45A14C, child of the right-hand icon column 4695 at x 292 y 154, the same slot as
   2756/3312/3313), still `{1,3,2,4}` n 4 at 0x6F45A13C: 5:4 / 21:9 / 65:24 draw no icon there. Fix: count 0x6F45A15A 4 -> 7, list pointer
   0x6F45A160 -> 0x6F33A148 (the 7-entry list stage 1 built for 2756/3312). The README stage 1 table names 4703; the op list did not edit it.
2. **"+5539 = RAW flag" is the job's code.** 0x6F572338 copies job+138 into +5539; the job code is ctx[28274] or 1 (0x6F573A50/56), so +5539 = 1 for
   RAW and the code for a cropped JPEG. Tag 0x1112 is therefore `8 1` / `9 1` in the ORF and `8 8` / `9 9` in the JPEG (ExifTool prints 7:5 / 3:4).
   The AspectFrame logic is as stage 2 says: JPEG (job code != 1) frame = whole picture; ORF (job code 1, code 8/9) frame from the jump table
   0x6F572357 -> height handler 0x6F572368: `(0,648,4031,2375)` / `(0,768,4031,2255)`. The 1280/640/320 RAM-set writer 0x6F559037 is only called
   from 0x6F558AB0 (playback resize / edit of a file), not at capture.
3. **"~85 job+138 sites"** = 27 `(138,rN)` operands (most are other structs / stack) + 58 `mov/add 138,aN` pointers. All job-pointer readers in
   0x6F53-0x6F58 were read: they are accessor calls (W/H 0x6F57533D/51, A-F 0x6F5754FE..0x6F575552), T1/T2 (0x6F56E3C3, E427, E799, E895, EAFC,
   EB24), the class list 0x6F5767CB (edited), `cmp 1` (4:3 / RAW tests: 0x6F56EDEF, 0x6F576280), or copies (0x6F55AFCA, 0x6F572338). No missed chain.
   Independent `cmp`-cluster scan of all block 0 (clusters with 9 and >= 3 of 2..9 on one register): the only aspect chains are 0x6F5567A0,
   0x6F56EC89, 0x6F56EFF3, 0x6F56F96B, 0x6F5767D3 (all edited); the others are message ids, keys, loop counters (0x6F2250DC, 0x6F3830CF, 0x6F3859E3 read).
   The cap jump table 0x6F5A352C is not per code (entries 1-9 all 0x6F54F6A5); the caps are the `cmp` chain 0x6F54FE7B (edited).
4. **Table D rounding (I, 1 px, not changed).** Stock D (320 px frame height) is 214 (3:2, 213.3) and 229 (7:5, 228.6), i.e. ceil, not round;
   ceil gives 138 for 21:9 (= stage 1 LCD bars 51..189) and 119 for 65:24; the list has 137 / 118. Readers: C/D accessors 0x6F57551E/2E
   (rec-view job fields, 0x6F57081C ...). Cosmetic at most.

**Checked and agreeing (V)**

- Every per-code table has rows 8/9 changed and rows 1-7 byte-identical: W/H rows, `{code,w,h}` lists (all 17 keys dumped: keys 9/10/12/14/15/16
  hold code 1 only, key 1 = 1920x1080 for all codes, kept), the 11 RAM-set images 0x6F344930.. (RAM 0x6018C010.., ROM - 0x0F1B8920, 0x6018C0B0/B2
  and C108/C10A are read as fixed code-1 entries), A-H, T1/T2, pairs 0x6F5A3508 (read as `(code-1)*4` at 0x6F54D333/0x6F54DD88), area % columns
  7/8, jump table 0x6F5ADB58 entry 8, op-161 list (code -> slot via jump table 0x6F462874: 8 -> +10, 9 -> +2). A raw search for every 7:5 / 3:4
  `{w,h}` pair in block 0 finds only edited entries or non-table bytes. Rows 1 of E/F (0x6F5AE0C4/E8) are all zero for every code.
- Stubs (82 B at 0x6F1B4B00-0x6F1B4B52, disassembled): no stack use, only registers the replaced blocks used (d0/d1, d2 in the cap stub, saved by
  the function's `retf [d2,d3]`), each ends in `jmp` back to the stock tail; still crop writes via a2 (= (16,sp)+2, set at 0x6F556796 before the
  chain). Hook lengths 7/7/9/6/11 B: no branch in block 0 targets the inside of a hooked block (0x6F56ECFB and 0x6F56F9CF are targets just after
  the hooks, intact). Only entry: each chain's `beq`.
- Arithmetic: still crop 3024*4/7 = 1728, 3024*32/65 = 1488; chains (on the 4:3 row of the size column) 3w/7, 24w/65 then resized to the W/H row
  (crop 1097 -> 1096, 945 -> 944, 59 -> 60: same kind of 1-2 row mismatch as stock 3:2 1706 -> 1696, 7:5 457 -> 480). New products reach 96768
  (> 16 bit; stock chains peak at 60480): `udf00` is a 32-bit multiply in register form too (0x6F54FFFE w*h of 4032x3024 compared, 0x6F5754AB
  W*H*3 buffer size), so I (strong).
- Safety: no zero in any new divisor (W/H rows of used columns, all non-zero); every new W x H <= the 4:3 entry of its column (buffers are sized
  from the 4:3 row, 0x6F575487); widths multiples of 16, heights of 8 except thumbnails 68/60 (stock 90/108/114) and 320-set 336x144 / 304x112
  (16 x 16, 336 as stock 3:2 / 7:5). T1/T2/pairs drive an 18 x 18 statistics grid (pitch 32 cells, buffer 0xADAD6300, 18 rows max) and a playback
  grid (pair / d3): any value <= 18 stays in the buffer; a wrong guess shifts the metered / sampled area by a row, nothing else. B[9] is the height
  of an 80 x 60 job (stock heights 53/45/57 are odd): 29 or 30 both safe.
- RAW: capture stores job code 1 when RAW (full sensor), size rows unused for the raw plane. Codes 1-5: no op touches their entries or branches.
- Free space / merges: stubs inside 0x6F1B4B00-0x6F1B5F00 (assigned to aspect in the stage 0 README allocation), clear of s0 / fl08 / sa-*.
  Trial merges of the 340-op list with the own ops of `e-p1-v26-s0`, `-fl08`, `-sa-both`, `-sa-sens`, `-sa-zebra`: each `apply` + `verify` clean
  (342 / 342 / 379 / 362 / 362 ops), no range shared with any aspect op.

**Camera checks (priority order, after the stage 1 checks).** 1. 21:9 and 65:24 JPEG L: 4032x1728 / 4032x1488, centred letterbox, round circle,
no stripes (also proves `udf00` 32-bit). 2. All seven sizes and RAW+JPEG; `exiftool -AspectRatio -AspectFrame` on the ORF: `8 1` / `9 1`,
`0 648 4031 2375` / `0 768 4031 2255`. 3. Rec-view, playback (single, index, zoom, info pages incl. the op-161 slot showing "21:9" / "65:24"),
EXIF thumbnail 160x120 with bars. 4. The right-hand icon column screen (4695) with 5:4 / 21:9 / 65:24: icon shown. 5. Regression 4:3 ... 5:4 sizes,
shots-remaining larger at 21:9. 6. Playback resize (1280 / 640 / 320) of a 21:9 file, if the camera offers it.

**Risks.** Same as stage 2 list; plus: op 161 / 4703 draw text GUIs in icon slots (I); T1/T2 extrapolated (U, metering only); D 1 px (I).
