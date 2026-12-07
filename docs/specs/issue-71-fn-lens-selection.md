# Spec: issue #71 (ML-05) quick lens selection through Fn, build `e-p1-v26-fnlens`

Issue: https://github.com/Ilia/pen-ep-mods/issues/71 (ML-05). Prerequisites: #67 (ML-01, profile table, `docs/specs/issue-67-manual-lens-profiles.md`), CT-01 (#28, Fn list), CT-03.
Related: #66 (`issue-66-aspect-fn.md`, Fn value 396, shared GATE), #50 (`issue-50-overlay-toggles.md`, Fn value 175, hook 0x6F3B7A67), #51 (Fn value C), #68-#70 (EXIF readers of the selected profile).
Written 2026-12-08 from static research. Nothing is built or camera-tested. Labels: **V** read from the bytes (address given) or from a verified note, **I** inferred, **U** needs a camera measurement or an owner choice.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. "v25 op N" = index N in `builds/e-p1-v25.json`. Stock = `firmware/OLY_E_068_1402_0000_0000.BIN`.

## 0. Verdict

**Feasible, effort M.** One new Fn FUNCTION value (**388**, "LENS") whose press steps through the #67 profiles by writing the profile's key to the stock IS FOCAL LENGTH setting (id 388). Selection state = setting 388 (already persistent, I), so no new setting. The code is about 150 B of C inside #67's code run plus a 73 B gate extension; the rest is Fn-assignment data (value list, key function, two picker elements). The unknowns are all **U**: the 12/13-entry assignment screen layout (shared with #50 / #66), where the owner sees the selection (D1), and whether setting 388 behaves when written outside its menu (M3).

## 1. Goal and acceptance (from the issue, ML-05)

Fn quick selection of valid manual lens profiles without deep menus; cancel preserves the current lens. Native behaviour and stored settings are kept when the feature is off; invalid input never half-changes state. Folded in from #37 (CT-10): with the feature unused every button, dial and stock Fn value is stock; the new action is opt-in.

| Id | Criterion | Pass if |
|---|---|---|
| AT1 | First / last profile, cancel, half-press exit, lens swap | Fn visits profile 1..n then OFF, then wraps; the next EXIF LensModel (#68) matches the profile shown; no half-press or MENU exit is needed (immediate commit, D2); with an electronic lens fitted Fn changes nothing |
| AT2 | Negative / fallback | no `LENS/LENSES.TXT`, 0 valid lines, table not loaded yet, electronic lens, menu, playback, Live Control, magnify, half-press: no change, no hang, no other setting changed; Fn set to any stock value or PICTURE MODE behaves as in v25 |
| AT3 | Regression | `docs/camera-checklist.md` rows 1-13; Fn PICTURE MODE (v25); `tools/photo_check.py` 0 errors |
| AT4 | Evidence | sha256 of stock and build, exiftool output per case, `research_notes/E-P1 manual lens profiles/README.md` (shared with #67), `bodies/e-p1/NOTES.md` test log |

Non-goals: new settings, menu rows, Live Control strip for item 388 (no row exists, section 2), reverse direction, a hold action, aperture control.
"Cancel" is read as: no state is held open, and a wrong pick is undone by pressing on to OFF / the old profile (D2). A true cancel needs an open picker, which stock does not have for item 388.

## 2. Facts (reuse, do not re-derive)

| Fact | Where | Label |
|---|---|---|
| Setting 388 = IS FOCAL LENGTH, tag 0x9122, u16 mm, 36-value list 8..1000 at 0x6F49FEDC (value record 0x6F4A537C, byte +17 = 5, kind 2). Stored by the camera like every setting | #67 section 2.1 | V (#67), I (persistence) |
| 388 is **not** in the Fn value-to-code table 0x6F3E94B0 (52 records, read 2026-12-08), so it maps to code 0 like OFF. 174 and 396 are not either | table read | V |
| Fn release (code 0) path: hook 0x6F3B7A67 -> R 0x6F1B4900 -> `call 0x6F332B00` (GATE) with a0 = ctx; GATE returns 0 -> R ends `clr d2; jmp 0x6F3B7A9C` (stock tail); non-zero -> flag 0xAF1B4AA0 = 0x5A + post OK. A press handler returning 0 for code 0 is the stock behaviour | ar5p disassembly 0x6F1B4900-0x6F1B4944; Fn film looks README | V |
| GATE 0x6F332B00-0x6F332B83 (v25 op 170): checks depth `(0x6018DD3C)==0`, ctx singleton, top table 0x6F4B18A0, then `0x6F34CA1E(71)` -> **`cmp 174,d0; bne 0x6F332B82` at 0x6F332B37 (6 B `fac8ae00c947`)**, settings 65 and 168 == 0 via 0x6F394668, item 174 not greyed, `0x6F3BA35A()==0x6F4B1988`. 0x6F332B82 = `clr d0; ret [d2,d3,a2,a3],20` | ar5p b0, disassembled | V |
| Item 388 has **no** availability record (table 0x6F3E7DAC, 256 x 12 B: records for 174, 396, 429, none for 388) and no rule record (table 0x6F48F7E0, 52 x 20 B: 0x185 present, 0x184 absent). So `0x6F35D71F(388,...)` has no condition list, and the value stepper's skip test 0x6F396D4D never returns 256 for 388: the stock stepper 0x6F394534(388) would walk all 36 values | tables read | V |
| Setter 0x6F39524F(item, value): kind 2 item -> `0x6F394645` -> `0x6F34CCE5(item)` then info setter `0x6F34CA65(item, value)`, then dependants 0x6F39564E and notify 0x6F3957DD. Getter 0x6F34CA1E(item) (mask `exthu`). Same pair 0x6F3E3507 / #66 use | disassembled | V |
| Setting 388 with 429 (IMAGE STABILIZER) is treated as a menu pair by 0x6F37AFC0 (cursor logic only) | disassembled | V (code), I (no effect on the setter) |
| Live Control has **no row** for item 388 (no item-to-element row; the FOCAL LENGTH text GUI 158 occurs only in elements 839 / 840 next to the IS pop-up 838) | #67 section 2.1 | V |
| **Lens-present flag is u16 at 0x601E754E** (`0x6F1CDCED` loads imm32 1612608846 = 0x601E754E at 0x6F1CDCEF; `0x6F1CF5C9(0)` returns the record only if it is non-zero). #67, #69, #70 write 0x601E7E4E: that is a typo, #68 is right | disassembled 0x6F1CDCED | V |
| `lens_find` = 0x6F338020 (#67): a0 = profile in the 0xAF alias or 0, keeps d2, d3, a2, a3. Entry slot 0x6F338040-0x6F33807F is reserved for #71 (`lens_select` / `lens_next`) | #67 section 3.4 | V (#67 design) |
| #67 table 0xAF339500: header 16 B (`magic`, `n`, ...) + profiles of 40 B (`key` u16, `focal`, `f100`, `dist`, `name[32]`). Keys are unique (a taken key rejects the line). #67 caps lines at 8; the README says #70 wants 16 (open) | #67 section 3.3, README | V (design) |
| #67 free state bytes: request block 0xAF339410-0xAF33943F, `pass` / `done` at 0xAF339440-441; 0xAF339444 onward to 0xAF3394FF is 0xFF in the image and unused by #67 | #67 section 4 | V |
| Fn row, picker and key function plumbing (value list at 0x6F330F60 22 B -> 12 entries fit; record 71 at 0x6F4A4800; op-52 list 0x6F330F78 (17 records) with stock records `{1,2021,334}`, `{1,0,335}` whose elements 334 / 335 are blank (`{8,45,220,16,730,0xFF00,71,1}`); key function pointer 0x6F460FCC; picker lists A (icon, (58,71)) / B (name, (178,71)) / C (help) of element 1539) | #66 section 2, v25 ops 153-165, 183-191 | V |
| Element 334 at 0x6F3F4F58 (slot 0x6F45AF44); its GUI word at 0x6F3F4F60 is `da02` (730, blank) | b0 | V |
| Dormant element slots 598 / 599 at 0x6F45B364 / 0x6F45B368 (stock `00e93f6f`, `d8e93f6f`); they are sub-elements of the never-shown row 597 of setting 266 (element 597 holds a `{8,0x31,0,0,599,598}` record at 0x6F3FE8A0). v25 reused the sibling slots 593-596 the same way. Raw u16 hits of 598 / 599 outside that family: only coincidental table words (0x6F462AE8, 0x6F4673EC are `0256` / `0257` inside another record format) | raw scan 0x6F3E0000-0x6F4B0000 | V (bytes), I (dormant); full reference scan is a pre-build step (D4) |
| 0x6F333200-0x6F3337FF is 0xFF in stock and in ar5p; no `builds/*.json` op touches it; the only 32-bit word that points into it is the chance hit 0x6F2EEB2F (0xAF333334) | scan | V |
| No stock "toast" exists; overlay text needs #49's plane and font (5x7, **upper case, digits, `%+-./:` only**) | #17, #49 | V (specs) |

## 3. Design

### 3.1 Behaviour (recommended, build `e-p1-v26-fnlens`)

1. Owner sets Fn FUNCTION = LENS (value 388). Any other state is stock.
2. Fn press (release handler, live-view shooting state, GATE gates pass): `lens_step()`:
   - `lens_find`-table not loaded (`magic` != "LENS") or `n == 0` or **`u16 0x601E754E != 0` (electronic lens)**: do nothing.
   - `cur = getraw(388) & 0xFFFF`; `pos` = index of the profile with `key == cur`, else `n` (OFF).
   - if `pos == n` and `cur` is not a profile key: remember `off_key = cur` (u16 at 0xAF339444, image 0xFFFF = unset).
   - `pos' = (pos + 1) mod (n + 1)`; `key' = pos' < n ? profile[pos'].key : off_key`; if `off_key` is still unset, `off_key` = the first of the 36 stock list values that no profile uses (always exists: n <= 16 < 36).
   - `0x6F39524F(388, key')`. Return; GATE returns 0 and R ends through the stock tail.
3. So Fn walks the file order, then OFF (a key with no profile = stock EXIF, #67 AT), then wraps. With n = 1 it toggles that profile and OFF.
4. The profile key is also the IS focal length (#67 design), so the stabiliser follows the chosen lens (I, bonus, U: `0x6F217B9D` writes tag 0x2032 from it at shot time).

### 3.2 Why not the others

| Option | Verdict |
|---|---|
| Strip (one-row Live Control, as #66 L) | Rejected for v1: no Live Control row or element exists for item 388 (V); the stock stepper has no skip rule for 388 and would walk all 36 values (V). Needs 2 new elements, a rule record and a hook; M-L extra |
| Stock menu only | Is the problem the issue wants to avoid |
| Immediate step (this spec) | S code, uses only mechanisms that ran on the camera (GATE branch, setter 0x6F39524F) |

### 3.3 Feedback (D1)

There is no stock toast. Options: **F0** none in the first build (verify with EXIF and with the IS FOCAL LENGTH row, which shows the key); **F1** a #49 / #50 toast "LENS <NAME>" (upper-cased, font limits, about 2 s) once `ov_toast` exists. F1 is one call at the end of `lens_step` (`ov_toast(name)`); no code of #71 changes otherwise. Recommended: build F0 first (S effort), F1 as step 2 after #49 / #50.

### 3.4 Fn value and assignment screen

Value **388** (the item id, as 174 and 396 are). Row text: stock GUI 158 "FOCAL LENGTH" (all languages) unless D3 picks another. Entries in the shared order `... 418 174 175 396 388 <#51> 2000`; this spec claims **no fixed slot** of the list at 0x6F330F60 (the standalone build keeps its list in its own run). The row value icon uses the stock blank record `{1,2021,334}` (key function returns 2021 for 388) with element 334's GUI changed 730 -> 158: no new op-52 record.

## 4. Patch sites (new spec `builds/e-p1-v26-fnlens.json`)

Start from `builds/e-p1-v26-lens.json` (#67: v25 + lens, 197 ops once built). Never edit an existing spec. Rows 1-12 are new ops, rows 13-16 replace named v25 ops in place (same offset).

| # | Address | Block-0 offset | Stock / base -> new | Size | Label |
|---|---|---|---|---|---|
| 1 | 0x6F332B37 (GATE, inside v25 op 170) | 0x1A1717 | `fac8ae00c947` (`cmp 174,d0; bne 0x6F332B82`) -> `dcc9090000cb` (`jmp 0x6F333500`, nop). **The builder must patch op 170's bytes, not add an overlapping op** | 6 B | V (bytes), I (rel32 0x9C9) |
| 2 | 0x6F333500 `EXT` | 0x1A20E0 | 0xFF -> 73 B, assembled (`ext.s`: `cmp 174,d0; beq 0x6F332B3D`; `cmp 388,d0; bne 0x6F332B82`; settings 65 and 168 == 0; `0x6F3BA35A()==0x6F4B1988`; `call 0x6F338040`; `jmp 0x6F332B82`). Greyed test of item 174 deliberately not repeated (D5) | 73 B, budget 96 B | I (size by assembling; PC-relative relocations patched by the builder as in `E-P1 Fn film looks`) |
| 3 | 0x6F338040 `lens_step` entry | 0x1A6C20 | 0xFF -> `jmp lens_step` (5 B) in #67's entry table; `lens_step` itself in #67's `.text` (about 150 B, C) | 5 B + about 150 B | I |
| 4 | 0xAF339444 `off_key` | #67 `.state` | stays 0xFF 0xFF (= unset), no op | 0 | V (0xFF in image) |
| 5 | 0x6F333560 value list of 71 | 0x1A2140 | 0xFF -> `6a01a20079004b08810021003108b200a201ae008401d007` (362 162 121 2123 129 33 2097 178 418 174 **388** 2000) | 24 B | V |
| 6 | 0x6F333580 key function | 0x1A2160 | 0xFF -> 42 B (`kf.s`: as v25 op 190, plus `cmp 388,d0; bne +; mov 2021,d2`) | 42 B, budget 48 B | I (assembled) |
| 7 | 0x6F3335B0 element 598 (picker A icon) | 0x1A2190 | 0xFF -> copy of v25's element 596 (24 B `030044053a0047000000000022000000ffffff0700000000` + 24 B zero) with u16[1] (GUI 1348 = `4405`) -> icon GUI (D3) | 48 B | I (GUI U) |
| 8 | 0x6F3335E0 element 599 (picker B name) | 0x1A21C0 | 0xFF -> copy of v25's element 594 (24 B `0300a801b20047000000000022000000ffffff0600000000` + 24 B zero) with u16[1] 424 (`a801`) -> **158** (`9e00`) | 48 B | V (GUI 158) |
| 9 | 0x6F333610 picker list A (12 pairs) | 0x1A21F0 | 0xFF -> v25's 44 B list at 0x6F334160 + `8401 5602` ({388,598}) | 48 B | V |
| 10 | 0x6F333640 picker list B (17 pairs) | 0x1A2220 | 0xFF -> v25's 64 B list at 0x6F331048 + `8401 5702` ({388,599}) | 68 B (to 0x6F333683) | V |
| 11 | 0x6F3F4F60 element 334 GUI | 0x263B40 | `da02` -> `9e00` | 2 B | V |
| 12 | slots 598 / 599: 0x6F45B364, 0x6F45B368 | 0x2C9F44, 0x2C9F48 | `00e93f6f` -> `b035336f`; `d8e93f6f` -> `e035336f` | 8 B | V (stock), I (new) |
| 13 | 0x6F4A4804 (v25 op 164) | 0x3133E4 | `600f336f` -> `6035336f` (value list pointer) | 4 B | V |
| 14 | 0x6F4A480C (v25 op 165) | 0x3133EC | `1600` -> `1800` | 2 B | V |
| 15 | 0x6F460FCC (v25 op 191) | 0x2CFBAC | `d041336f` -> `8035336f` (key function pointer). The old 33 B at 0x6F3341D0 stay as unused data | 4 B | V |
| 16 | 0x6F429AD0 / 0x6F429AD8 (list A count, pointer; v25 ops 183, 184), 0x6F429AE8 / 0x6F429AF0 (list B; v25 ops 157, 158) | 0x2986B0, 0x2986B8, 0x2986C8, 0x2986D0 | `0b00` -> `0c00`; `6041336f` -> `1036336f`; `1000` -> `1100`; `4810336f` -> `4036336f`. List C untouched (no help entry) | 12 B | V |

Unchanged on purpose: hooks 0x6F3B7A67, 0x6F3C6DC7, 0x6F3B8605, R, H, BODY, the flag byte, every #67 hook. Layout of the claimed run 0x6F333500-0x6F3336FF: EXT 0x...500-0x...55F, list 0x...560, key fn 0x...580, el 598 0x...5B0, el 599 0x...5E0, list A 0x...610, list B 0x...640-0x...683, spare to 0x...6FF (124 B).
Builder asserts: every stock byte, the claimed ranges 0xFF in stock and in the base ops, no op outside them, the hook rel32 = EXT - 0x6F332B37, and that no other op of the merged build touches 0x6F332B37 (see 6.2).

## 5. Builder and tests (before any camera)

1. `research_notes/E-P1 manual lens profiles/build_fnlens.py` (new, next to `build_lens.py`, reuses `make.apply` / `verify` and the relocation fixer of `E-P1 Fn film looks/option-c-rc5/build.py`): loads `builds/e-p1-v26-lens.json`, applies section 4, writes `builds/e-p1-v26-fnlens.json`. `make.apply` + `make.verify` clean is a hard stop. No pin until the camera passes.
2. pytest `test_fnlens.py`: list = base minus the three replaced ops plus rows 1-16; value list decodes to 12 entries, 388 before 2000, 388 not in 0x6F3E94B0; counts agree (12 / 17); every `{388, e}` resolves to an element whose first record is cmd 3; slots 598 / 599 point into the claimed run; key function returns 35 / 2021 / 65535 only for 174 / 388 / other; EXT's only calls are 0x6F394668, 0x6F3BA35A, 0x6F338040; the hook rel32 lands on EXT; no op in another spec's claimed range.
3. Host reference `tools/lens_profiles.py` gains `ring_next(keys, cur, off_key, list36)`; the C `lens_step` and the reference agree for every `n` 0-16 and every `cur` in the 36-list (differential test, as #67 section 5).
4. Simulator (`mn10300-elf-run`, s0 rig): fakes for 0x6F34CA1E (getter), 0x6F39524F (setter, records calls), `0x601E754E`, a table fixture. Cases: n = 0 / 1 / 2 / 8 / 16; cur at each position and at no profile; OFF step uses `off_key`; `off_key` unset picks the first unused list value; electronic lens: no setter call; table not loaded: no call; setter called **exactly once** with `(388, key')`; never with another id; d2, d3, a2, a3, sp preserved.
5. Mutation: AST mutator over `build_fnlens.py` (as the ar5 builders, 91.7-97.8 % reached); text mutator over `lens_step` (constants, compare and branch senses, the `n + 1` modulus) against the simulator cases; `tools/lens_profiles.py` with `mutmut`. Target: every survivor listed as a missing test (write it) or an equivalent mutant (say why).
6. CRAP, threshold 30 (coverage.py branch + radon): `build_fnlens.py` functions and `lens_step` (split into `ring_pos`, `ring_next`, `lens_step`, each complexity <= 8). Report per function.
7. `python3 -I tools/make.py builds/e-p1-v26-fnlens.json` differs from the #67 build only at the listed sites.

## 6. Cross-spec rules

### 6.1 Claimed free space

| Range | Use |
|---|---|
| **0x6F333500-0x6F3336FF (512 B)** | #71: EXT 96 B, Fn data 316 B, spare 100 B. Leaves 0x6F333200-0x6F3334FF (768 B) for #50 / #51 / #28 |
| 0x6F338040-0x6F33807F and about 150 B of #67's `.text` | #71 `lens_step` (inside #67's claim; #67's `.text` must stay <= 4,096 B, it uses 1.5-2.0 KB) |
| RAM 0xAF339444 (2 B) | #71 `off_key` (inside #67's RAM claim 0xAF339000-0xAF3397FF) |

No range of #66 (0x6F332B00-0x6F3331FF), #76 (0x6F3310C0-0x6F3313FF), #48, #117, #68 / #69 (0x6F33E000-0x6F33E1FF), s0 run (0x6F334200+) is touched. v25 / sa / s0 / ar5p ops are not edited except those named in rows 1 and 13-16.

### 6.2 Merge with #66 / #50 / #51 (one shared Fn builder, #66 D7)

- **GATE:** #66 replaces v25 op 170's GATE with GATE'. In a merged build drop rows 1-2 and add one case to GATE': `v == 388` -> same settings 65 / 168 / shooting-table checks, no greyed check, `call 0x6F338040`, return 0 (the S branch of #66 section 3.2 already ends this way). #50's NR stub (hook 0x6F3B7A67) falls through to R and then GATE: compatible.
- **Fn value list, op-52 list, picker lists A / B / C, key function, pointer ops** (v25 ops 157, 158, 164, 165, 183-186, 190, 191): the shared builder emits each once. #71 supplies only `{value 388, key 2021, element 334 GUI 158, A element 598, B element 599, gate case}`. Value-list order `... 174 175 396 388 <#51> 2000`; with #50 and #66 present the list has 14 entries (28 B > 24 B in place), so it moves to a new run and the assignment screen shows 14 rows (U, section 8).
- **Element ids:** #66 uses 600 / 601, #117 proposes 600 / 601, #71 uses 598 / 599. #50 / #51 must not use 3884-3939. Allocate once in the shared builder after the full reference scan (D4).
- **#67:** `lens_step`, `off_key` and the entry slot ship in #67's build; if #67 raises the line cap to 16, the table grows to 656 B (0xAF339500-0xAF33978F, still inside the claim) and `lens_step` needs no change.
- **Lens-present flag:** all #67-#71 code must read 0x601E754E (section 2). Fix #67 / #69 / #70.

## 7. Camera test checklist (owner)

Preconditions: language English, RAW+JPEG, card with `LENS/LENSES.TXT` of 3 lenses (keys 24, 35, 50, say), manual lens on an adapter, exiftool. #67 measurements **M1** (is IS FOCAL LENGTH reachable and shown) and **M2** (stock EXIF of a manual lens) are done first on stock or v25.

| # | Do | Pass if |
|---|---|---|
| M3 (v25, canary) | Write key 35 to setting 388 at start-up via the planned build, read the IS FOCAL LENGTH row after a power cycle | value 35 returns: setting 388 is saved and can be written outside its menu (U now) |
| 1 | Flash `e-p1-v26-fnlens`, MENU > Setup > FIRMWARE | BODY 2.6, normal start |
| 2 | Custom Menu B > Fn FUNCTION, walk the list | 12 entries; the last stock-style entry shows "FOCAL LENGTH" with its icon / text; PICTURE MODE and all stock entries as before (**U** 12-entry layout) |
| 3 | Assign LENS; P mode, live view; press Fn 4 times (n = 3) | profile 1, 2, 3, OFF, then profile 1 again; IS FOCAL LENGTH row shows 24, 35, 50, other, 24 |
| 4 | After each press shoot JPEG+RAW (`exiftool -LensModel -FocalLength`) | with #68 / #69: the profile's name / focal; OFF: stock values (M2) |
| 5 | Power off and on | the same profile is active, Fn still LENS |
| 6 | Fit an electronic lens, press Fn | nothing changes, EXIF native; remove it: Fn works again |
| 7 | No `LENS/` folder; empty file; file with only bad lines | Fn does nothing, no hang, setting 388 unchanged |
| 8 | Fn pressed in MENU, playback, Live Control, half-press, magnify x7 / x10, movie, iAUTO, ART, SCN | no change, no hang (**U** which of these GATE lets through; record each) |
| 9 | Fn = PICTURE MODE, FACE DETECT, MF, RAW, OFF | exactly as v25 |
| 10 | Set IS FOCAL LENGTH by hand to a key with a profile | the same profile name appears; Fn continues from there |
| 11 | `cd tools && uv run --no-project --with pillow --with rawpy python -I photo_check.py "<card>/DCIM"` | 0 errors; no tag other than the lens fields differs from M2 |
| 12 | Regression: `docs/camera-checklist.md` rows 1-13; peaking, SD looks | all pass |
| 13 | Hold OK at power-on with the previous file alone in `DCOLYMP` | updater runs (rollback) |

## 8. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| 12 (or 14 in a merge) entries break the assignment screen layout or paging | picker drawn wrong, Fn still works | U |
| Setting 388 is not saved at power-off or not writable outside its menu | selection lost at restart / no effect | U (M3) |
| Writing 388 changes the stabiliser's focal length | IS assumes the key, not the true focal; wrong by at most the key step. Intended side effect (#67) | I |
| 0x601E754E is non-zero with a dumb adapter | Fn never selects | U (M2) |
| GATE lets Fn through in a state where the setter is unsafe (iAUTO, ART, SCN, movie) | none expected (a stored value only); no greyed check | U (step 8) |
| `0x6F39524F(388,...)` notify redraws something | a flicker | U |
| Hook at 0x6F332B37 collides with a merged GATE' | wrong GATE | V today (builder asserts) |
| Downgrade with Fn = 388 | stock: code 0 = OFF | V |

Rollback: hold OK at power-on with v25 (or stock) alone in `DCOLYMP`; all hooks are in segment B after the card-update decision 0x6F1BB018 (V, s0 / FL-08 notes). Set Fn to FACE DETECT first if the camera is usable.

## 9. Decide before build

| ID | Decision | Options / default |
|---|---|---|
| D1 | Feedback | F0 none first (default), then F1 toast after #49 / #50; the IS FOCAL LENGTH row is the stock read-out |
| D2 | Cancel semantics | immediate commit with OFF as the undo slot (default); a true picker with cancel needs elements for item 388 (L-sized, rejected for v1) |
| D3 | Row / picker text and icon | GUI 158 "FOCAL LENGTH" (default, stock, every language) for B and the row; icon GUI for A from the owner's photos of the picker (U); a custom "LENS" needs a free text (none is known) |
| D4 | Element ids 598 / 599 | run the full reference scan of `fn-picker-icon.md` over elements 0..4799 first (as #66 D6); fallback ids: the other dormant ones of rows 265 / 266 |
| D5 | Gate | no greyed test (default: Fn works wherever GATE's context checks pass); or reuse item 429's availability record (conditions 4, 12, 62) or 174's (8 conditions) after step 8 |
| D6 | Order and OFF slot | file order then OFF (default); alternative: no OFF slot and leave OFF to the IS menu |
| D7 | `off_key` fallback | first unused stock list value (default); alternative: remember only within the power-on |
| D8 | Standalone first, or only in the merged builder | standalone `e-p1-v26-fnlens` (default, so #71 is not blocked by #66 / #50); merged build later |
| D9 | Line cap and `lens_step` placement | inside #67's `.text` (default); needs #67's cap on `.text` and a 16-line table decision |
| D10 | Version digit | 6 as fl08 / s0 / #67 |

## 10. Dependencies and effort

- Hard: #67 (table, `lens_find`, base build, loader), v25's GATE / R / H (inside the base). Soft: #66 / #50 / #51 / #28 (shared Fn builder), #49 / #50 (toast), #68-#70 (the visible effect in EXIF).
- #67 must change two details: the lens flag address (0x601E754E) and the `.text` cap (leave room for `lens_step`).
- Effort **M**: S for `lens_step` and the gate (about 220 B), M for the Fn plumbing and its 12-entry U. Camera work: M1 / M2 / M3 first (no or tiny flash), then steps 1-13.
