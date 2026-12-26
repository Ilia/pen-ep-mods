# E-P1 2.7 alpha 6 (overlays14): camera test (not a release)

Card file: `build/e-p1-v27-overlays14/card/DCOLYMP/E0689999.BIN` · BODY 2.6

SHA-256 `f46cb6905cc728e86d21c67668fb7345570eca0afe70fb5ec4d4f033ca02d220`

`overlays13` (camera 2026-12-23: the stock battery icon still showed at power-on, over the number) with the live-view condition gone
from the hook: with **BATTERY % ON** the camera is told "no battery icon" in every screen, from the first moment after power-on,
outside the warning band. The camera builds its status line at power-on before live view has set its flag, which is why
`overlays13` still showed the icon.

What this means:
- Live view: the number in the icon's place, never the icon (until the warning).
- Playback, menus, the control panel: with BATTERY % ON, no battery icon at the levels where stock shows one (75 and 50); our number
  is only in live view. Turn BATTERY % OFF for the stock icon everywhere.
- **The low-battery warning stays stock** everywhere: at the blinking step the icon shows and our number gives way.

| # | Do this | Pass if |
|---|---|---|
| 1 | MENU > Setup > FIRMWARE | BODY **2.6** |
| 2 | BATTERY % ON, power off and on, live view; watch the top right for the first minute | No stock icon at any time, from the first frame; the number in its place |
| 3 | BATTERY % OFF, power off and on | The stock icon at power-on as stock, gone after about 30 s on a full pack |
| 4 | BATTERY % ON: INFO round the cycle, Live Control, MENU, playback | Nothing doubled at the top right anywhere |
| 5 | FILM NAME and FOCUS METER ON, MF, PEAKING on | Name and number clean, no stray dots after Live Control |
| 6 | If you can: run the battery down until the stock icon blinks | The number gives way and the blinking icon shows |
| 7 | Hold OK at power-on with the card in | The updater starts |

**Before flashing anything else:** Fn on a stock function, Image Aspect 4:3, Picture Mode Natural, IS off. If it freezes: pull
the battery; recovery as in `e-p1-v2.7-overlays6-test.md`.

## Checked on the computer, not on a camera

7 of 7 host checks on the exact card file (`node emulator/check_e068.mjs --build e-p1-v27-overlays14 --menu-only`). The image's mark
function in 240 combinations: with BATTERY % ON and the level not 1 it answers 255 whatever the live-view flag (`overlays13` fails
it: row ON, live view 0, level 100, power-on display flag 1, the power-on case); otherwise exactly the stock logic. The emulated
start-up now records every store of the mark: none happens before it stops at live polling, so the power-on order is inferred
from the camera, not observed.
