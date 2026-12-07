# Spec: issue #77, additional Auto ISO configuration (EX-02): `e-p1-v26-isolim`

Issue: https://github.com/Ilia/pen-ep-mods/issues/77 (EX-02, P2, feasibility first). Prerequisite in the issue: EX-01 (#76, `issue-76-min-shutter-auto-iso.md`).
Date 2026-12-08. Static research only. Nothing built, flashed or written to `builds/` or `build/`.
Labels: **V** read from the bytes (address given), **I** inferred, **U** needs a camera measurement.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Base spec for the new build: `builds/e-p1-v26-minss.json` once #76 is built, else `builds/e-p1-v25.json` (never edit either).

## 1. Goal and acceptance (from the issue)

Extend the Auto ISO settings only where the camera supports it (lower / upper bound, mode eligibility). Keep native defaults, stored settings and exposure indication. Manual ISO is untouched.

| ID | Criterion | Pass if |
|---|---|---|
| AT1 | Min / max combinations, low / high light, P / A / S / M, invalid settings, reset | every DEFAULT x HIGH LIMIT pair gives an ISO inside [DEFAULT, HIGH LIMIT] in P, A, S (M: held between them); manual ISO unchanged; ALL RESET returns HIGH 1600, DEFAULT 200 |
| AT2 | Negative / fallback | HIGH < DEFAULT is impossible from the menu (stock rule kept); flash on: ISO 200 as stock; no hang, no other setting changes |
| AT3 | Regression | `docs/camera-checklist.md` rows 1-13, `tools/photo_check.py` 0 errors |
| AT4 | Evidence | sha256 of stock and build, EXIF (ISO, shutter, aperture, flash) of every test shot, open items |

Done when: Step 0 and Step 1 (section 8) are recorded, the build verifies (`make.py` expected bytes, unit tests), AT1-AT4 pass on the camera, stock restore checked (ST-05, #6).

## 2. Facts (stock E-P1 1.4)

### 2.1 The settings and their lists

| Fact | Where | Label |
|---|---|---|
| Custom Menu E rows (item ids): 90, 2, 158, 9 (ISO), 221, **175 (ISO-AUTO SET)**, **360 (ISO-AUTO)**, 272, 261, 2215 | items list 0x6F46E938 | V |
| ISO-AUTO SET opens its own page (element 393, text 470) with two fields: HIGH LIMIT (setting 175, text 474, tag 0x949A) and DEFAULT (setting 271, text 475, tag 0x9A9A). There is **no third row** and no "lower limit" setting | elements 392-399, 393, 747; tags 0x6F3E4850 + 4 x id | V |
| ISO-AUTO (360, tag 0x9FC1, element 714): two values drawn by elements 716 "P/A/S" (text 619) and 717 "ALL"; value record 0x6F4A5200 `{360, 0x80, list 0x6F49FEB2, n 2, width 1}`, list bytes `01 00 03 00`, default 1 (0x6F49E948) | records, element texts | V (bytes), I (which value is which) |
| HIGH LIMIT and DEFAULT use the **same value list**: 16 x u16 Q8 Sv at 0x6F49FD24 = 0x0600 ... 0x0B00 in 1/3 EV = **ISO 200 ... 6400**; same **display table** of 16 x u32 at 0x6F4A405C = 200 250 320 400 500 640 800 1000 1250 1600 2000 2500 3200 4000 5000 6400 (the page prints numbers, no per-value text element) | lists | V |
| Value records: **175 at 0x6F4A4CEC**, **271 at 0x6F4A4D00**, layout `{id u16, 0x80, list ptr u32 (+4), display ptr u32 (+8), n u16 (+12) = 0x20 bytes, width u16 (+14) = 2, 0x0300, 0}` | bytes | V |
| The list 0x6F49FD24 is 32 B and the next list starts at 0x6F49FD44 (record at 0x6F4A4D18 points there): **the list cannot grow in place** | bytes | V |
| Defaults (u32 table 0x6F49E3A8 + 4 x id): HIGH 0x0900 = ISO 1600 (0x6F49E664), DEFAULT 0x0600 = ISO 200 (0x6F49E7E4) | table | V |
| ISO row (setting 9): list 0x6F49F98E = Auto, 0x0500 (ISO 100), 0x0600 ... 0x0B00 (8 entries, 1 EV); so **ISO 100 (Sv 0x0500) is a normal manual value** | list | V |
| Page code keeps HIGH >= DEFAULT: when one field changes past the other it copies its value into the other. Four routines do it, by list index (0x6F3962A8, 0x6F3962E7) or by value (0x6F39A71E, 0x6F39A75F) | disassembly | V |
| The page helpers (0x6F394D5C index-of, 0x6F394C28 set-by-index) are driven by the value record, not by a constant length | disassembly | V (code), U (page widget with 17 items) |

### 2.2 How the AE uses them

| Fact | Where | Label |
|---|---|---|
| Still-AE mode block fill reads tag 0x949A -> block +20 (HIGH), 0x9A9A -> +22 (DEFAULT), raw, **no validation or clamp** | 0x6F20B5E8, 0x6F20B5FB (fill 0x6F20B3C8-0x6F20B83B) | V |
| Three more routines read the same tags (live-view / other blocks): 0x6F20ADE7 (block +32, +34), 0x6F219AD7 and 0x6F2359ED (block +64, +66). Not identified further | call sites | V (reads), U (what they feed) |
| Mode block +3 = tag 0xC011 (read 0x6F20B403); the AE maps it to a program key (3 P, 4 A, 5 S, 6 M, scene / ART codes 69-74 from 76-83) with 0x6F55EA2E and finds the record in the table at 0x6F5A4E50 | 0x6F55E9BB, 0x6F55EA2E | V |
| Program record Sv corners (words 10-13): P, A (keys 3, 4), most scene / ART: **{0x6400 = HIGH, 0x6300 = DEFAULT, 0x0500 = ISO 100, 0x0600 = ISO 200}**. Records of keys 12, 14, 36, 37, 67: `{0x600, 0x600, 0x500, 0x600}` (fixed ISO 200). Key 41: HIGH = 0x0A00. M (key 6) and key 5 (S) carry the same marks | table 0x6F5A4E50 + 42 n | V |
| Sv corner resolver 0x6F55E8CE: with the flash on (mode +6 == 1) **all three corners are the fourth word (ISO 200)**; else corner 0 = word 10, 1 = word 11, 2 = word 12. Resolver 0x6F55EAB4 turns the marks into HIGH (+20, 0 -> ISO 6400) and DEFAULT (+22, 0 -> ISO 100), and **clamps every Sv to 0x0500 ... 0x0B00 (ISO 100 ... 6400)** (`mov 2816`, `mov 1280`, clamp helper 0x6F55FBF7) | disassembly | V |
| Behaviour (E-PM2 harness, same records): in P and A ISO stays at DEFAULT while light allows, rises to HIGH once the shutter has reached `tv_th`, then the shutter falls. In M with Auto ISO the ISO is held between DEFAULT and HIGH | EPM2Mod `2026-11-17-auto-iso-min-shutter/NOTES.md` s3, s6 | I (U on the E-P1) |

### 2.3 What that means for #77

| Wish | Verdict | Why |
|---|---|---|
| Lower limit | **Already exists as DEFAULT** (the floor in bright light). It only lacks ISO 100: the list starts at ISO 200 although the AE clamp and the ISO row allow ISO 100 | V (lists, clamp), I (floor) |
| Wider upper limit | **Not possible** beyond ISO 6400: the resolver clamps to 0x0B00 and the ISO row ends at 6400; no ISO 12800 gain path in the E-P1 value lists | V (clamp, lists) |
| Finer upper-limit steps | already 1/3 EV | V |
| Per-mode limits (P / A / S / M) | **Possible in code, but no persistent storage**: needs >= 4 stored values (HIGH, DEFAULT per group) and a menu; no free setting id (#50, #49: all used or taken) and the ISO-AUTO SET page has no spare row | I |
| Mode eligibility | stock has it (setting 360: P/A/S or ALL). Where 360 is read by the AE or the ISO row was not found (reads at 0x6F3A1AC4 / 0x6F3A1B7F belong to the Live Control state cache 0x6024380C). Nothing to extend | V (sites), U (effect) |
| A third "lowest S/S" style row on the page | not feasible cheaply: page class with two fields (E-PM2 note: a third field needs a new panel and a rewritten class). #76 already gives the minimum shutter in Custom F | I |

## 3. Design

**Step A (no build):** owner tests stock behaviour (section 8, Step 0) and records which ISO Auto picks in bright light and at the limits. Decides whether ISO 100 is wanted at all.

**Step B (`e-p1-v26-isolim`, data only, no code, no hook, no new setting, no new text, no new element):** ISO 100 becomes the first entry of the list shared by HIGH LIMIT and DEFAULT.

- New value list: 17 x u16 = `0x0500` + the 16 stock values (34 B). New display table: 17 x u32 = `100` + the 16 stock numbers (68 B).
- Re-point both records (175 and 271) to the new list and display table and set n = 0x22.
- Same list for both fields on purpose: the HIGH >= DEFAULT routines (2.1) compare list indices; two different lists would break them.
- Consequence: HIGH LIMIT can also be ISO 100. HIGH = DEFAULT = 100 then locks Auto ISO to ISO 100 while the P / A shutter logic still runs. Harmless (I), listed as D3.
- Stored values: setting stores the Q8 Sv value, not the index, so every stock setting keeps its meaning. A stored 0x0500 under stock firmware is read by the AE and clamped to ISO 100; the stock page shows no number for it (I).
- ALL RESET and defaults unchanged (0x6F49E664 = 0x0900, 0x6F49E7E4 = 0x0600).
- Live view, movie and the other readers (2.2) read the same tags, so they follow with no code (I).

**Step C (not specified for build):** per-mode limits. Sketch only: hook the fill end 0x6F20B838 (the same site #76 uses; one shared stub chain), after `movbu d0,(38,a3)` read `(3,a3)` and replace +20 / +22 from a 4-entry table. Needs persistent bytes and a menu (see D4). About 40 B of code. Do not build before D4 is decided.

Rejected: new rows on the ISO-AUTO SET page (page class rewrite); ISO above 6400 (hardware path unknown); touching the program records (shared by all modes).

## 4. Patch sites (block 0; `expect` = bytes read from v25)

| # | Address / offset | Stock -> new | Size |
|---|---|---|---|
| 1 | 0x6F332240 / 0x1A0E20 | 0xFF x 34 -> `00 05 00 06 55 06 aa 06 00 07 55 07 aa 07 00 08 55 08 aa 08 00 09 55 09 aa 09 00 0a 55 0a aa 0a 00 0b` (list, ISO 100 + stock 16) | 34 B |
| 2 | 0x6F332264 / 0x1A0E44 | 0xFF x 68 -> u32 LE: 100 200 250 320 400 500 640 800 1000 1250 1600 2000 2500 3200 4000 5000 6400 (display table) | 68 B |
| 3 | 0x6F4A4CF0 / 0x3138D0 | `24 fd 49 6f` -> `40 22 33 6f` (record 175 list ptr) | 4 B |
| 4 | 0x6F4A4CF4 / 0x3138D4 | `5c 40 4a 6f` -> `64 22 33 6f` (record 175 display ptr) | 4 B |
| 5 | 0x6F4A4CF8 / 0x3138D8 | `20 00` -> `22 00` (record 175 n bytes) | 2 B |
| 6 | 0x6F4A4D04 / 0x3138E4 | `24 fd 49 6f` -> `40 22 33 6f` (record 271 list ptr) | 4 B |
| 7 | 0x6F4A4D08 / 0x3138E8 | `5c 40 4a 6f` -> `64 22 33 6f` (record 271 display ptr) | 4 B |
| 8 | 0x6F4A4D0C / 0x3138EC | `20 00` -> `22 00` (record 271 n bytes) | 2 B |
| 9 | 0x205E0 (version digit) | the `e-p1-v26-sa-sens2` op in place of v25's (FIRMWARE shows BODY 2.6); drop if merged with a build that already has it | 18 B |

Stock bytes of rows 1-8 read from the v25 image on 2026-12-08 (rows 3-8: V; 0xFF run 0x6F332240-0x6F3322BF: V, 128 B). The old list (0x6F49FD24) and display table (0x6F4A405C) stay in place unused (the 0x6F49FD44 list after them is untouched).
**Free space claimed: 0x6F332240-0x6F3322BF (128 B, 102 B used).** Nothing else in v25 or the specs points into it (checked in `docs/specs/*.md` and the README table on 2026-12-08). #35 names 0x6F332240-0x6F3325FF as a fallback only (not in the claim table): it keeps 0x6F3322C0-0x6F3325FF (832 B).

## 5. Build, tests, mutation, CRAP

- Spec `builds/e-p1-v26-isolim.json` = v25's ops (or `e-p1-v26-minss`'s) plus rows 1-8. Builder `research_notes/E-P1 auto iso limits/build_isolim.py` (new; helpers of `build_sa.py`: `parts_from`, `Plan`), every stock byte asserted (`expect`) and the 0xFF run asserted free. Generated, not hand-written bytes.
- pytest `test/test_build_isolim.py`, read back the way the camera reads it: record 175 and 271 -> list of 17 values, first 0x0500, rest equal to stock, n = 34; display table first 100, rest equal to stock, 17 entries, entry i is `round(100 * 2^((v-0x500)/256))` within the stock rounding (200 250 320 ...); both records point to the same list; every changed byte lies inside rows 1-8; the old list and 0x6F49FD44 unchanged; nothing in other specs' ranges (README table).
- Mutation: AST mutator over `build_isolim.py` (constants, pointers, sizes); every survivor is a missing test or a named equivalent. Report the numbers with the build. No assembly, so no simulator run.
- CRAP (threshold 30; coverage.py branch + radon): one function per op group, complexity under 10.

## 6. Clashes with other specs

| Item | Status |
|---|---|
| Free space | 0x6F332240-0x6F3322BF is claimed by no spec (README table). #35 fallback range shrinks to 0x6F3322C0-0x6F3325FF. #26 owns 0x6F332200-0x6F33223F (ends just before). Add the row to the README table |
| Value records 175 / 271 and lists 0x6F49FD24 / 0x6F4A405C | no other spec edits them; checked all `docs/specs/*.md` |
| Fill end 0x6F20B838 (step C only) | #76 hooks it. One shared stub chain; #116 and #47 read the block but do not patch the fill |
| Version-digit op 0x205E0 | shared with every spec that has it; keep one |
| Interaction with #76 | none in data; both can merge (HIGH / DEFAULT lists vs SLOW LIMIT list) |

## 7. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| The ISO-AUTO SET page widget draws or scrolls only 16 items (fixed rows, wrap, clipping) | wrong or missing first / last number; Step 1 on the camera shows it | U |
| ISO 100 chosen as DEFAULT is not honoured by the AE (corner order: corner 2 = DEFAULT = corner 3 = 0x0500) | ISO stays 200; no harm | U |
| Bright-light exposure at ISO 100 runs out of shutter / aperture sooner | overexposure in very bright scenes (physics, not a fault); A at f/1.8 and 1/4000 | I |
| Live-view or movie blocks (other readers) treat 0x0500 differently | preview brightness differs from the shot | U |
| Stock firmware flashed with 0x0500 stored | no number on the page, AE clamps to ISO 100 | I |

Rollback: power off, flash the previous file; hold OK at power-on with the card for the updater. Data-only build: no code runs from the new area.

## 8. Camera test checklist

| # | Do | Pass if |
|---|---|---|
| 0 | **Stock or v25.** Custom E > ISO-AUTO SET: HIGH 6400, DEFAULT 200. A mode f/4, bright scene, 3 shots; dim scene, 3 shots. `exiftool -ISO -ShutterSpeed -FNumber -Flash` | bright: ISO 200; dim: ISO rises above 200 only when the shutter has reached the threshold; record it |
| 1 | Flash `e-p1-v26-isolim`. FIRMWARE > BODY 2.6. Open ISO-AUTO SET, step HIGH LIMIT and DEFAULT through all values up and down, past both ends | 17 values 100 ... 6400, numbers right, no wrap glitch, no clipping (**U** widget) |
| 2 | Set DEFAULT 100 (HIGH 1600). P and A, bright scene, 3 shots each; then dim | bright shots ISO 100 (EXIF) and correctly exposed; dim shots ISO rises to 1600 max; otherwise as Step 0 |
| 3 | Set HIGH 100 while DEFAULT is 400 | DEFAULT drops to 100 too (the stock keep-order rule); no hang |
| 4 | Set DEFAULT 1600, HIGH 100 from the menu | HIGH is raised to 1600 (rule); the pair stays ordered |
| 5 | HIGH = DEFAULT = 100, P, A, S, M with Auto ISO, dim scene | ISO 100 in every mode, shutter / aperture follow the program (long exposure in dim light is expected); no hang |
| 6 | Manual ISO 100 ... 6400, S and M | exactly as v25 |
| 7 | Flash on (if a flash is available), Auto ISO, P | ISO 200 as stock |
| 8 | Power off and on; ALL RESET | values kept; ALL RESET gives HIGH 1600, DEFAULT 200 |
| 9 | Live view and a movie clip with Auto ISO and DEFAULT 100 | preview and clip brightness sane |
| 10 | Regression: `docs/camera-checklist.md` rows 1-13; `photo_check.py` | all pass, 0 errors |
| 11 | Hold OK at power-on with the card | the updater runs |

## 9. Decide before build

| ID | Decision | Options |
|---|---|---|
| D1 | Go / no-go after Step 0 | if the owner does not need ISO 100 as the Auto floor, close #77 as "stock covers it" |
| D2 | ISO 100 only, or also finer (1/3 EV) values below 200 | ISO 100 only (recommended). Values 125 and 160 are inside the AE clamp (0x0500-0x0B00), but whether the sensor path accepts them is not known (U); the manual ISO row has only 1 EV steps |
| D3 | HIGH LIMIT may be ISO 100 (shared list) | accept (recommended); separate lists need a rewrite of the four order routines |
| D4 | Per-mode limits: storage and menu | out of this build. Options: dormant setting ids (265 / 279 are taken by #50 P1), a card file (PL-10 does not exist), or drop. Decide before any step C work |
| D5 | Upper limit above 6400 | not possible; close as no-go unless the owner wants a measurement of the ISP's gain path |
| D6 | Mode eligibility beyond ISO-AUTO P/A/S / ALL | nothing to build until the reader of setting 360 is found (U) |
| D7 | Base | v25 or merged v26 (with #76); row 9 only once |

Dependencies: #76 (shares the exposure area; no code overlap in step B). Effort: **S** for step B (data only, 8 ops), **L** for step C (new settings plus menu).
