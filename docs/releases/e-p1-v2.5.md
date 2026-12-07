# E-P1 firmware 2.5 (BODY 2.5)

Build spec: `builds/e-p1-v25.json`, built from the official E-P1 1.4 firmware. No firmware file is published: build
it yourself (see the README).
Result sha256: `840790c416a77de986c06245274c78ac931b5ea788b163f30a4687fc28951b0a`

Camera-tested on one E-P1, 2026-12-07.

## New

- **The stabiliser follows the IS setting** (#3)
  - **IS OFF:** the stabiliser is not started at power-on, so a broken unit does not blink, and start-up is faster.
  - **Switching IS to OFF in the menu** stops a blinking IS icon at once, without a restart.
  - **I.S. 1/2/3:** stock behaviour. If the camera was started with IS OFF, the icon blinks until the next restart,
    because the stabiliser is not running.
  - Only the display is changed. A broken unit is never driven: shooting still sees the stabiliser error, as in stock
    firmware.
- **Fn opens the film looks** (#18)
  - Set Custom Menu B > Fn FUNCTION > **PICTURE MODE**. This is the new last value, shown with the ART 1 icon and a
    help text.
  - In P, A, S and M live view, pressing Fn opens a **one-row menu** with the picture modes and the six film looks.
    Use ◀ ▶ to choose, and leave with OK, a half-press, MENU or by waiting.
  - **Live Control (OK) stays stock.**
  - Fn does nothing in iAUTO, ART, SCN and movie, or while a menu or Live Control is open.
- **Release tooling** (#7, #11)
  - `tools/photo_check.py` checks photos from the card, including truncated RAW files.
  - `tools/release_check.py` rebuilds every pinned build and checks its hash.
  - `docs/camera-checklist.md` is the camera test list.

## Unchanged from 2.4

- Focus peaking and the PEAKING row.
- The six film looks, and looks loaded from the SD card (`LOOKS/ART1.LUT`…`ART6.LUT`).
- Film looks in the P/A/S/M Picture Mode list.
- Bursts are blocked while a film look is active.

## Notes

- The Fn PICTURE MODE help text is English only. Other languages show their own text for that value.
- **Before flashing other firmware:** set IS to OFF and Fn FUNCTION to a stock value.
- **Recovery:** if the camera ever stops responding, take the battery out.
