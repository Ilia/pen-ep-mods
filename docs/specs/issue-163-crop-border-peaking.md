# E-P1 · false peaking along the crop border

The [reported XPN lines](https://github.com/Ilia/pen-ep-mods/issues/163#issuecomment-7611873947)
are consistent with the screen-aid sampler crossing the bars. This is
reproduced in the released 2.6 machine code **with a synthetic masked
frame**. The owner's photo does not establish the original firmware,
colour, sensitivity, or whether the physical display buffer contains
those bars before composition. A camera OFF/ON comparison is still needed.

## Why two ratios

`sa_body` reads luma at offsets 0, 5 and 3840 from the start of each
two-row cell. It tests the sum of absolute horizontal and vertical
differences against 64/40/24 and paints a 2×2 block. The first sampled
line is even. A mask that starts the picture on an odd line makes the
vertical difference include the bar, even for a completely flat picture.
The bottom edge has the same problem.

The [LCD rectangle table](../../research_notes/E-P1%20aspect%20ratios/README.md)
at `0x6F33A230` supplies `{code,w,h,x,y}` as halfwords. Stock normal
and ART live-view setup store record offset 8 at `0x6025D25A` (instructions
`0x6F532BA2` and `0x6F532D43`). The trial reads this geometry, not the
saved aspect setting. The supported windows are centred and their left
and right margins are even. No adjustment to horizontal sampling is needed.

| Display mode | Picture rows, inclusive | Released 2.6 flat peak pixels | Trial |
|---|---|---:|---:|
| XPN | 61–178 | 1,280 (rows 60–61 and 178–179) | 0 |
| 21:9 | 51–188 | 1,280 (rows 50–51 and 188–189) | 0 |
| 2:1 | 40–199 | unavailable | 0 |
| 16:9 | 30–209 | 0 | 0 |
| 3:2 | 14–225 | 0 | 0 |
| 4:3, 6:6, 5:4 | 0–239 | 0 | 0 |

## Implementation and evidence

`CROP=1` in [sa.S](../../research_notes/E-P1%20screen%20aids/src/sa.S)
tests the internal row split once per pair. At the top it samples the
first image row and the row below; at the bottom it samples the last
image row and the row above. This keeps genuine gradients and zebra
at the edge and clears the masked half of the output cell. Invalid top
margins ≥120 fall back to the original whole-cell loop. No new RAM,
getter, hook, or branch inside the pixel loop. Without `CROP` the
assembled 561 bytes still match released 2.6 exactly.

The control is the 493-op 2.6 + ar7b combination, SHA-256
`ce4c846b9c8e8757b61a35734b80830177dc64c52ea977a6f52c64a76f3c98ec`.
The sole replacement is block 0 offset `0x24AE0`: 754 bytes at
`0x6F1B5F00` through `0x6F1B61F1`. A decoded comparison found 317
changed bytes, all inside this routine. Any combined meter or low-light
build must link around the new end, not the old end at `0x6F1B6131`.

[crop.mjs](../../emulator/ep1/crop.mjs) runs the candidate from
`0x6F1B1F35` using the pinned E068 CPU. The display buffer, LCD origin,
settings, plane calls and live-view flags are modeled. A flat image
(Y=140, bars=16) must reproduce the exact control lines above. The trial
must match the full 320×240 reference plane on flat and textured frames,
including the first and last real row, all three thresholds and colours,
zebra precedence, aspect changes, AF, leaving live view and disabling
peaking. See `crop.json` in the run directory. Two XPN passes took
615,640 guest instructions on 2.6 and 617,163 on the trial (+0.25%).
These counts do not measure LCD frame time. Real optics, magnification,
menus, display timing and saved images are [camera checks](../releases/e-p1-v2.7-crop-test.md).

Targeted single-worker mutation checks: 20/20 assembled variants,
24/24 emulator changes, 18/18 builder changes and 7/7 gate changes
detected. The first run missed `>=` becoming `>`; the frames now include
steps of 23/24, 39/40 and 63/64 luma levels. No survivors after the
retest. Maximum CRAP 20.03 (`sa_body`, 25/32 branch outcomes);
`sa_draw` 17.24 (29/32). No function over 30.

## Builds: reproduce and rebuild

| Spec | Pinned SHA-256 | State |
|---|---|---|
| `builds/e-p1-v27-crop.json` | `5237d2bd193f779f96fdbff522dc6aef8bd0125fd6936284afe29aa2b36b475e` | Built, 7/7 host checks; camera pending |

From the repo root with the [E068 dependencies](../../emulator/ep1-nostalgia-om.md)
and verified 2.6 reference installed:

```sh
python3 -I tools/fetch.py e-p1
python3 -I tools/make.py builds/e-p1-v27-crop.json
```

Regenerate into a separate path with `mn10300-elf-as` and `ld` from
`build/toolchain/bin` (binutils 2.43.1). The builder uses `e-p1-v25`
and the checked-in `e-p1-v26-` parts `fl08`, `sa-both2`, `ar7b`, `fdmf2`
and `artmenu2`. It checks the merged control digest, linker bounds,
erased space, exactly one overlapping operation, stock bytes and the
complete patched image. The regenerated spec matched byte for byte.

```sh
python3 -I "research_notes/E-P1 screen aids/build_crop.py" build/e-p1-v27-crop.json
cmp build/e-p1-v27-crop.json builds/e-p1-v27-crop.json
python3 -I "research_notes/E-P1 screen aids/test/test_crop.py"
```

## 21:9 on the camera, and the guard (2026-12-23, `e-p1-v27-overlays7`)

Camera, `overlays5` (this trial's `CROP=1` body): red lines along the 21:9 borders; all other ratios clean. 21:9 is 137.1 rows of a 320-pixel
picture in the table's 138-row window, so its edge row is probably part bar (I: no photo; XPN is 118.2 in 118). The replay reproduces a line at
row 188 when the picture ends one row early. `sa.S` with `HOLES=1` therefore marks nothing on the bars nor within 2 rows of the table's edge, in
whole cells (first cell row (y + 3) / 2, as many left out at the bottom), on every ratio with bars. The replay checks a flat picture whose
edges lie -2 to +2 rows beside the table's. Rows on the bars are only cleared: 21:9 costs 386k instructions for two passes instead of 617k.
`CROP=1` alone still builds the pinned crop trial.

**Passed on a camera 2026-12-23** (`e-p1-v27-overlays7`, SHA-256 `dae74bd1cfb485c2b1e72c4be5de21ee3ec2fc390935dc43e18d6d110be9130f`): no lines along the bars in 21:9 or the other ratios.
