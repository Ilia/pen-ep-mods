# E-PL8 2.7 · Live exposure zebras

[Zebra request](https://github.com/Ilia/pen-ep-mods/issues/194) · P2 · E126 1.1. Provide switchable **striped** warnings in bright areas in AF and MF. First determine whether the existing highlight/shadow engine provides a spatial mask or pattern. It has a threshold and RGB controls; a blinking solid warning does not meet the request.

## Stock evidence and reproduction

```sh
python3 -I tools/fetch.py e-pl8
python3 -I tools/oe.py unpack firmware/OLY_E_126_1100_0000_0000.BIN
D=build/OLY_E_126_1100_0000_0000
shasum -a 256 "$D"/b[01].bin
node emulator/check_pen.mjs 126 < "$D/b0.bin"
build/toolchain/bin/mn10300-elf-objdump -D -b binary -m mn10300 --adjust-vma=0x7d971020 --start-address=0x7e093cdf --stop-address=0x7e093e73 "$D/b0.bin"
git show 'e-p1-v2.7-beta1:research_notes/E-P1 screen aids/src/sa.S'
```

Stock SHA-256 b0 `14c68eba790445f4b33692a80eafd10b1265eb6633c1e180b6089c8c225fedbd`, b1 `a15bd6e4284dc90f8157c42237792f9eb533322f45fe8428c20bf18977044566`. Below, code sites are b0 VAs (file offset = VA − `0x7d971020`); string offsets are block-relative. Find references by searching for the LE word `base + b0 string offset`. Rerun objdump on each range.

| Verified E126 evidence | Interpretation |
|---|---|
| b1 UTF-16LE `0x541936` Histogram Settings, `0x549162` Highlight&Shadow, `0x553244` Highlight&Shadow Control. No case-insensitive UTF-16LE `Zebra` hit. b0 `0xa442a4/c7` CameraCommon::start/endHighlightShadow. GUI start references `0x7e2708bc/0x7e270faf`, end `0x7e35c475/0x7e35d571`. | Trace INFO and playback separately on stock; distinguish warning display from tone adjustment. Strings alone do not identify the active caller. |
| b0 `0xab17e5–0xab1b07` CapThr_ThroughImage::startHighlightShadow diagnostics name OSD mix order, blink cycle, colour range, separate highlight/shadow enable, threshold and RGB. `0x7e093ce8–cf6` loads a halfword and writes `[sp+85]` only for 192…255 inclusive. `0x7e093cf9–d09` populates bytes 92…94. | Strong lead for highlight threshold and colour. Out-of-range values skip this store; do not assume saturation. No demonstrated stripe generator, Y range or relation to RAW. |
| ThroughImage calls `0x7e093ce1 → 0x7dc038b8` LayerCustom, `0x7e093def → 0x7dc04764` SetHiSh, `0x7e093e6c → 0x7dc049b3` ExecHiSh. Parallel low-API wrapper calls the same three at `0x7dfbd58d/0x7dfbd686/0x7dfbd6ff`. b0 API strings `0x345c3e`, `0x347210–0x3474ad`. End log operands `0x7e092ccc/0x7e092cec` and `0x7dfbc8d9/0x7dfbc922`. | Both paths reach shared display APIs. Identify the live stills owner before changing anything; a global hook risks playback and stock warnings. |

## Implementation decisions and dependencies

1. On stock record INFO styles, histogram thresholds, AF/MF, face boxes, peaking, ART, magnification and playback. Break at both call triples and ends, snapshot layer, LPF, RGB, threshold and execution modes. Compare start/stop order and restoration when INFO changes. Verify whether a spatial mask is readable or a pattern can be applied. If only solid/blink is available, leave the stock warning intact and use a separate display-only pass.
2. For software, first prove read-only preview identity and format. b0 `0x10209dd/ef` DispAddr[0]/[1] correspond to record+60/+64 read at `0x7e98273a/748`; not verified frame pointers. Through-update log `0xaafe40` and loads `0x7e08f136–1a8` give display, image and clip geometry leads. Share a bounded completed frame and OSD ownership with the [meter](https://github.com/Ilia/pen-ep-mods/issues/187) and [peaking](https://github.com/Ilia/pen-ep-mods/issues/183). Stop if capture and display cannot be separated.
3. [E-P1 beta](https://github.com/Ilia/pen-ep-mods/releases/tag/e-p1-v2.7-beta1) retains OFF / LOW / NORMAL / HIGH. Tagged `sa.S` uses rendered Y ≥ 250/235/220 and magenta index 3, winning over peaking index 2 by OR. Its cell loop fills both rows; implement actual diagonal stripes for E126. Start with Custom Menu A, default/invalid OFF. Use those cutoffs only after measuring range; a limited-range preview may never reach 250. Preserve stock histogram and shadow settings.
4. Example screen-space rule: inside valid picture and above or equal to T, mark when `((x+y) mod 8) < 3`. Keep gaps transparent to the underlying picture or peaking. Reserve meter/text, AF targets and face boxes. Do not gate zebra on MF or peaking. Restore previous layer state on OFF, INFO ownership loss, menu, playback, capture, movie, sleep or invalid frame. Avoid per-frame setting writes.

## Acceptance and falsification

**Ran:** [check_pen.mjs](../../emulator/check_pen.mjs#L151) passed two E126 peaking updates; it does not exercise highlights. Repeat on candidate. Add a bounded guest fixture stopping at the three APIs, with synthetic highlight/shadow records. Test 191, 192, 220, 235, 250, 255 and 256 against a sentinel destination; compare both wrappers, independent shadow state and teardown. For software compare exact masks at T−1/T/T+1, every stripe phase, all-white, all-black, cropped ramps, invalid pitch and AF/MF transitions. Assert monotonic marked area, genuine gaps, no stale pixels, source and capture canaries unchanged and no writes outside the owned plane. Hardware calls alone cannot prove the visible pattern.

**Camera:** photograph the LCD externally while stepping exposure on a grey ramp with white and saturated colour patches. Compare stock/OFF and all levels in AF and MF, with peaking and meter, then toggle ART at fixed manual exposure, ISO and WB. Compare stripe onset to preview brightness and captured JPEG plus ORF channel saturation. A change following ART with stable RAW supports rendered brightness; no change alone does not establish sensor clipping. Record measured mapping or state unresolved. Test INFO, face priority, half-press, burst, review, magnify, sleep and restart. Reject solid fills, shadow changes, missing AF warnings, lag or stuck layers. Inspect exported JPEG, embedded previews and independently developed ORF at full size for stripe geometry; camera playback alone can redraw warnings.

## Builds: reproduce and rebuild

Research only. No E126 build, pin, builder or camera pass. Add build JSON, verified regeneration inputs and command, `python3 -I tools/make.py builds/<name>.json`, SHA-256 and camera evidence when built.

## Synthetic screen aid check

Run `node --test emulator/epl8/aids.test.mjs` from the repo root with the MN10300 toolchain. At `ad222f1` the guest ran `tools/epl8_aids.c` on 18 synthetic 320×240 luma frames. The test compared every output cell, the input, a trailing guard and the relative bar against a separate calculation. The centre is 64×48 cells. The reference decays by 1/32 with a floor of 24. Edge thresholds are 64/40/24 for low/normal/high; highlight thresholds are 250/235/220. Diagonal bands take priority over edge marks. Tokens 1–4 represent proposed red, yellow, white and black marks; 5 represents stripes. They are not palette indices.

This is an isolated calculation test, not part of integration 5. See `docs/releases/e-pl8-v27-hud-test.md` for the rotating display addresses. Pitch, luma order, ownership, on-camera cost and native controls remain unverified. No live marks or camera result yet.
