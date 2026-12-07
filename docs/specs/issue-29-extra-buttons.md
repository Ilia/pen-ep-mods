# Spec: issue #29 (CT-02) additional assignable buttons, build `e-p1-v26-btn`

Issue: https://github.com/Ilia/pen-ep-mods/issues/29 (CT-02). Prerequisites in the issue: CT-01 (#28, shared Fn builder), CT-10 (folded in: original assignments preserved).
Related: #51 (`issue-51-clean-live-view.md`, key-post hook 0x6F1C201F and key probe), #66 / #71 (GATE and Fn release hook 0x6F3B7A67), #67 (card file loader design).
Date 2026-12-08. Static research, nothing built, nothing flashed. #28 (`issue-28-fn-builder.md`, shared Fn builder `e-p1-v26-fnb`) and #32 (`issue-32-long-press.md`) appeared in `docs/specs/` while this was written and were read; #28 only dispatches the Fn release (setting 71), so step 2 below needs its `fn_dispatch` generalised by key (D4).
Labels: **V** read from the bytes (address given) or a verified note, **I** inferred, **U** needs a camera measurement.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Stock = `firmware/OLY_E_068_1402_0000_0000.BIN`.

## 1. Goal and acceptance (from the issue)

Expose additional genuinely assignable physical buttons after an audit; keep shutter, power, menu navigation and context-specific functions. With the feature unused every button and dial is stock, and the stock Fn values keep working (CT-10). No new persistent setting unless necessary (FR2). Invalid input never half-changes state (FR3).

| ID | Criterion | Pass if |
|---|---|---|
| AT1 | Each enabled button: shooting, menu, playback, half-press, default reset | the assigned function runs in live view only; unassigned or unsupported context keeps the stock action |
| AT2 | Negative / fallback | bad or missing card file, unknown value, incompatible context: no partial state, no hang, no unrelated setting changed; feature off = stock |
| AT3 | Regression | `docs/camera-checklist.md` rows 1-13, Fn values, power cycle, `tools/photo_check.py` 0 errors |
| AT4 | Evidence | sha256 of stock and build, key log of the probe, test log in `bodies/e-p1/NOTES.md` |

Non-goals: OK, MENU, shutter, power, playback, delete, dial notches (reserved); LUT actions; movie changes; new persistent settings.

## 2. Audit result (the facts the design stands on)

### 2.1 Hardware key scan

Descriptor list 0x6F2DC4F8, 8 x 12 B `{table ptr, state ptr, mode, bits per byte, count, 0}`. Record = 8 B `{u32 key code, u8 mode, u8 x, 0, 0}`; mode 2 = press (0x0200xxxx) and release (0x0201xxxx), mode 1 = level (0x0202xxxx, switch or dial). The debug dump 0x6F1C23F5-0x6F1C2468 names the groups (V).

| Group | Descriptor | Table | Records (code, mode) |
|---|---|---|---|
| power | 0 @0x6F2DC4F8 | 0x6F2DC2F8, 5 | 0x0C/2, 0x100/2, 0x400/1, 0x87/2, 0x509/1 |
| gio | 1 @0x6F2DC504 | 0x6F2DC358, 5 | 0x101/2, 0x04/2, 0x10A/2, 0x501/1, 0x50A/1 |
| dial | 4 @0x6F2DC528 | 0x6F2DC454, 8 | 8 x 0x20/1 |
| adc | 5 @0x6F2DC534 | 0x6F2DC40C, 9 | 0x0D, 0x83, 0x85, 0x86, 0x0E, 0x08, 0x07, 0x05, 0x06, all mode 2 |
| poll | 6 @0x6F2DC540 | 0x6F2DC3F8, 1 | 0x500/1 |

Descriptors 2, 3, 7 are empty. The event for each record is built by 0x6F1C1FC8 (press `or 0x02000000`, release `or 0x02010000`, mode 1 `or 0x02020000`) and posted through 0x6F1C201F (V). So: **15 button-type codes** (mode 2). Which physical button owns each of 0x83, 0x85, 0x86, 0x0E, 0x0C, 0x87, 0x100, 0x101, 0x10A is **U**; the codes of Fn (0x0D) and the arrows (5 up, 6 down, 7 left, 8 right, shell `u d l r`) and OK (4, shell `o`) are V (0x6F379C2F-0x6F379D76). Probe `e-p1-v26-cleanp` (#51 section 3.3) answers all of it.
Codes 0x112 and 0x13F are not in any scan table: software-generated (I). 0x13F press posts event 0x138 (V 0x6F3B7D69); 0x112 has its own handlers (below).

### 2.2 Key to function lookup

| Fact | Address | Label |
|---|---|---|
| Key to setting table `{u32 key, u16 setting, 0}`: 0x0D to 71, 4 to 72, 0x112 to 74, 5 to 77, 6 to 78, 7 to 79, 8 to 80; lookup 0x6F361C9F | 0x6F3E9470 | V |
| Key to function code: 0x6F361C5E(key) = getter 0x6F34CA1E(setting), then value to code (`{u16 value, 0, u32 code, u32 alt}`, 52 records ending `{2000,0,0}`) 0x6F361CD8; unknown value gives 0 | 0x6F3E94B0 | V |
| Setting defaults (info table): 71 = 362, 72 = 2000, 74 = 2053, 77 = 9, 78 = 2053, 79 = 424, 80 = 12 | info table | V |
| Value-list records (mode controller, `{u16 info, u16 0x80, ptr, 0, u16 n bytes, u16 2, u32 0x500}`): 71 @0x6F4A4800 (10 values), 74 @0x6F4A4814 (2053 2166 2167 2168 2169 2170), 79 @0x6F4A4828 (424 426 2 24 418 429). **No records for 72, 77, 78, 80** | 0x6F4A4800-0x6F4A483F | V |
| Codes: ISO 9 = 0x1A0, drive 2053 = 0x111, WB 12 = 0x106, AF 424 and 426 = 0x10B, metering 2 = 0x107, flash 24 = 0x103, 418 = 0x123, IS 429 = 0x13C, 2166-2170 = 0x115-0x119 | 0x6F3E94B0 | V |
| Menu rows: Fn = item 71 (element 225), left arrow = item 79 (element 491), both in Custom B (screens 5 and 7, group 2, 10 rows: 53 364 92 2099 71 79 62 181 270 251). Item 74 has a complete row element 720 (label GUI 730 blank) but is in no menu. Items 72, 77, 78, 80 have no row element (item to element table 0x6F4616D2, 124 entries) | menus.txt, table read | V |
| Current-value lists (op-52 table 0x6F460E60, 122 x 16 B): entries exist for 71 (0x6F460FC0), 74 (0x6F461410), 251, 270; none for 72, 77, 78, 80, 79 (scan with the same keyfn 0x6F36331E found none for 79: its value display is another path, **U**) | scan | V (entries), U (79) |
| Setting 251 "{482}FUNCTION" (values 0, 2, 1, default 2) is read once, in 0x6F376DC9, next to queue checks of the arrow events 0x02000005-8 (0x6F354310). It is an arrow-pad related flag, not a record button | 0x6F376DE9 | V (code), I (meaning) |

### 2.3 Call sites of the lookup (arrow and 0x112 handlers)

| Handler | Address | Record (event, handler) | Call site of 0x6F361C5E, 7 B `dd rel32 80 08` | Next instruction (6 B `fc cd imm32`) |
|---|---|---|---|---|
| key 5 press | 0x6F3B7AE8 | 0x6F4BCC50 | 0x6F3B7AFF | |
| key 6 press | 0x6F3B7B23 | 0x6F4BCC60 | 0x6F3B7B3A | |
| key 7 press | 0x6F3B7B5E | 0x6F4BCC70 | 0x6F3B7B75 | |
| key 8 press | 0x6F3B7B99 | 0x6F4BCC80 | 0x6F3B7BB0 | |
| key 5 release | 0x6F3B7BD4 | 0x6F4BCC90, 0x6F4B1A40 | 0x6F3B7BE2 | 0x6F3B7BE9 (off 0x2267C9) `fc cd 05 00 01 02` |
| key 6 release | 0x6F3B7C06 | 0x6F4BCCA0, 0x6F4B1A50 | 0x6F3B7C14 | 0x6F3B7C1B (0x2267FB) `fc cd 06 00 01 02` |
| key 7 release | 0x6F3B7C38 | 0x6F4BCCB0 | 0x6F3B7C46 | 0x6F3B7C4D (0x22682D) `fc cd 06 00 01 02` |
| key 8 release | 0x6F3B7C6A | 0x6F4BCCC0 | 0x6F3B7C78 | 0x6F3B7C7F (0x22685F) `fc cd 05 00 01 02` |
| 0x112 press / release | 0x6F3B80C6 / 0x6F3B80ED | 0x6F4B34A0 / 0x6F4B34A8 | 0x6F3B80CE / 0x6F3B80F5 | |
| Fn press / release | 0x6F3B78E1 / 0x6F3B7A3C | 0x6F4B3480 / 0x6F4B3488 | 0x6F3B7931 / 0x6F3B7A05 (v25 hook 0x6F3B7A67 = the instruction after) | |

Arrow handler body (V): `code = 0x6F361C5E(key)`; `d2 = 0x6F3B7AD7(code, event)` = `code ? code | (event & 0x02FF0000) : 0`; returns d2 as the event to post. So an arrow press posts event 0x0200_<code> and the function runs in whichever state table handles that code. Code 0 posts nothing. The release handler of the arrows first calls 0x6F35EDC2 (V). Stock values on up/down/right need no code: the state tables already handle 0x1A0, 0x111, 0x106 (V for the Fn and left-arrow use, I for up, down, right: **U**).

### 2.4 Free space (README read 2026-12-08)

0x6F33E200-0x6F341FFF is 0xFF in stock and ar5p (V, run 0x6F33A28A-0x6F342000 in ar5p) and no `builds/*.json` op touches 0x6F33E200-0x6F33FFFF (V, interval compare of all builds). Claimed by others: #69 0x6F33E000-0x6F33E0FF, #68 0x6F33E100-0x6F33E1FF, **#32 0x6F33E400-0x6F33E7BF plus RAM 0xAF33E7C0-0xAF33E7FF**, #117 0x6F33D000-0x6F33DBFF, #67 0x6F338000-0x6F3397FF, #65 0x6F33A290+, #48 0x6F336000, s0 run 0x6F334200-0x6F339E00, #28 0x6F331400-0x6F3317FF. **This spec claims 0x6F33E800-0x6F33FFFF (6,144 B) and RAM 0xAF33FFC0-0xAF33FFFF (64 B, only if D7 needs state)**; 0x6F33E200-0x6F33E3FF stay spare for #68 / #69 growth. (The first draft of this spec took 0x6F33E400; #32 had it.) Hook sites outside every range written by any build (V, same compare): 0x6F3B7BE9, 0x6F3B7C1B, 0x6F3B7C4D, 0x6F3B7C7F, 0x6F3B80F5, 0x6F1C201F.

## 3. Design

### 3.1 What counts as assignable (audit decision)

| Class | Keys | Decision |
|---|---|---|
| Already assignable in the menu | Fn (71), left arrow (79) | keep exactly stock; they gain #28's new values through #28's builder |
| Assignable by the firmware, no menu row | up (77), down (78), right (80), 0x112 (74) | the new buttons of this issue |
| Reserved | OK (4), shutter (0x100/0x101 or 0x10A, U), power, playback, MENU, delete, mode dial, command dial, switches | never assigned |
| Unknown | 0x83, 0x85, 0x86, 0x0E, 0x0C, 0x87, 0x10A, 0x13F | not touched in v1; step 4 after the probe |

### 3.2 Three steps (decide D1 which to build)

| Step | What | Cost | Needs |
|---|---|---|---|
| 1 Stock values on up, down, right | `btn_apply()` at start-up writes settings 77 / 78 / 80 with `0x6F39524F(item, value)` from a card file `BUTTONS/BUTTONS.TXT`, values restricted to the stock list `{9 ISO, 2053 DRIVE, 12 WB, 424 AF, 2 METERING, 24 FLASH, 418, 429 IS}` | S, about 150 B C + parser | #67 loader pattern (design), probe for the U facts |
| 2 New #28 values on the arrows | hook the four release call-site returns (2.3); stub: code != 0 stays stock, code 0 and the key's setting is a shared Fn value then `fn_dispatch_key(ctx, setting)` (#28's `FNTAB` + `fn_gate`, D4) | M, 4 x 6 B hooks (`jmp stub` + nop) and about 120 B | #28 builder, #66 GATE' accepting the arrow context (U) |
| 3 Menu rows for up, down, right | items 77, 78, 80 in Custom B group 2; Screen 5 has 129 states, all 64 row states used, so a new state table is needed (peaking row precedent: 8.4 KB, `E-P1 focus peaking/menu.md`). Value records need new entries in the 275-record table 0x6F4A40A8 or retargeted dormant records (74's) | L, 4-6 KB | owner decision D2 |
| 4 Extra keys | key-post hook 0x6F1C201F (#51 mode B), live view only, event never swallowed | M, about 110 B | probe codes; shared with #51 (one stub) |

Recommended order: probe, step 1 (S, no UI risk), step 2, step 3 only if wanted, step 4 later.

### 3.3 `BUTTONS.TXT` format (step 1)

Lines `KEY=NAME`, KEY in `UP DOWN RIGHT`, NAME in `ISO DRIVE WB AF METERING FLASH IS`; `#` comments; at most 3 effective lines; unknown key or name: whole file ignored (FR3), nothing written. A missing file = no write. A write happens only when the value differs from the stored one. State: none (the setting is the state).

## 4. Patch sites (new spec `builds/e-p1-v26-btn.json`; probe `e-p1-v26-cleanp` from #51, unchanged)

Start: ops of the merged #28 + #66/#71 build (or `builds/e-p1-v26-ar5p.json` if built before them). Never edit an existing spec.

| # | Address | Block-0 offset | Stock -> new | Size | Step |
|---|---|---|---|---|---|
| 1 | 0x6F3B7BE9 | 0x2267C9 | `fc cd 05 00 01 02` -> `dc <rel32 to ABTN5> cb` (jmp + nop) | 6 B | 2 |
| 2 | 0x6F3B7C1B | 0x2267FB | `fc cd 06 00 01 02` -> `dc <rel32> cb` | 6 B | 2 |
| 3 | 0x6F3B7C4D | 0x22682D | `fc cd 06 00 01 02` -> `dc <rel32> cb` | 6 B | 2 |
| 4 | 0x6F3B7C7F | 0x22685F | `fc cd 05 00 01 02` -> `dc <rel32> cb` | 6 B | 2 |
| 5 | ABTN5, 6, 7, 8 + shared `abtn` at 0x6F33E800 | 0x1AD3E0 | 0xFF -> 4 thunks (replay the displaced `mov imm32,d1`, load key, `jmp abtn`) + `abtn` (calls #28's `fn_gate` and `FNTAB` lookup with the key's setting) | about 140 B, budget 256 B (to 0x6F33E8FF) | 2 |
| 6 | `btn_apply`, parser, tables at 0x6F33E900 | 0x1AD4E0 | 0xFF -> code + data | about 400 B, budget 1,536 B (to 0x6F33EEFF) | 1 |
| 7 | start-up call for `btn_apply` | | via #67 / #49 wait-hook dispatcher 0x6F52FB4E (one dispatcher, README clash list) | 5 B | 1 |
| 8 | menu rows (items 77, 78, 80, group array, states, elements, value records) | | **not in v1** | 4-6 KB budget 0x6F33F000-0x6F33FFFF (4,096 B) | 3 |

Stub rules: ABI as stage 0 (`add -12,sp` before calling C); preserve d3, a3 and (0,sp); the stub touches no plane. The relative jump targets are assembled and the PC-relative relocations patched by the builder (as `E-P1 Fn film looks/option-c-rc5/build.py`). The new value of row 1-4 is `dc` (jmp rel32, 5 B) plus `cb` (nop) (I: opcode bytes taken from the v25 hook `dc 99 ce df ff`, 0x6F3B7A67; nop is `cb` in AM33, confirm in the builder).

## 5. Builder, unit tests, mutation, CRAP

1. `research_notes/E-P1 extra buttons/build_btn.py` (new; reuses `tools/make.py` apply/verify and the relocation fixer), spec JSON written to `builds/e-p1-v26-btn.json` by the coordinator. Asserts: every stock byte (rows 1-4), the claimed range 0xFF in stock and in the base build, no overlap with other specs' ranges (section 2.4), rel32 resolves into the claimed run, `make.apply` + `make.verify` pass.
2. pytest `test_btn.py`: op list = base + rows 1-7 exactly; thunk bytes replay the displaced instruction byte for byte; parser table-driven (valid, unknown key, unknown name, duplicate, empty, comment, CRLF, 3 lines, 4 lines); name to value table equals the stock list in 2.2.
3. Simulator (`mn10300-elf-run`, stage 0 harness): `btn_apply` against fakes for getter 0x6F34CA1E and setter 0x6F39524F: setter called exactly once per changed key, never for another item, never when the file is bad; `abtn`: code != 0 returns d0 unchanged; code 0 with a non-shared value does nothing; shared value calls `fn_act` once.
4. Mutation: AST mutator on `build_btn.py` (as the ar5 builders), text mutator on the C and stub (constants, branch senses, the 3-line cap). Report score and every survivor as a missing test or an equivalent mutant.
5. CRAP, threshold 30: `btn_apply`, parser, `abtn` each complexity <= 8; `coverage.py` branch + `radon` for Python. Report per function.

## 6. Camera test checklist

Probe first, one build at a time, flash from stock or v25.

| # | Do | Pass if |
|---|---|---|
| P1 | Flash `e-p1-v26-cleanp`; press each physical button once (INFO, MENU, playback, delete, record, Fn, 4 arrows, OK, shutter half and full, mode dial, command dial) | the key row shows a code per press; all 15 button codes named |
| P2 | Hold OK at power-on with the card | updater runs |
| B1 | Flash `e-p1-v26-btn`, no `BUTTONS/` folder | BODY 2.6; up, down, right, left, Fn, OK as stock in P, A, S, M, ART, iAUTO |
| B2 | `UP=WB`, `RIGHT=ISO`, `DOWN=DRIVE`, power cycle, press each in live view | the named function opens; the setting survives the power cycle; Custom Reset restores 9 / 2053 / 12 (I) |
| B3 | Bad files: `UP=FOO`, `HOME=WB`, empty, 4 lines, binary | nothing changes, no hang |
| B4 | Step 2: Fn value from #28 assigned to the left arrow (setting 79), press | acts as on Fn |
| B5 | Arrows in menu, playback, Live Control, magnify x7 / x10, half-press, movie, face detect | stock behaviour, no hang (record each context U) |
| B6 | Fn FACE DETECT, MF, PICTURE MODE, OFF; OK, MENU, shutter, playback, delete | exactly as v25 |
| B7 | `docs/camera-checklist.md` rows 1-13; photos with `tools/photo_check.py` | 0 errors |

## 7. Regression list

Fn press and release for every stock value; left arrow with its 6 values; arrows in Live Control and menus (they use other state tables, V); photo decode; power cycle; OK-held updater; IBIS and film-look hooks of v25; GATE users (#50, #66, #71) unchanged.

## 8. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| Release hook fires outside live view | wrong action in menus | U (B5); gate with the top-table check of GATE |
| Setting write confuses the stock UI (stored value not in the list) | none for stock values (all 8 are in table 0x6F3E94B0) | I |
| Writes 77/78/80 persist | owner sees changed arrows after removing the file | I; documented, Custom Reset |
| Hook in the key path used by the updater | updater fails | I; rows 1-4 are segment A code behind the OK-hold decision (V, #51 rollback) |

Rollback: power off, flash the previous file; hold OK at power-on with the card for the updater. Every changed byte is segment A (restored from flash at reset, V stage 0 README) or an unreferenced 0xFF run.

## 9. Decide before build

| ID | Decision | Options |
|---|---|---|
| D1 | Scope of v1 | step 1 only (recommended), 1 + 2, or 1 + 2 + 3 |
| D2 | Menu rows for up, down, right | no (card file), or yes (L effort, new state table) |
| D3 | Source of the assignment | card file (recommended, no new persistent setting), baked default, or both |
| D4 | #28 dependency | step 2 reuses #28's `FNTAB`, `fn_gate` and value list. #28's `fn_dispatch(ctx)` reads setting 71 only: it needs a second entry `fn_dispatch_key(ctx, setting)` (same loop, `fw_get(setting)`). The arrow release handlers have the same prologue as the Fn release handler (`movm [d2],(sp)`, `add -4,sp`), so ctx is probably at `(12,sp)` as in R, but the arrow records are 16 B `{event, 1, handler, 0}` and the caller convention is **U**. Without #28 drop step 2 |
| D5 | Extra keys | which of INFO, MENU, record, others, after the probe; each needs its own stock-action preservation test |
| D6 | Code 0x112 (setting 74, dormant row 720) | leave alone (recommended) or expose; its physical button is U |
| D7 | Is a RAM state word needed | none planned; if yes use 0xAF33FFC0-0xAF33FFFF only (0xAF33E7C0 is #32's) |
| D8 | Shared hook 0x6F1C201F | one stub with #51 (CLEAN key), #32 (`lp_key`, section 4 row 1) and #31; #29 step 4 adds one filter link; one dispatcher with the README's wait-hook clash |
| D9 | #32 excludes arrows (hold-off flag, V in #32 D7) | step 4 must not assume arrow events can be filtered at 0x6F1C201F |

## 10. Dependencies and effort

- #28 shared Fn builder (`FNTAB`, `fn_gate`, value list), #32 and #51 key hook (shared stub), #67 card-file loader pattern, #66/#71 GATE'.
- Effort: probe S, step 1 S, step 2 M after #28, step 3 L, step 4 M. Overall **M** (L with menu rows).
