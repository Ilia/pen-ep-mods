# E-P1 2.7 alpha 2 (overlays10): camera test (not a release)

Card file: `build/e-p1-v27-overlays10/card/DCOLYMP/E0689999.BIN` · BODY 2.6

SHA-256 `60444195d7fd64283e613ebfeceedf9cccda8c4df49e9d640317f4dd6120cb47`

**Camera result, 2026-12-23** (owner, two photos in M with 21:9): name and number show and work; the name touches the M icon (it ends at
x 36, the name's outline began at 37), and the number sits 2 to 3 rows below the middle of the stock battery icon. The owner asked for 5
pixels after the icon, and whether the number and the icon can swap places (only by moving the stock icon: research, not in 2.7). Both
layout points are in `overlays11` (`e-p1-v2.7-overlays11-test.md`). Superseded.

`overlays9` (camera 2026-12-23: all good, the battery number under the stock battery icon at power-on) with a new top row, both in
the camera's small font (font 9):

- **Film name** top left, right of the P / A / S / M icon (was bottom left in the large font). Letters are spaced by their
  ink, as the camera sets its own small text, so "VELVIA" has no gap after the I. Small letters in a card name show as capitals.
- **Battery %** top right, now left of where the camera draws its own battery icon, so the two stand side by side.

Rows unchanged from `overlays9`: FOCUS METER in Custom A; FILM NAME and BATTERY % the last two rows of Custom D. Settings are kept
from `overlays9`.

| # | Do this | Pass if |
|---|---|---|
| 1 | MENU > Setup > FIRMWARE | BODY **2.6** |
| 2 | Power on with FILM NAME and BATTERY % ON, a film look set | While the stock battery icon shows: the number beside it, not under it. Name top left, clear of the P icon |
| 3 | Every film look (ART 1-6 and the six in P/A/S/M), and a card look | Name readable, evenly spaced, no gaps or overlaps; never reaches the battery number |
| 4 | A, S, M, ART, iAuto, SCN on the mode dial | Name clear of each mode icon (ART and SCN icons may be wider: say if it touches) |
| 5 | MF, PEAKING on, FOCUS METER ON, detailed scene | Peaking never draws over the name or the number; nothing flickers |
| 6 | INFO round the cycle; Live Control (OK); the AF strip (as in your photo) | Name and number gone in the picture-only style and in Live Control; note anything of stock's they touch in the other styles |
| 7 | 21:9 or XPAN | Name and number in the black band at the top |
| 8 | Hold OK at power-on with the card in | The updater starts |

**Before flashing anything else:** Fn on a stock function, Image Aspect 4:3, Picture Mode Natural, IS off. If it freezes: pull
the battery; recovery as in `e-p1-v2.7-overlays6-test.md`.

## Checked on the computer, not on a camera

7 of 7 host checks on the exact card file (`node emulator/check_e068.mjs --build e-p1-v27-overlays10 --menu-only`). New: no pixel
of ours in the stock battery icon area (x 293..319, y 0..22) or the mode icon area (x 0..32, y 0..31), both measured from the
owner's photos (the emulator draws no stock OSD); `overlays9` fails the battery one. The name is checked pixel by pixel against
the camera's own glyphs with ink spacing, starts its white at x 38, and is on the battery's row. Everything of `overlays9`'s
checks still passes (battery replay, no flicker over peaking, three rows, crop borders on every ratio).

Cost: 859,257 instructions a pass with peaking and all three widgets.
