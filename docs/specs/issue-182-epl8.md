# E-PL8 2.7 · Selectable peaking colours

[Colour request](https://github.com/Ilia/pen-ep-mods/issues/182) · P1 · E126 1.1. **Keep Black and White and add Red and Yellow.** The stock controller can switch peaking state. There is no evidence yet that it can render either new colour. First prove a display mapping, then extend the selector.

## Stock evidence and reproduction

From the repo root with om-emu present, use the decoded stock blocks:

```sh
python3 -I tools/fetch.py e-pl8
python3 -I tools/oe.py unpack firmware/OLY_E_126_1100_0000_0000.BIN
D=build/OLY_E_126_1100_0000_0000
shasum -a 256 "$D"/b[01].bin
node emulator/check_pen.mjs 126 < "$D/b0.bin"
build/toolchain/bin/mn10300-elf-objdump -D -b binary -m mn10300 --adjust-vma=0x7d971020 --start-address=0x7dfd251b --stop-address=0x7dfd2540 "$D/b0.bin"
```

Stock SHA-256: b0 `14c68eba790445f4b33692a80eafd10b1265eb6633c1e180b6089c8c225fedbd`, b1 `a15bd6e4284dc90f8157c42237792f9eb533322f45fe8428c20bf18977044566`. Below, instruction addresses are b0 VAs (subtract `0x7d971020` for file offsets); data offsets are file-relative. Repeat objdump at the listed instruction ranges. To reproduce string references search b0 for the little-endian word `base + string offset`; the operand is usually two bytes after the instruction begins.

| High-confidence observation | Consequence |
|---|---|
| b1 UTF-16LE `0x541bde` MF Assist, `0x558740` Peaking, `0x558c32` Peaking Settings, `0x558c98/0x558ca4` White/Black, help `0x558cb0/0x558d36`. b0 ASCII `0xa7807b/9b/bb` names NONE 0, BLACK 1, WHITE 2. | Separate the enable action from the colour preference. The first displayed choice need not be enum 1. Verify the actual stock menu order and Fn assignment on camera. |
| `startMfAssist` clears d2 at `0x7dfd24ea–eb`; `0x7dfd251b–29` compares `[sp+12]` with d2, 1 and 2. Other values take the invalid-colour diagnostic (`0xa5ce59`, call `0x7dfd2539`), bypassing assignment. `getMfAssist` calls `0x7dfbc56d` at `0x7dfcd8e2`, checks 0/1/2 then references assertion `0xa59e78` at `0x7dfcd8fb`. | Adding values 3/4 to a list alone cannot round-trip through these paths. Do not bypass the adjacent rate or C-AF checks. |
| `0x7e10ac56` calls colour writer `0x7e0919ef` (d0 → controller+388); `0x7e10ae43` and `0x7e10b001` call it with zero. `0x7e08fec0` reads +388; `0x7e08fec7` ANDs +392 with d0. `0x7e08ef69–86` sets bit `0x4000` in `[sp+26]` only on nonzero colour and zero masked restrictions (`0xf0`). | These are transient controller fields, not a saved preference or a palette. Watch the through-update call at `0x7e08f243 → 0x7dc1fa23`. |
| b0 `0x1020a7f/91/a5` name PeakingColor, PeakingLevel and PeakingHighlight. `0x7e9827d8/ea/fc` read bytes +86/+87/+88 from the record in d2 before logging. | A second representation worth tracing. Diagnostic reads do **not** establish a live producer, permissible values or RGB support. |

[E-P1 beta](https://github.com/Ilia/pen-ep-mods/releases/tag/e-p1-v2.7-beta1) inherits the E-P1 palette (`git show 'e-p1-v2.7-beta1:research_notes/E-P1 screen aids/src/sa.S'`, PEAKING and palette writes). Its 1/2 mean red/yellow, conflicting with E126. Reuse the appearance, not the encodings, memory or E108 virtual dispatch.

## Development gates

1. Record menu, Fn and MF ring traces separately for black, white and disabled. Start with `0x7e10ac56`, trace d1 back to the preference read and follow the through request forward. Locate the live record's constructor and final consumer by intersecting writes with colour toggles. Check what changes on assist timeout and re-entry. If the logger is dead code, discard that lead.
2. Prove one reversible, display-only red mapping on an otherwise white request. Look for a palette or programmable colour downstream. Keep the public API on 0/1/2 and carry an extended preference privately. If output is monochrome only, require a proven edge mask and separately owned colour plane, or share a bounded pre-overlay luma pass with [sensitivity](https://github.com/Ilia/pen-ep-mods/issues/183). Suppress duplicate stock marks only while the replacement owns the display. Stop if neither path exists.
3. Trace selector bounds, readback, confirm/cancel, reset and storage width before adding rows. Preserve old values and NONE. Use a separately validated persistent extension if the native setting is binary; invalidate overrides on stock colour selection/reset. Missing or corrupt extension → last legal stock choice. Reserve independent colour and level fields; test label/help IDs across languages. Never persist per frame.

## Acceptance and failures

**Ran:** [check_pen.mjs](../../emulator/check_pen.mjs#L151) passed two stock updates. Entry `0x7e10afa3`, frame 32, A0+632 points to synthetic controller, d0=`0x10`, initial `(colour,mask)=(1,2)`. d1=1 → `(1,0x12)`; independent d1=2 → `(0,2)`; both return 1 and restore SP. This is not colour selection.

**Candidate emulator gate:** repeat on decoded candidate; add 0, 2, already-restricted and invalid preference cases. Break at `0x7dfd251b`, `0x7dfcd8e2` and the proven output consumer. Compare stock and candidate request bytes, including non-colour fields and restriction transitions. Require four distinct expected outputs on the same mask, no assertion for valid selections, unchanged preference on cancel, correct restore from a fresh fixture and bounded return with stack guards. Fail if only labels differ.

**Camera gate:** on fixed dark and pale charts photograph the LCD externally for all four choices. Change focus, trigger by ring and Fn, test magnify, timeout, half-press, release, AF, sleep, cold restart, reset and switching back to stock choices. Repeat with each sensitivity and zebra overlap. Reject wrong hue, double edges, stuck marks, changed focus behaviour, lag or any marks in JPEG/ORF or embedded preview. Record actual persistence/reset and unsupported modes.

## Builds: reproduce and rebuild

Research only. No E126 candidate, builder, pin or hardware result. Before review add the build JSON, builder inputs and checked regeneration command, `python3 -I tools/make.py builds/<name>.json`, output SHA-256 and camera log.

## Synthetic screen aid check

Run `node --test emulator/epl8/aids.test.mjs` from the repo root with the MN10300 toolchain. At `ad222f1` the guest ran `tools/epl8_aids.c` on 18 synthetic 320×240 luma frames. The test compared every output cell, the input, a trailing guard and the relative bar against a separate calculation. The centre is 64×48 cells. The reference decays by 1/32 with a floor of 24. Edge thresholds are 64/40/24 for low/normal/high; highlight thresholds are 250/235/220. Diagonal bands take priority over edge marks. Tokens 1–4 represent proposed red, yellow, white and black marks; 5 represents stripes. They are not palette indices.

This is an isolated calculation test, not part of integration 5. See `docs/releases/e-pl8-v27-hud-test.md` for the rotating display addresses. Pitch, luma order, ownership, on-camera cost and native controls remain unverified. No live marks or camera result yet.
