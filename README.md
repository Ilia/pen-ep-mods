# pen-ep-mods

[![pen-ep-mods status on Camera Firmware Hacks: source only](https://camerafirmwarehacks.com/badge/pen-ep-mods.svg)](https://camerafirmwarehacks.com/projects/pen-ep-mods)
[![Ilia on Camera Firmware Hacks: 1 project](https://camerafirmwarehacks.com/badge/hackers/ilia/rank.svg)](https://camerafirmwarehacks.com/projects/pen-ep-mods)

Custom firmware for the **Olympus PEN E-P1, E-P2 and E-P3**: stabiliser off for bodies with a broken IBIS, film looks,
and focus peaking. You build each file yourself from the official firmware; no firmware is published here.

> [!CAUTION]
> **Experimental, unofficial firmware. It can brick your camera.** Not made or checked by Olympus or OM Digital
> Solutions. Use it at your own risk.

"Tested" = flashed and checked on a real camera by this project. Build names are the files in `builds/`.

## E-P1 (stock firmware 1.4)

<img src="docs/images/e-p1.jpg" alt="Olympus PEN E-P1" width="360">

| Version | Build | Features / fixes | Tested |
|---|---|---|---|
| **2.6** (recommended) | `e-p1-v26` | 2.5 + **film look name in EXIF** (ImageDescription, JPEG and ORF). **PEAKING LVL** (LOW / NORMAL / HIGH) and **ZEBRA** (OFF / LOW / NORMAL / HIGH, magenta) in Custom Menu A, also reachable from the ART dial. **Aspect ratios 5:4, 21:9 and XPAN (65:24)**: own live-view frame, cropped JPEG, full ORF with the crop in the maker note. **FACE DETECT is off and greyed in MF**, so peaking and zebra keep the screen; AF keeps your setting. [Release notes](docs/releases/e-p1-v2.6.md) | Yes |
| 2.5 | `e-p1-v25` | 2.4 + **the stabiliser follows the IS setting**: IS OFF = not started (no blinking icon; setting OFF in the menu stops the blinking at once), I.S. 1/2/3 = stock (a body that cannot stabilise blinks). **Fn opens the film looks**: Custom Menu B > Fn FUNCTION > PICTURE MODE, then Fn in P/A/S/M opens a one-row menu with the picture modes and film looks (◀ ▶). Live Control (OK) stays stock | Yes |
| 2.4 | `e-p1-v24` | 2.3 with **Live Control back to stock** (no PICTURE MODE row): film looks in P/A/S/M are picked in MENU > Picture Mode | Yes |
| 2.3 | `e-p1-v23` | 2.2 + **film looks from the SD card**: `LOOKS/ART1.LUT`…`ART6.LUT`, any look in any ART slot, loaded at start-up, no reflashing ([format](docs/look-files.md)). A look sets the tone curve (contrast, gradation), per-colour saturation and hue, colour matrix (ART 1), white-balance tint (ART 3, 6), sharpness, saturation, noise filter, vignette (ART 1, 3, 4, 6) and the menu name. **The six film looks in P/A/S/M**: in the Picture Mode list and as a PICTURE MODE item in Live Control (OK; removed in 2.4), with P/A/S/M exposure. Built-in looks have no vignette (faster ART 6). **Bursts blocked** while any film look is active | Yes |
| 2.2 | `e-p1-no-ibis-peaking-films-v22` | Everything in 2.1; smooth ART 6 preview (preview without vignette, photos keep it) | Yes |
| 2.1 | `e-p1-no-ibis-peaking-films-v21` | 2.0 + six film looks in ART 1–6: LEICA M, PRO-MIST, ORANGE & TEAL, EVERYTHING, TRI-X 400, CINE 800 (from [ep1-film-mod](https://github.com/MrJoshMurray/ep1-film-mod)). ART 6 preview stutters | Yes |
| 2.0 | `e-p1-no-ibis-peaking-v20` | 1.5 + focus peaking in MF (red, yellow or white) + PEAKING row in Custom Menu A (OFF / R / Ye / W) | Yes (as BODY 1.H, same code) |
| 1.5 | `e-p1-no-ibis-v15` | Stabiliser off at start-up: no blinking IS icon, faster start, sharp photos | Yes |

**Notes for 2.3 to 2.6**

- **Zebra in ART (2.6):** zebra marks the finished look, not the sensor. SD-card looks whose curve ends below white
  (often ART 2–5) show few or no marks; check exposure in P/A/S/M. See the [2.6 notes](docs/releases/e-p1-v2.6.md).
- **Camera language (2.6): keep it on English while using film looks.** In other languages the film look name in
  EXIF reads the wrong memory and crashed the emulator; not yet tried on a real camera. 2.6 was camera-tested in English.
  2.7 has the same limitation; fix planned for 2.8 ([#178](https://github.com/Ilia/pen-ep-mods/issues/178)).
- **Before flashing other firmware (2.6):** set Image Aspect to 4:3; 5:4, 21:9 and XPAN are unknown to older firmware.

- **Stabiliser (2.5):** with IS OFF the stabiliser is not started at all. Switching IS on after starting with it off
  makes the IS icon blink (the stabiliser is not running) until the next restart.
- **Fn PICTURE MODE (2.5):** only in P, A, S and M live view; the help text is English only.

- **Bursts:** the art filters' photo processing uses a work buffer that bursts also need, so stock firmware blocks
  bursts in ART mode. 2.3 blocks them whenever a film look is active: all six ART slots, and the six film looks in
  P/A/S/M. Bursts with the stock picture modes work as before. After switching back to a stock picture mode, select
  burst again.
- **Vignette:** photos only (the preview never shows it); a look with a vignette saves more slowly.
- **Looks from the card:** read once at start-up, so restart after changing them. A missing or invalid file keeps
  that slot's built-in look. Names show in the English menus only. ART 5 (the Grainy Film slot) always gives black
  and white, and ART 2 and ART 5 ignore a vignette. Nothing is ever written to the camera.
- **Before flashing any other firmware,** set Picture Mode back to a stock entry (e.g. Natural): other firmware does
  not know the film-look entries.
- Never switch off or open the card door while the card lamp blinks.

## E-P2 (stock firmware 1.3)

<img src="docs/images/e-p2.jpg" alt="Olympus PEN E-P2" width="360">

| Version | Build | Features / fixes | Tested |
|---|---|---|---|
| [**2.7 beta 1**](https://github.com/Ilia/pen-ep-mods/releases/tag/e-p2-v2.7-beta1) | `e-p2-v27-beta1` | **BODY 2.7**. Film looks, Fn shortcuts, peaking, zebra, focus meter, battery percentage, clean view and four new aspect ratios. [Release notes](docs/releases/e-p2-v2.7-beta1.md) · [Flashing guide](docs/flashing-e-p2.md) | One E-P2, English, IS OFF |
| **1.4** | `e-p2-no-ibis-v14` | Stabiliser off at start-up: no blinking IS icon, sharp photos | Yes |

**E-P2 2.7 beta: keep the camera language on English.** Film looks can crash the camera in other languages.
The LCD can go black while saving an ART photo with a vignette. Wait for writing to finish. The test photos
saved and played back correctly. A working stabiliser and returning to stock have not been tested on this body.

## E-P3 (stock firmware 1.6)

<img src="docs/images/e-p3.jpg" alt="Olympus PEN E-P3" width="360">

| Version | Build | Features / fixes | Tested |
|---|---|---|---|
| 1.10 | `e-p3-no-ibis-films-v110` | 1.9 + Light Tone → Tri-X (B&W), Pale & Light Color → Velvia | No |
| 1.9 | `e-p3-no-ibis-portra-v19` | 1.8 + Image Stabilizer menu row greyed out | No |
| **1.8** | `e-p3-no-ibis-portra-v18` | 1.7 + Cross Process → Portra 400 look, named Portra 400 in the menu | Yes (look still being judged) |
| 1.7 | `e-p3-no-ibis-v17` | Stabiliser off ([EPM2Mod](https://github.com/cfu288/EPM2Mod)'s edits): no blinking IS icon, sharp photos, no start-up sound | Yes |

## Roadmap

*Updated 26 December 2026.*

The aim is to bring modern photography features to older Olympus PEN cameras, starting with the E-P1 and bringing compatible features to the E-P2, E-P3 and E-P5.

The following releases are planned targets, not download announcements or guaranteed delivery dates. Features must pass body-specific feasibility research and real-camera testing before being declared ready. Some features may differ by body or lens.

| Release | Camera | Planned highlights |
|---|---|---|
| [2.7 — Live view and shooting aids](https://github.com/Ilia/pen-ep-mods/milestone/2) | E-P1 | Configurable overlays and clean view, battery percentage, focus contrast meter, film look name, low-light focus peaking, 2:1 panorama and aspect ratio on Fn. |
| [2.7 — Film looks and shooting aids](https://github.com/Ilia/pen-ep-mods/milestone/10) | E-P2 | [Beta 1](docs/releases/e-p2-v2.7-beta1.md) brings film looks, exposure and focus aids, Fn shortcuts and extra aspect ratios to the E-P2. |
| [2.8 — Film looks and Snap Focus](https://github.com/Ilia/pen-ep-mods/milestone/3) | E-P1 | PENluts card integration, reload without restarting, expanded colour matrix and white-balance tint support, fewer ART-slot restrictions, and [Snap Focus](https://github.com/Ilia/pen-ep-mods/issues/75) for compatible electronic lenses (subject to camera validation). |
| 2.8 — Cross-camera feature parity | [E-P2](https://github.com/Ilia/pen-ep-mods/milestone/4), [E-P3](https://github.com/Ilia/pen-ep-mods/milestone/5), [E-P5](https://github.com/Ilia/pen-ep-mods/milestone/6) | Bring the E-P1 2.8 feature set to each body where supported: film looks, PENluts cards, peaking, zebra, additional aspect ratios and other shooting aids. Snap Focus parity is an intended follow-up; body-specific issues and validation are not yet scheduled. |
| [2.9 — Exposure, shooting controls and expanded film looks](https://github.com/Ilia/pen-ep-mods/milestone/7) | E-P1 | Minimum shutter speed and more options for Auto ISO, spot metering at the active AF point, interval shooting, additional assignable buttons, configurable zebra and highlight/shadow warnings, live-view screenshots, performance, stock restoration validation, and [more than six selectable film looks](https://github.com/Ilia/pen-ep-mods/issues/27) (subject to feasibility). |
| [3.0 — Customisable controls](https://github.com/Ilia/pen-ep-mods/milestone/8) | E-P1 | Expanded Fn assignments, custom quick-access panel, single/long/double-press actions, dial and button combinations, saved control configurations. |
| [3.1 — Manual lens tools and focus aids](https://github.com/Ilia/pen-ep-mods/milestone/9) | E-P1 | Manual lens profiles and EXIF metadata, focus distance and depth-of-field indicators, hyperfocal distance, picture-in-picture magnifier and focus bracketing. |

**Snap Focus (2.8):** preset focus distance and quick recall without needing a mechanical focus clutch. Existing research suggests an electronic lens-distance command may be usable, but it has not yet been validated on the E-P1. The required parts of the [Fn assignment](https://github.com/Ilia/pen-ep-mods/issues/28), [focus distance](https://github.com/Ilia/pen-ep-mods/issues/46) and lens-control work must be available before integration; their broader milestones remain unchanged.

**Priorities are release-relative:** P0 = prerequisite or critical safety/release gate; P1 = core release objective; P2 = supporting improvement; P3 = stretch goal. Compare priorities within the same camera/release milestone, not across versions. Earlier release work and cross-release dependencies take precedence where needed; a parked issue remains parked until explicitly resumed. A priority is not a claim of technical feasibility or camera validation.

**Follow development:** each release links to its live milestone. The [issue tracker](https://github.com/Ilia/pen-ep-mods/issues), [project board](https://github.com/users/Ilia/projects/5) and [technical specifications](docs/specs/) contain detailed scope, research and progress. Unscheduled ideas remain in the backlog.

**Community feedback:** if you would like a feature, or can help test a particular camera or lens, please share the model and use case in the relevant GitHub issue. Do not flash an experimental build solely because a feature appears on this roadmap.

## Quick start

Python 3.10+, macOS or Linux. That is all a released (pinned) build needs. Unpinned E-P1 `v26` and `v27`
development builds, and `make.py --check`, also need Node 24+ and the
[one-time emulator setup](emulator/ep1-nostalgia-om.md#one-time-setup).

```sh
git clone https://github.com/Ilia/pen-ep-mods && cd pen-ep-mods
python3 -I tools/fetch.py                            # official firmware into firmware/, sha256 checked
python3 -I tools/make.py builds/e-p1-v26.json  # -> build/e-p1-v26/card/DCOLYMP/E0689999.BIN
```

`make.py` checks the stock file's sha256, every expected byte, the block layout and checksums, and (for a pinned
build) that the result is the tested file. For an unpinned E-P1 v26/v27 build (or with
`--check`) it runs the local emulator checks **before** writing `card/DCOLYMP/E0689999.BIN`; build `e-p1-v26`
first, as it supplies the reference image for those checks. Use only
the staged card file from a successful run.

**E-P1: the full guide is [docs/flashing-e-p1.md](docs/flashing-e-p1.md)** (build, settings before flashing, flash, check,
going back, troubleshooting). A released build needs only Python: a pinned build skips the emulator checks, because
`make.py` refuses any result that is not the camera-tested file.

**Flashing** (the steps used on the tested E-P1; same updater code on the E-P2 and E-P3):

1. Charge the battery fully. Format the card in the camera.
2. Flash the **unmodified** stock file first, the same way, to check the card updater on your body.
3. Make a folder `DCOLYMP` at the top of the card and copy the built `E0xx9999.BIN` into it, alone.
4. Card in, camera off. Hold **OK**, switch on, release OK. The screen stays black and the lamp comes on.
   Do not switch off or open a cover. When the lamp blinks (a few minutes), switch off and on.
5. Check MENU → Setup → FIRMWARE, then follow the camera test in `bodies/<body>/NOTES.md`.

**Going back:** the stock file, same steps. Tested on one E-P1 on 2026-12-24 (2.7 beta back to stock 1.4, and forward to the 2.7 beta again). On the E-P3
the emulator ran this to the end; on an E-P2 or E-P3 camera it is not yet tested. A body with no stabilizer (all no-IBIS builds) skips the stabilizer step of the
update.

Only for a body whose stabilizer is broken: a no-IBIS build gives a working body no stabilization.

## Rules (for contributors)

- **Stills only.** No movie features (recording limit, movie effects, bit rates).
- **One build per feature, each separate.** A build is a spec in `builds/<name>.json`; it writes only to
  `build/<name>/`. A new feature is a new spec, never an edit of a tested one. A tested build's spec pins its
  sha256, and `tools/make.py` refuses to produce anything else. Combining features is its own new spec, made only
  once each part has been tested alone.

## Layout

| Path | What |
|---|---|
| `bodies/<body>/NOTES.md` | Findings, patch sites, test log for one body |
| `tools/fetch.py` | Downloads stock firmware from OM's updater catalog into `firmware/`, checks pinned sha256 |
| `tools/oe.py` | OE container: `check` (byte-identical round trip), `unpack` (decoded blocks to `build/`) |
| `tools/no_ibis_sites.py` | Finds EPM2Mod's two Disable IBIS edits in any body's firmware |
| `builds/<name>.json` | One build: stock file and hash, the byte edits with the stock bytes each expects, the pinned result |
| `tools/check_no_ibis_v.py` | Check 2 for Disable IBIS on the E-P1 and E-P2 (edit 1 only: no request 30 there) |
| `tools/port_film_xp.py` | Writes `builds/e-p3-no-ibis-portra-v18.json`, `-v19.json` (v18 + menu graying) and `e-p3-no-ibis-films-v110.json` (v19 + Tri-X, Velvia): `e-p3-no-ibis-v17`'s ops (marker 1.8), the port of EPM2Mod's camera-tested E-PM2 film build, and the menu name |
| `tools/make.py` | Builds a spec into `build/<name>/` and proves the file differs from stock only at the edits and checksums |
| `tools/compare_dis.py` | E-PM2 vs E-P3 disassembly of the patch sites, addresses masked (check 2) |
| `tools/test_tools.py` | Self-checks for the tools (`python3 -I tools/test_tools.py`; mutation: `tools/pyproject.toml`) |
| `emulator/` | [E-P1 host regression checks](emulator/ep1-nostalgia-om.md) and E-P3 boot lab (check 3): `check_e085.py` runs every E-P3 check; `boot-e085.mjs` the runs |
| `docs/specs/issue-N-*.md` | One research spec per issue; a spec with builds ends with "Builds: reproduce and rebuild" |
| `docs/releases/` | Release notes and the camera test plan of each build |
| `sdk/` | The shared C build layer for features written in C ([`sdk/README.md`](sdk/README.md)) |
| `research_notes/`, `reports/` | Research notes per feature, and on public Olympus firmware work (2026-12-04) |
| `firmware/` | Stock BINs (git-ignored), `SHA256SUMS` tracked |
| `build/` | Decoded blocks, one folder per build (`build/<name>/card/DCOLYMP/`), the toolchain and Node (git-ignored) |
| `third_party/EPM2Mod` | Reference: docs, specs (submodule) |
| `third_party/om-emu` | The emulator, EPM2Mod's fork at its pinned commit, unchanged (submodule) |

```sh
git submodule update --init          # not --recursive (EPM2Mod's binutils is huge)
# E-P2, E-P3 and E-P5 need Node 26 at build/node/bin/node before make.py (see below).
python3 -I tools/fetch.py            # all six bodies
python3 -I tools/oe.py check firmware/*.BIN
python3 -I tools/no_ibis_sites.py firmware/*.BIN
python3 -I tools/make.py builds/e-p3-no-ibis-v17.json  # -> build/e-p3-no-ibis-v17/card/DCOLYMP/E0859999.BIN
python3 -I tools/make.py builds/e-p3-no-ibis-portra-v18.json builds/e-p3-no-ibis-portra-v19.json builds/e-p3-no-ibis-films-v110.json
python3 -I tools/make.py builds/e-p2-no-ibis-v14.json builds/e-p1-no-ibis-v15.json
python3 -I tools/check_no_ibis_v.py                  # check 2 for the E-P1 and E-P2 builds
```

Check 2 needs GNU binutils for `mn10300-elf` in `build/toolchain` (binutils 2.43.1, `configure --target=mn10300-elf
--with-system-zlib --without-zstd --disable-nls --disable-werror --disable-gdb --disable-sim`).
`tools/make.py` runs [model-specific emulator checks](docs/specs/issue-166-pen-emulator-gates.md)
on E-P2, E-P3 and E-P5 candidates before writing the card file. The E-P3 gate includes
check 3. To repeat it separately, or compare disassembly (unpack E101 and E085 for the latter):

```sh
python3 -I tools/compare_dis.py
python3 -I emulator/check_e085.py        # 10 checks, about 3 minutes (default: the no-ibis build)
python3 -I emulator/check_e085.py build/e-p3-no-ibis-portra-v18/card/DCOLYMP/E0859999.BIN
```

The [E-P1 checks](emulator/ep1-nostalgia-om.md) use a separate emulator
checkout and one worker at a time. To repeat the 2.6 checks without
rebuilding, run `nice -n 15 node emulator/check_e068.mjs`.

## Bodies

| Body | Code | Stock fw | TruePic | Main code | Card file (inferred) |
|---|---|---|---|---|---|
| E-P1 | E068 | 1.4 | V | 5.2 MB @ 0x40060000 | `DCOLYMP/E0689999.BIN` |
| E-P2 | E070 | 1.3 | V | 5.3 MB @ 0x40060000 | `DCOLYMP/E0709999.BIN` |
| E-P3 | E085 | 1.6 | VI | 14.0 MB @ 0x402C0000 | `DCOLYMP/E0859999.BIN` |
| E-P5 | E108 | 1.8 | VI | 15.0 MB @ 0x402C0000 | planned for 2.8; nothing flashed yet |
| E-PL3 | E086 | 1.6 | VI | reference (E-P3 sibling) | |
| E-PM2 | E101 | 1.6 | VI | reference (EPM2Mod's base) | `DCOLYMP/E1019999.BIN` |

## Safety

- A modified BIN has no signature; the camera checks only the per-block checksum, which `oe.py` recomputes.
- Before flashing, check header bytes 2–3 of the file match the body (`0850` E-P3, `0700` E-P2, `0680` E-P1).
- Recovery is flashing the stock BIN the same way. Full battery, small card formatted in the camera, nothing else
  in `DCOLYMP`.
- Each build has its own card folder (`build/<name>/card/`): `DCOLYMP` must hold that one file alone.
- Card flashing (hold OK at power-on) is confirmed on the E-PM2 (EPM2Mod), on one E-P1 (ep1-no-ibis-mod) and in the
  emulator on the E-P3. Every body here has the card updater code (`DCOLYMP`, `E0xx????BIN`); the first flash on each
  body should be an **unmodified** stock file.

## Acknowledgements

Thank you to everyone whose work made this possible. None of these projects or people are connected with this one or
responsible for it.

**Built directly on**

- **[EPM2Mod](https://github.com/cfu288/EPM2Mod)** by Christopher Fu: the Disable IBIS edits, the film-look method and
  the Portra data, the container format, and lab notes thorough enough to port from. This project would not exist
  without it.
- **[om-emu](https://github.com/flatpanda/om-emu)** by the om-emu contributors, and EPM2Mod's
  [fork](https://github.com/cfu288/om-emu) with the E-PM2 boot lab: the emulator that ran the E-P3 firmware.
- **[ep1-no-ibis-mod](https://github.com/MrJoshMurray/ep1-no-ibis-mod)** by MrJoshMurray: the first camera test on an
  E-P1, and the file `e-p1-no-ibis-v15` reproduces.
- **[spektrafilm](https://github.com/andreavolpato/spektrafilm)** by Andrea Volpato: the film simulation the Portra look
  was fitted to (CC BY-SA 4.0).
- **[GRKit](https://github.com/ahonn/GRKit)** by ahonn and **[gr3-film-mods](https://github.com/idontknownihil/gr3-film-mods)**
  by idontknownihil: the film-look fitting method EPM2Mod followed.
- **[fovea](https://github.com/leanderkuehnel0/fovea)** by Leander Kühnel, a fork of fenykl: a mod loader and C plugin SDK for the
  E-PL3 (the E-P3's sibling) and E-M10 Mark II, with film looks, grain, focus aids, battery percentage and lens EXIF; the
  reference for the shooting aids on the roadmap.
- **[fenykl](https://github.com/atx/fenykl)** by atx: a mod loader for the E-M10 Mark II: a small firmware patch that loads
  plugins from the SD card. It is the model for running new code on these bodies; its "focus meter" (a contrast bar) is
  a focus aid that needs no edge detection.
- **GNU binutils** (`mn10300-elf` objdump), and mutmut, coverage and radon for the test checks.
- **Camera photos** in this README, from Wikimedia Commons: E-P1 by Julien Min GONG ([CC BY 2.0](https://commons.wikimedia.org/wiki/File:Bfishadow_Olympus_E-P1.jpg)), E-P2 by Martin Taylor ([CC BY 2.0](https://commons.wikimedia.org/wiki/File:Olympus_E-P2.jpg)), E-P3 by Frode Inge Helland ([CC BY-SA 3.0](https://commons.wikimedia.org/wiki/File:Olympus_E-P3_001.JPG)); resized to 500 px wide.
- **[ep1-film-mod](https://github.com/MrJoshMurray/ep1-film-mod)** by MrJoshMurray: the six E-P1 film looks and its E-P1 colour-pipeline map.
- **OM Digital Solutions / Olympus**, for still serving the official firmware for cameras from 2009–2011.

**Research that informed the notes** (details in [the report](reports/)): thank you to

- firmware tools and notes: [fishcu/oly_fw_analysis](https://github.com/fishcu/oly_fw_analysis),
  [nsud-dev/olympus-firmware-notes](https://github.com/nsud-dev/olympus-firmware-notes),
  [nsud-dev/ghidra-mn103](https://github.com/nsud-dev/ghidra-mn103),
  [michaelbrandi/ghidra-mn103-extension](https://github.com/michaelbrandi/ghidra-mn103-extension),
  [txt231/GhidraMn10300](https://github.com/txt231/GhidraMn10300), [Hendi48/MN103_IDA](https://github.com/Hendi48/MN103_IDA),
  [AndThePickles/MN10300-IDA-9](https://github.com/AndThePickles/MN10300-IDA-9),
  [Meghnus/oly-truepic-harness](https://github.com/Meghnus/oly-truepic-harness), [cmdada/em10-fw](https://github.com/cmdada/em10-fw),
  [volticks/Suigetsu](https://github.com/volticks/Suigetsu), [xulfr/om-firmware-atlas](https://github.com/xulfr/om-firmware-atlas),
  the [xdel.ru firmware archive](http://xdel.ru/downloads/olympus-firmware), and the CHDK forum's early container work
  (Altsoph, mx3) and lightsnowdev's 2014 E-M10 notes;
- other bodies: [thrains0220-byte/ep5-fw-reverse](https://github.com/thrains0220-byte/ep5-fw-reverse) (E-P5),
  [sympho-ru/olympus-e-pl3-research](https://github.com/sympho-ru/olympus-e-pl3-research) (E-PL3),
  [cakelesscoder/caduceus-ep7](https://github.com/cakelesscoder/caduceus-ep7) (E-P7),
  [azqeurio/om-c-firmware](https://github.com/azqeurio/om-c-firmware),
  [nivag8899/olympus-em1m3-research](https://github.com/nivag8899/olympus-em1m3-research);
- protocols: [libgphoto2](https://github.com/gphoto/libgphoto2), [0l.de libqt-omd](https://0l.de/projects/omd),
  [joergmlpts/olympus-wifi](https://github.com/joergmlpts/olympus-wifi), [HolmHaensel/omcap](https://github.com/HolmHaensel/omcap);
- Panasonic: [iampaulc/open-camera-firmware](https://github.com/iampaulc/open-camera-firmware);
- colour work on other brands: [horshack-dpreview/NikonPictureControlsDev](https://github.com/horshack-dpreview/NikonPictureControlsDev),
  [Pinksert/Nikon-Picture-Control-NCP-Analysis](https://github.com/Pinksert/Nikon-Picture-Control-NCP-Analysis),
  [YCX81/lut-to-np3](https://github.com/YCX81/lut-to-np3), [BangBOOM/gr-tools](https://github.com/BangBOOM/gr-tools),
  [Spectral Film LUT](https://pypi.org/project/spectral_film_lut/) by Jan Lohse;
- hidden menu, repair and hardware knowledge: [biofos.powweb.com](https://biofos.powweb.com/cornucop/hidden.html),
  [sansmirror.com](https://sansmirror.com), [iFixit](https://www.ifixit.com), and the photographers on DPReview and
  kakaku.com who shared their stabilizer failures and repairs.

If your work is used here and is missing or wrongly credited, please open an issue.

## Licence

MIT ([LICENSE](LICENSE)), except the material listed in [NOTICE.md](NOTICE.md): Olympus firmware facts, the film
look data (CC BY-SA 4.0, from spektrafilm via EPM2Mod; MIT, from ep1-film-mod), the om-emu-derived emulator files and
the camera photos (CC BY / CC BY-SA).
