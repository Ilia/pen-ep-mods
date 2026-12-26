# E-P1 clean-view INFO/key diagnostic probe · evidence

2026-12-22, camera 2026-12-23 · **the probe answered the question:** info 40 is 0 in the picture-only INFO style; table in
`docs/specs/issue-51-clean-live-view.md`

## Purpose and candidate

`builds/e-p1-v27-cleanp.json`, SHA-256
`163a0cee9bc4bf8fab9903f1d31dd59bf25c1d6da74e2a252e7295c88f080cd4`,
BODY 2.6. This is the independent probe from the clean-view spec, not a
CLEAN implementation. `CLEAN_KEY=0`, `SYNC_ENABLED=0`; no setting is
written and no overlay preference is changed. It uses pinned
`e-p1-v26-s0` (`ed100c41…601f`), not the other session's compositor,
battery or lens-ring work.

The 196-operation image replaces stage 0's four generated sections and
adds a five-byte key hook. New generated content is 23 startup bytes,
9 live-view-hook bytes, 5 key-hook bytes, 1,186 text/rodata bytes and
28 data bytes. The key hook is at `0x6F1C201F` and targets `clean_key`
in the reserved run at `0x6F334200`.

The ten rows are K (last event low word), P (`0x602435F2`), T
(`0x60240464`), D (`0x60243E4C`), E (`0x60243E48`), F (`0x60243E4A`),
S (info 154), M (info 40), I (info 4) and J (info 11). Text starts at
x=8, y=40, with 8-pixel row pitch. Redraw occurs only on entry, a lost
plane or a changed value.

## Important implementation findings

* The raw INFO getter needs a C ABI wrapper. Its stock 12-byte frame
  preserves d2/d3, not a2/a3. The wrapper first saves a2/a3, then opens
  the four-byte return slot, calls stock, closes that slot and restores
  them. An initial version reserved the slot before the register save;
  the stock call's `(0,sp)` return address then overwrote the saved a3.
  The simulator caught the resulting bad loop pointer. Do not copy that
  ordering into other thunks.
* The linker fixes the data layout explicitly: owned/probe at
  `0xAF339E00/01`, last event at `0xAF339E04`, and ten previous u16
  values at `0xAF339E08`. It does not depend on compiler section order.
* The key stub logs on every path but touches only its own RAM. It
  returns the original event and rejoins `0x6F1C2024` for zero or
  `0x6F1C2027` otherwise. The stock return restores the caller's d2;
  d0 remains the event.
* The stock zero-box draw's full 76,800-byte plane clear is modeled in
  the test fake. This catches stale pixels when hexadecimal digits change.
* The existing live-view hook order and its nine replayed stock bytes
  are retained. MF with peaking still yields to peaking.

## Executed checks

`test/run.sh` passes the real C and assembly in `mn10300-elf-run`: canary,
start-up, three key events and both stock exits, register/SP preservation,
all guard paths, all four INFO reads, changed and unchanged redraws,
full 320×240 plane comparisons, and live-view-hook order. MF with
peaking off/invalid was added to cover the non-yield branch.

The branch trace reports CRAP 2 for `s0_lv`, 2 for the canary, 1 for
`clean_key_event`, **18.01 for `s0_tick`**, and 2 for `clean_key`. The
largest function has 33/34 branch outcomes. The remaining outcome is
the unsupported-glyph fallback, unreachable with the fixed labels and
hexadecimal alphabet. No function exceeds 30.

`test_build_clean.py` passes 4/4. `tools/make.py` pinned the image and
passed **4/4** candidate host checks: stock serializer, the known strict
startup stop, assisted Picture Mode, and candidate-byte probe replay.
The base selects the menu-only suite; EXIF and virtual-card behavior are
not exercised. `clean.mjs` checks the actual key hook, ten sampled values,
five redraws, unchanged-value suppression, INFO upper-bit masking,
refusal recovery and the plane-bound sentinel.

Targeted mutation checks caught **74 of 75** variants: 29/29 C/assembly,
19/20 builder, 18/18 candidate replay and 8/8 staging-gate changes. A
text-size survivor led to a padded boundary test and was killed on
retest. The remaining builder mutant changes an inclusive target lower
bound to exclusive; `clean_key == 0x6F334200` is impossible because the
mandatory `s0_lv` entry occupies that address, so it is equivalent under
the fixed link layout. No other survivor remains.

The highest Python CRAP is **21.64** (`operations`, CC 21, 88.7%
coverage), the highest C CRAP is 18.01 and the highest JavaScript CRAP
is 12. No function exceeds 30.

The camera must still supply every actual key code and the INFO-style
table. It must also validate key handling, the OK-held updater, saved
images and physical LCD placement. Use
`docs/releases/e-p1-v2.7-cleanp-test.md`. No native image-only identifier
or final trigger is inferred from this host model.
