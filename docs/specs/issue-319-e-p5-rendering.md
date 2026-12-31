# E-P5: a common rendering path for twelve ART slots

**Use 1.V for the camera comparison.** The twelve defaults matched in 1.U,
but ART 1 II with added Soft Focus still produced a blend and selector
255 on capture. This ruled out the earlier image.

BODY 1.V is a control for the [twelve-slot rendering investigation](https://github.com/Ilia/pen-ep-mods/issues/319).
It keeps the native slot list and asks for Natural processing in every
slot. The emulator can compare the jobs the firmware submits, but cannot
tell whether the real image processor produces matching pixels. Run the
[camera comparison](../releases/e-p5-v27-neutral-test.md) before introducing
different recipes. The firmware bank comes first, then independent SD
overrides. Neither bank is part of this control.

## Why change the route?

On the E-PL8, identical tables did not eliminate outlines and exposure
differences. On E108 a preview-only experiment gave ART 2 the Natural
preview selector but the exposure still selected Soft Focus (`69`,
`0x7E44B6C0`). Merely replacing luminance tables also misses Grainy Film:
it can use the Natural curve under a different selector.

The E108 IDs are **100–109, 119 and 120**. Do not map the intervening IDs.
The diagnostic branches only at seven MAIN sites. It changes neither the
settings getter nor the lens, card or Fn drivers. It leaves stock tables
and the special processing passes available to other callers.

| Stock PC | Processing input |
|---|---|
| `7E3A8909` | Preview selection and optional mode output |
| `7E3A247C` | Display mode before the native overrides |
| `7E39F749` | MOV interval selector |
| `7E3A1E36` | Live white balance: Picture Mode 2, variant 0 |
| `7E3A22BC` | Colour packet byte 91 |
| `7E3CA366` | Clear Add Effects enable and four components in the preview copy, preserving variant |
| `7E2713F4` | Exposure copy after Custom resolution: bytes 17471 and 18147; clear effect bytes 18139–18144 before the second packet copy at `7E2725A1` |

The last site deliberately produces Natural records for both writers.
File order matters: the ART tags no longer identify the selection. Use
the original selection, before this translation, for a future per-shot
recipe selector. Do not read a later live selection during recording.
The 438 bytes at `7E12FE00` follow the end of the 1.T artwork
(`7E12FDD8`). BODY uses the usual `7E128010` string. This is a standalone
stock-based build. It does not combine the overlapping crop and film data.

## Builds: reproduce and rebuild

| Spec | SHA-256 of `E1089999.BIN` | State |
|---|---|---|
| `builds/e-p5-v27-neutral-effects.json` | `47b494cab25c412b7139b85d1b9c1b0dd50a87ba7364db00b476c966787f40f1` | 1.V built, emulator passed, camera pending |
| `builds/e-p5-v27-neutral.json` | `e1f781c6e8043b5b818110b4bb29a66666eba9b77f8c375a00d1bcbf5b25ea32` | 1.U built, superseded at `aa66bd9`; see that commit for its builder and commands |

From `board/319` with the pinned om-emu submodule initialised, Node
26.7.0 at `build/node/bin/node` and the MN10300 binutils in
`build/toolchain/bin`:

```sh
python3 -I tools/fetch.py e-p5
python3 -I tools/make.py builds/e-p5-v27-neutral-effects.json
image=build/e-p5-v27-neutral-effects/card/DCOLYMP/E1089999.BIN
python3 -I tools/oe.py check "$image"
python3 -I tools/oe.py unpack "$image"
```

To regenerate the manifest, use the unpacked stock image. No parent
mod is required. The builder checks MAIN and assembled code by SHA-256.
The packer checks the complete stock hash, overwritten bytes, empty
space, overlaps, all undeclared changes and the output hash.

```sh
python3 -I tools/oe.py unpack firmware/OLY_E_108_1800_0000_0000.BIN
notes='research_notes/E-P5 rendering'
python3 -I "$notes/build_neutral.py"
python3 -I "$notes/test_neutral.py"
python3 -I tools/make.py builds/e-p5-v27-neutral-effects.json
```

### Isolated replay

Use the frozen E108 replay from the local emulator research history
and om-emu `291b4ab96180655dbcd89f1fb5f1491a1bc18c8e`. This checkout
linked to that revision in the main worktree. Start with an empty lab.

```sh
mkdir -p build/lab/{third_party,build}
git archive 06f7ba8908b91ff85e997a0575091fb0a2b32682 emulator tools | tar -xf - -C build/lab
ln -s "$PWD/third_party/om-emu" build/lab/third_party/om-emu
ln -s "$PWD/firmware" build/lab/firmware
(cd build/lab && python3 -I emulator/gen_e108.py)
build/node/bin/node build/lab/emulator/check_pen.mjs 108 < build/E1089999/b0.bin
E108_STILLS_IMAGE="$image" nice build/node/bin/node --test \
  --test-name-pattern='stock installs the candidate' build/lab/emulator/e108/boot.test.mjs
build/node/bin/node --test --experimental-test-coverage --test-coverage-include='**/stock-jobs.mjs' \
  "$notes/stock-jobs.test.mjs"
nice build/node/bin/node "$notes/control.test.mjs"
nice build/node/bin/node "$notes/capture.test.mjs"
E108_NEUTRAL="$image" nice build/node/bin/node "$notes/routes.test.mjs"
E108_NEUTRAL="$image" nice build/node/bin/node "$notes/control.test.mjs"
E108_NEUTRAL="$image" nice build/node/bin/node "$notes/capture.test.mjs"
```

### What the tests observed

The packed image changed 494 declared bytes in MAIN and 498 bytes
in the container. All four blocks round-tripped. The frozen checks
passed for ART pages, chroma, peaking dispatch, windows, review,
EXIF, ADC and key sequences. All 14 boot, frame and live tests passed
in the first phase. The image-specific test passed again on 1.V:
installation over stock, damaged update rejection before writing and
four-block stock rollback. The focus tests cover the
request, update and stop protocol, not physical focus accuracy.

Stock selectors in menu order were `70 69 71 72 74 73 86 85 91 96 163 181`.
All twelve stock JPEG shutter windows reached their native selector.
For the last three, `stock-jobs.mjs` extends the frozen fixture with
the empty saturation histogram, IRQ 108 (`0x2800` or `0x5000` through
`0x9C000080`) and CPU 1 IMG output (`0x04000000` on IRQ 107).
These are hardware inputs, not computed pixels. The diagnostic runs
without those extensions. Stock Key Line and Watercolor each made 38
Y selections during the 4.5-second shutter window **including live
view**. On 1.V all twelve made two, both `3 / 0x7E448AC0`, after the
first Natural control made three.

Paired recording used separate cold runs for slots 1–6 and 7–12.
The stock first and repeat Natural traces have different Y call
counts. Compare like with like. Both candidate Natural first shots
matched the first control, and all twelve subsequent pairs matched
the repeat control. The latter trace hashes to
`e829de6e07ea528b7a536baf9e65c1e7f3b514f4bd4c6b880a9fb5d7b18c6a51`.
Checks cover the live interval, job counts and commands, live WB tuple,
RGB and Y selectors, all 512 curve bytes, matrix and flags, RAW event
order, TIFF writers, CMIO colour fields, actual FAT files, MakerNotes,
crop and resumed display. The encoders and scene statistics are modelled.
No physical colour, outlines, boot, playback or card result is implied.

### Settings

Run from the parent `code` directory. An identical stock and candidate
report is required at every checkpoint. There are no firmware-specific
setting changes. The expected transitions from idle are in
`settings.test.mjs`: Picture Mode 111, the two remembered cursor rows
262/295, variant row 363 where present, the first field of row 102 on
Diorama and aspect 271 for portrait. Fast boot also restores column
three of Picture Mode and aspect. Cancel in the Shooting Menu and
returning from portrait must reproduce the complete ART 5 report.
Live Control applies movement immediately; MENU there is not undo.

```sh
testfile='firmware-319/research_notes/E-P5 rendering/settings.test.mjs'
nice firmware/build/node/bin/node "$testfile"
nice firmware/build/node/bin/node "$testfile" --soft
E108_NEUTRAL=firmware-319/build/e-p5-v27-neutral-effects/card/DCOLYMP/E1089999.BIN \
  nice firmware/build/node/bin/node "$testfile"
E108_NEUTRAL=firmware-319/build/e-p5-v27-neutral-effects/card/DCOLYMP/E1089999.BIN \
  nice firmware/build/node/bin/node "$testfile" --soft
```

The guest formatter at `0x7E34CE45` produced all 821 five-field rows.
The script uses `firmware/camera/pen_camera.py snapshot` and `check`,
and independently checks the live and saved mode and variant, actual
aspect getter and effective display selector. All 19 stock/candidate
snapshot pairs were byte-identical, including the two restarts from
flash pages alone. Evidence is local under `build/reports/`.

The extra snapshot uses Pop Art II with Add Soft Focus. Stock changed
rows 111, 363, 364, 371, 395 and 398 from idle. Require the same saved
settings on 1.V. Both kept tags `6201` and `61C1` at 1, variant 2 and
mode 100 after release. Stock ran 37 blends over the shutter window,
1.U ran one, and 1.V ran zero. On 1.V all three first-shot Y calls
selected Natural, the recording queue completed both requests and the
writer got `[2,0,0,0]` for mode, variant, enable and Soft Focus.
Other combinations, the physical ART dial, movies, bracketing and
in-camera RAW editing are outside this single-exposure replay.

### Mutation and CRAP

From the notes folder use the two-worker command in `pyproject.toml`.
Both builders killed 226/228 (99.1%) each. The two survivors encode the
same UTF-16LE with an uppercase codec name and pack the fixed pointer
below `0x80000000` as signed instead of unsigned. Both are byte-equivalent.
All builder functions had full branch and statement coverage (maximum
CRAP 4; only the CLI wrapper was outside the unit tests). The seven
1.V assembly entries matched stock continuations for 256 mode bytes and
five variant values, including both preview output pointer cases
(10,240 comparisons). The route test caught 35/35 changes to bounds,
replacement values and the live effect address. All conditional edges
were exercised, maximum CRAP 6 (four bounds and the optional output).
The extra stock peripheral fixture caught 13/13 targeted changes,
with 100% Node branch and line coverage and maximum CRAP 5. No function
exceeded 30.
