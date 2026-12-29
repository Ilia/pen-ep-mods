# E-PL8 2.7 · Overlay and EXIF parity research

## What can development use now?

### Takeaway

Start the display ownership probe and applied-look trace in parallel. Battery calibration can proceed independently. EXIF depends on the applied look at exposure, not on a working display. Research only; no camera results.

### Cited findings

* [Battery percentage](../../../firmware-186/docs/specs/issue-186-epl8.md): MAIN `7d9c7523/7d9c7a28` sample channel 4 via `7d9c819d`; `7d9c7539/7d9c7a41` call `7d9c7acd`, but the first check is conditional. `7d9c78b4` quantises; `7dc1f125` reads a cached level through `7d9c86f7`. Do not treat that as raw charge.
* [Active film name](../../../firmware-188/docs/specs/issue-188-epl8.md): `7e986028/38` read ART byte +83 and picture-mode halfword +84 for diagnostics. Other structures have +182 and +277. These are trace leads, not a slot map. [E-P1 language failure](https://github.com/Ilia/pen-ep-mods/issues/178) makes fixed English pointers unacceptable for either consumer.
* [Overlay switches and clean INFO](../../../firmware-189/docs/specs/issue-189-epl8.md): ran `node emulator/check_pen.mjs 126 < build/OLY_E_126_1100_0000_0000/b0.bin`; [two controller checks passed](../../emulator/check_pen.mjs#L151-L168). `7e10afa3` op 1 changes mask, op 2 clears colour on a fresh fixture. Neither proves a reversible clean view.
* [EXIF film name](../../../firmware-199/docs/specs/issue-199-epl8.md): descriptor at MAIN file `5e6acc`, default at `5e986e`, filler call `7de363f6`, serialiser `7de352fa` frame 40, type u16 +18084, description +1448 ASCII/32. Test all three branches and paired file lifetime.

### Inferences

1. Observe actual INFO pages and native peaking restrictions. Demonstrate bounded erase before ownership transfer and one durable OFF-by-default row before adding all switches. Keep warnings independent.
2. Log raw battery under stable load and flash recharge; validate a curve on another discharge. Only suppress the ordinary icon on successful replacement.
3. Publish immutable recipe names at application. Draw from a bounded copy; snapshot separately per shot. Compare paired files, stock fallback, language switches and interrupted transitions.

### Gaps

No verified private plane, current page field, spare setting, normal-icon gate, pack calibration, applied slot map or per-shot ownership yet. The four linked worktree specs give reproducible probes, failure cases and camera gates. No code, build, board or issue changes.
