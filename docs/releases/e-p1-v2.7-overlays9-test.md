# E-P1 2.7 alpha (overlays9): camera test (not a release)

Card file: `build/e-p1-v27-overlays9/card/DCOLYMP/E0689999.BIN` · BODY 2.6

SHA-256 `1cc719f92573624a953723fa2d539d73607b697f2b02b447e590c016826e29af`

**Camera result, 2026-12-23** (owner): "it all looks good", with one glitch: at power-on the camera draws its own battery icon
top right over our plane, at about x 295..318, y 2..20, and it covered the number (only "7" readable). The owner then asked for
the film name top left in the same small font. Both are in `overlays10` (`e-p1-v2.7-overlays10-test.md`). Superseded.

Every 2.7 feature except the lens ring (#117): `overlays8` (camera pass 2026-12-23: film name, focus meter, crop-border and
low-light peaking, Fn aspect, clean view) plus the **battery percentage** (#42), with its own row **BATTERY %**. **FILM NAME has
moved** from Custom Menu F (the flash menu) to Custom Menu D (DISP / sound / PC); the two are the last rows of D. FOCUS METER stays
in Custom A. All three start OFF, so set them again after flashing.

The percentage is an estimate from two photos: a straight line from just charged (100 %) to the camera's own low-battery warning
(1 %). It shows top right in the camera's small font, on battery power only. The camera checks the battery about every 2.5
minutes; the first reading shows at once, after that the middle one of the last three, so a dip while the flash charges does not
count. It only goes down while the camera is on, and shows at most 5 % while the camera's own warning is up.

| # | Do this | Pass if |
|---|---|---|
| 1 | MENU > Setup > FIRMWARE | BODY **2.6** |
| 2 | MENU > Custom Menu D: scroll to the end. Then Custom Menu F | D ends with **FILM NAME**, **BATTERY %**, after the movie sound row; every stock row of D still there and works. F is the stock flash menu again |
| 3 | BATTERY % ON, back to live view. Note how long until a number appears | `NN%` top right, white with a black outline, the `%` matching the digits. Write down the number and the time it took |
| 4 | The same with FILM NAME and FOCUS METER ON, in MF with PEAKING on, on a detailed scene | All three sharp; peaking never draws over the number; nothing flickers; live view as smooth as with `overlays8` |
| 5 | Press INFO round the cycle; open Live Control (OK) | Gone in the picture-only style and in Live Control, back in every other style |
| 6 | BATTERY % OFF; FILM NAME OFF and ON from its new place | The number goes, nothing else changes; the name follows its row |
| 7 | Leave it on in live view; look every 10-15 minutes | It goes down by a few each time and never up. Photo of the screen whenever the camera's battery icon changes |
| 8 | Power off and on | The number comes back (it may be higher than before: a rested battery reads higher) |
| 9 | Hold OK at power-on with the card in | The updater starts |

**Before flashing anything else:** Fn on a stock function, Image Aspect 4:3, Picture Mode Natural, IS off. If it freezes: pull
the battery; recovery as in `e-p1-v2.7-overlays6-test.md`.

## Checked on the computer, not on a camera

7 of 7 host checks on the exact card file (`node emulator/check_e068.mjs --build e-p1-v27-overlays9 --menu-only`). New for the
battery: samples go in through the build's own capture stub at the stock battery check and the real live-view hook draws them:
97 % from 740, the second sample waits, the median of three, never up, OFF, mains power, Live Control and the picture-only style
hide it, at most 5 % under the stock warning, 10 % and 9 % as two and one digits. With peaking and all three widgets on, none of the battery's pixels changes at any
moment of a pass, and peaking leaves its cells out on every aspect ratio. BATTERY % reads, selects, saves and wraps as a stock
OFF / ON row.

Cost: a live-view pass with peaking and all three widgets is about 854,000 instructions (782,000 without the battery). If live
view stutters in step 4 and not with the battery OFF, say so.

Not checked anywhere: how soon after power-on the first battery reading comes (step 3), and the shape of the real discharge
curve. Photos from step 7 fix the curve in a later build.
