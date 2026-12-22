# E-P1 ringprobe23 — take a photo and keep turning in A

E068 · `builds/e-p1-v27-ringprobe23.json` · `DCOLYMP/E0689999.BIN`

SHA-256 `36dc6bd5ef9cfc25af3224de928697961ddccbac57dcc8c028157f0b654d826e`

Original 17mm f/1.8 on lens firmware 1.1. Use a full battery and
the [probe 21 installation procedure](e-p1-v2.7-ringprobe21-test.md).
Check **P23 GT** on the LCD (BODY still reads 2.6). Use single-frame
drive, 4:3, Natural, IS and face detection off. Set sleep to a few
minutes so waking up doesn't become part of the capture test.

## Two shots, no mode change between them

1. Push the lens ring forward so the distance scale is hidden.
   In **P**, select **S-AF** with **no MF underneath**. Half-press
   to focus on detail, lift your finger completely and wait for `F`
   in the first number on the top row.
2. Switch to **A** and wait for `7`, `ON OFF 12 0`, `ER CL 0 0`.
   Ignore leading zeroes. Turn the ring to about f/2.8 or f/4.
   Stop turning. Take a phone photo of the LCD for comparison.
3. Take **one normal picture**, let go of the shutter completely
   and keep your hands off the ring. **Stay in A.** When live view
   returns, wait two seconds and take a phone photo of the entire
   LCD, **before turning again**. A brief `9` is OK. Look for `7`
   again. The aperture should not drift while you wait.
4. Only at `7`, turn clockwise as viewed from behind the camera.
   The f-number should rise. Stop, pause, then turn anticlockwise:
   it should fall. Focus should stay put throughout both turns.
5. Repeat step 3 on a subject at a different distance. Normal S-AF
   may move focus for the photo. After `7`, try anticlockwise first,
   then clockwise. Photograph the LCD again. Report whether either
   shot needed a mode change or whether any step happened at rest.

## If it doesn't come back

If still at `9`, leave the ring alone and take one more LCD photo
five seconds later **before changing mode or touching the shutter**.
Include `FG FS`, `KY ST` (or `UI CT`), `C6 CH`, `AT C0`, `AV RC`,
`ON OFF` and `ER CL`. A screen photo at the point of failure is
more useful than another shot with the E-P1.

* `9` with `FG 9` means release execution stopped the trial.
  `KY 3` is both switches released; `1` is half held, `0` both held,
  `2` full only. `ST` counts stable passes in hex through `F`.
  The next qualifying pass starts fresh checks. `KY 3` alone isn't ready.
* `9` with `FG 2` after sleep still needs the [P → F, A → 7
  gesture](e-p1-v2.7-ringprobe22-test.md#camera-test). `8` with `WN 4`
  is normal completion. `CW CC` survives automatic recovery; the
  deliberate P → A restart resets it.
* If focus moves during a ring turn, aperture moves at rest, an error
  appears, or cleanup is uncertain (`C` or `9` without `OFF 02`),
  stop and photograph the screen. Leave the lens attached and power
  down normally after card activity stops.

## Camera observation — 2026-12-22

The owner reported `7` with a brief `E`. The LCD shows A, f/2.5,
1/80 s, `7`, `ON OFF 12 0`, `ER CL 0 0`, `WN RS 1 0`, `CH 0`
and `CW CC 3 4`. `E` is the normal post-clear check at the end
of a full window. One window completed and sampling is active again.
The direction counters span windows and automatic restarts. To check
new motion after a shot, compare them with `3 4` after each turn
without leaving A. The screen alone cannot identify a release restart.

The owner also saw `9` on a **half-press**.

The next photo, after turning the **lens ring** back and forth, shows **A,
f/2.8, state `8`**, `WN RS 4 0`, `TX N 400 400`, `PN PX 20 0`,
`ON OFF 12 02`, `ER CL 0 0`, `CH 0` and nonzero counts both ways.
The fourth window finished normally. The ring cannot restart a
stopped session. If the camera stayed in A throughout, it resumed
before finishing. The photo doesn't show the exact moment of recovery.

**Half-press recovery passed.** After P → `F`, A → `7`, the owner
confirmed `7 → 9 → 7` on a half-press and full release without
taking a picture or touching the dials or ring.

**Post-capture recovery passed.** The owner then took two photographs
in A and confirmed that the lens ring adjusted aperture in both
directions after each shot without a mode change. The four-window
limit still applies. Recovery from `8` or sleep still requires P → A.

**Long sleep:** the owner saw `9` after waking. The LCD showed A,
f/4.5, `TX N 184 184`, `WN RS 3 2`, `FG FS 2 0745`, `C0 0745`,
`CH 0`, `ON OFF 12 02`, `ER CL 0 0`, `AV RC 0 0`. Live view
stopped before the fourth window finished. Focus matched at that
check. The owner confirmed returning to P then A restored `7`.
