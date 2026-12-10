# E-P1 2.7 ar7b: camera test of the 2:1 aspect, second build (not a release)

Build spec: `builds/e-p1-v26-ar7b.json` (pinned). Card file: `build/e-p1-v26-ar7b/card/DCOLYMP/E0689999.BIN`, sha256 `5d2f11c1aad019eb3d1340a574fe63482be2475cc3e9dcf49eb907cf635156e3`.
Issue #57. It is `e-p1-v26-ar7` (camera test 2026-12-10: works) with the three look changes asked for in that test. Nothing in the picture path changed:
live view, sizes, crop, playback and RAW are ar7's bytes. Spec: `docs/specs/issue-57-panoramic-2to1.md`.

## What changed from ar7

* Order: 4:3, 16:9, 3:2, 6:6, 5:4, **2:1, 21:9**, XPN (ar7: 21:9 before 2:1).
* The label "XPAN" is "XPN" (it was clipped in the Live Control cell and the icon column).
* 2:1, 21:9 and XPN are drawn from **boxed icons** like the stock ratios (black characters on a white box) in the Live Control strip, the icon column and
  the info screens. They are three stock icons the E-P1 never shows (7:6, 7:5, 6:5), repainted. The menu rows and the big label above the strip stay text.

## Before flashing

Image Aspect **4:3**, card with nothing valuable on it, full battery, recovery card ready (`build/stock-recovery/card/DCOLYMP/E0689999.BIN`).

## The test

| # | Do this | Pass if | Fail if |
|---|---|---|---|
| 1 | Flash. MENU > Setup > FIRMWARE | BODY **2.6**; start-up as before | no boot, a long start-up |
| 2 | MENU > IMAGE ASPECT | 8 rows: 4:3, 16:9, 3:2, 6:6, 5:4, 2:1, 21:9, XPN | a wrong order or name, hang |
| 3 | P mode, OK (Live Control), aspect strip; move the cursor over every ratio | all eight are boxed icons of the same size; "2:1", "21:9", "XPN" readable and inside their box; the selected one turns yellow like the stock ones; the label above reads the same name | a garbled or empty box, a box of another size, plain text without a box, hang |
| 4 | Select 2:1, then 21:9, then XPN; leave Live Control each time | the icon column on the right shows the same boxed icon, not clipped; live view has that ratio | a clipped or garbled icon, the wrong ratio |
| 5 | INFO until the detailed display is shown, at 2:1, 21:9, XPN | the aspect icon there is the boxed one | text without a box, garbage |
| 6 | One shot at each of 2:1, 21:9, XPN; playback, INFO | the playback info shows the boxed icon; sizes 4032x2016, 4032x1728, 4032x1488 at L | a wrong size, garbage where the icon is |
| 7 | Super Control Panel (if you use it) and the menu help text at the aspect row | as on ar7 (text) | hang |
| 8 | Power off and on at 2:1 | still 2:1, live view runs | frozen live view |

## What the result means (for me)

| What you see | Meaning |
|---|---|
| A new icon is garbled, or the camera hangs when the strip is drawn | the picture data or its record is wrong for the graphics engine (three of the new pictures are not followed directly by their record: XPN in both sizes and the small 21:9; 11 stock pictures are not either): send a photo; ar7 is the fallback |
| The new icons are right in the strip but text or garbage elsewhere | that place has its own list: tell me which screen |
| A new icon does not turn yellow when selected | the highlight is not the palette swap I read it as |
| "XPN" / "21:9" looks cramped | I redraw it; say which one |

## If it freezes

Write down the step and the last button pressed, **pull the battery**. If it does not boot normally, recover below.

## Recovery

Card formatted in a computer or another camera if this one does not boot: `DCOLYMP` holding only the stock `E0689999.BIN` from `build/stock-recovery/card/`, full battery, hold **OK** at power-on.
Then flash `build/e-p1-v26-ar7/card/` (the first 2:1 build, which works) or 2.6 again the same way. **Set a stock ratio (4:3) before going back to stock.**

## Host evidence (before the flash)

`research_notes/E-P1 aspect ratios/test_ar7.py` (the build against ar6bx: lists, elements, the dropped and re-valued base ops, the exact set of changed bytes) and
`test_icons.py` (the stock icons round-trip through the codec byte for byte; the shipped icon bytes read with a second decoder show the drawn pictures in both sizes; every other
image of the table is unchanged; nothing else points at the rewritten bytes). 

## Result

2026-12-10, owner: passed ("looks good", confirmed for shipping). No photos or file listing were sent, so the unknowns of the spec (the selected look, which output uses the 50x35 size) are answered only as "nothing looked wrong".
