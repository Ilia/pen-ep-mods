# E-P1: local Nostalgia-OM checks

`tools/make.py` runs these checks automatically for E068 builds named
`e-p1-v26…` and later. Which checks a build gets is one table by name,
[`ep1/select.mjs`](ep1/select.mjs): a 2.7 or later name that is not in it is
refused, so add a row for a new build line. Every 2.7 build is also checked
for the digits its FIRMWARE screen shows
([#179](../docs/specs/issue-179-firmware-version.md)). The runner reads the local images and writes
local reports. A passing test means the
specific host observation matched, including the expected **blocked** startup
and display states. The [camera checklist](../docs/camera-checklist.md) still
applies to the exact candidate.

### One-time setup

From the repository root, use Node 24+ and Git with `clone --revision`.
Keep the two dependencies in the ignored `build/` directory, separate from
the E-P3 submodule. The runner uses local firmware and needs no npm install.
Lens-ring jobs compile a temporary test program.

```sh
mkdir -p build/ep1-lab
git clone --depth=1 --revision=8ca4f8fd5d1c4d9b8bf6ff8217676509b5bc8083 https://github.com/SengokuCola/Nostalgia-OM.git build/ep1-lab/lab
git clone --depth=1 --revision=9d0c5c682f0d4d918551f17aa957f4c6a2c5f52b https://github.com/flatpanda/om-emu.git build/ep1-lab/core
```

### Development workflow

Use the checked-in `builds/<name>.json` path or put a new development spec
there. With stock 1.4 available, build the reference first:

```sh
python3 -I tools/make.py builds/e-p1-v26.json
python3 -I tools/make.py builds/e-p1-v27-ringprobe5b.json
```

`make.py` writes the working BIN, clears any previous generated card BIN
for that build and passes the exact new digest to the runner. It stages
the card BIN only on success. Missing prerequisites, a layout mismatch or
a failed check stop staging. A probe without edits to either the serializer
hook or film-name stub skips the three film jobs; changing either requires
the full suite. [Lens-ring probes](../docs/specs/issue-167-ring-emulator.md)
5b, 22 and 23 also run their own bench scripts, including under `--menu-only`.
They require the MN10300 toolchain in `build/toolchain/bin` in the input checkout.
The [crop-edge trial](../docs/specs/issue-163-crop-border-peaking.md)
also replays the verified screen-aid code on synthetic LCD frames. It
requires the known XPN and 21:9 border marks on released 2.6, then
checks all eight ratios on the candidate before staging.
The [INFO/key diagnostic probe](../docs/specs/issue-51-clean-live-view.md)
also executes its candidate key hook and display routine. It checks event
pass-through, ten sampled rows, redraw suppression and plane bounds; the
physical key codes and INFO styles remain camera observations.
There is no automatic retry with fewer checks. Stock and
candidate jobs run one at a time at reduced priority.
The [strict-start investigation](../docs/specs/issue-169-strict-startup.md)
uses a deterministic zero quotient/remainder only for the verified
`0/0` at `0x6f207817`. Stock and candidate both run to live polling with
no early calibration, Fn assignment or language override. The overflow
assumption and all peripheral stand-ins remain in the report.

To repeat individual checks without building or staging:

```sh
# Fixture and replay checks: no firmware or external checkout needed.
node --test --test-concurrency=1 emulator/ep1/*.test.mjs
# Full suite on released 2.6, using stock 1.4 as the serializer control.
nice -n 15 node emulator/check_e068.mjs
# 2.7 diagnostic: menu regression plus passive lens polling.
nice -n 15 node emulator/check_e068.mjs --build e-p1-v27-ringprobe5b --menu-only
```

Use `--root /path/to/checkout` if the inputs live elsewhere. Use a trusted
checkout: ring replay compiles and runs its bench fixtures. That checkout
must contain `firmware/OLY_E_068_1402_0000_0000.BIN`, the 2.6 release and
candidate under `build/<name>/` with the same filename, and
`builds/<name>.json`. `--base /path/to/2.6.BIN` can supply the verified 2.6
reference from another checkout. The default build is `e-p1-v26`. For an unpinned local
spec supply `--expect` with the full SHA-256 from the build record. It cannot
override a spec pin. An image without a reproducible spec is unsupported.

The runner replays the spec on verified stock in memory, compares 32-byte
windows at the [observed entry points](ep1/replay.mjs) with 2.6, and derives
the edits from 2.6 to that result. Each upstream worker independently replays
these edits against verified 2.6 and checks the complete package and all five
blocks against the input. `2.6` in a worker trace identifies the address map;
`inputs.json` identifies the actual candidate. A new layout needs new fixtures
if these assumptions change.

Jobs run serially. The printed output directory holds `inputs.json`, each
job's `trace.json`, and any PNG frames. Keep these local. A nonzero exit
indicates an unmet prerequisite or failed check. The full suite checks the
stock and candidate EXIF counts, strict startup, assisted Fn selection, and
two virtual ART2 cards: a valid label and a malformed curve that must fall
back to PRO-MIST. `--menu-only` explicitly omits the three candidate film
checks. The lens-ring jobs simulate lens replies and control inputs;
the camera still has to confirm actual focus and aperture movement.

For example, to inspect a candidate with no spec pin, use its recorded
digest with `--build e-p1-v26-xpn21 --expect <sha256>` (replace the
placeholder). The [host evidence](../docs/specs/issue-97-emulator-harness.md)
records the exact local input. Do not infer aspect-ratio correctness from a
menu pass: compare the preview mask and actual JPEG and ORF files separately.

To check the adapter itself, point StrykerJS 9's command runner at
`node --test --test-isolation=none --test-concurrency=1 emulator/ep1/replay.test.mjs`
with `coverageAnalysis: "off"`, `concurrency: 1` and `mutate: ["emulator/ep1/replay.mjs"]`.
Use a scratch copy of `emulator/ep1/` so the lab, firmware and generated
reports stay out of the mutation sandbox. `check_e068.mjs` is the integration
test suite; it needs real images and is not run per mutant.

## Strict-start update: 23 December 2026

The original stop was a host overflow policy, not a demonstrated firmware
initialization defect. The guest has `0/0`; the architecture sets overflow
but leaves the result undefined. With zero selected for that one verified
instruction, stock and 2.6 reach normal calibration, camera-startup
resume, OSD output and live polling before the explicit 38-million
instruction budget. The direct upstream command below retains its
conservative stop unless `startup-fixture.mjs` is imported.

## Original trial: BODY 2.6

22 December 2026 · macOS arm64 · Node 25.2.1 · pen-ep-mods `2af3a7a`

**Use the virtual card and EXIF tests for fast feedback on film names.** For
button handling, the assisted application run reached a real firmware write
and menu exit. Strict startup stopped before the menu. None of these runs
tested a physical camera or a 2.7 image.

## Observed results

| Run | Result | What to check in `report.json` |
|---|---|---|
| `exif`, stock 1.4 and BODY 2.6 | Exit 0 | Stock passed 37 serializer cases; 26 mod-only cases skipped. BODY 2.6 passed all 63 (37 serializer, 26 film names). No failures. |
| `app/start`, 2.6 | Exit 2, blocked | Guest division by zero at `0x6f207817`, instruction 4,711,488. |
| `app/confirm`, 2.6 | Exit 2, instruction limit at 49,000,000 | `guiQueue.pictureMode` opened at 31,729,110 with value 2 (Natural). One write at `0x6f34cab1` changed it to 3 (Flat) at 33,066,008. Closed at 34,122,465, `open: false`, value still 3. |
| `ui`, 2.6, Fn → Right → OK | Exit 2, full display unverified | All four steps (including initial state) had `partial.status: passed`. Selection changed from LEICA M to PRO-MIST. Final `selectedExif.jpeg` and `.orf` both read `PRO-MIST`. |

The two menu runs start in different states. `confirm` runs application tasks
with simulated peripherals, assumes zero quotient and remainder at the strict
stop, and assigns Fn from 362 to 174 in RAM. `ui` starts directly in a prepared
shooting context and the host routes keys and composites the preview. The
different starting selections are expected. A blocked run is only informative
if the **specific** stop and state transitions above match.

Two targeted [upstream tests](https://github.com/SengokuCola/Nostalgia-OM/tree/8ca4f8fd5d1c4d9b8bf6ff8217676509b5bc8083/tools/emulator/dual)
passed, none skipped (10.47 s combined). The virtual `ART2.LUT` supplied
`LOCAL PROFILE` to the menu and both in-memory image descriptions. The EXIF
test also injected a wrong synthetic name and detected the expected three
mismatches. This checks the test can catch stale or incorrect metadata.
Actual card I/O, rendered colours, native LCD timing and saved photos remain
camera checks.

## Reproduce with existing local images

Use a **separate** clean checkout of flatpanda's core, not the E-P3 submodule.
The upstream launcher uses `[[ -v ... ]]`, which macOS Bash 3.2 rejected on
line 47. Calling its Node entry point directly worked. Requirements: Node 24+,
Python 3, Git with `clone --revision`, and local copies of the two full images.
Set `PEN` to the checkout containing the existing stock and built files.

| Input | SHA-256 |
|---|---|
| [Stock 1.4](../firmware/SHA256SUMS) | `5d132d8482714294a8157f3dc857a93550fdd9a3c3e2cb42714daf4c2dcbe654` |
| [BODY 2.6](../builds/e-p1-v26.json) | `772f95cddabbc1875fbc87313cdcab21aec2bb925c0035cdca3d0bbe8a7e1f1d` |

From an empty scratch directory, with `PEN` set to an absolute path:

```sh
git clone --depth=1 --revision=8ca4f8fd5d1c4d9b8bf6ff8217676509b5bc8083 https://github.com/SengokuCola/Nostalgia-OM.git lab
git clone --depth=1 --revision=9d0c5c682f0d4d918551f17aa957f4c6a2c5f52b https://github.com/flatpanda/om-emu.git core
export OM3_EMU="$PWD/core/emu"
export EP1_V26="$PEN/build/e-p1-v26/OLY_E_068_1402_0000_0000.BIN"
cd lab
export OM3_REPO="$PWD"
node --test --test-concurrency=1 --test-name-pattern='2.6 virtual card|E068 2.6 EXIF execution' tools/emulator/dual/lab.test.mjs tools/emulator/dual/exif.test.mjs
EP1_STOCK="$PEN/firmware/OLY_E_068_1402_0000_0000.BIN" node tools/emulator/dual/run.mjs --model E068 --mode exif --out exif
```

Run the following probes individually. Each prints its output directory and
returns 2 for the reasons above. `index.html` includes local previews;
`records[0].steps` in `report.json` contains the observations. Keep those
outputs local because they include firmware-derived data.

```sh
node --import="$PEN/emulator/ep1/startup-fixture.mjs" tools/emulator/dual/run.mjs --model E068 --mode app --scenario start --trace --out strict
node tools/emulator/dual/run.mjs --model E068 --mode app --scenario confirm --language en --trace --out confirm
node tools/emulator/dual/run.mjs --model E068 --mode ui --keys fn,right,ok --language en --out ui
```

The [pinned lab](https://github.com/SengokuCola/Nostalgia-OM/blob/8ca4f8fd5d1c4d9b8bf6ff8217676509b5bc8083/tools/emulator/dual/README.md)
recognises specific images. A new project candidate needs its own verified
image profile and matching addresses. For the [execution harness](../docs/specs/issue-97-emulator-harness.md),
these results provide a reference interaction, not general support for
arbitrary builds.
