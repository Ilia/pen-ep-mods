# E-P5: standalone aspect ratios, BODY 1.T

BODY 1.T revises the lettering seen on the 1.S camera trial. The
first five ratios are the stock controls. The comparison below shows
the emulator's Live Control strip and right-hand badges at twice LCD size.
Compare the highlighted **21:9** with **3:2**, then check that **5:4**
and **65:24** are legible, including the colon and the right edge.

![Original and revised Live Control badges](e-p5-v27-aspects-badges.png)

Use the same lens, exposure, focus and framing throughout. Photograph a
grid with circles and identifiable marks near the edges. Keep the pairs
and a phone video of the screen from shutter release through review.

| Image | SHA-256 of `DCOLYMP/E1089999.BIN` |
|---|---|
| `builds/e-p5-v27-aspects-type.json` | `ad95ba7c8449eb7dd59d7bb25ff1abe4d322093076543785f36c2b67f795267b` |
| Olympus `OLY_E_108_1800_0000_0000.BIN` for recovery | `cc59a4e13b3bf6c46405bd396975cb9c93a7634b7a4a36822259b1fc498b5cfd` |

## Before the update

1. Confirm E-P5, BODY 1.S or stock 1.8 and a fully charged genuine battery. Record
   the original settings. Use P, Natural, 4:3 and Large RAW+JPEG. Take
   one reference pair. On stock, record a cold start at 16:9 for comparison.
   Return to 4:3 and confirm it survives a restart before changing firmware.
   Keep a verified stock recovery copy separately.
2. Only after card authorisation, use a backed-up spare card formatted
   in the camera. Check the root `DCOLYMP` directory contains only
   `E1089999.BIN`. Remount read-only, verify its hash against the intended
   row and eject. Repeat the checks for recovery.
3. With the camera off, insert the update card. Hold OK and switch on.
   Keep holding OK. Expect a black screen and steady front AF-assist
   lamp, then a regular completion blink (about twice a second). Only
   after confirmed completion, switch off, wait five seconds, release
   OK and remove the update card. A fast error blink is not completion.
   If unsure, keep power connected, record the indication and stop.

## Camera checks, in order

1. Start normally with a shooting card. Confirm BODY **1.T**, retained
   settings, live view, autofocus, a 4:3 reference pair and playback.
   Stop at the first shutdown, freeze, distorted image or wrong choice.
2. Select **5:4** in Shooting Menu 1. Check the left and right edges
   against the reference, AF near an edge, roundness of the circles,
   immediate review, playback, zoom and return. If these pass, repeat
   for **2:1**, **21:9**, then **65:24**. Save a pair at each ratio.
   Note file names and any difference between preview and playback.

   | Ratio | Large JPEG | Expected inclusive ORF crop in the 4608×3456 active area |
   |---|---|---|
   | 5:4 | 4320×3456 | 144, 0, 4463, 3455 |
   | 2:1 | 4608×2304 | 0, 576, 4607, 2879 |
   | 21:9 | 4608×1976 | 0, 740, 4607, 2715 |
   | 65:24 | 4608×1704 | 0, 876, 4607, 2579 |

3. With 65:24 saved, film a normal cold start from power-on. Compare
   the first visible frame with the settled view and the stock video.
   Check wake from sleep. Press OK, switch to Live SCP with INFO if
   enabled, and photograph the selected and unselected aspect tile and
   the right badge after pressing OK. The E-PL8 showed 4:3 or a blank
   badge here. Close with OK. In **Shooting Menu 1 → Image Aspect**,
   move to another choice, cancel with MENU and confirm 65:24 remains.
   The direct SCP picker applies changes as you scroll.
4. Check one ART 5 variant 1 pair at 65:24, especially the immediate
   review and return to live view. Restore Natural. Keep the files for
   independent decoding and JPEG-to-RAW alignment checks.
5. **Before stock rollback**, restore **4:3**, confirm it survives a
   normal restart and restore the other original settings. Use the
   verified stock row and the same card procedure after authorisation.
   Confirm BODY 1.8, five choices, retained settings, AF, shooting and
   playback. Record any fault and the last successful action.

## What the files establish

The [aspect spec](../specs/issue-156-e-p5-aspects.md) records the five
1.S camera pairs. They confirm saved dimensions and crop metadata.
The owner confirmed the 1.T crop test on 31 December 2026. The individual
display and restart checks above have no separate camera results.
The emulator models video, sensor statistics and encoders. Its native
file writers can prove metadata, but cannot show the real first frame,
optical crop, decoded pixels, physical LCD scaling, lamp timing, playback
or persistence after actual power loss.
