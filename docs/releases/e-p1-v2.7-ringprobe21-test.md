# E-P1 ringprobe21 — keep turning past 48 steps

E068 · `builds/e-p1-v27-ringprobe21.json` · `DCOLYMP/E0689999.BIN`

SHA-256 `92b1f066d867ad0618c4f0c64343e8f0a56302cb9d5bedf34a58ea70691bf871`

Use the original 17mm f/1.8 firmware 1.1, clutch forward, plain S-AF,
4:3, Natural, IS and face detection off. With a full battery and
power off in P insert the card. Hold OK, switch on and release OK.
Leave power and covers alone through the black screen until the
lamp blinks. Switch off, then start normally. Check `P21 GT`, BODY
2.6. Stock recovery uses the same procedure with only
`build/stock-recovery/card/DCOLYMP/E0689999.BIN` in DCOLYMP.

## Check the top row before turning

For a fresh trial, set f/2.8 with the body dial in A, switch to P
and restart normally. If still in state `0`, just switch to P.

1. In P, push the lens ring forward so the distance scale is hidden.
   Press OK, select the AF mode field, choose **S-AF** and confirm
   with OK. Check the screen says `S-AF` **without `MF` underneath**.
2. Half-press to focus on detail, release fully and wait two seconds.
   In P look for `P21 GT 0000000F 00000000`. The first number is
   the probe state; `F` means it has seen idle P and is waiting for A.
3. Switch to A. Wait for **`P21 GT 00000007 00000000`**. If this
   does not appear, photograph the whole LCD without turning the ring.
   `C6` is live focus position, not an aperture or a turn counter.

## Extended turn test

1. Make a small clockwise turn. The f-number should rise and `C6`
   should stay fixed. If focus moves, stop and photograph the LCD.
2. Alternate clockwise and anticlockwise, staying away from the
   aperture limits. Pause for a second between turns. Check the
   f-number moves only while turning and the subject stays sharp.
3. Watch `CW CC`. **When both reach at least `18`** (hexadecimal
   for 24 each), pause, then try one more turn each way. Both
   counters should still advance. Photograph the full LCD before
   touching the shutter. If it stops early, photograph that instead.
4. After the photo, switch to P to end the trial. Check for `OFF 02`,
   no errors and normal body dial and AF operation.

This probe still stops after four clean windows. A brief break while
`WN` advances is expected; wait for `7`. `BR C` means 12 requests
in one burst: pause, then resume. See [diagnostics](e-p1-v2.7-ringprobe19-test.md#reading-the-screen)
for other fields. The old combined `30` cutoff no longer applies.
Stop on focus movement, continued changes at rest, errors or abnormal
behavior. Return to P, allow cleanup and power off normally with the
lens attached. Report state `C` before trying again.

## Camera observations — 2026-12-20

First attempt: `S-AF` with `MF` underneath, state `0`. The owner
confirmed the wrong AF mode was selected. They
observed focus movement and a changing `C6` reading (`0486`).
The probe was still waiting for idle P. The extended turn test
requires a retry in plain S-AF.

Retry in A at f/2.2: `9`, `WN RS 0 2`, `CW CC A 11` (27 successful
calls), `AV RC 4 0`, `AT 26D`, `DR 0`, `ON OFF 12 02`, `ER CL 0 0`.
The current focus `C6 04E3` differs from `C0 04E6`. `CH 0` covers
only replies reaching the focus check. The owner may have touched
the shutter. The photo cannot identify which check failed or when
focus changed. Repeat with the shutter untouched after entering A.

The owner then confirmed normal operation without a timeout while
awake, with state `9` when the sleep timer kicks in. No counter photo
for this run; the total and the exact sleep/wake gate are unknown.
