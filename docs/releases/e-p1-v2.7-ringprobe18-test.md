# E-P1 ringprobe18 — aperture changes during rotation

E068 only · `builds/e-p1-v27-ringprobe18.json` · `DCOLYMP/E0689999.BIN`

SHA-256 `d3ea740e949935d0348135f976d58f978d4900919936c40db8999ddb8f8dba83`

Original 17mm f/1.8 firmware 1.1, clutch forward, plain S-AF. One
P → A session per boot. **Turn while state `7` is active.** At most
1,024 active reads or 12 successful calls. No need to restart between
directions in that window.

## Flash and check at rest

1. Full battery, power off, P. Insert the card. Hold OK, switch on,
   release OK. Leave power and covers alone through the black screen
   until the lamp blinks. Switch off; start normally. Check `P18 GT`;
   BODY still reads 2.6. Stock recovery uses the same procedure with
   only `build/stock-recovery/card/DCOLYMP/E0689999.BIN` in DCOLYMP.
2. Use plain S-AF, 4:3, Natural, IS and face detection off. Focus
   on a detailed subject in P, release fully, wait two seconds and
   switch to A without touching the ring. Watch the native aperture.
3. Wait for `8`, then photograph the entire LCD before refocusing.
   Expect no change, `CW CC 0 0`, `AV RC 0 0`, `CH 0`, `C6` matching
   `C0`, `TX N 400 400`, `ON OFF 12 02`, `PN PX 20 0`, `ER CL 0 0`.
   Values are hexadecimal.

Stop on any focus shift during a turn, runaway stepping, errors or
abnormal operation. Return to P, allow cleanup, power off normally
with the lens mounted.

## Clockwise, pause, reverse

1. After the rest check set A to f/2.8 with the body dial. Return to
   P, power-cycle, focus, release and wait two seconds.
2. Start turning clockwise as viewed from behind the camera while
   switching P → A. **Stop as soon as the displayed f-number rises.**
   Check whether it changed during rotation and stopped when you
   stopped. Watch subject sharpness throughout.
3. Still in A, while `7` is active, turn counterclockwise until the
   f-number falls. Stop. If the window ended, record the screen.
   Photograph the LCD before touching a dial or the shutter. After
   cleanup save a frame for EXIF, preferably at f/2.8.
4. Check the [dial, AF, MF and interruption controls](e-p1-v2.7-ringprobe14-test.md#controls).
   During interruptions judge whether **new** steps stopped; steps
   already made while turning are expected to persist.

## Diagnostics

`CW CC` counts next/previous calls that returned zero. `AT C0` shows
the sample count at the last request and initial focus. `AV 3/4` means
next/previous called; `RC` is the raw return. `UI CT` should identify
`6F3BA231` and item `7D0` or `4`. `AV C` reports another table in
`RC`; `D` means the UI claimed a request. `AV 7` expires after two
live-view passes. A stale or reversed turn can drop back to `AV 0`.
State `9` can mean an interruption, the step limit, pass limit or a
UI failure. Check `OFF 02` after an enabled session. State `C` means
cleanup is uncertain; report it before further trials.

## Camera results — 2026-12-20

The owner saw aperture move to f/4, then reported it stayed there
even after reflashing. The subsequent pre-power-off LCD shows A f/4,
state `9`, `ON OFF 12 02`, `ER CL 0 0`, `TX N 3F 3F`, `+ - 1 0`,
`ZE NA 0 3E`, `PN PX 0 0`, `CH 0`. `AV RC`, `UI CT`, `CW CC` and
`AT` all zero. This session was interrupted and cleared after 63
reads, with no step requested. It did not record the earlier change
to f/4. Live `C6 053C` differs from starting `C0 053A`; the photo
doesn't establish when it changed.

**Body dial passed:** the owner confirmed the aperture dial still
works normally. No body control lock observed.

**Clockwise retry:** the owner reported that the f-number rose to
f/3.5. The requested starting value was f/2.8. The aperture stopped
when the ring stopped and the image stayed focused. Turning again
after a pause did not adjust aperture. This was a pause in rotation,
not a camera restart. The owner also confirmed anticlockwise works.
Once the on-screen numbers settle, turning has no effect.

**Endpoint LCD:** A f/2.8, state `9`, `ON OFF 12 02`, `ER CL 0 0`,
`TX N 228 228`, `+ - 60 4C`, `ZE NA 0 17C`, `CH 0`, `AV RC 7 0`,
`UI CT 6F3BA231 7D0`, `CW CC 4 6`, `AT 227`. Ten successful UI
calls, then a request expired. Only one further sample was recorded.
The subscription was cleared before either cap. See the
[resume test](e-p1-v2.7-ringprobe19-test.md).
