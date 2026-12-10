# E-P1 2.7 sdk0: camera test (not a release)

Build spec: `builds/e-p1-v26-sdk0.json` (pinned). Card file: `build/e-p1-v26-sdk0/card/DCOLYMP/E0689999.BIN`, sha256 `6027e513a29815b30aa173598df7e4d74a3ad25baa7fe481322852d792d04653`.
Built over 2.5 (v25), alone: nothing else is merged. What it is: the white **"2.6"** at the left edge of live view and the **BODY 2.6** digit you already tested as stage 0 (`e-p1-v26-s0`),
but now built through the shared C layer (`sdk/`, issue #84). It also runs a bigger start-up self test. Expected look: **identical to stage 0**. A pass here means every later overlay build can use the layer.
Spec: `docs/specs/issue-84-c-build-layer.md` section 7, steps C1-C7. Details of the layer: `sdk/README.md`.

## Before flashing

On 2.5 or 2.6, card with nothing valuable on it, full battery, recovery card ready (`build/stock-recovery/card/DCOLYMP/E0689999.BIN`).
Have a phone ready to photograph the screen. Write down what lens and settings you use so a second look is comparable.

## The test

| # | Do this | Pass if | Fail if |
|---|---|---|---|
| 1 | Flash the card file. When the camera is back on: MENU > Setup > FIRMWARE | BODY shows **2.6** | **2.5** (the start-up code did not run), **2.?** (the self test failed: one of the three RAM areas did not hold what was written, or the work table was empty), or the camera does not boot |
| 2 | Live view in P, A, S, M, ART 1-6 and iAUTO, AF | a white "2.6" at the left edge, same place and size as stage 0 (photo of the screen in P and in M) | no text, text in another place, garbled pixels, picture flicker you did not see in stage 0 |
| 3 | MF with PEAKING off, then PEAKING red / yellow / white if the camera has the row; face detect on and off | the text and the peaking marks behave as on stage 0 | text missing while peaking is on, marks missing |
| 4 | MENU, playback, Live Control (OK), half-press, one photo, a burst of 5, sleep and wake | no text over menus or playback, no stale text left after you return, photos saved, no hang | text over menus, hang, a photo missing |
| 5 | Movie button (record 10 s), magnify x7 and x10, HDMI if you have a cable | no hang; no "2.6" in the recorded movie; no text on HDMI | hang, text in the movie |
| 6 | Look at the live view cadence by eye (move the camera) | not slower than stage 0 | clearly slower or stuttering |
| 7 | Power off, hold **OK** while powering on with the recovery card | the updater runs (that is the pass; you can stop it at the menu) | updater does not start |

After the photos: on the computer, `cd tools && uv run --no-project --with pillow --with rawpy python -I photo_check.py "/Volumes/NO NAME/DCIM"` should print 0 errors.

## What a result means

| What you see | Meaning |
|---|---|
| All 7 pass | The layer is camera-proven. Tell me and I move #84 to done. |
| BODY **2.?** | The self test found a problem. Note it, take photos of the FIRMWARE screen, and do nothing else. It tells me which of three tested RAM spots or tables failed. |
| BODY **2.5** | The start-up code was not reached: recover (below) and tell me. |
| Text differs from stage 0 only | Photograph both and tell me which step. |

## If it freezes

Write down the step and the last button pressed, **pull the battery**. If the camera does not boot normally, recover below.

## Recovery

Card formatted in a computer or another camera if this one does not boot: `DCOLYMP` holding only the stock `E0689999.BIN` from `build/stock-recovery/card/`, full battery, hold **OK** at power-on.
Then flash 2.6 again the same way, from `build/e-p1-v26/card/`.

## Host evidence (before the flash)

Reproduction gate: the layer rebuilds stage 0 byte for byte (sha256 `ed100c41c38efd3d96bccc6136d2e7ccbb5c721135d5b03af452bcff3aa7601f`, 195 ops). Simulator suites abi, rt, tick, tick0, tickdef, sdk0 and the host suites pass; every stock thunk keeps the registers and the stack the way the stock callers expect. Risk the simulator cannot show: the two new RAM windows (0xAF339E5F, 0xAF339E90, 0xAF339FBF) have never been written on a camera, which is step 1.

## Result

2026-12-10, owner: **passed**, all steps working ("confirmed all working"). No photos or file listing were sent.
