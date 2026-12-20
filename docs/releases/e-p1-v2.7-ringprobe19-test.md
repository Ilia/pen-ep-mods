# E-P1 ringprobe19 — resume after a pause

E068 only · `builds/e-p1-v27-ringprobe19.json` · `DCOLYMP/E0689999.BIN`

SHA-256 `9870230d879693f446198bc87bd24bfa5c4e77f90ed7072f1cfd8b0af97e64b4`

Original 17mm f/1.8 firmware 1.1, clutch forward, plain S-AF,
4:3, Natural, IS and face detection off. Use a full battery.
With power off in P, insert the card, hold OK and switch on. Release
OK. Leave power and covers alone through the black screen until the
lamp blinks. Switch off. Start normally and check `P19 GT`; BODY
still reads 2.6. Stock recovery uses the same procedure with only
`build/stock-recovery/card/DCOLYMP/E0689999.BIN` in DCOLYMP.

## Test

1. Start directly in A, set f/2.8 with the body dial, then switch
   to P. Focus on a detailed subject, release fully and wait two
   seconds. Switch to A. Keep hands off the ring until `7` appears.
   Check the aperture holds and `CW CC` stays zero at rest.
2. In A, turn clockwise (from behind the camera) until the f-number
   rises. Stop for two seconds. Check it holds, then turn clockwise
   again. Does the number rise a second time?
3. Pause for two seconds and turn anticlockwise. Check the number
   falls and stops when you stop. Watch sharpness throughout.
   Repeat after `WN` advances and state `7` returns if possible.
4. Photograph the entire LCD before touching the shutter or dial.
   If a turn fails, capture the display then. Report any change
   during the pauses. After cleanup check the [body dial and focus
   controls](e-p1-v2.7-ringprobe14-test.md#controls).

Stop on focus movement, continued adjustment at rest, errors or
abnormal operation. Return to P, allow cleanup and power off
normally with the lens mounted. Report state `C` before retrying.

## Reading the screen

Values are hexadecimal. `DR` counts expired requests discarded;
it can increase without ending the session. `BR` counts requests
in the current burst. At `C` (12) pause before turning again.
`CW CC` counts successful calls, `AT` the sample index of the last
request in this window. `WN` counts completed windows. `RS` records
a failed running check: `1` lens identity, `2` shooting eligibility,
`3` focus position. Other stops can leave `RS 0`; include `AV RC`,
`ER CL`, `C6 CH`, `AT C0` and `ON OFF` in the photo.

One P → A session per boot. Four windows maximum, each bounded by
1,024 reads and 1,024 live-view passes. A clean window briefly
leaves `7` for clear and recheck; expect `8` after the fourth.
`9` means early stop, including the session cap of `30` (48)
successful calls. At a normal end expect `OFF 02`, `PN PX 20 0`,
`CH 0` and no errors.

## Camera results — 2026-12-20

**Pause and restart passed.** The owner confirmed the second clockwise
turn after pausing, and the test worked as expected. LCD in A at f/4.5:
`CW CC 8 4`, `AV RC 4 0`, `UI CT 6F3BA231 7D0`, `AT 246`, matching
`C6` and `C0`, `CH 0`, `DR BR 0 2`. No timeout was recorded in this run.

**Renewal was not reached.** State `9`, `TX N 3BE 3BE`, `WN RS 0 0`,
`ON OFF 12 02`, `ER CL 0 0`, `PN PX 0 0`. The 1,024-pass ceiling
reproduced this stop in simulation with all 958 replies accepted.
The display does not directly report the pass count.
