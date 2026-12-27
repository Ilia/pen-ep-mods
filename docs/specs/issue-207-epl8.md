# E-PL8 2.7 integration

**Do not flash Integration 5.** The owner reported that the update finished
but the body did not respond to power-on, even after a battery reset with
the SD card removed. The owner confirmed that holding OK at power-on
with the stock 1.1 card restored the body. Cause unknown.

The boot lab preloads MAIN `[0,0xefe0)`. Integration 5 puts the HUD
and battery code at `+0x7400` and state at `+0x83f4` and `+0x83fc`.
In a no-card native boot experiment, restoring just `[0x7400,0x8400)`
to stock `ff` bytes before reset caused a fault at `0x7d9784a0`
(`+0x7480`, the startup battery hook). Integration 3 reached 40 processed
frames at 900 ms under the same conditions. This tests a missing-code
hypothesis, not what the physical loader actually copied. Hold the other
HUD builds pending verification of loader coverage and runtime ownership.

Development image 1 combines the four additional ratios, two Fn actions
and the first film processing and Picture Mode trial. It is incomplete.
The separate [label probe](issue-208-epl8-flash-test.md) is the camera
update test.

## Builds: reproduce and rebuild

| Spec | SHA-256 | State |
|---|---|---|
| `builds/e-pl8-v27-integration-1.json` | `e08696648d4d71d48733386871b84058e68ba80099fbcfa24b7cae6cc5b4a0eb` | Built, emulator only |
| `builds/e-pl8-v27-integration-2.json` | `36b2e8933bed915b11a64a02a3715de0d17adf96e3cdd5cc28bb216e4006df89` | Built, adds [SD trial 2](issue-196-epl8.md), emulator only |
| `builds/e-pl8-v27-integration-3.json` | `03670e36ada50a1a420a3234345f4aa561aeadf940959a02243ab03f028ecb1c` | Built, adds [EXIF trial 1](issue-199-epl8.md), emulator only |

The Mac mini holds separate read-only copies of the spec and card file in
`build/epl8-stages/<name>/<first 12 SHA-256 digits>/`. Each stage uses
the same card filename. Only the [label probe](issue-208-epl8-flash-test.md)
is ready for the first camera update test.

### LCD development stages

| Spec | SHA-256 | State |
|---|---|---|
| `builds/e-pl8-v27-hud-1.json` | `bb8a5b8ddd5e6918767389d3c2df3432f85d0f3b8e2f50246d4cfd0db5b1cd88` | Built, emulator only |
| `builds/e-pl8-v27-integration-4.json` | `f5670e14bdf8887e9a399a4a9bbfb75802f5cd6b40ff6f647a079f6ed562ad8f` | Built, emulator only |
| `builds/e-pl8-v27-adc-1.json` | `dd22f677dc83742a7636d608fe6dbf6740abb8ef87e177cfbbbb68b5a9e22575` | Built, emulator only |
| `builds/e-pl8-v27-integration-5.json` | `abfc27db2ef03d1c1e0df82346a3668849cb98c92710a14aa8c98f5b4a8cb685` | Failed camera startup — do not flash |

Run at the repo root with the pinned EXIF stage, crops and Fn specs, jq,
Node, om-emu and `build/toolchain/bin/mn10300-elf-{gcc,as,ld,objcopy}`.
The generators check stock and base digests, padding and displaced instructions.
Make verifies original ranges, overlap, the pin and guest replay. Skip the
HUD/ADC generators and jq to build directly from the committed specs.

```sh
python3 -I tools/fetch.py e-pl8
python3 -I tools/epl8_hud.py
python3 -I tools/make.py builds/e-pl8-v27-hud-1.json
jq -s '.[0] + {name:"e-pl8-v27-integration-4",description:"#207: partial integration with shooting HUD name for #188 and #189",ops:map(.ops) | add,sha256:"f5670e14bdf8887e9a399a4a9bbfb75802f5cd6b40ff6f647a079f6ed562ad8f"}' builds/e-pl8-v27-{crops,fn,hud-1}.json > builds/e-pl8-v27-integration-4.json
python3 -I tools/make.py builds/e-pl8-v27-integration-4.json
python3 -I tools/epl8_adc.py
python3 -I tools/make.py builds/e-pl8-v27-adc-1.json
jq -s '.[0] + {name:"e-pl8-v27-integration-5",description:"#207: partial integration with channel 4 calibration and HUD.CFG for #186 and #189",ops:map(.ops) | add,sha256:"abfc27db2ef03d1c1e0df82346a3668849cb98c92710a14aa8c98f5b4a8cb685"}' builds/e-pl8-v27-{crops,fn,adc-1}.json > builds/e-pl8-v27-integration-5.json
python3 -I tools/make.py builds/e-pl8-v27-integration-5.json
node --test --test-name-pattern='integration-[45]' emulator/epl8/sd.test.mjs
```

[Display tests and limitations](../releases/e-pl8-v27-hud-test.md): the
M shooting screen showed the film name, cleared on picture-only INFO and
restored the name. The calibration trial showed raw ADC 0512 in the lab.
All four card switch combinations produced distinct frames. No calibrated
percentage, in-camera switches, native peaking gate or physical test yet.

### Stage 3

The EXIF spec includes SD stage 2 and film processing. With jq, Node,
om-emu and the three pinned specs, rebuild with:

```sh
python3 -I tools/fetch.py e-pl8
jq -s '.[0] + {name:"e-pl8-v27-integration-3",description:"#207: partial integration with shot-local film description for #199",ops:map(.ops) | add,sha256:"03670e36ada50a1a420a3234345f4aa561aeadf940959a02243ab03f028ecb1c"}' builds/e-pl8-v27-{crops,fn,exif-1}.json > builds/e-pl8-v27-integration-3.json
python3 -I tools/make.py builds/e-pl8-v27-integration-3.json
node --test --test-name-pattern=integration-3 emulator/epl8/sd.test.mjs
```

Skip jq for a pinned build. Make checks stock ranges, overlaps and pin.
All 144 metadata fixtures and both FAT16 regressions passed. Native boot
processed 98 frame ends but captured no photo. See the EXIF trial for
camera checks and the limits of the serialiser fixtures.

### Stage 2

Stage 2 uses the SD spec **instead of** the film spec because it already
contains the film operations. The same stock, tool and make checks apply:

```sh
python3 -I tools/fetch.py e-pl8
jq -s '.[0] + {name:"e-pl8-v27-integration-2",description:"#207: partial integration with SD look names and processing for #196",ops:map(.ops) | add,sha256:"36b2e8933bed915b11a64a02a3715de0d17adf96e3cdd5cc28bb216e4006df89"}' builds/e-pl8-v27-{crops,fn,sd-2}.json > builds/e-pl8-v27-integration-2.json
python3 -I tools/make.py builds/e-pl8-v27-integration-2.json
node --test emulator/epl8/sd.test.mjs
```

The guest accepted six LUT1 files, displayed all six English names through
Fn, and retained built-ins independently for missing, short, oversized and
unterminated inputs. Native boot processed 98 frame ends across menu restart.
No new photo writes occurred. See the SD trial for unapplied fields.

### Stage 1

From the repo root with the three pinned source specs, jq, Python, Node
and the pinned om-emu checkout:

```sh
python3 -I tools/fetch.py e-pl8
jq -s '.[0] + {name:"e-pl8-v27-integration-1",description:"#207: partial emulator integration only: crops, Fn and film trial",ops:map(.ops) | add,sha256:"e08696648d4d71d48733386871b84058e68ba80099fbcfa24b7cae6cc5b4a0eb"}' builds/e-pl8-v27-{crops,fn,film}.json > builds/e-pl8-v27-integration-1.json
python3 -I tools/make.py builds/e-pl8-v27-integration-1.json
node --test emulator/epl8/boot.test.mjs
node emulator/epl8/boot.mjs build/epl8-int-live.png --candidate e-pl8-v27-integration-1 --native --card blank FULL MENU MENU HALF
```

Skip jq for a rebuild from the committed spec. Make checks stock bytes,
overlaps, the output digest and guest routines. The combined MAIN digest
`1a0acf140a0b38a6d5dda72a943371e0c79436f1d0d369fdf167c03b3cafb924`
must give the same size and geometry digest as the four-crop build.

## Emulator and camera checks

* Assign Fn in Custom B. Both banks must show IDs 1, 3, 2, 4, 9, 5, 6,
  8, 7, 1, 3. The four new ratios produce identical shooting HUD pixels,
  so a screenshot alone cannot establish that the selection changed.
* Assign Picture Mode instead. In English, compare all six M Live Control
  frames to the standalone film trial. See [film evidence](issue-195-epl8.md)
  and [Fn limitations](../releases/e-pl8-v27-fn-test.md).
* Native boot processed 98 frame ends and completed requests 0, 25, 25.
  The virtual card recorded no extra writes for a photograph.
* No camera result. Before review, finish the remaining features and run
  each issue's checks on the combined image. After the label probe and
  stock restore, compare each crop and look in PASM, both Fn assignments,
  reboot, playback, JPEG and RAW against the separate trials.
