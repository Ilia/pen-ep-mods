# E-P5 BODY 2.B · image processor peaking check

**BODY 1.Z camera result:** the owner confirmed the colours and Low.
Red/Yellow live view was slower than White. The new choices lacked
the outline explanation. **BODY 2.A still lagged significantly on Red.**

**BODY 2.B removes the CPU scan.** The camera's image processor now
gets a colour table for the outline. The emulator checks the table
but cannot show whether the camera displays the intended colours,
how strong the outlines look or how smoothly they move.

This is a standalone peaking trial. It uses the original Olympus ART
effects. The BODY 1.Y films and `LOOKS` overrides will be unavailable
during the trial. Leave the recipe files alone.

## Before updating

1. Charge the battery. Note the current settings, Fn assignment and
   MF Assist state. Choose Natural, 4:3, single shot and RAW+JPEG.
   Check playback, live view and autofocus.
2. Keep Peaking assigned to Fn (Custom Menu B → Button Function).
   Before updating, pan slowly across a page of text using plain
   White, then plain Red. If possible, film the screen with a phone
   so you can compare the same movement after updating.
3. Only after the owner authorises the SD write, use
   `build/e-p5-v27-edges/card/DCOLYMP/E1089999.BIN` as
   `DCOLYMP/E1089999.BIN`. Check existing files first, verify the
   updater after a read-only remount and eject.

| Updater | SHA-256 |
|---|---|
| Peaking update 2.B | `b2e981e622f50805507c9c8b9d49e897b2be62ccdfdcbe888dea366a88b95692` |
| Previous peaking trial 2.A | `b595c4f09541c4d4226725df737265ef478d80cb82e9dcccbb26dab4d87ca348` |
| Previous peaking trial 1.Z | `c5325966cfdb58675ecb1d89cf9a1e428d2c97f34f0f92b430df7ec9de439943` |
| Previous 1.Y | `daeaeae72051ed1db70b1316d066f516790484a2a547d695a7f6bccb8db10717` |
| Olympus 1.8 | `cc59a4e13b3bf6c46405bd396975cb9c93a7634b7a4a36822259b1fc498b5cfd` |

Insert the card with power off. Hold OK and switch on. Wait for the
steady front lamp followed by the regular completion blink. If the
blink is rapid or completion is unclear, keep power connected and
report the pattern. After completion, switch off, wait five seconds,
release OK and start normally. Check BODY **2.B**, retained settings,
Fn, autofocus, live view and playback.

## Start with one page of text

1. With manual focus and fixed exposure, compare plain **White**,
   **Red** and **Yellow** on a sharp letter and a blank margin.
   What colour do you actually see for each? Check the margin for
   a tint and press Fn to confirm that the marks disappear immediately.
   If the colours are wrong, faint or absent, report both results.
2. Pan across the same text at the same speed. Does Red follow as
   smoothly as White? How about Yellow? If it stalls, stop the test.
3. In Custom Menu D → Peaking Settings, show the help as you did
   for White. Highlight **Red**, **Yellow Low** and **Red High**.
   Check for “The subject outline will appear red when peaking is
   running.” or the corresponding yellow sentence. Check for a
   missing last word or clipped letters. White and Black should
   still have their original help.

## Remaining checks if not already done

1. Keep focus and exposure fixed. Include fine print or fabric and
   a faint edge. Compare Low → Normal → High for Red, Yellow, White
   and Black. Look for progressively more weak edges, unchanged
   colour and a usable background. Compare White and Black Normal
   with the pre-update view. Pan across dense detail and check for lag.
2. Select Yellow High, highlight another choice and press MENU.
   Check Yellow High remains. Power off and start normally. Check
   the selection, Fn assignment, Picture Mode, variant and aspect.
3. With a compatible lens, enable A → MF Assist → Peaking. Turn
   the focus ring in MF. Check activation, timeout, magnification,
   half-press and release. Try a non-default crop and check its borders.
4. Return to Natural and 4:3. Take two RAW+JPEG pairs of the same
   scene, first with peaking off and then with Red active. Check
   playback, return to live view and check both files saved each time.
   Keep all four originals for inspection. No outlines should be
   recorded. Report the filenames and any difference in responsiveness.

Before returning to older firmware, select plain **White** and turn
peaking off. Older firmware only understands plain White and Black.
Restore your original button and assist settings. Any rollback or
further card write needs separate authorisation.
