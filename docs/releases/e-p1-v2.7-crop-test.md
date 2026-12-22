# E-P1 crop-edge trial · BODY 2.6

`builds/e-p1-v27-crop.json` · `build/e-p1-v27-crop/card/DCOLYMP/E0689999.BIN`

SHA-256 `5237d2bd193f779f96fdbff522dc6aef8bd0125fd6936284afe29aa2b36b475e`

This is a separate 2.6 + 2:1 shooting build, **not a ring probe**.
Check the digest, since the BODY label alone cannot identify it. Before
changing firmware use 4:3, Natural, IS off and a stock Fn assignment;
use a full battery and have stock recovery ready. Follow the
[installation procedure](../../README.md) for E068.

## First check: XPN

1. P, MF, face detection off, zebra off. Select XPN and point at a
   uniformly lit wall well out of focus. Record lens, mode and settings.
   Take phone photos of the LCD with peaking **OFF**, then **yellow /
   NORMAL**, without moving the camera. The black bars should stay;
   turning on peaking should not add bright lines at their edges.
2. Move a printed page near the top and bottom of the picture and focus.
   Real letters and edges near both bars should peak. Defocus: the marks
   should fall away. Repeat with 21:9, then switch straight to 4:3.
3. If the line persists, send the OFF/ON pair, ratio, INFO view, colour
   and sensitivity. A line present even with peaking OFF suggests another
   layer. Note if it appears only briefly on a ratio change.

## Regression checks

* Cycle 4:3, 16:9, 3:2, 6:6, 5:4, 2:1, 21:9, XPN and back. Compare flat
  and textured subjects at LOW, NORMAL and HIGH with red, yellow and
  white. Check P/A/S/M and ART. Look for stale lines, lag or flicker.
* Switch MF → AF → MF, magnify, open and close the menu, then toggle
  peaking. Check zebra alone and together with peaking on a bright
  subject. Bright detail inside the crop should still show magenta.
* Take L JPEG + RAW at XPN, 21:9, 2:1 and 4:3. Check playback and return
  to shooting. Expect JPEG sizes 4032×1488, 4032×1728, 4032×2016 and
  4032×3024 respectively; full-frame ORFs and no overlay in saved images.
  Keep the originals for `tools/photo_check.py`.
* Return to 4:3 and the stock settings above before switching firmware.
