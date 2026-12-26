# E-P1 2.7 alpha 5 (overlays13): camera test (not a release)

Card file: `build/e-p1-v27-overlays13/card/DCOLYMP/E0689999.BIN` · BODY 2.6

SHA-256 `caad61c037d2193c85e0cb8c8e4710b14cdb7fe4846e45284ef0afdbac078fde`

**Camera result, 2026-12-23** (owner): the stock battery icon still shows at power-on, over the number. The hook only acted in live view;
the GUI builds its status line at power-on before live view sets its flag (I: the emulated start-up stops before the first mark).
`overlays14` drops the live-view condition. Superseded.

`overlays12` (camera 2026-12-23: for the first 30 s after power-on the stock icon showed over our number) with the icon hidden from the
first moment: the hook now answers "no icon" whenever **BATTERY % is ON**, in live view, outside the warning band, whether or not our
number is drawn yet. The camera asks for its icon once at power-on and then not for about 30 s, so the answer has to be right the first
time. Until our first reading (on the owner's camera it comes at once) the corner is empty.

`overlays11` with the **battery percentage in place of the stock battery icon** (owner, 2026-12-23: the number beside the icon looked
odd):

- While BATTERY % is ON in live view, the camera's own battery icon is not drawn: a 7-byte hook at the start of the camera's battery-mark
  function (0x6F37CFD2) answers "no icon" (255, what stock answers on mains power and for a full pack after its power-on display).
- The number moves into the icon's place, x 280..315, level with where the icon was.
- **The low-battery warning stays stock.** When the camera's level drops to its warning step (the blinking icon), the hook steps
  aside and our number disappears: the stock blinking icon is the warning, as it is without this firmware.
- Only in live view, and only with BATTERY % ON: with it OFF the stock icon behaves exactly as stock.

| # | Do this | Pass if |
|---|---|---|
| 1 | MENU > Setup > FIRMWARE | BODY **2.6** |
| 2 | BATTERY % ON, power off and on, live view. Watch the top right for the first minute | No stock icon at any time; the number appears (at once or after a moment) in its place. Say if both ever show, or neither for long |
| 3 | BATTERY % OFF | The number goes; the stock icon behaves as stock again (it shows at power-on) |
| 4 | INFO round the cycle; Live Control (OK); MENU and back; playback and back | Nothing missing or doubled at the top right in any of them |
| 5 | FILM NAME and FOCUS METER ON, MF, PEAKING on | Name and number clean; no stray dots after Live Control |
| 6 | If you can: run the battery down until the stock icon blinks | The number disappears and the stock blinking icon shows; it does not come back above the warning |
| 7 | Hold OK at power-on with the card in | The updater starts |

**Before flashing anything else:** Fn on a stock function, Image Aspect 4:3, Picture Mode Natural, IS off. If it freezes: pull
the battery; recovery as in `e-p1-v2.7-overlays6-test.md`.

## Checked on the computer, not on a camera

7 of 7 host checks on the exact card file (`node emulator/check_e068.mjs --build e-p1-v27-overlays13 --menu-only`). New since
`overlays12`, which fails it: with BATTERY % ON the mark is 255 before our first reading. The
image's own mark function, called as the GUI calls it, in 240 combinations (BATTERY % row through the stock info getter, live view, level
100 / 75 / 50 / 1 / 0, class, the power-on display flag): with the row OFF it answers exactly as the stock code reads (as
disassembled); with it ON, 255, except in the warning band and outside live view.

Not checked anywhere: how soon the camera redraws its status line after the mark changes (step 2), and which other screens read
the mark (step 4).
