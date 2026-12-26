# PEN emulator checks before card staging

Host tooling for [E-P2, E-P3 and E-P5 emulator checks](https://github.com/Ilia/pen-ep-mods/issues/166).
No firmware patches or new build specs. See also the [separate E-P1 lab](../../emulator/ep1-nostalgia-om.md).

## Run

From the repository root, install Node 26 at `build/node/bin/node` (a symlink to
the executable works). Use the pinned submodule, not the E-P1 lab's fork.

```sh
git submodule update --init -- third_party/om-emu
python3 -I tools/fetch.py e-p2 e-p3 e-p5
nice -n 10 python3 -I tools/make.py --check builds/e-p2-no-ibis-v14.json builds/e-p3-no-ibis-v17.json builds/e-p5-v28-noop.json
```

`make.py` now skips emulation for a matching pinned image unless you pass `--check`.
For unpinned builds and explicit checks it dispatches on the stock file's code, including renamed specs.
After the byte and pin checks, it removes the previous generated card file, pipes
the candidate's decoded MAIN directly to `emulator/check_pen.mjs`, and for E085
runs `emulator/check_e085.py` on a private snapshot of the complete candidate.
The emulator processes run serially at nice 15. Pass multiple specs in one invocation
to keep one emulator active. A missing dependency, unexpected result or nonzero
exit prevents staging. The non-card BIN remains available to diagnose the failure.

## What is observed

`third_party/om-emu` at `291b4ab96180655dbcd89f1fb5f1491a1bc18c8e` executes the
candidate code with synthetic RAM and stack, bounded to five million instructions
per case. These are version-specific regression expectations. Update the fixture
with evidence when an intentional change affects a checked path.

| Body | Entry and observation |
|---|---|
| E-P2 1.3 (E070) | `0x6f373b41` to `0x6f373bc6`: setting IDs 175, 401, 431 return tags 9481, 30c1, 3151 (hex). `0x6f59364c`: serialize a marker at record +1384. |
| E-P3 1.6 (E085) | `0x6e85e302` to `0x6e85e325`: IDs 169, 392, 425 yield 9481, 3081, 3151 before the parameter service. `0x6e8d7b5d`: serialize a marker at +1448. |
| E-P5 1.8 (E108) | `0x7eb28d11` to `0x7eb2903f`: check GUI reads, selection, page index, visible resources and highlights for 13 full-list and six sparse selections. `0x7e229ff0`: modes 69 and 70 return two distinct six-pointer chroma sets. `0x7e796d0f`: with colour available and no restriction, operations 1 and 2 dispatch to controller slots +212 and +208 with the expected arguments. |

Both EXIF paths must return with the stack restored and write a little-endian
TIFF with exactly one IFD0 ImageDescription, ASCII count 32 and all marker bytes.
The setting checks exercise menu lookups, not interactive navigation. E-P3 additionally
runs the ten boot/updater checks including corrupt input, flash comparison and the
stock rollback path. With the stabiliser enabled the expected stop is WRITE_BURE,
not a completed update.

The E-P5 page fixture models empty GUI buffers and default settings. Its cases
come from [ep5-fw-reverse at 7002131](https://github.com/thrains0220-byte/ep5-fw-reverse/blob/70021316a860df608ce4e19b1805e9c4a13690ee/tools/ep5_art_render_probe.c).
Separately reproduced `python3 tools/validate_art_render_probe.py` there with
`cmdada/em10-fw` at `6adb3bef36239859ae3fcd94b0dbb7db6de6ffa1` in `external/em10-fw`
and stock decoded MAIN as `data/ep5-decoded/00_0100_402c0020.decoded.bin`
(SHA-256 `dfe255e4d5a43329712c1fdfd6861ee1f3ef54a268b6096628bf045d8cc590df`).
All 19 stock cases passed including notification and text delivery to modeled
services. The build gate stops before notification; neither external repo is needed
to build. No claim about physical rendering, image colour, peaking pixels,
lens/sensor behaviour, SD writes or hardware recovery.

## Independent controls

```sh
python3 -I tools/test_tools.py Make
python3 -I emulator/test_e085.py
python3 -I tools/oe.py unpack firmware/OLY_E_070_*.BIN firmware/OLY_E_085_*.BIN firmware/OLY_E_108_*.BIN
nice -n 15 build/node/bin/node --test --test-concurrency=1 emulator/check_pen.test.mjs
```

The local controls alter only in-memory copies of extracted stock. Firmware and
generated card trees stay local.

## Builds: reproduce and rebuild

The commands under **Run** replay these existing, unchanged specs. The build
inputs are the stock BINs and the ops already in each JSON. This host change
does not generate any of the specs. The checks below passed on 22 December 2026;
each staged file matched its pin. No new camera result.

| Spec under `builds/` | Staged SHA-256 | Host result |
|---|---|---|
| `e-p2-no-ibis-v14.json` | `272004208976f0a276ee604bf99357184b5a53623e0b146525eb15e209627e9c` | 3 setting lookups, 1 EXIF |
| `e-p3-no-ibis-v17.json` | `f704fd5e9f262d8bc9a305f8e71205030f99892a11fefd77b02da8ecb5dfe464` | 3 setting lookups, 1 EXIF, 10 boot/updater |
| `e-p5-v28-noop.json` | `b207e93a35b264039192408a9d3510b4476d4f85ac613efad36f1531cfbaa745` | 19 ART pages, 2 chroma selections, 2 peaking dispatches |
