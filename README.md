# pen-ep-mods

Custom firmware builds for the **Olympus PEN E-P1, E-P2 and E-P3**: **Disable IBIS** for bodies with a broken image
stabilizer, **film looks** (E-P3, E-P1) and **focus peaking** (E-P1). Disable IBIS and the E-P3 film looks are a port of
[EPM2Mod](https://github.com/cfu288/EPM2Mod) (E-PM2) to the E-P line; the E-P1 film looks are
[ep1-film-mod](https://github.com/MrJoshMurray/ep1-film-mod)'s.

> [!CAUTION]
> **Experimental, unofficial firmware. It can brick your camera.** Olympus and OM Digital Solutions did not make or
> check it and are not connected with it. No firmware is published here: you download the official file and build
> the modified one yourself. Use it at your own risk.

## Builds

| Body | Build | What it does | Evidence | Flashed on a camera |
|---|---|---|---|---|
| E-P1 (fw 1.4) | `e-p1-no-ibis-v15` | Stabilizer off at start-up; FIRMWARE shows BODY 1.5 | Byte for byte the file [ep1-no-ibis-mod](https://github.com/MrJoshMurray/ep1-no-ibis-mod) booted on one E-P1 | yes: by that project, and by this project on a second E-P1 (2026-12-04) |
| E-P1 (fw 1.4) | `e-p1-no-ibis-peaking-v20` | Everything in `e-p1-no-ibis-v15`, plus **focus peaking** in manual focus: in-focus edges of the live view are marked in red, yellow or white. A new row **PEAKING** in Custom Menu A (after MF ASSIST) turns it off or picks the colour (OFF / R:RED / Ye:YELLOW / W:WHITE). FIRMWARE shows BODY 2.0. Overwrites three English menu texts the E-P1 does not use (EYEPIECE SHUTTER, DIAL MENU, DIAL S) | new code on the camera only: there is no emulator for this generation ([research notes](<research_notes/E-P1 focus peaking/README.md>)) | yes, by this project on one E-P1 (2026-12-05), as the same build labelled BODY 1.H |
| E-P1 (fw 1.4) | `e-p1-no-ibis-peaking-films-v21` | Everything in `e-p1-no-ibis-peaking-v20`, plus the six film looks of [ep1-film-mod](https://github.com/MrJoshMurray/ep1-film-mod) in the ART slots: LEICA M, PRO-MIST, ORANGE & TEAL, EVERYTHING, TRI-X 400, CINE 800. FIRMWARE shows BODY 2.1 | checks 1–2; the film edits rebuild ep1-film-mod's camera-tested BODY 1.9 file byte for byte and touch no byte of v20 | yes, by this project on one E-P1 (2026-12-05): the looks work; the ART 6 (CINE 800) preview staggers, being studied |
| E-P1 (fw 1.4) | `e-p1-no-ibis-peaking-films-v22` | `e-p1-no-ibis-peaking-films-v21` with a smooth ART 6 (CINE 800) preview: its live view uses the uncapped Pop Art path, so the preview has no vignette; photos keep it. FIRMWARE shows BODY 2.2. **The recommended E-P1 build** | checks 1–2; 2 table bytes against v21 | yes, by this project on one E-P1 (2026-12-05) |
| E-P2 (fw 1.3) | `e-p2-no-ibis-v14` | Stabilizer off at start-up; FIRMWARE shows BODY 1.4 | checks 1–2 (no emulator for this generation) | yes, by this project on one E-P2 (2026-12-04) |
| E-P3 (fw 1.6) | `e-p3-no-ibis-v17` | Stabilizer off: EPM2Mod's two edits; FIRMWARE shows BODY 1.7 | checks 1–3, emulator 10/10 | yes, by this project on one E-P3 (2026-12-04) |
| E-P3 (fw 1.6) | `e-p3-no-ibis-portra-v18` | Everything in `e-p3-no-ibis-v17`, plus art filter Cross Process becomes a Portra 400 look, named Portra 400 in the menu; FIRMWARE shows BODY 1.8 | checks 1–3, emulator 10/10 | yes, by this project on one E-P3 (2026-12-04); the look is still being checked |
| E-P3 (fw 1.6) | `e-p3-no-ibis-portra-v19` | Everything in v18, plus the Image Stabilizer menu row grayed out; FIRMWARE shows BODY 1.9 | checks 1–3, emulator 10/10 | no |
| E-P3 (fw 1.6) | `e-p3-no-ibis-films-v110` | Everything in v19, plus Light Tone becomes Tri-X (black and white) and Pale & Light Color becomes Velvia; FIRMWARE shows BODY 1.10 | checks 1–3, emulator 10/10 | no |

Checks: **1** the file differs from stock only at the edits and checksums, and independent container code gives the
same bytes; **2** disassembly of every edited site against the E-PM2, where EPM2Mod's edits are camera-tested;
**3** the firmware booted and updated in [om-emu](https://github.com/cfu288/om-emu) (E-P3 only). Details and camera
test steps per body: `bodies/<body>/NOTES.md`.

## Tested on cameras

As of 2026-12-05. "Tested" means flashed on a real camera; the emulator does not count.

| Camera | Build | Tested on a camera? | By whom, and what |
|---|---|---|---|
| **E-P1** | `e-p1-no-ibis-v15` | **Yes, two cameras** | **This project, 2026-12-04:** one E-P1 on stock BODY 1.4, no lens; the card update (OK held at power-on) ran to the end; FIRMWARE shows BODY 1.5; the red IS icon no longer blinks; start-up is faster; photos are sharp. The stabilizer menu still lists its settings, but they have no effect. Going back to stock is still untested. **Earlier:** [MrJoshMurray](https://github.com/MrJoshMurray/ep1-no-ibis-mod), on an E-P1 with a broken stabilizer: the card update ran, FIRMWARE showed BODY 1.5, the red IS icon stopped blinking. Start-up only: shooting, the stabilizer menu and going back to stock were not tested. Our build is the same file byte for byte |
| **E-P1** | `e-p1-no-ibis-peaking-v20` | **Yes, one camera** | **This project, 2026-12-05:** the same E-P1, built up in stages (overlay, frame read, edge marks, colours, menu row), each flashed and checked. In MF live view, edges in focus are marked and out-of-focus areas are not; red, yellow and white work; the PEAKING row shows R / Ye / W, its pop-up lists OFF / R:RED / Ye:YELLOW / W:WHITE, OFF hides the marks, the choice is kept after power-off, and the other menus work. Tested in daylight; a dim-light test is still to do. The tested file was labelled BODY 1.H; `v20` differs from it only in the version label (2.0) |
| **E-P1** | `e-p1-no-ibis-peaking-films-v22` | **Yes, one camera** | **This project, 2026-12-05:** v21 (focus peaking plus ep1-film-mod's six ART looks) showed all six looks; ART 6 staggered in the preview because the firmware caps Pin Hole's preview at about 5 fps and applies the vignette on the CPU. v22 gives ART 6 the uncapped preview path: smooth, and photos keep the vignette |
| **E-P2** | `e-p2-no-ibis-v14` | **Yes, one camera** | **This project, 2026-12-04:** one E-P2 with a broken stabilizer, first updated from BODY 1.0 to stock 1.3 by the card updater, then this file the same way. FIRMWARE shows BODY 1.4; the red IS icon no longer blinks; photos are sharp. The first camera run of the E-P2 stabilizer edit (no emulator exists for this generation). Going back to stock is still untested |
| **E-P3** | `e-p3-no-ibis-v17` | **Yes, one camera** | **This project, 2026-12-04:** one E-P3 with a broken stabilizer, first updated from BODY 1.2 to stock 1.6 by the card updater, then this file the same way. FIRMWARE shows BODY 1.7; the red IS icon no longer blinks; photos are sharp; no sound at start-up any more. Going back to stock is still untested |
| E-P3 | `e-p3-no-ibis-portra-v18` | **Yes, one camera (in progress)** | **This project, 2026-12-04:** flashed on the same E-P3 over v17. FIRMWARE shows BODY 1.8; the red IS icon no longer blinks; the ART menu shows Portra 400. Whether the look is right is still being checked |
| E-P3 | `e-p3-no-ibis-portra-v19` | **No** | Emulator only. v18 plus one byte of menu data; the emulator does not draw menus, so the grayed row is checked on the camera |
| E-P3 | `e-p3-no-ibis-films-v110` | **No** | Emulator only. v19 plus two film looks; how they look can only be judged on a camera |
| E-PM2 (reference) | EPM2Mod's `no-ibis` and `film-portra-xp` | Yes, by EPM2Mod | The edits and film method these builds port; tested on E-PM2 bodies by EPM2Mod's owner and a reporter |

This project has flashed three cameras so far: one each of the E-P1, E-P2 and E-P3. Camera results go in each body's test log
(`bodies/<body>/NOTES.md`); please report yours in an issue, with the build name and sha256.

## Quick start

Python 3.9+, macOS or Linux. Nothing else is needed to build.

```sh
git clone https://github.com/Ilia/pen-ep-mods && cd pen-ep-mods
python3 -I tools/fetch.py                            # official firmware into firmware/, sha256 checked
python3 -I tools/make.py builds/e-p1-no-ibis-v15.json  # -> build/e-p1-no-ibis-v15/card/DCOLYMP/E0689999.BIN
```

`make.py` checks the stock file's sha256, every expected byte, the block layout and checksums, and (for a pinned
build) that the result is the tested file. It writes nothing else.

**Flashing** (the steps used on the tested E-P1; same updater code on the E-P2 and E-P3):

1. Charge the battery fully. Format the card in the camera.
2. Flash the **unmodified** stock file first, the same way, to check the card updater on your body.
3. Make a folder `DCOLYMP` at the top of the card and copy the built `E0xx9999.BIN` into it, alone.
4. Card in, camera off. Hold **OK**, switch on, release OK. The screen stays black and the lamp comes on.
   Do not switch off or open a cover. When the lamp blinks (a few minutes), switch off and on.
5. Check MENU → Setup → FIRMWARE, then follow the camera test in `bodies/<body>/NOTES.md`.

**Going back:** the stock file, same steps. On the E-P3 the emulator ran this to the end; on a camera it is not
yet tested on any of these bodies. A body with no stabilizer (all no-IBIS builds) skips the stabilizer step of the
update.

Only for a body whose stabilizer is broken: a no-IBIS build gives a working body no stabilization.

## What's next

[TODO.md](TODO.md): open camera tests, and features seen in other Olympus mods (focus peaking, more aspect
ratios, a picture-in-picture magnifier, film looks for the E-P1 and E-P2, and more), with their sources and a size
estimate.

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
| `emulator/` | The E-P3 in om-emu's boot lab (check 3): `check_e085.py` runs every check; `boot-e085.mjs` the runs |
| `research_notes/`, `reports/` | Research on public Olympus firmware work (2026-12-04) |
| `firmware/` | Stock BINs (git-ignored), `SHA256SUMS` tracked |
| `build/` | Decoded blocks, one folder per build (`build/<name>/card/DCOLYMP/`), the toolchain and Node (git-ignored) |
| `third_party/EPM2Mod` | Reference: docs, specs (submodule) |
| `third_party/om-emu` | The emulator, EPM2Mod's fork at its pinned commit, unchanged (submodule) |

```sh
git submodule update --init          # only for checks 2–3 and the film port; not --recursive (EPM2Mod's binutils is huge)
python3 -I tools/fetch.py            # all five bodies
python3 -I tools/oe.py check firmware/*.BIN
python3 -I tools/no_ibis_sites.py firmware/*.BIN
python3 -I tools/make.py builds/e-p3-no-ibis-v17.json  # -> build/e-p3-no-ibis-v17/card/DCOLYMP/E0859999.BIN
python3 -I tools/make.py builds/e-p3-no-ibis-portra-v18.json builds/e-p3-no-ibis-portra-v19.json builds/e-p3-no-ibis-films-v110.json
python3 -I tools/make.py builds/e-p2-no-ibis-v14.json builds/e-p1-no-ibis-v15.json
python3 -I tools/check_no_ibis_v.py                  # check 2 for the E-P1 and E-P2 builds
```

Check 2 needs GNU binutils for `mn10300-elf` in `build/toolchain` (binutils 2.43.1, `configure --target=mn10300-elf
--with-system-zlib --without-zstd --disable-nls --disable-werror --disable-gdb --disable-sim`). Check 3 needs Node 26
(arm64) in `build/node` and the decoded blocks (`tools/oe.py unpack` for E101 and E085):

```sh
python3 -I tools/compare_dis.py
python3 -I emulator/check_e085.py        # 10 checks, about 3 minutes (default: the no-ibis build)
python3 -I emulator/check_e085.py build/e-p3-no-ibis-portra-v18/card/DCOLYMP/E0859999.BIN
```

## Bodies

| Body | Code | Stock fw | TruePic | Main code | Card file (inferred) | Builds |
|---|---|---|---|---|---|---|
| E-P1 | E068 | 1.4 | V | 5.2 MB @ 0x40060000 | `DCOLYMP/E0689999.BIN` | `e-p1-no-ibis-v15` (edit 1 + BODY 1.5 marker): byte for byte the file camera-tested by MrJoshMurray/ep1-no-ibis-mod; pinned; camera-tested by this project too. `e-p1-no-ibis-peaking-v20`: v15 plus focus peaking and its menu row, camera-tested |
| E-P2 | E070 | 1.3 | V | 5.3 MB @ 0x40060000 | `DCOLYMP/E0709999.BIN` | `e-p2-no-ibis-v14`: checks 1–2 pass, camera-tested |
| E-P3 | E085 | 1.6 | VI | 14.0 MB @ 0x402C0000 | `DCOLYMP/E0859999.BIN` | `e-p3-no-ibis-v17`: checks 1–3 pass, camera-tested; `e-p3-no-ibis-portra-v18`: checks 1–3 pass, flashed; look being checked |
| E-PL3 | E086 | 1.6 | VI | reference (E-P3 sibling) | | both edits found |
| E-PM2 | E101 | 1.6 | VI | reference (EPM2Mod's base) | `DCOLYMP/E1019999.BIN` | the original patch |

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
- **[fenykl](https://github.com/atx/fenykl)** by atx: a mod loader for the E-M10 Mark II: a small firmware patch that loads
  plugins from the SD card. It is the model for running new code on these bodies; its "focus meter" (a contrast bar) is
  a focus aid that needs no edge detection.
- **GNU binutils** (`mn10300-elf` objdump), and mutmut, coverage and radon for the test checks.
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
look data (CC BY-SA 4.0, from spektrafilm via EPM2Mod) and the om-emu-derived emulator files.
