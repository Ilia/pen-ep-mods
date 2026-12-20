# E-P1 ringprobe16 — one step in the observed shooting loop

E068 only · `builds/e-p1-v27-ringprobe16.json` · `DCOLYMP/E0689999.BIN`

SHA-256 `da2e2dd028f5f2bac917e668910fa81c5fbb11785681f3055cacfc3ac33789ff`

Original 17mm f/1.8 on 1.1, clutch forward, plain S-AF. One trial
per boot. Probe 15 saw the wake at `6F3BA231`. This build requires
that caller, the default shooting table and an idle or aperture UI.

## Hands off first

1. Fully charged battery, power off, mode P. Insert the card. Hold
   OK, switch on and release OK. Leave power and covers alone through
   the black screen until the lamp blinks. Switch off, then start
   normally. Check `P16 GT` (BODY still 2.6). Stock recovery uses the
   same procedure with only `build/stock-recovery/card/DCOLYMP/E0689999.BIN`
   in the card's DCOLYMP folder.
2. Use 4:3, Natural, IS and face detection off. In P, focus on a
   detailed target, release fully and wait two seconds. Switch to A
   without touching the shutter or ring. Photograph the full LCD once
   settled, before pressing the shutter again.
3. Expect state `8`, `ON OFF 12 02`, `ER CL 0 0`, `TX N 80 80`,
   `PN PX 20 0`, `CH 0`, matching `C6` and `C0`, `AV RC 0 0`
   and no change to A's aperture. Numbers are hexadecimal.

Stop on focus movement during a turn, errors, unexpected exposure
changes or abnormal operation. Return to P, allow a few seconds for
cleanup and power off normally with the lens mounted.

## One step each way

1. After a clean control set A to f/2.8 using the body dial. Return
   to P and power-cycle. Focus, release and wait two seconds.
2. Start turning **clockwise in P**, viewed from behind the camera.
   Keep turning through the switch to A until the counters settle.
   Watch sharpness throughout. Record A's f-number before and after
   completion. Photograph the full LCD before touching the shutter,
   mode switch or dial. If no step, report this screen.
3. Expect `UI CT 6F3BA231 7D0` (or `4`), `AV 3`, and one real
   aperture change. `AV C` means the active table wasn't the default;
   `RC` then gives its address. Otherwise `RC` is the raw return
   (`80` may mean unavailable). See [remaining codes](e-p1-v2.7-ringprobe15-test.md#reading-the-last-rows).
4. After a successful step take a photo for EXIF. Return to P and
   power-cycle. Repeat counterclockwise; expect `AV 4`, the opposite
   step and stationary focus. Check EXIF and run the [dial, AF, MF and
   interruption controls](e-p1-v2.7-ringprobe14-test.md#controls).

## Camera results — 2026-12-20

**Hands off:** A f/2.8, state `8`, `ON OFF 12 02`, `ER CL 0 0`,
`TX N 80 80`, `+ - 1 0`, `ZE NA 0 7F`, `UP DN 1 0`, `PN PX 20 0`.
`C6 = C0 = 0513`, `CH 0`. `AV RC 0 0`, `UI CT 0 0`, `AG 0`.
The isolated +1 did not request an aperture step.

**Clockwise from P:** the A-mode display changed from **f/2.8 to
f/3.2**. State `8`, `ON OFF 12 02`, `ER CL 0 0`, `TX N 80 80`,
`+ - 1 35`, `ZE NA 0 4A`, `PN PX 20 0`. Matching `C6` and `C0`,
`CH 0`. `AV RC 3 0`, `UI CT 6F3BA231 7D0`, `AG 0`. First confirmed
displayed step.

**Counterclockwise on the next boot:** the A display returned from
**f/3.2 to f/2.8**. State `8`, positive replies and no negative
replies, `ON OFF 12 02`, `ER CL 0 0`, `TX N 80 80`, `PN PX 20 0`.
`C6 = C0 = 045C`, `CH 0`. `AV RC 4 0`, `UI CT 6F3BA231 7D0`,
`AG 0`. Both directions now have an observed one-step change.

**Optical check passed:** the owner confirmed “images stayed focused”
throughout both turns. `PC200883.JPG` and `PC200883.ORF` both record
17mm, f/3.2, 1/80 s. The prior f/2.8 pair is 45mm; no 17mm reverse
frame from this test was present. The reverse LCD result stands.
