# E-P1 2.7 menu contract stage 1 (`e-p1-v26-menu1`): camera test (not a release)

Build spec: `builds/e-p1-v26-menu1.json` (pinned). Card file: `build/e-p1-v26-menu1/card/DCOLYMP/E0689999.BIN`, sha256 `94b2bcd57666f965d2f93e10788c9b6f28bccd6a5d666bb0b214537bc98c127d`.
Issue #89. **Test after `menu0` passed** (`e-p1-v2.7-menu0-test.md`).

**What it is.** `menu0` plus: the two other menu tables (current-value lists, item to element list) are copied to the new place too, and a demo of adding a row with the new contract:
**the PEAKING LVL row moves from the bottom of Custom Menu A to the bottom of Custom Menu F** and is a new element (number 4780). No new setting: it is the same PEAKING LVL as before
(the settings 265 / 279 are read by the camera's own code and the other candidates are not checked yet, so there is no new setting to show a demo on). Custom A now has 9 rows
(..., PEAKING, ZEBRA); Custom F has 6 rows (FLASH MODE, the next three, the fifth, PEAKING LVL).

**What it writes.** The firmware image only: the copies in 0x6F4C9000-0x6F4CFFFF, the edited menu data (Custom A and F row lists, the screen's row order and row numbers, 12 words), the
three table references (0x6F3633D8, 0x6F365C6B, 0x6F365C99) and the entry count (0x6F3633F3). **No setting, no RAM state, no flash write, nothing on the SD card.** Your saved PEAKING LVL
value is kept as it is. Flashing 2.6, `sa-both2`, `menu0` or stock afterwards is safe. Nothing to reset.

## Before flashing

As `menu0`: on 2.6 with Image Aspect 4:3, Picture Mode Natural; note your PEAKING LVL value; full battery; recovery card ready (`build/stock-recovery/card/DCOLYMP/E0689999.BIN`). **If it freezes: pull the battery.**

## Steps

| # | Do | Pass if |
|---|---|---|
| M1-1 | Flash, power on, open every menu (as `menu0` M0-2) | normal; no blank row |
| M1-2 | Custom Menu A: scroll down to the last row and up again, three times | 9 rows, the last is ZEBRA, no PEAKING LVL row, no jump or repeat |
| M1-3 | Custom Menu F: scroll down to the last row and up again | 6 rows, the last is PEAKING LVL with its icon and label like before; the other five unchanged |
| M1-4 | Open PEAKING LVL in F: LOW / NORMAL / HIGH, set each, back out | the pop-up opens and closes like the one in A did; the row shows the value |
| M1-5 | Switch off, on: PEAKING LVL kept; in MF with peaking on, the mark sensitivity changes with the level as on 2.6 | kept and works |
| M1-6 | ALL RESET (MENU > Reset > ALL RESET), then look at PEAKING LVL | back to NORMAL (the default the 2.6 build set) |
| M1-7 | Open the Fn picker, Live Control, DIAL FUNCTION, Picture Mode menu, MF peaking, ZEBRA | as `menu0` |
| M1-8 | 5 photos JPEG + RAW, `tools/photo_check.py` | 0 errors |
| R | `docs/camera-checklist.md` rows 1-13; hold-OK updater | unchanged |

Things to write down if they happen: the PEAKING LVL row shows in A as well as F (then my state edit is wrong); the row changes value but the label stays blank; cursor skips a row; Custom E, G or K look different.

## If something goes wrong

Freeze or black screen: **pull the battery**, flash the recovery card (hold OK at power-on). If only the Custom A / F rows are wrong: flash `menu0` (same tables, no row move) and report the step.
