# E-P1 BODY 2.6: Nostalgia-OM trial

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
node tools/emulator/dual/run.mjs --model E068 --mode app --scenario start --language en --trace --out strict
node tools/emulator/dual/run.mjs --model E068 --mode app --scenario confirm --language en --trace --out confirm
node tools/emulator/dual/run.mjs --model E068 --mode ui --keys fn,right,ok --language en --out ui
```

The [pinned lab](https://github.com/SengokuCola/Nostalgia-OM/blob/8ca4f8fd5d1c4d9b8bf6ff8217676509b5bc8083/tools/emulator/dual/README.md)
recognises specific images. A new project candidate needs its own verified
image profile and matching addresses. For the [execution harness](../docs/specs/issue-97-emulator-harness.md),
these results provide a reference interaction, not general support for
arbitrary builds.
