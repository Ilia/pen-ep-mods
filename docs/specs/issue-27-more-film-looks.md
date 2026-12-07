# Spec: issue #27 (FL-21) more than six selectable film looks, build `e-p1-v26-looks`

Written 2026-12-08 from static research. Nothing here is built or camera-tested. Labels: **V** read from the bytes (address given) or from a camera-passed research note (cited),
**I** inferred, **U** needs a camera measurement. "Decide before build" items (section 6) are open choices, not guesses: settle each with the owner before writing code.
Binding input: the owner comments on #27 (plan 2026-12-07 target 2.6; update: 2.5 shipped the one-row Fn PICTURE MODE menu; "stays P2, not in 2.6"; 2026-12-08: card standard decided in
#119, `LOOKS/Lnnnn.LUT`, LUT1 extended after byte 1024). Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420.
Base spec: `builds/e-p1-v25.json` (193 ops, pinned release 2.5). Builds on: #119 (loader7, card standard), #26 (reload), #25 (descriptor fields), #28 (Fn builder), FL-08 / #17 (film name).

## 1. Goal and acceptance

Make more than six film looks selectable in P/A/S/M. The E-P1 has six art processing paths (ART 1-6, "slots"); the ART dial stays at six. More looks come from **re-filling a slot with a
look's tables when the look is picked** (the 2.3 loader already writes slot tables in RAM; the pipeline re-reads them; the loader's cache clear 0x6F1F74F7 makes the change take effect).

| Id | Criterion | Pass if |
|---|---|---|
| AT1 | Many looks | with `LOOKS/L0001-L0030.LUT` on the card, MENU > Picture Mode lists the 6 stock entries and 30 looks (names from the files); the Fn PICTURE MODE menu (2.5) strip lists the same 36 |
| AT2 | Pick applies | picking look k in P/A/S/M gives that look in live view and in the photo; two looks on the same path (slot) give two different results; the choice survives power-off |
| AT3 | Path | each file names the processing path (slot 1-6) it runs on; effects, vignette support and ART 5's black and white follow the path |
| AT4 | Fallback | no card, no `LOOKS/`, bad or missing files: looks 1-6 are the built-in six (as v25); looks 7-30 without a file are not selectable as a look (pick = plain P, no hang) |
| AT5 | Old cards | `ART1-6.LUT` and 2.3-style cards behave as v25 / #119 AT1 |
| AT6 | Regression | `docs/camera-checklist.md` rows 1-13; bursts blocked with any look; stock Live Control (OK) unchanged; `tools/photo_check.py` 0 errors |
| AT7 | Evidence | sha256 of stock and build, log in `bodies/e-p1/NOTES.md`, readings in `research_notes/E-P1 SD loader/looks/README.md` |

Non-goals: new look sections (#119), reload without restart (#26), more than six ART dial positions, a look picker with text in the strip (icons stay), movie mode.

## 2. How stock and v25 work (facts to reuse, do not re-derive)

| Fact | Value | Label |
|---|---|---|
| Picture Mode = setting 174, prm 0x9481, 1 byte. Value record `{174\|0x80<<16, values, codes, n \| width<<16}` at **0x6F4A4328** (offset 0x312F08). v25: values 0x6F330600 (12 x 64 B), codes 0x6F330900 (12 x u32), n 0x300, width 0x40. Count = n / width (0x6F3955A7). Code = codes[index of value] (0x6F39BCD9) | V (v25 block 0 read back) |
| Shooting-menu row: op-52 entry 0x6F461040 `{174, list, count, key fn 0x6F36331E}`, v25 list 0x6F330930, count 16; 12-byte records `{u16 kind, 0, u32 code, u32 element}`: kind 1 = code to value element, kind 22 = names of sub-values | V |
| Pop-up: element 363 (pointer slot 0x6F45AFB8) -> v25 0x6F3309F0, 46 records of 24 B for 12 values. Header `{21,62}`, title, 12 slot records `{8,43,150,y,idx,2,5,..}`, 6 pairs (slot + arrow for the stock six), 6 extra slot records, 12 name records `{8,45,216,y,GUI,5,idx,2,..}`, `{21,52}`, zero. Page size 5 (field 6), y = 38 + 32 (idx mod 5). No count field in the header | V |
| v25 camera: 12 entries, 3 pages, pick and keep across power-off | V (camera, 2.3-2.5) |
| **Route A getter stub** 0x6F1B2200 (102 B, offset 0x20DE0): `call [d2,d3],12`; tag 0x9481: value >= 7 -> 2 (NATURAL); tag 0xC011 in modes 3-6: `add -7; cmp 6 (byte at 0x6F1B223B); bcc keep-mode`, then `movbu (d0,0x6F1B2260)` = art code. Table 0x6F1B2260 = `46 45 47 48 4A 49` (70 69 71 72 74 73). Free after 0x6F1B2265 | V (disassembled) |
| 14 getter calls redirected to the stub (9 for 0xC011, 5 for 0x9481), list in `E-P1 art filters in PASM/README.md`; the per-slot settings stub 0x6F1B4000 calls it too and maps code -> slot with `C2S` 0x6F1B3980 | V |
| Slot descriptors DESC 0x6F1B4100, 6 x 44 B `{file, curve, curve2, wheel, matrix, wb, settings row, vignette record, name buf, text entry, stock ptr}`. `COPY`..`DONE` in `loader6.s` writes each section to the cached and uncached alias | V |
| Cache clear `call 0x6F1F74F7,[],4` (three caches 0x601F665C/70/84); "tables written in RAM after boot are used by the next shot" | V (code; camera 2.3 stage 2 and rc2 order test) |
| Text table: entry for text id t = RAM `0xAFE8F234 + 16 t` (GUI id = t + 56); word 0 points to `{u16 n, u16 1, n x UTF-16, u16 0}`. ART names use ids 58-63 (GUI 114-119). The loader overwrites the pointer only over the stock English pointer | V (FL-08 / #17 notes; DESC +36/+40) |
| **Strip enable flags: 30 entries.** Setter 0x6F36256C (`cmp 30,d2; bge` = ignore), getter 0x6F36257E (`cmp 30,d1; bge` -> returns 1 = enabled). Array at RAM 0x6023F383. So the "native 30" is the grey-flag array; a value at index >= 30 is still listed and is never greyed. The strip draws the item's value-list count, 7 visible, scroll offset u16 | V (disassembled) |
| Fn menu (v25 option C) data blob: 0x6F332600-0x6F332A67 (op 0x1A11E0, 1,128 B). Element 4003 (column cell, 0x6F332840) lists: 0x6F332770 (codes 0-6 -> picture-mode icons), 0x6F332788 (7-12 -> tile 0x409), 0x6F3327A0 (7-12 -> art icons 0x544-0x549), `n` = 6 each. Element 593 (strip + text, 0x6F3328E8): 3 x `{8,189}` + 3 x `{8,191}` pointing at 0x6F3327B8 / 27D4 / 27F0 (each `{0x33,0x16}` + pairs), `{8,185}` value text n 13, list 0x6F33280C (`{0x33,0}` + code -> GUI: 0-6 stock names, 7-12 -> 117 114 116 118 119 115). A code with no list entry draws nothing | V |
| Burst block (v25 op 0x1A23E0, 2,200 B at 0x6F333800): rule entry 2053 pointer 0x6F48F80C, count 66 (0x6F48F810); 12 pm rules (7-12 x anti-shock 0/1) + 6 ART rules + stock; dependency table copy with `{174 -> 2053}`, bound `cmp 46 -> 47` at 0x6F3957C7 / 0x6F3957CA, imm32 0x6F3957B3 | V |
| Element pointer table 0x6F45AA0C, ids 0-4707; descriptor `{0x6F45AA0C, 4708}` at 0x6F3ECA7C. Free ids (empty element): 0, 536, 537, 1239-1244, 3884-3934, 4003, 4005, 4014. 536, 537, 1241-1244 are v25's six value elements; 1239/1240 peaking; 4003 option C; **3884-3934 are read by table 0x6F4619BA (not free, #28 spec)**. No 30 free ids | V (scan) |
| RAM restored at every reset: 0x6F1A0000-0x6F34A000 (reset code 0x6F1915BC). Stock data image 0x6F342000-0x6F346660 is copied to RAM 0x6018E0A0 at reset | V (stage-0 note; disassembled 0x6F191624) |
| Loader runs once in the mov task (hook 0x6F52FB4E, stack 2,368 B); card mounted = u16 0x602090CC != 0; run-once flag 0xAF1B3920 | V |

## 3. Design

### 3.1 Data model

- A **look** is a validated LUT1 file image (722 B used, bytes 0-721) plus a path. Looks are numbered 1..NLOOK (NLOOK = 30 proposed, D1) **in the order files are found** (as #119: a rejected file
  consumes its number or not, D2 of #119). Look k is Picture Mode value 6 + k (values 7..36). Code = value (as v25).
- **Look store** (RAM, only ever touched through the uncached 0xAF alias, like the v22 state bytes): record stride **736 B** `{722 B file image, u8 valid, u8 path 1-6, 12 B spare}`.
  Records 0-19 at 0x6F346660 (R1, to 0x6F349FDF), records 20-25 at 0x6F340C00 (R2, to 0x6F341D3F), records 26-29 at 0x6F1B4C00 (R2b, to 0x6F1B577F). Address function: a table `ADDR[30]` of u32 record addresses in R3 (120 B; written by the builder, any layout works). The old R2 0x6F340000-0x6F340BFF is taken by #116, #33 and #34.
- **Built-in looks** = records 0-5 pre-filled **by the builder** from the six slots of the patched v25 image (curve, curve2 (equal to curve in ART 5, V), wheel, matrix, WB, no vignette, settings
  0x80, name from the English labels, `valid` 1, `path` k). So a camera with no card has the six v25 looks and the loader needs no snapshot code. Records 6-29 start `valid` 0.
- **Look tables** in R3 0x6F33C800-0x6F33CFFF (2 KB, 0xFF in stock): name records for the 30 look text entries (30 x 40 B), `TIDS[30]` (text ids), `CUR[6]` (look now in each slot, 0xFF = unknown),
  `READY` byte, `NFOUND`. The art-code table moves/extends at 0x6F1B2260: `TBL[30]` = art code of look k's path or 0xFF (written by the loader).
- **Path** of a file: proposal byte 705 of the LUT1 block (reserved, V: `loader6.s` never reads it; value 1-6, 0 = default `((ord-1) mod 6) + 1`, so files 1-6 of an old card go to slots 1-6 exactly as in #119).
  D2 decides where the path lives (byte 705, the PLX1 OEMPROFILE section when published, or the file-number rule only).

### 3.2 Flow

```
boot (loader7 + changes):  scan Lnnnn up to LSCAN (D1 of #119), accept up to NLOOK files:
    validate (loader7 unchanged) ; copy 722 B to rec(ord) ; valid = 1 ; path = byte 705 or default ; TBL[ord] = ARTCODE[path-1]
    for ord <= 6 (legacy rule, = #119 AT1): APPLY(ord, path) ; CUR[path-1] = ord      # slot gets the file, as v25
    for every look: build its name record from file bytes 706.. (or "--" when invalid) ; point its text entry (always, any language)
    clear caches ; READY = 1
pick (route A stub, tag 0xC011, modes 3-6, Picture Mode value v >= 7):
    i = v - 7 ; if i >= NLOOK or !valid[i]: return the mode (plain P/A/S/M, no look)
    s = slot of TBL[i] (C2S) ; if CUR[s] != i: APPLY(i, s) ; CUR[s] = i       # lazy: runs in the image-side reader, before the pipeline uses the tables
    return TBL[i]
APPLY(i, s): the COPY..DONE block of loader6 with the source base = rec(i) instead of BUF, destination = DESC row s, then name of slot s, then call 0x6F1F74F7
```
Why lazy in the stub and not in the Picture Mode setter: the stub is already on every path that reads the mode (live-view start, every shot, WB, per-slot settings, FL-08 / #17 name), so
(a) a value restored from the saved setting at power-on, a menu pick, the Fn menu, Live Control and My Mode all take the same path; (b) the tables change just before the pipeline reads them;
(c) no hook in the UI task. Cost: APPLY runs in whichever task reads the mode (mov task for live view, still ctx builders): U, camera step C6.

### 3.3 Patch sites (all in block 0; new spec forks `e-p1-v25.json`; `expect` of every new range = 0xFF, checked 2026-12-08 on v25 and ar5p)

| # | Address (offset) | v25 / stock -> new | Size / budget |
|---|---|---|---|
| 1 | 0x6F1B223B (0x20E1B) | byte `06` (cmp 6) -> `1E` (30) | 1 B |
| 2 | 0x6F1B223F-0x6F1B2248 (0x20E1F) | `fcdc60221b6ff400ca03` (`mov 0x6F1B2260,a0; movbu (d0,a0),d0; bra 0x6F1B224A`) -> `dc`+rel32 `jmp STUB2` + 5 x `cb`; STUB2 ends with `jmp 0x6F1B224A` (the `ret [d2,d3],12`), or `jmp 0x6F1B2249` (`mov d3,d0`: keep the mode) for an invalid look | 10 B |
| 3 | 0x6F1B2260 (0x20E40) | 6-byte art table -> `TBL[30]`: `46 45 47 48 4A 49` + 24 x `FF` | 30 B, 0x6F1B2260-0x6F1B227D |
| 4 | **STUB2, APPLY** at 0x6F1B2600 (0x211E0) | 0xFF -> new code: `STUB2` (valid/CUR test, calls APPLY, returns TBL[i]) about 70 B; `APPLY` about 380 B (loader6 `COPY`..`DONE` with a base register and the slot name rule of #26 P2) | <= 1,536 B, range 0x6F1B2600-0x6F1B2BFF (0x6F1B2C00-0x6F1B2FFF stays free) |
| 5 | loader op 0x6F1B3000 (0x21BE0) | v25 op 94 (1,075 B) / #119 loader7 -> `loader8`: scan to NLOOK, store copy, path, names, boot APPLY calls; `COPY` block removed (it moves to APPLY) | net about +250 B; the 2,048 B limit of #119 / #26 holds if APPLY lives at item 4 |
| 6 | R1 0x6F346660 (0x1B5240) | 0xFF -> records 0-19 (records 0-5 built-in, 6-19 `valid` 0) | 14,720 B, ends 0x6F349FDF |
| 7 | R2 0x6F340C00 (0x1AF7E0) and R2b 0x6F1B4C00 (0x237E0) | 0xFF -> records 20-25 and 26-29 | 4,416 B ends 0x6F341D3F; 2,944 B ends 0x6F1B577F |
| 8 | R3 0x6F33C800 (0x1AB3E0) | 0xFF -> name records, `TIDS`, `CUR` = FF x6, `READY` 0, `NFOUND` 0 | about 1,470 B of 2,048 (adds `ADDR[30]`) |
| 9 | static menu data at **0x6F4BF000** (0x32DBE0, read-only, 0xFF in stock, no real reference: only ASCII look-alikes, scanned) | values 36 x 64 B = 2,304 (codes 1-6 copied from stock 0x6F4A2AA4, then `{7..36}` + 60 zero bytes); codes 36 x u32 = 144; op-52 list 40 records = 480; pop-up 118 records = 2,832; row-name element + its `{51,0}` list about 230; strip lists 3 x 4003 + 3 x 593 + text list about 1,050; burst rules/conds/dependency about 4,900 | about 12 KB, range 0x6F4BF000-0x6F4C1FFF, cap 0x6F4C6FFF (U: first new data above 0x6F34A000, see D12; fallback = the RAM holes of section 5) |
| 10 | 0x6F4A432C / 30 / 34 (0x312F0C / 10 / 14) | values / codes pointers and `n` 0x300 -> new pointers, `n` = 36 x 64 = 0x900 | 10 B |
| 11 | 0x6F461044 / 48 (0x2CFC24 / 28) | op-52 list ptr, count 16 -> new list, count 0x28 (6 + 30 + 4 records) | 8 B |
| 12 | 0x6F45AFB8 (0x2C9B98) | element 363 pointer -> new pop-up | 4 B |
| 13 | element 593 / 4003 records inside the option-C blob (op 0x1A11E0, new bytes only; `expect` unchanged) | list pointers x 9 and `n` fields: 4003 lists B/C `n` 6 -> 30 (list C may stay 6), 185 text `n` 13 -> 37 (I: highest code + 1) | 9 x 4 B + 3 x 2 B |
| 14 | rule entry 0x6F48F80C / 10 (0x2FE3EC / F0) | pointer 0x6F333800 -> new rules, count 66 -> 114 | 6 B |
| 15 | imm32 0x6F3957B3 (0x204393) | dependency table 0x6F333D40 -> new copy in the static data (still 47 entries, `{174 -> 2053}`) | 4 B |
| 16 | text entries of 30 new ids | **runtime**: the loader writes `0xAFE8F234 + 16 t` word 0 | 30 pointers |
| 17 | version digit 0x205E0 | `mov 0x35` -> `0x36` (or the owner's digit) | 1 B |
| 18 | v25 ops dropped | the route A menu-data ops 0x19F1E0-0x19FB10 (2,400 B) and the burst op 0x1A23E0 (2,200 B): replaced by items 9-15 | frees 0x6F330600-0x6F330F5F and 0x6F333800-0x6F334097 |

Unchanged: DESC (0x6F1B4100), settings stub 0x6F1B4000, vignette stubs, the 14 getter redirects, FL-08, the Fn builder, Live Control (stock), the Fn PICTURE MODE menu code (R, H, GATE, BODY).

### 3.4 New text, menu and element entries

| Item | Value | Label |
|---|---|---|
| Look names | 30 text ids `TIDS[k]`: **47 ids have no u16 in any element record** (conservative scan): 501, 572, 646, 1076-1078, 1904-1906, 1912-1915, 1919-1922, 1928, 1929, 1932-1938, 1945, 1947, 1948, 1984, 1993, 1996, 2012, 2143, 2262, 2263, 2265-2271, 2273, 2275, 2277, 2934. Code immediates not scanned. Pick 30 in D6 | I (U for code uses) |
| Names in other languages | the loader writes the English table entry only (as 2.3): other languages show their own stock string for that id | V (policy, README "English menus only") |
| Row value text | one shared element `{8,185}` bound to item 174 with the full `{code -> GUI}` list (codes 0-36), used by every kind-1 op-52 record of codes 7-36. v25 needs 6 element ids (536, 537, 1241-1244) for 6 values; 30 are not available. One id from that six (1241) stays, the other five return to empty | **U** whether `{8,185}` draws inside the menu row (D7); fallback = no value text for codes > 12 |
| Pop-up | 118 records: header, title, 36 slots (idx 0-35), 6 stock pairs (slot + arrow), 30 extra slot records without arrow, 36 names, end, zero; 8 pages of 5 | I (record rules as v25); U pager with 8 pages |
| Strip / column lists | codes 7-36 -> tile 0x409; art icons 0x544-0x549 only for codes 7-12 (dynamic path, D8) | I |
| Absent look name | `--` | D3 |

### 3.5 Build

Spec `builds/e-p1-v26-looks.json` (new; never edit another spec). Written by `research_notes/E-P1 SD loader/looks/build_looks.py` (pattern of `E-P1 screen aids/build_sa.py` and `a2_spec.py`):
loads `builds/e-p1-v25.json`, asserts every `expect`, drops the ops of item 18, replaces the option-C blob bytes for item 13, adds items 1-17, extracts the six built-in records from the
patched v25 image through the DESC pointers, generates values / codes / op-52 / pop-up / lists / rules from one parameter `NLOOK` (default 30; 12 gives a small first build, D1), writes the spec with no pin.
Assembler sources `apply.s`, `stub2.s`, `loader8.s`; `release-2.3/fix6.py` style fixups. Merge order: #119 loader7 first, then #26 gate, then #27 (D9).

## 4. Dependencies and clashes

| With | Effect |
|---|---|
| #119 (card standard) | #27 needs `Lnnnn` scan beyond six (`LSCAN` 40 proposed in #119 D1 covers 30 files plus gaps) and the 4,096 B boot buffer 0x6F1B7000; `loader8` is #119's `loader7` with the section 3.3 item 5 changes; **D2 here** needs the PLX1 layout (#119 D0) only if the path goes there |
| #26 (reload) | a reload re-runs the loader: it must refill the store, set `CUR` to FF and `READY` 0 first; the name rule P2 of #26 moves into APPLY. #26's gate stays in `C` |
| #25 (ART slot limits) | #25 changes eight DESC pointer fields (matrix, WB) and the matrix / WB records at 0x6F1B2500-0x6F1B25BF; APPLY writes the sections through the DESC fields, so it follows #25 automatically. **#27 must not move DESC** (it does not). #25 holds 0x6F1B2300-0x6F1B25FF: APPLY starts at 0x6F1B2600 |
| #28 / #30 / #66 (Fn builder) | no overlap: the Fn PICTURE MODE value 174 and its menu code stay; only the strip lists inside the option-C blob change (section 3.3 item 13). If #28 relocates the blob the pointer edits move with it |
| FL-08 / #17 / #65 | read the name or the art code through the stub: they follow the look because APPLY sets the slot's name entry before the stub returns |
| #10 / #41 / #49 (0x6F1B5F00-0x6F1B6CF0), #117, #69, #68, #67, #32, #29, #30, #31, #76, s0 (0x6F334200+) | no byte overlap with the ranges in section 5 |

## 5. Free-space claim (checked 2026-12-08 against `docs/specs/*.md`, all `builds/*.json` ops, and a 32-bit reference scan of ar5p; all ranges 0xFF in v25 and ar5p)

| Range | Use | Reference scan |
|---|---|---|
| 0x6F1B2600-0x6F1B2BFF | STUB2, APPLY (<= 1,536 B) | none (the only hits are rel16 look-alikes at 0x6F1ACB0F, 0x6F1AD346, 0x6F1B0C30, 0x6F1B0D28 inside other instructions) |
| 0x6F1B2260-0x6F1B227D | `TBL[30]` (extends the v25 table; 0x6F1B2266 on is 0xFF) | none |
| 0x6F346660-0x6F349FDF | look records 0-19 | one immediate: the reset code's size computation 0x6F191626 = `0x6F346660 - 0x6F342000` (not a data use) |
| 0x6F340C00-0x6F341D3F | look records 20-25 (#116 0x6F340000-FF, #33 0x6F340400-7FF, #34 0x6F340800-BFF are below it) | none |
| 0x6F1B4C00-0x6F1B577F | look records 26-29 (after rc5's flag 0x6F1B4AA0; #10/#41/#49 start 0x6F1B5F00) | none, no build op overlaps |
| 0x6F33C800-0x6F33CFFF | name records, ids, state | none; **#117 starts at 0x6F33D000** |
| 0x6F4BF000-0x6F4C6FFF (<= 32 KB, about 12 KB used) | static menu data | none (ASCII look-alikes only) |
| 0x6F33DC00-0x6F33DFFF (1 KB) | spare, unclaimed (#117 ends 0x6F33DBFF, #69 starts 0x6F33E000) | none |

Not used: 0x6F33E000-0x6F33FFFF (#69, #68, #32, #29), 0x6F338000-0x6F3397FF (#67), 0x6F1B7000-0x6F1B7FFF (#119). The run 0x6F33A28A-0x6F341FFF is mostly claimed; only 0x6F340C00-0x6F341FFF is free (checked against the README table 2026-12-08 after #116, #33, #34).
NLOOK = 20 would fit R1 alone (14,720 B) and free R2 and R2b.

## 6. Decide before build

| # | Decision | What decides it |
|---|---|---|
| D1 | NLOOK: 30 (two store runs) or 20 (R1 only) or 12 (first camera build). Also LSCAN | owner; boot cost, camera step C2 |
| D2 | Where the path lives: LUT1 byte 705 (proposal), PLX1 OEMPROFILE (layout not published, #119 D0), or no field (path = `((ord-1) mod 6)+1`) | owner / PENluts |
| D3 | Absent looks 7-30: list shows `--` and a pick gives plain P (proposal) or the list is built for exactly the files found (static: needs one build per N) | owner |
| D4 | ART dial after a pick: slots keep the last applied look (owner plan, this spec) or each slot is restored to its boot look when ART is entered (needs 6 boot images, 4.4 KB, and a read of C2S in the stub) | owner |
| D5 | Names in other languages: English only (as 2.3) | accepted in README; confirm |
| D6 | The 30 text ids (section 3.4), after a scan of code immediates for the candidates | implementer, 1 hour |
| D7 | Row value text through one shared `{8,185}` element, or fewer looks, or none in the row | camera step C3 |
| D8 | Strip and column icons for codes 13-36: tile only (proposal) or the art icon of the default path | owner |
| D9 | Merge order and who owns the loader op (#119, #26, #27 all edit 0x6F1B3000-0x6F1B37FF) | coordinator |
| D10 | Pick-time failure: look k valid but its path slot has a different effect (ART 2 glow, ART 5 grain) - accepted by design (AT3) | owner |
| D11 | Apply trigger: lazy in the stub (proposed) or the setter 0x6F39524F (UI task) | camera step C6 |
| D12 | Static data in 0x6F4BF000 (flash-resident, read-only) or in RAM holes (R4 + 0x6F1B2C00-0x6F1B2FFF + 0x6F332000-0x6F3325FF: 3 KB, not enough for N = 30) | owner; camera step C1 |
| D13 | The ART 5 look in P with no file: built-in TRI-X (record 5, curve = curve2 in v25, V) | none |

## 7. Test plan before the camera

1. Builder `build_looks.py` + pytest `test_build_looks.py`: op set = v25 ops minus item 18 plus items 1-17; every `expect` asserted; ranges inside section 5; `valid` / `path` of records 0-5; the six built-in records
   decode back to the v25 slot tables (curve, wheel, matrix, WB) byte for byte; value / code / op-52 / pop-up generators for NLOOK = 6, 12, 30 (counts, idx, page y values, `n` fields);
   rule count 48 + 6 + 2 NLOOK; `python3 -I tools/make.py builds/e-p1-v26-looks.json` differs from stock only at the listed sites.
2. Simulator (`mn10300-elf-run`, rig of `E-P1 2.6 stage 0/test/` and #119): fake `0x6F1BC9E7`, `0x6F1F74F7`, `0xC011`/`0x9481` getter `0x6F1C0401`. Cases: APPLY(i, s) writes the same bytes as the loader6 `COPY` for the same file (differential test, all sections and flag combinations); stub returns TBL[i]; plain mode for invalid / out-of-range i; CUR logic (no second APPLY for the same look; APPLY when another look took the slot); names; d2/d3/a2/a3/sp preserved; no write outside DESC data, R3 and the caches; record address function at i = 19, 20, 29.
3. Mutation: throwaway mutator over `stub2.s`, `apply.s`, `loader8.s` (every branch flip, every constant including 736, 20, 30, 0x1E, drop each test) against the simulator tests; `mutmut` over the builder (`tools/pyproject.toml`). Report score and every survivor as a missing test or an equivalent mutant.
4. CRAP, threshold 30: asm split into `stub2`, `apply`, `copy_sections`, `name_slot`, `rec_addr`, `store_copy`; each complexity <= 10 and every branch covered; builder functions measured from the coverage map.
5. `python3 -I tools/release_check.py` for the new build.

## 8. Camera test checklist (owner; Picture Mode to a stock entry before flashing; flash with OK held; one build at a time)

Set up: English, RAW+JPEG, tripod, fixed light. Card A: `L0001-L0030.LUT`, 30 distinct names and curves, paths cycling 1-6, two files with a vignette, one with path 5. Card B: `ART1-6.LUT`. Card C: no `LOOKS/`.

| # | Do | Pass if |
|---|---|---|
| C1 | Flash the build; FIRMWARE; no card: MENU > Picture Mode | BODY digit; list has the stock six + 30 entries (6 names, 24 `--`); 8 pages scroll; picking looks 1-6 gives the v25 looks (compare a photo with v25) |
| C2 | Card A at power-on; time power-on to live view (phone 240 fps) against v25 | all 30 names in the pop-up and the row (D7); start-up delay < 0.5 s more than #119's (else lower LSCAN / NLOOK) |
| C3 | Pick looks 7, 13, 19, 25 (same path); then 8, 14 | row text shows the name (D7); live view changes when the menu closes; each photo shows its own look; two photos of one scene differ as the files say |
| C4 | Pick one look per path 1-6 (looks 1-6 and 25-30); shoot RAW+JPEG | path 2 glow and path 5 mono / grain follow the path; names in EXIF (FL-08, if merged) and on the overlay (#17) follow the look |
| C5 | Fn = PICTURE MODE (2.5): Fn, scroll the strip, `<` `>` through 36 | 7 visible, arrows, name above the strip, live view follows; the last six entries (strip index 30-35 = looks 25-30, beyond the 30 grey flags: never greyed) show and select; exits as 2.5 |
| C6 | Pick a look while live view runs, and during a half-press, in A, S, M; 20 times alternating looks | no hang, no mixed look inside one photo, `tools/photo_check.py` 0 errors |
| C7 | **Super Control Panel** (the settings grid screen; U which button opens it on this body) with Picture Mode = looks 1, 6, 7, 30 (codes 7, 12, 13, 36) | no hang, no reboot; record what the Picture Mode cell shows (U since v23) |
| C8 | Power off and on with look 25 chosen | look kept; first live view and first photo show look 25 |
| C9 | Drive: sequential greyed with looks 1, 7, 25, 36; a stock mode lets it back; burst with a stock mode works | as v25 |
| C10 | ART dial 1-6 after C3-C4 | slot names and looks = last applied (D4); every slot takes a photo |
| C11 | Card B, then card C | as v25 / AT4; looks 7-30 give plain P, no hang |
| C12 | Checklist rows 1-13; OK-held updater still runs (flash v25 back) | all pass |

## 9. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| Pop-up pager with 8 pages, or `{8,185}` in the menu row, do not work | list not scrollable / blank row text | U (C1, C3) |
| Super Control Panel or another UI switch on the Picture Mode code indexes a table for codes 13-36 | wrong cell, or a crash | U (C7); v23-v25 never tested SCP with codes 7-12 |
| APPLY runs in the mov or still-ctx task while the pipeline reads | one frame with a mixed look | I; same pattern as the loader (boot) and #26 |
| Stack of the calling task too small for APPLY (about 40 B plus the cache clear) | hang at the first pick | U (C6) |
| Data above 0x6F34A000 not read as expected | menu data missing | U (C1), D12 fallback |
| Stored Picture Mode 13-36 on stock or older firmware: c37 table 0x6F302FE8 has 8 entries and reads code bytes | wrong colour processing | I; README already says set a stock entry before flashing other firmware |
| Boot time: up to 30 reads, 30 validations and 30 copies of 736 B | late first live view | U (C2) |
| Two tasks run APPLY together | identical bytes written twice | I |

Rollback: hold OK at power-on with v25 (or stock) alone in `DCOLYMP`; the loader sits after the update decision 0x6F1BB018 (V). Set Picture Mode to a stock entry before flashing other firmware.

## 10. Effort

L. Builder and generators are mechanical (reuse `a2_spec.py`); the loader rework and APPLY are about 700 B of new assembly with a simulator rig that already exists; the unknowns (pager, row text, SCP codes, task context) need
four camera steps (C1, C3, C6, C7). Stage it: first build NLOOK = 12 (looks 1-12: two looks per path, tests APPLY and the stub without the pager and the 30-array questions), then NLOOK = 30.

## 11. For `docs/specs/README.md` (the coordinator adds these; this spec writes no other file)

Clash index:
- **#27 uses the loader op 0x6F1B3000-0x6F1B37FF together with #119 and #26** (loader8 = loader7 + gate + store; APPLY at 0x6F1B2600). Merge order #119, #26, #27.
- **Route A stub 0x6F1B2200: byte 0x6F1B223B (cmp 6 -> 30), jump at 0x6F1B223F, table 0x6F1B2260 (6 -> 30 B).** Any spec reading the table (FL-08, #17) reads art codes only; the table is runtime-written by the #27 loader.
- **Picture Mode value record 0x6F4A4328, op-52 0x6F461040, element 363, burst entry 0x6F48F80C (count 66 -> 114), dependency imm 0x6F3957B3:** #27 replaces v25's route A menu-data ops and burst op; nobody else may edit them.
- **Option-C blob 0x6F332600 (element 593 / 4003 list pointers):** #27 edits 9 pointers; #28 / #30 / #66 must not move the blob without the same edits.
- **PICTURE MODE codes up to 36:** every spec that draws or tests the Picture Mode code (#17, #65, #49) must accept 7-36.

Claimed free space (add to the table):

| Range | Spec |
|---|---|
| 0x6F1B2260-0x6F1B227D, 0x6F1B2600-0x6F1B2BFF | #27 more film looks (art table, APPLY / STUB2) |
| 0x6F346660-0x6F349FDF, 0x6F340C00-0x6F341D3F, 0x6F1B4C00-0x6F1B577F (look store, accessed uncached) | #27 more film looks |
| 0x6F33C800-0x6F33CFFF (names, ids, state) | #27 more film looks |
| 0x6F4BF000-0x6F4C6FFF (about 12 KB used, read-only menu data) | #27 more film looks |
