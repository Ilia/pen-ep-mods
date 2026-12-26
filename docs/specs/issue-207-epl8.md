# E-PL8 2.7 integration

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
