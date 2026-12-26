# E-PL8 2.7 integration

Development image 1 combines the four additional ratios, two Fn actions
and the first film processing and Picture Mode trial. It is incomplete.
The separate [label probe](issue-208-epl8-flash-test.md) is the camera
update test.

## Builds: reproduce and rebuild

| Spec | SHA-256 | State |
|---|---|---|
| `builds/e-pl8-v27-integration-1.json` | `e08696648d4d71d48733386871b84058e68ba80099fbcfa24b7cae6cc5b4a0eb` | Built, emulator only |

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
