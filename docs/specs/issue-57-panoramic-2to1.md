# Spec: issue #57, panoramic 2:1 aspect (AR-04): `e-p1-v26-ar7`

Issue: https://github.com/Ilia/pen-ep-mods/issues/57 (AR-04; prerequisites AR-07..AR-11 are met by the ar builds; folded-in AR-11 comment: the ORF stays full frame).
**Built 2026-12-09: `builds/e-p1-v26-ar7.json`, pinned, not yet on a camera (see "Builds: reproduce and rebuild" at the end).** The research below is of 2026-12-08: static, nothing built, nothing flashed at that date. A scratch op list (429 ops) was applied to `builds/e-p1-v26-ar6bx.json` with `tools/make.py` `apply` + `verify` (no failures) and every new branch / stub was disassembled in the patched block 0 (scratch only, not in the repo).
Labels: **V** read from the bytes (address given) or from a camera-passed / Opus-verified note, **I** inferred, **U** needs a camera. Block-0 offset = address - 0x6F191420. "ar6bx op N" = index N in `builds/e-p1-v26-ar6bx.json` (352 ops).
Prior art: `research_notes/E-P1 aspect ratios/README.md` stages 1-6 (21:9 = code 8, 65:24 / XPAN = code 9, 5:4 = code 5 camera-proven in ar6x), builders `build_ar1.py`, `build_ar2.py`, `build_ar6.py`. Related specs: #58 (4:5, code 7), #59 (custom aspect), #65, #66.

## 1. Goal and acceptance (from the issue and the folded-in AR-11 comment)

Add a selectable **2:1** aspect: native menu entry, JPEG cropped 2:1 at every JPEG size, live view masked 2:1, playback framed 2:1, RAW untouched.

| Id | Criterion | Pass if |
|---|---|---|
| AT1 | 2:1 selectable and correct | MENU > IMAGE ASPECT and Live Control show 2:1; JPEG 4032x2016 at L and the 7 sizes of section 6; centred crop; thumbnail and playback right; mode switch and repeated shots keep the value |
| AT2 | Negative / fallback | stock aspects, 5:4, 21:9, XPAN behave as in ar6x; iAUTO, SCN, movie, menu, playback do not change the value, no hang; a build without this feature loses nothing |
| AT3 | Regression | `docs/camera-checklist.md` rows 1-13; photo_check 0 errors; P/A/S/M, ART, menu, playback, burst, power cycle |
| AT4 | Evidence | sha256 of stock and build, photos, expected vs actual, open U items listed |
| AR-11 | RAW full frame | an ORF shot at 2:1 has the same size and layout as one shot at 4:3 (raw 4032x3024 + border, photo_check passes). Tags 0x1112 / 0x1113 may differ (as at 21:9 / XPAN) |

Non-goals: new settings (FR2: none; setting 396 already persists), movie mode, changes to stock aspects or to 5:4 / 21:9 / XPAN.

## 2. Spare codes (the key question)

The firmware is a **9-code design** (1-9) end to end (V). Stock UI uses 1-4; ar builds use 5 (stock 5:4), 8 (stock 7:5 -> 21:9), 9 (stock 3:4 -> XPAN). **Codes 6 (7:6) and 7 (6:5) are spare**: every per-code table already has a row for them, the menu / SCP / icon lists already have element records for them (blank text), and the E-P1 UI never offered them (ratio table 0x6F595270 `(4,3) (3,2) (16,9) (6,6) (5,4) (7,6) (6,5) (7,5) (3,4) (16,9)`).

**No range growth is needed.** #58 (4:5, a width class) takes code 7; **2:1 takes code 6** (coordinator decision, README). Why growing is a bad idea (I): `cmp 9` bounds (0x6F533DDD code -> index, jump table 0x6F5ADB58) and the LV-index bound `cmp 8,d3; bls` at 0x6F533BCA; the W table 0x6F5ADCB0 (9 rows x 36 B) ends exactly where the H table 0x6F5ADDF4 starts, most per-code tables are packed back to back, so code 10 means relocating about 30 tables and re-pointing every reader.

Code 6 is a stock **width class** code ({4,5,6,7,9}); 2:1 is a letterbox (height class, stock {2,3,8} + XPAN's 9), so the class flip of ar1 / ar2 is needed (V). Compared with code 7 the live-view chains cost two small stubs: code 7 can flip the two `cmp 7; blt` chains with one byte (`cmp 6`), but that would also flip index 6 = #58's 4:5, which must stay width class. So the two chains 0x6F5331E6 and 0x6F533726 get a 22 B stub each (`cmp 2 / cmp 5 / cmp 7`), the other two chains need one byte each.
2:1 is exact in every size (width / 2, heights multiples of 16), so the sensor crop and the three scaled-frame crop blocks of code 6 fit **in place** (no stub). Total new code: 3 stubs, 70 B.

## 3. Every per-code table and site, with addresses

| Part | Address(es) | Code 6 row | Stock (V) | New | Label |
|---|---|---|---|---|---|
| Value list record 396 | 0x6F4A5408 (+4 ptr, +12 count) | list [1,3,2,4,5,8,6,9] n 8 | ptr 0x6F33A100, n 7 (ar6bx) | new list 0x6F33B000 | V |
| LC strip (element 2773 copy, records 189 / 191) | 0x6F33A17C (ar6bx op 198), count +14, list ptr +20 | + pair {6,G} | n 8 | n 9, ptr 0x6F33B00C | V |
| LC value text (element 3045) | 0x6F44B3A4, count +14, ptr +20 | + pair {6,G} | n 8 | n 9, list 0x6F33B030 | V |
| Column cell 4667; info icons 2756, 3312, 3313, 4703 | 0x6F4591F8, 0x6F4476C0, 0x6F40EC60, 0x6F40EC9C, 0x6F45A14C | + pair {6,G} | counts 7 / 7 / 7 / 6 / 7 | 8 / 8 / 8 / 7 / 8, ptrs 0x6F33B054 (3313: 0x6F33B074) | V |
| Menu pop-up | element 775 (0x6F401B64, GUI field +8) | code 6 -> 775 | GUI 730 (blank) | GUI 603 (text "2:1") | V |
| SCP value | element 2558 (0x6F44378C, GUI +2) | | blank | 603 | V |
| Aspect icon | element 4591 (0x6F4580A4, icon +12) | | icon 1179 | 603 (text) | V |
| Menu help picture | element 2142 (0x6F439D50, GUI +2) | | 7:6 picture | 730 blank | V (list of element 2105 holds `{6,2142}`; Opus 2026-12-09) |
| Playback info icon (op 161) | list 0x6F4054A4, +12 | | 1179 | 603 | V |
| LV ratio table | 0x6F595270 + 10 | idx 5 | (7,6) | (2,1) | V |
| LV jump tables | 0x6F595B28 + 20 (reader 0x6F533BA4), 0x6F595AD8 + 20 (reader 0x6F532BEB) | idx 5 | width handlers 0x6F533C93 / 0x6F532C7C | height handlers 0x6F533BDD / 0x6F532C65 | V |
| LV chains, one byte | 0x6F532389 (`cmp 5; beq` at 0x6F53239F, disp byte 0x6F5323A0 0x31 -> 0x0C), 0x6F532468 (`beq` at 0x6F53247E, byte 0x6F53247F 0x20 -> 0x0C) | idx 5 | width | height | V |
| LV chains, stub | 0x6F5331EA-0x6F5331F1 and 0x6F53372A-0x6F533731 (8 B each: `cmp 2; beq; cmp 7; bne/blt`) -> `jmp stub` + 3 nops; stubs 0x6F1B4B80 and 0x6F1B4B98: `cmp 2 beq H; cmp 5 beq H; cmp 7 blt W; H: jmp H-block; W: jmp W-block` | idx 5 | width | height; idx 1, 2, >= 7 as ar6bx; idx 6 (#58) stays width | V |
| LCD rect copy | 0x6F33A230 + 50 (inside ar6bx op 349, 90 B) | record 5 | `(524,800,600,640,480)` (bytes behind the stock table) | `(6,320,160,0,40)`; the code field must equal the aspect code | V |
| AF area row | 0x6F5AD33C + 8 x 6 = 0x6F5AD36C | row 6 | `(20,300,0,240)` | `(0,320,40,200)` | V |
| Face-frame row | 0x6F5AD42C + 16 x 6 = 0x6F5AD48C | row 6 | `(19,0,280,240,39,0,279,239)` | `(0,40,320,160,39,40,279,200)` | V |
| AF / face box margin jump table | 0x6F3E57E0 + 4 x 6 = 0x6F3E57F8 | value 6 | 0x6F350E9B | 0x6F350EA3 (code 8's block: x 0, y 7; the table is indexed by the raw code 0-9. The margin is 21:9's, not 40: a box can touch a bar, cosmetic) | V |
| AF target limits | 0x6F4BC144 / 0x6F4BC176 / 0x6F4BC1A8 | record 6 | already equals code 8's (4:3 limits) | none | V |
| LCD bars | element 3204 (0x6F410C3C; rect 1 op at +0, rect 2 op at +0x18; only reference is list 0x6F40D7A8 entry {6,3204}) | | pillars 20 x 240 | bars 320 x 40 at y 0 and y 200 | V |
| W / H rows | 0x6F5ADCB0 / 0x6F5ADDF4, 36 B per row, row = code - 1 | row 5 (18 u16) | 3536 x 3024 ... | columns 0/4/17 4032x2016, 2: 160x80, 3: 1920x960, 5-8: 640x320 1024x512 1280x640 1536x768, 11: 2560x1280, 13: 3200x1600 | V |
| `{code,w,h}` lists | key table 0x6F3EEB8C, keys 0, 4, 5, 6, 7, 8, 11, 13, 17 | record of code 6 | 7:6 sizes | the W/H row sizes, key 4 = 320x160 | V |
| RAM size-set ROM images | 0x6F344930 (1920), 0x6F344958 / 0x6F344A24 (1280), 0x6F3449F8 / 0x6F344A4C (640), 0x6F344980 / 0x6F344A74 (320), 0x6F3449A8 / 0x6F3449D0 / 0x6F344A9C (160); entry = base + 4 x code | | 7:6 sizes | 1920x960, 1280x640, 640x320, 320x160, 160x80 | V |
| Tables A-H (index code - 1) | A 0x6F5AE06A, B 0x6F5AE07C, C 0x6F5AE08E, D 0x6F5AE0A0, E 0x6F5AE0B2, F 0x6F5AE0D6, G 0x6F5AE14C, H 0x6F5AE15E | | 72, 60, 280, 240, 3536, 3024, 10, 0 | 80, 40, 320, 160, 4032, 2016, 0, 20 | V (the pattern fits every stock row) |
| Crop box T2 / pairs | 0x6F5AD8F5 / 0x6F5A3508 (T1 stays 18) | | 18 / (18,18) | **15** / (18,**15**) | **U** (extrapolated: 16:9 = 16, 3:4 = 14; 21:9 used 14, XPAN 13) |
| Area % (shots remaining) | 0x6F5ADFC8, 18 rows x 9 B, byte 5 of each row | | 87 (row 4: 56, rows 7, 8: 80) | round(code-8 stock x 0.7) = 64-74 | I |
| Still sensor crop | 0x6F5567DD (11 B block, in place) | | `w*7/8` width cut | `h*2/3` into the code 8 tail 0x6F55681E | V |
| Scaled-frame crop chains | 0x6F56ECE2 (8 B), 0x6F56F04E (10 B), 0x6F56F9B7 (9 B), in place | | `w = h*7/6` width cut | `w/2` height cut, branch to the code 2 tails 0x6F56ECBB / 0x6F56F02F / 0x6F56F9A4 | V |
| Job class list | 0x6F5767DB (`cmp 6; beq 0x6F5767F4`), disp byte 0x6F5767DE 0x17 -> 0x24 | | width-limited | -> 0x6F576801 | V |
| AspectFrame jump table | 0x6F5ADB58 + 20 | | width handler 0x6F572391 | height handler 0x6F572368 | V |
| Playback cap | block 0x6F54FEE7 (13 B) + stub 0x6F1B4BB0 | | w > 2240 -> 2240 x 1920 | w > 2560 -> 2560 x 1280 | I (cap size U) |
| Text "2:1" | block 1 0x21F092 (text 547, GUI 603, stock "A9", a PictBridge print-size name), text 548 ("B0", GUI 604) shortened to "B", pointer of text 548 at block-1 0x221B54 | | A9 / B0 | "2:1" (12 B: A9's slot and 2 B of B0's); B0 -> "B" at 0x21F09E (8 B; as built 2026-12-09: no stock record is empty, so not an empty string) | V (slots), U (other languages keep "A9") |

Readers that already treat code 6 right with no edit (V): code -> LV index map 0x6F533D6C (code 6 -> index 5, entry 0x6F533DFF); AF target limits; `0x6F5559FE` (not an aspect reader, README stage 2).

## 4. Patch sites: ops of the new spec `builds/e-p1-v26-ar7.json`

Start: **every op of `builds/e-p1-v26-ar6bx.json`** (352; or `ar6x`, D1) with these changes. Find ops by **offset**, not index.

| Change | ar6bx ops (offset) | New content |
|---|---|---|
| Drop | ops 193 (0x1A8CE0), 194 (0x1A8CE8), 195 (0x1A8D08), 196 (0x1A8D28), 197 (0x1A8D44): the five lists grow, so they move | 0x6F33A100-0x6F33A17B returns to 0xFF |
| Drop | ops 225 (0x3A1DD0) and 226 (0x3A2310): the `bne -> blt` bytes of the two LV chains | the chain tails are replaced by the stubs (which contain the `blt`) |
| Same offset, new bytes | op 198 (0x1A8D5C, element 2773): counts at +14 of records 189 / 191 8 -> 9, list ptr +20 -> 0x6F33B00C | |
| | op 199 (0x313FEC) ptr -> 0x6F33B000; op 200 (0x313FF4) count 7 -> 8 | |
| | ops 212 / 213 (0x2B9F92 / 0x2B9F98, element 3045): 8 -> 9, ptr 0x6F33B030 | |
| | ops 214 / 215 (0x2C7DE6 / 0x2C7DEC, 4667), 216 / 217 (0x2B62AE / 0x2B62B4, 2756), 218 / 219 (0x27D84E / 0x27D854, 3312), 338 / 339 (0x2C8D3A / 0x2C8D40, 4703): 7 -> 8, ptr 0x6F33B054 | |
| | ops 220 / 221 (0x27D88A / 0x27D890, element 3313): 6 -> 7, ptr 0x6F33B074 | |
| | op 349 (0x1A8E10, rect copy): bytes 50-59 -> `0600 4001 a000 0000 2800` | |

New data (0xFF in stock and ar6bx, no word points into it, no `builds/*.json` op touches it, checked 2026-12-08):

| Address | Offset | Size | Content |
|---|---|---|---|
| 0x6F33B000 | 0x1A9BE0 | 9 (12 reserved) | value list `01 03 02 04 05 08 06 09 ff` (order 4:3 16:9 3:2 6:6 5:4 21:9 2:1 XPAN) |
| 0x6F33B00C | 0x1A9BEC | 36 | LC strip list: header {51,22} + 8 pairs {code, icon-or-text} |
| 0x6F33B030 | 0x1A9C10 | 36 | LC value text list: header {51,0} + 8 pairs |
| 0x6F33B054 | 0x1A9C34 | 32 | icon list, 8 pairs |
| 0x6F33B074 | 0x1A9C54 | 28 | icon list of element 3313 (no 4:3), 7 pairs |

Pairs use ar6bx's maps plus code 6 -> G = 603: icons `1:1389 3:1172 2:1173 4:1177 5:1175 8:591 6:603 9:590`, texts `1:569 3:568 2:570 4:571 5:593 8:591 6:603 9:590` (591 "21:9", 590 "XPAN", 593 "5:4").

New ops (84 in the scratch check; every `expect` is the stock / ar6bx byte; long values cut with `..`). Block 1 rows use file offsets. The builder must regenerate every value (formulas in sections 3 and 6), not paste.

| Address | Offset | Expect | New | Note |
|---|---|---|---|---|
| 0x6F33B000 | 0x1A9BE0 | `ffffffffffffffffff` | `0103020405080609ff` | IMAGE ASPECT value list (8) |
| 0x6F33B00C | 0x1A9BEC | `ffffffffffffffffffffffffffffffffffff..` | `3300160001006d0503009404020095040400..` | LC strip list |
| 0x6F33B030 | 0x1A9C10 | `ffffffffffffffffffffffffffffffffffff..` | `33000000010039020300380202003a020400..` | LC value text list |
| 0x6F33B054 | 0x1A9C34 | `ffffffffffffffffffffffffffffffffffff..` | `01006d050300940402009504040099040500..` | icon list |
| 0x6F33B074 | 0x1A9C54 | `ffffffffffffffffffffffffffffffffffff..` | `020095040300940404009904050097040800..` | icon list of 3313 |
| 0x6F401B6C | 0x27074C | `da02` | `5b02` | element 775 (code 6) text blank -> 2:1 |
| 0x6F44378E | 0x2B236E | `da02` | `5b02` | element 2558 (code 6) -> 2:1 |
| 0x6F4580B0 | 0x2C6C90 | `9b04` | `5b02` | element 4591 (code 6) icon 1179 -> text 2:1 |
| 0x6F439D52 | 0x2A8932 | `dd04` | `da02` | element 2142 (code 6 help picture) -> blank |
| 0x6F4054B0 | 0x274090 | `9b04` | `5b02` | op 161 aspect icon list: code 6 icon 1179 -> text 2:1 |
| 0x6F59527A | 0x403E5A | `0706` | `0201` | LV ratio table idx 5 (code 6): (7,6) -> (2,1) |
| 0x6F595B3C | 0x40471C | `933c536f` | `dd3b536f` | LV jump table 0x6F533BD1 idx 5 -> height handler |
| 0x6F595AEC | 0x4046CC | `7c2c536f` | `652c536f` | LV jump table 0x6F532C5B idx 5 -> height handler |
| 0x6F5323A0 | 0x3A0F80 | `31` | `0c` | LV chain 0x6F532389 idx 5 beq -> height 0x6F5323AB |
| 0x6F53247F | 0x3A105F | `20` | `0c` | LV chain 0x6F532468 idx 5 beq -> height 0x6F53248A |
| 0x6F1B4B80 | 0x23760 | `ffffffffffffffffffffffffffffffffffff..` | `aa02c80aaa05c806aa07c007dc66e63700dc..` | stub: LV chain 0x6F5331E6 idx {1,2,5} + >= 7 height class |
| 0x6F1B4B98 | 0x23778 | `ffffffffffffffffffffffffffffffffffff..` | `aa02c80aaa05c806aa07c007dc8eeb3700dc..` | stub: LV chain 0x6F533726 idx {1,2,5} + >= 7 height class |
| 0x6F5331EA | 0x3A1DCA | `aa02c806aa07c941` | `dc9619c8ffcbcbcb` | LV chain 0x6F5331E6: `cmp 2 / cmp 7` tail -> stub |
| 0x6F53372A | 0x3A230A | `aa02c806aa07c937` | `dc6e14c8ffcbcbcb` | LV chain 0x6F533726: `cmp 2 / cmp 7` tail -> stub |
| 0x6F5AD36C | 0x41BF4C | `14002c010000f000` | `000040012800c800` | AF area row code 6 |
| 0x6F5AD48C | 0x41C06C | `130000001801f000270000001701ef00` | `000028004001a000270028001701c800` | face-frame area row code 6 |
| 0x6F3E57F8 | 0x2543D8 | `9b0e356f` | `a30e356f` | AF/face box margins jt value 6 -> code 8's block |
| 0x6F410C44 | 0x27F824 | `1400f000` | `40012800` | element 3204 first bar: pillar -> 320 x 40 (y 0) |
| 0x6F410C58 | 0x27F838 | `2c0100001400f000` | `0000c80040012800` | element 3204 second bar -> x 0 y 200 w 320 h 40 |
| 0x6F5ADD64 | 0x41C944 | `d00d00008c009006d00d3002800360044005..` | `c00f0000a0008007c00f8002000400050006..` | W table row code 6: 2:1 sizes |
| 0x6F5ADEA8 | 0x41CA88 | `d00b00007800a005d00be0010003c0038004..` | `e00700005000c003e0074001000280020003..` | H table row code 6: 2:1 sizes |
| 0x6F3EE6B0 | 0x25D290 | `d00dd00b` | `c00fe007` | size list key 0 code 6: 2:1 4032x2016 |
| 0x6F3EEB18 | 0x25D6F8 | `e000c000` | `4001a000` | size list key 4 code 6: 2:1 320x160 |
| 0x6F3EEAC8 | 0x25D6A8 | `3002e001` | `80024001` | size list key 5 code 6: 2:1 640x320 |
| 0x6F3EEA78 | 0x25D658 | `80030003` | `00040002` | size list key 6 code 6: 2:1 1024x512 |
| 0x6F3EEA28 | 0x25D608 | `6004c003` | `00058002` | size list key 7 code 6: 2:1 1280x640 |
| 0x6F3EE9D8 | 0x25D5B8 | `40058004` | `00060003` | size list key 8 code 6: 2:1 1536x768 |
| 0x6F3EE8E8 | 0x25D4C8 | `c0088007` | `000a0005` | size list key 11 code 6: 2:1 2560x1280 |
| 0x6F3EE848 | 0x25D428 | `f00a6009` | `800c4006` | size list key 13 code 6: 2:1 3200x1600 |
| 0x6F3EE708 | 0x25D2E8 | `d00dd00b` | `c00fe007` | size list key 17 code 6: 2:1 4032x2016 |
| 0x6F344948 | 0x1B3528 | `9006a005` | `8007c003` | size set 1920 (ROM image 0x6f344930) code 6: 1920x960 |
| 0x6F344970 | 0x1B3550 | `6004c003` | `00058002` | size set 1280 (ROM image 0x6f344958) code 6: 1280x640 |
| 0x6F344A3C | 0x1B361C | `6004c003` | `00058002` | size set 1280 (ROM image 0x6f344a24) code 6: 1280x640 |
| 0x6F344A10 | 0x1B35F0 | `3002e001` | `80024001` | size set 640 (ROM image 0x6f3449f8) code 6: 640x320 |
| 0x6F344A64 | 0x1B3644 | `3002e001` | `80024001` | size set 640 (ROM image 0x6f344a4c) code 6: 640x320 |
| 0x6F344998 | 0x1B3578 | `e000c000` | `4001a000` | size set 320 (ROM image 0x6f344980) code 6: 320x160 |
| 0x6F344A8C | 0x1B366C | `e000c000` | `4001a000` | size set 320 (ROM image 0x6f344a74) code 6: 320x160 |
| 0x6F3449C0 | 0x1B35A0 | `8c007800` | `a0005000` | size set 160 (ROM image 0x6f3449a8) code 6: 160x80 |
| 0x6F3449E8 | 0x1B35C8 | `8c007800` | `a0005000` | size set 160 (ROM image 0x6f3449d0) code 6: 160x80 |
| 0x6F344AB4 | 0x1B3694 | `8c007800` | `a0005000` | size set 160 (ROM image 0x6f344a9c) code 6: 160x80 |
| 0x6F5AE074 | 0x41CC54 | `4800` | `5000` | grid width A |
| 0x6F5AE086 | 0x41CC66 | `3c00` | `2800` | grid height B |
| 0x6F5AE098 | 0x41CC78 | `1801` | `4001` | frame width C |
| 0x6F5AE0AA | 0x41CC8A | `f000` | `a000` | frame height D |
| 0x6F5AE0BC | 0x41CC9C | `d00d` | `c00f` | full-frame W E |
| 0x6F5AE0E0 | 0x41CCC0 | `d00b` | `e007` | full-frame H F |
| 0x6F5AE156 | 0x41CD36 | `0a00` | `0000` | thumb x G |
| 0x6F5AE168 | 0x41CD48 | `0000` | `1400` | thumb y H |
| 0x6F5AD8FA | 0x41C4DA | `12` | `0f` | crop box T2 (U) |
| 0x6F5A351C | 0x4120FC | `12001200` | `12000f00` | crop box pair table code 6 (U) |
| 0x6F5567DD | 0x3C53BD | `5f108508f063f90007ca16` | `f0628503f90002ca3acbcb` | still crop code 6: h*2/3 into the code 8 tail 0x6F55681E |
| 0x6F56ECE2 | 0x3DD8C2 | `f8bd60f90107ca15` | `f8bd5e8002cad4cb` | crop chain 0x6F56EC85 code 6: w/2 |
| 0x6F56F04E | 0x3DDC2E | `f8bc608506f90007ca15` | `f8bc5e8502cadccbcbcb` | crop chain 0x6F56EFEF code 6: w/2 |
| 0x6F56F9B7 | 0x3DE597 | `f0608506f90007ca13` | `f0618502cae9cbcbcb` | crop chain 0x6F56F967 code 6: w/2 |
| 0x6F5767DE | 0x3E53BE | `17` | `24` | class list code 6 -> height-limited 0x6F576801 |
| 0x6F5ADB6C | 0x41C74C | `9123576f` | `6823576f` | AspectFrame jump table code 6 -> height handler |
| 0x6F1B4BB0 | 0x23790 | `ffffffffffffffffffffffffffffffffffff..` | `861efaca000ac107dc7bb339002c000af070..` | stub: playback cap code 6: w > 2560 -> 2560 x 1280 |
| 0x6F54FEE7 | 0x3BEAC7 | `861efacac008c3072cc008ca38` | `dcc94cc6ffcbcbcbcbcbcbcbcb` | playback cap code 6 block -> stub |
| blk1 0x21F092 | 0x21F092 | `020001004100390000000200` | `0300010032003a0031000000` | English text 547 (GUI 603) 'A9' -> '2:1' |
| blk1 0x21F09E | 0x21F09E | `0100420030000000` | `0100010042000000` | English text 548 (GUI 604) 'B0' -> 'B', 2 B later |
| blk1 0x221B54 | 0x221B54 | `bce9e8af` | `bee9e8af` | text table entry 548 pointer -> the moved record |

Area % ops (code 6 = byte 5 of row r, address 0x6F5ADFC8 + 9 r + 5): new bytes rows 0-17 `42 42 42 41 4A 4A 40 40 40 42 42 45 42 45 42 42 42 42` (= round(code-8 stock x 0.7); stock 0x57 except row 4 = 0x38 and rows 7, 8 = 0x50).

New code (70 B): LV stub 1 at 0x6F1B4B80 (22 B), LV stub 2 at 0x6F1B4B98 (22 B), cap stub at 0x6F1B4BB0 (26 B: `mov d1,d2; exthu d2; cmp 2560,d2; bgt +7; jmp 0x6F54FF33; mov 2560,d0; movhu d0,(a0); mov 1280,d0; jmp 0x6F54FF2F`). The builder computes the `jmp` displacements; the test decodes them.

## 5. Free space claimed (every file of docs/specs/ read after `git pull`, 2026-12-08)

| Range | Use | Check |
|---|---|---|
| 0x6F33B000-0x6F33B0FF (256 B budget, 144 B used to 0x6F33B08F) | lists | 0xFF in stock and ar6bx; no pointer; no build op; inside the aspect run 0x6F33A100-0x6F33B800; #58 has 0x6F33A300-0x6F33A47F, #59 0x6F33A500-0x6F33AFFF, #65 0x6F33A290-0x6F33A2EF |
| 0x6F1B4B80-0x6F1B4BCF (80 B budget, 70 B used) | three stubs | 0xFF; ar2-ar6 stubs end 0x6F1B4B53 (#59 frees them); #58's optional stub is 0x6F1B4B60-0x6F1B4B7F; #27 starts 0x6F1B4C00 |

No RAM is used.

## 6. What the camera should produce (V arithmetic)

| Wide | 4032 | 3200 | 2560 | 1536 | 1280 | 1024 | 640 | thumbnail |
|---|---|---|---|---|---|---|---|---|
| 2:1 | 4032x2016 | 3200x1600 | 2560x1280 | 1536x768 | 1280x640 | 1024x512 | 640x320 | 160x80 |

All exact 2:1; heights are multiples of 16 (stock 16:9 rows only of 8). Preview set 1920x960, quick-view set 320x160, playback cap 2560x1280. ORF: raw 4032x3024 (+ border), AspectFrame (0,504,4031,2519), tag 0x1112 = `06 01` (I).

## 7. Tests

### 7.1 Builder (built as `research_notes/E-P1 aspect ratios/build_ar7.py` and `test_ar7.py`: #58 was closed as not planned, so the name is free)

`python3 -I build_ar7.py <out-dir>` reads the base spec, asserts every `expect`, writes the build spec and patched block 0 into `<out-dir>`. The owner approved the build on 2026-12-09; `builds/e-p1-v26-ar7.json` is a copy of that output.

| Test | Asserts |
|---|---|
| decode-back | every changed value written independently by hand: size rows, lists, sets, A-H, T2, pairs, rect record 5, AF / face rows, bars, text records, lists (pairs in order, counts) |
| exact diff | the diff against the base is exactly the intended bytes; blocks 1-3 differ only in the 3 text ops; every row of codes 1-5, 7, 8, 9 in every table is unchanged (so #58's code 7 is untouched) |
| code disassembly | branch displacements decoded from the bytes: the three crop blocks reach their tails; the two one-byte LV beq land on 0x6F5323AB / 0x6F53248A; the two stubs: idx 1, 2, 5, >= 7 reach the height block, 3, 4, 6 reach the width block; class-list beq lands on 0x6F576801; cap stub jumps land on 0x6F54FF33 / 0x6F54FF2F |
| ranges | new data and stubs inside the claimed ranges, 0xFF in stock and base, no pointer into them, no overlap with any other op, `make.apply` + `verify` clean |
| refusals | another base, a changed base byte, a no-op edit |
| invariants | w / h of every 2:1 row = 2 exactly; w and h multiples of 16 |
| photo_check | `tools/photo_check.py` ASPECTS gains `"2:1": 2.0` (1 % tolerance, no overlap with 21:9 = 2.333); add a case to `tools/test_photo_check.py` |

Mutation: AST mutator as in README stages 4-6 (ints +1, hex digit, arithmetic / compare swaps), expect >= 95 %; every survivor listed and triaged (known equivalent: `sys.path.insert(0 -> 1)`, `json.dumps(indent)`, `sys.argv[1:]` under `__main__`). CRAP threshold 30, builder functions expected <= 5. Report numbers with the build. Also mutate `tools/photo_check.py` (config in `tools/pyproject.toml`).

### 7.2 Camera checklist (flash `ar7`; **set 4:3 before flashing and before the first power-off**)

| # | Do | Pass | Fail means |
|---|---|---|---|
| 1 | Flash; MENU > Setup > FIRMWARE | BODY shows the build's version | updater rollback (section 8) |
| 2 | MENU > IMAGE ASPECT | 8 rows 4:3 16:9 3:2 6:6 5:4 21:9 2:1 XPAN; "2:1" readable; row value shows it (U: 8-row pop-up scrolls) | list / text |
| 3 | P mode, OK (Live Control) | strip has 8 values, cursor reaches 2:1 (◀ ▶ pager), label above shows "2:1", column cell shows it (I: WB strip has 12 values in the same 7-slot strip) | strip |
| 4 | Select 2:1 in live view, wave a hand | live view moves; picture 320 x 160 (bars 40 / 200), centred, taller than 21:9 | LV (stop, set 4:3) |
| 5 | Half-press AF, face in frame | AF and face boxes inside the picture | AF / face rows |
| 6 | RAW+JPEG at L, then each of the 7 JPEG sizes | sizes as section 6 (`exiftool -ImageSize`); centred; circle round; no black bars, no shifted rows | size / crop tables |
| 7 | `cd tools && uv run --no-project --with pillow --with rawpy python -I photo_check.py "<card>/DCIM"` (after the ASPECTS edit) | 0 errors; ORF 4032x3024 (+ border) as a 4:3 one; AspectFrame (0,504,4031,2519) (`exiftool -a -G1 -s -AspectFrame`) | AR-11 |
| 8 | Playback: single, index, zoom + scroll, INFO on the JPEG and the ORF | shows right; INFO shows text "2:1" where the aspect icon is; rec-view after the shot ends and live view continues; delete works | cap / op 161 / rec-view |
| 9 | ART 2 and ART 5 live view at 2:1; ART 1-6 and one Picture Mode look shot at 2:1 | LV framed right, files 4032x2016, no hang (U: buffered chains and the art-task rect reader never ran for any new code; shared with #65 stage A) | chains / rect |
| 10 | Shoot at 2:1, switch to each other ratio and back; burst of 5 | every ratio keeps its own size; value kept | state |
| 11 | Power off at 2:1 and on (after step 4 passed) | still 2:1, live view runs | stored value |
| 12 | iAUTO, ART dial, SCN, movie, MENU, playback with 2:1 selected | no hang; movie ignores the aspect (as at 21:9) | gating |

### 7.3 Regression (unchanged from ar6x)

4:3 4032x3024, 3:2 4032x2688, 16:9 4032x2272, 6:6 3024x3024, 5:4 3776x3024 (no diagonals), 21:9 4032x1728 and XPAN 4032x1488 (live view, shot, rec-view ends); camera-checklist rows 1-13; Fn PICTURE MODE (v25). With #58 merged: 4:5 live view still a pillarbox (index 6 stays width class).

## 8. Rollback and risks

Recover with the updater and the stock file or the pinned `e-p1-v26-ar6x`; a hung camera starts with OK held at power-on (updater path), else battery pull. Before downgrading to stock set a stock ratio: stored 6 is out of the stock list `[1,3,2,4]` (I).

| Risk | Label |
|---|---|
| 8 values in the LC strip (pager) | I (strip 2784 has 12, 2768 has 21), U on camera |
| Text "2:1" borrows the A9 / B0 print-size slots (PictBridge list shows "2:1" and "B"); other languages show "A9" for the 2:1 entry | I / U |
| Crop-box T2 = 15 (extrapolated); playback cap 2560x1280 | U |
| LV window 320 x 160 (40 of 60 cells, 320 of 480): between tested 16:9 (45 cells) and 21:9 (34) | I |
| LV stubs run on every live-view start (all aspects): a wrong branch would break live view for 3:2 / 16:9 / 6:6 too | V (decoded), U (camera) |
| Buffered chains (ART 2, ART 5, Pin Hole, vignette) for code 6 are in-place edits to the same blocks code 2 uses; never run on a camera for any new code | U |
| ar6bx (the base) camera-passed 2026-12-08 | D1 |
| Pin Hole copy tables (ratio 0x6F595B98, class 0x6F595BB0) still hold 7:6 / width class for index 5, as for 5:4, 21:9 and XPAN; the handler is reached only from the art-task message path, which the v25 reroute bypasses (Opus 2026-12-09) | I |

## 9. Cross-spec clashes (also in `docs/specs/README.md`)

| With | Clash | Resolution |
|---|---|---|
| #58 (4:5, code 7) | both re-value ar6bx ops 193-200, 212-221, 338-339, 349; both keep lists of 8 | a merged build emits one list of 9 values (`[1,3,2,4,5,7,8,6,9]` or the owner's order), 10-entry counts and one rect-table op with records 5 and 6; the stubs and in-place blocks do not overlap (#58: code 7 blocks 0x6F5567EA, 0x6F56ECF1, 0x6F56F05F, 0x6F56F9C6, 0x6F54FEFC / FF01; #57: code 6 blocks above); idx 6 must stay width class (this is why #57's LV chains use stubs) |
| #59 (custom aspect) | drops ar6x's code-9 stubs at 0x6F1B4B00-0x6F1B4B52, rewrites the code-9 hooks; claims 0x6F33A500-0x6F33AFFF | no overlap (#57 uses 0x6F33B000.. and 0x6F1B4B80..); #57 does not touch code 9 or ops 225 / 226 beyond dropping them (they are LV chain bytes, not code-9 cells) |
| #65 | its second rect table at 0x6F33A290 (record 5 "as read") | if built, record 5 there must be `(6,320,160,0,40)` |
| #66 | value list `[1,3,2,4,5,8,9]` at 0x6F33A100 and AT1 with 7 entries | read the pointer from record 0x6F4A5408 (now 0x6F33B000, 8 entries); add 2:1 to AT1 |
| #28 / #30 | reuse the aspect strip | no code change; strip has 9 list entries |
| #17 / #49 / #48 | specs that read the aspect code | must accept 6 (and 7) as live codes |

## 10. Decide before build

| # | Item | Options |
|---|---|---|
| D1 | Base: `ar6bx` (rect records 4 / 7 fixed + XPAN label, camera test pending) or `ar6x` (pinned, camera-passed; its table copy is the same op 349) | builder finds ops by offset and takes either; recommend ar6bx once it has passed |
| D2 | Text slot for "2:1": A9 + B0 (this spec) | alternatives: A0 / A1 (GUI 594-595, #58 repoints 594), #28's text 456 is reserved; a 3-char record needs 12 B and every 2-char paper-size slot is 10 B |
| D3 | Menu position | between 21:9 and XPAN (this spec: 2.0 < 2.33 < 2.71) or at the end |
| D4 | If the 8-value strip misbehaves | drop 5:4 from the strip list only, or accept paging |
| D5 | LV chains: two stubs (this spec) or swap the LV index of codes 6 and 7 in the map 0x6F533D6C (8 B, then 2:1 = idx 6 and 4:5 = idx 5; needs #58 to move its rect record and ratio entry to idx 5; shifts risk to #58, U) | stubs |
| D6 | T2 / pair 15 vs 16, playback cap 2560x1280 | camera-test values |
| D7 | Version digit | next free after the base (owner) |
| D8 | Merge order with #58 / #59 / #65 / #66 | owner |

Reuse: `build_ar2.py` (tables, size lists, sets, A-H, area %), `build_ar6.py` (rect record helper, replace-op pattern), `build_ar1.py` (lists, text ops), `tools/make.py`, `tools/photo_check.py`. Effort **M** (about 84 ops, 70 B of stubs, one builder in the ar2 / ar6 shape).

## Builds: reproduce and rebuild

Checked 2026-12-09 on the Mac mini: the `make.py` and builder commands below were run and gave the sha256 in the table (the stock
file was already in place). The firmware file stays on that machine in `build/<name>/` (git-ignored, never published); the build spec is all that is needed to make one again.

| Build | Build spec | sha256 of `DCOLYMP/E0689999.BIN` | Pinned | State |
|---|---|---|---|---|
| `e-p1-v26-ar7` | `builds/e-p1-v26-ar7.json` | `26ef6844fefa07a0fe63d573a5d75451cc15b5b5b3488e12e16bd25917593824` | yes | **on a camera 2026-12-10: works** (owner: every step of `docs/releases/e-p1-v2.7-ar7-test.md` tested, all as expected). Superseded by `ar7b` for three look requests from that test: 2:1 before 21:9, "XPAN" too wide for its cell (-> "XPN"), and the added ratios have no white box in the Live Control strip. The spec still rebuilds with `make.py`; the builder now writes `ar7b` (to get `ar7` back: `ORDER` 8 before 6, no `label()` step) |
| `e-p1-v26-ar7b` | `builds/e-p1-v26-ar7b.json` | `5d2f11c1aad019eb3d1340a574fe63482be2475cc3e9dcf49eb907cf635156e3` | yes | **passed on a camera 2026-12-10** (owner: order, "XPN" and the boxed icons look right; no photos sent); plan `docs/releases/e-p1-v2.7-ar7b-test.md` |

Decisions of section 10 as built: D1 base `e-p1-v26-ar6bx` (camera-passed 2026-12-08); D2 text slot A9 + B0 (B0 becomes "B", not an empty string); D3 2:1 sits between 21:9 and XPAN in `ar7`, between 5:4 and 21:9 in `ar7b` (owner, 2026-12-10); D5 two stubs;
D6 crop-box value 15 and cap 2560x1280 (camera-test values); D7 the version digit is the base's (BODY 2.6). D4 and D8 wait for the camera test.

### 1. Firmware from the build spec

Python 3.9+, macOS or Linux; no compiler.

```sh
python3 -I tools/fetch.py e-p1            # the stock file OLY_E_068_1402_0000_0000.BIN into firmware/, sha256 checked
python3 -I tools/make.py builds/e-p1-v26-ar7b.json builds/e-p1-v26-ar7.json
```

`tools/make.py` checks the stock file's sha256 and every `expect` byte, writes `build/<name>/card/DCOLYMP/E0689999.BIN` and prints its
sha256, which must equal the table. For a pinned spec it refuses to write anything else.

### 2. The build spec from its sources

No toolchain: the three stubs are byte strings in the builder (their jump displacements are computed). Needs `firmware/OLY_E_068_1402_0000_0000.BIN` and the base spec `builds/e-p1-v26-ar6bx.json` (pinned `a7aee05d…0c6e80`).

```sh
python3 -I "research_notes/E-P1 aspect ratios/build_ar7.py" <scratch dir>     # about 30 s; writes <scratch dir>/e-p1-v26-ar7b.json and p0-ar7b.bin
diff <scratch dir>/e-p1-v26-ar7b.json builds/e-p1-v26-ar7b.json               # no output: the spec in git is the builder's output, pin included
python3 -I "research_notes/E-P1 aspect ratios/icons.py"                       # the icon ops alone, checked against the stock image table
```

The builder refuses any base but the pinned ar6bx, asserts the current value of each of the 16 base ops it re-values and every stock byte it replaces, and proves the result with
`make.apply` + `make.verify`; it prints `ar7b: ops 439; apply+verify OK; sha256 5d2f11c1…5156e3`. The builder makes `ar7b` only (for `ar7` see its row). Tests (under a minute, they build the base and the new image):

```sh
cd "research_notes/E-P1 aspect ratios" && nice uv run --no-project --python cpython-3.12-macos-aarch64-none --with pytest python -m pytest test_ar7.py test_icons.py -q
```

### 3. What `ar7b` changes over `ar7` (2026-12-10)

Asked for by the owner in the camera test of `ar7`. Nothing in the picture path changes (live view, sizes, crop, caps, playback, RAW: the same ops).

| Change | Where | Bytes |
|---|---|---|
| Order 4:3 16:9 3:2 6:6 5:4 **2:1 21:9** XPN | the five lists at 0x6F33B000 (value list `01 03 02 04 05 06 08 09 ff`; the pair lists in the same order) | the lists' own bytes |
| Label "XPAN" -> "XPN" | English text 534 (GUI 590), block 1 0x21EFE6, in its 28-B slot: `03 00 01 00 "XPN"` | 3 bytes differ |
| Boxed icons for 2:1, 21:9, XPN | block 1: three stock icons repainted, GUI 1179 (7:6) -> "2:1", 1178 (7:5) -> "21:9", 1176 (6:5) -> "XPN", both sizes (29x20, 50x35): 14 ops, 1,236 B (`icons.py`: table words 0x73BC-0x73DB, picture data and records 0x41D6C-0x420AB and 0x7D0B4-0x7D50F) | 1,236 B |
| Icon ids in the icon slots | the strip list, the two icon lists: `6:1179 8:1178 9:1176` instead of the text ids 603 / 591 / 590; the text list keeps the texts | in the lists |
| Code 6 | element 4591 (0x6F4580B0) and the op 161 entry (0x6F4054B0) keep the stock icon 1179: the two `ar7` ops are gone | 0 |
| Code 8 | the base's ops at 0x6F458080 and 0x6F4054AE (icon 1178 -> text 591) are dropped: stock 1178 again | 0 (4 B back to stock) |
| Code 9 | the base's ops at 0x6F457F90 and 0x6F4054A6: text 590 -> icon **1176** (not the stock 1174 "3:4": element 2604 also draws 1174) | 2 x 2 B |

Image format (V, `icons.py` and its tests): table at block 1 0x65CC, 8 B per GUI id from 730 (two sizes), each word the address (0xAFC84320 + block-1 offset) of a record `{u16 w, u16 h, u32 data, u8 type 0}`;
data = `u32 (h-1) | (w-1) << 12 | 1 << 24`, then nibbles (low first) `colour << 2 | (run - 1)`, coded row by row. The codec reproduces the nine stock aspect icons byte for byte in both sizes.
"21:9" and "XPN" are longer than the slots of 1178 / 1176, so they also take the data of the help pictures 1244 / 1242 (drawn only for never-offered codes: the base blanks help element 2144, which drew 1244; element 2143 at 0x6F439D82 still draws 1242 for code 7, which no list offers), which then show the same two pictures.
**I (Opus check, 2026-12-10):** the pixels are consumed by a graphics-engine command (0x6F529C93 -> 0x6F52ADCA -> 0x6F52B190) that gets the data address only, no length and no record address, so w x h come from the data header. Three new pictures are not followed directly by their record (XPN in both sizes, small "21:9"); 11 stock pictures are not either (shared data, e.g. 1183 / 1246). **U (camera):** the engine on the real pictures, and the selected (yellow) look, read as a palette swap.
Also drawing the repainted ids: the code-7 element at 0x6F458020 and its op 161 entry 0x6F4054AA (1176), never reached because code 7 is not offered. U: the u16 lists at 0x6F42060E-0x6F42064E (from 0x6F45BC04) hold 1176 / 1178 / 1179 among other values and were not resolved; if they are image ids, a screen there would show a new label in a box of the stock size.
