# E-PL8 2.7 · XPN 65:24 (#193)

## Builds: reproduce and rebuild

| Spec | SHA-256 | State |
|---|---|---|
| `builds/e-pl8-v27-crops-exif-2.json` | `c560da58907b56ec20bd0fd3046343fa972dc324294c9863ed130f1426596326` | On camera, [XPN capture and both descriptions passed with two looks and Natural](../releases/e-pl8-v27-crops-exif-test.md#orf-revision-camera-result). Startup remains open. |
| `builds/e-pl8-v27-crops-exif.json` | `c30735abbe80b573add83479fcd22bd6e9e6998a6e145ccaaf997dfad0f5fd5d` | On camera, [XPN files with TRI-X 400, LEICA M and Natural passed](../releases/e-pl8-v27-crops-exif-test.md#first-camera-result). Startup remains open. |
| `builds/e-pl8-v27-crops-film-2.json` | `f671ed6963680e9ded0307a44f93a15c82b70e0dc3a35bf2cab6347af38af5ae` | On camera, badge passed. [XPN live view briefly looks squashed at power-on](../releases/e-pl8-v27-crops-test.md#brief-distortion-on-power-up), then corrects itself. |
| `builds/e-pl8-v27-crops-display-4.json` | `51e32839524e3fe57ff212896e3cbc8867734b8b0ef36025a14b725dc257c887` | On camera, immediate review passed; film look pending |
| `builds/e-pl8-v27-crops-display-3.json` | `1fd71f53815f9edc6c85fe3ab2b18e49412e0c8f3a2bea1a2bb0a3e7a52dd30f` | Superseded `a9f3096`: live preview, overlay, XPN files and playback passed; immediate review failed |
| `builds/e-pl8-v27-crops-display-2.json` | `bfb6a771109c30d02d567f1d5d390a00f702302f6ba31a0ee47177cc8f0077d4` | Superseded `aba9b27`: boot and boxes passed, grid and wide preview failed |
| `builds/e-pl8-v27-crops-display.json` | `264eb1e49aa8ec44ed634ccb0c18f7530699a3ea853019d5a3bc098337219566` | Superseded `5f81924`, missing restart icon |
| `builds/e-pl8-v27-xpn.json` | `9dacada91f0f6cead8d98b8d45257aba65822d830a2c1dfc0767b69f02ef11b9` | Built, emulator checked |
| `builds/e-pl8-v27-crops.json` | `92f00c3caff19313db431164a5386dc791ea72f3c04ae27148b4330692373af3` | `_C270219` Large JPEG and ORF passed; framing failed (288×240 lookup) |
| `builds/e-pl8-v27-xpn.json` | `2cab726c87e09f1eedca0908ac89ded2126767ee54b76bb212ae382438754aab` | Superseded `6ef5a9d` |
| `builds/e-pl8-v27-crops.json` | `ceb56d016936f335a2aa5098366b08219def4741001507e6f14ed3d6c840fe52` | Superseded `6ef5a9d` |

```sh
python3 -I tools/fetch.py e-pl8
python3 -I tools/epl8_crops.py
python3 -I tools/make.py builds/e-pl8-v27-xpn.json builds/e-pl8-v27-crops.json
```

ORF revision: `python3 -I tools/fetch.py e-pl8`, optionally
`python3 -I tools/epl8_exif.py --orf` with the pinned built-in EXIF spec
and [MN10300 toolchain](issue-207-epl8.md#orf-description-revision), then
`python3 -I tools/make.py builds/e-pl8-v27-crops-exif-2.json`.

Built-in EXIF: `python3 -I tools/fetch.py e-pl8`, optionally [regenerate
with jq from the pinned badge and EXIF specs](issue-207-epl8.md#isolated-startup-controls),
then `python3 -I tools/make.py builds/e-pl8-v27-crops-exif.json`.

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

For the earlier builds, omit the middle step to use the checked-in specs. The Python generator
checks stock 1.1, size mirrors and padding and writes all five specs.
No base spec or compiler. Building requires om-emu and `build/node/bin/node`.
[Evidence and camera test](../releases/e-pl8-v27-crops-test.md).

## Which slot can carry XPN without losing 3:4?

### Takeaway
Keep code 9. Try code 7 only after checking all callers. This changes a side crop into the widest letterbox; E-P1's slot assignment would remove an advertised E-PL8 feature. [Issue](https://github.com/Ilia/pen-ep-mods/issues/193) · [E-P1 mapping](../../research_notes/E-P1%20aspect%20ratios/build_ar2.py#L10)

### Cited Findings
- [Olympus pp. 56, 85, 125, 138](https://download.omsystem.com/pages/inst/epl8/manual_epl8_ENU.pdf#page=56) documents shooting at 4:3, 16:9, 3:2, square and 3:4, with cropped JPEG, uncropped RAW, saved aspect information and a playback outline. 3:4 also appears in editing. [E-P1's later builder](../../research_notes/E-P1%20aspect%20ratios/build_ar7.py#L29) uses the short label XPN after 21:9.
- **Verified bytes:** follow [E-PL8 unpack](epl8-draft-research.md#reproduce-the-baseline). [Decoded b0](../../build/OLY_E_126_1100_0000_0000/b0.bin) SHA-256 `14c68eba790445f4b33692a80eafd10b1265eb6633c1e180b6089c8c225fedbd`; add `0x7d971020` to file offsets for guest addresses. [b1](../../build/OLY_E_126_1100_0000_0000/b1.bin) UTF-16LE `0x54113e` Image Aspect, `0x5425e0` starts 16:9, 4:3, 3:2, 6:6, 3:4. No UTF-16LE `65:24` found.
- [b0](../../build/OLY_E_126_1100_0000_0000/b0.bin) `0x33c0f0` (270) → `0x339f32`; `0x33cde8/0x33cdfc` (511/512) → `0x33a344`. Pointer +4, count 5 at +12, width 1 at +14. Both byte lists `01 03 02 04 09` match manual order. Code 9 at `0x5a9286` is 2592×3456, 3:4; code 7 at `0x5a927a` is 4144×3456, 6:5 (`<HHBB`). The normal lookup branch at `0x4498ea` rejects zero and IDs ≥10.
- [b0 code 7](../../build/OLY_E_126_1100_0000_0000/b0.bin) ratio 6:5 at `0x19fa1c` (bytes) and `0x5ec3b8` (LE halfwords); ID/size at `0xab95f8` (`<IHH`) and `0xb1cc14` (`<III`). Width/height rows `0x5e1758/0x5e18e4` contain 22 LE halfwords each. [Guest getters](../../emulator/check_pen.mjs) returned 4144×3456 at 0 and 19, 2304×1920 at 11 and zero at 21; code 9 returns 576×768 at 21.

### Inferences
- Coordinate a single selector extension with 5:4 (5), 2:1 (6), 21:9 (8), XPN (7). Preserve native order and map the cursor by value rather than numeric order. Trace list permissions, write/readback, persistence, icons and Live Control bounds. Relocate only confirmed shooting lists. Check the five native pairs per key at `0xcf9d2e` (11 LE halfwords per record) for another fixed limit.
- Change all proven width classifications to height for XPN, including scaled crops, AF/face limits and playback caps. Trace the second ratio reader `0x4e1dea`, auxiliary sizes, thumbnails, remaining-count estimate and metadata separately. [E-P1 arithmetic](../../research_notes/E-P1%20aspect%20ratios/build_ar2.py#L10) keeps 32/65 of 4:3 height, or 24/65 of scaled width. At 4608 wide ideal height is 1701.42; trial 1704 leaves 876 lines each side vertically versus 740 for trial 21:9. Use wide intermediates: 4608×24 exceeds unsigned 16 bits.

### Gaps
- No proof code 7 is free in other modes, stored presets or imported images. Stop if reassignment breaks 6:5 playback or the firmware cannot describe the actual RAW crop. GUI ownership, column 21, sensor path and encoder alignment are unresolved.

## How do we prove this is XPN rather than 21:9?

### Takeaway
Compare the two ratios on the same marked subject and preserve the 3:4 control. A label or plausible thumbnail cannot establish the field of view. [Acceptance](https://github.com/Ilia/pen-ep-mods/issues/193)

### Cited Findings
- **Executed in [check_pen.mjs's fixture](../../emulator/check_pen.mjs)** with profile 126, frame 32, zeroed registers, A2=ctx, A3=out, ctx+605 byte=7. Enter base + `0x4e107c`, stop before base + `0x4e1186`. Six LE halfwords at out (w,h,n,d,x,y) were `[403,288,6,5,22,0]`. Changing only `0x5ec3b8` in guest RAM to 65,24 returned `[910,288,65,24,65305,0]`. [b0](../../build/OLY_E_126_1100_0000_0000/b0.bin) `0x4e10c4–0x4e10f2` admits only 3:2, 16:9 and 7:5 to height logic `0x4e10f4`; the other non-4:3 pairs take width logic `0x4e1133`. The existing CLI tests peaking only.

### Inferences
1. Require `[448,141,65,24,0,73]` for the height branch with integer truncation, allowing a one-unit opposite-margin difference. Compare 21:9 `[448,164,21,9,0,62]` and stock 3:4 `[252,288,3,4,98,0]`. Guard buffers and fail on wrapped margins, timeouts or faults. This coordinate space is not a measured LCD raster.
2. Enter base + `0x4b1ef4` (width), `0x4b1f08` (height) separately, frame 0, D0=7, D1=column; run to `done`, read D0. For `0,13,11,3,8,7,6,5` trial nearest-eight heights give `4608×1704, 3200×1184, 2560×944, 1920×712, 1600×592, 1280×472, 1024×376, 640×240`. Confirm legal rounding before pinning. Compare all 22 columns for native IDs and trace every reachable null.
3. On camera select XPN via Image Aspect and Live Control. Test wrap, cancellation and reboot. Shoot a fixed grid with marks between the proposed 21:9 and XPN edges. XPN must exclude them, retain full width and preserve circles. Compare 4:3, 3:4, 16:9 and 21:9 if available. Check AF, magnify, both bar edges with peaking off/on, playback, zoom and thumbnail. [E-P1 edge test](../releases/e-p1-v2.7-crop-test.md)
4. Capture every size as JPEG and RAW+JPEG, plus RAW alone; repeat with a film look and Natural. Verify dimensions and absence of baked bars. Decode full RAW against 4:3, inspect numeric crop tags and compare the RAW frame to JPEG landmarks. Reject stale 6:5 or 21:9 tags, cropped RAW, shifted framing, look loss or native regressions. Retain originals and return to 4:3.

### Gaps
- The owner confirmed the immediate review correction. XPN files with TRI-X 400 and LEICA M passed on both built-in EXIF builds. The brief power-on distortion remains open.
