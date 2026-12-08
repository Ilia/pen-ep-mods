# E-P1 2.7 stage P: lens ring probe, `e-p1-v27-ringprobe` (issue #117, 2026-12-08)

Spec: `docs/specs/issue-117-lens-ring-aperture.md`, stage P. **Built and simulator-tested, not flashed.** The spec file is
`builds/e-p1-v27-ringprobe.json`, not pinned (no camera pass yet). Labels: **V** read from the bytes or run in the simulator,
**I** inferred, **U** needs the camera.

The probe answers one question for the owner's wider goal (ring = aperture in A, shutter speed in S, in S-AF): **does a native
electronic MFT lens report ring turns in S-AF at all, and can a ring turn be told from AF lens movement?** It writes nothing to
the camera (no setting, no event, no lens command): it reads the lens cells, keeps a few counters, and paints them on the
live-view overlay plane stage 0 already owns.

| | |
|---|---|
| Build | `e-p1-v27-ringprobe` = `e-p1-v25` + the ops of `e-p1-v26-s0` (not modified) + the probe |
| sha256 of the build | `eeeec7ba0594a50db123ecc16cac39a3327e81c6505eec259fa91265232dcdc4` |
| FIRMWARE screen | **BODY 2.6** (same digit ops as s0: major digit `mov 0x32` at 0x6F36DA66, minor digit from the stage 0 canary; `2.?` = the C code did not run) |
| Flash | `python3 -I tools/make.py builds/e-p1-v27-ringprobe.json`, then the usual card steps (keep the stock file to go back) |
| Not in this build | the ring-on command 0x6F23D886({256, dir}) (spec D1). It is the **next probe**, only if this one says "no ring data in S-AF" |

## 1. The screen

12 lines, white, scale 2, from the left edge at y 8, over live view (use a dim scene: white text on a bright scene is hard to read). Shown
only where stage 0's "2.6" demo is shown: live view on the LCD, not with face detection owning the plane, not in MF with a PEAKING
colour. The old "2.6" demo text under it is overwritten. One white pixel at the top-left corner is the marker the probe uses to see
that the plane was cleared.

| Line | Shows | Source | Meaning |
|---|---|---|---|
| 1 `MD 0004 FC 0000 AM 0000` | mode, focus mode, S-AF+MF | `fw_get` 0xC011, 0xC021, 0x8DE1 | MD 3 P, **4 A**, **5 S**, 6 M. FC **0 S-AF**, 1 MF, 2 C-AF. AM 1 = S-AF+MF. **The counters below restart whenever one of the three changes** |
| 2 `TF 11 00 33 44 LV 01` | TakeFcs bytes +0..+3, then +9 | 0x601F79A4-A7, 0x601F79AD | +1 = 1 in MF, +2 = 1 in S-AF+MF (the two cases where stock sends ring-on). LV = live view (focus side) |
| 3 `C6 1234 A8 05 LC 0F0F` | **C6** the candidate ring count, A8, LC | u16 0x601E75C6, u8 0x601E75A8, u16 0x601E9B40 | C6: stock compares it with its last value and posts 0x04060053 if it moved by more than 1 (only when GT = 1). A8: a change posts 0x04060051. LC: the last C6 the stock poll handler kept (moves only when it posted) |
| 4 `A4 89ABCDEF` | A4 | u32 0x601E75A4 | spare lens word (stock reads bit 0x10000 of it for one lens class) |
| 5 `GT 0001 JS 0000 DR 01` | **GT** ring gate, JS, DR | u16 0x601E9B36, u16 0x601E9B38, u8 0x601E9B3A | GT = 1 means ring reporting is on (stock sets it with lens command 0x60 sub 1, from TakeFcs cmd 256, only in MF and S-AF+MF). JS = "just switched" (suppresses the first event). DR = the FOCUS RING direction byte |
| 6 `E70 0000 E72 00` | release / AF cells | u16 0x6023EC70, u8 0x6023EC72 | take_ready_mode; MF-assist flag (not counted as busy) |
| 7 `E74 0000 E76 00` | release / AF cells | u16 0x6023EC74, u8 0x6023EC76 | AF status; take_ready exec flag |
| 8 `D +0003 S -0010` | last change, running sum | computed | D: the last non-zero change of C6 between two passes (signed, hex magnitude). S: the sum of all changes since the reset, wraps at 16 bits. CW and CCW should give opposite signs |
| 9 `MAX I 0000 B 0000` | largest change in one pass | computed | I = while E70, E74, E76 are all 0; B = while any is non-zero (AF or release running; **U**: that idle = 0) |
| 10 `CHG 0000 N53 0000` | counters | computed | CHG = passes in which C6 changed. N53 = those with a change above 1 (what stock would post as 0x04060053 with GT = 1) |
| 11 `N51 0000 NBUSY 0000` | counters | computed | N51 = passes in which A8 changed (stock would post 0x04060051). NBUSY = the changes of C6 counted while E70/E74/E76 were non-zero |
| 12 `PASS 0001` | heartbeat | computed | live-view passes counted (about one per frame). It stops while the camera is out of live view (menu, playback) |

All numbers are hex. A pass is one run of the live-view hook (the mov task wait wrapper): fast ring turns can span several lens
polls in one pass, so D and MAX are per pass, not per detent. A pass outside live view is not counted and the next pass only takes
the count (no delta over a gap). The text is repainted by cell: only characters that changed are redrawn.

## 2. What the build changes (patch table)

All stock bytes below are checked by `tools/make.py` (`expect`) and by `test_build_ring.py`. Everything else is `e-p1-v25`'s and stage 0's ops verbatim
(195 ops in s0, 197 here); `build_ring.py` fails if the live-view hook, the data op, the digit op or the start-up stub (but for one displacement) differ.

| Address (block 0 offset) | Stock bytes (first 8 B) | New | Size |
|---|---|---|---|
| 0x6F1B1A00 (0x205E0) | `ffffffffffffffff` | stage 0's start-up stub with the `call _s0_canary` displacement moved by 16 B (canary, `movbu d0,(0xAF36DA73)`, update check, `ret`: unchanged) | 23 B |
| 0x6F52FB4E (0x39E72E) | `3e5298fccc61d8d7` | `jmp s0_lv` + 4 nops, as in s0 (v25 holds `jmp 0x6F1B3000` here; s0 replaces it too) | 9 B |
| 0x6F334200 (0x1A2DE0) | `ffffffffffffffff` | stage 0's `.text` relinked with `entry.S` where `s0_lv` calls `ring_sample` before the tick and `ring_draw` in the branch where the tick returns "owned" (s0.c, fw.S, font untouched) | 859 B (s0: 843) |
| 0x6F339E00 (0x1A89E0), alias 0xAF339E00 | `ffff` | stage 0's `.data` (`owned`, `probe`), unchanged | 2 B |
| 0x6F33D000 (0x1ABBE0) | `ffffffffffffffff` | the probe: `.text` + `.rodata` of `src/ring.c` (font 301 B, formats) | 1,644 B |
| 0x6F33D7C0 (0x1AC3A0), alias 0xAF33D7C0 | `ffffffffffffffff` | the probe's state, explicit zeros (nothing zeroes `.bss`) | 28 B |
| 0xAF33D800-0xAF33D937 | not loaded (stock 0xFF) | `shadow`: the text on the plane, 12 x 26 B; reset on the first pass, so its start value does not matter | 312 B RAM |

The probe is inside spec #117's claim 0x6F33D000-0x6F33DBFF (the shadow takes space the stage-B menu data would use later; stage A and B
builds do not draw, so they do not need it). `build_ring.py` also checks: the new bytes are 0xFF in stock, in v25 and in **every other
`builds/*.json`** (none writes there), v25 has no reference into the claim, stage 0's text stays in 0x6F334200-0x6F33A000 and out of
the reserved ranges. No element, menu text, setting, Fn value, palette entry or the 0x6F4BE850+ region is touched.

How the hook runs (`src/entry.S`): SD loader (v25) -> `ring_sample` (every pass: reads the cells, updates counters; counts only in live view, time-out 60) ->
`s0_tick` (stage 0: owns the plane or not) -> not owned: peaking (v25) / owned: `ring_draw`.
Stack (`-fstack-usage`): `ring_draw` 44 B, `line` 72 B, `ring_sample` 32 B, on top of stage 0's tick; **U**: the mov task's headroom.
The first paint is about 52,000 plane writes in one pass (one-off, and after every clear); later passes repaint only changed cells.

Merging with another v27 probe (coordinator, `tools/merge_specs.py`): this build replaces v25's start-up stub op (0x205E0) and the wait-wrapper
op (0x39E72E), as s0 does. A spec that rewrites the 0x205E0 stub too (memprobe: 18-B digit stub) conflicts with it: pass
`--take builds/e-p1-v27-ringprobe.json`, its 23-B op covers and replaces the other (both end in digit 6; checked with memprobe's spec: 0 conflicts).

## 3. Owner test script

**Lens:** a native electronic MFT lens with a focus-by-wire ring, not a lens with a distance scale or an MF clutch. Best two runs: a prime first
(no zoom to confuse things), then a zoom lens (an M.Zuiko or Panasonic power zoom with a by-wire focus ring). Write the model down.
**Scene:** a dim room with a textured target (a book shelf) 1-3 m away, camera on a table or tripod. Dim keeps the white text readable, texture lets AF lock.
**Camera:** charged battery, face detection off, PEAKING off, live view on. Record each reading with a photo of the screen (all 12 lines in frame and
sharp). Name each photo by its step number. **Do not touch anything else**: the probe only reads.

0. Flash `e-p1-v27-ringprobe`. FIRMWARE page must read **BODY 2.6**. Photo 0. Power-cycle, back to shooting: the 12 lines appear within a second of live view.
   If nothing appears: note the mode, whether the old "2.6" is there (it is not in MF with PEAKING), and stop.

**Run 1: A mode, S-AF** (line 1 reads `MD 0004 FC 0000 AM 0000`: set the mode dial to A and AF MODE to S-AF; the counters restart at any change)
1. Hands off, 10 s. Photo 1. (Expect `CHG 0000`, `GT 0000`, `PASS` counting up.)
2. Ring **slowly clockwise** (seen from behind the camera) about a quarter turn, stop, hold still. Photo 2. Note D sign, S, CHG.
3. Ring **slowly counter-clockwise** back the same amount. Photo 3. (S should return towards 0.)
4. Ring **fast** half a turn clockwise: photo 4a. Fast half a turn counter-clockwise: photo 4b. Note MAX I.
5. Hands off the ring: half-press, wait for AF lock, release. Five times, subjects at different distances (so the lens really moves). Photo 5 after the fifth.
   Compare CHG, N53, NBUSY, MAX B with step 4.
6. Half-press and **hold** (AF locked), turn the ring slowly clockwise, photo with the half-press still held (a helper, or video). Photo 6.
7. Zoom lens only: zoom to the other end, ring still, photo 7; ring a quarter turn clockwise, photo 8. A C6 change from zooming alone means zoom position is in the cell.
8. Optional: power off, mount the second lens, repeat 1-4 (photos 9-12).

**Run 2: MF for comparison** (AF MODE = MF: line 1 `FC 0001`, line 2 second byte `01`; counters restart)
9. Hands off 5 s. Photo 13. Ring slowly clockwise a quarter turn: photo 14; counter-clockwise: photo 15. **GT should read 0001 here.**
10. AF MODE = S-AF+MF (`FC 0000 AM 0001`): half-press, AF lock, then ring slowly clockwise: photo 16. (Focus follows the ring as stock.)

**Run 3: S mode, S-AF** (`MD 0005 FC 0000 AM 0000`): steps 1, 2, 3 and 5 again: photos 17-20.

Write down per photo: step, lens, zoom position, and `MD FC AM`, `C6 A8 LC`, `GT`, `E70 E72 E74 E76`, `D S`, `MAX I B`, `CHG N53`, `N51 NBUSY`, `PASS`.
Send the photos and the table, and say whether the camera hung or the picture stuttered at any point.

## 4. Go / no-go

Read run 1 (A, S-AF); S mode (run 3) must agree.

| Reading | Verdict |
|---|---|
| Steps 2 and 3: C6 changes with the ring in S-AF (`CHG` rises, S moves), D has **one sign clockwise and the opposite counter-clockwise** every time, size grows with speed (step 4); step 1 stays `CHG 0000` (no drift) | the lens reports ring turns without ring-on |
| Steps 5 and 6: AF without ring turns leaves `CHG` unchanged, **or** every change shows in NBUSY / MAX B (E70, E74 or E76 non-zero) and none in MAX I | ring turns are separable from AF motion (an idle gate E70/E74/E76 = 0, or a size limit) |
| both rows above hold | **GO** for stage A (ring as aperture / shutter): `COUNTS_PER_STEP` and `JUMP_MAX` from steps 2 and 4, sign from step 2, idle gate from steps 5 and 6 (spec D2, D3, D7) |
| C6 does not move with the ring in S-AF (`CHG 0000`) but does in MF (step 9); GT 0000 in S-AF, 0001 in MF | the lens reports only after ring-on: **next probe = fallback D1** (send 0x6F23D886({256, dir}) on entering the gates; it blocks and may drive focus: its own camera test) |
| C6 does not move with the ring in MF either, but A8 or A4 do (`N51` rises, A4 changes) | the ring is carried by another cell: next probe reads more of the lens record (0x601E75A0-0x601E7600) |
| C6 changes in AF and with the ring, and AF changes also land in MAX I (E cells 0 during AF), or the sign flips for the same turn | no separable signal: **NO-GO** unless something else tells AF (the half-press state); document the blocker (AC1) |
| C6 moves when zooming with the ring still | zoom position is in the cell: a gate on zoom must be found first |
| GT is 0001 in S-AF | stock already enables ring reporting there; the static analysis was wrong; read the numbers as in step 2 |

## 5. Tests (`test/`, `test_build_ring.py`)

- `test/run.sh <scratch>`: the **real** `ring.c`, `s0.c`, `fw.S`, `entry.S` in `mn10300-elf-run` against fakes of the stock functions that are entered the stock way and
  clobber every register their caller saved (`fake.S`; the plane clear and the "plane shown" byte are real, the getter answers per parameter). The script
  (`test/scenarios.py`, 134 ops, 27 screens) sets lens cells and settings, runs the hook, and compares the **whole plane**: each of the 312 cells is decoded back to
  a character (by the harness, not by `ring.c`) and must equal the hand-written screen; nothing else may be lit but the marker. It covers: first pass, unchanged
  cells not repainted, +/- deltas, `|d| = 1` vs more, A8 and count together, busy by E70 / E74 / E76 (high bytes too) and E72 not busy, new idle / AF maxima, mode, focus mode and S-AF+MF
  resets (the count that moves in the reset pass is not counted), u16 wrap both ways, -32768 twice (sum wraps to 0), sum wrapping through +32767, no counting outside live view and no delta over the gap,
  plane redraw after the gap, peaking yield (counted, not drawn, stale screen, redraw), registers d2 d3 a2 a3 and sp preserved on every pass. Exit code 100 + n names the failing op.
- `test_build_ring.py`: spec regenerated byte for byte; op list = s0's with two ops replaced in place and two added; digit ops, start-up stub and hook bytes written out; the start-up
  call reaches `_s0_canary`; claim and 0xFF; the simulator ran the shipped bytes (`objcopy` of the test ELF == the ops); this README's table; the builder's refusals.
- Run: `uv run --no-project --python cpython-3.12-macos-aarch64-none --with pytest python -m pytest "research_notes/E-P1 lens ring/test_build_ring.py" -q`.

### Results (2026-12-08)

- **Simulator script:** passes (134 ops, 27 screens). pytest: 17 passed (about 16 s).
- **Mutation, `src/ring.c`** (`python3 -I mutate_ring.py <scratch> 6`: operator, constant and statement-deletion mutants of the code lines, the simulator script as oracle; the
  first C mutation run here, no C tool is wired in the repo): **200 mutants, 2 invalid (no compile), 198 valid, 187 killed = 94.4 %**; all 35 statement deletions killed.
  The 11 survivors, all triaged: (a) equivalent, 10: initial `last` 0 -> 1 (the first pass only takes the count); `d < 0` to `<= 0` and `0 -> 1` in `note` (d is never 0 there:
  `cur != last` as shorts); `a > maxb` / `a > maxi` to `>=` (stores the same value); `valid = 1` to 2 (only tested for non-zero); `(int)x < 0` to `<= 0` and `0 -> 1` in `fmt` (-0 is 0);
  shadow fill 0xFF to 0xFE / 0x100 (any value that is not a character of the text works). (b) not killed by the simulator but by pytest, 1: `shadow[ROWS * COLS]` to
  `ROWS + COLS` (38 B instead of 312) is killed by `test_section_sizes`. Earlier survivors turned into tests: a lit pixel past the shadow (`<=` loop bound) and the MF byte of
  TakeFcs in a drawn screen (`TAKEFCS + 1` read from the wrong byte).
- **Mutation, `build_ring.py`** (mutmut 3.10, `pyproject.toml` here; 17 tests; `timeout_constant` raised because every test shares one 16-s build fixture): **495 mutants, 478 killed (96.6 %), 17 survivors**
  (the last full run left 20; three `merge_ops` survivors were then killed by new tests and re-run on their own, because a test change makes mutmut drop its other verdicts). All 17 survivors are
  equivalent here: 9 + 3 are upper-case variants of paths (`BUILD/TOOLCHAIN`, `entry.s`, `RING.ELF`, `BUILDS/...`: the Mac file system ignores case; they would die on Linux), `--gc-sections` dropped in
  `link` (no dead section in this link), `kind`'s `split(None)` for `split(" ")` (single spaces), `merge_ops`'s `//` to `/` (16 == 16.0), `check_unreferenced`'s `range(0)` to `range(1)` (an address is never 0),
  and `print(None)` in `main` (the stdout line is not asserted).
- **CRAP** (threshold 30; Python: coverage.py branch + radon, per function): `build_ring.py` branch coverage 98 % (only the `__main__` line is missed); every function 100 % covered,
  CRAP = complexity: `merge_ops` 14, `check_places` 11, `main` 5, `check_digit` 4, `startup_shifted` 3, the rest <= 2. **`ring.c`**: complexity (lizard CCN) `ring_sample` 8,
  `fmt` 8, `cell` 7, `note` 6, `line` 3, `ring_draw` 3. There is no coverage tool for the mn10300 simulator (`--debug-insn` is not compiled in), so coverage is a proxy: all 35 statement-deletion
  mutants are killed (each statement runs and matters) and every branch operator mutant but the equivalent ones above. At that coverage CRAP = complexity (<= 8); even at 50 % it would be <= 16. None is near 30.
- Not tested: `mutate_ring.py` itself (a throwaway tool); the first-paint time and the stack headroom in the mov task (**U**, camera).

## 6. Open (U) and next

- **U** (camera): everything in section 4; that idle = E70/E74/E76 all 0; the mov task's stack headroom; the time of the first paint; that stock leaves 0x601E75C6 untouched in S-AF.
- Next probe if the verdict is "needs ring-on": spec D1 (`e-p1-v27-ringprobe2`: this build plus `0x6F23D886({256, dir})` once on entering A/S + S-AF, `{257}` on leaving, GT on screen).
- Stage A / B (the feature and the menu: ring = aperture in A, shutter in S, FOCUS RING row extended) follow only after a GO.
