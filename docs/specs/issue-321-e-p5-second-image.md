# E-P5: second image register window for Fn peaking

This is a host emulator change. It lets the native peaking job complete
and the firmware turn it off. The emulator does not draw the outlines.
The [peaking menu review](https://github.com/Ilia/pen-ep-mods/blob/cbf4973/docs/specs/issue-242-e-p5-peaking-review.md)
still applies to the colour conversion and missing sensitivity control.

## Failure and model

On Olympus 1.8, assign Fn to Peaking, leave MF Assist Off, start from
flash alone and press Fn for 100 ms. The unmodified stills lab stops
core 1 at `0x7E21123C` on a four-byte write to `0x9E000004`. Adding
plain register storage avoids the fault but produces error `0x12010002`
at `0x7E211064`: no interrupt completes the work.

The second kernel registers `0x7E208B56` for IRQ 107 at `0x7E23A0B5`.
The handler at `0x7E21151E` selects the register base using `0x8050`.
The observed second-core sequence is:

| Offset from `0x9E000000` | Operation |
|---|---|
| `0x4420`, `0x70` | Enable local completion (bit 0) and global output `0x04000000` |
| `0x40` | Submit `0x04000000` |
| `0x48` | Read global status and write `0x04000000` to acknowledge it |
| `0x4424` | Read local status and write 1 to acknowledge it |

`emulator/e108/image.mjs` gives each bank its own busy, mask and
status state. Either bank can hold IRQ 107 high. The firmware routes
the interrupt; the emulator does not call the guest handler directly.
Completion uses the existing one-millisecond lab delay, not a measured
hardware latency. The second bank rejects menu and recording starts,
unknown commands, short writes to start a job and overlapping starts.
Configuration writes use the normal lab store. No new device supports
pixel processing.

## Builds: reproduce and rebuild

No new camera image. These are the two fixtures for the replay:

| Input | SHA-256 | State |
|---|---|---|
| Olympus E108 1.8 | `cc59a4e13b3bf6c46405bd396975cb9c93a7634b7a4a36822259b1fc498b5cfd` | Stock |
| `builds/e-p5-v27-colours.json` | `fd9999ba2ceca801b3bf5ccdbdd419fc997a2a117a12438f931ca71a196c2799` | Rebuilt BODY 1.S menu experiment, unpinned, emulator only |

Main does not yet carry the stills harness. Commit `aa81832` imports
only its two unchanged image files from `06f7ba8`. Apply the changes
after `aa81832` when integrating with the harness. To reproduce the
isolated lab from this worktree, use an empty `build/lab`, the repo's
Node and MN10300 tools, and `om-emu` at `291b4ab96180655dbcd89f1fb5f1491a1bc18c8e`.
The lab used the existing checkout in `../firmware-205/third_party`.

```sh
mkdir -p build/lab/build build/lab/third_party
git archive a0cb6ac19526b07b31bb115d5d35cb5729a7fca1 tools emulator research_notes builds bodies |
  tar -xf - -C build/lab
ln -s "$PWD/../firmware/build/node" build/lab/build/node
ln -s "$PWD/../firmware/build/toolchain" build/lab/build/toolchain
ln -s "$PWD/../firmware/firmware" build/lab/firmware
ln -s "$PWD/../firmware-205/third_party/om-emu" build/lab/third_party/om-emu
cp emulator/e108/image{,.test}.mjs build/lab/emulator/e108/
cd build/lab
python3 -I tools/fetch.py e-p5
python3 -I emulator/gen_e108.py
python3 -I tools/oe.py unpack firmware/OLY_E_108_1800_0000_0000.BIN
python3 -I 'research_notes/E-P5 peaking/build_colours.py' builds/e-p5-v27-colours.json
python3 -I tools/make.py builds/e-p5-v27-colours.json
build/node/bin/node --test --test-concurrency=1 emulator/e108/{image,frames,peaking}.test.mjs
E108_STILLS_IMAGE="$PWD/build/e-p5-v27-colours/card/DCOLYMP/E1089999.BIN" \
  build/node/bin/node --test --test-concurrency=1 \
  --test-name-pattern='stock installs the candidate|stock reset copies|paired recording|Natural RAW and eight ART' \
  emulator/e108/{boot,recording,raw-capture}.test.mjs
```

The builder checks stock MAIN and the BODY 1.R parent. The regenerated
spec hashes to `988a6f50b473ef0a651dfe4fe95d15ef51e75b04e94d53f69013fc1076c5dcf8`.
Run heavy commands serially under the shared `heavy.sh` on the Mac mini.
From the parent code directory:

```sh
.pen-heavy-tools/heavy.sh firmware/build/node/bin/node --test \
  'firmware-321/research_notes/E-P5 peaking/button.test.mjs'
```

## Settings and live checks

The test takes genuine `getmodeinfo` reports, runs
`python3 -I firmware/camera/pen_camera.py snapshot e-p5` on each
and uses `check` both between images and against explicit transitions.
Each replay starts from English defaults. Expected changes:

* Highlight Peaking and cancel: none.
* Confirm and exit: only the first two fields of 47 (15132 → 572)
  and 572 (0 → 1). White (570) and MF Assist Off (571) stay unchanged.
* Restart from flash alone, fast and ordinary, then press Fn twice
  on each path: no further saved changes. Check all seven assignments,
  live and saved Natural (2), both variants (0) and the 4:3 getter (1).

All 18 reports contained all 821 rows. Both English baselines matched
the archived stock English snapshot. Nine stock/draft comparisons and
16 within-image transitions matched, including the two settled states
after the button presses on both startup paths.

The four replays each delivered White (2) to `0x7E70202A`, then 12
core 1 submissions with both acknowledgements in the first 1,200 ms.
With the idle report between presses, one more job finished before
the controller received Off (0). Stock started this job at 4,732.9 ms
and received Off at 4,752.2 ms on fast startup. The test requires this
ordering and no submissions after Off. On return to live view the last
100 ms contained at least two video buffers. Neither run added firmware
errors, refused accesses or core faults.

This closes the emulator gap for the assigned button with White and
MF Assist Off. Red and Yellow still request Black in the menu experiment.
Colour rendering and level selection need firmware work. Verify the
actual outlines, sensitivity and interaction with shooting on hardware.

## Quality

The native updater installed the exact experiment, restored stock
and rejected damaged input before writing. Stock reset started both
kernels. The stock capture series preserved Natural RAW and eight
ART RAW+JPEG pairs (17 files), including the descriptions and every
earlier file. The paired-writer and review-pause checks also passed.
All four stock peaking routine tests passed, including both ISP
parameter passes and the signed blend weights.

The two new unit cases failed against the original device. With the
second bank, all seven image and three frame tests passed. Node reported
100% line, branch and function coverage for `image.mjs`. StrykerJS
10.2.0 with two workers and `node --test emulator/e108/image.test.mjs`
killed 167 of 168 mutants (99.40%). The sole survivor reverses the
face detector ticket counter. Only equality with the current ticket
is observed, so counting down invalidates stale callbacks identically.
At full coverage CRAP equals cyclomatic complexity: maximum 8 in
the face write handler, 7 in the image write handler, none above 30.
