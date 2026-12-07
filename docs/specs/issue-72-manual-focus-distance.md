# Spec: issue #72 (ML-06) manual focus distance entry, builds `e-p1-v26-mfdist` (stage A) and `e-p1-v26-mfdistfn` (stage B)

Issue: https://github.com/Ilia/pen-ep-mods/issues/72 (ML-06). Prerequisite named in the issue: ML-01 (#67). Related: #46 (SA-09 distance indicator, `issue-46-focus-distance-indicator.md`, obj_dst 0x601E75AC, getter 0x6F1DB901), #67 (profiles, `LENS/LENSES.TXT`), #69 (focal length), #70 (aperture), #71 (Fn lens selection), #28 (Fn builder), #73 (ML-07 DoF) and #74 (ML-08 hyperfocal) which consume the value, #47 (SA-10).
Written 2026-12-08 from static research. Nothing here is built or camera-tested. Labels: **V** read from the bytes (address given) or from a cited verified note, **I** inferred, **U** needs a camera measurement or an owner choice.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Stock = `firmware/OLY_E_068_1402_0000_0000.BIN`. "Decide before build" items (section 9) are open choices, not guesses.

## 0. Verdict

**Partly feasible. Stage A effort S (M if #67 is not built), stage B effort M.**
The one place where the camera already stores a shot's focus distance is the Olympus maker-note tag FocusDistance (0x0305), fed from the context cell ctx+9344. A manual lens (no contacts) cannot report a distance, so we overwrite that cell with a user estimate, only when no electronic lens is present. The standard Exif SubjectDistance (0x9206) is not in the file template and adding it means editing the IFD writer's constants for three file variants (L): **rejected**.
The Olympus tag cannot say "unknown": numerator 0 and 0xFFFFFFFF both print `inf` in ExifTool (I). So "unknown" means "leave the stock bytes alone" (and what stock writes for a no-contact lens is **U**, measurement M0).

## 1. Goal and acceptance (from the issue, ML-06)

Allow an explicit estimated manual focus distance, including unknown and infinity; keep a per-profile value only if clearly labelled as a user estimate. Bounded units, safe persistence, never treat it as live lens telemetry. Electronic lens data wins. Feature unused or unavailable = stock behaviour and stored settings. No new persistent setting unless necessary (this spec adds none).

| Id | Criterion (issue) | Pass if |
|---|---|---|
| AT1 | Enter near / far / infinity / unknown, reject negative / overflow, power-cycle, verify; electronic lens data takes precedence | Profiles with DIST 0.5, 3, 600 and INF give FocusDistance 0.5 m, 3 m, 600 m, inf in JPEG and ORF; empty DIST gives the M0 stock value; `-1`, `0`, `601`, `1e3` reject the whole line; value identical after power cycle; an electronic lens keeps its own value |
| AT2 | Invalid / unavailable inputs, incompatible contexts | no file, empty file, no profile selected, card removed: stock EXIF; no hang; no other tag or setting changes |
| AT3 | Regression | `docs/camera-checklist.md` rows 1-13; v25, FL-08, #67-#70 behaviour; `tools/photo_check.py` 0 errors |
| AT4 | Evidence | sha256 of stock and build, exiftool dumps for M0 and each case, notes in `research_notes/E-P1 manual lens profiles/README.md`, `bodies/e-p1/NOTES.md` test log |

Non-goals: standard SubjectDistance / SubjectDistanceRange, 35 mm equivalent, any use of the value to move focus (no lens control), a new menu row, a new persistent setting, movie, live-view display (that is #46's widget).

## 2. How stock works (facts to reuse, do not re-derive)

| Fact | Where | Label |
|---|---|---|
| Maker-note FocusInfo IFD (entry 0x2050 type 13 at 0x6F5A766C, ctx offset 0x950) holds tags 0x0300-0x0308: 0x300 u16 ctx 9332, 0x301 u16 9334, 0x302-0x304 u16 9336-9340, **0x0305 RATIONAL 8 B at ctx 9344 (entry at 0x6F5A78E8)**, 0x306-0x308 u16 9352-9356 | table 0x6F5A78A0-0x6F5A7914 | V |
| Entry 0x6F5A78E8 is referenced by exactly three lists: 0x6F5A8E3C, 0x6F5A9418, 0x6F5A9AB0 (JPEG x2, ORF), so JPEG and ORF both carry it | scan of block 0 | V |
| **Only one stock writer of ctx+9344 in the shot path:** lens fill 0x6F1D9B95 (one caller 0x6F218E78). No lens record (`0x6F1CF5C9(0) == 0`): `a0 = 0x6F1CF628(0)` (default record 0x60189D34), `mov (8,a0),a1; mov a1,(9344,a3)` at 0x6F1D9BC9-0x6F1D9BCC (store at offset 0x487AC). With a lens: `call 0x6F1D14B0` (returns a0 = 0x601E9910, `fcdc10991e60de00`), `mov (8,a0),d1; mov d1,(9344,a3)` at 0x6F1D9C16-0x6F1D9C1B (offset 0x487FB). It writes the 4-byte numerator only | disassembled | V |
| 0x601E9910 is the slot-1 state block of the lens reply parser 0x6F1D200D (slot kind != 0 selects 0x601E9910 instead of 0x601E75A4); the parser stores `+8 = raw x 5` (0xFFFF -> 0xFFFFFFFF) at 0x6F1D2097-0x6F1D20AF. So 0x601E9918 is slot 1's obj_dst. #46 reads slot 0 (0x601E75AC); which slot the live lens fills, and whether either follows the ring in MF, is not known | 0x6F1D2022-0x6F1D20AF | V code, **U** which cell is live (add 0x601E9918 to #46's probe) |
| Context template: ctx+9344 = {0, 0} from the builder (0x6F567A9C `add 9344,a0; mov d0,(a0); mov d3,(4,a0)`, d0 = d3 = 0); the template-only init 0x6F53849D-0x6F5384A3 writes {0, 10}. The context is refilled from the template for every shot (0x6F567136, FL-08 notes) | disassembled | V |
| No other `(9344,` store exists in block 0 (grep of the whole disassembly); seg A packet copy 0x6F218B20-0x6F218DF0 and seg B 0x6F5384A6 / 0x6F552D30 write only 9332-9340, 9354-9358 | disassembled | V |
| ExifTool Olympus.pm FocusInfo 0x305: `rational64u`, comment "mm when the denominator is 1 (E-1), cm when 10 (E-300), so if we ignore the denominator we are consistently in mm"; ValueConv `return 0 if $a == 0xffffffff; return $a / 1000`; PrintConv `$val ? "$val m" : "inf"` | ExifTool source (not in the repo) | I |
| Serialiser 0x6F567151 (hook offset 0x3D5D31, bytes `430c2c4949`) copies ctx[0..2360) and ctx[2368..end): ctx+9344 is in the second region, which stock uses for the whole maker note. An overwrite at the serialiser entry runs after every ctx filler of the shot | #67 section 2.3 | V (region), I (order) |
| The Exif template has **no** 0x9206 SubjectDistance and no 0xA40C SubjectDistanceRange (Exif IFD tags are 0x829A 0x829D 0x8822 0x8827 0x9000 0x9003 0x9004 0x9101 0x9204 0x9205 0x9207-0x920A 0x927C 0x9286 0xA000-0xA005 0xA300 0xA302 0xA401-0xA404 0xA406-0xA40A 0xA500). The IFD writer 0x6F567626 takes counts and TIFF offsets as immediates (`mov 15,d0 / 584,d1`, `mov 32,d0`, `mov 31,d0`, `mov 12,d0`, offsets 692, 662, 584, 194, 968 at 0x6F5671F3-0x6F56728C) in separate branches for types 0, 1, 2 | 0x6F567196-0x6F5675A7 | V |
| Lens-present cell `u16 0x601E754E` (0 = no electronic lens), the cell #67-#71 use | README clash list | V |
| No stock text contains DISTANCE (block 1 UTF-16 search: FOCUS 0x21C0AA, FOCUS RING 0x21D85E, FOCUSING 0x21EAB2 only) | block 1 | V |
| Fn value id space = menu item ids. Free per `issue-31` / README: 174-177, 388, 396, 2171-2176; taken since: 174 (v25 film), 175 #50, 176 #28 list, 177 #30, 388 #71, 396 #66, 2171 #26, 2172 #52. **2174 is a stock menu item (INFO SETTING, composite record 0x6F3E85F8, #51)**, so it is not free | tables read, #51 spec | V |
| Hidden persistent byte candidates 265 (#50) and 279 (tag 0x9B11, prm 0x6F2DBDBC, reset list 0x6F49EC4C, default table 0x6F49E3A8); reader trace not done | #50 spec | V records, U readers |
| Ring of a no-contact lens posts no event; #117's ring path serves electronic lenses | #117 | I |

## 3. Design

### 3.1 Value, units, format

One estimate = `u16 cm`: 0 unset (nothing written), 1-60000 = 0.01-600.00 m, 0xFFFF = infinity. Anything else (60001-0xFFFE) is invalid and ignored (defence against a corrupt table).
EXIF write (only when `u16 0x601E754E == 0`, and the estimate is non-zero): `u32 ctx[9344] = (cm == 0xFFFF) ? 0xFFFFFFFF : cm * 10` (mm), `u32 ctx[9348] = 1`. Nothing else is written. Expected ExifTool output: 0.5 m -> `0.5 m`, 3 m -> `3 m`, INF -> `inf` (I).
It must **not** test the stock numerator for 0 (the stock fill may leave junk for a no-contact lens, U M0; same lesson as #70).

### 3.2 Stage A: per-profile estimate (recommended first build)

File grammar of #67 section 3.2 grows by one field: `NAME,FOCAL,APERTURE[,KEY[,DIST]]`. KEY may be empty (`HELIOS 44-2,58,2,,3`), which means the default nearest key. DIST: empty = 0 unset; `INF` (any case) = 0xFFFF; otherwise decimal `N`, `N.N`, `N.NN` in 0.01-600.00 stored x100 (`0`, `0.00`, a sign, an exponent, a comma, more than 2 decimals, > 600.00 reject the **whole line**). A 6th field still rejects. #67's rule "a 5th field = line rejected" and its test case are replaced (decide D1).
Storage: profile +6 `dist` (already reserved, u16, #67 section 3.3). Table size unchanged. No new RAM.
Behaviour: in #67's shared EXIF stub, after `lens_find() != 0` and `0x601E754E == 0`: call `exif_dist(ctx, p)`.
Persistence: file plus stock setting 388 (the profile key): nothing new is saved by the camera.

### 3.3 Stage B: per-shot Fn step (optional, after #28 and #71)

New Fn FUNCTION value **DIST** (proposed id 2173; free in 0x6F3E94B0 and in the composite table 0x6F3E85F8 (V); a full reference scan is a pre-build step, D5). Press (same GATE path as #71, handler registered in #28's table): `dist_step()`.
Order: 0 PROFILE (use the file estimate), 1 UNKNOWN (explicit: write nothing), 0.5, 0.7, 1, 1.5, 2, 3, 5, 10 m, INF, then back to 0. Table: 9 u16 `{50, 70, 100, 150, 200, 300, 500, 1000, 0xFFFF}` = 18 B.
State (8 B, RAM 0xAF339448-0xAF33944F, inside #67's claim): `u8 dsel` (0-10), `u8 pad`, `u16 dkey` (value of setting 388 when stepped), `u16 dcm` (cached effective cm, for `man_dist`), `u16 pad`. Image bytes 0x00.
Effective estimate: `dsel == 0` -> profile `dist`; `dsel == 1` -> 0; `dsel >= 2` -> table, but only while `getraw(388) == dkey`; a changed profile key resets `dsel` to 0 (lens swap safety). `dsel` is **not** saved: it is 0 after every power-on, so a stale distance never reaches a new session (D3).
Gate: electronic lens present (`0x601E754E != 0`) -> `dist_step` does nothing. Works without a profile (the override alone writes the tag).
Feedback: none in the first build (read the EXIF). Visible feedback = #46's widget showing `man_dist()` with an estimate marker, or #49's toast (D4).

### 3.4 Shared contract for #73 / #74 / #46

| Entry | Address | Behaviour |
|---|---|---|
| `man_dist` | 0x6F338080 (5 B `jmp`; code in #67's `.text`) | `u16 man_dist(void)` d0 = cm code (0 unset, 1-60000, 0xFFFF INF). Returns 0 when `0x601E754E != 0` (electronic lens). Clobbers d0, d1, a0, a1; keeps d2, d3, a2, a3 |
| `dist_step` | 0x6F338090 | stage B only; Fn handler, called by #28's table |

#46's `dist_mm()` (0x6F336800) gets one branch when the presence cell is 0: `c = man_dist(); c == 0 -> unknown; c == 0xFFFF -> INF flag; else c * 10`. #73 / #74 call `man_dist()` for a manual lens and `dist_mm()` for an electronic one, and must show "no DoF" for 0 and "DoF to infinity" for 0xFFFF. The value is **an estimate**: any display must carry a marker (D4).

## 4. Patch sites

Base for stage A: `builds/e-p1-v26-lens.json` (#67, 197 ops once built), or `e-p1-v26-lensfno.json` if #70 is in the same build. New spec files; never edit an existing one.

| # | Address | Block-0 offset | Stock / base -> new | Size / budget | Label |
|---|---|---|---|---|---|
| A1 | #67 `.text` op at 0x6F338000 | 0x1A6BE0 | relinked `lens.c` with `parse_dist` (+ 5th-field branch in `parse_line`) and `exif_dist`; **256 B sub-budget** inside #67's 4,096 B cap (#67 about 2 KB, #68 / #69 about 150 B each, #70 256 B, #71 about 150 B: total about 3.2 KB with stage B) | about 190 B | I |
| A2 | shared EXIF stub 0x6F338100 (#67 row 3) | in #67 `.text` | one `call exif_dist` after the gate; hook 0x6F567151 (offset 0x3D5D31) unchanged: `430c2c4949` -> `dcaf0fddff` | about 12 B | I |
| A3 | table `dist` field (profile +6) | RAM 0xAF339500 + 16 + 40 x i + 6 | already in #67's layout; no change | 0 | V (#67) |
| B1 | entries 0x6F338080 `man_dist`, 0x6F338090 `dist_step` | 0x1A6C60 | 0xFF -> two 5-byte `jmp` | 64 B claimed | I |
| B2 | RAM `dsel` etc. 0xAF339448-0xAF33944F | 0x1A8028 | 0xFF -> 0x00 x 8 | 8 B | I |
| B3 | `dist_step`, `man_dist`, table | in #67 `.text` | about 190 B | included in the 256 B above, if not: raise to 448 B | I |
| B4 | #28 builder rows: Fn value 2173, name element and GUI, gate case, picker rows | per #28 | one handler entry `{2173, dist_step}`; no new hook | per #28 | I |

No stock byte is changed by A1-B3 beyond what #67 already patches (0x6F52FB4E, 0x6F567151). Stage A adds no hook, no free range, no setting, no menu text.
**Free-space proof (V, 2026-12-08, after `git pull`):** stage A and B use only #67's claimed 0x6F338000-0x6F3397FF; the entry slots 0x6F338080-0x6F3380BF are named in no other spec (#67 contract: `lens_lv` 0x6F338000, `lens_find` 0x6F338020, 0x6F338040-0x6F33807F #71, stub 0x6F338100); RAM 0xAF339448-0xAF33944F lies in #67's state block 0xAF339440-0xAF33947F (`pass`/`done` at +0/+1, #71 `off_key` at 0xAF339444). The builder re-asserts 0xFF.

## 5. Builder and tests (before any camera)

1. `research_notes/E-P1 manual lens profiles/build_mfdist.py` (pattern of `build_lens.py` / `build_fnlens.py`): loads the #67 build spec, asserts every `expect`, relinks #67's `.text` op with the new C, asserts the claimed ranges are 0xFF and unreferenced, writes `builds/e-p1-v26-mfdist.json` (no pin until the camera passes). Stage B: `build_mfdistfn.py` on top of the #28 / #71 builders.
2. Host reference `tools/lens_profiles.py`: add `parse_dist(token)` and the 5-field grammar; the C and Python parsers must agree for 200 generated files (as #67 section 5).
3. Simulator cases (`mn10300-elf-run`, #67 rig): `parse_dist` for `""`, `INF`, `inf`, `Inf`, `0.01`, `0.5`, `3`, `3.5`, `3.55`, `600`, `600.00`, `600.01`, `601`, `0`, `0.00`, `-1`, `+3`, `3.`, `.5`, `1e3`, `3,5`, `3 `, 6 fields, empty KEY with DIST; `exif_dist`: lens flag 1 / 0x8000 -> nothing; no profile -> nothing; cm 0 -> nothing; cm 1 -> 10; 50 -> 500; 60000 -> 600000; 0xFFFF -> 0xFFFFFFFF; 60001 and 0xFFFE -> nothing; stock numerator non-zero junk does not block; denominator written 1; writes only ctx+9344..9351 (canaries at 9336..9343 and 9352..9359); d2/d3/a2/a3/sp preserved; replayed bytes reach 0x6F567156. Stage B: `dist_step` over all 11 states and wrap, electronic lens no-op, key change resets, `man_dist` mirrors `exif_dist`.
4. Serialiser test: extend FL-08's `emu_serialiser.mjs` to put a value at ctx+9344 and assert the TIFF holds it at the FocusDistance entry for types 0, 1, 2 with the real 0x6F567151.
5. **Mutation:** `build_mfdist.py` and `tools/lens_profiles.py` with `mutmut` (`tools/pyproject.toml`), target >= 90 %; C by the s0 text mutator against the simulator cases (constants 10, 60000, 0xFFFF, 9344, compare senses, dropped gate). Every survivor listed as a missing test (write it) or an equivalent mutant (say why).
6. **CRAP**, threshold 30: `parse_dist` complexity <= 10, `exif_dist` <= 8, `dist_step` <= 8; builder functions by coverage.py branch data plus radon. C: simulator branch coverage, or "not measured" said plainly.
7. `python3 -I tools/make.py builds/e-p1-v26-mfdist.json` differs from the #67 build only in A1 / A2 (and B1 / B2 for stage B).

## 6. Camera test checklist (owner)

Preconditions: language English, RAW+JPEG, a manual lens on an adapter, an electronic MFT lens, tape measure, exiftool. `tools/photo_check.py` as in `docs/camera-checklist.md`.

| # | Do | Pass / fail |
|---|---|---|
| M0 (stock or v25, no flash) | Manual lens: 3 JPEG+ORF. Electronic lens at MF, target at 0.5, 1, 3 m: 3 shots each. `exiftool -n -a -G1 -s -FocusDistance` and `exiftool -v3 <file> \| grep -A1 FocusDistance` | Raw numerator and denominator recorded. Decides what stock writes for a no-contact lens (0, 0xFFFFFFFF, other) and whether the electronic lens's value follows the ring (also settles #46 P10) |
| M1 | Same files in Lightroom / macOS Photos / darktable | Where, if anywhere, the tag is shown |
| C0 | Flash `e-p1-v26-mfdist`, MENU > Setup > FIRMWARE | BODY 2.6 |
| C1 | No `LENS/` folder, shoot as M0 | EXIF identical to M0 |
| C2 | `LENSES.TXT`: `A,24,2.8,,0.5` `B,35,2,,3` `C,50,1.4,,600` `D,135,3.5,,INF` `E,28,2.8`; select each by IS FOCAL LENGTH, shoot | FocusDistance = 0.5 m, 3 m, 600 m, inf, and the M0 value; JPEG and ORF agree; ORF opens in LibRaw |
| C3 | Bad lines: DIST `-1`, `0`, `0.00`, `601`, `1e3`, `3,5`, `INFX`, 6th field | Each line rejected whole; the valid lines still work; no other tag differs from M0 |
| C4 | Power off and on | Same value, no re-selecting |
| C5 | Fit the electronic lens, same key | FocusDistance as M0 for that lens, not the profile's; remove it: the profile value returns |
| C6 | Edge files: empty, CRLF, BOM, 1,200 B, card removed at power-on | No hang, stock EXIF |
| C7 | `photo_check.py`, exiftool on 10 files | 0 errors; **only** FocusDistance (and the #67-#70 fields) differ from M0 |
| C8 | Regression: checklist rows 1-13, FL-08 name, peaking, SD looks | all pass |
| C9 | Hold OK at power-on with v25 alone in `DCOLYMP` | Updater runs |
| F1 (stage B) | Assign DIST to Fn; press 12 times | Order PROFILE, UNKNOWN, 0.5 ... INF, PROFILE; EXIF follows; electronic lens: no change |
| F2 (stage B) | Change profile; power-cycle | Override gone (PROFILE) in both cases |
| F3 (stage B) | Fn in menu, playback, Live Control, half-press, magnify, movie | No change, no hang (same list as #71 step 8) |

## 7. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| Stock already prints `inf` (or 0) for manual lens shots; "unknown" cannot be expressed | the "unknown" case equals stock | U (M0) |
| FocusDistance not shown by common viewers | feature invisible outside exiftool | U (M1) |
| Another stock stage rewrites ctx+9344 after the serialiser entry | value lost | I (no other writer found) |
| 5th-field change breaks #67's parser test | test failure only | V (D1) |
| Gate wrong: 0x601E754E non-zero with a dumb adapter | profile value never written | U (M0 / C5) |
| Stale override (stage B) | wrong estimate in a later session | handled: reset at power-on and key change |
| Stage B Fn value id 2173 turns out to be in use | wrong dispatch | U (D5 scan) |

Rollback: hold OK at power-on with v25 (or stock) alone in `DCOLYMP`; the hooks (0x6F52FB4E, 0x6F567151) are in segment B after the card-update decision 0x6F1BB018 (V, s0 / FL-08 notes). Set Fn to FACE DETECT first if the camera is usable. Stage A writes nothing to camera settings.

## 8. Cross-spec rows (for the coordinator; this file does not edit `README.md`)

Clash list:
- **#67 grammar:** #67 says "a 5th field = line rejected"; #72 makes DIST the 5th field. One parser; update #67's reject list and test cases in the merge.
- **#46 `dist_mm` D6:** the manual branch is `man_dist()` of this spec; INF is 0xFFFF there (not 0xFFFFFFFE). #46's probe should also read 0x601E9918 (stock EXIF reads that cell, section 2).
- **#70 README wording:** "0x6F338000-0x6F3380FF sub-budget of #67's range, 256 B for #70" reads as a fixed address range; it is a linker-placed budget. #72 uses fixed entry slots 0x6F338080-0x6F3380BF. Reword #70's row.
- **Fn value 2174 is a stock menu item (INFO SETTING, #51)**: the README / #31 "free 2171-2176" list is wrong for 2174. Free candidates are 2173, 2175, 2176 after a reference scan.
- **EXIF stub:** one shared stub (#67-#70); #72 adds `exif_dist` to it, no second hook.

Claimed free space row to add:

| Range | Spec |
|---|---|
| 0x6F338080-0x6F3380BF (entries, 64 B), about 190-380 B inside #67's `.text`, RAM 0xAF339448-0xAF33944F (stage B, 8 B); no other range | #72 manual focus distance |

## 9. Decide before build

| ID | Decision | Options / default |
|---|---|---|
| D1 | Profile grammar | 5th field DIST after an optionally empty KEY (default). Alternative: a separate `LENS/DIST.TXT` (no) |
| D2 | Stage B persistence | reset at power-on and profile change (default); or persist the index in hidden setting 279 (needs a reader trace of 279 and the #50 / #30 allocation) |
| D3 | Preset list and range | 0.5 0.7 1 1.5 2 3 5 10 m INF (default); range 0.01-600.00 m; feet not supported in v1 |
| D4 | Feedback and marker | none in the first build; later #46 widget or #49 toast with an estimate marker (the 5x7 font has digits and `%+-./:` only: a letter prefix such as `E` needs glyphs, U) |
| D5 | Fn value id and name | 2173 proposed; name text needs a stock string (no DISTANCE text exists; FOCUS 0x21C0AA is a candidate); full reference scan first |
| D6 | Unknown | "write nothing" (default). A true unknown needs the standard SubjectDistance (L) |
| D7 | Denominator | 1 (E-1 convention, default) or leave stock 0 / 10 |
| D8 | Stage A alone first | yes (default); stage B waits for #28 / #71 / #46 |
| D9 | Version digit | 6 as fl08 / s0 / #67 |

## 10. Dependencies and effort

Hard: #67 (table, parser, shared stub). Soft: #69 / #70 (same stub), #28 / #71 (stage B), #46 / #49 (feedback), #73 / #74 (consumers of `man_dist`). Effort: stage A **S** (about 190 B of C, one parser branch, no new hook), stage B **M**. Camera work: M0 / M1 first (no flash), then C0-C9.
