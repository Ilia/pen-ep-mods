# E-P1 2.7 overlays8, clean live view: camera test (not a release)

Card file: `build/e-p1-v27-overlays8/card/DCOLYMP/E0689999.BIN` · BODY 2.6

SHA-256 `d74c5a3d61587d81549fc7c8dee8adb0b8b908c99691b31927e17c2e06e7664d`

**Camera result, 2026-12-23: pass** (owner), for the picture-only style in MF, the way back, Live Control and MENU and back. Not reported
one by one: AF, playback, power-off, a photo, the histogram (4, 5, 7) and step 8.

`overlays7` (camera pass 2026-12-23) plus two things: the camera's picture-only INFO style now hides everything of ours too (#51), and
the film name and the meter leave Live Control and the Fn picker alone.

| # | Do this | Pass if |
|---|---|---|
| 1 | MENU > Setup > FIRMWARE | BODY **2.6** |
| 2 | **Clean view.** MF, a film look, both overlays ON, PEAKING yellow. Press INFO until only the picture is left | Name, bar, corner marks **and peaking** are gone |
| 3 | Press INFO again, right round the cycle | Everything of ours is back in every other style, same colours |
| 4 | The same in AF | The name goes in the picture-only style and comes back |
| 5 | In the picture-only style: power off and on, MENU and back, playback and back, take a photo | Still clean; no stray pixels |
| 6 | **Live Control.** MF, both overlays ON: press OK, move through the settings, leave | No name or bar over the help text; both back afterwards |
| 7 | MF, histogram style | Look only: the bar lies on the histogram. Say whether it bothers you |
| 8 | Hold OK at power-on with the card in | The updater starts |

**Before flashing anything else:** Fn on a stock function, Image Aspect 4:3, Picture Mode Natural, IS off. If it freezes: pull the battery;
recovery as in `e-p1-v2.7-overlays6-test.md`.

## Checked on the computer, not on a camera

10 of 10 host checks on the exact card file. New: with the values read from the owner's photos of the probe, the picture-only style hides
the plane in MF and AF, with and without peaking, and every other style brings the same picture back; in Live Control only peaking stays.
`overlays7` fails it. The host cannot press INFO on the running camera, so steps 2 to 6 stay camera steps.
