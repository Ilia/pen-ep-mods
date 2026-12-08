# Spec: issue #109 (AP-12), pre-capture feasibility: full-resolution no-go, live-view pre-roll deferred, release lag measured first (`e-p1-v26-preroll`, not recommended yet)

Issue: https://github.com/Ilia/pen-ep-mods/issues/109 (AP-12 "Pre-capture feasibility", P3, research). Prerequisites named in the issue: AP-11 (#108), PL-08, ST-06, ST-07. Date 2026-12-09. Static research. Nothing built, flashed or run on the camera. Nothing in the repo was changed except this file.
Labels: **V** read from the bytes (address given) or a camera-passed note, **I** inferred, **U** needs a camera measurement or an owner decision.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Stock = `OLY_E_068_1402_0000_0000.BIN`, block 0 = `build/OLY_E_068_1402_0000_0000/b0.bin`. Base for any build = the 2.6 release `builds/e-p1-v26.json` (pinned, never edited).
Owner framing: features are built into the firmware; no runtime plugins.
Read with: `issue-108-electronic-shutter.md` (the shutter and the sensor-mode facts, option (c) silent capture), `issue-52-live-view-screenshot.md` (frame address, layout, `sd_put`), `issue-88-sd-card-access-api.md`, `issue-118-performance-probe.md` (timer `get_time` 0x6F2A4326), `issue-81-interval-shooting.md` (release API, key post), `research_notes/E-P1 performance/README.md`.

## 0. Verdict

| Meaning of "pre-capture" | Verdict | Effort | One line |
|---|---|---|---|
| (a) **Full-resolution** frames kept before the press | **No** | not estimated | Needs continuous full-resolution still readout with the shutter open. That is #108 option (b), which is no-go. Stock "continuous" shooting is one mechanical cycle per frame (I), not a readout stream |
| (b) **Live-view pre-roll**: a RAM ring of live-view frames, saved after a full press | **Feasible, defer** | M (S on top of #52) | Frames are 320 x 240 (V), no EXIF, no JPEG. RAM for a useful ring is not free: the scratch pool holds 4 grey frames (about 130 ms), more only from unused rows of the live-view buffers (U) |
| (c) **Start the still earlier** (shutter-lag cut: half-press pre-arm, AF / AE lock) | **Measure first, no safe cut found** | S for the measurement, M for a pre-arm | The stock half press already does AE lock, aperture preset and AF (V strings). No fixed software delay was found on the release path (V scan). Our only safe lever is a virtual half press through #81's release API, and it keeps AE / AF stale (I) |

Recommendation: **do not build now.** Run the no-build lag measurement L1-L5 (section 6) and #52's canary first. If the owner still wants a pre-roll after seeing a 320 x 240 grey frame, build (b) as a small add-on to #52 (stage A below). (a) stays closed unless #108 stage E is ever approved.

## 1. Goal and acceptance (from the issue)

| ID | Issue wording | Pass if (this spec) |
|---|---|---|
| AT1 | Measured feasibility and no-go conditions; if viable, bounded canary, then trigger / cancel test with correct frame order, valid files and no capture corruption | Section 0 and 3 give the verdicts and the numbers. The canary (stage A, section 5) is specified but not recommended before the camera answers in section 7 |
| AT2 | Invalid / unavailable inputs and incompatible contexts: no partial state, hang or unrelated settings change; baseline when disabled | Ring and save are gated like #52 (`ctx_ok`); feature off = no code runs (section 5.4) |
| AT3 | Regression per COMMON.md: P / A / S / M, ART, menu, playback, capture, power cycle, file decoding | `docs/camera-checklist.md` rows 1-13; `photo_check.py` 0 errors (section 8) |
| AT4 | Evidence: hashes, inputs, expected vs actual, open items | Sections 3 and 6 name every open item; none is closed by this static work |

Non-goals: movie changes, RAW changes, anything that drives the shutter, a new persistent setting (FR2), unsupported hardware promises. Never call `mec shutter ...` handlers or post to the MEC queue (#108 rule).

## 2. Facts

### 2.1 What stock does between half press and exposure (V unless marked)

| Fact | Address / source | Label |
|---|---|---|
| Key events `0x02000100` (half), `0x02000101` (full), releases `0x02010101`, `0x02010100` | #81 3.1 | V |
| Half-press handler `0x6F3C49D6`; take function `0x6F3C4B9C(a0 = ctx, d0 = remote, d1 = flag)` runs in the UI task and **blocks in the trig loop until the shot is over** (loop 0x6F3DB017, state word u16 0x6024482C == 9 ends it) | #81 3.1; read again 2026-12-09 | V |
| The trig module is an event machine: its loop waits for messages (0x6F34A98C, 84 B frame) and reads the key state through 0x6F354310 at 0x6F3DAF50 / 0x6F3DAF71 / 0x6F3DAFA8 / 0x6F3DB057 / 0x6F3DB0B8 | 0x6F3DAEDE-0x6F3DB140 | V |
| Take function start: `0x6F3C997B`, `0x6F39364C`, `0x6F3B8DD4`, `0x6F35EDC2`, then `0x6F3D7F9E(29, ...)` starts the trig module (data call at 0x6F3C4C05) | 0x6F3C4B9C-0x6F3C4C0C | V |
| Exposure and focus have named stages: `[TakeExp]` `mode_start`, **`lock_start`**, `release_ready_start`, **`release_ready_aperture`**, `release_idle_ready`, `release_take_start`, `release_take_end`, `take_continue_start/end`, `lv_start/end`; `[TakeFcs]` `lock_start`, `release_ready_start`, `release_take_start`, `iafok / iafng`, `expose_allow`, `expose_ack`, `af_abort` | strings 0x174288-0x174D45 | V strings, **I** that half press runs the `lock` / `release_ready` stages (AE lock, aperture preset, AF) and full press runs `release_take` |
| Stock options that already shorten or remove lag: `RLS PRIORITY S` / `C` (block-1 0x21D878 / 0x21D89A), `ANTI-SHOCK` text rows (block-1 0x21D75E, 0x21C4AC, 0x21C8C4), `S-AF AEL/AFL`, `C-AF AEL/AFL`, `MF AEL/AFL` (block-1 0x21E680-0x21E69E), C-AF, MF, `LIVE VIEW BOOST` (0x21E888) | UTF-16 text in `b1.bin` | V strings, **I** effects |
| **Fixed software delays on the release path: none found.** The kernel delay `0x6F1A0441(d0)` has 122 callers in block 0 (PF-01 count); none lies in the trig / take code 0x6F3C0000-0x6F3E0000 or in the MEC code 0x6F1C8000-0x6F1CB000; the three in the capture-side range 0x6F560000-0x6F580000 are at 0x6F564485 (`d0 = 0`, a yield), 0x6F56C7C2 (`d0 = 2`, a poll loop) and 0x6F574B11 (a wrapper). The Anti-Shock delay code is still not found (#108 2.4) | scan of `b0.bin`, caller list 2026-12-09 | V scan, **U** for the Anti-Shock path |
| The still starts a different sensor mode from live view: mode words 0x82001043 / 0x82001003 / 0x82001843 / 0x820000C1 / 0x82000001 (the last 0x82000001 = full readout, I), mode cell 0x6025F5B4 | #108 2.3 | V constants, I roles |
| The mechanical shutter is driven by the MEC task from per-body calibration; stock order close / charge / open is **not traced** | #108 2.1, 2.2 | V, U |
| Live view runs with the shutter open and the sensor in a thinned mode; the mov job is 640 x 480 in / out with a second 320 x 240 output (1280 x 720 with the HD flag) | `live-view-display.md` s2 (0x6F532C3F-0x6F532C9C, 0x6F532D7B) | V constants, I roles |
| Live-view frame rate: **not measured** (the mov task wakes at least every 60 ms; the real rate is U, about 30 fps assumed) | `live-view-display.md` s1; PF-01 | U |

So the lag of a full press splits into: AF (if no half press first), exposure set-up (V stages, time U), sensor mode change live view -> still (U), shutter close / charge / open / expose (U), all driven by messages between tasks, not by `delay` calls. Nothing in the bytes shows a number.

### 2.2 What a live-view frame is (V from #52 and the camera-passed notes)

| Fact | Value | Label |
|---|---|---|
| Buffers | `{0xAE637000, 0xAEA2B800, 0xAE242800}`, 0x3F4800 B each (1920 x 1080 x 2), index u32 0x6025D664, table 0x6F595BE0. Displayed = `table[(idx+2) mod 3]` | V |
| LCD image | 960 x 240 samples at the buffer origin = 320 x 240 pixels (3 samples per LCD pixel), stride 3,840 B, 4-byte groups Y0 Y1 Cb Cr. Used bytes per row 1,920; the right half of each row is junk | V (camera, `diag-channels`) |
| Luma of LCD pixel x on a row | `base + 3840*y + 4*floor(3x/2) + (3x mod 2)` | V |
| Chroma order | not settled; #52 S0.4 settles it | U |
| Frame sizes | grey 320 x 240 = **76,800 B** (150 sectors, exact); 4:2:2 320 x 240 = 153,600 B; LCD region 960 x 240 x 2 = 460,800 B; full raw 240 rows x 3,840 = 921,600 B | V arithmetic |
| Copy cost of one 320 x 240 luma pass from the uncached buffers | about 5 ms (I, +-2x; CPU clock U); PF-01 counts 57,600 uncached byte loads for the peaking draw | I |
| Other outputs (HDMI, EVF) use other display-size indices; only index 0 = LCD 960 x 240 was read | `frame-format.md` Q2 | V |
| Rows 240-1079 of each buffer are **not shown on the LCD**. Whether the live-view job writes anything there in LCD mode is **U** (#52 uses rows 600-1079 of the idle buffer as scratch under the same assumption) | #52 3.3 | I, U |

### 2.3 RAM that a ring could use

| Region | Size | State | Label |
|---|---|---|---|
| Scratch RAM 0x6F5CC830-0x6F625200 | 362,960 B | not image-loaded; claimed: #102 `RGBR` 0x6F5CD000-0x6F5CE7FF, #103 `WHL2R` 0x6F5CE800-0x6F5CE8FF, **#83 pool 0x6F5D0000-0x6F61FFFF (327,680 B)** + state 0xAF5CF000-0xAF5CF3FF | V (README) |
| Unclaimed scratch | 0x6F5CC830-0x6F5CCFFF (2,000 B), 0x6F5CE900-0x6F5CEFFF, **0x6F620000-0x6F625200 (20,992 B)** | free, **not enough for one 76,800 B frame** | V arithmetic |
| #83 pool alone | 327,680 B = **4 grey frames (307,200 B) + 512 B header** | only if the owner releases #83's pool (no runtime plugins) | V arithmetic |
| Unused rows of the three live-view buffers | 3 x (1080 - 240) x 3,840 = 3 x 3,225,600 = 9.68 MB | free only if the live-view job writes rows 0-239 only (U); invalid in HDMI / EVF (gate) | U |
| Stock heap (`0x6F2001A6` alloc, `0x6F200224` free) | the buffered still path takes 24 MB (4032 x 3024 x 2) at 0xA1C0D260 and up to 192,280 B per halation shot | free size at live-view time **U**; a big ring could starve the still | U |
| Seg A tail 0x6F4BE850-0x6F4CFFFF | camera-probed (M0) | **do not claim** | owner rule |

### 2.4 Write time

The SD write is the stock whole-file write, cmd 0x71, one contiguous buffer, synchronous (#52 2.2); speed through it is **U**, and #52 S0.6 measures the freeze for a 921,600 B file. Until then (arithmetic only, rates assumed):

| File | Bytes | at 2 MB/s | at 5 MB/s | at 10 MB/s |
|---|---|---|---|---|
| 4 grey frames + 512 B header | 307,712 | 154 ms | 62 ms | 31 ms |
| 8 grey frames | 614,912 | 307 ms | 123 ms | 61 ms |
| 30 grey frames (1 s at 30 fps) | 2,304,512 | 1.15 s | 460 ms | 230 ms |
| 8 frames 4:2:2 | 1,229,312 | 615 ms | 246 ms | 123 ms |

Plus FAT allocate, delete-if-exists, directory entry (U, tens of ms). During the write the mov task is blocked and live view freezes (#52).

## 3. Option (a): full-resolution pre-capture, no-go

Reasons, in order:

1. A still readout is a single-shot sequence: sensor mode change, shutter cycle, readout, develop. Keeping the 12 MP sensor streaming at full size while live view runs has no evidence in the bytes; the sensor mode words (#108 2.3) switch between thinned live-view modes and one full-readout word, never a still stream (I).
2. A full-resolution frame is 4032 x 3024 x 2 = 24.4 MB as 4:2:2 (the stock develop buffer is the same size, V). Two frames exceed any RAM we know to be free (U on the heap).
3. Stock "continuous" shooting (`take_continue_start/end`) cycles the mechanical shutter per frame (I). Shooting before the press would mean cycling the shutter on its own, which is outside the stock sequence and forbidden (#108 rule).
4. The issue itself says "only if safe continuous still readout and sufficient buffer capacity exist". Neither is shown, and #108 (b) closes the first.

Decision: **no-go.** What would reopen it: #108 stage E approved and a camera measurement showing a continuous full-readout mode with the shutter open (not planned).

## 4. Option (c): lag, and what can be cut safely

| Idea | Verdict | Why |
|---|---|---|
| Use stock options: MF or C-AF, `RLS PRIORITY` setting, `ANTI-SHOCK` off, hold half press | **No code. Tell the owner.** | They are stock (V strings). L1-L5 measure what each is worth |
| Remove a fixed delay | **Nothing to remove** | none found on the release path (2.1); the Anti-Shock delay stays U |
| Skip `release_ready_aperture` or the exposure lock | **No** | changes exposure, risks a wrong frame (I) |
| Shorten the sensor mode switch or the shutter sequence | **No** | MEC / calibration, #108 rule |
| **Virtual half press** after live view starts (a held `0x02000100` through #81's `rel_start` and its virtual key state hook 0x6F354310) | **Possible, not recommended** | AE and AF would stay locked at an old scene, the lens aperture stays at the shooting value (I), sleep timers need #81's keep-alive. A dial or a button already does this by hand (AEL/AFL). Needs #81's U facts first (polarity of 0x6F354310) |
| C-AF kept running in live view, full press without a new AF | **Stock** | already what C-AF does; no build |
| Timing recorder: stamps of the trig state 0x6024482C, MEC cells 0x601E7328 / 0x601E73FE and mode cell 0x6025F5B4 from a 1 ms soft timer | **Optional diagnostic, S** | read-only, no hook on a shutter / trig site (#108 rule); needs #118's timer unit proof (T0). The 1 ms list of 0x6F29E528 (kind 0) and its real period are U |

Conclusion for lag: measure with a phone first (section 6, L1-L5). No byte patch is proposed.

## 5. Option (b): live-view pre-roll, design (not recommended to build before section 7)

### 5.1 What it is

A ring of N grey 320 x 240 frames filled once per mov pass (or every k-th) while live view runs. After a full press and the capture, when live view is back, one `sd_put` writes the ring as one file. The photo is the stock still; the pre-roll file is a separate diagnostic-quality clip (no EXIF, no JPEG, 320 x 240 grey). That is #108 option (c) with a time axis.

### 5.2 Components

| Part | Detail | Size | Label |
|---|---|---|---|
| `pr_tick` (registered with `SDK_PRE_TICK`, #84) | guards as #52 `ctx_ok` (through == 60 at 0x6025D328, LV byte 0x601F79AD == 1, display-size leaf 0, gate 0x6F5220CB == 0); copy the 320 x 240 luma (formula 2.2) of `table[(idx+2) mod 3]` into slot `head`; stamp `get_time()` (0x6F2A4326) in the slot header; `head = (head+1) mod N` | about 150 B C | I |
| Freeze (the "press" marker) | read-only: the trig state word u16 0x6024482C leaves its idle value (idle value **U**; 9 = end, V). Set `frozen = head` once; stop filling. If a mov pass does not run between the press and the end of live view, the marker is lost: **U**, fallback = freeze on half press (`0x02000100` seen through #87's observer tap) | 20 B | V cell, U values |
| `pr_save` | when live view is back (guards true) and `frozen`: file `PRddhhmm` + `PRL` in `SHOTS/` (11-byte name, as #52); layout: 512 B header (`"PRL1"`, w, h, format 1 = grey, N, start slot, per-slot `get_time` deltas), then N x 76,800 B in slot order; one `sd_put` | about 100 B C | I |
| Ring RAM | **decision D1.** Candidates: #83's pool if released (N = 4), unused buffer rows (N up to 40, U), heap (U) | | U |
| State | header in the ring's first 512 B; no fixed RAM cell, no setting, no persistent store | 0 | I |

Total code about 256 B of the shared C image (`.text` 0x6F334200-0x6F335FFF, assert 0x1E00, #84), request as a sub-budget. No stock byte is patched by stage A.

### 5.3 Numbers the design implies

| Item | Value | Label |
|---|---|---|
| Frame period | about 33 ms (30 fps assumed); real value from #118 P0 line 7 | U |
| Pre-roll length | N x period: 4 frames about 133 ms; 8 about 270 ms; 30 about 1 s | I |
| CPU cost | about 5 ms per frame copied (I), so about 15 % of a 33 ms pass; stacks with peaking / zebra on the same pass | I |
| File size | 512 + N x 76,800 B (4 frames = 307,712 B = 601 sectors) | V arithmetic |
| Freeze on save | table in 2.4 | U |
| Last frame vs exposure | the last ring frame is older than the exposure by the stock lag (L1-L5) plus up to one pass | I |

### 5.4 Safety

- No shutter command, no MEC post, no `0x6F3C4B9C` call, no hook on a trig / take site. The freeze reads a cell.
- Never write to SD during a capture: `pr_save` runs only after the guards are true again (as #52 S1.5).
- Never touch rows 0-239 of any buffer. Ring in buffer rows 240+ only if the gate "display-size leaf == 0" holds on every pass and the ring is dropped (not saved) when it turns false; saved data must come from RAM that the still pipeline does not own (U, D1).
- Off = the tick returns on its first test (an `ov_user`-style bit of #49 / #50, D2); no code path runs in a build without `e-p1-v26-preroll`.

### 5.5 Patch sites

| # | Address | Block-0 offset | Stock -> new | Size |
|---|---|---|---|---|
| 1 | `pr_tick`, `pr_save` in the shared C image (`SDK_PRE_TICK(pr_tick)`, one call from the #52 save path) | in `.text` at 0x6F334200- | link, no stock byte | **<= 256 B**, request in D3 |
| 2 | ring and header RAM | by D1 | none (run-time RAM) | 307,712 B (N = 4) |
| 3 | trigger | none in stage A (the canary freezes on a timer, as #52's canary) | | 0 |

**No stock byte is patched.** Builder `research_notes/E-P1 pre-capture/build_preroll.py` (a new folder, to be created by the implementer) starts from `e-p1-v26-shot` (#52) and adds the two functions to the shared link. Build spec `builds/e-p1-v26-preroll.json` (new, never edit an existing one); canary `e-p1-v26-prerollc` (N = 4 from #83's pool range, fills for 10 s after live view starts, freezes and saves on its own, once per boot).

## 6. Camera test plan

### 6.1 Without a build (the owner, a phone at 240 fps with sound)

| # | Step | Look for | Pass |
|---|---|---|---|
| L1 | MF, no AF, kit lens or manual lens, full press with no half press, 10 shots; film the finger on the button and the shutter | frames from button movement to the first click | lag = frames / 240; write the median |
| L2 | S-AF, full press directly (AF runs), 10 shots, same subject | same | AF share = L2 - L1 |
| L3 | S-AF, half press until the beep, wait 2 s, full press | same | pure shutter lag after AF |
| L4 | C-AF, then L2 | same | C-AF effect |
| L5 | L3 with `RLS PRIORITY C` vs `S`, `ANTI-SHOCK` off vs 1 s, `LIVE VIEW BOOST` on vs off | same | which stock option moves the number |
| L6 | LV frame rate: film the LCD showing a stopwatch, count distinct frames per second (#118 M3) | fps | fills 2.3 U |
| L7 | Write speed: a 10 s burst, bytes / lamp-on time (#118 M2) | MB/s | fills 2.4 U |

Decision rule: if L3 (shutter lag after AF) is under about 100 ms the owner gains nothing from a pre-arm, and pre-roll is the only remaining reason to build (b). If L3 is large, the cause is the sensor / shutter sequence (not changeable, #108).

### 6.2 With #52 / #118 builds (already specified elsewhere)

| # | Step | Look for | Pass |
|---|---|---|---|
| P1 | #52 canary S0.2-S0.6 | RAW frame decodes, freeze time for 921,600 B | gives 2.4 and the grey / chroma format |
| P2 | #118 `perf` P0 line 7 | pass period and jitter | gives the frame period |
| P3 | #118 step T0 | timer unit | needed for the recorder and for `pr_tick` stamps |
| P4 | Write 0xA5 into the top row of rows 240-1079 of each buffer in a #52-style probe and read them 2 s later in LCD mode, HDMI mode | still there / overwritten | answers 2.2 / D1 (unused rows) |

### 6.3 Canary `e-p1-v26-prerollc` (only after 6.1 and 6.2 and an owner yes)

| # | Step | Pass |
|---|---|---|
| C1 | Flash, P mode, live view, hand waving, wait 15 s | one freeze, status digit 0, `SHOTS/PRddhhmm.PRL` = 307,712 B |
| C2 | Computer: 10-line Python reading the header and slot 0..3 | four 320 x 240 grey pictures, hand moving in order, `get_time` deltas about equal to the pass period |
| C3 | Take a photo during the wait, then wait | no file during the capture; the photo passes `photo_check.py`; the file appears only after live view is back |
| C4 | Menu, playback, magnify, HDMI plugged in, movie: no file, no hang | stock behaviour |
| C5 | 20 saves in a row, power cycle | no stall growing, card clean, camera starts |

## 7. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| Ring in buffer rows 240+ overwritten by the job or the still pipeline | wrong frames in the file (never in the photo) | U (P4) |
| Ring in heap starves the 24 MB still develop | corrupt or lost photo | U; **never use the heap** without a measured free size |
| #83's pool released for the ring then wanted by a loader | RAM overlap | decided in D1 |
| `pr_tick` cost adds to peaking / zebra passes | live view drops frames | I; L6 with and without |
| Save too close to a capture | file task busy, photo write delayed | I; guards as #52 |
| Freeze marker missed (no mov pass between press and capture) | ring not frozen, file shows the wrong time | U; fallback in 5.2 |
| Any shutter / MEC interaction | | none by design; builder test scans for it (8) |

Rollback: flash the pinned 2.6 release (or stock) with the updater, hold OK at power-on for recovery. The canary changes no setting and no stock byte (stage A), so there is nothing to restore except the files on the card (`SHOTS/PR*.PRL`).

## 8. Tests, mutation, CRAP (for the implementer, if stage A is ever built)

| Item | Detail |
|---|---|
| Simulator (`mn10300-elf-run`, stage-0 harness) | `pr_tick`: each guard false -> no copy, no stamp; guards true -> slot `head` holds the 76,800 luma bytes at the offsets of 2.2 (x = 0..319, even `6x`, odd `6x-1`); `head` wraps at N; frozen state stops filling and records `head`; `pr_save`: one `sd_put` with the header and N x 76,800 B in slot order starting at the oldest; a fake RPC at 0x6F1BC9E7 sees cmd 0x71, `+28` bytes = 512 + N x 76,800 |
| Host model (Python) | header pack / unpack; ring-order unroll equals the C result for every `head` and N in {2, 3, 4, 8}; PIL decodes frame k as 320 x 240 `L` |
| Builder test | every `expect` byte; **the linked image contains no `call` to 0x6F1CA1A7 or to 0x6F1C8FD0-0x6F1C921C and no store to 0x601E7328-0x601E73FE** (byte scan, as #108 section 7); the new bytes lie only inside the claimed `.text` budget and the ring range |
| Mutation | text mutator for the C against the simulator tests (operators, constants, branch senses, the formula offsets), mutmut for `build_preroll.py`; report score and every survivor (missing test or equivalent). Target: no survivor in `ctx_ok`, the luma offset, the wrap, the byte count |
| CRAP | threshold 30; `pr_tick`, `pr_save`, `ctx_ok`, `ring_next` each complexity <= 10; coverage from the simulator if measurable, else say not measured. Python: coverage.py branch + radon |
| Regression | `docs/camera-checklist.md` rows 1-13 with the build; startup time within noise of `e-p1-v26-s0`; live-view cadence (L6) with and without the build |

No code was written for this research, so there are no mutation or CRAP numbers yet.

## 9. Decide before build

| ID | Question | Why it matters |
|---|---|---|
| D0 | Build (b) at all? The pre-roll is a 320 x 240 grey side file, not a photo. Defer until L1-L7 and #52's canary are in | value vs cost |
| D1 | Ring RAM: release #83's pool (N = 4, about 133 ms), use unused buffer rows (needs P4; N up to 40), or both | the length of the pre-roll; #83's claim |
| D2 | On / off: a #49 `ov_user` bit, an Fn value of #28, or always on in the canary only | no persistent setting (FR2) |
| D3 | Where the 256 B live: a sub-budget of the shared C image (#84, `.text` 0x6F334200-0x6F335FFF, assert 0x1E00) or #52's `shot` unit (0x6F33DC00-0x6F33DEFF, 768 B budget) | no free run is claimed by anyone for this |
| D4 | Freeze trigger: the trig state cell 0x6024482C (idle value U) or half press through #87's tap | needs the probe values (#108 P1 style) |
| D5 | Grey only, or 4:2:2 after #52 S0.4 settles the chroma order (doubles the file) | file size, RAM |
| D6 | Is a stored 640 x 480 job input frame readable (the mov job input, `live-view-display.md`)? It would raise the ring frame to 640 x 480 | U; a one-line read probe |
| D7 | Does the owner want a lag recorder (timer tick, read-only) inside #118's perf unit? | gives the phase split without a phone |
| D8 | Virtual half press (#81 rel API) as a feature: wanted at all after L3? | AE / AF staleness |

## 10. Cross-spec clash bullet and free-space row (paste into the README when this spec is merged; not edited by this task)

- **Pre-capture (#109):** `e-p1-v26-preroll` (not recommended yet) is a client of #52 (`sd_put`), #84 (`SDK_PRE_TICK`) and #118 (`get_time` 0x6F2A4326). It patches **no stock byte**, hooks no shutter, trig or take site (0x6F354310 and 0x6F3C4B9C stay with #81), posts nothing to the MEC queue (0x6F1CA1A7) and writes no MEC cell (0x601E7328-0x601E73FE). It reads the trig state word 0x6024482C. Its ring (307,712 B for N = 4) needs the **#83 pool 0x6F5D0000-0x6F61FFFF** or the unused rows of the live-view buffers (D1); the unclaimed scratch 0x6F620000-0x6F625200 (20,992 B) and 0x6F5CE900-0x6F5CEFFF are too small for a frame. Seg A tail untouched.

| Range | Spec |
|---|---|
| none claimed; request **256 B** as a sub-budget of the shared C image `.text` 0x6F334200-0x6F335FFF (or #52's 0x6F33DC00-0x6F33DEFF unit), no fixed RAM; ring RAM per D1 (#83 pool 0x6F5D0000-0x6F61FFFF if released, N = 4) | #109 pre-capture (`e-p1-v26-preroll`, diagnostic only, deferred) |
