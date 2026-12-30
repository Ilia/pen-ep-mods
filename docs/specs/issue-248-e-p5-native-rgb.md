# E-P5: qualify independent RGB curves without changing shared modes

[Issue #248](https://github.com/Ilia/pen-ep-mods/issues/248) · P1 · E-P5 2.8 · Static study, 30 December 2026. No new firmware. Separate a proof of the native selector from SD file support (#160) and from a camera colour result.

## What already exists

The [E108 film notes](https://github.com/Ilia/pen-ep-mods/blob/06f7ba8908b91ff85e997a0575091fb0a2b32682/docs/specs/issue-153-e-p5-film-looks.md) and [selector replay](https://github.com/Ilia/pen-ep-mods/blob/06f7ba8908b91ff85e997a0575091fb0a2b32682/emulator/e108/tones.test.mjs) identify the two call sites `0x7E22ED8D` and `0x7E2342B0`, selector `0x7E22F5D4` and the bypass input. BODY 1.G sends modes 71, 72, 80 and 81 to Natural. Modes 147 and 150 also use the original Light Tone branch. Editing that branch for all callers would change unrelated photographs.

I verified [E108 1.8](../../tools/fetch.py) SHA-256 `cc59a4e13b3bf6c46405bd396975cb9c93a7634b7a4a36822259b1fc498b5cfd`. From [oe.unpack](../../tools/oe.py) block zero, subtract base `0x7E101020` from `0x7E43B98C` and read 96 × 512 bytes. The SHA-256 is `f4c6f8f79bce928995734d9bc4832481b69554d054ef4a09d3445ccf168dcb62`, matching the independent replay. There are 57 distinct 512-byte sequences. At sample 128, first row:

| Modes | First RGB triple | Second RGB triple |
|---|---|---|
| 85/87 | 975, 973, 1014 | 1015, 1013, 1023 |
| 167/168 | 928, 891, 925 | 999, 994, 1007 |

Only 12 of 24 corresponding 85/87 slices match E-P3 (#247). These numbers are checks on extraction, not desired colour values.

## Proposed test boundary

**Host check, 31 December 2026.** From the checkout root run `python3 -m pytest -q camera/rgb`.
The independent `expected` function in `camera/rgb/e108.py` returns three pointers and all 768
samples for a given row, branch and variant. Tests exercise all 96 indices, including the shared
channels and truncated final table. To repeat the stock comparison, use the verified files above:

```python
from pathlib import Path
import sys
sys.path[:0] = ["tools", "camera/rgb"]
import oe, e085, e108

def main(code):
    data = next(Path("firmware").glob(f"OLY_E_{code}_*.BIN")).read_bytes()
    return oe.unpack(data)[0][0].code

ep5 = main("108")
for i, ep3 in enumerate(e085.cross_process(main("085"))):
    triple = e108.expected(ep5, i // 2, 8, i % 2)
    print(i, [max(abs(x-y) for x,y in zip(a,b)) for a,(_,b) in zip(ep3,triple)])
```

Maximum absolute differences in R/G/B order: column 1 `233/168/256`, 3 `285/206/313`,
4 `246/184/269`, 7 `73/53/81`. All other columns matched exactly. This comparison covers
stock bytes only.

## Emulator results, 31 December 2026

I used the linked `06f7ba8` checkout and its pinned `om-emu` revision
`291b4ab96180655dbcd89f1fb5f1491a1bc18c8e`. The existing BODY 1.G file
matched `5fe05b5fe224618e2e99ca73b86ed148c322244781ca929cce3cf8a07257e72f`.
Both tests ran. Stock and BODY 1.G each passed 6,144 selector calls. All
six route mutations were detected, including the unrelated 147 and 150.

```sh
E108_TONE_IMAGE=/path/to/e-p5-v27-tones/card/DCOLYMP/E1089999.BIN \
  node --test --test-reporter=tap emulator/e108/tones.test.mjs
```

I also used that test's `load`, `slot` and `select` functions on stock only.
For each column `k` and channel `c`, redirect the pointer at
`0x7E479408 + 32c + 4k` to a separate 512-byte emulator buffer. Start
with its original samples. As in the [E085 replay](issue-247-e-p3-native-rgb.md),
add `round(s × x × (1 − x))` to interior samples, with x normalised to the
two endpoints. Compare all three pointers and all samples for each input.
Only 85/87 with bypass clear should see private buffers.

| Pass | Changed samples R / G / B |
|---|---|
| Stock, private identity, restored stock | 0 / 0 / 0 |
| Red only, s = 48 | 1,213 / 0 / 0 |
| Green only, s = 48 | 0 / 1,307 / 0 |
| Blue only, s = 48 | 0 / 0 / 752 |
| Mixed, s = 48 / −24 / 16 | 1,213 / 1,036 / 621 |

All seven passes returned correctly across 6,144 inputs each. The 32 calls
using those records per pass cover **both** 85 and 87, so a record edit
cannot isolate one of those codes. All 96 original curves stayed intact.
Restored MAIN matched stock byte for byte. Harness buffers do not establish
camera RAM availability. No new build or physical measurement.

Expected setting differences: none. No E108 settings export or stored-bank
observation in this routine-only replay. The host `snapshot e-p3` and `check`
smoke test on the archived E085 report gave `[]` against main `efc5a6a`;
it gives no E108 device coverage. Repeat on the integrated guest, including
cancel and restart, before any candidate is staged.

## Integrated follow-up

1. Reproduce the existing test on stock and the chosen accepted film image. Set `E108_TONE_IMAGE` explicitly for the candidate; the test otherwise exercises stock only. Verify the file digest and that the candidate case ran. Retain the historical 1.G replay as a control, not a release pin.
2. Exercise all 256 codes × flags `0, 0x80, 7, 4` × second index `0,1` × alternate/bypass pairs `(0,0), (1,0), (1,1)` = 6,144 calls per image. Confirm both callers return to the expected PC and stack. Do not infer that both cover every bypass combination. Trace any additional reachable combinations separately.
3. Use the baseline oracle: row stride 24; for first index 8 or 16 select `first + 3 × second + channel` within the row. Shared paths use `first + second` for every channel. Check each pointer **and** its 256 samples. Compare bypass and non-target entries byte for byte.
4. Trace a known three-channel mode first. Then test one film mode using a private result only for that mode, starting with three unchanged copies of its own reference column. Exercise separate red, green and blue midtone bends and a mixed asymmetric pattern. Keep all 96 stock curves intact. Check alternate mode and bypass independently. Never redirect the shared Light Tone implementation.
5. Budget 12,288 bytes per fully materialised eight-column RGB set plus pointers, alignment and lifetime management. Verify actual storage, selector inputs, restart and bank switching against the integrated E108 image. If space or ownership is unknown, stop at the feasibility report.

## Negative controls and completion

Swap G/B, damage one sample while keeping its pointer, use the wrong row, route a bypass through the custom path, and change 147 or 150 alone. Each must fail with the mode, caller, flags, channel and first mismatch. Use independent expected samples rather than the candidate's data as both input and oracle.

In a full guest, verify normal capture, RAW+JPEG completion, return to live view, frame cadence, mode changes, cancel, restart and stock recovery. A returned file on a failed recording reply is not success. Compare #246 coloured ramps and neutral gradients on the real camera before claiming per-channel output. Test direct capture separately from #244 playback. Retain a negative result if only the pointer path works.

Report supported modes, observed inputs, memory, timing, camera evidence and remaining gaps to #159 and #114. No availability change follows from a routine test. Apply the [settings procedure](issue-212-pen-camera.md) before staging or merging: freeze Picture Mode 111 and related transitions on the baseline, compare complete reports after each action, use real current/stored reads for gaps, and preserve unrelated settings and recovery.
