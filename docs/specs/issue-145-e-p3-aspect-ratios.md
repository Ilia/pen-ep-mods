# #145 [E-P3][2.7] Aspect ratios 5:4, 21:9 and XPAN (+ 2:1, aspect on Fn, the crop table for peaking): spec (research, 2026-12-23 to 2026-12-24; READY TO BUILD, section 4)

Issue: https://github.com/Ilia/pen-ep-mods/issues/145. Body: E-P3, E085 fw 1.6, block 0 base 0x6E601420.
Foundation: `docs/specs/issue-138-e-p3-baseline-site-map.md` (s3.7, s12, s14). Labels **V** / **I** / **U**.
Evidence: `research_notes/E-P3 site map/` (`aspect_scan*.py`, `menu_scan.py`, `aspect_tables.py`); **patch list: `aspect_ops.py`**,
tests `test_aspect.py`. Sections 2 to 2.2 are the census as it grew; where they disagree with 2.3 to 2.7, the later section holds.

## 1. E-P1 reference

E-P1 2.6 (#54-#64), 2.7 with #57 (2:1, "XPN", owner-confirmed in `e-p1-v26-ar7b`) and #66 (aspect on Fn):
IMAGE ASPECT gets 5:4, 21:9, 65:24 (XPAN) and 2:1 in the native list; own live-view frame; cropped JPEG at every size;
the ORF stays full frame with the crop in the maker note (AspectFrame); playback framing. The E-P1 reused its stock
codes: 5 = 5:4 (already in the pipeline), codes 6-9 (7:6, 6:5, 7:5, 3:4) re-pointed to the new ratios; the crop
control (#163) lists 1, 3, 2, 4, 5, 6, 8, 9. Sites by part (`research_notes/E-P1 aspect ratios/README.md` s1, stage 2):
value list + menu elements, Live Control strip, LV ratio table + LV class chains, AF/face-frame area table, JPEG size
tables (row = code - 1, 8 sizes), JPEG crop branches, preview/playback caps, EXIF AspectFrame (+5538/9), RAW full.

## 2. E-P3 facts so far (V unless marked)

| Part | E-P3 | Label |
|---|---|---|
| Setting | Image Aspect **id 392, prm 0x3081** (the E-P1's prm too); Shooting Menu row 0x6F1E01DA `{70, 396, 2, 392}`; check list [2, 17, 20, 21, 79]; texts 291 16:9, 292 4:3, 293 3:2, 294 6:6 | V (#138 s3.7) |
| **Codes** | the **same nine codes as the E-P1**: 12-byte rows {u32 W, u32 H, u32 ?} from 0x6EEF9E70 (code 1): 1 4032x3024 (4:3), 2 4032x2688 (3:2), 3 4032x2272 (16:9), 4 3024x3024 (6:6), **5 3776x3024 (5:4)**, 6 3536x3024 (7:6), 7 3632x3024 (6:5), 8 4032x2880 (7:5), 9 2272x3024 (3:4); the same rows from 0x6EEF99C0 (after another 4032x3024 row at 0x6EEF99B4), and the same sizes as u16 records {W, H, n, 0} at 0x6EE9FD80 / 0x6EEA00A0 (role of n: U) | V (read) |
| Ratio tables (LV) | five copies of the 10-pair u8 table `(4,3)(3,2)(16,9)(6,6)(5,4)(7,6)(6,5)(7,5)(3,4)(16,9)` at 0x6E9E1E5C, 0x6E9E2884, 0x6E9E29AC, 0x6E9E376C, 0x6E9E9030, with readers 0x6E89E3B4, 0x6E89ED28, 0x6E8A033A, 0x6E8A0A6A, 0x6E8A08A5, 0x6E8A0D09, 0x6E8A0E95, 0x6E8A0F4D, 0x6E8A10F9, 0x6E8A2224, 0x6E8A339F, 0x6E8ACDC6, 0x6E8ACF27 | V |
| Readers of the setting | prm getter with 0x3081: 17 sites (first 0x6E714B00, 0x6E779D26, 0x6E782B79, 0x6E78E184, 0x6E793EC7, 0x6E795EDC, 0x6E7A6A2F, 0x6E7F2C2E, 0x6E88CBBF, 0x6E88D0CA, 0x6E89F681, 0x6E8C3BC8, ...); info getter with 392: 21 sites (0x6E86554A, 0x6E865663, 0x6E867791, 0x6E8679BC, 0x6E868E0A, 0x6E869260, 0x6E869F12, 0x6E86A061, 0x6EC1BCA5, 0x6EC1BEAC, 0x6EC1C250, 0x6EC1C3A7, ...) | V (sites), U (role of each) |
| Value list of the menu (which codes the menu offers) | not an mcon record of the E-PM2 shape (`fn_scan.py`: none for id 392) | U |
| Other JPEG sizes (M/S rows), crop rectangles, AF area table, playback caps, AspectFrame, LV class chains | not mapped | U |
| Peaking crop table (for the live-view agent) | the LV window per code follows the LV ratio-table copy the LV path reads (one of the five) | U |


### 2.1 Census, second pass (2026-12-23, `aspect_scan2.py`)

| Part | E-P3 | Label |
|---|---|---|
| AF / face-frame area table | **two copies**, 10 rows of `{x0, x1, y0, y1}` u16 in a 320 x 240 grid, row = code: 0x6E9B9552 (read by the immediate at **0x6E86515C**) and 0x6E9C8468 (immediate at **0x6E88D113**); rows 1-8 hold the E-P1 table's values exactly (4:3 full, 3:2 y 14-226, 16:9 y 30-210, 6:6 x 40-280, 5:4 x 10-310, 7:6 x 20-300, 6:5 x 16-304, 7:5 y 6-234), row 9 (3:4) x 70-250 | V |
| JPEG size tables | 12-byte rows `{u32 W, u32 H, u32 ?}` per code, one table per size class, found through a directory of `{ptr, class}` pairs at **0x6EEFA050**: class 0x11 -> 0x6EEF9E6C, 0x10 -> 0x6EEF99B0, 0x0F -> 0x6EEF9938, 0x0E -> 0x6EEF9DF4, ... (sizes such as 3200x2400 at 0x6EEF9D08, 2560x1920 0x6EEF9C18, 2400x1920 (5:4) 0x6EEF9C48, 3200x1800 0x6EEF9D20, 2560x1440 0x6EEF9C30, 1024x576 0x6EEFA170); u16 twins with a directory at **0x6EEA0198** (0x11 -> 0x6EEA00A4, 0x10 -> 0x6EE9FD7C, 0x0F -> 0x6EE9FD2C, 0x0E -> 0x6EEA0054, 0x0D -> 0x6EEA0004, ...); no aligned word or immediate points at the directory starts (they are searched by class id: reader U) | V tables, U readers |
| Playback / preview caps | the E-P1's cap sizes occur in the size tables above (2400x1920 = the E-P1 5:4 cap); the cap code itself not found yet | U |

Still to do statically (no camera needed to find them): the GUI code that offers the aspect values (no table form on
this generation, #138 s14.2: values are built in code, so the menu, the Live Control strip and the SCP list are found
from the 21 readers of setting 392), the LV class chains behind the 13 ratio-table readers, the JPEG crop branches,
the cap code, the AspectFrame writer, the reader of the size directories. Then the camera iterates as the E-P1 did.
This issue stays In progress; it is not blocked by a camera step, it needs the rest of this census.


### 2.2 Census, third pass (2026-12-24, `aspect_scan3.py`)

| Part | E-P3 | Label |
|---|---|---|
| GUI per-code switches (icons / texts of the value) | readers of setting 392 that switch on the code with a 10-entry jump table, **every code 1-9 with its own case** (code 0 the default): 0x6E8679BC (table 0x6E9BCF68), 0x6EC1BCA5 (0x6EE8F8AC), 0x6EC1BEAC (0x6EE8F8D4), 0x6EC1C250 (0x6EE8F8FC), 0x6EC605D0 (0x6EEA4984), 0x6EC65210 / 0x6EC652C8 / 0x6EC653A7 (0x6EEA6934 / 695C / 6984), 0x6EC8082D (0x6EEAC5EC). So stock already carries per-code GUI cases for 5-9 (as the E-P1 had), which the re-pointed codes reuse; what each case draws for 6, 8, 9 (icon / text id) is the next read | V tables, U case contents |
| Setting checks | 0x6E86554A, 0x6E869F12, 0x6E86A061 (compare with 32784 = 0x8010, then further settings), 0x6E865663 / 0x6E867791 / 0x6E868E0A (range check against a count from 0x6E7A6099, then a trace print): the info-check side (#138 s3.2) | V |
| Pipeline switches | prm 0x3081 reader **0x6E89F681**: jump table 0x6E9E2724 over codes 1-9 (distinct case per code); ratio-copy 0x6E9E2884 readers **0x6E8A0D07, 0x6E8A0E93, 0x6E8A0F4B**: compare chains `3, 2, 1, 7, 3, 4, 5, 6, 8` = the **LV class chains** (the E-P1's 0x6F5331EE / 0x6F53372E kind); **0x6E8A10F7**: jump table 0x6E9E2988 over 0-8: classes {1, 2, 7} -> 0x6E8A1115, {3, 4, 5, 6, 8} -> 0x6E8A112D (the E-P1's class list {4,5,6,7,9} / {2,3,8} kind); 0x6E8A08A3 (jump on a ratio-table pointer), 0x6E8A339D (copy 0x6E9E376C, compares 2 / 3), 0x6E8ACDC4 (copy 0x6E9E9030, compares 0-2) | V |
| AF / face area | 0x6E88CBBF, 0x6E88D0CA compare the code with 3 and 5 next to the AF-table readers 0x6E86515C / 0x6E88D113 (s2.1) | V |
| Other prm 0x3081 readers | 0x6E714B00 (cmp 2, 3), 0x6E782B79 (cmp 2, 3), 0x6E78E184 (range 0-9), 0x6E7A6A2F (cmp 4), 0x6E8C5BD3 / 0x6E8C5DE4 (cmp 4), 0x6E8C3BC8, 0x6E8CABCC, 0x6EB5B963, 0x6EB61023, 0x6E779D26, 0x6E795EDC, 0x6E7F2C2E (multi-setting snapshots) | V sites, U roles |
| Are codes 6, 8, 9 used by a stock feature? | no reader compares the code with 6, 8 or 9 except the class chains / jump tables that handle every code (above); the `cmp 6` at 0x6E793ED6 tests another byte ((a2), after the aspect byte is stored at +14986), not the code. Which codes the menus offer: candidate value lists u32 `1, 3, 2, 4` at **0x6F1E3C7C** (segment-3 menu data, next to the Shooting Menu rows) and 0x6EE29490, u16 at 0x6F1D07DC: the menu offers 4 values (4:3, 3:2, 16:9, 6:6; texts 292, 293, 291, 294) | **WRONG on code 9, see 2.3** |

### 2.3 Census, fourth pass (2026-12-24): what stock offers, and the GUI (V unless marked)

**CORRECTION: stock offers five aspects, and code 9 is one of them.** 2.2 inferred that codes 5-9 are not offered. The
Image Aspect setting offers **1, 3, 2, 4, 9** = 4:3, 16:9, 3:2, 6:6, **3:4**. Code 9 must stay stock. The free codes are
**6, 7, 8** (7:6, 6:5, 7:5) plus **5**, which is already 5:4 in every table. New assignment (replaces "6, 8, 9"):

| Code | Stock ratio | 2.7 | Class change |
|---|---|---|---|
| 5 | 5:4, width cut | 5:4, as stock | none |
| 6 | 7:6, width cut | **2:1** | width -> height cut |
| 7 | 6:5, width cut | **65:24 (XPAN)** | width -> height cut |
| 8 | 7:5, height cut | **21:9** | none |

Offered list: `1, 3, 2, 4, 9, 5, 6, 8, 7`. Codes 6, 7, 8 are in no mode-controller value list of 392, no rule map of
392, and no GUI compare (table below); the only code that knows them is the all-code tables.

| GUI part | E-P3 |
|---|---|
| Selectable values | mode-controller record **0x6EA170A0** `{392, 128, raw 0x6EA1578B, gui 0, 5 bytes, width 1, clamp 0, type 1}`, raw bytes `01 03 02 04 09` (the E-P1's 0x6F4A5408) |
| Rules of 392 | **CORRECTED 2026-12-24: none.** The maps 0x6EA2EDE4 and 0x6EA2F11C are not rules of 392: each is a 34-entry map over a 0-33 setting (keys 0-33, all to 1). 392 occurs in the mode-controller data only as its record, in the per-mode availability rows `{setting, flag}` and in two `{setting, n}` lists (0x6EA29BE4, 0x6EA2B5D4); none of them holds aspect values, so nothing there has to grow |
| Image Aspect page | class at 0x6F1E3CD8, code 0x6F0F18F9-0x6F0F1B40. List u32 x 5 at **0x6F1E3C7C** (loads 0x6F0F19EF, 0x6F0F1A0C, 0x6F0F1A3F, 0x6F0F1ADE); rows of 18 B at RAM **0x60353938** (image 0x6EAF9BB8) `{text id, W H of 4:3, W H of L, M, S}` (loads 0x6F0F19E4, 0x6F0F1AD3); last index `cmp 4` at 0x6F0F1AB1 and `mov 4` at 0x6F0F1AC9; code -> index compare chain 0x6F0F19A7-0x6F0F19DF, any other code gives index 0; the choice is written with 0x6F0FDBC4(392, code) at 0x6F0F1A4B |
| Pixel sizes shown in the menus | 0x6F0C175A and 0x6F0C1879: five codes u16 at **0x6F1D07DC**, then 8 size classes of 22 B at 0x6F1D07E6 `{class, 5 x W, 5 x H}` (`cmp 5`, `add 12`, `add 22`, `cmp 8`) |
| Text beside the row | row-text function 0x6F0E1833, type 5: getter call 0x6F0E185E (returns to **0x6F0E1865**), then value -> text list 0x6F1E62F0 (8-byte entries, end -15), directory word 0x6EAF9F4C, reader 0x6F0FDCAD (directory RAM 0x60353CB8) |
| Preview window per code | segment-2 switches 0x6EC1BCA5, 0x6EC1BEAC, 0x6EC1C250, 0x6EC605D0, 0x6EC65210, 0x6EC652C8, 0x6EC653A7, 0x6EC8082D: W x H = 4:3 640x480, 3:2 624x416, 16:9 640x360, 6:6 480x480, **5:4 640x512**, 7:6 560x480, 6:5 576x480, 7:5 672x480, 3:4 384x512. Segment-1 switch 0x6E8679BC: the cut in a 320x240 grid, 3:2 y 14, 16:9 y 30, 6:6 x 40, 5:4 x 10, 7:6 x 20, 6:5 x 16, 7:5 y 7, 3:4 x 70 |
| Live Control, SCP, live-view icons and frames | about 60 segment-3 sites read 392 through **one getter, 0x6F0FDBAE** (1,658 callers in all) and compare with exactly 1, 2, 3, 4, 9; five parallel per-value handlers in Live Control (0x6F0B35FA, 0x6F0B3686, 0x6F0B3712, 0x6F0B379E, 0x6F0B382A) and again at 0x6F0C0EE7-0x6F0C112F. A code outside the five draws nothing there |

**Design for the GUI (replaces editing each site): alias in the getter.** A hook in 0x6F0FDBAE: for id 392 and a value
5-8, return the nearest stock code (5 -> 1, 6 / 7 / 8 -> 3) to every caller except the Image Aspect page (return address
0x6F0F19A7) and the menu row's text (return address 0x6F0E1865). The stock frames and icons are then those of 4:3 or 16:9, the image itself is cut by
the pipeline, and Live Control shows the nearest stock value and offers the five stock ones; the four new aspects are
chosen in Shooting Menu > Image Aspect (and by Fn, #144). **Decision D-A1 (owner):** accept that for 2.7, or ask for
the four values in the Live Control strip as well, which needs new handlers beside the five (larger, not specified).

### 2.4 Still tables, EXIF AspectFrame and the RAW rule (2026-12-24, all V, read from the bytes)

The still side is the E-P1's, table for table; every table is reached through one accessor, rows by `code - 1`.

| Table | E-P3 | Accessor (callers) |
|---|---|---|
| W per size class, 9 rows of 18 u16 | **0x6E9FB1F4** | 0x6E8E97A2(code, class) (76); also 0x6E8E98EC |
| H per size class | **0x6E9FB338** | 0x6E8E97B6 (66); also 0x6E8E98EC |
| Area % (shots remaining), 18 rows of 9 u8 | 0x6E9FB50C | 0x6E8E984E (8) |
| Grid width / height A, B, 9 u16 | 0x6E9FB5AE, 0x6E9FB5C0 | 0x6E8E9994, 0x6E8E99A4 (no `call` site found) |
| Frame width / height C, D, 9 u16 | 0x6E9FB5D2, 0x6E9FB5E4 | 0x6E8E99B4, 0x6E8E99C4 (10, 10) |
| Full-frame W / H E, F, 2 x 9 u16 | 0x6E9FB5F6, 0x6E9FB61A | 0x6E8E99D4, 0x6E8E99E8 (12, 14) |
| Grid 2 x 9 u16, two tables | 0x6E9FB63E, 0x6E9FB662 | 0x6E8E99FC, 0x6E8E9A10 (no `call` site found) |

Size classes in use for codes 2-9: 0, 2, 3, 4, 5, 6, 7, 8, 11, 13, 17 (the others are 0, except in row 1). L = classes
0 and 17; 2 = 160 px thumbnail; 3 = 1920 px preview.

**Still record.** 0x6E793E9B-0x6E793ED0 stores prm 0x30D1 (setting 396) at +14987 and the aspect code (prm 0x3081) at +14986. +15054 is a second
flag tested with it.

**EXIF (two writers, 0x6E8E4C72 and 0x6E8E9CA9; a third at 0x6E8D9A33 for the ratio pair only).** AspectRatio =
record +4456, two bytes: byte 0 = the code when +14987 is 1 or +15054 is not 0, else 1; byte 1 = the job's own aspect
(+138). AspectFrame = +4458, `{x0, y0, x1, y1}`: when byte 1 is 1 (full frame) and byte 0 is a crop code, the centred
crop from the W / H tables; else the whole image. 0x6E8E4C72 picks the full-width or the full-height formula through the
jump table **0x6E9FB090** (codes 1-9: 0x6E8E4CC8 full width, 0x6E8E4CF1 full height). 0x6E8E9CA9 uses class 0 of the
tables directly, no class list.

**RAW-full rule: V.** A RAW job runs with job aspect 1, so its sizes are row 1 (4032 x 3024) whatever the setting; the
chosen aspect survives only in AspectRatio byte 0 and AspectFrame. As on the E-P1, new rows give correct frames with no
code change: 2:1 (0, 504, 4031, 2519), 21:9 (0, 648, 4031, 2375), 65:24 (0, 768, 4031, 2255).

### 2.5 Live view, still crop, AF windows (2026-12-24, all V unless marked)

**No still crop chains.** The E-P1's hard-coded crop arithmetic (15/16, 7/8, 9/10, 20/21, 9/16, 5w/7) does not exist on
the E-P3: a scan of segment 1 for a small-constant multiply before a divide finds no aspect case, and the still jobs
take their sizes from the tables of 2.4 and from `0x6E74CB37`(aspect, &w, &h), table **0x6E93A230** (10 rows `{w, h}`, 128 x 96 grid; 10
callers). The two `mov 12417,d0` at 0x6E752A47 and 0x6E752BF5 (12421) are JPEG error codes, not prm 0x3081.

**Live view.** 0x6E89F67B maps prm 0x3081 to index = code - 1 (jump table 0x6E9E2724). Each reader loads `num, den`
from a ratio copy and picks a class: **H** (full width, height = H x 4 den / (3 num)) or **W** (full height, width =
W x 3 num / (4 den)). Index 1, 2, 7 = H; 3, 4, 5, 6, 8 = W; 0 = no cut. Every class choice:

| # | Function | Ratio copy | Class choice for index 5 and 6 (codes 6, 7) | H target |
|---|---|---|---|---|
| L1 | 0x6E89E3AB | 0x6E9E1E5C | `cmp 5` 0x6E89E49F / `beq` **0x6E89E4A1**, `cmp 6` / `beq` **0x6E89E4A5** | 0x6E89E4AD |
| L2 | 0x6E89ED18 | 0x6E9E1E5C | `beq` **0x6E89ED54**, **0x6E89ED58** | 0x6E89ED61 |
| L3 | 0x6E8A0CF6 | 0x6E9E2884 | `beq` **0x6E8A0D2C**, **0x6E8A0D30** | 0x6E8A0D38 |
| L4 | 0x6E8A0E87 | 0x6E9E2884 | `beq` **0x6E8A0EB8**, **0x6E8A0EBC** | 0x6E8A0EC4 |
| L5 | 0x6E8A0F38 | 0x6E9E2884 | `beq` **0x6E8A0F70**, **0x6E8A0F74** | 0x6E8A0F7C |
| L6 | 0x6E8A10F3 | 0x6E9E2884 | jump table **0x6E9E2988** words 5, 6 | 0x6E8A1115 |
| L7 | 0x6E8A221A | 0x6E9E29AC | jump table **0x6E9E3748** words 5, 6 | 0x6E8A2261 |
| L8 | 0x6E8A3398 | 0x6E9E376C | jump table **0x6E9E3B78** words 5, 6 | the word of index 1 |
| L9 | 0x6E8ACDA7 | 0x6E9E9030 | jump table **0x6E9E909C** words 5, 6 | 0x6E8ACDBB |
| - | 0x6E8A0335, 0x6E8ACF21 | 0x6E9E1E5C, 0x6E9E9030 | no class (0x6E8A0335 always computes a height for 640) | - |

0x6E8A0A62 also reads the window table **0x6E9E1FA0** (10-byte rows by index, `{code, w, h, x, y}` in 640 x 480: 3:2
640 x 426 at y 27, 16:9 640 x 360 at y 60, ... 3:4 360 x 480 at x 140).

**The live-view window per code (the peaking crop table)** is that arithmetic on 640 x 480: 4:3 full; 3:2 640 x 426;
16:9 640 x 360; 6:6 480 x 480; 5:4 600 x 480; 3:4 360 x 480; with the new ratio bytes **2:1 640 x 320, 21:9 640 x 274,
65:24 640 x 236**.

**AF / face windows: three copies, not two.** `{x0, x1, y0, y1}` u16, row = code: 0x6E9B9552 (320 x 240, read at
0x6E86515C), 0x6E9C8468 (320 x 240, 0x6E88D113) and **0x6E9F2800** (640 x 480, clamp function 0x6E8C3B9B at 0x6E8C3BD8).

**Other per-code tables:** `{num, den}` bytes per code at RAM 0x6034B15C (image 0x6EAF13DC; capture message 0x6E78E17E,
which also refuses codes above 9); `{w, h}` u16 per code at RAM 0x603571FC (1920 set) and 0x60357224 (640 set), images
0x6EAFD47C and 0x6EAFD4A4, read at 0x6EB6101E. 0x6E714AFA corrects four coordinates for codes 2 and 3 only; what it
serves is **I** (touch or face coordinates), so camera step C9 checks touch AF at the new aspects.

### 2.6 Playback, size lists, caps (2026-12-24, all V, `aspect_tables.py`)

| Part | E-P3 |
|---|---|
| Size sets `{w, h}` u16 x 10, entry = code | **16 sets**, RAM 0x6035705C + 40 k for k = 0..9 and 0x603571FC + 40 k for k = 0..5 (images 0x6EAFD2DC, 0x6EAFD47C); accessors 0x6EB55F8D, 0x6EB55FA3, 0x6EB55FB9, 0x6EB55FCF for the first four |
| `{code, w, h}` lists by size class, u32 rows of 12 B | directory **0x6EEFA04C** `{class, ptr}`, ends at class 128; readers 0x6EDF4728, 0x6EDF4914 |
| The same, `{u32 code, u16 w, u16 h}` rows of 8 B | directory **0x6EEA0194**; reader 0x6EC4F346 |
| Playback cap | 0x6EB55B54(code, &w, &h): one block per code 1-9; codes 6, 7, 8 are the 56 bytes **0x6EB55BEE-0x6EB55C25**; exits 0x6EB55C35 (h 1920) and 0x6EB55C3A (h in d0) |
| Readers of file tag 0x1112 | 0x6EB5309B, 0x6EB53500, 0x6EB557F0, 0x6EB57826, 0x6EB57A9C, 0x6EB58F6B, 0x6EB604DF, 0x6EB63310, 0x6EB63522, 0x6EB6447B (decode: through the size sets), 0x6EC0BB07, 0x6EC26D6B, 0x6EC656C2, 0x6EC89E10 (jump table 0x6EEADAF0: codes 5-8 share the default), 0x6ECF0ED8, 0x6ED0DC3C, 0x6ED9BE42, 0x6ED9BECA, 0x6E8643D5, 0x6E867475 |
| Preview windows of 2.3 | equal to size class 5 (640 wide), so they must follow the size tables exactly |

### 2.7 Check against what the E-P1 needed six builds to find (2026-12-24)

| E-P1 finding (`research_notes/E-P1 aspect ratios/README.md`) | E-P3 | Label |
|---|---|---|
| 65:24 froze live view: the LCD rect table `{code, w, h, x, y}` had 4 records and was read without a bound | **two** rect tables, 0x6E9E1E78 (loads 0x6E89E212, 0x6E89E4F2) and 0x6E9E1FA0 (0x6E8A0A82); both have **nine** valid records, so no code reads past the end; rows 5-8 get the new windows | V |
| 5:4 showed diagonal dotted lines with a 75-cell window; ratio (19, 15) = 76 cells cured it | the same ratio bytes (5, 4) are in all five copies and stock never offers 5:4, so 2.7 writes **(19, 15)**: 608 x 480 | V bytes, I that the E-P3 needs it (harmless if not) |
| A sixth live-view reader was missed at first | all 13 readers of the five copies listed in 2.5, each class choice read | V |
| Face-frame table of 16-byte rows | no such table with the E-P1's values; the third AF window table 0x6E9F2800 is its counterpart | V absent, I counterpart |
| AF target limits `{code, 4 x u8}` | 16 tables of ten 5-byte rows from 0x6EE8D450, 50 B apart (pointers from 0x6EAFF234). Rows 5-8 are the 4:3 limits in every table, as on the E-P1 where that worked | V, no edit |
| LCD bars per code | drawn by the GUI from the value the getter gives: 16:9 bars for 2:1 / 21:9 / 65:24, none for 5:4. The picture itself is the smaller rect of 2.5 | I: camera step C2 |

## 3. Decisions

- **BODY 1.A limitation:** the four new aspects are offered in Shooting Menu > Image Aspect. Live Control shows
  the nearest stock value (5:4 as 4:3, the wide ones as 16:9). Changing the choice there writes a stock aspect.
  The 2.7 target is all nine choices in both menus and on Fn.
- Order in the list: 4:3, 16:9, 3:2, 6:6, 3:4 (stock order), then 5:4, 2:1, 21:9, 65:24.
- The names replace the English PictBridge names of four panorama papers (texts 1052-1055). Other languages show the
  paper names there, as on the E-P1.

## 4. Build

### 4.1 Patch table

`python3 -I "research_notes/E-P3 site map/aspect_ops.py" out.json` computes and prints every op (address, block offset, expected
stock bytes, new bytes) and stops if a stock byte differs or a byte is written twice: **333 ops, 329 in block 0 and 4 in
block 1**. The groups:

| Group | Ops | Bytes |
|---|---|---|
| Live view | 27 | ratio rows 5-8 of the five copies `05 04 07 06 06 05 07 05` -> `13 0f 02 01 41 18 15 09`; rect rows 5-8 of both tables: (608 x 480 at 16, 0), (640 x 320 at 0, 80), (640 x 236 at 0, 122), (640 x 274 at 0, 103); ten `beq` displacements and four jump-table word pairs of 2.5 to the height class |
| AF windows | 3 | rows 5-8: x 8-312; y 40-200; y 61-179; y 51-189 (320 x 240); x 16-624; y 80-400; y 124-356; y 104-376 (640 x 480) |
| Still | 93 | W / H rows 6-8 = the 16:9 row's widths, heights to the nearest multiple of 8 (thumbnail: even); area %, tables A-H, AspectFrame jump words of codes 6, 7 -> 0x6E8E4CC8, table 0x6E93A230, capture pairs 0x6EAF13DC |
| Playback | 109 | rows 6-8 of the 16 size sets and of every size list with a 16:9 size (class 1 stays 1920 x 1080); cap block 0x6EB55BEE rewritten in place: 2560 x 1280 / 944 / 1096 |
| GUI windows | 55 | nine per-code switches: codes 6-8 -> copies of the 16:9 case with the new height; 5:4 cut x 10 -> 8 |
| Menu | 40 | value record 392 (9 values), page list, rows, search, limits, value -> text list, pixel-size table of nine codes |
| Getter alias | 2 | 0x6F0FDBBF `f0 f2 df a0 0c` -> `jmp` to a 57-byte stub |
| Texts | 4 | "5:4", "2:1", "21:9", "65:24" in place |

Full-size JPEGs: 5:4 3776 x 3024 (stock), 2:1 4032 x 2016, 21:9 4032 x 1728, 65:24 4032 x 1488.

### 4.2 Memory and conflicts

- New data and code: **0x6EA7E000-0x6EA7E408** (reserve to 0x6EA7E7FF), 0xFF in stock, route B of #138 s12. **Camera probe P1
  must pass first.** It is outside #147's 0x6EA6D000-0x6EA76FFF and P1's marker 0x6EA7F000; the builder must raise the
  segment-1 copy end once, shared with every route B feature. If P1 fails, the still, live-view, AF and playback groups
  still apply as they are; the menu, window and getter groups need another home (1,033 B, route C).
- No op touches a byte of v17-v110, #139, #142, #143 or #144 (their sites are art, stabiliser, Fn and `exp` printer code).
- Peaking (#140 / #141): use the windows of 2.5, published in #138 s13.
- A stored code 5-8 is outside the stock list: set a stock aspect before going back to stock firmware.

### 4.3 Recipe

The development build uses the setting-controlled stabiliser from `e-p3-v27-ibis`.
It replaces that build's two display edits with a pointer and a BODY 1.A format string
at `0x6EA7F000`. This puts the marker in the extended reset copy, above the aspect data.
The slot is ten bytes including the terminator. The extended copy and marker still need
the physical load check in the [foundation spec](issue-138-e-p3-baseline-site-map.md).

`research_notes/E-P3 site map/build_ar1.py` checks the base operations, adds the reset
copy edit and combines them with the 333 operations from `aspect_ops.py`. It refuses
overlaps even when the overlapping byte would retain its stock value. It hashes long
stock guards and runs `make.apply` and `make.verify` before writing a spec. This is an
emulator build. The archived BODY 1.10 film edits are not part of it.

### 4.4 Checks before the card

Host (done, `test_aspect.py`): stock bytes asserted; the patched image disassembled; the getter stub, the page search and the
cap block executed in a small interpreter for every code; every switch, class choice, rect and table row compared; stock
codes 1-4 and 9 unchanged. Emulator (for the E-P3 emulator gates issue, #175), on the patched image:

| # | Entry | Expect |
|---|---|---|
| E1 | boot | same report as the base build, `Usr1_3` / `:-)` |
| E2 | 0x6F0FDBAE(392, &v) with prm 0x3081 = 1-9, called from 0x6F0F19A0, 0x6F0E185E and 0x6F0C969D | true value for the first two; 5 -> 1, 6-8 -> 3 for the third |
| E3 | info setter 0x6E85E22A(392, 5 / 6 / 7 / 8), then the prm getter | accepted, prm 0x3081 = the code |
| E4 | page code 0x6F0F1988 and 0x6F0F1A64 with keys 0 / 1 through all nine positions | wraps 0 <-> 8, row text ids of 4.1, no read outside the new tables |
| E5 | 0x6E89F620 (still branch at 0x6E89F67B) then the live-view functions L1-L9 with codes 5-8 | the windows of 4.1; no 0-size rect |
| E6 | 0x6EB55B54(code, &w, &h) with 4032-wide input | 2560 x 1280 / 944 / 1096 |

The replay runs the three original E2 call sites for each code and checks the
return value in guest memory. For E3 it writes 5, 6, 7, 8 and 1 through the
info setter with frame `[d2,d3,a2],20` and reads `0x3081` after each write.
For E5, calling the actual function at `0x6E89F620` with `[d2],8` matters:
the inner branch depends on `d2` having been cleared for 4:3. The test
checks the selected index and both LCD tables. It does not run all nine
window functions individually or verify real image pixels.

The stock strip opens on White Balance. `OK DOWN DOWN` reaches Image
Aspect. RIGHT cycles `1, 3, 2, 4, 9, 1`; LEFT from 1 wraps to 9. The test
compares five stock RGB frames, including the highlighted cell and size
text. At each extra aspect the replay now visits this row and checks both
cursor tags for 392. It checks that the displayed **alias** matches the
corresponding stock frame while both setting services and the next file
retain the real crop. The earlier test only opened and closed the panel.
This is a check of the BODY 1.A limitation.

#### Nine choices in Live Control

`research_notes/E-P3 site map/strip.S` retains the native five-cell renderer.
The two key handlers at `0x6F0B35CF` and `0x6F0C0EBA` receive a local
position, already wrapped modulo five. The hook finds the absolute choice,
moves the five-row window to keep it near the centre, and returns the new
local position. The guest writes the setting and draws the size text. On
entry the lookup at `0x6F0B7357` rebuilds the window from the actual code.
The working table starts at `0x6EA7E800`, the source rows at `0x6EA7E850`
and the linked code at `0x6EA7E900`.

The first version displayed 65:24 in the bottom row and 4032×1488 above
it but showed 16:9 at the right when reopening. Only pixels in the region
`[566,626) × [256,295)` differed. A trace showed that the highlighted
column used another getter return address, `0x6F0AC558`. The corrected
version passed the true code to this caller too. Each of the nine RGB
frames then matched the same choice after closing and reopening.

Shooting has a separate item encoder at `0x6EFFBBE9` and display index
at `0x6F0468A0`. Codes 5–8 become items 7–10 and icon indices 5–8.
The three layouts share nine rows at `0x6EA7EB20`. The new bitmap
descriptors and runs occupy `[0x6EA7C800,0x6EA7D990)`, after the Fn
labels and before the aspect tables. To add directory entries 2194–2201,
the builder moves the 139 data bytes and alignment byte of bitmap 709
to block 1 offset `0x531880`, after the last descriptor (`0x531848`)
and before the next resource (`0x5319E0`). The tests compare every one
of the 2,193 original bitmap descriptors and payloads, allowing only
that one data pointer to move. They decode all eight new bitmaps.

After unpacking stock, run:

```sh
python3 -I "research_notes/E-P3 site map/test_strip.py"
build/toolchain/bin/mn10300-elf-gcc -nostdlib '-Wl,-T,research_notes/E-P3 site map/strip.ld,--oformat=binary' 'research_notes/E-P3 site map/strip.S' -o build/check-strip.bin
E085_STRIP=build/check-strip.bin build/node/bin/node --test emulator/e085/strip-abi.test.mjs
```

The isolated test exercised both handlers in both directions from each
position. It covered 138 instructions and 58 branch outcomes, and
detected 88/88 targeted mutations. The highest CRAP was 12 for the
assembly and 9 for the test. The booted replay exercises the primary
handler. The three resource and hook tests passed, with 100% statement
and branch coverage for `strip.py` and `strip_icons.py`. They detected
32/32 operation and 24/24 bitmap mutations. The highest CRAP was 14.
Touch input remains unverified.

The stock replay and the nine-choice virtual-flash replay showed why
a single 4:3 reference fails. Closing Live Control displays item 2 (4:3),
but returning through MENU in the compact layout writes item 0 and hides
the default icon. It was still hidden three seconds later. The check now
requires the exact item and RGB pixels for each route, including the blank
rectangle on that MENU path. The other eight choices must remain visible.
The replay rejected all 78 changes to cursor settings, aliases and pixels.
Each of the six jump sites was also tested with one damaged byte at a
time on both the old and new code (68/68 rejected). The five stock jump
sites independently trigger the host replay (10/10 mutations rejected).

### 4.5 Live and immediate review checks

The E-PL8 camera showed a distorted image immediately after capture even
though playback was correct. The following checks run the three E-P3
review routines separately from live view and file dimensions. After
unpacking both bodies' stock blocks, run:

```sh
build/node/bin/node --test --test-reporter=tap --test-name-pattern='^E(085|108): (both review|the two review|stock passes)' emulator/check_pen.test.mjs
```

The original 2.7 candidate at `38cae74` returned these sizes on a
640×480 display. The primary and secondary scalers agreed.

| Aspect | Live window | Immediate review | Large JPEG |
|---|---|---|---|
| 5:4 | 608×480 | 600×480 | 3776×3024 |
| 2:1 | 640×320 | 640×320 | 4032×2016 |
| XPN | 640×236 | 640×240 | 4032×1488 |
| 21:9 | 640×274 | 640×272 | 4032×1728 |

5:4 uses a deliberate cell alignment in live view. Its native review
case scales 640×512 to 600×480. The XPN and 21:9 review stubs inherited
the multiples-of-eight rule from the JPEG tables. At width 640 the
large files instead imply heights of 236.19 and 274.29 pixels.

Four named tests passed without skips. Restoring one stock review
branch at a time failed all six E-P3 controls. Damaging a live width,
height or origin failed on the appropriate path. The live fixture caught
64/64 targeted mutations and review caught 44/44. Maximum CRAP was 7.
These fixtures exercise guest calculations, not the physical panel.

**Combined correction.** The [2.7 builder](issue-201-e-p3-min-shutter.md#builds-reproduce-and-rebuild)
sets XPN to 236 and 21:9 to 274 in the primary, secondary and
multi-exposure review routines. Event 5025 enters the multi-exposure
path at `0x6EC65200`; it uses the dispatch table at `0x6EEA6934`
instead of the ordinary tables at `0x6EEA695C` and `0x6EEA6984`.
Compared with `38cae74` only MAIN offsets `0x47CCA4`, `0x47CCB0`,
`0x47CCC8`, `0x47CCD4`, `0x47CCEC` and `0x47CCF8` changed. The JPEG
tables and earlier build specs retain their original values.

The 4:3 fixture gives both ordinary scalers the same input to isolate
each calculation. A real shutter replay instead reports a 3:2 LCD
on a 640×480 grid. The secondary scaler takes the first result as
input. The caller clears the low bits of the **first** rectangle
before handing it to DISPLAY. On `38cae74` the observed XPN heights
were 270, 135 and 270 respectively; 21:9 gave 306, 173 and 306.
`checkLcdReview` observes the two setting reads, both rectangles,
the DISPLAY argument and entry to review without stopping the guest.
The lab does not encode or inspect the captured image pixels.

The corrected decoded MAIN passed all three paths at 480 and 436
lines, including default IDs and mode and flag overrides. Each of
nine restored stock branches and six reintroduced rounded heights
failed its own check. E-P5 stock also passed both display heights
and the optional mode read. Four named E-P3 and two E-P5 tests
passed without skips. The review fixture caught 109/109 targeted
mutations. The separate LCD observation test caught 85/85. Maximum
CRAP for the two review helpers was 6.

The packed image at `02299b6` passed the nine-shot replay without
skips. For XPN the primary, secondary and DISPLAY heights were 265,
130 and 264. For 21:9 they were 308, 175 and 308. Each shot also
completed both pause/resume pairs, saved the expected dimensions and
reopened Image Aspect on the first MENU sequence. Multi-exposure
coverage is from the isolated scaler, not this shutter replay.

### Super Control Panel

The combined build at `02299b6` used the stock aspect aliases for the
grid. Four grid callers now get the true code: return PCs `0x6F098CA8`,
`0x6F0993CD`, `0x6F099A9E` and `0x6F09A02C`. Field 2 of the native lookup
selects the bitmap in the last halfword of each source row. The panel
recolours opaque pixels, so reusing the shooting bitmaps gave solid boxes.
IDs 2202–2205 use transparent digits. The original eight added bitmaps
retain their IDs and bytes. The complete block is 6,016 bytes and ends
at `0x6EA7DF80`, before the first display stub at `0x6EA7E000`.

On the [packed replacement](issue-201-e-p3-min-shutter.md#builds-reproduce-and-rebuild)
the Fn replay checked the highlighted grid tile after each change, then
opened Aspect with OK and compared all nine choice rows and dimensions.
RIGHT wrapped to 4:3 and LEFT to XPN. Reopening the grid, moving off
XPN and back, and opening it again preserved the selection and pixels.
The four grid callers also ran in isolation. This covers key selection,
not direct adjustment with a physical control wheel.

### 4.6 Camera plan (after P1)

Set 4:3 before flashing. C1: Image Aspect lists nine values, wraps both ways, the row shows the chosen name. C2: live view per
new aspect moves, is centred and has the right shape in every INFO mode; note what the area between the picture and
the 16:9 bars looks like. C3: 5:4 shows no dotted lines. C4: JPEG L at each new aspect has the size of 4.1, the framing
matches live view, record view ends. C5: the M and S sizes in use; RAW+JPEG: the ORF is 4032 x 3024 with the frame of 2.4.
C6: playback, zoom, index, RAW edit and resize of each new file. C7: Live Control opens at each new aspect; leaving it
**without** touching the aspect must keep the aspect. Verify the selected cell, highlighted column, size and shooting
icon after both wraps. C8: power cycle keeps the value. C9: AF point movement, touch AF and face frames stay on the
subject at each new aspect. C10: movie and the five stock aspects as before.

## 5. Aspect on Fn (#66), on top of #144

The [Fn experiment](issue-144-e-p3-fn-film-looks.md) reads the actual
setting and follows the list at `0x6EA170A0`. Writing the next entry
with the info setter passed immediate readback but lost the selection on
a dial change. The GUI setter `0x6F0FDBC4` kept it across P, A, S and M.

The GUI setter alone does not repaint the shooting icon. In the paired
virtual-flash runs, after the setting moved from 16:9 to 3:2 and 6:6,
the pixels still showed 16:9. The Live Control handlers call `0x6F000AF7`
to reload display record 44, update the aspect item and post the 32-byte
record back. Calling this with argument 0 after the setter updated all
nine choices. Doing so in histogram and image-only modes also made an
unwanted icon appear. BODY 1.W calls it only in shooting state 2/3.
The action still changes the crop in 2/4 and 2/9. Its pairing bytes now
start at `0x6EA6CB5D`. The two isolated Fn replays passed, with 112
instructions and 44 branch outcomes covered in the new binary, 70/70
mutations detected and maximum CRAP 23 (18 for the test).

## 6. Builds: reproduce and rebuild

| Build | Spec | sha256 | State |
|---|---|---|---|
| `e-p3-v27-ar1` | `builds/e-p3-v27-ar1.json` | not pinned | built, emulator only |
| `e-p3-v27-ar2`, BODY 1.W | `builds/e-p3-v27-ar2.json` | not pinned | built, emulator staging passed |
| [First grouped trial, BODY 1.V](issue-203-e-p3-vignette.md#builds-reproduce-and-rebuild) | `builds/e-p3-v27-vignette.json` | `56f4469a0234eeba4a80836ffc49fd7c3278687787569c40f8e4a16ae9c3e2af` | on camera, not pinned; aspect behaviour passed, font mismatch |
| BODY 1.V lettering revision | `builds/e-p3-v27-vignette-font.json` | `7673c1b96e14b9e9e4fb39cf9d1bd28a66470aa6a6efa0ae4dc777cc875090f0` | pinned, camera passed: all four added crops and LCD lettering |
| Super Control Panel and wide review, BODY 2.7 | `builds/e-p3-v27.json` | `15818364612284a2136d85222a24190acfde8838e0779fabbe89f1c5042c2790` | built, emulator only; [hash and rebuild commands](issue-201-e-p3-min-shutter.md#builds-reproduce-and-rebuild) |

### BODY 1.V camera report

On 28 December the owner reported good startup and aspect behaviour.
The photo shows 5:4 selected, 3776×3024, IS OFF and LF + RAW. Both the
highlighted badge on the right and the choices along the bottom use
blocky 5×7 digits for the added ratios. Compare them with the adjacent
6:6 and 3:4. The displayed dimensions do not verify a saved file.

`research_notes/E-P3 site map/aspect_badges.py` reads the 50×38 and
64×48 stock bitmaps separately. It retains the frames, colons, shadows,
palette and native digits. There is no 5 in the five stock ratios, so
it gives the 3 a flat top and left stem. Only 65:24 needs narrower
digits. The four SCP masks retain the stock edge colours and transparent
digit centres. The twelve bitmaps occupy `[0x6EA6E000, 0x6EA70308)`,
after the overlay and before the menu. `install(resources, ops)` replaces
only the combined image's bitmap data and directory. The original 1.V and
the pinned 2.7 baseline predate the correction.

### BODY 1.V lettering revision

The owner requested a separate 1.V trial. The BODY line stays **1.V**.
Only operations 392 and 395 change: the eight normal and highlighted
bitmaps at `[0x6EA6E000, 0x6EA6FB88)` and their 32-byte directory at
block 1 offset `0x251D4`. The original 1.V has no extra SCP masks.
The other 505 operations, including crop geometry, the IS edits and
all executable code, match the original. The shooting and Live Control
tests select their RGB references by the packed bitmap digest.
An independent comparison started with the original 1.V updater,
restored the 4,496-byte old image area to `FF`, inserted 7,048 bytes
at MAIN offset `0x46CBE0`, replaced the 32 directory bytes and adjusted
the two checksums. The result matched the new firmware hash exactly.

To regenerate the spec, use stock E085 1.6 and the original
`builds/e-p3-v27-vignette.json` (SHA-256
`a6db143ee878530f51d3535f9f4977a855751930ae4d7d63ad8cc069566463df`).
The builder verifies both hashes, the language block, the old icon
operations, free space, overlaps, the repack and the output pin. The
new JSON hashes to
`10051290bc6bb627440b6d48a677f286e092a12420231a608b15f097d90cc861`.
The tests also need the unpacked stock blocks and the combined spec.

```sh
python3 -I tools/fetch.py e-p3
python3 -I "research_notes/E-P3 site map/build_vignette_font.py" builds/e-p3-v27-vignette-font.json
python3 -I "research_notes/E-P3 site map/test_aspect_badges.py"
```

To reproduce the firmware from the spec with the local Node runtime
and om-emu submodule:

```sh
python3 -I tools/fetch.py e-p3
python3 -I tools/make.py builds/e-p3-v27-vignette-font.json
```

The diagnostic replay selected all nine choices and wrapped to 4:3.
Reopening each choice reproduced the entire Live Control frame.
The two 1.V builds gave [identical boot reports](issue-175-e-p3-emulator-parity.md)
apart from host elapsed time. With the original installed in the emulator,
the 1.V updater wrote all four blocks of the lettering revision exactly.
The final build passed seven named replays, 10/10 boot and updater
checks and 77/77 live checks. The uncached readback from the card
matched the pinned file and all 34 photo hashes matched before and
after copying. See the [camera checks](../releases/e-p3-v2.7-test.md#grouped-camera-trials).

On 29 December the owner reported stable operation and available crops.
The card contained the pinned updater, the original 34 files with unchanged
hashes and eight new E-P3 pairs. The owner confirmed that the corrected
crop digits on the LCD match the original Olympus font. The separate
Super Control Panel masks still need checking in the controls trial.

| Frame | Mode | Aspect | JPEG pixels | ORF crop origin |
|---|---|---|---|---|
| 0900 | LEICA M | 65:24 | 4032×1488 | 0,768 |
| 0901 | Natural | 4:3 | 4032×3024 | 0,0 |
| 0902 | LEICA M | 5:4 | 3776×3024 | 128,0 |
| 0903 | PRO-MIST | 2:1 | 4032×2016 | 0,504 |
| 0904 | ORANGE & TEAL | 21:9 | 4032×1728 | 0,648 |
| 0905 | EVERYTHING | 65:24 | 4032×1488 | 0,768 |
| 0906 | TRI-X 400 | 5:4 | 3776×3024 | 128,0 |
| 0907 | CINE 800 | 2:1 | 4032×2016 | 0,504 |

Pillow decoded each JPEG. Its frame header and EXIF dimensions agreed.
LibRaw decoded each 4080×3040 sensor strip, including the last rows.
Each strip ended at EOF. MakerNote `0x1112` held `[code,code]` for JPEG
and `[code,1]` for ORF. The inclusive rectangle in `0x1113` covered the
JPEG and matched its size centred in the ORF's 4032×3024 active area.

### BODY 1.A

The 27 December build and local card copy both hashed to
`40e8ba461b34304ffc9b5f6ff331a29401b04f20af997d72373bce61ebecdf62`.
Regeneration reproduced all 343 operations byte for byte. They change
2,034 bytes in MAIN and 63 in the resource block (2,105 file bytes).
The two named aspect tests, the committed IS test, 10/10 boot and updater
checks and 77/77 live checks passed on the private build. The guest wrote
nine files in one session, in order 7, 8, 6, 5, 9, 4, 2, 3, 1. The checks
read their EXIF dimensions. The emulator does not encode the JPEG scans.
The two MakerNote routines ran separately on full-frame records.
This version still has the stock aliases in section 4.4. All builds using
the extended reset copy need the physical load check.

From the repository root with the om-emu submodule and `build/node/bin/node`:

```sh
python3 -I tools/fetch.py e-p3
python3 -I tools/make.py builds/e-p3-v27-ar1.json
```

To regenerate the spec after fetching stock, use the MN10300 objdump in
`build/toolchain/bin` and the reviewed `builds/e-p3-v27-ibis.json`:

```sh
python3 -I tools/oe.py unpack firmware/OLY_E_085_1600_0000_0000.BIN
python3 -I "research_notes/E-P3 site map/build_ar1.py" build/rebuild-ar1.json
cmp build/rebuild-ar1.json builds/e-p3-v27-ar1.json
python3 -I "research_notes/E-P3 site map/test_ar1.py"
```

The builder checks the hashes of the stock file, decoded MAIN and text
blocks before deriving any rows. Section 4.3 describes the other guards.
Changes to setting 392's record or either wrap limit trigger the two
candidate replays in `emulator/check_e085.py`. They read the updater's
private image without the research operations override. The session
checks all nine English strings through the image's own text pointers.
Distinct rendered pages alone cannot detect a swapped or misspelt label.
The replay also selects English in Setup, verifies language 1012 = 1 and
matches all nine inspected RGB frames going down, going up and reopening
the page after each exposure. The five stock Live Control frames matched
in Japanese and English. With reads of decoded `b0.bin` and `b1.bin`
blocked, the MakerNote, stock strip and candidate session tests passed
3/3. The maximum CRAP for the 14 session functions checked was 21.26.

Node 26 reports two successful **files** even when the name filter matches
neither test. The gate therefore requires the exact successful test names
as well as the pass count, for both aspect and stabiliser replays. Running
with a deliberately unmatched filter reproduced `# pass 2` and the gate
rejected it. Eight host tests passed, including skipped, duplicated and
absent tests. They detected 17/17 targeted gate mutations. Maximum CRAP
was 5 for the new functions and 22 for the whole updater checker.

The four builder tests detected 27/27 targeted mutations. Maximum CRAP
was 6 for the builder, with 97% statement and branch coverage combined.
The 21 aspect research tests passed. Across the 71 supporting functions
the highest score was 30 for the unused `e3map.call_sites` scanner and
12 in `aspect_ops.py`. The guest checks rejected 45/45 changes to English
strings and pointers, 45/45 changes to the getter, setter, live index,
cursor tags and strip pixels, and 13/13 changes to MakerNote dimensions
and branch targets. None of these targeted mutations survived.

### BODY 1.W

The 416 operations regenerated byte for byte. The spec SHA-256 is
`9669e63b17cced2b0fd6554239141437b07cac2c3ae9a1c3fd72c2987097c511`.
The local firmware SHA-256 is
`4752b7ac5849d58337fff949417a483f7dffe858bf5ce8962abff37da469a38a`.
The first staging run passed Fn and both MakerNote writers, then stopped
on the third return to Image Aspect. All three files had the expected
dimensions, but the screen was `2/3` instead of `3/4`.

The passive replay localised the failure to the first key after shot three:
MENU left `[GUI group, state, saved aspect]` at `[2, 3, 6]` rather than
`[3, 2, 6]`. It reads the active parameter bank directly after each key
and reuses the post-shot image for the icon comparison. Extra readbacks
run the guest and changed the result, so a pass with them is insufficient.

Both switch edges reached `0x6EB94356` as `0x02000089` and `0x02010089`.
The GUI translated the press from `0x3F` to `0x1B` through `0x6F110DE0`.
At `0x6EFCD610` the shooting object has its own state at +76. After shots
one and two it was `0x5100`: the 48 entries at `0x6F109EB8` include
`0x1B → 0x6EFC981F`. After shot three it was `0x5101`. The 42 entries
at `0x6F10A1B8` omit MENU. Event `0x7A` (`CBK_START_SHOOTING_PICTURE`)
enters that state; `0x7B` (`CBK_END_SHOOTING_PICTURE`) goes to
`0x6EFCAC4D`. The screen bytes alone do not prove the camera accepts
keys. The selected 2:1 aspect and its EXIF dimensions were correct.

The failure occurred before MENU was pressed. On shot three,
TAKE_MAIN reached idle and replied to command 7, but TAKE_FUNC never
replied to command `0x1C` (resume, event `0xF0450000`) or to the following
`0x1B` (pause for review). Display ticks and both mechanism callbacks
continued. The shooting dispatcher stayed locked through the end of
the 7.85-second shutter replay and three extra seconds of observation.

The trace followed `0x1C` through `0x6E786ADB` (queue 114, command
`0x38`) and `0x6E789B66` (MOV_TASK, command 1). On both shots two
and three MOV received command 1 and woke for the next frame.
On shot two `0x6E8A8190` returned zero and MOV ran the start handler
at `0x6E89B2F4`. On shot three the same getter returned `0x8000`.
The branch at `0x6E89ADAE` skipped the handler. The response word at
`0x6057635E` still held the previous frame's invalid bit although
`0x60576C78` was zero. The [frame model](issue-180-e-p3-interactive-emulator.md#what-runs)
now supplies a fresh validity bit before the guest receives each frame.

The capture check now observes the existing request and reply hooks.
Before sending MENU it requires two pause/resume pairs, each with a
distinct event ID and one successful reply, in order. It follows the
controller at `0x6067CB98` to the shooting object at +60, checks the
vtable and requires `0x5100`. Heap addresses vary between boots.

With the corrected frame model, the packed image passed all nine
captures, including both restarts per capture, the shooting icons and
reopening Image Aspect on the first MENU press. Both menu wraps, the
Live Control strip, the MakerNote writers, the Fn replay, committed IS,
10/10 boot and updater checks and 77/77 live checks passed. The staged
card copy matched the local firmware SHA-256 above. The replay used
the original shutter timing without extra guest reads or key retries.
The 75 targeted frame, review, parameter, icon and transition mutations
all failed their tests. Maximum CRAP was 16.73 for the affected functions.

The separate Fn replay checked the item number and pixels for every
choice, including hidden icons in both INFO modes. Reversing the two
assignments kept Muted and 5:4 through a flash-only boot. The next
file had 3776×3024 in EXIF. The replay rejected 41/41 changes to display
items, pixels and layout expectations.

All three builder tests and eleven host tests passed. They rejected
21/21 builder, 3/3 compiler switch and 32/32 targeted host mutations.
The host now checks the getter jump too. The BODY marker independently
requires the promised replays if a whole group of edits goes missing.
The maximum CRAP was 3 in the combined builder and 14 in the host gate.

From the repository root with the om-emu submodule and `build/node/bin/node`:

```sh
python3 -I tools/fetch.py e-p3
python3 -I tools/make.py builds/e-p3-v27-ar2.json
```

Regenerate with `build/toolchain/bin/mn10300-elf-gcc` and the reviewed
`builds/e-p3-v27-fn1.json`. The builder checks the stock and base hashes,
links both the strip and the Fn handler with its refresh option, checks
both binary hashes, checks for overlapping ranges including stock copies,
and verifies the repacked image before writing the spec.

```sh
python3 -I "research_notes/E-P3 site map/build_ar2.py" build/rebuild-ar2.json
cmp build/rebuild-ar2.json builds/e-p3-v27-ar2.json
python3 -I "research_notes/E-P3 site map/test_ar2.py"
```
