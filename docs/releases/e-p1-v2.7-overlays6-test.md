# E-P1 2.7 overlays6: camera test (not a release)

Card file: `build/e-p1-v27-overlays6/card/DCOLYMP/E0689999.BIN` · BODY 2.6

SHA-256 `b335918a06469e50fa9bc121c27e6c4846393da6fcec93ec944d129b86f1bd70`

**Camera result, 2026-12-23, on `e-p1-v27-overlays5`:** owner: ok. Both rows switch and are saved, name and meter in the camera's font,
corner marks shown in MF and gone in AF. Moving the camera shudders a little; accepted. Not reported: ALL RESET (6), crop edges (11),
Fn aspect (12), dim-light photos (14), and steps 13, 15 to 17.

**This file, `overlays6`, is `overlays5` with the film name 2 pixels to the right**, so its left edge is MF's (x 14, measured on the owner's
photo). It needs no flash of its own: look at the alignment the next time a 2.7 build is flashed.

**`overlays5` replaced `e-p1-v27-overlays4`** (never flashed): the same, plus four corner marks round the area the focus meter measures.

**It also replaces `e-p1-v27-overlays3`**, whose rows worked on your camera (2026-12-23). What changed: the film name and the
meter's REL are now drawn in the camera's own live-view font, with its dark outline, read from the camera itself; the name's left
edge sits under MF. The camera's live-view fonts have no '&', so ORANGE & TEAL reads ORANGE + TEAL. Earlier files, all superseded:
`overlays` and `overlays2` (rows stuck on OFF), `overlays3` (blocky 5 x 7 font).

It also replaces `e-p1-v27-widgets2`. It is the same film name (#17) and focus meter (#41), now switched by two new menu rows (#50),
with the crop-edge fix (#163), aspect ratio on Fn (#66) and the dim-light photos for low-light peaking (#10). If a menu misbehaves,
flash `e-p1-v27-widgets2`: the same overlays without the new rows.

**Both overlays start OFF.** Turn them on first (step 2).

Two known rows move, as in the menu test you passed on 2026-12-10: PEAKING LVL is now in Custom Menu F, and SLOW LIMIT is in Custom
Menu E as MIN SHUTTER.

## Before flashing

Image Aspect 4:3, Picture Mode Natural, IS off, Fn on a stock function, face detection off, nothing valuable on the card, full
battery, menu language English, recovery card ready (`build/stock-recovery/card/DCOLYMP/E0689999.BIN`). Flash as usual (README, "Flashing").

## The test

| # | Do this | Pass if |
|---|---|---|
| 1 | MENU > Setup > FIRMWARE | BODY **2.6**, start-up as before. 2.? or 2.5 = stop and tell me |
| 2 | **New rows.** Last row of Custom Menu A: FOCUS METER. Last row of Custom Menu F: FILM NAME. Open each, press down to ON, OK | Both read OFF at first. In the pop-up, down moves to ON and up back to OFF; OK selects, the row then reads ON |
| 3 | Scroll down and up through all the Custom Menus, A to I | Every row readable, nothing missing or drawn twice, no freeze. Photo of A and of F |
| 4 | **Each on its own.** MF live view, a film look on: both ON, only FOCUS METER, only FILM NAME, both OFF | Exactly the ones that are ON show |
| 5 | **Saved.** Both ON, power off and on. Then battery out for 10 s and in again | Still ON both times |
| 6 | ALL RESET, then look at both rows | Still ON (they are outside the camera's resets), the camera otherwise reset. Set your settings again |
| 6a | **Font and place.** ART 3, MF, both rows ON: photo of the screen | The name in the same letters as MF and the shutter speed, white with a dark outline; its left edge exactly under MF's. Send the photo either way |
| 6b | **Corner marks.** Same screen, then put a detailed subject inside the marks, then only outside them with something plain inside | Four white corners in the middle, clear of the name. The bar fills for detail inside and stays short for detail outside. Gone in AF and with FOCUS METER OFF. Say if the area feels too big |
| 7 | **Film name.** AF, ART 1 to ART 6, then P with each look, then Natural | The look's name at the lower left, as in the menu, no leftover letters. No name with Natural |
| 8 | Photo of the screen in ART with ORANGE & TEAL, then press INFO through all its displays | The name covers nothing the camera draws. Send the photo if it does |
| 9 | **Focus meter.** MF, peaking OFF, a printed page. Turn the ring slowly through focus and back, 5 times. Then a plain wall, out of focus | "REL" and a bar at the bottom centre, longest at the sharp point each time, steady when held still. Short on the wall. Gone in AF |
| 10 | **Speed.** MF, peaking yellow, film look and both overlays ON, move the camera | Live view about as smooth as 2.6. Note any stutter: this is the build's main risk (about 877k instructions per redraw with peaking and both overlays, against 617k for the crop build you passed) |
| 11 | **Crop edges.** MF, XPN, a plain wall well out of focus: photo with peaking OFF, then yellow / NORMAL. Then 21:9 | No bright lines along the black bars. A page held near the bars still shows peaking |
| 12 | **Aspect on Fn.** Custom Menu B > Fn FUNCTION: choose IMAGE ASPECT (just before OFF). Press Fn repeatedly from 4:3 | 12 entries, readable. 16:9, 3:2, 6:6, 5:4, 2:1, 21:9, XPN, 4:3, one step per press |
| 13 | Set Fn to PICTURE MODE | Opens the look picker as before; no name or bar drawn over it |
| 14 | **Dim light.** Dim room, plain wall, MF, peaking red. PEAKING LVL (Custom Menu F) LOW, NORMAL, HIGH: a photo of the screen for each. Same three on a printed page in focus | Nothing to pass: the photos decide whether low-light peaking needs a change |
| 15 | MENU, playback, OK (Live Control), magnify, movie button, face detection on, sleep and wake | Nothing of ours over them, nothing left behind, no freeze |
| 16 | JPEG + RAW at 4:3 and XPN with the name and bar showing | Neither appears in the photos. The RAW is full frame |
| 17 | Hold OK at power-on with the card in | The updater starts |

Steps 2 to 12 are the important ones. More detail: [crop test](e-p1-v2.7-crop-test.md), [Fn aspect test](e-p1-v2.7-fnar-test.md).

**Before flashing anything else:** Fn back to a stock function, Image Aspect 4:3, Picture Mode Natural, IS off. The two rows need
nothing: other firmware ignores them.

## If it freezes

Note the step and the last button, pull the battery. If it does not start: stock file alone in `DCOLYMP` on a formatted card, full
battery, hold **OK** at power-on.

## Checked on the computer, not on a camera

The exact card file ran 10 of 10 host checks. The camera's own menu code gave the same answers for both new rows as for the stock
BULB FOCUSING row: open, select, wrap, save, read back, with the menu's start-up lookup built while the late-loaded memory is still empty, and through the camera's own pop-up code
(open, down, OK, up, OK) from both saved values. Stock items read and write their working copies exactly as before. The name
and REL on the simulated plane equal, pixel for pixel, the camera's own glyphs decoded separately from the firmware. Detail only inside the corner marks fills the bar,
detail only outside leaves it empty, and no mark is left in AF. The overlays followed the saved values in every on / off combination.
How the menu pages look on the LCD, and whether the values survive power-off, only the camera can show.

A known side effect: the English names of two direct-print paper sizes (B1 and B2, PictBridge) now read FOCUS METER and FILM NAME.
