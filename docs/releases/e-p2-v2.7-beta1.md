# E-P2 firmware 2.7 beta 1 (BODY 2.7)

> [!WARNING]
> **Experimental. It can brick your camera.** The first candidate and beta 1 were tested on one E-P2, whose stabiliser is broken.
>
> - **Not tested with a working stabiliser.** The test camera was only used with Image Stabilizer OFF. If yours works,
>   I.S. 1/2/3 should behave as in stock firmware, but nobody has checked that on a camera.
> - **Going back to stock has not been tried on an E-P2.** It worked on an E-P1, with the same steps.
> - **Keep the camera language on English** ([#178](https://github.com/Ilia/pen-ep-mods/issues/178)). In other languages,
>   a photo with a film look, or live view with FILM NAME ON and a look active, can crash the camera. This was seen in the
>   emulator in Japanese, not on a real camera. The fix is planned for 2.8.

This beta brings the E-P1 2.7 shooting aids and film looks to the E-P2. The last E-P2 release, 1.4, only turned the stabiliser off.

Build spec: `builds/e-p2-v27-beta1.json`, built from the official E-P2 1.3 firmware. No firmware file is published: build
it yourself with Python (see [docs/flashing-e-p2.md](../flashing-e-p2.md)).

- Result SHA-256: `fcd77e99284e0c104fa0afaa04e72f102f27771c28c8dac0c31c56ea89558212`
- Tag: `e-p2-v2.7-beta1` (pre-release). MENU → Setup → FIRMWARE shows **BODY 2.7**.

Camera-tested on one E-P2, in English:
- On 2026-12-26 the owner confirmed the overlays, clean view, Fn, IS OFF, film looks in ART and P, one shot per press with a look
  and face detection off in MF on the first candidate. We checked the JPEG crops, film names and vignettes on the computer.
- On beta 1 the owner confirmed that the stray squares were gone when changing to the new aspect ratios.
  ART photos with vignettes saved and played back correctly, but the LCD went black with no progress indicator during processing.

The beta passed 173 live-view checks and 23 vignette checks in the emulator. The revised BATTERY % menu and
scrolling Picture Mode strip passed there and still need confirmation on camera. [Camera test sheet](e-p2-v2.7-candidate-test.md).

## New

**Film looks**
- **Six film looks** in ART 1–6: LEICA M, PRO-MIST, ORANGE & TEAL, EVERYTHING, TRI-X 400, CINE 800. ART 7 stays stock.
- **Your own looks from the SD card:** `LOOKS/ART1.LUT` to `ART6.LUT`, read at start-up, no reflashing
  ([format](../look-files.md)). Every slot can have a vignette.
- **The looks in P/A/S/M** too, in the Picture Mode list.
- **Fn opens the looks:** Custom Menu B > Fn FUNCTION > PICTURE MODE.
- **The look's name in EXIF** (ImageDescription).
- Bursts are blocked while a film look is active: one photo per press.

**Focus and exposure aids**
- **Focus peaking** in MF: Custom Menu A > PEAKING, OFF / R / Ye / W.
- **PEAKING LVL:** LOW, NORMAL, HIGH.
- **Zebra:** Custom Menu A > ZEBRA, OFF / LOW / NORMAL / HIGH. Magenta marks on bright areas, in AF and MF.
- **Focus meter** in MF: Custom Menu A > FOCUS METER. A bar that grows as the centre gets sharper.
- **Face detection is off in MF,** so it does not take the screen from peaking and zebra.

**Live view**
- **Film name on screen:** Custom Menu D > FILM NAME.
- **Battery percentage** in place of the battery icon: Custom Menu D > BATTERY %. An estimate.
- **Clean view:** the picture-only INFO style hides all of these. Live Control hides the name, the meter and the percentage.

**Aspect ratios**
- **5:4, 2:1, 21:9 and XPN** (XPan, 65:24), with their own live-view frame and a cropped JPEG. At L: 3776×3024, 4032×2016,
  4032×1728, 4032×1488. The ORF should stay full 4:3; this still needs a camera check.
- **Image Aspect on Fn:** Custom Menu B > Fn FUNCTION > IMAGE ASPECT. Each press moves to the next ratio.

**Other**
- **The stabiliser follows the IS setting:** with IS OFF it is not started, so a broken unit does not blink.
- **MIN SHUTTER** (stock SLOW LIMIT) moves to Custom Menu E, next to the ISO rows.
- **FIRMWARE shows BODY 2.7** when the start-up self-check passed, 2.? when it failed.

FILM NAME, BATTERY %, FOCUS METER, PEAKING and ZEBRA default to OFF. An update can retain earlier choices.

## Fixed

Changes since the first camera test:
- Live Control uses the correct frame for Image Aspect to remove the **four stray boxes** across live view.
- The Picture Mode strip now uses the frame and arrows for a scrolling list.
- BATTERY % has just OFF and ON. A saved RAW diagnostic setting reads as OFF.

## Known limits

- **Stabiliser, going back to stock, camera language:** see the warning at the top. In other languages, the new menu rows
  also show unrelated stock words.
- **Battery %** is an estimate. The endpoints are inferred, not measured on an E-P2.
- **While saving an ART photo with a vignette, the LCD may go black** instead of showing a progress bar.
  This happened on beta 1. The photos saved and played back correctly. Wait for the camera to finish writing.
- **Look files:** ART 5 is always black and white. A vignette shows in photos only, never in live view, and such a photo
  takes longer to save. A missing or invalid file keeps the slot's built-in look. Names show in the English menus only.
- **Zebra in ART mode** shows clipping in the finished look, not on the sensor.
- **Not yet confirmed on camera:** ORF metadata and framing, in-camera RAW editing, repeated vignette saves,
  low-battery behaviour, EVF and HDMI output, and all shooting modes with the new settings.

## Installing

Full guide: [docs/flashing-e-p2.md](../flashing-e-p2.md).

```sh
git clone https://github.com/Ilia/pen-ep-mods && cd pen-ep-mods
git checkout e-p2-v2.7-beta1
python3 -I tools/fetch.py e-p2
python3 -I tools/make.py builds/e-p2-v27-beta1.json
```

The sha256 must match the one above, and the line must end in `(pinned)`.

**Before flashing other firmware later:** Image Stabilizer OFF, Picture Mode Natural, Image Aspect 4:3, Fn FUNCTION on a
stock value.
