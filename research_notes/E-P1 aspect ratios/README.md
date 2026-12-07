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
