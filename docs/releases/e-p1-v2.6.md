# E-P1 firmware 2.6 (BODY 2.6)

> [!WARNING]
> **Keep the camera language on English while using 2.6 film looks** (found 2026-12-24,
> [#178](https://github.com/Ilia/pen-ep-mods/issues/178)).
>
> - **Tested on a real camera:** 2.6 was camera-tested on one E-P1 with the camera language set to **English**, where
>   the film look name in EXIF works.
> - **Found in the emulator:** with any other camera language, the code that writes the film look name into the photo
>   reads the wrong memory. In the emulator, a shot with a film look (ART 1–6, or Picture Mode 7–12) crashes the camera
>   in Japanese and in Chinese. This has not yet been tried on a real camera in another language.
> - **What to do:** set MENU → Setup → language to **English**. Or go back to stock 1.4 (going back and forward again
>   was tested on a real E-P1 on 2026-12-24; same steps as flashing, with the official file), or use 2.5, which does not
>   have this code. Release 2.7 fixes it: the film look name is then only written while the camera language is English.

Build spec: `builds/e-p1-v26.json`, built from the official E-P1 1.4 firmware. No firmware file is published: build
it yourself (see the README).
Result sha256: `772f95cddabbc1875fbc87313cdcab21aec2bb925c0035cdca3d0bbe8a7e1f1d`

Camera-tested on one E-P1, 2026-12-08. The film-name, aspect-ratio and screen-aid builds were each tested alone. The
release build was tested for face detection in MF, the ART menu, and peaking and zebra in ART. Test plan:
`docs/releases/e-p1-v2.6-rc4-camera-test.md`.

## New

- **Film look name in EXIF** (#16)
  - Photos taken with a film look (ART 1–6, including looks loaded from the SD card, and Picture Mode 7–12) carry the
    look's menu name in EXIF ImageDescription, in the JPEG and the ORF.
  - Other photos keep the stock `OLYMPUS DIGITAL CAMERA`.
- **Peaking level** (#40)
  - Custom Menu A > **PEAKING LVL**: LOW, NORMAL, HIGH. LOW marks only the sharpest edges, HIGH marks more.
    NORMAL is the 2.5 peaking.
  - PEAKING LVL is stored per mode group: ART keeps its own value, separate from P/A/S/M.
- **Zebra** (#43)
  - Custom Menu A > **ZEBRA**: OFF, LOW, NORMAL, HIGH. Magenta marks on bright areas of live view, in AF and MF.
    LOW marks only near-white areas (luma 250 and up), NORMAL from 235, HIGH from 220.
  - Works together with peaking. A pixel that is both an edge and bright shows magenta.
- **New aspect ratios** (#54–#63)
  - **5:4**, **21:9** and **XPAN** (65:24) in the Image Aspect menu and Live Control, after the stock 4:3, 16:9, 3:2
    and 6:6.
  - Live view shows each ratio's own frame (letterbox or pillars). AF and face frames stay inside the picture.
  - JPEGs are cropped: at L, 5:4 is 3776×3024, 21:9 is 4032×1728, XPAN is 4032×1488. The ORF stays full 4:3 and records
    the ratio and crop frame in its maker note, so RAW converters can apply it.
  - Playback shows the crop and names the ratio on the info page.
- **Face detection is off in MF** (#122)
  - With the focus mode on **MF**, FACE DETECT shows OFF and is greyed out in the menu, Live Control and the info
    display, and cannot be turned on. Face detection no longer takes over the screen, so peaking and zebra show
    without interruption.
  - In **S-AF, C-AF and S-AF+MF**, FACE DETECT works as stock and keeps the value you last set. Time spent in MF
    never changes it.
- **Peaking and zebra settings in ART mode** (#123)
  - With the mode dial on ART, the Custom Menu now has PEAKING, PEAKING LVL and ZEBRA. BULB FOCUSING and BRACKETING
    also appear there, greyed out.

## Unchanged from 2.5

- The stabiliser follows the IS setting.
- The Fn button opens the film looks (Fn FUNCTION > PICTURE MODE).
- The six film looks, looks loaded from the SD card, and film looks in the P/A/S/M Picture Mode list.
- Bursts are blocked while a film look is active.

## Notes

- **Zebra in ART mode shows clipping in the finished look, not on the sensor.** In ART, live view already has the
  look applied, and zebra marks the bright parts of that image (HIGH marks from luma 220). A look whose tone curve
  stops below that white point never reaches the zebra level, however overexposed the scene is. Looks loaded from the
  SD card (`LOOKS/ART*.LUT`) often end their curve lower: with such files, ART 1 and 6 mark as usual, ART 2, 3 and 4
  mark only a little, and a Tri-X style look in ART 5 marks nothing. The built-in looks reach near white. To judge
  sensor clipping, check exposure in P/A/S/M with the same settings. Sensor-based zebra in ART is planned for 2.7.
- **Face detection draws on the same screen layer as peaking and zebra.** In AF with FACE DETECT on, the face boxes
  take priority and peaking or zebra may only flash up on a half-press. Turn FACE DETECT off in AF if you need them.
- The XPAN label is English only. Other languages show "100mm×150mm" for that entry.
- **Before flashing other firmware:** set Image Aspect to 4:3, Picture Mode to Natural, IS to OFF and Fn FUNCTION to a
  stock value. A ratio that the other firmware does not know (5:4, 21:9, XPAN) can freeze live view.
- **Recovery:** if the camera ever stops responding, take the battery out. Holding OK at power-on starts the updater.
