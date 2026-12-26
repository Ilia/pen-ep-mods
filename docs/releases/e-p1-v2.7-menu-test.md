# E-P1 2.7 menu contract stage 2 (`e-p1-v26-menu`): #76 SLOW LIMIT in Custom Menu E, camera test (not a release)

Build spec: `builds/e-p1-v26-menu.json` (pinned). Card file: `build/e-p1-v26-menu/card/DCOLYMP/E0689999.BIN`, sha256 `468490aed4afe7e75eb8e7091074f375085361bab17fc39b93dbd3cc2b76384d`.
Issue #89 (and #76 step: the row's place). **Test after `menu1` passed** (`e-p1-v2.7-menu1-test.md`).

**What it is.** `menu1` plus: the SLOW LIMIT row (the Auto ISO slowest-shutter limit, a stock setting, 273) moves from Custom Menu F to the **bottom of Custom Menu E** (next to the ISO rows),
which then has **11 rows** (the stock maximum is 10: this is what the build tests). Its label becomes **MIN SHUTTER** without the flash icon (the old label was the flash `#` icon and " SLOW LIMIT"; the
text is used only by this row and its pop-up). Custom F is back to 5 rows: FLASH MODE, the next three rows, PEAKING LVL.

**What it writes.** As `menu1`, plus the Custom E and F row lists, 12 more state words, and 28 bytes of the English text for the label (the text table is untouched). **No setting, no RAM, no flash
write, nothing on the SD card.** Your saved SLOW LIMIT value is kept. Flashing `menu1`, 2.6, `sa-both2` or stock afterwards is safe. Nothing to reset.

## Before flashing

As `menu1`; note your SLOW LIMIT value (Custom F on 2.6 / `menu1`). Recovery card ready. **If it freezes: pull the battery.**

## Steps

| # | Do | Pass if |
|---|---|---|
| M4-1 | Flash, power on, open Custom Menu E, scroll to the last row and back up, three times; also scroll up from the first row (wraps) | 11 rows reachable one by one, the last is MIN SHUTTER with no icon, no row skipped or repeated, no drawing glitch |
| M4-2 | Open MIN SHUTTER: its pop-up and values are the ones SLOW LIMIT had (same list as in F on `menu1`), pick another, back out | works as before; the row shows the value |
| M4-3 | Custom Menu F | 5 rows, no MIN SHUTTER, PEAKING LVL last; scrolls cleanly |
| M4-4 | Switch off, on: MIN SHUTTER kept; ALL RESET: back to its default; the row still sits in E | kept; default |
| M4-5 | Set Auto ISO on with MIN SHUTTER at a slow value and again at a fast one, half-press in P in dim light | the shutter speed limit behaves as with SLOW LIMIT on 2.6 (the setting is the same one) |
| M4-6 | Every other Custom menu (A, B, C, D, G, H, I, J, K), Shooting menus, Setup, Playback, Live Control, Fn picker | unchanged from `menu1` |
| M4-7 | 5 photos JPEG + RAW, `tools/photo_check.py` | 0 errors |
| R | `docs/camera-checklist.md` rows 1-13; hold-OK updater | unchanged |

If E with 11 rows scrolls wrongly (the spec's open question D6): report what happens at row 11 and I will use a swap (a row out of E for it) or keep the row in F with a copy in E.

## If something goes wrong

Freeze or black screen: **pull the battery**, flash the recovery card (hold OK at power-on). If only Custom E / F are wrong: flash `menu1` and report the step.

## Result

2026-12-10, owner: **passed** ("confirmed"), run as one flash covering the steps of `menu0`, `menu1` and this plan (Custom A 9 rows, Custom E 11 rows ending in MIN SHUTTER, Custom F 5 rows). The six test shots (PC100838-PC100843, JPEG only) decode; `photo_check.py` errors on the card are older truncated-burst RAWs from 2026-12-05. No screen photos were sent.
