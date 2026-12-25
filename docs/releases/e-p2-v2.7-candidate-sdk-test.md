# E-P2 2.7 candidate: camera test, the SDK half (DRAFT)

**Draft, 2026-12-25.** These are the steps for the features of the SDK half (issues #129, #130, #136, #177, #179 on the E-P2). The final sheet joins them with the
steps of the patch half (stabiliser, film looks and vignette, EXIF name, Fn, aspects, face detection) once both halves are combined into one file, `e-p2-v27`.
Nothing here has been on a camera. Everything the emulator checks is in "Checked on the computer, not on a camera" at the end.

## Before you start

- The camera: the owner's E-P2, now on `e-p2-no-ibis-v14` (stock 1.3, stabiliser off, BODY 1.4). The candidate is flashed directly over it.
- **Image Stabilizer OFF for the whole test:** this camera's stabiliser is broken.
- Camera language **English** (the row names and FILM NAME are tested in English).
- A charged battery, and a lens with a manual focus ring. Every new menu row starts **OFF**: turn each on where the step says so.
- Where the rows are: Custom Menu A ends with PEAKING, PEAKING LVL, ZEBRA, FOCUS METER. Custom Menu D ends with FILM NAME, BATTERY %. Custom Menu E ends with MIN SHUTTER
  (the stock SLOW LIMIT, moved from Custom Menu F).

## A. Version and start-up (2 minutes)

| # | Do this | Pass if |
|---|---|---|
| A1 | MENU > Setup > FIRMWARE | **BODY 2.7** on the final candidate. (2.? = the self-check failed; 2.5 = it did not run; 2.6 = a test build. Stop and report any of these) |
| A2 | Power off, hold OK, power on with the stock file on the card (only to prove the way back; then cancel) | The updater starts |

## B. Menu rows (5 minutes)

| # | Do this | Pass if |
|---|---|---|
| B1 | MENU > Custom Menu A, D, E, F: look at each new row and open its pop-up | Labels in English, no stray or wrong text: PEAKING OFF / R / Ye / W; PEAKING LVL LOW / NORMAL / HIGH (starts NORMAL); ZEBRA OFF / LOW / NORMAL / HIGH; FOCUS METER, FILM NAME OFF / ON; BATTERY % OFF / ON / RAW; MIN SHUTTER in E and not in F |
| B2 | Set every new row to a value other than OFF, power off and on, look again | Every value kept |
| B3 | Mode dial on ART: open Custom Menu A and set PEAKING and ZEBRA | The rows are there and not greyed |
| B4 | With the up and down keys, walk from the first row of Custom Menu A to the last tab and back | Every row once, no freeze |

## C. Overlays in live view (10 minutes)

| # | Do this | Pass if |
|---|---|---|
| C1 | P, MF. PEAKING R, PEAKING LVL NORMAL. Focus on a textured subject, then defocus | Red marks on sharp edges, gone when out of focus. Live view not visibly slower than stock |
| C2 | PEAKING Ye, then W. PEAKING LVL LOW, then HIGH | The colour changes; LOW marks fewer edges, HIGH more |
| C3 | AF (S-AF). PEAKING still on | No marks in AF |
| C4 | ZEBRA NORMAL in AF and in MF, point at a bright lamp or sky; then LOW and HIGH | Magenta on the clipped areas; LOW marks less, HIGH more. With peaking on in MF, both show |
| C5 | Mode dial on ART, one of the slots. FILM NAME ON | Top left, 5 pixels right of the mode icon, the name of the look; not touching the mode icon or the battery icon |
| C6 | MF, FOCUS METER ON | Near the bottom REL and a bar, four corner marks round the middle; the bar grows as you focus and stays short on a flat wall. AF: the meter goes |
| C7 | BATTERY % ON | Top right a percentage in the place of the stock battery icon, the icon gone in live view, in Live Control, in MENU and in playback, and no dots left of it. Just charged: about 95-100 % |
| C8 | All widgets on, with PEAKING on in MF | Name, meter and percentage stay clean and steady; the marks do not run through them; no flicker |
| C9 | Press INFO through all live-view styles; then OK for Live Control | In the picture-only style nothing of ours shows (marks included); it returns in the others. In Live Control the name, meter and percentage go; peaking stays |
| C10 | Face detection ON in iAUTO, on a face; then back to P with PEAKING on in MF, then face detection again | Face frames are green / orange as in stock, before and after the marks |
| C11 | MENU, playback, magnify x7 / x10, a short movie, a burst of stills | No marks or widgets in any of them where stock shows none, no freeze; `tools/photo_check.py` on the photos ends with 0 errors |
| C12 | Only if the battery runs low during the test | When the stock icon starts to blink, the percentage gives way to it. Otherwise write "not seen" |

## D. BATTERY % RAW: the readings for calibration (photos are the data)

Custom Menu D > BATTERY % > **RAW**. Three lines of small white text appear at the left of the picture; the stock battery icon stays and peaking / zebra are off while
RAW is chosen. Photograph the screen with another camera or phone, sharp enough to read every digit.

| # | Do this | Photograph and write down |
|---|---|---|
| D1 | Just after a full charge, in live view; wait until the S number changes once (about 2.5 minutes) | All three lines |
| D2 | Leave live view on; every 15 minutes, until the stock battery icon starts to blink (look with BATTERY % OFF for a moment, then RAW again) | Line 1 (R, L) each time, and the time |
| D3 | If a VF-2 viewfinder is at hand: look through it for 10 seconds, then back to the LCD. If an HDMI cable and TV are at hand: the same over HDMI | Lines 2 and 3 after each (the numbers after the "/" keep what happened on the EVF / HDMI) |
| D4 | Set BATTERY % back to OFF or ON | The panel is gone |

What the numbers are: R = raw battery reading, M = mode, S = readings so far, L = stock level (100 / 75 / 50 / 1), C = class; P = the percentage the estimate gives;
D and O = the output (0 / 1 = LCD), A and B = two bytes that stop all drawing when 1, G = a byte that allows drawing when not 0. "now/most" (G: "now/least").

## Checked on the computer, not on a camera

The emulator gate (`tools/make.py`, 154 checks on `e-p2-v27-sdk`) runs the candidate's own code from power-on to live view and replays its live-view hook. It checks:
start-up with the hook on every frame; the bytes it changes; the menu rows' storage, values, pop-ups, wrap-around, ART greying (R1-R9) and BATTERY % RAW; the plane, palette
(face-frame colours 2 / 3 untouched) and fonts; peaking only at an edge in palette 4 and zebra only in bright areas in palette 6, with no change during a frame; the film
name in the camera's font from the camera's own text, the meter's bar and corner marks, the percentage (first reading, median, never up, warning step), the widgets
under peaking without flicker, clean view and Live Control, nothing drawn on the EVF / HDMI or while the guard bytes are 1; the three paths of the stock battery icon
(hidden only with BATTERY % ON outside the warning step, otherwise as stock in 90 cases); a start with BATTERY % ON draws no icon; the RAW panel's text and kept values;
the FIRMWARE screen (2.5 without the self-check, the build's digit with it, 2.? on failure) and the digit after start-up.

It cannot check, so these stay on the camera: how the overlays sit against the stock icons on the real LCD, colours and readability, the real battery reading scale
(D), what the EVF and HDMI set (D3), real sensor edges and highlights for peaking and zebra, live-view speed, values kept over power-off, and the updater path.
