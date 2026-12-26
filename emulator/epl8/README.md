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
enter one key per line: `MENU`, `UP`, `DOWN`, `LEFT`, `RIGHT`, `OK` or `INFO`.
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
`Pr5` and `MIE` markers, two simulated sensor replies, display interrupts,
a loaded palette and guest drawing activity. Faults, timeouts, missing
planes and unsupported drawing commands stop the session.

### Limits

This path takes stock firmware only. It simulates charged power, flash
access, timing and peripheral completions, including serial, I²C and the
body controller. It replies to queue 108 commands `0` and `0x19` in place
of sensor startup and acknowledges the menu background engine's wait.
The grey background substitutes for video. There is no lens, capture,
card or persistent settings model. The card warning and guest diagnostics
(`Start_Count_ERROR`, `1301`, `1900` and `res 1F000004`) remain visible.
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
| `peaking` | `+0x799f83`: two independent controller updates on a synthetic object. |
| `exif` | `+0x4c42da`: three serialiser modes. Checks header, IFD, unique ASCII ImageDescription and exact 32-byte marker. |

Reset uses zero-initialised register storage, a simulated OSD clear,
flash initialisation and MAIN reads. The guest runs the SRAM copy itself.
The routine tests use their own memory and register fixtures. No secondary
CPU, application scheduler, rendered LCD, sensor, lens or SD writes are
modelled here. `applicationStarted: false` is the expected boundary.
