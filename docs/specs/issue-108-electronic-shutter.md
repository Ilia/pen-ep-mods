# Spec: issue #108 (AP-11), electronic shutter feasibility: verdict per option and a read-only probe (`e-p1-v26-esprobe`)

Issue: https://github.com/Ilia/pen-ep-mods/issues/108 (AP-11 "Electronic shutter feasibility", P3, research). Date 2026-12-09. Static research. Nothing built, flashed or run on the camera. Nothing in the repo was changed except this file.
Labels: **V** read from the bytes (address given), **I** inferred, **U** needs a camera measurement or an owner decision.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Stock = `OLY_E_068_1402_0000_0000.BIN`, block 0 = `build/OLY_E_068_1402_0000_0000/b0.bin`. Base for the probe = the 2.6 release `builds/e-p1-v26.json` (pinned, never edited).
Owner framing: features are built into the firmware; no runtime plugins. The probe is a diagnostic build, never a release.

## 0. Verdict

| Option | Verdict | Effort | Why in one line |
|---|---|---|---|
| (a) EFC: sensor reset as first curtain, mechanical second curtain | **No-go now. Probe-gated.** | XL if ever | The shutter is driven by the MEC task from per-body calibration tags (V). No static evidence that the still path can start the sensor reset at a chosen time or run the second curtain alone (U). Wrong timing can fog or clip the frame and, worse, leave the shutter in an unexpected state |
| (b) Full-resolution electronic, shutter held open | **No-go** | not estimated | Needs a full-resolution still readout with the shutter open, exposure by reset-to-read delay, and a change to the stock close / charge / open sequence. None is proven, all are U, and the mechanical risk is the highest of the three |
| (c) Silent capture from live-view frames | **Go, conditional** on #49 / #52 / #88 (`sd_put`) | M (S on top of #52) | Live view is already an electronic exposure with the mechanical shutter open (I). #52 already gives a readable frame and a stock SD write. The cost is resolution (LCD-size, about 0.08 MP, U for more) and no JPEG / RAW / EXIF |

The honest answer to AP-11-FR1 ("can the E-P1 do fully electronic still capture"): **not shown, and not provable statically.** The sensor mode table (section 2.3) has a full-readout mode word, but whether the timing generator accepts a still exposure without the shutter is only answerable on the camera (U). Option (c) is the only one that avoids the question.

## 1. Goal and acceptance (from the issue)

| ID | Issue wording | Pass if (this spec) |
|---|---|---|
| AT1 | Evidence-backed feasible / no-go decision; if feasible, a separate approved experiment verifies full-res still, exposure, artifacts and safe return to the mechanical path. No shutter unlock without proof | Section 0 and 3. The experiment (stage E, section 6) is **not** specified for build; it needs the owner's approval after probe P |
| AT2 | Negative / fallback: no partial state, hang or unrelated change; baseline available when disabled | The probe writes nothing (section 5). Any later (c) build is off by default and does not touch the shutter commands |
| AT3 | Regression: `docs/camera-checklist.md` rows 1-13 | Section 7 |
| AT4 | Evidence: hashes, inputs, expected vs actual, open items | Section 6 table; open items stay open until run |

Non-goals: unlocking, forcing or sequencing the shutter; movie changes; a new persistent setting; flashing from this task.

## 2. Facts

### 2.1 The mechanical shutter is a MEC task with a command set (V)

| Fact | Address | Label |
|---|---|---|
| Debug-shell group `mec`, sub-group `shutter`: table entry `{"shutter", 0x6F1C8F8A}` at 0x6F2EDA64 (siblings `mirror` 0x6F1C8BD9, `still` 0x6F1C93D0, `lsnc` 0x6F1C9441, `info` 0x6F1C8B8B) | 0x6F2EDA64 | V |
| Shutter sub-commands (table 0x6F2EDAF8, 10 rows, 8 B each): open 0x6F1C8FD0, close 0x6F1C8FE9, on 0x6F1C9002, off 0x6F1C9087, ready 0x6F1C90AE, set 0x6F1C9117, start 0x6F1C91AE, stop 0x6F1C921C, prmout 0x6F1C92A9, info 0x6F1C93B6 | 0x6F2EDAF8 | V |
| Usage strings: `mec shutter on [0:Normal, 1:Dark]` (0x6F2EDC50), `mec shutter set [expose_time[us]]` (0x6F2EDC2C), `MEC_SHUTTER_CONTROL_PRM Output` (0x6F2EDEEA). "Dark Expose" and "Normal Expose" texts at 0x6F2EDE96 / 0x6F2EDE87 | strings | V |
| Every command stores a code in the halfword **0x601E7328** and posts a request block at **0x601E7310** with the MEC post routine **0x6F1CA1A7**: `ready` = 2 (and waits on the flag word 0x601E7338 until the "ready_post" callback 0x6F1C90FD clears it), `start` = 4 (fills four callbacks 0x6F1C9243 / 0x6F1C9270 / 0x6F1C9283 / 0x6F1C9296 at 0x601E7310-0x601E731C and the word 0x601E732C = -1), `stop` = 5, `off` = 0 | 0x6F1C90B1-0x6F1C9240 | V |
| `on` writes the **dark flag** byte **0x601E7330** (0 normal, 1 dark expose: front curtain stays closed, used for dark frames) | 0x6F1C9059 | V |
| The MEC state halfword **0x601E73FE** is read and written across the MEC code (21 references in 0x6F1C9F83-0x6F1CABB5) | 0x6F1CA1B8, 0x6F1CA1E6 ... | V reference list, **I** that it is the state-machine state |
| The shutter task wrapper is `cam_shutter` / `SH_RES` (task created around 0x6F28C363, label strings 0x6F326DAC / 0x6F326DB3, queue pointer 0x6022FABC) | 0x6F28C363, 0x6F28C776 | V strings, **I** role |
| The pulse timing (first and second curtain channels, charge, travel) comes from per-body calibration tags in the prm store (cells 0x601E73E8-0x601E73FA), **not** from the firmware | earlier read | I (values **U**) |

### 2.2 Capture sequence, release to file (what is known)

| Step | Evidence | Label |
|---|---|---|
| Key events `0x02000100` (half) and `0x02000101` (full) reach the trig task; take function 0x6F3C4B9C; #81's state poll hook is 0x6F354310 | #81 spec | V |
| The still drive setting wait loop (candidate for the stock delay) at 0x6F3C4AB9 | earlier read | I (**the Anti-Shock code was not located**, section 2.4) |
| The cam module has a debug capture command `cam capture [Mode]` (usage 0x6F2754D1): Mode 00 StillCapture, 30 MovieCapture, 40 MovieCapture x2, **50 Exp Capture** ("(cam_debug) Exp Capture Start" 0x6F275443; handler 0x6F27639C-0x6F2763F6) | 0x6F2754D1, 0x6F275443 | V strings and code, **I** that Mode 50 is an exposure-only capture |
| Capture steps seen in the cam debug path: sub-ops 8, 0, 1, 4 of command 7 | earlier read | I |
| Still take, close shutter -> charge -> open and sensor reset / readout around the stock take: the exact command order of the **retail** path was not traced to the bytes | | **U** |

Can steps be skipped for EFC: the structure is "ready (2), start (4), stop (5)" around an exposure with a first and second curtain pulse. Replacing the first curtain with a sensor reset would need the TG reset at the right time and the MEC start to run **without** the first curtain pulse. The dark flag (V, 0x601E7330) is the one stock case where the first curtain does not move, but it is the dark-frame mode, so the sensor gets no light during the exposure; it is **not** an EFC path (I). Whether an "open-then-second-curtain-only" sequence is legal for the MEC state machine is U.

### 2.3 Sensor mode words (V that the constants exist; roles I)

| Mode word | Selector | Reading |
|---|---|---|
| 0x82001043 | 0x6F561ED3 (case 0), 0x6F55D745 | default / live-view still mode |
| 0x82001003 | 0x6F561EDB (case 1), 0x6F55D754 | variant (selected by the byte at (a2)+51 == 3 test, 0x6F55D75A) |
| 0x82001843 | 0x6F561EE3 (case 3), 0x6F55D798 | variant |
| 0x820000C1 | 0x6F561EEB (case 16), 0x6F55D772 | magnify (752x560 native crop, earlier note) |
| 0x82000001 | 27 immediates (0x6F1E39C1, 0x6F2194C3, 0x6F26DD03, 0x6F275A08, ...) | the full-readout mode (**I**, not traced) |

Selectors: 0x6F561EC0 (mode 0, 1, 3, 16; any other code logs 0xE000702) and 0x6F55D738 (reads the live-view type bytes at +22 / +23 / +50 / +64 of the job). Live view uses thinned jobs (1372x510 thinned, AF frame 1344x504 string) (I from the earlier job reading). A full-resolution still readout time and its row skew are **U**.

### 2.4 Anti-Shock and any existing electronic path

| Question | Answer | Label |
|---|---|---|
| Stock Anti-Shock texts | `ANTI-SHOCK ` text index 317 (block-1 0x21D75A, text table 0x21F914, 16 B rows) and `SEC` index 436 (0x21E77E) | V |
| The delay code | **not found** (the text rows have no code reference that is distinguishable from data). Candidate: the drive-setting wait at 0x6F3C4AB9 | **U** |
| Sensor-reset-start exposure in live view or movie | Live view and movie are rolling electronic exposures with the shutter open by definition (I); no still path that reuses them was found | I |
| Factory or test mode capturing without the shutter | The debug shell commands `cam capture` Mode 50 and `mec shutter ...` exist (V). **Whether a retail camera lets anyone reach the shell is U**; nothing in this spec depends on it | V exists, U reachable |

## 3. Options in risk order

| | (a) EFC | (b) full-res electronic | (c) LV-frame capture |
|---|---|---|---|
| Resolution | full 12 MP (U) | full 12 MP (U) | the displayed LV buffer: LCD image 960 x 240 samples = 320 x 240 pixels (V, #52); a larger area only for other outputs (U) |
| Rolling shutter | reset is rolling; second curtain mechanical, so skew = flash-sync-like, small (I) | readout time of the whole sensor, could be 100 ms or more (**U**) | one LV frame time, about 1/30 s class (I, U) |
| Flash | works only if the reset ends before the flash (I) | not possible (I) | not possible: the strobe is tied to the stock still sequence (I) |
| Banding | none expected | strong under 50 / 60 Hz light and LED (I) | strong under 50 / 60 Hz light and LED (I) |
| File | stock JPEG / RAW | a new write path would be needed (U) | uncompressed image through `sd_put` (0x6F341D40, #52 / #88); no EXIF, no ORF |
| Mechanical risk | the second curtain would run alone (U); a wrong state needs the updater to recover | the shutter would stay open across a charge sequence the firmware never intended (U) | **none**: shutter stays open, no command is sent |

Rule for all options: never drive the shutter outside its stock sequence, never send `mec shutter` commands from our code, never leave a command half-posted. Options (a) and (b) are not specified for build.

## 4. Implementation plan

| Stage | Build spec (new, never edit an existing one) | What | Depends on |
|---|---|---|---|
| P | `e-p1-v26-esprobe` | Read-only probe: shows the cells of section 5 on the overlay | #84 C layer, #86 overlay API (or the #118 perf probe overlay) |
| C | `e-p1-v26-silent` (not specified here) | (c): "silent shot" trigger on the #52 path, stays off by default | #49, #52, #88, #34 / #32 for a trigger |
| E | none | (a) / (b) experiment: only after P results and an explicit owner approval; would be a separate spec | P |

Patch-site table: **none.** The probe reuses the hook line and widget of the #86 / #118 probe images; it adds no hook of its own. Code: at most 256 B of C plus 16 B of RAM, location decided in D1.

## 5. Probe design (read-only, harmless)

The probe reads and shows; it does not write any RAM cell outside its own, posts no message, and calls no function in the MEC or cam code.

| Cell | Address | Meaning | Label |
|---|---|---|---|
| MEC command word (hword) | 0x601E7328 | last shell command code (0 off, 2 ready, 4 start, 5 stop) | V cell, I use |
| Dark flag (byte) | 0x601E7330 | 0 normal, 1 dark | V |
| Busy / ready flag (word) | 0x601E7338 | non-zero while a `ready` is waiting | V |
| MEC state (hword) | 0x601E73FE | state machine | I |
| Calibration cells | 0x601E73E8-0x601E73FA | shutter timing tags from the prm store | I (values U) |
| Sensor mode cell | 0x6025F5B4 | mode word in use (5 references, 0x6F56164B, 0x6F561670, 0x6F564975, 0x6F565109, 0x6F56513C) | I |

Pass for the probe: values stay plausible and stable at idle, change in a repeatable way at half press and after a still, and the camera behaves as the plain 2.6 build.

## 6. Camera checklist (owner)

Steps 1-3 need no build.

| # | Step | Look for | Pass |
|---|---|---|---|
| N1 | 240 fps video (phone) of a still at 1/4000 and at 1 s, sound on | number and timing of shutter clicks | gives the stock sequence length (close, expose, charge) |
| N2 | Stock Anti-Shock on, 1 s, press, time the click | delay equals the setting | confirms the text is the delay (I -> V) |
| N3 | Live view at 50 Hz mains light (a fluorescent or LED) | banding in LV frames | sets the (c) banding expectation |
| P1 | Flash `esprobe`. Idle in live view | cells of section 5 | stable, sensible |
| P2 | Half press, full press, record each reading | which cells change | repeatable |
| P3 | Power cycle, repeat | same | same |
| C1 (later) | `silent` shot of a chart in LV | file opens, orientation, colour | decodes on a computer, `tools/photo_check.py` not applicable (not a JPEG) |
| E1 (only if approved) | experiment on a spare body | | **not specified** |

## 7. Regression, test plan, rollback

| Item | Detail |
|---|---|
| Regression | `docs/camera-checklist.md` rows 1-13 with `esprobe` flashed; start-up time within noise of `e-p1-v26-s0` |
| Tests, mutation, CRAP | No code was written for this research, so there are no mutation or CRAP numbers. The probe's builder (if any) follows the pattern of #118: unit tests for the byte-checks and the range assertion, mutation over that file, CRAP < 30 per function. The shutter-free guarantee is a test: the probe image must contain no `call` to 0x6F1CA1A7 or 0x6F1C8FD0-0x6F1C921C (a byte scan in the builder test) |
| Rollback | Flash the pinned 2.6 release with the updater; hold OK at power-on for the recovery path. The probe changes no setting and no shutter state |

## 8. Decide before build

| ID | Question | Why it matters |
|---|---|---|
| D1 | Where does the probe code go? Nearly all of 0x6F33E000-0x6F341FFF and 0x6F346700-0x6F349FFF is claimed (README). Ask for a 256 B slice inside #118's perf unit, or defer P until #84 s0 / #86 exist | no free range that nobody claims |
| D2 | Is (c) wanted before P? It needs none of the shutter facts | (c) can go first |
| D3 | Output format for (c): PPM / BMP via `sd_put`; no JPEG encoder is reachable from our code (U) | resolution and size |
| D4 | Is the retail debug shell reachable? | decides whether any of `mec` / `cam capture` can be used for E, ever |
| D5 | Does the owner want stage E at all (second body, shutter-count cost, risk of an unexpected shutter state)? | go / no-go for (a) / (b) |
| D6 | Anti-Shock delay code: find it, or leave it | not needed by (c) |

## 9. Cross-spec clash bullet and free-space row (paste into the README when this spec is merged; not edited by this task)

- **Electronic shutter probe (#108):** `e-p1-v26-esprobe` reads RAM 0x601E7328, 0x601E7330, 0x601E7338, 0x601E73FE, 0x601E73E8-0x601E73FA and 0x6025F5B4 only; it must not post to the MEC queue (0x6F1CA1A7), call the `mec shutter` handlers (0x6F1C8FD0-0x6F1C921C) or hook any shutter, trig or take site (0x6F354310, 0x6F3C4B9C stay with #81). It shares the overlay widget of #86 / #118.

| Range | Spec |
|---|---|
| none claimed yet; request 256 B code + 16 B RAM at D1 (inside #118's perf unit or an agreed slice; no hook of its own) | #108 electronic shutter probe (`e-p1-v26-esprobe`) |
