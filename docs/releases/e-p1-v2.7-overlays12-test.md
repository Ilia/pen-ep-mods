# E-P1 2.7 alpha 4 (overlays12): camera test (not a release)

Card file: `build/e-p1-v27-overlays12/card/DCOLYMP/E0689999.BIN` · BODY 2.6

SHA-256 `f6296f27373ae9764a1c77fb0f91b32204743c027ce5b7ea3930384097442dad`

**Camera result, 2026-12-23** (owner, photo): for the first 30 s or so after power-on the stock icon and our number both show, the icon
over the number. The GUI asks for the mark once at power-on, before our first reading, and then not again until its power-on display
ends; the hook waited for our number to be drawn. `overlays13` answers from the BATTERY % row instead. Superseded.

`overlays11` with the **battery percentage in place of the stock battery icon** (owner, 2026-12-23: the number beside the icon looked
odd):

- While the number shows, the camera's own battery icon is not drawn: a 7-byte hook at the start of the camera's battery-mark
  function (0x6F37CFD2) answers "no icon" (255, what stock answers on mains power and for a full pack after its power-on display).
- The number moves into the icon's place, x 280..315, level with where the icon was.
- **The low-battery warning stays stock.** When the camera's level drops to its warning step (the blinking icon), the hook steps
  aside and our number disappears: the stock blinking icon is the warning, as it is without this firmware.
- Only in live view, and only while the number is on screen: with BATTERY % OFF, before the first reading, in the picture-only INFO
  style or Live Control, the stock icon behaves exactly as stock.

| # | Do this | Pass if |
|---|---|---|
| 1 | MENU > Setup > FIRMWARE | BODY **2.6** |
| 2 | BATTERY % ON, power off and on, live view. Watch the top right for the first minutes | At first the stock icon (as stock, until our first reading, up to about 2.5 min); once the number appears, the icon goes and the number stands in its place. Say if both ever show at once, or neither for long |
| 3 | BATTERY % OFF | The number goes; the stock icon behaves as stock again (it shows at power-on) |
| 4 | INFO round the cycle; Live Control (OK); MENU and back; playback and back | Nothing missing or doubled at the top right in any of them |
| 5 | FILM NAME and FOCUS METER ON, MF, PEAKING on | Name and number clean; no stray dots after Live Control |
| 6 | If you can: run the battery down until the stock icon blinks | The number disappears and the stock blinking icon shows; it does not come back above the warning |
| 7 | Hold OK at power-on with the card in | The updater starts |

**Before flashing anything else:** Fn on a stock function, Image Aspect 4:3, Picture Mode Natural, IS off. If it freezes: pull
the battery; recovery as in `e-p1-v2.7-overlays6-test.md`.

## Checked on the computer, not on a camera

7 of 7 host checks on the exact card file (`node emulator/check_e068.mjs --build e-p1-v27-overlays12 --menu-only`). New: the
image's own mark function, called as the GUI calls it, in 240 combinations (hide byte, live view, level 100 / 75 / 50 / 1 / 0, class,
the power-on display flag): with our number off it answers exactly as the stock code reads (as disassembled); with the number on
screen it answers 255, except in the warning band and outside live view. The live-view replay sets the hide byte while the number
shows and clears it with BATTERY % OFF and in the warning band, where the stock icon's mark (1) comes back.

Not checked anywhere: how soon the camera redraws its status line after the mark changes (step 2), and which other screens read
the mark (step 4).
