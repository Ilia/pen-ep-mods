# E-P1 Fn FUNCTION = PICTURE MODE: icon in the picker and in the menu row, help text in the picker (owner photos 2026-12-07), design on top of rc3

Static design for `builds/e-p1-v25-rc3.json` (fw 1.4). Nothing built into `builds/`, flashed or committed. **V** = read from bytes/disassembly, **I** = inferred, **U** = unknown (camera).
Builder and checks (scratch, copy of the builder in `fn-picker-icon/`): `$SCRATCH/fne/` with `$SCRATCH` = `/private/tmp/claude-501/-Users-ilia-Source-shuttertime-marketing/5869423d-1ecb-4f20-98bf-3f8149e0a18a/scratchpad`:
`build.py` (writes `ops_icons.json`, 14 ops, only the new ones), `check.py`, `asm/keyfn.s`. `ops_icons.json` appended to rc3's 176 ops passes `make.apply` (every `expect`/`expect_sha256` is the stock bytes, no byte touched twice) and
`make.verify` (no failures): 294 bytes change on top of rc3 (248 in block 0, 46 in block 1), nothing in blocks 2/3; patched file sha256 (rc3 + icons, ICON 1348) `d4e38fb6ac45504053b375c0e90d0095f1f6ae156117fd4e1219e7816fe1264a`; rc5 (`fnd/ops_rc5.json`, 179 ops) + icons = 193 ops, `ops_rc6_merged.json`, verify clean, sha256 `728ac7df806de462b019469fd8dda45ba529f8f03a5291994fb3679560cffca5`.

## Why the row icon is greyed (V from code)

rc3 draws the Fn FUNCTION value through the op-52 list of setting 71 (table entry 22 at 0x6F460FC0, list copy 0x6F330F78) with the record `{1,174,366}`. Element 366 is the *stock* NATURAL icon of the Picture Mode row of the shooting menu:
`{8,45, x220,y16, GUI 966, 0xFF00, item 174, 1}`. Every stock Fn value icon is the same record with **item 71** (`342` = FACE DETECT: `{8,45,220,16,1095,0xFF00,71,1}`).
The colour of such a record is chosen by 0x6F3660BC (sub-op 45): `0x6F392380(item)` looks the item up in the screen's p3 list (0x60240FF8) and, **for an item that is not in the list, returns 1 = greyed**; if it is in the list the icon is highlighted only when the item equals the item of the cursor row (`0x6F391BAF`), else it gets the "unselected" colour.
The Custom Menu has item 71 in its list and not 174, so the 174 icon is drawn in the grey colour (0x6023F5A8..AB), the faint "2" in the photo (the 2 is NATURAL's icon, Picture Mode 2). Fix: an icon element bound to item 71.

## What the picker is made of (V)

Screen = element 1539 (rc3 note `README.md` Q1): `{21,968}` background and three `{8,88, 0,0, kind 2, item 71, n, list}` records, lists of u16 pairs `{value, element}`:
A icon at (58,71), n 10 (0x6F429A0C); B name at (178,71), n 15 (0x6F429A34, rc3: copy with 174 -> 594); C help text at (44,108), n 15 (0x6F429A70).
Stock FACE DETECT (362): A -> 1574 `{3, GUI 1095, 58,71}`, B -> 1554 `{3, GUI 551 "Fn FACE DETECT", 178,71}`, C -> 1567 `{2, GUI 30, 44,108}` = text 30 "Change to the {447} on,|{444}, {451}, and|SHADOW ADJ :AUTO" (the three inline icons are text escapes).
Every stock value uses the same GUI image for the picker icon (A, 58,71) and for the menu-row value icon (op-52 element, 220,16), e.g. 121: 1090 both, 362: 1095 both. So one icon id serves both places.
rc3 only added 174 to B (name), so the 11th value has a name and nothing else (the photo).

## Icon: GUI 1348 = ART 1 (owner's choice, 2026-12-07; first version used 966 = NATURAL's Picture Mode icon)

GUI ids are text indices for g < 31 (text g) and 87..729 (text g-56); 31..86 and >= 730 are images (0x6F52BEEA). The ART slot icons are the six consecutive images **1348-1353**, `{mode code -> GUI}`: **70 (ART 1 = POP ART) -> 1348**, 69 (ART 2) -> 1349, 71 -> 1350, 72 -> 1351, 74 -> 1352, 73 -> 1353
(`E-P1 art filters in PASM/live-control.md`; LC column/strip cell lists 7..12 -> 1348..1353; the first six `{2,13,GUI,...}` records after the iAUTO/SCN ones in the mode-dial table at 0x6F3E9920 carry the same ids: 1348 (ART 1), 1349, 1350, 1351, 1352, 1353).
Other users of 1348 (V): elements 3600 (`{3,1348,0,0}`, an ART 1 cell), the mode-dial table record at 0x6F3E999C, LC lists at 0x6F40DCCA / 0x6F447C5E (ART icon order 1348-1353), elements at 0x6F417788/0x6F417AAC (`{8,..,1348,0x99..}` ART-1 row pairs) and 0x6F40714A.
It is used as the 1348 image only for ART 1; no other id exists for ART 1 (the only other ART-looking ids seen in that table are 1345-1347, the modes before, and 1795/1796, another mode).
**Size: not determinable from bytes.** Images are drawn by id through the graphics command queue (0x6F52DE5E) with only x, y and colours; no width/height is stored in block 0 (block 3 is not an icon bank). Evidence by use only: 1348 is drawn as an ordinary `{3,GUI,x,y}` / `{8,45,..}` icon in the same element format and 0xFF00 colour class as the stock Fn value icons (GUI 957-971, 1090, 1095, 1163, 1471, at (220,16) / (58,71)), and there is a single ART 1 id, so no alternative size to choose. U: whether its pixel size equals the Fn icons (the LC column cell draws it at (19,14)).
Previous choice 966 (NATURAL) and the other Picture Mode ids 972, 962, 960, 968, 952 stay as options. `ICON` in `build.py` is the only place to change (two u16 in the output: element 596 at 0x6F334102 and element 711 at 0x6F3F5170).

## Help text: text 350 rewritten in place (V mechanism, I that it is free)

* New GUI ids are not possible: GUI 0..30 and 87..729 cover all 674 text-table entries (0x21F914, 16 B each, block 1); 674 and up would be images. A new text therefore means re-using an entry.
* Every one of the 53 help-text entries (kind `(23,46,17)`: 0-30, 64-66, 349-367) is referenced by an element record (type 2/3 GUI) except **350 (GUI 406)**, a byte-identical duplicate of 349 ("Point the camera at|a sheet of white|paper.", used by elements 1337 and 1338)
  in all 34 languages. No `mov 406` in code loads it as a GUI id (all eleven are setting-406 reads for 0x6F34CA1E/0x6F394645). I: unused on the E-P1 (the second slot of a four-slot one-touch WB of other bodies).
* Its record (block 1 0x21DBE8, runs `{n, 1}` + UTF-16, a `\r` ends a line, `00 00` ends the record, records are packed back to back: 350 -> 351 is exactly 100 B) is 100 B, so the new text is written **in place**, as rc3 does for the look names and PEAKING/W:WHITE (camera-tested mechanism, no pointer change,
  no new data): `Fn opens PICTURE MODE:` / `pick mode or film look` (22 + 22 chars, ASCII). That is the owner's wording shortened to fit 100 B (the 3-run form allows 41 visible characters, the 2-run form 44 + one line break). Stock lines are up to 25 characters (e.g. "Each arrow pad button can").
* Alternative with the full sentence (not done, U): a longer string in block-0 free space and the table pointer (block 1 0x220EF4, `08d5e8af`) set to it; the existing pointers are all uncached aliases (0xAFE8....), the SD loader's name buffers 0xAF1B42D8; whether a block-0 data string works through either alias is not proven by any shipped build.
* Other languages: the same entry 350 in the 33 other language tables keeps its own "point the camera at white paper" text, so with a non-English UI the Fn value shows that line. Not touched (the records are shorter than 100 B in most languages; an op per language is possible).

## New elements

Free element ids: **595 and 596**. They were the two value elements of setting 265 (`{8,45,220,16,GUI 156/154 (OFF/ON),0xFF00,265,1}`), reachable only through the op-52 list of setting 265 (0x6F4604D0), which is drawn only by the current-value element 594 of the dormant row 592 (265)
and rc3 already replaced 594 with the Fn name element. Pointers to 595/596: the element-table slot and the two list records only (scan of block 0). (Other empty-looking ids, 369-384, 3884-3934, 4005, 4014, have references or are listed as used in `option-b.md`.)
Element data (all in free block-0 space, 0xFF in stock and rc3, no pointer or code reference anywhere between 0x6F334098 and the runtime variables at 0xAF33C800, BSS clears 0x6F342000-0x6F346660):

| Address | Size | Content |
|---|---|---|
| 0x6F334100 | 48 | element 596: `{3, 1348, 58, 71, ...}` (bytes of 1574 with the GUI changed) + end record |
| 0x6F334130 | 48 | element 595: `{3, 406, 44, 108, ...}` (bytes of 1561 with the GUI changed) + end record |
| 0x6F334160 | 44 | list A: stock 10 entries + `{174, 596}` |
| 0x6F334190 | 64 | list C: stock 15 entries + `{174, 595}` |
| 0x6F3341D0 | 33 | key function for setting 71 (below) |

Pointer edits (all bytes stock-asserted, none touched by rc3): element 1539 list A count 0x6F429AD0 10 -> 11 and pointer 0x6F429AD8; list C count 0x6F429B00 15 -> 16 and pointer 0x6F429B08; slots 595 (0x6F45B358) and 596 (0x6F45B35C).

## Menu row: key function + element 711 (V mechanism, U on the camera)

The row value cannot just point at a new element: rc3's list copy (0x6F330F78) and the table entry fields +4/+8 are rc3 bytes, and the `{1,174,366}` record cannot be re-written in a list of ops on top of rc3. What is left free is the **key function** (entry +12, 0x6F460FCC, stock 0x6F36331E "return 65535 = read the setting"):
the op-52 handler 0x6F3633C4 calls it as `calls (entry+12)` (a0 = record), uses a returned value other than 65535/65534 directly as the list key, and 65535 means the default key = value of setting 71. New key function (33 B, frame as the stock key function 0x6F363327): read setting 71 with the raw getter 0x6F34CA1E, return **35 if it is 174, else 65535**.
Key 35 is a stock record `{1,35,711}` of that list (35 is not a selectable Fn value on the E-P1: selectable are 362 162 121 2123 129 33 2097 178 418 2000), and element 711 is blank (`{8,45,220,16,730,0xFF00,71,1}`, item 71, referenced only by that list record).
Its GUI 730 (blank) is overwritten in place with 1348 (2 B at 0x6F3F5170), so the icon is the stock Fn icon record with item 71: highlighted when the cursor is on the Fn row, normal otherwise, not greyed. rc3's `{1,174,366}` record stays but is never matched (key 35 is returned instead).
All other Fn values return 65535: identical to stock.

## Ops (14), `ops_icons.json`

| # | Block / address | Bytes | What |
|---|---|---|---|
| 1-4 | 0x6F334100, 0x6F334130, 0x6F334160, 0x6F334190 | 48, 48, 44, 64 | elements 596, 595, list A, list C (lists use `parts` + `copy` of the stock lists, no Olympus data quoted) |
| 5-8 | 0x6F429AD0, AD8, B00, B08 | 2, 4, 2, 4 | element 1539: count and pointer of lists A and C |
| 9-10 | 0x6F45B358, 0x6F45B35C | 4, 4 | element slots 595, 596 |
| 11 | 0x6F3F5170 | 2 | element 711 GUI 730 -> 1348 |
| 12-13 | 0x6F3341D0, 0x6F460FCC | 33, 4 | key function, table entry 22 key-function pointer |
| 14 | block 1 0x21DBE8 | 100 | English text 350 |

Untouched: 0x6F1B4800-0x6F1B4AFF, 0x6F332600-0x6F332FFF, 0x6F3B7A67, 0x6F477C54, 0x6F4775AC, the runtime buffers (`check.py` asserts it against the op ranges), every rc3 byte. No dependency on the Fn open code of the other agent's candidate 4.

## Camera checks (priority order)

1. Custom Menu B > Fn FUNCTION > OK, step to the 11th value: left icon (Picture Mode, 58,71), name "PICTURE MODE", the two help lines under it (U: icon size next to the stock Fn icons; line width and the box at 44,108 are as stock; the text is 2 lines, stock has up to 3-4). Step through all stock values: unchanged.
2. Back in the menu: the row shows the same ART 1 icon at the right, with the same brightness as the other rows' values (highlighted on the cursor row). If it is blank, the key function or element 711 is wrong: drop ops 11-13 and the row falls back to rc3 (faint icon).
3. Fn = OFF / FACE DETECT etc. in the row: icons as before (key function returns the default).
4. Help text for a second language, if the owner uses one (see above).
5. Free-region data: first shipped use of 0x6F334100 (the area is plain image data; nothing in the stock code points there).

Mutation testing and CRAP do not apply (no repository code changed; firmware bytes, one 33-byte stub and a scratch builder).

## Independent verification (Opus)

Second agent, read from stock bytes (block 0 `p1.bin`, block 1 via `oe.unpack`), disassembly and the merged list. Verdict: **CONFIRMED**; no op changed. Final list: `$SCRATCH/ops_rc6o_merged.json` (the corrected rc5 `fnd-opus/ops_rc5o.json` + the 14 here, 193 ops, re-read 14:09 with ICON = 1348). The older `ops_rc6_merged.json` was checked the same way (sha256 `728ac7df…`); it is replaced by this one.

* **Greyed row icon (V).** 0x6F3660BC reads the record's item at +12 and calls 0x6F392380, which walks the `{item, idx}` list at (0x60240FF8) up to 2000 and returns 1 when the item is absent. Element 366 = `{8,45,220,16,966,0xFF00,174,1}`, so it is greyed.
* **Picker (V).** 1539 records A/B/C are `{8,88,0,0,2,71,n,…,ptr}`. In the merged image A has 11 entries at 0x6F334160 and C has 16 at 0x6F334190. The stock entries come first, unchanged, then `{174,596}` and `{174,595}`. B is rc5's 16 entries. 596 = `{3,1348,58,71,0,0,34,0,…}` and 595 = `{3,406,44,108,…}`, each followed by a zero end record. Multi-line type-3 help texts exist in stock (1561: "Home position setting of|AF AREA mode").
* **595/596 dormant (V).** I scanned every record of elements 0..4799 (stock and rc3). The only references to 595/596 are the op-52 list of setting 265, and 594 is its only op-52/265 user; rc3/rc5 replace 594. The `{8,20,…,51,594/595/596}` records in elements 3131-3133 are not element references. Op 20 (0x6F36A35C) passes that field to 0x6F3626E5, which tests it against GUI 730, so it is a GUI id. The code `mov 595/596` hits are struct offsets.
* **Key function (V).** The op-52 table 0x6F460E60 is referenced only at 0x6F3633D8. Entry+12 is called only at 0x6F363410 (`calls (a1)`, a0 = record). Return value 65535 leads to the default path 0x6F370444(71, rec+10). Element 304 is the only op-52 record for setting 71, and its rec+10 = 0, which selects 0x6F394668 (current value). The stub's frame matches stock 0x6F363327 (`movm [d2]; add -4; … ret [d2],8`). The call encodes to 0x6F34CA1E with [d2,d3],12, the same as stock. 0x6F34CA1E does not spill into the caller's frame. Only d0/d2 are used, and d2 is saved. 65535 is encoded as 0x0000FFFF, the same as stock. Setting 71's value list (rc5, 0x6F330F60) is 362 162 121 2123 129 33 2097 178 418 174 2000, so 35 is never stored. In the merged list, `{1,35,711}` is entry 12 of 17. Element 711 is referenced only by that record. The raw getter vs 0x6F394668: both are used on setting 71 in stock code (0x6F37E0FB raw == 2000, 0x6F3BC8B1 == 150). If they ever disagree on 174, the row shows rc3's faint icon; no other value is affected.
* **Text 350 (V).** The English entry at 0x220EF4 points to 0xAFE8D508 (file 0x21DBE8). That pointer appears a second time, at 0x2B7040, but that table's strings sit at file base 0x285800. Its run lengths match the pointer gaps there: another language overlaid on the same RAM, whose record is at 0x2B3BE8, untouched. No element record, `{value,element}`/`{code,GUI}` list, or code immediate uses GUI 406. The new record is exactly 100 B, ASCII, two runs `{n,1}` with `\r`, and ends `00 00`. Record 351 is unchanged. make.verify passes, and unpack checks the block-1 checksum.
* **Free space (V/I).** In stock, 0xFF runs from 0x6F32E3B2 to 0x6F342000. Shipped v24 already uses up to 0x6F334098 (burst block). A scan of every u32 alias (0x6F/0xAF/0xEF) finds nothing pointing into 0x6F333000..0x6F33C800. The runtime variables start at 0xAF33C800 (0x6F1F165B, 0x6F3861D0, 0x6F52223C …), 34 KB above the new data. No overlap with any rc3/rc5 range: rc5 uses entry 22 +4/+8 and slot 594 (0x6F45B354), next to but not on the bytes here.
* **New icon GUI 1348 (V).** The image tables (0x6F52BD46, 8 B per GUI from 730, block 1 file 0x6408 ↔ 0xAFC8A72C-4) give `{w,h}`. 1348 = 24×19 / 41×33, 966 = 32×24 / 56×42, and stock Fn icons 1095 = 21×23, 1471 (BACK LIGHT, at the same 58,71 and 220,16 places) = 29×19. 1348 is a real image (POP ART, LC column icon), both variants present, and within the size of the stock Fn icons. The merged image differs from the 966 version only at 0x6F334102-03 and 0x6F3F5170-71.
* **Merged apply (V).** `make.apply` + `make.verify` on `ops_rc6o_merged.json`: no failures, sha256 `840790c416a77de986c06245274c78ac931b5ea788b163f30a4687fc28951b0a`. No byte range overlaps rc5o. The icon ops change 248 bytes in block 0 and 46 in block 1 over rc5o, none in blocks 2/3. Entry 22 still points to the 17-record list with `{1,35,711}`, key function 0x6F3341D0.
* **Still U (camera):** how 1348 looks in the grey/highlight palettes of the row (other images draw the same way); the help box with 2 lines; first use of 0x6F334100.
