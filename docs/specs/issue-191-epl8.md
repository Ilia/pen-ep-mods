# E-PL8 2.7 · Medium-format 5:4 (#191)

## Builds: reproduce and rebuild

| Spec | SHA-256 | State |
|---|---|---|
| `builds/e-pl8-v27-crops-film-2.json` | `f671ed6963680e9ded0307a44f93a15c82b70e0dc3a35bf2cab6347af38af5ae` | On camera, badge passed. Brief startup distortion reported with a saved crop; ratio unspecified. |
| `builds/e-pl8-v27-crops-display-4.json` | `51e32839524e3fe57ff212896e3cbc8867734b8b0ef36025a14b725dc257c887` | On camera, shared immediate review check passed; confirm 5:4 framing and playback |
| `builds/e-pl8-v27-crops-display-3.json` | `1fd71f53815f9edc6c85fe3ab2b18e49412e0c8f3a2bea1a2bb0a3e7a52dd30f` | Superseded `a9f3096`: live preview and overlay passed, immediate review failed on XPN |
| `builds/e-pl8-v27-crops-display-2.json` | `bfb6a771109c30d02d567f1d5d390a00f702302f6ba31a0ee47177cc8f0077d4` | Superseded `aba9b27`: boot and boxes passed, grid and wide preview failed |
| `builds/e-pl8-v27-crops-display.json` | `264eb1e49aa8ec44ed634ccb0c18f7530699a3ea853019d5a3bc098337219566` | Superseded `5f81924`, missing restart icon |
| `builds/e-pl8-v27-54.json` | `329279f595f010b614cc25939a7b67a657bc70895de890130403b3f29b20f445` | On camera, Large JPEG and ORF passed |
| `builds/e-pl8-v27-crops.json` | `92f00c3caff19313db431164a5386dc791ea72f3c04ae27148b4330692373af3` | `_C270216` Large JPEG and ORF passed; 5:4 preview unverified |
| `builds/e-pl8-v27-54.json` | `5b6c0a74cf7a664f10d6f26d56dae63bedd81ad4d511ad29bc91a03295f30a79` | Superseded `6ef5a9d` |
| `builds/e-pl8-v27-crops.json` | `ceb56d016936f335a2aa5098366b08219def4741001507e6f14ed3d6c840fe52` | Superseded `6ef5a9d` |

```sh
python3 -I tools/fetch.py e-pl8
python3 -I tools/epl8_crops.py
python3 -I tools/make.py builds/e-pl8-v27-54.json builds/e-pl8-v27-crops.json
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
[Evidence and camera test](../releases/e-pl8-v27-crops-test.md). On 27 December
2026 the E-PL8 1.1 pair `_C270214` had a decoded 4320×3456 JPEG matching
EXIF and a 4640×3472 LibRaw sensor array with 4608×3456 active pixels.
Olympus ImageProcessing tag `0x1113` gave inclusive bounds (144,0,4463,3455)
in the ORF and (0,0,4319,3455) in the JPEG. The RAW crop is centred.
Preview, Live Control, playback and restart still need owner confirmation.

## Shooting Menu 1 selector experiment

On E126 1.1, run `emulator/epl8/boot.mjs` with `--card blank MENU RIGHT DOWN DOWN DOWN DOWN RIGHT UP`.
For each fresh process, change one byte of `fw.rom` after the stock check
and before creating `BootLab`. This tests the decoded image in memory only.

| Change | Result after UP from 4:3 | RGB SHA-256 |
|---|---|---|
| MAIN `0x339f36`, 9 → 5 (record 270) | Stayed at 4:3, Large 4608×3456 | `9a5d38171532b92b30b0de60907d4953162d1707d1a6589c9cc26efec967253c` |
| MAIN `0x33a348`, 9 → 5 (records 511/512) | Wrapped to 3:4, Large 2592×3456 | `cb70c1a604afeb479227c0331c8feb3be58116a7ef118727b8fd36830bdaec42` |

Record 270 affects the shooting picker. The replacement alone did not
display 5:4. Trace the separate validation and label lookup before adding
a sixth entry. Keep 3:4 in the shipped list.

## Is 5:4 already implemented?

### Takeaway
Start with stock code 5. E126 computes the expected side crop and eight output sizes in emulation. A zero auxiliary size makes a menu-only release premature. [Issue](https://github.com/Ilia/pen-ep-mods/issues/191) · [E-P1 research](../../research_notes/E-P1%20aspect%20ratios/README.md#1-what-the-bytes-say)

### Cited Findings
- [Olympus pp. 56, 85, 125, 138](https://download.omsystem.com/pages/inst/epl8/manual_epl8_ENU.pdf#page=56) documents Image Aspect and Live Control, cropped JPEG, uncropped RAW with aspect information and a playback frame. Shooting offers 4:3, 16:9, 3:2, 1:1 and 3:4. Playback editing has its own restrictions. [E-P1](../../research_notes/E-P1%20aspect%20ratios/README.md#1-what-the-bytes-say) also has hidden 5:4 but a different native list and resolution.
- Follow the E-PL8 [unpack steps](epl8-draft-research.md#reproduce-the-baseline). **High confidence:** offsets below are in [decoded b0](../../build/OLY_E_126_1100_0000_0000/b0.bin), SHA-256 `14c68eba790445f4b33692a80eafd10b1265eb6633c1e180b6089c8c225fedbd`, guest base `0x7d971020`. [b1](../../build/OLY_E_126_1100_0000_0000/b1.bin) UTF-16LE `0x54113e` reads Image Aspect, `0x5425e0` starts 16:9, 4:3, 3:2, 6:6, 3:4. No literal UTF-16LE `5:4` found.
- [b0](../../build/OLY_E_126_1100_0000_0000/b0.bin) has `01 03 02 04 09` at `0x339f32` and `0x33a344`. Descriptor `0x33c0f0` (270) points to the first; `0x33cde8` (511) and `0x33cdfc` (512) share the second. Pointer +4, count 5 at +12, width 1 at +14. Matches stock order, but no proof all three are shooting settings.
- [b0](../../build/OLY_E_126_1100_0000_0000/b0.bin) 5:4 is at `0x19fa18` (bytes), `0x5ec3b0` (LE halfwords), `0x5a926e` (`<HHBB` 4320,3456,5,4); ID 5 with 4320×3456 recurs at `0xab95e8` (`<IHH`) and `0xb1cbfc` (`<III`). Size rows `0x5e1700/0x5e188c` contain 22 LE halfwords each. The distinct table at `0xcf9d2e` has eight records of a key and five size pairs matching native order, e.g. key 0 ends in 2592×3456.

### Inferences
- Preserve height, retain 15/16 of width, removing 144 pixels each side in 4608×3456 output coordinates. Use 5 as a control for the shared selector before attempting new wide ratios. Trace ID readers through menu, Live Control, confirmation and saved state. Allocate labels and icons for each surface, relocate only proven lists and adjust bounds; isolate playback editing and keep code 9.

### Gaps
- Unknown whether the five-pair table is display-only. Identify its reader and limits, the purpose of column 21, the actual still crop, AF bounds and RAW writer. Do not synthesise sizes or expose the option until missing consumers have a safe path.

## How can we prove native behaviour?

### Takeaway
Keep stock arithmetic as the test oracle. Compare unmodified and selected paths before considering changes to the image pipeline. [Acceptance](https://github.com/Ilia/pen-ep-mods/issues/191)

### Cited Findings
- **Executed in [om-emu via the check_pen fixture](../../emulator/check_pen.mjs).** Use profile 126 with decoded MAIN; add base to PCs. Reset with `enter` for each call, frame 0, D0=5, D1=column. Run width `0x4b1ef4` and height `0x4b1f08` to `done`, read D0. Columns `0,13,11,3,8,7,6,5` returned `4320×3456, 3040×2432, 2400×1920, 1840×1472, 1440×1152, 1200×960, 960×768, 640×512` respectively. Column 19 repeats L; 21 returns 0×0 for 5 versus 800×600 for 1. These are lookup results, not measured files. [Size keys](../../build/OLY_E_126_1100_0000_0000/b0.bin) · [stock pixel counts](https://download.omsystem.com/pages/inst/epl8/manual_epl8_ENU.pdf#page=125)
- **Geometry executed.** [b0](../../build/OLY_E_126_1100_0000_0000/b0.bin) `0x4e107c` to breakpoint `0x4e1186`, frame 32, zeroed registers except fixture setup, A2=ctx, A3=out, byte ctx+605=5. Six LE halfwords at out give `[420,288,5,4,14,0]` (w,h,n,d,x,y); 1 gives `[448,288,4,3,0,0]`, 9 gives `[252,288,3,4,98,0]`. Stock CLI alone exercises peaking only.

### Inferences
1. Replay both checks for the candidate. Require identical native outputs over all 22 columns and the above geometry. Guard output buffers, reject invalid IDs at the caller and fail on faults, timeout, zero sizes reaching a scaler, or a fifth-pair overrun. Trace the second ratio reader at `0x4e1dea`. Confirm actual UI selection reaches these paths; the synthetic check bypasses selection.
2. On a tripod shoot a marked grid and circles at each native ratio then 5:4 via both selectors. Check labels, cursor wrap, cancel, sleep, restart, portrait orientation, face/AF near side boundaries and magnify. Expect the same vertical field as 4:3. Reject a rotated 4:5 image, horizontal squeeze, bars in the JPEG or a shifted centre.
3. Shoot each listed size in JPEG and RAW+JPEG plus RAW alone. Compare JPEG dimensions and edge landmarks with preview, thumbnail, playback and zoom. Decode RAW ignoring crop; prove both side strips remain against 4:3. Inspect numerical crop rectangle and aspect tags and check RAW playback outlines the JPEG. Repeat all five native settings including 3:4 after switching back, and verify stock 4:3 playback editing. Keep originals and restore 4:3.

### Gaps
- The Large pairs passed. Compare the 5:4 frame and playback with the saved JPEG on camera.
