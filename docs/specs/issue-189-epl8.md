# E-PL8 2.7 · Independent overlay switches and clean INFO (#189)

### Takeaway

Build the display gate before adding battery, name and meter. Keep saved preferences separate from the current INFO page and temporary display restrictions. **Clearing native peaking colour is destructive**, not a reversible hide. [Acceptance](https://github.com/Ilia/pen-ep-mods/issues/189). Stock peaking emulation passed; no candidate or camera result.

### Cited findings

Reproduce from [fetch](../../tools/fetch.py), [unpack](../../tools/oe.py) and [routine check](../../emulator/check_pen.mjs#L151-L168):

```sh
python3 -I tools/fetch.py e-pl8
python3 -I tools/oe.py unpack firmware/OLY_E_126_1100_0000_0000.BIN
node emulator/check_pen.mjs 126 < build/OLY_E_126_1100_0000_0000/b0.bin
cd build/OLY_E_126_1100_0000_0000
shasum -a 256 b0.bin b1.bin
../toolchain/bin/mn10300-elf-objdump -D -b binary -m am33-2 --adjust-vma=0x7d971020 --start-address=0x7e10afa3 --stop-address=0x7e10b032 b0.bin
```

[b0](../../build/OLY_E_126_1100_0000_0000/b0.bin) SHA256 `14c68eba790445f4b33692a80eafd10b1265eb6633c1e180b6089c8c225fedbd`, file offset = PC − `0x7d971020`. High confidence:

* Ran the command above: `PASS E126: 2 stock peaking controller updates`. With a0=object, controller at +632, d0=`0x10`, d1=operation, frame 32, controller +388 colour=1 and +392 mask=2, op 1 returns 1 and yields `(1,0x12)`; op 2 returns 1 and yields `(0,2)` **from a fresh fixture**. This is not an op 1 → op 2 round trip. See also [body research](epl8-draft-research.md).
* `0x7e10afac` calls `0x7e08fec0` to read +388; `0x7e10afc5` calls `0x7e08fec7` with `0xf0` to mask +392 before testing requested bits. Branches at `0x7e10afed` and `0x7e10affd` call `0x7e0919f8` and `0x7e0919ef` respectively. File `0xad788e/0xad78b5` stop/start diagnostics have pointer operands at `0x79a02f/0x79a0ce`. Trace existing restriction owners before touching any bit.
* `0x7e08ef7f–86` ORs `0x4000` into stack halfword +26; the following conditional log references `[CapThr]execUpdateThrough() set Peaking` (file `0x71df75` → `0xaafdf1`). This is a candidate update flag, not a proven visibility bit. `OSDControl::setDispInfo` at `0xa46187` is referenced by a string table at `0x1a2e9c`, not a direct draw call. Trace `REQ_REC_DISP_INFO` at `0xb46e84` and `BLK_SHOOT_CBK_DISP_INFO` at `0xb4914f` as event leads.
* [b1](../../build/OLY_E_126_1100_0000_0000/b1.bin) SHA256 `a15bd6e4284dc90f8157c42237792f9eb533322f45fe8428c20bf18977044566`: UTF-16LE `Histogram` `0x541936`, `Info Settings` `0x5419e0`, `Info Off` `0x54621a`, `Image Only` `0x5491a8`, `Level Gauge` `0x5495ee`, focus peaking help `0x558d18`. Labels alone do not distinguish live display, review and playback.
* [E-P1 compositor](issue-49-overlay-compositor.md), [toggle update](issue-50-overlay-toggles.md) and [clean display](issue-51-clean-live-view.md) distinguish ownership, saved rows and transient suppression. E-P1's `0x85d4` indices, synthetic IDs and face-plane addresses have no proven E126 allocation.

### Inferences · development and tests

1. Observe stock first. Record the actual shooting page after INFO in each enabled-page configuration. Compare toggling histogram, level, half-press, timeout, playback INFO, menu INFO, magnification, face acquisition, LCD/HDMI and wake. Trace the event consumer to a committed shooting display state and find the per-frame draw or invalidation point. Require one predicate that predicts picture-only even when pages are skipped; never count button presses or use the enabled-pages bitset as current page.
2. Demonstrate a private bounded draw and erase on LCD only. Identify frame stride, clipping, buffer swaps, z-order, owner and handoff. Erase before relinquishing ownership; if already lost, invalidate through stock or defer until reacquired, never clear a face/AF buffer. Unknown state suppresses custom drawing. Keep essential warnings, native INFO pages, AF and image buffers stock.
3. Trace native peaking restriction acquire/release and the final submission. Prefer a reversible gate on the actual visible effect, preserving changes made while clean. If using restriction bits, prove exclusive ownership and release only the acquired restriction. Test nesting with Fn, MF assist and magnification. Clearing +388 or restoring a whole old mask can lose concurrent state. If native peaking is baked into the preview, hiding an OSD plane alone is insufficient.
4. Audit the E126 menu getter/setter, defaults, bank copies, reset and save paths before reserving storage. Require evidence of unused capacity across every bank or use an already verified private settings service. Start with one OFF-by-default row; verify read-back and rollback, then three independent booleans. Validate version and values, commit only on explicit change via one writer, keep last valid state on interrupted writes. No writes on INFO, tick or temporary restrictions. Reject unknown records without overwriting them. Decide and document reset/Myset behaviour before release.
5. Render from a single snapshot: saved battery/name/meter choices intersect supported context and per-feature validity, then picture-only suppresses all three and peaking. Restore from **current** preferences and current native restrictions on exit. Battery warning wins every overlap; reserve independent regions and redraw dirty areas even when a feature disappears.
6. Extend the [emulator fixture](../../emulator/check_pen.mjs) with repeated operations without reset, colour zero, pre-existing `0x10`, unrelated mask changes, both clean transitions and a failed release. Replay all eight saved combinations × normal/picture-only/unsupported × face ownership, including context loss during draw. Assert exact dirty bounds, no stock-plane or settings writes, no duplicate release, restored choices and unchanged warnings. Inject invalid settings, failed save and stale page events. Negative control: replace temporary masking with op 2 and require the restore test to fail.
7. Camera: photograph all eight combinations before/after INFO, power-off and battery removal after shutdown. Test row cancel, Myset, reset, wake, rapid INFO, half-press, burst, face/eye detection, MF/Fn peaking, movie, menu, playback and HDMI. Check low-battery warning throughout and decode JPEG+ORF for stray marks. Change English → Japanese → both Chinese packs → English while rows are active; verify labels, values and no stale pointers ([language fault](https://github.com/Ilia/pen-ep-mods/issues/178)). Fail on persistent colour loss, ghost pixels, warning suppression, settings drift or display stalls. Record build hash, screen sequence and settings before/after.

### Gaps

Active page field, reversible peaking release, private display surface, persistent storage and safe multilingual row insertion remain open. The passing controller fixture establishes none of these. Gate integration of [battery](https://github.com/Ilia/pen-ep-mods/issues/186) and [name](https://github.com/Ilia/pen-ep-mods/issues/188) on the display probe; calibration and recipe tracing can proceed independently.
