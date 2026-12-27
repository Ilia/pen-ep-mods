# E-P3 2.7: combined camera checks

**Emulator only.** The next camera check is the data-only probe.
Before considering a combined image, verify the
extended reset copy on both cold start and restart with the data-only
[P1 probe](../specs/issue-138-e-p3-baseline-site-map.md#8-new-build-spec-probe-tests)
(BODY **1.P**), then match the
candidate hash to the image that passed the combined emulator checks.
The probe cannot establish card timing, task stack headroom or cache
visibility for the SD reader.
No camera result is recorded here.

On 28 December the **unpinned** combined image passed all 21 emulator
replays, 10/10 boot and updater checks and 77/77 live checks. Its
SHA-256 is `15818364612284a2136d85222a24190acfde8838e0779fabbe89f1c5042c2790`.
This identifies the local emulator result. **Do not flash combined 2.7.**

On the camera-tested 1.7 base, the Firmware screen allocates 936 bytes
at `0x6F0027AC` and writes the value at offset 928. The proposed `1.P1`
needs ten bytes including the UTF-16 terminator. Use `%X.P` at
`0x6EA7F000` instead: `1.P` and `2.7` each fit in eight bytes.

Use English. Start with the standard controls, Natural, 4:3, single
frame, IS OFF and a charged battery. Keep IS OFF on a body with a faulty
stabiliser. Save the card's existing `LOOKS` folder on the computer and
start without it. Keep the photos. Use Large JPEG + RAW and record the
first filename of each group so that the files can be matched to the
settings later.

## Startup and controls

1. Check **Setup → Firmware → BODY 2.7**. Record the other component
   versions and compare them with stock. Stop if startup or the BODY
   line is wrong. The label alone does not verify the rest of the build.
2. Before changing the default assignments, point the camera at a
   steady light in M. Keep the shutter speed, aperture and ISO fixed.
   Open the Fn1 panel, press Fn2, move right then left and half-press.
   Open and close MENU. Repeat Fn1, Fn2 and half-press. Check Fn2 on
   its own and leave with a half-press. Repeat with Fn1. Stop if either
   button blanks the display and the camera stops responding. Record
   the button, assignment and layout. Compare the exposure scale with
   stock, including the sign and value after the panel closes.
   In P, assign **Picture Mode** to Fn1 and **Image Aspect** to Fn2.
   Select a look with Fn1, then select Natural again. Try OK, MENU and
   half-press to leave the picker. Swap the assignments. Check the
   original button functions are still available and the movie button
   has not changed. Repeat with Live Control and the Super Control
   Panel. One press must open Picture Mode choices. A highlighted tile
   alone fails. First leave the cursor on Image Aspect or ISO. Press
   Fn twice, leaving the choices each time. RIGHT must change Picture
   Mode, and ordinary OK must reopen the previous row or tile.
3. Open the aspect list from the menu, Live Control and the Super Control
   Panel. Check the digits on both highlighted and unselected tiles.
   Cycle both ways through the ends. Check a single Fn press takes
   one step in P/A/S/M. Try it with the shutter half down, in ART, iAUTO,
   SCN, movie, playback and a menu. None should advance the aspect.
4. Save a shot at each ratio. Include edge detail and a centred target.
   Check the boxed ratio icon, masks, AF box and touch position. Compare
   a circle in live view, the immediate post-shot display and playback
   separately. Check zoom. Repeat with the film label and zebra enabled
   and look for marks left in the previous crop.
   Repeat XPN and 21:9 with multiple exposure if available. Compare the
   shape of the circle during the intermediate review and in the final
   image. Opening and leaving a control without a change must keep the frame.
   Leave 5:4 selected and power-cycle. Check the frame and both swapped
   assignments before pressing OK.

| Order | 4:3 | 16:9 | 3:2 | 6:6 | 3:4 | 5:4 | 2:1 | 21:9 | XPN |
|---|---|---|---|---|---|---|---|---|---|
| Large JPEG | 4032×3024 | 4032×2272 | 4032×2688 | 3024×3024 | 2272×3024 | 3776×3024 | 4032×2016 | 4032×1728 | 4032×1488 |

## Focus, exposure and live display

1. Select a particular eye in Custom A. Check that the icon, Live
   Control and Custom A agree. Change S-AF to MF with a face in frame.
   Expect OFF, a grey row, no face box and no editable eye selection.
   In Live Control try RIGHT and OK. In Custom A check whether the
   cursor skips the grey row in both directions. Do not edit the
   adjacent setting. Return to AF and verify the same eye is selected.
   Repeat for the other eye, nearest eye, face only and Off. Compare
   S-AF+MF and C-AF with stock. Check a spare Myset saved and recalled
   in MF preserves the original eye choice on returning to AF.
2. In A turn on FOCUS METER and PEAKING. Try Red, Yellow and White,
   then Low, Normal and High on the same detail. Check the relative bar
   and corners while focusing, then a flat wall and a crop border.
   Neither aid should remain in AF. Check native MF Assist and zoom.
   Power off in MF with peaking enabled. After a cold start, move a
   sharp edge across the frame before touching any controls. Check
   that the marks follow the edge, the meter responds and Face Priority
   still shows OFF. Return to AF and check the saved eye and AF box.
3. In D turn on ZEBRA, FILM NAME and BATTERY %. Move a bright detail
   through focus. Magenta takes priority over a coincident edge in MF
   and still appears in AF. Try all levels and Off. Check the percentage
   near the upper left at startup and after MENU. If a native low
   battery warning appears, it should take priority.
4. Cycle INFO including Image only, open Live Control, MENU and playback,
   then return to shooting. Look for stuck marks, an obscured label or
   damage to the green or orange AF boxes. Repeat after sleep and restart.
5. Check [MIN SHUTTER](../specs/issue-201-e-p3-min-shutter.md#camera-checks)
   beside ISO-Auto in E. Compare A and P with stock under falling light.
   Record focal length and the Auto ISO ceiling. X-Sync stays in F. Check
   cancellation, both list ends and the saved speed after a real power-off.
6. On a working stabiliser only, compare IS OFF and I.S. 1/2/3 with
   stock after restart. Record any blink, error or unexpected movement.

## Looks and files

1. At 4:3 compare ART 1–6 in the Picture Mode picker and on the ART dial:
   LEICA M, PRO-MIST, ORANGE & TEAL, EVERYTHING, TRI-X 400 and CINE 800.
   Check the label, preview and a single shot of each. Check Natural
   and an unmodified ART slot as controls.
2. Select sequential drive where stock allows it. Take a short burst in
   each slot. In ART 6 release promptly once and hold HALF through the
   end of the burst once. Check review, return to live view, first MENU
   press and every file. Record save times and any missed input.
3. Power off. Put six known [LUT1 files](../specs/issue-202-e-p3-sd-looks.md)
   in `LOOKS/ART1.LUT` through `ART6.LUT`. Use distinctive names and
   matched vignette gains in 2, 5 and 6. Restart. Record whether the
   custom names appear on first entering shooting. A late reader should
   leave all built-ins selected for that boot. Record that as a missed
   load. Names must not change when reopening MENU or after HALF.
   Check names, captures and corners on a flat subject at L/M/S.
   Alternate slots 2, 5 and 6
   for 20 shots. No darkened preview, stale effect or mixed-up name.
4. Restart with ART 6 selected and its file absent. Expect CINE 800 and
   the stored camera settings, with the other custom slots intact.
   Check a short movie, playback, zoom and a redeveloped RAW file.
5. On the computer check JPEG dimensions and the full-frame ORFs. For
   XPN the ORF should report `AspectRatio` 7,1 and `AspectFrame`
   (0,768,4031,2255) within the 4032×3024 active area. For 21:9 expect
   8,1 and (0,648,4031,2375). Open the files and check the actual detail
   at the edges. The emulator does not encode the sensor image.
6. Compare `ImageDescription` in each JPEG/ORF pair against the active
   name. Test an owner description separately: it should survive both
   outputs. Include a bracket where the selected Picture Mode differs
   from the shot. Check RAW `0x052F` even if `0x0529` is clear. Compare
   the WB, matrix, colour wheels and gains in `ImageProcessing/0x0635`
   with the supplied look. A correct name alone can hide stale colour
   data.

Restore the original `LOOKS` folder. Before returning to older firmware,
set Natural, 4:3, stock button assignments and IS OFF. Check any Mysets
that could recall new values.
