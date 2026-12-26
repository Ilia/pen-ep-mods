# E-P1 2.7 alpha 3 (overlays11): camera test (not a release)

Card file: `build/e-p1-v27-overlays11/card/DCOLYMP/E0689999.BIN` · BODY 2.6

SHA-256 `5807c8d66020f19b9fd7ad789b4dfdf39499d018cccedeae958b9ff272fbe57f`

**Superseded by `overlays12`** (2026-12-23) before a camera report: the owner asked for the percentage to replace the stock battery
icon (`e-p1-v2.7-overlays12-test.md`).

`overlays10` (camera 2026-12-23: works; the name touched the M icon, the number sat low beside the stock battery icon) with the top
row moved:

- **Film name**: its outline starts at x 42, 5 pixels after the mode icon (M ends at x 36).
- **Name and battery number**: 2 rows higher (y 6..17), so the number's middle row is the stock battery icon's.
- **Fix found by the emulator**: after Live Control with peaking on, a column next to the battery number (and, with the new
  position, either side of the name) could keep a stale peaking mark. Each box now covers every cell peaking leaves out for it.

Swapping the number and the stock battery icon needs the stock icon moved; its position in the camera's interface is not known yet.
That is research for later, not in 2.7.

| # | Do this | Pass if |
|---|---|---|
| 1 | MENU > Setup > FIRMWARE | BODY **2.6** |
| 2 | Power on, M and P, a film look, FILM NAME and BATTERY % ON | About 5 pixels between the mode icon and the name; the number level with the stock battery icon |
| 3 | A, S, ART, iAuto, SCN on the mode dial | Name clear of each mode icon |
| 4 | MF, PEAKING on, detailed scene: OK (Live Control), move about, leave | No stray peaking dots left beside the name or the number |
| 5 | INFO round the cycle | Gone in the picture-only style, back in the others |
| 6 | Hold OK at power-on with the card in | The updater starts |

**Before flashing anything else:** Fn on a stock function, Image Aspect 4:3, Picture Mode Natural, IS off. If it freezes: pull
the battery; recovery as in `e-p1-v2.7-overlays6-test.md`.

## Checked on the computer, not on a camera

7 of 7 host checks on the exact card file (`node emulator/check_e068.mjs --build e-p1-v27-overlays11 --menu-only`). New: nothing of
ours left of x 42 (the M icon and the 5-pixel gap), the number's middle row within a pixel of the stock battery icon's (row 11), and
Live Control with peaking and all three widgets returns to the same picture pixel for pixel. `overlays10` fails the first two. All
simulator and host suites pass; 29 row tests, 6 battery tests.
