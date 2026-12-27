# E-PL8 2.7 · Cinematic 21:9 (#192)

## Builds: reproduce and rebuild

| Spec | SHA-256 | State |
|---|---|---|
| `builds/e-pl8-v27-crops-film-2.json` | `f671ed6963680e9ded0307a44f93a15c82b70e0dc3a35bf2cab6347af38af5ae` | On camera, badge passed. Brief startup distortion reported with a saved crop; ratio unspecified. |
| `builds/e-pl8-v27-crops-display-4.json` | `51e32839524e3fe57ff212896e3cbc8867734b8b0ef36025a14b725dc257c887` | On camera, shared immediate review check passed; 21:9 peaking edges pending |
| `builds/e-pl8-v27-crops-display-3.json` | `1fd71f53815f9edc6c85fe3ab2b18e49412e0c8f3a2bea1a2bb0a3e7a52dd30f` | Superseded `a9f3096`: live preview and overlay passed, immediate review failed on XPN |
| `builds/e-pl8-v27-crops-display-2.json` | `bfb6a771109c30d02d567f1d5d390a00f702302f6ba31a0ee47177cc8f0077d4` | Superseded `aba9b27`: boot and boxes passed, grid and wide preview failed |
| `builds/e-pl8-v27-crops-display.json` | `264eb1e49aa8ec44ed634ccb0c18f7530699a3ea853019d5a3bc098337219566` | Superseded `5f81924`, missing restart icon |
| `builds/e-pl8-v27-219.json` | `6a383634e53c5bbfa5a8f5fa5dee3679d7ae41d0c2df0ea38bf476c714d797f4` | Built, emulator checked |
| `builds/e-pl8-v27-crops.json` | `92f00c3caff19313db431164a5386dc791ea72f3c04ae27148b4330692373af3` | `_C270218` Large JPEG and ORF passed; framing failed (320×228 lookup) |
| `builds/e-pl8-v27-219.json` | `ffe84b6899528c2f0e87b2ff1dc874732132265fdc5dddd46215729f70e00017` | Superseded `6ef5a9d` |
| `builds/e-pl8-v27-crops.json` | `ceb56d016936f335a2aa5098366b08219def4741001507e6f14ed3d6c840fe52` | Superseded `6ef5a9d` |

```sh
python3 -I tools/fetch.py e-pl8
python3 -I tools/epl8_crops.py
python3 -I tools/make.py builds/e-pl8-v27-219.json builds/e-pl8-v27-crops.json
```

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

## Can E126 reuse the 7:5 slot?

### Takeaway
Code 8 is the best trial because stock 7:5 already crops height. One E126 routine recognises the literal pair 7,5, so changing the table alone loses the height path. [Issue](https://github.com/Ilia/pen-ep-mods/issues/192) · [E-P1 comparison](../../research_notes/E-P1%20aspect%20ratios/build_ar2.py)

### Cited Findings
- [Olympus pp. 56, 125, 138](https://download.omsystem.com/pages/inst/epl8/manual_epl8_ENU.pdf#page=56) documents Image Aspect and Live Control: 4:3, 16:9, 3:2, square and 3:4. JPEG is cropped; RAW retains the full field and aspect information with a playback outline. [E-P1](../../research_notes/E-P1%20aspect%20ratios/build_ar2.py#L10) replaces 7:5 with 21:9, scaling height by 4/7. Its XPan allocation conflicts with native E126 3:4.
- **Verified offsets.** Use [E-PL8 fetch and unpack](epl8-draft-research.md#reproduce-the-baseline). [b0](../../build/OLY_E_126_1100_0000_0000/b0.bin) SHA-256 `14c68eba790445f4b33692a80eafd10b1265eb6633c1e180b6089c8c225fedbd`; add `0x7d971020` to file offsets for guest PCs. [b1](../../build/OLY_E_126_1100_0000_0000/b1.bin) UTF-16LE `0x54113e` Image Aspect, `0x5425e0` begins 16:9, 4:3, 3:2, 6:6, 3:4. No UTF-16LE `21:9` found.
- [b0](../../build/OLY_E_126_1100_0000_0000/b0.bin) descriptors `0x33c0f0` (270) → `0x339f32`, `0x33cde8/0x33cdfc` (511/512) → `0x33a344` each have pointer +4, count 5 at +12, width 1 at +14, sequence `01 03 02 04 09`. This matches manual order, not proof of which setting drives each UI.
- [b0 code 8](../../build/OLY_E_126_1100_0000_0000/b0.bin) is 7:5 at `0x19fa1e` (bytes), `0x5ec3bc` (LE halfwords), `0x5a9280` (`<HHBB` 4608,3288,7,5). ID/size repeats at `0xab9600` (`<IHH`) and `0xb1cc20` (`<III`). Width and height rows `0x5e1784/0x5e1910` are 22 LE halfwords. [Guest getters](../../emulator/check_pen.mjs) returned 4608×3288 at 0 and 19, 2576×1840 at 11, zero at 21 versus 768×432 for 16:9.

### Inferences
- Trace setting reads and writes, list sharing, persistence and off-menu uses of 8. Keep IDs 1,3,2,4,9 and coordinate with 5:4 (5), 2:1 (6) and XPN (proposed 7). Extend only verified shooting lists, bounds, icons and text in both selectors. Check the five native pairs per size at `0xcf9d2e` (11 LE halfwords per record) for independent limits.
- Route 21,9 to the height path. Audit the second ratio reference `0x4e1dea`, sensor crop, scaled jobs, AF/face bounds, preview, playback caps, thumbnail and metadata for 7:5 constants. Use 3/7 of scaled width; ideal L height 1974.86, centred. [E-P1 rounding precedent](../../research_notes/E-P1%20aspect%20ratios/build_ar2.py#L51) suggests 1976 lines (740 off each side vertically) if the E126 encoder accepts an eight-line grid.

### Gaps
- Column 21, duplicate tables, RAW metadata encoding and physical LCD mask composition need consumer traces. No evidence yet that all output paths support the proposed rounding.

## How should the letterbox and peaking be tested?

### Takeaway
The stock arithmetic failure is reproducible. Test the bars independently of intentional peaking on real detail. [E-P1 border investigation](issue-163-crop-border-peaking.md)

### Cited Findings
- **Executed with [check_pen.mjs](../../emulator/check_pen.mjs) helpers**, profile 126. Enter base + `0x4e107c`, frame 32, cleared registers, A2=ctx, A3=out, byte ctx+605=8; stop at base + `0x4e1186`. Six LE halfwords at out (w,h,n,d,x,y) were `[448,274,7,5,0,7]`. Replacing only the halfwords at `0x5ec3bc` in guest memory with 21,9 yielded `[784,288,21,9,65368,0]`. [b0](../../build/OLY_E_126_1100_0000_0000/b0.bin) `0x4e10c4–0x4e10f2` tests 3:2, 16:9 and 7:5 before `0x4e10f4`; unmatched non-4:3 pairs use width at `0x4e1133`.
- `node emulator/check_pen.mjs 126 < build/OLY_E_126_1100_0000_0000/b0.bin` passed two stock peaking controller updates. [This check](../../emulator/check_pen.mjs) does not render pixels. [E-P1 synthetic evidence](issue-163-crop-border-peaking.md#why-two-ratios) implicates sampling across a bar, not a confirmed E126 fault.

### Inferences
1. Expect `[448,164,21,9,0,62]` with integer truncation in this coordinate system. Reject overflow, stale 7:5, faults, timeout and guard writes. Compare native outputs before/after. For sizes enter base + `0x4b1ef4` (W) or `0x4b1f08` (H), frame 0, D0=8, D1=column, run to `done`, inspect D0. For `0,13,11,3,8,7,6,5`, trial targets are `4608×1976, 3200×1368, 2560×1096, 1920×824, 1600×688, 1280×552, 1024×440, 640×272`. Verify alignment before pinning; audit all 22 columns including zero sentinels.
2. If a pixel sampler is located, feed constant luma with dark bars, both edge parities and a real step just inside. Require no paint from the bars and retained interior response. On camera lock MF on a defocused wall. Photograph LCD OFF/ON for every available peaking sensitivity and colour, then focus text just inside both edges. Repeat switching 16:9 → 21:9 → XPN if available → 4:3, magnify and return. Reject bright seams, flicker, lost real edges or marks in files. [Comparison procedure](../releases/e-p1-v2.7-crop-test.md)
3. Test both selectors, wrap/cancel/reboot and all native choices. Shoot a fixed grid at each size, JPEG, RAW+JPEG and RAW alone. Check top/bottom symmetry, circles, AF, playback/zoom, thumbnails and actual JPEG dimensions. Verify detail outside the frame in uncropped RAW and match numeric crop tags and playback outline to the JPEG. Reject 7:5 tags, baked bars or an XPN-sized crop. Restore 4:3 and keep originals.

### Gaps
- The Large pair passed. Check playback and false peaking along both 21:9 mask edges on camera.
