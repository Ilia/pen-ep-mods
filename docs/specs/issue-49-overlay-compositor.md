# Spec: issue #49, configurable live-view overlays (SA-12): one overlay compositor

Issue: https://github.com/Ilia/pen-ep-mods/issues/49 (SA-12). Related: #50 (SA-13 toggle individual overlays), #51 (SA-14 clean live view),
#41 meter, #42 battery, #17 film name on screen. Date 2026-12-08. Static research, nothing built, nothing flashed.
Labels: **V** read from bytes or code (address given), **I** inferred, **U** needs a camera measurement.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420.

## 1. Goal and acceptance (from the issue)

Provide one coherent enable state and one drawing order for all custom live-view overlays. Keep stock warnings and AF/INFO content. No layout collisions.
Overlays that exist today: peaking (PEAKING row, setting 264), peaking sensitivity (PEAKING LVL, 399), zebra (ZEBRA, 30), the stage-0 text ("2.6").
Planned: battery (#42), focus meter (#41), film name (#17).

| ID | Acceptance (SA-12-AT) | Pass if |
|---|---|---|
| A1 | Enable combinations of labels, peaking, meter, zebras, battery **as implemented**, then enter menu / playback / capture | no stale pixels, no collisions, no marks in saved images |
| A2 | Invalid or unavailable inputs, incompatible contexts | no partial state change, no hang, no unrelated setting changes; stock behaviour when disabled |
| A3 | Regression: P/A/S/M, ART, menu, playback, capture, power cycle, file decoding | as `docs/camera-checklist.md`; `tools/photo_check.py` says 0 errors for the new files |
| A4 | Evidence | sha256 of stock and build, test inputs, expected vs actual, open items listed |

FR2 of the issue: no new persistent setting unless necessary. This spec adds **none** (see D2).

## 2. Facts the design stands on

| Fact | Address / source | Label |
|---|---|---|
| Hook: entry of the mov task wait wrapper, 9 B `3e5298fccc61d8d70a`, block offset 0x39E72E. Runs once per mov-loop pass (every frame, at least every 60 ms in live view). v26-s0 turns it into `jmp 0x6F334200` (`s0_lv`) + 4 nop | overlay.md Q4; `builds/e-p1-v26-s0.json`, camera-passed | V |
| `s0_lv` order: `call SD_BODY` (0x6F1B300C), `call s0_tick`, `call PEAK_BODY` (0x6F1B1F35) only if the tick returned 0, replay 9 B, `jmp 0x6F52FB57` | stage 0 README s4 | V |
| In `e-p1-v26-sa-both2` the body at 0x6F1B1F35 starts with `jmp 0x6F1B5F00` (block offset 0x24AE0, 561 B, `sa_body`). It reads three settings, draws **every cell of the whole plane** (120 rows x 160 cells, 2x2 px each, writes index 0, 2 or 3), and calls show only the first time | `sa.S` | V |
| The plane is single buffered: 0xAEE20000, id 0x1F01. Second buffer of group 0x1F is 0xAEE32C00 (id 0x1F02): the face task alternates the two; the id lookup does not check allocation | overlay.md Q1, Q3 | V lookup; 0x1F02 unallocated use is U |
| Plane: 320x240, 1 B/pixel, index 0 transparent, 1 white, 2 peaking colour, 3 zebra magenta (camera-passed in sa-zebra), 4-7 RGB black (shown as black or transparent: U). Palette is loaded only on a show while 0x6025B909 != 2 | overlay.md Q2; NOTES 2026-12-07 | V / U |
| Settings are 1 byte each: PEAKING tag 0x9A21 (0 off, 1 red, 2 yellow, 3 white), ZEBRA 0x81F1 (0..3), PEAKING LVL 0x30C1 (raw 0 NORMAL, 1 LOW, 2 HIGH). Getter 0x6F1C0401 (`fw_get`, tag in d0, a0 = 0, d1 = 0) | prm records at 0x6F2DBD44 / 0x6F2D4BD4 / 0x6F2D4A34 `{tag, size 1}` | V |
| No unread setting is left for a new row: only 30, 399, 264 had no reader and all three are used. 73, 74 are not usable (74 holds codes, 73 has no row element) | screen aids README, Part B | V |
| Contexts where the plane may be used: `0x6025D328 == 60`, `0x601F79AD == 1`, `0x60266769 != 0`, `fw_display_lcd() == 0`, gate 0x6F5220CB == 0 | `s0_tick` | V; camera-passed |
| Stock OSD planes (shooting info, battery icon, warnings, AF frame, Live Control) are other planes that this code never writes | stage 0 README s4 | V (not touched); z-order U |
| Free code run 0x6F334200-0x6F339E00 (24,064 B, s0 uses 843 B); free RAM 0xAF339E00-0xAF33A000 (s0 uses 2 B). Reserved by other builds: 0x6F33A000-0x6F33A0FF (FL-08), 0x6F33A100-0x6F33B800 (aspect), 0x6F33B800-0x6F33C800 and 0x6F1B5F00-0x6F1B6CF0 (screen aids) | stage 0 / screen aids READMEs | V |
| Merge of v26-s0 and v26-sa-both2: the **only** overlapping op is the start-up stub at 0x205E0 (checked 2026-12-08 by interval compare of the ops that differ from v25: 4 s0 ops, 52 sa ops). Take s0's `.startup` op; the hook op 0x39E72E is s0's | computed | V |

## 3. Design

### 3.1 One enable state

One function `ov_effective()` builds a byte each pass. It is not stored in a setting.

| Bit | Overlay | Source | Today |
|---|---|---|---|
| 0 | PEAK | `fw_get(0x9A21)` in 1..3, and MF, and `0x601F79AD == 1` | in sa_body |
| 1 | ZEBRA | `fw_get(0x81F1)` in 1..3 | in sa_body |
| 2 | BATT (#42) | `ov_user` bit | not built |
| 3 | METER (#41) | `ov_user` bit | not built |
| 4 | LABEL (#17 film name; until then the stage-0 "2.6") | `ov_user` bit | s0 demo |
| 5 | reserved | | |
| 6 | PROBE (layout probe, diagnostic build only) | `ov_user` bit | new |
| 7 | CLEAN (#51) | `ov_user` bit; when set the effective mask is 0 | not built |

`ov_user` is one byte in .data (0xAF339E02), initial value = build-time `OV_DEFAULT` in the image. This is the "persistent default": it is baked in, not saved by the camera. #50 writes `ov_user`; #51 writes bit 7. Both go through `ov_set(bit, on)` so there is one writer API.

### 3.2 One drawing order

Bottom to top: (1) zebra marks, (2) peaking marks (a cell that is both shows as zebra, as in sa.S), (3) text widgets, in the order of the layout table. One owner of the plane: `ov_tick`. One show state: byte 0x6025B909.
Palette (written at every first show): 1 white, 2 PEAKING colour, 3 magenta, 4 outline (use RGB 16,16,16, not 0,0,0, so it cannot be "transparent": U), 5 warning red, 6 green, 7 yellow. A change of the PEAKING colour hides first (as sa.S already does with its key).

### 3.3 Layout

A `.rodata` table `{x, y, w, h, bit}` in plane pixels. Proposed starting rects (I, to be fixed by the probe in 5.2): LABEL left edge x 8, y 108 (camera-passed position); BATT top right x 256..312, y 8..22; METER bottom centre x 100..220, y 216..230. The host test asserts: inside 320x240, pairwise disjoint, no overlap with the AF-frame zone (centre 120x80, U) and with the reserved top/bottom info rows once measured.

### 3.4 Control flow in `s0_lv` (replaces `s0_tick`)

```
call SD_BODY
call ov_tick        ; 1 = compositor drew or hid this pass, skip marks body
if 0: call PEAK_BODY ; sa_body: marks, first show, hide on key change
call ov_post        ; new: restamp text over the marks if sa_body ran and the plane is shown
replay 9 B ; jmp 0x6F52FB57
```
`ov_tick` returns 0 only when PEAK or ZEBRA is wanted in a safe context (sa_body then owns marks). In every other state it owns the plane: text only, or hide. Hide = kind 4 only when 0x6025B909 == 2 and the face task does not hold the plane (v25 rule). Every refusal clears `owned`, so the next owned pass redraws.
Rule from stage 0: a C function called from a hand-written hook is `void f(void)` or `int f(void)`, or the hook reserves 12 B.

### 3.5 Marks plus text: flicker

sa_body rewrites the whole plane every 2nd pass (MASK 1), so text stamped after it is blank between the loop reaching its rect and `ov_post` (up to one loop, about 3 ms by the earlier estimate): visible blink is **U**.
- Stage 1 (this spec): restamp after the body, every pass. No change to camera-passed `sa.S`.
- Stage 2 (decide after the camera test, build `e-p1-v26-ov2`): ping-pong. `sa_body` draws into the back buffer (`mov PLANE,a1` becomes a load of 0xAEE20000 / 0xAEE32C00), `ov_post` stamps into the same buffer, then shows it with `show(2, id)` every drawn pass and flips. This is how the face task works (V). It needs buffer 0x1F02 to be usable unallocated (U: canary).

## 4. Patch sites

New build `e-p1-v26-ov` = ops of `builds/e-p1-v26-sa-both2.json` + ops of `builds/e-p1-v26-s0.json`, with the merge below. Never edit either of them.

| # | Address | Block-0 offset | Stock (v25) -> new | Size |
|---|---|---|---|---|
| 1 | 0x6F52FB4E hook | 0x39E72E | s0's op: `jmp 0x6F334200` + 4 nop (unchanged) | 9 B |
| 2 | 0x6F1B1A00 start-up stub | 0x205E0 | s0's `.startup` op (23 B, calls the canary); drop sa's 18 B op at the same offset | 23 B |
| 3 | 0x6F334200.. `.text` | 0x1A2DE0 | 0xFF -> compositor C + rodata (layout table, font). Budget 3 KB (s0 is 843 B) | <= 3 KB |
| 4 | 0xAF339E00.. `.data` | 0x1A89E0 | 0xFF -> `owned`, `probe`, `ov_user`, `ov_last`, `front` (<= 16 B) | <= 16 B |
| 5 | sa_body 0x6F1B5F00 | 0x24AE0 | unchanged (sa-both2); v25's body entry 0x6F1B1F35 (0x20B15) already holds `jmp 0x6F1B5F00`, so keep `PEAK_BODY = 0x6F1B1F35` in the link script | 561 B |
| 6 | `s0_lv` | in `.text` | `call ov_post` added before the replay | +6 B |
| 7 | menus, texts, settings | none | **no change**: the rows of sa-both2 are the persistent enable state | 0 |

Link script: start from `research_notes/E-P1 2.6 stage 0/src/s0.ld` (MEMORY `code` 0x6F334200 length 0x5C00, `data` 0xAF339E00 length 0x200). Add the ASSERT `SIZEOF(.text) <= 0x1000`. `.bss` stays forbidden.

## 5. Build and tests

### 5.1 Builder and unit tests

- New folder `research_notes/E-P1 overlay compositor/`: `build_ov.py` (imports `build_s0.py` helpers: compile, link, `tools/elf_ops.py`; reads both pinned lists; merges; asserts), `src/ov.c`, `src/ov.h`, `test/`.
- Builder asserts: every `expect` stock byte; merge has no overlapping ops except the one resolved in row 2; all new bytes in the 0xFF free runs of section 2 and none in the reserved ranges; `make.py apply` + `verify` pass; spec written to `builds/e-p1-v26-ov.json` by the coordinator (not by this research).
- Simulator test (`test/run.sh`, like stage 0: `mn10300-elf-run`, fakes of the stock functions entered the stock way): sweep `PEAKING x ZEBRA x ov_user bits x context flags` against a C model of section 3. Check: palette bytes, show/hide call sequence, text pixels, `ov_post` only stamps when `SHOWN == 2`, refusals (face task, non-LCD, gate, not through-run), `owned` cleared on every refusal, d2/d3/a2/a3/sp preserved, `ov_tick` returns 0 exactly when marks are wanted and the context is safe, CLEAN forces mask 0.
- Host test: layout table disjoint and in bounds; `ov_effective` model equals the C by exhaustive sweep (2^8 user bits x 4 x 4 setting values).
- Mutation: no tool is wired for MN10300 C. Use the throwaway text mutator from stage 0 (operators, constants, branch senses) against the simulator test, and `mutmut` or the AST mutator for `build_ov.py` helpers. Report the score, list each survivor as a missing test (write it) or an equivalent mutant (say why). Target: no survivor in `ov_effective`, `ov_tick`, `ov_post`, the merge asserts.
- CRAP (threshold 30): keep `ov_tick` below complexity 12 by splitting into `ov_context_ok`, `ov_effective`, `ov_draw_text`, `ov_hide`. No C coverage tool: derive from the simulator branch coverage, or report complexity only and say coverage is not measured. `build_ov.py` functions: coverage.py branch + radon, as `build_sa.py` did.

### 5.2 Camera test plan (first flash is stock or v25, as always)

Build the **diagnostic** variant `e-p1-v26-ov` first with `OV_DEFAULT` = LABEL | PROBE. A release default (LABEL off) is a one-byte change after the test.

| # | Do | Pass if |
|---|---|---|
| 1 | Flash, MENU > Setup > FIRMWARE | BODY 2.6; start-up time as v25 |
| 2 | P, AF, face detection off, all rows OFF | "2.6" at the left edge as in v26-s0; the probe outlines of every layout rect visible; nothing else |
| 3 | ZEBRA NORMAL, scene with a bright lamp | magenta on clipped areas **and** "2.6" visible. Note any blink of the text (decides stage 2) |
| 4 | MF, PEAKING red, then yellow, white | marks as in v25 and text still drawn; colours correct |
| 5 | ZEBRA + PEAKING + PEAKING LVL LOW/HIGH together | all three work; no row writes another overlay's pixels |
| 6 | Cycle INFO through every display mode, in P and in ART | note every stock item that touches a probe rect (histogram, level, shooting info, battery icon, warnings): this fixes the final layout (U). Stock items stay intact |
| 7 | OK for Live Control, MENU, playback, half-press AF, burst, sleep and wake | no overlay over menus, no stale pixels after returning, no hang |
| 8 | Face detection on (iAUTO) | no overlay; stock face frames only; turn it off: overlays return |
| 9 | Magnify x7/x10, movie button, HDMI if available | no hang; HDMI shows no overlay |
| 10 | Shoot RAW+JPEG with all overlays on, 5 photos and a burst; `cd tools && uv run --no-project --with pillow --with rawpy python -I photo_check.py "/Volumes/NO NAME/DCIM"` | 0 errors; open the JPEGs and check the overlay rects are clean (open item from stage 0) |
| 11 | Set every row to its default (ALL RESET), power cycle | settings kept as set; after ALL RESET PEAKING LVL shows LOW (stock reset writes 1: screen aids README C3), not an overlay fault |
| 12 | Cadence: record the screen with a phone at slow motion with a moving subject; compare v26-sa-both2 and pinned 2.3 | no slower than sa-both2 with the same rows (the issue asks to measure against 2.3, not to assume) |
| 13 | Hold OK at power-on with the card | the updater runs |

Regression list: `docs/camera-checklist.md` rows 1-13 (BODY digit 2.6), plus the v26-s0 and sa-zebra/sa-sens passes repeated on the merged build.

## 6. Decide before build

| ID | Decision | Options |
|---|---|---|
| D1 | Flicker strategy | Stage 1 restamp (default) or go straight to ping-pong. Decide after camera step 3 |
| D2 | Persistence of BATT / METER / LABEL / CLEAN | (a) baked-in `OV_DEFAULT` + RAM toggles by #50 (recommended, no new setting; not saved by the camera); (b) one preset row "SCREEN AIDS", which means giving up ZEBRA or PEAKING LVL as separate rows (settings 30, 399 are the only free ones); (c) a card file (PL-10). Owner decides with #50 |
| D3 | Final rects | after camera step 6 |
| D4 | Index 4 outline colour | after step 2 (is RGB 16,16,16 visible and not transparent?) |
| D5 | Is the "2.6" demo kept as the LABEL widget in the release | owner |
| D6 | Cadence MASK (1 = every 2nd pass) | after step 12 |

## 7. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| Text blinks when marks are on | cosmetic; leads to stage 2 | U |
| Index 4-7 transparent or black | outline missing; choose colours so no entry is 0,0,0 | U |
| Plane z-order over stock OSD (Live Control, INFO) | text over stock rows | U |
| 0x1F02 not usable (stage 2) | corrupt picture or hang when drawn | U (canary first) |
| Restamp every pass costs time | slower live view | U (step 12) |
| `ov_post` stamps while another task owns the plane | stray pixels | I (guards as `s0_tick`) |

Rollback: power off, hold OK at power-on with the previous firmware file on the card. The updater runs before segment B is loaded and the changed bytes are in unreferenced 0xFF runs and segment-B hooks (V: stage 0 README s3, overlay.md). Pinned v26-s0, sa-sens, sa-zebra stay untouched.

## 8. Shared points with #50 and #51

- #50 needs only `ov_set(bit, on)` and a key or menu to call it. Its prerequisite CT-01 (#28, Fn list) and the unknown Fn key code (U) are #50's work.
- #51 is `ov_user` bit 7: the compositor draws nothing and hides the plane. Stock OSD is not ours, so essential warnings stay by construction. The stock INFO cycle (item 2174, not traced) is a separate U.
- All three use the same layout table, palette and show state, so they must be merged in one build line, not as separate pinned builds.

## Builds: reproduce and rebuild

Checked 2026-12-09 on the Mac mini: the `make.py` and builder commands below were run and gave the sha256 in the table (the stock
files and the toolchain were already in place). The firmware files stay on that machine in `build/<name>/` (git-ignored, never published); the build spec is all that is needed to make one again.

| Build | Build spec | sha256 of `DCOLYMP/E0689999.BIN` | Pinned | State |
|---|---|---|---|---|
| `e-p1-v26-ov` | `builds/e-p1-v26-ov.json` | `9827bd6d07ade9f2f11290343d9277dd6da626fcaef25cc92bb794956bd01c5e` | yes | **passed on a camera 2026-12-10** (owner: "confirmed"; no photos sent, so the layout questions of steps 2, 3 and 6 are answered only as nothing looked wrong: outlines visible, no blink, no stock item hidden); plan `docs/releases/e-p1-v2.7-ov-test.md` |
| `e-p1-v27-overlays8` | `builds/e-p1-v27-overlays8.json` (`research_notes/E-P1 overlay toggles/build_rows.py`, recipe `sdk/specs/overlays.toml`) | `d74c5a3d61587d81549fc7c8dee8adb0b8b908c99691b31927e17c2e06e7664d | yes | `overlays7` plus clean view (#51) and no name or meter in Live Control; 10/10 host checks, **passed on a camera 2026-12-23** (owner: "pass"); plan `docs/releases/e-p1-v2.7-overlays8-test.md` |
| `e-p1-v27-overlays7` | `builds/e-p1-v27-overlays7.json` (`research_notes/E-P1 overlay toggles/build_rows.py`, recipe `sdk/specs/overlays.toml`) | `dae74bd1cfb485c2b1e72c4be5de21ee3ec2fc390935dc43e18d6d110be9130f | yes | no flicker with peaking (#49), clean crop edges (#163), PEAKING LVL back under PEAKING; 10/10 host checks; sources in commit 98817c4; **passed on a camera 2026-12-23** (owner: every changed step passes); plan `docs/releases/e-p1-v2.7-overlays7-test.md` |
| `e-p1-v27-overlays6` | `builds/e-p1-v27-overlays6.json` (`research_notes/E-P1 overlay toggles/build_rows.py`, recipe `sdk/specs/overlays.toml`) | `b335918a06469e50fa9bc121c27e6c4846393da6fcec93ec944d129b86f1bd70 | yes | superseded by overlays7 before any flash; sources in commit ccb72de |
| `e-p1-v27-overlays5` | `builds/e-p1-v27-overlays5.json` (`research_notes/E-P1 overlay toggles/build_rows.py`, recipe `sdk/specs/overlays.toml`) | `bac62345850126d3c4b7f101d68ed64eaae9b01588d149554a35bc6885373324 | yes | **passed on a camera 2026-12-23** (owner: ok; rows switch and are saved, marks gone in AF; live view shudders a little when moving, accepted); superseded by overlays6 (name position); sources in commit 070d2ef |
| `e-p1-v27-overlays4` | `builds/e-p1-v27-overlays4.json` (`research_notes/E-P1 overlay toggles/build_rows.py`, recipe `sdk/specs/overlays.toml`) | `b7dfea9b18b5efce501f3b2e03a34b72715c6f6c2c9a749d29681dc46b0953f2 | yes | superseded by overlays5 (corner marks for the meter) before any flash; sources in commit 3c82d2d |
| `e-p1-v27-overlays3` | `builds/e-p1-v27-overlays8.json` (`research_notes/E-P1 overlay toggles/build_rows.py`, recipe `sdk/specs/overlays.toml`) | `fc79de94decf9cb2b879df1d6dfb733806bd7f60f08f81ae7b1882c3671f1541 | yes | camera 2026-12-23: both rows switch, name and meter show; superseded by overlays4 (the owner wanted the camera's own font); sources in commit 5b46a19 |
| `e-p1-v27-overlays2` | `builds/e-p1-v27-overlays2.json` (`research_notes/E-P1 overlay toggles/build_rows.py`, recipe `sdk/specs/overlays.toml`) | `6c5cce61580f38edc355a422c727e978b1d03ce59d14207326897345f872354f | yes | superseded: on the camera (2026-12-23) the pop-up did not move off OFF (no working copy for ids outside stock's ranges); sources in commit f2926e8 |
| `e-p1-v27-overlays` | `builds/e-p1-v27-overlays.json` (`research_notes/E-P1 overlay toggles/build_rows.py`, recipe `sdk/specs/overlays.toml`) | `313918901afb21151db76b02ca9a63f6cead936701984a10dcc6e4ee66ad4da9 | yes | superseded by overlays2: on the camera the rows did not move off OFF (value records not loaded at start-up); sources in commit 53d7b6c |
| `e-p1-v27-widgets2` | `builds/e-p1-v27-widgets2.json` (recipe `sdk/specs/widgets.toml`, base `e-p1-v27-fnar`) | `00844779783f9b954bec46207ad37f3008785f1e40f4810deabe87d110dd4f70` | yes | film name (#17) and focus meter (#41) always on; 9/9 host checks, camera pending; plan `docs/releases/e-p1-v2.7-widgets-test.md` |
| `e-p1-v27-widgets` | `builds/e-p1-v27-widgets.json` (recipe `sdk/specs/widgets.toml`, base `e-p1-v27-fnar`) | `5ffebb5347298d7d7373764fbc61e1265d40be0d0d485a68be4f3d11dc73354b` | yes | superseded by widgets2 before any camera result (possible flicker) |

### 1. Firmware from the build spec

Python 3.9+, macOS or Linux; no compiler.

```sh
python3 -I tools/fetch.py e-p1            # the stock file OLY_E_068_1402_0000_0000.BIN into firmware/, sha256 checked
python3 -I tools/make.py builds/e-p1-v26-ov.json
```

`tools/make.py` checks the stock file's sha256 and every `expect` byte, writes `build/<name>/card/DCOLYMP/E0689999.BIN` and prints its
sha256, which must equal the table. For a pinned spec it refuses to write anything else.

### 2. The build spec from its sources

Needs the C toolchain in `build/toolchain` (git-ignored, not in the repository): binutils 2.43.1 `as` / `objdump` for `mn10300-elf` (configure line in the README, "Layout"), then `tools/toolchain/build-ld.sh <scratch>` and `tools/toolchain/build-gcc.sh <scratch>` (GCC 16.2.0, 15-30 min); `tools/toolchain/build-sim.sh <scratch>` only for the simulator tests. `sdk/VERSIONS` pins the versions and flags.

```sh
python3 -I sdk/build.py sdk/specs/ov.toml <ABSOLUTE scratch dir>                      # build and prove; writes only in the scratch dir (about 45 s)
python3 -I sdk/build.py sdk/specs/ov.toml <ABSOLUTE scratch dir> --write-spec --pin   # the same, and writes builds/e-p1-v26-ov.json
```

Sources: the recipe `sdk/specs/ov.toml` (`sdk/features/ov/` and the shared `sdk/hook`, `sdk/rt` units of #84) over the base
`builds/e-p1-v25.json`, merged with `builds/e-p1-v26-sa-both2.json` (PEAKING LVL and ZEBRA). The builder prints the sha256; it must
equal the table.

**No stamping over the marks (2026-12-23, `e-p1-v27-overlays7`).** Camera, `overlays5`: with peaking and the meter on, the name and the corner
marks flicker. `sa_body` rewrote the whole plane on every second pass and `ov_post` stamped the widgets over it afterwards. Now `sa_body` (sa.S,
`HOLES=1`) leaves out the 2 x 2 cells the widgets own, and they are drawn only when they change, or before the plane is shown. `ov_holes` in
`ov.c` holds the table (per cell row a kind, per set of widgets and kind: cells to draw, skip, draw); `ov_tick` writes its address to 0xAF1B1F18
and the set to 0xAF1B1F17 before each pass (`sa_body` also uses 0xAF1B1F16 and 0xAF1B1F1C; -1 in 0xAF1B1F18 = no holes). A new widget: a kind in
the table, whole cells for its rect, and `t_widgets.c` `owns()`. Without `OV_WIDGETS` nothing changes (`e-p1-v26-ov` still stamps).
Mutation: `ov.c` 289 of 305, `film.c` 100 of 106, `meter.c` 155 of 167, new `sa.S` code 94 of 97, `build_rows.py` 639 killed and 58 survived
before the assembler calls were merged into one tested helper; the survivors are equivalents, note texts and file-name case. CRAP at most 10.
Cost with peaking, name and meter: at most 782k instructions a pass, against 877k.
