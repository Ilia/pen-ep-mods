# Issue #89 (PL-07): the in-firmware menu contract

Date 2026-12-08. Static research. Nothing built, nothing flashed, nothing tested on a camera. Labels: **V** read from the bytes (address given), **I** inferred, **U** needs a camera measurement or a scan that was not done.

## 1. Goal, verdict, acceptance

The issue asks for a "shared menu registration API" with runtime registration, visibility predicates and cleanup. Owner rule: features are built into the firmware, there are no runtime plugins. So #89 becomes **one build-time contract**: one library (`menu.py`) and one allocation table that every feature builder uses to add a menu row, a Fn value, an element or a text. Nothing registers at run time. The stock menu engine already reads everything from tables, so a row is data only.

**Verdict: partly feasible, effort M.** Data-only contract: feasible (the screen-aids builder already does it for 2 rows). Runtime registration: not needed and not possible without code that no spec asks for. The contract needs one structural patch: move the element pointer table (it is full: 4,708 slots, nothing free).

Acceptance (from FR1-FR3, restated for build time):

| # | Criterion | How checked |
|---|---|---|
| A1 | One API call per feature adds a row (setting id, value record, op-52 entry, element ids, pop-up, group slot, item pair, texts); a feature builder never writes these tables by hand | unit tests of `menu.py`, review of builders |
| A2 | One allocation table (section 4) is the only place that hands out ids; the builder refuses an id that is not allocated to the calling feature | test `test_alloc_refuses_unowned` |
| A3 | Stock menus unchanged when no feature is added: with the contract build and zero features, every table byte outside the moved tables equals the base | `tools/make.py verify` + read-back test |
| A4 | New element ids >= 4708 work (stage 0 canary M0) | camera |
| A5 | #76's SLOW LIMIT row moves to Custom E (stage 2) | camera M4 |
| A6 | Settings keep their values over a power cycle, ALL RESET resets them to the default the builder wrote | camera M5 |

Non-goals: runtime loading, visibility predicates (a row is shown or not at build time; stock hides rows by group membership only), new code in the camera, movie, other bodies.

## 2. How a row works in stock (V unless marked)

Block-0 offset = address - 0x6F191420. Cached alias 0x6F..., never write the 0xAF... alias.

| Table | Address / size | Format and limit | Relocatable? |
|---|---|---|---|
| Screen descriptors | 0x6F4778AC + 24 s (screen 5 = Custom Menus at 0x6F477924: word 0 = 0x81 = 129 states, then pointers 0x6F46EA0C, 0x6F46CC44, 0x6F46EB00, 0x6F46EA3C; which pointer is the state table: I, screen aids regenerate it at 0x6F32E400) | 24 B per screen; word 0 = state count | yes: pointers in the descriptor (screen aids moved the state table to 0x6F32E400) |
| Group record | Custom E 0x6F46E960, Custom F 0x6F46E984 | 16 B `{u32 id, u32 ptr items, u32 n, u32 ptr flags}`; items = u16 item ids, flags = u16 per item. E: 10 items (90 2 158 9 221 175 360 272 261 2215), F: 5 items (24 27 177 273 176) | yes: rewrite ptr and n; lists sit packed against other data, so a longer list needs a new place |
| Item to element table | 0x6F4616D2, 124 pairs `{u16 item, u16 element}` + sentinel `{2000,0}` at 0x6F4618C2; other data follows at 0x6F4618C6 | linear scan, ends at item 2000. Code refs: imm32 at 0x6F365C6B (block 0x1D484B) and 0x6F365C99 (0x1D4879) | yes, 2 immediates |
| Element pointer table | 0x6F45AA0C, ids 0-4707, u32 per id, empty = 0x6F45A2F0; ends 0x6F45F39C, other data follows at once | one reader: 0x6F39DFCB `mov (0x6F3ECA80),a2; exthu d1; asl2; mov (d1,a2),d0` (68 callers). The cell 0x6F3ECA80 (block 0x25B660) holds the table address and is the **only** literal reference to it (V, scanned both aliases). The count 0x1264 sits at 0x6F3ECA84; no literal reader found (U) | **yes: one 4-byte cell**. The id is a u16 (`exthu`), no bound check in the reader (V) |
| Element records | 24 B records, op in word 0, end record all zero. Row element: `{8,43}` head, `{8,45,..}` label, `{8,49,0,0,popup,value,item,0}` value cell, `{8,45,256,9,1011}` and `{8,45,2,13,730}` focus bars. Sub-element 264-type = `{21,57},{8,43,..item..},{8,52,..item..}`; pop-up = `{21,62},{3,GUI,216,17},{21,63,x,y}...`, one `{8,46,..}` per value | each element has its own address, grows only if it is the last thing before free space | yes: any address, only the pointer matters |
| Op-52 table | 0x6F460E60, 122 x 16 B `{u32 item|0x100.., u32 list ptr, u32 count, u32 fn}` (ends 0x6F461600, other data follows). Code ref imm32 at 0x6F3633D8 (block 0x1D1FB8), count `cmp 122,d1` at 0x6F3633F2 (imm8 at 0x6F3633F3, block 0x1D1FD3, so at most 255 entries) | list entries are `{u32 value, u32 element}` (e.g. item 273: 9 entries, values 1280..1920 -> elements 660..668) | yes, 1 imm32 + 1 imm8 |
| Value records | 0x6F4A40A8, 275 x 20 B `{u32 id|0x80<<16.., ptr values, ptr codes, u32 n|width<<16, ..}` (setting 273: 0x6F4A5110, list 0x6F49FE8E, 18 values). `cmp 275` ref at 0x6F39BBAB (block 0x20A78B, imm32 0x6F4A40A8 there). A start-up pass hashes the table (U: not read) | fixed count | **not studied**: take over an unused record, or decide D7 |
| Defaults table | 0x6F49E3A8 + 4 id (u32 per id; #50 quotes 0x6F49E5BA, which is wrong) | one u32 per setting | in place only |
| Info to tag table | 0x6F3E4850 + 4 id (setting id -> prm tag, e.g. 264 -> 0x9A21, 30 -> 0x81F1, 399 -> 0x30C1) | in place only | in place only |
| ALL RESET and bank lists | per-setting membership (lists scanned by `inv.py`) | in place only | I |
| Value cell text | text index = GUI - 56; text records in block 1, pointer table next to 0x21F914 (screen aids rewrote pointers 419-421 to move PEAKING LVL) | a record keeps its slot length unless its pointer is moved | pointer rewrite, free block-1 space (U, not scanned) |
| Fn assignment (setting 71) | value list 0x6F330F60 (v25), function table 0x6F3E94B0 (52 x 12 B), picker element 1539 (A/B/C lists), R op-52 list | see #28 | owned by #28 |

Stock evidence for the recipe: PEAKING (264): item pair (264, 587), sub-elements 588/589, op-52 entry, value record 148. ZEBRA (30): element 786. PEAKING LVL (399): element 764, op-52 entry, no value record. SLOW LIMIT (273): pair (273, 657), pop-up 658, value cell 659.

## 3. Row-adding recipe (what `menu.add_row()` must do)

1. Pick the setting id from section 4. Check it is allocated to this feature.
2. Persistence: tag in the info-to-tag table (in place), default in the defaults table (in place), add to ALL RESET / bank list if the stock lists need it (I: rows 30, 264, 399 of the screen-aids build show how).
3. Value record: take over a record or add one (D7). Value list and codes in the feature's claim.
4. Op-52 entry `{item, list, n, fn}` + the value list `{value, element}` pairs. New table copy if the 122 entries are full (stage 1).
5. Elements: row element, value cell, pop-up, one value element per value. All ids from section 4, all records written through `put_element(id, records)` which updates the pointer table.
6. Item pair `{item, row element}` in the item table copy (stage 1).
7. Group record: insert the item (and a flag word) in the target group; new item and flag lists in the feature's claim; rewrite ptr and count.
8. Screen state table: one 52-byte state per row (the screen-aids `build_rows` regenerates the whole table; the library calls it, it does not copy it).
9. Texts: row label and value labels. Reuse a record in place if the string fits (length rule: bytes = 6 + 2 x chars, V from record lengths: 10 B = 2 chars, 16 B = 5, 28 B = 11), else a block-1 record plus pointer rewrite.

The library has **no code in the camera**. Total new code bytes: 0 (V by design).

## 4. Allocation table (the single source)

### 4.1 Settings (persistent)

| Id | Tag | Owner | State | Label |
|---|---|---|---|---|
| 264 PEAKING | 0x9A21 | screen aids | built, camera-passed 2026-12-07 | V |
| 30 ZEBRA | 0x81F1 | screen aids | built, camera-passed | V |
| 399 PEAKING LVL | 0x30C1 | screen aids | built, camera-passed | V |
| 71 Fn, 396 aspect, 174 Picture Mode, 388 IS FOCAL LENGTH, 273 SLOW LIMIT | stock | #28/#31 / #57-#66 / #27 / #67-#72 / #76 | stock settings, not new | V |
| 265 | 0x9A31 | **#50 P1 withdrawn** | **not dormant**: read by code at 0x6F386080, 0x6F386156, 0x6F3863C8 | V |
| 266, 279 | 279: 0x9B11 (from #50); 266: not read here | #30 / #72 D2 asked | read by code (279: scanned; 266 dormant row elements only) | V for 265, I for the rest: trace readers before use |
| 73, 74 | 0x8632 / 0x8642 | none | 73 has no row element, 74 holds codes (value record 95): do not use | V |
| 54, 72, 75, 76, 246, 258 | scan | **candidates only** | no known reader, no value record, not in ALL RESET or bank lists | U: full reader scan (tag immediates, setter calls, table-indexed reads) before any claim |
| 77, 78, 80, 86, 91, 96-102, 104, 105, 128, 160, 162, 171, 225, 239, 243, 248, 339, 340, 351-357, 365, 373-386, 392, 425 | scan | none | no known reader but in ALL RESET / bank lists: a new use would change what ALL RESET does | U, do not use |

Rule: **no feature takes a setting id from "candidates" until the scan is done and this table says so.** If a feature needs state that survives power-off and has no id, it uses the card file (#88) or a stock setting it already owns (#71/#72 use 388).

### 4.2 Element ids

| Range | Meaning | Owner | Label |
|---|---|---|---|
| 0-4707 | stock table | stock | V |
| 3884-3934 | **in use**: read as rows 3884..3934 of the table at 0x6F4619BA (shooting modes). #27, #50, #51 list them as free: wrong | stock | V |
| 536, 537, 1241-1244 | v25 Fn value elements | #28 | V |
| 1239, 1240, 587-589 | peaking | screen aids | V |
| 4003 | option C | #27 | V |
| 594, 593, 596, 595, 711 | v25 / ar5p icons and names | #26/#28 | V |
| 597-601 | dormant elements of the never-shown row of setting 266 (`{8,45,220,16,730,0xFF00,266,1}`), slots 0x6F45B364-0x6F45B370 | #30 wants 600/601, #66 600, #71 598/599 | V (as dormant), U (full reference scan, #28 D6) |
| 618, 720, 784 | dormant rows of items 73, 74, 2173 | none | V |
| 660-668, 669-673 | SLOW LIMIT value elements | stock + #76 | V |
| 657-659 | SLOW LIMIT row, pop-up, value cell | stock | V |
| **4708-4807** | **new ids, only after stage 0 (relocated table)** | **#89 hands out** | I |
| 4708 | stage 0 canary: identical clone of the PEAKING row element 587 (item pair 264 points to it) | #89 | I |
| 4709-4739 | Fn picker, rows and names (#28, #30, #66, #71) | #28 builder asks | I |
| 4740-4779 | Picture Mode (#27 per-look rows) | #27 | I |
| 4780-4807 | rows moved or added by #76, #77, screen aids | those builders | I |

Capacity of the new table: 5,120 slots (ids to 5119); 4808-5119 stay reserved. Uses: U (does any code compare an element id with 4096, 4352, 4800, 4864, 4881? I found `cmp` immediates of these values in block 0: 0x6F1A6A62 (4800), 0x6F1BB8FD (4881), 0x6F1CCA99 (4864); they are probably event or key codes, not element ids; not traced).

### 4.3 Fn values (setting 71)

| Value | Meaning | Owner | Label |
|---|---|---|---|
| in function table 0x6F3E94B0 (do not reuse) | 0-5, 9, 12, 14, 24, 25, 33-36, 40, 41, 50, 51, 59, 63, 64, 70, 99, 121, 122, 126, 129, 150, 153, 162, **178**, 246, 362, 398, 418, 424, 426, 429, 2000, 2021, 2053, 2062, 2097, 2123, 2166-2170, 10013, 10041 | stock | V (#28 s2) |
| 174 | Picture Mode, absent in the table, stock list pair {174,595} | #28 | V |
| 175, 176, 177, 388, 396 | planned new Fn values (#50 toggles, #51 clean LV, - , #71 lens, #66 aspect). 175, 176, 177 are also menu item ids (HIGH LIMIT, ..., X-SYNC.): harmless as Fn values because the two tables are separate | #28 builder | V absent from 0x6F3E94B0; U (side effects of the same number as an item id) |
| 2171 | #26 reload looks | #26 | I |
| **2173** | has a dormant row element 784 | none | V |
| **2174** | **stock INFO SETTING (Fn "INFO"), not free** | stock | V (#28 note) |

### 4.4 Texts

| Text (GUI = text + 56) | Use | Owner | Label |
|---|---|---|---|
| 534 (GUI 590) XPAN, 535 (591) 21:9, 537 (593) 5:4, 538 (594) 4:5, 536 (592) #30 name | rewritten print-size strings; lengths 28, 20, 18, 10, 16 B | aspect builds, #30 | V |
| 539-557 (GUI 595-613) | PictBridge print sizes A1..B9: 10 B each = 2 chars; not referenced by any element or table (scan 0x6F3E0000-0x6F4C0000) | free pool, **#89 hands out** | V (unreferenced), U (code reads by number) |
| 456 (GUI 512) | `{70:1} MONOTONE`, Picture Mode code 3 name (elements 3452, 1148, 1149, 3103, ...): **not free** (#28 claims it free) | stock | V |
| 409 (GUI 465) MONOTONE, 407 (463) MUTED, 636-638 (692-694) VIVID / NATURAL / PORTRAIT, 180 (236) CUSTOM, 457 (513) CUSTOM | Picture Mode names | stock, #27 | V |
| 477 (GUI 533) `# SLOW LIMIT` | only elements 657 and 658 use it: can be renamed in place (24 chars of room per the record) | #76 | V (users), I (length) |
| 419-421 | PEAKING LVL relocation, pointers rewritten | screen aids | V |
| #27 TIDS list GUI 646 (LENS text 590 is PORTRAIT in this table; text 646 = GUI 702 LENS has 2 element hits) and the ISO names | may be in use | #27 | U (D4) |

Longer strings need free block-1 space: not scanned here (U, D5). #58 holds 0x21EFF4-0x21EFFF.

### 4.5 Memory (block 0, cached addresses, all 0xFF in stock unless said)

| Range | Size | Use | Owner |
|---|---|---|---|
| **0x6F4C9000-0x6F4CDFFF** | 20,480 B | relocated element pointer table (5,120 x 4) | #89 |
| 0x6F4CE000-0x6F4CE9FF | 2,560 B | op-52 table copy (160 x 16), stage 1 | #89 |
| 0x6F4CEA00-0x6F4CEDFF | 1,024 B | item to element table copy (255 pairs), stage 1 | #89 |
| 0x6F4CEE00-0x6F4CFFFF | 4,608 B | new element records (96 x 48 B) | #89 |
| 0x6F4C7000-0x6F4C7FFF | 4 KB | #35 | claimed |
| 0x6F4BF000-0x6F4C6FFF | 32 KB | #27 | claimed |
| 0x6F4C8000-0x6F4C83FF | 1 KB | #83 loader (conditional) | claimed |
| 0x6F4C8400-0x6F4C8FFF | 3 KB | not claimed, kept as a gap | - |
| 0x6F4D0000-0x6F4DFFFF | 64 KB | 0xFF, unclaimed; reserve (spill for #89 element records) | free |
| 0x6F32E400-0x6F3300A8 | | screen-5 state table (screen aids) | screen aids |
| 0x6F33B800-0x6F33C800 | | screen-aids items, flags, p3, p4 (v26-sa) | screen aids |

All of 0x6F4C9000-0x6F4DFFFF is 0xFF (V, read). **The whole 0x6F4BF000+ region is only usable if data above the seg A copy end is visible at run time** (copy end imm 0x6F4BE850 at 0x6F1BB0C3). #27 D12 and #35 ask the same question; one camera step answers all three (M0 here). If the answer is no, the contract falls back to option B (section 8, D1).

## 5. Corrections to other specs (V)

| Spec | Claim | Fact |
|---|---|---|
| #27, #50, #51, #66 | element ids 3884-3939 free | in use (table 0x6F4619BA, #76 s6 agrees) |
| #28 | text 456 free | MONOTONE Picture Mode name (code 3) |
| #50 | P1 setting 265 is dormant | read by code at 0x6F386080, 0x6F386156, 0x6F3863C8 |
| #50 | defaults patch address 0x6F49E5BA | table is 0x6F49E3A8 + 4 id (u32) |
| #35 | elements 3495, 3496, 3509-3511 free | referenced by the dial icon switch |
| #30 / #66 / #71 | elements 598-601 are free | dormant but never scanned (#28 D6): they belong to the never-shown row 597 of setting 266 |
| #76 | "no row element id used" | correct for step B; the move to Custom E needs 1 state, a pair, a flag and a list rebuild (this spec) |
| Fn value 2174 | free (some notes) | stock INFO SETTING |
| #77 | "265/279 taken by #50" | 265 is not usable at all; 279 not checked |

## 6. Build plan

Spec names (new, never modify a pinned one): stage 0 `builds/e-p1-v26-menu0.json`, stage 1 `e-p1-v26-menu1.json`, final `e-p1-v26-menu.json`. Base for stage 0: `builds/e-p1-v26-sa-both2.json` (has the PEAKING row used as canary; its ops are not modified, they stay in the merged spec). Builder: new folder `research_notes/E-P1 menu contract/` with `menu.py` (library), `build_menu.py` (the three builds), `features/*.json` (declarative rows), `test/test_menu.py`. Reuse from `research_notes/E-P1 screen aids/build_sa.py`: `build_rows`, `build_row`, `build_list`, `Plan.put/edit`, `parts_from`. Helpers `tools/make.py` apply + verify, `tools/merge_specs.py`.

| Stage | Build | Content | Patch sites |
|---|---|---|---|
| 0 | `e-p1-v26-menu0` | identity copy of the element table to 0x6F4C9000 (post-op image of the base), count 5120 slots, one new element 4708 (identical clone of the PEAKING row, so nothing changes on screen unless the new table fails) | below, rows 1-4 |
| 1 | `e-p1-v26-menu1` | op-52 and item-table copies, library API, one new row from a declarative file (a demo row on an unused item id, no new setting) | rows 5-8 |
| 2 | `e-p1-v26-menu` | #76 SLOW LIMIT to Custom E, text rename, allocation table enforced for the other builders | rows 9-12 |

### Patch sites

| # | Site | Address (block offset) | Stock bytes | New bytes | Label |
|---|---|---|---|---|---|
| 1 | element table cell | 0x6F3ECA80 (0x25B660) | `0C AA 45 6F` | `00 90 4C 6F` (0x6F4C9000) | V cell, I new |
| 2 | element count | 0x6F3ECA84 (0x25B664) | `64 12 00 00` | `00 14 00 00` (5120) | V cell, U reader |
| 3 | table body | 0x6F4C9000 (0x337BE0) | FF x 20,480 | slots 0-4707 = post-op copy of the base table (read from the image, not from the stock BIN), 4708-5119 = 0x6F45A2F0 except new ids | I |
| 4 | element 4708 | 0x6F4CEE00 (0x33D9E0) | FF | exact clone of element 587 (PEAKING row, 6 records, stock at 0x6F3FE498); PEAKING item pair (264, 587) -> (264, 4708) in place: pair at 0x6F461816, element word at 0x6F461818 (0x2D03F8) `4B 02` -> `64 12` | I |
| 5 | op-52 ref | 0x6F3633D8 (0x1D1FB8) | `60 0E 46 6F` | new table address | V |
| 6 | op-52 count | imm8 at 0x6F3633F3 (0x1D1FD3) | `7A` (122) | new count (<= 255) | V |
| 7 | item-table refs | 0x6F365C6B (0x1D484B), 0x6F365C99 (0x1D4879) | `D2 16 46 6F` | new table address | V |
| 8 | op-52 and item body | 0x6F4CE000 and 0x6F4CEA00 | FF | copies + new entries; item copy ends with `{2000,0}` | I |
| 9 | Custom E group | record 0x6F46E960 (0x2DD540): ptr items +4, n +8, ptr flags +12 | `38 E9 46 6F`, `0A 00 00 00`, `4C E9 46 6F` | new lists in a #76 claim, n = 11 | V record, U (11 rows display) |
| 10 | Custom F group | record 0x6F46E984: n 5 -> 4 if the row moves; keep both is the alternative (D6) | | | V |
| 11 | screen 5 state table | descriptor 0x6F477924 (0x2E6504) words | | regenerated by `build_rows` with 1 more state | I |
| 12 | text 477 | block 1 record of text 477 in place | `# SLOW LIMIT` | `MIN SHUTTER` or shorter (fit in place) | I, U (length) |

The pre-existing ops that edit the stock slot table in place (ar5p element 594, #30 600/601, #66, #71, #28 donors) stay valid, because the stage 0 copy is made **after** them (merge order: other specs first, `menu` last). Test T3 compares every id.

## 7. Tests

Unit tests (`pytest`, no camera):

| # | Test |
|---|---|
| T1 | `put_element(id, records)` writes 24 B records, zero end record, pointer in the new table; refuses an id outside the caller's range (A2) |
| T2 | zero features: all non-moved bytes equal the base (A3); moved tables decode to the same lists |
| T3 | for every id < 4708: `new_table[id] == post_op_old_table[id]` (copy fidelity, including slots patched by other specs) |
| T4 | item table copy has the same pairs + sentinel 2000; op-52 copy has 122 + N entries, imm8 = count, count <= 255 |
| T5 | group insert: lists decode to the old list + item, flags have the same length, other groups untouched |
| T6 | text fit: string bytes = 6 + 2 chars <= record length, else a pointer move; refuses overflow |
| T7 | read-back decoder (the `el.py` parser) walks every element of the new build and finds no dangling pointer |
| T8 | allocation table: no id appears twice; every range in 4.5 is 0xFF in the base and disjoint from the claims in `docs/specs/README.md` (parsed) |
| T9 | `tools/make.py apply` + `verify` on all three specs; sha256 of stage 0 is reproducible |

Mutation: no tool for MN10300; for Python use the repo's AST mutator (screen aids precedent: 80 mutants sampled from 377 sites, 77 killed, 3 equivalent) or `mutmut` on `menu.py`. Expect every survivor triaged: a missing test (write it) or an equivalent mutant with the reason. Sites that must be killed: the 4-byte cell writes, the `<=` bounds in T4 and T6, the group list insert, the copy loop. CRAP: threshold 30, derived from `coverage json` function and branch maps; `put_element`, `group_insert`, `copy_table` are the risky functions. The report states the score, survivors and any function over 30 (fix = tests or split, say which).

## 8. Camera test plan (owner)

Photo checks: `tools/photo_check.py` on every shot file; 0 errors.

| # | Step | Pass | Fail means |
|---|---|---|---|
| M0 | Flash `menu0`. Boot. Open every Custom menu (A-K), Shooting menus, Setup, Playback, Live Control, Fn picker. Then Custom A: the PEAKING row (now element 4708) looks and works as before: OFF / R / Ye / W, kept over a power cycle | all screens as on `sa-both2`; the canary row works | new table not read (I: wrong cell), or ids >= 4708 not accepted (U) |
| M0b | Same build: does data above 0x6F4BF000 get read? (the element table itself is at 0x6F4C9000, so M0 passing answers #27 D12 and #35 too) | M0 passes | if the camera hangs at power-on: hold OK at power-on, flash stock |
| M1 | Stage 1 demo row: opens, wraps, value kept over power cycle | as designed | op-52 or item table copy wrong |
| M2 | ALL RESET and RESET1/2 with the demo row set | row returns to its default; other rows as stock | defaults table / bank list wrong |
| M3 | Shoot 5 photos (JPEG + RAW): PEAKING on, ZEBRA on | no marks in files, `photo_check.py` 0 errors | |
| M4 | Stage 2: Custom E shows 11 rows (or the chosen layout); scroll to the last row and back; SLOW LIMIT works as in #76 AT0 | all 11 rows reachable, no wrap bug | U: the stock case is 10 rows (group B); 11 may scroll wrong (D6) |
| M5 | Power cycle with every new row non-default | values kept | tag or default wrong |
| R1-R6 | Regression `docs/camera-checklist.md` rows 1-13, Fn button with each stock value, DIAL FUNCTION menu, Picture Mode menu, movie button, playback | unchanged | |

Recovery: the updater (copy the stock `DCOLYMP/E0689999.BIN` to the card) or hold OK at power-on (V from `bodies/e-p1/NOTES.md`). Every stage is one file on the card; the previous build stays flashable.

## 9. Rollback

Flash the previous build (`sa-both2`, `ar5p`, v25) or stock. The menu contract writes no setting that stock does not know, so a rolled-back camera shows the stored values of the stock settings only. New rows use stock setting slots (no new persistent bytes), so no stale data.

## 10. Decide before build

| # | Item | Options / need |
|---|---|---|
| D1 | Is data at 0x6F4C9000 read at run time? (same question as #27 D12, #35, #83 D1) | camera M0. If no: option B = no relocation: new rows take over existing dormant elements (597-601, 618, 720, 784, plus donors of #28) and the 15-slot limit stays; the library keeps the same API. |
| D2 | Merge order and who runs the copy | `menu` last, from the merged image; builds that touch the old table slots after it are a bug (T3 catches it) |
| D3 | Full reference scan of ids 0-4807 and of dormant elements 597-601 (#28 D6) | before any feature takes a dormant id |
| D4 | Text pool: #27 TIDS (646, ISO names) vs the free pool 539-557 | scan block-1 users |
| D5 | Free space in block 1 for strings longer than the slot | scan before the first rename that does not fit |
| D6 | Custom E with 11 rows: swap with ISO-AUTO SET? keep the Custom F row too? | camera M4, owner |
| D7 | Value records: 275 is a fixed count, a start-up pass hashes them (not read) | take over an unused record; or relocate with `cmp 275` at 0x6F39BBAB (imm32 0x6F4A40A8 there) after reading the hash |
| D8 | Settings: candidates 54, 72, 75, 76, 246, 258 | reader scan; none claimed now |
| D9 | New element ids vs `cmp 4096/4800/4864/4881` sites | trace the four sites (0x6F1A6A62, 0x6F1BB8FD, 0x6F1CCA99, others) |
| D10 | Count cell 0x6F3ECA84 reader | find or prove unused; the build sets it anyway |
| D11 | Fn value 175/176/177 as numbers also used as item ids | harmless I, confirm with #28 camera test |
| D12 | #50 P1 (setting 265) | withdraw: use P0 (RAM only) or an id from 4.1 after the scan |

## 11. README additions (for the coordinator; this spec writes no other file)

Cross-spec clashes:

- **Element ids 3884-3934 are not free** (table 0x6F4619BA reads them); text 456 is MONOTONE; setting 265 is read by code; Fn 2174 is stock INFO SETTING. Specs that list them (#27, #28, #50, #51, #66, #35) are corrected by `issue-89-menu-contract.md` section 5.
- **Element table is full (4,708 ids, no free slot, data follows at 0x6F45F39C).** Every feature that needs a new element id asks #89 for one in 4708-4807 after stage 0; until then only the dormant ids of section 4.2.
- **Seg A tail above 0x6F4BE850** is shared by #27, #35, #83 and #89: one camera step (M0, D1) answers all.

Claimed free space (rows):

| Range | Spec |
|---|---|
| 0x6F4C9000-0x6F4CFFFF (28,672 B: element pointer table 0x6F4C9000-0x6F4CDFFF, op-52 copy 0x6F4CE000-0x6F4CE9FF, item table copy 0x6F4CEA00-0x6F4CEDFF, new elements 0x6F4CEE00-0x6F4CFFFF); reserve 0x6F4D0000-0x6F4DFFFF; no code, no RAM; data cells 0x6F3ECA80 and 0x6F3ECA84 patched; imm32 at 0x6F3633D8, 0x6F365C6B, 0x6F365C99, imm8 at 0x6F3633F3 | #89 menu contract |

## Builds: reproduce and rebuild

Checked 2026-12-09 on the Mac mini: the `make.py` and builder commands below were run and gave the sha256 in the table (the stock
files and the toolchain were already in place). The firmware files stay on that machine in `build/<name>/` (git-ignored, never published); the build spec is all that is needed to make one again.

| Build | Build spec | sha256 of `DCOLYMP/E0689999.BIN` | Pinned | State |
|---|---|---|---|---|
| `e-p1-v26-menu0` | `builds/e-p1-v26-menu0.json` | `33bb5df0d24840ecdcb45ea44feb2adb127595e782c5a204267e477d397e8831` | yes | not flashed alone: covered by the camera pass of `e-p1-v26-menu` (2026-12-10), which contains it; plan `docs/releases/e-p1-v2.7-menu0-test.md` |
| `e-p1-v26-menu1` | `builds/e-p1-v26-menu1.json` | `94b2bcd57666f965d2f93e10788c9b6f28bccd6a5d666bb0b214537bc98c127d` | yes | not flashed alone: covered by the camera pass of `e-p1-v26-menu` (2026-12-10), which contains it; plan `docs/releases/e-p1-v2.7-menu1-test.md` |
| `e-p1-v26-menu` | `builds/e-p1-v26-menu.json` | `468490aed4afe7e75eb8e7091074f375085361bab17fc39b93dbd3cc2b76384d` | yes | **passed on a camera 2026-12-10** (owner: "confirmed"; the steps of all three stages in one flash; 6 JPEGs of the test decode, no photos of the screen); plan `docs/releases/e-p1-v2.7-menu-test.md` |
| `e-p1-v27-probe1` | `builds/e-p1-v27-probe1.json` | `5159187d9e8c6fc80e1b7f3b047f392225d2ceda50f65ba78c23a4121712e426` | no | on a camera 2026-12-09: memory part **passed** (seg A tail loaded); `docs/releases/e-p1-v2.7-probe1-test.md` |
| `e-p1-v27-memprobe` | `builds/e-p1-v27-memprobe.json` | `50d5e852e6a94b72f5a941f1d45aae1f83c54cc60d9601f70d425f4acf0ff10e` | no | never flashed alone; it went to the camera as part of `e-p1-v27-probe1` |

### 1. Firmware from the build spec

Python 3.9+, macOS or Linux; no compiler.

```sh
python3 -I tools/fetch.py e-p1            # the stock file OLY_E_068_1402_0000_0000.BIN into firmware/, sha256 checked
python3 -I tools/make.py builds/e-p1-v26-menu0.json builds/e-p1-v26-menu1.json builds/e-p1-v26-menu.json builds/e-p1-v27-probe1.json builds/e-p1-v27-memprobe.json
```

`tools/make.py` checks the stock file's sha256 and every `expect` byte, writes `build/<name>/card/DCOLYMP/E0689999.BIN` and prints its
sha256, which must equal the table. For a pinned spec it refuses to write anything else.

### 2. The build spec from its sources

No compiler is needed for these (data only).

```sh
python3 -I "research_notes/E-P1 menu contract/build_menu.py" <scratch dir>           # writes <scratch>/e-p1-v26-{menu0,menu1,menu}.json (about 2 min)
python3 -I "research_notes/E-P1 menu contract/build_menu.py" <scratch dir> --write   # the same, and writes the three pinned specs to builds/
python3 -I "research_notes/E-P1 menu memory probe/build_memprobe.py" <out-spec>      # e-p1-v27-memprobe; with no argument it writes builds/e-p1-v27-memprobe.json
python3 -I tools/merge_specs.py --base builds/e-p1-v25.json --name e-p1-v27-probe1 --description "<text>" \
    --take builds/e-p1-v27-ringprobe.json <out-spec> builds/e-p1-v27-ringprobe.json builds/e-p1-v27-memprobe.json   # e-p1-v27-probe1
```

Sources: `research_notes/E-P1 menu contract/menu.py` and `features/*.json` over the base `builds/e-p1-v26-sa-both2.json`;
`build_memprobe.py` over `builds/e-p1-v25.json` with the start-up op of `builds/e-p1-v26-fl08.json`; `e-p1-v27-probe1` is the merge of
the #117 ring probe and the memory probe (204 ops). Compare a scratch result with the committed spec: the `ops` lists must be equal.
