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

1. Set f/2.8 with the body dial in A. In P focus on detail, release
   fully, wait two seconds, then switch to A. Wait for `7`.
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
