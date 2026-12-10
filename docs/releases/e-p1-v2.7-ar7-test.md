# E-P1 2.7 ar7: camera test of the 2:1 aspect (not a release)

Build spec: `builds/e-p1-v26-ar7.json` (pinned). Card file: `build/e-p1-v26-ar7/card/DCOLYMP/E0689999.BIN`, sha256 `26ef6844fefa07a0fe63d573a5d75451cc15b5b5b3488e12e16bd25917593824`.
Issue #57: a selectable **2:1** aspect. It is `e-p1-v26-ar6bx` (camera-passed 2026-12-08: 21:9, XPAN, 5:4) with one more ratio, on aspect code 6, which the E-P1 never offered.
It is the aspect part alone: no film looks of 2.6, no ZEBRA / PEAKING LVL rows. Spec: `docs/specs/issue-57-panoramic-2to1.md`.

## What you should see

* MENU > IMAGE ASPECT and Live Control offer **eight** ratios: 4:3, 16:9, 3:2, 6:6, 5:4, 21:9, **2:1**, XPAN.
* At 2:1 the live view is a letterbox **320 x 160** (bars of 40 rows above and below): taller than 21:9, flatter than 16:9.
* JPEGs are 2:1 at every size (table in step 6). The RAW file stays the full 4:3 frame.

## Before flashing

Image Aspect **4:3** (and leave it at 4:3 until step 4 has passed), RAW+JPEG, card with nothing valuable on it, full battery, recovery card ready
(`build/stock-recovery/card/DCOLYMP/E0689999.BIN`). A phone for photos of the screen. Take a photo for every step marked "note".

## The test

| # | Do this | Pass if | Fail if |
|---|---|---|---|
| 1 | Flash. MENU > Setup > FIRMWARE | BODY **2.6**; start-up as before | no boot, a long start-up |
| 2 | MENU > IMAGE ASPECT | 8 rows in the order above; "2:1" readable; the row value shows it. Note whether the 8-row pop-up scrolls | a blank row, a wrong name, hang |
| 3 | P mode, OK (Live Control), go to the aspect strip | 8 values; the cursor reaches 2:1 (◀ ▶ page the strip); the label above shows "2:1". Note how the strip pages | a value missing, the cursor skips 2:1, hang |
| 4 | Select 2:1 in live view, wave a hand in front of the lens | live view **moves**; picture 320 x 160 between two equal bars, centred | frozen picture, a wrong shape: **stop, set 4:3**, report |
| 5 | Half-press AF; a face in the frame with face detection on | AF box and face frames inside the picture, not on the bars | a box on a bar |
| 6 | RAW+JPEG at L, then one JPEG at each other size. On the computer: `exiftool -ImageSize <files>` | 4032x2016, 3200x1600, 2560x1280, 1536x768, 1280x640, 1024x512, 640x320; picture centred; a round object stays round; no black bars, no shifted rows | another size, bars inside the JPEG, a squashed picture |
| 7 | `cd tools && uv run --no-project --with pillow --with rawpy python -I photo_check.py "/Volumes/NO NAME/DCIM"` | `0 errors`; the ORF is 4032x3024 (+ border) like a 4:3 one. `exiftool -a -G1 -s -AspectFrame <orf>` gives 0 504 4031 2519 | an error, a cropped ORF |
| 8 | Playback of a 2:1 shot: single, index, zoom and scroll, INFO on the JPEG and on the ORF, delete one | shows right; INFO shows the text "2:1" where the aspect icon is; rec-view after a shot ends and live view goes on | rec-view never ends, a wrong picture, hang |
| 9 | ART 2 and ART 5 live view at 2:1; one shot in each of ART 1-6 and one Picture Mode look at 2:1 | live view framed right, files 4032x2016, no hang | hang, a wrong frame (note the ART slot) |
| 10 | Shoot at 2:1, switch to each other ratio and back; a burst of 5 at 2:1 | every ratio keeps its own size; the value is kept | a wrong size after switching |
| 11 | Power off at 2:1 and on (only after step 4 passed) | still 2:1, live view runs | frozen live view: hold OK at power-on, recover |
| 12 | With 2:1 selected: iAUTO, the ART dial, SCN, a 10 s movie, MENU, playback | no hang; the movie ignores the aspect (as at 21:9) | hang |
| 13 | Regression, one shot each at L: 4:3, 3:2, 16:9, 6:6, 5:4, 21:9, XPAN | 4032x3024, 4032x2688, 4032x2272, 3024x3024, 3776x3024, 4032x1728, 4032x1488; live view moves at each; 5:4 has no dotted diagonals; they look as on ar6bx | any ratio that changed |
| 14 | `docs/camera-checklist.md` rows 2, 3, 11, 12 (P/A/S/M, exposure compensation, playback, power cycle) | as there | as there |

## What the result means (for me)

| What you see | Meaning |
|---|---|
| Step 3: the strip does not page to 2:1 | I drop 5:4 from the strip list only (it stays in the menu), or you accept MENU as the way in |
| Step 4 frozen at 2:1, other ratios fine | a live-view value of code 6 is wrong; send the INFO mode and which screen |
| Step 4 or 13: **every** ratio's live view is wrong | one of the two new live-view stubs (they run for all ratios); recover and report |
| Step 6: one size wrong | that size's table row; send the `exiftool` line |
| Step 8: playback zoom shows a wrong crop box | the crop-box value 15 is a guess (16:9 uses 16, 21:9 uses 14); I try 16 |
| Step 9 hangs in ART 2 / ART 5 only | the buffered crop chains of code 6 (never run on a camera for a new code) |
| The PictBridge print-size list shows "2:1" and "B" | expected: the name "2:1" lives in the "A9" / "B0" paper-size texts |
| Any freeze | stop, send the step and the last button |

## If it freezes

Write down the step and the last button pressed, **pull the battery**. If it then starts with a frozen live view, the stored ratio is 2:1: MENU still works, set IMAGE ASPECT to 4:3.
If it does not boot normally, recover below.

## Recovery

Card formatted in a computer or another camera if this one does not boot: `DCOLYMP` holding only the stock `E0689999.BIN` from `build/stock-recovery/card/`, full battery, hold **OK** at power-on.
Then flash `build/e-p1-v26-ar6bx/card/` or 2.6 again the same way. **Set a stock ratio (4:3) before going back to stock**: a stored 2:1 is outside the stock list.

## Host evidence (before the flash)

`research_notes/E-P1 aspect ratios/test_ar7.py`: every changed value read back from the built image against hand-written values; the difference from ar6bx is exactly the code-6 cells, the lists and the three stubs (594 bytes of block 0, 8 of block 1); the four live-view chains are followed for every index 0-8 and only index 5 (2:1) moves, to the height class; the crop and cap branches land on their tails; the new space was free and only this build points into it. Mutation and CRAP numbers and the independent Opus check are on the issue. This build has not been on a camera.
