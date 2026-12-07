# Spec: issue #35, additional dial assignments (CT-08): `e-p1-v26-dialx` (data only, no code)

Issue: https://github.com/Ilia/pen-ep-mods/issues/35 (CT-08, with the acceptance criterion folded in from #37 / CT-10). Date 2026-12-08. Static research, nothing built, nothing flashed.
Related: #34 (button + dial combinations, hooks the dial handler entries, `issue-34-button-dial-combos.md`), #117 (lens ring posts the same dial events, `issue-117-lens-ring-aperture.md`), #28 (Fn builder; not needed here), #67-#70 (manual lens; the "free dial in M" case).
Labels: **V** read from the bytes (address given), **I** inferred, **U** needs a camera measurement or an owner choice.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Stock = `firmware/OLY_E_068_1402_0000_0000.BIN`, unpacked block 0 (`build/OLY_E_068_1402_0000_0000/b0.bin`).
"Decide before build" items (section 9) are open choices, not guesses.

## 0. Verdict

**Feasible for P, A and S as a data-only edit; M only as an opt-in row; effort M.** The stock camera already has DIAL FUNCTION (Custom Menu B): per mode a stored pair (dial 1 function, dial 2 function) in settings 107-114, and a dial engine that is generic over "items" (ISO, WB, exposure compensation, ...). The menu lists only a few pairs per mode. This spec adds pairs by appending rows to four menu tables and re-pointing them. **No code, no hook, no new setting, no new menu row.** The three dial-handler entries and the lookup 0x6F3B9042 are not touched (so no clash with #34). The one thing that cannot be settled from the bytes is whether the generic engine really behaves for ISO / WB as it does for exposure compensation (I from the shared switch case, V code); the first camera step (stage 1) decides.
"Free dial in M" does **not** exist on the E-P1 as hardware: there are two dial inputs and M uses both (shutter + aperture). The only free dial in M is the aperture dial with a no-contact lens, where it does nothing in stock. That is offered as opt-in M rows (D2). A third input in M needs a modifier button: #34.

## 1. Goal and acceptance (from the issue)

Expose compatible extra dial assignments by mode, including a free dial in M where available; keep normal exposure controls reachable. Original assignments preserved (CT-10): with the feature unused every dial behaves as stock and the stock DIAL FUNCTION choices keep working; a new action is an opt-in choice only.

| Id | Criterion (issue AT) | Pass if |
|---|---|---|
| AT1 | P/A/S/M, electronic lens and no-contact lens, both directions, default reset; no orphaned exposure control, no wrong increment | camera steps 1.2-1.10 |
| AT2 | Invalid / unavailable inputs and incompatible contexts: no partial state update, hang or unrelated setting change; baseline available when disabled | steps 1.11-1.14 and the rollback step 1.16 |
| AT3 | Regression (`docs/camera-checklist.md` rows 1-13, P/A/S/M, ART, menu, playback, capture, power cycle, file decoding) | step 1.15 |
| AT4 | Evidence: stock / build sha256, inputs, expected vs actual, limits | `research_notes/E-P1 dial functions/README.md`, `bodies/e-p1/NOTES.md` test log |
| CT-10 | Stock assignments preserved; new action opt-in | section 3.4 rule; tests T3, T4 |

Non-goals: movie changes, new menu rows, new settings (FR2), code hooks, LUT authoring actions, Fn / arrow buttons (#28, #29), button + dial combinations (#34), shutter-in-A or ring features (#117).

## 2. How stock works (facts to reuse, do not re-derive)

### 2.1 Dial events and the function lookup

| Fact | Address | Label |
|---|---|---|
| Dial events 0x02030040, 41, 42, 43; hardware channels 0 and 1 feed 0x40 and 0x41 (#34) | table 0x6F2DC254, poller 0x6F1C0F9C | V (from #34 / #117) |
| Live-view main state table: records `{event, 1, handler, 0}` at 0x6F4B3CBC; handlers 0x6F3BE84C / 5D / 6E / 7F all call 0x6F3BE890(event) | 0x6F4B3CBC | V |
| 0x6F3BE890: `cur = get 0x6023FDCC` (0x6F37A216; 2000 = no item selected), mode = `get(35)`, **function id = 0x6F3B9042(mode, event)**, `0x6F37B0AF(fn)` (disabled flag, 0 = usable). If `cur` is a dial item (0x6F37E058) the event steps `cur` (0x6F37AA6B). Otherwise it selects `fn` through 0x6F3B8DA0 -> 0x6F37A341 (the same call Live Control uses), then steps it with the event (0x6F3BE949 `call 0x6F37AA6B`) | 0x6F3BE890-0x6F3BE97B | V (code), I (meaning) |
| 0x6F3B9042 maps `(mode, event)` to a setting id with two `{u16 mode, u16 setting}` lists, then returns `get(setting)` = the stored function id. Events 0x40 / 0x42 use 0x6F4B15C4: P 107, A 111, S 109, M 113, 58 -> 2000, movie 76 -> 107, 77 -> 111, else 2000. Events 0x41 / 0x43 use 0x6F4B15E4: P 108, A 112, S 110, M 114 | 0x6F3B9042-0x6F3B90B0 (call sites 0x6F3B9092 / 0x6F3B90A1 load 0x6F4B15C4 / 0x6F4B15E4) | V |
| The reader 0x6F37DF6F(item) ("is item the dial item of this mode") reads settings 107-114 by number and compares with the item; it does not assume a set of values. Modes 34 / 59 use setting 64 as the mode, 58 means item 4 only | 0x6F37DF6F-0x6F37E050 | V |
| Direction: setting 364 == 16 reverses the dial for functions 4 and 5 (and 2122 with 0x43) only | 0x6F37AF53 (from #34) | V (from #34) |
| Settings 107-114: prm tags 0x8D62, 8D72, 8D82, 8D92, 8DA2, 8DB2, 8DC2, 8DD2 (u16), defaults 123, 123, 5, 5, 4, 4, 5, 4 (P 107/108, S 109/110, A 111/112, M 113/114) | info table (scratch `ep1-menu/info.txt`) | V |

### 2.2 Function ids and what they are

| Fact | Address | Label |
|---|---|---|
| Item descriptors: pointer array 0x6F465B1C (149 entries, 36 B each, `u16 id` first). Present: 3, 4, 5, 27, 123 (the dial ones) and 2, 9, 12, 24, 424, 429, 2053, 174, 388, 396 ... (Live Control / Fn items) | 0x6F465B1C, e.g. 0x6F464628 (id 4), 0x6F46464C (5), 0x6F464670 (3), 0x6F464694 (123), 0x6F464964 (27) | V |
| Value lists (u16, step 128 = 1/3 EV): **4** = 27 values 0..3328 (aperture), **5** = 40 values -32768, -1536..3328 (shutter), **123** = 21 values -1280..1280 (program shift), **3** and **27** = 13 values -768..768 each (two +/-2 EV controls: 3 = exposure compensation (I), 27 = the other (U; flash compensation is the candidate)). Defaults 0, 1280, 2048, 0, 0 | 0x6F49F824, 0x6F49F8EC, 0x6F49FC06, 0x6F49F9C4, 0x6F49FA12; value records 0x6F4A447C (4), 0x6F4A44B8 (5), 0x6F4A4B84 (123), 0x6F4A451C (3), 0x6F4A4558 (27) | V |
| Descriptor word at +28 (u16): 0x0203 for ids 4, 5, 123; 0x0304 for 3, 27, 424; 0x0104 for 2, 9, 12, 24, 429, 2053. The stepping code 0x6F37A341 switches on `(0x6F37AF89(item) & 255)` through the table 0x6F4645F0; **types 3 and 4 share one case (0x6F37A3EF)** | 0x6F37A341-0x6F37A3D3, 0x6F4645F0 | V (bytes), I (that +28 is that type) |
| So the dial can step every item of type 3 / 4 the same way Live Control steps them. Mutually exclusive pairs (163/12, 388/429, 27/24) are refused by 0x6F37AFBA | 0x6F37AFBA | V (code), I (effect) |

### 2.3 The DIAL FUNCTION menu data (what a new pair needs)

The menu screen is `screen 26` (rows 107, 111, 109, 113). Each row is a **composite** value record (kind byte 6): one menu value = a row of two function ids.

| Fact | Address | Label |
|---|---|---|
| Value records (20 B): `{u16 setting, u16 0x80, u32 rows, u32 list, u16 bytes, u16 stride 0x40, u8 0, u8 kind 6, u16 0}`. P 0x6F4A4350 (rows 0x6F4A2D64, list 0x6F4A3F00, 0x240 = 9 rows), A 0x6F4A4364 (0x6F4A2FA4, 0x6F4A3F24, 0x140 = 5), S 0x6F4A4378 (0x6F4A30E4, 0x6F4A3F38, 0x140 = 5), M 0x6F4A438C (0x6F4A3224, 0x6F4A3F4C, 0x80 = 2) | 0x6F4A4350-0x6F4A43A0 | V |
| Rows: 64 B each (16 x u32), `row[0]` = function of dial 1, `row[1]` = dial 2, rest 0. **P:** (123,123) (3,123) (27,123) (123,3) (3,3) (27,3) (123,27) (3,27) (27,27). **A:** (4,4) (3,4) (27,4) (4,3) (4,27). **S:** (5,5) (3,5) (27,5) (5,3) (5,27). **M:** (4,5) (5,4) | rows at the addresses above | V |
| List (u32 per row, same order): P 0 11 16 1 14 19 2 15 20; A 3 12 17 5 6; S 7 13 18 9 10; M 4 8. These ids are the menu value (stepping order) | lists above | V |
| Setting the value writes the row: 0x6F39524F -> 0x6F394801 loops over the u16 member list of the item (via 0x6F3953C6; `{107,108,2000}` I) and calls the setter with `row[k]`. Reading builds a 16-word buffer (0x6F394838) | 0x6F39524F, 0x6F394801, 0x6F394838 | V (code), I (member list) |
| On screen the current row is drawn by two elements of kind `{8,88,x,136,2,item,n,..,ptr}` per mode: P 0x6F42ADC0 / ADD8, A 0x6F42AEF0 / AF08, S 0x6F42B020 / B038, M 0x6F42B138 / B150 (x = 84 left, 230 right; `n` at +12, list pointer u16 lo / hi at +20 / +22). Each list is `{u16 id, u16 element}` pairs: **P** left 0x6F42AD18 / right 0x6F42AD3C (9 pairs), **A** 0x6F42AE68 / 0x6F42AE7C (5), **S** 0x6F42AF98 / 0x6F42AFAC (5), **M** 0x6F42B0C8 / 0x6F42B0D0 (2). A value with no pair draws nothing | elements above | V |
| Label elements (one 24 B record `{3, GUI, 0,0,0,0, 34,0, 0xFFFF,0x06FF, 0,0}` + a zero record): 1621 GUI 695 "Ps", 1622 GUI 130, 1623 GUI 131 ("F" + glyph 0x048D / 0x048E, U what they draw: they are the labels of ids 3 and 27), 1624 GUI 128 "FNo.", 1625 GUI 129 "SHUTTER". Mapping row ids to labels: P 1621 = 123, 1622 = 3, 1623 = 27; A / S / M: 1624 = 4, 1625 = 5, 1622 = 3, 1623 = 27 | element table 0x6F45AA0C + 4 * id | V |
| Existing text GUIs for new labels (text index = GUI - 56, block-1 table 0x21F914, 16 B entries): 151 "ISO", 172 "WB", 136 "METERING", 132 "FLASH MODE", 159 "AF MODE". Same GUI works in every language table (the id is language independent) | block 1 | V |
| **No free element id exists** (only 4003, 4005, 4014 and the ids of #50 / #51's wrong "free" list point at the all-zero element). Unreferenced text-style donors found: **3495** (0x6F407088), **3496** (0x6F4070B8), **3509** (0x6F4074C0), **3510** (0x6F4074F0), **3511** (0x6F407520): single 24 B record GUI 730 (an image), zero record after it, no u16 equal to the id in 0x6F3E0000-0x6F4B0000 outside the element table. Code immediates not scanned | scan 2026-12-08 | V (data), U (code) |
| Titles of the four screens: elements 2899-2903 (texts 418-422 "DIAL P / M / A / S / MENU"). The screen-aids work overwrote them in place (ZEBRA, PEAKING LVL, DIAL A, W); this spec does not touch texts | 0x6F3EA4FC, 0x6F3EA550 | V |

### 2.4 Free space

| Range | State | Label |
|---|---|---|
| **0x6F4C7000-0x6F4C7FFF** (4,096 B) | 0xFF in stock; no op of any `builds/*.json` touches it (nearest op 0x6F4CCF30); nearest claim #27 0x6F4BF000-0x6F4C6FFF (read-only menu data) | V |
| The region is flash-resident read-only data like the stock rows (0x6F4A2D64). #27 D12 asks the same question (is data at 0x6F4BF000+ visible at run time); one camera step of #27 or of this spec answers it | | U |
| Fallback (per mode, tables are independent): A / S data (836 B each at K = 3) fits 0x6F33DC00-0x6F33DFFF (1,024 B, between #117 and #69), 0x6F340100-0x6F3403FF (768 B, K = 2), 0x6F332240-0x6F3325FF (960 B) | stock 0xFF; unclaimed in `docs/specs/README.md` | V |

## 3. Design

### 3.1 What is built

For each mode M in P, A, S, M a new table set at 0x6F4C7000+ replaces the three pointers of the mode's value record and the two element lists.
Let `X` = the new function ids (reference build K = 3: **9 ISO, 12 WB, 2 METERING**, all type 4, all present in the descriptor array). For each mode, with `base` = the mode's primary function (P 123, A 4, S 5, M 5; for M also 4):

1. **Rows:** the stock rows first, in stock order (so stepping order and the stored defaults are unchanged), then for each `x` in X two rows `(base, x)` and `(x, base)`. M: `(5, x)` and `(x, 5)` (aperture dial replaced; D2). New row = 64 B, `row[0]`, `row[1]`, rest 0.
2. **List:** the stock ids first, then one new u32 id per new row. New ids 100, 101, ... (unique per mode, not in the stock list; any u16 not in the list works).
3. **Element pairs (left list, right list):** the stock pairs first, then for each new row `{id, label(row[0])}` in the left list and `{id, label(row[1])}` in the right list. Labels: 1621 Ps, 1624 FNo., 1625 SHUTTER (existing); for `x` a donor element (3.2).
4. **Pointers:** value record +4 rows, +8 list, +12 bytes = 64 x rows; element records: `n` at +12 = pairs, list pointer at +20 / +22 = new list.

Row counts: P 9 + 2K, A 5 + 2K, S 5 + 2K, M 2 + 2K (K = 3: 15, 11, 11, 8). Size (stride 64): rows 45 x 64 = 2,880 B, lists 180 B, pairs 360 B: **3,456 B for K = 3** (K = 4 = about 4.1 KB: needs one more KB, D1).

The stock tables stay in place, unused after the edit (a stock reflash restores them).

### 3.2 Labels

One donor element per new function (not per mode): rewrite the donor's 24 B record to `{3, GUI, 0,0,0,0, 34,0, 0xFFFF,0x06FF, 0,0}` (copy of element 1624's record `03 00 80 00 00 00 00 00 00 00 00 00 22 00 00 00 ff ff ff 06 00 00 00 00` with the GUI changed). Reference: ISO GUI 151 -> element 3495, WB GUI 172 -> 3496, METERING GUI 136 -> 3509; 3510 / 3511 are spare for K = 5. Positions x, y = 0 (drawn at the list's (84,136) / (230,136) like "FNo."). The builder asserts the donor's stock record before editing (`03 00 da 02 ...`, stride 0x22 or 0 at +12).

### 3.3 Why no code

The settings are generic u16 stores (V: prm tags, `0x6F37DF6F` compares without a value list), the dial engine selects an item by id (V), the menu is data. The only unknown is behaviour of an item other than 3 / 4 / 5 / 27 / 123 in the dial path (U, step 1.3). If the camera test fails, the fallback is a code stub at 0x6F3B9042 that returns only the stock ids; the data rows can then still be reused.

### 3.4 Rules the builder enforces (CT-10 and "exposure controls reachable")

1. The first rows / ids / pairs of every table equal the stock ones byte for byte; defaults and stock stepping order unchanged.
2. Every new row of P, A, S contains the mode's primary function (P 123, A 4, S 5) in one column (no orphaned exposure control).
3. M: new rows only if D2 = yes; each contains shutter (5) and the aperture dial is replaced. The builder prints a warning, the spec says it in the README: with an electronic lens the aperture is then reachable only through the menu.
4. Function ids of X: unique, present in the descriptor array 0x6F465B1C, not 2000, not 4 / 5 / 123 / 3 / 27, and none in the exclusion pairs of 0x6F37AFBA with a stock dial item (163, 388, 24 vs 27 ...; 12 and 9 and 2 pass).
5. Every id of a mode's list is unique; list length = rows = pairs of both lists (left and right); `bytes` = 64 x rows.

## 4. Patch sites (new spec `builds/e-p1-v26-dialx.json`; base = ops of `builds/e-p1-v26-ar6x.json`, camera-passed, pinned; never edit an existing spec)

All stock bytes are read from b0.bin; every op carries `expect`. Offsets are block-0 offsets.

| # | Address (offset) | Stock -> new | Size |
|---|---|---|---|
| 1 | 0x6F4A4354 (0x312F34) P record +4..+15 | `64 2d 4a 6f 00 3f 4a 6f 40 02 40 00` -> rows ptr, list ptr, `bytes` = 64 x 15 = 0x03C0, stride 0x40 | 12 B |
| 2 | 0x6F4A4368 (0x312F48) A record +4..+15 | `a4 2f 4a 6f 24 3f 4a 6f 40 01 40 00` -> new (0x02C0 for 11 rows) | 12 B |
| 3 | 0x6F4A437C (0x312F5C) S record | `e4 30 4a 6f 38 3f 4a 6f 40 01 40 00` -> new (0x02C0) | 12 B |
| 4 | 0x6F4A4390 (0x312F70) M record | `24 32 4a 6f 4c 3f 4a 6f 80 00 40 00` -> new (0x0200 for 8 rows) | 12 B |
| 5 | 0x6F42ADCC (0x2999AC) P left element, +12..+23 | `09 00 00 00 00 00 00 00 18 ad 42 6f` -> n = 15, list ptr | 12 B |
| 6 | 0x6F42ADE4 (0x2999C4) P right | `09 00 00 00 00 00 00 00 3c ad 42 6f` -> n = 15, ptr | 12 B |
| 7 | 0x6F42AEFC (0x299ADC) A left | `05 00 00 00 00 00 00 00 68 ae 42 6f` -> n = 11, ptr | 12 B |
| 8 | 0x6F42AF14 (0x299AF4) A right | `05 00 .. 7c ae 42 6f` -> n = 11 | 12 B |
| 9 | 0x6F42B02C (0x299C0C) S left | `05 00 .. 98 af 42 6f` -> n = 11 | 12 B |
| 10 | 0x6F42B044 (0x299C24) S right | `05 00 .. ac af 42 6f` -> n = 11 | 12 B |
| 11 | 0x6F42B144 (0x299D24) M left | `02 00 .. c8 b0 42 6f` -> n = 8 | 12 B |
| 12 | 0x6F42B15C (0x299D3C) M right | `02 00 .. d0 b0 42 6f` -> n = 8 | 12 B |
| 13 | donors 0x6F407088 (0x275C68), 0x6F4070B8 (0x275C98), 0x6F4074C0 (0x2760A0) | stock `03 00 da 02 00 ...` (24 B each) -> label record (3.2) for GUI 151, 172, 136 | 3 x 24 B |
| 14 | new data 0x6F4C7000-0x6F4C7D7F (0x335BE0-0x33695F) | 0xFF -> P rows 0x6F4C7000, A rows 0x6F4C73C0, S rows 0x6F4C7680, M rows 0x6F4C7940, lists 0x6F4C7B40 / 7B80 / 7BB0 / 7BE0, pairs P 0x6F4C7C00 / 7C40, A 0x6F4C7C80 / 7CB0, S 0x6F4C7CE0 / 7D10, M 0x6F4C7D40 / 7D60 | 3,456 B |

Layout in row 14 is the reference for K = 3; the builder computes it, asserts it ends before 0x6F4C8000 and that every range is 0xFF in stock and in every `builds/*.json`. Rows 1-12 are the only writes to stock data; row 13 writes dead elements.
Not touched: 0x6F3B9042, 0x6F3BE890 / 97E, 0x6F3C63B8 (#34), 0x6F4B15C4 / 15E4, settings 107-114, any text, element table slots.

## 5. Build spec and builder

| Item | Value |
|---|---|
| Spec | `builds/e-p1-v26-dialx.json` (new; base = `e-p1-v26-ar6x` ops; written by the coordinator from the builder output) |
| Builder | `research_notes/E-P1 dial functions/build_dialx.py`, `--functions 9,12,2 [--m-rows]`, reads b0.bin, emits the 14 op groups with `expect`; pattern of `research_notes/E-P1 screen aids/build_sa.py` (Plan, asserts, `parts_from`) |
| README | `research_notes/E-P1 dial functions/README.md` (verified addresses, camera results) |
| Pin | none until the camera passes steps 1.1-1.15 |

## 6. Unit tests, mutation, CRAP

Python only (no C, no assembler). `test/test_build_dialx.py` (pytest, `tools/pyproject.toml` env):

| Id | Test |
|---|---|
| T1 | Decode the generated tables back into `(rows, list, pairs)` and compare with an independent model (stock tables read from b0.bin + the 3.1 rule): every mode, K = 0..3, with and without M rows |
| T2 | K = 0 and no M rows: tables decode to the stock ones (rows, list, pairs), counts equal the stock counts; the record edits restore the stock values (bytes, n) |
| T3 | Stock prefix: first rows / ids / pairs of each new table equal stock bytes (CT-10) |
| T4 | Primary function present in every new P / A / S row; M rows only with the flag |
| T5 | Function id validation: duplicates, 2000, stock dial ids, missing descriptor, exclusion pairs are rejected |
| T6 | Every `expect` equals the stock bytes (12 stock records, 3 donors); donors are 24 B + zero record; data range 0xFF in stock and in every `builds/*.json` (glob); size <= 4,096 B; no op overlaps another |
| T7 | Pointer arithmetic: the record / element pointers equal the table addresses; `bytes` = 64 x rows; `n` = pairs |
| T8 | Op list of `dialx` = ar6x ops + the new ops, nothing else (set difference) |
| T9 | CLI: wrong function id, K too large for 4 KB (exit non-zero, nothing written) |

Mutation (CLAUDE.md rule): `mutmut` on `build_dialx.py` (target >= 90 %; prior builders reached 91.7-97.8 %), every survivor listed as a missing test or an equivalent mutant with the reason. CRAP (threshold 30, `comp^2 * (1 - cov)^3 + comp`): coverage.py branch data + radon; every function < 10 complexity; report per function. No simulator, no C: the camera is the only oracle for behaviour.

## 7. Camera test plan (each step has a pass / fail)

Stage 0 needs no new build (stock-menu measurements), stage 1 is the build. Photograph each screen.

| # | Do | Pass if |
|---|---|---|
| 0.1 | On the current pinned build: MENU > Custom B > DIAL FUNCTION; photograph the P, A, S, M screens | rows listed as in 2.3; step through all, note labels |
| 0.2 | A mode, row (FNo., F-glyph 1) and then (FNo., F-glyph 2): turn each physical control | answers: which control is dial 1 / dial 2, what ids 3 and 27 do (exposure compensation or flash), direction, on-screen indicator (U) |
| 0.3 | M mode: rows (SHUTTER, FNo.) and swapped | dial 1 / dial 2 as in 2.1 |
| 0.4 | DIAL DIRECTION reversed | which functions reverse (4, 5, 123? 3? 27?) |
| 1.1 | Flash `e-p1-v26-dialx` (stock file first, README flashing steps); FIRMWARE | BODY 2.6; start-up as ar6x; hold OK at power-on with the card: updater runs |
| 1.2 | DIAL FUNCTION > P / A / S / M | stock rows first in stock order, then the new ones; wrap works; counts P 15, A 11, S 11, M 8 (K = 3); titles unchanged |
| 1.3 | A: row (FNo., ISO); live view; turn dial 2, then dial 1 | dial 2 steps ISO by one value per detent (AUTO, 100 ... 6400), shown in the info; dial 1 steps the aperture; both directions; ISO of a test shot (EXIF) equals the screen **(the engine test, U)** |
| 1.4 | Row (ISO, FNo.); WB row; METERING row | the right dial changes the right function; WB changes the white balance of the shot; METERING cycles ESP / centre / spot |
| 1.5 | P: rows (Ps, ISO), (ISO, Ps); S: (SHUTTER, ISO), (ISO, SHUTTER) | program shift / shutter on the other dial as stock; ISO as 1.3 |
| 1.6 | M (D2 = yes): rows (SHUTTER, ISO), (ISO, SHUTTER) with a no-contact lens | shutter + ISO; the aperture is the lens ring; shot EXIF consistent |
| 1.7 | M with an electronic lens and a new row | aperture not changeable by dial: expected; set the stock row back; stock rows (4,5), (5,4) work |
| 1.8 | Power off / on with a new row set | row kept and shown; dial works |
| 1.9 | MENU > Custom reset (or set the stock rows) | dials back to stock (defaults 123, 123 / 4, 4 / 5, 5 / 5, 4) |
| 1.10 | DIAL DIRECTION reversed: ISO vs aperture | note which reverse; ISO / WB / metering direction (I: not reversed) |
| 1.11 | Movie mode (shares 107 / 111): dial with a new row | no hang; the movie behaviour as written in the test, no change in movie files |
| 1.12 | ART, iAUTO, SCN: dial | as stock (not in the mode lists) |
| 1.13 | Menu, playback, Live Control (OK), magnify: dial | as stock; in Live Control the highlighted item steps, not the dial function |
| 1.14 | Half-press, AF, shoot, burst while turning the ISO dial | no hang; shot has the ISO shown at release |
| 1.15 | `docs/camera-checklist.md` rows 1-13; 10 JPEG + RAW; `cd tools && uv run --no-project --with pillow --with rawpy python -I photo_check.py "<card>/DCIM"` | all pass, 0 errors |
| 1.16 | Rollback: with a new row stored, flash the previous build | camera boots; DIAL FUNCTION row shows something sane (U: what the stock composite reader shows for an unknown pair); dials still work (V: generic); set a stock row; no other setting changed |

## 8. Dependencies and follow-ons

- No dependency on #28, #29, #31-#33, #50, #51, #66 (no Fn value, no element slot, no text). Free-space and element donors are its own.
- #34 (button + dial combinations) lists #35 as a prerequisite: its "run another stock dial function" action (id 5) and the lookup 0x6F3B9042 are code routes; this spec is the data route and adds no hook. Both can be built together; the dial functions chosen here are also the possible targets of a combo.
- #117 (lens ring): the ring posts the dial events 0x40 / 0x41; it then does whatever dial 1 / dial 2 of the current mode is set to, ISO included. Note for its camera tests.
- #67-#70 (manual lens): the M rows (5, x) are the "free dial in M for manual lenses" case. An automatic swap when a no-contact lens is mounted (lens-present flag 0x601E754E) needs a code stub at 0x6F3B9042's tail and is **not** in v1 (D3).
- Spec README: add the free-space row and the clash line (done by the author of this spec).

## 9. Decide before build

| Id | Decision | Options / what settles it |
|---|---|---|
| D1 | Function set X | reference ISO 9, WB 12, METERING 2. Candidates also type 4: FLASH MODE 24 (conflicts with 27 by 0x6F37AFBA: avoid), AF MODE 424, DRIVE 2053, IS 429. Each function costs 608 B at stride 64 (4 modes x 152 B) (K = 4 = 4.1 KB: another KB). Owner picks; stage 0 may rename candidates |
| D2 | M rows | yes (opt-in, aperture reachable only by the menu with an electronic lens) or no (M = stock) |
| D3 | Auto swap for no-contact lenses | not in v1; needs a code stub (tail 0x6F3B908D, `mov d2,d0; exthu d0; ret [d2],8`) and one shared stub with #34 (its D10) |
| D4 | Where the tables live | 0x6F4C7000 (needs #27 D12 / step 1.2 to show the region is read) or per mode in 0x6F33DC00 / 0x6F340100 / 0x6F332240 |
| D5 | Stride 64 or 8 | keep 64 (V stock; the getter buffers 16 words, 0x6F394838); 8 would save 2.5 KB but is unproven (U: row compare code not read) |
| D6 | Whether 3 / 27 should also get rows in A / S / P beyond stock | no: stock pairs stay |
| D7 | Direction for the new functions (setting 364) | follow the stock rule (not reversed); revisit after step 1.10 |
| D8 | Code immediates for donors 3495 / 3496 / 3509 | scan block 0 before build (the data scan is clean) |
| D9 | Order of new rows | functions in D1 order, `(base, x)` then `(x, base)`; owner may prefer grouping |

## 10. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| The item engine misbehaves for ISO / WB / METERING from the dial (no step, wrong value, indicator missing) | the row is useless; nothing else changes | U (1.3-1.4); tables are data only |
| The new composite rows are not accepted by the stepper (wrap, count, `bytes` / stride use elsewhere) | menu glitch in DIAL FUNCTION | U (1.2); tables follow stock layout exactly |
| A donor element is referenced from code | a wrong glyph elsewhere | U (D8) |
| 0x6F4C7000 not visible at run time | label / row garbage | U (1.2); fallback D4 |
| User stores a row and flashes stock | stock getter sees a pair it has no row for | U (1.16); dial still works (V generic); `CUSTOM RESET` or the menu restores |
| M row with an electronic lens | no aperture dial | I; D2, warning in README and builder |
| Movie modes share 107 / 111 | the new pair applies in movie | I; step 1.11 |
| Bad data in the free run | boot is not affected (data read only by the menu); boot failure impossible from data alone | I |

Rollback: power off, flash the stock file or the previous build (README "Going back"); hold OK at power-on with the file alone in `DCOLYMP`: the updater runs before segment B. Before flashing another firmware reset DIAL FUNCTION to a stock row for P, A, S, M (as for the Picture Mode warning in the README).

## 11. Evidence to record

sha256 of stock and `dialx`, K and function ids, photos of every DIAL FUNCTION screen, stage 0 answers (which control is dial 1 / 2, what 3 and 27 are), test results and `photo_check` output in `research_notes/E-P1 dial functions/README.md` and the `bodies/e-p1/NOTES.md` test log. Failed or unrun tests stay open.
