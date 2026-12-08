# E-P1 ART dial: PEAKING / PEAKING LVL / ZEBRA in the Custom Menu (#123, `e-p1-v26-artmenu2`)

2026-12-08, static research on E068 fw 1.4 stock, built on v25. Not camera-tested, not pinned. Label: V = verified in the stock bytes or by running the real stock code in
the simulator, I = inferred from code, U = unknown until the camera confirms.

## Why `e-p1-v26-artmenu` (rc3) did nothing

- V. Its only byte, block-0 0x22BA3C-D `ca26` -> `ca20`, sits in the chooser 0x6F3BCE3C. The chooser has three callers (0x6F3BCA7F, 0x6F3BCB82, 0x6F3BCBD1), all for the
  enabled/greyed state of the Custom group header (item 2107) in the top-level MENU tab bar. It never selects the screen that opens when the tab is entered.
- V. The screen is chosen when OK/right is pressed on a Custom Menu row: the tab handler 0x6F3BC9A7 calls the push 0x6F3E1A6D(item 2107, mask 8) (call at 0x6F3BC9FD, the only
  push call with `mov 8,d1`), which asks the variant function 0x6F3E1F60. For mask 8 the variant is: setting 168 == 1 (SCN/ART group) -> (408 == 0 ? 1 : 2), else (setting 35 in
  78..83 ? 2 : 0). The context table 0x6F4BDF30 (24 B entries) maps variant 0/1/2 (entries 26/27/28, item 2107, the same handler 0x6F3E3B52) to screen 5/6/7 of the screen
  descriptors at 0x6F4778AC + 24*s. Screen 5 = the P/A/S/M Custom Menu, 6 = the reduced SCN menu, 7 = screen 5 without BULB FOCUSING (267) and BRACKETING (2215).
- V. With the dial on ART the settings are 168 = 1, 408 = 1 (setting 35 = 69..74), so stock gives variant 2 = screen 7. Screen 7 is a copy of screen 5's group list and the
  sa-both2 rows (PEAKING 264, PEAKING LVL 399, ZEBRA 30, appended to group A of screen 5) are not in it. Settings 37, 409, 410 do not enter the choice.
- V. Second blocker: even in screen 5 the three rows would be greyed. Each row's grey rule is a record in the table 0x6F3E7DAC (12 B: u32 item, u32 list pointer, u8 count)
  whose list of predicate ids (table 0x6F3E7780) is walked by 0x6F35D71F; the first true predicate greys the row and blocks the setting. All three lists contain predicate 8
  (0x6F35DB4E: 168 == 1 and 408 == 1 = ART).
- The other two callers of the variant function (0x6F3E38B4 from 0x6F3B8B48 and 0x6F3E3B91 from 0x6F3B8D10/0x6F3B8D62) pass masks 16 and 2 (items 2129, 412), so the change does not reach them (V).

## Fix

| Where | Stock | New | What |
|---|---|---|---|
| block 0 0x250B9B (0x6F3E1FBB) | `ca25` (`bra 0x6F3E1FE0`: mov 2,d0) | `ca20` (`bra 0x6F3E1FDB`: clr d0; cmp 83,d1; bne) | ART (168 == 1, 408 == 1) returns variant 0 = screen 5. d1 = 408 = 1, so the `cmp 83,d1` falls to the return with d0 = 0 |
| 0x2571B8 (0x6F3E85D8, ZEBRA 30 record, pointer + count) | `fe7b3e6f06` (list 0x6F3E7BFE [3,4,8,9,10,11]) | `c004336f05` (0x6F3304C0 [3,4,9,10,11]) | drops predicate 8 |
| 0x256F48 (0x6F3E8368, PEAKING 264) | `007b3e6f05` ([4,8,9,10,11]) | `c104336f04` (0x6F3304C1 [4,9,10,11]) | drops predicate 8 (shares the tail of ZEBRA's list) |
| 0x257164 (0x6F3E8584, PEAKING LVL 399) | `dc7b3e6f05` ([4,8,9,10,11]) | `c104336f04` | drops predicate 8 |
| 0x19F0A0 (0x6F3304C0, 5 B) | `ffffffffff` | `0304090a0b` | the new list, free space claimed in docs/specs/README.md |
| 0x205E0 | v25's digit op | fl08's (2.6 digit) | identical to the other 2.6 parts |

No new code, no RAM, no element, text or Fn value. The artmenu chooser byte is not needed and is not included (it only changed the group header's enabled state).

Behaviour per dial position (the simulator runs the real 0x6F3E1F60 and 0x6F35D71F of the built image, only the settings getter 0x6F34CA1E is faked; `test_artmenu2.py`):

| Dial | Screen | PEAKING / LVL / ZEBRA | BULB FOCUSING (267) | BRACKETING (2215) |
|---|---|---|---|---|
| ART (stock: screen 7) | 5 | enabled (stock: greyed, absent from screen 7) | row appears, greyed (predicate 8) | row appears, greyed (predicate 19) |
| P/A/S/M | 5 | enabled | enabled | enabled |
| SCN | 6 | unchanged (stock) | unchanged | unchanged |
| movie ART | 7 | unchanged (greyed by predicate 9; rows absent) | unchanged | unchanged |
| iAUTO | 5 | unchanged | unchanged | unchanged |

So the visible cost in ART is two extra greyed rows (BULB FOCUSING, BRACKETING), as in the P menu when they are unavailable. Alone on v25 only PEAKING exists (PEAKING LVL and ZEBRA are
sa-both2's rows): PEAKING shows in group A of screen 5 and is settable in ART. Merged with sa-both2 all three are there. fl08 + sa-both2 + ar6bx + artmenu2 merge with 0 conflicts
(`tools/merge_specs.py`, also with fdmf2; checked in `test_artmenu2.py`, the merged spec is not committed).

## Does the live-view peaking / zebra body run in ART? (static)

- I. The hook 0x6F52FB4E (trampoline 0x6F1B1F20, shared body 0x6F1B5F00) lives in the mov task wait loop and has no mode test of its own. Its gates are MF (0x601F79A5),
  live view (0x601F79AD), the time-out word 0x6025D328 == 60, the face plane 0x60266769 and 0x6F5220CB, and display index 0 (0x6F5342AD). None reads settings 168, 408, 35 or 37.
- I. The settings come from the prm tags 0x9A21 (PEAKING), 0x30C1 (399, per-mode bank) and 0x81F1 (ZEBRA); ART live view runs the same task with the art slow-filter throttle.
- U, to confirm on the camera: (1) the ART live-view frame rate and the art-task post-processing do not overwrite the overlay or starve the hook; (2) the per-mode bank of 0x30C1
  holds a valid value for the ART mode (the row could read an unset bank); (3) PEAKING / ZEBRA overlay with FACE DETECT off in ART 1-6; (4) the setting written from the ART menu is
  the one the hook reads; (5) the cursor and dial still move on the new rows.

## Camera test plan

1. Dial on ART (each of ART 1-6): MENU > Custom Menu opens the full list with PEAKING, PEAKING LVL, ZEBRA (rows present and settable; BULB FOCUSING and BRACKETING greyed).
2. Switch each on with FACE DETECT off: peaking and zebra show in ART live view in ART 1-6; off again removes them. Check the frame rate and that the art filter preview is still right.
3. SCN, movie ART, iAUTO, P/A/S/M: the Custom Menu is what stock / rc3 shows (SCN reduced, movie ART without the rows, P with the rows).
4. The dial moves the cursor on the new rows (`cursor on the new rows, turn the dial`); hold-OK updater still starts; FIRMWARE shows BODY 2.6.

## Files

- `build_artmenu2.py` writes `builds/e-p1-v26-artmenu2.json` (198 ops: v25's 193 plus 5; `python3 -I build_artmenu2.py`).
- `test_artmenu2.py`, `simlib.py`, `harness.S`: `uv run --no-project --python cpython-3.12-macos-aarch64-none --with pytest python -m pytest test_artmenu2.py -q` (about 60 s, needs `build/toolchain/bin`).

## Test results (2026-12-08)

- 20 tests pass (about 95 s). The simulator tests run the real stock variant function 0x6F3E1F60 and condition engine 0x6F35D71F of the built block 0 in `mn10300-elf-run` with only
  the settings getter 0x6F34CA1E replaced, for v25, artmenu2 and the merged build, over the five dial positions and seven items (a control run confirms stock and rc3's artmenu still pick screen 7).
- Mutation (AST mutator, comparison/boolean/not/int/arithmetic/string/statement-delete): `build_artmenu2.py` 203 of 205 killed, the 2 survivors are edits to docstrings (equivalent). `simlib.py`
  86 of 94 killed; survivors: docstring (1), `timeout` 300 +/- 1 (2, never reached) and four option strings of `mn10300-elf-run` with `XX` appended to a number (the simulator reads the numeric prefix; equivalent),
  plus the `FAKE` and `GETTER` constants, which are killed only by the pinning assertions in `test_the_faked_function_is_the_stock_settings_getter` (FAKE is an arbitrary address, so those are behaviourally equivalent).
  An earlier run found a dead constant (`REC_BASE`, removed), a default output path, `layout()` sharing, and the digit-op assertion not covered; each got a test.
- CRAP (cyclomatic complexity from the AST, branch coverage from coverage.py): `build_artmenu2.py` 97% (the missing line is `main(...)` under `__main__`, run in a subprocess by `test_command_line_writes_the_named_file`), worst function `ops` complexity 6, CRAP 6.0;
  `simlib.py` 100%, `run_sim` and `rows` CRAP 3.0. Nothing near the threshold of 30.
