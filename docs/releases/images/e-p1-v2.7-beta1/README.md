# Screenshots: E-P1 firmware 2.7 beta (`e-p1-v2.7-beta1`)

These are emulator captures, not photos of a camera. They come from the build's own bytes:
- build spec `builds/e-p1-v27-overlays16.json` (the beta's bytes);
- sha256 `077f4fb76c294f6d5c7253949c814b5660d8842c16b425cb24a26d150c5da157`;
- camera language English.

Nothing is retouched or composited. Each picture is scaled 3× by nearest neighbour to 960 × 720; the camera's screen is 320 × 240.
The emulator has no sensor, so no picture shows a live image.

Made with:

```sh
heavy.sh node "research_notes/E-P1 release shots/shots.mjs" <out dir>
```

That needs `build/e-p1-v27-overlays16/` (`python3 -I tools/make.py builds/e-p1-v27-overlays16.json`), `build/e-p1-v26/` and
the E-P1 lab in `build/ep1-lab/`. Per-picture data (start-up instruction counts, palettes, pixel hashes):
`research_notes/E-P1 release shots/shots.json`.

| File | What it shows | How |
|---|---|---|
| `live-rows-off.png` | Live view after power-on with every 2.7 row OFF, as on stock and 2.6. The stock battery icon is top right. M mode, ISO 200, no card in the emulated slot ("NO CARD"). | Emulator capture of the camera's OSD planes after a full start-up in English. |
| `live-battery-on.png` | The same start-up with **BATTERY %** ON: the stock battery icon is gone from power-on. The percentage itself is on the overlay plane, which this capture does not include: see the next picture. | Same, with the BATTERY % row read as ON (the emulated camera has no saved settings). |
| `overlay-top-row-meter.png` | The 2.7 overlay plane on its own: **FILM NAME** (LEICA M, the look in ART 1) right of where the mode icon sits, **BATTERY %** (96%) where the stock icon was, and **FOCUS METER** (MF) with its corner marks and the REL bar. The bar is empty because there is no image to measure. Black is the plane's transparent colour: on the camera, live view and the stock icons show through. | Emulator capture of the plane the build's live-view code draws (0xAEE20000), in the memory of the start-up above, with the camera's palette. The settings (ART 1, MF, the three rows ON) are given by the harness. The battery comes from three readings fed through the build's own battery capture. |
| `picture-mode-card-name.png` | The PICTURE MODE strip with a look loaded from the SD card (`LOOKS/ART2.LUT`, named LOCAL PROFILE) shown under ART 2. | The lab's own render of the Picture Mode page, at 960 × 720 as the lab draws it, after Fn and Right. |

## Not captured, and why

- **One live-view screen with the top row and the stock icons together:** the lab captures the camera's OSD planes and the
  build's overlay plane separately. Putting them together would be a composite. Live view itself has no image.
- **Clean view** (#51: the picture-only INFO style, Live Control with the widgets hidden): the emulated start-up cannot change
  the INFO style or open Live Control. The plane alone would be empty by design.
- **The 2:1 panorama frame** (#57) and 21:9 / XPAN: the frame bars are drawn for the IMAGE ASPECT setting. The emulated camera
  starts with fresh settings (4:3), and the lab cannot open the menu to change it.
- **IMAGE ASPECT on Fn** (#66), **Custom Menu pages** A, D and E, **the Fn FUNCTION list:** the lab cannot open MENU. Its only menu
  page is the Picture Mode strip.
- **Peaking along crop borders** (#163), **low-light peaking** (#10): peaking needs a live image. The emulator has none, and
  writing a test image straight into the live-view buffer would not be the camera's own path.
