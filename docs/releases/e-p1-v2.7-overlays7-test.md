# E-P1 2.7 overlays7: camera test (not a release)

Card file: `build/e-p1-v27-overlays7/card/DCOLYMP/E0689999.BIN` · BODY 2.6

SHA-256 `dae74bd1cfb485c2b1e72c4be5de21ee3ec2fc390935dc43e18d6d110be9130f`

**Camera result, 2026-12-23: steps 2 to 6 pass** (owner). Step 7 (hold OK at power-on) was not reported.

Follows the camera results of 2026-12-23 on `overlays5` (`e-p1-v2.7-overlays6-test.md`). Only what changed needs testing:

| # | Do this | Pass if |
|---|---|---|
| 1 | MENU > Setup > FIRMWARE | BODY **2.6** |
| 2 | **No shudder.** MF, a film look, FOCUS METER and FILM NAME ON, PEAKING yellow; hold still, then move the camera | Name, corner marks and bar stand still, no flicker. Peaking still shows round them |
| 3 | Same screen: switch FOCUS METER off, look, and on again; change the film look | Nothing of the old overlay left behind; peaking fills the freed area; the new name replaces the old one |
| 4 | **21:9 borders.** PEAKING red, plain wall out of focus, 21:9; then XPN, 2:1, 16:9, 3:2 | No lines along the bars. If any is left: photo of the screen |
| 5 | **PEAKING LVL.** Custom Menu A, then Custom Menu F | PEAKING LVL right under PEAKING in A; F ends with FILM NAME. Scrolling through all menus works |
| 6 | The film name under MF | Left edges line up |
| 7 | Hold OK at power-on with the card in | The updater starts |

**Before flashing anything else:** Fn on a stock function, Image Aspect 4:3, Picture Mode Natural, IS off. If it freezes: pull the battery;
recovery as in `e-p1-v2.7-overlays6-test.md`.

## Checked on the computer, not on a camera

10 of 10 host checks on the exact card file. New: the live-view hook is stopped every 300 instructions, and no pixel of the name, marks or
bar may change during a pass (the build before fails: a corner pixel turns to the peaking colour and back). A flat picture whose real edge
lies up to 2 rows beside the crop table's gives no line on any ratio (`overlays5` fails, on 21:9 with one row). Not known: where the real
21:9 edge lies on the camera (137.1 rows in a 138-row window is the likely cause; no photo of the lines).
