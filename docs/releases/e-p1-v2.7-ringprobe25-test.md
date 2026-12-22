# E-P1 ringprobe25 — read-only private status on the 45mm and 25mm

E068 · `builds/e-p1-v27-ringprobe25.json` · `DCOLYMP/E0689999.BIN`

SHA-256 `1180433693e528b8b585c95c861713ec20e9c9856f5d3a5cdb78840e59b3fefb`

**This probe does not change aperture and does not send focus, ring-on
or encoder-enable commands.** It asks the lens for its private function
list (`C1 02 00 00`) and, if the list is nonempty, reads private status
(`C1 00 00 06`) while A + plain S-AF is idle. It accepts any native
lens, not only the original 17mm. It is not the aperture build.

Use a full battery and the [probe 21 installation
procedure](e-p1-v2.7-ringprobe21-test.md). Check **P25 ID** on the LCD
(BODY 2.6). Use single frame, Natural, 4:3, IS and face detection off.

## Test each lens

1. In **P**, select **S-AF** with **no MF underneath**. Half-press to
   focus, release fully and wait two seconds. Switch to **A**.
2. Leave the ring alone for five seconds and photograph the whole LCD.
   `ST` is the second number on the second row.
3. Turn the lens ring slowly clockwise for five seconds, stop, then
   anticlockwise for five seconds. Watch the image: **report any focus
   movement immediately**. Photograph the LCD again.
4. Half-press once and release. Normal AF should work. Photograph the
   LCD if `ST` changes.
5. Repeat with the other lens. Note which lens and its firmware
   version (the E-P5's firmware screen can show it, or use EXIF).

The 45mm is expected to stop at `ST 6` (empty function list) after one
request. The 25mm should reach `ST 7` and count replies in `N`.

## Reading the screen (hexadecimal)

| Label | Meaning |
|---|---|
| `P25 ID` | Lens class and live-view passes |
| `ST ER` | State and error: `6` = no private functions, `7` = polling, `8` = finished, `9` = interrupted, `5` = invalid reply, `3` = transport error |
| `TX N` | Requests sent / valid private status replies |
| `W1 SW` | Private function word / latest private status word |
| `AK LN` | Reply sum / declared length |
| `+ -` | Replies with positive / negative signed samples |
| `ZE NA` | Zero samples / replies with no signed sample present |
| `UP DN` | Sum of positive / negative magnitudes |
| `NZ GT` | Last signed sample / stock ring gate |
| `C6 CH` | Focus position / changes seen |

**Result wanted:** does `SW` ever become nonzero, and do `+` or `-`
increase when the ring turns? A zero `SW` with only `NA` increasing
means the lens returns no private dial data. Photograph the screen
rather than describing it from memory.

If focus moves during a turn, an error appears, or AF stops working,
stop and photograph the screen. Restore stock with the recovery card
if anything behaves abnormally.
