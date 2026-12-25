# E-P2 2.7 candidate: camera test, classic features (DRAFT)

**Draft, 2026-12-25.** This sheet covers the six features that are plain byte patches (#128 #131 #132 #133 #134 #135, build spec
`builds/e-p2-v27-classic.json`). The SDK features (FILM NAME, FOCUS METER, BATTERY %, PEAKING, ZEBRA, MIN SHUTTER, the version digit)
get their own sections when the final candidate is combined; the card file, its SHA-256 and the FIRMWARE reading are filled in then.

Card file: `build/<final candidate>/card/DCOLYMP/E0709999.BIN` · SHA-256 *(to fill in)* · not camera-tested.

Only what the emulator cannot check is here. Each step says where it is checked by the emulator already, so a failure here points at the
camera side (screen, sensor, card, picture). If a step fails, write down its number and what you saw, and go on. If the camera freezes:
battery out, battery in, next step.

**Menu rows.** None of these six features has a menu row on E-P1 2.7 (they are always on there), so none has one here: E-P2 2.7 stays
identical to E-P1 2.7. To leave a feature unused: keep Picture Mode on a stock mode and no `LOOKS` files (film looks), Fn FUNCTION on a
stock value (Fn), Image Aspect 4:3 (aspects), AF mode not MF (face detection), IS on (stabiliser follows the setting).

**This E-P2 has a broken stabiliser.** Every step runs with **IMAGE STABILIZER OFF**. Steps marked *working stabilisers only* are
skipped on this body; if you try one, the red IS icon blinking is what stock does on this body, not a failure.

## Before you start

1. **Camera language: English** (MENU > Setup). Other languages can crash with film looks (#178), as on the E-P1.
2. The camera runs `e-p2-no-ibis-v14` (BODY 1.4). Its IS setting does nothing; set **IS OFF** anyway, and Picture Mode Natural, Image
   Aspect 4:3, Fn FUNCTION on a stock value. Fully charged battery.
3. Copy your own photos off the card if you want them. Do not format the card.
4. On the computer, copy to the card: `E0709999.BIN` into `DCOLYMP` (the only file there), and the three test looks `ART2.LUT`,
   `ART5.LUT`, `ART6.LUT` from `research_notes/E-P1 art vignette/looks/vig/` into a folder `LOOKS`.
5. Flash: camera off, hold OK, switch on, release OK. Wait until the card lamp blinks. Switch off, then on. (This is the first time an
   E-P2 updater runs with the stabiliser type 0: v14's own updater skips the stabiliser step. Write down how long the lamp stayed on.)
6. Set RAW+JPEG, size L, 4:3, single frame. Keep IMAGE STABILIZER OFF.

## S. Stabiliser follows the IS setting (#128)

Emulator: with IS OFF the start sends no command to the stabiliser unit, as v14 (spec #128 section 5.1).

| # | Do this | Pass if |
|---|---|---|
| S1 | IS OFF, power off and on, live view | No blinking IS icon, no stabiliser noise. Photos at 1/60 and 1/250 are sharp, as with v14 |
| S2 | Power off and on twice more | The same each time |
| S3 | *Working stabilisers only.* IS 1, at once, no restart | The IS icon appears. On this body: the red icon blinks (stock behaviour of the broken unit), not a failure. Set IS OFF again: the blink goes at once |

## F. Film looks (#131)

Emulator: the looks' tables, the Picture Mode list data, the burst rule, the loader reading the card on every live-view pass and the
vignette maths for all six slots.

| # | Do this | Pass if |
|---|---|---|
| F1 | Mode dial ART, slots 1 to 6: one photo each | Each slot shows its film look (as on the E-P1), the photo saves and plays back. ART 2, 5, 6 have strong dark corners (the test files) |
| F2 | P mode. MENU > Picture Mode | The 7 stock modes, then LEICA M, PRO-MIST, ORANGE & TEAL, EVERYTHING, TRI-X 400, CINE 800; each can be chosen and the row shows its name |
| F3 | P with a look, drive sequential, hold the shutter | One photo per press (bursts blocked). Back to a stock Picture Mode: bursts work |
| F4 | ART 5 three times in a row | Grain looks the same in all three; no smooth or ring-shaped pattern in the 2nd and 3rd |
| F5 | Order ART 5, 2, 6, 1, 2, 5, 1, 3, 4, then 20 photos alternating ART 2 / 5 / 6 | Each slot its own look; no freeze or reset. Write down the time from shutter to card lamp off for ART 2, 5, 6 |
| F6 | ART 7 (Diorama), before and after an ART 5 photo | As stock |
| F7 | P with a look from F2, live view | Live view smooth, no hang. The photo has the look; a look whose file has a vignette has it in the photo |
| F8 | Playback: in-camera RAW edit (RAW DATA EDIT) of an ART 2 photo | The result has the look and its vignette; the busy screen shows; no hang |

## E. Film name in EXIF (#132)

Emulator: the name written for all 16 art codes (English). On the computer only.

| # | Do this | Pass if |
|---|---|---|
| E1 | On the computer: `exiftool -ImageDescription` (or `tools/photo_check.py`) on F1's and F2's photos, JPEG and ORF | The look's name on look photos; "OLYMPUS DIGITAL CAMERA" on stock Picture Mode photos |

## N. Fn opens the film looks, Fn steps the aspect (#133, #66 on the E-P1)

Emulator: Fn = PICTURE MODE opens the one-row screen and OK leaves it; plain OK opens the stock Live Control; Fn = IMAGE ASPECT steps the
aspect. Not checked: what the screens show.

| # | Do this | Pass if |
|---|---|---|
| N1 | MENU > Custom Menu B > Fn FUNCTION | 12 entries; PICTURE MODE (ART 1 icon, help "Fn opens PICTURE MODE: pick mode or film look") and IMAGE ASPECT (4:3 icon) before OFF; nothing else changed |
| N2 | Fn = PICTURE MODE, P mode, live view, press Fn | A one-row PICTURE MODE strip opens. Left / right walk the 7 stock modes and the six looks, with icons and names. OK, half-press and MENU each leave; the chosen mode is used |
| N3 | Then press OK | The stock Live Control, all rows as stock; its PICTURE MODE row also lists the six looks |
| N4 | Fn = IMAGE ASPECT, P, press Fn eight times | 16:9, 3:2, 6:6, 5:4, 2:1, 21:9, XPN, 4:3: one step per press |
| N5 | With each Fn value: press Fn in iAUTO, ART, SCN, movie, with a menu open, in playback, magnified live view | Nothing happens, nothing freezes |

## A. Aspect ratios 5:4, 2:1, 21:9, XPN (#134)

Emulator: the crop heights of the still chains (2016 / 1728 / 1488 at 2:1 / 21:9 / XPN). Not checked: live view, icons, playback.

| # | Do this | Pass if |
|---|---|---|
| A1 | MENU > IMAGE ASPECT | 8 values in order 4:3 16:9 3:2 6:6 5:4 2:1 21:9 XPN |
| A2 | Each aspect in P: live view | Bars as on the E-P1 (5:4 narrow side bars, 2:1 bars top and bottom, 21:9 and XPN thinner strips) |
| A3 | One RAW+JPEG at 5:4, 2:1, 21:9, XPN | JPEG 3776x3024, 4032x2016, 4032x1728, 4032x1488; ORF full size; `tools/photo_check.py` 0 errors |
| A4 | Playback of each | Framed as on the E-P1 |
| A5 | Live Control aspect strip, INFO screens | Icons for 2:1, 21:9 and XPN (new pictures); if one is missing or garbled, note which (fallback design D3) |
| A6 | Face detection on, S-AF, 21:9, a face in view | Face frames may cross the bars: known, cosmetic (#134 D2) |

## D. Face detection off in MF (#135)

Emulator: in MF the face engine, exposure and menu reads give OFF and the row's grey rule answers greyed; S-AF / C-AF as stock.

| # | Do this | Pass if |
|---|---|---|
| D1 | FACE DETECT ON, AF mode S-AF, live view on a face | Face frames as stock |
| D2 | AF mode MF | No face frames. The FACE DETECT row (Custom Menu, and in Live Control) is greyed and shows OFF |
| D3 | Back to S-AF, then C-AF, then S-AF+MF | FACE DETECT is ON again (your value kept); frames return |
| D4 | In MF, look through every Custom Menu page | No other row greyed than in stock |

## R. Regression and the way back

| # | Do this | Pass if |
|---|---|---|
| R1 | P / A / S / M / iAUTO / SCN / movie, a photo each; playback; menus; power off and on | As before; `tools/photo_check.py` 0 errors |
| R2 | Before ever flashing away from this candidate: **IMAGE STABILIZER OFF**. Then the updater skips its stabiliser step, as v14's did. (With IS ON the updater takes the stock path, which this body completed twice, BODY 1.0 -> 1.3 and 1.3 -> v14.) | Note only; going back to stock has never been tried on this E-P2 |

Open, camera only: save time with a vignette (F5), still-task stack depth (F5), the stabiliser-type-0 updater path on an E-P2 (step 5 of
"Before you start"), the dormant element slots of the Fn picker (N1), the block-0 aspect icons (A5).
