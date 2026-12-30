# E-P3: qualify independent RGB tone curves

[Issue #247](https://github.com/Ilia/pen-ep-mods/issues/247) · P1 · E-P3 2.8 · Static research, 30 December 2026. No candidate built. The first question is whether the existing three-channel route can carry a reversible, slot-specific adjustment without changing other modes.

## Routine replay, 31 December 2026

With `om-emu` at `291b4ab96180655dbcd89f1fb5f1491a1bc18c8e`, I replayed the
stock routine on the unpacked MAIN below (SHA-256 `cbb40cf70deebd5371cc11e52a011efe4738ab245f18634e4cface57070343de`).
**85 and 87 share the same RGB records.** A record change reaches both codes,
including both alternate inputs. To change only one code requires a separate selection.

Reproduction protocol, in emulator memory only:

1. Load MAIN at `0x6E601420`. Enter `0x6E763291` with SP 20 bytes below the
   caller stack, MDR and caller stack word zero set to the return breakpoint.
   A0, A1 and caller stack +16 point to three cleared output words.
2. Sweep mode 0–255 at +12, D0 0/1, bypass 0/1 at +4, flags 0/128/7/4
   at +8 and D1 0/1 (second column). Require the return breakpoint and restored SP.
   For each row of 18 curves expect first index 16 on bypass, otherwise
   4 for 71/80, 6 for 72/81, 8 for 85/87, 14 for 102/103 or 2 × D0.
   Add D1 except for index 8, where the offset is 3 × D1 plus channel.
3. Check all pointers and 512 bytes per channel against the original MAIN. Repeat
   with the 24 RGB pointers redirected to independent emulator buffers, first
   identical, then one channel at a time with interior codes raised by
   `round(48 × x × (1 − x))`, x normalised between each curve's endpoints.
   Restore all pointers and replay stock. Compare the entire MAIN to its original.

All six passes completed 8,192 calls each. Only 32 calls per pass used RGB.
The bends changed 1,321 red, 1,408 green and 850 blue samples respectively
across eight columns. The original 72 curves stayed intact and MAIN matched after
restoration. The buffers belonged to the harness, not a proposed camera allocation.
No image was built. This exercise cannot establish the caller used on a real shot,
the upload path, available RAM, persistence, or JPEG colour.

Settings expectation: no changes. Replaying the archived E085 stock report
`d18369e762f83074821cfe71d6e34902409a37e8a65479205d6be2110e213b8c` through
`python3 -I camera/pen_camera.py snapshot e-p3 REPORT` on main `efc5a6a` and
this branch, then `python3 -I camera/pen_camera.py check BEFORE AFTER`, gave `[]`.
This checks report handling only. The isolated routine does not export settings;
full guest cancel, restart and stored banks remain unobserved.

## Stock findings

I checked E085 1.6 against the [stock digest](../../tools/fetch.py) `1fb43cbd58ba5d16672bcf304546c4787c279a29f6eb5c5e7626351a5a2a1e13`. Using [oe.unpack](../../tools/oe.py), take the first block's code and subtract `0x6E601420` from each address below. Read eight little-endian 32-bit pointers per record. Each points to 256 little-endian 16-bit samples. These are file measurements, not camera results.

| Record | Address | Column 0 pointer | Sample 128, columns 0–7 |
|---|---|---|---|
| Default | `0x6E967794` | `0x6E93C730` | 858, 957, 858, 910, 751, 957, 858, 957 |
| Cross Process red | `0x6E967814` | `0x6E93D730` | 975, 1010, 975, 999, 889, 1010, 975, 1010 |
| Green | `0x6E967834` | `0x6E93D930` | 973, 1007, 973, 995, 912, 1007, 973, 1007 |
| Blue | `0x6E967854` | `0x6E93DB30` | 1014, 1023, 1014, 1023, 945, 1023, 1014, 1023 |

The 72 slices from `0x6E93C730` up to `0x6E945730` have 34 distinct byte sequences. The 24 Cross Process entries have 12 distinct sequences. Identical bytes do not establish interchangeable pointers or shared ownership. Against the E108 mode 85/87 mapping in #248, columns 0, 2, 5 and 6 match on all channels; the other four differ. The largest corresponding difference is 313 codes. Never transplant a whole E-P5 record.

The [site map](issue-138-e-p3-baseline-site-map.md) and [earlier port](../../tools/port_film_xp.py) identify selection at `0x6E7632A4`. The [ten-slot build](https://github.com/Ilia/pen-ep-mods/blob/89776dfb31513f498d7e9184edba33d6140c065d/docs/specs/issue-211-e-p3-ten-art-slots.md) uses ART 8 codes 85/87 but leaves the later slots' native colour stages alone. A built-in RGB route does not mean the SD loader can set it.

## Investigation and design

**Host check, 31 December 2026.** From the checkout root run `python3 -m pytest -q camera/rgb/test_e085.py`.
For the stock file verified above, pass `oe.unpack(data)[0][0].code` to `camera/rgb/e085.py`'s `cross_process`.
It verified all 24 pointers against the independent interleaving rule: row stride 18, first red at 8,
second red at 11, then green and blue. SHA-256 of the full 72-table region:
`39eac44bde3ed4edde976f5bb683da475890b0b20ee41a1a53fa4ef572c1adcd`.
The tests check all samples, channel swaps, aliases and truncation. This is a stock data check;
actual guest selection, settings, capture and recovery remain open.

1. Freeze stock and the exact combined baseline selected for #126/#148. Compare records, targets and bytes against **both**: earlier Portra conversions may already replace tables. Derive an independent expected map from each baseline before constructing a probe.
2. Trace actual callers in stills, live view and RAW edit separately. Log stored mode, effect code, variant, column inputs, all three resolved pointers and uploaded bytes. Exercise every selector branch including 71/80, 72/81, 85/87, 102/103 and default. Cover all eight columns, bypass and invalid-code fallback in the routine harness. Record combinations not seen in a running guest.
3. Use ART 8 as a laboratory control only after proving its actual route. Start with copies identical to the selected baseline column. Then alter one channel at a time with a smooth midtone bend, preserving endpoints, range and monotonicity where present. Preserve native base gamma; a straight ramp is not the identity for this test. Keep Y, wheel, WB, gain and region inputs fixed.
4. Prefer private tables and explicit routing for the target selection. A full private set costs 24 × 512 = 12,288 bytes plus 96 bytes of pointers before alignment or code. Check reset copy limits, concurrent reader lifetime, bank capacity and overlap with the ten-slot reader. If there is no verified space, return a feasibility result. Do not assign a file section or overwrite shared stock data.

## Acceptance

- Compare every unrelated pointer and all 512 target bytes for each channel against the accepted image. Detect a red/blue swap, one wrong column, one corrupted endpoint, an alias to another slot and bypass leakage. Re-select after changing slots and after restart. The identity control must preserve the image path.
- In the integrated guest verify ART 1–10, invalid/missing files, cancellation, RAW+JPEG record integrity and still/live transitions. Compare preview wake gaps and displayed frames with the same baseline and ART 1 → 2 → 1 lead-in; report timing separately from JPEG results.
- On camera, use #246 neutral and coloured ramps below clipping. Each single-channel change must match the predicted direction and differ from repeat noise. Return to the baseline and check unaffected modes. Test #244 separately before using playback as a substitute.
- Deliver the selector map, memory budget, timing comparison, limitations and per-route verdict to #114. A routing pass without JPEG evidence remains experimental.

Follow [settings regression](issue-212-pen-camera.md) before staging and merging. Predeclare Picture Mode 169 and variant transitions, check boot, selection, cancel and restart on matched builds, and retain real bank reads for any missing coverage. Require image, startup and recovery checks. Any follow-up build needs a tracked spec, reproducible builder, digest and issue result.
