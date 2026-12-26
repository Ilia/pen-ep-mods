# Spec: issue #50, toggle individual overlays (SA-13): `e-p1-v26-ovt`

Issue: https://github.com/Ilia/pen-ep-mods/issues/50 (SA-13). Prerequisites in the issue: #49 (SA-12, `docs/specs/issue-49-overlay-compositor.md`) and #28 (CT-01, Fn list).
Related: #41 meter, #42 battery, #17 film name, #51 clean view. Date 2026-12-08. Static research, nothing built, nothing flashed.
Labels: **V** read from the bytes (address given) or from a verified note, **I** inferred, **U** needs a camera measurement.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. "v25 op N" = index N in `builds/e-p1-v25.json`.

## 0. Update 2026-12-10: menu rows on our own storage (supersedes the Fn ring of sections 3-6)

Owner, 2026-12-10: one **Custom Menu row per overlay** instead of the Fn "SCREEN AIDS" ring. Static research (Opus, 2026-12-10, nothing built). Labels as below.

**Verdict: feasible, design H.** Table edits alone cannot map new info ids into spare 0x85D4 entries: every id 0-430 and 1000-1026 already has a tag (V, tables 0x6F3E4850, 0x6F3E4F0C); the tag-only ranges have index 0 (V).
Design H: a reserved info-id range **7040-7047** (no immediate of 7040-7047 anywhere in block 0; highest stock item id 2215, V) read and written by two 5-byte entry hooks:

| Patch | Address / block-0 offset | Stock -> new |
|---|---|---|
| Info getter hook | 0x6F34CA1E / 0x1BB5FE | `83 1f 2d 70 17` -> `jmp <stub>`; stub: `id - 7040 < 8` -> `prm_get(0x85D4, 4928 + k)` (0x6F1C0401), `ret [d2,d3],12`; else replay, `jmp 0x6F34CA23` |
| Info setter hook | 0x6F34CA65 / 0x1BB645 | `87 82 1e aa 09` -> `jmp <stub>`; stub: same test -> `prm_set(0x85D4, 4928 + k, value)` (0x6F1C044E), `ret [d2,d3,a2],16`; else replay, `jmp 0x6F34CA6A` |

- How a row reads / writes (V): value lookup 0x6F394668 falls back to the raw getter 0x6F34CA1E(item) when the item has no value record and no runtime handler; the setter path 0x6F3946E0 -> 0x6F39524F -> 0x6F394645 writes the bank copy only for ids <= 430, then calls the info setter 0x6F34CA65.
- Storage: raw u32 values at tag 0x85D4 indices **4928-4935** (amends #92's claim of 4936-4999; the rest of 4310-4935 stays free), saved like #92's store (camera-passed: power-off and battery pull). Entry hooks keep the info reset / default (0x6F34CAB4, which resets by whole tag) a no-op for our ids: hooking the id-to-tag helpers instead would let a reset wipe the whole 0x85D4 array (V).
- ALL RESET, CUSTOM RESET, Reset1/2 and Myset cover ids 0-430 only: the toggles survive them and are not part of a Myset (V; consistent with #92 D4).
- Rows: the #89 builder gains `add_row` (op-52 entry `{1,0,eOFF},{1,1,eON}`, item pair, group insert, state tables, about 3 elements per row; element ids from 4780-4807). Labels: no free text space; re-point 4 of texts 549-557 (unreferenced, I) to new English records in the seg A tail ("BATTERY %", "FOCUS METER", "FILM NAME", "CLEAN VIEW"); OFF / ON reuse stock texts.
- Rows per Custom Menu now: A 9, B 10, C 2, D 12, E 11, F 5, G 8, H 6 (12 rows is a stock case).
- The compositor (#49) reads `ov_effective` bits from getter(7040 + k).
- U (camera): a 0/1 row with no value record (left / right cycling and wrap); 13+ rows in one menu; label pixel width.
- Alternative (b), forwarding to `cfg_get` / `cfg_set` field F0: needs C on the UI task and breaks #92's one-writer rule; not chosen unless the owner wants one CRC-protected record.
- **Decisions 2026-12-10:** labels English only, "BATTERY %", "FOCUS METER", "FILM NAME" (owner). Placement and CLEAN VIEW taken at the proposed defaults (owner answered the labels only; can be changed before the build): FOCUS METER in Custom A (10 rows), BATTERY % and FILM NAME in Custom F (7 rows); CLEAN VIEW gets no saved row (#51 keeps it in RAM).
- Camera steps: (1) canary: hooks + one row; OFF / ON, wrap, power-off, battery pull, ALL RESET, Myset recall, flash to stock and back; (2) all rows wired to the overlays + regression.

**As built, 2026-12-23 (`e-p1-v27-overlays4`): design H with these differences.**

- **A row needs a value record** (V, 0x6F39C268 users): without one 0x6F39C041 returns kind 0, and next / previous do nothing. Stock's 275 records
  sit in a packed table with a packed node array in RAM (0x60242CB4, the next variable follows at 0x6024354C), so neither can grow. A third hook on the
  builder's loop end (0x6F39BBE6, 6 B, `fa c9 13 01 c4 cb` -> `jmp` + `nop`) links two static nodes to two records of our own.
- The getter returns 1 only for a stored 1: an entry never written, or junk, is OFF.
- Stubs and the two value records: 0x6F335C00-0x6F335D6B; nodes and the two working tables 0x6F335F00-0x6F335F53 (RAM, through the 0xAF name),
  in the last 1 KB of #84's `core`.
- **The pop-up's working copy** (camera, 2026-12-23, `e-p1-v27-overlays2`: the pop-up opened on OFF and down did nothing). While a pop-up is open the
  menu keeps the value in two working tables: read / write 0x6F39AFB8 / 0x6F39AF50 (table A, the cursor) and 0x6F39B089 / 0x6F39B021 (table B), filled
  from the getters when a pop-up opens by 0x6F39AD58 / 0x6F39ADD6 (called by 0x6F394A6C). Stock has entries only for ids 0-430, 1000-1026,
  3000-3015 and 4000-4019, and all but 4003 of those have a stock setting, so no id there is free for us. Six more hooks: the four table functions
  (5 B each at their entries) and the end of both copy loops (7 B: `cmp 20,d3; blt; ret`), with tables of 8 entries for 7040-7047.
  **Camera, 2026-12-23 (`e-p1-v27-overlays`):** with the records in the #89 arena the rows did not move off OFF. The builder runs at start-up
  before the raised section A tail is surely loaded, so anything it reads must be in stock's loaded sections. `emulator/ep1/rows.mjs` now clears
  0x6F4BE850-0x6F4CFFFF while the builder runs.
- Rows: 7041 FOCUS METER (Custom A, last), 7042 FILM NAME (Custom F, last). Elements 4781-4785 and 4786-4790, copies of BULB FOCUSING's five
  (608, 610, 609, 611, 612). States 135-138: the state table grows in place to 0x6F33003B; state map and both state lists are copies in the #89 arena.
- Labels: English texts **549 and 550** point to new records in the seg A tail by their uncached name. They are the PictBridge paper sizes B1 and B2
  (elements 3142 and 3143, V), so a direct print dialog in English shows our labels for those two sizes. In other menu languages the rows show the
  stock texts of 549 / 550.
- The build includes the #89 contract with its three camera-passed features (PEAKING LVL in Custom F, SLOW LIMIT in Custom E as MIN SHUTTER).
  From `overlays7`: without the PEAKING LVL move (owner, 2026-12-23: it stays right under PEAKING in Custom A).
- BATTERY % (7040) gets its row when #42 has a percentage to show. Adding a row is one entry in `ROWS`, one record symbol and one node.
- The emulator lab clears RAM above stock's seg A end; `emulator/ep1/sega.mjs` gives its workers the end the image itself loads.

## 1. Goal and acceptance (from the issue)

Let the owner switch each implemented overlay on and off on its own, from the menu and optionally from an assignable action; respect a persistent default and safe contexts; keep stock behaviour and stored settings when not used.

| ID | Criterion (SA-13-AT) | Pass if |
|---|---|---|
| T1 | Toggle every supported overlay independently, reopen the menu, power-cycle | each overlay follows its own switch; the others do not change; state after power-cycle = the chosen persistence (D1); entries for unsupported overlays do not exist |
| T1b | Clean view | with #51 CLEAN set, nothing is drawn; clearing CLEAN brings back exactly the same overlays (preferences untouched) |
| T2 | Negative / fallback | action pressed in menu, playback, Live Control, face detection, magnify, HDMI: no change of state, no hang, no unrelated setting changed; Fn set to any stock value behaves as stock |
| T3 | Regression | `docs/camera-checklist.md` rows 1-13; Fn PICTURE MODE (v25) still works; `tools/photo_check.py` 0 errors, no overlay pixels in any JPEG/RAW |
| T4 | Evidence | sha256 of stock and build, readings, open items in `research_notes/E-P1 overlay toggles/README.md` |

Non-goals: new menu rows, a setting per overlay, a card config file (that is PL-10), changes to peaking colour logic.

## 2. What exists and what does not (facts)

| Fact | Where | Label |
|---|---|---|
| PEAKING (OFF / R / Ye / W, setting 264, tag 0x9A21) and ZEBRA (OFF / LOW / NORMAL / HIGH, setting 30, tag 0x81F1) already have Custom Menu A rows and are saved by the camera. They already toggle independently of everything else | `e-p1-v26-sa-both2`; screen aids README | V (camera: PEAKING; ZEBRA built, sa-zebra passed) |
| No setting is left for a new menu row: 30, 399, 264 are all used; 73 and 74 are not usable for a row | #49 spec s2; screen aids README Part B | V |
| So a menu toggle for METER / BATT / LABEL cannot exist unless a row is given up (#49 D2 option b) | | I |
| #49 state: `ov_user` byte at 0xAF339E02 (.data), bits 2 BATT, 3 METER, 4 LABEL, 7 CLEAN; one writer `ov_set(bit, on)`; `ov_effective()` builds the enable mask each pass | #49 spec s3.1 | V (design) |
| Fn button = key 0x0D, assignment = setting 71 (tag 0x8612, 2 bytes). Release handler 0x6F3B7A3C calls 0x6F361C5E(13) for the function code; a value not in the 52-record table 0x6F3E94B0 gives code 0 | Fn film looks README | V |
| v25 hooks the return of that call: 0x6F3B7A67 (offset 0x226647) = `dc 99 ce df ff` = `jmp 0x6F1B4900` (stock `82 aa 00 c8 32`). R at 0x6F1B4900 (148 B, v25 op 168): `mov d0,d2; cmp 0,d2; beq +7`; non-zero code -> `jmp 0x6F3B7A6C`; code 0 -> GATE 0x6F332B00 (compares setting 71 with 174) -> flag 90 + post OK press; the common end is `clr d2; jmp 0x6F3B7A9C` | disassembled from the v25 image | V |
| Value 175 and value 2171 are in no record of the table 0x6F3E94B0, so they map to code 0 like OFF | table read, 52 records | V |
| Fn value list of setting 71 in v25: 11 entries at 0x6F330F60 (22 B, next data starts at 0x6F330F78, so 12 entries = 24 B fit exactly); record 71 at 0x6F4A4800 (pointer 0x6F4A4804, size 0x6F4A480C = 22) | v25 ops 153, 164, 165 | V |
| Hidden persistent byte candidates: setting 265 (tag 0x9A31) and 279 (tag 0x9B11). Both have a 1-byte prm record next to PEAKING's (264: 0x6F2DBD44; 265: 0x6F2DBD4C; 266: 0x6F2DBD54; 279: 0x6F2DBDBC), are in the ALL RESET list 0x6F49EC4C (266 ids), default 0 in table 0x6F49E3A8 (265: 0x6F49E5BA, offset 0x30D19A, stock `00 00`). 266 is excluded: `mov 266,d0` at 0x6F36D48D reads it | prm list, reset list, defaults table | V |
| 265's, 266's and 279's menu rows were never in a menu; their old value records were taken over by ZEBRA / PEAKING LVL. Whether any code reads 265 or 279 by constant is not traced (the screen-aids note lists them among "read") | screen aids README s Part B and C2 | U |
| Info setter 0x6F34CA65 (d0 = id, d1 = value) and getter 0x6F34CA1E (d0 = id) go through the tag layer 0x6F1C044E / 0x6F1C0401 that the menu rows use | disassembled | V |
| Free text 456 (English "{492} MONOTONE", block 1 offset 0x21E95A, 30 B record, GUI 512): no element references it, v25 and sa-both2 do not edit it. A 3-run record of 11 chars is 28 B and fits | Fn film looks README; block-1 bytes read; both specs' block-1 ops | V (bytes, ops), I (unused) |
| No free help text is left (350 is v25's). Free element ids: 3884-3939 (56) | Fn film looks README | V |
| The Fn assignment screen with 11 entries is camera-passed (rc6); the layout with 12 is not known | NOTES 2026-12-07 | U |

## 3. Design

### 3.1 The state and the trigger

| Piece | Choice | Why |
|---|---|---|
| Overlays on the ring | BATT, METER, LABEL (the three that have no row). PEAKING and ZEBRA stay on their rows | their rows already persist and toggle; a ring entry would have to remember the colour / level |
| Trigger | new Fn FUNCTION value **175** "SCREEN AIDS" (opt-in: no stock value changes) | the only assignable button the repo can add a value to (v25 method); CT-01 is the same job |
| What one Fn press does | ring step in **Gray order**: position `i` = inverse-Gray of the 3 bits `(ov >> 2) & 7`; new bits = Gray((i + 1) & 7). Exactly one overlay flips per press, all 8 combinations visited in 8 presses | no extra state byte; works whatever the current bits are; "individual toggle" holds on every press |
| Feedback | toast "METER ON" / "BATT OFF" / "LABEL ON" for about 2 s as a #49 text widget at a fixed rect | METER only shows in MF, so a flip made in AF would otherwise show nothing |
| Safe context | the stub runs only inside the Fn release handler (live-view shooting states, V) and requires `0x601F79AD == 1` and setting 71 == 175; any other state or value leaves through R unchanged | stock reach of Fn is unchanged |
| CLEAN (#51) | bit 7 is never touched by the ring; `ov_effective` forces 0 while it is set | preferences are untouched, T1b |

### 3.2 Persistence (decide before build, D1)

| Option | How | Survives power-off | Cost / risk |
|---|---|---|---|
| P0 | `ov_user` stays the RAM byte of #49, initial value baked as `OV_DEFAULT` | no (back to `OV_DEFAULT` at every start) | none; fails the "restart" wording of T1 only if the owner wants it kept |
| P1 (recommended) | the 3 bits live in setting 265 (tag 0x9A31): `ov_user` bits 2-4 = `fw_get(0x9A31) & 7` each pass; the stub writes with the info setter 0x6F34CA65(265, new). CLEAN stays in RAM | yes (I: same prm mechanism and neighbour tags as PEAKING; U until the canary passes) | readers of 265 not traced (U); ALL RESET writes the default (V reset list), so it returns to `OV_DEFAULT`; to make that default nonzero patch u16 at 0x6F49E5BA (offset 0x30D19A) |
| P2 | one preset row replaces ZEBRA or PEAKING LVL | yes | gives up a row; owner decision in #49 D2(b) |

`OV_DEFAULT` for the release = 0 (all three off = exactly v25 behaviour, no patch of the defaults table needed).

## 4. Patch sites (build spec `e-p1-v26-ovt`)

Start from the ops of `e-p1-v26-ov` (#49: sa-both2 + s0 + compositor). If #49 is not built yet, build `e-p1-v26-ovt` as sa-both2 + s0 + #49's ops + these; never edit any existing spec. Each row below is a new op or a replacement of a v25 op (the v25 op is dropped, same offset).

| # | Address / block-0 offset | Stock -> v25 -> new | Size |
|---|---|---|---|
| 1 | 0x6F3B7A67 / 0x226647 (v25 op 172) | `82 aa 00 c8 32` -> `dc 99 ce df ff` (jmp R) -> `jmp NR` (5 B, rel32 to the new stub) | 5 B |
| 2 | NR + `ov_fn_release` in the compositor text run from 0x6F334200 (after #49's code; budget +256 B, `SIZEOF(.text) <= 0x1000` assert of #49 stays) | 0xFF -> code | about 120 B |
| 2a | NR (asm): `mov d0,d2; cmp 0,d2; bne -> jmp 0x6F1B4900` (code != 0: unchanged path); `call ov_fn_release` (returns 1 if setting 71 == 175 and `0x601F79AD == 1`, after doing the ring step); if 1 -> `clr d2; jmp 0x6F3B7A9C` (R's own tail, V 0x6F1B4943-44); else restore d0 and `jmp 0x6F1B4900` | | about 30 B |
| 2b | `ov_fn_release()` C: read 71 via `fw_get`-style thunk of 0x6F34CA1E, test 175, `ring_next(bits)`, `ov_set` / P1 setter call, arm the toast | | about 90 B |
| 3 | value list of 71 -> 0x6F330F60 (V free: 24 B available): v25's 11 entries `362 162 121 2123 129 33 2097 178 418 174 2000` + 175 before 2000 = 12 entries, 24 B (u16 each). Record 71 size 0x6F4A480C (offset 0x3133EC) `1600` -> `1800` | 22 -> 24 B | 24 B + 2 B |
| 4 | op-52 current-value list of 71: v25's 17 records at 0x6F330F78 (204 B) -> 18 records (216 B) in a new run (the old place has only 208 B); pointer 0x6F460FC4 (offset 0x2CFBA4) re-issued, count 0x6F460FC8 (offset 0x2CFBA8) 17 -> 18; new record `{1, 175, <elem R>}` | +12 B | 216 B |
| 5 | key function of the op-52 entry (v25 op 190, 0x6F3341D0, 33 B): 174 -> key 35 (`{1,35,711}`) stays; add 175 -> key 36 (`{1,36,<elem R>}` in the list); re-assembled (about 45 B), it no longer fits before 0x6F3341F1: move it, re-issue the entry pointer 0x6F460FCC (offset 0x2CFBAC, v25 op 191) | | about 45 B |
| 6 | Fn assignment screen (element 1539): lists A (icons) 11 -> 12, B (names) 16 -> 17, C (help) 16 -> 17 entries, each `{175, element}`; copies in the new run; counts at 0x6F429AD0 (A), 0x6F429AE8 (B), 0x6F429B00 (C) and pointers at 0x6F429AD8, 0x6F429AF0, 0x6F429B08 re-issued (replace v25 ops 183-186, 157, 158) | | about 190 B |
| 7 | three new elements from the free ids 3884-3939 (slots 0x6F45AA0C + 4 x id; id 3884 = 0x6F45E6BC): name `{3, GUI 512, 178, 71}`, icon `{3, GUI <icon>, 58, 71}`, row value `{8,45,220,16,GUI <icon>,0xFF00,71,1}`; each ends with the end record, 24 B each plus the end record | | about 150 B |
| 8 | text: block 1 0x21E95A, 30 B: `0b 00 01 00` + "SCREEN AIDS" UTF-16 + `00 00` (28 B). expect = the 30 stock bytes read above | 30 B | 28 B |
| 9 | help text for the picker (list C entry): **no free text**: use an existing generic element or no entry (D5) | | 0-48 B |
| 10 | P1 only: nothing to patch for the byte; the registry record 0x6F2DBD4C already exists (V). If `OV_DEFAULT != 0`: u16 at 0x6F49E5BA (offset 0x30D19A) `0000` -> default | | 2 B |
| 11 | version digit ops: copy the two ops of `e-p1-v26-sa-sens2` (0x1DC646 and 0x205E0 merged as #49 row 2) so FIRMWARE shows 2.6 | | |

All new data goes in 0xFF runs that v25/sa-both2/s0 leave free; the builder asserts every stock byte (`expect` / `expect_sha256`), asserts the run is 0xFF in stock and every v25 op, and refuses overlaps with the reserved ranges listed in #49 s2.

## 5. Build and tests before any flash

1. `research_notes/E-P1 overlay toggles/build_ovt.py <dir>` (new; imports the helpers of `build_s0.py` and `build_sa.py`): builds the op list, runs `tools/make.py` `apply` + `verify`; any failure is a hard stop.
2. pytest (`test/test_build_ovt.py`): the list = `e-p1-v26-ov` ops + exactly rows 1-11 (dropped v25 ops named); list lengths and counts agree (12 / 18 / 12 / 17 / 17); every `{175, e}` pair resolves to an element whose first command is 3 or 8; the new text record is exactly within 30 B and its first 30 bytes `expect` matches; no pointer into a moved run is stale (scan like the screen-aids test); no op in a reserved range.
3. Simulator (`mn10300-elf-run`, harness of stage 0): `ov_fn_release` against a C model. Cases: all 8 starting masks x 8 presses = Gray order, exactly one bit flips per press, 8 presses return to the start; CLEAN bit and bits 0, 1, 5, 6 never change; setting 71 = 174 / 2000 / 362 / 175 (only 175 steps); `0x601F79AD == 0` = no step and returns 0 (R runs); code != 0 never enters; d2/d3/a2/a3/sp preserved; toast armed only on a step; P1: the setter is called with (265, new) once, never with other ids.
4. Mutation: text mutator over `ov_fn_release` and NR (constants, branch senses, shifts of the Gray function, the compare with 175): target all killed; every survivor listed as a missing test (write it) or an equivalent mutant (say why). `build_ovt.py`: mutmut or the AST mutator, same rule.
5. CRAP (threshold 30) over `build_ovt.py` functions (coverage.py branch + radon); `ov_fn_release` complexity must stay under 10 (ring step in its own function). Report numbers.

## 6. Camera test checklist (first flash: stock or v25, one build)

| # | Do | Pass if |
|---|---|---|
| 0 | (P1 only, canary build first) write 5 to setting 265 at start-up, read after a power cycle and show it in the plane | value 5 returns after power-off; ALL RESET returns 0 |
| 1 | Flash. FIRMWARE > BODY | 2.6, normal start-up |
| 2 | Custom Menu B > Fn FUNCTION: open the list | 12 entries, "SCREEN AIDS" with its icon, no glitch, stock entries as before; PICTURE MODE still listed (**U** layout of 12) |
| 3 | Assign SCREEN AIDS; P mode, MF live view; press Fn 8 times | each press flips exactly one of BATT / METER / LABEL, the toast names it, the 9th state = the 1st; peaking and zebra untouched |
| 4 | Same in AF live view, ART, iAUTO with face detection | no hang; in face detection the state still steps but nothing is drawn over the face frames |
| 5 | Power off and on (P1) | the 3 states kept; (P0) back to `OV_DEFAULT` |
| 6 | PEAKING and ZEBRA row set to other values, toggles repeated | the rows keep their values; ALL RESET returns the three overlays to `OV_DEFAULT` (and PEAKING LVL to LOW: expected, stock) |
| 7 | Fn set to PICTURE MODE, to FACE DETECT, to OFF | exactly as v25 / stock |
| 8 | Fn pressed in MENU, playback, Live Control (OK), during half-press, magnify x7 / x10, movie button, HDMI | no state change, no hang, nothing drawn outside live view |
| 9 | #51 CLEAN on (when built): the ring still steps, nothing shows; CLEAN off | the same overlays return |
| 10 | Shoot 10 JPEG+RAW with all three on; `cd tools && uv run --no-project --with pillow --with rawpy python -I photo_check.py "<card>/DCIM"` | 0 errors, no overlay in any image |
| 11 | Regression: `docs/camera-checklist.md` rows 1-13; hold OK at power-on with the card | all pass; the updater runs |

## 7. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| 12 Fn entries break the assignment screen (paging / layout) | picker drawn wrong; Fn still works | U |
| Setting 265 or 279 has a reader | a camera behaviour changes with the toggles | U (trace readers first, or use P0) |
| 265 is not saved at power-off | toggles lost at restart | U (canary step 0) |
| Text 456 is shown somewhere | "SCREEN AIDS" appears in another menu | I (zero element references found) |
| Release handler path: d0 / d2 not preserved by NR | Fn stock values break | I (simulator test; the same replay as R) |
| Toast collides with stock OSD | cosmetic | U (#49 layout probe) |
| ALL RESET clears the three overlays | surprise | V, documented |

Rollback: power off, flash the previous file; hold OK at power-on with the card: the updater runs before segment B is loaded, and every changed byte is in segment A data, segment-B hooks or unreferenced 0xFF runs (V: stage 0 README s3).

## 8. Decide before build

| ID | Decision | Options |
|---|---|---|
| D1 | Persistence | P0, P1 (recommended after canary), P2 |
| D2 | Trigger | Fn value (recommended) or no trigger in this build (state API only, tested by a diagnostic build) |
| D3 | Ring | Gray over 3 overlays (recommended), or a cursor that steps overlay by overlay |
| D4 | Toast | yes (recommended) / no |
| D5 | Icon GUI id and the picker help text | pick from owner photos of the picker; no free help text exists: reuse an element or leave the entry out |
| D6 | Name | "SCREEN AIDS" (11 chars, 28 B) or "OVERLAYS" |
| D7 | Should PEAKING / ZEBRA join the ring | no (recommended): they would need a remembered colour / level |

## 9. Dependencies

- Needs #49 (`ov_user`, `ov_set`, text widgets, the merged s0 + sa-both2 base). Cannot be built before it.
- Shares the Fn-value method with #28 (CT-01): do one builder that adds N Fn values, so 174 and 175 are made the same way; coordinate before either is built.
- #41 / #42 / #17 provide the widgets that the ring switches. #51 owns bit 7.
- Effort: S for the state and the ring after #49; M for the Fn value (about ten ops, one U layout). Overall **M**.

## Builds: reproduce and rebuild

| Build spec | sha256 of `DCOLYMP/E0689999.BIN` | State |
|---|---|---|
| `builds/e-p1-v27-overlays14.json` | `f46cb6905cc728e86d21c67668fb7345570eca0afe70fb5ec4d4f033ca02d220` | **2.7 alpha 6**: the mark hook drops its live-view condition (camera: overlays13 still showed the icon at power-on); with BATTERY % ON no stock icon in any screen outside the warning band; 7/7 host checks; built, not yet on the card; plan `docs/releases/e-p1-v2.7-overlays14-test.md` |
| `builds/e-p1-v27-overlays13.json` | `caad61c037d2193c85e0cb8c8e4710b14cdb7fe4846e45284ef0afdbac078fde` | **2.7 alpha 5**: the mark hook answers from the BATTERY % row (stock info getter), not from our first drawing (camera: the stock icon over the number for 30 s at power-on); 7/7 host checks incl. 240 mark cases; camera 2026-12-23: the icon still showed at power-on; superseded by overlays14; plan `docs/releases/e-p1-v2.7-overlays13-test.md` |
| `builds/e-p1-v27-overlays12.json` | `f6296f27373ae9764a1c77fb0f91b32204743c027ce5b7ea3930384097442dad` | **2.7 alpha 4**: the battery percentage replaces the stock battery icon (mark hook 0x6F37CFD2, `sdk/features/batt/mark.S`; warning band stock), number at x 280..315; 7/7 host checks incl. 240 mark cases; camera 2026-12-23: the stock icon over the number for the first 30 s; superseded by overlays13; plan `docs/releases/e-p1-v2.7-overlays12-test.md` |
| `builds/e-p1-v27-overlays11.json` | `5807c8d66020f19b9fd7ad789b4dfdf39499d018cccedeae958b9ff272fbe57f` | **2.7 alpha 3**: name 5 pixels after the mode icon, name and number 2 rows up (number level with the stock battery icon), boxes cover their whole holes (stale peaking after Live Control); 7/7 host checks; superseded by overlays12 before a camera report; plan `docs/releases/e-p1-v2.7-overlays11-test.md` |
| `builds/e-p1-v27-overlays10.json` | `60444195d7fd64283e613ebfeceedf9cccda8c4df49e9d640317f4dd6120cb47` | **2.7 alpha 2**: `overlays9` with the film name top left in font 9 (ink spacing, right of the mode icon) and the battery number left of the stock battery icon (camera finding on overlays9); 7/7 host checks; camera 2026-12-23: works, the name touched the M icon and the number sat low; superseded by overlays11; plan `docs/releases/e-p1-v2.7-overlays10-test.md` |
| `builds/e-p1-v27-overlays9.json` | `1cc719f92573624a953723fa2d539d73607b697f2b02b447e590c016826e29af` | **2.7 alpha**: `overlays8` plus the battery percentage (#42) with its row BATTERY % (item 7040, slot 4928); FILM NAME moves from Custom F (the flash menu) to Custom D (DISP), BATTERY % after it (owner, 2026-12-23); 7/7 host checks (`--menu-only`); camera 2026-12-23: all good but the number under the stock battery icon at power-on; superseded by overlays10; sources in commit 1c804c2; plan `docs/releases/e-p1-v2.7-overlays9-test.md` |
| `builds/e-p1-v27-overlays8.json` | `d74c5a3d61587d81549fc7c8dee8adb0b8b908c99691b31927e17c2e06e7664d` | sources in commit bb99825 (after the merge of the battery code, 63dbe22, the builder no longer gives this file); `overlays7` plus clean view (#51) and no name or meter in Live Control; 10/10 host checks, **passed on a camera 2026-12-23** (owner: "pass"); plan `docs/releases/e-p1-v2.7-overlays8-test.md` |
| `builds/e-p1-v27-overlays7.json` | `dae74bd1cfb485c2b1e72c4be5de21ee3ec2fc390935dc43e18d6d110be9130f | no flicker with peaking (#49), clean crop edges (#163), PEAKING LVL back under PEAKING; 10/10 host checks; sources in commit 98817c4; **passed on a camera 2026-12-23** (owner: every changed step passes); plan `docs/releases/e-p1-v2.7-overlays7-test.md` |
| `builds/e-p1-v27-overlays6.json` | `b335918a06469e50fa9bc121c27e6c4846393da6fcec93ec944d129b86f1bd70 | superseded by overlays7 before any flash; sources in commit ccb72de |
| `builds/e-p1-v27-overlays5.json` | `bac62345850126d3c4b7f101d68ed64eaae9b01588d149554a35bc6885373324 | **passed on a camera 2026-12-23** (owner: ok; rows switch and are saved, marks gone in AF; live view shudders a little when moving, accepted); superseded by overlays6 (name position); sources in commit 070d2ef |
| `builds/e-p1-v27-overlays4.json` | `b7dfea9b18b5efce501f3b2e03a34b72715c6f6c2c9a749d29681dc46b0953f2 | superseded by overlays5 (corner marks for the meter) before any flash; sources in commit 3c82d2d |
| `builds/e-p1-v27-overlays3.json` | `fc79de94decf9cb2b879df1d6dfb733806bd7f60f08f81ae7b1882c3671f1541 | camera 2026-12-23: both rows switch, name and meter show; superseded by overlays4 (the owner wanted the camera's own font); sources in commit 5b46a19 |
| `builds/e-p1-v27-overlays2.json` | `6c5cce61580f38edc355a422c727e978b1d03ce59d14207326897345f872354f | superseded: on the camera (2026-12-23) the pop-up did not move off OFF (no working copy for ids outside stock's ranges); sources in commit f2926e8 |
| `builds/e-p1-v27-overlays.json` | `313918901afb21151db76b02ca9a63f6cead936701984a10dcc6e4ee66ad4da9 | superseded: on the camera (2026-12-23) the rows did not move off OFF, so neither overlay showed (value records in the raised section A tail, not yet loaded when the camera builds its lookup at start-up). Sources changed in place in the next commit; commit 53d7b6c holds them |

```sh
python3 -I tools/fetch.py e-p1
python3 -I tools/make.py builds/e-p1-v27-overlays14.json                                                   # firmware from the spec
python3 -I "research_notes/E-P1 overlay toggles/build_rows.py" <ABSOLUTE scratch dir> [--write]            # the spec from its sources
```

The builder compiles the compositor (recipe `sdk/specs/overlays.toml` over `builds/e-p1-v27-fnar.json`, needs `build/toolchain`), adds the #89
contract and the rows, assembles `src/rows.S`, and proves the result with `tools/make.py`. Both commands were run and give the sha256 above.

Checks, 2026-12-23: 23 tests in `research_notes/E-P1 overlay toggles/test`, 222 SDK tests, 89 of #89's, 21 emulator unit tests. Mutation:
`build_rows.py` 611 of 660 killed (130 more in `main()` are not in the run; the full rebuild test covers it). Of the 49 left, one was a missing test
(a failed assembler or linker with old files present, added since; not rerun); the rest are note texts (caught by the rebuild test), file-name case on this
file system, and equivalents. `src/rows.S` against `emulator/ep1/rows.mjs`: 79 of 81 killed; the two left (a mask of 63, and falling through to stock
code that ignores our ids) change nothing. CRAP at most 9.

Checks for `e-p1-v27-overlays9` (2.7 alpha), 2026-12-23: 29 tests here, 230 SDK tests, 123 of #89's, every simulator and host suite
(the widget suites with 45 new battery checks), 7/7 host checks on the card file; `e-p1-v26-ov` and `e-p1-v26-batt-diag` still rebuild byte
for byte. New in the emulator: battery samples through the image's own capture stub at 0x6F1E0FA5 and the real live-view hook (first
sample at once, median of three, never up, OFF, mains, Live Control, picture-only, 5 % cap), no battery pixel changes during a pass with
peaking and all three widgets, and the crop replay checks all eight sets of left-out cells. Mutation: `pct.c` 91 of 111 (left: initial
values overwritten before they are read, boundaries where both sides give the same percentage, a buffer one byte larger, and a
terminator of 1, which draws nothing); `osd.c` 192 of 207 (as for #17, plus four header bytes of the '%' glyph that a 12-row box cannot
show); `build_rows.py` 629 killed, 39 survived (note texts and site names, file-name case on this file system, signed struct formats and
an alignment default that give the same bytes, a state-map fill that the rows' own entries overwrite; none in the new D tab code; `main()`
140 not in the run). CRAP at most 10. Cost: 852,617 instructions a pass with peaking and all three widgets (782,033 before).

Checks for `e-p1-v27-overlays2`, 2026-12-23: 23 tests, 10/10 host checks; the start-up check fails on `e-p1-v27-overlays` and passes here. Mutation:
`build_rows.py` 557 killed, 40 survived (note texts, file-name case, equivalents as above; `main()` 127 not in the run), the value records in
`src/rows.S` 12 of 14 by the emulator, the other 2 (the flag word at +2 and the last pad byte) by the unit test that compares them with BULB FOCUSING's.

Checks for `e-p1-v27-overlays3`, 2026-12-23: 23 tests, 10/10 host checks. New in `emulator/ep1/rows.mjs`: the pop-up as the menu runs it (open, down,
OK, open, up, OK) against BULB FOCUSING, from both saved values with the tables poisoned before open; both tables for all eight ids, their edges, dirty
upper halves and the bytes behind them; every id of stock's ranges reads and writes its working copy as without the hooks; record lookups after the copy
loops. It fails on `overlays2` and passes here. Mutation: `src/rows.S` working-table code 108 of 111 (the 3 left: the two setters' `retf` dropped falls
into stock's path, which does nothing for our ids and returns the same way; table A's loop bound 21 writes one entry past its 4000 range, which is
table B's id 0, and 0x6F394A6C, the only caller, refills table B next). `build_rows.py` 557 killed, 40 survived, the same kinds as before.
