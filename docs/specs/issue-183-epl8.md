# E-PL8 2.7 · Peaking sensitivity

[Sensitivity request](https://github.com/Ilia/pen-ep-mods/issues/183) · P1 · E126 1.1. Add **LOW / NORMAL / HIGH** in Custom Menu A. Preserve stock edge coverage at NORMAL unless measurement justifies a documented correction. A stock diagnostic names a level byte; its effect on live edges is unproved.

## Reproduce the target evidence

```sh
python3 -I tools/fetch.py e-pl8
python3 -I tools/oe.py unpack firmware/OLY_E_126_1100_0000_0000.BIN
D=build/OLY_E_126_1100_0000_0000
shasum -a 256 "$D"/b[01].bin
node emulator/check_pen.mjs 126 < "$D/b0.bin"
build/toolchain/bin/mn10300-elf-objdump -D -b binary -m mn10300 --adjust-vma=0x7d971020 --start-address=0x7e9827a0 --stop-address=0x7e98280c "$D/b0.bin"
```

b0 SHA-256 `14c68eba790445f4b33692a80eafd10b1265eb6633c1e180b6089c8c225fedbd`; b1 `a15bd6e4284dc90f8157c42237792f9eb533322f45fe8428c20bf18977044566`. All code sites below are b0 VAs; file offset = VA − `0x7d971020`. Rerun the disassembly on each range. String locations are block offsets.

* **Verified diagnostic layout.** b0 ASCII `0x1020a49/0x1020a7f/0x1020a91/0x1020aa5` = Peaking, PeakingColor, PeakingLevel, PeakingHighlight. The corresponding `movbu` at `0x7e9827a2/d8/ea/fc` reads record bytes +76/+86/+87/+88; `0x7e9827f3` calls `0x7d9777eb` for level. Search for LE `b1 1a 99 7e` to reproduce the level reference. This is a read for logging, not the setting writer. No verified level range, ordering or menu ID. The AF diagnostic `PeakDetTh` at `0x59294b` is not evidence of a display threshold.
* **Verified enable path.** `0x7e08ef69 → 0x7e08fec0` tests colour, `0x7e08ef76 → 0x7e08fec7` checks restriction bits `0xf0`; only the enabled path ORs `0x4000` at `0x7e08ef82`. Neither bit nor controller+392 is sensitivity. b1 UTF-16LE `0x541bde` MF Assist, `0x558740` Peaking and `0x558c32–0x558dbb` Peaking Settings with White/Black help establish related resources, not three reachable levels.
* **Geometry leads.** In the through-update diagnostics (b0 `0xaafe40` onwards), `0x7e08f136/13b` read display WH and `0x7e08f187/18d/1a3/1a8` read image_clip XY/WH as halfwords at sp+144/146/148/150. `0x7e09523f–258` tests object+312 == 1 and copies halfwords at +264/+266 in the MF-assist clip branch (`0xab2301`). These coordinates may be in different units; neither proves the visible LCD boundary.

## Where E126 drops the level

The [native colour experiment](issue-182-epl8.md#native-colour-experiment)
located the level byte upstream of the logger. In MAIN file offsets,
`+4cceaa` copies record +472 to +565. `+4ecf7b` and `+4efb8d` copy that
byte to diagnostic +87. `+4d5b62` and `+4df81f` also read it for output
+1723 on the enabled path. This establishes a producer, not a threshold.
`node --test emulator/epl8/peaking.test.mjs` replays the stock comparator
at `+4d40f6`. A colour change with +302 enabled returns 2 through the
output pointer. A level-only or highlight-only change returns 0 in the
same fixture. A menu edit therefore needs a verified refresh path and
an observable change in edge coverage.

The E126 replay runs `+4d5818` with peaking enabled and disabled. It
copies or clears +1723/+1724 respectively. The next tested transfer,
`+4e5d6c` to `+4e5dec`, copies +1721 and +1725 to +5480 and +5482
but skips the level and highlight. Its output stayed identical across
six input pairs including `255,255`. This is evidence for that transfer
only. It rules out simply exposing the upstream byte as a working level.

The same test runs the stock PEN-F 3.1 routines using the local image
described in the [colour check](issue-182-epl8.md#native-colour-experiment).
On that body `+54e9bf` copies +1723/+1724 to +5705/+5706, and `+4b662c`
copies those fields from the image subrecord at +36 to +1119/+1120.
For `f012` and resource 932 only, `+491314` to `+49142b` sets bit `1000`
hex and writes bits 16–23 at command +72. With the other inputs zero,
levels 1/2/3 give 48/36/24; 0 and 255 give 36. Changing the type to
`f011` or resource to 931 leaves both words intact. These are sample
table entries, not universal thresholds. The firmware also indexes by
other image parameters. E126 branches directly from `+43ed45` to
`+43ed97` where PEN-F has the extra code after the corresponding store.
Do not assume E126 supports that command bit or those thresholds.

## Implementation order

1. Trace the E126 `f012` mask producer and compare its output and register writer with PEN-F. Check that a threshold actually reaches the E126 display processor before adding a level control. Compare two level requests with identical frame, crop, colour and focus. Stop the native approach if constant-folded, ignored or inseparable from AF tuning.
2. Prefer a verified native control. Otherwise require a read-only displayed frame, known stride, luma range, active rectangle and display-only output with measured time budget. Use the [beta reference](https://github.com/Ilia/pen-ep-mods/releases/tag/e-p1-v2.7-beta1), `git show 'e-p1-v2.7-beta1:research_notes/E-P1 screen aids/src/sa.S'`: `d = |Y−Yright| + |Y−Ydown|`, mark at `d ≥ 64/40/24` respectively on 8-bit Y. Those are comparison fixtures, not E126 enum values. Calibrate against stock; never stack two edge renderers.
3. Map the actual displayed crop to sample coordinates. Require centre, both neighbours and output footprint inside the picture. Exclude uncertain edge rows/columns before differentiation; clear marks on geometry changes. [Earlier crop trial](issue-163-crop-border-peaking.md) explains odd boundaries; tagged `sa.S` GUARD adds a two-row margin because real boundaries differed. Measure E126 rounding on all sides including zoom and ART. Native edges that cannot be clipped must pass the same flat-field test.
4. Bind Custom Menu A to a verified independent setting, adjacent to peaking where possible. Default/invalid → NORMAL; preserve choice when peaking is off. Check menu edit, cancel, reopen, power-cycle, reset, languages and coexistence with colour. Do not alter AF, sharpness or saved processing.

## Acceptance

**Existing run:** [check_pen.mjs](../../emulator/check_pen.mjs#L151) passed both E126 controller updates (mask 2→`0x12`, separately colour 1→0). It exercises no level, crop or image. Repeat on candidate.

**New bounded checks required:** run the guest setting decoder through the final command with LOW/NORMAL/HIGH and corrupt input; compare stack, guard bytes, neighbouring colour/highlight fields and disabled path. If hardware processes the edges, assert distinct verified commands only. For software, compare masks against a separate scalar oracle at threshold ±1 and equality, both gradient signs, maximum 510 and seeded noise. Sweep even/odd origins and widths, pillarbox, letterbox, moving crop and invalid dimensions. Flat picture with contrasting bars → zero marks; real interior line survives. Reject out-of-bounds reads, stale pixels or overlay-dependent counts.

**Hardware:** tripod, fixed focus, chart with weak/medium/strong edges and flat patch. Lock exposure per daylight/dim series. Capture external LCD images with peaking off, stock, then each level; compare marked area inside identical chart and noise regions separately. Require LOW ≤ NORMAL ≤ HIGH with distinct changes on graded edges, no bar outlines, no noise-only gain and usable cadence. Repeat supported aspects, magnify/return, MF assist, Fn, shutter, AF transition and zebra. Reject ghosting, freezes, changed AF or marks in JPEG/ORF. Record settings, counts and exceptions. The beta's dim-light pass is E-P1 evidence only.

## Builds: reproduce and rebuild

Research only; no candidate, builder, hash pin or camera pass. Add build JSON, verified builder and `python3 -I tools/make.py builds/<name>.json` commands, SHA-256 and test log when built.

## Synthetic screen aid check

Run `node --test emulator/epl8/aids.test.mjs` from the repo root with the MN10300 toolchain. At `ad222f1` the guest ran `tools/epl8_aids.c` on 18 synthetic 320×240 luma frames. The test compared every output cell, the input, a trailing guard and the relative bar against a separate calculation. The centre is 64×48 cells. The reference decays by 1/32 with a floor of 24. Edge thresholds are 64/40/24 for low/normal/high; highlight thresholds are 250/235/220. Diagonal bands take priority over edge marks. Tokens 1–4 represent proposed red, yellow, white and black marks; 5 represents stripes. They are not palette indices.

This is an isolated calculation test, not part of integration 5. See `docs/releases/e-pl8-v27-hud-test.md` for the rotating display addresses. Pitch, luma order, ownership, on-camera cost and native controls remain unverified. No live marks or camera result yet.
