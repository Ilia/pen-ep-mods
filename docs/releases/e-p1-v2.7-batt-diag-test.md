# E-P1 2.7 batt-diag: camera test (not a release)

Build spec: `builds/e-p1-v26-batt-diag.json` (pinned). Card file: `build/e-p1-v26-batt-diag/card/DCOLYMP/E0689999.BIN`, sha256 `809e3987b74030cd076369e339747f9e4070bd532456ca19d8e1ce6b8ce27653`.
**Diagnostic build** for issue #42 (battery percentage), stage A: it shows the camera's own battery reading as numbers, so we can
measure how the reading falls as the battery runs down. **No percentage yet**: the percentage build (stage B) is made from the log you fill in below.
It is `e-p1-v26-ov` (camera-passed) with the layout outlines removed and the battery line added; the "2.6" text and the screen aids (PEAKING, PEAKING LVL, ZEBRA rows) are as there.
Spec: `docs/specs/issue-42-battery-percentage.md` sections 4.2 and 8 (stage A).

## What you should see

* A white **"2.6"** at the left edge, as on `e-p1-v26-ov`, and **no** outlined rectangles.
* **Top right, one white line of five numbers**, for example `  812 0  17 100 2`:

| Field | Example | Meaning |
|---|---|---|
| RAW | `812` | the battery reading the camera takes (0-1023 expected). **65535 = no reading yet** since power-on |
| M | `0` | which of the two stock checks took the reading (0 or 1; what each means is unknown) |
| SEQ | `17` | counts every reading, 0-255, then starts at 0 again |
| LVL | `100` | the camera's own battery level: **100, 75, 50, 1** (the icon steps) |
| C | `2` | 2 = on battery (class 512), 1 = class 256 (probably external power), `-` = anything else |

The line is drawn again only when a new reading arrives (SEQ changes) or LVL or C change. A short blink at that moment is possible; note it.

## Before flashing

On 2.6 (BODY 2.6) or `e-p1-v26-ov`, Image Aspect 4:3, Picture Mode Natural, IS off, FACE DETECT off, card with nothing valuable on it,
**fully charged battery** (the log starts at full), recovery card ready (`build/stock-recovery/card/DCOLYMP/E0689999.BIN`). A phone for photos of the screen
and a stopwatch. Note your PEAKING, PEAKING LVL and ZEBRA row settings.

## The test

| # | Do this | Pass if | Fail if |
|---|---|---|---|
| 1 | Flash. MENU > Setup > FIRMWARE. Note how long the start-up takes | BODY **2.6**; start-up as before | 2.5 or 2.?, a long start-up, no boot |
| 2 | P, AF, face detection off, PEAKING / PEAKING LVL / ZEBRA all OFF. Wait one minute in live view | "2.6" at the left edge, the line top right, no outlines. RAW is a number below 65535 within the minute. Photo | no line; RAW stays 65535 (note how long you waited); numbers garbled |
| 3 | Live view, camera still, 2 minutes. Stopwatch: note the time of each SEQ step | SEQ steps up at a steady rate. **Note the seconds between steps** and whether M alternates 0 / 1 | SEQ never moves |
| 4 | Cycle the INFO button through every display mode. Photo of each | note which stock items (battery icon, shooting info, histogram) sit **under or over the line**. Stock items stay intact | a stock item damaged or hidden by the line (note: I move it) |
| 5 | ZEBRA NORMAL with a bright lamp; then MF with PEAKING red | marks as before **and** the line still drawn over them. Note if it blinks; a brief garble of the digits when they change is possible here (the text is restamped without clearing) | line gone while marks are on |
| 6 | Use the camera normally until it shuts down (shots, live view, review). Fill the **discharge log** below at every row | a row for every stock icon step and the shutdown | the camera shuts down earlier or warns differently from 2.6 (compare with your experience) |
| 7 | At about half charge: 5 shots **with the flash**, as fast as it recycles | log the line before, right after the burst, and 30 s later | hang, flash or shot fails |
| 8 | At about half charge: leave the camera in playback for 2 minutes, then half-press to go back to live view | log the **first** line you see, then the next one | hang |
| 9 | If you have the AC adapter: power from it, live view | log the line (C and RAW) | |
| 10 | OK for Live Control, MENU, playback, half-press AF, a burst, sleep and wake | no line over menus or playback, no stale pixels after returning, no hang | line over a menu, leftover pixels, hang |
| 11 | Face detection ON (iAUTO) | no line, no "2.6"; only the stock face frames. Turn it off: they return | our drawing with face detection on |
| 12 | Magnify x7 and x10, record a movie 10 s, HDMI if you have a cable | no hang; no line in the movie or on HDMI | hang, line in the movie |
| 13 | Shoot RAW+JPEG, 5 photos and a burst. On the computer: `cd tools && uv run --no-project --with pillow --with rawpy python -I photo_check.py "/Volumes/NO NAME/DCIM"` | 0 errors; no line or text in the pictures | errors, or our drawing in a photo |
| 14 | Power off and on | settings kept; RAW is 65535 again until the first reading, then a number | |
| 15 | Power off, hold **OK** at power-on with the card. **Do this once**: the hook sits in code the updater also runs | the updater runs | updater does not start |

## Discharge log (fill in, photos welcome)

Write the five numbers exactly as shown. "LV" = live view on the screen when you read it.

| When | Clock time | RAW | M | SEQ | LVL | C | LV / note |
|---|---|---|---|---|---|---|---|
| Full, just charged, live view | | | | | | | |
| Full, same, after 2 min in playback (first line back in LV) | | | | | | | |
| After 15 min of use | | | | | | | |
| After 30 min | | | | | | | |
| After 45 min | | | | | | | |
| After 60 min | | | | | | | |
| (add a row every 15 min) | | | | | | | |
| **Stock icon 100 -> 75** (first line with LVL 75) | | | | | | | |
| Line just before that step | | | | | | | |
| **Stock icon 75 -> 50** (first line with LVL 50) | | | | | | | |
| Line just before that step | | | | | | | |
| **Stock icon 50 -> 1** (first line with LVL 1) | | | | | | | |
| Line just before that step | | | | | | | |
| **Icon starts blinking** (warning) | | | | | | | |
| Last line before shutdown | | | | | | | |
| Flash burst (step 7): before | | | | | | | |
| Flash burst: right after | | | | | | | |
| Flash burst: 30 s later | | | | | | | |
| Playback 2 min (step 8): first line back | | | | | | | |
| Playback 2 min: next line | | | | | | | |
| AC adapter (step 9), if available | | | | | | | |
| Seconds between SEQ steps (step 3) | | | | | | | |

## What the result means (for me)

| What you see | Meaning |
|---|---|
| RAW falls steadily and LVL steps 100 -> 75 -> 50 -> 1 | I fit the RAW-to-percent curve from your log and build stage B (`e-p1-v26-batt`) |
| RAW stays 65535 | the hooked check does not run in live view: send the step; stage B needs another source |
| RAW jumps around between lines at the same charge | stage B needs a longer filter; the flash and playback rows tell how much |
| The line sits on the stock battery icon (step 4) | I move it; send the photo |
| Any freeze | stop, send the step and the last button |

## If it freezes

Write down the step and the last button pressed, **pull the battery**. If it does not boot normally, recover below.

## Recovery

Card formatted in a computer or another camera if this one does not boot: `DCOLYMP` holding only the stock `E0689999.BIN` from `build/stock-recovery/card/`, full battery, hold **OK** at power-on.
Then flash 2.6 again the same way, from `build/e-p1-v26/card/`. The changes live in unused memory and in two hook sites; the 6-byte battery hook replays
the stock instructions it replaces, makes no call and writes only its own four bytes, so the updater is safe even with it in place (step 15 checks this).

## Host evidence (before the flash)

Simulator suite `batt`: the real hook site and stub against a copy of the six stock entry bytes, for raw 0 / 1 / 0x3FF / 0x400 / 0xFFFF and eight mode
values: same exit, same registers at the exit and after the return, raw / mode / counter written, no other byte of the data window, counter wraps 255 -> 0;
the widget line for every field (raw 0, 1023, 65535; mode over 9; level 100, 75, 50, 1; class 256, 512 and others), its rect, redraw only on a new counter,
level or class, and the stamp over the marks. Host (gcov) suite `h_batt` the same without the stub. `ov`, `sdk0` and every other suite still pass;
`e-p1-v26-ov` and `e-p1-v26-sdk0` rebuild to their pinned sha256. This build has not been on a camera.

## Result

Not yet tested.
