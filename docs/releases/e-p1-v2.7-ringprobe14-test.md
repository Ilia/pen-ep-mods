# E-P1 ringprobe14 — one aperture step after a sustained turn

E068 only · `builds/e-p1-v27-ringprobe14.json` · `DCOLYMP/E0689999.BIN`

SHA-256 `275c34fb5a0ee23cffe651c6aa823a9f641f0f4aeb7a4668d09a5cde8966f7f3`

Original 17mm f/1.8 **1.1**, clutch forward. Plain S-AF (+MF off).
After the 128 active and 32 post-clear reads, the camera can request
**one** stock aperture step. It takes eight same-sign replies and
allows at most one opposite reply. No adjustment during sampling.
One trial per boot; use normal power-on between tests.

## Flash and rest

1. Full battery, mode dial P. With power off, insert the prepared card.
   Hold OK, switch on, release OK. The screen stays black. Leave power
   and covers alone until the lamp blinks. Switch off. Start normally.
   BODY remains 2.6. Recovery is the same procedure using only
   `build/stock-recovery/card/DCOLYMP/E0689999.BIN` in the card's DCOLYMP.
2. Check P, plain S-AF, clutch forward, 4:3, Natural, IS and face
   detection off. Look for `P14 GT` (partly under the mode icon).
   Focus on a detailed target, release fully, wait two seconds.
3. Switch to A, keep hands off the ring and shutter. Photograph the
   entire LCD after the counters stop. The A-mode f-number can differ
   from P's. Check that it stays put at completion.
4. Expect `8`, `ON OFF 12 02`, `ER CL 0 0`, `TX N 80 80`,
   `PN PX 20 0`, `CH 0` and **`AV RC 0 0`**. All numbers are hex.
   [Probe 13 LCD key](e-p1-v2.7-ringprobe13-test.md#flash-once-then-test-at-rest);
   `AV RC` replaces `W1 P1`.

**Stop on focus movement, unexpected exposure changes, errors or
abnormal operation.** If stalled return to P and allow a few seconds
for cleanup. Photograph the LCD and power off normally, lens mounted.

## One step in each direction

After normal rest, set A to f/2.8 with the body dial and note the
value. Return to P, power off. For each direction:

1. Start normally in P, focus and release as above. Begin turning
   **in P**, switch to A without pausing and keep turning through
   `PN 20`. First clockwise as viewed from behind the camera, then
   counterclockwise on another boot. Watch sharpness throughout.
2. Note the A-mode f-number just before and just after completion.
   Photograph the whole LCD. `AV 3` means the next stepper was called
   (clockwise); `AV 4` means previous (counterclockwise). Confirm
   one change, then an opposite change, from the actual f-numbers.
   `RC` is the raw return, not an f-number; `80` can mean unavailable.
   Further turns should have no effect until the next power cycle.
3. `AV 0` means no qualifying turn; `1/2` pending; `5` missing queue
   or dial registration; `6` send failed; `7` expired or interrupted;
   `8` UI guard rejected. Report the screen if the step is missing.

## Controls

Check body dial and S-AF at two distances. In P check MF, then S-AF+MF
after lock, and restore plain S-AF. On separate boots interrupt a trial
before clear by focusing at a different distance without turning, then
by switching back to P. Expect no aperture request, and `OFF 02` if
reporting was enabled. Record errors, focus travel and lock. Check a
captured image and EXIF against the displayed f-number after a successful step.

## Camera results — 2026-12-20

**Hands off:** completed in A at f/2.8. State `8`, `GT 0`, `ON OFF 12 02`,
`ER CL 0 0`, `TX N 80 80`, `+ - 1 0`, `ZE NA 0 7F`, `UP DN 1 0`,
`PN PX 20 0`, `CH 0`, `AV RC 0 0`. The isolated +1 seen at rest on
probe 13 recurred. No aperture request. The UI step path still needs
a sustained turn; use the displayed f/2.8 as the starting value.

**Clockwise from P:** final LCD still shows f/2.8. `TX N 80 80`,
`+ - 1 4F`, `ZE NA 0 30`, `ER CL 0 0`, `PN PX 20 0`, `CH 0`.
One positive, 79 negative and 48 absent replies account for all 128.
The turn met the threshold. A close-up shows **`AV RC 7 0`**:
the pending request expired at eight LV passes or lost eligibility.
No aperture step reported. Live `C6` differs from stored `C0` in
the later photo; `CH 0` checks sampled frames, not subsequent AF.
The photo cannot date that change relative to expiry.
