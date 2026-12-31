# E-P5 BODY 1.V — twelve-slot camera check

**Expected result:** the camera remembers which ART slot you selected,
but all twelve previews and photographs look like Natural. Keep the
original ORF and JPEG files together and note the file numbers. This
diagnostic uses the five stock aspect ratios and stock ART names.

## Follow-up on the installed 1.V — completed

The [camera results](../specs/issue-319-e-p5-rendering.md#same-colour-space-follow-up--31-december-2026)
include a standard Pop Art control before the added-effect shot. Both
tracked Natural. No repeat of this series is needed.

The first series covered every slot. The controls used Adobe RGB and the
ART frames used sRGB. Keep 1.V installed. With **Natural** selected,
set **sRGB**, fixed white balance (e.g. Daylight), manual focus and
manual exposure. Use a steady support, constant light and RAW+JPEG.
Keep the same aspect throughout. In M, change only Picture Mode:

1. Natural.
2. ART 11 Key Line, default variant, Add Effects off.
3. ART 1 Pop Art II with added Soft Focus. Check that the preview stays sharp.
4. Natural again.

Restore Pop Art I and turn Add Effects off afterwards. For the separate
restart check, follow step 5 of the full sequence below. Note the file
numbers and any preview or playback issues. No new updater is needed.

## Before switching from 1.T

1. On 1.T select **4:3** and **Natural**, then restart and confirm both.
   Record the current settings. The extra 1.T ratios are absent on 1.V.
2. Have a charged battery and a verified stock 1.8 recovery image available.
   Only prepare an update card with the owner's permission. Check the
   hash of `DCOLYMP/E1089999.BIN` after a read-only remount, then eject.

   | Image | SHA-256 |
   |---|---|
   | 1.V | `47b494cab25c412b7139b85d1b9c1b0dd50a87ba7364db00b476c966787f40f1` |
   | Olympus 1.8 | `cc59a4e13b3bf6c46405bd396975cb9c93a7634b7a4a36822259b1fc498b5cfd` |

3. With power off, insert the updater. Hold OK and switch on. Wait for
   the regular completion blink after the steady front lamp. A rapid
   error blink is different. If completion is uncertain, keep power
   connected and record what happened. After confirmed completion,
   switch off, wait five seconds, release OK and remove the updater.

## One fixed scene, fourteen pairs

1. Start normally with a shooting card. Check BODY 1.V, settings,
   autofocus, live view, shutter, review and playback. Stop at any
   unexpected shutdown, freeze, black frame or damaged file.
2. Use a tripod, steady lighting and a still scene with a grey surface,
   coloured objects, fine print, a dark edge against white and texture
   in all four corners. Use **M on the dial**, fixed ISO, aperture,
   shutter speed, white balance and manual focus. Set sRGB, 4:3, Large
   RAW+JPEG, single shot, normal gradation and default picture adjustments.
   Use Picture Mode to change slots. Leave Add Effects off and choose
   the first variant where available.
3. Take the sequence below without moving the camera. Note any preview
   lag, outlines, grain, blur, tint or corner shading. Check the
   first and last shots in playback and at high magnification.

   | Order | Picture Mode |
   |---|---|
   | First | Natural |
   | ART 1–4 | Pop Art, Soft Focus, Pale&Light Color, Light Tone |
   | ART 5–8 | Grainy Film, Pin Hole, Diorama, Cross Process |
   | ART 9–12 | Gentle Sepia, Dramatic Tone, Key Line, Watercolor |
   | Last | Natural |

4. Take one extra pair with Pop Art II and Add Soft Focus. Compare it
   to the last Natural image. Check both options remain selected but
   the image stays sharp. Restore variant I and turn Add Effects off.
5. Select ART 5, open the Shooting Menu Picture Mode list, move to
   another entry, then cancel with MENU. Check ART 5 remains selected.
   Restart normally and check the slot, variant, aspect, preview and
   first picture. Check sleep/wake. Return to Natural and 4:3.
6. Keep a record of the shooting order. The diagnostic writes Natural
   into the processing record. The usual ART tags do not identify the slot.
   For a rollback use the authorised, verified stock updater and repeat
   the installation procedure. Check BODY 1.8, settings, AF and playback.

## Review

Decode both files of each pair. Check RAW signal and registration before
comparing the JPEGs. Use the two Natural frames to measure scene drift
and noise. Compare brightness, channel ratios, contrast, edge profiles,
fine texture and corner fall-off at matching RAW signal. A repeatable
slot-specific difference outside the control variation needs investigation.
Check the ORF preview separately from the full JPEG. Retain the files and
record any untested step in the [rendering spec](../specs/issue-319-e-p5-rendering.md).
