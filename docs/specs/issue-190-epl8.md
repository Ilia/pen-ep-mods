# E-PL8 2.7 · Panoramic 2:1 (#190)

## Builds: reproduce and rebuild

| Spec | SHA-256 | State |
|---|---|---|
| `builds/e-pl8-v27-crops-film-2.json` | `f671ed6963680e9ded0307a44f93a15c82b70e0dc3a35bf2cab6347af38af5ae` | On camera, badge passed. Brief startup distortion reported with a saved crop; ratio unspecified. |
| `builds/e-pl8-v27-crops-display-4.json` | `51e32839524e3fe57ff212896e3cbc8867734b8b0ef36025a14b725dc257c887` | On camera, shared immediate review check passed; 2:1 size series and film look pending |
| `builds/e-pl8-v27-crops-display-3.json` | `1fd71f53815f9edc6c85fe3ab2b18e49412e0c8f3a2bea1a2bb0a3e7a52dd30f` | Superseded `a9f3096`: live preview and overlay passed, immediate review failed on XPN |
| `builds/e-pl8-v27-crops-display-2.json` | `bfb6a771109c30d02d567f1d5d390a00f702302f6ba31a0ee47177cc8f0077d4` | Superseded `aba9b27`: boot and boxes passed, grid and wide preview failed |
| `builds/e-pl8-v27-crops-display.json` | `264eb1e49aa8ec44ed634ccb0c18f7530699a3ea853019d5a3bc098337219566` | Superseded `5f81924`, missing restart icon |
| `builds/e-pl8-v27-21.json` | `788ae9288c88ba11434e69df7a8be3f65d3453f9bcb3389b3c73f4dbe7333fd3` | Built, emulator checked |
| `builds/e-pl8-v27-crops.json` | `92f00c3caff19313db431164a5386dc791ea72f3c04ae27148b4330692373af3` | `_C270217` Large JPEG and ORF passed; framing failed (280×240 lookup) |
| `builds/e-pl8-v27-21.json` | `988ca25467975961c6d829689b24b174d19d8066aa4c2a6fdc235482901f412c` | Superseded `6ef5a9d` |
| `builds/e-pl8-v27-crops.json` | `ceb56d016936f335a2aa5098366b08219def4741001507e6f14ed3d6c840fe52` | Superseded `6ef5a9d` |

```sh
python3 -I tools/fetch.py e-pl8
python3 -I tools/epl8_crops.py
python3 -I tools/make.py builds/e-pl8-v27-21.json builds/e-pl8-v27-crops.json
```

Omit the middle step to use the checked-in specs. The Python generator
checks stock 1.1, size mirrors and padding and writes all five specs.
No base spec or compiler. Building requires om-emu and `build/node/bin/node`.
[Evidence and camera test](../releases/e-pl8-v27-crops-test.md).

Badge: `python3 -I tools/fetch.py e-pl8`, optionally `python3 -I tools/epl8_crop_badge.py`
from the pinned stock-Fn film spec, then `python3 -I tools/make.py builds/e-pl8-v27-crops-film-2.json`.
[Checks and camera test](../releases/e-pl8-v27-crops-test.md#right-hand-badge-after-ok-on-the-aspect-tile).

Trial 4: `python3 -I tools/fetch.py e-pl8`, then
`python3 -I tools/make.py builds/e-pl8-v27-crops-display-4.json`.
To regenerate the spec, `python3 -I tools/epl8_crop_review.py` checks
stock, the pinned display-3 spec and both review dispatches. No compiler needed.
[Camera results and test](../releases/e-pl8-v27-crops-test.md).

Trial 3: `python3 -I tools/fetch.py e-pl8`, then
`python3 -I tools/make.py builds/e-pl8-v27-crops-display-3.json`.
To regenerate the spec before building, `python3 -I tools/epl8_crop_panel.py`
checks stock, the exact display-2 spec and free space. Requires Node and om-emu.

Earlier display trials: `python3 -I tools/fetch.py e-pl8`, then
`python3 -I tools/make.py builds/e-pl8-v27-crops-display-2.json`. For the first trial use
`python3 -I tools/make.py builds/e-pl8-v27-crops-display.json`. To regenerate
the spec first, run `python3 -I tools/epl8_crop_display.py` after fetching.
It checks the `e-pl8-v27-crops.json` parent pin and compares both rebuilt
blocks with the lab edits. Requires Node and om-emu, no compiler.

## What does E126 1.1 support?

### Takeaway
Use code 6 as a trial only. Stock code 6 cuts the sides. Changing just its ratio made a guest routine return a window wider than its canvas and a wrapped left margin. [Issue and acceptance](https://github.com/Ilia/pen-ep-mods/issues/190) · [E-P1 reference](../../research_notes/E-P1%20aspect%20ratios/build_ar7.py)

### Cited Findings
- The [manual pp. 56, 125, 138](https://download.omsystem.com/pages/inst/epl8/manual_epl8_ENU.pdf#page=56) lists 4:3, 16:9, 3:2, square and 3:4, with cropped JPEG, uncropped RAW, aspect information and a RAW playback frame. Image Aspect defaults to 4:3. The [E-P1 builder](../../research_notes/E-P1%20aspect%20ratios/build_ar7.py#L29) puts 2:1 before 21:9 but repurposes code 9 elsewhere; E126 needs 9 for 3:4.
- **Verified bytes.** Follow [fetch and unpack](epl8-draft-research.md#reproduce-the-baseline) for E-PL8 only. All addresses below are file offsets in [decoded b0](../../build/OLY_E_126_1100_0000_0000/b0.bin), add `0x7d971020` for guest PCs. SHA-256 `14c68eba790445f4b33692a80eafd10b1265eb6633c1e180b6089c8c225fedbd`. [b1](../../build/OLY_E_126_1100_0000_0000/b1.bin) UTF-16LE `0x54113e` = Image Aspect, `0x5425e0` begins 16:9, 4:3, 3:2, 6:6, 3:4. No literal UTF-16LE `2:1` found.
- [b0](../../build/OLY_E_126_1100_0000_0000/b0.bin) `0x33c0f0` (ID 270) points at `0x339f32`; `0x33cde8/0x33cdfc` (511/512) point at `0x33a344`. Each has pointer +4, count 5 at +12 and width 1 at +14, values `01 03 02 04 09`. These match the manual; which controls shooting is unproved.
- [b0 code 6](../../build/OLY_E_126_1100_0000_0000/b0.bin): 7:6 at `0x19fa1a` (bytes), `0x5ec3b4` (LE halfwords), `0x5a9274` (`<HHBB`: 4032,3456,7,6). Duplicate ID/size records `0xab95f0` (`<IHH`) and `0xb1cc08` (`<III`). Width/height rows `0x5e172c/0x5e18b8` are 22 LE halfwords each. [Guest reads](../../emulator/check_pen.mjs) confirmed 4032×3456 at columns 0 and 19, zero at 21. Native 16:9 returns 768×432 at 21.

### Inferences
- Reserve 5 for 5:4, 6 for 2:1, 8 for 21:9 and 7 for XPN pending a shared usage audit. Keep the first five choices intact. Relocate proven shooting lists with their counts, cursor bounds, labels, icons and Live Control strip; do not append into adjacent values. Trace write, readback, persistence and invalid-value fallback before exposing the choice.
- For a centred 4608×2304 crop retain two thirds of 3456, removing 576 lines at each edge. For scaled images use width/2. These are output coordinates, not sensor register values. [E-P1 pipeline inventory](../../research_notes/E-P1%20aspect%20ratios/README.md#where-each-ratio-lives-v-unless-marked) suggests tracing still input, scaler, display, AF/face limits, thumbnail, playback caps, size estimate and metadata separately.

### Gaps
- No proof that 6 is unused in other modes or external files. Trace readers of the five-pair records at `0xcf9d2e` (11 LE halfwords including size key) and column 21 before enabling a sixth choice. Determine whether zero means unsupported. No verified sensor, RAW writer or GUI dispatch site yet.

## How do we develop and verify it?

### Takeaway
Prove the height path first, then the size and crop consumers. A correct size lookup alone cannot establish framing. [E-P1 trial](../releases/e-p1-v2.7-crop-test.md)

### Cited Findings
- **Executed, synthetic inputs.** Use [check_pen.mjs](../../emulator/check_pen.mjs) profile 126, its memory setup and `enter`/`until`; the existing CLI checks peaking only. In a fresh fixture enter base + `0x4e107c`, frame 32, cleared registers, A2=ctx, A3=out, byte ctx+605=6; stop before base + `0x4e1186`. Read six LE u16 at out (w,h,n,d,x,y). Stock `[392,288,7,6,28,0]`; setting only `0x5ec3b4` to halfwords 2,1 in guest RAM produced `[672,288,2,1,65424,0]`. [b0](../../build/OLY_E_126_1100_0000_0000/b0.bin) `0x4e10c4–0x4e10f2` recognises 3:2, 16:9 and 7:5 for the height path at `0x4e10f4`; other non-4:3 pairs fall to `0x4e1133`.

### Inferences
1. Route 2:1 through the height calculation, preserving native cases and the separate mode path before `0x4e107c`. Require `[448,192,2,1,0,48]` in this coordinate system. Trace the other ratio reference at `0x4e1dea`. Do not assume 448×288 is the LCD raster.
2. Run [guest](../../emulator/check_pen.mjs) width `0x4b1ef4` and height `0x4b1f08` separately, base-relative, frame 0, D0=6, D1=column, stop at `done`, read D0. For columns `0,13,11,3,8,7,6,5` require `4608×2304, 3200×1600, 2560×1280, 1920×960, 1600×800, 1280×640, 1024×512, 640×320`. Check all 22 columns against stock for IDs 1,3,2,4,9; audit auxiliary sizes and nulls. Reject invalid indices upstream, guard output bounds and fail on faults or timeout.
3. On camera use a fixed grid, 4:3 control, then select 2:1 from both surfaces. Check wrap, cancel, reboot, AF near bars, magnification and return. Capture JPEG and RAW+JPEG at every [pixel count](https://download.omsystem.com/pages/inst/epl8/manual_epl8_ENU.pdf#page=125), plus RAW alone. Repeat with a film look and Natural. Compare decoded dimensions, circles, edge marks, playback, zoom and thumbnails. Verify the uncropped RAW shows detail above and below; inspect numeric crop tags and the playback frame against the JPEG. Reject stretched content, baked bars, old 7:6 metadata, stale look, card errors or native regressions. Restore 4:3 and retain originals.

### Gaps
- The bounded checks bypass callers. The Large pair passed. Check the other JPEG sizes, playback and a film look on camera.
