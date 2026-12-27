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

## Builds: reproduce and rebuild

| Spec | Firmware SHA-256 | State |
|---|---|---|
| `builds/e-p5-v27-picker.json` | `9637ddbd77cba430680b535c2ee1e8d4d5ba4ad8bc9bdf286caed9f31791aab6` (not pinned) | 1.M built; emulator only |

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
```
