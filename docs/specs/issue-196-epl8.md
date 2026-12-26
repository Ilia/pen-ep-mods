# E-PL8 2.7 — six startup LUT files (#196)

**Research only.** Use stock file services after successful shooting-media mount. Publish complete per-slot replacements over the six built-ins (#195) once per boot. [Scope](https://github.com/Ilia/pen-ep-mods/issues/196): `LOOKS/ART1.LUT` through `ART6.LUT`, no PENluts or live reload.

## E126 1.1 evidence

Run `python3 -I tools/fetch.py e-pl8` then `python3 -I tools/oe.py unpack firmware/OLY_E_126_1100_0000_0000.BIN`. Offsets below are hex in `build/OLY_E_126_1100_0000_0000/b0.bin` unless marked. SHA-256 `14c68eba790445f4b33692a80eafd10b1265eb6633c1e180b6089c8c225fedbd`; add `7d971020` for runtime. Inspect with `build/toolchain/bin/mn10300-elf-objdump -D -b binary -m mn10300 --start-address=0x5120d0 --stop-address=0x51213c build/OLY_E_126_1100_0000_0000/b0.bin`.

* **High confidence event IDs, unknown scheduling:** LE pairs at `a43af4` and `b42cac` name `c3` media mount end and `c4` unmount end. `b4555c` maps `0900001d` to `SUB_EVENT_MOUNT_END_FOR_SHOOTING` (`b4447c`). `8d00b4` compares that ID, branches to `8d0118` also for another event. `8d0566–8d05a4` checks `8bbb36` then `8bbc1e` before logging `Mount Not End` or `Mount End`. Trace both predicates and successful normal cold boot; the separate `4c1496` string reference is firmware update, not the target.
* **High confidence calling pattern, diagnostic caller:** `5120d0` sets a1 to `"r"` (`5f47c7`), a0 to path; `5120d7` calls `510c65` (empty save list, frame 4; returns a0, zero fails). The test seeks at `5120f3` via `510ef0`. For a fresh file use offset zero. `5120ff–512105` calls `510df7` (d2,d3,a2,a3; frame 24) with a0 buffer, d0=1, d1=count, a1 handle, d0 result. `512137` calls apparent close `510c6e` with a0 handle (d2,a2,a3; frame 16). `510dfc` calls `51c205`: zero calls `51e1d4`, 1/2 allocate a message. Verify task eligibility, path prefix, binary transparency, EOF/error convention and close result in a production reader before use. Do not do blocking I/O in a mount callback.
* **Names:** b1 UTF-16LE names in slot order `541106,541116,5410e4,5410ce,5410b6,54112c`; icon-prefixed copies around `546864`. b2 starts with LE `42900400/007ffc00` and `43100000/00100000` directory entries; no case-folded UTF-16LE `LOOKS` or `Soft Focus` there. Locate the English resolver for both views; leave icon tokens and other languages intact. Lengthen via owned buffers, not in-place writes.

## Compatibility and order

Reference `git show e-p1-v2.7-beta1:builds/e-p1-v27-beta1.json` (E068 b0 loader `21be0`, descriptors `22ce0`, six disabled vignette records `225e0`), `research_notes/E-P1 SD loader/release-2.3/loader6.s` lines 126–203 and `docs/look-files.md` for fixtures. **LE `LUT1`**, 528–1024 bytes, reserved +4 and +8…15 zero in writer, flags u16 +6. At +16 require 256 non-decreasing u16 ≤1023. Validate every flagged section **before** changing even the name:

|Bit|Offset / minimum length|Payload|
|---|---|---|
|0|528 / 552|6 saturation then 6 hue s16 −128…127, R Y B G C M|
|1|552 / 570|9 s16 Q8 −1024…1023|
|2|570 / 574|R,B u16 Q8 64…1023|
|3|574 / 702|64 u16 Q10 0…1024 centre first|
|4|702 / 705|s8 sharpness −4…4, saturation −5…4, noise −2…1; −128 keeps camera setting|
|5|706 / 722|1–15 printable ASCII bytes then NUL in 16 bytes|

The reference checks known flags, not reserved bytes or unknown bits in that validation block. Keep reader behaviour for those bits; do not interpret extensions. Enforce the documented size cap with a length check or 1025-byte probe; the reference requests only 1024, so oversized-prefix acceptance is not established. Read exactly the file length or fail that slot, including removal or short I/O. Close each opened handle once on all exits.

1. Start with immutable built-ins; wait for ready or finish with defaults on no card/error. Confirm an existing filesystem worker and bound startup latency against watchdog and first preview. Suppress duplicate events, including remount and wake. Never persist file contents to settings.
2. Stage privately in proven RAM with bounded reads. A valid file replaces, rather than overlays, a recipe: omitted wheel zero, matrix identity, WB unity, vignette disabled, settings inherit, default label. Keep slot-specific glow and mono/grain. E-P1 matrix is for 1, WB for 3/6, colour wheel except 5; store bit 3 for **all** slots (#198). Convert only to proven E126 scales. Publish the completed bank before first use by ART and PASM (#197); keep names and tables alive through encode. RAM ownership, cache aliases and first-use timing remain open.

## Checks

**Ran stock guest slice** with `emulator/check_pen.mjs` profile 126, `enter(base+0x51211a,40)`, a3=ctx, d2=n, byte ctx+n=99, `until(base+0x51212d)`. For n=0 marker stayed 99 and `[sp+4]=7df6581d` (read error string); n=1,528,1024 zeroed marker and selected ctx. The diagnostic appends a terminator at **buffer+n**; do not copy that into a full binary buffer. This tests result handling, not SD. CLI alone tests peaking.

**Candidate emulator:** intercept open/read/close and mount predicates; record paths, counts, guards, ownership and publication count. Replay six distinct files, missing 2, bad 4, valid 6; corrupt each range, descending curve, magic, minimum−1 per bit, empty/control/unterminated names, exact bounds, 1025 bytes, read failure after header, duplicate mount and second cold boot. Assert no partial replacement, leaked handles, retry loop or writes outside bank; bad neighbours never suppress 6. 

**Camera:** baseline no card then empty card; boot with distinct names/curves, mixed failures and 15-character label. Check English ART and PASM names, preview and saved output per slot, no hang or card writes by loader. Replace files while powered down, verify next boot; removing files and restarting restores defaults. Check wake and remount do not reload. Record boot times, first-shot consistency and playback. No build, pin or E126 camera pass yet.
