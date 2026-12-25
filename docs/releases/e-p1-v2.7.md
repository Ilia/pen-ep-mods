<!-- DRAFT until the owner's go-ahead: fill in the camera results marked TODO, pin builds/e-p1-v27.json, then publish. -->

# E-P1 firmware 2.7 (BODY 2.7)

> [!WARNING]
> **Keep the camera language on English while using film looks or FILM NAME** ([#178](https://github.com/Ilia/pen-ep-mods/issues/178)).
>
> - With another camera language, the code that writes the film look name into the photo, and the 2.7 film name in
>   live view, read the wrong memory. In the emulator (Japanese and Chinese), two things crashed the camera: a shot
>   with a film look (ART 1–6, or Picture Mode 7–12), and live view with FILM NAME ON and a film look active.
> - This has not been tried on a real camera in another language. 2.7 was camera-tested on one E-P1 in **English**.
> - Set MENU → Setup → language to **English**. The fix is planned for 2.8.

Build spec: `builds/e-p1-v27.json`, built from the official E-P1 1.4 firmware. It is 2.7 beta 1 with one byte changed, so
the FIRMWARE screen shows BODY 2.7. No firmware file is published: build it yourself (see
[docs/flashing-e-p1.md](../flashing-e-p1.md)).
Result sha256: `e551666f77e17f23034a88f779837bd18e373b76e0fb8c0a132a7afdae701a7b`
Tag: `e-p1-v2.7`.

Camera-tested on one E-P1, in English, 2026-12-10 to 2026-12-25:
- Each feature was tested in the alpha build that added it.
- Beta 1 (the same bytes apart from the version digit) passed on 2026-12-24 for the battery icon at power-on, with a
  short repeat of the vignette check.
- These exact bytes: flashed 2026-12-25, BODY 2.7 shown; TODO the owner's results of
  `docs/releases/e-p1-v2.7-final-test.md`.
- Going back to stock 1.4 and forward to the beta again were both tested on the same E-P1 on 2026-12-24.

Test plans:
- `docs/releases/e-p1-v2.7-final-test.md` (these bytes);
- `docs/releases/e-p1-v2.7-overlays16-test.md` (beta 1);
- `e-p1-v2.7-overlays15-test.md` (vignette);
- `e-p1-v2.7-overlays6-test.md` to `e-p1-v2.7-overlays14-test.md` (overlays, rows, clean view, battery);
- `e-p1-v2.7-fnar-test.md` and `e-p1-v2.7-crop-test.md` (Fn aspect, crop edges);
- `e-p1-v2.7-ar7-test.md` and `e-p1-v2.7-ar7b-test.md` (2:1);
- `e-p1-v2.7-menu-test.md` (MIN SHUTTER).

Screenshots are emulator captures of beta 1 (the same screens: only the version digit differs), not photos of a camera; the emulator has no sensor, so live view is
black. Details: [images/e-p1-v2.7-beta1/](images/e-p1-v2.7-beta1/README.md).

## Changes since beta 1

- **FIRMWARE shows BODY 2.7** (#179). The digit is still worked out by the start-up self-check: 2.7 means it passed,
  2.? that it failed, 2.5 that it did not run. From now on every final release shows its own version; after 2.9 comes
  3.0.
- No other change to the firmware.
- Building: a released build needs only Python (the emulator checks are for development builds; `make.py --check`
  still runs them). A flashing guide: [docs/flashing-e-p1.md](../flashing-e-p1.md).
- Testing: a mutation run over all the 2.7 code, with tests added for what it found; no firmware fault found.
  `make.py` and `release_check.py` refuse a final release that would show another version.

## New

- **Film name on screen** (#17)
  - Custom Menu D > **FILM NAME**: OFF, ON. Default OFF.
  - In live view, the name of the active film look is shown top left, 5 pixels right of the P / A / S / M icon, in
    the camera's small live-view font.
  - The active look is the ART slot (ART 1–6), or in P/A/S/M the film look picked as Picture Mode 7–12. A look loaded
    from the SD card shows its own name.
  - The camera's font has no '&', so ORANGE & TEAL reads ORANGE + TEAL. Small letters in a card name show as
    capitals. Stills only: no name in movie.
  - English camera language only: see the warning above.
- **Battery percentage** (#42)
  - Custom Menu D > **BATTERY %**: OFF, ON (the last row). Default OFF.
  - In live view, the percentage replaces the stock battery icon top right, in the same small font. With BATTERY %
    ON the stock icon is not drawn, from power-on.
  - Shown on battery power only. The camera reads the battery about every 2.5 minutes. The first reading shows at
    once; after that, the middle value of the last three, so a dip while the flash charges does not count. The value
    only goes down while the camera is on.
  - It is an estimate: a straight line from a just-charged pack (100 %) to the camera's own low-battery warning
    (1 %). On the test camera that gave about two hours of live view per charge.
  - **The low-battery warning stays stock:** when the camera's level reaches its warning step, the number gives way
    to the stock blinking icon. The number shows at most 5 % while the warning is up.
  - With BATTERY % ON, playback, the menus and the control panel show no battery icon at the levels where stock
    shows one. Our number is only in live view. Turn BATTERY % OFF to get the stock icon everywhere.

  | BATTERY % OFF (stock icon top right) | BATTERY % ON (no stock icon) |
  |---|---|
  | ![Live view after power-on, rows OFF: the stock battery icon top right](images/e-p1-v2.7-beta1/live-rows-off.png) | ![The same start-up with BATTERY % ON: no stock battery icon](images/e-p1-v2.7-beta1/live-battery-on.png) |

  *Emulator captures of the camera's own screen layers after power-on in English. M mode, no card in the emulated
  slot. The percentage is drawn on a separate layer, shown below.*
- **Focus meter** (#41)
  - Custom Menu A > **FOCUS METER**: OFF, ON (the last row). Default OFF.
  - In MF live view, a bar labelled **REL** near the bottom measures the detail inside the four corner marks in the
    middle of the picture. A fuller bar means more detail, so sharper focus.
  - The bar is relative: it compares the picture with the sharpest it has seen recently, which slowly fades. It is
    not an absolute sharpness value. The marks and the bar disappear in AF.
  - Works together with peaking: peaking leaves out the bar, the name, the battery number and the marks, so they
    stay readable.

  ![The 2.7 overlay layer: LEICA M top left, 96% top right, the focus meter's corner marks and REL bar](images/e-p1-v2.7-beta1/overlay-top-row-meter.png)

  *Emulator capture of the 2.7 overlay layer alone: FILM NAME (LEICA M in ART 1), BATTERY % (96 %) and FOCUS METER
  (MF), all ON. Black is transparent: on the camera, live view and the stock icons show through. The bar is empty
  because the emulator has no picture to measure.*
- **Clean view** (#51)
  - In the camera's picture-only INFO style, the film name, the battery number, the focus meter and its marks, and
    peaking are all hidden. Press INFO again and they come back.
  - Live Control and the Fn picker hide the film name, the battery number and the meter; peaking stays.
- **2:1 panorama** (#57)
  - **2:1** in the Image Aspect menu and Live Control, between 5:4 and 21:9. The order is now 4:3, 16:9, 3:2, 6:6,
    5:4, 2:1, 21:9, XPN.
  - Live view shows a 320 × 160 letterbox. JPEGs are 2:1 at every size: at L 4032×2016, then 3200×1600, 2560×1280,
    1536×768, 1280×640, 1024×512, 640×320.
  - The ORF stays the full 4:3 frame and records the crop in its maker note, as for the other new ratios.
  - Playback names the ratio on the info page.
  - XPAN is now labelled **XPN**, so it fits the Live Control cell. 2:1, 21:9 and XPN have boxed icons like the stock
    ratios.
- **Image Aspect on Fn** (#66)
  - Custom Menu B > Fn FUNCTION > **IMAGE ASPECT**: a new value, with the 4:3 icon, just before OFF.
  - Each press of Fn in live view moves to the next ratio: 4:3 → 16:9 → 3:2 → 6:6 → 5:4 → 2:1 → 21:9 → XPN → 4:3.
    The frame changes at once, and the menu and Live Control show the same value.
  - The other Fn values, PICTURE MODE included, work as in 2.6.
- **MIN SHUTTER moves to Custom Menu E** (#89)
  - The stock SLOW LIMIT row (the slowest shutter speed Auto ISO uses) moves from Custom Menu F to the end of Custom
    Menu E, next to the ISO rows, and is labelled **MIN SHUTTER**.
  - It is the same setting: your value is kept.
  - PEAKING LVL stays right under PEAKING in Custom Menu A.
- **Vignette from a look in ART 2 and ART 5** (#113)
  - A look file (`LOOKS/ART2.LUT`, `LOOKS/ART5.LUT`) with a vignette now applies it in ART 2 and ART 5 too, as in
    ART 1, 3, 4 and 6.
  - A look without a vignette behaves exactly as in 2.6 in these slots.
  - In photos only, never in live view. ART 5 stays black and white.
- **Build and test tooling** (#84, #89, #169)
  - A C build layer for camera features.
  - A build-time menu API for new Custom Menu rows.
  - Emulator checks of every build, which now run the camera's start-up up to live view. `tools/make.py --check`
    runs them on a pinned build.

## Fixed

- **False peaking lines along crop borders** (#163, also in 2.6): with 21:9, XPAN (now XPN) and the other letterbox
  ratios, peaking could draw lines along the edges of the black bars. Peaking now leaves out the crop edges.
  Camera-tested 2026-12-23: no lines along the bars in 21:9 or the other ratios.
- **Found in the 2.7 alpha camera tests and fixed before this beta** (not in any release):
  - **Stock battery icon at power-on:** with BATTERY % ON, the stock icon still showed over the number for about
    30 s after power-on, or covered it (overlays9, 12, 13 and 15). Two more parts of the camera that draw the icon are
    now held back as well. Camera-tested on these bytes 2026-12-24: no icon at any moment.
  - **Rows stuck on OFF:** the first builds' menu rows could not be switched (overlays, overlays2).
  - **Shudder:** the film name and the meter's marks flickered with peaking on (overlays5). Steady from overlays7.
  - **Layout:** the film name touched the M icon, and the number sat below the stock icon's middle row (overlays10).
  - **Stale peaking mark:** after Live Control with peaking on, a column next to the battery number or the name could
    keep a stale peaking mark (found in the emulator, fixed in overlays11).

## Not included

- **Aperture by the lens ring** (#117): moved to 2.8.
- **The fix for other camera languages** (#178): planned for 2.8. See the warning above and Known limits.

## Unchanged from 2.6

- Film look name in EXIF (English camera language only, see the warning), PEAKING, PEAKING LVL and ZEBRA, the aspect
  ratios 5:4, 21:9 and XPAN (now labelled XPN), face detection off in MF, and peaking and zebra settings in ART.
- The stabiliser follows the IS setting; Fn opens the film looks (Fn FUNCTION > PICTURE MODE).
- The six film looks, looks loaded from the SD card, and film looks in the P/A/S/M Picture Mode list.

  ![PICTURE MODE strip with ART 2 selected, named LOCAL PROFILE from the SD card](images/e-p1-v2.7-beta1/picture-mode-card-name.png)

  *Emulator capture (the lab's render of the Picture Mode page): a look loaded from `LOOKS/ART2.LUT` named LOCAL
  PROFILE.*
- Bursts are blocked while a film look is active.
- Peaking in dim light (#10) was checked on the camera with the alpha (2026-12-23). It needed no change.

## Known limits

- **Camera language** ([#178](https://github.com/Ilia/pen-ep-mods/issues/178), fix planned for 2.8):
  - **Crashes in the emulator:** with any language but English, a shot with a film look (ART 1–6, or Picture Mode
    7–12), and live view with FILM NAME ON and a film look active, crashed the emulated camera in Japanese and in
    Chinese. Not tried on a real camera in another language. Keep the language on English.
  - **Wrong menu labels:** the menus work in every language, but the new rows and values show unrelated stock words
    in other languages:
    - PEAKING shows the text for "eyepiece shutter";
    - ZEBRA and PEAKING LVL show "dial P" and "dial M";
    - FOCUS METER, FILM NAME and BATTERY % show "B1", "B2" and "B3";
    - MIN SHUTTER shows a blank mark, or the language's slow-flash-limit text;
    - the peaking colour W shows "dial S";
    - the aspect values XPN, 21:9 and 5:4 (since 2.6) show print sizes ("100mm×150mm", "11"×17"", "8"×10"") and 2:1
      shows "A9" (the icons are right);
    - the Fn PICTURE MODE help shows a white-balance help text.
- **Film look names show in English only.** The menus of other languages show the stock ART names. Names from the SD
  card show in English only.
- **Reused print-size texts:** the new labels use texts of the PictBridge print sizes. With a printer connected in
  English, the print sizes B1, B2, B3, A9 and B0 show as FOCUS METER, FILM NAME, BATTERY %, 2:1 and B.
- **The new rows are kept by ALL RESET and CUSTOM RESET.** FILM NAME, BATTERY % and FOCUS METER are not reset, and
  they are not part of a Myset.
- **Battery %** is an estimate, on battery power only, and in live view only.
- **The focus meter** works in MF only and shows relative detail, not focus distance.
- **Vignette** in photos only (the preview never shows it). A look with a vignette saves more slowly.
- **Bursts** are blocked while a film look is active (ART 1–6 and Picture Mode 7–12), as in 2.6.
- **Not camera-tested in the final build:** TODO from the owner's results of `docs/releases/e-p1-v2.7-final-test.md` (the steps not
  reported, or not run). Until then, the beta 1 list applies.
- **Zebra in ART mode** shows clipping in the finished look, not on the sensor, as in 2.6.
- **Face detection** shares the screen layer with peaking, zebra and the 2.7 overlays. In AF with FACE DETECT on, the
  face boxes take priority.

## Installing / going back to stock

Full guide: [docs/flashing-e-p1.md](../flashing-e-p1.md). A released build needs only Python 3.9+.

```sh
git clone https://github.com/Ilia/pen-ep-mods && cd pen-ep-mods
git checkout e-p1-v2.7
python3 -I tools/fetch.py e-p1
python3 -I tools/make.py builds/e-p1-v27.json
```

The sha256 must be `e551666f77e17f23034a88f779837bd18e373b76e0fb8c0a132a7afdae701a7b`, and the line must end in
`(pinned)`. Copy `build/e-p1-v27/card/DCOLYMP/E0689999.BIN`, alone, into `DCOLYMP` on a card formatted in the
camera. Hold OK at power-on.

- **Going back to stock** ([#6](https://github.com/Ilia/pen-ep-mods/issues/6)): flash the official
  `OLY_E_068_1402_0000_0000.BIN` the same way. Both directions were camera-tested on one E-P1 on 2026-12-24: 2.7 beta
  to stock 1.4, and stock 1.4 to the 2.7 beta.
- **Before flashing other firmware:** set Picture Mode to a stock entry (e.g. Natural), Image Aspect to 4:3, and Fn
  FUNCTION to a stock value (not IMAGE ASPECT or PICTURE MODE); the tested sequence also set IS to OFF. Other firmware
  does not know the film-look entries, the new Fn values or the ratios 2:1, 5:4, 21:9 and XPN, and an unknown ratio can
  freeze live view.
- **Recovery:** if the camera stops responding in normal use, take the battery out and put it back. **Never during a
  flash** (while the card lamp is on after holding OK at power-on): wait for the lamp to blink.
