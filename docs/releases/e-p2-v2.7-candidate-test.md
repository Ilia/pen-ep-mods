# E-P2 2.7 beta 1: camera test (one flash)

Card file: `build/e-p2-v27-beta1/card/DCOLYMP/E0709999.BIN` · **BODY 2.7**

SHA-256 `fcd77e99284e0c104fa0afaa04e72f102f27771c28c8dac0c31c56ea89558212` (pinned in `builds/e-p2-v27-beta1.json`, tag `e-p2-v2.7-beta1`).

**Camera results, 2026-12-26:** The stray squares disappeared when switching to the new aspect ratios.
The LCD still went black without a progress indicator during ART saves with vignettes. The photos saved and
played back correctly. The owner did not specify the individual modes or slots tested.

**Short retest over the first candidate (`4ba1020e…598c`), about ten minutes.** Both files show BODY 2.7.
Follow “Before you start” and section 1. Stop and report if a safety check fails. Then:

1. Custom Menu D → BATTERY %: only OFF and ON. If RAW was saved, expect OFF. Check the percentage appears on ON.
2. In P and iAUTO, open Live Control with OK and cycle Image Aspect through all eight ratios. Check the yellow selection stays
   on the bottom strip and no boxes appear across the picture. Return to 4:3.
3. In P, walk the Picture Mode strip to the last look and back. Check the frame and arrows, including when opened with Fn.
4. Take an ART 2 photo with VIG PRO-MIST. Note whether a progress bar appears or the LCD goes black during processing.
   Wait for the write to finish and check playback for dark corners. A black screen during the save is still under investigation.

The full sheet below is for a first test. Report any freeze or unexpected result with its step number.

**Image Stabilizer stays OFF for the whole test.** This camera's stabiliser is broken. Steps marked *working stabilisers only* are
skipped; if you try one, the red IS icon blinking is what stock does on this body, not a failure.

On a fresh setup the overlay switches start **OFF** and PEAKING LVL starts **NORMAL**. An update can retain earlier choices.
Where the new rows are: Custom Menu A ends with PEAKING, PEAKING LVL,
ZEBRA, FOCUS METER; Custom Menu D ends with FILM NAME, BATTERY %; Custom Menu E ends with MIN SHUTTER (the stock SLOW LIMIT, moved from
Custom Menu F). The film looks, Fn, aspects, face detection in MF and the stabiliser have no row, as on the E-P1 2.7: they are always
on, and you leave one unused by keeping its stock setting.

## Settings check for each change (emulator)

For each affected feature, record the baseline and candidate hashes and
run both with the same starting banks, language, mode, keys and card
contents. Capture idle twice, the selection, MENU cancellation, OK and
a fresh boot from committed flash where applicable. Compare the same
point across images and each transition within an image. Record the
expected values, every other changed ID and any gaps with that feature.
An unexplained difference needs investigation before camera testing.

From this worktree use the shared reader in the main checkout:

```sh
reader=../firmware/camera/pen_camera.py
python3 -I "$reader" snapshot e-p2 before.txt > before.json
python3 -I "$reader" snapshot e-p2 after.txt > after.json
python3 -I "$reader" check before.json after.json --expect reviewed.json
```

Use complete `@S` to `@E` responses. Define `reviewed.json` from the
expected transition before testing the candidate. Omit `--expect` when
no differences are expected. Use `diff` to investigate mismatches.
E070 has 480 rows with 11 values each. Compare every column, including
unnamed settings. Check Fn (71), Picture Mode (175), Image Aspect (398)
and IS (431) independently. Use the firmware getters for private rows
such as Battery % (7040). If a report is incomplete, record getter
results and the gap instead of filling in the missing rows.

Keep the LCD, saved image and physical checks below. The emulator's
bank save does not verify physical power-off.

### 2.7 candidate to beta 1: settings comparison

Compare the first 2.7 candidate
(`4ba1020ed84c611fc7f5dc81ec746b7ce97018c0393b985ce5d9427f7eb3598c`)
with the beta 1 pin above. Both say BODY 2.7. Verify the hashes first:
the `e-p2-v27` folder in the beta build worktree also contains beta 1.

Use `emulator/ep2/live.mjs` at `eb807b7`, English, P, an empty virtual
card and fresh banks. At idle call `0x6F3A190B` with `[0xf0, 88]` and
give only its console output to `snapshot e-p2`. Expect no differences
between the two builds in any of the 480 native rows.

- **Image Aspect:** In Live Control, open the aspect row with OK and
  three DOWN presses. Compare RIGHT, MENU, reopening, confirming with
  OK and a flash-only restart. Check ISO (9), Fn (71), Picture Mode
  (175) and IS (431) alongside Image Aspect (398).
- **Battery %:** Starting fresh, exercise ON, OFF and the retired RAW
  value through the emulator's info setter. Compare getter 7040 with
  stored tag `0x85D4`, index 4928. Expect ON and OFF on both builds.
  A stored 2 should read as RAW (2) on the first candidate and OFF (0)
  on beta 1. Check 7041 and 7042 for unintended writes.

**Emulator evidence, 30 December:** The first candidate came from
`../firmware-ep2-27m/build/e-p2-v27/` and beta 1 from
`../firmware-ep2-27/build/e-p2-v27-beta1/`. The shared reader at
`53700a4` accepted all 42 reports. `check` found no difference between
builds at any of 21 matching checkpoints. Local reports are in
`build/e070-settings-27/` (`base-*` and `trial-*`). For example:

```sh
python3 -I ../firmware/camera/pen_camera.py check \
  build/e070-settings-27/base-confirmed.json build/e070-settings-27/trial-confirmed.json
```

From inside Live Control,
RIGHT changed only 398 on both images. The exact transition passed
`check --expect`: `[1,1,1,1,1,1,0,1,1,1,1]` to
`[3,3,3,3,1,1,0,1,1,1,1]`. ISO stayed 0, Fn 364, Picture Mode 2
and IS 0. Compare from inside the picker: opening it changed fields
in 175 rows on both builds.

**MENU was not a cancellation.** It opened the main menu (layout 1)
and kept aspect 3. Columns 8–11 of 398 changed from 1 to 3, and
columns 1–4 of unnamed ID 417 changed from 0 to 1 on both builds.
The next OK stayed in MENU. Do not count this sequence as a save
or cancellation test.

**Separate OK replay:** OK returned to shooting (layout 5) without
changing the preview report. Getter 398 and parameter `0x3081` both
read 3 after OK and after MODE/EEROM restoration. Both returned 1
after booting from flash pages alone, on both builds. The full report
then matched initial idle. RIGHT then LEFT restored the entire original
picker report and OK kept 1. This checks reversing a choice; a distinct
cancel action and power-off persistence remain unverified.

**Battery %:** No native report row changed during ON, OFF or RAW.
Getters 7041 and 7042 stayed 0. Both stored 1 then 0 then 2.
With 2 stored, 7040 returned 2 on the first candidate and 0 on beta 1,
including after MODE/EEROM restoration. A fresh boot from the eight
flash pages alone returned stored 0 on both. This does not establish
that the old selection survives physical power-off. The test bypassed
the popup, so the menu and icon checks still apply.

## Before you start

1. **Camera language: English** (MENU > Setup). Other languages can crash with film looks (#178), as on the E-P1.
2. Set Picture Mode Natural, Image Aspect 4:3, Fn FUNCTION on a stock
   value, **IS OFF**. Fully charged battery. A lens with a manual focus ring.
3. Copy your photos off the card if you want them. Do not format the card.
4. On the computer, copy to the card:
   - `E0709999.BIN` into the folder `DCOLYMP` (the only file there);
   - the three test looks `ART2.LUT`, `ART5.LUT`, `ART6.LUT` from `research_notes/E-P1 art vignette/looks/vig/` into a folder `LOOKS`.
5. Flash: camera off, hold OK, switch on, release OK. **Do not interrupt power or remove the card or battery.**
   Wait until the card lamp blinks. Switch off, then on. Write down how long the lamp stayed on.
6. Set RAW+JPEG, size L, 4:3, single frame. Keep IS OFF.

## 1. Safety first (5 minutes)

| # | Do this | Pass if |
|---|---|---|
| 1.1 | MENU > Setup > FIRMWARE | **BODY 2.7**. (2.? = the self-check failed; 2.5 = it did not run; 2.6 = a test build. Stop and report any of these) |
| 1.2 | Power off and on three times; live view in P | Starts every time, live view runs, no blinking IS icon, no stabiliser noise |
| 1.3 | Walk through MENU: Shooting 1 and 2, Playback, Custom Menu A to I, Setup; open and close a few pop-ups | Nothing freezes; no wrong or garbled text |
| 1.4 | P, Picture Mode Natural, 4:3, AF: one photo; play it back | The photo saves and plays back as before |

## 2. Stabiliser follows the IS setting (#128)

| # | Do this | Pass if |
|---|---|---|
| 2.1 | IS OFF: photos at 1/60 and 1/250 | Sharp, as with v14 |
| 2.2 | *Working stabilisers only.* IS 1, no restart | The IS icon appears. On this body the red icon blinks (stock behaviour of the broken unit), not a failure. Set IS OFF again: the blink goes at once |

## 3. Menu rows (5 minutes)

| # | Do this | Pass if |
|---|---|---|
| 3.1 | MENU > Custom Menu A, D, E, F: look at each new row and open its pop-up | Labels in English, no stray text: PEAKING OFF / R / Ye / W; PEAKING LVL LOW / NORMAL / HIGH (starts NORMAL); ZEBRA OFF / LOW / NORMAL / HIGH; FOCUS METER, FILM NAME and BATTERY % OFF / ON; MIN SHUTTER in E and not in F |
| 3.2 | Set every new row to a value other than OFF, power off and on, look again | Every value kept |
| 3.3 | Mode dial on ART: Custom Menu A, set PEAKING and ZEBRA | The rows are there and not greyed |
| 3.4 | With the up and down keys, walk from the first row of Custom Menu A to the last tab and back | Every row once, no freeze |

## 4. Overlays in live view (10 minutes)

| # | Do this | Pass if |
|---|---|---|
| 4.1 | P, MF. PEAKING R, PEAKING LVL NORMAL. Focus on a textured subject, then defocus | Red marks on sharp edges, gone out of focus. Live view not visibly slower than stock |
| 4.2 | PEAKING Ye, then W. PEAKING LVL LOW, then HIGH | The colour changes; LOW marks fewer edges, HIGH more |
| 4.3 | AF (S-AF), PEAKING still on | No marks in AF |
| 4.4 | ZEBRA NORMAL in AF and in MF, at a bright lamp or sky; then LOW and HIGH | Magenta on the clipped areas; LOW marks less, HIGH more. With peaking on in MF, both show |
| 4.5 | Mode dial on ART, any slot. FILM NAME ON | Top left, just right of the mode icon, the look's name; not touching the mode icon or the battery icon |
| 4.6 | MF, FOCUS METER ON | Near the bottom REL and a bar, four corner marks round the middle; the bar grows as you focus and stays short on a flat wall. In AF the meter goes |
| 4.7 | BATTERY % ON | Top right a percentage where the stock battery icon was; the icon gone in live view, Live Control, MENU and playback, no dots left. Just charged: about 95-100 % |
| 4.8 | All widgets on, PEAKING on in MF | Name, meter and percentage clean and steady; the marks do not run through them; no flicker |
| 4.9 | INFO through all live-view styles; then OK for Live Control | In the picture-only style nothing of ours shows (marks included); it returns in the others. In Live Control the name, meter and percentage go; peaking stays |
| 4.10 | Face detection ON in iAUTO on a face; then P with PEAKING on in MF; then face detection again | Face frames green / orange as stock, before and after the marks |
| 4.11 | MENU, playback, magnify x7 / x10, a short movie, a burst of stills | No marks or widgets where stock shows none; no freeze |
| 4.12 | Only if the battery runs low during the test | When the stock icon starts to blink, the percentage gives way to it. Otherwise write "not seen" |

## 5. Film looks and their vignette (#131) (15 minutes)

| # | Do this | Pass if |
|---|---|---|
| 5.1 | Mode dial ART, slots 1 to 6: one photo each | Each slot shows its film look, as on the E-P1; the photo saves and plays back. ART 2, 5, 6 have strong dark corners (the test files) |
| 5.2 | P. MENU > Shooting > Picture Mode | The 7 stock modes, then LEICA M, PRO-MIST, ORANGE & TEAL, EVERYTHING, TRI-X 400, CINE 800; each can be chosen and the row shows its name |
| 5.3 | P with a look, drive sequential, hold the shutter | One photo per press (bursts blocked). With a stock Picture Mode bursts work again |
| 5.4 | ART 5 three times in a row | Grain the same in all three; no smooth or ring-shaped pattern in the 2nd and 3rd |
| 5.5 | Order ART 5, 2, 6, 1, 2, 5, 1, 3, 4, then 20 photos alternating ART 2 / 5 / 6 | Each slot its own look; no freeze or reset. Write down the time from shutter to card lamp off for ART 2, 5, 6 |
| 5.6 | ART 7 (Diorama), before and after an ART 5 photo | As stock |
| 5.7 | P with a look from 5.2, live view, one photo | Live view smooth; the photo has the look |
| 5.8 | Playback: RAW DATA EDIT of an ART 2 photo | The result has the look and its vignette; the busy screen shows; no hang |

## 6. Film name in EXIF (#132) (on the computer)

| # | Do this | Pass if |
|---|---|---|
| 6.1 | `exiftool -ImageDescription` on the photos of 5.1 and 5.2, JPEG and ORF | The look's name on look photos; "OLYMPUS DIGITAL CAMERA" on stock Picture Mode photos. |

## 7. Fn opens the film looks, Fn steps the aspect (#133) (5 minutes)

| # | Do this | Pass if |
|---|---|---|
| 7.1 | MENU > Custom Menu B > Fn FUNCTION | 12 entries; PICTURE MODE (ART 1 icon, help "Fn opens PICTURE MODE: pick mode or film look") and IMAGE ASPECT (4:3 icon) before OFF |
| 7.2 | Fn = PICTURE MODE, P, live view, press Fn | A one-row PICTURE MODE strip opens; left / right walk the 7 stock modes and the six looks with icons and names; OK, half-press and MENU each leave; the chosen mode is used |
| 7.3 | Then press OK | The stock Live Control, all rows as stock; its PICTURE MODE row also lists the six looks |
| 7.4 | Fn = IMAGE ASPECT, P, press Fn eight times | 16:9, 3:2, 6:6, 5:4, 2:1, 21:9, XPN, 4:3: one step per press |
| 7.5 | With each Fn value: press Fn in iAUTO, ART, SCN, movie, with a menu open, in playback, magnified live view | Nothing happens, nothing freezes |
| 7.6 | Set Fn FUNCTION back to a stock value | Fn does the stock thing again |

## 8. Aspect ratios 5:4, 2:1, 21:9, XPN (#134) (5 minutes)

| # | Do this | Pass if |
|---|---|---|
| 8.1 | MENU > Shooting > IMAGE ASPECT | 8 values in order 4:3 16:9 3:2 6:6 5:4 2:1 21:9 XPN |
| 8.2 | Each aspect in P: live view, with PEAKING on in MF | Bars as on the E-P1; peaking marks stay inside the picture |
| 8.3 | One RAW+JPEG at 5:4, 2:1, 21:9, XPN | JPEG 3776x3024, 4032x2016, 4032x1728, 4032x1488; ORF full size |
| 8.4 | Playback of each | Framed as on the E-P1 |
| 8.5 | Live Control aspect strip, INFO screens | Icons for 2:1, 21:9 and XPN; if one is missing or garbled, note which |
| 8.6 | Face detection on, S-AF, 21:9, a face | Face frames may cross the bars: known, cosmetic |
| 8.7 | Back to 4:3 | |

## 9. Face detection off in MF (#135) (3 minutes)

| # | Do this | Pass if |
|---|---|---|
| 9.1 | FACE DETECT ON, S-AF, live view on a face | Face frames as stock |
| 9.2 | AF mode MF | No face frames; the FACE DETECT row (Custom Menu and Live Control) is greyed and shows OFF |
| 9.3 | Back to S-AF, then C-AF, then S-AF+MF | FACE DETECT is ON again (your value kept); frames return |
| 9.4 | In MF, look through every Custom Menu page | No other row greyed than in stock (PEAKING, PEAKING LVL and ZEBRA are usable in ART, 3.3) |

## 10. Regression

| # | Do this | Pass if |
|---|---|---|
| 10.1 | P / A / S / M / iAUTO / SCN / movie: a photo or clip each; playback; power off and on | As before |
| 10.2 | All new rows OFF, Picture Mode Natural, 4:3, Fn stock, a photo | Looks like a stock photo |

## Flashing away later (to stock or the next build)

1. **First set IMAGE STABILIZER to OFF.** Then the updater skips its stabiliser step, as v14's did. (With IS ON the updater takes the
   stock path, which this body completed twice, BODY 1.0 to 1.3 and 1.3 to v14; still, use OFF.)
2. Also set Picture Mode Natural, Image Aspect 4:3, Fn FUNCTION on a stock value.
3. Put the new file alone in `DCOLYMP` (stock: `firmware/OLY_E_070_1302_0000_0000.BIN` copied as `E0709999.BIN`), hold OK, switch on,
   wait for the blinking lamp, switch off and on, check FIRMWARE.
4. Going back to stock has never been tried on this E-P2: write down what happens.

## Checked on the computer, not on a camera

The emulator gate (`tools/make.py`, including the vignette run) runs the candidate's own code from power-on
to live view and replays its live-view hook every frame. It checks: the bytes it changes and that the camera's loaders load them; the
FIRMWARE screen and the digit 7 after start-up; the menu rows' storage, values, pop-ups, wrap-around, use in ART and saved BATTERY % RAW reading as OFF; the
plane, palette (face-frame colours untouched) and fonts; peaking only at edges and zebra only in bright areas, steady during a frame; the
film name, meter and percentage drawing, clean view, Live Control, EVF / HDMI guards; the three stock battery icon paths; the stabiliser
start and blink rule over 16 cases (with IS OFF nothing is sent to the unit, as v14); look files read on every frame and their vignette
in all six slots down to the photo maths; the EXIF name for 16 art codes; Fn = PICTURE MODE opening the one-row screen and Fn = IMAGE
ASPECT stepping; the crop heights of the new aspects; face detection off and greyed in MF over 16 cases.

`liveControlChecks` compares the drawn strips against stock pixels. It caught the stray boxes in P and iAUTO and a Picture Mode frame
error on the first candidate. Calling the busy screen directly gives the same pixels on stock and the first candidate. The lab cannot
reproduce the timing of a real photo save, so it cannot tell whether the LCD will stay black.

Also check on camera: the LCD (icons, names, layout, colours), real sensor
edges and highlights, the real battery scale, what the EVF and HDMI set, live-view speed and save time (5.5), the real pictures and
their vignette (5.1), values kept over power-off, the stabiliser unit itself, and the updater path (Before you start step 5, Flashing away).
