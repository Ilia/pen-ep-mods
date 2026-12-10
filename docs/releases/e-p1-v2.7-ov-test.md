# E-P1 2.7 ov: camera test (not a release)

Build spec: `builds/e-p1-v26-ov.json` (pinned). Card file: `build/e-p1-v26-ov/card/DCOLYMP/E0689999.BIN`, sha256 `9827bd6d07ade9f2f11290343d9277dd6da626fcaef25cc92bb794956bd01c5e`.
**Diagnostic build** of the overlay compositor (issue #49): one piece of code owns the live-view overlay and draws the "2.6" text and **a thin outline round each spot where later widgets will go**, together with the
screen aids already on 2.6 (PEAKING, PEAKING LVL, ZEBRA rows, merged from `e-p1-v26-sa-both2`). The outlines are only there to find out what the camera already draws in those spots. It is not a release.
Spec: `docs/specs/issue-49-overlay-compositor.md` section 5.2, steps 1-13. Needs the shared C layer proven first: flash `e-p1-v26-sdk0` (test plan `e-p1-v2.7-sdk0-test.md`) before this one if it has not been.

## What you should see

* A white **"2.6"** at the left edge (as stage 0) and **three thin dark outlined rectangles** on the live view: the left one round the "2.6", one top right (battery spot), one bottom centre (meter spot). Nothing else new.
* With ZEBRA or PEAKING on, their marks as before **and** the text and outlines on top.

## Before flashing

On 2.6 (BODY 2.6), Image Aspect 4:3, Picture Mode Natural, IS off, FACE DETECT off, card with nothing valuable on it, full battery, recovery card ready
(`build/stock-recovery/card/DCOLYMP/E0689999.BIN`). Note your PEAKING, PEAKING LVL and ZEBRA row settings. A phone for photos of the screen. Take photos for every step marked "note".

## The test

| # | Do this | Pass if | Fail if |
|---|---|---|---|
| 1 | Flash. MENU > Setup > FIRMWARE. Note how long the start-up takes | BODY **2.6**; start-up as before | 2.5 or 2.?, a long start-up, no boot |
| 2 | P, AF, face detection off, PEAKING / PEAKING LVL / ZEBRA all OFF | "2.6" at the left edge, the three outlines visible, nothing else. Note whether the outline is clearly visible against the picture (grey, not black or invisible) | no text, no outlines, the outline invisible or a wrong colour (note it: this decides the colour) |
| 3 | ZEBRA NORMAL, scene with a bright lamp | magenta zebra on the bright parts **and** "2.6" and the outlines still there. Note if the text **blinks** | text gone while zebra is on (note: blink or gone) |
| 4 | MF, PEAKING red, then yellow, white | peaking marks as on 2.6, text and outlines still drawn, colours right | marks missing or wrong colour, text gone |
| 5 | ZEBRA + PEAKING + PEAKING LVL LOW and HIGH together | all three work together; nobody draws over the others' pixels | one of them stops working |
| 6 | Cycle the INFO button through every display mode, in P and in ART. Photo of each | note which camera items (histogram, level gauge, shooting info, battery icon, warnings) sit **under or over an outline**. The stock items stay intact | a stock item damaged or hidden by our drawing |
| 7 | OK for Live Control, MENU, playback, half-press AF, a burst, sleep and wake | no overlay over menus or playback, no stale pixels after returning, no hang | overlay over a menu, leftover pixels, hang |
| 8 | Face detection ON (iAUTO) | no text and no outlines; only the stock face frames. Turn it off: our overlay returns | our overlay drawn with face detection on |
| 9 | Magnify x7 and x10, record a movie 10 s, HDMI if you have a cable | no hang; no overlay in the movie or on HDMI | hang, overlay in the movie |
| 10 | Shoot RAW+JPEG with PEAKING and ZEBRA on, 5 photos and a burst. On the computer: `cd tools && uv run --no-project --with pillow --with rawpy python -I photo_check.py "/Volumes/NO NAME/DCIM"` | 0 errors; open the JPEGs: no outline or text in the pictures | errors, or our drawing in a photo |
| 11 | Set every row to its default (ALL RESET), power off and on | settings kept as you set them; after ALL RESET PEAKING LVL shows LOW (stock resets it so; not a fault) | rows lost or wrong |
| 12 | Cadence: film the screen with the phone in slow motion, moving subject, with the same rows as `e-p1-v26-sa-both2` (and 2.3 if you have it) | live view no slower than sa-both2 | clearly slower |
| 13 | Power off, hold **OK** at power-on with the card | the updater runs | updater does not start |

## What the result means (for me)

| What you see | Meaning |
|---|---|
| Step 3 text blinks | I build the two-plane version (stage 2) |
| Outline invisible (step 2) | I change the outline colour |
| A stock item sits under an outline (step 6) | I move that rectangle; send the photo |
| Any freeze | stop, send the step and the last button |

## If it freezes

Write down the step and the last button pressed, **pull the battery**. If it does not boot normally, recover below.

## Recovery

Card formatted in a computer or another camera if this one does not boot: `DCOLYMP` holding only the stock `E0689999.BIN` from `build/stock-recovery/card/`, full battery, hold **OK** at power-on.
Then flash 2.6 again the same way, from `build/e-p1-v26/card/`. The changes live in unused memory and hook sites only; the updater runs before them.

## Host evidence (before the flash)

Simulator suite `ov` (every state of the enable bits, context refusals, hide rules, marks-wanted hand-over to the stock peaking body, the stamp after it, palette, chain registers and stack) and the host (gcov) suite pass. This build has not been on a camera.

## Result

2026-12-10, owner: **passed** ("confirmed"). No photos were sent: the diagnostic questions (outline colour, blink under ZEBRA, stock items under an outline) are answered only as "nothing looked wrong", so stage 1 (restamp) stands and no two-plane stage 2 is needed.
