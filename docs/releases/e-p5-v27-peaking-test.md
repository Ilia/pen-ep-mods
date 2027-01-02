# E-P5 BODY 2.D · White peaking brightness and motion check

**BODY 2.C camera result:** Red looked fine and Fn worked as expected.
White still showed the dark overlay.

**BODY 2.D** uses the same live timing and brightness for White as for
Red and Yellow at all three levels. White keeps its native outline mask.
Black retains the Olympus behaviour. Only the camera can show how easy
it is to see white outlines against a brighter background.

This is a standalone peaking trial. It uses the original Olympus ART
effects. The BODY 1.Y films and `LOOKS` overrides will be unavailable
during the trial. Leave the recipe files alone.

## Before updating

1. Charge the battery. Note the current settings, Fn assignment and
   MF Assist state. Choose Natural, 4:3, single shot and RAW+JPEG.
   Check playback, live view and autofocus.
2. Keep Peaking assigned to Fn (Custom Menu B → Button Function).
   Before updating, pan slowly across a page of text using plain
   White, then turn peaking off. If possible, film the screen with a phone
   so you can compare the same movement after updating.
3. Only after the owner authorises the SD write, use
   `build/e-p5-v27-edges/card/DCOLYMP/E1089999.BIN` as
   `DCOLYMP/E1089999.BIN`. Check existing files first, verify the
   updater after a read-only remount and eject.

| Updater | SHA-256 |
|---|---|
| Peaking update 2.D | `56b04694bcc60bd3f5281bff4e71d02caad6246858b7686d2bc97ebc954e455c` |
| Previous peaking trial 2.C | `f8266266db9aead8a238aef26dbf9903da0211cd2a3b5a46afff087b81d9dc29` |
| Previous peaking trial 2.B | `b2e981e622f50805507c9c8b9d49e897b2be62ccdfdcbe888dea366a88b95692` |
| Previous peaking trial 2.A | `b595c4f09541c4d4226725df737265ef478d80cb82e9dcccbb26dab4d87ca348` |
| Previous peaking trial 1.Z | `c5325966cfdb58675ecb1d89cf9a1e428d2c97f34f0f92b430df7ec9de439943` |
| Previous 1.Y | `daeaeae72051ed1db70b1316d066f516790484a2a547d695a7f6bccb8db10717` |
| Olympus 1.8 | `cc59a4e13b3bf6c46405bd396975cb9c93a7634b7a4a36822259b1fc498b5cfd` |

Insert the card with power off. Hold OK and switch on. Wait for the
steady front lamp followed by the regular completion blink. If the
blink is rapid or completion is unclear, keep power connected and
report the pattern. After completion, switch off, wait five seconds,
release OK and start normally. Check BODY **2.D**, retained settings,
Fn, autofocus, live view and playback.

## Start with one page of text

1. Lock exposure and focus. Choose **White** and toggle Fn while looking
   at a blank margin and a grey area. Does the background stay as bright
   as Off? Are the outlines still easy to see on light and dark detail?
2. Pan across the text and toggle Fn. Compare **White** directly with
   **Off**, then compare with **Red**. Check for lag, freezes, broken
   frames and any delay switching off. Stop if the display stalls.
   Check **Yellow** too if you have not tried it since the timing change.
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
   scene, first with peaking off and then with White active. Check
   playback, return to live view and check both files saved each time.
   Keep all four originals for inspection. No outlines should be
   recorded. Report the filenames and any difference in responsiveness.

Before returning to older firmware, select plain **White** and turn
peaking off. Older firmware only understands plain White and Black.
Restore your original button and assist settings. Any rollback or
further card write needs separate authorisation.
