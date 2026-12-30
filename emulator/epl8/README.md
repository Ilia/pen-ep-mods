# E-PL8 1.1 (E126) firmware emulator

Run from the repository root with Node 24+ and `third_party/om-emu` checked out.
The stock run reads the official local container, checks the OE checksums and
pins decoded MAIN. No flash, camera connection, or card image is needed.

```sh
python3 -I tools/fetch.py e-pl8
node emulator/check_pen.mjs 126 --stock
node emulator/check_pen.mjs 126 --stock --json
```

## Boot the camera UI

```sh
node emulator/epl8/boot.mjs screen.png --interactive
```

Open `screen.png` in a viewer that reloads changed files. At the terminal,
enter one key per line: `MENU`, `UP`, `DOWN`, `LEFT`, `RIGHT`, `OK`, `FN` or `INFO`.
`FN` delivers key 11 through UI_IN. The lab models the other custom-key
contacts as released so the guest can arbitrate the key normally.
`QUIT` ends the session. The firmware pauses between keys. Each key advances
the same guest by about 330 simulated milliseconds and overwrites the PNG.
The terminal prints one JSON record per frame with the RGB SHA-256, guest
time, cumulative drawing command count, palette bank and new diagnostics.

For a repeatable sequence, pass the keys on the command line:

```sh
node emulator/epl8/boot.mjs screen.png MENU DOWN OK
node --test emulator/epl8/boot.test.mjs
```

The stock firmware starts in Japanese. `MENU` opens Shooting Menu 1, `DOWN`
selects Shooting Menu 2, `OK` selects the first row and `MENU` returns to
shooting. The test checks the pixels at all five steps, including startup.
It skips the stock session if the container is missing.

### Save a virtual SD card and settings

```sh
node emulator/epl8/boot.mjs screen.png --card blank --interactive \
  --save-card build/epl8.img --save-settings build/epl8.banks
node emulator/epl8/boot.mjs screen.png --card build/epl8.img \
  --settings build/epl8.banks --interactive
```

The first command creates a 64 MiB FAT16 card in memory. Type `QUIT` to
write both files. The second starts a fresh guest with those files. Inputs
stay unchanged: use new output names to keep changes from another session.
Card and settings saves are independent. Without `--card` the guest sees
an empty slot.

With the blank card, `MENU RIGHT DOWN DOWN DOWN DOWN RIGHT DOWN OK MENU`
changes 4:3 to 16:9. After restarting, `MENU` shows the saved aspect
ratio. The regression test checks the guest-created `/ALBM/ALB67ZZ5.BIN`,
sector counts on both boots and the restored menu pixels. Each frame's
`sd` field reports cumulative sector reads, writes and unknown commands.

E126 uses the E101 card model with the command payload shifted by four
bytes. The lab handles synchronous requests at `0x7de97cc7` and queued
requests at `0x7de9719c`, delivering callbacks via IRQ 32. Card sessions
use a clock starting at 2026-01-01 UTC and a nominal 30 fps value for the
guest's remaining-time calculation. Settings are a 192 KiB RAM snapshot
starting at `0x609eaac0`. Native mode restores it once at MAIN `+724a79`,
before the guest calculates the initial still and movie rectangles. The
menu-only lab restores it at the first simulated TAKE 25 reply. Neither
path emulates flash persistence or the power-off sequence.

### Compare settings before staging or merging

For each E-PL8 change, replay the same actions on stock or the last accepted
build and the pinned candidate. Use the same starting banks, virtual card,
language and boot mode. Include two idle reads, preview and cancel, confirm
and restart with the saved banks where applicable. For SD looks, repeat with
accepted, missing and malformed files. Check saved Filter Type, Add Effects
and ART14 hue independently of the private rendering job.

`REPORT` runs the guest's `getmodeinfo` formatter (MAIN `+291007`) and
returns the text in the frame's `report` field. It sends no key contact.
Keep the complete output local. Use the shared `camera/pen_camera.py` to
validate each report with `snapshot e-pl8`, then `check` all 869 rows and
five values per row. Use `--expect` only for independently reviewed changes,
including any changes to unnamed rows. For corresponding checkpoints with
no expected differences, omit `--expect`. See the
[settings test procedure](../../docs/specs/issue-212-pen-camera.md#test-a-feature).

For the [fourteen-slot regression](../../docs/specs/issue-209-epl8.md#revision-4-settings-regression),
run from the repository root. Set `PEN_CAMERA=../firmware/camera/pen_camera.py`
if the shared reader is in the neighbouring main checkout.

```sh
E126_ART_LIVE=1 UV_THREADPOOL_SIZE=1 node --test --test-concurrency=1 \
  --test-name-pattern='E126 settings:' emulator/epl8/sd.test.mjs
```

Record the builds, commands, expected and observed differences in the test
notes. If a report cannot be captured, assert actual guest getter or bank
values and list unobserved settings and checkpoints. Never fill in rows.
Keep the separate startup, display, image, recovery and camera checks.

### Trace SD reads into MAIN

When the card model transfers data into the loaded MAIN image, `sd.mainTransfers`
lists the starting offsets relative to MAIN and the transfer lengths in bytes.
This records writes by the card model, which CPU watchpoints miss. It does
not include later CPU copies or simulate cache coherence.

With the withdrawn stock-Fn SD/EXIF image available locally, compare its
direct reads with the firmware's buffered path:

```sh
node --test --test-name-pattern='SD transfer trace|[Bb]uffered LUT' emulator/epl8/sd.test.mjs
```

`--trial-buffered-lut` accepts only that pinned image. It changes `rd` to
`r` in the decoded wrapper for one session. The test compares six virtual
files on two native boots. See the [SD investigation](../../docs/releases/e-pl8-v27-sd-exif-test.md#direct-and-buffered-reads)
for why avoiding direct transfers still leaves the physical reset open.

### Replay SD bank selection during native startup

Use the pinned `e-pl8-v27-crops-exif-2` updater and the local MN10300
toolchain. `--trial-sd-bank` links the loader in memory on this parent.
With `--candidate e-pl8-v27-crops-sd-14` it checks the packed fourteen-slot
trial against the independently linked parent. The mask uses bits 0–13.
Only read samples for accepted slots or the first six built-ins: the
remaining slots use the native paths when their files are absent.
See [fourteen SD looks](../../docs/specs/issue-209-epl8.md).

With `--candidate e-pl8-v27-crops-sd-bank-4` it instead executes the
packed trial, checking its MAIN against a separately linked parent.
Set `E126_PACKED_BANK=1` on the native test command to exercise this path.
It accepts `0`, `1`, `5`, `50` or `150` milliseconds of delay per queued
CMD17/18 completion during the loader. This delays the interrupt, not
the card model's data copy. It leaves the camera updater untouched.

```sh
node --test emulator/epl8/sd-bank.test.mjs
node --test --test-name-pattern='E126 native SD bank' emulator/epl8/sd.test.mjs
node emulator/epl8/boot.mjs screen.png --native --candidate e-pl8-v27-crops-exif-2 \
  --card build/epl8.img --trial-sd-bank 5 WAIT WAIT WAIT WAIT WAIT WAIT MENU MENU HALF
```

`sdBank.events` records the allocator word and the cumulative read count
at each guest callback. Check `reads` before interpreting a delay test:
a skipped reservation can otherwise look like a fast load. `phase` is
0 before the album hook, 1 during reads and 3 when active. Revision 4
publishes at completion, skipping revision 3's ready phase (2). For states 4–9 see the
[ART5 diagnostics](../../docs/releases/e-pl8-v27-sd-bank-test.md#revision-3-camera-test).
`first` samples the selected tables, not the displayed image. `watchdog`
records calls to the service routine, not hardware expiry. The test
checks both MAIN and slot 42 guard aliases for CPU stores and uses
`sd.mainTransfers` for card writes into MAIN. The bounded suite also
checks the English plain and icon-prefixed menu lookups against the
selected bank. The [investigation](../../docs/releases/e-pl8-v27-sd-exif-test.md#guest-side-bank-selection)
describes the remaining memory assumptions.

### Run the firmware's live-view tasks

```sh
node emulator/epl8/boot.mjs screen.png --native --card blank FULL MENU MENU HALF
```

`--native` lets the firmware handle queue 108. The default mode supplies
the two replies directly for repeatable menu tests. In native mode, `HALF`
presses and releases the first shutter contact. `FULL` closes both in
order and releases them in reverse. The guest queues all four events.
**This does not take a photograph.** The card still contains only the
album database, and the grey area behind the overlays has no sensor pixels.

The JSON `live` field separates guest activity from simulated hardware:

- `requests` records startup commands. `completed` matches guest replies
  by event ID at `0x7dc0a8b9`. Both start with `[0,25]`.
- `ticks` counts simulated frame pairs 16.683 ms apart. `processed` counts
  entries to the firmware's frame-end handler at MAIN `+0x20bea0`.
- `faces` counts guest IRQ 107 handlers, not detected faces. `images`
  counts simulated image-engine completions on CPU 2, not photographs.
- `firstThrough` and `through` show the first and most recent rectangles
  compared at MAIN `+4d3f16`: `[aspect, centreX, centreY, width, height]`.
  These records do not show the sensor pixels or the panel's first refresh.

The lab supplies mechanism and serial callbacks, an empty face detector,
and a neutral sample where missing statistics cause floating-point overflow.
CAM command 7 registers the stream. Command 5 ends it. In a blank-card
run the firmware issued command 5 after 59 frames even without key input.
Leaving the menu started another stream. The test checks that restart
and matches frame-end calls to ticks. Continuous video remains unverified.

### What runs in the guest

`boot.mjs` starts CPU 0 at `0x7d971020` with the reset prefix loaded.
The firmware releases CPUs 1 and 2, starts the kernels and application,
and draws the menus. The lab interleaves two worker contexts on the shared
bus. The display uses IRQ 21, OSD IRQ 109 and deferred callbacks IRQ 32.
The compositor reads the three plane addresses at `0x9c000044`–`0x9c00004c`
and combines 720×480 pixels from rows 896 bytes wide. It assumes the last
palette bank written at `+0x800` or `+0xa00` is active.

The lab injects press and release at the firmware's UI event routine
`0x7dabc4eb` in idle-task context. This tests application handling, not
physical switches or ADC thresholds. Startup requires both workers, the
`Pr5` and `MIE` markers, two sensor replies, display interrupts,
a loaded palette and guest drawing activity. Faults, timeouts, missing
planes and unsupported drawing commands stop the session.

### Limits

The default path takes stock firmware. To boot a pinned local build, pass
`--candidate e-pl8-v27-crops` after the PNG path. The runner reads the
staged card file, checks its SHA-256 against the named E-PL8 build spec and
verifies the OE checksums before boot. It does not run the card updater.

`WAIT` advances 400 ms without a key event. Use it after opening Live
Control to distinguish an intermediate display buffer from the settled
selection. `--trial-crop-icons` is a lab-only experiment on the original
combined crop image. It modifies decoded blocks in memory before guest
startup and marks each JSON frame with `trialCropIcons: true`. See the
[icon experiment and checks](../../docs/releases/e-pl8-v27-crops-test.md#ok-overlay-and-shooting-icons).

Candidate boot requires the stock MAIN prefix `[0,0xefe0)`. The physical
loader's coverage of that region is unknown. `--assume-patched-head` is
only for reproducing historical lab runs of stages 4 and 5. Stage 5 failed
on camera despite passing those runs. Routine replay alone does not check
this assumption. See [the investigation](../../docs/specs/issue-207-epl8.md).

The lab simulates charged power, flash
access, timing and peripheral completions, including serial, I²C and the
body controller. It acknowledges the menu background engine's wait.
The grey background substitutes for video. Lens operation and image capture
are not implemented. The guest reports `Start_Count_ERROR`, `1301` without
a card, `e00` with a card, and `1900` and `res 1F000004` in menus.
The frame hashes check repeatability, not agreement with a physical LCD.

## Routine replay and candidate checks

For a candidate, omit `--stock` and pipe the **decoded MAIN**, not the
container, to stdin. The JSON includes the SHA-256 of the bytes executed.
`tools/make.py` passes the freshly verified candidate to the same checks
before staging E126. A fault, timeout or mismatched observation fails the
check. A planned change to an observed value (for example an XPan crop)
needs a new reviewed expectation before it can pass. Keep the stock test.

To run positive and negative controls, first unpack the verified stock file:

```sh
python3 -I tools/oe.py unpack firmware/OLY_E_126_1100_0000_0000.BIN
node --test --test-name-pattern=E126 emulator/check_pen.test.mjs
```

### What the routine report means

These are separate MN10300 executions, not a continuous shooting session.
Addresses below are offsets into MAIN, mapped at `0x7d971020`.

| JSON field | Guest behaviour checked |
|---|---|
| `reset` | CPU 0 starts at offset zero with the first `0xefe0` bytes loaded. It installs vectors, copies initial data, requests five flash reads and copies 4 KiB to SRAM. Stop before the call at `+0x283`. |
| `defaults` | `+0x279cff`: indexed setting defaults including button, exposure and aspect candidates, plus an out-of-range ID. |
| `releases` | `+0x8c8186` and `+0x8c814a`: normal and magnified branches for classifier outputs 0, 23, 1, 18, 24. Does not identify physical Fn. |
| `tones` | `+0x901473`: two display lookup paths, each indexed by input tone + 1 for tones −1 to 24. |
| `crops` | `+0x4b1ef4`, `+0x4b1f08` and `+0x4e107c`: nine aspect IDs, 22 size columns each. Window is width, height, ratio numerator, denominator, x and y on a 448×288 canvas. Hidden IDs need not appear in the menu. |
| `framing` | `+0x4cc380` and `+0x4cc24b`: separate 320×240 dimensions and offsets read during native frame processing. Use `node emulator/check_pen.mjs 126 --check-framing < decoded-main.bin` to fail on a ratio or centring mismatch. Historical replay warns by default. This does not verify LCD pixels or saved files. |
| `peaking` | `+0x799f83`: two independent controller updates on a synthetic object. |
| `exif` | `+0x4c42da`: three serialiser modes. Checks header, IFD, unique ASCII ImageDescription and exact 32-byte marker. |

Reset uses zero-initialised register storage, a simulated OSD clear,
flash initialisation and MAIN reads. The guest runs the SRAM copy itself.
The routine tests use their own memory and register fixtures. No secondary
CPU, application scheduler, rendered LCD, sensor, lens or SD writes are
modelled here. `applicationStarted: false` is the expected boundary.
