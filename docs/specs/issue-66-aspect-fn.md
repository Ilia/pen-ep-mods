# Spec: issue #66, aspect ratio assigned to Fn (AR-13): `e-p1-v27-fnar`

Issue: https://github.com/Ilia/pen-ep-mods/issues/66 (AR-13). Prerequisites in the issue: AR-07 (#60, native aspect menu, built in the ar builds), CT-01 (#28, Fn list), CT-04 (#31, single press).
Related: #50 (`docs/specs/issue-50-overlay-toggles.md`, owns Fn value 175 and re-targets the Fn release hook 0x6F3B7A67), #51 (Fn value C), #65, #64 (RAW).
2026-12-22: **Step trial**, camera pending. The original 2026-12-08
ar5p research below predates the eight-entry aspect list. The current
build and the corrections to that research are recorded at the end.
Labels: **V** read from the bytes (address given) or from a verified note, **I** inferred, **U** needs a camera measurement.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. "ar5p op N" = index N in `builds/e-p1-v26-ar5p.json` (352 ops).

## 1. Goal and acceptance (from the issue and its two folded-in comments)

Make IMAGE ASPECT an assignable Fn action. One Fn press changes the aspect through the **native setter**, over **validated choices only**, and the change is live (mask, JPEG crop, persistence).

| ID | Criterion | Pass if |
|---|---|---|
| AT1 | Cycle through stock and new entries | with Fn = ASPECT, repeated presses (or ◀ ▶ in the strip) visit 4:3, 16:9, 3:2, 6:6, 5:4, 21:9, 65:24 and no other value; wrap or stop at the ends as decided (D3); live view mask, MENU row, SCP value, JPEG size and the value after power-off all agree |
| AT1b | Cancel leaves the aspect | decided in D4 (live apply = the stock Live Control rule, or restore on a cancel exit) |
| AT2 | Negative / fallback | in iAUTO, ART, SCN, movie, menu, playback, Live Control, magnify, during half-press: no change, no hang, no other setting changed; Fn set to any stock value (FACE DETECT, MF, RAW, OFF ...) and to PICTURE MODE behaves as in ar5p |
| AT3 | Regression | `docs/camera-checklist.md` rows 1-13; PICTURE MODE on Fn (v25); `tools/photo_check.py` 0 errors |
| AT4 | Evidence | sha256 of stock and build, readings, open items in `research_notes/E-P1 Fn aspect/README.md` |
| CT-10 | (folded in from #37) | with the feature unused every button and every stock Fn value behaves as stock; the new action is opt-in only |
| AR-11 | (folded in from #64) | the ORF stays full frame (raw 4032x3024 + border), the same size and layout as a 4:3 shot, whatever the aspect |

Non-goals: new aspects (AR-01..03), Fn assignment of other actions, a toast/overlay, a new persistent setting (FR2: none is added; setting 396 and setting 71 already persist).

## 2. Facts

| Fact | Where | Label |
|---|---|---|
| IMAGE ASPECT = setting 396, prm 0x3081, plain stored value (value record byte +17 = 1, not 6, so kind 2), value list = byte list `[1,3,2,4,5,8,9]` at 0x6F33A100 (7 entries; codes 1 4:3, 2 3:2, 3 16:9, 4 6:6, 5 5:4, 8 21:9, 9 65:24), record 0x6F4A5408 `{396,0x80,ptr,0,n 7,w 1, byte+16 = 0, byte+17 = 1}` | ar5p; kind rule 0x6F39C041 | V |
| The stock value stepper **0x6F394534(item)** (`call ...,[d2,d3,a2,a3],92`) does the whole job for a kind-2 item: 0x6F396D4D(item,2,2000) (returns 128 = greyed), raw getter 0x6F34CA1E, next value in the item's list via 0x6F39BC2A, skip values that 0x6F396D4D marks 256, then **0x6F39524F(item,value)** (setter + dependents + notify). The Live Control right arrow 0x6F3E34E8 does exactly: 0x6F35D71F(item,1,1,1) greyed check, then 0x6F394534 | disassembled | V |
| The list walker 0x6F39C113 wraps only if the record's byte +16 is non-zero. For setting 396 it is 0: **no wrap, it stays on the last value** (65:24). The Live Control aspect row therefore does not wrap in stock | 0x6F39BC2A reads (16,a0); 0x6F39C113 | V (code), I (that 396's byte +16 = 0 is what the camera does; U on camera) |
| Stock Live Control has the aspect row: items `[35,12,2053,429,396,14,24,9,2,36,362,122]`, p3 maps item 396 to state 5; descriptor 39 at 0x6F477C54 `{13, template 0x6F4775BC, states 0x6F4772A4, p3 0x6F4775F0, ...}`; template -> group `{0x851, items 0x6F47757C, 12, flags}` | stock bytes | V |
| Fn = key 0x0D, assignment = setting 71 (prm 0x8612, u16, no range check on write). Value -> function code table 0x6F3E94B0 (52 records) contains **no 396, 175, 176, 177**; an absent value gives code 0 = no function, like OFF | table read | V |
| v25 (in ar5p) already ships Fn value 174 = PICTURE MODE: release hook 0x6F3B7A67 -> R at 0x6F1B4900; R (code 0 path) calls **GATE 0x6F332B00** (`call GATE,[d2,d3,a2,a3],20`, a0 = ctx); non-zero -> flag 0xAF1B4AA0 = 0x5A + post OK (0x02000004); OK handler hook 0x6F3C6DC7 -> H 0x6F1B494C calls GATE again, then **BODY 0x6F332B88** with **d0 still = GATE's return value** (`cmp 0,d0` does not change d0). GATE returning 0 makes R end through the stock tail (`clr d2; jmp 0x6F3B7A9C`) | disassembled from ar5p | V |
| GATE checks: depth `(0x6018DD3C)==0`, ctx singleton, top table 0x6F4B18A0, Fn == 174, settings 65 and 168 == 0, item 174 not greyed (`0x6F35D71F(174,1,1,1)`), default shooting table `0x6F3BA35A() == 0x6F4B1988` | 0x6F332B00-0x6F332B83 | V |
| BODY: saves 387, 391, 430 and `(0x60244C16)`, writes **174** into 387/391/430 with 0x6F39524F, swaps four words of descriptor 39 (count 2, template 0x6F332618, states 0x6F332650, p3 0x6F3326B8), `calls 0x6F3C6DC7`, restores everything (no branch between the call and the `ret`). Camera-passed with PICTURE MODE (rc6) | 0x6F332B88-0x6F332C6D | V (code), V (camera, NOTES 2026-12-07) |
| One-row data of v25 at 0x6F332600 (ar5p op 169, 1,128 B): pad + items `{174}` 0x6F332602, flags `{1}` 0x6F332604, group `{0x851,items,1,flags}` 0x6F332608, template 48 B 0x6F332618 (+0 -> group, +36 = 1, +40 -> state map 0x6F332648), state map `{0x10000,0x10100}`, 2 states 0x6F332650 (item independent: generic row, stock L/R handlers 0x6F3E355D / 0x6F3E34E8), p3 0x6F3326B8 `{2129,0,174,1,2000,0}` | dumped | V |
| Fn value list of setting 71 in ar5p: 11 entries at 0x6F330F60 (22 B); **12 entries (24 B) fit in place** because the next data (the op-52 list copy) starts at 0x6F330F78; record 71 at 0x6F4A4800: ptr 0x6F4A4804, size u16 0x6F4A480C (0x16 now) | ar5p ops 153, 164, 165 | V |
| Fn row value icon: op-52 table entry 22 `{71, list 0x6F330F78, n 17, key fn, ...}` (key fn pointer 0x6F460FCC). Stock list has `{1,150,712}`, `{1,2021,334}`, `{1,0,335}`; elements **712, 334, 335 are blank** (`{8,45,220,16,730,0xFF00,71,1}`, GUI 730 = blank), bound to item 71. v25 used key 35 -> element 711. Value 150 is not selectable on the E-P1 | element bytes | V |
| Fn picker (element 1539): three lists of `{value, element}` u16 pairs: A icon (58,71) n 11 at 0x6F334160, B name (178,71) n 16 at 0x6F331048, C help (44,108) n 16 at 0x6F334190; counts 0x6F429AD0 / AE8 / B00, pointers 0x6F429AD8 / AF0 / B08. A value with no entry draws nothing there | ar5p | V (lists), I (blank) |
| Text 396 "IMAGE ASPECT" is GUI 452, in every language | aspect README | V |
| **Element ids 3884-3934 are NOT free**: table 0x6F4619BA (rows `{key,e1,e2,e3}`: `{3,3884,3885,3886}`, `{22,3887,3888,3889}`, `{10,3890,...}` ...) uses them (read at 0x6F36C4B6 per the Fn-looks verification). #50 s2 lists 3884-3939 as free: that is wrong | table read | V (table), I (use) |
| Dormant element ids of setting 266's never-shown row: **600 and 601** = `{8,45,220,16,730,0xFF00,266,1}` (op-52 list of 266 at 0x6F4604E4 / 0x6F4604FC), slots 0x6F45B36C / 0x6F45B370 (stock `38ea3f6f` / `68ea3f6f`). Raw u16 scan of the data area 0x6F3E0000-0x6F4B0000: 601 has exactly two hits (op-20 field 0x6F44CFB2 and its op-52 record), the same pattern as 595/596 which v25 reused. No ar5p/sa-both2/s0 op touches 597-601 | scans | V (bytes), I (dormant); the full reference scan of fn-picker-icon.md is a pre-build step (D6) |
| 0x6F332C70-0x6F333800 (2,960 B) is 0xFF in stock and in ar5p; no 32-bit word (0x6F, 0xAF, 0xEF alias) points into it except one unaligned chance hit at 0x6F2EEB2F; no `docs/specs/` file claims it | scanned | V |
| 65:24 live view = the 21:9 window (code 9 uses LV index 7), so 21:9 and 65:24 look the same in live view; the file differs (4032x1728 vs 4032x1488) | NOTES ar5i / ar5p | V (camera) |
| The 12th/13th entry of the Fn assignment screen: layout not known (12 entries not yet seen on a camera) | | U |

## 3. Design

Two behaviours, one builder switch `MODE`. Both add the same Fn value and picker entries.

| | S: step | L: strip (recommended) |
|---|---|---|
| Fn press | steps IMAGE ASPECT to the next list value at once, no screen | opens the one-row Live Control with the IMAGE ASPECT strip (as PICTURE MODE does), ◀ ▶ change, OK / half-press / MENU leave |
| Feedback | LV mask and the INFO aspect icon only; 21:9 and 65:24 look alike in LV | the strip names the value |
| Cancel | none | none by default (live apply, like the stock row); restore is D4 |
| Wrap | stub wraps to 4:3 (D3) | none (stock row rule) |
| New code | about 130 B in GATE' | about 90 B in GATE' / BODY' + 84 B data |
| Effort | S | M |

Recommended: build **S first** (it is nearly free, reuses the stock stepper, and tests Fn value + picker + setter on the camera), then **L** as the owner-facing version (same value, same picker). Both keep R, H, the three hooks (0x6F3B7A67, 0x6F3C6DC7, 0x6F3B8605) and the flag byte untouched: **only GATE/BODY (ar5p op 170) change**. That makes the work independent of #50, which keeps R at 0x6F1B4900 as the fall-through of its own stub.

### 3.1 Fn value id

**396** (the item id, as 174 is for PICTURE MODE). V: not in the function table. #50 owns 175; #51 will want another. If a collision with another issue appears, any unused id works (D1).

### 3.2 GATE' (replaces ar5p op 170 GATE part, same entry address 0x6F332B00, same `call [d2,d3,a2,a3],20` frame, returns d0)

```
depth / ctx / top-table checks            (unchanged)
v = getraw(71)                            0x6F34CA1E, exthu
if v == 174: item = 174, sel = 1
elif v == 396: item = 396, sel = 2
else return 0
settings 65, 168 == 0                      (unchanged; U whether they matter for aspect)
0x6F35D71F(item,1,1,1) != 0  -> return 0   (greyed in iAUTO/ART/SCN/movie: nothing happens)
0x6F3BA35A() != 0x6F4B1988   -> return 0
if sel == 1: return 1
if MODE == L: return 2
# MODE == S: step here and return 0 so that R ends through the stock tail
old = getraw(396)
r = 0x6F394534(396)            ; frame [d2,d3,a2,a3],92, as 0x6F3E3507
if r != 128 and getraw(396) == old:      # stayed on the last value
    0x6F39524F(396, 1)                   # D3: wrap to 4:3 (value list byte 0)
return 0
```
Callers: R and H only (V). H's second call at OK time returns the same non-zero value (L) and passes it on in d0.

### 3.3 BODY' (L only; replaces ar5p op 170 BODY part)

BODY' receives d0 = sel (1 or 2) from H. Save it in an unused local of the 40-byte frame, then use it for two choices: the item written into 387/391/430 (174 or 396) and the template/p3 words written into descriptor 39 (sel 1: 0x6F332618 / 0x6F3326B8, sel 2: the new copies in 3.4). The state table word 0x6F332650 and the count 2 are shared. Every restore stays on the single straight path after `calls 0x6F3C6DC7` (the camera-passed property).

### 3.4 One-row data for item 396 (L only, new, about 84 B)

Same layout as v25's, item 396: pad(2) + items `{396}`, flags `{1}`, group `{0x851,items,1,flags}` (16 B), template copy (48 B, +0 -> new group, +36 = 1, +40 -> the existing state map 0x6F332648), p3 `{2129,0,396,1,2000,0}` (12 B).

### 3.5 Fn assignment entries (S and L)

| Piece | New content |
|---|---|
| value list of 71 | 12 entries `362 162 121 2123 129 33 2097 178 418 174 396 2000` (24 B, in place); size 0x16 -> 0x18 |
| op-52 row value | no new list record: key function returns 35 for 174, **150** for 396, else 65535; element 712 GUI 730 -> aspect icon (bound to item 71, stock blank) |
| picker A (icon, 58,71) | list copy 12 entries (stock 10 + `{174,596}` + `{396,600}`); new element 600 = copy of element 596 with the icon GUI |
| picker B (name, 178,71) | list copy 17 entries (ar5p's 16 + `{396,601}`); new element 601 = copy of element 594 with GUI 452 (IMAGE ASPECT) |
| picker C (help) | no entry (blank help line): no free help text exists (350 is v25's, all others are referenced) |

## 4. Patch sites (new spec `builds/e-p1-v26-fnar.json`, start = every op of `builds/e-p1-v26-ar5p.json` except the ones named "replace/drop")

| # | Address / block-0 offset | ar5p bytes -> new | Size | Note |
|---|---|---|---|---|
| 1 | 0x6F330F60 / 0x19FB40 (replace ar5p op 153) | 22 B list + `ffff` -> `6a01 a200 7900 4b08 8100 2100 3108 b200 a201 ae00 8c01 d007` | 24 B | value list; next data begins 0x6F330F78, so exactly full (V) |
| 2 | 0x6F4A480C / 0x3133EC (replace op 165) | `1600` -> `1800` | 2 B | list size |
| 3 | 0x6F3F51A0 / 0x263D80 | `da02` (730) -> aspect icon GUI | 2 B | element 712 (row value icon); icon = D5 |
| 4 | 0x6F333000 / 0x1A1BE0 (new) | 0xFF -> key function (about 45 B, budget 48 B to 0x6F33302F) | 45 B | `movm [d2],(sp); add -4,sp; mov 71,d0; call 0x6F34CA1E,[d2,d3],12; exthu d0; mov 65535,d2; cmp 174,d0; bne +; mov 35,d2; cmp 396,d0; bne +; mov 150,d2; mov d2,d0; ret [d2],8` |
| 5 | 0x6F460FCC / 0x2CFBAC (replace op 191) | `d041336f` -> `0030336f` | 4 B | key function pointer; **drop op 190** (the old 33 B at 0x6F3341D0 returns to 0xFF) |
| 6 | 0x6F333040 / 0x1A1C20 (new) | element 600 = ar5p's 48 B at 0x6F334100 with u16[1] (GUI 1348) -> icon GUI | 48 B | `{3,ICON,58,71,...}` |
| 7 | 0x6F333070 / 0x1A1C50 (new) | element 601 = ar5p's 48 B at 0x6F331088 with u16[1] (GUI 424) -> 452 | 48 B | `{3,452,178,71,...}` |
| 8 | 0x6F3330A0 / 0x1A1C80 (new) | list A, 12 pairs = 48 B | 48 B | ar5p list A (0x6F334160, 44 B) + `{396,600}` |
| 9 | 0x6F3330D0 / 0x1A1CB0 (new) | list B, 17 pairs = 68 B (to 0x6F333113) | 68 B | ar5p list B (0x6F331048, 64 B) + `{396,601}` |
| 10 | 0x6F429AD0 / 0x2986B0 (replace op 183) | `0b00` -> `0c00` | 2 B | A count |
| 11 | 0x6F429AD8 / 0x2986B8 (replace op 184) | `6041336f` -> `a030336f` | 4 B | A pointer |
| 12 | 0x6F429AE8 / 0x2986C8 (replace op 157) | `1000` -> `1100` | 2 B | B count |
| 13 | 0x6F429AF0 / 0x2986D0 (replace op 158) | `4810336f` -> `d030336f` | 4 B | B pointer |
| 14 | 0x6F45B36C / 0x2C9F4C | `38ea3f6f` -> `4030336f` | 4 B | element slot 600 (stock bytes asserted) |
| 15 | 0x6F45B370 / 0x2C9F50 | `68ea3f6f` -> `7030336f` | 4 B | element slot 601 |
| 16 | 0x6F332B00 / 0x1A16E0 (replace op 170, 368 B) | GATE' + BODY' | about 500 B, budget 1,280 B (to 0x6F332FFF) | assembled from `.s` with `mn10300-elf-as` like `rc5a.s` / `rc5b.s`; absolute addresses only; the 4 words of descriptor 39 as constants asserted equal to stock by the builder |
| 17 | L only: 0x6F333120 / 0x1A1D00 (new) | items, flags, group, template, p3 of 3.4 | 84 B (budget to 0x6F3331FF) | |

Unchanged on purpose: the three hooks, R, H, SK, flag 0xAF1B4AA0, ar5p's aspect ops, ar5p ops 154/155/156/161/162/163/164/169/177/179/180/181/182/186/187/188/189 (stale or still right: op 155's old list B and op 181/182's lists stay as unused data, harmless; element 594/595/596 stay; op 189 is element 711, PICTURE MODE). Counts 0x6F429B00 (C) unchanged.
Version digit: ar5p already shows 2.6. Builder asserts: every `expect` is the ar5p/stock byte, no byte touched twice, no op outside the claimed ranges.

## 5. Free space and clashes (read all specs in `docs/specs/`, 2026-12-08)

| Range | Claimed by | Status |
|---|---|---|
| **0x6F332B00-0x6F3331FF** | this spec: code 0x6F332B00-0x6F332FFF (1,280 B budget, about 500 B used), data 0x6F333000-0x6F3331FF (512 B budget, about 400 B used) | V free apart from ar5p op 170 itself |
| 0x6F333200-0x6F3337FF (1,536 B) | not claimed. **Proposed** home for the other Fn-value runs (#50 op-52 copy 216 B + value list, #51, #28) | decide before build (D7) |
| 0x6F334200-0x6F339E00, 0x6F33A000-0x6F33B800, 0x6F1B4B00-0x6F1B5F00, 0x6F1B5F00-0x6F1B6CF0, 0x6F1B4210-0x6F1B4AAF | s0 / FL-08 / aspect / screen aids | not touched |
| Fn value ops (ar5p 153, 157, 158, 164, 165, 183-186, 190, 191) | #50, #51, #28 want to replace the same ops (value list, counts, pointers, key function) | **clash by design**: one shared Fn-value builder, see D7 |
| Element ids 600, 601 | this spec (pending the scan, D6) | #50 must not use 3884-3939 |

## 6. Build and tests before any flash

1. `research_notes/E-P1 Fn aspect/build_fnar.py <out-dir> [--mode step|strip]` (new; reuses `make.apply`/`verify` and the assembler helpers of `research_notes/E-P1 Fn film looks/option-c-rc5/build.py`): loads ar5p, applies section 4, writes the op list and the patched block 0; `make.apply` + `make.verify` clean is a hard stop.
2. pytest `test_fnar.py`: the list = ar5p minus named ops plus exactly rows 1-17; value list decode (12 entries, 396 before 2000, 396 not in 0x6F3E94B0); counts agree (12 / 17 pairs); every `{396,e}` resolves to an element whose first record is cmd 3; slots 600/601 point inside the new run; key function disassembly has the three outcomes (35, 150, 65535); GATE' disassembly: the only non-zero returns are 1 (v == 174) and 2 (v == 396, L); BODY' still has no branch between `calls 0x6F3C6DC7` and `ret`; descriptor 39 restore constants equal stock; no op inside 0x6F334200+ or the other specs' ranges.
3. Simulator (`mn10300-elf-run`, stage-0 harness, `tools/toolchain/build-sim.sh`): GATE' against a C model with stubbed 0x6F34CA1E / 0x6F35D71F / 0x6F394534 / 0x6F39524F / 0x6F3BA35A. Cases: Fn = 174 / 396 / 362 / 2000 / 0; greyed (nonzero); wrong table; depth != 0; step returns 128; value unchanged (last) -> setter called with (396,1) exactly once; value changed -> no extra setter call; d2/d3/a2/a3/sp preserved.
4. Mutation: AST mutator as in the ar5 builders (ints +1, hex last digit, arithmetic and compare swaps) over `build_fnar.py`, and a text mutator over the `.s` constants (cmp immediates, branch senses). Target: every survivor listed as a missing test (write it) or an equivalent mutant (say why). Prior builders reached 91.7-97.8 % with only `sys.path.insert`, `json.dumps(indent)` and CLI lines surviving.
5. CRAP, threshold 30 (coverage.py branch + radon): `build_fnar.py` functions; keep every function under complexity 10.

## 7. Camera test checklist (flash `e-p1-v26-fnar`, set 4:3 first)

Preconditions: aspect 4:3, Fn = FACE DETECT, English UI, RAW+JPEG.

| # | Do | Pass if |
|---|---|---|
| 1 | Flash, FIRMWARE > BODY | 2.6, normal start |
| 2 | Custom Menu B > Fn FUNCTION > OK, walk the list | 12 entries, the 12th shows icon + "IMAGE ASPECT" (help line blank); every stock entry and PICTURE MODE as before (**U** 12-entry layout, paging) |
| 3 | Choose it; menu row | row shows the aspect icon, bright like the other rows; row for other values unchanged |
| 4 | P, live view, Fn x 8 (S) / Fn then ◀ ▶ (L) | values visit 4:3, 16:9, 3:2, 6:6, 5:4, 21:9, 65:24 in menu order; mask changes at once; the wrap or stop matches D3; MENU > IMAGE ASPECT and SCP show the same value |
| 5 | Shoot one JPEG+RAW at each aspect (L size) | JPEG 4032x3024, 4032x2272, 4032x2688, 3024x3024, 3776x3024, 4032x1728, 4032x1488; ORF raw size equal to the 4:3 one |
| 6 | Power off and on | aspect kept; Fn still ASPECT |
| 7 | iAUTO, ART, SCN, movie; MENU, playback, Live Control (OK), half-press, magnify | Fn does nothing, no hang, aspect unchanged |
| 8 | Fn = PICTURE MODE, FACE DETECT, MF, RAW, OFF | exactly as ar5p |
| 9 | With Fn = ASPECT open stock Live Control (OK) on the aspect row | unchanged; ◀ ▶ as stock (U: no wrap) |
| 10 | (L) strip open: power off, MENU, half-press, 8 s, press Fn again | normal exits; next OK opens stock Live Control |
| 11 | `cd tools && uv run --no-project --with pillow --with rawpy python -I photo_check.py "<card>/DCIM"` | 0 errors; the seven aspects are known (V ASPECTS dict) |
| 12 | Regression: `docs/camera-checklist.md` rows 1-13; hold OK at power-on with the card | all pass; the updater runs |

## 8. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| 12-entry assignment screen draws wrong / pages | picker ugly; Fn still works | U (same U as #50) |
| Live view does not follow the setter outside Live Control | S: mask updates late | U (the LC arrow uses the same setter and only redraws its cell, V) |
| Settings 65 / 168 gates block aspect for no reason | Fn does nothing in some mode | U |
| Elements 600/601 referenced by something | wrong text elsewhere | U (scan D6) |
| 396 written into 387/391/430 (L) | remembered LC row = aspect; harmless, it is a stock item | I |
| Downgrade with Fn = 396 | stock: code 0 = OFF | V |
| Stuck camera | recover | hold OK at power-on with the stock/previous file on the card: the updater runs before segment B (V stage 0) |

Rollback: flash ar5p (or stock) from the card; set Fn to FACE DETECT first if the camera is usable.

## 9. Decide before build

| ID | Decision | Options / default |
|---|---|---|
| D1 | Fn value id | 396 (default); any id absent from 0x6F3E94B0 |
| D2 | Behaviour | S first, then L (default) / L only / S only |
| D3 | Wrap | S: wrap to 4:3 (default); L: stock no wrap |
| D4 | Cancel | live apply (default) / restore on cancel (needs the exit reason of 0x6F3C6DC7, **not found**, U) |
| D5 | Icon GUI | one of the nine aspect pictures 1172-1179, 1389 (which is which: U, from the owner's photos), or the text GUI 452 |
| D6 | Element ids 600/601 | run the full reference scan of `fn-picker-icon.md` (every record of elements 0..4799) before build; fallback ids 597-599 |
| D7 | Shared Fn-value builder | one builder for 174, 175 (#50), #51, 396 and #28; value list moved to a new run once a 13th value exists; key function extended; **#50 s2 free ids 3884-3939 must be corrected** |
| D8 | Which values the ring visits | all seven (default) / hide 65:24 until its live view has its own look (ar6) |
| D9 | Help line | blank (default) / reuse an existing help element |
| D10 | Base | ar5p (default, pinned, camera-passed) or ar5i; no aspect op is touched |

## 10. Dependencies and effort

- Needs ar5p (or ar5i) and v25's Fn PICTURE MODE ops (inside them). No dependency on #49/#50/#51 code; shares the Fn-value ops with them (D7).
- #50 changes only the hook at 0x6F3B7A67 (jump to NR, falling through to R): compatible with this spec (GATE/BODY only).
- Effort: S for step (about 17 ops, 130 B of code), M for the strip. Overall **M**.

## Builds: reproduce and rebuild

| Spec | SHA-256 | State |
|---|---|---|
| `builds/e-p1-v27-fnar.json` | `f059e2c7ea0a10d623f4189636a654e9a2d00a32369dbb47e1530c542741b475` | Built, BODY 2.6, 8/8 host checks; camera pending |

From the repository root, with the [pinned E068 lab and released 2.6](../../emulator/ep1-nostalgia-om.md):

```sh
python3 -I tools/fetch.py e-p1
python3 -I tools/make.py builds/e-p1-v27-fnar.json
```

Regenerate the spec with `build/toolchain/bin/mn10300-elf-{as,ld}`,
`fnar.S`, `fnar.ld`, stock and `builds/e-p1-v27-crop.json`. The
builder checks both input digests, the link regions, the unchanged
Picture Mode BODY, the operation replacements and `make.verify`.

```sh
python3 -I "research_notes/E-P1 Fn aspect/build_fnar.py" build/e-p1-v27-fnar.json
cmp build/e-p1-v27-fnar.json builds/e-p1-v27-fnar.json
python3 -I "research_notes/E-P1 Fn aspect/test_fnar.py"
```

### Trial corrections to sections 2–7

* The [crop control](issue-163-crop-border-peaking.md) has eight choices
  at `0x6F33B000`: 1, 3, 2, 4, 5, **6**, 8, 9. The LCD windows for 21:9
  and XPN are distinct. Fn assignment 396 comes **before OFF** (11th of
  12); the row uses stock GUI 1389 (4:3), the name uses GUI 452. The
  picker help has no new entry.
* The older no-wrap inference was backwards. In `0x6F39C113`, for
  forward motion at the end, `0x6F39C13E` sets the index to zero and
  `0x6F39C140` keeps zero when the flag is zero. The CPU replay observes
  the stock stepper calling the setter **once** with 4:3 from XPN.
  There is no last-value fallback or forced write if blocked.
* The trial keeps the existing release and OK hooks, context checks,
  busy checks, 174 BODY and descriptor restoration. The gate passes
  the selected item to the grey check. Only 174 posts OK. For 396 it
  calls `0x6F394534` with the same 92-byte frame as Live Control Right,
  then returns zero. No new settings, memory allocation or boot path.
* See [evidence](../../research_notes/E-P1%20Fn%20aspect/README.md)
  and the [camera procedure](../releases/e-p1-v2.7-fnar-test.md).
