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

## Camera test of ar2 and stage 3 fix (2026-12-07)

Camera result of `builds/e-p1-v26-ar2.json` (340 ops, sha256 cc0c04ca... base 2.5): 21:9 works (live view, shot, rec-view ends). 65:24: live view looks like 21:9, and after a shot the
rec-view picture stays on screen, also over live view, while the camera still shoots. 5:4 (stock-hidden code 5): in P-mode live view two evenly dotted dark diagonal lines across the
picture and a thin dark band on the left edge; not in the photo. Fix: `build_ar3.py` + `test_ar3.py`, op list `$S/ar3/out/e-p1-ar3-oplist.json` (**345 ops = the 340 ar2 ops (2 with a new value) + 5 added**, `make.apply` + `verify` clean,
patched sha256 `8f44c4c2a1b7a8ac361288c40a515878ba42f64828d831775e12757b6e03c869`, unpinned). Nothing in `builds/`, nothing flashed, no commit.
Labels: V read from bytes/disassembly of the patched ar2 image, I inferred, U needs the camera. **No root cause could be proven without the camera; the ranking below is the best evidence.**

### Symptom 1: 65:24 live view equals 21:9

Every live-view reader of the ratio table gives index 8 a different window from index 7 (V; all six chains and both jump tables disassembled in the patched image):

| chain | 21:9 (idx 7) | 65:24 (idx 8) |
|---|---|---|
| 0x6F5322A7 (80x60 struct, bytes 232/234) and 0x6F532417 (bytes 154/155), height class | 34 of 60 | 29 of 60 |
| 0x6F5331E6 / 0x6F53372E (`cmp 7; blt`), 0x6F533BD1 table (grid byte 147, even-ified `and -2`) | 34 | 29 (28 where `and -2` follows; per-chain split inferred from the code, I) |
| 1920-based (0x6F533BDD: field 134, even-ified; 0x6F532C65 table) | 274 of 480 | 236 of 480 |
| LCD bars (element 3206 / 3207) | y 0-51, 189-240 (138 px) | y 0-61, 179-240 (118 px) |

All paths treat index 8 as height class (V), so there is **no missed reader** and no minimum-height clamp in these functions (V: only `and -2` even-ification, 29 -> 28). The expected difference is
38 of 480 LCD rows (8 %), plus 20 px of the 240 px bars: visible side by side, small in isolation. Ranking:
1. (I) The window request for 65:24 (28/29 cells = 224-232 rows; stock never ran a window below 45 cells, 21:9 runs at 34) is refused or ignored somewhere below these functions (sensor readout / display
   layer limit, U) and the previous window stays. This also fits symptom 2 (LV restart after the shot). No byte evidence either way.
2. (I) The user compared the two without noticing 8 %; weak (the bars alone differ).
3. Heights differ between chains (29 / 28) for 65:24; stock 3:2 has the same kind of 53 / 52 split (V), so unlikely.

### Symptom 2: rec-view of 65:24 never ends

Code 8 (works) and code 9 differ in exactly these places (V, list of ar2 ops 240-339): LV window (above); table B (80x60 job height) 34 vs 29 (B equals the LV window height for every stock row: 45, 53, 57, 60); D 137 vs 118; T1/T2 (18,14) vs (18,13); preview caps 2560x1096 vs 2560x944;
and **new code**: code 8 only changed an immediate, code 9 jumps to five stubs at 0x6F1B4B00. Re-read in the patched image: still crop stub (3024*32/65 = 1488, joins 0x6F55681E), three crop-chain stubs (`udf00 24,d1` then the stock tail `ext; div`), cap stub (d2 saved by `retf [d2,d3]`, same shape as code 8's block), class list 0x6F5767E3 and AspectFrame jump table: all correct, no remaining width-class handling of code 9 found (V for the sites above; the 97-site `cmp 8/9` scan of stage 2 not repeated, I).
Ranking:
1. (I) LV window of index 8 outside what the engine can restart (symptom 1, item 1). The user sees live view running behind the stuck rec-view picture, i.e. the rec-view layer is not torn down by the LV-restart notification; a refused/changed window is the only thing that differs in the LV restart between 8 and 9 (V). Fix: window = the working 21:9 window.
2. (I) B[9] = 29 differs from the LV window (28 / 29): B tracks the LV window height for all stock rows. ar3 sets B[9] = 34 with the new window.
3. (I) A code-9-only job value in the rec-view path: D 118, T2 13, caps 944, 160x60 thumbnail, 304x112 quick-view set. None is an alignment problem (944, 1184, 568, 472, 376, 240 are multiples of 8; 1488 of 16) but U; the dependence of rec-view end on them is unknown. If ar3 still hangs, the next build copies code 8's values into code 9 for B, D, T1/T2, pairs, caps (still JPEG crop unchanged) to bisect.
4. (I, low) udf00 32-bit products (96768) in the new chain stubs: Opus argued 32-bit (0x6F54FFFE); stock 3:2 uses 36288 only. JPEG of 65:24 would be wrong, not a hang.

### Symptom 3: 5:4 dotted diagonals

5:4 is stock code 5, never shown by the E-P1 UI, so live view at index 4 is stock data that never ran (V that it is table driven: ratio (5,4), width class, jump tables entry 4 unchanged by ar2).
V: window width for (5,4): 80 * 3*5 / (4*4) = **75 cells** in the chains that do not even-ify (0x6F5322A7, 0x6F532417: 240*5/16 = 75), **74** where `and 65534` follows (0x6F5331E6, 0x6F53372E and the 640/1920 chains), i.e. an odd width and two different widths for one picture; stock only ever ran 6:6 (60) in the width class. Overlay bars 3203 (op 7 rectangles) are 10 px pillars at x 0 and 310: stock widths used were 40 (6:6), none of 10/20/16 ever ran on a camera. AF row 5 (10-310) and face row 5 (x 9) are consistent with 300 px (V).
Ranking: 1. (I, strong) odd/inconsistent LV window width (75 vs 74 cells; 600 px in the 640 frame is not a multiple of 16) = a stride/line-pitch mismatch, which draws the picture or an overlay with a diagonal shear/dotted pattern; 2. (I) 10 px pillar rectangles at x 310 (not 8-aligned); 3. (U) something else in an unused index-4 path. The line pattern on the photo looks like a drawn pattern, not noise; not in the JPEG (V: JPEG path is separate, 5:4 uses stock code 5 tables, Opus-checked).
Fix in ar3: ratio entry (19,15): 3*19/(4*15) = 0.95 exactly: width 76 of 80 (608 of 640, 1824 of 1920; even, multiple of 16 in every chain, no rounding), pillars 8 px at x 0/312 (8-aligned), AF row 5 x 8-312, face row 5 x 7. Picture is 304 x 240 (1.267) instead of 300 (1.25): 1.3 % wider than 5:4 on the LCD only, JPEG stays 3776x3024. If the diagonals persist, try 72 cells (the 6:5 numbers, pillars 16 as stock element 3205): then the cause is not the width parity.

### Stage 3 fix (ar3) = ar2 + these ops

| op | change |
|---|---|
| replace ar2 op (block 0 offset 0x403e5e) | LV ratio idx 7, 8: (21,9) (65,24) -> (21,9) (21,9): 65:24 live view uses the working 21:9 window; the bars 3207 (y 0-61 / 179-240, kept from ar2) crop it to 65:24 on the LCD; JPEG/EXIF/menus untouched |
| replace ar2 op (offset 0x41cc6c) | table B code 9: 29 -> 34 |
| +1 (offset 0x403e58) | LV ratio idx 4 (5,4) -> (19,15) |
| +2 @0x6F410BFC, @0x6F410C10 | element 3203 pillars: x 0 w 8, x 312 w 8 |
| +1 @AF row 5 (0x6F5AD364), +1 @face row 5 (0x6F5AD47C) | x 8-312, face x 7 |

Fallback character: 65:24 live view is a 21:9 window with 10 px bars drawn over it, i.e. the real picture is 21:9 behind a black overlay (framing is right, no hardware change). Risk: if the rec-view hang is not the LV window, ar3 will still hang at 65:24.

### Camera test steps for ar3 (flash the ar3 build, set 4:3 first)
1. 5:4 live view in P: dotted diagonals gone, left/right dark bands 8 px, picture centred; shoot, rec-view ends; JPEG 3776x3024; AF frame inside the picture.
2. 21:9: unchanged from ar2 (regression: live view, shot, rec-view ends).
3. 65:24: live view looks like 21:9 with thicker black bars (118 px picture); shoot (L, then 640): rec-view must end and live view must continue; JPEG 4032x1488; half-press AF.
4. If 65:24 rec-view still stays: report whether live view is running behind it, and whether it happens at every JPEG size and with RAW only; we then build the code-9-as-code-8 job tables bisect (B, D, T1/T2, pairs, caps).
5. If the diagonals at 5:4 remain: report their slope/position; next variant 72 cells.
6. Also 3:2, 16:9, 6:6, 4:3 live view and a shot each (regression of the LV chains).

## Independent verification (Opus), stage 3

Verdict: **CONFIRMED WITH CHANGES** (same op count, 2 values differ from Sonnet's ar3). Reproduced: `build_ar3.py` gives a byte-identical op list and block 0 (345 ops,
sha256 `8f44c4c2…`); ar2 -> ar3 block-0 diff is exactly the 11 claimed bytes. Corrected list: `$S/ar3-opus/final/e-p1-ar3-opus-oplist.json`
(**345 ops = 340 ar2 (1 with a new value) + 5**, `make.apply` + `verify` clean, patched sha256 `7d85846aa4a872928e50bd9ec605ac81a2b414e62520eb1792dbbc0d83afb45c`, unpinned),
built by `build_ar3_opus.py`, tests `test_ar3_opus.py` (6 tests) + `test_ar3.py` (9): 15 passed. Nothing in `builds/`, nothing flashed, no commit.

**Changes against Sonnet's ar3**
1. **Table B code 9 stays 29 (ar2), not 34.** V: B (0x6F5AE07C, accessor 0x6F57550E) has 25 call sites, all in the still / art-filter job code 0x6F56E30B-0x6F5768A0;
   no LV function reads it (the LV chains compute their own grid). It sizes the 80 x B statistics/blend grid of still jobs (fields 154/155, 186/187, 218/219, same
   hardware unit as LV chain 0x6F532417). Every stock row is B = floor(60 * crop rows / 3024) (53, 45, 57, 60) and never exceeds the picture; 34 would ask for 34
   grid rows on a 1488-row (29.5-row) picture. "B equals the LV window" holds only because both derive from the same ratio. Keeping 29 also keeps ar3 a
   live-view-only test (the still pipeline is byte-identical to ar2).
2. **Face row 5 w 320 -> 304** (op widened from 2 to 6 B: x 7, y 0, w 304). V: stock rows 4/6/7 are x = pillar - 1, w = 320 - 2*pillar (39/240, 19/280, 15/288);
   stock row 5 alone has w 320 (x 9 + 320 = 329, past the screen). Effect U (face frames clamp), cosmetic.

**Ratio table readers (V).** Raw 32-bit scan of all of block 0 (every alias, every alignment): 0x6F595270 is referenced at exactly six sites, all LV
(0x6F5322B4, 0x6F53241D, 0x6F532C17, 0x6F533157, 0x6F5336EB, 0x6F533BB3); no base+offset pointer reaches it (the references below it are strings ending at
0x6F59526C); no RAM copy (the bytes are not copied by any found routine). So entries 4 and 8 do not reach the JPEG crop, EXIF, playback, AF/face tables or
rec-view jobs, which use the size rows / explicit chains / ar2 stubs. **A second copy of the table** exists at **0x6F595B98** (stock bytes, incl. 7:5 / 3:4) with its
own class jump table 0x6F595BB0 (index 8 in the width class), read only at 0x6F534B76 in **0x6F534A7C = the Pin Hole LV art-task handler** (message 'I'/'R' =
art codes 73/82). ar2 (v25 base) routes codes 73 and 82 to 0x6F531DAD in jump table 0x6F595A98, so that handler is not reached (V); left unpatched. If a future
base drops that reroute, this copy needs the same edits (idx 4 (19,15), idx 7/8 (21,9), 0x6F595BD0 -> 0x6F534BD0).
Class scan of all bounded jump tables (`cmp 8/9` + `jmp (a)`) and of byte/u16/u32 tables with the stock {1,2,7} / {3,4,5,6,8} signature: only 0x6F595BB0 still puts
index 8 in the width class; every other aspect dispatch has it in the height class.

**(19,15) (V unless marked).** Formulas per reader (width class): 0x6F533BA4 `W*3*num/(4*den)` on the display-type width (LCD 960, video 640, 800) and grid
`240*num/(4*den)`, both `and -2`; 0x6F532C17 `1920*num/(4*den)`; 0x6F532417 grid `240*num/(4*den)`; 0x6F5331E6 / 0x6F53372E `W*3*num/(4*den)` (`divu`, `and 65534`)
on struct field 78 and the RAM table 0x6025D37C (runtime values, U); 0x6F5322A7 on a 112- or 92-wide statistics grid. With (19,15): 76 cells, 608/640, 912/960,
1824/1920, offsets 16/24/48, all exact and 16-aligned; stock (5,4) gives 900/960 and 600/640 (not 16-aligned, the stock UI only ever ran 6:6 = 720/480) and 75 vs 74
cells. Not exact everywhere: the statistics grid gives 106 (112 base) / 87 (92 base), stock 6:6 already gives odd 69 there (not a display path). JPEG of code 5 unchanged (V).

**Symptom 3 (I).** Element 3203 is two op-7 filled rectangles and nothing else (V); no element in the op-193 list 3200-3207 has a line primitive, so the overlay
cannot draw diagonals. The photo fits a line-pitch shear: the two dotted lines are parallel, slope ~2 LCD px per row, and their vertical spacing (~150 rows)
equals the picture width divided by the slope, i.e. one feature wrapping around the row; the dark area in the scene runs parallel to them. That is what a window
width that is not a multiple of the DMA/line unit produces (900 in the 960 LCD domain). Consistent with Sonnet's diagnosis; not provable without the camera.

**Symptoms 1 and 2 (I/U).** With ar3, every LV reader computes bit-identical windows for index 7 and 8 (same table bytes, same class in all six chains and both jump
tables, V), so 65:24 LV = the 21:9 LV that works on the camera, plus bars 3207, AF row 9, face row 9. The visible strip is unchanged from ar2 (bars 61/179 either way),
so if the ar2 "looks like 21:9" was perception (118 vs 138 rows), ar3 looks the same. A single cause for both symptoms is plausible: LV not accepting the index-8
window, so LV keeps the previous (21:9) window before the shot and shows the last frame (the rec-view picture) after it. Rec-view's own work still differs from
code 8 (W/H rows, caps 2560x944, D 118, T1/T2 18/13, B 29, 160x60 thumb, 304x112 set); ar3 does not touch it. If 65:24 rec-view still sticks with ar3, the cause is
there, not in LV: bisect by copying code 8's D/T/caps/B into code 9 one at a time.

**Camera test (flash ar3-opus; set 4:3 first).** 1. 5:4 in P with and without a film look: no diagonals, 8 px pillars; shot, rec-view ends; JPEG 3776x3024.
2. 21:9 regression. 3. 65:24: live view (strip of 118 rows), shot at L and 640, rec-view must end, LV continues; JPEG 4032x1488. Report: does LV move behind a stuck
picture. 4. 4:3, 3:2, 16:9, 6:6 LV + one shot each. 5. A face in frame at 5:4: face frame inside the picture.

**Risks.** Rec-view hang may be in the still/rec-view tables (U, see above); RAM base widths of chains 0x6F5331E6/0x6F53372E unknown (U, results even either way);
Pin Hole copy 0x6F595B98 stale if the reroute goes (V, documented); 5:4 LCD picture 1.3 % wider than 5:4 (V).

## Camera test of ar3 and stage 4 fix (2026-12-07)

Camera result of `builds/e-p1-v26-ar3.json` (345 ops, sha256 `7d85846a…`): **5:4 correct** (diagonal shear gone, ar3 5:4 ops stay unchanged). **21:9 (code 8) works** (user confirmed). **65:24 (code 9): live view frozen on one frame in 21:9 shape, shots still work** (files correct), after a shot the rec-view picture stays.
Nothing in `builds/`, nothing flashed, no commit. Labels: **V** read from bytes/disassembly of the patched ar3 image, **I** inferred, **U** needs the camera. Builder `build_ar4.py`, tests `test_ar4.py`, op lists `$S/ar4/out/` (`$S` = the session scratchpad), disassembly helpers `$S/ar4/d`, `dd`, `up.py`, `cg.py`.

### Does ar3 touch code 8 / index 7? (V: no)
The ar2 -> ar3 byte diff (Opus-verified ar3) is exactly: LV ratio entry idx 4 and idx 8, pillars 3203, AF row 5, face row 5 (B[9] stays 29). Code 8 / idx 7 is not among them, so a code-8 freeze cannot come from ar3. (The user has since confirmed 21:9 works.)

### What code 9 drives in live view, other than the six ratio chains (V)
The aspect index for LV is made by exactly one function, 0x6F533D6C (prm 0x3081 code - 1 -> jump table 0x6F595B4C; movie/other modes return 0 or 2). It has **three callers**: 0x6F531F48 (in 0x6F531ED3), 0x6F53212A (in 0x6F5320DC), 0x6F532F15 (in 0x6F532F0F); no data reference. The index goes to (a) the six ratio-table readers (equal for idx 7 and 8 since ar3, V), (b) the LV mode state array (0x6F535811 stores it, 0x6F5357FF compares, no index-keyed table), (c) the LV message struct (+4) which only 0x6F53297B passes on to 0x6F533E14, a jump table by *mode* (0x6F595B70), not by index. The other tables in this code (0x6F5952B0/C4, 0x6F595328, RAM 0x6018D27C/0x6018D444) are indexed by display type. No `cmp 8` / `cmp 9` on the index exists outside the chains and tables ar1-ar3 already patched.

All 12 real prm 0x3081 readers (immediate 12417) and what they key:

| site | role | code 9 value vs code 8 | freeze-capable? |
|---|---|---|---|
| 0x6F533DCC | LV index (above) | same window | no |
| 0x6F56B77D (fn 0x6F56B754) | AF frame clamp to area row, called per AF frame from the contrast-AF result handler 0x6F56B8FE (cache byte (18,a3) compared at 0x6F56B971) | row 9 y 61-179 vs row 8 51-189 | no loop on the values (V) |
| 0x6F56CB82, 0x6F56CD65, 0x6F56CEA0 | face frame clamp / area test (rows 16 B at 0x6F56CB9E/0x6F56CD82/0x6F56CEB7) | row 9 y 61-179 vs 51-189 | loops are bounded by the face count (V) |
| 0x6F220632 | shots-remaining estimate (area % column) | 49 vs 57 etc. | no loop on the code (V) |
| 0x6F2184A3 / 0x6F55333F | copy to still context ctx[28274] at shutter time | - | still only |
| 0x6F55677D | still crop rectangle (stub 0x6F1B4B00, proven by the correct files) | h*32/65 | still only |
| 0x6F1F54F5 / 0x6F1F56A3 / 0x6F20EFFB | error code / capture message | - | no |

Also LV-time but keyed by code: the LCD bar element 3207 (draw only). Everything else code-9 specific lies **after the shutter**: size rows, `{code,w,h}` lists, the ten size-set ROM images (referenced only from 0x6F550xxx / 0x6F558xxx / 0x6F559xxx, the playback / resize job engine 0x6F55217C, plus 0x6F54AD2B and 0x6F567015), T1/T2 + pair table (still jobs 0x6F56E3C3..EB24, playback 0x6F54D333/0x6F54DD88), tables A-H (job accessors 0x6F5754FE..0x6F575552, all callers in 0x6F56E-0x6F576), playback caps, op 161, area %. The RAM size sets and the table accessors have **no reader inside the LV code 0x6F531C80-0x6F534300** (V, whole-image scan of immediates 0x6018C000-0x6018C240 and of the accessor call sites).

### Ranking of causes
1. **(I, best) A rec-view / quick-view / thumbnail job for code 9 never completes, so the LV restart that follows a shot (and the one after an aspect change) never runs.** Fits: the picture stays after a shot in ar2 and ar3, JPEG is written correctly (the capture path is done), LV window of 9 = window of 8 and cannot be the difference. Code-9-only inputs of that job (all differ from code 8; all still the ar2 values): size sets 1920x712 / 1280x472 / 640x240 / 304x112 / 160x60 (code 8: 824, 552, 272, 144, 68), playback cap 2560x944, crop box T2 13 / pair (18,13), area %, tables B (29), D (118), G/H (30). Which one blocks is U (a size the image processor refuses is the classic reason; 944/472/376/240/112/60 are all multiples of 4 but not of 16, 1096/552/440/272/144/68 are no more aligned, so alignment is not it, V).
2. **(I) AF row 9 / face row 9 / bars 3207 (the only LV-time code-9 values that differ).** Reasons against: the clamp functions have no loop on the values (V); bars are two op-7 rectangles like 3206 (V). Reasons for: they are the only difference left in the LV code itself. Cheap to rule out.
3. **(I, low) the 65:24 stubs (still crop, three chains, cap)**: shape-checked against code 8's blocks, run on the camera with correct output for the crop and the chains; the cap stub only runs in playback.
4. **(U, ruled out as far as bytes go)** the LV window request: 7 and 8 identical in all six chains and both jump tables.

### Stage 4 fix (ar4) = ar3 with 35 values changed, same op count 345
Smallest change that makes every non-JPEG code-9 value equal to code 8's. Each changed op keeps its offset and stock `expect`; only `new` differs.

| group | ops | change |
|---|---|---|
| LV | AF row 9, face row 9, bars 3207 (2 ops) | = row 8 / bars 3206 (y 0-51 and 189-240); **65:24 live view now looks exactly like 21:9 on the LCD (picture 138 px)** |
| REC | T2 code 9, pair table code 9 | 13 -> 14 (= code 8) |
| REC | size-set ROM images, 10 ops | code 9 := code 8 (1920x824, 1280x552 x2, 640x272 x2, 336x144 x2, 160x68 x3) |
| REC | playback cap stub 0x6F1B4B38 | height 944 -> 1096 |
| REC | area % column 9, 18 ops | = column 8 |

Kept exactly as ar3 (V, test `test_jpeg_path_is_exactly_ar3`): W/H rows, `{code,w,h}` lists, still crop stub and the three chain stubs, class list, AspectFrame jump table, tables B, D, E, F, G, H, T1, op 161, LV ratio table. Byte diff ar4 vs ar3 = 48 bytes (test `test_exact_byte_diff_against_ar3`). JPEG files should be identical to ar3's; the rec-view picture of a 65:24 shot may be 8-16 % stretched (336x144 / 2560x1096 against a 2.71:1 picture), the 65:24 look in LV is gone. Both are test-build costs; the follow-up after a pass is to bisect back (below) and restore the bars.

Bisect (also built, same builder, `$S/ar4/out/`): **ar4a** = LV group only (9 bytes), **ar4b** = REC group only (39 bytes). Camera: if ar4a unfreezes, the cause is AF/face/bars (then test the three separately); if only ar4b does, flip its parts: sets, cap, T2/pair, area % (the sets are the most likely). If **both** still freeze, the culprit is one of the values ar4 deliberately keeps (all JPEG-path): next build `ar4c` = ar4 + B[9] 34, D[9] 137, H[9] 26 (the file's thumbnail canvas then has the 160x68 geometry, stills stay correct), and last the code-9 stubs / W/H rows (compare against a build that gives code 9 exactly code 8's file sizes, which proves the file path as the cause).

### Verification of the builder
- `test_ar4.py`: 13 tests (decode-back of every changed value against code 8, exact 48-byte diff vs ar3, JPEG-path ranges byte-identical to ar3, bisect parts partition the diff, 21:9/65:24 LV window equal, rejection of bad input, spec header kept, CLI). With the real tools about 70 s.
- **Mutation** (AST mutator `$S/ar4/mut.py`, 102 mutants: ints +1, arithmetic / compare / `in` swaps, hex and part-name strings): **98 killed, 4 survived (96.1 %)** after one added test (the first pass had 5 survivors; `k != "sha256"` showed the output spec header was untested, now `test_spec_keeps_ar3_header`). Survivors, all equivalent: `sys.path.insert(0 -> 1)` (search order only), `"lv"` and `"rec"` renamed (internal labels, used only through the constants `LV`/`REC`), `json.dumps(indent=1 -> 2)` (whitespace). No missing test left.
- **CRAP** (coverage 98 % lines+branches, only `main(...)` under `__main__` unexecuted): every function comp <= 5, CRAP <= 5.0 (`find` 5.0, `lv_group` / `rec_group` / `build` / `main` 4.0). Nothing over 30.
- Result: `$S/ar4/out/e-p1-ar4-oplist.json` (**345 ops**, `make.apply` + `verify` clean, patched sha256 `32f250ae9ffe6d1dd26e13f292e2cd2af97a21c69de430246c51d86d1ff565b8`, unpinned), ar4a `288de348…5bee`, ar4b `9f36e363…2178`. Not copied to `builds/` (read-only task).

### Risks
| Risk | Label |
|---|---|
| Cause not proven; ranking 1 (rec-view job inputs) is inference | I/U |
| Rec-view / playback of a 65:24 file is stretched a little (336x144 set, 2560x1096 cap), thumbnails in playback may use the 160x68 set | I |
| If a capture-time thumbnail job reads the 160 set, the EXIF thumbnail of 65:24 becomes 160x68 (file picture unaffected); ar4a does not carry this risk | U |
| 65:24 in LV looks like 21:9 (bars restored only after the bisect) | V |
| Pin Hole LV copy of the ratio table 0x6F595B98 still stale (as ar3 documented) | V |

### Camera steps for ar4 (flash ar4, set 4:3 first)
1. 65:24: live view must move (wave a hand); look = 21:9. Half-press AF, face in frame.
2. Shoot at L and 640: rec-view must end and live view continue; second shot. JPEG 4032x1488 and 640x240 (as ar3), AspectFrame as before.
3. If it still freezes: report whether LV moves **before** the first shot, then flash ar4a, then ar4b; report for each: LV moving, rec-view ends.
4. Regression: 4:3, 3:2, 16:9, 6:6, 5:4, 21:9 live view + one shot each (nothing but rows of code 9 changed).
5. Playback of the 65:24 JPEG: picture and info (text "65:24").

## Independent verification (Opus), stage 4

Verdict: **ar4 CONFIRMED AS BUILT, premise INCOMPLETE; freeze cause NOT proven.** Reproduced: `build_ar4.py` on `builds/e-p1-v26-ar3.json` gives byte-identical
op lists and `p0-ar4.bin` (sha256 ar4 `32f250ae…65b8`, ar4a `288de348…5bee`, ar4b `9f36e363…2178`; `make.apply` + `verify` clean in the builder). Diff
against ar3: ar4 35 ops / 48 bytes, ar4a 4 ops / 9 bytes (AF row 9, face row 9, bars 3207 = 2 ops; the README table says "2 ops" for 3 items), ar4b 31 ops / 39
bytes; every changed byte lies in the claimed groups (AF 2, face 4, bars 3, T2 1, pair 1, sets 17, cap stub 2, area % 18) and offsets/`expect` are ar3's (V).
Corrected list: **ar4-opus** / **ar4a-opus** = ar4 / ar4a + 4 ops (7 bytes), built by `build_ar4_opus.py` (reuses `build_ar4.py`), tests `test_ar4_opus.py`;
output `$S/ar4-opus/out/`. ar4b is unchanged. Nothing in `builds/`, nothing flashed, no commit.

**Discrepancy (V): the aspect is also read through the setting getters, which no stage scanned.** ar1-ar4 found readers by the prm getter (immediate
12417 -> 0x6F1C0401). The GUI reads setting **396** via 0x6F34CA1E / 0x6F394668 / 0x6F394D5C (`mov 396,d0` at 0x6F34FA77, 0x6F34FB60, 0x6F350D58, 0x6F350E68,
0x6F35176F, 0x6F35C345, 0x6F36D3B3, 0x6F371D0B, 0x6F373F71/94, 0x6F37DF06/31, 0x6F3858DF, 0x6F3B9EB0, 0x6F3D98DF, plus setters in 0x6F3C75xx / 0x6F3D25xx /
0x6F3D6xxx that force 4:3 temporarily). Most feed data that stage 2 already set (size lists, shots-remaining, tag-0x1112 stand-in 0x602405E8 for rec-view
GUI). Two key a per-code value nobody touched:
1. **0x6F350E68**: jump table **0x6F3E57E0** (value 0-9) -> margins of the AF/face bounding-box clamp **0x6F350DF9** (called by the task path 0x6F1C5EB0 and
   GUI 0x6F3D9AA3, i.e. while live view runs): code 8 -> y 7 (7:5), **code 9 -> x 70 (3:4 pillars)**, code 5 -> x 10. Straight-line clamp, no loop (V).
2. **0x6F3D98DF**: records `{code, x0, x1, y0, y1}` (AF target limits, 256 grid) in 0x6F4BC144 / 0x6F4BC176 / 0x6F4BC1A8 (chosen by setting 245 / 100 via
   the RAM pointer table 0x6018DD08, ROM image 0x6F346628, the only references): code 9 = 3:4 limits (x 45-211 etc.), code 8 = 4:3. Every code 1-9 has a
   record, so the lookup never returns 0 for 9 (V); loop bound is the caller's count (V).
Neither can hang (V for the code read); both are LV-time code-9 values, so ar4's premise "every non-JPEG code-9 value := code 8's" was not met.
ar4-opus: jump-table entry 9 -> code 8's block 0x6F350EA3; code-9 record bytes := code 8's in the three tables. Code 8 keeps its stock margins (y 7) and
4:3 limits (cosmetic; proper 21:9/65:24 values can follow later). Also stock: code 5 margin is x 10 while ar3 pillars are 8 (cosmetic).

**Size sets (question 2).** All readers of 0x6018C010-0x6018C1A3 (immediate scan of all block 0; RAM <- ROM 0x6F344930.. mapping I) are the accessors
0x6F55011A/30/46/5C, 0x6F5509FB/0x6F550A5F, 0x6F558B61/0x6F558BA5/0x6F558D1A and the EXIF-frame writer 0x6F559037; all run under the image-task job
dispatcher **0x6F55217C** (task loop 0x6F5543C1, mailbox fed by the LV-side display controller 0x6F536A36, playback GUI 0x6F34D5xx and 0x6F388818). The
still pipeline that writes JPEG main + thumbnail (0x6F56E000-0x6F577000) has no reference to them (V; pointer-based access not excluded, I). So **files
written at capture cannot change** (I strong). Files **written in playback** (resize / in-camera edit of a 65:24 file via 0x6F558A0A + 0x6F559037) would get
code 8's sizes, i.e. stretched (I); playback display of 65:24 files may look ~16 % stretched (sets 1920x824 / 336x144, cap 2560x1096). Keep the sets in
ar4/ar4b for the test; do not use playback resize / RAW edit on these builds. Area % only rises (49 -> 57), so any buffer estimate from it only grows (I).
0x6018C1A4 (0x6F567015) is an EXIF tag table, not a size set (V).

**Freeze cause (U).** Not found. Checked and ruled out as a code-9 difference: the LV index map 0x6F533D6C (9 -> 8 via the bounded table, V), all six
ratio readers and both class tables (identical for 7/8 since ar3), the `{code,w,h}` lookups 0x6F362DF1 / 0x6F362D99 / 0x6F362E5E (forward: key + code;
reverse: (w,h) only, first key wins, returns 128 if absent): every code-9 size in the W/H rows is present in the lists, no (w,h) collides with another
code (V); the setting-396 readers above; the still-job crop / cap stubs (re-read, consistent); prm table hits of 0x3081 (default/save lists only).
No setting-change hook for 396 could be resolved statically (hooks live in the RAM hash table at 0x6024F934, filled at run time).
**Camera fact (V, user, reported during this check):** on ar3 the live view freezes **as soon as 65:24 is selected**, before any shot (ar2 apparently
the same: frozen on the last 21:9-shaped frame). So the cause is LV-time, not rec-view. Selection-time code-9 differences left after ar3, complete as far as
these scans go: AF row 9, face row 9, bars 3207 (ar4a), the AF/face box margins and the AF target limits (the two missed readers above), and the area %
column read by the shots-remaining estimate at selection (0x6F220632 -> 0x6F2204B9; the only ar4b item read at selection, I). Size sets, T2/pairs and the
cap are read only by image-task jobs (playback / rec-view), not at selection (V for direct references). The face-detection task re-inits on an aspect
change (cache 0x602674EA at 0x6F56C548 -> 0x6F56C355 / 0x6F56CC14, face rows), bounded loops (V); the AF-target clamp loops 0x6F3D96FE..0x6F3D98DC are
bounded by 11/20 steps and code 9's limits are wider than 4:3's, so a centred target is not moved (V). No hang path found in any of them; the cause stays U.
A per-code record-table scan (u8/u16/u32 keys 1-9, strides 4-24, whole block 0) finds no other unpatched table whose code-9 row differs from code 8's
besides 0x6F4BC144/176/1A8.

**Flash order (set 4:3 before each flash; then select 65:24 with no shot and wave a hand).** 1. **ar4a-opus**: every known LV-time code-9 value := code 8's
(AF row, face row, bars, box margins, AF target limits; 65:24 LV looks like 21:9). If it unfreezes, bisect back (bars / AF+face rows / the two GUI readers).
2. If still frozen: **ar4-opus** (adds the REC group; only area % is read at selection). 3. If still frozen: all code-9-keyed values found equal code 8's
except the JPEG path (W/H rows, `{code,w,h}` lists, A-H, still stubs); next build gives code 9 code 8's W/H rows and lists too (files then 21:9) to test
whether a JPEG-path value is read at selection. Also report: film look / art filter active? does MENU / playback / power cycle bring LV back?
ar4 / ar4a are superseded by the -opus variants; ar4b alone is not worth a flash.

| build | ops | sha256 (patched firmware) |
|---|---|---|
| ar4-opus | 349 | `a6e3b982d995baa08cfa784fef1723c310656ac3829cd3bb36a6ccc07d2e4eb3` |
| ar4a-opus | 349 | `899ff014b2428ecb4a7032f6a086173c631648a3c633728137c644ca759e559d` |
| ar4b (Sonnet, unchanged) | 345 | `9f36e363eb6428e14923e20032c1e5c231565202d36f3683ba088dc2c38e2178` |

**Tests.** `test_ar4_opus.py` 6 tests (ops = ar4 + exactly 4 with stock `expect`, the exact 7-byte diff against ar4, ar4a-opus = ar4a + the same bytes
and nothing outside AF/face/bars/GUI, decode-back of the jump table and the three record tables incl. 0xFF terminators, refusal of a no-op edit), 46 s.
Coverage 96 % lines / branches (only `main(...)` under `__main__`); CRAP: `gui_ops` 6.0, `main` 3.0, `build` 2.0, `op` 2.0 — nothing over 30.
**Mutation** (`$S/ar4-opus/mut_opus.py`, AST: ints +1, hex last digit, arithmetic / compare swaps; 48 mutants): 45 killed, 3 survived; one was a
missing CLI test (`sys.argv[1:]` -> `[2:]`), now killed by `test_cli_passes_out_dir_and_spec` (checked by hand) -> **46/48 (95.8 %)**. Remaining two are
equivalent: `sys.path.insert(0 -> 1)` (search order only) and `json.dumps(indent=1 -> 2)` (whitespace). `test_ar4_opus.py` now 7 tests.

**Risks.** Cause unproven (U); ar4b playback stretch / playback-made files (I); code 8 keeps stock y-7 margin and 4:3 AF limits (cosmetic, V); Pin Hole
ratio-table copy 0x6F595B98 still stale (as stage 3); no static view of run-time setting hooks.

## Camera test of ar4a and stage 5 (2026-12-07)

Camera result of `builds/e-p1-v26-ar4a.json` (349 ops, sha256 `899ff014…e559d`): **live view freezes the moment 65:24 is selected** (Natural, L and S), in **every INFO display mode**; MENU draws, shots work and are correct (4032x1488).
Added during this stage: in the white-balance / comparison screen whose INFO shows the **4-tile multi live view all four tiles move** at 65:24, so the sensor, the LV engine and AE run; only the normal single LV display path is stuck.
Nothing in `builds/`, nothing flashed, no commit. Labels: **V** read from bytes/disassembly of the patched ar4a image, **I** inferred, **U** needs the camera. Builder `build_ar5.py`, tests `test_ar5.py`; op lists and patched block 0 in the session scratchpad `ar5/out/` (`python3 -I build_ar5.py <out-dir>` regenerates them from `builds/e-p1-v26-ar4a.json`). Helpers: `ar5/d` (disassembly of the ar4a block 0).

### What the multi-view fact says (V unless marked)

- LV message handler 0x6F531ED3 (`0x6F531F3A`): for message value **0x820000C1** the aspect index is forced to **0** and the mode to 3, and 0x6F533D6C (the one function that maps prm 0x3081 to the LV index) is **not called**. The other two callers (0x6F53212A, 0x6F532F15) call it. I that 0x820000C1 is the 4-tile path (it is the only branch that skips the index; not proven which screen sends it). Index 0 (4:3) skips every ratio window chain (V: all six chains and both jump tables treat 0 as "no crop").
- So the multi-view path does **not** use: the per-index window chains (0x6F5322A7, 0x6F532417, 0x6F53314C, 0x6F5336D5 -> 0x6F1ECD84 frame/window hand-off with the cropped 80x60 / 640 / 1920 windows), the LCD bars (element 3200-3207, op 193 list keyed by setting 396), the info overlay (its icons / texts, incl. the aspect label), the AF-area / face-frame clamps. It uses the full-frame window.
- Everything the **index** reaches is identical for code 8 and 9 since ar3: ratio table entries 7 and 8 = (21,9), both jump tables, all chains (V, re-read in this stage: 0x6F53314C chain `cmp 1/2/7 ... blt` puts 7 and 8 in the height branch; the `cmp 8` after it is dead). The window rectangle given to 0x6F1ECD84 is therefore bit-identical for 21:9 (works) and 65:24 (frozen), and the freeze shows the 21:9-shaped last frame, i.e. the window request was applied once.
- The index itself, the label text (590 vs 591) and the still/preview tables are what still differs between 21:9 and 65:24 in ar4a. Multi-view does not discriminate between the last two (neither reaches it), but it discriminates **against** any cause in the sensor / AE / still data path and **for** a cause in the single-view display path (index consumers, overlay, bars, AF/face overlay).
- INFO modes: the freeze is the same in every INFO mode. Not every INFO layout shows the aspect label (the E-P1 icon column is in the detailed layouts), and the bars (identical to 21:9's: element 3207 and 3206 decode to the same two 320x51 rectangles, V) are drawn in all. This weakens the label hypothesis (it needs the label in every mode, or an LC strip drawn on top of all of them); U which layouts draw it.

### Label draw path (hypothesis 1), what was read

Op 194 (0x6F37464E) and ops 177 / 207 (0x6F373392) draw an icon-or-text GUI id from the op-51 list: size of the id by 0x6F3626E5 (id 730 = blank, else 0x6F37E94C -> 0x6F35243F -> 0x6F52E129 -> text metrics 0x6F52CE0E / 0x6F52C0FB: 16 B GUI table entries `{ptr,w,h,x}`, per-character glyph lookup 0x6F52BF5F, layout flags in the result struct at +152 (64 = glyph missing, 128 = more than 32 lines)), placement by 0x6F370347, draw by 0x6F37E7C9 -> 0x6F3522AD. The text records are run lists `{n, kind}` + UTF-16 + 0 terminator (V: 'ids.txt' decoding; "100mm" header 11 = its 11 characters), so a 5-character record is well formed. Glyphs '6', '5', ':', '2', '4' all occur in other stock texts (V). I found **no width clamp and no fixed-size buffer keyed by the string length** in the part read (the 32-line cap is a line count), but did not read 0x6F52C500-0x6F52DE5E or the draw functions to the bottom (U). A glyph or width problem would be a draw fault, not obviously an LV freeze, and 21:9 / 5:4 use the same slots (V). Menu pop-up, SCP value, strip step 39 and op 161 draw the same text without a freeze that anyone reported (MENU works), which is evidence against a text-specific fault.

### Ranking (probability my estimate, I/U)

| # | Hypothesis | P | For | Against |
|---|---|---|---|---|
| 1 | **LV index 8 in the single-view display path** (a consumer of the index that no static scan found: RAM state, a hook, a bit mask `1 << index` in a byte, a table with 8 entries, a message field) | ~40 % | the only code-9-specific value left in the LV path after ar4a is the index itself (the window values are equal); multi-view runs at index 0 and works; 21:9 = index 7 works; stock never ran index 8 on an E-P1 | no reader found (all 3 callers of 0x6F533D6C, the chains and tables read) |
| 2 | **The "65:24" label draw** (5 chars in an icon / text slot of the info overlay or LC strip) | ~20 % | only 5-character label; overlay absent in multi-view | frozen in every INFO mode (not all show it); menus and SCP draw it; no width check found |
| 3 | **Still / preview data or the five 0x6F1B4B00 stubs** read at selection by an LV set-up job | ~10 % | the only code-9-only code | no reader inside the LV code (stage 4 scans); ctx[28274] is written at shutter time only; multi-view cannot discriminate |
| 4 | **A prm-9-keyed setting-change hook / RAM table** filled at run time (hash table 0x6024F934), unresolvable statically | ~15 % | nothing static explains the freeze | pure speculation |
| 5 | Everything else (hardware window really refused at 138 rows after ar3-ar4a, i.e. the 21:9 window works only by luck of the previous state) | ~15 % | none | 21:9 runs the same window |

### Builds (each on top of ar4a, own op list, unpinned; `make.apply` + `verify` clean)

| build | what | ops | bytes vs ar4a | sha256 (patched firmware) |
|---|---|---|---|---|
| **ar5i** (index) | code 9 -> LV index 7: code->index jump table 0x6F595B4C entry 9 (`0x6F595B6C`) -> code 8's block 0x6F533E07 (`mov 7,d2`); 1 op | 350 | 1 | `0b459e47d16df6d0fca4b2bf40634311bd137e3d3a185b4abdd522f4a5485e06` |
| **ar5t** (text) | text 534 / GUI 590 "65:24" -> "XPAN" (4 chars, 'X' occurs in EXIT / EXPOSURE); every use is by id, so one record | 349 | 6 | `9725382c13140c0d3864dbd5ec1c0ac530af9e9456ee15139822e55ae91a7bd4` |
| **ar5s** (routing) | code 9 sends the four crop chains to code 8's block (`beq` displacement of code 9: 0x6F5567B2, 0x6F56ECA7, 0x6F56F011, 0x6F56F989), the cap chain `cmp 9` -> `mov 8,d0; jmp 0x6F54FF05` (re-enters code 8's test, an exact code 8 pass), all five stubs and their five hooks dropped (stock bytes back, 0x6F1B4B00-0x6F1B4B52 0xFF), 50 table cells := code 8's (W/H rows, 9 size-list entries, 10 size sets, A-H, T1/T2, pair table, 18 area %). Label "65:24" kept. Files at 65:24 are 21:9 | 344 | 192 | `97d28137bf39f2760dbc668a06592de21c1d3a9d5ba7796143fb64bb455b47c5` |
| ar5x (all) | ar5t + ar5s + ar5i | 345 | - | `254b5cfcd1487bb687d45dff4f2e9d5ecca24a8f281ee1426d94f662c9bbf2eb` |

**If ar5i unfreezes it is the candidate `ar5`**: 65:24 files, 65:24 label, LV with 21:9's window (bars 3207 = 3206 as in ar4a, so 65:24 still looks like 21:9 on the LCD; restoring 118-row bars is then a drawing-only follow-up to test separately). If ar5t unfreezes: keep the 4-char label, recommend **"XPAN"** (the 65:24 format's name, 4 characters like "21:9"), and ar5t is the fix. If only ar5s unfreezes: the stubs or a code-9 still / preview value is read at selection; bisect by re-adding the groups (cap, chains, tables). ar5x only if none of the three alone works; if ar5x also freezes, the cause is prm-9-specific (hypothesis 4) and no table edit can reach it, and the next build must trace the setting-change path (the camera cannot do that; an emulator run of the LV start can).

### Camera steps (set 4:3 before each flash; between tests do not leave 65:24 selected at power-off)

1. **ar5i**: select 65:24 from 4:3 in the Live Control (OK) and, separately, from MENU > IMAGE ASPECT. Hand in front of the lens: does live view move? Look = 21:9 window with bars (138 rows). Half-press AF, face. Shoot L and 640: JPEG 4032x1488 / 640x240, rec-view ends. Regression 21:9, 5:4, 4:3.
2. If still frozen: **ar5t** (same steps; the menu / SCP / LC / info show "XPAN" instead of "65:24"; files unchanged).
3. If still frozen: **ar5s** (files are 4032x1728 etc. at "65:24"; test only, do not use playback resize).
4. If all three freeze: **ar5x**.
5. Free diagnostics on any frozen build: (a) movie mode with 65:24 stored (index 0 there: LV must run); (b) does the freeze also occur when 65:24 is selected from MENU and LV is entered afterwards (display path) vs from the LC while LV runs (window change at run time)? (c) an INFO mode with every overlay off; (d) does a half-press, the INFO button, or MENU > back restore the picture (display stuck vs engine stuck)? Report each.

### Verification of the builder

- `test_ar5.py`: 11 tests (decode-back of the text record, the one index byte, the four chain displacements and their targets, the dead blocks back to stock and the stubs 0xFF, the cap chain bytes and jump target, all 50 code-9 cells equal code 8's with hand-written spot values, exact diff vs ar4a per build (ar5t 6 B, ar5i 1 B, ar5s 192 B in the allowed regions and none in the LV / menu / AF / face / bars / GUI ranges, ar5x = union), refusal of a longer label and of another base, CLI). About 60 s with the real tools.
- **Mutation** (AST mutator, same as stage 4: ints +1, hex last digit, arithmetic / compare swaps; 137 mutants): **134 killed, 3 survived (97.8 %)**. A first pass (142 mutants) had 9 survivors; 4 were a redundant defensive assert in `label` (removed, its job is done by `len(new) == n`; a boundary test now covers 14 B ok / 12 B refused), 1 the stdout line of `main` (now asserted). Survivors left, all equivalent: `sys.path.insert(0 -> 1)` (search order only), `json.dumps(indent=1 -> 2)` (whitespace), T1 stride `1 -> 2` in `STRIDE` (code 7's T1 byte equals code 8's, 18, so the value copied is the same; the cell test checks stride 1 directly).
- **CRAP** (coverage 98 % lines+branches, only `main(...)` under `__main__` unexecuted): `route` comp 8 CRAP 8.0, every other function <= 5. Nothing over 30.

### Risks

| Risk | Label |
|---|---|
| None of the three single-factor builds may unfreeze (cause = hypothesis 4 or 5) | U |
| ar5s: code 9 files are 21:9 (4032x1728), the label still says 65:24; do not use playback resize / RAW edit | V |
| ar5i: 65:24 LV looks like 21:9 (bars 3207 = 3206); the 118-row look is a later, drawing-only step | V |
| ar5t: "XPAN" appears in menu, SCP, LC, op 161 info (all by GUI id 590); other languages keep the paper-size strings (stage 1 risk) | V |
| Index 7 for code 9 also feeds the Pin Hole copy / mode state paths exactly as 21:9 does (no new path) | I |
| Static scans cannot see run-time setting hooks (hash table 0x6024F934) | U |

## Independent verification (Opus), stage 5

Verdict: **ar5i CONFIRMED (flash first; expected to unfreeze, I strong). Root cause of the 65:24 freeze FOUND (V for the bytes, I for the hang mechanism): an
unbounded 4-record table read by the LV index, which no stage scanned.** ar5t / ar5s / ar5x confirmed as built, but now unlikely to matter. One extra build,
**ar5p**, fixes the table and keeps index 8. Reproduced: `build_ar5.py` gives byte-identical op lists and `p0-*.bin` for all four builds (shas as in the
stage 5 table); `test_ar5.py` 11 passed (83 s). Nothing in `builds/`, nothing flashed, no commit. Output `$S/ar5-opus/` (`repro/`, `out/`).

**0x6F533D6C and its jump table (V).** If prm 0x8551 == 1 or (0x6025D24C) == 1 (movie), it returns 2 or 0 without reading the aspect. Otherwise it reads prm 0x3081 (code),
`cmp 1 / bcs`, `cmp 9 / bhi` (outside 1-9 -> `clr d2`, index 0), then `jmp ((code-1)*4 + 0x6F595B4C)`. The table has 9 absolute u32 entries (same 0x6F alias as the
others): code 1 -> 0x6F533E0F `clr d2`, 2 -> 0x6F533DF0 `mov d1,d2` (d1 = 1), 3..9 -> 0x6F533DF3..0x6F533E0B `mov N-1,d2; bra 0x6F533E10`. **Code 9's entry is at
0x6F595B6C** (the README's "entry 9" = code 9, slot 8). ar4a: 0x6F533E0B `mov 8,d2` -> index 8. ar5i: `0b -> 07` (1 byte) -> 0x6F533E07 `mov 7,d2; bra`, which is
code 8's block. The two blocks are identical apart from the immediate: no side effect, no state write, no fall-through, same `ret [d2],8`. 0x6F595B4C has one
reference (0x6F533DE8). 0x6F533D6C has three callers (0x6F531F48, 0x6F53212A, 0x6F532F15), all in the LV message handlers, and no data reference. Whole-firmware diff
ar5i vs ar4a: **1 byte, block 0 offset 0x40474C.** So no still / JPEG path changes (V). The still path reads prm 0x3081 / ctx[28274] directly, so files stay
4032x1488 (I strong, same bytes).

**The missed index-8 consumer (V): table 0x6F595288.** Right after the ratio table (0x6F595270, 10 x 2 B, ends 0x6F595284) is a stock table of **4** records
`{code, w, h, x, y}` (u16, 10 B; one per stock aspect, in the 320x240 LCD frame): `(1,320,240,0,0) (2,320,212,0,14) (3,320,180,0,30) (4,240,240,40,0)`.
Two functions read it as `table + 10*index` with **no bound**, where index = LV index (message +4, set by both callers 0x6F531ED3 / 0x6F5320DC from 0x6F533D6C):
- **0x6F532B33** (`mov 0x6F595288,a3` at 0x6F532B62). It is called from 0x6F532E60, the per-message LV configurator, whenever message flags 4 and 32 are clear and
  the display type (msg+24) is not 4 (i.e. the normal single view). It writes w/h to the LV work struct fields 124/126 (destination rectangle; 108/110 := 320x240,
  120/122 := 0), sets bit 0x2000000 of field 52, and stores code/x/y in 0x6025D25C/58/5A. That struct then goes to 0x6F1ECD84 (0x6F532A76).
- **0x6F532BEB** (`mov 0x6F595288,a2` at 0x6F532CB7; the art-filter path from 0x6F532D4E): w/h -> the 0x6F1ECD84 message, code/x/y -> the same globals.

Indexes 4-8 read the bytes behind the table (display-type tables 0x6F5952B0 / 0x6F5952C4 ...):

| idx | aspect | record read (code, w, h, x, y) |
|---|---|---|
| 4 | 5:4 | (960, 240, 640, 436, 640) |
| 7 | 21:9 | (392, 800, 450, 640, 360) |
| **8** | **65:24** | **(0, 0, 0, 0, 0): a 0 x 0 picture rectangle** |

This fits every camera fact. The freeze happens at selection (LV configuration). It happens in every INFO mode (the rectangle does not depend on overlays).
MENU draws (OSD layer). Photos are fine (not in the still path). 21:9 = index 7 works (an oversized 800x450 rectangle is evidently tolerated; I). The 4-tile
view works because message 0x820000C1 forces index 0, which reads a valid record. Before ar3 the ratio entries differed, but the rectangle was 0 x 0 for 65:24 in ar2
as well (ar2 also froze). How a 0 x 0 destination stops the display (a division by zero in the scaler set-up, or a rejected window that is never retried) is U: 0x6F1ECD84
was not traced to the hardware.

Why the earlier scans missed it: they searched for references to 0x6F595270 (the ratio table), not to the 4-record table 24 bytes later. A raw 32-bit scan of
0x6F595270-0x6F5952B0 (all aliases) gives exactly 8 references: the six known ratio readers plus 0x6F532B64 and 0x6F532CB9 (V). I traced every function the index
reaches: 0x6F533E14 (it feeds the index only to 0x6F533BA4 and to the scaler cache), 0x6F533BA4 (ratio + 9-entry jump table 0x6F595B28), 0x6F5322A7 / 0x6F532417 /
0x6F53314C / 0x6F5336D5 (ratio + chains; the 0x6F5952D8 table in 0x6F5322A7 is keyed by display type), 0x6F532BEB (ratio + 9-entry jump table 0x6F595AD8 +
**0x6F595288**), 0x6F532B33 (**0x6F595288**), the art-task message (index at +8, used only by the Pin Hole handler 0x6F534A7C, rerouted since v25), and the scaler
cache 0x6025D670[3] (0x6F5357FF / 0x6F535811). The cache holds the last index (or the constants 0, 2, 11) and is only tested for equality, so it is not index-8 specific.
No other per-index table found (V for the functions listed).

**What ar5i implies.** For code 9, ar5i changes exactly one thing: the index. Every LV consumer then gets index 7's values, and index 7's values in the ratio
tables and chains are identical to index 8's (since ar3). The only consumer where 7 and 8 differ is 0x6F595288 (800x450 vs 0x0). So **if ar5i unfreezes, the table is
the cause** (it is the only difference). If ar5i still freezes, this analysis is wrong. Then go on with ar5t -> ar5s -> ar5x as planned.

**ar5p (new, optional; the proper fix keeping index 8).** ar4a + 3 ops (352 ops, 96 bytes): a 9-record copy of the table at **0x6F33A230-0x6F33A289** (records 0-7 =
the bytes each index reads today, so 4:3 ... 5:4 ... 21:9 are bit-identical in behaviour; **record 8 := record 7**, so 65:24 gets the same rectangle as with ar5i), and
the two immediates 0x6F532B64 / 0x6F532CB9 `0x6F595288 -> 0x6F33A230` (disassembled after patching: `mov 0x6F33A230,a3` / `,a2`). The free space is 0xFF in stock
and in all 48 `builds/*.json` images (each applied), and no word in block 0 points into it. Patched sha256
`d5bc22c8588e356fdc1b958afb97977c136972256a67dbd218d2569f43395958`, `make.apply` + `verify` clean, unpinned. Built by `build_ar5_opus.py`, tests `test_ar5_opus.py`.
Next steps once the cause is confirmed (not built): give records 4, 7, 8 proper values (e.g. 5:4 `(5,304,240,8,0)`, 21:9 `(8,320,138,0,51)`). With index 8 kept, a
real 65:24 LV look also becomes possible (ratio entry 8 back to (65,24), bars 3207 at 61/179, record `(9,320,118,0,61)`). Test that separately.

**ar5t / ar5s / ar5x (V).** ar5t: block 1 only, 6 bytes at 0x21EFE6: `05 00 01 00 "65:24"` -> `04 00 01 00 "XPAN" 00 00`. It uses the same record format as the "21:9" text
(`04 00 01 00 ... 00 00`). ar5s: 192 bytes in block 0, all in the claimed places. The stubs at 0x6F1B4B00-4B52 and the four 7/9/6-byte hooks are back to stock bytes. The four
`beq` of code 9 now go to code 8's blocks (0x6F556817, 0x6F56ECC4, 0x6F56F027, 0x6F56F99D; disassembled). Cap chain: `cmp 9; bne` -> `mov 8,d0; jmp 0x6F54FF05`,
which re-enters `cmp 8`. That cannot loop (d0 = 8 fails `cmp 9`) and gives exactly code 8's clamp. Table cells: W/H rows, 9 size-list entries, size sets, B 29->34,
D 118->137, F 1488->1728, H 30->26, T2 / pair 13->14, area % 18 cells. A / C / E / G / T1 were already equal to code 8. ar5x = the union (193 + 6 bytes).
`make.apply` + `verify` clean for all (builder), shas reproduced.

**Tests / quality (this stage's code).** `test_ar5_opus.py`, 5 tests: the op list is ar4a + exactly 3 ops with hand-written records, an exact byte diff against ar4a,
the readers point to the copy, the ar4a records read as listed (incl. index 8 = zeros), stdout / sha, and refusal of used space and of another base. 5 passed, 45 s.
Coverage 95 % lines+branches (only the `__main__` line). CRAP: `table` 1.0, `ops` 2.0, `main` 1.0. Nothing over 30.
Mutation (AST, as stage 4: ints +1, hex last digit, arithmetic / compare swaps): **36 mutants, 33 killed, 3 survived (91.7 %)**. All 3 are equivalent or outside the
tests: `sys.path.insert(0 -> 1)` (search order only), `json.dumps(indent=1 -> 2)` (whitespace), and `sys.argv[1:] -> [2:]` under `__main__` (CLI only; checked by hand,
`python3 -I build_ar5_opus.py <out>` builds the list).

**Flash order (set 4:3 before each flash).**
1. **ar5i** (`0b459e47…5e06`). Select 65:24 from the LC and from MENU. Live view must move. Look = 21:9. Then AF, face, shots at L and 640 (4032x1488 / 640x240),
   rec-view ends. Regression: 21:9, 5:4, 4:3.
2. If ar5i works: **ar5p** (`d5bc22c8…5958`), same steps. If it also works, the table is the proven cause, and ar5p is the better base (index 8 kept, LV of 65:24
   can be made its own later). If ar5p freezes but ar5i works, report it: then something else keyed by index 8 exists.
3. If ar5i freezes: ar5t, ar5s, ar5x as in the stage 5 plan, plus the free diagnostics listed there. Skip ar5p.

| build | ops | sha256 (patched firmware) | verdict |
|---|---|---|---|
| ar5i | 350 | `0b459e47d16df6d0fca4b2bf40634311bd137e3d3a185b4abdd522f4a5485e06` | confirmed, flash first |
| ar5p (Opus) | 352 | `d5bc22c8588e356fdc1b958afb97977c136972256a67dbd218d2569f43395958` | new, flash second |
| ar5t | 349 | `9725382c13140c0d3864dbd5ec1c0ac530af9e9456ee15139822e55ae91a7bd4` | confirmed, low expectation |
| ar5s | 344 | `97d28137bf39f2760dbc668a06592de21c1d3a9d5ba7796143fb64bb455b47c5` | confirmed, low expectation |
| ar5x | 345 | `254b5cfcd1487bb687d45dff4f2e9d5ecca24a8f281ee1426d94f662c9bbf2eb` | confirmed, redundant if ar5i works |

**Risks.**
- The mechanism from a 0x0 rectangle to the freeze is U.
- 21:9 and 5:4 run on garbage rectangles (800x450, 240x640) in every build so far. The camera tolerates them (V by use), but the LCD picture geometry of 21:9 / 5:4
  may not be what the table intends (U).
- ar5i makes 65:24 share index 7 everywhere in LV (scaler cache key included). That is harmless (I).
- ar5p uses 90 B of the aspect free space at 0x6F33A230.
- The Pin Hole copy tables (0x6F595B98 ...) are still stale (as in stage 3).

## Stage 6 (ar6): 65:24 gets its own live-view look (2026-12-08)

Camera facts: ar5i (code 9 -> LV index 7) works, so the freeze was the unbounded rect table; **ar5p (index 8 kept, table copy at 0x6F33A230) passed on the camera and is pinned** (`d5bc22c8…5958`).
`ar6` = ar5p with every LV value of index 8 / code 9 turned from 21:9's into 65:24's. Builder `build_ar6.py` (reuses `build_ar4.Edit`/`finish` and `build_ar5_opus.NEW/SIZE`), tests `test_ar6.py`.
`python3 -I build_ar6.py <out-dir>` writes ar6 and ar6b op lists and patched block 0. No op is added: each change is the `new` value of an existing ar5p op (same offset, same stock `expect`), 352 ops, 11 bytes + 10 bytes of the rect table differ from ar5p.
Not pinned, not flashed, not committed. Labels: V read from bytes / disassembly of the patched image.

| op (ar5p op replaced) | address | ar5p value | ar6 value |
|---|---|---|---|
| LV ratio table entry 8 `{num,den}` (reader 1-6 below) | 0x6F595280 | (21,9) | **(65,24)** (entry 7 stays (21,9)) |
| AF area row code 9 `{x0,x1,y0,y1}` | 0x6F5AD384 | 0,320,51,189 | **0,320,61,179** |
| face-frame row code 9 (16 B, u16: 0, y, 320, h, 39, ymin, 279, ymax) | 0x6F5AD4BC | 0,51,320,138,39,51,279,189 | **0,61,320,118,39,61,279,179** |
| element 3207 top bar (320 x h) | 0x6F410D1C | h 51 | **h 61** |
| element 3207 bottom bar (x 0, y, w 320, h) | 0x6F410D30 | y 189, h 51 | **y 179, h 61** |
| rect table record 8 (idx 8 reads it, 0x6F33A280) | 0x6F33A280 | (392,800,450,640,360) = record 7 | **(9,320,118,0,61)** |

Records 0-7 are bit-identical to ar5p (test: exact 21-byte diff, 10 of them in record 8).

**Readers of index 8 that must agree with a 320x118 picture at y 61 (V, disassembled in the patched image; the code is unchanged from ar5p, only data moved):**

| reader | address | what it does with index 8 | value now |
|---|---|---|---|
| 0x6F5322A7 (ratio imm 0x6F5322B4) | chain `cmp 8; beq 0x6F5323AB` at 0x6F5323A5 | height class: 240*24/(3*65) | 29 of 60 cells (bytes 232/234 of the 80x60 struct) |
| 0x6F532417 (imm 0x6F53241D) | chain `cmp 8; beq 0x6F53248A` at 0x6F532484 | height class | 29 (byte 155) |
| 0x6F53314C (imm 0x6F533157) | `cmp 7; blt` at 0x6F5331EE: index >= 7 falls to the height block 0x6F5331F2 (`cmp 8` at 0x6F533241 is dead) | height class | 29 (28 where `lsr 1`/`and -2` follows) |
| 0x6F5336D5 (imm 0x6F5336EB) | `cmp 7; blt` at 0x6F53372E, same shape | height class | 29 / 28 |
| 0x6F533BA4 (imm 0x6F533BB3) | bound `cmp 8; bls`, jump table 0x6F595B28 entry 8 = 0x6F533BDD (same as 1, 2, 7) | height class (grid byte 147 and 1920-based field 134, even-ified) | 28-29 cells / 236 of 480 |
| 0x6F532BEB (imm 0x6F532C17) | jump table 0x6F595AD8 entry 8 = 0x6F532C65 (same as 1, 2, 7) | height class (640 / 1920 x 480 window) | 236 of 480 |
| rect readers 0x6F532B33 (`mov 0x6F33A230,a3` at 0x6F532B62) and 0x6F532BEB art path (`mov ...,a2` at 0x6F532CB7) | table + 10 * index | w/h -> LV fields 124/126 (code/x/y go to 0x6025D25C/58/5A, which no other code references directly: immediate scan of the patched image) | 320 x 118 |
| AF clamp 0x6F56B754 (row = code 9) | table 0x6F5AD33C | AF y 61-179 | set |
| face clamp 0x6F56CB82 / 0x6F56CD65 / 0x6F56CEA0 (rows at 0x6F5AD4BC) | | y 61, h 118, 61-179 | set |
| LCD bars (op 193 list keyed by setting 396 -> element 3207) | | 0-61 and 179-240 | set |

No other index-8 consumer exists (stage 5: scaler cache only tests equality; Pin Hole copy tables still stale, as before).
Note the picture is 118 rows on the LCD, the hardware window is 29 cells = 116 rows (28 cells = 112 where it is even-ified): 2-6 rows of difference, the same kind as stock 3:2 (53 / 52 cells for 212 rows). Not a new risk, but U.

**Builds (unpinned; `make.apply` + `verify` clean):**

| build | what | ops | sha256 (patched firmware) |
|---|---|---|---|
| **ar6** | ar5p + the six rows above, 65:24 only | 352 | `3af1039abc8b4a3b79c3a495b9e63edd69280c3ef7e2fb5750750e25dde5fdbd` (`builds/e-p1-v26-ar6.json`) |
| ar6b | ar6 + rect records 4 (5:4) = (5,304,240,8,0) and 7 (21:9) = (8,320,138,0,51) | 352 | `8a2609d13e334388c2d566364e3cbb0fc22958edb303e0ebd659c82ebd32d27a` (`builds/e-p1-v26-ar6b.json`) |

ar6b changes two ratios that work today (their records were bytes behind the stock table: 5:4 read (960,240,640,436,640), 21:9 (392,800,450,640,360)); the new values are in the stock domain (inside the 320x240 frame, like records 1-3 and 6:6). Records 4 and 7 matter also for the art-filter live view (reader 0x6F532CB9 is the art-task path), which still reads the garbage in ar6. Flash ar6b only after ar6 passes, and compare 5:4 / 21:9 against ar6.
Both builds use only 0x6F33A230-0x6F33A289 (ar5p's range); 0x6F33A290 and up are untouched and free.

**Free space / conflicts (V):** nothing new is claimed. 0x6F33A230-0x6F33A289 is 0xFF in stock; no op of any of the 57 `builds/*.json` (nor of the new specs) writes a block 0 byte in it except ar5p's (an image differs from stock only where an op writes, so the range is 0xFF in every other image; checked by op ranges, `parts` ops by their lengths), and a scan of all 4-byte words of ar6 / ar6b block 0 (any 0x?F alias, 16 B of slack below) finds exactly two words pointing into it: the two rect-reader immediates 0x6F532B64 and 0x6F532CB9 (`mov 0x6F33A230,a3` / `,a2`, disassembled after patching). Test `test_no_new_space_and_no_pointer_into_the_table` repeats the stock-0xFF and pointer checks.

**Camera test plan (set 4:3 before flashing; do not leave 65:24 selected at power-off):**
1. 65:24 from the Live Control (OK) and, separately, from MENU > IMAGE ASPECT: live view must move (hand in front of the lens) and show a 65:24-shaped window, 118 rows between thicker bars (look different from 21:9's 138 rows). If it freezes, ar6 is wrong (not ar5p): report.
2. Half-press AF and face detection: boxes inside the 118-row window (y 61-179), not on the bars.
3. Shoot at L and at S: JPEG 4032x1488 and 640x240; rec-view ends, LV continues, a second shot works. Playback of the file.
4. Regression 21:9 (LV, shot), 5:4 (no diagonals), 4:3, 3:2, 16:9, 6:6: LV moves, one shot each; they must look as in ar5p.
5. Then ar6b: same, and compare 5:4 / 21:9 LV placement and bars with ar6; art filter LV (ART 2, ART 5) at 5:4 and 21:9.
6. Risks to report: the 2-6 row mismatch window vs picture; B[9] = 34 (table B, rec-view job height) is still 21:9's while the LV window is now 29 cells (ar2 had B[9] = 29 and froze for the rect-table reason, so this is untested: if rec-view of a 65:24 shot hangs, next build sets B[9] 29).

**Verification of the builder (ar6).** `test_ar6.py`: 9 passed (decode-back of every changed value written by hand, exact 21-byte diff against ar5p, records 0-7 and the two readers unchanged, jump-table entries 7 = 8, ar6b = ar6 + records 4 and 7 only, stock 0xFF + pointer scan, stdout / sha, refusal of another base and of each changed ar5p input, CLI; 90-170 s depending on machine load).
**Mutation** (AST mutator as in stage 4/5: ints +1, hex last digit, arithmetic / compare swaps; 98 mutants, run without the CLI test): **95 killed, 3 survived**. A first pass (103 mutants) had 8: an unused constant `REC8` (4 mutants; deleted), `rec(8, ...)` whose index is ignored (replaced by a direct `struct.pack`), and the ar6b description text (test added). Survivors left: `sys.path.insert(0 -> 1)` (search order only, equivalent), `json.dumps(indent=1 -> 2)` (whitespace, equivalent), `sys.argv[1:] -> [2:]` under `__main__` (killed by `test_cli`, which the mutation run leaves out for speed; checked by reasoning: `main()` without an output directory raises). **No missing test.**
**CRAP** (coverage 97 % lines + branches, only the `main(...)` line under `__main__` unexecuted in-process): `rec` comp 1 CRAP 1.0, `ar6` 4 / 4.0, `ar6b` 2 / 2.0, `main` 5 / 5.0. Nothing over 30.

## Independent verification (Opus), stage 6

**Verdict: ar6 CONFIRMED, ar6b CONFIRMED.** No byte changes. Rebuilt shas match (ar6 `3af1039a…fdbd`, ar6b `8a2609d1…d27a`). The diff against ar5p is exactly 21 bytes for ar6 and 41 for ar6b; blocks 1-3 are identical. test_ar6.py 9 passed.

Two corrections to stage 6 above, both making the builds safer than stated:
- **B[9] is already 29.** Table B at 0x6F5AE07C, indexed by code−1, reads (60,53,45,60,60,60,60,34,29). The "34" was ar5s. D[9] = 118, H[9] = 30. Rec-view needs no change.
- **The rect record's code/x/y fields are live.** 0x6F530394 → 0x6F535835 caches +4..+14. LV message 33 (handler 0x6F52FD9A) returns the cache to the face task (0x6F56C795), which stores W−2x and H−2y and compares the record's code with prm 0x3081 at 0x6F56C548. On a mismatch it resets at 0x6F56C355 / 0x6F56C38E. The code field must equal the aspect code: ar6 record 8 = 9; ar6b records 4/7 = 5/8. In ar5p and ar6, 21:9 and 5:4 still hit that reset on every pass. ar6b stops it.
- The 118 rows vs 29 cells is not a risk: 29 is only the 80×60 statistics grid. Every display window is exactly 118 (61+118+61 = 240).
- ar6b records 4 (5,304,240,8,0) and 7 (8,320,138,0,51) match the art path (0x6F532CB9), the AF/face rows and the pillars/bars. The 5:4 and 21:9 LCD look may change from today's (out-of-range) values: compare ar6b with ar6.

Flash order: ar6 first (set 4:3 before flashing); if it passes, ar6b and compare 5:4 / 21:9 and ART2/ART5 live view.

## Stage 7 (ar7): 2:1 on aspect code 6, issue #57 (2026-12-09)

Spec with every address and value: `docs/specs/issue-57-panoramic-2to1.md`. Builder `build_ar7.py` (reuses `build_ar2.Patch`, `build_ar4.Edit` / `finish`, `build_ar1.ICON` / `TEXT` / `refs`), tests `test_ar7.py`.
`python3 -I build_ar7.py <out-dir>` writes `e-p1-v26-ar7.json` (the build spec, pin included) and `p0-ar7.bin`. Base `builds/e-p1-v26-ar6bx.json` (pinned, camera-passed 2026-12-08), found by its pin; base ops are found by offset.

**Build:** `builds/e-p1-v26-ar7.json`, 429 ops = ar6bx's 352, minus 7 (the five 7-value lists, the two `bne -> blt` bytes), plus 84 new, with 16 base ops re-valued. sha256 `26ef6844fefa07a0fe63d573a5d75451cc15b5b5b3488e12e16bd25917593824` (pinned, not on a camera). 594 bytes of block 0 and 8 of block 1 differ from ar6bx. Owner test plan: `docs/releases/e-p1-v2.7-ar7-test.md`.

What differs from the spec's section 4 (everything else matches its op table byte for byte, checked row by row before the pin):
- English text 548 ("B0") becomes **"B"** (8 B record at 0x21F09E), not an empty string: none of the 644 stock English records is empty (Opus), so the build stays inside formats the camera already draws.
- The builder checks that the stock code-6 sizes it replaces are 7:6 (1 % of slack) and that the size-list key table has its 16 keys.

**Tests** (`test_ar7.py`, 29 passed, 40-120 s with the machine's load): the op list equals the pinned spec; ar6bx minus 7 plus 84 with 16 new values; every value read back from the built image against hand-written ones (lists, counts, elements, text records, LV ratio, jump tables, rect record 5, AF / face rows, bars, W / H rows, size lists, size sets, A-H, crop box, area %); exact diff (every differing byte lies in a hand-listed code-6 cell, list field or new space; blocks 2 and 3 identical); the four LV chains followed instruction by instruction for index 0-8 on base and new image (only index 5 moves, to the height block; index 6 stays width class); crop, class-list and cap branches decoded to their tails; new space 0xFF in stock and base with only this build's 9 pointers and 3 jumps into it; refusals (another base, each re-valued base op changed, 14 changed stock bytes, a no-op edit, changed texts); `main` output byte-identical to `builds/e-p1-v26-ar7.json`; CLI.
`tools/photo_check.py` ASPECTS has `"2:1": 2.0` (test in `tools/test_photo_check.py`; 3 hand mutants of the entry killed: value, removal, name).

**Mutation** (AST mutator as in stages 4-6, extended: ints and floats +1, last hex digit of `fromhex` strings, last byte of bytes literals, arithmetic and compare swaps; two workers, niced): 508 mutants, **504 killed, 4 survived**. One survivor was a gap: the key-table terminator `!= 128 -> 129` (the loop read on into the next table unnoticed); fixed with the key-list assert of `build_ar2`, and a re-run over the changed lines (key table and `text()`) killed 50 of 50. The three left are equivalent: `sys.path.insert(0 -> 1)` (search order only), and `< 0.01 -> <= 0.01` twice in the 7:6 checks (a size exactly 1 % off 7:6 does not exist in the pinned stock file).
**CRAP** (line + branch coverage 99 %; only the `main(*sys.argv[1:])` line runs out of process): `sizes` comp 17 / CRAP 17.0, `menus` 5 / 5.0, `ar7` 5 / 5.0, `live_view` 3 / 3.0, the rest <= 2. Nothing over 30.

## Independent verification (Opus), stage 7

**Verdict: CONFIRMED WITH NOTES, nothing blocks the flash.** Rebuilt block 0 byte-identical; every listing started at a known instruction boundary; whole-image scan for other entries into each replaced block (rel8 branches, `jmp` / `call` d16 and d32, 32-bit words).

- LV chains: d2 (0x6F53314C, 0x6F5336E3) and a3 (0x6F5322C3) hold the index. Stock height class {1,2,7}, ar6bx {1,2,7,8}, ar7 {1,2,**5**,7,8}; index 6 stays width class; the stubs write flags only and nothing else enters the replaced bytes.
- Code 6 -> LV index 5 (map 0x6F533DCC, entry 0x6F533DFF `mov 5,d2`). Jump tables 0x6F595B28 / 0x6F595AD8 entry 5 = the height handlers; 0x6F532C65 gives 320 of 480 for (2,1).
- Still crop: `movhu (a2),d0; mov 3,d1; mul 2; bra` into `ext d0; div d1,d0; movhu d0,(a2)`: 3024 -> 2016. The three scaled-frame blocks give w/2 through the code-2 tails, the same register pattern as the camera-proven code-9 stubs. The stock code-6 blocks computed w = h*7/6.
- Class list -> 0x6F576801 and AspectFrame entry -> 0x6F572368 (the targets of codes 2, 3, 8, 9; frame height 2016). Cap stub is the code-9 stub's shape with 1280; under the limit it joins 0x6F54FF33, where stock code 6 ended up anyway.
- Data: lists, counts (header counted as in ar6bx), rect record 5, tables A-H (B = D / 4 as for 16:9 and 21:9), size lists without collisions, all 9 old list pointers re-pointed.
- Notes kept as they are: the AF / face box margin of value 6 is code 8's block (y 7, not 40: a box may touch a bar, cosmetic); AF target limits are 4:3's; the Pin Hole copy tables (0x6F595B98 / 0x6F595BB0) still hold 7:6 for index 5 as for the other new ratios, behind the v25 reroute.
- Spec text corrected from this check: AF row stock value `(20,300,0,240)`, element 2142 is V, 0x6F533BCA is the LV-index bound, the stock scaled-frame blocks.

## Stage 7b (ar7b): order, "XPN", boxed icons (#57, 2026-12-10)

`ar7` on the camera (2026-12-10): works; the owner asked for three look changes, built as `builds/e-p1-v26-ar7b.json` (pinned `5d2f11c1aad019eb3d1340a574fe63482be2475cc3e9dcf49eb907cf635156e3`, 439 ops, passed on a camera 2026-12-10,
plan `docs/releases/e-p1-v2.7-ar7b-test.md`). `build_ar7.py` now writes `ar7b`; `ar7` stays in `builds/` as the superseded spec. Details and the byte table: `docs/specs/issue-57-panoramic-2to1.md` "What `ar7b` changes over `ar7`".

- **Order** 4:3 16:9 3:2 6:6 5:4 2:1 21:9 XPN (`ORDER`), and text 534 "XPAN" -> "XPN" (`label()`, the base's op re-valued).
- **Icons** (`icons.py`, tests `test_icons.py`). Seen on the camera: text ids in an icon slot draw as plain white text with no box (the "width U" of stage 1 is answered: no box, and 4 characters are clipped in the 39-px strip pitch).
  Image format (V): id classes at 0x6F52BEEA (below 31 text, 31-86 image, 87-729 text, 730-1563 image); image table for ids 730.. at block 1 0x65CC, 8 B per id = two sizes; record `{u16 w, u16 h, u32 data, u8 type}`;
  runtime address = 0xAFC84320 + block-1 offset; type-0 data = `u32 (h-1) | (w-1) << 12 | 1 << 24` + nibbles (low first) `colour << 2 | (run - 1)`, row by row, 0x00 pad to 4 B. Aspect icons: 1172 16:9, 1173 3:2, 1174 3:4, 1175 5:4,
  1176 6:5, 1177 6:6, 1178 7:5, 1179 7:6, 1389 4:3, each 29x20 and 50x35; colours 0 outside the corners, 1 outline and characters, 3 fill. 1238-1245 are 29x18 copies used as help pictures.
  Repainted: 1179 -> "2:1", 1178 -> "21:9", 1176 -> "XPN" (1174 is left alone: element 2604 also draws it). '2' is cut from the stock 3:2, '1' ':' '9' from 16:9; X, P, N are drawn (14 px high, 2 px stroke; 24 px, 3 px).
  Text on a white box for all eight ratios (the owner's alternative) was looked at and dropped: the strip (ops 189 / 191), the column cell (207) and the per-code elements (177) have no colour or background field, their palette comes from a
  RAM table by state, so it needs code; only the info lists (op 194) have palette bytes in the record.
- **Tests**: `test_ar7.py` 29 + `test_icons.py` 8 passed. Coverage (branch): `build_ar7.py` 99 %, `icons.py` 92 % (the `__main__` lines run in a subprocess). CRAP = complexity at that coverage: `sizes` 17, `encode` 15, the rest under 10.
- **Mutation**: not run to the end. A one-worker run over `icons.py` was stopped by the system for low memory at 85 of 328 mutants (78 killed, 3 survived: the early exit of `decode`, twice, which only saves time, and the table's
  upper bound 1555 -> 1556); by the owner's rule of 2026-12-10 one-off builders and data are not mutation-tested in this repo (the pinned sha256, the read-back tests and the Opus check cover them).
- **Opus check before the flash (2026-12-10): OK to flash.** Own decoder over all 826 ids x 2 sizes: only 1176 / 1178 / 1179 (both sizes) and 1242 / 1244 (small) changed; no pointer into the rewritten bytes from any block but the table words and records; the ar7 -> ar7b diff is 12 ops out, 22 in, nothing unexplained. The engine command gets the data address only (I: size from the data header).
- **U (camera)**: the engine on the three pictures whose record does not follow their data (XPN both sizes, small "21:9"; 11 stock pictures are laid out that way too); the selected (yellow) look of the new icons; which output uses the 50x35 size; the unresolved u16 lists at 0x6F42060E-0x6F42064E.

