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
- ~~Next probe if the verdict is "needs ring-on"~~: the camera said so on 2026-12-09 (probe1, issue #117 comment): **built as `e-p1-v27-ringprobe2`, section 7.**
- Stage A / B (the feature and the menu: ring = aperture in A, shutter in S, FOCUS RING row extended) follow only after a GO.

## 7. Probe 2 (fallback D1), `e-p1-v27-ringprobe2` (issue #117, 2026-12-09)

**Built and simulator-tested, not flashed; pinned on request** (a probe, not a release). Labels as above: **V** read from the bytes or run in the simulator,
**I** inferred, **U** needs the camera. Owner test: `docs/releases/e-p1-v2.7-ringprobe2-test.md`.

Why: probe1 (camera, 2026-12-09, prime lens, A mode): in S-AF `GT 0000` throughout and C6 changed only together with NBUSY (the AF drive, not the ring); in MF
`GT 0001` and C6 changed with `NBUSY 0000` (the ring). So the lens reports the ring only after ring-on (section 4, row 4), which stock sends only in MF and S-AF+MF.

| | |
|---|---|
| Build | `e-p1-v27-ringprobe2` = `e-p1-v25` + stage 0 (`e-p1-v26-s0`, 195 ops, unchanged but two) + `ringprobe` + the ring-on / ring-off command + the readout in MF with PEAKING. **No memory probe** (#89 passed) |
| sha256 of the build | `eb02cf20fdd9dfa6f0c16e9481e70207feec0800e33968d41e1f32a1bcc69fcc` (pinned in the spec) |
| FIRMWARE screen | **BODY 2.6**, same digit ops and start-up stub as ringprobe (the stub is byte for byte the same) |
| Flash | `python3 -I tools/make.py builds/e-p1-v27-ringprobe2.json`, then the usual card steps (keep the stock file to go back) |

### 7.1 What is sent, when, and the evidence

Stock sends ring-on / off through `take_focus_manual` 0x6F20ED53 (cmd in d0, TakeFcs = struct 0x601F79A4): **V** (bytes in `test_build_ring2.py`, `STOCK_FACTS`).

| Fact | Where | Label |
|---|---|---|
| Lens command sender `0x6F23D886`: a0 -> packet {u16 cmd at +0, u8 direction at +2}; 256 = ring on (lens command 0x60 sub 1), 257 = off (sub 2), 259 = update (sub 3), else error 10017; queues a type-17 message and **blocks** on the reply (timeout -1); returns the reply u16 in d0 (0 = ok); entered `call 0x6F23D886,[a2],52` | callers 0x6F20EDBC (256), 0x6F20EE1E (257, MF), 0x6F20EE7C (259), 0x6F20EF13 (257, not MF) | V |
| Argument: direction byte = `get(0x8481)` (FOCUS RING direction, 0 / 1), `call 0x6F1C0401,[d2,d3],12` then `movbu d0,(22,sp)`; the packet at (20,sp) of the caller's frame | 0x6F20EDA8-0x6F20EDB8 (and the 3 other sites) | V |
| Flag order: **+6 = 1 before** the 256 is sent (0x6F20ED9D), **+6 = 0 before** the 257 (0x6F20EEDB, 0x6F20EE00). The 256 is only sent when +6 == 0 and TakeFcs +1 == 1 (MF) or +2 == 1 (S-AF+MF); outside MF the function only ever sends the 257 (jmp 0x6F20EEC9) | 0x6F20ED5A-0x6F20ED9D, 0x6F20EEC9 | V |
| Who calls it: `mode_start` 0x6F20C80A (TakeFcs state +5 0 -> 1: cmd 256), `mode_end` 0x6F20C8CD (+5 1 -> 0, i.e. live view over: cmd 257), `mode_update` 0x6F20C905 (copies prm 0x8C61, 0xC021, 0x8DE1, 0x8551 into +0..+3 first; MF or S-AF+MF: 256 if +6 == 0 else 259; otherwise 257 if +6 == 1) | 0x6F20C8A0, 0x6F20C8D8, 0x6F20C99B, 0x6F20C9AC | V |
| Mode (prm 0xC011) is **not** one of the four copied settings: A -> P with S-AF raises no `mode_update`, so a ring-on left by this probe stays on until we send the 257 | 0x6F20C905-0x6F20C98A | V |
| What the lens does with the ring in S-AF after ring-on (focus drive? events 0x04060053 -> MF Assist?) | - | **U** |
| That a blocking send from the mov task (the wait wrapper where the hook runs) is safe, and does not collide with TakeFcs's own send in the TakeFcs task (same reply event 0x0A61CC6D) | - | **U** |
| That leaving live view for the menu or playback raises `mode_end` (so stock sends the 257) | - | **U** (photo 5 of the test shows it) |

What `ring_ctl` (src/ring2.c) does, once per live-view pass, after the counters (the same counters and screen as ringprobe):

- **ok** = prm FC 0 (S-AF) and AM 0, TakeFcs copies +1 and +2 both 0 (stock has applied the setting), TakeFcs started (+5 == 1) and in live view (+9 == 1).
  If ok does not hold (MF, S-AF+MF, C-AF, the copy stale, TakeFcs not started, not live view): **nothing is sent**, the dwell and the entry are forgotten. MF, S-AF+MF and C-AF are stock's.
- **want** = ok and mode A (4) or S (5). Needs `+6 == 0` (stock has not sent it) and **12 passes** in the state (the dwell: stock's `mode_update` has long finished) and E70 / E74 / E76 all 0
  (no AF or release running): then **+6 = 1, `0x6F23D886({256, (u8)get(0x8481)})`**, once per entry (`done`; an error answer is not retried, a +6 cleared by stock inside the state is not re-sent).
  With `+6 == 1` already (our send before a menu visit, or stock's): nothing is sent.
- ok, **not** want (P, M, others, S-AF) and `+6 == 1`: after the same dwell and idle test **+6 = 0, `0x6F23D886({257, dir})`**, once (+6 is 0 afterwards).
- Leaving to MF or S-AF+MF: no 257; stock's `mode_update` sees +6 == 1 and sends the 259 (ring stays on, as in stock MF). Leaving to C-AF: stock's `mode_update` sends the 257. Leaving live view:
  stock's `mode_end` sends the 257 (this code cannot run then: its hook only runs in live view). The next live view is a new entry.
- Returns d0 != 0: `ER` counts it (one hex digit). 0: `ON` / `OFF` count it (acked).

Screen = ringprobe's 12 lines with three additions (section 1 otherwise unchanged; the counters of lines 8-11 still restart on a change of mode, focus mode or S-AF+MF, ON / OFF / ER / PASS do not):

| Line | Now |
|---|---|
| 4 | `A4 89ABCDEF T5 01 T6 01`: + TakeFcs +5 (started) and +6 (ring-on sent) |
| 5 | `GT 0001 JS 0000 DR 01 ER 0`: **GT stays here**; ER = lens commands that returned an error (one hex digit) |
| 12 | `PASS 0001 ON 01 OFF 00`: acked ring-on / ring-off commands since power-on (hex, wrap at 256) |

The readout is also drawn in **MF with PEAKING set** (the owner found it hidden): `src/s0mf.c` is stage 0's `s0.c` without the clause that returns in MF with a PEAKING colour
(`test_build_ring2.py` proves the rest is the same text); peaking does not run while the readout owns the plane. For this probe only.

### 7.2 Patch table (differences from ringprobe; everything else is ringprobe's ops)

All stock bytes below are 0xFF in stock and in v25, and **no other `builds/e-p1-*.json` writes in the #117 claim** but ringprobe, probe1 (= ringprobe + memprobe) and this build (the same probe; alternatives, never flashed together):
checked by `build_ring.py` (`FAMILY`) and by `test_build_ring2.py` against every spec.

| Address (block 0 offset) | Stock bytes (first 8 B) | New | Size |
|---|---|---|---|
| 0x6F334200 (0x1A2DE0) | `ffffffffffffffff` | stage 0's `.text` relinked with `entry.S` (as ringprobe) and `s0mf.c` | 829 B (ringprobe 859) |
| 0x6F33D000 (0x1ABBE0) | `ffffffffffffffff` | `.text` + `.rodata` of `src/ring2.c` (font, formats, the control) + the thunk `src/ringcmd.S` (24 B: packet at (4,sp), `call 0x6F23D886,[a2],52`) | 2,109 B (limit 2,176 = 0x880) |
| 0x6F33D880 (0x1AC460), alias 0xAF33D880 | `ffffffffffffffff` | the state: explicit zeros, 34 B (28 + dwell, done, ON, OFF, ER) | 34 B |
| 0xAF33D8C0-0xAF33D9F7 | not loaded (stock 0xFF) | `shadow`, 12 x 26 B | 312 B RAM |

The start-up stub (0x6F1B1A00), the 9-byte hook (0x6F52FB4E), stage 0's `.data` and the digit op are ringprobe's, byte for byte (the code run moved from 0x7C0 to 0x880 B, the state from 0x6F33D7C0 to 0x6F33D880, the shadow from 0xAF33D800 to 0xAF33D8C0: all inside the claim 0x6F33D000-0x6F33DBFF).
Stack (`-fstack-usage`): `ring_sample` 48 B (with `ring_ctl`, `ring_send` inlined) + the thunk 8 B + the stock sender (frame 52 and what it calls: **U**, the mov task's headroom).

### 7.3 Go / no-go for the camera result

Read in the A + S-AF run with the photos of the test file. The facts that decide, in order:

| Reading | Verdict |
|---|---|
| **No hang**, readout alive after the send: `ON 01`, `ER 0`, `T6 01` | the send works from the mov task; if the screen froze right after entering S-AF: the blocking send is the cause, stop, no-go for this route (recover, below) |
| `GT 0001` in S-AF after ON (it was 0000 in probe1) | the gate took; ring reporting is on |
| ring turn, no half-press: `CHG` rises, `NBUSY` stays, D one sign CW and the other CCW | **ring signal in S-AF**: GO for stage A with the busy gate (ring = changes while E70 / E74 / E76 are 0); constants from the photos |
| half-press AF x3: `CHG` and `NBUSY` rise together, `ON` / `OFF` unchanged | AF is separable by the busy flag (as in probe1) |
| MF assist pops up or the picture changes during half-press AF with GT 1 | event 0x04060053 fires in S-AF too (stock model: C6 jump > 1 posts it): record it, it decides how stage A must suppress it |
| `GT 0000` still, `ON 01`, `ER 0` | the command did not take (gate reset by something): look at T6 and JS |
| `ER` > 0 | the lens answered with an error: note the lens model |
| S mode behaves as A | the same state machine (md 5) |
| leave to MF and back: `GT 0001` in MF, then `ON` +1 after about 0.5 s in S-AF | stock's 259 / 257 and ours fit together |

### 7.4 Tests (`test_build_ring2.py`, `test/scenarios.py` `build(v2=True)`, `mutate_ring.py ring2 | s0mf`)

- **Simulator** (`VARIANT=2 test/run.sh`): the real `ring2.c`, `s0mf.c`, `ringcmd.S`, `entry.S`, `fw.S` against the fakes (new: the stock sender `0x6F23D886` entered `call [a2],52`, clobbering a2, logging every
  call as cmd | direction << 16 | TakeFcs +6 at the call << 24; the getter answers prm 0x8481). Same whole-plane check as ringprobe; the screens changed as in 7.1. New scenarios:
  entering S-AF in A sends the ON once, after exactly 12 passes (and not before), with the flag already set; repeated passes do not resend; A -> S keeps it; the AF-busy change and the ring change are counted
  apart (NBUSY / MAX B vs CHG / MAX I) in the ring-on state; S-AF -> MF (also before TakeFcs has the new mode) and S-AF+MF and C-AF send nothing and leave +6 alone; MF -> S-AF waits for TakeFcs's copy;
  back from the menu with the ring still on does not resend, back after stock's `mode_end` does; a +6 cleared by stock inside the state is not re-sent; A -> P and A -> M send the 257 once, with +6 = 0 already
  at the call; P with +6 == 0 sends nothing; a transient out of the state restarts the dwell; E70 (high byte too), E74, E76 busy block the send and E72 does not; TakeFcs not started, or not in live view, block it;
  direction byte 0 / 1; an error answer (ER, not ON, no retry); registers d2 d3 a2 a3 and sp preserved on every pass; MF with PEAKING drawn, peaking not run.
- `test_build_ring2.py` (see the file): spec regenerated byte for byte and pinned; ops = ringprobe's but the text, ring and state; bytes of the stock facts of 7.1; the thunk's bytes; the claim, 0xFF in stock and v25, nobody else writes
  there; s0mf = s0 minus the clause; the simulator ran the shipped bytes; this README's table.

### 7.5 Results (2026-12-09)

- **Simulator script** (`scenarios.build(v2=True)`): passes, 367 ops, 32 screens (the first part is ringprobe's 134 ops with the changed lines). pytest (`test_build_ring.py` + `test_build_ring2.py`): 53 passed (about 90 s).
  `tools/release_check.py`: the pinned `e-p1-v27-ringprobe2` rebuilds to its hash (OK), 0 failed over all pinned specs.
- **Mutation, `src/ring2.c`** (`python3 -I mutate_ring.py <scratch> 10 ring2`, simulator script as oracle): **277 mutants, 2 invalid, 275 valid, 264 killed = 96.0 %**; every statement deletion killed, every mutant of `ring_ctl` / `ring_send`
  killed. 11 survivors, all triaged: (a) equivalent, 10: initial `last` 0 -> 1 (the first pass only takes the count); `d < 0` to `<= 0` and `0 -> 1` in `note` (d is never 0 there); `a > maxb` / `a > maxi` to `>=` (stores the same value);
  `valid = 1` to 2 (only tested for non-zero); `(int)x < 0` to `<= 0` and `0 -> 1` in `fmt` (-0 is 0); shadow fill `0xFF` to `0xFE` / `0x100` (any value that is not a character of the text). (b) killed by pytest, not by the simulator, 1:
  `shadow[ROWS * COLS]` to `ROWS + COLS` fails `test_sections_and_the_places_they_take` (checked by hand: the build then does not give 312 B). The first run of this script left 12 survivors; one was a missing test (TakeFcs +2, the S-AF+MF copy,
  not yet updated while the setting is already S-AF) and became the scenario "S-AF+MF -> S-AF, TakeFcs copy not updated yet".
- **Mutation, `src/s0mf.c`** (`... 10 s0mf`: `s0_tick` only; the canary and `text` are stage 0's, tested by its own harness): **34 mutants, 34 valid, 31 killed = 91.2 %**. 3 survivors, equivalent: the colour of the demo text `1 -> 0 / 2`
  (the readout repaints every cell of that area in the same pass, so the colour is never seen) and `return 1` to `return 2` (the caller only tests for non-zero). The first run left 11: the four single-gate cases, the plane-gate return, and the
  clear / show arguments became scenarios and fake logs (clear id and colour, show kind and id).
- **Mutation, `build_ring.py`** (mutmut 3.10 over the functions this change touched: `link`, `merge_ops`, `check_places`, `spec_text`, `main`; both test files; `pyproject.toml` here): **463 mutants, 448 killed (96.8 %), 15 survivors**. All equivalent here:
  14 are upper-case variants of paths (`BUILD/TOOLCHAIN`, `SRC`, `fw.s`, `entry.s`, `ENTRY.o`, `RING.ELF`, `BUILDS/E-P1-V25.JSON`, `FIRMWARE`, `BUILDS`: the Mac file system ignores case; they would die on Linux) and 1 is
  `--gc-sections` dropped in `link` (no dead section in this link). The first run left 18: the two `spec_text` default-variant mutants and `print(None)` in `main` became tests (`test_variants_table`, the stdout assertion in
  `test_build_is_the_committed_pinned_spec`; mutmut maps a function to the first test that touches it, so its stats file had to be rebuilt to see the new assertion).
- **CRAP** (threshold 30): Python (coverage.py branch + radon): `build_ring.py` 97.5 % (only the two `__main__` lines, run in a subprocess by `test_cli_builds_the_named_variant`), every function 100 % covered, CRAP = complexity: `merge_ops` 14,
  `check_places` 11, `main` 5, `check_digit` 4, `link` 3, `startup_shifted` 3, the rest <= 2. C (lizard CCN): **`ring_ctl` 16**, `ring_sample` 8, `fmt` 8, `s0_tick` 8, `cell` 7, `note` 6, `ring_send` 3, `line` 3, `ring_draw` 3. No coverage tool for the
  mn10300 simulator, so coverage is the mutation proxy: all statement deletions and every branch operator mutant killed but the equivalent ones, i.e. every branch of `ring_ctl` is run and checked. At full coverage `ring_ctl` is CRAP 16;
  it stays under 30 down to 62 % coverage. The six-way `ok` condition is the reason for 16: left as one expression (splitting it would move code, the sha and the whole mutation run for no gain).
- **Not tested** (**U**, camera): the blocking send from the mov task; the stack headroom with the stock sender's frames; that the lens then reports the ring in S-AF; MF Assist events in S-AF; whether the menu / playback raise `mode_end`.

## 8. R1: ring reports without focus drive (issue #117, static study 2026-12-09)

Question (spec section 0, R1): after ring-on `0x6F23D886({256, dir})` in A / S with S-AF the lens reports the ring **and** focus moves (camera, 2026-12-09). Is there a way to get the reports with no focus move? Static only: stock 1.4 block 0 (`build/OLY_E_068_1402_0000_0000/b0.bin`, base 0x6F191420), no camera, nothing built. Labels: **V** read in the disassembly (address given), **I** inferred, **U** unknown. Call-graph claims come from a throwaway script that follows direct `call`s only (**calls through function pointers are not followed: U**); it was deleted.

### 8.1 Answer: (a), the lens moves the focus itself (I, strong). The body has no branch to skip.

| Fact | Where | Label |
|---|---|---|
| The ring-on packet is the **lens-parameter packet** (opcode 0x60 at +12; its debug dump names every field: `.prm.lv.mode`, `fcs_act_mode`, `apert_act_mode`, `exp_delay`, `ap_target`, `ap_speed`, `lens_set`, `wob_amp`, `wob_move`, `ofs_time`, `ofs_move`, `iaf_target`, `iaf_flg`, `iaf_speed`, `iaf_dist`, **`mf_flg`**; format strings 0x6F316A33-0x6F316BB9, dump 0x6F269D40-0x6F269E8A, names in print order, byte +22 = `mf_flg`). Ring-on (sub 1 and sub 3) writes **`fcs_act_mode` = 6**, apert 0xFE, exp_delay 0xFFFF, all other fields 0, and byte 22 (= `mf_flg`) = the direction byte | 0x6F1DBA30-0x6F1DBA52 | V |
| So the body does not send a focus move: it tells the lens "focus action mode 6" (manual focus) with a flag. The AF code sends the same packet with other modes (0xFF stop, 4 / 1 / 3 / 2 = scan and move, with `iaf_target` etc.) from `fcs_movie_mfts_*`-class code at 0x6F268AA4-0x6F26B800 (senders 0x6F269E8A, 0x6F26A1C1, 0x6F26AEBC, 0x6F26B44C). **Mode 6 is stored nowhere but the ring commands** (0x6F1DBA35, and 0x6F1DBABD for sub 4) | 0x6F26xxxx stores of byte 0 | V |
| All senders of lens packets (`0x6F1D224F`, the queue): 0x6F1CDDD1 (opcode 0x60, act 0xFE / 0xFE, no target), 0x6F1CE850 (act 0xFE, aperture mode 1 / 2 + target), 0x6F1DBB06 (the ring command), the four AF senders above. **No other site builds a focus move** | `grep call 0x6F1D224F` | V |
| In MF stock TakeFcs sends only 256 / 257 / 259 (`take_focus_manual` 0x6F20ED53, all four sends go to 0x6F23D886). No per-turn drive command exists in that function or its callees | 0x6F20ED53-0x6F20EF46 | V |
| **Event path is UI only.** 0x04060053 (C6 moved by more than 1, gate 0x601E9B36 == 1) is queued by 0x6F1CFEA2 into the slots 0x601E9C0C-0x601E9C18 and delivered by 0x6F1D004C. The state-table handlers: 0x6F3C9344 (sets E72 = 1 through 0x6F36030E(1), UI reset 0x6F3CB750, and only if setting 417 == 1 and the checks 0x6F36167A / 0x6F3C9494 pass: state 40 -> 11), 0x6F3DFB50 (the same pattern), 0x6F3BDA29 and 0x6F3C18B1 (setting 41 -> UI reset 0x6F3CB750 / 0x6F3C0AAD), 0x6F3DF9C9 (settings 36 / 115). The reachable closure of each (up to 1,582 functions) contains **no call to 0x6F23D886, 0x6F1DB992 or 0x6F1D224F and none of the 51 TakeFcs post sites** (`mov 0x23459873,d0`). The owner's "E72 = 1 on ring turns, no magnifier" is exactly this: handler ran, setting 417 off | handlers above | V (direct calls only), U for pointer calls |
| The poll-reply path only copies cells and posts events. Both poll-reply handlers (0x6F1DC325, 0x6F1DC7EA) call 0x6F1CFC38, which writes RAM and posts events; the only callbacks it runs are 0x601E9C28 (the lens command queue pump, 0x6F1D2484) and 0x601E9C2C (the type-4 resend hook, set at 0x6F561587 by the exposure module, 0x6F5615B6) | 0x6F1CFC29, 0x6F1CFD79, 0x6F1CFDFA, setters 0x6F1D12B2 / 0x6F1D12C5 | V |
| The gate 0x601E9B36 (and JS 0x601E9B38, DR 0x601E9B3A) is **body RAM only**; the lens never sees it. It only decides whether 0x6F1CFC38 posts 0x04060053. Writing it (or the two RAM cells) cannot stop the lens from driving focus, and clearing it only removes the events | 0x6F1CFB49, 0x6F1CFCA8 | V |
| **C6 is not a separate ring sensor.** probe1 (camera): in S-AF with the gate off C6 changed only with NBUSY (the AF drive); in MF it followed the ring. ringprobe2: after ring-on C6 follows the ring and AF both. One cell that follows both the AF motor and the ring is the lens' focus position | `bodies/e-p1/NOTES.md` 2026-12-09 | I |
| What C6 is in the reply: the parser 0x6F1D200D copies the lens reply into the record at 0x601E75A4 (arg 0): word +0 flags (bit 0x8000 change posts 0x04060060, bit 1 posts 0x02000700 / 0x02010700), bytes +4 (A8) and +5, word +8 (x5, or -1 for 0xFFFF), half +12, bytes +14 / +15, 8 halves +16..+31 (`laf_dis_m[]` in the state dump), **byte +32 (C4), half +34 (C6)** copied by 0x6F1D2138 | 0x6F1D2022-0x6F1D214B | V layout, I names |

Conclusion: the ring signal the probe sees is the lens' focus position cell, and the lens moves its focus motor because it was put in mode 6. **No body branch makes focus move, so no body patch (skip a handler, block an event, suppress a post) can give "reports, no focus move".** Skipping 0x04060053 handlers or the gate only hides the events the feature does not need anyway. This kills the patch route (b) of the R1 candidates.

### 8.2 The alternatives, checked

| Candidate | Result | Label |
|---|---|---|
| cmd 259 (sub 3) | Same code as 256: the dispatcher at 0x6F1DBA1A-0x6F1DBA28 sends sub 1 **and** sub 3 to 0x6F1DBA30. Identical packet, gate set to 1. It is the "update" while the ring is already on, nothing else | V (0x6F1DBA1C, 0x6F1DBA20) |
| Sub 4 (re-send) | Type 0xFF if the gate is 0, else type 6 with the stored direction (0x601E9B3A). Sent by 0x6F1CFD59-0x6F1CFD72 when bit 0x8000 of the state word rises (lens reset): the lens is re-configured, nothing new | V |
| Direction byte (byte 22 = `mf_flg`) | Stock only ever sends 0 / 1 (`get(0x8481)`, a 1-byte setting with 2 values). What the lens does with other values is not in the body. The thunk `src/ringcmd.S` already lets us pass any byte | V for the source, **U** for the lens |
| Other fields of the type-6 packet | All are zero or 0xFFFF / 0xFE "no action" markers set by 0x6F1DBA30; the lens-side meaning of `fcs_act_mode` values is only visible through the body's use: 0xFF stop, 1 / 2 / 3 / 4 body-driven scan / move, 6 ring, 0xFE "no focus action" (aperture and `lens_set` packets) | V use, I meaning |
| A hand-built packet: `fcs_act_mode` 0xFE (no focus action) with `mf_flg` set | Not constructible through 0x6F23D886 (it maps 256 / 257 / 259 only, else error 10017, 0x6F23D8C0). It would need our own call of the queue 0x6F1D224F with a packet built like 0x6F1CDD86 (0xFE, 0xFE, 0xFFFF ...) | V that it is the only way, **U** whether the lens reports anything in mode 0xFE |
| Lens capability bit | The body reads one lens property here: the lens ID table 0x601E9B52[lens] (set by 0x6F1D0DBB from the lens' ID; 0x0B0A = no lens), predicate 0x6F1D11F8: bit 0x400 of the ID -> "class 1". For class 1, 0x6F1CFC38 posts 0x04060053 from **bit 0x10000 of the state word 0x601E75A4** (0x6F1CFCE0-0x6F1CFCFA) instead of a C6 jump: for those lenses there is a ring flag in the poll that is not a focus position. Which class the owner's lens is: the camera results do not say (the A4 line was not recorded) | V code, **U** class, I that a flag bit may report the ring. **Correction (Opus review 2026-12-09, V): 0x6F1D120A is `btst 10,d0`, mask 0x0A, not bit 0x400: the "class 1" reading is wrong; do not classify lenses on 0x400** |
| Ring on for a moment, then off | Turning it off (257, type 0xFF, gate 0) stops reports and the lens stops following the ring. Nothing remembers the position | I |

### 8.3 Recommendation

1. **No patch for R1.** There is no branch to skip. If the lens cannot be told to report without driving, the verdict is the documented limit: in A / S with S-AF the ring either moves focus (ring-on) or does nothing (stock).
2. **Smallest probe, cost one build and about 10 minutes of owner time** (a variant of `e-p1-v27-ringprobe2`, same screen, same code, three constants and one more readout line):
   - **P-a, direction byte.** In `ring_send` replace `(u8)get(0x8481)` by `get(0x8481) + 2` (values 2 and 3; the thunk takes any byte). Same test as ringprobe2 steps in A + S-AF. Read: does the focus still move with the ring (look at the picture and listen to the motor; C6 / D / S as before), does C6 change, CHG? Outcomes: (i) focus moves, C6 changes as with 0 / 1: the byte is only a direction, no help. (ii) C6 changes, focus does not move: report-only found (then also try 0x80 and 0xFF). (iii) no C6 change, focus does not move: the lens ignores unknown values.
   - **P-b, mode 0xFE packet.** Our own packet through 0x6F1D224F (copy the bytes of 0x6F1CDD86: opcode 0x60, byte 0 = 0xFE, byte 1 = 0xFE, +2 = 0xFFFF, rest 0) plus `mf_flg` (byte 22) = 1 and `0x6F1CFB49(1)` (the gate) once per entry. The readout is C6 / CHG / D / S with and without ring turns, plus the **new line**: the lens ID u16 0x601E9B52, the state word A4 (already on line 4) and the cells +8 (0x601E75AC), +12 (0x601E75B0), +16..+31 (0x601E75B4-0x601E75C3), C4 (0x601E75C4): turn the ring and AF, and see which cell follows what. If a cell other than C6 follows the ring and not AF (or a bit in A4 for a class-1 lens), that is the ring signal. Needs about 150 B of new code and a simulator test of the packet bytes. **Do P-a first** (a constant, no new protocol); do P-b only if the new readout line (the lens ID and the extra cells, which can be added to P-a's build for free) shows a candidate cell.
   - Before any of this, **re-read the existing ringprobe2 photos**: line 4 (A4) and line 3 (A8, C6) while turning the ring in A + S-AF. If A4 bit 0x10000 (the fifth hex digit from the right, `0001xxxx`) changes with ring turns, the lens is class 1 and the flag is the report.
3. If P-a and P-b both end in "focus moves whenever the ring reports", the aperture-by-ring feature needs a different ring source (none known) or is a no-go with a documented reason; the cheapest honest fallback is the stage-B menu row plus the ring doing focus as in S-AF+MF (stock).

### 8.4 Not examined (U)

- Calls through function pointers in the handler closures (the call-graph script follows direct `call`s only); the translation entries `{0x04060053, 0, event, ...}` at 0x6F4B2CD8, 0x6F4B39E0, 0x6F4B4C74, 0x6F4B5064, 0x6F4BD2B4 (they map the event to other events: 0x04020060, 0x0200013C ...); the lens-side firmware.
- The Olympus debug dump prints `apert_act_mode` from the same byte as `fcs_act_mode` (0x6F269D96 and 0x6F269DA5 both `movbu (a2)`): a print quirk, not a different layout (the stores at 0x6F1DBA35 / 0x6F1DBA3A put 6 and 0xFE into bytes 0 and 1).

## 9. Probe 3 (R1 probe P-a), `e-p1-v27-ringprobe3` (issue #117, 2026-12-09)

**Built and simulator-tested, not flashed; pinned on request** (a probe, not a release). Labels as above. Owner test: `docs/releases/e-p1-v2.7-ringprobe3-test.md`.

Why: ringprobe2 (camera): after ring-on the lens reports the ring (C6 follows, NBUSY flat) **and focus moves with the ring**. R1 (section 8): the lens moves its own focus, the body has no branch to skip;
the one untried lever that stays inside the stock command is the packet byte 22 = `mf_flg` (stock sends only 0 / 1). The ringprobe2 photos show A4 = 0x0000E0C0 with the ring on and 0x0000E040 off:
bit 0x10000 (lens class 1) was never set, so the class-1 flag is not a candidate for this lens.

| | |
|---|---|
| Build | `e-p1-v27-ringprobe3` = `e-p1-v27-ringprobe2` with `src/ring3.c` / `ring3.ld` in place of ring2 (stage 0's text, `s0mf.c`, the thunk `ringcmd.S`, the hook, the start-up stub, the digit op unchanged but for the call displacements into the ring code) |
| sha256 of the build | `4ff3385f009a78586bde3a0b1540e86c2e45885c8a56bda4018ddce764f33132` (pinned in the spec) |
| FIRMWARE screen | **BODY 2.6**, as ringprobe2 |
| Flash | `python3 -I tools/make.py builds/e-p1-v27-ringprobe3.json`, then the usual card steps (keep the stock file to go back) |

### 9.1 The values: by mode, not cycled

| Mode (S-AF, settled) | mf_flg byte of the ring-on `{256, byte}` | Note |
|---|---|---|
| A | `get(0x8481) + 2` (2 or 3) | README 8.3 P-a: a value no stock send has, still carrying the direction |
| S | `0x80` | the high bit |
| M | `0xFF` | all bits |
| P | none: ring-off if +6 == 1 (the control, as ringprobe2's P) | |

Why by mode and not a table stepped by some user action: it needs no new state (the value is a pure function of the mode and the direction setting), no way to lose track of which value is in the lens, nothing to detect from the
readout task, and the dial is an action the owner can do safely and see (SV on the screen). A table stepped by "entry into S-AF after a mode change" would need a counter that survives menu visits, power-off and transients,
and a wrong guess would silently test the same value twice. The price: three values in one flash (not four), the mode that carries each is fixed, and M now also gets ring-on in S-AF (a probe-only change; M was never wanted by ringprobe2).
A fourth value costs a flash: edit the constants in `ring_ctl`.

### 9.2 What changed against ringprobe2 (`src/ring3.c`)

| Change | Why |
|---|---|
| value by mode (9.1); `want` = A, S or M | the probe |
| the state remembers the byte last sent (`val`, shown as SV; 0 after a ring-off, set before the call so an error answer is not retried). With the ring on and `val` not the mode's byte: **ring-off, then ring-on one pass later** (two commands in two passes, both stock's and camera-tested; no 259, which has not run on the camera) | a value change while the ring is on (A -> S, S -> M) must reach the lens |
| `done` and the dwell are reset on any change of mode / focus mode / S-AF+MF (`ring_sample`'s triple), not only when the state is left | **the A -> S bug of ringprobe2** (owner, 2026-12-09): stock had cleared +6, the done flag stayed set, no re-send. Now a changed mode is a new entry |
| the command is sent on the **12th** pass of the state (`dw` counts up to DWELL, the send is the pass that reaches it), ringprobe2 on the 13th | Opus review of ringprobe2 |
| **TakeFcs +6 is written after the 256 returns** (stock and ringprobe2: before). The 257 still clears it before (stock's order) | Opus review: while the blocking 256 is in flight TakeFcs (non-MF) sees +6 == 0 and cannot start its own 257. Safe: stock's own readers of +6 (`mode_update`, `mode_end`) only ask "is it 1" and act on their own events; the cost is a window of a few ms in which a `mode_end` (live view left at that very moment) sees +6 == 0 and sends no 257; then the lens keeps the ring on, +6 becomes 1 afterwards (flag and lens agree), and the next ring-off is ours (P) or stock's (C-AF / MF) |
| readout 15 rows (`ROWS` 15, shadow 390 B): line 5 `GT #4 DR #2 SV #2 ER #1` (JS dropped; DR = the byte the lens task stored from the packet, 0x601E9B3A), new rows 13 `ID #4 C4 #2` (lens ID u16 0x601E9B52 = slot 0 of the table read by 0x6F1D11F8, V; byte 0x601E75C4), 14 and 15 the lens record words +8 +12 +16 and +20 +24 +28 (0x601E75AC-0x601E75C3, each printed like A4) | README 8.3 P-b "free" cells: if any cell other than C6 follows the ring and not AF it is the signal |

Unchanged: everything not listed (the gates `ok`, the idle test E70 / E74 / E76, MF / S-AF+MF / C-AF stock's, the 257 for P, `ER`).

### 9.3 Patch table (differences from ringprobe2; everything else is ringprobe2's ops)

| Address (block 0 offset) | Stock bytes (first 8 B) | New | Size |
|---|---|---|---|
| 0x6F334200 (0x1A2DE0) | `ffffffffffffffff` | stage 0's `.text` relinked (same code as ringprobe2; only the call displacements into the ring code differ) | 829 B |
| 0x6F33D000 (0x1ABBE0) | `ffffffffffffffff` | `.text` + `.rodata` of `src/ring3.c` + the thunk `src/ringcmd.S` (unchanged, 24 B) | 2,281 B (limit 2,560 = 0xA00; ringprobe2 2,109) |
| 0x6F33DA00 (0x1AC5E0), alias 0xAF33DA00 | `ffffffffffffffff` | the state: explicit zeros, 34 B (ringprobe2's 33 + `val`) | 34 B |
| 0xAF33DA40-0xAF33DBC5 | not loaded (stock 0xFF) | `shadow`, 15 x 26 B | 390 B RAM |

All inside the #117 claim 0x6F33D000-0x6F33DBFF; code run, state and shadow do not overlap (`ring3.ld`). `build_ring.py` `FAMILY` now has the three probes + probe1, which may share the claim (alternatives, never flashed together).
Stack (`-fstack-usage`): `ring_sample` 48 B (the same as ringprobe2), `line` 72, `ring_draw` 44, the thunk 8 B + the stock sender's frames (**U**).

### 9.4 Go / no-go for the camera result

| Reading (per mode, ring turned with no half-press) | Verdict |
|---|---|
| `CHG` up, `NBUSY` flat, **focus does not move** | report-only found for that byte: GO for stage A with that byte (then the 12th-pass send, off-then-on and the TakeFcs order are the shipping logic) |
| `CHG` up, focus moves, for all three | the byte is a direction flag only: P-a is a no; next is P-b (a hand-built 0xFE packet, section 8.3) |
| `CHG` flat, focus does not move | the lens ignores the byte (note which one): the other modes' bytes still tell |
| ring turn changes line 14 / 15 (or C4) but not `CHG` | another cell carries the ring: read it with the next build |
| `ER` > 0 | the lens refuses the byte |
| `SV` not the table's value, or `ON` not rising on a mode change | a bug here: the photos of lines 4 / 5 / 12 decide |

### 9.5 Tests (`test_build_ring3.py`, `test/scenarios.py` `build(v3=True)`, `mutate_ring.py ring3`)

- **Simulator** (`VARIANT=3 test/run.sh`; `test3.ld` = ring3.ld's map): the real `ring3.c`, `s0mf.c`, `ringcmd.S`, `entry.S`, `fw.S` against the fakes (harness `SROWS` = 15). Whole-plane check with 15 rows; new cells given distinct
  values so a wrong address or digit order shows. Scenarios (`ring3_part`): A sends `dir + 2` (direction 1 -> 3, 0 -> 2) on exactly the 12th pass and not before, with +6 still 0 at the call and 1 after; repeated passes send nothing;
  A -> S: off first (257 with the direction byte, +6 already 0) then on one pass later with 0x80; S -> M: off then 0xFF; M -> P: off once, nothing after; P -> A; stock having cleared +6 on the mode change (the owner's bug): the
  on follows alone; direction byte 0xFF (a byte: 1; the 257 carries 0xFF); the menu and back with the same byte sends nothing; live view over sends again; +6 cleared by stock inside the state is not re-sent;
  MF, S-AF+MF, C-AF and their not-yet-copied states send nothing; a transient restarts the dwell; E70 / E74 / E76 busy block; TakeFcs not started / not in live view block; an error answer on both commands: ER 2, ON / OFF
  unchanged, SV and +6 set, no second try. Exact screen after the sends (SV, ON, OFF, ER).
- `test_build_ring3.py`: spec regenerated byte for byte and pinned; ops = ringprobe2's but text, ring and state; sections and places (0xA00 run, state, 390-B shadow in the claim); the thunk's bytes; new bytes 0xFF in stock and v25 and only the family
  writes in the claim; variant table and CLI; the simulator script passes and ran the shipped bytes; this section's table.

### 9.6 Results (2026-12-09)

- **Simulator script** (`scenarios.build(v3=True)`): passes, 416 ops, 33 screens of 15 rows. pytest (`test_build_ring.py` + `test_build_ring2.py` + `test_build_ring3.py`): 64 passed (about 150 s; 11 new). The ringprobe and ringprobe2 scripts still pass with the 15-row-capable harness.
- `tools/release_check.py`: the pinned `e-p1-v27-ringprobe3` rebuilds to its hash (OK, `python3 -I tools/make.py` prints `(pinned)`), 0 failed over all pinned specs.
- **Mutation, `src/ring3.c`** (`python3 -I mutate_ring.py <scratch> 10 ring3`, simulator script as oracle): **326 mutants, 0 invalid, 326 valid, 315 killed = 96.6 %** (the full rerun killed 314; the 315th, `dw <= DWELL`, was killed by the `dw == 12` check and run by hand). 11 survivors, all triaged: (a) equivalent, 10: initial `last` 0 -> 1 (the first pass only takes the count);
  `d < 0` to `<= 0` and `0 -> 1` in `note` (d is never 0 there); `a > maxb` / `a > maxi` to `>=` (stores the same value); `valid = 1` to 2 (only tested for non-zero); `(int)x < 0` to `<= 0` and `0 -> 1` in `fmt` (-0 is 0);
  shadow fill `0xFF` to `0xFE` / `0x100` (any value that is not a character of the text). (b) killed by pytest, not by the simulator, 1: `shadow[ROWS * COLS]` to `ROWS + COLS` (checked by hand: a 41-B shadow; `test_sections_and_the_places_they_take` asserts 390 B).
  The first run left 13: two were missing tests, now scenarios: the reset of the dwell and the done flag when the gate alone fails (TakeFcs not started, not in live view, no change of mode: deleting the reset in `ring_ctl` survived because
  the old scenario toggled the focus mode first), and the dwell counter stopping at DWELL (`dw <= DWELL` survived; killed by hand after the new `state dw == 12` check).
  Not rerun for ringprobe3: `src/s0mf.c` (unchanged since ringprobe2: 34 mutants, 91.2 %, section 7.5).
- **Mutation, Python**: the change to `build_ring.py` is data (`VARIANTS`, `FAMILY`, `DESCRIPTIONS`; no function body), which mutmut does not mutate. Four hand mutants of that data (`ringprobe3` dropped from `FAMILY`, `ld` ring3 -> ring2, a changed
  description, `pin` False) are each killed by a test. `mutate_ring.py` and `test/scenarios.py` are test tooling (the first is not tested, as before).
- **CRAP** (threshold 30): C (lizard CCN): **`ring_ctl` 22** (ringprobe2: 16: M wanted, the value test), `ring_sample` 8, `fmt` 8, `cell` 7, `note` 6, `ring_send` 6, `line` 3, `ring_draw` 3. No coverage tool for the mn10300 simulator, so coverage is the mutation proxy: every branch of `ring_ctl` is run
  and checked (all statement deletions and every branch mutant killed but the equivalent ones). At full coverage CRAP = 22; it stays under 30 down to 75 % coverage. Left as one function: splitting the six-way `ok` out would move code and the sha for no gain.
  Python (coverage.py branch + radon): `build_ring.py` 98 % (only the two `__main__` lines, run in a subprocess by the CLI tests), CRAP = complexity: `merge_ops` 14, `check_places` 11, the rest lower; `test/scenarios.py` `screen` 10, `build` 6.
- **Not tested** (**U**, camera): everything in 9.4; what the lens does with 0x80 / 0xFF / dir + 2 (a lens could in principle hang on a byte it does not know: the recovery is the battery pull); the stack headroom with the stock sender's frames (unchanged from ringprobe2).

## 10. R2: ring reports, focus must not move (issue #117, static study 2026-12-09)

Question (owner, 2026-12-09): in AF, with the ring set to aperture / shutter / shift / comp, a ring turn must not move focus; drift plus refocus on half-press is rejected; in MF the ring focuses as stock. Camera facts: after ring-on `0x6F23D886({256, mf_flg})` in S-AF the lens reports the ring (C6 = 0x601E75C6 changes, CHG up, NBUSY flat) and drives focus itself for every `mf_flg` tried (0/1, 2, 0x80, 0xFF); lens ID 0x110A; record +8 (0x601E75AC) went FFFFFFFF -> 0x10E -> 0xCB8 after ring turns. Static only, stock 1.4 block 0 (`build/OLY_E_068_1402_0000_0000/b0.bin`, base 0x6F191420), no camera, nothing built, no pin touched. Labels **V** read in the disassembly (address given), **I** inferred, **U** needs the camera. A throwaway disassembly was used and deleted.

### 10.1 What the AF code actually sends (V unless marked)

| Fact | Where | Label |
|---|---|---|
| Lens class predicate `0x6F1D11F8(slot)`: lens ID (`0x601E9B52[slot]`) == 0x0B0A -> 0, else `(ID & 0x0A) != 0` -> 1. Owner's lens 0x110A -> **1**. Class 1 takes the mFTS path everywhere below (the 0x8003-0x8006 packets at 0x6F264052 are for class 0 only). For class 1, stock's ring event 0x04060053 comes from **bit 0x10000 of the state word A4** (0x6F1CFCE0-0x6F1CFCFA), not from a C6 jump; the owner's "E72 = 1 on ring turns" shows that flag does fire in ring-on | 0x6F1D11F8, 0x6F263F26, 0x6F1CFCA8 | V |
| One lens packet type for all focus actions: opcode 0x60 at message +12, payload at +16 = the field list of the debug dump (names 0x6F316A33-0x6F316BB9, dump 0x6F269D40-0x6F269E8A): byte +0 `fcs_act_mode`, +1 `apert_act_mode`, +2 u16 `exp_delay`, +4 u16 `ap_target`, +6 `ap_speed`, +7 `lens_set`, +8/+10/+12/+14 `wob_amp/wob_move/ofs_time/ofs_move`, +16 u16 `iaf_target`, +18 `iaf_flg`, +19 `iaf_speed`, +20 u16 `iaf_dist`, **+22 `mf_flg`**. Message `M` (72 B, zeroed by 0x6F2AD8CE): +0 pointer to a result cell, +4 completion callback, +8 u16 type 3, +12 packet | 0x6F26ACC9 (0x6F26AD08-0x6F26AD81) | V |
| `fcs_act_mode` values in use: **0xFF stop** (`stop_lens` 0x6F269C18, and ring-off 257 = the same byte with `mf_flg` = dir, 0x6F1DBA6B), **1/4 scan** (`scan_lens` 0x6F26A239 = move to target, then mode 4 toward +-32767; `scan_lens_caf` 0x6F26A7C1), **2 relative move** (`ofs_move` = signed delta, 0x6F26B20D, sent chunked by `move_lens_ofset` 0x6F26B0C1: chunk <= u16 at `*(ctx+60)+0x120C`), **3 absolute move** (`iaf_target`, `move_lens` 0x6F26ACC9), **6 ring** (only ring-on), 0xFE = "no focus action" (aperture packets) | senders 0x6F269E8A, 0x6F26A1C1, 0x6F26AEBC, 0x6F26B44C, 0x6F1D22BD x5 | V |
| **There is one action register.** Every AF packet rewrites byte +0, so a move packet replaces mode 6, and ring-off/stop is mode 0xFF. Stock's own S-AF+MF agrees: after each AF the stock code re-sends the ring-on (ringprobe2: ON 04, 05, 06 after the half-presses) | packets above; README 7 photos | V packets, **I** that the lens drops mode 6 |
| **Absolute move, the high-level call:** `0x6F263F06(a0 = result scratch, d0 = target s16, d1 = flag byte, a1 = cmd)` entered `call 0x6F263F06,[d2,d3,a2,a3],128`; returns u16, 0 = ok. For class 1 it clears the halfword `*(ctx+4)+14864` (ctx = the pointer stored at 0x602148CC), then cmd 0 -> `move_lens`, cmd 0x10 -> `move_lens` with that flag set, cmd 0x20 -> relative `0x6F26B0C1(ctx, delta, flag)`, cmd 3 -> `scan_lens_caf`, cmd 0x11 / default -> `scan_lens`. `result` is touched only on the class-0 path. Callers: the AF state machine (0x6F246BB7, 0x6F251616, 0x6F25E082, 0x6F26089B ...) | 0x6F263F06-0x6F264126 | V |
| `move_lens(ctx = *0x602148CC, d0 = target, d1 unused)` 0x6F26ACC9: guard `0x6F1CF5C9(0)` != 0 (else returns 1); packet mode 3, apert 0xFE, `exp_delay` = `*(*(ctx+60)+0x1234)`, `lens_set` = 4 if `*(*ctx+36)` != 0, `iaf_target` = target, `iaf_flg` = byte `*(*(ctx+4)+10)`; queued by `0x6F1D224F` (call at 0x6F26AEBC; **non-blocking**: takes mutex 5 via 0x6F1A11EF / 0x6F1A1210, pops a node from the free list, `0x6F1D254B` enqueues, returns u16 0 = queued; the lens task pump 0x6F1D2484 sends it); then **blocks on event flag 0x0A61CDAC, timeout -1** (`0x6F1A0512`, call at 0x6F26AF54; the completion callback 0x6F26468D writes the status into the result cell and sets the flag); then `0x6F26B95E` waits for the lens to stop: polls the status word at `*(ctx+60)+4` (bits 2 and 0x100) and the AF predicate 0x6F26D9BB, with yields 0x6F26C2C5, gives up after **4,000,000 ticks** of the timer 0x6F2A4326 (unit not verified, about 4 s if microseconds) and returns 1 | 0x6F26ACC9-0x6F26AFDC, 0x6F26B95E-0x6F26BB36 | V |
| **C6 is the AF's own "now position".** `0x6F26BB3D(out)`: `out[0]` = sign-extended `rec+34` (= C6, rec = `0x6F1CF5C9(0)+4` = 0x601E75A4), `out[4]` = 0xFF, `out[8]` = flags from the state bits; the AF state machine keeps it at `ctx+104`, `ctx+28` and a history ring at `ctx+120/124` (0x6F2600B9-0x6F2600FB, callers 0x6F26008B, 0x6F263B80). The AF target `ctx+24` is clamped to `[ctx+84, ctx+88]` and goes unchanged into `iaf_target` (0x6F2607A1-0x6F260811, 0x6F26ACC9). So **C6 and `iaf_target` are the same unit** (the AF does `target = now +- step` and sends it) | 0x6F26BB3D, 0x6F2607A1 | V code, **I** same units, **U** until the probe prints P1 after a move to P0 |
| C6 is `laf_dis_m[0]` in the reply parser (first u16 of the reply's tail array, count in C4 = 0x601E75C4; 0x6F1D20D5-0x6F1D2131). Observed ring size: about +32 to +66 per quarter turn, AF scans move it by hundreds (probe1: 05AA -> 039D -> 03E9 -> 03A1). So one ring turn is a **small** excursion (I, the lens's focus range is not measured) | 0x6F1D200D; camera | I |
| Debug / lens-reset commands (LENS_SETUP, SETDOWN, SLEEP_SHIFT, SLEEP_RETURN, 0x6F1D2B40) are a console; nothing there is a drive inhibit | 0x6F1D2B40-0x6F1D2BD9 | V |

### 10.2 The four options, ranked

**Rank 1: (2) snap-back, built from stock calls only. Feasibility I (good), risk medium.**

- What it does. Idle in ring-on (mode 6, as ringprobe2): baseline `P0` = C6 after the ring has been quiet for ~12 passes. A ring turn shows as C6 changing with NBUSY flat (the existing CHG / NBUSY logic). When C6 has been stable for N passes (N = 8 to start, about 0.15-0.3 s, **U**), `D = C6 - P0` is the turn (sign = direction, size = detents: this replaces the "count" the feature needed anyway). Then, once:
  1. `0x6F23D886({257, dir})` ring-off (stock-proven, blocking, ER 0 on the camera) - the lens is now in the idle state AF always starts from;
  2. `0x6F263F06(scratch, P0, 0, 0)` = absolute move to P0 (V call above), checking AF idle first;
  3. `0x6F23D886({256, dir})` ring-on again (stock-proven), baseline = the C6 the lens reports afterwards (so a one-pulse positioning error does not accumulate).
  Why through ring-off: every step is a state stock already goes through, so nothing relies on how the lens treats a move packet **while** in mode 6 (U, see option 1).
- Units: V that C6 is the AF's now position and the move target is the same unit (I, 10.1). Position source: the existing C6 read; no new field.
- Which task / blocking: no task check anywhere in 0x6F263F06-0x6F26B95E (V); stock calls it from the AF (FCS) task. The ring hook already calls the blocking 0x6F23D886 from the mov task (camera-proven in ringprobe2/3), so the call is legal there; it **blocks** at three points: the 257 and 256 (as before) and `move_lens` (flag wait with timeout -1, then the stop wait up to 4,000,000 ticks). Live view freezes for the duration (U, expect 0.1-0.5 s).
- Code size (I): a thunk like `ringcmd.S` for the dispatcher (a0, d0, d1, a1 loaded, `call 0x6F263F06,[d2,d3,a2,a3],128`), about 24 B; state `P0` u16, `stable` u8, `phase` u8, snap counter u8, last-snap timer u8 (6 B); `ring_ctl` extension about 150-190 B at -Os (baseline, stable test, three calls, re-arm bookkeeping), probe readout +2 rows about 120 B. Total about 300 B against ringprobe3's 2,281 of 2,560 B: **tight**; the probe drops ringprobe3's per-mode `mf_flg` table and rows 14/15 (not needed again) or the code window grows to the claim's 3,072 B (menu data in the feature build moves with it).
- What the user sees: the ring still moves focus while it turns (it must, this is the only ring signal), then the image snaps back after the ring stops. **That is a transient, not a "ring does not move focus"**: the owner has to accept it or option 1 must work. A half-press during the excursion refocuses anyway (fine). Ring turns during the three blocking calls are lost (no report in mode 0xFF, I).
- Hang / race risks:
  - `move_lens` waits on event flag 0x0A61CDAC with timeout -1 (V). The AF's own builders wait on the same flag (V: 174181804 at 0x6F26AF54, 0x6F269EAD, 0x6F263EC9 ...), so a move issued while AF/release is running can have its ack consumed by the other waiter: **hang** (battery pull) or a wrong AF end state. Mitigation: only when E70 / E74 / E76 (0x6023EC70-76) are all 0, S1 not held, mode A/S, S-AF, live view; one snap per 2 s; skip if anything changes mid-sequence. The check-then-send window stays a few ms (I, unavoidable without the AF's lock).
  - Stack: 128 (dispatcher) + 180 (`move_lens`) + 44 (`0x6F26B95E`) + 24 (`0x6F1D224F`) + ~24 per log call = about 400-450 B on top of the ring path; mov task stack is 2,368 B and its deepest known path is about 760 B (stage 0 README): headroom I, **U** on the camera.
  - The ack never comes if the lens is wedged (same as stock AF); recovery = battery pull.
  - Positioning error: if the lens lands a few pulses off P0, the re-baseline hides it but focus drifts by that much per snap (U, measured by E below).
  - `0x6F26ACC9` needs the AF context 0x602148CC valid (live view with TakeFcs started: the ring gate already requires +5 == 1 and live view).

**Rank 2: (4) read the ring with no ring-on, free to add. Feasibility U, gain limited.**
Static: only one ring-specific bit is known, the class-1 flag A4 bit 0x10000 (raised on a ring turn at least in ring-on, since E72 = 1 was seen). It is a "moved" flag, no sign and no count, so even if the lens raises it with ring mode off it gives no direction (unusable for aperture / shutter stepping alone). Other poll fields (A8 = 0x601E75A8 posts 0x04060051 on change, apparently the lens MF/AF clutch; record +8, +12, +14, +15, +16..+31) are unknown with the ring off: probe1 only showed C6, A8, A4 at photo time. Cost: no lens command, no hang risk. Add it to the snap-back probe as a free phase 0 (10.3).

**Rank 3: (1) hold (command the current position while ring mode is on). Not feasible by design (I), do not build first.**
One action register (10.1): a hold packet is a mode-3 move that **replaces** mode 6, so the lens stops following the ring and, as probe1 showed (S-AF, no ring-on: C6 follows only AF), almost certainly stops reporting it. Repeating the packet only keeps the ring dead; there is no fight to win, the ring signal is gone. The one open case: a hand-built mode-3 packet with `mf_flg` (+22) set might keep ring reporting while the drive target is held (no body AF packet sets +22, so the field was never seen with another mode, U). That needs our own message built like 0x6F26AD08 (including the AF-context fields `exp_delay`, `iaf_flg`, `lens_set`, which we would have to guess) plus our own completion callback: high effort, lens-side behaviour unknown, hang risk on the same flag wait. Test it only if snap-back fails and only as probe P-c.

**Rank 4: (3) lens-level focus lock / drive inhibit. Nothing found.**
All opcodes sent through `0x6F1D224F` / `0x6F1D22BD` (0x6F1CDDD1, 0x6F1CE850, 0x6F1DBB06, 0x6F269E8A, 0x6F26A1C1, 0x6F26A4C9, 0x6F26A75F, 0x6F26AA1D, 0x6F26AC65, 0x6F26AEBC, 0x6F26B44C, 0x6F26B726) are opcode 0x60; no field is a lock. Fields whose lens meaning the body never reveals: `exp_delay`, `lens_set` (4 or 0), `iaf_flg`, `iaf_speed`, `iaf_dist`, `wob_*`, and any `fcs_act_mode` other than 0xFF/1/2/3/4/6/0xFE. Trying them is lens-firmware fuzzing (a lens may hang on an unknown byte); no basis for a guess.

**Recommendation: build rank 1 as probe `ringprobe4`, with rank 2's readout as phase 0.** It is the only route whose every step is already a stock lens state, and it turns the same C6 samples into the ring count the feature needs. State plainly to the owner that this is "ring moves focus, then snaps back", not a static focus; if that is not acceptable the answer is the documented limit (ring = FOCUS, or OFF, in AF), because option 1 is blocked by the single action register.

### 10.3 Smallest camera probe (`e-p1-v27-ringprobe4`, to build; nothing built yet)

Base = ringprobe3 with `mf_flg` back to stock (`get(0x8481)`, ringprobe2's value; ringprobe3's per-mode bytes are not needed), keeping A / S + S-AF ring-on, the 12th-pass send and the A -> S fix. Add:

- **Phase 0 (free, no extra command):** sticky OR of A4 since entry (shown as `A4S`), a change counter for A8, record +8, +12 and the tail cells, kept per run; one test run with ring-on **off**: P mode (stock sends none, ringprobe2 showed GT 0000 there) with the ring turned and AF idle, or a build constant that skips the send in A + S-AF (better: same mode as the feature). Reads: does bit 0x10000 / any cell change with ring turns and NBUSY flat when ring-on is off, and does any cell carry a sign?
- **Snap-back (A, S; S-AF; ok gate as ring_ctl):** baseline `P0`; ring event = CHG up with NBUSY flat; stable for 8 passes -> `D = C6 - P0`, then `257` -> move to P0 -> `256` as in 10.2, at most one per 2 s, only with E70 / E74 / E76 = 0 and no half-press. Hard cap: 20 snaps per entry (a bug cannot loop forever).
- **Screen (2 new rows, replacing ringprobe3's rows 14/15):** `P0 #4 C6 #4 D #4 SB #2` (baseline, current, last turn, snaps done) and `RC #4 R1 #2 R2 #2 T #4` (return of the move, of the 257, of the 256, elapsed timer ticks over the three calls) and `P1 #4 E #4` (C6 8 passes after the sequence, and `P1 - P0` signed). Everything hex.
- **Owner test (A, S-AF, prime lens, textured scene, 12 steps):** (1) half-press AF, release, note sharp picture and the rows; (2) ring a quarter turn, stop: the picture blurs while turning; (3) within about a second it must return to sharp **without AF** and `SB` = 1, `RC` = 0000, `R1` = `R2` = 00, `P1` within 1 of `P0` (E = 0 or +-1), `T` under 0x7A120 if the timer is microseconds; (4) a second ring turn straight after must again raise CHG (the re-arm worked); (5) ten turns in a row: `E` must not accumulate (|P1 - P0| stays <= 1 each time and the picture stays sharp); (6) half-press during the blur: AF runs, no hang, `SB` stops counting while E70 / E74 / E76 are busy; (7) ring turn then immediate half-press and shot; (8) fast turn, slow turn, a turn held 2 s (does a pause end the turn early); (9) A -> S and back, MF (stock ring, no snap), S-AF+MF (stock); (10) menu, playback, back; (11) real shot, power cycle; (12) phase 0 run as above. Photo of the screen at each step.
- **Go:** RC 0, E <= 1, picture sharp again without AF, re-arm works, no hang, T short. **No-go** and what it means: RC != 0 or R1/R2 != 0 -> the call chain is wrong from the mov task (read RC; the AF-context guard returns 1); hang inside the move -> the flag-wait race (battery pull; then try the same sequence from a state with no stock AF activity at all, or give up); E large or growing -> units differ (C6 vs `iaf_target`) or the lens does not hold position: use relative cmd 0x20 with delta = -D instead (same call, `0x6F26B0C1`, the unit is then the lens's own and D is exact); picture does not return but E = 0 -> C6 is not the optical position (then no body-side snap-back exists).
- **Reading afterwards:** phase 0 tells whether the ring can be read with no ring-on at all (no snap-back needed, no focus move); the snap-back rows tell whether option 1 is worth testing next (if the owner sees the ring still reported during the 4 s hold, add P-c).

### 10.4 Not examined (U)

The lens-side firmware (whether the lens acks a mode-3 packet while in mode 6, whether the lens reports the ring in any mode but 6); the exact meaning of `iaf_flg`, `lens_set`, `exp_delay` (AF-context-derived); the timer 0x6F2A4326's unit; the lens poll period (sets how many passes "stable for 8" lasts); function-pointer callers of 0x6F263F06 (direct `call`s only were listed); `0x6F26B20D`'s `ofs_time` formula (`256000 / h`, h = 30 stored at `*(*(ctx+4)+15224)+366` by 0x6F26B24A, so `ofs_time` = 8533: the relative move is time-limited, not speed-limited).

## 11. Cross-body lens protocol (issue #117, static study 2026-12-09)

Question: does any newer Olympus body in this repo use a lens mode / packet / field that reports the focus-by-wire ring **without** driving focus, or a ring-related lens command the E-P1 lacks? Static only; E-P2 (E070 fw 1.3, base 0x6F181420), E-P3 (E085 fw 1.6, base 0x6E601420), E-P5 (E108 fw 1.8, base 0x7E101020), against the E-P1 (E068 fw 1.4, base 0x6F191420). Block 0 from `build/OLY_E_*/b0.bin`, `mn10300-elf-objdump -m am33-2`. No camera, no build, no pin touched; scratch disassemblies deleted. Labels: **V** read in the disassembly or strings (address given), **I** inferred, **U** unknown / needs the camera.

### 11.1 Answer

**No body has a lens mode, packet or field that reports the ring with the ring-on packet and no focus drive.** The ring-on packet (opcode 0x60, `fcs_act_mode` 6) is byte for byte the same in E-P3 and E-P5 as in the E-P1 (V, 11.2). The body-side vocabulary for the packet is documented by the E-P3 / E-P5 debug console text and contains no lock, hold or report-only value (11.3).

**One different ring channel exists, in the E-P5 only (not E-P3, not E-P2): a ring counter in the lens "private status" poll** that needs no mode 6 at all (V code, 11.5). It is a lens-capability-gated feature (a lens flag word), so whether lens 0x110A has it is **U**. It is the only candidate for "ring reports, no focus drive" (I: the E-P5 never sends mode 6 for it). Cost on the E-P1: one new lens ask plus a new poll form and a reply parser (11.6).

The E-P3 adds (over E-P1/E-P2) lens-ID-gated "MF clutch" bits and two ring-on variants (11.4); they do not report the ring without mode 6. The E-P5 adds lens-key / dial / power-zoom (11.5).

### 11.2 The ring-on packet is the same in every body (V)

| Body | Builder (lens task, queued function) | Mode-6 store | Sub-commands accepted | Wrapper (caller side) |
|---|---|---|---|---|
| E-P1 | 0x6F1DB9C6 | `mov 6,d0` 0x6F1DBA33 (sub 1, 3); sub 4 re-send 0x6F1DBABD; 0xFF at 0x6F1DBA6E (sub 2) | 1, 3 -> mode 6; 2 -> 0xFF; 4 -> 6 or 0xFF by gate | 0x6F1DB992 |
| E-P2 | same code, stores at 0x6F1DCB9F, 0x6F1DCC2A | same | compare chain 1, 3, 2, 4 (0x6F1DCB86-0x6F1DCB92); no 5, 6 | same shape |
| E-P3 | 0x6E72E0F9 | `mov 6,d0` 0x6E72E169 | **1, 3, 5 -> mode 6; 2, 6 -> 0xFF; 4 re-send** | 0x6E72E05E |
| E-P5 | 0x7E1F5B56 | `mov 6,d0` 0x7E1F5BC6; 0xFF at 0x7E1F5BEE | 1, 3, 5 -> mode 6; 2, 6 -> 0xFF; 4 re-send (0x7E1F5C1B) | 0x7E1F5AF0 |

In all four the packet is: opcode 0x60 at message +12, `fcs_act_mode` = 6 (or 0xFF), `apert_act_mode` 0xFE, `exp_delay` 0xFFFF, `ap_target` 0, `ap_speed` 0, `lens_set` 0, `mf_flg` (payload byte 22) = the direction byte (E-P5: byte (10,a3) of the command struct, 0x7E1F5BE3). **No other field is written.** Sub 5 / 6 (E-P3, E-P5) build the same two packets; the only difference is the wrapper: subs 1 and 3 set the ring gate (0x7E1E3F74(1), E-P5 RAM 0x605290E2) and store the direction (0x7E1E3F9E), sub 2 clears the gate; **5, 6 and 4 touch neither** (0x7E1F5B09-0x7E1F5B2D) (V). So 5 / 6 are "lens mode on / off, body gate and direction unchanged". The E-P1's gate is set inside the builder (0x6F1DBA57); the E-P5's in the wrapper: same effect at a different time (V).

The new bodies' extra lens packet senders (callers of the enqueue 0x7E1E7F78, E-P1 0x6F1D224F): the same opcode-0x60 AF senders as the E-P1 (modes 0xFE, 0xFF, 0/2, 3, 4, 6) plus a **second opcode 0x61 packet (E-P5 only: 0x7E1EDA4D, 0x7E1FCC2A)**: power zoom, drive request values 1, 2, 8, 9 (strings `ZOOM_UP2`, `ZOOM_DOWN2`, `..._LOW_SPEED2` at 0x7E431477), extra fields at message +39 / +40 / +41 (= 1, 7, direction). Not a ring command (V code, I name).

### 11.3 What the lens packet fields mean (the E-P3 / E-P5 lens debug console documents them; E-P1 / E-P2 have no such text)

Source (V): `lens ctrl` help text, E-P3 0x6E9309DD-0x6E9312xx, E-P5 0x7E42C78B-0x7E42D37D (same content). Value ranges of the packet payload:

| Field | Values (V text) |
|---|---|
| `fcs_act_mode` | 0 reserved; 1 WOBBLING; 2 OFSET (relative move); 3 ABS; 4 SCAN; 5 DST (distance); **6 MF**; 7-0xFD reserved; **0xFE keep action**; **0xFF stop** |
| `apert_act_mode` | 0 reserved; 1 aperture action (care hysteresis); 2 (no care); 3-0xFD reserved (code also uses 0xFE) |
| `lens_set` (0-7) | bit0 low-power actual mode, bit1 low-power mode 2, bit2 movie mode |
| second payload, per mode | mode 1 wobble amplitude / 2 offset time and move / 3, 4 I-AF target / 5 I-AF distance / **6: "MF actual flag" 0x0000-0x0003: bit0 MF spinning direction (1 reverse), bit1 MF actual mode (1 silent), bits 2-7 not supported**; the third field for mode 6 is "dummy (not support)" |

Consequences (I): (1) `mf_flg` has two defined bits only; the owner's 0 / 1 / 2 / 0x80 / 0xFF tests covered both defined bits (2 = silent) and two undefined values, all drove focus: **mode 6 is "the lens does manual focus", not "report"**. (2) There is no lock or hold value anywhere (0xFE "keep action" leaves the current action, including mode 6, running; 0xFF stops it), which agrees with the single action register of 10.1. (3) mode 5 (DST) and 1 (wobble) are defined but no stock sender of the E-P1 uses them (modes stored by every sender: 0xFE, 0xFF, 0, 2, 3, 4, 6); this body-side vocabulary offers no ring-report mode.

The same console documents `lens mfaf [mf_com] [mf_ring]` ("MF command: 0 MF end / not 0 MF start; focus ring setting 0 reverse / not 0 normal"; E-P5 handler 0x7E1ED10E builds the wrapper call with sub 2 for 0, sub 1 otherwise, direction byte = (mf_ring != 0): V 0x7E1ED144-0x7E1ED159). Stock calls the ring "MF start / end", one switch, no report-only form (V).

### 11.4 E-P3 (fw 1.6) over E-P1 / E-P2 (V unless marked)

- **Lens-ID gated flag bits in the status word** (record word at E-P5 0x6052672C, the E-P1's A4 = 0x601E75A4; same record, the poll handler is E-P5 0x7E1E3FD1-0x7E1E44D8, E-P3 0x6E71F3xx-0x6E71F5xx): the E-P1 uses only bits 0x1000 (log), 0x8000 (lens reset), 0x10000 (class 1 ring event). E-P3 and E-P5 additionally use **bit 28 (0x10000000)**, **bit 7 (0x80)** and (E-P5) **bit 29 (0x20000000)**, gated by lens ID >= 0x110A (the compare `cmp 4362,d0` at E-P5 0x7E1E40B1, 0x7E1E436A, 0x7E1E43C6, 0x7E1E4443, 0x7E1E603E, 0x7E2E145F; E-P3 0x6E71F3F5, 0x6E71F472; **absent in E-P1 and E-P2**).
- **Bit 28 = a flag the lens reports regardless of mode 6** (I: it is a status bit; E-P5 stores `bit28 >> 28` at 0x605290FC at start-up, 0x7E1E406C-0x7E1E4075, and the getter 0x7E1E602C returns it only for ID >= 0x110A; its consumer 0x7E2E1431 sits inside an AF-enable predicate, so I read it as "MF clutch pulled back, AF not allowed"; **U** whether it is the clutch).
- **Auto ring on / off from that bit (E-P3 0x6E71F4B1-0x6E71F50E, E-P5 0x7E1E4421-0x7E1E44D5)**: if the stock ring gate (0x605290E2) is 0, lens class != 0, ID >= 0x110A: bit 28 rises (0x605290FC still 0) and status bit 7 clear -> wrapper **sub 5** with the stored direction (call 0x7E1E4490); bit 28 falls and 0x605290FC == 1 and status bit 7 set -> **sub 6** (call 0x7E1E44D1); then 0x605290FC follows bit 28 (0x7E1E44D8-0x7E1E4503). So newer bodies put the lens into mode 6 **only because the lens said "clutch"**; the E-P1 never sees this decision. Status bit 7 (0x80) is read as "lens is in mode 6" (I).
- Event 0x04060054 ("STATE_RANGE_FOCUS", name from the debug event list E-P3 0x6E92E545, handler print 0x7E42983E) is posted when bit 28 is set and C6 changed by more than 1 (E-P5 0x7E1E4279-0x7E1E42AD): a ring-turn-like event, **but only while bit 28 is set** (the lens is then already in the MF state). Events 0x02001516 / 0x02011516 (CAMON / CAMOFF_AF_STOP): for ID >= 0x110A active = bit 28 or bit 29, else status bit 0 (0x7E1E436A-0x7E1E441C).
- **Lens private status poll**: E-P3 sends **0x51** instead of 0x45 as its status poll when the lens answered the private-function ask (E-P3 0x6E71CD9B `mov 81,d0`, E-P5 0x7E1E1E35; E-P1 sends 0x45 / 0x0601 only, 0x6F1CDC45-0x6F1CDC4C). Ask table of the three newer senders (message: +8 u16 5, +10 byte 1, +12 u16 mode, +14 u16 parameter): E-P3 0x6E71C935 mode 0x4F / 0, 0x6E71C9FE **0x50 / 0x0000**, 0x6E71CACF **0x50 / 0x0301**; the E-P1 / E-P2 ask list ends at 0x4D (scan of the lens task: E-P1 modes 0x03, 06, 07, 08, 10, 12, 14, 15, 21, 22, 30, 40, 45, 47, 4B, 4C, 4D, 804, 1F4). E-P3 has no `ring_cnt` and no lens-dial event (V, no `STATE_LENSDIAL` string or event 0x02032201).

### 11.5 E-P5 (fw 1.8) additions

Names: the E-P5 event-name list 0x7E4297D8-0x7E429890 (V strings): STATE_LENS, STATE_FOCALLEN (0x04060051, the A8 zoom byte), STATE_FOCUSRING (0x04060053), **STATE_LENSDIAL**, STATE_LENS_TROUBLE (0x04060060), STATE_RANGE_FOCUS (0x04060054), CAMON / CAMOFF_AF_STOP, **CAMON / CAMOFF_LENSCUSTOM**, STATE_LENS_IS_SW (0x04060061). The E-P3 list stops at CAMOFF_AF_STOP; the E-P1 / E-P2 have none of these strings. Event handler table (hash) 0x7E429CF8-0x7E429E70: 0x02002202 / 0x02012202 -> handler 0x7E1E4A49 (calls 0x7E1CE780(0x2202, 1 or 0): a property write; name CAMON / OFF_LENSCUSTOM), **0x02032201 -> handler 0x7E1E492A (STATE_LENSDIAL)**.

- **Lens-custom button** (L-Fn): status bit 29, only for ID >= 0x110A (0x7E1E40B7-0x7E1E40DA, post 0x02002202 at 0x7E1E40D6; clear event 0x02012202 at 0x7E1E4392 / 0x7E1E43AB). Body UI events `OLY_PRESS_LENS_KEY`, `SEND_KEY_LENS_FN2_*` (0x7EC6543A, 0x7EC69C51; absent in E-P3). A lens button, **not a ring report** (I).
- **Lens dial (ring count)** (the one candidate). Chain, all V:
  1. After attach the body asks the lens for its private functions: message `{+8: 05 00, +10: 01, +12: 50 00, +14: 00 00}` built at 0x7E1E183A (alloc 84 B by 0x7E1F76EA, enqueue 0x7E1E35B7). The reply parser 0x7E1E74DC (called from 0x7E1F26EA) for page 0: `count:u8`, then `count` u32 words stored at 0x605289F0 + 4*i; **`0x605289EC` = count, `0x605289F4` = word 1**. Tests of word 1 (functions 0x7E1E621D, 0x7E1E6239, 0x7E1E6255): **bit 0 = "ring count capable"** (gates the lens-dial code), bit 1 = lens-custom / AF-stop path, bit 3 = a lens-info selector (I for the names, V for the bit tests). Page 1 of the same ask (the console text "get ring cnt data: 0x0001") is parsed to two u16 at 0x60528A30 / 0x60528A32 (0x7E1E7532-0x7E1E755C) which **nothing reads** (only the two stores exist, V); no sender of that page exists in code (constants scan), console only.
  2. Once `0x605289EC != 0` the poll builder 0x7E1E1DC6 uses mode **0x51** (0x7E1E1E35) instead of 0x45 (0x7E1E1E3D): `{05 00, 01, 51 00, +14: 0x0200 | 0x0400 (unless 0x7E1E6521 && 0x7E1E652A) | 0x0800 (if 0x7E1E61E8)}`. (E-P1: `{05 00, 01, 45 00, 01 06}`.)
  3. The 0x51 reply tail (0x7E1E7763-0x7E1E77D0), after the normal status: `count` u32 words -> 0x60528A38 + 4*i (word 1 at 0x60528A3C); if bit 0 of word 1 of the lens function flags and bit 0 of 0x60528A3C: **a u16 ring count** -> 0x60528A78, **added into the running sum 0x605290F8** (0x7E1E77B0-0x7E1E77D0).
  4. In the poll handler: same two conditions -> post **0x02032201 (STATE_LENSDIAL)** (0x7E1E41FE-0x7E1E4219); handler 0x7E1E492A reads the sum, logs it, **clears it** (0x7E1E4AC7). Everything is gated by the lens's own flag bits; **no mode 6 is sent for it**.
  I: this is a lens-side ring counter delivered inside the poll reply, so it needs neither ring-on nor focus drive. **V: in fw 1.8 the sum 0x605290F8 has exactly two readers (the log print 0x7E1E4951 and the clear 0x7E1E4AC7; the add is at 0x7E1E77C3-0x7E1E77CA) and the event 0x02032201 has no other reference** (word scan of block 0), so the E-P5 receives the count and does nothing with it: the feature looks stubbed in 1.8 (a later body or a callback set at run time could use it: **U**). That does not matter for us: the parser shows the field is on the wire when the lens advertises it (I), and the E-P1 would read it itself.
- Status word 0x60528110 flags (E-P5): for lens ID >= 0x120A (4618, 0x7E1E7851) bits 29 / 30 of a function word set flags 1 / 2; bit 31 sets flag 4 (0x7E1E783E-0x7E1E78BE): a further capability set, **U** meaning.
- Other lens-ID thresholds in the E-P5 code: 0x0B0A is remapped to 0x1000 by the getter 0x7E1E6090; 0x102A (0x7E1E19D4: asks via 0x7E1E19F7 if lens-info +560 bit 0x200000), 0x110A (clutch bits), 0x120A, 0x122A (4650, 0x7E1E1BA8: ask mode 0x59 at 0x7E1E1BE2). The 0x4E, 0x53, 0x59 asks and the poll 0x54 (0x7E1E1E23) are new in E-P5 relative to E-P3 and have no known purpose here (**U**).
- TakeFcs (the AF task): E-P5 / E-P3 have `ring_post`, `iafng:Ring:` and `set_ring_action` (0x7E480109-0x7E480513) = "AF ends NG because the ring was turned"; nothing there changes the lens command, the ring still ends AF (V strings, I meaning).

### 11.6 Lens ID 0x110A

No body has a lens-ID table with names: no "ZUIKO" string (ASCII or UTF-16) in block 0, 1 or 2 of E-P1, E-P3, E-P5; the lens name comes from the lens (console print `name =` / `id =`, E-P5 0x7E42DBA5, 0x7E42DB91: LENS_INFO_CHARACTER). What the code gives (V): the ID is a generation code, compared with fixed thresholds 0x0B0A (special, remapped to 0x1000), 0x102A, **0x110A**, 0x120A, 0x122A, and the low bits select the class (`(ID & 0x0A) != 0` = mFTS class 1, predicate E-P5 0x7E1E6071 = E-P1 0x6F1D11F8). **0x110A is exactly the lowest ID of the "clutch / lens button" feature group in the newer bodies** (I: the first lens with that group; so the owner's lens is at the boundary; which model is **U**). Practical use: if the owner's lens has an MF clutch or lens button, the A4 bits 28 / 29 are worth reading (11.7 step 1).

### 11.7 Candidates for the E-P1 and what each costs

1. **Free: read A4 bit 28 / 29 / 7 from ringprobe photos** (A4 is already on the probe's line 4; bit 28 is the first hex digit `1xxxxxxx`, bit 29 `2xxxxxxx`, bit 7 the last-but-one nibble `...8x`): if bit 28 changes with ring-on, the lens signals a clutch-like state. This tells nothing about ring turns (a state, not motion) but explains the "lens drives focus": if bit 28 is set the ring is mechanically coupled (I, **U**).
2. **Probe P-d (a build, phone-sized): the lens-private ring counter** (the only report-only candidate). Build a type-5 ask `{05 00, 01, 50 00, 00 00}` with the E-P1 pieces: alloc 0x6F1DBFF6(72), enqueue **0x6F1CF2F8** (what the poll uses, 0x6F1CDC4F), message fields as 0x6F1CDC2C-0x6F1CDC4C (`+0` context pointer, `+4` callback, `+8` 5, `+10` 1, `+12` mode, `+14` parameter), our own callback to read the reply. Show on the probe screen: reply count byte and the first two words (is lens 0x110A private-capable; bit 0 of word 1). If word 1 bit 0 is set, send the poll as `{05 00, 01, 51 00, 0x0600}` (the E-P5's flags, wire `C1 E2 00 06`; corrected 2026-12-09, section 14: not the E-P1's own 0x0601) instead of 0x45 from the poll function 0x6F1CDC23-0x6F1CDC4F, read the tail words and the u16 ring count while turning the ring in A + S-AF **with no ring-on**. If the ring count moves and focus does not, that is the R1 answer. Size about 200-300 B of code plus a tail parser; the existing E-P1 parser copies the standard reply into 0x601E75A4 (6F1D200D, section 8.1) and would have to accept the longer 0x51 reply (**U**: reply length handling in the E-P1 lens task, the callback table at 0x6F1D1xxx).
3. If the lens has no private functions (count 0, or word 1 bit 0 clear): the cross-body study finds **no remaining report-only mechanism**; the conclusion of 10.2 stands (snap-back as the only body-side ring route, or the documented limit).

### 11.8 Not examined (U)

How the E-P5 UI uses event 0x02032201 beyond its handler; the lens-side meaning of status bits 28 / 29 / 7 and of func-flag words 1 bits 1, 3; asks 0x4E, 0x53, 0x59, poll 0x54; whether lens 0x110A answers the private-function ask; E-P2 beyond the ring builder and the absence of the ID compare (code identical to the E-P1 by pattern search, not diffed instruction by instruction); the E-P3 poll handler beyond the sub 5 call and the ID compares; function-pointer callers of the ring wrapper (direct `call`s only were listed: E-P5 wrapper callers 0x7E1E0917, 0x7E1E430E, 0x7E1E4490, 0x7E1E44D1, 0x7E1ED159, 0x7E2B1C59).

## 12. Long shot 1: unexplored packet fields (issue #117, static study 2026-12-09)

Question: does any other field or value of the opcode-0x60 lens packet make lens 0x110A (M.Zuiko 17mm f/1.8, snap-focus MF clutch) report ring rotation **without** driving focus? Static only, E-P1 fw 1.4 block 0 (base 0x6F191420), cross-read against the E-P5 console text of 11.3. No camera, no build, no pin touched; scratch files deleted. Labels: **V** read in the disassembly (address given), **I** inferred, **U** unknown / needs the camera.

### 12.1 Answer

**No stock-sent value of any 0x60 field is a report-only mode (I, under about 10% that one exists).** Every value stock sends was enumerated (12.3); every one starts an action, or stops / keeps one. Modes 0 and 5 exist in the protocol text (11.3) but no E-P1 sender writes them (V, 12.2). If a report-only state exists it is lens-side: the lens would report the ring in the poll reply whenever its clutch / ring sensor says so, and the body sees it only where it decodes the right bit (12.4). The cheapest next step is **not a new packet**: photograph A4 and a few more cells with the clutch pulled back versus forward, ring idle, AF quiet (12.6).

### 12.2 Packet layout (V)

- Wire: `60 80 fcs apert | 0A 00 | w0..w9`: 4-byte command (`0x60`, `0x80` SetActLv, then `fcs_act_mode`, `apert_act_mode`), u16 length 10, ten payload bytes. Serializer 0x6F1D7EF2-0x6F1D8054 (dispatcher 0x6F1D7D27, hash table 0x6F2F3158).
- Body message: opcode u16 at M+12, payload at M+16; field names from the debug dump near 0x6F269D40 / 0x6F1D51A3: `fcs_act_mode`, `apert_act_mode`, `exp_delay` (u16), `ap_target` (u16), `ap_speed`, `lens_set`, then a mode-dependent block (`wob_*`, `ofs_*`, `iaf_flg`, `iaf_speed`, `iaf_dist`, `iaf_target`, `mf_flg`).
- **Only the mode-dependent fields of the active mode are serialised.** `iaf_*`, `wob_*`, `ofs_*` reach the wire in modes 1-5 only; **in mode 6 the only extra byte is `mf_flg` (w6)** (V). So "mode 6 plus `iaf_speed` = 0 / `iaf_dist` = 0" cannot be expressed: the serializer drops those fields in mode 6. `apert_act_mode` together with mode 6 is expressible (bytes 2-3), but no stock sender does it.
- Ring builder 0x6F1DBA10-0x6F1DBB06 writes: mode 6 (0x6F1DBA33) or 0xFF (0x6F1DBA6E), `apert_act_mode` 0xFE, `exp_delay` 0xFFFF, `ap_target` 0, `ap_speed` 0, `lens_set` 0, `mf_flg` = direction. Same bytes as the E-P3 / E-P5 (11.2).

### 12.3 Values stock sends, by situation (V addresses, I for the situation names)

| Field | Values stock writes | Where / when |
|---|---|---|
| `fcs_act_mode` | 0xFE keep | idle packet 0x6F1CDD86 (sent 0x6F1CDDD1), aperture packets 0x6F1CE7B5 |
| | 0xFF stop | stop_lens 0x6F269C18; ring off (builder sub 2) |
| | 1 wobble | wobble builder about 0x6F26AA85 |
| | 2 relative move (OFSET) | 0x6F26B2xx / 0x6F26B5xx (`ofs_time` 8533, 10.x) |
| | 3 absolute (ABS) | move_lens 0x6F26ACC9 |
| | 4 scan | scan 0x6F26A239 / 0x6F26A52x, scan_caf 0x6F26A7C1 |
| | **6 MF** | ring builder only (subs 1, 3, 4) |
| | 0, 5 | **never written** by any E-P1 sender (V: stores into the message checked) |
| `apert_act_mode` | 0xFE keep, 1, 2 | 0xFE in every AF / ring packet; 1 / 2 only in the aperture packets 0x6F1CE7B5 |
| `exp_delay` | 0xFFFF placeholder, or the AF-context value | default global 0x601E9C22, setter 0x6F1D14B9 |
| `ap_speed` | always 0 | all senders |
| `lens_set` | 0 or 4 (bit 2 "movie mode", 11.3) | `lens_set(on)` 0x6F1CDD1F; global bit-2 flag 0x601E9C24 (setter 0x6F1D14E2, getter 0x6F1D14EB); I: set from the movie handlers 0x6F2110DF / 0x6F21116F (U) |
| `mf_flg` | the direction byte (0 / 1) | ring builder; the console defines bit 0 = reverse, bit 1 = **silent** (11.3) |

Situation map (I): AF scan = mode 4 (wobble 1 in CAF, 3 / 2 to settle), MF with ring on = 6, MF without ring-on = 0xFE idle packets only, movie = idle packet with `lens_set` bit 2, magnify = body-only (no packet change), power off = 0xFF. There is **no stock "silent focus" or "report" value** in these tables; the only mode-6 variant is `mf_flg` bit 1 "silent", which the owner already tested (0 / 1 / 2 / 0x80 / 0xFF, all drove focus, 11.3).

### 12.4 Reply record and the clutch

- Poll body `{5, 1, 0x45, 0x0601}` built at 0x6F1CDC23-0x6F1CDC4F (V). Reply parsers 0x6F1D200D (long) and 0x6F1D0145 (short) fill the record at **0x601E75A0**; the state dump 0x6F1D3009 names `state`, `zm_enc`, `fc_enc`, `obj_dst`, `av_effect`, `dis_zm_enc`, `dis_fc_enc`, `laf_dis_m[]`, `valid_pls_num`, `pulse` (V).
- A4 (0x601E75A4) = `state`; **A8 (rec+4) = `zm_enc`**; C4 / C6 (0x601E75C4 / C6) = focus-position words used by the ring event code 0x6F1CFC38-0x6F1CFD0F. **Correction to section 8: event 0x04060051 is the zoom event (A8), not an MF-clutch event (V).**
- Consumed A4 bits (V): 0x1000 (log), 0x8000 (lens reset, 0x6F1CC3AD), **0x10000 (class 1 ring event 0x04060053; predicate 0x6F1D11F8 gives class 1 for ID 0x110A)**, 0x1 and 0x80 (AF-ready `!(state & 1) && !(state & 0x80)`, 0x6F26BB3D), 0x2 and 0x100 (wait-for-stop loop 0x6F26B95E), status mask 0x6F1D1357. **Correction to section 9: for class 1 the ring event comes from A4 bit 0x10000 alone, so "bit never set" was a statement about the photos, not the code. The owner's E72 = 1 on ring turns shows the bit does rise (I): it is transient and a photo misses it.**
- Newer bodies also use A4 bit 28 (0x10000000, I: clutch / "AF not allowed"), bit 7 (0x80, I: "lens in mode 6") and bit 29 (L-Fn) for ID >= 0x110A (11.4); the E-P1 has no reader for bit 28 (V, by reader search). Other bits not in the consumed list (0x4-0x20, 0x40, 0x200-0x800, 0x2000, 0x4000, 0x20000 up) are unread by the E-P1 (I: reader search, not exhaustive).
- **Does the body read a clutch status? No (V: no clutch-like consumer found).** Whether the lens puts one in the 31-byte reply is **U**. Candidates, ranked (percentages are my judgement, I):

| Rank | Candidate | Plausibility | Why |
|---|---|---|---|
| 1 | A4 bit 0x1 | about 35% | already transitions with UI events 0x02000700 / 0x02010700 (I); E-P1 reads it as AF-busy, the lens may raise it for the clutch too (U) |
| 2 | A4 bit 28 (0x10000000) | about 25% | newer bodies read it for ID >= 0x110A and auto-enter mode 6 from it (11.4); the E-P1 never would |
| 3 | A4 bit 0x40 | about 8% | unconsumed single bit |
| 4 | A4 bit 0x2000 / 0x4000 | about 8% | unconsumed |
| 5 | other unconsumed A4 bits | about 8% | |
| 6 | bytes 4 / 5 or rec+14 / +15 of the reply | about 8% | not decoded by the E-P1 parsers |
| 7 | not in this reply (lens-private ask, 11.5) | the rest | |

### 12.5 Verdict per idea

- **Mode 6 plus `apert_act_mode`**: expressible, no known meaning, lens reaction **U**; the single action register (10.1) argues mode 6 keeps running (I).
- **Mode 6 plus `iaf_speed` / `iaf_dist` = 0 ("speed 0 / distance 0 ring")**: not expressible, the serializer drops those fields in mode 6 (V).
- **Mode 5 (DST) with distance 0, or mode 0**: the console says mode 0 is reserved and mode 5 is "I-AF distance" (11.3); a drive request, so focus would move or the lens would NAK (I). Not a report mode.
- **Movie / silent focus mode**: `lens_set` bit 2 and `mf_flg` bit 1 are the only candidates (V text). The latter was tested; the former is a body-side movie flag (I).
- **`fcs_act_mode` 7-0xFD**: "reserved, not support" (V text); a blind poke at the lens firmware, not recommended (U).

### 12.6 Smallest safe probe: `ringprobe5` (design only, not built)

Principle: send **only values stock already sends** through stock setters; the new part is read-out. No new packet shapes.

1. **Readout cells, no packet change.** Add to the probe screen: A4 live; **A4 sticky-OR** (bits ever set since the screen opened) and **sticky-AND** (bits always set); **rec+5** (A4 byte 1) raw; a **"last changed word + XOR mask"** cell over record words 0x601E75A0-0x601E75BF. The sticky cells catch the transient bit 0x10000 that the ringprobe2/3 photos missed.
2. **Clutch diff protocol (owner, AF quiet, ring-on off):** photograph the cells with (a) clutch forward, (b) clutch pulled back, (c) pulled back and the ring turned slowly for 3 s, (d) clutch forward again. The XOR cell names the clutch bit; the sticky cells show whether any bit follows the ring.
3. **Optional second stage, only if step 2 shows a ring-following bit:** one stock 0xFE idle packet (0x6F1CDD86) with `lens_set` 0 versus 4 (both stock values) via the existing global flag 0x601E9C24, repeat the photo set. Nothing else varies.
4. **No mode-6 variants, no mode 0 / 5 / 7+ packets** (the blind pokes of 12.5).

Go / no-go: **go on steps 1-2** (display only, same risk class as ringprobe3). A bit that tracks the ring with the ring-on packet off is the R1 answer; if it is 0x10000 the E-P1 raises event 0x04060053 already, otherwise a new poll consumer is needed. If no bit moves with the clutch or the ring, the long shot is closed and the conclusion of 10.2 stands.

### 12.7 Not examined (U)

Poll command bytes 2-3 and the difference between Bell's E-P1 poll `C1 80 01 02` and the E-PL1's `... 06` (external-research.md); the UI handling of events 0x02000700 / 0x02010700 (handlers 0x6F3C5851, 0x6F3C58AB, 0x6F3D853F; tables 0x6F4B1940, 0x6F4BC6B0, 0x6F4BC970, not decoded); whether 0x6F2110DF / 0x6F21116F are the movie handlers; all lens-side reply semantics.

## 13. Long shot 2: reading lens firmware (issue #117, partial static study 2026-12-09)

Question: could the body read the lens's firmware (M.Zuiko 17mm f/1.8, ID 0x110A) so it can be disassembled? Static only, partial: the study was stopped on 2026-12-09 before the wire-level work. Labels: **V** read in the disassembly or strings (address given), **I** inferred. E-P5 fw 1.8 (base 0x7E101020) and E-P1 fw 1.4 (base 0x6F191420), block 0.

### 13.1 The E-P5 lens debug console lists a flash read command (V)

- Command list text: "flash : read and write flash([write] is not support now)" (E-P5 lens help, near 0x7E42A2B0 for the name).
- Usage text: "usage:lens flash [command] [address]", "[command] : read (now only)", "[address] : lens flash address" (0x7E42EF78, 0x7E42EF9F, 0x7E42EFBE). Handler string `lens_debug_lens_flash() :` at 0x7E42EF44, referenced from code at 0x7E1ED2E0; the function starts near 0x7E1ED257.
- The handler requires 4 arguments, parses the address (0x7E1C990D), fills a stack message (u16 type 1 at +8, address at +12, receive-buffer pointer 0x6052935C at +20) and sends it with 0x7E13452B. On success it prints 128 bytes as `r_data[%x]`. I: one read returns 128 bytes (`g_firmup_recv_data[128]` string at 0x7E42FDD5 agrees). No unlock step is visible in this handler.
- Not decoded: the wire opcode behind it, and whether it is Bell's `C3 F0` (external-research.md section 2.1). The E-P1 has no help text for it (V: no "lens flash" usage string in E-P1 block 0).

### 13.2 Lens firmware update support exists in both bodies (V)

- Both bodies carry `[firmup]TYPE_LENS` and the `g_lens_firmup_header` print (E-P1 0x6F2F3538, E-P5 0x7E42FB6C) with fields maker_code, fw_kind, id, hw_version, start_adrs, size, minor_version, major_version, extension, kind, flag, reserved[10]; globals `g_lens_firmup_send_num`, `_ng`, `_compare`, `g_firmup_id`, `_hw_version`, `_version`, `_extension`, `_serial_num[12]`, `_recv_data[128]`.
- E-P1 loads lens update files from the card by the name pattern `L???????BIN` in `Execute_FirmwareUpdate_Lens()` (0x6F3E4744, 0x6F3E4750); the strobe equivalent is `F???????BIN` (0x6F3E46EC). E-P5 has `api_firmup_Check_FirmwareUpdate_Lens` and `api_firmup_Execute_FirmwareUpdate_Lens` (0x7E4BD00E, 0x7E4BD03F) and "TOO MANY LENS FIRM FOUND" (0x7E433760).
- Version queries: `lens askdata` modes 0x0002 `FIRMVER` and 0x0013 `FIRMVER_A` (E-P5 help text near 0x7E42BA42, 0x7E42BCD0); `lens confdata` prints `firm_version` (V strings).
- The console `lens firmup` only displays the header data of a prepared update (0x7E42A55A).

### 13.3 Not researched (updated 2026-12-09, second run)

Still not done: wire-level update-mode, erase, write, verify and exit commands and their classification by risk; decode of Bell's `C3 F0`; whether the E-P1 lens task has the same request class; read size and time for a full image and the lens memory map; whether official lens update files are obtainable; any read-only probe outline. No probe is designed here. See 13.4 for the one item that was partly traced.

### 13.4 Second run: partial trace of the console `lens flash read` request, stopped by a safety check (2026-12-09)

The second run was also stopped by an automated safety check, partway through item 1 of the hand-off. It was not worked around. Nothing was built, sent or flashed. Scratch files deleted. Labels: **V** address read in the disassembly, **I** inferred, **U** unknown.

What was traced (E-P5 fw 1.8, V unless marked):
- The console handler (about 0x7E1ED257) sends its message with 0x7E13452B(message, id, class). The id is the u16 variable at 0x7E11F95A (value 0x33), the class is 1. 0x7E13452B is a synchronous request wrapper: it takes a lock, claims a slot, posts a 16-byte wrapper (class, pointer to the original message) to that id, waits for the reply and returns a u16 result (0x7E134547-0x7E134608). I for the names.
- The receiver is the request loop at 0x7E1F457C (it reads the same id variable at 0x7E1F4593). It dispatches on class 1, 2, 3 to 0x7E1F45ED, 0x7E1F4AFC, 0x7E1F524D. Class 1 copies the request into a 28-byte block (0x7E1F4654) and calls the worker 0x7E1F46AD.
- The worker allocates the 84-byte block used for lens messages, and the same enqueue 0x7E1E35B7 that the type-5 asks use (11.7) posts it to the lens task. So the flash read is not a separate transport: it is an ordinary lens-task request with envelope word +8 = 8, +10 = 1 and a sub-operation word at +12.
- The worker switches on the request type at request +8. Type 1 (the console flash read, 0x7E1F475C-0x7E1F47A7) requires a non-null buffer pointer (error code 0x7007 otherwise), sets sub-operation 4 and copies address, argument and buffer pointer into the lens message. The reply callback is installed from a constant at 0x7E1F4780.
- The same worker also handles request type 2 (0x7E1F471F-0x7E1F475A): sub-operation 0, three fields copied. **Its purpose was not decoded. Treat it as potentially modifying the lens until proven otherwise.** The worker's result codes 0x7001-0x7008 are set at 0x7E1F4707, 0x7E1F4728, 0x7E1F4765, 0x7E1F47A9 and 0x7E1F48B5 and are not mapped.

Consequences (I): the envelope type 8 / sub-operation 4 pair is what has to be matched against the serial packet; that mapping to Bell's `C3 F0 00 00` is **U**. No claim is made that the flash read is, or is not, read-only on the lens side. Items 2-6 of the hand-off remain open. Do not build or send anything from this section.

## 14. `ringprobe5`: the E-P5 ring counter asked on the E-P1 (issue #117, built 2026-12-09)

Status: **`ringprobe5` on a camera 2026-12-10: sent nothing; `ringprobe5b`: timeout for the E-P1 mapping. The E-P5 request was not tested (correction §15).** The original experiment and interpretations below are historical.
V = read in the firmware bytes, I = inferred, U = unknown until the camera test.

### 14.1 What it does

- **Never sends ring-on / ring-off** (stock 0x6F23D886 is not linked; `test_no_ring_command_can_be_sent`) and never writes TakeFcs +6. No command from section 13 (lens flash, update) is built or sent.
- **The gate, as the E-P5 decides it** (`capable()` in `src/ring5.c`; E-P5 0x7E1E1735, 0x7E1E1754): lens ID `0x601E9B52` >= 0x110A, lens info bytes `0x601E77C8` == 0 and `0x601E77C9` == 0 (filled by the E-P1's own mode-0x20 reply parser
  0x6F1D028F; the E-P1 predicate 0x6F1D133F tests the same pair as E-P5 0x7E1E62FE, V), and link 1 attached (`0x601E9B32` == 1; this last one is our own addition, both modes go out on link 1; **wrong, see 14.10: `ringprobe5b` tests 0x601E9B30**). A lens that does not say so is sent nothing.
- **The ask, once per power-on**: in live view, TakeFcs in live view, ring not on (+6 == 0), AF and release idle (E70 / E74 / E76), on the 12th settled pass: a type-5 message `{+8: 05 00, +10: 01, +12: 50 00, +14: 00 00}` (wire `C2 E0 00 00`, the
  E-P5's bytes, 0x7E1E183A) from the stock pool 0x6F1DBFF6(72) into the stock lens queue 0x6F1CF2F8, callback `ask_cb`, context 0. The block is ours after the callback (stock never frees a type-5 block whose callback is set, V) and is reused for the polls.
- **The poll, only if the answer says so**: reply received, count >= 1, word 1 bit 0 received set: `{05 00, 01, 51 00, 00 06}` (wire `C1 E2 00 06`, E-P5 0x7E1E1E35) every 24 settled passes (about 2 s). **The first failed poll is the last** (`PE` 01), and a poll that completes
  with no reply counts as failed. The stock 0x45 status poll is untouched and keeps running.
- **Reading the replies**: stock's reply dispatcher (entry 0x6F1D89CE, V) has an arm for each of modes 0x50 and 0x51 that calls a stub and ignores the reply (14.2). Those 24 bytes are replaced by a call to `ask_reply(buffer, L)`: it copies only
  words the lens really sent. The received length is the u16 at L+20 (L = the 40-byte lens request, d3 at the hook; the last received byte is the checksum, 0x6F1DDF2F / 0x6F1DDD6F, V); the reply buffer is 8224 bytes and is not zeroed, so every read is bounded by that length.
  Mode 0x50: byte 0 = count, then `count` u32 words (word 1 needs 6 received bytes, word 2 needs count >= 2 and 10). Mode 0x51: the tail at offset 30 (E-P5 parser 0x7E1E7763-0x7E1E77D0): word 1 needs 35 received bytes, the u16 ring count
  behind `count` words needs 30 + 4 x count + 3, and is taken only if bit 0 of tail word 1 is set. Counts are added into a 16-bit sum.

### 14.2 Why the 24 dispatcher bytes are free (V)

Stock at 0x6F1D8B91: `a0 50 c9 0a 72 cd c1 95 00 00 ca e6 | a0 51 c9 0a 72 cd b9 95 00 00 ca da` = `cmp 0x50,d0; bne +10; mov (a2),d0; call 0x6F1D2157,[],0; bra 0x6F1D8B81` and the same for 0x51 with `call 0x6F1D215B`.
Both targets are `00 de 00 00` = `clr d0; retf [],0`: the E-P1 receives these replies and throws them away. The new bytes `a0 50 c8 06 a0 51 c9 12 8d 72 dd <ask_reply> 00 00 dc <0x6F1D8B81> cb cb` do the same compare chain (other modes still fall to the
default arm 0x6F1D8BA9), pass L and the buffer, and rejoin stock at the same place 0x6F1D8B81 with d0 = 0 as the stubs returned. d2, d3, a2, a3 are preserved (checked in the simulator: `fake5.S` `CHECK`). No other build spec in `builds/` writes these bytes.

### 14.3 Patch table (differences from ringprobe3; everything else is stage 0's ops)

| Address (block 0 offset) | Stock bytes | New | Size |
|---|---|---|---|
| 0x6F334200 (0x1A2DE0) | `ff..` | stage 0's `.text` relinked (calls into the ring code moved) | 829 B |
| 0x6F33D000 (0x1ABBE0) | `ff..` | `.text` + `.rodata` of `src/ring5.c` + the thunks of `src/askcmd.S` | 2,190 B (limit 2,304 = 0x900) |
| 0x6F33D900 (0x1AC4E0), alias 0xAF33D900 | `ff..` | the state: explicit zeros | 48 B |
| 0xAF33D980-0xAF33DAB8 | not loaded | `shadow`, 12 x 26 B | 312 B RAM |
| 0x6F1D8B91 (0x47771) | `a050c90a72cdc195 0000cae6a051c90a 72cdb9950000cada` | `.askhook` (14.2) | 24 B |

198 ops (195 of stage 0 + 3), 25,992 stock bytes changed. Stack (`-fstack-usage`): `line` 72 B, `ring_draw` 44, `ask_reply` 24, `ring_sample` 24, `ask_send` 20, `ask_done` 4; the hook's call uses 28 B of the lens task's stack, less than the dispatcher's own arm for mode 0x4B (second review, V). All but the hook inside the #117 claim 0x6F33D000-0x6F33DBFF.

### 14.4 The screen (12 rows; rows 1-7: mode / focus mode, TakeFcs, ring cells, A4, E70-E76, lens ID `ID`, pass counter)

| Row | Cells | Meaning |
|---|---|---|
| 8 | `LI aa bb LK cccc` | lens info bytes 0 / 1 and link 1: the gate wants `00 00` and `0001` (with `ID` >= 110A on row 7) |
| 9 | `AK ER N LN` | ask state: 00 not sent, 01 sent, 02 answered, 03 failed, 04 completed with no reply; `ER` the stock completion code (64xx / 65xx / 6Cxx; 00FF = no pool block); `N` the reply's count byte; `LN` the length of the last reply |
| 10 | `W1 W2` | ask reply words 1 and 2 (W1 bit 0 = ring-count capable) |
| 11 | `TW RC PL` | poll tail word 1, the last ring count, polls answered |
| 12 | `SM PS PE` | sum of the ring counts (16 bit), the last poll's completion code, polls failed |

### 14.5 Go / no-go for the camera result

| Reading | Verdict |
|---|---|
| `AK 00` after 5 s in live view, S-AF, hands off | the gate is shut: row 8 and `ID` say which condition; **nothing was sent**. If it is `LI` or `ID`: the E-P5 would not ask this lens either, no report-only route (11.7 item 3). If it is `LK`: the link, not the lens; tell me |
| `AK 03`, or `AK 04` | the lens (or the E-P1 link code) does not take mode 0x50 outside its start-up: note `ER`; no route this way |
| `AK 02`, `W1` bit 0 clear (or `N 00`) | the lens answers but has no ring counter: no route |
| `AK 02`, `W1` bit 0 set, `PE 01` | the lens refuses mode 0x51 from this body: note `PS` |
| `PL` rising, `RC` / `SM` change when the ring turns, **focus does not move** | **found: a report-only ring.** GO for stage A on the counter |
| `PL` rising, `RC` / `SM` stay 0 while the ring turns | the counter is not fed without ring-on (U: whether ring-on would feed it): tell me, next probe decides |
| after any refusal: `A4` gets `8xxx` in its low word, AF or MF stops working | the lens raised its trouble bit: power off and on; note it |

### 14.6 What a refused message costs (V unless marked)

A transport error on link 1 makes stock resend the same request, up to 60 times (counter 0x601E9D58), then complete it with an error code; this path posts no lens-trouble event. The lens link is busy with it meanwhile (how long one try takes is **U**:
the tick unit was not found), so AF may answer late once after the ask. The probe sends nothing again after an error (ask: never; poll: never after the first failure), so this can happen at most twice per power-on.

### 14.7 Tests (`test_build_ring5.py`, `test/scenarios.py` `build(v5=True)`, `mutate_ring.py ring5`)

- **Simulator** (`VARIANT=5 test/run.sh`): the real `ring5.c`, `s0mf.c`, `askcmd.S` (the hook at its real address, the dispatcher's neighbours faked by `test/fake5.S`, which logs every pool request and queued message and checks d2 / d3 / a2 / a3).
  Scenarios (`ring5_part`): nothing before the 12th settled pass; each guard and each mode change restarts the dwell; **the gate, one condition false at a time** (ID 0x1109, info byte 0 not 0, info byte 1 not 0, link 0, link 2): no pool request, no message;
  the ask once with its exact bytes; replies for modes 0x4D / 0x4F / 0x52 / 0x45 / 0 go the stock way and copy nothing; the ask reply at 0, 1, 2, 5, 6, 9, 10 received bytes and with count 0 / 1 / 2; the poll on the 24th pass with its exact bytes and the same block;
  the poll reply at 0, 34, 35, 40, 41 bytes; a count of 0xFFFF and the sum wrapping; tail bit 0 clear; a poll waiting for the gate and for the dwell; a failed poll (0x6C05, with junk above bit 15) and a poll completed with no reply are each the last; word 1 without bit 0, and word 1 bit 0
  present in the buffer but not received: no poll; ask completed with no reply (`AK 04`); ask failed (`ER 6402`); no pool block (`ER 00FF`); no retry in any of them; no lens command and TakeFcs +6 untouched at the end. 866 ops, 44 screens of 12 rows.
- `test_build_ring5.py` (13 tests): spec regenerated byte for byte and pinned; `make.py` rebuilds the pin; ops against ringprobe3's; sections and places; the hook's stock and new bytes, its targets and that no other build writes there; no ring command linkable; `check_places` refuses a hook op that is moved or resized, another op of the build or another build writing one of the 24 bytes; `merge_ops` takes the hook section only when told;
  new bytes 0xFF in stock and v25; variant table and CLI; the simulator ran the shipped bytes (but the two call displacements to the stock pool / queue, checked separately); a broken script is reported by op.

### 14.8 Independent review (Opus, 2026-12-09) and results

- **First review** (of the parked draft `3c4b24c5...`): FIX FIRST. Confirmed the message layout and ownership, the wire bytes against the E-P5, the hook's decode, targets and registers, and that enqueueing from another task is stock practice. Demanded:
  the capability gate; every reply read bounded by the received length (the hook now passes L, `mov d3,d1`); no poll after a failed one; "answered" told from "completed with no reply" (`got`, `AK 04`); 16-bit `ER` / `PS`. All five are in this build.
- **Second review** (of the build with those changes, `08fbbaa4...`): FIX FIRST, one defect: the gate tested info byte 1 the wrong way round (`!= 0`; the first review had stated the predicate that way). Stock 0x6F1D133F reads
  `movbu (a0); cmp 0; bne ->0; movbu (1,a0),d1; mov 1,d0; cmp 0,d1; beq ->ret; clr d0`: 1 only for **[0] == 0 and [1] == 0**; E-P5 0x7E1E62FE is the same code and the 0x50 ask at 0x7E1E1759 is sent only when it returns 1 (both re-read here, V). Fixed in `capable()`,
  the scenario and the texts; the shipped gate is now `movbu (0x601E77C9),d0; cmp 0,d0; bne skip` at 0x6F33D4F9 (disassembled from the built file, V). Everything else was confirmed from the shipped bytes: bounds exact (w1 use > 4, w2 use > 8, tw use > 33,
  count 4n + 31 < use; length 0 reads nothing; largest offset 1051 of 8224), d3 = L at the hook (`mov a0,d3` at 0x6F1D89D3 the only write), L+20 the declared length, stop after a failed poll, `got`, hook bytes and targets, nothing else jumps into the 24 bytes,
  `ask_reply` keeps d2 / d3 / a2 / a3 and returns 0, 28 B of stack, message fields as stock 0x6F1CDC23-0x6F1CDC4C, stock never dereferences ctx, the block is not freed by stock, state 47 of 48 B, no call or pointer to 0x6F23D886, only (0x50, 0) and (0x51, 0x0600) are ever sent.
  Its open point, the E-P5's 0x4F ask: read here, it is an extra ask before 0x50 for some lenses, not a replacement (14.9).
- **Simulator script** (`scenarios.build(v5=True)`): passes, 866 ops, 44 screens of 12 rows. pytest (`test_build_ring.py`, `2`, `3`, `5`): **77 passed** (about 250 s on a loaded machine; 13 in `test_build_ring5.py`). `python3 -I tools/make.py builds/e-p1-v27-ringprobe5.json` prints the pinned sha256.
- **Mutation, `src/ring5.c`** (`python3 -I mutate_ring.py <scratch> 2 ring5`, two niced workers): **347 mutants, 2 invalid, 345 valid, 342 killed = 99.1 %**. 3 survivors: `shadow[ROWS * COLS]` to `ROWS + COLS` (killed by pytest, not the simulator:
  `test_sections_and_the_places_they_take` asserts 312 B) and the shadow fill `0xFF` to `0xFE` / `0x100` (equivalent: any value that is not a character of the text). The first run (before the fixes below) was 95.8 %, 15 survivors: nine in a signed-number
  branch of `fmt` that this probe never uses (deleted), and four missing checks, now in the script: a completion code with bit 0 set and junk above bit 15, the context word of a pool block that is not zeroed, the dwell counter stopping at 12.
- **Mutation, Python** (`mutmut run --max-children 2 "build_ring.x_merge_ops*" "build_ring.x_check_places*" "build_ring.x_main*"`, niced: the three functions this build changed; `test_build_ring5.py` is now in the `pyproject.toml` selection):
  **322 mutants, 319 killed = 99.1 %** (`merge_ops` 117 / 117, `check_places` 92 / 92, `main` 110 / 113). 3 survivors, all in `main`, all equivalent on this machine: a path written in upper case (`"BUILDS/E-P1-V25.JSON"`, `"FIRMWARE"`, `"BUILDS"`) opens the
  same file on macOS's case-insensitive file system (on a case-sensitive one the build fails at once).
- **CRAP** (threshold 30): C (lizard CCN): `ask_ctl` 13, `ask_reply` 10, `cell` 7, `fmt` 5, `ask_done` 6, `ring_sample` 5, `capable` 4, `ask_send` 4, `line` 3, `ring_draw` 3, `le32` 1. No coverage tool for the simulator, so coverage is the mutation proxy
  (every statement deletion and branch mutant killed but the three above): CRAP = CCN, highest 13.
  Python (radon + coverage.py branch, `test_build_ring5.py` alone): `build_ring.py` 97 % (the two `__main__` lines, run in a subprocess by the CLI test, and one unpinned-spec branch of `spec_text`); the changed functions are fully covered, so CRAP = complexity: `check_places` 18 (was 11: the hook checks), `merge_ops` 14, `main` 5.

### 14.9 Not known until the camera test (U)

The lens-info bytes and link words for the owner's lens (row 8); whether the lens needs the E-P5's earlier 0x4F ask first (the E-P5 sends 0x4F before 0x50 to a lens whose record word +560 has bit 0x400000, 0x7E1E173B-0x7E1E17C6; the E-P1 has no such word and the probe does not send 0x4F); whether it answers mode 0x50 outside the body's start-up sequence; whether the 0x51 count moves with the ring while the focus does not; how long the retry window is;
whether the lens raises its trouble bit (A4 0x8000) after a rejected command; whether a 0x51 reply clears status bits the 0x45 poll would have reported (watch `A4` and that AF / MF still work after the test).

### 14.10 Camera result of `ringprobe5` and the corrected build `ringprobe5b` (2026-12-10)

**`ringprobe5` on the camera: nothing was sent.** Five photos (steps 2, 3, 4, 5, 7 of the plan): `ID 110A`, `LI 00 00`, `LK 0000`, `AK 00`, every reply cell 0, `PASS` 0AD0 .. 0F8E in S-AF. The lens passes the E-P5's
conditions; the gate stayed shut on the third one, 0x601E9B32 == 1, which was ours ("link 1 attached", 14.1) and wrong. `C6` / `LC` read `035D` through steps 2-4 (ring turned both ways in S-AF: unchanged),
`0409` after the half-press of step 5 and `077C` in MF: that word follows the focus position. MF photo: `FC 0001`, `T6 01`, `A4 0000E0C0` (the stock ring-on in MF). No freeze.

**The two lens link flags (V, stock bytes; Opus check of 2026-12-10):**
- 0x601E9B30 and 0x601E9B32 are u16 flags of two lens links; 0x6F1CF652(index) reads one, 0x6F1CF65F returns 1 / 2 / 3 for flag 0 only / flag 1 only / both. The type-0 callbacks 0x6F1CF4A3 and 0x6F1CFAC1 set them from request +14 = 1 / 2 / 3
  and clear both on failure. Each link has its own block (0x6F1CF5C9: link 0 at 0x601E75A0, link 1 at 0x601E94DC, 0x1F3C apart) and its own lens ID word (0x601E9B52, 0x601E9B54). The lens ID and the info bytes the gate reads are link 0's.
  What link 1 physically is: U.
- A type-5 message goes through the queue handler's tail 0x6F1CF390-0x6F1CF3E2 (message +8 -> request +10 type, message +10 -> request +12, callback 0x6F1CF3EA) into the submit routine 0x6F1D6D2D. With flag 0 set (0x6F1D6F0C) a request with +12 != 0 goes
  on to 0x6F1D6FD0 whatever flag 1 is; with +12 == 0 it completes with status 0 unsent. With both flags clear every non-0 type completes with status 0 unsent. Request +12 is a "send anyway" byte, not a link index.
- From 0x6F1D6FD0 a type-5 request, when the link is idle, becomes the active request and is dispatched through the table 0x6F2F3030[5] -> 0x6F1D8742, which reads only request +16 (mode, parameter): 0x50 -> frame `C2 E0`, 0x51 -> `C1 E2`, a 0x2020-byte reply buffer, the one serial
  transmitter 0x6F1DD1A7. It can complete unsent with 0x6505 (0x601E9D4E / 0x601E9D50 set), 0x6504 (16 requests queued) or 0x6502 (mode out of range); the probe does not retry, the readout shows the status (`ER`).
- Stock itself sends a type-5 message with +10 = 1 in this state: the mode-0x45 poll 0x6F1CDBF3 / 0x6F1CDC23, from the callback 0x6F1CDB6E of a type-3 mode-0xF0 request when the status is 0 **and flag 0 != 0**; flag 1 is not looked at. What starts the 0xF0 sequence: U.

**`ringprobe5b`** (`builds/e-p1-v27-ringprobe5b.json`, pinned `a9ca13343033a61ad09d6d357a74c461419cf8c24d6d955e83a0d3b2fac2421b`, 198 ops; `build_ring.py ... ringprobe5` now writes it, `ringprobe5` stays in `builds/` as the superseded spec): two changes in `src/ring5.c`.
`capable()` wants `RH(0x601E9B30) == 1` instead of `RH(0x601E9B32) == 1`, and row 8 is `LI #2 #2 LK #2 #2` (flag 0, flag 1; expected on the owner's camera `LK 01 00`). Against `ringprobe5`: 3 of 198 ops differ (`.text`, `.ring` 2190 -> 2201 B, `.askhook`: call displacements);
in the built gate at 0x6F33D506 `movhu (0x601E9B30),d0; cmp 1,d0; bne` (V).

- Tests: 77 passed (the four `test_build_ring*.py`; the scenarios gained "flag 0 down with flag 1 up: no ask" and a screen with `LK 00 01`). `check_places` lets a probe of the family share the hook's 24 bytes (the superseded spec is in `builds/`).
- C mutation, `mutate_ring.py <scratch> 2 ring5`: 349 mutants, 2 invalid, 347 valid, **344 killed (99.1 %)**; the 3 survivors are the ones of 14.8 (`shadow[ROWS * COLS]` -> `+`, killed by the pytest section-size check and not by the simulator; fill 0xFF -> 0xFE / 0x100, equivalent).
  `build_ring.py` was not mutation-tested for this change (one-off builder, the owner's rule of 2026-12-10).
- Opus check before the flash: **OK to flash**, no defect in the code; it corrected one address in my reasoning (the type-5 handler is the tail 0x6F1CF390, not 0x6F1CF46C, which is the type-0 handler) and found the per-link blocks above.
- U until the camera: everything of 14.9; whether flag 0 reads 1 on the owner's camera (I, strong: with both flags clear no lens request is sent at all).

**Correction 2026-12-20 to §14.9:** E-P1 has a counterpart of the E-P5 word:
0x40 reply → 0x6F1D14F4 → 0x601E77C4 (32 bits); 0x20 writes only 16 bits
zero-extended. The 5b timeout below applies to the standalone live-view request.
See [ringprobe6](../../docs/releases/e-p1-v2.7-ringprobe6-test.md) for the passive
startup and per-poll check, and the [spec](../../docs/specs/issue-117-lens-ring-aperture.md)
for dispatcher sites and rebuild commands.

### 14.11 Camera result of `ringprobe5b` (2026-12-10): the lens does not answer mode 0x50

Three photos, A mode S-AF (`PASS` 0CB0, 0DA8, 0EFE), identical: `ID 110A`, `LI 00 00`, **`LK 01 00`** (flag 0 up, flag 1 down, as inferred in 14.10), **`AK 03 ER 6C04 N 00 LN 0000`**, every reply cell 0, `PL 00`, `PE 00`;
`A4 0000E040` and `C6 035D` unchanged. The photos are steps 2, 3, 4 (owner): the ring turned both ways in S-AF changes nothing. Owner: in MF the ring focuses as before. Steps 5, 6, 8 were not reported.

- The ask went out once and was completed with status 0x6C04, no reply bytes copied (`LN 0000`, `N 00`), no poll (`PL 00`: `AK` is not 2).
- What 0x6C04 is (V, stock bytes): the transmitter 0x6F1DD1A7 dispatches on the frame's first byte (0x60..0xF0, table 0x6F2F39A8); the handler at 0x6F1DD67F stores **0x6C04 as the link state** (0x601F31D8), starts the transfer and arms a
  50-tick timer (0x6F29E528, handler 0x6F1DE720). When that timer fires, 0x6F1DE749 completes the request through 0x6F1DD24A **with the state word as the status**. 0x6C05 / 0x6C06 / 0x6C07 are the later states (0x6F1DD6E9 ...), 0x6C18 a
  checksum mismatch (0x6F1DDD79), 0x6C19 a first byte outside 0x60..0xF0 (0x6F1DD6BA). So `ER 6C04` = the request timed out in the first state after the command was sent: **no response from the lens to `C2 E0`** (I: the lens stayed silent; after the stock retries of 14.6).
- No lens trouble bit afterwards (`A4` unchanged), so a refused ask costs nothing visible (answers 14.9's last two questions for this lens: no trouble bit; U still whether AF was late once).
- **Go / no-go (14.5): no route this way.** Lens 0x110A, on this body and outside the E-P5's start-up sequence, does not take the private-status ask, so there is no ring counter to poll. Not tried, and U: the E-P5's earlier 0x4F ask
  (sent first only to lenses with a record bit the E-P1 does not have), and whether the lens would answer after the E-P5's own start-up handshake. By 11.7 item 3 the cross-body study has **no remaining report-only mechanism**: the conclusion
  of 10.2 stands (snap-back, `ringprobe4`, as the only body-side ring route; or the documented limit).

**The lens (owner, 2026-12-10): M.Zuiko 17mm f/1.8**, ID 0x110A. It has the pull-back manual focus clutch, which fits 11.6 (0x110A = the lowest ID of the clutch / lens-button group). All camera results of sections 4-14 are with this lens.

## 15. Startup and packet identity (2026-12-20)

Static comparison, E068 1.4, E085 1.6, E108 1.8 and the pinned `ringprobe5b` BIN.
Supersedes the cross-body equivalence assumed in §§11.7 and 14. No bus trace.

### Same internal mode, different request

The type-5 builder reads the unsigned mode, multiplies by four and jumps through
the following block-0 table. The request object's halfword at +8 is a selector;
bytes +14/+15 are the command pair, +16/+17 the little-endian parameter.
These are **constructed request bytes**, not a claim about every byte on the bus.

| Body | Table | Mode 0x50 arm → pair | Mode 0x51 arm → pair | Selector |
|---|---|---|---|---|
| E-P1 | 0x6F2F3258 | 0x6F1D8985 → C2 E0 | 0x6F1D8993 → C1 E2 | explicitly set to 1 |
| E-P3 | 0x6E932FEC | 0x6E72A99D → C1 02 | 0x6E72A9A6 → C1 00 | command pairs independently checked |
| E-P5 | 0x7E42F84C | 0x7E1F239A → C1 02 | 0x7E1F23A3 → C1 00 | remains 0 |

Evidence: table dispatch at 0x6F1D879D, 0x6E72A7CE, 0x7E1F21A1. E-P5 clears
+8/+10 at 0x7E1F2120, writes the second byte at 0x7E1F232E and submits at
0x7E1F2408. The normal path through 0x7E1F894A and 0x7E1F8B44 copies selector
and command/parameter bytes to the lower descriptor at 0x7E1F8BCB–0x7E1F8BF7.
`C1 00` gets additional poll handling at 0x7E1F8C39–0x7E1F8C6F.
E-P5 **0x60/0x61**, not 0x50/0x51, use the old E-P1 pairs and selector 1
(0x7E1F23CE/23DD). Its reply dispatcher sends 0x60/61 to different handlers
(0x7E1F2703/2713); 0x50 reaches 0x7E1E74DC from 0x7E1F26EA, 0x51 reaches
0x7E1E7609 with selector argument 2 from 0x7E1F266B–2695.

Verification: decoded each stock container and compared block 0 to the disassembled
file, read the two little-endian table entries at table + 0x140 and +0x144, then
compared the complete 83-entry table and [0x6F1D8742, 0x6F1D89CE) between E068
stock and the SHA-checked pinned `ringprobe5b`: identical. Thus `ER 6C04` says
only that the old request timed out. `PL 00` means the second mapping was never
exercised. Link flag 0 permitting submission is not the same as selector 0 in
the resulting descriptor. The physical reason for the timeout remains unknown.

On E-P1 the selector is operational: 0x6F1DD4DB passes +8 to 0x6F1DEA35,
which uses it to look up serial timing at 0x6F1DEA6C. 0x6F1DD502 records it
at 0x601F31F0. The four command bytes are copied directly into 0x601F31E2–E5
at 0x6F1DD54D–569. The dispatch at 0x6F1DD610 uses key `first byte - 0x5F`
in the 32-entry key/target table 0x6F2F39A8. Both C1 and C2 reach 0x6F1DD641
then 0x6F1DD67F. Thus initial state 0x6C04 does not identify the command
or demonstrate a response from the primary lens.

### Why CAP N can stay zero

* **Fallback, not evidence of negotiation:** 0x6F1CC9D8 calls 0x6F1D058D to
  copy 17 words and eight halfwords from 0x60189F54/98. Its caller sites include
  error branches and the missing-link path at 0x6F1CC95B/979. The adjacent
  0x6F1D0276 restores 136 status words from 0x60189D34. The getter 0x6F1CF628
  selects these three fallback areas. The inferred RAM-to-ROM offset +0x0F1B8920
  gives a zero first word at 0x6F342874, unlike the photographed `00034100`.
* **Saved lens record:** 0x6F1D1040 requests 7,996 bytes into 0x601E75A0
  via service 6 (0x6F293250, table 0x6F328F84, arm 0x6F2932D4, region
  0x43D20000). This includes +548 = 0x601E77C4. Success sets 0x601E9B5E.
  There is a matching conditional save at 0x6F1D10D1–10DD.
* After mode 3, link 0 up, 0x6F1CD584 checks that flag via 0x6F1D123C,
  then 0x6F1D0F78 compares a 22-byte identity (2+6+12+2). Match sets
  0x601E7552 to 1 and goes to 0x6F1CDA44; miss clears it and calls
  0x6F1CD61D for mode 0x40. **Inference:** a match explains populated RAM
  and no fresh reply. Ringprobe6 measured neither flag, so not proven on camera.
* E-P5 has the parallel decision at 0x7E1E127A–12AD: a hit sets 0x605266CE
  and goes to 0x7E1E19C5, bypassing the fresh inquiry. A miss calls 0x7E1DFBD2
  (clears private count via 0x7E1E6213) before 0x7E1E1319.

### Fresh inquiry and next decision

Following successful callbacks for ID 0x110A, both bodies build 0x40 → 0x07 →
0x47 → 0x4C and conditionally 0x4D (two info bytes zero, flag 0x10 clear).
Mode stores: E-P1 0x6F1CD640/6F8/7B0/8BF/9AF; E-P5 0x7E1E133C/13F4/14AC/15AE/1691.
E-P1 joins 0x6F1CDA44. E-P5 continues via 0x7E1E1601 or 0x7E1E16BA to
0x7E1E1726. ID ≥ 0x110A and bit 22 set add 0x4F; the two zero info bytes
gate 0x50. The photographed RAM value has bit 22 clear. That bit is **not**
the counter capability; that requires a nonzero reply count and word 1 bit 0
(0x7E1E621D). Even those do not identify which physical control moves the counter.

Best experiment: observe a **fresh** E-P5 attachment with this 17mm, recording
cache branch, actual ask completion, count, word 1, and signed samples before
the sum is cleared. Compare rest, opposite turns and AF with focus stationary
during the turns. If only E-P1 is available, use a different electronic lens
between normal power-off lens swaps and repeat ringprobe6 on the 17mm. A nonzero
CAP N would validate a fresh 0x40, not test private status. Do not clear saved
records. Before an E-P1 active experiment, review primary-link framing and reply
length handling against the newer body; do not reuse 5b or globally change its table.

## 16. Private status and E-P1 transport (2026-12-20)

**Verdict:** the E-P1 stock driver has a path for the four bytes `C1 02 00 00`
on selector 0. Its type-5 **builder** needs a probe-specific exception. Test
capability alone first. The E-P5 1.8 and E-PM2 1.6 both process a signed lens
dial value independently of the body's ring-on gate. Neither body image says
whether the 17mm or 45mm supplies it, or what physically turns it. Static
block-0 evidence only; no E-P5 1.7 addresses or new camera observations.

### 16.1 What the newer bodies actually request

* The E-P5 asks for page zero at 0x7E1E183A. It receives `N:u8` followed by
  `N` little-endian u32 function words (0x7E1E74DC–752B). `N != 0` chooses
  private status; **word 1 bit 0** additionally enables the dial
  (0x7E1E6203/621D). Bit 3 selects `0x0301` at 0x7E1E188C/190B, labelled
  “get is macro data”, not `0x0001` “get ring cnt data” (strings from
  0x7E42C548). The latter's two u16 fields are not the live counter.
* Mode 0x4F is **EZ** data (`C1 D0`, 0x7E1F2390; console near 0x7E42C2DD).
  Bit 22 of the ordinary capability word selects this extra inquiry (§15).
  Its parser 0x7E1E74AC copies the byte count specified at 0x60526982 and sets
  0x605289E7 via 0x7E1E61F1. Fresh initialization clears it at 0x7E1DFBF1.
* The 0x54 alternative (`81 E3`, 0x7E1F236A) is **Panasonic** private
  status. It requires info bytes `(2 or 3, 0)` and 0x60528110 bit 0
  (0x7E1E6316/60D1; see also 0x7E1E783E). For `(0,0)` the relevant choice
  is 0x51 (`C1 00`) if N is nonzero, otherwise 0x45 (`C1 80`). The console
  prints separate Panasonic and Olympus states near 0x7E42E88B.
* This is recurring traffic. Besides 0x7E1E1DC6, the timer path at
  0x7E1F79B9–7A40 fills mode/parameter at 0x60532804/06. Timer 0x7E1F7AAA
  defers to 0x7E1F7AC5; success callback 0x7E1F7B07 processes status via
  0x7E1E411D and rearms while 0x6053280C is 1. Another path at 0x7E1F7F56
  starts with two samples. The readers at 0x7E1EC7A5/84F/89D are diagnostics.

### 16.2 Where the signed value is

The builders start at `0x0200` (two-sample path: `0x0202`), add `0x0400`
unless both 0x605291F8 and ordinary capability mask `0x20000` are set,
and add `0x0800` if the EZ flag is set (0x7E1E1E49–7F, 0x7E1F79F3–7A3A,
0x7E1F7FAB–7FF2). 0x605291F8 starts clear (0x7E1DFBC0); 0x7E37ABA7/ABB9/ABD0
change it via 0x7E1E1F54 and 0x7E1E6518. The photographed E-P1 `00034100`
includes `0x20000` but not bit 22. It does not determine the E-P5 runtime flag.

0x7E1F266B–2695 passes the parameter's low byte L, high byte H and format
2 (Olympus) or 6 (Panasonic). For format 2, the first status word starts at
zero-based payload offset **T**:

| Bytes consumed in order | E-P5 parser |
|---|---|
| 12 fixed | 0x7E1E7641–769C |
| 16 if `H & 2` | 0x7E1E76A2–76C8 |
| `2 × max(L,1)` even for skipped `0x8000` samples | 0x7E1E76CA–770D |
| 4 if `H & 8` | 0x7E1E7710–7745 |

Thus T is 30 for `0200`, `0600` or `0601`, 32 for `0602`, 34 for `0E00`,
36 for `0E02`. `ring5.c`'s 30 was correct **for its proposed `0600`**;
the poll was never sent. `0x0400` alone does not change the parser offset.
Format 6 branches away at 0x7E1E7746. Format 2 has **no new count byte**:
0x7E1E7763 reads N words, then only with both function and status word 1
bit 0 set reads the u16 at `T + 4N`. For `0600`, N=1, this is bytes 34–35,
requiring at least 37 bytes including the E-P1 checksum.

0x7E1EC8B5–BF **sign-extends the individual sample** for `ring_cnt`.
0x7E1E77B7–CA adds it to a 16-bit sum. The event test 0x7E1E41FE–4219 is
before the ring gate at 0x7E1E421E and does not test for nonzero motion.
0x7E1E4951–4965 logs the signed sum if enabled and clears it even when
logging is off. Count events alone cannot show motion; record present/absent,
positive, negative and zero samples separately. Opposite turns can cancel.

Cross-check: E-PM2 (E101, base 0x7E421020) table 0x7E741568 maps 0x50/51
to 0x7E52E68D/696 (`C1 02`/`C1 00`). 0x7E522529 tests 0x604F8848 bit 0;
0x7E523A6F–3ADC tests 0x604F8890 bit 0, stores 0x604F88CC and accumulates
at 0x604F8F4C. 0x7E5205B4–5CF posts the same `0x02032201` event. E-P3
also asks page zero (0x6E71C9DB) but 0x6E721FC3–2017 stops after the status
words. A working private poll does not by itself establish dial support.

### 16.3 Can E-P1 carry the inquiry?

* **Closest stock comparison:** both E-P1 and E-P5 conditionally ask
  `C1 01 00 00` on selector 0 (mode 0x4D, 0x6F1CD9AF/0x6F1D896E and
  0x7E1E1691/0x7E1F237E). The E-P1 also polls `C1 80 01 06` via the static
  work item at 0x601F3024 (0x6F1DC20C–C2F6). Neither E-P1 C1 dispatch table
  distinguishes these second bytes from `02`.
* **Handshake:** selector 0 drives line 18, selector 1 line 53
  (0x6F1DE9DB/9F2); line 49 registers the transition callback (0x6F1DEA08).
  0x6F1DD67F sets `6C04` and arms a 50-unit timeout. 0x6F1DD6D3 sends
  bytes 0–2 in order through 0x6F1DEAAB (register 0x98800018); it sets
  `6C05` **before** writing byte 3. Hence 5b's `6C04` does not even prove
  that a complete command went out. It cannot be called a lens refusal.
  Later timeouts include 13/10/40 timer arguments; wall time unknown.
* **Reply:** 0x6F1DD520–53C computes the command byte sum modulo 256
  (`C3` for this inquiry). 0x6F1DD977 checks the returned byte against it
  (`6C17` mismatch). The second dispatch table 0x6F2F3B24 routes C0–C3 via
  0x6F1DD82D/8B1 to 0x6F1DDEB7/DF2F: **two little-endian length bytes**,
  not the one-byte reader 0x6F1DDC32. Length at request +20 includes the
  trailing checksum; zero gives `6C12`. 0x6F1DDC84 selects 0x6F1DDD92
  for payload and 0x6F1DDD0D for the last byte. Stores stop at 8,224 bytes;
  the advertised length need not. Final byte must equal the payload byte
  sum modulo 256 (`6C18`). 0x6F1DD34A–360 forwards the recorded error.
* **Difference from E-P5:** 0x7E1F6905–6927 packs the same four bytes into
  0x9A400044 (inquiry `0x000002C1`); E-P3 also uses that peripheral
  (0x6E72EE4E). E-P5 lower descriptor +18 gets a timing value for `C1 80`,
  `C1 00` and `81 E3`, **zero for `C1 02`** (0x7E1F8C39–6F, 0x7E1F69ED,
  0x7E1F6CFB–6D10). The E-P5 also asks for high-speed data (mode 9,
  0x7E1E110D); if the returned pair fails the fast-path test at 0x7E1E5077,
  it can continue via ASKDATA mode 6, parameter 1 (0x7E1E11A6), as E-P1
  does at 0x6F1CD4B1. This is speed selection, distinct from focus mode 6.
  Fast operation is not a software prerequisite for the inquiry. Electrical
  compatibility and acceptance after startup remain unmeasured.

### 16.4 Minimum discriminating experiment (inference, not built)

Use the existing E-P1 queue for **one tagged page-zero inquiry** with the
primary link up and AF idle in settled S-AF. Check eligibility again at
dispatch, including ring off, no half-press and the expected lens identity.
No page 1, private poll, focus command or change to either body's saved record.

* Identify the exact pending message M and callback, not just a mode.
  0x6F1CF3B5–3DE builds wrapper W with `W+0 → M`, `W+16 → M+12`.
  Type 5 at 0x6F1D7419 calls 0x6F1D8742, which sets `request+0 → W`.
  The static stock poll has a **null** W+0. Only the owned message should
  take the private path, with selector 0, ordinary transport and `C1 02 00 00`.
  Cancel a failed eligibility check on that message; falling through to
  stock 0x50 would send `C2 E0` again. Preserve the table and every
  unrelated request. Do not submit directly
  from the display hook: 0x6F1DD1A7 has a single active slot.
* One enqueue is **not** one transmission. On error, 0x6F1D8BF6–8C47
  can resubmit twice on link 0 (60 on link 1, only while that link is up).
  For a strict single attempt take the terminal error path at 0x6F1D8C49
  for the owned request only. Verify normal cleanup on success, rejection,
  timeout and link loss, and that standard polling and AF resume. Shared
  queue latency cannot be ruled out statically.
* Capture actual selector/header, submission count, transfer stage, completion,
  and (only if received) returned sum, length and bounded raw reply **before
  free**. Pool allocation at 0x6F1DC1D7 does not clear old contents. Accept data only
  on matched success, valid checksum, `2 ≤ length ≤ 8224` and enough bytes
  for all words (`length ≥ 2 + 4N`). Report extra bytes separately. Use 15
  as a conservative analysis limit: 15 words fit from 0x605289F4 up to
  0x60528A30 and from 0x60528A3C up to 0x60528A78. This is a layout
  inference, not a protocol maximum. The E-P5 loop itself does not enforce
  that limit. Never equate a missing or truncated reply with N=0.
* A valid N=0 or clear function bit 0 ends this route for that lens/session.
  Only a positive result warrants a separate `C1 00` test with isolated
  rest/CW/CCW and AF-only controls, signed samples, stationary optical focus
  and normal AF, MF and S-AF+MF. A timeout leaves timing/initialization open.
  This supersedes §15's suggested repeat of `ringprobe6`.

## 17. Ringprobe7 — one primary-link capability inquiry (2026-12-20)

`builds/e-p1-v27-ringprobe7.json` · [camera test and LCD key](../../docs/releases/e-p1-v2.7-ringprobe7-test.md)
· [rebuild instructions](../../docs/specs/issue-117-lens-ring-aperture.md#builds-reproduce-and-rebuild).

The only additional stock instruction site beyond the live-view base is
`0x6F1D8985–8B`, the start of the mode-50 builder arm. `capability.S` replays
the selector and command setup for any other message, resuming at `898C`.
`ring7.c` owns one static message at `0xAF33D9C0` for the entire boot. The
stock enqueue at `0x6F1CF2F8` can write M+68; the full 72 bytes are reserved.
Only `0x110A`, info `00 00`, link 0 up, idle A/plain S-AF, live view and both
ring gates off qualify. This class check cannot distinguish the two lenses.

After 12 consecutive eligible passes, set QUEUED **before** calling enqueue.
Recheck eligibility, callback, parameter and wrapper data pointer in the
builder. A cancelled message or failed buffer allocation completes locally
with `7001` or `7002`. The free routine accepts null (`0x6F1DC099`).
For a qualifying message, initialize descriptor +8 through +21, including
phase 0 and ACK sentinel `FFFF`, set the dedicated callback and join stock at
`0x6F1D89BB`. No extra write to the single active slot. On completion the
callback copies header, selector, ACK and length, then only parses a successful
matching reply. It joins `0x6F1D8C49` on **all** outcomes, passing the stock
status in d2 and descriptor in d3. This delivers the wrapper callback, advances
the queue and frees the wrapper, reply and descriptor without a dispatcher
retry. The original message is never returned to the stock pool.

The LCD shows the descriptor, not a wire capture. The shared `IX` value at
`0x601F31E0` can change before deferred completion. `TX` counts submissions,
not handshakes. A long reply is rejected before reading beyond the 8,224-byte
buffer; a valid sum with surplus bytes has its own state. Record all 15 word
slots even if only the first one is interesting. No private status, saved
record writes or ring-control calls. As with any extra request, latency and
real lens behaviour still require the camera check.

`test/scenarios7.py` extracts block 0 from the SHA-checked local stock file
into test scratch. `test/fake7.S` includes stock enqueue, table, request
builder and cleanup instructions at their actual addresses. The simulator
substitutes scheduling, allocation, release and transport. It checks the
unowned stock path, cancellations, queue rejection, dirty buffers, timeouts,
malformed and maximum replies, dispatch count, release order, and the LCD
before and after a plane wipe. The normal test compares `.ring`, `.ringdata`
and `.caphook` byte-for-byte with the pin. Mutant builds add array bounds traps.

```sh
uv run --no-project --with pytest python -m pytest "research_notes/E-P1 lens ring/test_build_ring7.py" -q
nice python3 -I "research_notes/E-P1 lens ring/mutate_ring.py" build/r7-check/mut 2 ring7
```

### 17.1 Camera evidence — 2026-12-20

Both screens show `C1020000` on selector 0, ACK `C3`, one submission,
gate off and valid replies. Photo 1 (owner-confirmed 17mm) shows
`ST 7 LN 6 N 1 W1 20000001`; photo 2 (presumed 45mm) shows `ST 6 LN 2 N 0`. The implied
payloads with checksum are `01 01 00 00 20 22` and `00 00`, reconstructed
from parsed fields, not wire traces. Bit 0 is the E-P5 dial gate; bit 29
is unidentified. The second reply was a valid empty list, not a timeout.

For a follow-up, use fresh capability data, not class `110A` or C6, to
gate `C1 00`. With parameter `0600` and N=1, require status bit 0 at byte 30
and length ≥37 including checksum before interpreting bytes 34–35 as signed.
Compare separate rest, clockwise, counterclockwise and AF-only windows.
Verify optical focus independently; the clutch, focus motor and physical
ring remain possible sources until the controls distinguish them.

## 18. Ringprobe8 — 17mm signed status window (2026-12-20)

`builds/e-p1-v27-ringprobe8.json` · [camera test and LCD key](../../docs/releases/e-p1-v2.7-ringprobe8-test.md)
· [rebuild instructions](../../docs/specs/issue-117-lens-ring-aperture.md#builds-reproduce-and-rebuild).

The E-P1 queue still sees our own type-5 mode `50`, parameter zero, for
every request. Only the private descriptor changes. The stock mode-51
builder would send `C1 E2` on selector 1 and is never used. The mode-50
detour, terminal callback and memory map are shared with probe 7. The
private probe code occupies 2,384 bytes at `6F33D000`, state 156 bytes
at `AF33D9C0` and shadow 230 bytes at `AF33DA80`. Outside the probe
claim the decoded block-0 differences from 7 are the detour displacement
and the two live-view call displacements. `private.h` factors out the
shared ABI, eligibility checks and text rendering; probe 7 still rebuilds
byte-for-byte.

* After 12 eligible passes, ask `C1 02 00 00` (ACK `C3`). Only the exact
  six-byte reply with N=1 and W1 `20000001` observed on the 17mm unlocks
  polling. This is a capability match, not a model ID. An empty list,
  another word or a bad reply stops the trial.
* After each completion, wait four eligible live-view passes before the
  next submission. No overlapping requests: the transport callback saves
  a proposed result, and only the wrapper callback publishes it. A missing
  reply, error, interruption or 64 valid polls ends the window. A change
  of mode does not rearm it. Power-cycle for a fresh window.
* The only poll is `C1 00 00 06` (parameter `0600`, ACK `C7`). Validate
  selector, command, parameter, status, checksum and length. For this
  parameter only, byte 30 starts the single status word. Require at least
  35 bytes including checksum. Bit 0 clear means absent. When set, require
  at least 37 bytes and sign-extend little-endian bytes 34–35. Record
  positive and negative magnitudes separately, plus the last nonzero
  sample. A longer reply leaves any trailing fields uninterpreted.
* CH counts live-view passes in READY, QUEUED or SENT where C6 differs
  from the initial reading. A change of optical focus between observations
  may be missed. The probe never enables the ring, changes AF mode or
  substitutes its private status for the ordinary stock poll.

`test/scenarios8.py` uses the same local stock instruction slices as §17.
The script checks both wire headers, in-flight exclusion, settling and
cancellation, malformed/truncated replies, zero versus absent, both signed
extremes, separate totals, LCD pixels, cleanup and the 64-poll limit.

```sh
uv run --no-project --with pytest python -m pytest "research_notes/E-P1 lens ring/test_build_ring7.py" -q
nice python3 -I "research_notes/E-P1 lens ring/mutate_ring.py" build/r8-check/mut 2 ring8
```

## 19. Why the lens matters after ringprobe8 (2026-12-20)

Both the 17mm and 45mm have electronic focus-by-wire rings. Detecting
rotation inside the lens to drive its motor and exporting that rotation
to the body are distinct functions. The body cannot infer a turn from
unchanged focus. The [17mm turn trials](../../docs/releases/e-p1-v2.7-ringprobe8-test.md#camera-results--2026-12-20)
gave **128 valid private status replies, 128 absent values**. The lens
advertised a function, not a promise to report on every poll. The second
lens in §17.1 (presumed 45mm) returned an empty list on this inquiry
despite the same class. This rules out using `110A` alone for compatibility.
It does not rule out a different reporting path on either lens.

### 19.1 Is there a separate enable in the reference bodies?

Static block 0, E-P5 1.8 and E-PM2 1.6. Scanning for direct PC-relative
calls/jumps to the function-word bit-0 predicate gives the same four
uses on both bodies. In each case a separate status-bit test follows.

| Use | E-P5 (`7E1E621D`) | E-PM2 (`7E522529`) |
|---|---|---|
| Post dial event | `7E1E41FE` | `7E5205B4` |
| Read and accumulate | `7E1E779A` | `7E523AA6` |
| Debug trace | `7E1E7B26` | `7E523E32` |
| Information display | `7E1EC89D` | `7E528BD1` |

None constructs an enable request. The E-P5's `0001` “get ring cnt
data” parser stores two halves at `60528A30/32`; the only literal
references to those addresses are the stores (`7E1E753F/7552`).
The signed live sample is at `60528A78`. The command name alone does
not establish that reading `0001` enables or returns live motion.

### 19.2 Between capability and the first poll

Trace the E-P5 success path **assuming** the E-P1 observations carry
over: class `110A`, info `00 00`, ordinary flags `00034100` and private
W1 `20000001`. This is a prediction, not a capture of a stock E-P5.

* `7E1E188C–189F`: W1 bit 3 clear skips `0301`. Class below `122A`
  skips `59` (`7E1E1BA8`); ordinary bit 21 clear skips `4E`
  (`7E1E19DE`). `7E1E1AD8–1B16` bypasses `53` for Olympus, calls
  `7E1E783E` with **ordinary** record +560, then completes locally.
  The bit 29 check there is not a decoder for private W1 bit 29.
* `7E1E1C18` checks `7E1E1F15`, a constant zero, so `46` is skipped.
  `7E1E1C09` calls the local lookup `7E1E7956` then `7E1E1CF2`.
  E-P1 likewise skips `46` (`6F1CDA44`, `6F1CDCE9`).
* The next type-3 modes look different: E-P5 `65` (`7E1E1D15`) vs
  E-P1 `F0` (`6F1CDB41`). Both construct **`60 F0 00 00`** with five
  data bytes. The builders `7E1F1451` and `6F1D8054` use all zeros or
  the same property IDs `4F41`, `4F51`, `4F6A` (little-endian pair),
  `4F71`. Runtime property values are not known to match. No extra
  dial-specific command was found in this sequence.
* Another candidate, `60 01`, has a five-byte serializer even on the
  E-P3, which has no signed dial parser (§16.2). Debug mapping / builder:
  E-P3 `6E92E87C/6E729EFE`, E-PM2 `7E73BEA4/7E52D7E4`, E-P5
  `7E42A18C/7E1F14F7`. The E-P5 debug console supplies a byte and a
  word from arguments (`7E1ED80C–832`). No use as a dial enable was
  established. Do not send guessed control fields.

### 19.3 What remains distinguishable

The E-P5 selects private **instead of** ordinary status at startup and
in its timer (`7E1E1E27`, `7E1F79CF`, `7E1F7F87`). Probe 8 **added**
private samples alongside E-P1 `45/0601` (`6F1DC230–241`). Whether a
standard read consumes a pending change is unknown. `0200` vs `0600`
also tracks the movie flag: `7E1E6521` controls `lens_set` bit 2 at
`7E1F122D–1243` and the poll mask together with `7E1E652A`. Bit 3
of `lens_set` comes from `7E1E78C1` and `60529215`, printed as
`g_lens_is_mode` at `7E1E7BB6`. Neither is evidence for a dial switch.

The most informative control would be the same bounded readout in
**ordinary user-selected MF**, clutch forward, observing rest and
opposite turns. This would be a sensor test where normal MF movement
is expected, never a route to exposure control. Probe 8 cannot run it:
`private.h` requires idle plain S-AF. A signed result there would show
when the field can appear, not that it works independently of focus.
If absent even there, distinguish poll interleaving from lens-side
conditions before attributing the field to the physical focus ring.

## 20. ringprobe9: substitute the E068 timer read (2026-12-20)

[Camera protocol](../../docs/releases/e-p1-v2.7-ringprobe9-test.md) ·
[pin and reproduction](../../docs/specs/issue-117-lens-ring-aperture.md#builds-reproduce-and-rebuild)

One fresh §17 inquiry after 12 eligible A-mode passes. The selected
mode, TakeFcs +1/+6 and gate must agree (all zero for plain S-AF, all
one for MF); +MF, active AF/release, wrong class or link block it.
Only `N=1, W1=20000001` arms substitution. User-selected MF is a
positive control for physical focus motion. No ring commands are added.

* `6F1DC230–26F`, `6F1DC755–79A` populate static work `601F3024`,
  data `601F3054`, `45/0601`. The dispatch table at `6F2F3258`
  shares the **same** arm `6F1D895F` between `45` and `4B`. The hook
  checks both pointers, mode and parameter. Nonmatches still emit the
  original `C1 80` with their own parameter. No mutation of shared work.
* `timer.S` changes only the matching wire descriptor to `C1 00 00 06`
  with a private callback. It rejoins the ordinary page store at
  `6F1D8927`, allocation and submission. There is no extra status
  producer. This tests replacing those regular reads, not the absence
  of every other possible lens transaction.
* The callback checks transport, selector, command, page, parameter,
  `C7`, bounds, sum and §18 field presence before passing the prefix
  to stock. The first 12 bytes, eight halfwords and one focus halfword
  align (`6F1D200D–2154`, E-P5 `7E1E7641–770B`); low count zero
  becomes one. Stock itself skips `8000` for the focus halfword.
  `CH` compares the raw value to the pre-inquiry C6. It cannot certify
  stationary optics.
* Restore page `80`, parameter `0601` and callback `6F1D89CE` **before**
  joining `6F1D89D3`. Success takes the normal `45` parser at
  `6F1D8B62–81`. Failed validation returns `6C18`; stock can resubmit
  the descriptor directly at `6F1D8C40` without rebuilding it. Only
  ordinary reads may retry. First error or observed eligibility loss
  stops substitution. The 128th accepted reply closes the window.
* `test/scenarios9.py` runs the paired stock builder and dispatcher,
  stock endian helpers, status parser and cleanup on simulated frames.
  It checks stock record updates, timer callback arguments, ordinary
  retry, `4B` and unrelated work, MF activity, AF interruption, the
  limit, absent/zero/opposite signs and rendered LCD. Transport,
  scheduling, event delivery and the lens itself are simulated.

```sh
uv run --no-project --with pytest python -m pytest "research_notes/E-P1 lens ring" -q
nice python3 -I "research_notes/E-P1 lens ring/mutate_ring.py" build/r9-check/mut 2 ring9
```

Verification: the simulator reached 134/134 measured entry points (C
basic blocks and the three new assembly entries, `--watch-pc-int`).
The extracted updater has `6F1D895F → 6F33D988`, `6F33D995 → 6F1D8927`,
`6F33D9AB → 6F1D89D3`, `6F1D8985 → 6F33D921`. Code 2,480 bytes,
state 152, shadow 207. The simulator also checks the private callback's
stack frame against the stock dispatcher's first five bytes.

C including linked header helpers: 409/412 killed after retesting the
survivors with a fresh message and a stale pool pointer. Three equivalent
for this binary: both ABI assertions are true, neither 0 nor 1 is a
rendered glyph, and in a checksum-valid two-byte frame byte 1 must equal
byte 0. Targeted timer assembly 11/11 and builder configuration 15/15.
Maximum C CRAP 16 (`active`, lizard and compiled block coverage).

### 20.1 Camera: absent during MF focus variation too

The [probe 9 screens](../../docs/releases/e-p1-v2.7-ringprobe9-test.md#camera-results--2026-12-20)
give `N 80 ZE 0 NA 80` in both modes. The two completed MF screens
show `GT 1` and nonzero `CH`: the raw focus halfword varied from the
starting value during accepted private reads. The owner confirmed normal
optical focus movement when turning in MF. Yet the signed field was
never present. This weakens the §19.3 ordinary-poll consumption hypothesis:
substituting the matching timer reads did not suffice. It also rules out
assuming that selecting normal MF alone exposes the field on this setup.
It does not identify the physical source of the reference body's dial
event. Before another trial, look for a stock consumer that distinguishes
ordinary focus-by-wire turns from a separate lens control or clutch state.

The owner also confirmed normal S-AF lock in photo 7. The probe still
showed `7` after the half-press, so the sampled eligibility flags cannot
be used to certify that no AF lock occurred during a trial.

## 21. Programmable rings across lenses (2026-12-20)

The target is **any focus-by-wire lens**, including non-clutch lenses.
The first assignment needs two distinguishable directions to open and
close the aperture while optical focus stays fixed. The 17mm's ability
to sense turns internally is proven by MF; its ability to send them to
the camera independently of focus is not. The same distinction applies
to the 45mm. No common directional input was found.

### 21.1 The 17mm's other capability bit is MF clutch control

Static comparison with Olympus E-M1 4.6 (`E109`, OMDS catalog,
`OLY_E_109_4600_0000_0000.BIN`, SHA-256
`0fa4b14cb6361eddfbe6f9e94b4f5e3ded428a522fda79d2ce747bab34b21339`).
All six-digit references below are **hex offsets in decoded block 0**,
SHA-256 `39375497f3d794b6f4baca270fef9747dc9311962c247dd7dfca7ce3f6695684`.
Use `tools/oe.py unpack` and `mn10300-elf-objdump -D -b binary -m mn10300`
without a VMA adjustment. The pointer base used here is `6DAF1020`,
checked against strings and function tables. These are not E-P5 addresses.

* `124AC7–124B16` and `12304D–12309E`: relative to the primary record
  (`[A0A67C08]`), the private count is at `+16F08`, W1 at `+16F10`.
  The first private **status** word is at `+16F58` (`125B00–125B45`).
* `11B229–11B287` requires maker bytes `00 00` (`123402`), nonzero
  class, generation at least `110A` and **W1 bit 29**. It then reads
  private status bit 29 into `606AFF19`. `11B373–11B3B4` compares
  this with the desired state from property `F8C1` and queues a change
  only on mismatch. The `mfcd` console command labels that property
  **MF CLUTCH DISABLE** (`12F1F6–12F2C4`, strings `443A68–443ABF`).
  The [original 17mm release notes](https://dl01.om-digitalsolutions.net/lens/1016/v1200/ENU/index02a.html)
  explicitly list support for disabling Snapshot Focus from v1.1.
* This identifies a normal sender for the §19.2 private setting format
  on the **E-M1**. `11B293–11B33E` selects mode `63` or `64`, with a
  function byte and a mask of `20000000`. Dispatch uses mode **plus one**
  (`13469F`, table `44442C`). `134749–134760` appends the private fields
  via `1354CB`; `1349B7–134A0E` serializes them alone. A different use,
  high-speed aperture in the debug console (`12F00F–12F139`), has mask
  `02000000`. No observed sender selected the dial bit. Substituting
  bit 0 would be a guess; a readable capability need not be writable.
* `11C7C9–11C803` suppresses **ordinary status bit 28** when clutch
  disable is active. Otherwise that bit feeds the MF switch path
  (`11C810`, `11B56E–11B58A`, event `02021519`, UI table `9FC8A4`).
  **Ordinary status bit 29** feeds lens-key events `02002202/02012202`
  (`11B806–11B840`). Neither is a direction. These are different words
  from the two private bit-29 tests above.

### 21.2 What the camera actually does with a turn

* **Ordinary focus ring:** `11B647–11B6A2` checks the gate and, for
  class 1, ordinary bit 16. `11BEED–11BF05` posts `04060053` with
  argument zero and calls the focus callback with constant 0. The same
  callback gets 1 for range focus (`11BFF1–11C00A`) and 2 for camera
  control focus (`11BF4A–11BF59`): these distinguish sources, not signs.
  The application registers the observer at object `+2176` for `04060053`
  (`7D45F4`, `7D707C`, `7D738F`). Its `NotifyTurnFocusRing` handler
  (`7D8972`, vtable `A15CC0`) creates a fixed event `4601` decimal
  (`7EFA6A`), with no turn amount. The UI maps `04060053` to
  `EV_CHANGE_FOCUS_RING` (`9FC5F0`, `9A392C`), as on E-P5
  (`7E911EC8`, `7E8BFCA8`).
* **Private dial:** the four direct callers of W1 bit-0 test `1230A1`
  match §19.1: event `11B625`, trace `11D55B`, parser `125B49` and
  info `12AE2B`. Each also tests private status bit 0. The parser adds
  the halfword at record `+16F94` to `606B07A6`. Event `02032201`
  takes the direct or deferred route (`434744/4347C4/434844` tables)
  to `11F36C`, which conditionally prints the signed sum and always
  clears it (`11F3B7`). No forwarding to the focus callback or the UI
  `EV_CHANGE_CTRL_RING` was found. The physical source remains unknown.
* **SDK monitoring:** `MONITORING_RING_TYPE_MF` is a real help string
  (`9DD069`), but `744418` calls shooting vtable `9EC530` slot `+672`
  decimal. The wrapper `773D07` passes the two settings to `70B6AC`,
  which just returns `F0000001`. It sends nothing to the lens.
* **Other reads:** `124B19–124B3F` parses `0001` into two halfwords
  at `+16F4C/4E`, distinct from the live sample. No startup `0001`
  request was found in `114DB1–116248`. The timer `141174–14120B`
  and alternate `141847–1418F5` select one or two focus samples and
  the `0400` option independently of the dial. Their extra `8000`
  option requires W1 bit 26 (`11D261`, `12312F`), absent on the 17mm.
  No evidence that `0200`, `0602` or a second inquiry enables turns.

### 21.3 Implications for a common input

[Olympus US9602705B2](https://patents.google.com/patent/US9602705B2/en)
Fig. 8A T6 sends a **function assignment** to the lens before Fig. 8B
status requests. That would explain how a lens could report turns instead
of driving focus, but no matching assignment was identified for either
tested lens. [US9910243B2](https://patents.google.com/patent/US9910243B2/en)
Fig. 10B S71–81 separates forward AF command reception from MF rotation
detection and drive. The clutch-disable branch can even turn off relative
sensing (S85–89). Neither patent proves a shipping command.

The [ordinary status trials](../../docs/releases/e-p1-v2.7-ringprobe6-test.md)
found no usable direction on either lens. The [second private inquiry](../../docs/releases/e-p1-v2.7-ringprobe7-test.md#camera-results--2026-12-20)
(presumed 45mm) returned an empty list; the 17mm omitted the dial field
even during normal MF (§20.1). Thus neither a clutch setting nor a
private-function prerequisite can establish general support. The next
useful evidence would be a stock body or documented lens protocol that
actually separates rotation from focus drive on a non-clutch lens. Trace
the assignment and replies, comparing opposite turns against rest and
AF-only motion. Repeating the same polls cannot supply a missing sign.

## 22. Inside the two lens images (2026-12-20)

**The 17mm has a separate way to subscribe to the MF encoder.** Its
private status can carry a signed sample without starting the normal
MF consumer. The 45mm reads a signed encoder too, but its normal command
handlers differ. Both have a separate diagnostic pair that appears to
start and finish a measurement. This is a lead for comparing lenses,
not evidence of continuous reporting in live view.

### 22.1 Sources and confidence

Official original f/1.8 lenses, v1.2 downloads for Panasonic bodies.
Each archive was retrieved twice; the extracted files matched byte for
byte. This identifies the **published images**, not the exact revisions
installed on the owner's lenses. No lens or camera commands were sent.

| OM System download | Archive → member | Member SHA-256 |
|---|---|---|
| [17mm](https://support.jp.omsystem.com/en/support/imsg/digicamera/download/software/pana/dl/m_17f18.html) | `OL101612.zip` → `OL101612.BIN` | `4c88563c3e958b19a36610e862dcb074efbfa36a9d37afe2d42589101acc7379` |
| [45mm](https://support.jp.omsystem.com/en/support/imsg/digicamera/download/software/pana/dl/m_45_dl.html) | `MZD45V12.zip` → `OL101112.BIN` | `b5500926a4072bdab2cc0372011d2412fef08c1f1088b21a5417142394da9968` |

All code and table offsets here are hex relative to the **lens payload**:
take bytes `[0x20:0x38020]` of each 229,440-byte BIN. Each header gives
base `FFFC0000` and length `38000`. Add `20` for file offsets, or
`FFFC0000` for absolute code pointers. RAM/register addresses are given
directly. These images don't include the entire resident firmware.

Manual byte-level reconstruction, not a verified processor disassembly.
Recheck a candidate call at `p` as `p + 1 + signed_LE(displacement)`
using two bytes after `BB`, three after `FB`. Cross-check against absolute
pointers, repeated operations, branches and known protocol fields. Checked
47 call targets and 16 pointers across the two files. Targets, constants
and shared storage are stronger evidence than inferred instruction names,
electrical meaning, timing or on-camera behaviour.

### 22.2 17mm: why polling alone returned no sample

* **Inquiry.** The `C`-family dispatcher at `E1CF` routes subcommand
  `02` via `E27A` to `6D00`. Page `0000` copies count `01` from `24B40`
  and W1 `20000001` from `24B38`, exactly probe 7. Page `0001` reads
  **constants** `0B0B`, `0104` at `24B3C/3E`. The latter is also a
  bound in the sample path. Neither is a live count.
* **Separate setting.** `E154–E1CE` routes `60 01` via `E1C8` to
  `6498 → 64A0`. This matches the five-byte E-P5 serializer in §19.2.
  The combined actuation path can also call `64A0` at `6440`. `64A0`
  checks the word count against `24B40`, updates a settings word at
  `29FC` and compares the old and new values. The bit-0 change at
  `650A–6518` calls `10DF4` with the new bit. Bit 29 at `6519–6527`
  calls `10E20 → 14578` instead (clutch, §21.1). This is lens-side
  evidence that **bit 0 is writable**, missing from the body search.
  The exact control encoding and restoration sequence have not been
  validated on a body.
* **Enable vs data present.** Initialization `10E3C → 10D2C` clears
  the words at `2D9C` and `2DA0`. `10DF4` sets `2DA0.0`, clears
  `2D9C.0` and registers channel **7** (`10E09 → 13CBC`) on enable;
  the other branch clears both bits and removes 7 (`10E19 → 13D0C`).
  No MF drive callback is supplied for 7.
* **Reply.** `C1 80` and `C1 00` share `6AB4` (`E256/E25F`).
  The private variant enters `10D4C` at `6C65`. `10D68` tests
  `2DA0.0` before reading channel 7 (`10D72 → 13D44`). A zero
  sample branches from `10D79` to `10DA1` and **clears** `2D9C.0`.
  A nonzero sample sets that bit and goes through signed limiting
  against `24B3E`. `10DBC–10DF0` copies the status word, then appends
  a halfword only if `2D9C.0` is set. Thus a missing sample is expected
  both when disabled and at rest. It does **not** acknowledge enable.
  Probes 8 and 9 never registered channel 7. Normal MF alone uses a
  different channel.

### 22.3 17mm: connection to physical focus rotation

1. The initialization copy at `11DA7–11DC0` takes `29CC4` to RAM
   `1800`. Dispatch `71E0` indexes the resulting table at `1970`
   by the request's `+1A` field. `CAC4/CAD9` and `D599/D5A2` use
   indices `0C/0D`, corresponding to `29E64/68 → 7200/7214`.
   Follow `720D → A2A4 → A348`: `A37E/A384` registers channel **2**
   with callback `A488`. The stop path `7214 → A2CC → A38C` removes
   2. The callback reaches `A49C → A4C4`, separates sign and magnitude
   (`9324`), computes a bounded target (`234E/2350`) and can queue
   focus work at `A5C0`. This is the inferred MF consumer.
2. Channels **2, 7 and 8** have the same start/stop pointers
   `14174/141C0` at `264CC + 8*i`, and reader `1428C` at
   `26514 + 4*i`. `14293 → 13C20` reads the halfword at `01A0`.
   `14174` maintains an active mask at `3024`; the first registration
   installs `141DC` via `13BE0`, which supplies `13C30` to the lower
   layer. `13C30` reads and clears `01A0` and calls through `2E90`.
   `141DC` distributes samples to selected channels via `14224`;
   there are startup and suppression checks, including `2F66`.
3. Each channel has its own `24`-byte record at `2E98 + 24*i`.
   `14224` updates the accumulator at `+1A`; `140D4` conditionally
   calls the registered callback. `13D44` reads the channel's sample
   and can clear it. This connects the signed private sample to the
   **same input as MF**, without requiring the MF callback to run.
   It does not establish that AF, clutch changes or shutdown are safe
   with channel 7 active, or that focus stays fixed on hardware.

### 22.4 45mm: same kind of counter, different reporting

* `5244` dispatches `60 F0` and `60 80`; no matching `60 01` arm.
  In the latter, mode 6 (`52C2 → 54CE`) copies the MF flag from
  `041C` to `3E93` and calls `D8E4` at `5524`. Mode `FF` calls
  `D930` at `552A`. `6698` also has start/stop arms (`66C9/66CF`).
* `D8E4` schedules `D948` (pointer `D922`, repeated at `D976`).
  `D955 → DC24` initializes the counter. `D989–D9C4` reads `01A0`
  until stable, clears it, tests `8000`, separates direction and
  magnitude, then applies `3E93` bit 0. `D9C9` sets bit 0 of `33B6`.
  The two directional paths limit a target against `33BC/BE` and feed
  the focus path, e.g. `DA75 → 8CE0`. Stopping at `D930` clears
  the counter control bits as well as the activity flag.
* `7134` dispatches `C0/C1` via `71B2`; `80` reaches `7258` at
  `71F8`. The stores at `7580–75CE` include `33B6` at reply offset 2:
  **ordinary status bit 16 is activity**, not the sign. No signed
  `01A0` read in the status builder or equivalent private subscription
  was identified. The empty-list fallback (`7229–723A`, `4822–482E`)
  is consistent with probe 7's second photo; it cannot identify the
  mounted lens.

### 22.5 Shared diagnostic measurement, not a shooting protocol

Both images have a group `07` with adjacent operations `82/83`.
These are **internal dispatch values**, not a validated mount request.

| Lens | Dispatch | Start | Read and finish |
|---|---|---|---|
| 17mm | `12504 → 12553 → 12A0C`, `12A66/6A` | `12E24` registers channel **8** | `12E34` reads 8, removes it and writes a halfword at `0600` plus extra fields |
| 45mm | `FA14`, table `FA28`, `FA57 → 10244`, `10272/76` | `10550 → DC24`, the same setup used by MF | `1055C` copies `01A0` to `0600/01`, then clears controls at `01A3` and `03C4` |

The 45mm has callers at `6335` and `7DDF` with different framing.
`6154–6194` has a separate communication loop; `6310` copies the
selector pair and handles a fixed buffer at `0600`. On the 17mm,
`12504` is reached from the vector at payload `0004`. Neither trace
establishes that normal shooting can enter, repeat or leave these
diagnostics without disturbing AF, lens state or transport. In particular
the 45mm finish operation touches the same controls as MF stop. Do not
turn these selectors into a polling loop.

**Decision:** the 17mm is a credible first candidate for body-only
control. Verify the standalone setting's bit encoding, current-state
handling and teardown before proposing a bounded test. Require a positive
signed response in each direction with no optical movement, silence at
rest and during AF-only motion, and normal AF/MF after removal. For the
45mm, look for a normal shooting-mode consumer of the raw counter before
considering a test. The common diagnostic pair shows that sensing can
be separated in code; it does not establish universal compatibility.

## 23. Ringprobe10 — masked encoder subscription (2026-12-20)

**The 17mm has separate set and clear operations for encoder reporting.**
We can change that bit without replacing the settings word, enabling MF
or changing clutch behaviour. Whether this works on the camera and
whether focus stays fixed during a turn are still open. See the
[camera test](../../docs/releases/e-p1-v2.7-ringprobe10-test.md).

### 23.1 Checking the instruction encoding

Use the §22 payload offsets. The [Renesas R32C/100 software manual](https://www.renesas.com/en/document/mas/r32c100-series-software-manual)
REJ09B0267-0100 Rev 1.00, especially pp. 166–169, 176, 181, 190,
230–234, 242, 247, 256, 258, 261 and 271, matches the instruction bytes
including `9F` NOP, `BB/FB` JSR.W/A, conditional branches, nibble moves
and indexed longword operations. This is a manual decode, not execution
of the lens firmware. Rechecked 20 direct calls and nine branches.

* `EE71 → 63B8`, `63D2 → E090`, `E0A0 → E154`, `E1C8 → 6498`.
  `6498` loads the payload pointer from `+0C`; `649B` calls `64A0`.
  `10 7F 84 10` clears R0L then moves the low nibble of `[A0]` into
  it. `64AA` compares against `24B40` (1); `93 78` rejects greater
  values at `6528`. `64B1` saves the index in R0H. `3F 31 20 A6 01`
  zero-extends and indexes the longword load to save the old value at
  `[FB-4]`. **Correction to §22: `29FC` is the array base. Index 1
  selects `2A00`, not `29FC`.**
* `64C1` uses `10 7F C4 10` (MOVHL) for the high nibble. `64C7/CB/CF`
  branch to `64D3/E2/EC` respectively. Action 0 shifts the index left
  two, loads `1[A0]`, complements it (`A6 82`) and ANDs it into the
  indexed word (`CA C2 FC 29`). Action 1 shifts the same index and ORs
  `1[A0]` into the word (`DA D1 01 FC 29`). Action 2 uses INDEX2 and
  MOV to **replace** the word. Other actions skip the write.
* `64F3` reloads the selected word at `[FB-8]`, XORs it into the old
  copy, and `6506` requires index 1. `650A/650F` test changed/new
  bit 0, `6519/651E` bit 5 of the top byte (29). The calls remain
  `6515 → 10DF4` and `6524 → 10E20`. With a mask of 1 the second
  call is unreachable. Neither setting command alters any other bit.

**Correction from §25.5:** these are the original, incorrect probe-10
and probe-12 expectations. The data-phase sums are `12` and `02`.

| Operation | Header | Five data bytes | Incorrect header + data sum |
|---|---|---|---|
| Set reporting | `60 01 00 00` | `11 01 00 00 00` | `73` |
| Clear reporting | `60 01 00 00` | `01 01 00 00 00` | `63` |

The E-P5 1.8 serializer `7E1F14F7–1549` zeros both parameter bytes
and emits the action/index byte then the little-endian mask. The E-M1
clutch sender `11B2D6–11B2F0` independently corroborates `11` vs `01`
and uses **another mask**. Neither body is a hardware test of bit 0.

### 23.2 Initial state, encoder and teardown

* Entry `000C → 10E28 → 10E48 → 11D68` zeroes `[1BEC,303D)` in
  the startup sequence, covering `2A00`. `10E74 → 13C74` initializes
  the channel records and masks. `10E3C → 10D2C` clears both private
  words. Use only a fresh power-on on the E-P1, whose stock `60 80`
  and `60 F0` do not issue this private setting. No live readback
  of the enable latch was found. Clearing is restoration for this
  initial condition, not a way to restore arbitrary prior subscriptions.
* `10E00` pushes long `02000000` and `10E05` pushes long zero. The
  eight-byte channel descriptor copied by `13CBC` thus has a null
  callback and `+7 = 02`. Compare MF's nonzero callback `A488`.
  `13D44` checks active state `+19`, reads `+1A`, and clears that
  accumulator for flag `02` (`13D66–6E`). This is a per-read sample.
  `14287 → 140D4` checks for a callback before indirect dispatch.
* Registration and removal schedule work via `13D06/13D21 → FB88`
  with handlers `13DD4/13E8C`. `14174` starts the common reader if
  mask `3024` was empty. `141C0` ANDs out only the departing bit;
  `141D6 → 13C0C` stops the reader only if the mask becomes zero.
  Channel 2's callback is neither installed nor removed by the bit-0
  setting. Startup suppression and the `2F66 == 1` zero-sample path
  in `141DC` still apply. Keep the clutch forward. Scheduling latency,
  shutdown and concurrent AF remain hardware questions.

### 23.3 E068 implementation and limits

`10E43 → 10EE4` builds the 17mm info record. `21974` supplies
`00034100`; `10F84–10F9B` copies the two `0011` focal halfwords from
`21A5E/5C`. After the 12 identity bytes `10FC3` stores `1200` (v1.2).
E068 `6F1D1501–162B` parses these into `601E77C4`, `601E77F4/F6`,
`601E77F8–7803` and `601E7804`. `ring10.c` checks the exact values,
maker `0000`, link 0 up and class `110A`, snapshots the 12 bytes,
and requires fresh one-word `20000001`. The LCD exposes revision and
focal pair, not the serial. A mismatched record stays unarmed.

* `capability.S` still intercepts only our tagged type-5 work at
  `6F1D8985`. Controls use the stock 40-byte descriptor with `+28`
  TX length and `+32` TX pointer. The allocated buffer is also at
  `+24` for the single type-5 terminal free. No separate TX allocation.
  Header sum `6F1DD520–53C`; table `6F2F3B24` maps `60` to
  `6F1DD925 → 6F1DE4E3`; `6F1DE569–5FF` adds the five payload bytes,
  `6F1DE68C` installs `6F1DD977` to store and check the returned sum
  (`6C17` on mismatch). **These replies check transport, not the
  execution of either channel handler.** No retry of the writes.
* After set success only the §20 timer descriptor is substituted, up
  to 128 accepted samples. The callback restores the stock retry path.
  Stop on read error, sampled eligibility loss, ordinary clutch/MF
  activity, focus discrepancy or 512 eligible LV passes after queuing.
  A raw focus mismatch can be counted on the final accepted frame;
  a previously observed stop discards an in-flight sample. The timer
  only latches stop, never overwrites the LV queue state.
* LV queues a single clear even on an uncertain enable transfer. Clear
  does not require idle AF or A mode; it does require the same lens.
  Identity loss latches, including at dispatch. No further writes to
  an observed replacement. If LV or queue callbacks cease, this code
  cannot promise delivery; no blind retry or timeout-based reuse of
  work. Power off normally on a stuck or uncertain result.
* `.p10` follows the 829-byte stage-0 prefix in its existing text range
  (`.text` 2,240 bytes); `.ring` 1,865, state 184, shadow 253 bytes.
  Extracted updater: `6F1D8985 → 6F33D6BA`, `6F1D895F → 6F33D721`,
  `6F33D72E → 6F1D8927`, `6F33D744 → 6F1D89D3`. The simulator checks
  the linked control suffix and ring sections against the pin. The
  queue, builder, parser, retry and frees use stock instructions with
  simulated scheduling, transport and lens replies.

### 23.4 Non-clutch follow-up

The full §22 45mm payload has nine literal `A0 01` pairs. `9ACB/9AD9`
are register compares, `DA82` a branch displacement. `D98A/93/98`
belong to the stable read/clear loop, `DC13/34` are clears and `1055D`
the diagnostic read. The only literal callback pointers to `D948`
are `D922/D976`; `DC24` has calls from `D955/10554`. The sign is
local at `[FB-1]` (`D9AC–C4`); `3CEC/ED` are compared in the drive
path and have no literal reference in the status builder. No second
shooting-mode reader was found. This cannot exclude indirect access
or code outside the image. Do not use the 17mm command on this lens.

### 23.5 Offline checks

Two independent rebuilds matched the pinned JSON. The ring suite passed
87 tests. The final probe script runs 15,298 operations, including a
valid checksum on a deliberately oversized reply so the length check
has to reject it. MN10300 PC watches reached all 216 measured C block
entries (function entries, branch targets and conditional fall-throughs).
Maximum CRAP was 22 for `capture` and 22 for Python `check_places`
(Lizard complexity, simulator block coverage / Python line and branch
coverage). These checks do not simulate lens firmware or optical motion.

`nice python3 -I "research_notes/E-P1 lens ring/mutate_ring.py" build/r10-mut 2 ring10`:
573/576 valid mutants killed (99.5%, nine invalid), including the
oversize survivors rerun after strengthening the frame fixture. Three
equivalents remain: both compile-time ABI predicates are true on this
target; neither 0 nor 1 is a printable shadow glyph; and in a validated
two-byte reply the one data byte equals its checksum. All 15 focused
builder configuration mutations were caught, including link failures.

## 24. Ringprobe11 — 17mm v1.1 ring parameters (2026-12-20)

The owner reports **1.1** on the original 17mm f/1.8. The 1.2-only
probe 10 was not installed. [Olympus's 1.1 notes](https://dl01.om-digitalsolutions.net/ww/ud2/ENU/0004/1016/index01a.html)
confirm Snapshot Focus disable and improved movie aperture stability.
[The 1.2 notes](https://dl01.om-digitalsolutions.net/lens/1016/v1200/ENU/index02a.html)
list video C-AF stability. Neither documents the bit-0 handler. The
original-lens download in §22 now serves 1.2. No 1.1 image verified;
the 17mm **II** has its own 1.1, not a substitute.

The first inquiry repeats probe 7. The second is new on camera:

| Header | Expected ACK | Comparison payload before checksum |
|---|---|---|
| `C1 02 00 00` | `C3` | `01 01 00 00 20` (one word; also seen on camera) |
| `C1 02 01 00` | `C4` | `0B 0B 04 01` (v1.2 image and v1.1 camera result) |

E-P5 1.8 `7E1F26D5–26EA` passes descriptor byte `+16` in D1 and
`+17` in A0. `7E1E752E–7556` requires 1 then 0, and reads two LE
halfwords. E068 `6F1D8777–8789` orders the parameter low byte first.
In the 1.2 payload, `E27A → 6D00` dispatches this case to `6D30`;
`6D34–6D3E` copies halfwords from `24B3C/3E`. These are parameters,
not signed samples. The second coincides with the limiting value in
§22.2. Even an exact match cannot prove the 1.1 setter or removal path.

`ring11.c` gates on the §23.3 record with version `1100`, 12 settled
passes in A/plain S-AF and no clutch or MF activity. It snapshots C6
and the three serial words. It checks continuity at dispatch, while
pending and on reply. Only a validated one-word `20000001` permits
the second request. Both replies require the exact selector, header,
ACK, length and checksum. A well-formed different parameter pair is
retained for the [LCD photo](../../docs/releases/e-p1-v2.7-ringprobe11-test.md).
There is no retry, setting transfer, timer change or lens update.

The rebuilt updater has `6F1D8985 → 6F33D871`, `6F33D872 → 6F33D3EA`
and `6F33D8AA → 6F33D4B7`. Compared `6F1D8742–8C6F` to stock outside
the seven-byte detour, including the ordinary timer builder. `.ring`
2,264 bytes, state 128, shadow 230. The ten LCD rows cover the stage-0
marker completely.

All 59 selected regression tests passed. Maximum Python CRAP was 22
(`check_places`). PC watches hit all 119 measured C block entries (function starts,
branch targets and conditional fall-throughs); maximum firmware CRAP
14 (`parse`, inlined into `capture`). The 4,145-op simulator script
includes a normal LV delay with a reply pending, transient loss,
changed identity, different but valid parameters, corrupt replies and
terminal cleanup. `nice python3 -I "research_notes/E-P1 lens ring/mutate_ring.py" build/r11-mut 2 ring11`:
343/345 valid mutants killed (99.4%, eight invalid), including the
pending-delay survivor on retest. Two equivalents: both ABI assertions
are true on MN10300, and shadow invalidation with either 0 or 1
forces every printable glyph to redraw. All 15 builder mutations were
caught. The card was read back after a read-only remount; the only
file in `DCOLYMP` matched the pin.

### 24.1 Camera result — 2026-12-20

[One LCD photo](../../docs/releases/e-p1-v2.7-ringprobe11-test.md#camera-result--2026-12-20):
`FW 1100 FL 00110011`, `ID 110A IN 00034100`, state `8`, `GT 0`,
`TX 2 ER 0`, `AK C4 LN 5`, `W1 20000001 P1 01040B0B`. `MATCH` is
reachable only after validation of both pages. The displayed `AK LN`
is the second reply. Its four bytes decode as `0B0B` and `0104`
little-endian, with computed checksum `1B`. This confirms the page-1
read layout on 1.1. Equal `C6 C0` (`035D`) without a turn is not an
optical control. Neither read exercises `60 01`; the 1.1 encoder
registration and removal paths still need independent verification.

## 25. Ringprobe12 — original 17mm v1.1 rotation trial (2026-12-20)

[Camera procedure](../../docs/releases/e-p1-v2.7-ringprobe12-test.md) ·
[rebuild](../../docs/specs/issue-117-lens-ring-aperture.md#builds-reproduce-and-rebuild)

### 25.1 Independent comparison

The original 1.1 image is still missing. As a cross-check, the
[17mm f/1.8 II download](https://support.jp.omsystem.com/en/support/imsg/digicamera/download/software/pana/dl/m_17f18_2.html)
(`OL1016II11.zip`, `OL1016II11.BIN`, SHA-256
`936c5425453d54854ad467220831d8bf6407526968ac232f92021e4632997672`)
has a distinct hardware byte at header `+4`. Use §22 payload offsets.
Verified two downloads, seven direct calls and nine table pointers.

* II `E26A → 6CF0` reads the table at `24B30`: W1 **`00000001`**,
  `0B0B / 0104`, count 1. It lacks the original lens's bit 29. The
  equality check against `20000001` deliberately rejects this model.
* II `E1B8 → 6498 → 64A0`. Bytes `64B1–6508` and `650A–6515`
  match the original 1.2, including the masked actions. The branch
  displacement at `6509` differs: the II returns at `6519` instead of
  testing bit 29. `6515 → 10DF0` reaches the same bit-0 handler as
  original 1.2 `10DF4`, differing only in the two call displacements.
  It registers channel 7 with no callback (`10E05 → 13CA4`) and
  removes it (`10E15 → 13CF4`). `10D6E → 13D2C` reads the channel;
  `13D2C–13D5B` matches original `13D44–13D73`. Channels 2, 7 and 8
  share start/stop `1415C/141A8` and reader `14278` in the tables at
  `264C4` and `2650C`. This reinforces separation from the clutch.
* This is **not** direct verification of the original 1.1 control.
  Probe 11 verified the exact two read pages there. Together with
  §§22–23 these are grounds for a bounded experiment, not a claim of
  compatibility. Do not update the lens or substitute the II image.

### 25.2 Trial and controls

`ring12.c` waits for idle P, then 12 eligible passes in A/plain S-AF.
Same checks as §23.3 except version `1100`. Latch lens loss on a
record or serial mismatch. Require fresh, checked `C1 02` pages 0 and
1, in order, with the exact values in §24.1. Only then submit §23.1
masked set. No replacement, MF drive or exposure setting. This assumes
the same cold-start state as §23.2; no enable latch readback is known.

The set must return `73` before timer substitution. Count only exact
35-byte (absent) or 37-byte (present) private frames with valid header,
sum and unchanged raw focus. On focus mismatch stop before accepting
the sample. Preserve stock parsing and ordinary retry as in §20. Stop
on error, loss of eligibility or 512 LV passes. The timer callback
never queues a command. LV requests a clear after 128 samples or on
interruption, including uncertain delivery of a submitted set. A clear
requires that submission and the same lens, not idle AF. Never reuse
pending work or retry a write. Queue or LV failure can prevent cleanup.

After normal clear `63` continue checking up to 32 replies. Any
remaining field, including explicit zero, sets `PX` and stops the run.
Increment `PN` only on quiet frames so LV cannot report completion
before the final field check. Compare continuous same-direction motion
across the boundary. An absent field at rest is expected either way.

### 25.3 Offline checks

Two rebuilds matched. The final updater has 199 operations, 27,513
changed stock bytes, `.text` 2,497 bytes (829-byte stage-0 prefix),
`.ring` 1,933, state 192, shadow 299. Checked 14 relative transfers
and the callback pointer, including `6F1D8985 → 6F33D6FE`,
`6F1D895F → 6F33D765`, `6F33D772 → 6F1D8927` and
`6F33D788 → 6F1D89D3`. The rest of `6F1D8742–8C6F` matches stock.

61 regression tests passed. Rechecked the final pin and linked simulator
after the last-frame ordering change. PC watches reached 249/249 measured
C block entries; maximum firmware CRAP 28 (`ring_sample`), Python 22
(`check_places`). All 15 focused builder mutations were detected,
including five link failures. Stock queue, dispatcher and parser with
simulated transport and replies cannot validate optical behaviour.

Replaced the verified probe 11 on the owner's card. After a read-only
remount, the only file in `DCOLYMP` was `E0689999.BIN` (24,182,848
bytes), matching the probe-12 pin. Card ejected.

16,087 simulator operations. Mutation 619/621 valid killed after
retesting the short-frame LCD diagnostic (10 invalid). Two equivalents:
both ABI predicates hold, and shadow invalidation with 0 or 1 forces
the same printable glyphs to redraw. The simulated replies assumed
the wrong sums; these tests did not run the transport arithmetic.

### 25.4 Non-clutch comparison

Rechecked the §22 45mm image. Its two calls into the diagnostic
dispatcher do not look like ordinary timer status:

* Vector `0024 → 6154` enters the separate loop. Its dispatcher at
  `6194` uses the table at `61A8`; `61DA → 6310`, `6335 → FA14`.
  By contrast the ordinary `5020` dispatch sends C-family reads via
  `5090 → 7134`. Its `90` branch at `5147` checks `90/91` and calls
  `515B → 6238`, not `6310`.
* Vector stub `014A → 7AE4` takes a byte via `7AE6 → 841C` from
  `02EE`, checks `90` and state `3C71`, and later branches on `3C73`.
  The `F2` path reaches `7DDF → FA14`. Neither the physical connection
  of this receiver nor its availability during shooting is established.
  The measurement still stops the reader shared with MF (§22.5).

An additional comparison is the [25mm f/1.8 v1.1](https://support.jp.omsystem.com/en/support/imsg/digicamera/download/software/pana/dl/m_25f18.html)
(`MZD25V11.zip` → `OL102211.BIN`, SHA-256
`f41ddf98129d21e7b2220087553913a0158ef3408a70ffc84d12ec515f32863d`,
payload `[20:30020]` hex). Verified two downloads and six calls.
`9AA8 → 5A30` gates a separate dispatcher, including checks on `0E90`,
`0E91` and `0F46`. The `0F48 == 09`, `0F47 == 01` arm calls
`5BB3 → 61DC`. One branch calls `61E2 → 9D28` and clears `1C1E`
and `01A0`; the other reads `01A0` at `61FD`, clears control bits
and returns bytes via `0E99/9A`. The same `9D28` and paired `9D30`
are used by `9D48/9D54`; `AE14 → 9AB4` copies `01A0` to `1C1E` in
the other reader. This is another start/finish pattern, not evidence
for a continuous, independent subscription. No new commands proposed
for either lens.

### 25.5 Camera result — 2026-12-20

[Rest photo](../../docs/releases/e-p1-v2.7-ringprobe12-test.md#camera-result--2026-12-20):
`C`, `ER CL 0 0`, `TX N 0 0`, OFF `02`, ON consistent with `12`.
The `60` data phase **resets** the sum at `6F1DE4EF–4F6`. The
`61` header sum at `6F1DD53C` does not carry over. `6F1DE5CE–5F2`
adds previous data bytes, `6F1DE5AC–5CC` the final byte. `6F1DD97A–994`
stores the returned byte at request `+18` and compares it with
`601F31FA`. A mismatch yields `6C17`. Thus the correct replies are
`11 + 01 = 12`, `01 + 01 = 02`. Zero transport errors are consistent
with both transfers. The wrong probe comparisons rejected each one.
No private timer sample was attempted. Probe 10 has the same error.

## 26. Ringprobe13 — payload-only checksums (2026-12-20)

[Camera procedure](../../docs/releases/e-p1-v2.7-ringprobe13-test.md) ·
[rebuild](../../docs/specs/issue-117-lens-ring-aperture.md#builds-reproduce-and-rebuild)

Feeding `12/02` to the pinned probe-12 simulator reproduced the
photograph's `C`, `ER CL 0 0`, `TX N 0 0`. The corrected build shares
`rotation.h` with the archived variant. Compared the decoded updaters:
only four bytes differ in block 0. `6F3349A0` and `6F3349C8` compare
with `12` instead of `73`, `6F3349B4` with `02` instead of `63`;
`6F33D0BD` is the label digit. Both inquiry gates, the emitted
commands, timer substitution and cleanup path are identical.

The variant-13 `fake7.S` submit stub now starts with header sum `61`
and executes the **stock** reset, descriptor length, accumulator,
increment and final byte instructions from §25.5. A simulated peer
echoes the result through the stock reply store/compare. The script
checks `12/02` directly in the descriptor and uses those bytes in the
success callbacks. It also injects the old `73/63` as negative cases.
The wire and lens remain simulated. A valid checksum cannot prove that
the lens enabled or removed channel 7.

Two independent builds matched; the simulator's control suffix,
`.ring`, state and both hooks matched the pin. Passed 16,087 scripted
operations, reached 249/249 measured C block entries and detected
15/15 builder mutations (five link failures). Read back the updater
after a read-only remount: sole file in `DCOLYMP`, matching the pin.

All 63 regression tests passed. Maximum CRAP was 28 in firmware
(`ring_sample`) and 22 in Python (`check_places`). `mutate_ring.py` with
two workers killed 615/617 valid mutations (99.7%, ten invalid).
Both survivors are equivalent on this target: both ABI assertions
hold, and neither shadow sentinel (0 or 1) is a printable glyph.
Separately, omitting the stock accumulator reset at `6F1DE4F6`
in the simulator copy failed operation 270 on the first set reply.

### 26.1 First camera window — 2026-12-20

[LCD photo](../../docs/releases/e-p1-v2.7-ringprobe13-test.md#camera-result--2026-12-20)
after rest instructions: state `8`, gate `0`, `ON OFF 12 02`,
`ER CL 0 0`, `TX N 80 80`, `+ - 1 0`, `ZE NA 0 7F`, `UP DN 1 0`,
`PN PX 20 0`, `CH 0`. Unlike probes 8 and 9, one accepted active
reply had bit 0 set and a nonzero signed halfword. `AK LN C7 23`
and `SW 0` describe only the last quiet frame. The aggregate does
not identify which frame had the +1 or what caused it. The owner
confirmed no ring contact. Repeat at rest. Do not map individual counts to
aperture steps on this evidence.

### 26.2 First turn attempt

[Second photo](../../docs/releases/e-p1-v2.7-ringprobe13-test.md#first-turn-attempt):
completed with the same apparent single +1 and 127 omissions. Owner
saw no counter advancing or apparent focus travel. `timer_page` stops
substitution at 128 active replies; `sample` in AFTER only checks
focus and field presence, and FINISHED cannot rearm on another mode
change. Even `ON` stays `12` after clear. Start the next turn in P
before selecting A and continue through cleanup to ensure overlap.
Neither the repeated +1 nor zero `CH` identifies the cause of the sample.

### 26.3 Sustained clockwise trial

[Third photo](../../docs/releases/e-p1-v2.7-ringprobe13-test.md#clockwise-from-p-through-a),
start turning in P before selecting A: state `8`, `ER CL 0 0`,
`TX N 80 80`, `+ - 1 50`, `PN PX 20 0`, `C6 = C0 = 061D`, `CH 0`.
The negative column is a **count of replies** (`0x50` = 80), not
the sum of their magnitudes or a number of aperture steps. The
hands-off and first-turn screens both had zero negative replies.
This is the first strong motion signal with stable focus telemetry.
Check the sign with reversed motion; confirm optical stability and
continued motion through clear separately from the LCD totals.

### 26.4 Sustained counterclockwise trial

[Fourth photo](../../docs/releases/e-p1-v2.7-ringprobe13-test.md#counterclockwise-from-p-through-a):
`8`, `12/02`, no errors, `TX N 80 80`, `+ - 3E 0`, `ZE NA 0 42`,
`PN PX 20 0`, `C6 = C0 = 0621`, `CH 0`. The 62 positive replies and
66 omissions account for all 128 active reads. With the same P → A
timing the dominant sign reversed. The original 17mm 1.1 can report
direction in plain S-AF without a measured focus change. The owner
confirmed sharpness throughout both turns. AF/MF controls remain open.

### 26.5 Stock dial count and step

Rechecked against E068 block 0 unpacked from the pinned stock image.
As in the [button/dial trace](../../docs/specs/issue-34-button-dial-combos.md),
`02030040/41` select channels, not directions. `6F35446B → 6F1C0F2E`
reads two halfwords under mutex 5, clears them and returns signed
`entry[+22] - entry[+20]`. Bare events cannot encode a ring step.

* `6F3BE890` may use an already active function rather than the A-mode
  assignment. `6F37AA6B → 6F37AADC` handles the resolved context.
  `6F37AB46` drains the count, `6F37AB53 → 6F37AF53` applies direction
  (setting 364 equal to 16 reverses functions 4 and 5).
* For function 4, descriptor `6F464628` has zero pointers at +12/+16.
  A positive adjusted count reaches `6F37AB7F → 6F394534` (next),
  negative `6F37ABA6 → 6F39445D` (previous). Both take the item in
  d0, frame `[d2,d3,a2,a3],92`; zero skips both. The common call is
  `6F37ABAE → 6F395584`. The sign selects a single branch, not a loop
  over the count. These are UI task observations, not authorization
  to call steppers from the lens callback or modify physical jog state.

## 27. Ringprobe14 — one aperture step (2026-12-20)

[Camera procedure](../../docs/releases/e-p1-v2.7-ringprobe14-test.md) ·
[rebuild](../../docs/specs/issue-117-lens-ring-aperture.md#builds-reproduce-and-rebuild)

The two owner-confirmed sharp turns permit a bounded aperture trial.
Keep the original 17mm 1.1 gates and transport. Only after a successful
clear and all 32 quiet post-clear replies does the live-view task
consider the totals. Require ≥8 signed replies in one direction and
≤1 in the other. This accepts both photographed turns and rejects
the hands-off +1, a single large jump, or a mixed turn. This is a
one-step test per boot, not a calibration of steps per degree.

* `6F1C0E4F` registers the full dial event at row +24. Require
  `601E5994 == 02030040` and a nonzero queue at `601E5988`. Use
  the 12-byte envelope from `6F1C1170`, service `6F1A04C5`, timeout
  field zero instead of -1. Request `04020060`, the event used by
  `6F3BE96D` after a dial change. No write to physical counters.
* Replace only the handler pointer at `6F4B3BE4` in that shooting
  record. The UI claims a pending direction once, rechecks state,
  context (`6023FDCC`, getter `6F37A216`, idle 2000 or item 4),
  registration, gates, lens identity and focus. The request expires
  after eight more live-view passes or on interruption. An ordinary
  matching UI event may consume it before the sender resumes.
* Clockwise requests `6F394534(4)`, counterclockwise `6F39445D(4)`;
  follow either with `6F395584(4)` per §26.5. Always continue to
  `6F3C0063`, including normal events without a request. `AV RC`
  shows ticket state and the stepper return. Queue delivery, actual
  aperture direction, refresh and EXIF require hardware observations.

Rebuilt the spec identically; probe 13 also reproduced byte-for-byte.
200 ops, 27,932 changed stock bytes. Verified the decoded handler
record and eight linked transfers, simulator control suffix, `.ring`,
state and three hooks against the updater. Passed 20,363 operations
including real hook dispatch with fake queue and UI calls. Reached
283/283 measured C block entries; maximum CRAP 30 (`ring_sample`). Detected
17/17 builder mutations (seven link failures). Replaced verified
probe 13, remounted read-only, verified the sole `DCOLYMP` file
against the pin and ejected.

All 65 regressions passed. Python CRAP peaked at 22 (`check_places`).
Two-worker firmware mutation: 679/683 valid killed (99.4%, nine
invalid). Four equivalents for this build: both ABI predicates hold;
0 and 1 both invalidate a printable shadow cell; changing the `W1 P1`
row to 8 or 10 produced byte-identical preprocessed source because
the aperture build selects `AV RC` instead.

### 27.1 Hands-off camera check

[First photo](../../docs/releases/e-p1-v2.7-ringprobe14-test.md#camera-results--2026-12-20):
state `8`, no errors or recorded focus change, 128 accepted active
replies, one +1 and 127 omissions, then 32 quiet replies. `AV RC 0 0`
confirms no request. The f/2.8 display is the baseline for the first
clockwise turn. No evidence of UI dispatch is expected at rest.

### 27.2 Clockwise camera check and event routing

`+ - 1 4F`, `ZE NA 0 30`, `PN PX 20 0`, no transport errors or
recorded focus change. This meets NEXT's threshold. The display is
still f/2.8. The close-up shows `AV RC 7 0`: `av_expire` ran, not
a reported step. It combines the eighth LV pass and `!continuing()`.
The later live C6 differs from C0; CH only counts sample mismatches
and cannot establish when that happened.

Rechecked the path on E068. `6F3543F2` passes queue `221816D4` to
`6F1C0F0A` (entry +12), then `6F354407 → 6F1C0E4F` registers the
event at +24. `6F34A98C` uses the same queue (`6F34A9D3`), taking
the event from message +4. `6F3C114C` calls that receiver when no
event is pending. `6F3C118B` supplies `6F4B3BDC` to `6F3D8069`,
which scans 16-byte entries and for type 1 calls the pointer at +8
via `6F3D80E3`. This verifies the slot statically, not whether the
camera was in that particular loop or consumed the ticket in time.

## 28. Ringprobe15 — shooting UI receive (2026-12-20)

[Camera procedure](../../docs/releases/e-p1-v2.7-ringprobe15-test.md) ·
[rebuild](../../docs/specs/issue-117-lens-ring-aperture.md#builds-reproduce-and-rebuild)

Probe 14's `AV 7` can't distinguish a late wake from an interruption.
Keep the same motion threshold, queue envelope, lens checks, cleanup
and item-4 calls. Move the check earlier and give the wake 16 LV passes.
This tests delivery; it doesn't establish that a filter dropped the
previous event.

* `6F34A98C` merges the internal queue and blocking receive paths.
  Both reach `6F34AA94` with the event at `(52,sp)` and payload
  already copied to `6023CD80`. Detour just the five-byte call at
  `6F34AA96`. For `04020060` read the receiver's caller at `(84,sp)`.
  Re-load the event, replay `6F34AAD5 [d2],8` and resume at `6F34AA9B`
  for the optional `6F34B0A4` filter. The probe-14 table slot is stock.
* Only `6F3C114C → 6F34A98C` (return `6F3C1153`) may step, and only
  after claiming a pending ticket and passing the fresh checks. The
  half-press call at `6F3C192D` returns to `6F3C1934` and is rejected.
  Any matching event can carry the pending ticket; no physical jog
  counts are touched. `UI CT` records caller and current item, `AG C0`
  the age and starting focus. `AV 7/9/A/B` separate deadline, other
  receiver, changed focus and other loss of eligibility.
* Simulator: execute both E068 CALLs, stock receive from a stubbed
  internal queue, detour, normalizer, filter and return. Verify the
  event and payload, a remapping filter, delayed and duplicate delivery,
  both step directions, foreign caller, expiry and transient focus loss.
  OS scheduling and item calls are simulated. 20,713 operations passed;
  a 20,760-operation extension injected UI preemption during LV expiry
  to check the second pending-ticket read. Reached 293/293 measured C
  block entries and 8/8 assembly entries, maximum firmware CRAP 30.

200 ops, 28,028 changed stock bytes. Reproduced probes 14 and 15
byte-for-byte. Matched simulator control suffix, `.ring`, state and
three hooks to the decoded updater. Verified nine linked transfers
and the original UI record. Detected 20/20 builder mutations (eight
link failures). Replaced verified probe 14 on the card, remounted
read-only, verified the sole updater against the pin and ejected.

The final 20,771-operation script also checks an ordinary dial event
and the displaced normalizer's `F0800123 → F0800000` transformation,
including the low half stored at `6023CD7C`. Both pinned variants
passed the focused simulator and rebuild tests.

### 28.1 Hands-off camera check

[First photo](../../docs/releases/e-p1-v2.7-ringprobe15-test.md#camera-results--2026-12-20):
state `8`, f/2.8, one +1, 127 omissions, 32 quiet replies and no
errors. `C6 = C0 = 04F1`, `CH 0`. No request (`AV RC 0 0`), no
receiver recorded (`UI CT 0 0`), `AG 0`.

### 28.2 Clockwise camera check

`AV RC 9 0`, `UI CT 6F3BA231 7D0`, `AG 0`. The 62 negative replies,
one positive and 65 omissions qualified. The wake reached the UI
before the next LV pass, idle item 2000. The caller comparison alone
refused the step. No transport error, CH 0, still f/2.8.

`6F3BA22A` is the unique E068 receiver call returning to `6F3BA231`.
This corrects the assumption that this camera was waiting at `6F3C114C`.
The observed loop installs `6F4B18A0` at `6F3BA0AB`, passes non-key
`04020060` through `6F3BAD05`, gets its active table from `6F3BA35A`
at `6F3BA2B9` and dispatches at `6F3BA2C3`. Default `6F4B1988` has
the wake handler `6F3C984F`, not probe 14's `6F3C0063`. Its dial
entries start at `6F4B1C68`, route through `6F3C63B8` and use the
same current-item getter, `6F3C6580 → 6F3B9042` and `6F37AA6B`.
Other tables can share this receiver; check the default table too.

## 29. Ringprobe16 — observed shooting loop (2026-12-20)

[Camera procedure](../../docs/releases/e-p1-v2.7-ringprobe16-test.md) ·
[rebuild](../../docs/specs/issue-117-lens-ring-aperture.md#builds-reproduce-and-rebuild)

Accept only `6F3BA231`. After checking item and dial registration,
call `6F3BA35A,[],4` exactly as at `6F3BA2B9`. The selector returns
the active table in `a0`. Require `6F4B1988`; report any other table
as `AV C` with the pointer in `RC`. Recheck eligibility, focus and
deadline after selection. No changes to the subscription or thresholds.

The simulator executes the observed CALL, both prior CALLs and the
stock selector's two early returns, with stubbed settings, scheduling
and steppers. The recorded 1 positive / 62 negative case requests one
item-4 next step on the default table and none on `6F4B2BF8`. The
previous caller and half-press loop cannot step. 20,987 operations
passed. Real exposure and sharpness still need the camera check.

Reproduced both pinned specs. 200 ops, 28,073 changed stock bytes,
28,081 changed updater bytes. Matched the control suffix, `.ring`,
state and three hooks to the decoded updater. Verified ten linked
transfers and stock selector, UI and dial records. Replaced verified
probe 15, remounted read-only, verified the sole updater and ejected.

Reached 305/305 measured block entries (including nine assembly
entries); maximum firmware CRAP 30, `av_receive` 11. Focused probe
16 mutations: 39/39 receiver C and 10/10 assembly killed, 21/21
builder changes detected (eight failed to link). For probe 15 the
shared receiver had 35/38 killed; the three survivors are in the
probe-16-only table check and preprocess identically on 15.

### 29.1 Hands-off camera check

[LCD](../../docs/releases/e-p1-v2.7-ringprobe16-test.md#camera-results--2026-12-20):
state `8`, one +1 and 127 omissions, 32 quiet replies after clear,
no errors. `C6 = C0 = 0513`, `CH 0`. No aperture request or receiver
recorded, f/2.8 displayed.

### 29.2 Clockwise camera check

[Native display](../../docs/releases/e-p1-v2.7-ringprobe16-test.md#camera-results--2026-12-20):
**f/2.8 → f/3.2**. Of 128 reads, one was positive, 53 negative
and 74 absent. Clear acknowledged, 32 quiet replies, no errors.
`UI CT 6F3BA231 7D0`, `AG 0`, `AV RC 3 0`: the observed caller
passed the table guard and called next for item 4 before the next
LV pass. On this setup clockwise selects a smaller aperture.
`C6 = C0`, `CH 0` document sampled stability; the LCD alone cannot
establish sharpness throughout the turn or the recorded exposure.

### 29.3 Counterclockwise camera check

[Native display](../../docs/releases/e-p1-v2.7-ringprobe16-test.md#camera-results--2026-12-20):
**f/3.2 → f/2.8** on the following boot. Positive replies only,
clean teardown, `C6 = C0 = 045C`, `CH 0`. `AV RC 4 0` confirms
previous for item 4, again at `6F3BA231` with item `7D0` and age
zero. The owner independently confirmed “images stayed focused”
throughout both turns on the original 17mm 1.1. Both steps occurred
after clear, on separate boots; these trials
do not measure continuous adjustment during a turn.

`PC200883.JPG` and `.ORF` each record 17mm, f/3.2 and 1/80 s. The
preceding f/2.8 pair is from the 45mm and cannot verify the reverse.

## 30. Ringprobe17 — repeated windows (2026-12-20)

[Rebuild](../../docs/specs/issue-117-lens-ring-aperture.md#builds-reproduce-and-rebuild).
Bench only. Recheck both pages after four eligible live-view passes,
retaining the serial and initial focus. At most eight complete windows;
no restart during UI ownership, after nonzero RC, failure or interruption.
Every step still waits for clear and 32 quiet replies. The simulator
completed three next and two previous steps in one boot including idle
windows and duplicate wake events. The separate fault script exercises
transport, identity and UI interruption. All 321 measured block entries
reached, maximum firmware CRAP 30. Both variants 16 and 17 reproduced.
Superseded for the camera test: the owner wants steps during rotation.

Bench verification at `8725359`: 17,468 session operations, 16,908
fault operations. 76/76 targeted C mutations and 16/16 builder
changes detected (five link failures); maximum Python CRAP 27.31.

## 31. Ringprobe18 — live steps (2026-12-20)

[Camera procedure](../../docs/releases/e-p1-v2.7-ringprobe18-test.md) ·
[rebuild](../../docs/specs/issue-117-lens-ring-aperture.md#builds-reproduce-and-rebuild)

One gated subscription. While READY, the live-view task tracks changes
in the positive and negative reply counts. Eight same-sign replies qualify;
a quiet or mixed LV pass discards partial motion, reversal starts fresh.
Spend the full run on one wake, with at least four LV passes between
requests. No magnitude multiplier or stored backlog. Clockwise (negative)
requests next, counterclockwise (positive) previous. The serial task
only collects samples. The shooting UI retains probe 16's caller,
table, context, registration, eligibility and focus checks.

A wake expires at age two LV passes. After the table check reject
opposite motion, over four more samples, an ended window or latched
stop. The UI owns the request while claimed. Stop the trial on UI
failure, nonzero return or 12 successful calls. Bound the session at
1,024 active reads and 1,024 LV passes; clear on the original lens,
observe 32 quiet reads on normal completion. No step at teardown.

Initial simulator scripts passed 11,582 live and 17,102 fault operations.
Measured two next and one previous call before clear, duplicates,
rate limiting, reversal, stale delivery, AF and teardown. A simulated
stepper cannot prove real-time response on camera. Reproduced spec,
200 ops, 28,568 changed stock bytes, 28,576 changed updater bytes.
Matched both simulations' control suffix, `.ring`, state and three
hooks against the decoded updater and verified 27 linked transfers.
Replaced verified probe 16, remounted read-only and verified the sole
updater before ejecting.

The extended scripts ran 12,698 live and 17,173 fault operations,
including exactly seven fresh replies after a step, UI ownership
during table lookup and cutoff during delivery. Reached 330/330
measured block entries. Maximum firmware CRAP 28, Python 27.31.
Scoped mutations: 74/77 C killed after the seven-reply boundary
test (12/12 in the focused cooldown rerun). The three survivors
preprocess identically: two row changes in the probe 17-only `CW CC`
branch and deletion of the non-live `BLOCKED` assignment. Detected
16/16 builder changes (five link failures). The historical guard
needs its original inline layout to reproduce probes 12–17; all
seven pinned op lists matched and 4/4 guard mutations were caught.

### 31.1 First camera report

The aperture reached f/4 and reportedly stayed there after reflashing.
The later pre-power-off LCD shows `9`, `TX N 3F 3F`, one isolated
+1 and 62 omissions. `AV 0`, `AT 0`, `CW CC 0 0`: no wake requested.
`OFF 02` and zero errors indicate acknowledged cleanup, with no
post-clear window on interruption. Neither the 1,024-read ceiling
nor the 12-step cap was reached. Live `C6 053C` versus initial
`C0 053A` is consistent with a guard trip but doesn't date the
change. `CH 0` counts differences in accepted frames only; a live
eligibility check can stop the session before `sample` is called.

The owner [confirmed normal aperture dial operation](../../docs/releases/e-p1-v2.7-ringprobe18-test.md#camera-results--2026-12-20).
`ring_sample` waits for idle P before arming. `FINISHED` and `INTERRUPTED`
cannot rearm on this build; neither restores the initial aperture.
A fresh boot in P is enough to retry the live reversal.

### 31.2 Clockwise retry

The owner reported that the f-number rose to f/3.5 on the retry.
From the requested f/2.8 start, that would span two third-stop steps
via f/3.2. The starting value, step count and timing are unverified;
the earlier `CW CC 0 0` display belongs to a different session.

The owner confirmed stop response and stationary focus. Turning again
after a pause, without rebooting, failed to change aperture. The
owner also confirmed anticlockwise operation, and said the ring
stops responding once the numbers settle. A frozen read count
suggests sampling has stopped.

The [endpoint LCD](../../docs/releases/e-p1-v2.7-ringprobe18-test.md#camera-results--2026-12-20)
shows A f/2.8, `CW CC 4 6`, `AV RC 7 0`, `TX N 228 228`, `AT 227`,
`CH 0`, `ER CL 0 0`, `ON OFF 12 02`, state `9`. The last request
timed out after two LV passes. Probe 18 treated `EXPIRED` like a
failed send and stopped sampling. It had reached neither cap.

## 32. Ringprobe19 — resume after a pause (2026-12-20)

[Camera procedure](../../docs/releases/e-p1-v2.7-ringprobe19-test.md) ·
[rebuild](../../docs/specs/issue-117-lens-ring-aperture.md#builds-reproduce-and-rebuild)

Keep the two-pass deadline and the UI's final freshness check.
On `EXPIRED` count the drop, forget both counters' pending motion
and retire the ticket. The event carries no direction. A late wake
without a new ticket cannot step; a new ticket requires eight fresh
like-signed replies. UI failure, a nonzero step result, focus change,
loss of eligibility or identity still stop the session.

Allow two quiet LV passes within a slow turn. A longer gap breaks
a partial run. After 12 requests require eight quiet passes before
the next burst. No step is posted on a quiet pass. Limit the session
to 48 successful calls. Reuse the probe 17 clean renewal path for
up to four windows, retaining original serial, focus, step and drop
counts. Only a completed clear, 32 quiet replies, no unresolved UI
work and four further eligible passes permit a new inquiry. Recheck
both pages. No automatic restart after interruption.

Reproduced the pinned spec: 200 ops, 29,025 changed stock bytes,
29,033 updater bytes. Matched the production link and both simulator
control suffixes, state, `.ring` and three hooks to the decoded image;
verified 29 linked transfers. Simulated the photographed timeout,
a late wake, new motion in both directions, clean renewals and faults.
Replaced the verified probe 18 updater on the original card, remounted
read-only and checked the sole 24,182,848-byte updater against the
probe 19 pin before ejecting.

The 264-byte state and 299-byte shadow leave 13 bytes in the
reserved RAM span. The 48 selected regression checks passed;
probes 12–18 still link to their pinned operations. The extended
live and fault scripts cover 12,051 and 17,528 operations. Python
CRAP peaked at 27.31 (`check_places`). Detected all 16 builder
changes, including five link failures. Reached 357/357 measured
block entries; peak preprocessed C CRAP 27 (`ring_sample`).
Scoped C mutations: 141/146 killed (96.6%) after checking the
negative counter immediately on expiry (5/5 expiry rerun). All
five survivors change the old probe 18 quiet-pass condition; the
preprocessor excludes that branch from probe 19, verified by
comparing each preprocessed mutant to the original.

### 32.1 Camera result

[Pause and restart passed](../../docs/releases/e-p1-v2.7-ringprobe19-test.md#camera-results--2026-12-20).
`CW CC 8 4`, f/4.5, matching focus and `CH 0`. `DR 0` means actual
timeout recovery remains a bench result. The camera cleared before
window completion with `TX N 3BE 3BE`, `WN RS 0 0`, `AV RC 4 0`.
All reads were accepted. A status-bit rejection would have advanced
TX but not N. The 1,024-pass limit is the likely explanation: it
includes setup and post-clear processing in the same budget as
1,024 reads. Reproduced the endpoint with 958 timer responses
and 1,024 LV passes on the pinned code (7,030 operations).

## 33. Ringprobe20 — window timing (2026-12-20)

[Camera procedure](../../docs/releases/e-p1-v2.7-ringprobe20-test.md) ·
[rebuild](../../docs/specs/issue-117-lens-ring-aperture.md#builds-reproduce-and-rebuild)

Allow 1,536 LV passes per 1,024-read window. Only three patch bytes
differ from probe 19: `6F334645` raises the comparison immediate
from 1023 to 1535 and `6F33D0BC–BD` changes the label. At the
inferred rate of 958 reads per 1,024 passes, 1,056 active plus
confirmation reads would need about 1,129 passes. The timing script
interleaves reads and display updates up to the old cutoff, steps
clockwise after that point, completes the clear and 32 quiet replies,
rechecks both pages, steps anticlockwise and interrupts with AF.

8,511 timing, 12,350 live and 17,528 fault operations passed. Matched
all three linked control suffixes, state, `.ring` and three hooks to
the decoded updater. Reproduced the pinned 200-op spec; 29,025
changed stock bytes, 29,033 updater bytes. Replaced verified probe 19,
remounted read-only, verified the sole 24,182,848-byte updater by
SHA-256 and ejected.

40 selected regression tests passed, including the timing comparison
on both pinned builds. Reached 357/357 measured block entries. Killed
15/15 timing and renewal mutants and detected 16/16 builder changes
(five link failures). No survivors. Maximum CRAP: firmware 27
(`ring_sample`), Python 27.31 (`check_places`).

### 33.1 Camera result

[Renewal passed](../../docs/releases/e-p1-v2.7-ringprobe20-test.md#camera-results--2026-12-20).
`WN 1` proves one complete clear and post-clear observation. `restart`
resets `ticket`, `posted` and sample counts but retains the successful
call counts. Thus `AT 22C`, `AV RC 4 0`, `N 22D` identify a successful
anticlockwise call in the second window. `CW CC 16 1A` sums to
`0x30`, the 48-call limit in `live_tick`. End state `9`, `OFF 02`,
no errors or drops, `C6 = C0 = 04FE`, `CH 0`, native A f/2.2.
The owner reported sleep after this stop and confirmed normal wake,
near and distant S-AF and aperture dial operation. No evidence here about
sleep while subscribed, or whether ring activity resets the stock
inactivity timer.

## 34. Ringprobe21 — beyond 48 steps (2026-12-20)

[Camera procedure](../../docs/releases/e-p1-v2.7-ringprobe21-test.md) ·
[rebuild](../../docs/specs/issue-117-lens-ring-aperture.md#builds-reproduce-and-rebuild)

`SESSION_LIMIT 0` disables the cumulative check in both `live_tick`
and `repeat_window`. Keep four windows, the 12-request burst limit,
fresh motion, UI expiry, the original serial and focus, and all clear
and renewal checks. This probe still stops on interruption.

In simulation, 22 clockwise and 26 anticlockwise calls across two
windows reproduced the previous camera totals. After a pause, steps
49 and 50 ran in opposite directions. The third window accepted
step 51 and then cleared on an AF gate. The fixture exercises real
UI receive and selector code with fake scheduling and stepper calls.
13,976 live, 8,511 timing and 17,528 fault operations passed.
Reproduced the pinned 200-op spec; 28,989 changed stock bytes,
28,997 updater bytes. Verified both production and simulator
control sections against the decoded updater and 29 linked transfers.
Reached 354/354 measured block entries. Firmware CRAP peaked at 27.
Killed 61/61 scoped C mutants, including separate reversions of
each cutoff, and detected 16/16 builder changes (five link failures).
Replaced verified probe 20 on the card, remounted read-only and
verified the sole 24,182,848-byte updater against the probe 21
SHA-256 pin before ejecting.
All 47 selected regression checks passed. Maximum Python CRAP was
27.31 (`check_places`); no measured function exceeded 30.

### 34.1 Camera setup

The [first photo](../../docs/releases/e-p1-v2.7-ringprobe21-test.md#camera-observations--2026-12-20)
shows state `0` (`WAIT_P`) with S-AF+MF. The owner saw `C6` change
with optical focus. `ring_draw` reads `C6` even before activation;
`idle()` excludes the combined mode. Check `F` in P, then `7` in A
before testing the aperture assignment in plain S-AF.

### 34.2 Interruption

On retry `WN RS 0 2` preceded the first renewal. `CW CC A 11` is
27 calls. The owner may have touched the shutter. `C6 04E3` is the
live reading; `C0 04E6` was latched at setup. `CH 0` does not exclude
a change in the last reply: `timer_result` checks `continuing()`
before `sample`, then the stock parser can update C6. In 2,058
simulator operations on pinned 21, separately injecting E70, E74,
TakeFcs +6, A4 bit 28, shooting mode or focus mode during an
outstanding read reproduced `9`, `RS 2`, `CH 0`, acknowledged clear
and the different live focus. The photo does not distinguish them.
The owner next reported normal control while awake, followed by `9`
when the sleep timer kicked in. No count or gate photo for that run.

## 35. Ringprobe22 — manual restart (2026-12-20)

[Camera procedure and gate codes](../../docs/releases/e-p1-v2.7-ringprobe22-test.md) ·
[rebuild](../../docs/specs/issue-117-lens-ring-aperture.md#builds-reproduce-and-rebuild)

The first failed predicate is recorded with the current cached focus.
For an in-flight validated reply rejected on stop, record its focus
and flags separately. The live focus remains visible after the stock
parser runs. `FG` identifies the check, not the cause: a half-press
to wake the camera may be the first visible interruption.

Only a completed fourth window or an interruption from live view,
AF/release or leaving A can begin another trial. Require matching
enable/clear replies, no transport, sample or UI failure, no rejected
lens fault, the same serial, 12 idle P passes and 12 eligible A
passes. A deliberate restart captures focus anew after P autofocus
and clears the session counters. Both private capability pages must
pass again. Within a session, automatic renewal retains the original
focus and serial. Sleep alone cannot clear a stop.

Simulated live-view loss during an outstanding read, wake with AF,
a short P visit, an interrupted P dwell, refocus in P, fresh A
inquiry and a successful reverse step. Also exercised a second
restart, the fourth-window boundary, changed serial, bad page,
unsafe tickets and failed cleanup. State 276 bytes and shadow 299
fit the reserved 576 bytes. Matched the four simulator scripts and
production sections to the decoded updater; checked 37 linked
transfers. Reproduced the 200-op spec (29,524 changed stock bytes,
29,532 updater bytes).

The initial bench link (`928e065`) checked the fourth window twice
and bypassed ticket expiry at that boundary. The card build processes
expiry before the single window check. Passed 13,494 restart, 14,108
live, 17,741 fault and 8,514 timing operations. Replaced verified
probe 21, remounted read-only and checked the only 24,182,848-byte
updater against the final pin before ejecting.

Nine final regression checks passed, including rebuilding the older
repeat-window pins. All 407 measured block entries were reached.
Firmware CRAP peaked at 28 (`ring_sample`), Python at 27.31
(`check_places`). Detected 16/16 builder changes (five link failures).
Killed 179/181 scoped firmware mutations (98.9%), including simulated
link, class and maker changes between the two identity reads. The
two survivors replace 1 with 2 in `st.stop` or `st.rejected`; all
readers test zero versus nonzero, so both are equivalent.

### 35.1 Sleep observation

[Wake photo](../../docs/releases/e-p1-v2.7-ringprobe22-test.md#camera-observations--2026-12-20):
`FG 2` is the live-view check. `FS = C0 = 035D` at stop, `CH 0`.
`OFF 02`, no errors and no pending ticket. The photo shows A, where
`9` persists by design. Replayed the second-window stop on pinned
22 (3,176 operations, middle reads fast-forwarded). With stable lens
identity, a different focus after wake still permits P → `F`, A → `7`.
A one-pass loss of link, class or serial after clear while live view
is off latches `st.lost` in `wait_for_p` before its idle check. Each
case looks identical in A but stays at `9` in P. This is a simulator
finding, not an observed loss of identity on the camera.

**Camera pass:** the owner confirmed `9` → `F` in P, then `7` in A
and aperture control in both directions without cycling power. The
camera therefore took the restart path in this trial. The gesture
is still required after sleep. [Normal capture and release](../../docs/releases/e-p1-v2.7-ringprobe22-test.md#follow-up-normal-shooting)
is a separate test.

### 35.2 Capture observation

The [post-shot LCD](../../docs/releases/e-p1-v2.7-ringprobe22-test.md#follow-up-normal-shooting)
shows A, f/2.8, `9`, `TX N 119 119`, `WN RS 0 2`, `FG FS 9 0287`,
`C0 0287`, `C6 CH 04DE 0`, `OFF 02`, no errors. Release execution
(`6023EC76`) failed first. The later focus is consistent with AF;
the screen cannot date that change more precisely. A 315-operation
replay on pinned 22 stayed at `9` for 100 eligible A passes after
clear, even with both shutter contacts released.

## 36. Ringprobe23 — return after release (2026-12-20)

[Camera procedure](../../docs/releases/e-p1-v2.7-ringprobe23-test.md) ·
[rebuild](../../docs/specs/issue-117-lens-ring-aperture.md#builds-reproduce-and-rebuild)

The E068 key descriptors at `6F2DC4F8` and `6F2DC504` point to
`6F2DC2F8` and `6F2DC358`. Key `100` is index 1 and `101` index 0,
both type 2, polarity 0. The scanner stores the levels before posting
events (`6F1C1EDD`–`6F1C1EF5`). At `6F1C1FE5`, equality with polarity
produces a press (`02000000` OR key); inequality produces release
(`02010000` OR key). Thus `(601E5D5C & 2) | (601E5D48 & 1)` using
byte loads should be `3` with both contacts up. This reads physical
state, before any logical override. `KY ST` displays levels and stable
passes while interrupted at gate 9. Confirm on the body.

Only a first stop from READY on release execution with `FS = C0`
opens the automatic path. After the acknowledged clear, allow up
to 240 LV passes. Require the original identity and serial, no rejected
frame, sample change, error or unresolved UI request. Check A, plain
S-AF and cached fault bits even during release. Busy AF, live-view
interruption, held switches, wrong context, missing dial registration
or missing queue prevent the stable count from advancing. Require
16 consecutive eligible passes at one focus value, then use that
post-AF baseline, discard pending motion and read both pages anew.
Keep completed-window and successful step counts. A first stop on
sleep is still manual. Reuse the two magnitude counters; state and
shadow remain 276 + 299 of 576 bytes.

Bench build `73407de` passed the repeated-shot sequence but a second
press after inquiry, before the AF/release cells changed, allowed
enable and a step (692 operations). Check both physical keys again
at non-clear dispatch and in the UI freshness check. The clear must
remain possible while the shutter is held.

Final simulation: 11,725 capture, 13,646 manual restart, 14,284 live,
18,025 fault and 8,518 timing operations. Includes the photographed
stop counters, contact bounce, changing focus, an outstanding UI
wake, repeated shots, both directions and a second press during
recheck. The scanner inputs, scheduling, lens and item calls are
simulated. Matched nine production sections to the decoded updater,
all five scripts' control sections to the pin and checked 119 direct
transfers, including 24 stock targets. Independent rebuild matched
all 200 ops (29,839 changed stock bytes; 29,847 updater bytes).

Reached 439/439 measured compiled entries. Maximum firmware CRAP 29
(`ring_sample`). Killed 133/136 active scoped mutations (97.8%).
The three equivalent survivors change 1 to 2 in `st.stop` or in
either true return of `resume_release`; all consumers test nonzero.
Excluded one deletion of `st.down` compiled out in 23. Detected all
16 builder changes including five link failures. All 37 selected
regressions passed, including the earlier pinned sites. Maximum Python
CRAP 24.78 (`check_places`, combined line and branch coverage).

### 36.1 Camera observation (2026-12-22)

[LCD in A at f/2.5](../../docs/releases/e-p1-v2.7-ringprobe23-test.md#camera-observation--2026-12-22):
the owner saw a brief `E` and otherwise `7`. `WN RS 1 0`, `CH 0`,
`ER CL 0 0`, `CW CC 3 4`. `E` (AFTER) requires an acknowledged
clear at 1,024 reads without a stop. `WN 1` confirms a completed
window. A release restart clears the gate and reason, retains the
step counts and does not increment `WN`. The next discriminating
observation is fresh aperture movement after capture while still in A.

The owner then reported `9` on half-press. This is the state, not
the gate. `FG 7` or `8` first would stay interrupted even after the
button comes up; only `FG 9` can set `release_wait`. Record the
post-release screen before attributing this to a specific check.

Later LCD at f/2.8 after a brief back-and-forth turn of the lens ring: `8`,
`WN RS 4 0`, `TX N 400 400`, `PN PX 20 0`, `ON OFF 12 02`,
`ER CL 0 0`, `CH 0`. The last window accepted all 1,024 reads
and 32 quiet post-clear replies. `repeat_window` now waits for P.
The owner confirmed the turn was the lens ring, not the mode dial.
Rotation cannot itself leave `INTERRUPTED`. If continuously in A,
the camera must have resumed to reach this endpoint from `9`.

**Isolated half-press passed:** the owner confirmed `7 → 9 → 7`
in A with no picture taken and no intervening dial or ring movement.
The automatic path therefore works for a half-press alone. Release
execution (`FG 9`) should not be treated as proof of a saved image.

**Two-shot recovery passed:** the owner confirmed aperture control in
both directions after each of two photographs without leaving A on
the original 17mm f/1.8 firmware 1.1. This establishes usable control
after capture. It does not identify the first gate on each shot or
measure recovery latency. Clean completion at `WN 4` and sleep still
require the deliberate P → A gesture.

### 36.2 Long sleep on probe 23 (2026-12-22)

[LCD after waking](../../docs/releases/e-p1-v2.7-ringprobe23-test.md#camera-observation--2026-12-22):
A, f/4.5, `9`, `TX N 184 184`, `WN RS 3 2`, `FG FS 2 0745`,
`C0 0745`, `CH 0`, `OFF 02`, no errors. Live view was the first
failed check, as in the shorter sleep on 22. The owner confirmed
P → A restored `7`.

## 37. Ringprobe24 — continuous renewal and wake (2026-12-22)

[Camera procedure](../../docs/releases/e-p1-v2.7-ringprobe24-test.md) ·
[rebuild](../../docs/specs/issue-117-lens-ring-aperture.md#builds-reproduce-and-rebuild)

`REPEAT_WINDOWS 0` removes the four-window cutoff. Each window keeps
its 1,024-read and 1,536-pass limits, acknowledged clear, 32 quiet
replies and fresh capability pages. `WN` is diagnostic only.

A first stop on `FG 2` (live view) from READY with `FS = C0` now also
opens the automatic path. Loss of live view does not identify sleep,
so wait for the half-only contact (`KY 1`) with live view back, then
apply the probe 23 release checks and 16 stable passes. The 240-pass
budget only runs while live view is up. While waiting, row 10 shows
`KY WT` (contacts, passes left), then `KY ST`. Identity loss, an
error, a pending UI ticket, a rejected frame or leaving A cancels it;
P → A remains where cleanup allows. A lens record that drops out
during sleep still latches `st.lost` and needs a power cycle. Neither
camera sleep so far showed that. Split the old 32-bit wait counter
into two halves: state and shadow stay at 276 + 299 of 576 bytes.

Final simulation: 11,046 wake, 11,725 capture, 10,378 live, 8,374
restart, 8,518 timing and 18,025 fault operations. Replayed the
photographed counters, 480 passes asleep, contact before live view,
full-press only, budget expiry and nine renewals in a row. Quiet
middle reads are fast-forwarded; sleep itself, the scanner and the
lens are simulated. Matched nine sections to the decoded updater and
all six scripts to the pin; checked 120 direct transfers including
24 stock targets. Independent rebuild matched all 200 ops (29,932
changed stock bytes; 29,940 updater bytes).

Reached 452/452 measured compiled entries. Maximum firmware CRAP 29
(`ring_sample`), Python 24.78 (`check_places`). Killed 51/52 scoped
mutations (98.1%) across the scripts. The survivor returns 2 instead
of 1 from `resume_release`; the caller tests nonzero, so it is
equivalent. Detected all 16 builder changes including five link
failures. Passed 36 selected regressions, then the seven probe 24
cases again after the last test additions.

## 38. 45mm and 25mm: no stationary direction signal found (2026-12-22)

Static only. No camera or lens commands sent. Same official images as
§22 and §25.4 (hashes rechecked), 45mm v1.2 and 25mm v1.1. Decoded
with `experiments/2026-11-15-lens-17mm/r32c.py` from `EPM2Mod`
instead of by hand. A linear sweep leaves about 140 (45mm) and 260
(25mm) undecoded points and cannot exclude indirect access or code
outside the images. The 45mm image matches the 1.2 shown for the
owner's lens; the owner's 25mm version is not known.

**45mm**

* `D989–D9B2` reads and clears the count at `01A0`. The sign goes to
  a stack byte `[FB-1]` and the magnitude to R0. Neither is stored.
  They only alter the focus target `3CE8`. `D9C9` sets the activity
  bit `33B6.0` before the checks that can skip the move (`3EA2`,
  `3EA7.6`, travel limits). So the lens can report "turned" without
  moving, but not which way.
* No direct instruction sets `3EA7.6`. The limits `33BC/33BE` load
  from lens storage at `BBC0/BBCB`, not from a body command.
* The normal reads (`7134` dispatch: `C0–C3`, `81 E4`) return status,
  constants or stored tables. None found returns `01A0` or arbitrary
  RAM. `C1 FA` (`7824 → F36C`) computes from a table; it is not a
  memory read.
* The sensor starts only from `60 80` mode 6 (`5524`) or `A0 B0`
  (`66C9`), both the MF routine that drives focus.
* The diagnostic read (`1055C`) is reached by `90`-framed bytes from
  a second serial receiver (`02EE`, `7AE4`), or from a loop at `6154`
  that blocks until `90 91 00 00`. That loop belongs with the
  `90 91 43 4B` entry sequence. Inferred service use. Normal focus
  and aperture commands are not handled there. Do not send either.

**25mm**

* It does answer `C1 02 00 00` (`3C77 → 4FFC`): one word, `01000000`.
  The E-M1 uses bit 24 for MTF data (§40.1). The dial bit 0 is clear.
* Its private status word (`1F20–1F23`, copied at `401E`) is only
  ever written as zero in the decoded code.
* `9AB4` handles the ring like the 45mm: count to `1C1E`, sign picks
  the drive direction, then `1C1E` is cleared. No reply returns it.

**Consequence.** The probe 13–24 method needs private word bit 0 and
cannot work on these two lenses. With unmodified lens firmware, the
only direction signal found is focus movement in MF ring mode. That
needs the owner to revisit the 2026-12-10 decision against moving
focus. Neither current probe enables anything on these lenses: the
exact 17mm identity check must pass first.

## 39. Second 45/25mm pass and the read-only probe (2026-12-22)

Same images and decoder as §38. Checked the handlers the first pass
did not cover, and whether the sensor could be reached indirectly.

* The 45mm's `B2` replies (`6844–701D`) are AF adjustment operations.
  They drive the motor and report `39F4` (focus position) afterwards.
  None returns the ring count.
* A sweep of every decoded instruction for an immediate or pointer to
  `01A0`, the control bytes `01A2/01A3`, the 25mm count `1C1E` or its
  private word `1F20` found no other access path. The count is only
  read by the MF/diagnostic routines already described.
* The 25mm's status builder (`3CC4`) appends `1F20–1F23` only for
  subcommand 0, so `C1 00` is the right read. The word is written as
  zero in the update image. Resident code outside the update could
  still fill it; that is a camera question, not a static one.

`ringprobe25` (`src/ring25.c`, `ANY_LENS` in `private.h`) is probe 8
with the 17mm whitelist removed and any nonzero single function word
accepted. It sends only `C1 02 00 00` then `C1 00 00 06`, no enable,
focus or ring-on command. The 45mm's empty list and a zero word stop
before polling. See [camera test](../../docs/releases/e-p1-v2.7-ringprobe25-test.md).

Simulation: 8,797 operations including a non-17mm identity, the 25mm
word `01000000`, the 17mm word as a control, empty and zero lists,
signed samples in both directions, 64 polls and the failure cases.
134/134 measured compiled entries; maximum CRAP 15 (`ring_sample`).
Detected all 9 builder changes. Killed 352/359 scoped mutants (98.1%).
The seven survivors are equivalent: a true static assertion, `#if 1`
to `#if 2`, the shadow byte's unused initial value, nonzero `st.stop`,
two descriptor fields the stock builder already zeroes at `6F1D8764–67`,
and an empty-list index that reads the equally zero checksum byte.
Independent rebuild matched the pin (26,233 changed stock bytes,
26,241 updater bytes).

### 39.1 What probe 25 can measure (2026-12-26)

**Camera results pending.** The earlier empty list in §17.1 was from
the presumed 45mm. The two screens showed the same class ID. Label the
new photos by lens. I rechecked the hashes in §22 and §25.4 and traced
the following paths in the published images. Addresses are payload
offsets. [Camera procedure](../../docs/releases/e-p1-v2.7-ringprobe25-test.md).

**45mm f/1.8 v1.2.** `7134` starts with R0 zero. `C1` goes to `71B2`;
neither `02` nor `00` matches a case. The default `71E7 → 7229` sets
the payload length to one and the declared length to two. `4822–482D`
supplies zero data and a zero sum. The predicted `C1 02` reply is thus
indistinguishable from a valid empty list. `ST 6`, `AK LN C3 2` means
probe 25 stops after the inquiry. It cannot observe subsequent turns.

The ordinary poll can return a history, but its source is focus position.
`A998–AA37` uses motor timing and direction or `39F4` to fill the words
at `3334`. `7712–7742` copies them in reverse order. The ring callback
instead stores `4` at `3CEE` and sets `33B6.0` for either sign before
checking whether to drive (`D9C5–D9DE`). At idle, four zero readings
decrement that counter and the next clears the bit (`DBD3–DBF0`).
The duration does not encode direction. `DC38–DC4C` and `DC9B–DC9D`
preserve magnitudes 1 and 2 but scale 3 to 15. Away from travel limits,
even one count can change the target (`D9DE–DA75`). A threshold in
the body cannot prevent that first move. These are target units, not
measurements of optical movement.

**25mm f/1.8 v1.1.** For `C1 00 00 06`, `3D00–3D92` computes a payload
of `12 + 2 + 16 + 4 = 34` bytes. `3D92` saves the six-byte buffer
offset separately. `4012–4049` copies `1F20–1F23` to payload bytes
30–33. `404F` returns the precomputed length; `3CAC–3CBC` adds one
for the checksum. `0617–065B` ends transmission at that count.
Changing the status word alone cannot append the signed bytes at
34–35. The predicted `AK LN C7 23` is too short for the `25` minimum
(hex). If bit 0 were set in this short reply, probe 25 would show
`ST 5`, not a signed zero.

An isolated walk of the decoded length calculation matched
`12 + 2 × clamp(L,1,10) + 2×bit0(H) + 16×bit1(H) + 4×bit3(H) + 4×(page == 0)`
for all 8,192 combinations of pages `00/80`, L `00–FF` and H `0–F`.
This checks the published length logic, not a physical lens or every
instruction in the status builder. Compare the final `NA` count across
separate rest and turn windows: `SW` only holds the last status word.

## 40. Ring reporting beyond the original 17mm (2026-12-26)

**The 60mm f/2.8 Macro is the strongest new candidate.** It has a
[free-turning focus ring and a separate range switch](https://neocamera.com/article/mzuiko-premium-roundup/mzuiko_60f28macro).
Its firmware can report the same encoder that drives MF through a second
channel with no drive callback. The [17mm II also lacks a clutch](https://digitalcameraworld.com/cameras/lenses/om-system-m-zuiko-17mm-f-1-8-ii-review)
and has the same separation (§25.1). Neither has passed a camera test.
Only the original 17mm f/1.8 v1.1 has demonstrated aperture control
with stationary focus. No lens commands were sent in this comparison.

### 40.1 What the 25mm f/1.8 advertises

E-M1 4.6, block 0 offsets and hashes as in §21.1. `1230C7 → 123073`
tests W1 mask `01000000`. The direct caller at `114DFE` takes the true
branch to `114E0B → 114E93`, which queues mode `50`, parameter `1801`
(`114EB7–114EC1`). The console string at `43F12C` calls this “get mtf
data”. MTF describes optical contrast transfer. `125418–125591` checks
selectors `01 18` and parses dimensions and tables at record `+1346C`.
The ring test at `1230A1` uses mask `00000001` instead.

The original 25mm f/1.8 v1.1 image (§25.4) agrees: `501A–505C` returns
one word `01000000`. `505F–5066` selects `01 18`, then `5084–5212`
writes dimensions `05 01 04 06` and reads constant tables including
`180CA`, `180A8` and `18DFC` (payload offsets). This explains the one
advertised bit without inferring anything about rotation. It leaves the
short status reply in §39.1 and the 45mm f/1.8 default reply unchanged.

### 40.2 The 60mm f/2.8 Macro v1.2

R32C, payload base `FFFC0000`. As in §22, some indexed and indirect
instructions are only partially decoded. Cross-checked 15 direct calls
against their raw displacements, six table pointers and both pages.

* `FC44` dispatches `C1 02` via `FD6A → 72D0`. `72F1–730F` reads
  `24D14–24D1C`: one word `00000001`, then page 1 `0B30 / 0174`.
  This differs from the 17mm II despite identical W1.
* `60 01` goes through `FCB8 → 6A80`. Masked clear and set at
  `6AB2/6AC1` change the indexed settings at `2AB8`. `6AE0–6AF4`
  tests a change in word 1 bit 0 and calls `12860`. Set registers
  channel 7 (`1286C–12875`, flags `02000000`, null callback);
  clear removes it (`1287B–12885`). Both clear the sample-present bit.
* MF registers channel 2 with callback `BAB4` (`B9A4–B9B0`).
  `BAB4 → 11618` supplies `BAC8`, which calls `BAF0`; `BB49–BBB8`
  bounds and changes a target at `25F0` and can request drive work.
  Channel 7 does not register this callback. The two channels share
  start/stop `160F4/1612C` at `264D8 + 8*i` and reader `16238` at
  `26518 + 4*i`. `1623F → 15C74` reads `01A0`. The first start
  installs `16148` via `15C34`; `15C84` reads and clears `01A0`.
  `16148–16180` checks masks `3082/3084` before distributing counts.
  `16184` accumulates at `2F68 + 23*i + 19` (hex); `16080` skips
  callback dispatch for a null pointer.
* `C1 00 00 06` reaches `7084` via `FD4F`. `7189–722E` accounts for
  12 + 16 + 2 bytes before private status. `7235 → 127D8` reads
  channel 7 via `15DE8` when `2E0C.0` is set. Zero clears `2E08.0`.
  Otherwise it sets that bit, negates the count and limits it to
  ±`0174` (372). `12829–1285D` contributes four status bytes and,
  only with bit 0 set, two signed bytes. Predicted `LN` including sum:
  `23` quiet, `25` with a sample. Physical direction still needs a test.

### 40.3 Five more candidates and two controls

Thumb disassembly (Capstone 5.0.9), hex offsets from byte `20` of each
BIN. Followed `C1 02` and `C1 00` separately. Cross-checked both pages
from the immediate byte stores and the signed limits from the compare
and negative literal in each status builder. The table gives little-endian
word values, not wire order. **The f/1.2 PRO models are different lenses
from the owner's f/1.8 pair.**

| Lens | Inquiry handler | W1 / W2 | Page 1 | Status length decision → signed stores | Limit |
|---|---|---|---|---|---|
| 8mm f/1.8 Fisheye PRO 1.2 | `11850` | `01000001` | `01900C2C` | `10F44–10F82 → 111E8–111F2` | ±400 |
| 25mm f/1.2 PRO 1.2 | `1491E` | `21000001` | `01B80DBF` | `13F9C–13FDA → 1423A–14244` | ±440 |
| 45mm f/1.2 PRO 1.1 | `14DCA` | `21000001` | `01B80DBF` | `14380–143BE → 1461E–14628` | ±440 |
| 20mm f/1.4 PRO 1.1 | `16E3A` | `01000001 / 00000009` | `01680C27` | `164AC–164EA → 16848–16852` | ±360 |
| 12–200mm f/3.5–6.3 1.1 | `181B8` | `89000001 / 00000009` | `01B80D8C` | `177E4–17822 → 17B8C–17B96` | ±440 |

On the 8mm, `10A6E–10B36` handles masked bit 0 separately from the
second reader. `7C24–7C5E` subtracts `7FFF` from a counter and adds
the signed result to the reporting accumulator if `4934` is true.
Passing the same reading to `3FA8` additionally requires `4472` at
`7C60`. `10F44–10F82` accounts for the current count and saved offsets,
adding two bytes only for a nonzero difference. `48DC` writes bit 0
of the status byte returned by `42EE`. This is stronger evidence than
the capability list alone. The other four still need their input and
drive paths traced. The two f/1.2 builders negate the difference before
clamping (`1421A`, `145FE`); do not assume a physical direction from
the sign alone.

Two controls: the 12mm f/2 Silver/Black v1.1 has `71B6 → 79B8` and
returns count 1 at `23C9C`, W1 `20000000` at `23C84` (clutch only).
The 75mm f/1.8 v1.2 dispatch at `3004 → 3086–30C5` has no `02` or
`00` case; `3111–311D` defaults to a one-byte payload. Neither shows
the dial capability here. This does not rule out other protocols.

**Implications for testing.** Probe 25 is still appropriate for the
45mm then 25mm f/1.8. It never enables reporting. On a two-word lens
the predicted inquiry length is `0A` including checksum, so
`ring25.c:capability` would return `ST 5` before polling. That is a
parser limit. The 20mm and 12–200mm also write **eight** private status
bytes (`167CC–16820`, `17B10–17B64`), so bytes 34–35 would be part of
W2, not rotation. A future reader must validate the count and layout
before locating a sample. The two f/1.2 models share both pages:
capabilities alone cannot identify a lens. Keep the 17mm identity
guard. For the 60mm, verify identity and both pages first, then test
opposite turns, rest, AF-only motion and cleanup before mapping aperture.

### 40.4 Image provenance

[OM System catalogue](https://support.jp.omsystem.com/en/support/imsg/digicamera/download/software/fourthirds_olylens.html).
SHA-256 of extracted BINs, including their headers and trailers.
For previously studied images see §§22.1, 25.1 and 25.4.

| Archive | SHA-256 |
|---|---|
| `MZDE60MV12.zip` | `0b799700a19a8326b7d0c0db3976ec549e3deea059bec6ab218850ff6127b430` |
| `MZDE8FPV12.zip` | `684e274aa2456a016f8d8a6a189c4ff2c53f6ab9b94a8bd36cf5a7be2fea8c9d` |
| `OL102812.zip` | `ce2541df4464a4ca80f81bd89aa33a5477db3d9d882a01fdf56cef30166d9bcd` |
| `MZDE45PV11.zip` | `26f6c4fb42a44b26c8f85804097375637f26a6c25e06be50bb87cbd49248127a` |
| `OL103811.zip` | `17ef8ae95adc03cbe16c00ac0fd28affd102dfa95e391e6eb086cd2cf7fb4290` |
| `OL103211.zip` | `d5d0910f8a6e0f7d7e9bbaba307ce5fffb62c536bc98fefc9418ee76558beb22` |
| `MZDE12SBV11.zip` | `7262320dc918ef2dd9bb652af9f1ac7dc2ea91766808c803e1d6687612001e37` |
| `MZDE75V12.zip` | `00071685de087bb79365a39eeaec058e2002a360e7c5cab09bcdd8dac18b1dc1` |

## 41. Lumix 14mm, 20mm and 30mm (2026-12-26)

**No signed shooting-mode sample established yet.** The available
20mm is a Lumix, not the OM System 20mm f/1.4 in §40.3. Confirm the
barrel codes and installed versions before matching the lenses to these
[Panasonic downloads](https://av.jpn.support.panasonic.com/support/global/cs/dsc/download/index5.html).
The [Mark II codes](https://av.jpn.support.panasonic.com/support/info/lens_repair_service2)
are `H-H014A` and `H-H020A`; the original models' images do not establish
what those versions support.

| Published model | Extracted file | SHA-256 of whole file |
|---|---|---|
| [H-H014 1.1](https://av.jpn.support.panasonic.com/support/global/cs/dsc/download/fts/dl/h014.html) | `ES101011.lin` | `b1ac83811e704bfb24795a1fac58255b652176f0b3b263635eeee042c930f6ba` |
| [H-H020 1.1](https://av.jpn.support.panasonic.com/support/global/cs/dsc/download/fts/dl/h020.html) | `ES100511.bin` | `38bd7839d3f59fc3511e61d20f3ba7262c691bb306f0b2a55d21f190a2795e12` |
| [H-HS030 1.3](https://av.jpn.support.panasonic.com/support/global/cs/dsc/download/fts/dl/hs030.html) | `ES102413.lin` | `52075855ba63bd2e18b8302b954d63cc708e499a1c02f045431e70f42a1a357e` |

Two downloads of each extracted file matched. Each `PL` record has
a 32-byte header, payload length at `+0C` (little endian) and 32-byte
trailer. The 14mm file contains **two** records at `0` and `3E040`,
each with `3E000` payload bytes. The 20mm has one `3E000` payload and
the 30mm one `6E000`. Offsets below are relative to each payload.

* Both 14mm records and the 30mm contain `ChkMFRng`, `ChkSet`,
  `PulseNum`, `PulseThr`, `Result` and `CntPulse` in the same order,
  starting at `12EC`, `1500` and `1214C` respectively. These look like
  ring test labels. They do not establish sign, live availability or
  independence from focus drive. The 20mm has `LUMIX G 20` at `1E2E`
  and `RX850V4` near `9A5D`; no matching `ChkMFRng` string was found.
* E-P5 1.8 (§16.1): format 6 at `7E1E7746–775D` takes one halfword
  and jumps past the Olympus ring accumulator. `7E1E71CB–7202` stores
  it at `60528A7A`. With both prerequisite bits set, it tests bit 0
  and updates a single flag (`60528110` mask 4). `7E1E46BD–46E3`
  compares that flag with its previous value. This path cannot tell
  clockwise from anticlockwise. The remaining bits and other lens
  replies still need investigation. These are not E-P5 1.7 addresses.

Probe 25 asks for Olympus pages, not the Panasonic private status
identified in §16.1. A negative result there would not settle Lumix
compatibility. Next trace the 30mm's ordinary status sources and compare
them with the ring test data before considering a camera trial.

## 42. Ringprobe27 on E-P1 2.7 beta 1 (2026-12-26)

**2026-12-27 — withdrawn from camera use.** First 25mm run reached
`DONE` with no changes in either turn or the AF control. The owner
subsequently reported that live view freezes after about 10–15 seconds
of turning in either direction, then the camera shuts down. It restarts
normally. The overlay was visible. This estimate is time to the freeze,
not the delay from freeze to shutdown. The last display values are
unknown. The published beta does not contain the
probe's two lens hooks or its wrapper around the compositor. The
bench exercised sequential replies, not concurrent task timing,
real power management or the physical lens. The cause is unknown.

[Camera procedure](../../docs/releases/e-p1-v2.7-ringprobe27-test.md) ·
[rebuild](../../docs/specs/issue-117-lens-ring-aperture.md#builds-reproduce-and-rebuild)

**Question:** does the mounted 25mm f/1.8 report a direction-dependent
change in ordinary shooting status with the MF drive off? Compare the
same four windows on each lens. This test neither enables the private
17mm reader nor assumes another maker uses the same private protocol.
Probe 26 was an unbuilt moving-focus experiment, excluded here.

### Beta integration

The base is tag `e-p1-v2.7-beta1` (`3a094e0`), spec blob
`7bb22e7ac5ee3af127514a868c972572c06b8b17`. The builder applies its
577 operations and requires the published SHA-256
`077f4fb76c294f6d5c7253949c814b5660d8842c16b425cb24a26d150c5da157`
before writing the new spec. BODY 2.6 is the beta's original display.
Of the four decoded blocks, only block 0 differs from the beta:

| Runtime address | Change |
|---|---|
| `6F33420E` | Redirect `call 6F3348F2,[],0` to `6F33D000` (two bytes of the displacement differ) |
| `6F1D8AED`, `6F1D8B66` | Probe 6's passive argument detours, 6 and 10 bytes. Resume at `6F1D8AF3` and `6F1D8B7C` |
| `6F33D000–6F33D89C` | 2,205 bytes of code and constants; 2,178 differ from stock |
| `AF33D900–AF33D9E7` | 232 bytes of initialised state. The 322-byte LCD shadow starts at `AF33DA00` and needs no image bytes |

`ring_tick` calls the original `ov_tick` first and returns its result
so peaking and zebra keep their branch. `AF339E03` is the compositor's
owned-widget mask (`6F3347DA`, `6F334A2D`). Only `04`, BATTERY % alone,
permits the diagnostic. The last diagnostic pixel is x=279, the first
battery pixel x=280. Prompts start at y=50 below the stock mode icon.
The beta owns startup, plane clears, palette, show and hide. Its getter
thunk at `6F334276` reads the mode and two AF settings.

### What a result means

P requests a fresh trial. The dispatcher resets the measurements and
acknowledges P before the switch to A. Every phase waits for at least
one stock poll and counts visible passes, 60 for settling or a gap and
150 for a recording. Losing the overlay during rest or a turn, including
the intervening stops, invalidates the run. The AF control can continue
through a temporary hide. After `DONE` the four windows stay fixed until
P; live lens fields and the latest wire length can still change.

Accept exactly 30 payload bytes plus the checksum in the `45/0601`
reply. Discard the checksum. Treat focus `8000`, wrong lengths, no rest
baseline and renewed lens information during the comparison as errors.
Each window stores a separate OR of the differences from the same first
rest reply, per bit. Record focus departures at bytes 28–29 even between
turns. Count replies away from baseline rather than interpreting a
latched difference as a count of turns. Report a candidate byte if it
has a bit unique to one turn and absent at rest and during AF. Opposite
values can change the same bits, and lighting or exposure changes can
produce different bits. Require repeatable traces and a separate signed
decoder before assigning a control. Sampled focus equality alone cannot
exclude movement between polls.

### Bench checks

The independent spec rebuild and updater matched SHA-256
`7a589d64d06eaf7c9e3a73a080ac84077f3c93b436312df080bdab076c89f597`.
All 12 E068 host checks passed on this updater using the tagged beta's
overlays16 checks in scratch, selecting them for the new name and
checking the diagnostic beside the battery instead of an empty plane.
The MN10300 bench runs beta 1's compositor decision and hide bytes,
with synthetic widget inputs and stock services. The full script has
747 operations, the bounds-checked mutation script 770 (shortened
waits). The probe bytes match apart from the two fake return targets.

All 190 sampled instruction sites (labels, transfers and branch
fall-throughs) were reached. Maximum firmware CRAP 13 (`poll_reply`),
Python 24.78 (`check_places`), threshold 30. Detected 18/18 targeted
builder changes and 238/240 valid C mutations (99.2%, two invalid).
Both survivors are equivalent: `prompts[][7]` becomes `[6]` or `[8]`.
The renderer reads exactly six characters, never the terminator or
padding. These tests missed the caller's saved register (§43).

## 43. Deferred lens callbacks and ringprobe28 (2026-12-27)

**Confirmed on the bench:** probe 27 returns the reply length in place
of the caller's saved `a3`. This happens on an ordinary successful poll,
even with no turn and no overlay. It is a possible explanation for the
freeze. There is no trace of the queue at the instant the camera stopped.

* E068 block 0 `6F1DD34A–367` passes the callback, request and status to
  `6F29A2BB`. This enqueues a 12-byte record at `60233958` via `6F29A32F`.
  The consumer at `6F29A39E` keeps the base in `a3` and counts pending
  items in `d3`. `6F29A3BB–C6` uses `a3` to load and call each entry.
  After the last entry, the consumer uses its saved read-index pointer,
  not `a3`. With another item pending it needs `a3` again. That distinction
  explains how a completed run and a later fault could coexist.
* `6F1D89CE` saves four registers then reserves eight bytes. The return
  slot is at `sp`, the live work pointer at `sp+4`, saved `a3` at `sp+8`.
  Probe 27 calls C at `6F33D889` without reserving argument slots.
  `6F33D52B–532` pushes 36 bytes then stores `d1` at `sp+44`, the
  dispatcher's `sp+8`. `6F1D8C6D` restores `0000001F` for a normal
  31-byte poll. A second entry at index 2 would use `00000037` instead
  of `60233970`. The original `fake6.S` checked the live registers before
  the dispatcher returned. It could not see this fault.
* `test/dispatch.S` loads the actual dispatcher, stock poll parser,
  observer and callback lookup bytes from each built image. It supplies
  the index × 12, simulates two entries and stubs the info parser, work
  completion and pool release. It stops before following a corrupted
  pointer. Beta 1 and probe 28 reach the second callback with the expected
  argument for both `40` and `45`. Probe 27 passes `40` and fails `45`
  with exactly the received length. The test does not simulate interrupts
  or shutdown.

Probe 28 reserves 12 bytes for each C call. `LEGACY` is for reproducing
6 and 27 only. The new poll still spills at `6F33D536` but writes inside
that reservation. The tagged beta and probe 28 differ at 2,496 decoded
bytes in block 0 only. Code ends at `6F33D8DC`, state at `AF33D9EB`.
No extra commands. The passive test uses 60 visible passes per prompt.
AF sampling starts at `AF NOW`; only a half-only shutter contact during
AF starts its countdown. The no-turn comparison comes first so we can
check AF and stability independently of the ring. A flat result with
verified AF would apply to `45/0601` on this lens and firmware, not to
private pages or all focus-by-wire lenses.

Bench: 45 regression cases passed, including the three image replays.
775 simulator operations with full waits, 798 with shortened waits for
mutation. The delayed half-press test waits 162 passes and samples a
press while the overlay is hidden. An adjacent scanner bit exposed a
missing full-press test, now covered. Detected 261/263 valid C mutants
(99.2%, two invalid), 6/6 frame changes and 9/9 targeted builder changes.
The two equivalent survivors change the prompt stride to 6 or 8; the
renderer reads exactly the same six visible characters. Reached all
197 sampled instruction sites. Maximum firmware CRAP 26 (`poll_reply`,
compiled branches), Python 26.25 (`check_places`), threshold 30.

[Camera checks](../../docs/releases/e-p1-v2.7-ringprobe28-test.md) ·
[build and pin](../../docs/specs/issue-117-lens-ring-aperture.md#builds-reproduce-and-rebuild)

## 44. Probe 29 — start in A without a mode change (2026-12-27)

The 25mm f/1.8 owner showed `GO A`, acknowledged phase 1 and length
`1F` on 28 in P. The next A photo showed `RETRY`, acknowledged phase
`0B`, length `1F`, and zero samples. An earlier photo showed the same
stop at 21:9. A still photo cannot identify a transient mode, a changed
AF setting, a lens gate or loss of the overlay. No direction inference
is possible from an empty window.

Probe 29 waits in `CHECK` until A, plain S-AF, primary link, clear
gate and length 31 coincide. It checks the current reason every visible
pass. The observer must acknowledge `CHECK` to re-enter `NEAR` after a
failure. It then watches the cached shutter levels for release, half
only and release again. A full press resets this sequence. A press is
not proof of focus lock: ask for visible near-to-far refocusing.

After entry to `WAIT`, latch the first failing check and phase in
`WHY AT`. As on 28, require visible timed windows and a dispatcher
acknowledgement. A hidden overlay during rest, either turn or a pause
stops the trial. The observer still sees shutter contacts if AF hides
the overlay. The measurement starts at `FAR AF` and its countdown waits
for a half-only contact. A single trial per boot keeps the readings on
screen. The independent rest, turn and AF masks and bit exclusions are
as in §42; `WHY AT` replaces the ID/maker line, `KEY C6` combines the
contact flags and live focus. No private requests or exposure commands.

The two protected 12-byte reservations are at `6F33D89D` and `6F33D8BB`.
The beta and probe differ by 2,476 decoded bytes in block 0 only, at
the two passive detours, compositor call displacement, code through
`6F33D8D4` and state through `AF33D9E7`. Both spec builds matched. The
full simulator includes a clean A-only control and a separate synthetic
trace with different bits in the same noisy byte. Neither trace
establishes what the physical 25mm transmits.

15 selected regressions passed, including the deferred callback replay.
The final simulator scripts passed 584 operations with full waits and
462 with shortened waits. After adding checks for startup, byte zero,
unequal reply counts and the pause mask, tests detected 248/250 valid
C mutants (99.2%, three invalid) and 5/5 targeted builder changes.
Both equivalent survivors change the prompt stride from 7 to 6 or 8;
the renderer reads exactly six visible characters. All 220 sampled
instruction sites were reached. Maximum CRAP was 15 in firmware
(`record`) and 26.25 in Python (`check_places`), threshold 30.

[Camera check](../../docs/releases/e-p1-v2.7-ringprobe29-test.md) ·
[build and pin](../../docs/specs/issue-117-lens-ring-aperture.md#builds-reproduce-and-rebuild)
