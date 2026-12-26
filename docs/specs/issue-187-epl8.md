# E-PL8 2.7 · Relative focus contrast meter

[Meter request](https://github.com/Ilia/pen-ep-mods/issues/187) · P2 · E126 1.1. Show central detail relative to the recent best, with four sample corners and a lower **REL** bar. The first development milestone is a stable, pre-overlay sample in plain MF with peaking **off**. Assist events alone cannot provide that.

## Reproduce and interpret the evidence

```sh
python3 -I tools/fetch.py e-pl8
python3 -I tools/oe.py unpack firmware/OLY_E_126_1100_0000_0000.BIN
D=build/OLY_E_126_1100_0000_0000
shasum -a 256 "$D"/b[01].bin
node emulator/check_pen.mjs 126 < "$D/b0.bin"
build/toolchain/bin/mn10300-elf-objdump -D -b binary -m mn10300 --adjust-vma=0x7d971020 --start-address=0x7e982736 --stop-address=0x7e98276a "$D/b0.bin"
git show e-p1-v2.7-beta1:sdk/features/meter/meter.c
git show e-p1-v2.7-beta1:sdk/features/meter/meter.h
```

b0 SHA-256 `14c68eba790445f4b33692a80eafd10b1265eb6633c1e180b6089c8c225fedbd`, b1 `a15bd6e4284dc90f8157c42237792f9eb533322f45fe8428c20bf18977044566`. Code sites are b0 VAs, minus `0x7d971020` for offsets. Data locations below are file offsets. Search for each b0 string's offset plus base as a little-endian word, then disassemble the surrounding code.

| Verified E126 observation | What to prove next |
|---|---|
| b1 UTF-16LE `0x541bde` MF Assist, `0x558740` Peaking. b0 `0xa46fc3/0xa46fe0/0xa46ffd` = Shooting::setFocusModeChange, getFocusModeChange, getMFAssist. Pointer slots `0x7db140f4/f8/fc`. | Names in a table, not callable entry points. Trace neighbouring dispatch records and compare actual focus state across MF, S-AF, C-AF and S-AF+MF, with assist disabled and after timeout. |
| `getMfAssist` at `0x7dfcd8e2 → 0x7dfbc56d → 0x7e08fec0` via `0x7dfbc576` reads colour +388. The mask query at `0x7dfcd919 → 0x7dfbc580` calls `0x7e08fec7` at `0x7dfbc58b`. | This concerns peaking, not an MF predicate. Treat the focus mode, live stills, active output and UI visibility as separate gates. |
| b0 `0x10209dd/0x10209ef` = DispAddr[0]/[1]. `0x7e982736–751` reads words at record+60/+64, then `0x7e98275a` reads byte +68 (DispCheck). | Promising diagnostic only. Two logged addresses do not prove double buffering, current index, CPU accessibility, pixel format or display ownership. |
| b0 `0xaafe40` through-update output log: `0x7e08f136–1a8` loads display WH, image XY/WH, clip XY/WH at sp+132 through +150. `getDispArea` start/end references `0x7e094ca0/0x7e094e25`; MF-assist clip reference `0x7e09524f`, copying +264/+266 when +312 is 1. | Compare actual chart corners to the transformed coordinates. A request update is not necessarily a recurring frame tick. |

## Development sequence

1. Locate the live display descriptor producer and completion notification. On a moving chart, log frame identity, dimensions, pitch, format, active rectangle and lifetime across successive completions. Validate Y order with greys and saturated colours. Prove the same source excludes OSD pixels by changing icons over a fixed scene. Reject capture buffers and unbounded addresses. If no stable read-only frame exists, stop; a histogram loses spatial detail and an AF statistic may stop updating in MF.
2. Share frame acquisition and geometry with [peaking sensitivity](https://github.com/Ilia/pen-ep-mods/issues/183) and [zebra](https://github.com/Ilia/pen-ep-mods/issues/194), but run independently of either toggle. Measure sample time and dropped frames before drawing. Start on the rear LCD only. Snapshot once per completed frame, skip invalid/stale frames and reset on hide, geometry change or mode exit.
3. Use the [released beta](https://github.com/Ilia/pen-ep-mods/releases/tag/e-p1-v2.7-beta1) rather than the earlier [meter proposal](issue-41-focus-meter.md) for behaviour. Tagged `meter.c` samples every second pass, 64×48 central cells in a 160×120 grid. Map that relative window to the visible E126 picture, keep neighbours inside the crop and draw corners at the actual sampled limits. For 8-bit Y, sum `abs(Y−Yright)+abs(Y−Ydown)` in 32 bits (maximum 1,566,720); `raw=sum>>10`. Header defaults: `ref=max(24,raw,ref−(ref>>5))`; `length=floor(96×raw/ref)`. Recalibrate floor and decay for measured noise and cadence. No focus-distance claim.
4. Add Custom Menu A → FOCUS METER OFF/ON, default OFF. Verify saved setting, cancel, cold boot and reset semantics. Draw only into a verified OSD region after sampling. Reserve bar and corners from peaking and stripes; clear old rectangles on layout change. Hide in AF, picture-only INFO, menus, Live Control, picker, playback, recording and unknown modes. Respect face boxes and magnification; suppress on an unverified transform. Never change autofocus to obtain a measurement.

## Acceptance and failure checks

**Ran:** [stock emulator](../../emulator/check_pen.mjs#L151) passed two peaking controller writes, no frame or focus-mode test. Repeat on the candidate. Add a bounded guest fixture with guarded source and output planes and mocked frame completion. Use zero, flat nonzero, ramp, impulse, alternating maximum, blur sequence and detail outside the window. Check exact raw, decay and length against an independent oracle, no divide-by-zero or wrap, reset on MF exit and no reads on bad descriptors. With identical source, vary bar fill, corner marks, peaking, zebra and stock icons: raw must stay identical. Assert untouched input, no writes outside owned rectangles and no stale marks after hiding.

**Camera:** lock chart, exposure and lens; sweep through focus five times at two light levels. Compare the peak to magnified detail and recorded lens position (aim within one repeatable step, as in the E-P1 proposal); a featureless wall should remain below 20%. Move detail outside the corners. Toggle each overlay, peaking off/on, MF assist timeout, AF, clean view, menu, shutter, playback, sleep and restart. Reject self-measurement, a pinned full bar, oscillation on a stationary scene, flicker, lag, persistent corners, AF interference or any saved marks. Keep LCD video, cadence and readings alongside clean JPEG/ORF checks.

## Builds: reproduce and rebuild

No E126 build, builder, pin or camera result yet. Add build JSON, verified builder inputs/command, `python3 -I tools/make.py builds/<name>.json`, output SHA-256 and camera log before review.

## Synthetic screen aid check

Run `node --test emulator/epl8/aids.test.mjs` from the repo root with the MN10300 toolchain. At `ad222f1` the guest ran `tools/epl8_aids.c` on 18 synthetic 320×240 luma frames. The test compared every output cell, the input, a trailing guard and the relative bar against a separate calculation. The centre is 64×48 cells. The reference decays by 1/32 with a floor of 24. Edge thresholds are 64/40/24 for low/normal/high; highlight thresholds are 250/235/220. Diagonal bands take priority over edge marks. Tokens 1–4 represent proposed red, yellow, white and black marks; 5 represents stripes. They are not palette indices.

This is an isolated calculation test, not part of integration 5. See `docs/releases/e-pl8-v27-hud-test.md` for the rotating display addresses. Pitch, luma order, ownership, on-camera cost and native controls remain unverified. No live marks or camera result yet.
