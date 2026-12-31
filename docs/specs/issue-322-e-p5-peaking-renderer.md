# E-P5 live peaking: colour and sensitivity experiment

**Emulator only, still in progress.** BODY 1.Z selects all twelve
combinations and uploads distinct response curves. It changes the
second blend input on supplied grey test data. The real input format,
visible colours, edge density and hardware timing remain unverified.
The E108 emulator completes image jobs without producing their pixels.
Do not treat this image as a camera candidate.

The first attempt failed at the live effect selector.
Setting Red High (11) requested White (2) at `0x7E70202A`, but the
display chose Black (189). The second input sentinel `0xC0666666`
was unchanged. A third conversion at `0x7E3AA605` reads the setting
independently of the button and MF Assist.

## Builds: reproduce and rebuild

| Spec | Firmware SHA-256 | State |
|---|---|---|
| Olympus E108 1.8 | `cc59a4e13b3bf6c46405bd396975cb9c93a7634b7a4a36822259b1fc498b5cfd` | Stock |
| `builds/e-p5-v27-colours.json` at `a0cb6ac` | `fd9999ba2ceca801b3bf5ccdbdd419fc997a2a117a12438f931ca71a196c2799` | Unpinned menu control, BODY 1.S |
| `builds/e-p5-v27-edges.json` at `b58ed04` | `05e48972ed2b1f54f032e3808a71362d2b5de6b1bb71eda036ef281cd80ce8f5` | Unpinned, superseded; failed live routing |
| `builds/e-p5-v27-edges.json` on `board/322` | `37bf60e36983375cdf19e5cc7ecbb8d9fefafffb477ce1efb1bff131c22e0a38` | Built, unpinned, emulator only |

Use the [second image window lab](https://github.com/Ilia/pen-ep-mods/blob/13db04c/docs/specs/issue-321-e-p5-second-image.md).
From this worktree, with an empty `build/lab`, the local MN10300 tools,
Node and `om-emu` at `291b4ab96180655dbcd89f1fb5f1491a1bc18c8e`:

```sh
mkdir -p build/lab/build build/lab/third_party
git archive a0cb6ac19526b07b31bb115d5d35cb5729a7fca1 tools emulator research_notes builds bodies |
  tar -xf - -C build/lab
git archive 13db04c emulator/e108/image.mjs emulator/e108/image.test.mjs |
  tar -xf - -C build/lab
ln -s "$PWD/../firmware/build/node" build/lab/build/node
ln -s "$PWD/../firmware/build/toolchain" build/lab/build/toolchain
ln -s "$PWD/../firmware/firmware" build/lab/firmware
ln -s "$PWD/../firmware-205/third_party/om-emu" build/lab/third_party/om-emu
cd build/lab
python3 -I tools/fetch.py e-p5
python3 -I emulator/gen_e108.py
python3 -I tools/oe.py unpack firmware/OLY_E_108_1800_0000_0000.BIN
python3 -I 'research_notes/E-P5 peaking/build_colours.py' builds/e-p5-v27-colours.json
../../../.pen-heavy-tools/heavy.sh python3 -I tools/make.py builds/e-p5-v27-colours.json
python3 -I '../../research_notes/E-P5 peaking/build_edges.py'
python3 -I '../../research_notes/E-P5 peaking/test_edges.py'
../../../.pen-heavy-tools/heavy.sh python3 -I tools/make.py ../../builds/e-p5-v27-edges.json
```

Skip the builder when reproducing firmware from a saved manifest.
The builder checks the full MAIN and BODY 1.R manifest digests, links
the hooks and checks their space before emitting the spec. The current
spec hashes to `fb9989a09b169e6d46eb21f2f4776b39c311494f5a4d5a662c970f02e34876c6`.
The two BODY 1.Z builds have the same display label. Identify them by
digest. Neither contains the BODY 1.Y film bank or SD loader.

## Native job and patch

Setting 570 (`E341`, current byte `0x6042E4CD`) stores one combination.
The order within each group is White, Black, Red, Yellow. Values 1–4
are Normal, 5–8 Low and 9–12 High. Normal uses the plain colour names,
including the original two menu records. The ten additional names are
English. MF Assist (571) and the assigned action (572) retain their
own controls. No spare setting or extra persistent bank is required.

| Consumer | What changed |
|---|---|
| `0x7E9FC17F`, `0x7EA07544` | Fn and enabled MF Assist use request 2 except Black (1); invalid values fall back to Black. Disabled assist still sends 0. |
| `0x7E3AA605` | Live view maps the same groups to 201/202 and hence effects 188/189. |
| `0x7E213DA2` | Substitute only the two pass-12 pointers during upload, after the cache. The original pointers remain intact. |
| `0x7E407774` | Inspect the completed descriptor before submission. Only effect 188, a Red/Yellow selection and all ten observed words allow a mask write. |
| `0x7EA238F3` | Resolve private IDs `0x7000–0x7009`; other labels follow the native lookup. |

In the observed 640×480 job, the base pass reads `0xB5E08880` and
writes `0xB5A31400`. Its White and Black curves at `0x7E44F8C0`
and `0x7E44FAC0` remain stock. The other pass reads `0xB5BBA900`
and writes `0xB58A7F00`. The blend reads both results and writes back
to the first. Its signed weight word at `0x9C00013C` is `0x08000800`
or `0xF8000800`. The next job returns to `0xB5E08880`.

The second pass uploads 256 halfword samples to 32-bit registers at
`0x9C005400–0x9C0057FC`. Normal keeps `0x7E4500C0` and the reversed
`0x7E4502C0`. On the increasing axis the first nonzero sample is
45 at Low, 31 at Normal and 17 at High. Low and High move the stock
ramp by 14 indices, clamping its ends. These are curve indices, not
calibrated scene contrast or autofocus thresholds.

The blend spans 2,560 bytes per row for 480 rows. The experiment
treats each four-byte group as RGBX, changing only equal nonzero first
three bytes. Red clears bytes 1 and 2, Yellow clears byte 2. Both
preserve byte 3. The interval is `[0xB58A7F00, 0xB59D3F00)`.
This tests a hypothesis. The firmware prints `ucBit` and `ucMode`
for bytes 36 and 37; the peaking job sets 16 and 3. The diagnostic
at `0x7E3B7ABD` names 0, 1 and 2 as YC, Bayer and RGB, respectively,
and does **not** identify 3. A four-byte stride is insufficient
evidence of RGBX. The stock data could be multi-byte components.
The guard skips other layouts; those may still show White.

## Regression results

Run from the parent code directory with the lab present:

```sh
MUTATE_EDGES=1 .pen-heavy-tools/heavy.sh firmware/build/node/bin/node --test \
  'firmware-322/research_notes/E-P5 peaking/guest.test.mjs'
.pen-heavy-tools/heavy.sh firmware/build/node/bin/node --test \
  'firmware-322/research_notes/E-P5 peaking/replay.test.mjs'
```

The replays ran in groups using `--test-name-pattern`. Each image
starts from defaults and uses the same inputs. The test calls the
native idle `getmodeinfo` formatter and uses `python3 -I
firmware/camera/pen_camera.py snapshot e-p5` then `check --expect`.
All 90 reports had 821 rows. All 60 comparisons with stock and 87
within-image checks matched. Expected and observed:

* English idle and cancelling each picker changed nothing. Enabling
  assist first changed only the first two fields of 571 and 572
  from 0 to 1. With Fn already assigned, enabling or disabling it
  changed only 571. Assignment itself changed 47 from 15132 to 572
  and 572 from 0 to 1 in those two fields.
* Eleven confirmations affected only the first two fields of 570,
  wrapping at 2 on stock and 4 on the menu draft, reaching 12 on
  this build. In the opposite order all ten new label pointers were
  read. Returning to White and Off restored the assigned baseline.
* One writer boot received full banks. Two fresh machines received
  only its flash pages. Ordinary startup retained the confirmed rows.
  Fast startup also copied the selections into field three of 570
  and 571. Saved and live Picture Mode stayed Natural (2), variants
  stayed 0 and aspect stayed 4:3 (1). No extra row changed.
* The Fn test independently supplies each valid current byte after
  both flash-only starts. Each 700 ms On interval yielded seven
  completed second-window jobs and seven blends. Off stopped jobs
  and video continued rotating. All 168 candidate uploads matched
  all 256 samples. Injecting `0xC0666666` at the second input gave
  `0xC0000066` for Red and `0xC0006666` for Yellow. The sparse
  fixture took 8.16–8.86 ms of emulator time per colour pass. This
  is not a hardware timing estimate.
* A separate menu-driven test selected RAW+JPEG and assigned Fn.
  Two Down presses selected White on stock and Red on the other
  images. Fn On and capture changed no settings. Both extra `113/1d`
  requests at half-press and release got success replies. No blend
  ran between full press and half release. The emulator produced
  identical files across all three images: ORF `d9961d30946b2ce35e06859ec66c57a39b9c1a26b1b8b1279fadefd39393b060`,
  JPEG `ef2731b943b52949432d9b58a7373b070d68b1ebfa5dc44917ecc5a113fbf384`.
  This covers the emulated writers and metadata, not real saved pixels.

From `build/lab`, the 14 stock image, frame and peaking tests passed.
The four peaking routines also passed against the exact packed image
with the expanded request expectations. MF Assist supplies getter
returns at native call boundaries; no physical lens ring was simulated.
The checks include all four restriction bits, disabled assist, adjacent
effects, reset, damaged input rejection without writes, installation,
rollback and recording.

```sh
export E108_STILLS_IMAGE="$PWD/build/e-p5-v27-edges/card/DCOLYMP/E1089999.BIN"
python3 -I - <<'PY'
from pathlib import Path
p = Path('emulator/e108/peaking.test.mjs')
src = p.read_text().replace("readBin(stock, 'E108')", "readBin(process.env.E108_STILLS_IMAGE, 'E108')")
src = src.replace('[3, 1], [4, 1], [255, 1]', '[3, 2], [4, 2], [5, 2], [6, 1], [7, 2], [8, 2], [9, 2], [10, 1], [11, 2], [12, 2], [13, 1], [255, 1]')
p.with_name('packed.test.mjs').write_text(src)
PY
../../../.pen-heavy-tools/heavy.sh build/node/bin/node --test --test-concurrency=1 \
  emulator/e108/{image,frames,peaking,packed}.test.mjs
../../../.pen-heavy-tools/heavy.sh build/node/bin/node --test --test-concurrency=1 \
  --test-name-pattern='stock installs the candidate|stock reset copies|paired recording' \
  emulator/e108/{boot,recording}.test.mjs
```

## Mutation and CRAP

From `research_notes/E-P5 peaking`, use the niced two-worker command
in `pyproject.toml` under `../../../.pen-heavy-tools/heavy.sh`. Use
the same uv environment for `coverage run --branch --source=build_edges
-m unittest test_edges` and `coverage json`. The Python builder killed
401/412. All 11 survivors are equivalent for the hash-locked inputs:

* `profiles` 44, 96, 114, 131, 149 and 174 and `spec` 94 and 124
  change signedness. The addresses, IDs, counts and ten-bit samples
  fit both types and have identical bytes.
* `profiles` 51 and `spec` 37 change only codec name case.
* `spec` 109 clamps to index 1 instead of 0. Both stock entries are zero.

An early mutation run corrupted its own scratch assembler source and
was discarded. The test now rejects unsafe assembler arguments and
checks case-sensitive names before running the tools. All builder
functions had 100% coverage. Maximum CRAP was 6. The packed guest
test executed 128/128 linked instructions and killed 34/34 individual
conditional branch inversions. Maximum CRAP was 19 in `colour`
(18 decisions). Combined: 435/446 (97.5%); none over 30.

## Remaining evidence

First identify mode 3 component packing, channel order, alignment
and range using a native producer or a read-only sample of the
completed second input on known flat and graded targets. Check whether
the second input contains edges alone. Validate ownership and worst-case
time on a dense mask before proposing a camera trial. Do not infer
visible colour from the test word.

For a later authorised camera test compare stock White/Black Normal
and each colour on a fixed chart, then Low/Normal/High with exposure
and focus locked. Check weak edges, noise, flat fields, crop boundaries,
magnification, Fn, real MF Assist, half-press, release, playback and
power-cycle retention. Inspect RAW and JPEG for marks and verify
responsive live view. No camera trial or SD deployment has occurred.
