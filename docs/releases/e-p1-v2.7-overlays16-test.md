# E-P1 2.7 alpha (overlays16): camera test (not a release)

Card file: `build/e-p1-v27-overlays16/card/DCOLYMP/E0689999.BIN` · BODY 2.6

SHA-256 `077f4fb76c294f6d5c7253949c814b5660d8842c16b425cb24a26d150c5da157`

**Camera result, 2026-12-24: pass** (owner: "it works"): with BATTERY % ON the stock battery icon no longer shows at power-on; the
percentage stands in its place. Not reported one by one: turning the row ON with the icon showing, the other screens, the warning band
(the blinking icon at level 1, seen when the battery is next low).

`overlays15` plus **#42: with BATTERY % ON the stock battery icon is not drawn at power-on either.** overlays15 only told the status
line "no icon"; the icon is drawn by two other pieces of the camera that never ask (the battery element of each screen layout, and the
icon of the second display plane). Both now draw nothing while BATTERY % is ON, outside the warning band. Everything else is the same
bytes as overlays15 (the #113 vignette code is identical).

**The vignette part already passed on the camera (overlays15, 2026-12-24: ART 2 corner / centre 0.145, ART 5 0.130, ART 6 reference
0.132, files all good).** Steps V1-V3 below are a short repeat to show nothing moved; the full vignette table of overlays15 need not be
redone.

## Battery icon (new)

| # | Do this | Pass if |
|---|---|---|
| 1 | MENU > Setup > FIRMWARE | BODY **2.6** |
| 2 | **BATTERY % ON**, power off, power on, live view; watch the top right from the first frame for a minute | **No stock battery icon at any moment, not even the outline**; our number in its place |
| 3 | BATTERY % OFF, power off and on | The stock icon at power-on as stock (gone after about 30 s on a full pack) |
| 4 | BATTERY % OFF, power on, wait for live view with the icon showing; MENU, BATTERY % ON, back to live view | No icon left behind top right |
| 5 | BATTERY % ON: INFO round the cycle, Live Control, MENU, playback (with the INFO display that shows the battery) | No stock battery icon, nothing else missing (shooting info, frame count, card icon as before) |
| 6 | FILM NAME and FOCUS METER ON, MF, PEAKING on | Name and number clean, no stray dots after Live Control |
| 7 | If you can: run the battery down until the stock icon blinks | The number gives way and the blinking icon shows (BATTERY % ON and OFF) |
| 8 | Hold OK at power-on with the card in | The updater starts |

## Vignette (repeat of overlays15, short)

Looks from `research_notes/E-P1 art vignette/looks/` as in `e-p1-v2.7-overlays15-test.md` (copy your own `LOOKS/` off first, put them back after).

| # | Do this | Pass if |
|---|---|---|
| V1 | `vig/` set: one shot each in ART 6, ART 2, ART 5 | ART 2 and ART 5 show ART 6's dark corners; glow and grain as before |
| V2 | `none/` set: one shot each in ART 2 and ART 5 | No dark corners beyond the lens's own |
| V3 | On the computer | `photo_check.py`: 0 errors; `vig_measure.py`: ART 2 / ART 5 with `vig/` within 0.05 of ART 6 |

Commands for V3: as in `e-p1-v2.7-overlays15-test.md`, step 10.

**Before flashing anything else:** your own looks back in `LOOKS/`, Fn on a stock function, Image Aspect 4:3, Picture Mode Natural, IS off.
If it freezes: pull the battery; recovery as in `e-p1-v2.7-overlays6-test.md`.

## Checked on the computer, not on a camera

12 of 12 host checks on the exact card file (`python3 -I tools/make.py builds/e-p1-v27-overlays16.json`). New: the emulated power-on
with BATTERY % ON draws nothing in the icon's corner (stock 17 jobs there, BATTERY % OFF 16), and every other draw command is the same
as with the row OFF; the camera's own battery element and icon-bits code, in 240 combinations of row, level, battery class and flags on
each of the five screen layouts: stock draws exactly as the disassembly says; this build draws nothing with the row ON outside the warning
band and exactly stock otherwise. The #113 check now compares against this build with overlays14's bytes at the three #113 sites (so only
#113 differs) and requires the #113 bytes to be overlays15's: same results as overlays15. Not modelled: the camera after the emulated
start-up stops at live polling (about the first 30 s), the menu round trip of step 4, other screens (step 5). Details:
`docs/specs/issue-42-battery-percentage.md`, "As built: the stock icon itself".
