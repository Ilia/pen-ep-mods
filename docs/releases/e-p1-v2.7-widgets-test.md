# E-P1 2.7 widgets2: camera test (not a release)

Card file: `build/e-p1-v27-widgets2/card/DCOLYMP/E0689999.BIN` · BODY 2.6

SHA-256 `00844779783f9b954bec46207ad37f3008785f1e40f4810deabe87d110dd4f70`

**One flash checks four things:** the film name on screen (#17), the focus meter (#41), the crop-border peaking fix (#163) and
aspect ratio on Fn (#66). It also gives the dim-light answer that low-light peaking (#10) is waiting for. The film name and the
meter are **always on** in this trial; their menu rows (#50) come in the next build.

If you flashed the first file, `e-p1-v27-widgets` (SHA-256 `5ffebb53…`): it is safe, but its bar, and the name with peaking on, can
flicker. Use this one instead.

## Before flashing

Image Aspect 4:3, Picture Mode Natural, IS off, Fn on a stock function, face detection off, nothing valuable on the card, full
battery, recovery card ready (`build/stock-recovery/card/DCOLYMP/E0689999.BIN`). Flash as usual (README, "Flashing").

## The test

| # | Do this | Pass if |
|---|---|---|
| 1 | MENU > Setup > FIRMWARE | BODY **2.6**, start-up as before. 2.? or 2.5 = stop and tell me |
| 2 | **Film name.** AF live view, ART 1 to ART 6, then P with each look in Picture Mode, then Natural | The look's name at the lower left, the same as in the menu, no leftover letters. No name with Natural |
| 3 | Photo of the screen in ART with ORANGE & TEAL (the longest name), then press INFO through all its displays | The name covers nothing the camera draws. Send the photo if it does |
| 4 | **Focus meter.** MF, peaking OFF, a printed page. Turn the ring slowly through focus and back, 5 times | "REL" and a bar at the bottom centre. Longest at the sharp point each time, shorter on both sides. No flicker when held still |
| 5 | MF, point at a plain wall, out of focus | The bar stays short (under about a fifth) |
| 6 | Switch to AF | The meter goes away |
| 7 | **Speed.** MF, peaking yellow, film look on, move the camera | Live view about as smooth as 2.6. Note any stutter: this is the build's main risk |
| 8 | **Crop edges.** MF, XPN, a plain wall well out of focus: photo with peaking OFF, then yellow / NORMAL. Then 21:9 | No bright lines along the black bars. A page held near the bars still shows peaking |
| 9 | **Aspect on Fn.** Custom Menu B > Fn FUNCTION: choose IMAGE ASPECT (just before OFF). Press Fn repeatedly from 4:3 | 12 entries, readable. 16:9, 3:2, 6:6, 5:4, 2:1, 21:9, XPN, 4:3, one step per press |
| 10 | Set Fn to PICTURE MODE | Opens the look picker as before; no name or bar drawn over it |
| 11 | **Dim light.** Dim room, plain wall, MF, peaking red. PEAKING LVL LOW, NORMAL, HIGH: a photo of the screen for each. Same three on a printed page in focus | Nothing to pass: the photos decide whether low-light peaking needs a change |
| 12 | MENU, playback, OK (Live Control), magnify, movie button, face detection on, sleep and wake | Nothing of ours over them, nothing left behind, no freeze |
| 13 | JPEG + RAW at 4:3 and XPN with the name and bar showing | Neither appears in the photos. The RAW is full frame |
| 14 | Power off and on, then hold OK at power-on with the card in | Settings kept; the updater starts |

Steps 2 to 9 are the important ones. More detail: [crop test](e-p1-v2.7-crop-test.md), [Fn aspect test](e-p1-v2.7-fnar-test.md).

**Before flashing anything else:** Fn back to a stock function, Image Aspect 4:3, Picture Mode Natural, IS off.

## If it freezes

Note the step and the last button, pull the battery. If it does not start: stock file alone in `DCOLYMP` on a formatted card, full
battery, hold **OK** at power-on.

## Checked on the computer, not on a camera

The exact card file ran 9 of 9 host checks: all six names read back from the simulated screen, the bar at 0 on a flat frame and
full on a sharp one, both drawn over peaking marks, all eight Fn steps, the crop edges, and start-up to live polling. With
peaking on, the code does about 27 % more instructions per redraw than the crop trial alone (779k against 617k).
