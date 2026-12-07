# Spec: issue #10 (ST-09) low-light focus peaking tuning, build `e-p1-v26-pkdim`

Written 2026-12-08 from static research. Nothing here is built or camera-tested. Labels: **V** read from the bytes, the
source or an Opus-verified research note (cited), **I** inferred, **U** needs a camera measurement. "Decide before build"
items are open choices, not guesses: the implementer settles each one with the owner before writing code.

## 1. Goal and acceptance (from the issue, ST-09)

Reduce false peaking marks in low-light noise without removing useful high-contrast focus edges. Keep OFF and the colour
options. No new persistent setting unless necessary (FR2). Unsupported context -> baseline behaviour, no partial state (FR3).

| Id | Criterion | Pass if (numbers are proposals: decide before build, section 8) |
|---|---|---|
| AT1 | Dim uniform wall and dim textured target, defocus sweep of 5 ring positions, at LOW / NORMAL / HIGH; bright scene too | Wall: marked area at NORMAL is <= 25 % of the `sens2` baseline measured the same way, and <= 1 % of the picture. Target: in-focus marked area at NORMAL >= 70 % of baseline, and the marks still fall as the lens leaves focus. Bright scene: marks as usable as `sens2` (owner's eye + same count), cadence not visibly worse (60 fps video, frame-stepped) |
| AT2 | Negative / fallback | Face detection on, AF live view, menu, playback, magnify x7/x10, movie button: no marks, no hang, no setting changed. PEAKING OFF: nothing drawn. PEAKING LVL still LOW/NORMAL/HIGH. Zebra (if the base has it) unchanged |
| AT3 | Regression | `docs/camera-checklist.md` rows 1-13 on the build; `tools/photo_check.py` on every test shot: 0 errors, and no peaking mark in any JPEG/RAW |
| AT4 | Evidence | sha256 of stock and build, scene description, the counts per level and build, limits, recorded in `bodies/e-p1/NOTES.md` and `research_notes/E-P1 screen aids/` (new section). Failed or unrun tests stay open |

Non-goals: movie, other bodies, a new menu row, external LUTs, an AF-unit noise estimate.

## 2. What exists (do not redo)

| Fact | Where | Label |
|---|---|---|
| PEAKING (0x9A21: OFF / R / Ye / W) and PEAKING LVL (0x30C1: raw 1 = LOW TH 64, raw 2 = HIGH TH 24, else NORMAL TH 40) rows in Custom Menu A | `builds/e-p1-v26-sa-sens.json` (label PK LVL, camera-passed 2026-12-07, pinned); `builds/e-p1-v26-sa-sens2.json` (label PEAKING LVL, Opus-verified, **not flashed yet**) | V |
| Live-view hook: v25 stub 0x6F1B1F20 -> body entry 0x6F1B1F35 (block-0 offset 0x20B15) = `dc cb 3f 00 00` (`jmp 0x6F1B5F00`) in sens2 | read back from `make.apply` of sens2 | V |
| Body `sa_body`: 561 B, offset 0x24AE0, 0x6F1B5F00-0x6F1B6130 (last non-0xFF byte), ends `ret [d2,d3,a2,a3],20`. Source `research_notes/E-P1 screen aids/src/sa.S` | sens2 op `0x24ae0`, 561 B; read back | V |
| Cell loop: 160 x 120 cells, Y(x,y) at `a0`, right neighbour `(5,a0)`, lower `(3840,a0)`; `d = abs(dx) + abs(dy)`; `d >= TH` -> two plane pixels of index 2; zebra bias `a2`; threshold `a3`; writes **every** cell of the plane on each redraw (2 x `movhu`); `a0 += 12` per cell, `+5760` per row pair; plane `0xAEE20000`, stride 320 | `sa.S` lines "draw:" to "bne row" | V |
| Live-view layout Y0 Y1 Cb Cr per 4 bytes, stride 3840, 240 lines; displayed buffer `table[(idx+2) mod 3]`, table 0x6F595BE0, idx at 0x6025D664 | NOTES.md test log 2026-12-04 `diag-channels`; sa.S | V |
| Redraw every 2nd pass once shown (`MASK` 1); peaking only in MF live view (0x601F79A5 == 1, 0x601F79AD == 1) | sa.S | V |
| After ALL RESET / bank init a camera holds PEAKING LVL raw 1 = LOW (399 default 1) | screen aids README, "Menu rows" caveat 3 | V |
| Daylight peaking works (yy build, 2026-12-05); the night test was "still to do". The 2026-12-04 night results (v19/t80/y1) were the Y/Cb/Cr byte-layout bug, not noise | NOTES.md test log | V |
| **No dim-light measurement of the current peaking exists** | NOTES.md, TODO.md line 30 | V (absence) |

## 3. Design

The metric today is one pair of single-sample differences per cell. Noise-only cells pass `d >= TH` when the display-buffer
noise sigma is large. Model (I, Gaussian, independent samples, 200k trials): false-mark rate per cell

| sigma (Y levels) | TH 24 (HIGH) | TH 40 (NORMAL) | TH 64 (LOW) |
|---|---|---|---|
| 3 | 0.1 % | 0 | 0 |
| 5 | 5 % | 0.1 % | 0 |
| 8 | 25 % | 4 % | 0.1 % |
| 12 | 51 % | 19 % | 3 % |
| 16 | 67 % | 36 % | 11 % |

So LOW already fixes sigma <= 12 on paper; whether the live view has such noise, and whether it sits in the shadows, is **U**.
Gamma makes shadow noise larger in code values (I). Three measures, cheapest first, each a build-time constant (`.set`) so one
source gives the candidate builds. Order of work: measure (section 6, step 1), then stage A, then B only if A is not enough.

**Stage A (in the existing loop, flicker-free, no new state): dark floor, optional 2-sample average.**
- `FLOOR_x` (x = LOW, NORMAL, HIGH): a cell is an edge only if `Y(x,y) >= FLOOR`. Branch-free, reusing the Y reload the zebra already does:
  ```
  not   d2                 ; -1 where d >= TH   (existing)
  movbu (a0),d0            ; Y   (moved up from the zebra block; the zebra reuses d0)
  mov   d0,d3
  add   -FLOOR,d3
  asr   31,d3              ; -1 where Y < FLOOR
  not   d3
  and   d3,d2              ; edge only above the floor
  and   0x0202,d2          ; (existing) ...
  ```
  Net +5 instructions per cell of about 32 (I, +15 %; cadence U). Starting values: LOW 32, NORMAL 20, HIGH 0 (**U**: black level unknown;
  decide by the floor sweep builds, section 6). HIGH 0 keeps one level that still peaks on dark subjects. FLOOR 0 must equal sens2 output exactly.
- `AVG2` (optional, default off): replace each of Y(x,y), Y(x+1,y), Y(x,y+1) by the sum of two adjacent luma samples (+0 and +1, +4 and +5, +3840 and +3841),
  thresholds doubled (128 / 80 / 48), floor compared against the sum (2 x FLOOR). Cost about +7 instructions per cell. Gain depends on whether adjacent samples have
  independent noise (the display buffer comes through a scaler: **U**; independent samples give about 1.4 x better edge-to-noise, correlated give ~1 x).

**Stage B (only if A leaves speckle): neighbour support.** Keep an edge cell only if one of its 4 cell neighbours is also an edge: noise gives isolated cells, a real
edge gives runs. A post-pass on the plane would flash the noise marks (plane is shown while drawn), so the main loop writes edge/zebra bytes into a 3-row ring
(3 x 160 B at 0xAF1B6B00-0xAF1B6CDF, in the screen-aids free run, runtime only) and a second small loop writes plane row cy-1 from rows cy-2, cy-1, cy. Rows -1 and 120 are
treated as empty. About +230 B of code, about +12 instructions per cell (I). Effect on noise: p -> about 1-(1-p)^4 x p: strong for p <= 5 %, weak above 20 % (model, I). Fine isolated detail
(a single-cell speck in bright light) would no longer be marked: check on the bright test.

Not chosen: temporal persistence (needs a 19.2 KB map or an invisible palette index; palette 4-7 shown as black or transparent is **U**); an adaptive threshold from frame statistics
(textured scenes look like noise); tying the threshold to LIVE VIEW BOOST or gain (setting id and live-view gain RAM not found: **U**, not searched further).

## 4. Patch sites and new code (build spec `e-p1-v26-pkdim`)

Start from `builds/e-p1-v26-sa-sens2.json` (216 ops, never modified). The new spec equals it in every op except one.

| # | Where (RAM / block-0 offset) | Stock | sens2 | New | Note |
|---|---|---|---|---|---|
| 1 | 0x6F1B5F00 / 0x24AE0 | 0xFF | `sa_body`, 561 B | new body, stage A <= 640 B (ends <= 0x6F1B617F); stage B <= 880 B (ends <= 0x6F1B6270). `expect` = 0xFF x len | the single changed op; assemble with `build/toolchain` at the `sa.ld` origin |
| 2 | 0x6F1B1F35 / 0x20B15 | 0xFF x5 | `dc cb 3f 00 00` | unchanged | entry stays; keeps `PEAK_BODY` contract |
| 3 | state 0xAF1B1F10-15 | 0xFF | used by sa | unchanged; stage B adds `RING` byte at **0xAF1B1F1C** | meter spec uses 0x16-0x18, battery spec 0xAF339E10+: no clash |
| 4 | stage B ring 0xAF1B6B00-0xAF1B6CDF (480 B) | 0xFF | 0xFF | none (runtime) | assert 0xFF in stock and sens2 and unreferenced (as `build_sa.py`) |
| - | menu, texts, settings, version digits | - | - | none | version op is already in sens2 (FIRMWARE BODY 2.6) |

Builder: new `research_notes/E-P1 screen aids/build_pkdim.py` (about 40 lines): read `builds/e-p1-v26-sa-sens2.json`, assemble `src/sa_dim.S` (copy of `sa.S`, constants `FLOOR_L/N/H`, `AVG2`, `STAGE_B`)
with `build_sa.assemble`-style calls, replace the one op, `make.apply` + `make.verify`, write `builds/e-p1-v26-pkdim.json`. CLI `--floors L,N,H`, `--avg2`, `--stage-b`. Do not edit `build_sa.py` or `sa.S`.
Candidate names: `e-p1-v26-pkdim` (stage A defaults), tuning builds `-f0`, `-f16`, `-f32`, `-avg`, `-sb` (new specs, never edit one that was flashed).

Free space (read every spec in `docs/specs/` on 2026-12-08):

| Range | Claimed by | My use |
|---|---|---|
| 0x6F1B5F00-0x6F1B6130 | screen aids (sa_body) | replaced in place by my body (same origin) |
| 0x6F1B6130-0x6F1B6CF0 | **#41 meter spec says "from 0x6F1B6130"**; sa_body really ends at 0x6F1B6130 inclusive, so the meter should start at 0x6F1B6132 | stage A: none beyond 0x6F1B617F; stage B: code to 0x6F1B6270 and ring 0xAF1B6B00-0xAF1B6CDF |
| 0x6F33xxxx runs (s0, FL-08, aspect, battery, #17, #49) | others | not used |

Clash with #41: both change `sa_body`. Separate builds do not clash. A merged build must be one `sa.S`: meter code about 350 B + mine, all inside 0x6F1B5F00-0x6F1B6AFF
(the ring starts at 0x6F1B6B00). Listed in section 8.

## 5. Unit tests (host and simulator)

1. Extend a copy of `test/harness.c` / `run.sh` (simulator `mn10300-elf-run`, as screen aids): the C model gains `floor`, `avg2`, stage B; frames with a known noise field, a dark edge (Y < FLOOR, big d), a bright edge, Y = FLOOR-1 / FLOOR / FLOOR+1, each level, PEAKING off, zebra on.
2. **Differential test**: with `FLOOR = 0`, `AVG2 = 0`, `STAGE_B = 0` the plane equals `sa.S`'s plane on 100 random frames x 3 levels (guarantees "disabled = sens2").
3. Registers: d2, d3, a2, a3 and sp preserved; `ret [d2,d3,a2,a3],20` frame; all refusals of sa.S (face task, non-LCD, gate, bad index, through-run) unchanged.
4. pytest `test/test_build_pkdim.py`: the list equals sens2 in every op but the body op; body inside its range, `expect` all 0xFF; entry jmp bytes unchanged; ring and state bytes 0xFF in stock and sens2 and unreferenced; `make.verify` clean; sha256 recorded.
5. Mutation (CLAUDE.md rule): the text mutator used for `sa.S` (constants +/-1, branch senses, add/sub, xor/or, shifts, masks) over the new lines, expect all killed except documented equivalents (e.g. `mov -511,a3` -> -512 in sa.S). Python: AST mutator over `build_pkdim.py`. Report killed / survived and triage each survivor.
6. CRAP: `build_pkdim.py` functions <= 10 complexity, branch coverage reported; threshold 30. Assembly has no CRAP tool: say so.

## 6. Camera test checklist

Set up: `sens2` flashed first (it has never been on a camera): row label PEAKING LVL fully visible, ends left of the value (menu, pop-up, DIAL FUNCTION titles); set PEAKING = R, PEAKING LVL = NORMAL explicitly (a reset camera reads LOW). Tripod, MF lens, face detection OFF, LIVE VIEW BOOST noted (ON/OFF).

| # | Step | Look for / pass |
|---|---|---|
| 1 | **Baseline on `sens2`**: dim uniform wall (live view visibly grainy), LOW/NORMAL/HIGH; dim textured target (printed text page); 5 defocus positions; bright scene. Per case: 5 phone photos of the LCD at fixed distance, plus a 10 s 60 fps video of one sweep | Numbers for AT1. A host script (to write, about 30 lines, Pillow: crop the LCD, count red pixels) gives marked area; red lights only red sub-pixels, so compare areas, not cells. **If NORMAL or LOW on the wall is already <= 1 %: stop, no firmware change** |
| 2 | Flash `pkdim` stage A (floors 0 / 16 / 32 builds if the first floor is wrong) | FIRMWARE BODY 2.6; MF peaking appears |
| 3 | Repeat step 1 scenes and levels | AT1 numbers vs baseline |
| 4 | Dark subject in a dim room (a face or a plant at the edge of visibility) at HIGH | Still peaks (HIGH floor 0) |
| 5 | Bright daylight scene, text and a fence, NORMAL | Same usefulness as `sens2`; no dropout of edges in shadows you care about |
| 6 | Cadence: 60 fps video of a ring turn on the textured target, `sens2` vs `pkdim` | Marks follow the ring within one redraw of baseline; live-view image not stuttering |
| 7 | Regression: face detection ON, AF live view, menu, playback, magnify x7 and x10, movie button, shoot a photo, power off with peaking on | no marks outside MF LV, no hang, photo normal; marks absent from the JPEG (`tools/photo_check.py`: 0 errors) |
| 8 | PEAKING OFF, then R / Ye / W; LOW / NORMAL / HIGH; power cycle | settings kept; colours as before |
| 9 | Stage B (if used): repeat 3-8; also single-cell detail in bright light | speckle gone; fine detail still marked |

## 7. Risks and rollback

| Risk | Effect | Mitigation |
|---|---|---|
| Body longer: slower redraw | lag or stutter of live view | stage A is +15 % per cell (I); `MASK` 2 (redraw every 3rd pass) is one constant; step 6 decides |
| Floor too high | peaking dies in dark scenes | HIGH floor 0; floors are build constants, sweep builds |
| Ring (stage B) overlaps other code | crash on first MF live view | assert 0xFF + unreferenced; stays inside the proven run |
| sens2 label never flashed | PEAKING LVL clipped | fallback `build_sa.py --label "PK LEVEL"` (83 px) or the pinned `sa-sens` as base |
| Reset camera reads LOW | test at the wrong level | set the level in step 0 |

Recovery: the hook sits after the card-update decision 0x6F1BB018 (V, focus-peaking README): hold OK at power-on and update with the previous build
(`e-p1-v26-sa-sens` or stock restore). Peaking only runs in MF live view, so a faulty body cannot affect start-up. Camera restore gate (stock) before a release.

## 8. Decide before build

1. Start from `sa-sens2` (label untested) or the pinned `sa-sens`: recommend `sens2`; flash it alone first.
2. Pass numbers in AT1 (the 25 % / 1 % / 70 % are proposals).
3. Floors L/N/H (32/20/0 are guesses; the black level of the live-view buffer is **U**) and whether NORMAL may change from v25 behaviour in dark cells (the issue says reduce false marks, so yes; confirm).
4. Measurement route: phone photos plus a host count script (recommended), or a diagnostic build that draws a bar of the marked-cell count (adds about 60 B, state 0xAF1B1F1E-1F).
5. AVG2 and stage B: build only if stage A fails AT1.
6. Merge order with #41 (meter) and #49 (compositor): both rewrite `sa_body`; one `sa.S` must carry all changes if they ship together. #49's note says `PEAK_BODY` stays 0x6F1B1F35.
7. Whether the body should read LIVE VIEW BOOST (setting id not found) to raise the floor automatically: out of scope unless the owner asks.

## 9. Dependencies

#38 (SA-01 peaking, closed) and #40 (PEAKING LVL, sens camera-passed, sens2 pending flash). Related: #41 meter (same body, free-run clash above), #43 zebra (index 3 unchanged), #49 compositor.
