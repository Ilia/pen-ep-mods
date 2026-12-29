# pen-ep-mods

[![pen-ep-mods status on Camera Firmware Hacks: source only](https://camerafirmwarehacks.com/badge/pen-ep-mods.svg)](https://camerafirmwarehacks.com/projects/pen-ep-mods)
[![Ilia on Camera Firmware Hacks: 1 project](https://camerafirmwarehacks.com/badge/hackers/ilia/rank.svg)](https://camerafirmwarehacks.com/projects/pen-ep-mods)

Custom firmware for Olympus PEN cameras. Build it locally from the official firmware with Python 3.10+ on macOS or Linux.

**2.7 beta 1:** [E-P1 release notes](https://github.com/Ilia/pen-ep-mods/releases/tag/e-p1-v2.7-beta1) · [E-P2 release notes](https://github.com/Ilia/pen-ep-mods/releases/tag/e-p2-v2.7-beta1) · [Roadmap](#roadmap)

> [!CAUTION]
> Unofficial firmware can brick your camera. Read the release notes before flashing.
> **Use English for film looks on E-P1 2.6/2.7 and E-P2 2.7.** Other languages [can cause crashes](https://github.com/Ilia/pen-ep-mods/issues/178).

**Tested:** ✓ flashed and checked on a camera · — not camera-tested. Each row lists what changed in that version.

## E-P1 (stock firmware 1.4)

<img src="docs/images/e-p1.jpg" alt="Olympus PEN E-P1" width="280">

| Version | Build | Features | Tested |
|---|---|---|:---:|
| [**2.7 beta 1**](https://github.com/Ilia/pen-ep-mods/releases/tag/e-p1-v2.7-beta1)<br>BODY 2.6 | [`e-p1-v27-beta1`](https://github.com/Ilia/pen-ep-mods/blob/e-p1-v2.7-beta1/builds/e-p1-v27-beta1.json) | • Film name, battery % and focus meter<br>• Clean view and 2:1 panorama<br>• Aspect ratio on Fn<br>• Vignettes in all six ART slots | ✓ |
| [**2.6**](https://github.com/Ilia/pen-ep-mods/releases/tag/e-p1-v2.6) | [`e-p1-v26`](builds/e-p1-v26.json) | • Film name in EXIF<br>• Adjustable peaking and zebra<br>• 5:4, 21:9 and XPan crops<br>• Face detection off in manual focus | ✓ |
| [2.5](https://github.com/Ilia/pen-ep-mods/releases/tag/e-p1-v2.5) | [`e-p1-v25`](builds/e-p1-v25.json) | • Stabiliser follows the IS setting<br>• Film looks on Fn | ✓ |
| 2.4 | [`e-p1-v24`](builds/e-p1-v24.json) | • Stock Live Control restored | ✓ |
| 2.3 | [`e-p1-v23`](builds/e-p1-v23.json) | • [Custom looks from SD](docs/look-files.md)<br>• Film looks in P/A/S/M<br>• Single shots only with a look active | ✓ |
| 2.2 | [`e-p1-no-ibis-peaking-films-v22`](builds/e-p1-no-ibis-peaking-films-v22.json) | • Smoother ART 6 preview | ✓ |
| 2.1 | [`e-p1-no-ibis-peaking-films-v21`](builds/e-p1-no-ibis-peaking-films-v21.json) | • Six built-in film looks in ART 1–6 | ✓ |
| 2.0 | [`e-p1-no-ibis-peaking-v20`](builds/e-p1-no-ibis-peaking-v20.json) | • Red, yellow or white focus peaking | ✓ |
| 1.5 | [`e-p1-no-ibis-v15`](builds/e-p1-no-ibis-v15.json) | • Stabiliser disabled at start-up | ✓ |

## E-P2 (stock firmware 1.3)

<img src="docs/images/e-p2.jpg" alt="Olympus PEN E-P2" width="280">

| Version | Build | Features | Tested |
|---|---|---|:---:|
| [**2.7 beta 1**](https://github.com/Ilia/pen-ep-mods/releases/tag/e-p2-v2.7-beta1)<br>BODY 2.7 | [`e-p2-v27-beta1`](builds/e-p2-v27-beta1.json) | • Six film looks, SD looks and EXIF names<br>• Peaking, zebra and focus meter<br>• Film name, battery % and clean view<br>• 5:4, 2:1, 21:9 and XPan crops<br>• Fn shortcuts and IS control | ✓<br>IS OFF |
| 1.4 | [`e-p2-no-ibis-v14`](builds/e-p2-no-ibis-v14.json) | • Stabiliser disabled at start-up | ✓ |

## E-P3 (stock firmware 1.6)

<img src="docs/images/e-p3.jpg" alt="Olympus PEN E-P3" width="280">

| Version | Build | Features | Tested |
|---|---|---|:---:|
| 1.10 | [`e-p3-no-ibis-films-v110`](builds/e-p3-no-ibis-films-v110.json) | • Tri-X and Velvia film looks | — |
| 1.9 | [`e-p3-no-ibis-portra-v19`](builds/e-p3-no-ibis-portra-v19.json) | • Image Stabilizer menu row disabled | — |
| 1.8 | [`e-p3-no-ibis-portra-v18`](builds/e-p3-no-ibis-portra-v18.json) | • Portra 400 replaces Cross Process | ✓ |
| 1.7 | [`e-p3-no-ibis-v17`](builds/e-p3-no-ibis-v17.json) | • Stabiliser disabled at start-up | ✓ |

## E-P5 (stock firmware 1.8)

<img src="docs/images/e-p5.jpg" alt="Olympus PEN E-P5" width="280">

| Version | Build | Features | Tested |
|---|---|---|:---:|
| [2.7](https://github.com/Ilia/pen-ep-mods/milestone/13) (planned) | — | — | — |

## E-PL8 (stock firmware 1.1)

<img src="docs/images/e-pl8.jpg" alt="Olympus PEN E-PL8" width="280">

| Version | Build | Features | Tested |
|---|---|---|:---:|
| [2.7](https://github.com/Ilia/pen-ep-mods/milestone/14) (planned) | — | — | — |

## Roadmap

| Version | Cameras | Highlights |
|---|---|---|
| Through 2.6 | E-P1, E-P2, E-P3 | Stabiliser workarounds on all three, film looks on E-P1 and E-P3, peaking and zebra on E-P1. |
| **2.7** | Beta 1: [E-P1](https://github.com/Ilia/pen-ep-mods/milestone/2), [E-P2](https://github.com/Ilia/pen-ep-mods/milestone/10)<br>Planned: [E-P3](https://github.com/Ilia/pen-ep-mods/milestone/11), [E-P5](https://github.com/Ilia/pen-ep-mods/milestone/13), [E-PL8](https://github.com/Ilia/pen-ep-mods/milestone/14) | Film looks, live-view overlays, clean view, extra crops and Fn shortcuts. |
| **2.8** | [E-P1](https://github.com/Ilia/pen-ep-mods/milestone/3), [E-P2](https://github.com/Ilia/pen-ep-mods/milestone/4), [E-P3](https://github.com/Ilia/pen-ep-mods/milestone/5), [E-P5](https://github.com/Ilia/pen-ep-mods/milestone/6) | PENluts cards, look reload without restarting and wider language support. Snap Focus planned for E-P1. |
| [**2.9**](https://github.com/Ilia/pen-ep-mods/milestone/7) | E-P1 | Auto ISO controls, interval shooting and more than six film looks. |
| [**3.0**](https://github.com/Ilia/pen-ep-mods/milestone/8) | E-P1 | Custom Fn actions, button and dial combinations, and a quick-access panel. |

[Project board](https://github.com/users/Ilia/projects/5) · [All milestones](https://github.com/Ilia/pen-ep-mods/milestones)

## Quick start

Choose your camera and follow its guide: [E-P1](https://github.com/Ilia/pen-ep-mods/blob/e-p1-v2.7-beta1/docs/flashing-e-p1.md) · [E-P2](docs/flashing-e-p2.md) · [E-P3](bodies/e-p3/NOTES.md).

## Rules (for contributors)

- **Stills only.** No movie features (recording limit, movie effects, bit rates).
- **One build per feature, each separate.** A build is a spec in `builds/<name>.json`; it writes only to
  `build/<name>/`. A new feature is a new spec, never an edit of a tested one. A tested build's spec pins its
  sha256, and `tools/make.py` refuses to produce anything else. Combining features is its own new spec, made only
  once each part has been tested alone.

### Emulator checks before card staging

For E-P1 `v26` and `v27`, use Node 24+ and complete the
[one-time setup](emulator/ep1-nostalgia-om.md#one-time-setup). Build `e-p1-v26`
first because later candidates use it as their reference.

For E-P2, E-P3 and E-P5, see the [model-specific checks](docs/specs/issue-166-pen-emulator-gates.md).
For E-PL8, see the [firmware emulator and candidate checks](emulator/epl8/README.md).
Use the staged card file only after `tools/make.py` succeeds.

Before staging or merging a firmware change, run the
[settings regression check](docs/specs/issue-212-pen-camera.md#test-a-feature) alongside the emulator checks.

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
- **Camera photos** from Wikimedia Commons, resized to 500 px wide:
  [E-P1](https://commons.wikimedia.org/wiki/File:Bfishadow_Olympus_E-P1.jpg) by Julien Min GONG (CC BY 2.0),
  [E-P2](https://commons.wikimedia.org/wiki/File:Olympus_E-P2.jpg) by Martin Taylor (CC BY 2.0),
  [E-P3](https://commons.wikimedia.org/wiki/File:Olympus_E-P3_001.JPG) by Frode Inge Helland (CC BY-SA 3.0),
  [E-P5](https://commons.wikimedia.org/wiki/File:Olympus_PEN_E-P5_Front_1.jpg) by Sacher Khoudari (public domain) and
  [E-PL8](https://commons.wikimedia.org/wiki/File:Olympus_E-PL8_with_Lumix_14mm_F2.5_lens.jpg) by 之乎 ([CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)).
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
the camera photos (CC BY / CC BY-SA / public domain).
