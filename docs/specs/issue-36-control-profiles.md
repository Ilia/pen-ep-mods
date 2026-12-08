# Spec: issue #36 (CT-09) save and restore control configurations, builds `e-p1-v26-ctl` (stage 1) and `e-p1-v26-ctlcard` (stage 2)

Issue: https://github.com/Ilia/pen-ep-mods/issues/36 (CT-09). Prerequisites in the issue: CT-01 (#28, shared Fn builder), CT-10 (#37, folded in: original assignments preserved).
Related: #28 (value lists, `fn_act`), #29 (card-file loader `BUTTONS/BUTTONS.TXT`, same start-up hook), #119 (loader pattern), #117 (dial / ring settings 107-114), #26 (reload).
Date 2026-12-08. Static research, nothing built, nothing flashed. Labels: **V** read from the bytes (address given), **I** inferred, **U** needs a camera measurement.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Stock = `firmware/OLY_E_068_1402_0000_0000.BIN`, unpacked block 0 (`tools/oe.py`).

## 1. Goal and acceptance (from the issue)

Save and restore control mappings with versioning, default reset and invalid-ID recovery; no proprietary firmware changes during settings import. Acceptance folded in from #37: with the feature off every button and dial behaves as stock; a new action is only an opt-in choice.

| ID | Criterion | Pass if |
|---|---|---|
| AT1 | Power cycle keeps valid mappings; reset restores stock defaults; malformed or old config and an interrupted save leave the last valid or default mapping; no adjacent setting damaged | camera test section 7 (T1-x, T2-x) |
| AT2 | Invalid or unavailable input, incompatible context | no partial state, no hang, no unrelated setting changed; feature off = stock |
| AT3 | Regression | `docs/camera-checklist.md` rows 1-13, P/A/S/M, ART, menu, playback, capture, power cycle; `tools/photo_check.py` 0 errors |
| AT4 | Evidence | sha256 of stock and builds, readings, test log in `bodies/e-p1/NOTES.md` |

Non-goals: LUT authoring actions (issue text), movie, new stock-visible settings (FR2), changing a pinned spec, binding OK / shutter / power / mode dial, settings other than controls.

## 2. How it works in stock (facts the design stands on)

### 2.1 Settings store and slots

| Fact | Address | Label |
|---|---|---|
| Info API: get 0x6F34CA1E(id) `[d2,d3],12`, set 0x6F34CA65(id, value) `[d2,d3,a2],16`, reset 0x6F34CAB4, default 0x6F34CAEC. Ids 0-430 go to prm tags through the table 0x6F3E4850 (4 B per id: tag u16, sub-index u16; getters 0x6F34CB25 / 0x6F34CBAE). Other id ranges: 1000-1026, 3000-3015, 4000-4019, 6000-, 10000-10116 | 0x6F34CA1E.. | V |
| prm tags: registration records `{tag u16, count u16, inline default}` in ROM lists. 0x85D4 count 0x1388 (5000) at 0x6F2D4E24; 0x8B64 count 0x03E8 at 0x6F2DA6C0; 0x8B54 count 0x01F4 at 0x6F2D9EEC. Tag width = `tag & 3` bytes, 0 means 4 (0x6F1BEE70) | listed | V |
| Slot arrays: **0x85D4** = 5 slots x 862 entries (index = slot*862 + bank*431 + id; 4,310 of 5,000 used, **690 spare**), **0x8B64** = working array (862), **0x8B54** = mirror of the live values (431, index = id). Copies: slot -> working 0x6F34CBE7(slot) (862 entries), working -> slot 0x6F34CC1B(slot), slot get 0x6F34CC4F(id, slot, bank), working get/set 0x6F34CC7C / 0x6F34CCA1, mirror get/set 0x6F34CCC6 / 0x6F34CCE5, **mirror -> live, all 431 ids, 0x6F34CD05** (calls 0x6F34CCC6 and 0x6F34CA65 per id: generic store, no dependants) | listed | V |
| Which prm device (flash, EEROM, mode memory, BKRAM) stores the three arrays: not read. The device is chosen by the RAM address of a tag's data (0x6F1C0327: 1 = 8 KB CSV, 2 = 6 KB CPRAM, 3 = 60 B BKRAM, 4 = 128 KB FLASH, 6 = 64 KB EEROM, 7 = 64 KB MODE, 9 = ...). Stock Myset and Reset slots survive power-off for users (I) | 0x6F1C0327 | U (device), I (persistence) |
| Slot meaning: slot 1 / 2 = RESET1 / RESET2 (flag items 1003 / 1004, text 486 / 487), slot 3 / 4 = MY MODE1 / MY MODE2 (items 1005 / 1006, text 482 / 483). Menu rows bind them near 0x6F428900 (`{6,0x10,0x1E6,0xFF00,0x3EB}`) and 0x6F428ED8 (`{.., 0x1E2, 0xFF00, 0x3ED}`). Items 1005 / 1006 are shown in the shooting-mode list as values 34 / 59 of setting 35 only when set (0x6F3A2F9E) | listed | V |
| **Save** 0x6F3973C7(slot) `[d2,a2],12`: slot 1-4 sets item 1003-1006 := 1 through 0x6F39524F, then 0x6F39B4D8(slot, info 37) copies the listed ids from the mirror (bank 0, or the bank named by the override table 0x6F49E180 record for (info 37, info 168)) into the working array, then 0x6F34CC1B(slot) stores it. Slot 0 uses 0x6F39B380 (override table only) | 0x6F3973C7, 0x6F397416-0x6F397427 | V |
| **Recall** 0x6F397285(slot, mode) `[d2,a2],16`: for slot 3 / 4 and 0 it first loads slot 0 (0x6F34CBE7(0)), for 1 / 2 the slot itself, then 0x6F396879 -> 0x6F39B3F1(slot, mode) (mirror[id] := slot value for the listed ids) -> **0x6F34CD05 at 0x6F3968C1** (mirror -> live). Callers 0x6F3C7AC8 (mode change), 0x6F3CED95 / 0x6F3CEDC8 / 0x6F3CEDFB, 0x6F3D63EA / 0x6F3D6404 (Reset menu) | 0x6F397285 | V |
| **Clear** 0x6F397431(slot): item := 0, 0x6F39B5C1 (defaults for list A in the working array, both banks), 0x6F34CC1B(slot). **ALL RESET** 0x6F38D4DC: clears slots 1-4 then 0x6F39B15A (defaults for all ids 0-430 and 10000-10116, slots 0 and 1). **Basic reset** (info 358 = 0): 0x6F3D6379 case 0 -> 0x6F39746D -> 0x6F39B149 (list C to defaults) and the per-scene preset table | listed | V |
| Selecting a MY mode in the mode list: 0x6F3A3187 -> 0x6F397058(3 or 4, 1) then 0x6F3973C7(slot). Handler for a mode-list change with 0x6F3C79D0: when slot is 0 it saves slot 0 first. What comes back when leaving a MY mode | 0x6F3A3160-0x6F3A31CC, 0x6F3C79D0-0x6F3C7A87 | I, **U** |

### 2.2 The three id lists (u16, sorted, no duplicates)

| List | Address | Ids | Read by | Used for |
|---|---|---|---|---|
| A | 0x6F49EE6A-0x6F49F0E1 | 316 | `mov 1867116138` at 0x6F39B449 (recall, `0x6F39B3F1`), 0x6F39B530 (save, `0x6F39B4D8`), 0x6F39B5C8 (init `0x6F39B5C1`) | slots 1 and 2 (RESET1 / RESET2) |
| B | 0x6F49F0E2-0x6F49F293 | 217 | `mov 1867116770` at **0x6F39B456** (recall) and **0x6F39B53D** (save); counts `mov 217` at 0x6F39B45C and 0x6F39B543 | slots 0, 3, 4 (MY MODE1 / MY MODE2) |
| C | 0x6F49EC4C-0x6F49EE5F | 266 | 0x6F39B14B, 0x6F39B602 | basic reset to defaults |

A scan of block 0 for the 32-bit values 0x6F49F0E2 and 0x6F49EE6A finds exactly the references above (V). The selector is `cmp 1 / cmp 2` on the slot byte at 0x6F39B43F-0x6F39B445 and 0x6F39B526-0x6F39B52C (slot 1 or 2: A, 316; otherwise B, 217).

| Control setting | id | In A | In B | In C | Default (u32 table 0x6F49E3A8) |
|---|---|---|---|---|---|
| Fn button | 71 | yes | **no** | yes | 362 |
| key 0x112 (no menu row) | 74 | yes | **no** | yes | 2053 |
| arrows up / down / left / right | 77 / 78 / 79 / 80 | yes | **no** | yes | 9 / 2053 / 424 / 12 |
| dial functions P 107 / 108, S 109 / 110, A 111 / 112, M 113 / 114 | 107-114 | yes | **no** | **no** | 123 / 123, 5 / 5, 4 / 4, 5 / 4 |
| ids 105, 106 (names not decoded) | 105, 106 | yes | no | yes | 1 / 0 |
| Picture Mode, aspect, IS | 174, 396, 429 | yes | yes | yes | |
| PEAKING | 264 | no | no | yes | 0 |

Value lists (record table 0x6F4A40A8, 275 x 20 B `{u16 info, u16 flags, ptr values, ptr, u16 n, u16 width, u16}`): 71 at 0x6F4A4800 (10 values 362 162 121 2123 129 33 2097 178 418 2000), 74 at 0x6F4A4814 (2053 2166-2170), 79 at 0x6F4A4828 (424 426 2 24 418 429), 107 at 0x6F4A4350, 109 at 0x6F4A4378, 111 at 0x6F4A4364, 113 at 0x6F4A438C. **No record for 77, 78, 80, 108, 110, 112, 114, 105, 106** (V). #28 moves and extends the Fn lists; validation in stage 2 must use its tables.

### 2.3 Card file API

- **Read (V, existing):** `0x6F1BC9E7(d0 = 0x22660EA5, d1 = 114, a0 = req)`, `[d2,d3,a2,a3],76`, 48-byte request, status in d0 (0 ok, 0x0E0C file not found, 0x0E00 folder not found, 0x0D0E not mounted), card ready flag u16 0x602090CC. Layout: `research_notes/E-P1 SD loader/file-api.md` (+4 op, +6 device 0, +8 -1, +12 folder `"CONTROLS   "` + NUL, +16 `"CONTROLSTXT"`, +20 uncached buffer, +24 sectors, +28 bytes in / size out).
- **Write (stage 2 calls #52's shared `sd_put`; this spec builds no request of its own):** `int sd_put(dir, name, buf, bytes)` at 0x6F341D40 (`issue-52-live-view-screenshot.md`; 256 B, ends 0x6F341E3F; 0x6F341E40-0x6F341FFF held for #95). It refuses with 0x0D0E if `u16 0x602090CC == 0`, builds the 48-byte request (+6 0, +8 -1, +12 dir, +16 name, +20 buf, +28 bytes), calls the same RPC with `d1 = 113` (0x71) and returns the status (also kept in #52's `sd_last`). Behind it (V code, not run on the camera by this project, #52 S0 is the first test): file-task handler 0x6F228F86 -> 0x6F2259BD (sets op 0) -> 0x6F2259DE: whole file write, an existing entry of that name is removed, no append; the folder must already exist (0x0E00), no mkdir request was found. Our call: `sd_put("CONTROLS   ", "CONTROLSTXT", buf, bytes)` with `buf` the 512-byte aligned uncached sector buffer of 3.2 and `bytes` the text length; on 0x0E00 (no folder) the export does nothing (no root retry, D6).
- Status codes and the card-ready gate as in the loader spec #119. Direct call 0x6F52F1D8 / 0x6F2259BD is not used (bypasses the file task).

## 3. Design

| Stage | What | Effort | Card write needed |
|---|---|---|---|
| 0 | Camera test of stock Reset1/2 and Myset (section 7). No build | none | no |
| 1 `e-p1-v26-ctl` | Controls are stored by MY MODE1 / MY MODE2: list B is replaced by B' = B + {71, 74, 77, 78, 79, 80, 107-114} (231 ids) | **S** (4 immediates, 462 B list) | no |
| 2 `e-p1-v26-ctlcard` | `CONTROLS/CONTROLS.TXT` import at start-up, "SAVE CONTROLS" export, "reset to defaults" | **M** (about 800 B code and data, one RAM sector buffer) | yes (U) |

Stage 1 and stage 2 are independent. Stage 1 gives two named profiles (MY MODE1 / MY MODE2) through the stock UI. Stage 2 gives portable, human-readable profiles. Recommended order: stage 0, stage 1, stage 2 only after #28 and #29 exist.

### 3.1 Stage 1 patch sites (new spec `builds/e-p1-v26-ctl.json`, starts from `builds/e-p1-v25.json`)

| # | Address | Block-0 offset | Stock -> new | Size |
|---|---|---|---|---|
| 1 | 0x6F39B456 (restore, B pointer) | 0x20A036 | `e2 f0 49 6f` -> `00 98 33 6f` | 4 B |
| 2 | 0x6F39B45D (restore, B count `mov 217,d0` imm16) | 0x20A03D | `d9 00` -> `e7 00` | 2 B |
| 3 | 0x6F39B53D (save, B pointer) | 0x20A11D | `e2 f0 49 6f` -> `00 98 33 6f` | 4 B |
| 4 | 0x6F39B544 (save, B count) | 0x20A124 | `d9 00` -> `e7 00` | 2 B |
| 5 | **B' list at 0x6F339800-0x6F3399CD** | 0x1A83E0 | 0xFF -> 231 u16 ids, sorted (hex in scratch `research/36/newB.hex`; generated by the builder from the stock list B plus `CTL_IDS`) | 462 B |

Stock bytes of rows 1-4 were read from the unpacked block 0 (V). The old list B stays as dead data. Every id in B' is below 431, so the slot array layout is unchanged. The builder derives B' from the stock list, not from a constant, and asserts it.

`CTL_IDS` (decision D2): `[71, 74, 77, 78, 79, 80, 107, 108, 109, 110, 111, 112, 113, 114]`.

Known consequence: slots registered on v25 hold stale values for the new ids (they hold the working-array content of the last recall or the factory defaults, I). Recalling such a slot applies those values once. Register the slot again after flashing.

### 3.2 Stage 2 design (`builds/e-p1-v26-ctlcard.json`, starts from the merged #28 build or `builds/e-p1-v26-ar5p.json`)

File `CONTROLS/CONTROLS.TXT` (name `"CONTROLSTXT"`), ASCII, LF or CRLF, at most 512 bytes, one sector:

```
PENCTL 1
FN=129
UP=9
DOWN=2053
LEFT=424
RIGHT=12
DIAL_P1=123
...
END
```

| Rule | Value |
|---|---|
| Header | first line `PENCTL 1`; unknown version: reject all (versioning) |
| Keys | `FN` 71, `UP` 77, `DOWN` 78, `LEFT` 79, `RIGHT` 80, `KEY112` 74 (D2), `DIAL_P1 DIAL_P2 DIAL_S1 DIAL_S2 DIAL_A1 DIAL_A2 DIAL_M1 DIAL_M2` = 107-114 (D2); at most 15 lines; a key twice: reject |
| Values | decimal number in v1 (D4); must be in the id's allowed list: 71 from #28's merged list, 74 / 79 from the stock records, 77 / 78 / 80 from the #29 list `{9, 2053, 12, 424, 2, 24, 418, 429}`, dial ids from record 107's list (**not decoded**, U: decide before build) |
| Trailer | last line `END`; missing = truncated file = reject |
| Validate | pass 1: parse and check every line into a 16-entry RAM table; pass 2 (only if pass 1 had no error): apply each changed value with 0x6F39524F(id, value). **Never a partial apply** (FR3) |
| Recovery | any error: change nothing, no write, camera keeps the current mapping. Missing file or missing folder: nothing |
| Default reset | Fn action "CONTROLS DEFAULT" (or a file with `DEFAULT` on line 2): writes `[0x6F49E3A8 + 4*id]` for the listed ids (V values in 2.2) |
| Export | Fn action "SAVE CONTROLS": formats the current values (0x6F34CA1E) into the sector buffer, then one call `sd_put` (#52). A status other than 0 is ignored; the camera state is never changed by an export |
| When | import at start-up through the shared wait hook 0x6F52FB4E (one dispatcher with #29 / #67), gated on 0x602090CC, once per boot (D3) |

Code outline (C in the stage-0 harness style, ABI `add -12,sp` before calling C, as #29): `ctl_import()` (request, parse, validate, apply), `ctl_export()` (format, one `sd_put` call, no request code of our own), `ctl_defaults()`. Table `CTL_KEYS[15] {name[8], id, list ptr}` in the same claim. New code about 480 B (the request builder and RPC glue are now #52's), data about 150 B, one 512-byte uncached sector buffer (I, not assembled yet). Not a second `sd_put` caller at the same time: the export is one call from the same task that serves #52's hook (see 6), never inside a capture, never together with a screenshot in the same tick.

Free space for stage 1 and stage 2 (D5): **0x6F339800-0x6F339DFF (1,536 B)**, one pocket for two independent builds. Stage 1: B' at 0x6F339800-0x6F3399CD (462 B, spare to 0x6F3399FF). Stage 2 (no B'): code and tables 0x6F339800-0x6F339BFF (1,024 B; needs about 630 B, I), the 512-byte sector buffer 0x6F339C00-0x6F339DFF (512-aligned; RAM alias 0xAF339C00 for the uncached access). A build with both would need about 1,600 B (462 + 630 + 512) and does not fit; if D1 picks stage 1 + 2, ask the coordinator for 256 B more (candidate 0x6F336200-0x6F3362FF, not in any spec) or drop the DEFAULT action (about 80 B). Stage 2 also needs #52's `sd_put` (0x6F341D40) in the same build, so it is built on top of #52, and #52's `sd_put` rule applies: one call at a time.

## 4. New menu entries, settings, text

- Stage 1: none. No new setting, no new text.
- Stage 2: two Fn values in #28's registry ("SAVE CONTROLS", "CONTROLS DEFAULT"): ids from #28's free pool (decide with #28; do not take 174-177, 388, 396, 2171). Names are #28's text entries. No new persistent setting (FR2); the state is the card file.

## 5. Builder, unit tests, mutation, CRAP

1. `research_notes/E-P1 control profiles/build_ctl.py` (new; pattern of `E-P1 2.6 stage 0/build_s0.py`; reuses `tools/make.py` apply / verify): reads `builds/e-p1-v25.json`, asserts every `expect` (rows 1-4), derives B' from block 0, asserts the claimed range is 0xFF in stock and in the base build, asserts no overlap with the claims in `docs/specs/README.md`, writes `builds/e-p1-v26-ctl.json` (no pin until the camera passes).
2. pytest `test_ctl.py`: B' is sorted, unique, a strict superset of stock B, every id < 431 and in `CTL_IDS` or stock B; the four patched immediates read back as pointer 0x6F339800 and count 231; len(B') x 2 = 462; nothing outside the claim and the four sites is written; old list B bytes unchanged; builder rejects a base with a changed `expect` byte.
3. Stage 2: `mn10300-elf-run` simulator (stage-0 harness) with fakes for 0x6F1BC9E7 (serves a fixture) and `sd_put` (records dir, name, buf, bytes; returns a chosen status), 0x6F34CA1E, 0x6F39524F, 0x602090CC. Cases: good file; every bad file of 7.3 (no setter call at all); duplicate key; missing END; value not in list; 4 KB file; folder missing (0x0E00); `sd_put` status error (0x0D0E, 0x0E00, other): no state change; export bytes equal the expected text; `sd_put` is called once with dir "CONTROLS   ", name "CONTROLSTXT", a 512-aligned buf and `bytes` = text length. The request fields themselves are #52's test.
4. Mutation: AST mutator on `build_ctl.py` (as the ar5 builders); text mutator on the stage-2 C (constants, branch senses, line cap, list bounds). Every survivor is a missing test or a named equivalent mutant. Expected: builder score reported with survivors listed; stage 1 has no C.
5. CRAP, threshold 30: each stage-2 function complexity <= 8 (`ctl_import` splits into `parse_line` and `validate`); `coverage.py` branch + `radon` for Python; report per function. Stage 1: `build_ctl.py` functions only.

## 6. Dependencies and clashes

- **Free space claim of this spec (moved 2026-12-08 after the #52 clash):** 0x6F339800-0x6F339DFF (1,536 B; stage 1 B' 0x6F339800-0x6F3399CD; stage 2 code 0x6F339800-0x6F339BFF and sector buffer 0x6F339C00-0x6F339DFF, RAM alias 0xAF339C00). No other claim: #36 no longer takes 0x6F33DC00-0x6F33DFFF (#52 has 0x6F33DC00-0x6F33DEFF, #78 0x6F33DF00-0x6F33DFFF) and no longer takes 0x6F341D40-0x6F341FFF (#52 `sd_put`, 0x6F341E40-0x6F341FFF held for #95). Checked 2026-12-08 after `git pull` (HEAD 4c53bcf, every row of the README table and every spec in `docs/specs/`): the pocket sits between #67 (0x6F338000-0x6F3397FF, RAM 0xAF339000-0xAF3397FF) and the s0 RAM variables (0xAF339E00-0xAF339E8F: #49, #42, #52, #53); no spec text names 0x6F339800-0x6F339DFF or the RAM alias 0xAF339800-0xAF339DFF (grep of all specs). Stock is 0xFF over all 1,536 B (V); no 32-bit word with a 0x2F / 0x6F / 0xAF / 0xEF alias and no `dc` / `dd` rel32 in block 0 points into it (V, scan). Build-op overlap check (V): all 56 `builds/*.json` specs for E068 applied with `tools/make.py` `apply`; none changes a byte of 0x6F339800-0x6F339DFF. The #67 `.text` cap 0x6F337FFF and the shared s0 run end 0x6F339E00 are not touched.
- Code sites 0x6F39B456, 0x6F39B45D, 0x6F39B53D, 0x6F39B544: no other spec touches 0x6F39B3xx-0x6F39B5xx (grep of all specs).
- #29 / #36 share the start-up hook 0x6F52FB4E and should share one sector buffer and one loader (D5).
- **#52 (`sd_put`):** stage 2 calls it for the export; no write code of ours. #36 stage 2 depends on #52's build (or on #95 if #52 is dropped, the function is the same). It may only be called from the mov-task / Fn hook, one call at a time, never inside a capture (#52 rules). #52 stays the owner of 0x6F341D40-0x6F341E3F; if #52's `sd_put` signature changes, only the call site of `ctl_export()` changes.
- #28's registry: two new Fn ids and their text entries.
- Settings 107-114 are also read by #117 (dial-ring work) and #34 (button-dial combos): they only read, nothing is written here except by the user's file or Myset.

## 7. Camera test checklist

Flash one build at a time, from stock or v25. Never open the card door while the lamp blinks.

### Stage 0 (stock v25, record the answers)

| # | Do | Record / pass if |
|---|---|---|
| T0-1 | Find the Reset/Myset menu | path and wording written down |
| T0-2 | Fn = MF, left arrow = ISO, P dial function non-default. Register RESET1 (SET). Change Fn to RAW, arrow to WB, dial back. Recall RESET1 | **expect all three restored (I)**; record |
| T0-3 | Same with MY MODE1 | **expect Fn, arrow and dial unchanged (I)**; record |
| T0-4 | Power-cycle after T0-2 and T0-3 | slots still registered? Fn kept? |
| T0-5 | Enter MY MODE1, change Fn, leave (P) | what Fn is now (U) |
| T0-6 | ALL RESET | Fn = FACE DETECT; slots cleared; arrows default |

### Stage 1 (`e-p1-v26-ctl`)

| # | Do | Pass if |
|---|---|---|
| T1-1 | Fn = MF; register MY MODE1; change Fn to RAW; recall MY MODE1 | Fn = MF again |
| T1-2 | Slot registered on v25, recall on v26-ctl | Fn / arrows take stale values (note them); register again, recall: correct |
| T1-3 | MY MODE1 and MY MODE2 with different arrows, switch between them | each recall gives its own mapping |
| T1-4 | Power cycle with a registered slot | slot and mapping kept |
| T1-5 | Fn = a #28 value (if merged), register, recall, flash stock-like values | no hang; unknown value is a no-op |
| T1-6 | RESET1 / RESET2, ALL RESET, Custom Reset | as T0 |
| T1-7 | `docs/camera-checklist.md` rows 1-13; `tools/photo_check.py` | 0 errors |

### Stage 2 (`e-p1-v26-ctlcard`)

| # | Do | Pass if |
|---|---|---|
| T2-1 | No `CONTROLS/` folder | boots as v26-ctl, nothing written to the card |
| T2-2 | Good file; power cycle | values applied, kept after power cycle |
| T2-3 | Bad files: unknown key, unknown value, no `END`, `PENCTL 2`, empty, 4 KB, binary, duplicate key | nothing changes, no hang |
| T2-4 | SAVE CONTROLS; read the file on a computer | version line, ids, values, END, valid text |
| T2-5 | SAVE CONTROLS with no folder, then with a full card | no hang, settings unchanged |
| T2-6 | Power off during an export (lamp on) | next boot ok; file missing or complete, never half-applied (card checked on the computer) |
| T2-7 | CONTROLS DEFAULT | Fn 362, arrows 9 / 2053 / 424 / 12, dials 123 / 5 / 4 / 5 |
| T2-8 | Rows 1-13, Fn values, power cycle | as v25 |

## 8. Regression list

Fn press for every stock value; left arrow with its 6 values; Reset1 / Reset2 / Myset1 / Myset2 recall with controls untouched in stage 0 builds; basic reset and ALL RESET; Live Control and menus; photo decode; power cycle; OK-held updater; IBIS and film-look hooks of v25; every user of setting 71 (#28, #29, #31-#34, #50, #51, #66, #71).

## 9. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| Stage 1 makes MY mode change controls (stock Myset did not) | surprise; CT-10 | V (code), decision D1 |
| Stale values in old slots | one wrong mapping after the first recall | I |
| Generic store 0x6F34CD05 skips dependants | none for Fn and arrows (read at press time) | I |
| `sd_put` (#52) never run on the camera, FAT error or the file task blocks | no file, or a hang during an export; first test is #52 S0, our T2-4 / T2-5 repeat it | U |
| Interrupted export | file missing or short (rejected by the missing END) | I |
| A file applies at every boot (D3) | menu changes revert at the next start | by design |

Rollback: power off, flash the previous file (README "Going back"); hold OK at power-on with the card for the updater (runs before the changed code; stage 1 changes only constants in segment A and 0xFF). ALL RESET clears the four slots.

## 10. Decide before build

| ID | Decision | Options |
|---|---|---|
| D1 | Which stage, and may Myset carry controls | stage 0 only (Reset1/2 already do it), stage 1 (recommended after T0), stage 1 + 2 |
| D2 | `CTL_IDS` | proposed 14 ids; add 74 (no row), 105 / 106 (unknown) or drop 107-114 |
| D3 | Import | every boot (file wins) or only by an Fn action |
| D4 | File values | numbers (v1) or names from #28's table |
| D5 | Stage 2 space and buffer | 0x6F339800-0x6F339DFF (stage 2 code + 512 B buffer), shared with #29's buffer, or split; a combined stage 1 + 2 build needs 256 B more |
| D6 | Folder | owner creates `CONTROLS/` (no mkdir known) |
| D7 | Dial value lists | validate against record 107 (list not decoded, U) or exclude the dials from the card file |
| D8 | Value for Fn ids of the two new actions | from #28's pool |

## 11. For `docs/specs/README.md` (the coordinator adds these)

Clash index:
- **Myset id list B (0x6F49F0E2) and its four users 0x6F39B456 / 0x6F39B45D / 0x6F39B53D / 0x6F39B544 (#36 stage 1):** only #36 edits them. B' (231 ids) lives at 0x6F339800. A and C are read-only.
- **Card-file loader and sector buffer (#29, #36 stage 2, #119):** one loader, one 512-B buffer; start-up through the shared hook 0x6F52FB4E.
- **SD write (#52 `sd_put`, #95, #36 stage 2):** #36 stage 2 is a third caller of #52's `sd_put` (0x6F341D40); it writes no request of its own and takes no range in 0x6F33DC00-0x6F33DFFF or 0x6F341D40-0x6F341FFF.

Claimed free space (add to the table):

| Range | Spec |
|---|---|
| 0x6F339800-0x6F339DFF (1,536 B: stage 1 list 0x6F339800-0x6F3399CD; stage 2 code 0x6F339800-0x6F339BFF and 512-B sector buffer 0x6F339C00-0x6F339DFF, RAM alias 0xAF339C00; the two stages are separate builds) | #36 control profiles (stage 1, stage 2) |
