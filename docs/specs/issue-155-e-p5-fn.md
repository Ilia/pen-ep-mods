# E-P5 2.7: Fn opens Picture Mode

The target is a direct, single-row Picture Mode selector in P/A/S/M.
Retain every existing assignment and keep the Movie button independent.
Verify the displayed choice, the selection that reaches the capture and
the return to shooting. A change in saved Picture Mode alone would miss
the blank Fn screen seen on the E-PL8.

## Stock 1.8 assignment data

The following addresses are for E108 MAIN at `0x7E101020`. The lookup
at `0x7E355F0C` indexes the four-byte tag table at `0x7E4BDBA8`.
Neither Picture Mode (111) nor Image Aspect (271) occurs in the three
stock assignment lists or in their first-match input columns.

| Setting | Tag | Value descriptor | Values | Rule record | Rules | Picker index |
|---|---|---|---:|---|---:|---:|
| 47 | `8612` | `7E5488D0` | 20 | `7E521BA0` | 83 | 0 |
| 49 | `8632` | `7E5488F8` | 26 | `7E521BC8` | 83 | 1 |
| 48 | `8622` | `7E5488E4` | 26 | `7E521BB4` | 80 | 2 |

The value descriptor has a pointer at +4, byte count at +12 and
element size 2 at +14. Setting 47 has 26 distinct rule maps with
22 input codes; 49 has 26 maps with 28 codes. These include values
outside the picker. Rule output is not always the input.

The picker lookup at `0x7EB13975` walks six 28-byte records from
`0x7EDDE9F4`. Their title IDs 1086, 2063 and 379 match the setting
records at `0x7EDD55AC`, `0x7EDD55E8` and `0x7EDD5624`. For the first
two pickers the three counts are `20,10,20` and `26,16,26`. Two
complete lists use 24-byte entries; the middle list has fewer rows.
The lookup at `0x7EACEE18` uses **two more** arrays of 30 pairs at
`0x7EDADA5C` and `0x7EDADB4C`. Do not assume that extending one list
will also supply a label in the parent row.

## Input and replay checks

Group 7 key records start at `0x7E42347C`; the corresponding GIO
records start at `0x7E4234DC`. Trace both edges through `0x7E1CCF76`
and the assignment read before naming a pin. The firmware's own
event names identify FN as `9057/9058`, FN2 as `901C/901D` and
Movie as `9012/9013`. The event ID precedes its string pointer.

The stock routine replay now covers these four active-low group 7
inputs in addition to the eight ADC keys:

| Bit | Pin | UI_IN press | UI_IN release |
|---:|---|---|---|
| 2 | `31` | `0200120A` | `0201120A` |
| 3 | `32` | `02001209` | `02011209` |
| 4 | `35` | `02000004` | `02010004` |
| 6 | `42` | `0200120B` | `0201120B` |

For each press and release, the guest comparison must emit the
corresponding edge. A held sample must return without another
edge. The test also checks the 12-byte pin records. Twenty damaged
controls change the emitter, ADC limits, key codes, polarity, group
width and pin records.

```sh
build/node/bin/node --test --test-reporter=tap --test-name-pattern='^E108: UI_IN' emulator/check_pen.test.mjs
```

Check independent assignments in both orders, existing choices,
disallowed modes, held shutter, repeated taps and cancellation. Commit
settings once and restart with only flash pages. The final replay must
check the displayed strip, the live state, the next file and normal
MENU and shutter operation. Test a return to native assignments before
stock rollback.

## Assignment probe: BODY 1.M

The stock check for a button assigned to Movie (`0x7E77EAA2`)
reads settings 47 and 49 through `0x7E355DBB`, followed by 48 or
533 depending on the lever. The comparisons against 44 at `0x7E77EB02`
choose UI_IN `0200120A`, `0200000B` and `02001209`, respectively.
`0200000B` is **not** the `0200120B` emitted by GIO `42`. Its record
is at `0x7E423740`, bit 12 of the two-byte group 9. The group 6 ADC
ladder sends just eight bits. This distinction matters for a physical
key replay.

In a running stock guest, a 100 ms low pulse on `31` produced the
`120A` edges and read setting 47 at both `0x7E78822A` and
`0x7E3DCA70` (return addresses). A pulse on `42` produced the `120B`
edges and read **49** at `0x7E3DCA70`, without a `000B` edge or a
call to the synthetic key setter. The three conversion words at
`0xA087CFEC` were zero. Use the sampled `42` route for Magnify in
shooting. The separate Movie check does not establish the shooting
route. Physical switch identity still needs a camera check.

The probe adds choices 111 and 271 to settings 47 and 49. The stock
language directories supply string IDs 203 and 70. The two choices
have text rows (type 4), no private icons. They use the same short
text in the help list. The Movie picker and lever setting stay native.
The two 83-rule lists retain the stock predicates and order. For each
of the 52 distinct maps, the two additional entries follow the
restrictions on assignment 106. When 106 maps to itself, each new
assignment maps to itself. Otherwise it follows the native result,
including forced 2338, 2344 or Off (2000). Using an unknown input
without adding a map would miss the availability check, which searches
the **output** column at `0x7E3DE6E0`.

The 9,900 new table bytes occupy `[0x7E124000,0x7E1266AC)` within
the first reset transfer. They precede the BODY 1.L data at
`0x7E128010`. The probe must demonstrate residency in the running
guest as well as correct table contents. It adds no action code.

The packed replay passed both tests. For each image the guest selected
all 246 rules and the three fallbacks. It checked each input, mapped
result and availability, then looked up the two new labels in the
parent and picker rows. This does not test a press in shooting.
The replay also checks both parent search limits, all three picker
counts, each menu count and the full 32-bit rule-map lengths. An
overlong list can still return the correct last item. Seven such
damaged counts initially passed the label checks; the replay now
rejects all seven.

On 1.M the running firmware accepted both assignment orders through
Button Function. From Live Guide, DOWN ten times selected Picture Mode
and eleven selected Image Aspect. From Magnify the counts were eight
and nine. MENU cancelled the first picker without writing a setting.
The test checked both assignments, Movie and four unrelated settings
after OK, after leaving the menu, and after fast and ordinary starts
from flash alone. Both aliases of the 16 KiB bank matched MAIN at
each check. Both replays passed. This establishes persistence, not
the shooting action.

## Shooting dispatch in stock 1.8

The event table at `0x7EC414B4` associates `01000032`–`01000034`
with 47 and `01000036`–`01000038` with 49. During shooting, both
assignment reads returned through `0x7E9F22EC` and `0x7E9F9C9D`.
The classifier at `0x7E9F2314` sends 271 to the direct selector
at `0x7E9FF816`. Its table at `0x7EC499FC` has an Image Aspect
row with state `5808`, but no row for 111. The availability table
at `0x7EC41DE4` has **both** IDs. Availability alone therefore
does not establish that the selector opens.

There is a further hazard at `0x7E9FF930`: after starting a direct
action for 111 the guest would call `0x7E9F58CD` with value 9.
Check the original selection on entry and cancellation before
accepting a direct Picture Mode implementation.

## Direct selector probe: BODY 1.N

The three stock event tables for states `5100`, `5300` and `5400`
send both presses to `0x7E9F9C90`. `dispatch.S` branches from
`0x7E9F9C9D`, **after** the guest resolves the assignment. It tests
for the two new values on press events `01000032` and `01000036`
only. It calls the native dial getter at `0x7E1CC40D` and checks
the group 1 and 2 shutter samples. Other combinations still call
the classifier, including 271 on a directional key.

The direct selector reads a copy of its 14 native rows, a new
`(111,111,2000,5808)` row and the four-word terminator at
`0x7E126700`. The new row asks the guest to check Picture Mode
itself and uses the Image Aspect input state. The unconditional
branch at `0x7E9FF932` skips the preset write. The probe relies on
the native `EVT_START_DIRECT_SELECT` (`9713`), not the Live Control
event (`9715`). A successful call is not evidence of correct
rendering or cancellation.

An in-memory trial of that row on 1.M reached event 150 for both
111 and 271. With 111, RIGHT showed **16:9**, not a picture mode.
The two screens were identical and Picture Mode stayed at Natural.
Predicate 30 (`0x7E9F3034`) checks `canSettingValue(111,9)` for Colour
Creator. It passed on Natural. The GUI has a separate 20-row lookup
at `0x7EDC5304`. The handler at `0x7EB0325B` reads the direct mode
from `0x607A031C`, selects its setting and stores it at `0x602C06AC`.
Mode 10 maps to Image Aspect. None of the rows maps to 111. The
handler chooses `EVT_DIRECT_ANIMATION` (`A308`) or `EVT_DIRECT`
(`A309`) separately. Check the opening frame before sending RIGHT.

### BODY 1.N result and the GUI row correction

Packed 1.N passed the routine dispatch replay (2 tests; all 25
instruction addresses of `dispatch.S` executed; 122 of 122 guest bit
flips and 41 of 41 test mutations caught). In the running firmware it
reproduced the in-memory failure: Fn on Picture Mode drew a blank
strip, RIGHT showed the aspect row, and Picture Mode stayed Natural.
**1.N is not a usable Fn build.**

Running traces confirmed the inputs `dispatch.S` reads. HALF clears
mask 2 of `0x60523DA0` (released `1A`, held `18`); FULL clears mask 1
of `0x60523D80`. With HALF held, the Fn press never reached
`0x7E9F9C90`. The native dial getter returned 1, 2, 3 and 4 for ADC 4
samples 450, 40, 10 and 85 (indices 8, 1, 0, 2), and 10 for 135.
The initial shooting badge shows P and the dial help panels show A,
S and M at 40, 10 and 85. At 135 the guest logged `2d000f02` twice
and displayed diagnostic codes 8262 and 8263. Returning to 450 did
not clear that screen. This is not a passing restricted-mode replay.

`row.S` (68 bytes at `0x7E126880`, SHA-256 `3f098bca…5ec97c`) replaces
the store at `0x7EB032CD`. Only for GUI mode 10, lookup result 271, an
active press `01000032` or `01000036` and active assignment 111 or
271, it stores the assigned setting and clears the animation flag so
the selector draws at once (`A309`). Patched into 1.N in RAM, Fn drew
the Picture Mode row with **Natural** at the first frame, RIGHT
committed **Muted** (saved and live value 3) and the English lookup
supplied both names. The routine replay ran all 19 instructions across
the stock table rows, eight keys and six assignments: 73 of 73 guest
bit flips and 28 of 31 test mutations caught. Two survivors are
equivalent (a breakpoint one instruction later with d0 unchanged; entry
after a `clr d0` on zeroed registers). The third swaps argument 13 for
2 and its expected event together.

The first two trials wrote the assignment words in RAM:
- MENU during the selector opens Shooting Menu 1 and keeps the change.
  The stock direct selectors also commit each step immediately.
- A prototype that cancels on a second press of the opening key
  (`build/fn-cancel.S`) restored Natural and returned to shooting.
  The **next** Fn press showed "Change Color Saturation" instead of the
  row, without starting the application's direct selector. The same
  happens after MENU, MENU. Both runs later faulted (code 6 at
  `0x7E265A0B`) in a menu state. Stock has a direct Image Aspect
  action but does not offer it on Magnify, so a forced assignment on
  stock is a diagnostic only.

The faulting instruction is `div d2,d0` with a dividend of 240.
`0x7E264DE2` loads the 16-bit divisor from offset 260 of the structure
pointed to by the packet's word at +28. The call at `0x7E264DE7`
passes it in d1. `0x7E265A04` copies it to d2. The guest reaches this
division when bit 1 of `0x60545EB4` is set and the input state is
neither 2 nor 5. Do not skip the division or manufacture its result.

### BODY 1.O: packed direct row

This builds on 1.N with the six-byte branch and 68-byte `row.S`
routine. It retains the native immediate commit and exit handlers.
The experimental second-press undo saves only one setting, so it
cannot reliably restore ART variants or a dependent Drive change.
MENU in the assignment picker is still a cancellation; MENU in direct
selection keeps the choice, as in the E-P3 replay.

All six stock and candidate picker, dispatch and GUI tests passed.
The installed row ran all 19 instructions and rejected 73/73 single-bit
changes. The test now checks the argument actually loaded into d2
against independent expected pairs for 1 and 13. It detected 29/31
test changes. Starting after `clr d0` is equivalent with d0 already
zero. Stopping after `clr d1` leaves both observed registers d0 and
d2 unchanged. The builder detected 18/19 changes. In the isolated
test process, inserting the module directory at index 1 instead of 0
resolves the same local `build_actions` module. Maximum builder CRAP: 6.

**Running selector.** The first packed replay used the English Button
Function menu, exited with three MENU presses, committed the banks on
one boot and discarded RAM. On a fast start with Picture Mode assigned
to Fn and an ordinary start with Picture Mode assigned to Magnify,
both opening strips matched the inspected Natural reference before
RIGHT. The check covers the label, highlight and all tiles from x=92,
y=357 through the lower right corner. It excludes the shooting badge.
RIGHT selected Muted. OK, reopen, LEFT, MENU, MENU left the camera
on Natural. The other key selected 16:9 and then restored 4:3. Neither
route changed Movie or swapped the assignments. Picture Mode then
selected Soft Focus, the native ART 2 name on 1.O. The shutter replay
checked the writer input, JPEG, both ART fields, crop, recording
replies and video recovery before reopening ART 2. The earlier Live
Guide failure did not occur in these two paths.

## Builds: reproduce and rebuild

| Spec | Firmware SHA-256 | State |
|---|---|---|
| `builds/e-p5-v27-picker.json` | `9637ddbd77cba430680b535c2ee1e8d4d5ba4ad8bc9bdf286caed9f31791aab6` (not pinned) | 1.M built; emulator only |
| `builds/e-p5-v27-actions.json` (spec `f439bc08…022a`) | `57c1b94b36361b0ea7c779933cc93981ff2c4ce1e1778be676175329302ae4a5` (not pinned) | 1.N built; wrong row; superseded by 1.O, retained at `2bca6ea` |
| `builds/e-p5-v27-selector.json` (spec `89326ff3…4836`) | `425f040998ded22ee2a7fc38e3d4ab8342758540839ebefdd43bcd3f3170f72d` (not pinned) | 1.O built; emulator only |

The Python builder checks the stock 1.8 MAIN and the reviewed BODY
1.R spec. It needs `build/OLY_E_108_1800_0000_0000/b0.bin` and
`builds/e-p5-v27-residency.json`. The spec contains 250 operations,
SHA-256 `73b5354c2f6671ec4d4f52b2f2b056fcd8eaf297a9c7c90e7fbce548aeb2a05c`.

```sh
python3 -I tools/fetch.py e-p5
python3 -I "research_notes/E-P5 button functions/build_picker.py" builds/e-p5-v27-picker.json
python3 -I "research_notes/E-P5 button functions/test_picker.py"
python3 -I emulator/gen_e108.py
python3 -I tools/make.py builds/e-p5-v27-picker.json
E108_PICKER_IMAGE=build/e-p5-v27-picker/card/DCOLYMP/E1089999.BIN \
  build/node/bin/node --test --test-reporter=tap emulator/e108/fn-picker.test.mjs
E108_PICKER_IMAGE=build/e-p5-v27-picker/card/DCOLYMP/E1089999.BIN \
  build/node/bin/node --test --test-reporter=tap emulator/e108/fn-assign.test.mjs
```

The 1.N builder needs the reviewed 1.M JSON, stock MAIN and
`build/toolchain/bin/mn10300-elf-{as,ld,objcopy}`. It checks the
three hashes (MAIN, picker spec and linked dispatch), original
instructions, disjoint destinations and intact copy sources.

```sh
python3 -I tools/fetch.py e-p5
python3 -I "research_notes/E-P5 button functions/build_actions.py" builds/e-p5-v27-actions.json
python3 -I "research_notes/E-P5 button functions/test_actions.py"
python3 -I tools/make.py builds/e-p5-v27-actions.json
file=build/e-p5-v27-actions/card/DCOLYMP/E1089999.BIN
E108_PICKER_IMAGE="$file" E108_ACTIONS_IMAGE="$file" \
  build/node/bin/node --test --test-concurrency=1 --test-reporter=tap \
  emulator/e108/fn-dispatch.test.mjs emulator/e108/fn-picker.test.mjs
```

The 1.O builder uses the same toolchain and stock MAIN as 1.N.
It checks the SHA-256 of 1.N's JSON, the linked row and MAIN, the
original instruction and destination bytes, overlaps and copy sources.
The card and canonical images matched. Spec SHA-256:
`89326ff3cea62426841fe865f32d15e1a943a4a65a6150405c69d52d093a4836`.

```sh
python3 -I tools/fetch.py e-p5
python3 -I "research_notes/E-P5 button functions/build_selector.py" builds/e-p5-v27-selector.json
python3 -I tools/make.py builds/e-p5-v27-selector.json
python3 -I "research_notes/E-P5 button functions/test_selector.py"
file=build/e-p5-v27-selector/card/DCOLYMP/E1089999.BIN
E108_PICKER_IMAGE="$file" E108_ACTIONS_IMAGE="$file" E108_SELECTOR_IMAGE="$file" \
  build/node/bin/node --test --test-concurrency=1 --test-reporter=tap \
  emulator/e108/fn-row.test.mjs emulator/e108/fn-dispatch.test.mjs emulator/e108/fn-picker.test.mjs
E108_PICKER_IMAGE="$file" E108_SELECTOR_IMAGE="$file" \
  build/node/bin/node --test --test-concurrency=1 --test-reporter=tap \
  emulator/e108/fn-selector.test.mjs emulator/e108/fn-assign.test.mjs emulator/e108/fn-default.test.mjs
```
