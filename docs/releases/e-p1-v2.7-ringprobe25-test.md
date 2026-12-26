# E-P1 ringprobe25 — read-only private status on the 45mm and 25mm

E068 · `builds/e-p1-v27-ringprobe25.json` · `DCOLYMP/E0689999.BIN`

SHA-256 `1180433693e528b8b585c95c861713ec20e9c9856f5d3a5cdb78840e59b3fefb`

**This probe does not change aperture and does not send focus, ring-on
or encoder-enable commands.** It asks the lens for its private function
list (`C1 02 00 00`). Only a valid reply with exactly one nonzero
function word starts the 64 private status reads (`C1 00 00 06`).
The camera must be idle in A with plain S-AF.

Use a full battery and the [probe 21 installation
procedure](e-p1-v2.7-ringprobe21-test.md). Check **P25 ID** on the LCD
(BODY 2.6). Use single frame, Natural, 4:3, IS and face detection off.

## Start with the 45mm

1. In **P**, select **S-AF** with **no MF underneath**. Half-press to
   focus, release fully and wait two seconds. Switch to **A** and keep
   your hands off the ring and shutter.
2. Read the **first number** on row two (`ST ER`). Photograph the whole
   LCD with a phone before touching the shutter. Label the photo with
   the lens name: `ID` alone cannot distinguish these lenses.
3. Expect `ST ER 6 0`, `TX N 1 0`, `AK LN C3 2`. This means the lens
   returned an empty list. **Stop here.** The probe did not start any
   status reads. Turning the ring now cannot add evidence.
4. If it reaches `8` instead, keep that photo as the hands-off result
   and follow the turn trials below. For any other final state, send
   the photo before continuing.

## Test the 25mm

Switch off before swapping lenses. Start normally in P with the 25mm.
Keep probe 25 installed. Repeat the hands-off test, waiting for `7`
(reading) to become `8` (finished). Photograph the LCD. The published
25mm v1.1 firmware predicts `W1 01000000`, `AK LN C7 23`. A completed
window shows `TX N 41 40` (one inquiry and 64 replies). If `ST` stays
at `6`, photograph the LCD and stop.

**Turn trials for a lens that reached `8`:**

1. Switch off and start normally in P for each trial. Switching modes
   alone does not restart the probe. Focus and release as above.
2. Switch to A. **As soon as `ST` reads `7`,** turn the lens ring
   clockwise as seen from behind the camera. Stop at `8`. Photograph
   the LCD before touching the shutter. If you missed `7`, repeat.
3. Start again and turn anticlockwise this time. Label each photo with
   the direction. Compare focus during each turn with the starting image.
4. After the last photo, half-press and release to check normal AF.

## Reading the screen (hexadecimal)

| Label | Meaning |
|---|---|
| `P25 ID` | Lens class and live-view passes |
| `ST ER` | State and error: `6` = empty list (`LN 2`) or zero word (`LN 6`), `7` = polling, `8` = finished, `9` = interrupted, `5` = invalid reply, `4` = missing reply, `3` = transport error |
| `TX N` | Requests sent / valid private status replies |
| `W1 SW` | Private function word / latest private status word |
| `AK LN` | Reply sum / declared length |
| `+ -` | Replies with positive / negative signed samples |
| `ZE NA` | Zero samples / replies with no signed sample present |
| `UP DN` | Sum of positive / negative magnitudes |
| `NZ GT` | Last signed sample / stock ring gate |
| `C6 CH` | Current focus position / sampled passes away from the starting position |

`SW` and `LN` describe the last reply. `NA 40` at `ST 8` means all
64 replies omitted the dial field. `LN 23` is two bytes short of the
minimum `25` for a signed sample. Report any `+` or `-` counts, any
unexpected length, or `ST 5` with a nonzero `SW`. An unexpected field
needs checking against rest and opposite turns before we can use it.

If focus moves during a turn, an error appears, or AF stops working,
stop and photograph the screen. Restore stock with the recovery card
if anything behaves abnormally.
