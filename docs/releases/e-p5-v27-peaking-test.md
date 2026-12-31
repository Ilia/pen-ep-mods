# E-P5 BODY 1.Z · focus peaking camera check

**One update, one target.** Start with Red on a plain surface next to
sharp black text. Stop if the whole picture changes colour, edges stay
white, the image stalls or Fn cannot turn peaking off. Report what you
see before trying another build.

This is a standalone peaking trial. It uses the original Olympus ART
effects. The BODY 1.Y films and `LOOKS` overrides will be unavailable
during the trial. Leave the recipe files alone.

## Before updating

1. Charge the battery. Note the current settings, Fn assignment and
   MF Assist state. Choose Natural, 4:3, single shot and RAW+JPEG.
   Check playback, live view and autofocus.
2. In Custom Menu B → Button Function assign Peaking to Fn. In D →
   Peaking Settings, compare White and Black on the same text and
   blank margin. Leave White selected and peaking off. If possible
   take a phone photo of the display for comparison.
3. Only after the owner authorises the SD write, use
   `build/e-p5-v27-edges/card/DCOLYMP/E1089999.BIN` as
   `DCOLYMP/E1089999.BIN`. Check existing files first, verify the
   updater after a read-only remount and eject. Older experiments
   also display 1.Z. Use the digest to identify the file.

| Updater | SHA-256 |
|---|---|
| Peaking trial 1.Z | `c5325966cfdb58675ecb1d89cf9a1e428d2c97f34f0f92b430df7ec9de439943` |
| Previous 1.Y | `daeaeae72051ed1db70b1316d066f516790484a2a547d695a7f6bccb8db10717` |
| Olympus 1.8 | `cc59a4e13b3bf6c46405bd396975cb9c93a7634b7a4a36822259b1fc498b5cfd` |

Insert the card with power off. Hold OK and switch on. Wait for the
steady front lamp followed by the regular completion blink. If the
blink is rapid or completion is unclear, keep power connected and
report the pattern. After completion, switch off, wait five seconds,
release OK and start normally. Check BODY **1.Z**, retained settings,
Fn, autofocus, live view and playback.

## First check: does the colour reach the screen?

Use manual focus and fixed exposure. Keep the camera still. In D →
Peaking Settings select **Red** (plain names mean Normal). Press Fn,
focus through the text and press Fn again. Look for red outlines that
follow focus, a clear blank margin and an immediate return to live
view. Repeat with **Yellow**. A short phone video of this check is
more useful than a saved photo for diagnosing a display problem.

## If both colours work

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
