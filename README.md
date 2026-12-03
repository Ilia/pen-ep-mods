# pen-ep-mods

Custom firmware builds for the **Olympus PEN E-P1, E-P2 and E-P3**: **Disable IBIS** for bodies with a broken image
stabilizer, and **film looks**. A port of [EPM2Mod](https://github.com/cfu288/EPM2Mod) (E-PM2) to the E-P line.

> [!CAUTION]
> **Experimental, unofficial firmware. It can brick your camera.** Olympus and OM Digital Solutions did not make or
> check it and are not connected with it. No firmware is published here: you download the official file and build
> the modified one yourself. Use it at your own risk.

## Builds

| Body | Build | What it does | Evidence | Flashed on a camera |
|---|---|---|---|---|
| E-P1 (fw 1.4) | `e-p1-no-ibis-v15` | Stabilizer off at start-up; FIRMWARE shows BODY 1.5 | Byte for byte the file [ep1-no-ibis-mod](https://github.com/MrJoshMurray/ep1-no-ibis-mod) booted on one E-P1 | yes, by that project (start-up only) |
| E-P1 (fw 1.4) | `e-p1-no-ibis` | Stabilizer off, no marker | checks 1–2 | no |
| E-P2 (fw 1.3) | `e-p2-no-ibis` | Stabilizer off at start-up | checks 1–2 (no emulator for this generation) | no |
| E-P3 (fw 1.6) | `e-p3-no-ibis` | Stabilizer off: EPM2Mod's two edits | checks 1–3, emulator 10/10 | no |
| E-P3 (fw 1.6) | `e-p3-film-portra-xp` | Art filter Cross Process I becomes a Portra 400 look | checks 1–3, emulator 10/10 | no |

Checks: **1** the file differs from stock only at the edits and checksums, and independent container code gives the
same bytes; **2** disassembly of every edited site against the E-PM2, where EPM2Mod's edits are camera-tested;
**3** the firmware booted and updated in [om-emu](https://github.com/cfu288/om-emu) (E-P3 only). Details and camera
test steps per body: `bodies/<body>/NOTES.md`.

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
| `tools/port_film_xp.py` | Writes `builds/e-p3-film-portra-xp.json` from EPM2Mod's camera-tested E-PM2 film build |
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
python3 -I tools/make.py builds/e-p3-no-ibis.json   # -> build/e-p3-no-ibis/card/DCOLYMP/E0859999.BIN
python3 -I tools/make.py builds/e-p3-film-portra-xp.json
python3 -I tools/make.py builds/e-p2-no-ibis.json builds/e-p1-no-ibis.json builds/e-p1-no-ibis-v15.json
python3 -I tools/check_no_ibis_v.py                  # check 2 for the E-P1 and E-P2 builds
```

Check 2 needs GNU binutils for `mn10300-elf` in `build/toolchain` (binutils 2.43.1, `configure --target=mn10300-elf
--with-system-zlib --without-zstd --disable-nls --disable-werror --disable-gdb --disable-sim`). Check 3 needs Node 26
(arm64) in `build/node` and the decoded blocks (`tools/oe.py unpack` for E101 and E085):

```sh
python3 -I tools/compare_dis.py
python3 -I emulator/check_e085.py        # 10 checks, about 3 minutes (default: the no-ibis build)
python3 -I emulator/check_e085.py build/e-p3-film-portra-xp/OLY_E_085_1600_0000_0000.BIN
```

## Bodies

| Body | Code | Stock fw | TruePic | Main code | Card file (inferred) | Builds |
|---|---|---|---|---|---|---|
| E-P1 | E068 | 1.4 | V | 5.2 MB @ 0x40060000 | `DCOLYMP/E0689999.BIN` | `e-p1-no-ibis-v15` (edit 1 + BODY 1.5 marker): byte for byte the file camera-tested by MrJoshMurray/ep1-no-ibis-mod; pinned. `e-p1-no-ibis` (edit 1 only): checks 1–2 pass |
| E-P2 | E070 | 1.3 | V | 5.3 MB @ 0x40060000 | `DCOLYMP/E0709999.BIN` | `e-p2-no-ibis` (edit 1 only): checks 1–2 pass, no emulator; not flashed |
| E-P3 | E085 | 1.6 | VI | 14.0 MB @ 0x402C0000 | `DCOLYMP/E0859999.BIN` | `e-p3-no-ibis`: checks 1–3 pass; `e-p3-film-portra-xp`: checks pass; neither flashed |
| E-PL3 | E086 | 1.6 | VI | reference (E-P3 sibling, fenykl target) | | both edits found |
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

## Licence

MIT ([LICENSE](LICENSE)), except the material listed in [NOTICE.md](NOTICE.md): Olympus firmware facts, the film
look data (CC BY-SA 4.0, from spektrafilm via EPM2Mod) and the om-emu-derived emulator files.
