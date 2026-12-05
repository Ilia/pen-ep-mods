# TODO

What is planned or worth trying for the E-P1, E-P2 and E-P3, as of 2026-12-05. Stills first: movie-only features are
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
| Focus peaking release `e-p1-no-ibis-peaking-v20` (BODY 2.0): peaking, three colours, PEAKING menu row | E-P1 | **Done** (2026-12-05), camera-tested as BODY 1.H; dim-light test to do; flash v20 once to see BODY 2.0 |
| Film looks + peaking `e-p1-no-ibis-peaking-films-v21` (BODY 2.1): ep1-film-mod's six ART looks on v20 | E-P1 | Looks work (2026-12-05). **Done**: `e-p1-no-ibis-peaking-films-v22` (BODY 2.2), smooth ART 6 preview, photos keep the vignette; pinned |
| Art filters in the P/A/S/M Picture Mode list (OK panel and menu) | E-P1 | Studied 2026-12-05 (`research_notes/E-P1 art filters in PASM/`): feasible; the art filter is a shooting-mode code, not a picture mode, so it needs a 102-byte getter stub, 14 redirected calls and a 12-entry Picture Mode menu list. Test A1 (`e-p1-no-ibis-peaking-films-pasm-a1`, BODY 2.3: PORTRAIT shoots as LEICA M) works on the camera; next the menu list. Bursts and RAW+JPEG untested |
| Focus peaking: threshold, smoothing or skipping dark cells, after the y1 result | E-P1 | Next |
| v1.10 camera test: BODY 1.10, Tri-X and Velvia looks, menu names | E-P3 | On the card, not flashed |
| Image Stabilizer menu row grayed (v19): check Shooting Menu 2 and Live Control | E-P3 | Built into v1.10, unchecked |
| Portra 400 look: judge it on photos (Natural vs Portra 400) | E-P3 | Unchecked |
| Going back to stock, once on each body | all | Emulator only (E-P3); never on a camera |
| Lock (pin) v18/v19/v1.10 once camera-tested | E-P3 | – |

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
| Framing lines for crop aspects (65:24, 21:9) in live view | all | Caduceus | Can reuse the E-P1 overlay drawing (stage 2) | M |

## Image and aspect

| Feature | Body | Seen in | Notes | Size |
|---|---|---|---|---|
| **More aspect ratios: XPan 65:24, 21:9, 5:4** | all | Caduceus E-P7 and OM-3 | Stock E-P1/E-P2/E-P3 offer 4:3, 16:9, 3:2, 6:6 (check). Find the aspect crop table and the Image Aspect menu; Caduceus adds menu and Super Control Panel entries and playback framing | S–M |
| Manual lens data in EXIF (focal length, aperture, lens name) | all | fovea | For lenses without contacts: a setting, written into the EXIF | M |
| Lowest shutter speed for Auto ISO | all | EPM2Mod, Caduceus, db firmware | EPM2Mod: a hidden setting given a menu row | S–M |
| Spot metering at the AF point | all | EPM2Mod | – | M |
| Interval shooting (time lapse) | E-P1, E-P2, E-P3 | EPM2Mod | The E-PM2's interval code is hidden in its menus; check whether these bodies carry it | S–L |
| Free dial in M for manual lenses (ISO or exposure compensation) | all | firmware-ep7, Caduceus | A 76-byte dial hook on the E-P7 | M |
| More button functions (Fn, arrow keys) | all | firmware-ep7, Caduceus | Longer function lists | S–M |

## Film looks and colour

| Feature | Body | Seen in | Notes | Size |
|---|---|---|---|---|
| **Film looks on the E-P1 and E-P2** | E-P1, E-P2 | [ep1-film-mod](https://github.com/MrJoshMurray/ep1-film-mod) | Done on the E-P1 1.4 by MrJoshMurray, camera-tested (BODY 1.9): all six ART slots become film looks (Leica M, Pro-Mist, Orange & Teal, Everything, Tri-X 400, Cine 800), with no-IBIS. Its [pipeline reference](https://github.com/MrJoshMurray/ep1-film-mod/blob/main/docs/dev/ep1-truepic-iv-architecture.md) maps the E-P1's colour tables. **E-P1: combined with peaking as `e-p1-no-ibis-peaking-films-v21`** (no overlap, built, camera test to do). Next: an E-P2 port of its tables | M |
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
| A mod loader (code or looks from the card), as fenykl and fovea | E-P1 first | Stage 1 done 2026-12-05: new code reads `LOOKS/TEST.TXT` from the card (`e-p1-no-ibis-peaking-films-sd-canary`, `research_notes/E-P1 SD loader/`). Next: load a tone curve into an ART slot |
| Live-view screenshot to the card | all | fenykl and fovea have it; would make the docs and peaking tuning easier |
| An emulator for TruePic V | E-P1, E-P2 | None exists; every E-P1/E-P2 code change is checked only on a camera |
| Stabiliser menu graying on the E-P1 and E-P2 | E-P1, E-P2 | The E-P3 method (one byte in the setting's check list) |

## Not planned (movie)

Log movie profile, raised recording limit, 4K/bit rate, vertical-video flag, USB webcam (Mark One on the E-M5): out of
scope while the project is stills only.
