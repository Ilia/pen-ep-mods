# E-P5 BODY 1.X · Camera check

**Goal:** twelve different looks, each with the same appearance in live
view and the saved JPEG. This trial uses the five Olympus aspect ratios
and stock Fn controls. All recipes are built in. No look files are needed.

## Checked on the computer, not on a camera

On 1.W both monochrome looks saved in colour in Manual. The earlier
replay used Program. The new Manual RAW+JPEG test reproduces the fault:
the camera used the film's white balance but Natural's colour settings.
On 1.X the replay shows both colour gains at zero on Leica M and
TRI-X 400 and restored on Natural. Only the camera can show whether
they produce the intended pixels.

**Quick check on 1.W before updating:** aim at a coloured subject,
select ART 1 and compare **P** and **M** in live view and playback.
The diagnosis predicts monochrome in P but colour in M. If both save
in colour, report that before installing another image.

## Before installation

1. On BODY 1.W note your settings, select Natural, single shot and 4:3.
   Check autofocus, playback and live view. Use a charged battery.
2. Only after the owner authorises this image, prepare the updater.
   Check `DCOLYMP/E1089999.BIN` after a read-only remount and eject.
   Keep the original 1.8 recovery image available.

   | Image | SHA-256 |
   |---|---|
   | 1.X | `798e318249f90d8ca4b9451668fc7bc1eff17fa119a8de2a0537efc2afb6a5a2` |
   | Olympus 1.8 | `cc59a4e13b3bf6c46405bd396975cb9c93a7634b7a4a36822259b1fc498b5cfd` |

3. With power off, insert the updater. Hold OK and switch on. Wait for
   the steady front lamp followed by the regular completion blink. A
   rapid error blink is different. If completion is uncertain, keep
   power connected and report the lamp pattern. After completion turn
   off, wait five seconds, release OK and remove the updater.
4. Start normally with a shooting card. Check BODY 1.X, settings, AF,
   live view, shutter, review and playback. Stop if the camera freezes,
   shuts down unexpectedly, shows a black frame or produces a damaged file.

## One fixed scene

Use the same PEN-84 sheet, keeping all four corner markers in frame.
Use steady light and a tripod. Include fine text and a bright edge.
Use **M on the dial** and change **Picture Mode**. Fix ISO, aperture,
shutter speed, white balance and manual focus. Use sRGB, 4:3, Large
RAW+JPEG, single shot and normal gradation. Choose the first variant
where available and turn Add Effects off.

1. Take **Natural**, then one pair per row in order, then **Natural**
   again. Keep the framing and exposure fixed. Note the first file
   number and any changes in order. Keep both originals of every pair.
   Ordinary ART tags do not reliably identify the recipe.

   | Slot | English menu | What to look for |
   |---|---|---|
   | ART 1 | Leica M | Monochrome; stop if the JPEG still has colour |
   | ART 2 | Pro-Mist | Colour with gentle diffusion |
   | ART 3 | Orange & Teal | Warm and cool colour separation |
   | ART 4 | Everything | Strong colour separation |
   | ART 5 | TRI-X 400 | Monochrome with a different tone curve |
   | ART 6 | Cine 800 | Cooler balance; check the corners |
   | ART 7 | Portra 400 | Gentle highlights, warm midtones |
   | ART 8 | Gold 200 | Stronger warmth |
   | ART 9 | PRO 400H | Cooler, muted colours |
   | ART 10 | Kodachrome 64 | Rich colour; check shadows |
   | ART 11 | Velvia 50 | Strong saturation, no drawn outlines |
   | ART 12 | Metropolis | Muted colours, no watercolour texture |

2. Take one more ART 1 pair with variant II and added Soft Focus.
   It should match the first Leica M image, without diffusion. Verify
   both settings remain selected. Restore variant I and disable the effect.
3. Check that Leica M stays monochrome as you turn through P/A/S/M.
   Switch rapidly between the two monochromes, Pro-Mist, Velvia 50
   and Natural. Check menu spelling,
   clipping, lag and stale colours. Zoom into the saved JPEGs in playback.
4. Choose high burst in Natural, select a film and check single shot.
   Return to Natural and check that high burst returns. Repeat for low.
   In a film, the next Drive choice after single should be the 12-second
   timer. Return to single.
5. Choose ART 5. In the Shooting Menu highlight another Picture Mode
   and cancel with MENU. Check that ART 5 remains selected. Change aspect
   to 3:4, restart normally and check mode, variant, aspect and preview.
   Check sleep/wake, AF and a first shot. Return to 4:3 and Natural.

Report file numbers and preview, menu, restart or playback differences.
Compare registered RAW patches before attributing JPEG changes to the
recipe. For a rollback, use the verified stock updater with separate
authorisation and repeat the installation checks for BODY 1.8.
