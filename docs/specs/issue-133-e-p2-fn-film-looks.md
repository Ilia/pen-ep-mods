# #133 [E-P2][2.7] Fn opens the film looks (PICTURE MODE on Fn, + IMAGE ASPECT on Fn for #134): spec (research, 2026-12-24)

Labels: **V** verified, **I** inferred (reason), **U** unknown (what settles it). E-P2 (E070) fw 1.3, block 0 base 0x6F181420.
Every E-P2 fact below is asserted by `research_notes/E-P2 port/fn_facts.py` (11 facts, all hold: `python3 -I fn_facts.py`), branch board/127.

## 1. E-P1 reference

| | |
|---|---|
| Feature | E-P1 #18 (2.5, v25 rc5/rc6, camera-passed): Fn FUNCTION > PICTURE MODE; a Fn press in P/A/S/M opens a one-row Live Control with the PICTURE MODE strip (stock modes + film looks); E-P1 #66 (2.7, `e-p1-v27-fnar`, step trial): Fn FUNCTION > IMAGE ASPECT steps the aspect through the native stepper |
| E-P1 2.7 ops | `e-p1-v27-overlays14`: 140-148 (Fn assignment op-52 list, name list B, element 594, 4645/4648 counts, slot 594, op-52 entry 22, value record 71), 151 (R / H / SK at 0x6F1B4900, 148 B), 152 (one-row Live Control + PICTURE MODE column cell 4003, strip 593 and lists, 1,128 B at 0x6F332600), 153 (sub-op 103 table pointer), 154-156 (hooks: Fn release return 0x6F3B7A67, class-5 pre-draw call 0x6F3B8604, OK handler 0x6F3C6DC7), 157-170 (4645/4648 list pointers, slots 593 / 4003, picker elements 595 / 596 and lists A / C, slots 595 / 596, element 711 icon, text 350), 482-497 (#66: GATE' + BODY 409 B at 0x6F332B00, row-key function 0x6F333000, key fn pointer, element 712 icon, Fn value list 12 entries, list size, picker elements 600 / 601 with lists A / B, their slots and counts) |
| Specs / research | `docs/specs/issue-66-aspect-fn.md` (rows 36-39: the GATE/BODY one-row mechanism), `research_notes/E-P1 Fn film looks/option-c.md`, `option-c/build.py` (the data recipe), `research_notes/E-P1 Fn aspect/fnar.S` |

## 2. What is different on the E-P2 (V, fn_facts.py)

1. **The E-P2 Live Control already has a PICTURE MODE row.** The E-P1 descriptor 39 (0x6F477C54, 13 states, items
   35, 12, 2053, 429, 396, ...) has two E-P2 counterparts: descriptor **41** at **0x6F4A6334** {13, template 0x6F4A5730, states 0x6F4A5418,
   p3 0x6F4A5764} with items **175**, 12, 2053, 431, 398, 14, 24, 9, 2, 36, 364, 123 (PICTURE MODE first) and descriptor **42** at
   **0x6F4A634C** {13, 0x6F4A5AB4, 0x6F4A579C, 0x6F4A5AE8} with item 35 first (the E-P1 list). The E-P2 stock PICTURE MODE cells exist:
   column cell **4791** (kind 207, 7 {code, icon} pairs: 7, 0, 1, 2, 5, 3, 6), strip **4792** -> 2770 (kinds 189 / 191, list 0x6F45791C
   {51,22} + 7 pairs) and 2983 (kind 185 value texts, list 0x6F476410); the item -> column table **0x6F48F6DA** (read at 0x6F395074) already
   maps 175 -> 4791; the 4779 / 4782 lists (E-P1 4645 / 4648) already hold 175.
   So the E-P1 ops that **build** a PICTURE MODE cell, strip, column table entry and 4645 / 4648 entries (152's cell / strip / lists, 153,
   157-160, 143 / 144) have **no E-P2 op**: the stock E-P2 objects are used. What the E-P2 lacks is the six film looks (codes 8-13) in the
   three PICTURE MODE lists.
2. Ids: Fn values PICTURE MODE **175** (E-P1 174), IMAGE ASPECT **398** (396); neither has a function code in the E-P2 value -> function
   table 0x6F413594 (an absent value = code 0 = no function, as on the E-P1). Remembered LC items 387 / 391 / 430 -> **389 / 393 / 432**;
   gates 65 / 168 -> **65 / 169**. Fn assignment = setting 71 (same), value record **0x6F4D4E40** (values 364, 163, 122, 2123, 130, 33, 2097,
   179, 420, 2000), op-52 entry **0x6F48E7D8** {71, list 0x6F48D1FC, 16, key fn 0x6F38B1FC}; key 35 -> element **713** (E-P1 711), key **151**
   -> element **714** (E-P1 150 -> 712; 151 is not a selectable E-P2 value). Picker element **1536** (E-P1 1539): lists A / B / C at
   0x6F4546F8 (10), 0x6F454720 (15), 0x6F45475C (15). Dormant elements: 595-598, 602, 603 (E-P1 593-596, 600, 601; value elements of rows
   267 / 268, raw u16 hits in the E-P2 data area 5, 5, 29, 3, 5, 7: the E-P1 slots had 2-10, **I**, camera step). Text 350 -> **360**
   (GUI 418), same 20-character record.
3. Code and cells (V unless marked): Fn release return **0x6F3E0CC5** (`82 aa00 c832` = `mov d0,d2; cmp 0,d2; beq 0x6F3E0CFA`, as E-P1),
   code path 0x6F3E0CCA, stock tail 0x6F3E0CFA; OK handler **0x6F3F044D** (`cfe0 f8fef0` = `movm [d2,d3,a2],(sp); add -16,sp`), after the
   replay 0x6F3F0452; class-5 pre-draw call **0x6F3E186C** (`call 0x6F3F2D91,[d2,a2],16`); raw getter 0x6F373A3A, display getter
   0x6F3BCFF0, grey check 0x6F3851BE, shooting table getter 0x6F3E35E1, setter 0x6F3BDC1D, stepper 0x6F3BCEBC (frame 92 on both);
   0x6F32E35D -> **0x6F3383D5** (I: pair + callers, an inner call frame differs; the call form `[d2],8` is checked by `reloc`).
   Cells: depth 0x6038F5B4, ctx singleton 0x60457CC4, current item 0x60458696, default shooting table 0x6F4E2360 (V); top table
   0x6F4E2278 (I, one reference).

## 3. E-P2 design

Same feature and flow as the E-P1 (R on the Fn release, H on the OK handler, GATE / BODY, step for aspect), with the E-P2 data:

| Piece | E-P2 |
|---|---|
| Fn assignment value list (E-P1 op 486) | 12 u16: E-P2 stock nine + **175, 398**, 2000 (24 B, new) -> value record 71 values pointer (0x6F4D4E44) and size 0x18 (0x6F4D4E4C) |
| op-52 list of 71 (E-P1 140) | E-P2 stock 16 records + {1, 0, 175, **368**, 0} (E-P1 {1, 0, 174, 366, 0}; element 366 -> 368 is the PICTURE MODE value icon element, item 174 / 175, GUI 966 / 1456: V aligned, same kind) -> new list (204 B), pointer 0x6F48E7DC, count 17 at 0x6F48E7E0 |
| Row-key function (483) + pointer (484) | `mov 71; call 0x6F373A3A; cmp 175 -> 35; cmp 398 -> 151; else 65535` -> op-52 entry +12 (0x6F48E7E4) |
| Row icons (169, 485) | element 713 GUI 749 -> image(1348) = **1247** (ART 1 icon); element 714 GUI 749 -> image(1389) = **1286** (4:3 icon) |
| Picker (142, 145, 161-171, 488-497) | new element data (E-P1 bytes, GUI fields mapped) in the dormant slots: **598** icon (ART 1 icon 1247; E-P1 596), **597** help text (GUI 418 = text 360; E-P1 595), **596** name (GUI 438 = PICTURE MODE; E-P1 594), **602** aspect icon (1286; E-P1 600), **603** aspect name (GUI 466 = IMAGE ASPECT; E-P1 601). Lists (copies): A = E-P2 stock 10 + {175, 598} + {398, 602}; B = stock 15 + {175, 596} + {398, 603}; C = stock 15 + {175, 597}; counts 12 / 17 / 16 and pointers in element 1536's three list records (fields 6 and 10-11 of records 1-3) |
| Help text (170) | text 360 rewritten in place (same length as the E-P1's 20 characters) |
| One-row Live Control (part of 152) | built from **descriptor 41** with the option-C recipe: items {0, 175}, flags {1}, group {0x851, items, 1, flags}, template = copy of 0x6F4A5730 with +0 -> group, +40 -> state map {0x10000, 0x10100}, state 0 = desc 41 state 0 with row 1 (open handler 0x6F40D301 kept), state 1 = desc 41 state 2 with up / down {0xFFFF, 0} and left / right self (0x200001) through 0x6F40D461 / 0x6F40D3EC, p3 {0x851, 0, 175, 1, 2000, 0} |
| Film looks in the stock PICTURE MODE lists (new on the E-P2) | copies of the three lists with six pairs appended: column cell 4791 {8..13, 1247..1252} (count 7 -> 13), strip 2770 {51,22} + 13 pairs (both records' count 8 -> 14), value texts 2983 {51,0} + 13 pairs {8..13, GUI of texts 59-64}; the four list pointers / counts repointed |
| R / H / SK (151) | relocated by `reloc` (every address through the registry, call forms checked); the flag byte 0xAF1B4AA0 and the stub at 0x6F1B4900 keep their pocket-A addresses |
| GATE' / BODY (482) | relocated, with `Fix`es for the immediates the registry cannot see: `mov 168` -> 169, `mov 387 / 391 / 430` -> 389 / 393 / 432 (six places), `mov 174,d1` -> 175 (three), `cmp 174` -> 175 (two), `cmp 396` -> 398; the descriptor words swapped are those of **both** descriptors 41 and 42 (count 13 -> 2, template, states, p3 -> the one-row data; restored with the stock constants afterwards) because which one the stock OK handler opens in P/A/S/M is **U** (41 is expected: PICTURE MODE is a P/A/S/M item); swapping both is safe since both are restored on the single straight path after `calls 0x6F3F044D` |
| Hooks | 0x6F3E0CC5 (5 B) -> `jmp R`; 0x6F3F044D (5 B) -> `jmp H` (H replays `movm [d2,d3,a2],(sp); add -16,sp`); 0x6F3E186D rel32 -> SK (SK replays `call 0x6F3F2D91,[d2,a2],16`) |

Placement (E-P2, 0xFF in stock, inside `ALLOWED2` 0x6F343000-0x6F343FFF): Fn data 0x6F343000-0x6F3431FF (value list, op-52 list,
picker lists and elements), one-row LC + film-look list copies 0x6F343200-0x6F3438FF, GATE' / BODY 0x6F343900-0x6F343AFF, key function
0x6F343B00-0x6F343B3F; R / H / SK stay at 0x6F1B4900-0x6F1B4993 (pocket A identical). Conflicts: the Fn release hook 0x6F3E0CC5 is also
#50's re-target point on the E-P1 (Fn value for clean view, not in E-P1 2.7) - the live-view agent must not hook it again (shared hook,
falls through to R as on the E-P1). Fn values 175 / 398 are taken on the E-P2.

## 4. Build recipe

Builder to write: `research_notes/E-P2 port/area_fn.py` (the rules above; the porter core supplies `reloc`, `Fix`, `element`, `image`,
`text`, `elem_ptr`, placement, checks). Inputs: the E-P1 2.7 ops listed in 1, the E-P2 facts of `fn_facts.py` (asserted at import). Ops with
no E-P2 counterpart (143, 144 superseded by 486 / 495 already on the E-P1; 152's cell / strip / lists; 153; 157-160) are `drop()`s with the
reason of section 2.1. Then:
```sh
python3 -I "research_notes/E-P2 port/port_ep2.py" --areas area_base,area_film,area_filmhook,area_fn --name e-p2-v27-fn --out builds/e-p2-v27-fn.json   # area_film contains area_vig: do not name it
python3 -I tools/make.py builds/e-p2-v27-fn.json
```
The porter refuses: a call whose register list / frame no E-P2 caller of its target uses, an un-applied or mismatched `Fix`, new bytes
outside the allowed ranges or over non-0xFF stock, a stock reference into new bytes, a value list that is not the E-P2 stock prefix.

## 5. Emulator checks (#174 must add) and camera test

- Fn release: enter the hook 0x6F3E0CC5 with d0 = 0 (code 0), Fn = 175, P mode, depth 0, ctx = 0x60457CC4, table 0x6F4E2360 -> R posts OK
  (0x02000004) and sets the flag; Fn = 398 -> the stepper 0x6F3BCEBC is called once with 398 and R ends through 0x6F3E0CFA; Fn = 364 / 0 ->
  the stock tail; greyed (0x6F3851BE returns non-zero) -> stock tail.
- OK handler: enter 0x6F3F044D with the flag set -> H -> BODY writes 175 into 389 / 393 / 432, descriptor 41 and 42 words = the one-row data
  during the call, stock words and settings after it; d2/d3/a2/a3/sp preserved.
- Menu: the Fn FUNCTION list shows 12 values; the row icon for 175 is image 1247, for 398 image 1286.
- The one-row data: state 0 open -> row 1; up / down stay; left / right call 0x6F40D461 / 0x6F40D3EC (the E-P1 `test_nav.py` checks,
  re-run on the E-P2 data).

| # | Camera (owner's E-P2) | Pass |
|---|---|---|
| C-N1 | Custom Menu B > Fn FUNCTION | 12 entries; PICTURE MODE (ART 1 icon, help "Fn opens PICTURE MODE: pick mode or film look") and IMAGE ASPECT before OFF |
| C-N2 | Fn = PICTURE MODE, P mode, press Fn | the one-row PICTURE MODE strip opens; left / right walk the 7 stock modes and the six looks with icons; OK / half-press / MENU leave; the chosen mode is used |
| C-N3 | Then OK (stock Live Control) | the stock 13-row Live Control, unchanged; PICTURE MODE row also lists the looks |
| C-N4 | Fn = IMAGE ASPECT, P, press Fn repeatedly | 4:3, 16:9, 3:2, 6:6, 5:4, 2:1, 21:9, XPN, wrap (as #66) |
| C-N5 | iAUTO, ART, SCN, movie, menus, playback, magnify | Fn does nothing, no hang |
| C-N6 | Fn = other stock values | stock |
Open camera-only: which descriptor the OK handler opens in P/A/S/M (both swapped, so either works; the emulator check records which), the
12-entry Fn list layout (also U on the E-P1), dormant ids 595-598 / 602 / 603.

## 6. Tests

`fn_facts.py` (11 facts) runs in `test_port_ep2.py` (56 tests pass). The builder `area_fn.py` must ship with the same kind of tests:
the op list vs E-P1 2.7 (every Fn op ported or dropped with a reason), pinned image sha256, decoded GATE' with no 174 / 396 / 387 / 391 /
430 / 168 left, BODY's straight path after `calls 0x6F3F044D`, the one-row data asserted against desc 41. CRAP of `fn_facts.py`: every
function under 10. Mutation testing not run: owner decision (2026-12-23); needed before the build is called final, because GATE' carries
hand `Fix`es whose omission a byte pin alone would not reveal if the pin were taken from a wrong build: the owner decides (the decoded
GATE' test above covers the specific risk).

## 7. Decisions

| # | Decision | Default |
|---|---|---|
| D1 | One-row PICTURE MODE Live Control (E-P1 parity) or open the stock Live Control on its PICTURE MODE row (E-P2 only; no descriptor swap, BODY keeps only the 175 writes) | one-row, parity |
| D2 | Film-look icons in the strip: ART icon alone (E-P2 lists hold {code, icon}) or icon + the ART background 994 as the E-P1 column cell draws | icon alone (no new element records); background is a follow-up |

## 8. As built (2026-12-25, board/ep2-27-a)

`research_notes/E-P2 port/area_fn.py`, part `e-p2-v27-fn` (over the film part) and `e-p2-v27-classic`. Differences from section 3 and 4:

- **Code is assembled, not relocated.** The camera-tested sources `option-c-rc5/asm/rc5a.s`, `rc5b.s` and `E-P1 Fn aspect/fnar.S` are
  assembled twice. With the E-P1 constants they give the E-P1 2.7 bytes of ops 151 (148 B), 482 (409 B) and 483 (42 B) exactly (V, checked
  on every run by `check_e1`); with the E-P2 constants they give the E-P2 code. The text changes are counted substitutions (ids 174 -> 175,
  396 -> 398, 150 -> 151, 168 -> 169, 387 / 391 / 430 -> 389 / 393 / 432; cells ctx 0x60457CC4, top table 0x6F4E2278, default table
  0x6F4E2360, current item 0x60458696) and BODY's eight descriptor stores doubled for descriptor 42 (V, decoded test).
- **GATE starts with the engine-depth guard** `mov (0x6038F5B4),d0 / cmp 0,d0 / bne no` (E-P1 0x6018DD3C): the shipped E-P1 GATE has it
  (option-c-flash.md, Opus check) though rc5b.s does not; the E-P1 byte comparison proves the inserted text is the shipped code.
- **The one-row screen opens in the lab (V, E070 emulator):** Fn = PICTURE MODE runs R, GATE (all tests pass: depth 0, top table, Fn 175,
  settings 65 / 169 = 0, not greyed, default table) and posts OK through 0x6F3383D5; H runs BODY, and while the stock OK body runs both
  descriptors 41 / 42 hold 2 states; layout 8; OK then leaves (layout 5); a plain OK opens the stock 13 states. The gate's key row now judges
  this (the OK post does not pass the key decoder 0x6F1C2CA7, so the row's first form could not see it). Fn = IMAGE ASPECT steps 4:3 ->
  code 3 -> code 2 (the 8-value list order). Probe: `research_notes/E-P2 emulator/fn_gate.mjs`.
- **Which descriptor the OK handler opens stays unknown**; both are swapped, so either works.
- The six film looks are appended to the stock Live Control PICTURE MODE lists (column cell 4791 7 -> 13, strip 2770 8 -> 14 in both
  records, value texts 2983 8 -> 14), as ops with no E-P1 counterpart (`ep2_only`). Their texts are the records #131 relabels, so the
  Fn part is built over the film part.
- Dropped E-P1 ops (9): 141, 163 (dead on the E-P1 too), 143, 144, 153, 157-160 (the E-P2 has the stock objects).
- Placement: section 3's sub-ranges, with the picker elements running to 0x6F34329F (README claim row of 2026-12-25); the flag byte
  0xAF1B4AA0 is now claimed.
- Tests: `test_area_fn.py` 8 pass; the gate's key-row unit cases in `emulator/ep2/live.test.mjs` pass. CRAP (threshold 30): highest
  `ports` 25.4 (complexity 25, 91 % covered: split it before adding a branch), then `one_row` 8.0, `picker_element` 8.0; none over 30.
  Mutation testing not run (owner decision); section 6's risk (a missed hand change in GATE') is covered by the E-P1 byte proof and the
  decoded test that no E-P1 id is left.
- Not checked by the emulator (camera steps): what the screen shows (icons, names, help text 360), the 12-entry Fn list layout, the
  dormant element slots 596-598 / 602 / 603 (I), left / right in the one-row strip, half-press / MENU leaving it.

## Builds: reproduce and rebuild

**2026-12-26:** The Picture Mode strip now uses the frame and arrows for a scrolling list (`8f60252`).
The Fn part (164 operations) has SHA-256 `946ff21c0d98225ee791cf5b45daf9eba541652ae7c12376b68acc66ba1b4d6f`;
the classic half (411 operations) has SHA-256 `b849793d07e462bab7a8d53d61e6e25466c9e11a80e4b6d0aad77e79d4568247`.
Both were rebuilt and verified against stock, not pinned or flashed separately. Regenerate both strip
corrections together with `sh "research_notes/E-P2 port/make_parts.sh" builds aspect fn classic`.
The owner confirmed Fn on the first candidate. The [pinned beta](issue-136-e-p2-sdk-port.md#builds-reproduce-and-rebuild) passed the Picture Mode strip
check in P in the emulator. The camera report about the stray squares concerns Image Aspect only.

The builds and results below predate the correction. Their specs are at `f1facbc`.

| Build | Build spec | sha256 | Pinned | State |
|---|---|---|---|---|
| `e-p2-v27-fn` | `builds/e-p2-v27-fn.json` (166 ops) | `7afabbbbead478e4dea61ca63162753d488ea78946fdc6f91e6136661cbdcfb6` | not pinned | built; E070 gate 164 / 164, vignette run 26 / 26 (2026-12-25); not on a camera |
| `e-p2-v27-classic` | `builds/e-p2-v27-classic.json` (413 ops) | `405080e2f09453887ccc57aa1125c542a02af9004edcad8ebc6e47886d84609c` | not pinned | built; E070 gate 164 / 164, vignette run 26 / 26, Japanese KNOWN line (2026-12-25); not on a camera |

`e-p2-v27-classic` is this issue's part merged with the other five classic parts (#128 #131 #132 #133 #134 #135) by `tools/merge_specs.py`
(0 conflicts); it is the input of the final E-P2 2.7 combine with the SDK half. Neither build is staged for a card.

1. Firmware from the build spec: `python3 -I tools/fetch.py e-p2` then `python3 -I tools/make.py builds/e-p2-v27-fn.json` (unpinned, so
   `make.py` runs the E070 gate: `check_pen.mjs`, `check_e070.mjs`, `check_e070_live.mjs`, and `artvig-run.mjs` for specs with the vignette;
   through `.pen-heavy-tools/heavy.sh`). Output `build/e-p2-v27-fn/card/DCOLYMP/E0709999.BIN`.
2. The build spec from its sources: `sh "research_notes/E-P2 port/make_parts.sh" builds fn classic` (through `calm.sh`), run and checked on
   2026-12-25: it regenerates both specs byte for byte. The builder is `research_notes/E-P2 port/port_ep2.py` with the areas in `make_parts.sh` (needs the #127 s0 links: `firmware/*.BIN`, `build/toolchain`, `build/OLY_E_0{68,70}_*`, `build/xmap-e068-e070.i32`; checks every E-P2 site's stock bytes, new bytes only over 0xFF inside the allowed ranges, no stock reference into them, `make.apply` + `make.verify`).
