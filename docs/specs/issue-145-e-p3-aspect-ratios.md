# #145 [E-P3][2.7] Aspect ratios 5:4, 21:9 and XPAN (+ 2:1, aspect on Fn, the crop table for peaking): spec (research, 2026-12-23; IN PROGRESS, not ready)

Issue: https://github.com/Ilia/pen-ep-mods/issues/145. Body: E-P3, E085 fw 1.6, block 0 base 0x6E601420.
Foundation: `docs/specs/issue-138-e-p3-baseline-site-map.md` (s3.7, s12, s14). Labels **V** / **I** / **U**.
Evidence script: `research_notes/E-P3 site map/aspect_scan.py`, `menu_scan.py`.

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
| Rules of 392 | `{value, value}` maps 0x6EA2EDE4 and 0x6EA2F11C, entries `{1,1} {3,1} {2,1} {4,1} {9,1}`: rules that force 4:3. A value missing from a map is not selectable while the rule applies (EPM2Mod), so the new codes need entries there too |
| Image Aspect page | class at 0x6F1E3CD8, code 0x6F0F18F9-0x6F0F1B40. List u32 x 5 at **0x6F1E3C7C** (loads 0x6F0F19EF, 0x6F0F1A0C, 0x6F0F1A3F, 0x6F0F1ADE); rows of 18 B at RAM **0x60353938** (image 0x6EAF9BB8) `{text id, W H of 4:3, W H of L, M, S}` (loads 0x6F0F19E4, 0x6F0F1AD3); last index `cmp 4` at 0x6F0F1AB1 and `mov 4` at 0x6F0F1AC9; code -> index compare chain 0x6F0F19A7-0x6F0F19DF, any other code gives index 0; the choice is written with 0x6F0FDBC4(392, code) at 0x6F0F1A4B |
| Pixel sizes shown in the menus | 0x6F0C175A and 0x6F0C1879: five codes u16 at **0x6F1D07DC**, then 8 size classes of 22 B at 0x6F1D07E6 `{class, 5 x W, 5 x H}` (`cmp 5`, `add 12`, `add 22`, `cmp 8`) |
| Text beside the row | value -> text list 0x6F1E62F0 (8-byte entries, end -15), directory word 0x6EAF9F4C, reader 0x6F0FDCAD (directory RAM 0x60353CB8) |
| Preview window per code | segment-2 switches 0x6EC1BCA5, 0x6EC1BEAC, 0x6EC1C250, 0x6EC605D0, 0x6EC65210, 0x6EC652C8, 0x6EC653A7, 0x6EC8082D: W x H = 4:3 640x480, 3:2 624x416, 16:9 640x360, 6:6 480x480, **5:4 640x512**, 7:6 560x480, 6:5 576x480, 7:5 672x480, 3:4 384x512. Segment-1 switch 0x6E8679BC: the cut in a 320x240 grid, 3:2 y 14, 16:9 y 30, 6:6 x 40, 5:4 x 10, 7:6 x 20, 6:5 x 16, 7:5 y 7, 3:4 x 70 |
| Live Control, SCP, live-view icons and frames | about 60 segment-3 sites read 392 through **one getter, 0x6F0FDBAE** (1,658 callers in all) and compare with exactly 1, 2, 3, 4, 9; five parallel per-value handlers in Live Control (0x6F0B35FA, 0x6F0B3686, 0x6F0B3712, 0x6F0B379E, 0x6F0B382A) and again at 0x6F0C0EE7-0x6F0C112F. A code outside the five draws nothing there |

**Design for the GUI (replaces editing each site): alias in the getter.** A hook in 0x6F0FDBAE: for id 392 and a value
5-8, return the nearest stock code (5 -> 1, 6 / 7 / 8 -> 3) to every caller except the Image Aspect page (return address
0x6F0F19A7) and the value-text path. The stock frames and icons are then those of 4:3 or 16:9, the image itself is cut by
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

**State (2026-12-24): not ready.** Remaining static reads, none needing a camera: (1) tie the value list 0x6F1E3C7C
to the Image Aspect row / Live Control strip / SCP and grow it to 1, 3, 2, 4, 5, 6, 8, 9 (and its count); (2) the case
contents of the GUI switches for 6, 8, 9 (the icon and text each draws; texts for 5:4 / 2:1 / 21:9 / XPAN); (3) the
LV windows the class chains give per code (the peaking crop table of #138 s13 already gives the AF-area windows);
(4) the JPEG crop branches, size-directory reader, preview / playback caps and the EXIF AspectFrame writer (the
E-P1's are per-code compare chains near the still-context copy of the code: search the readers of the record byte
+14986 written at 0x6E793ECE); (5) the RAW-full rule (I as the E-P1: the ORF keeps the sensor). Then the patch table
(ratio-table rows 6, 8, 9 in the copies the chains use, size-table rows per class, AF rows, value list, texts) can be
written byte for byte. Aspect on Fn (#66) rides on #144: a second option of the F1 hook (a long Fn press steps
setting 392 through the offered list with the info setter 0x6E85E22A), specified once F1 has run; it does not hold
the rest back.

So the E-P3 is the E-P1's aspect design one generation later (same codes, same 5:4 row, same ratio table): the
E-P1's plan transfers (code 5 for 5:4; codes 6, 8, 9 re-pointed to 2:1, 21:9 and 65:24 as in `e-p1-v26-ar7b`), and
each E-P1 site class has to be found again on the E-P3 from the reader lists above.

## 3. What remains (the census), in the E-P1 stage order

1. Stage 1 (menu + LV): the menu's value list (follow the Shooting Menu row's list id and the GUI readers of 392);
   the Live Control strip; which ratio-table copy each LV reader uses (5 copies: decide which to edit; the E-P1 edited
   one table + LV class chains); the AF/face-frame area table (E-P1 0x6F5AD33C `{x0,x1,y0,y1}` x 9: search the E-P3
   for a 9-row table with the E-P1's 4:3 row values).
2. Stage 2 (JPEG/RAW): the size tables for every JPEG size (E-P1 8 sizes: 4032/3200/2560/1536/1280/1024/640/160
   rows), the per-code crop branches (E-P1 0x6F5567xx class: `5 = x 15/16, 6 = 7/8, 7 = 9/10, 8 = h 20/21, 9 = w 9/16`),
   the playback caps, the EXIF AspectFrame writer, the RAW-full rule.
3. Fn (#66): rides on #144's Fn mechanism (same GATE idea: a second Fn value that steps 392 with the stock stepper).
4. The crop table for peaking: once stage 1 knows the LV window per code, publish it in #138 s13 for the live-view agent.
Each step is static work of the kind done for #139/#143 (readers -> twin to the E-P1 site -> V); the camera then
iterates as the E-P1 did (ar1-ar7). This issue stays In progress (no card move).
