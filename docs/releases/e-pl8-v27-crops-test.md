# E-PL8 2.7 crop trials

## Right-hand badge after OK on the aspect tile

`builds/e-pl8-v27-crops-film-2.json` pins SHA-256
`f671ed6963680e9ded0307a44f93a15c82b70e0dc3a35bf2cab6347af38af5ae`.
The parent is the [camera-tested six-look build with stock Fn](e-pl8-v27-film-test.md).

The owner's photos show 3:4 on the right above the choices, but an
empty black rectangle for 2:1 despite the correct highlight and
4608×2304 readout. The emulator reproduced this only after pressing OK
on the Super Control Panel tile. The full Live Control sidebar uses a
different lookup and already worked.

At MAIN `+9b274f` the direct selector searches five 16-byte records at
`+cc2670`. On a match it reads the one-based image number at `+9b2793`.
The 3:4 path reads the third icon at `+c5ecd8`; the four additions miss
the lookup. The trial copies the original records and icon list to
`+e7e00` and `+e7e90`, appends IDs 5, 6, 8 and 7 using existing normal
icons `f02`–`f05`, then redirects the two descriptors. Only 302 decoded
MAIN bytes differ, all data. The two other blocks match the parent.

In M, all five original selector frames matched the parent pixel for
pixel. On each added ratio the only changed pixels were inside the
45×29 box at (574,261) on the 720×480 guest LCD. Each badge matched
the highlighted ratio. XPN wrapped to the original 4:3 frame. Both
native startup runs (no card and blank card) matched the parent's
7,301 ms snapshot, then processed 229 frames by 10,482 ms after
`MENU MENU HALF FN WAIT FN WAIT OK WAIT`.

```sh
python3 -I tools/fetch.py e-pl8
python3 -I tools/epl8_crop_badge.py
python3 -I tools/make.py builds/e-pl8-v27-crops-film-2.json
python3 -I tools/test_epl8_crops.py CropTrials.test_direct_badge
node --test --test-name-pattern='Direct aspect badge' emulator/epl8/boot.test.mjs
```

Skip the generator for the pinned spec. It checks E126 1.1 and the
exact stock-Fn film spec. Make verifies the expected stock bytes, free
space, final digest and replay. No assembler is needed.

**Camera result:** The owner confirmed normal startup and the corrected
badges, then reported a separate problem: with a crop saved, live view
looks squashed for a split second at power-on before correcting itself.
This happens before taking a picture, not during immediate review.

**Badge check:** Open the Super Control Panel, highlight Image Aspect
and press OK again. Move from 3:4 through 5:4, 2:1, 21:9 and XPN, then
wrap to 4:3. Check the single right-hand icon against the highlighted
bottom choice. Confirm with OK and reopen. No need to repeat the film
series for this display-only change.

### Brief distortion on power-up

With the original emulator fixture, the firmware calculated the still
rectangle at 95.82 and 221.80 ms. The lab restored saved settings at
221.83 ms (TAKE 25). Even unmodified 1.1 with 16:9 saved therefore
reported 4:3 until a menu restart. This does not reproduce the camera
symptom, which clears without input.

The native lab now restores settings before the first calculation.
The first comparison at MAIN `+4d3f16` reported 640×326 for stock
16:9 and 640×214 for XPN. On XPN, the guest read the 650×240 ratio
pair, 320×118 half-size rectangle and 640×236 face area before that
comparison. On the badge build, nine separate restarts with the aspect
set in both banks returned the expected dimensions for every ratio at
the first comparison and again after 61 frames. In particular, 2:1
started at 640×290 and 21:9 at 640×248.

For XPN, `Update_Through` wrote 640×214 at RAM `6072e902/04` at
95.84 ms. `Start_Through` saw 640×214 at 195.83 ms and both rotating
records at `+4d3ee3` agreed at 229.93 ms. Stock 16:9 followed the
same sequence at 640×326. The lab does not supply real sensor frames,
so these checks cannot rule out distortion on the physical display.

```sh
node --test --test-name-pattern='First native crop' emulator/epl8/boot.test.mjs
```

On the same firmware, aim at a circular object. Power on with the
affected ratio saved, then repeat with 16:9. Leave the buttons alone.
Record the ratio and whether the shape changes before or after the
black bars appear. A slow-motion phone clip can separate the first
image from the later overlay.

## Crop baseline

**Trial 4 passed the immediate review check on camera.** After the
[direct Fn trial](e-pl8-v27-fn-test.md) failed, the owner reinstalled
the verified Trial 4 image and confirmed normal operation. Trial 3 had
already passed live framing, the overlay menu and playback.

## Display trial 4: immediate photo review

`builds/e-pl8-v27-crops-display-4.json` pins the updater to SHA-256
`51e32839524e3fe57ff212896e3cbc8867734b8b0ef36025a14b725dc257c887`.
The local file is `build/e-pl8-v27-crops-display-4/card/DCOLYMP/E1269999.BIN`.

```sh
python3 -I tools/fetch.py e-pl8
python3 -I tools/epl8_crop_review.py
python3 -I tools/make.py builds/e-pl8-v27-crops-display-4.json
python3 -I tools/test_epl8_crops.py CropTrials.test_review_trial
node --test --test-name-pattern=E126 emulator/check_pen.test.mjs
```

Build trial 3 first for the comparison test. `calculateRecViewArea`
at MAIN `+73f3fd` calls `+73fa4d`. The normal creation path calls
`+73f3b6` at `+73fc89`, which also calls `+73fb2f`. Both routines
read setting 270 and still used 6:5 for XPN. The new dispatches at
`+73fa75` and `+73fb48` read the live width and height at `+7243e4`
after the native bounds checks. Only 22 decoded bytes differ from trial 3.

The emulator supplied setting values and a 4:3 display aspect. On a
640×480 input both guest routines returned the following dimensions:

| Selection | Trial 3 | Trial 4 |
|---|---|---|
| 5:4 | 600×480 | 600×480 |
| 2:1 | 560×480 | 640×320 |
| 21:9 | 640×457 | 640×274 |
| XPN | 576×480 | 640×236 |

The five original ratios, fallback IDs 0, 10 and 255 and setting 10's
value-4 override kept their previous results. These are guest calculations
before drawing. The emulator does not complete a physical exposure.

### Camera result, 27 December 2026

After installing the verified trial 4 updater, the owner confirmed that
the immediate preview now works. The previous report and sample files
were for XPN. The confirmation did not list every ratio tested. Check
the other ratios during the Fn trial, including 5:4 preview and playback.
The 2:1 size series, film-look checks and 21:9 peaking edges still need
separate evidence.

On the returned card, `PC270227`–`PC270229` each had a 4608×1704 JPEG
and a 4640×3472 ORF with MakerNote frame `(0,876,4607,2579)`. The files
confirm centred XPN crops. The installed build at each exposure is
unknown, so these files do not establish a film rendering result.

The returned card matched trial 4. `_C270223`–`_C270225` had 4608×1704
JPEGs and ORF bounds `(0,876,4607,2579)` for XPN. `_C270226` had a
4608×2304 JPEG and ORF bounds `(0,576,4607,2879)` for 2:1.

### Repeat the camera check

Set Rec View to five seconds. In the same mode and Large JPEG + RAW
setting, photograph a circle or grid in 4:3, 16:9, XPN, 21:9, 2:1 and
5:4. Compare the subject's proportions and visible edges in live view,
immediate review and playback. If they differ, photograph the LCD during
the five seconds and again in playback for the same shot. Keep the files.

## Display trial 3: Super Control Panel and live framing

`builds/e-pl8-v27-crops-display-3.json` pins the crop-only updater to
`1fd71f53815f9edc6c85fe3ab2b18e49412e0c8f3a2bea1a2bb0a3e7a52dd30f`.
The file is `build/e-pl8-v27-crops-display-3/card/DCOLYMP/E1269999.BIN`.

```sh
python3 -I tools/fetch.py e-pl8
python3 -I tools/epl8_crop_panel.py  # regenerate from the pinned display-2 spec
python3 -I tools/make.py builds/e-pl8-v27-crops-display-3.json
python3 -I tools/test_epl8_crops.py CropTrials.test_panel_trial
node emulator/epl8/boot.mjs build/panel.png --candidate e-pl8-v27-crops-display-3 --card blank MENU DOWN DOWN DOWN RIGHT DOWN DOWN DOWN RIGHT DOWN DOWN RIGHT DOWN RIGHT DOWN OK MENU MENU MENU MENU OK DOWN DOWN LEFT LEFT LEFT INFO WAIT
node emulator/epl8/boot.mjs build/through.png --candidate e-pl8-v27-crops-display-3 --native --card blank MENU MENU HALF OK DOWN DOWN RIGHT RIGHT RIGHT RIGHT RIGHT RIGHT RIGHT RIGHT OK WAIT
node --test --test-name-pattern='[Cc]rop panel' emulator/epl8/boot.test.mjs
```

The grid is separate from the strip. In trial 2 the guest passed ID 6
to `+9b7c2b` with only five records at `+cbf108`. Both banks kept ID 6
but the grid showed 4:3. The grid subtracts two from the display code
at `+96aead` and `+96a558`. The new lookup uses the nine shooting
codes at `+ee100`. The descriptor at `+c29b81` now has nine entries
in grid order. IDs `f0a`–`f0d` use cut-out digits so the firmware can
change the tile colour. The pointer array starts 16 bytes earlier at
`+e7ff0`. The original strip images and all capture edits stay in place.

The still-image branch of `+724330` reads setting 270 via `+723bd5`.
Trial 2 still used 560×480, 576×480 and 672×480 for IDs 6, 7 and 8.
Trial 3 replaces that switch with a bounded pair lookup at `+7243d3`.
The guest scales to the current display, rounds down to even dimensions
and sends them to `api_tft_Update_Through`. The movie fields are separate.
`live.through` reports `[id, centreX, centreY, width, height]` read from
the guest's frame comparison at `+4d3f16`. These are internal coordinates,
not a 720×480 screenshot. The separate 640×480 face rectangles and
inclusive limits at `+5e1bfc` now agree with the wide crops.

The pinned trial booted for 40 frames without a card. With a blank card
the guest processed 357 frames through the sequence above. Its centre
stayed at (320,218). In selector order the dimensions were 640×436,
640×326, 640×386, 480×436, 360×436, 600×436, 640×290, 640×248 and
640×214. XPN stayed at 640×214 after OK and WAIT. The guest drew all
four new grid labels in both states in M. With only the grid enabled
and ID 6 seeded in both saved banks, the first OK after restart showed
2:1 with ISO highlighted.

### Camera result, 27 December 2026

The card updater matched trial 3. The owner confirmed live preview,
the overlay menu and playback, and reported a squashed immediate review.
The three new pairs `_C270220`–`_C270222` are all XPN. Each JPEG
decoded at 4608×1704. Each ORF retained a 4640×3472 array and the
centred inclusive crop `(0,876,4607,2579)`. Matching landmarks against
the RAW samples gave horizontal and vertical scales within 0.6% of
unity. Each embedded 1920×712 JPEG preview matched its resized main
image within 0.1% on both axes (87, 111 and 823 inliers). The 160×120
JPEG thumbnails used 160×59 picture areas. The files do not capture
the transient LCD image. Other ratios and AF alignment need camera checks.

### Camera checks

1. Start in 4:3 with a charged battery and the tested stock recovery file
   available. Verify the updater hash. Stop if the body fails to start.
2. In Custom Menu D → Control Settings → P/A/S/M, enable both Live
   Control and LV Super Control Panel. In P, A, S or M, press OK, choose
   2:1 in the strip, then INFO. Check the highlighted grid tile and move
   up one row. Both states should say 2:1. Repeat for the other additions
   and five originals. Check XPN after powering off and back on.
3. Aim at a fixed grid. Compare 4:3, stock 16:9, 2:1, 21:9 and XPN
   without moving the camera. The top and bottom bars should deepen
   each time. Expect narrow side bars for 5:4. Check the frame both
   during selection and after closing OK. Compare AF at the edges,
   playback and the saved Large JPEG + ORF. Return to 4:3.

## Display trial 2: camera booted, preview and grid failed

The owner's photos show the new boxes and highlights, but XPN and
21:9 still showed a full-height scene. Stock 3:4 showed side masks.
The owner also reported that new ratios showed 4:3 in the Super Control
Panel. The 320×240 checks below did not cover either failure.

`builds/e-pl8-v27-crops-display-2.json` pins the new crop-only trial to
`bfb6a771109c30d02d567f1d5d390a00f702302f6ba31a0ee47177cc8f0077d4`.
The local card file is `build/e-pl8-v27-crops-display-2/card/DCOLYMP/E1269999.BIN`.
It combines the boxed icons below with three corrected framing records.
The JPEG size tables, 448×288 geometry, reset prefix and remaining capture
code match the previous combined image. There are no film or battery hooks.

The first display trial (`264eb1e49aa8`, superseded) drew restored XPN
at 215 ms but hid it at 253 ms when the guest selected the alternate
four-entry map at `+9c81c4`. Opening and closing OK restored it. Trial 2
changes only two pointers and a count. The alternate layout reads the same
extended maps starting at the second entry, preserving its omission of 4:3.

```sh
python3 -I tools/fetch.py e-pl8
python3 -I tools/epl8_crop_display.py  # optional: regenerate the spec from the combined crop spec
python3 -I tools/make.py builds/e-pl8-v27-crops-display-2.json
node emulator/epl8/boot.mjs build/display.png --candidate e-pl8-v27-crops-display-2 --card blank OK DOWN DOWN LEFT OK OK WAIT UP OK OK WAIT
node emulator/epl8/boot.mjs build/display-native.png --candidate e-pl8-v27-crops-display-2 --native --card blank OK DOWN DOWN LEFT OK MENU MENU HALF
node --test --test-name-pattern='Pinned crop display' emulator/epl8/boot.test.mjs
```

The rebuilt file, without the lab flag, reproduced all four selected and
shooting icons, including XPN on the inactive row. The XPN test saves and
restores both banks through the guest session. Changing only the aspect byte
in each bank for the other three ratios also gave identical shooting-icon
pixels before opening OK and after closing it. All nine 320×240 checks
passed. The native lab reached 40 frames without a card and 98 after a
menu restart with a blank card. During the in-memory trial the table and
bitmaps matched the decoded bytes through both RAM aliases at each sampled
frame. The lab shares memory between aliases. It cannot prove physical
cache behaviour, boot or letterboxing.

### Camera checks for this image

1. Start at 4:3. Check the card updater against the new hash. Keep the
   tested official 1.1 recovery available. Stop on any startup problem.
2. Press OK and select Image Aspect. Check the five stock ratios, then
   5:4, 2:1, 21:9 and XPN. Expect light boxes and a highlighted selection.
   Close with OK, check the shooting icon, reopen, move one row up and
   close and reopen again. The sidebar must still show the saved ratio.
3. On a fixed grid, compare 4:3 and 16:9 with all four additions. Expect
   narrow side margins at 5:4 and progressively deeper top and bottom
   margins at 2:1, 21:9 and XPN. Check AF near each edge. Photograph the
   LCD with and without OK and keep a Large JPEG + ORF pair per ratio.
4. Power cycle with XPN selected. Check the first shooting screen before
   pressing OK, then the sidebar, saved files and playback. Return to 4:3.
   The remaining size, portrait and ART checks below still apply.

## Combined camera results, 27 December 2026

The E-PL8 card's `DCOLYMP/E1269999.BIN` matched `builds/e-pl8-v27-crops.json`,
SHA-256 `92f00c3caff19313db431164a5386dc791ea72f3c04ae27148b4330692373af3`.
Each row is a JPEG/ORF pair with matching capture times. Coordinates are
inclusive, relative to the 4608×3456 active area.

| Pair | Selection | Decoded JPEG | ORF crop (left, top, right, bottom) |
|---|---|---|---|
| `_C270216` | 5:4 | 4320×3456 | 144, 0, 4463, 3455 |
| `_C270217` | 2:1 | 4608×2304 | 0, 576, 4607, 2879 |
| `_C270218` | 21:9 | 4608×1976 | 0, 740, 4607, 2715 |
| `_C270219` | XPN 65:24 | 4608×1704 | 0, 876, 4607, 2579 |

Pillow decoded each JPEG at its EXIF dimensions. LibRaw decoded each full
4640×3472 sensor array. Olympus ImageProcessing tag `0x1113` gives the
centred ORF bounds above and the full output rectangle in each JPEG.
Matching image features between each JPEG and its active RAW area gave
37–63 inliers per pair, with estimated scale within 0.2% of unity and
centre error under three pixels per axis. The 3200×2400 previews embedded
in the ORFs are 4:3; these files do not establish how playback frames them.

## OK overlay and shooting icons

The owner reported missing white boxes and a missing selected ratio. In the
combined trial the guest drew plain text for all four additions. With XPN
saved in both banks, the shooting display had an empty space and Live
Control could briefly show 4:3 when reopened on another row. Repeating
the same sequence with a 400 ms wait on the original image produced
unboxed XPN on that row. The saved ratio remained 7. This does not
establish a persistent 4:3 fallback. The original selector pixel checks
covered the focused row only.

The lab switch `--trial-crop-icons` applies an in-memory experiment to the
pinned combined trial. The firmware draws the boxes and selected highlights.
It uses two icon sizes (50×38 normal, 64×48 selected) and a separate
shooting element. The lab copies the full B1 icon pointer table at `+453514`
to MAIN `+e8000` and redirects B1 `+7f0`. The new IDs `f02`–`f09` follow
the original entries. MAIN `+9c8195` and `+9c81a0` select two shooting
maps. The switch at `+961a7d` converts display codes to indices in the
icon records referenced by `+c1a148`. Extending only the Live Control
records left the shooting screen blank.

```sh
node emulator/epl8/boot.mjs build/icons.png --candidate e-pl8-v27-crops --trial-crop-icons --card blank OK DOWN DOWN LEFT OK OK WAIT UP OK OK WAIT
node --test --test-name-pattern='Trial crop icons|Icon experiment|Normal and selected' emulator/epl8/crop-icons.test.mjs emulator/epl8/boot.test.mjs
```

The first OK after selecting XPN closes the overlay. The next opens it.
`WAIT` advances 400 ms without a key because the first sampled frame can
still show 4:3. The test checks all four shooting icons and the settled
selector pixels, then separately checks the XPN sidebar with drive selected.
Stock 16:9 retained its shooting pixels in the manual comparison. The flag
only changes decoded memory. The separate display trial above packages
those edits. Physical ownership of the table space remains unverified.

### Additional 320×240 path

The native lab stops the initial stream at frame 59. In the stock lab run
`OK DOWN DOWN RIGHT OK MENU MENU HALF` restarted the stream with ID 3.
CPU reads from MAIN +`5ec3c4 + 10*id` at +`4cc38f/4cc39c` and
+`4cc25b/4cc269/4cc276` supplied 320×180 at (0,30). Replacing RIGHT
with LEFT on the combined trial selected XPN but returned 288×240 at
(16,0), the original 6:5 framing. The separate 448×288 routine wasn't
observed during the selection trace. The grey lab compositor cannot
establish whether the LCD uses this rectangle directly.

Changing only the three rows in emulated RAM after boot made the running
guest read 320×118 at (0,61) for XPN, 320×138 at (0,51) for 21:9 and
320×160 at (0,40) for 2:1. The last two used `OK DOWN DOWN LEFT LEFT OK
MENU MENU HALF OK LEFT OK` from startup. This confirms which rows the guest
uses. The experiment did not generate firmware or test saved photos.

`node emulator/check_pen.mjs 126 --check-framing < decoded-main.bin`
executes both 320×240 lookups for all nine IDs. Stock and the single
5:4 trial pass. The combined trial fails on ID 6 (280×240), 7 (288×240)
and 8 (320×228). Without the flag the runner reports mismatches on
stderr so historical builds remain reproducible. `--json` includes
`framing` separately from the original `crops` size and window fixture.

**Development images only.** Test the [label probe](../specs/issue-208-epl8-flash-test.md)
first. The crop trials are separate from that probe and contain no other
2.7 features. The menu numbers below are not measurements of captured files.

| Trial | Image Aspect | Large | Emulated window (448×288 canvas) |
|---|---|---|---|
| `54` | 5:4 | 4320×3456 | 420×288 at 14,0 |
| `21` | 2:1 | 4608×2304 | 448×192 at 0,48 |
| `219` | 21:9 | 4608×1976 | 448×164 at 0,62 |
| `xpn` | 65:24 | 4608×1704 | 448×141 at 0,73 |
| `crops` | All four, following the five stock choices | As above | As above |

## What changed

Setting 270 now points to an extended byte list at MAIN +0x37cd40.
The summary and picker have separate counts and label records. Their
extended tables at +0xd20100 copy the stock entries and add ASCII labels,
full RAW dimensions and eight size strings. The guest uses these strings
in Shooting Menu 1. Editing settings 511/512 are unchanged.

Live Control uses a separate size lookup at +0xa16d02. The first trials
at `6ef5a9d` left its outputs unset for the new IDs. XPN displayed
19712×24595. Do not use those images. The revised lookup reads eight
extended rows at +0x37cd50 after the ID list. The sidebar and bottom
strip share the extended label tables. `OK DOWN DOWN LEFT` now shows
XPN and 4608×1704 on the combined trial.

5:4 uses the original slot 5. The wide trials change slots 6, 8 and 7.
At +0x4e10c4 the code reads the aspect ID from a2 and selects the native
height path for stock wide IDs 2, 3, 8 and the added wide slots. The size
tables use the 4:3 widths and nearest eight lines (two for the thumbnail).
Unused sizes, including column 21, remain zero. The movie row stays stock.
The shooting HUD outside Live Control uses the separate path above.
Playback, actual masks and file sizes other than Large still need checks.

## Reproduce in the emulator

After building the images, run:

```sh
python3 -I tools/test_epl8_crops.py
node --test emulator/check_pen.test.mjs
node --test emulator/epl8/boot.test.mjs
node emulator/epl8/boot.mjs build/aspect.png --candidate e-pl8-v27-crops --card blank MENU RIGHT DOWN DOWN DOWN DOWN RIGHT UP
```

The picker opens at 4:3. UP wraps to 65:24, then 21:9, 2:1, 5:4 and
stock 3:4. The regression compares pixels including the displayed sizes.
For one trial, replace `crops` with its suffix. To check the saved value,
append `OK MENU --save-settings build/aspect.banks` using a new filename,
then restart with the same candidate, `--card blank --settings build/aspect.banks MENU`.
The 65:24 selection survived this restart with ID 7 in both settings banks.

## Original trials: remaining camera checks

1. After a successful flash probe and a confirmed stock return path, start
   with an individual trial, the camera on 4:3 and a fully charged battery.
   Confirm the file on the card matches the pin in the issue spec.
2. Check all five original options and the new ratio in Shooting Menu 1
   and Live Control. Confirm, power cycle and check both surfaces. Stop on
   missing labels, lockup, errors or a wrong selection.
3. On a fixed grid compare preview, AF points, peaking borders, saved JPEG
   and playback. Check all eight sizes. Keep a paired ORF and check its
   full sensor area and crop metadata. Repeat in portrait and with ART.
4. Return to 4:3 before changing firmware. Repeat on the combined trial
   only after individual results. Record the body, hash, files and failures.
