# TODO

What is planned or worth trying for the E-P1, E-P2 and E-P3, as of 2026-12-07. Stills first: movie-only features are
listed last and are not planned. Each feature becomes its own build spec and is camera-tested alone before it is
combined (README, "Rules").

Sources are the projects in EPM2Mod's [landscape list](https://github.com/cfu288/EPM2Mod/blob/main/docs/reference/landscape.md),
mainly the PEN line and the E-P3's own generation:
[EPM2Mod](https://github.com/cfu288/EPM2Mod) (E-PM2, TruePic VI),
[fovea](https://github.com/leanderkuehnel0/fovea) (E-PL3, the E-P3's sibling: same generation, firmware 1.6, same file size),
[Caduceus](https://github.com/cakelesscoder/caduceus-ep7) (E-P7) and its [OM-3 port](https://androidfanman.github.io/caduceus-om3/),
[firmware-ep7](https://github.com/phocean/omsystem-ep7) (E-P7),
[E-P5 film simulation](https://github.com/thrains0220-byte/ep5-fw-reverse),
[PEN-F HSL](https://github.com/fishcu/oly_fw_analysis),
[fenykl](https://github.com/atx/fenykl) (E-M10 Mark II),
[Mark One](https://github.com/superhighfives/mark-one) (E-M5, TruePic VI),
[ep1-film-mod](https://github.com/MrJoshMurray/ep1-film-mod) (E-P1, MrJoshMurray, MIT).

Difficulty: **S** data edits only (tables, texts, single bytes), as the films and the menu graying were;
**M** a small piece of new code at one hook, as the E-P1 peaking stages; **L** several hooks or new code paths in
image processing, or work no emulator can check.

## Open now

| Item | Body | State |
|---|---|---|
| **Show exposure compensation in the ART live view** (#116, enhancement) | E-P1 | Reclassified 2026-12-07: happens in all six ART slots, most likely stock behaviour (photos take the compensation, the art-filter live view does not). Notes: `research_notes/E-P1 art filters in PASM/exposure-compensation.md` |
| **Shooting aids from [fovea](https://github.com/leanderkuehnel0/fovea) (E-PL3)**: focus distance and depth of field on screen, focus meter, battery percentage, manual lens data in the EXIF (focal length, aperture, lens model), **a film panel on the Fn button** (fovea's quick panel: change look, and later strength/warmth/grain, without the menu) — focus peaking is done | E-P1 first | Owner's picks (2026-12-06). Built into the firmware (no plugin). Study done (`research_notes/E-P1 E-P2 fovea port/README.md`): all feasible on the E-P1, E-P2 shares the functions; hooks in assembly, feature logic in C (fovea's toolchain), ~11–13 KB. Milestones M0 toolchain + canary, M1 raw battery value, M2 battery %, M3 plane in all modes, M4 focus distance + DOF, M5 lens EXIF, M6 focus meter, M7 Fn panel. **Fn film menu done in 2.5** (#18: one-row PICTURE MODE menu); strength/warmth/grain on it still open |
| **Look-file tool**: make `LOOKS/ARTn.LUT` from simple settings (contrast, saturation, sharpness, tint, vignette, name), convert the built-in looks, and validate a file | E-P1 | EPM2Mod fits done (`tools/epm2mod_luts.py`); the rest open. Format: `docs/look-files.md` |
| Focus peaking: dim-light test, then threshold / smoothing if it speckles | E-P1 | Owner's test |
| Port 2.3 to the E-P2: focus peaking, film looks, SD looks, P/A/S/M looks | E-P2 | Same TruePic V generation; find the same functions and tables |
| Stabiliser follows IS (the 2.5 E-P1 method) | E-P2 | E-P1 done in 2.5 (#3), replacing the greyed-row plan |
| v1.9 / v1.10 camera test: greyed IS row, Tri-X and Velvia looks, BODY 1.10 | E-P3 | Built, never flashed |
| Portra 400 look: judge it on photos (Natural vs Portra 400) | E-P3 | Unchecked |
| Lock (pin) v19/v1.10 once camera-tested | E-P3 | – |
| Going back to stock, once on each body | all | Emulator only (E-P3); never on a camera |

Done 2026-12-07 (E-P1): release **2.5** (`e-p1-v25`, tag `e-p1-v2.5`): stabiliser follows IS (instant blink stop when set OFF), Fn opens a one-row PICTURE MODE menu (#18), photo_check and release_check (#7, #11). Release **2.4**: Live Control back to stock.

Done 2026-12-05 (E-P1): release **2.3** (`e-p1-v23`, tag `e-p1-v2.3`): stabiliser off, focus peaking + menu row, six
film looks, SD-card looks (any look in any slot), film looks in P/A/S/M (menu + Live Control), burst block.

## Shooting aids

| Feature | Body | Seen in | Notes | Size |
|---|---|---|---|---|
| **Focus peaking** | E-P1 | EPM2Mod, fovea, built in on VII+ | **Done**: `e-p1-no-ibis-peaking-v20`, with a menu row for off and colour; threshold tuning open | M |
| Focus peaking | E-P2 | – | Same TruePic V generation as the E-P1: port the four E-P1 stubs by finding the same functions (stabiliser edit, version text and hook sites already matched) | M |
| Focus peaking | E-P3 | fovea (E-PL3), EPM2Mod (E-PM2) | EPM2Mod uses the Key Line edge hardware, which the E-P3 lacks (no `line_yc`); fovea's E-PL3 approach or the E-P1 CPU method | M–L |
| **Picture-in-picture magnifier** (a magnified window over the full view, as the GM1) | E-P1 first | Caduceus (open, issue #18: "needs a second, cropped output from the LV job") | The E-P1 has a second 320×240 live-view output (`research_notes/E-P1 focus peaking/frame-format.md`, three buffers at 0xADCF6400): a crop of it could be drawn into the overlay. The overlay has 8 palette colours, so a grey-scale window needs a palette of grey steps | L |
| Focus meter (a contrast bar) | all | fenykl, fovea | The E-P1 AF unit runs no contrast client in MF; a CPU contrast sum over the centre of the frame read in stage 3 is simpler | M |
| Focus distance and depth of field on screen | all | fenykl, fovea | Needs the lens's focus position (E-P1: lens poll reply +50, debug path only) | M–L |
| Battery percentage | all | fenykl, fovea | Find the battery voltage reading and the icon drawing | M |
| Electronic level gauge | E-P1, E-P2, E-P3 | EPM2Mod (E-PM2) | Needs a tilt sensor: check what these bodies have | ? |

## Image and aspect

| Feature | Body | Seen in | Notes | Size |
|---|---|---|---|---|
| **More aspect ratios: XPan 65:24, 21:9, 5:4** | E-P1 first, then all | Caduceus E-P7 and OM-3 | **New entries in the camera's own Image Aspect setting, next to the stock 4:3 / 16:9 / 3:2 / 6:6**, working like them: the JPEG cropped to the ratio, the live view masked to it, playback framed. Not framing lines. Find the aspect crop table, the masks and the menu / Live Control / SCP lists; RAW stays full frame as in stock | S–M |
| Manual lens data in EXIF (focal length, aperture, lens name) | all | fovea | For lenses without contacts: a setting, written into the EXIF | M |
| Lowest shutter speed for Auto ISO | all | EPM2Mod, Caduceus, db firmware | EPM2Mod: a hidden setting given a menu row | S–M |
| Spot metering at the AF point | all | EPM2Mod | – | M |
| Interval shooting (time lapse) | E-P1, E-P2, E-P3 | EPM2Mod | The E-PM2's interval code is hidden in its menus; check whether these bodies carry it | S–L |
| Free dial in M for manual lenses (ISO or exposure compensation) | all | firmware-ep7, Caduceus | A 76-byte dial hook on the E-P7 | M |
| More button functions (Fn, arrow keys) | all | firmware-ep7, Caduceus | Longer function lists | S–M |

## Film looks and colour

| Feature | Body | Seen in | Notes | Size |
|---|---|---|---|---|
| **Film looks on the E-P2** | E-P2 | [ep1-film-mod](https://github.com/MrJoshMurray/ep1-film-mod) | **E-P1 done** (2.3: six looks, SD looks, P/A/S/M looks). E-P2: port the same tables and the loader | M |
| More films on the E-P3 in Pin Hole and Diorama | E-P3 | EPM2Mod, ep1-film-mod | Their vignette and blur must be switched off (EPM2Mod changes job-block compares on the E-PM2), and they have no tone record of their own. ep1-film-mod keeps the effects but tames them on the E-P1: Pin Hole's 64-step vignette table reshaped to about −0.6 stop, Soft Focus's diffusion blend 41.4 % → 14.8 %; the same tables may exist on the E-P3 | M–L |
| Colour matrix per look (for Velvia, Kodachrome, cinema stocks) | E-P3 | EPM2Mod, Caduceus | The fits' 3×3 matrix A is not ported; needs the art-matrix stage found on the E-P3 | M–L |
| Six-axis S/H per look | E-P3 | EPM2Mod | The E-P3 tables hold 6+6 signed values like the fits' S/H; the order is unconfirmed | S |
| Per-channel tone in Light Tone and Pale & Light | E-P3 | – | Both slots have one tone record for all channels; per-channel needs a code change in the compare chain at 0x6E7632A4 | M |
| Film name in EXIF | E-P3 | EPM2Mod, fovea | New code at the EXIF writer | M–L |
| Film grain and halation on stills | E-P3 | fovea (E-PL3), Caduceus | fovea adds them to the raw image before the camera develops it, on the E-P3's generation | L |
| Black-and-white presets (Acros, HP5, T-Max…) | E-P3 | Caduceus | From the camera's own monochrome settings | S–M |
| Looks loaded from the SD card | E-P3 | EPM2Mod, fovea, Caduceus | A loader instead of fixed slots | L |
| Sharpening and noise reduction per look | E-P3 | Caduceus | – | M |

## Infrastructure

| Item | Body | Notes |
|---|---|---|
| A mod loader (code or looks from the card), as fenykl and fovea | E-P1 first | **Looks done** (2.3: `LOOKS/ART1–6.LUT`). Loading code from the card: not started |
| Live-view screenshot to the card | all | fenykl and fovea have it; would make the docs and peaking tuning easier |
| An emulator for TruePic V | E-P1, E-P2 | None exists; every E-P1/E-P2 code change is checked only on a camera |

## Not planned (movie)

Log movie profile, raised recording limit, 4K/bit rate, vertical-video flag, USB webcam (Mark One on the E-M5): out of
scope while the project is stills only.
