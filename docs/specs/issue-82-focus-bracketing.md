# Spec: issue #82 (EX-07) focus bracketing, builds `e-p1-v26-fbprobe` then `e-p1-v26-focusbkt`

Issue: https://github.com/Ilia/pen-ep-mods/issues/82 (EX-07). Related: #46 (lens poll cells, probe pattern), #117 (lens poll compare 0x6F1CFC38, lens commands), #81 (EX-06 interval shooting: shutter release from code, timer; **no spec yet**), #28 (Fn builder), #49 (compositor). Written 2026-12-08 from static research. Nothing here is built or camera-tested.
Labels: **V** read from the bytes (address given), **I** inferred, **U** needs a camera measurement or an owner choice.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Stock = `firmware/OLY_E_068_1402_0000_0000.BIN`.
"Decide before build" items (section 9) are open choices, not guesses.

## 0. Verdict

**Partly feasible. Effort: probe S-M, feature M (L if the shutter must be fired from code and #81 has no answer).** The key question has a static answer: **yes, the stock AF code commands the lens motor by a pulse count through three small wrapper functions, and our code can call the same wrappers** (relative drive 0x6F264409, absolute drive 0x6F264486, read position 0x6F264503). What static analysis cannot give: the size of one pulse in focus distance, the safe pulse range, whether a lens accepts a drive in MF / live view without AF, how the call behaves from our task, and how to detect "shot finished" and fire the shutter. So: **stage P** (probe: one small drive per Fn press, numbers on screen) decides go / no-go; **stage F** (feature) is a bounded state machine. A documented no-go is a valid result (issue FR / AT).
Four Thirds lenses on the adapter: the same two commands are serialised with another prefix byte, so a drive is sent; whether the lens obeys is **U**. Native MFT lenses only in v1 (section 9, D4).

## 1. Goal and acceptance (from the issue)

Bounded focus bracketing on compatible electronic lenses: count and step bounded, distinct valid frames, no promise of stacking. Keep AE/AF, ISO and shutter limits, native drive states and the film burst guard. No new persistent setting unless necessary. Unsupported lenses excluded. Prerequisites listed in the issue: SA-09 (#46), ML-09, ST-06, ST-07 (issue numbers of the last three not checked).

| Id | Criterion (issue) | Pass if |
|---|---|---|
| AT1 | Small bracket on a measured target: focus progression, file count, RAW/JPEG; cancel or lens error stops safely and restores the mode; no-contact lens unavailable | N files for N steps; sharpness peak moves monotonically across the series (Laplacian variance of a ruler target); cancel mid-run leaves lens at start position or a documented position and normal mode; manual lens: feature refuses |
| AT2 | Invalid / unavailable inputs and incompatible contexts: no partial state change, no hang, no unrelated setting | Section 8 steps N1-N8 |
| AT3 | Regression: P/A/S/M, ART, menu, playback, capture, power cycle, file decoding | `docs/camera-checklist.md` rows 1-13; `tools/photo_check.py` 0 errors; film burst guard (row 6) |
| AT4 | Evidence | sha256 stock + builds, probe photos, filled tables, open items written to `research_notes/E-P1 focus bracket/README.md` and the `bodies/e-p1/NOTES.md` test log |

Non-goals: stacking, other bodies, movie, aperture / exposure bracketing, a focus-distance scale in metres (pulses only in v1).

## 2. How stock works (facts to reuse, do not re-derive)

### 2.1 Lens drive wrappers (the answer to the key question)

Each wrapper builds a request on its own stack, runs `0x6F1CF2F8(request)` (lens manager entry, queues it), then posts and **blocks** with `0x6F1A0512` (event word 0x0A61CDAC, timeout -1). Callback 0x6F26468D stores the status and sets the event 0x1261CDAC (via 0x6F1A07CB). Request: +8 halfword **packet type** (3 = native serialiser, 2 = legacy serialiser), +12 halfword **command id**, +14 halfword **argument**. Entry is `call target,[],108` and the wrapper ends `ret [],108` (frame allocated by the call).

| Wrapper | Entry | Type / cmd | Argument | Returns | Stock users (callers) | Label |
|---|---|---|---|---|---|---|
| `lens_drive_rel` | **0x6F264409** | 3 / **4** | d0 = signed 16-bit pulses (offset drive) | d0 = status halfword (0 = ok, I); nonzero prints a debug line | S-AF scan 0x6F25B333, 0x6F25B355 (real AF, steps with signed multiply); 0x6F25A957, 0x6F25AE4C, 0x6F25AF3E, 0x6F25AF66, 0x6F25B522 and more (16 sites) | V code, I meaning (debug string "offset drive value" at 0x6F311F25 is printed around it) |
| `lens_drive_abs` | **0x6F264486** | 3 / **2** | d0 = unsigned 16-bit position (pulses) | d0 = status | 0x6F253B33 (debug: 6000, then 0), 0x6F25516B, 0x6F258BF9, 0x6F25A7C6, 0x6F25C145 and more (16 sites). Debug string "abs drive value" 0x6F311F6F | V |
| `lens_read_pos` | **0x6F264503** | 3 / **11** | a0 = pointer for a u16 result | d0 = status; `*a0` = position (u16 from reply bytes +28 / +29) | 29 sites (AF scan, debug 0x6F254B6D) | V |
| `lens_limit_move` | 0x6F26470A | 3 / 1 | d0 = signed 16-bit (the debug code passes +30000 and -30000 = drive to the near / far end) | status | 0x6F253B5B, 0x6F253B70 (debug only) | V code, I meaning |
| other wrappers | 0x6F264590 (3 / 10), 0x6F26461C (3 / 0x803), 0x6F2640B8-0x6F26438B (0x8000-0x8007, 0x1001, 0x1002, 0x801) | | | | | V list, meaning **U** (not used by this spec) |
| legacy wrappers | 0x6F264787 (type 2 / 0x22, arg), 0x6F264804 (2 / 0x25), 0x6F264883 (2 / 1) | | | | 0x6F2552DF, 0x6F2587B1, 0x6F25DF8C | V list, meaning U |

### 2.2 How a command reaches the lens

| Fact | Address | Label |
|---|---|---|
| Lens manager entry 0x6F1CF2F8 (a0 = request): clears 0x601E9B34, then queues a 24-byte message (callback 0x6F1CF3EA) to the lens queue 0x6F1D6D2D. Type 5 with cmd 33 / 69 is the poll (see #46) | 0x6F1CF2F8, 0x6F1D6D2D | V |
| Message type (request +8) selects the serialiser: table 0x6F2F3030 by type 0..9. **Type 2 -> 0x6F1D75C2** (legacy, command table 0x6F2F3058, 8-byte entries `{cmd + 1, handler}`), **type 3 -> 0x6F1D7D1F** (command table 0x6F2F3158, same entry form). Type 1 -> 0x6F1D74F3 | 0x6F2F3030, 0x6F1D73B2-0x6F1D7439 | V |
| Type-3 table commands: 0, 1, 2, 3, 4, 8, 0xA, 0xB, 0x10, 0x60 (the ring command of #117), 0xF0, 0x800-0x803, 0x1000-0x1002, 5, 6, 7 (ids stored +1). Handler for cmd 2 = 0x6F1D7DCC, for cmd 4 = 0x6F1D7E08, for cmd 0xB = 0x6F1D7E5E | 0x6F2F3158-0x6F2F3257 | V |
| Bus bytes for cmd 2 / 4: packet byte +14 = **0xB0 when `0x6F1D11F8(0) == 0`, else 0xB1**; byte +15 = **0xA2 (cmd 2), 0xA4 (cmd 4)** (0xA0 + cmd). Argument low / high byte are copied to packet +16 / +17 (code 0x6F1D7D42-0x6F1D7D5D). So the **same two commands are sent to both lens classes, with a different prefix byte** | 0x6F1D7DCC-0x6F1D7DE7, 0x6F1D7E08-0x6F1D7E23, 0x6F1D11F8 | V |
| Class predicate `0x6F1D11F8(slot)`: 1 when the lens-type halfword (table 0x601E9A52) is not 2826 and bit 10 is set (poll cmd 69 = native electronic MFT lens, per #46 I); 0 = older style (cmd 33, Four Thirds adapter, I) | 0x6F1D11F8 | V code, I meaning |
| Validity gate in the manager: with `0x601E9B4A == 1` and type 3, commands in 1..7, 0x800-0x801, 0x1000-0x1002 clear the reply block instead (0x6F1D6FD0-0x6F1D7050). What 0x601E9B4A means (setter 0x6F1D11CC, callers 0x6F1D6D18, 0x6F1D827E, 0x6F1D8DE7, 0x6F254813) not traced | 0x6F1D6FD0 | V code, **U** meaning |
| AF code checks the class before its scan (0x6F25D648, 0x6F25DE31: `0x6F1D11F8(0) == 1` and lens state byte `0x6F1DF99C() != 2`) | 0x6F25D648 | V |
| The wrappers share ONE event flag 0x0A61CDAC: two callers at once would mix replies | 0x6F264430 etc. | V, I consequence |
| Stock itself commands large drives: debug routine 0x6F253A57 drives abs 6000, abs 0 and offset +30000 / -30000 on the lens (end stops are handled below the body: **I**) | 0x6F253B33-0x6F253B70 | V |
| Position cells updated by the poll: `pulse[0]` u16 at **0x601E75C6**, count `valid_pls_num` at 0x601E75C4 (#46 map); #117 has it as "ring count or focus position, U". Read-back by `lens_read_pos` is the direct source | 0x601E75C6 | V address, I meaning |
| Lens present: u16 table at 0x601E754E (slot 0) != 0; slot record getter 0x6F1CF5C9 | #46 | V |
| Focus mode prm 0xC021 (0 S-AF, 1 MF, 2 C-AF), S-AF+MF prm 0x8DE1, live view byte 0x601F79AD, mode prm 0xC011 (P 3, A 4, S 5, M 6); getter 0x6F1C0401 (d0 prm, a0 0, d1 0) | `focus-af.md` | V |
| Idle candidates: 0x6023EC70 / EC74 / EC76 (release / AF state, idle = 0 is U, from #117) | | V address, U meaning |
| Fn held: bit 0 of byte 0x601E5CE0 (I; #34 probe P3) | #34 | I |

### 2.3 What is NOT found

- Shutter release from code, the "shot finished" signal, the TakeFcs message for the end of a take (`release_take_end`, name at 0x6F305E53; message table 0x6F30636C holds keys 0x0-0xA04, mapping of names to keys not resolved): **not found, U** (#81 must give the release call; its research is not written).
- Pulse range per lens and pulses per metre: not found (lens info fields `min_pulse[]`, `foc_mov_max[]`, `laf_dis_m[]`, at 0x601E75B4 and the lens record, only dumped in debug text 0x6F2F2823-0x6F2F2A7E): **U**, measure with the probe.
- Which task the wrappers must run in. Stock callers are in the AF / TakeFcs code (0x6F25xxxx, task not traced). Our `s0_lv` tick runs from the wait hook 0x6F52FB4E (live-view display task, I). A blocking call there may stall display: **U**, D2.

## 3. Design

### Stage P: probe `e-p1-v26-fbprobe` (from `builds/e-p1-v26-s0.json`, camera-passed)
New C `fb_probe()`, called from `s0_lv` before `_s0_tick`. Own 5x7 hex font (16 glyphs, about 112 B). Draws: lens present (0x601E754E), class `0x6F1D11F8(0)`, `0x6F1D1217`-style type word (0x601E9A52 slot 0), `fw_get(0xC021)`, `fw_get(0x8DE1)`, `fw_get(0xC011)`, 0x601E75C6, 0x601E75C4, the result of `lens_read_pos`, last status, position before / after the last drive, count of drives, min / max position seen.
**Read only except one action:** edge of Fn held (bit 0 of 0x601E5CE0, 0 -> 1), only when all gates hold (lens present, class chosen by constant, MF or S-AF, live view, display gates of s0, idle cells all 0, not in magnify): call `lens_read_pos`, then `lens_drive_rel(+STEP)`, then `lens_read_pos` again; the next press does `-STEP`. `STEP` constant (start 20 pulses, U), excursion limit `RANGE` (net |pos - start| <= 200 pulses, U): beyond it the press only reads. Each press is one drive; no loop, no timer, no shutter.
Size budget 960 B total (code + rodata) at 0x6F337200.

### Stage F: `e-p1-v26-focusbkt` (feature as a build constant, the build is the opt-in)
State machine `fb_tick()` in the same hook. State bytes: `st` (0 idle, 1 armed, 2 wait-shot, 3 wait-done, 4 restore), `n` (shots left), `k` (steps taken), `start` u16, `pos` u16, `dir` s8. Parameters as constants: `N` (default 5, max 9), `STEP` (pulses), `DIR` (toward infinity / near), `SETTLE` (frames to wait after a drive, U).
Flow: arm (trigger D3) -> read start position -> loop { wait settle; fire shutter (D1) or wait for the owner's own press (manual variant) ; wait capture finished; if k == N-1 done else drive `STEP` * `DIR`, k++ } -> drive abs back to `start` (restore) -> idle. Cancel at any time (half-press while armed in the manual variant, MENU, mode / lens change, lens-present false, gate false): `st = 0`, **no further drive**, one restore attempt only if the lens is still present and class matches.
Guards: every drive target `|pos + STEP - start| <= RANGE`, `RANGE <= 0x7FFF`; refuse when manual lens, class != allowed (D4), magnify on, movie, burst / film-burst setting on (the film burst guard of the issue: read the burst setting, D5), AF busy (0x6023EC7x), battery low is not tested. Never call a wrapper twice at once (state `busy`).
Variants (D1): **M** = manual shutter (owner presses; we advance after each shot) needs only the capture-finished signal; **A** = automatic needs #81's release call.

### Stage B (later): menu / Fn
No new persistent setting in v1. A later stage registers one Fn value in #28's builder (D3). Not designed here.

## 4. Patch sites and new code

| # | Address (block-0 offset) | Stock / base bytes | New | Size |
|---|---|---|---|---|
| 1 | s0 `.text` op at 0x6F334200 (0x1A2DE0), 843 B in s0 | base = s0 op (relinked) | `s0_lv` gets `call _fb_probe,[],0` (P) or `call _fb_tick,[],0` (F) before `call _s0_tick,[],0`; about +6 B | 843 -> about 849 B |
| 2 | **0x6F337200-0x6F3375BF (0x1A5DE0)** | 0xFF x 960 | `.text` + `.rodata` of `fb.c` + thunks `wrap_rel` / `wrap_abs` / `wrap_pos` (each `call 0x6F264409,[],108` form, saves d2 / d3 / a2 / a3 as the C ABI of stage 0 expects) | budget 960 B (P about 700 B, F about 850 B) |
| 3 | **RAM 0xAF3375C0-0xAF3375FF (flash image 0x6F3375C0, block-0 offset 0x1A61A0)** | 0xFF | `.data` of `fb.c`: `st`, `n`, `k`, `start`, `pos`, `dir`, `busy`, `last_status` as explicit init ops (no `.bss`) | 64 B |
| 4 | none | | **No stock byte is changed.** Stock lens code is only called | 0 |

Builder `research_notes/E-P1 focus bracket/build_fb.py`, sources `src/fb.c`, `src/fb.ld`, `src/entry.S` (copy of stage 0 with the one added call), tests `test/`. Patterns: `research_notes/E-P1 2.6 stage 0/build_s0.py` (link, `tools/elf_ops.py`, asserts every stock byte and range), `E-P1 screen aids/build_sa.py`. Asserts: range 0x6F337200-0x6F3375FF is 0xFF in stock and in every op of every `builds/e-p1-v26-*.json`; thunks end with the right frame size; the three wrapper entry bytes equal the stock bytes recorded below.

Stock bytes to assert (block-0 offsets): 0x6F264409 -> 0xD2FE9, 0x6F264486 -> 0xD3066, 0x6F264503 -> 0xD30E3 (V, first 6 bytes `3c 20 08 3d 51 04` for the first two, `3d 51 00 f8 93 04` for the third).

## 5. Build specs

| Build spec (new files, never edit an existing one) | From | Adds |
|---|---|---|
| `builds/e-p1-v26-fbprobe.json` | ops of `e-p1-v26-s0` | rows 1-3, probe `fb.c` |
| `builds/e-p1-v26-focusbkt.json` | `e-p1-v26-s0` | rows 1-3 with `fb_tick` (stage F, build constant on); manual variant first |

No pin until the camera passes; then pin the sha256 as for the other v26 specs.

## 6. Unit tests, mutation, CRAP

- Simulator (`mn10300-elf-run`, harness of `research_notes/E-P1 2.6 stage 0/test/run.sh`): real `fb.c`, fakes of the three wrappers (record call order, arguments, programmable status), `fw_get`, cells for 0x601E754E, 0x601E75C6 etc. Cases: every gate false -> no wrapper call; one Fn edge = exactly one drive; the RANGE clamp (at +RANGE the press only reads; wrap of u16 position); state machine: N shots give N-1 drives and one restore; cancel at each state stops drives; wrapper status != 0 aborts and sets `st = 0`; `busy` prevents re-entry; d2 / d3 / a2 / a3 preserved by the thunks; count limit N <= 9.
- pytest `test/test_build_fb.py`: ops equal the s0 list except the replaced op; ranges inside the claim and 0xFF in stock; no overlap with other specs' claimed ranges (list in section 7); stock-byte asserts.
- Mutation (CLAUDE.md rule): `mutmut` on `build_fb.py` (target >= 90 %); throwaway text mutator on `fb.c` (as for `s0.c`) with the simulator tests as oracle; every survivor listed as missing test or equivalent mutant.
- CRAP (threshold 30): `fb_tick` complexity <= 10: split `fb_gates()`, `fb_step()`, `fb_cancel()`. Builder functions from coverage.py branch data and radon. Report the numbers.

## 7. Free-space check (read every file in `docs/specs/` after `git pull`, 2026-12-08)

Claimed: **0x6F337200-0x6F3375BF** (960 B) and **RAM 0xAF3375C0-0xAF3375FF** (64 B). Checked: 0xFF in stock (#74 states 0x6F336C00-0x6F337FFF is 0xFF; re-check with the builder); #74 claims 0x6F337000-0x6F3371FF and says 0x6F337200-0x6F337FFF stays free; #67 starts at 0x6F338000; #46 ends 0x6F336BFF; no spec in `docs/specs/` names 0x6F337200-0x6F337FFF (grep of all files). Not used: 0x6F334200-0x6F336000 (s0 / #17 / #42 / #49 / #50), 0x6F33D000-0x6F33DBFF (#117), 0x6F33E000-0x6F33FFFF (#69, #68, #47, #32, #29), 0x6F340000+ (#116, #33, #34, #27, #52), 0x6F341E40-0x6F341FFF (held for #95). Clash to watch: #74 or #67 growing into 0x6F337200+.
**Row for the README "Claimed free space" table (coordinator):** `| 0x6F337200-0x6F3375BF (960 B), RAM 0xAF3375C0-0xAF3375FF (64 B) | #82 focus bracketing (probe and feature, never both) |`
**Row for "Cross-spec clashes":** `Lens drive wrappers 0x6F264409 / 0x6F264486 / 0x6F264503 (#82): blocking calls, one shared event flag 0x0A61CDAC; #117 (ring, reads only unless D1) and #46 (probe) must not call them from another task at the same time as #82. `s0_lv` call order: probes of #46 / #117 / #82 are alternatives (each replaces the s0 op), the features join after #49.`

## 8. Camera test plan

Setup: stock file first, then each build alone. Lens notes: model, native MFT (and later a Four Thirds lens on the adapter). Flat target with a ruler at 45 degrees; tripod. Photograph the screen for every reading.

| # | Do this | Pass if |
|---|---|---|
| P1 | Flash `fbprobe`; FIRMWARE | BODY 2.6; normal start |
| P2 | MF, live view, lens still, 10 s | Values stable; note position, class, 0x601E75C6 |
| P3 | Press Fn once | Position changes by about +STEP (note status, before / after, time to settle by eye) or status nonzero (record code) |
| P4 | Press Fn again | Position changes back by about -STEP |
| P5 | Repeat 10 presses | Excursion stops at RANGE; no hang, no lens noise change, no stuck focus |
| P6 | Look at the image while stepping | Focus changes in the preview (peaking or the ruler) |
| P7 | S-AF mode, half-press then Fn | No drive during AF (gate); after AF, drive works or refuses cleanly |
| P8 | Zoom the lens, remove the lens, power cycle | Values follow; no hang; feature refuses without lens |
| P9 | Manual (contactless) lens | Feature refuses; no wrapper call |
| P10 | Four Thirds lens (adapter), only if D4 allows the probe | Record: status, position change or none, audible noise, any error on screen. Stop on any odd noise |
| P11 | Verdict | Go: native MFT lens: drive accepted, position moves monotonically by roughly STEP, status 0, no hang. No-go otherwise: write the blocker and stop |
| F1 | (stage F) Flash `focusbkt`; arm (D3), N = 3, STEP from P | 3 shots, lens advances STEP between shots, then returns to start |
| F2 | N = 5 on the ruler target | 5 files; sharp zone moves along the ruler in one direction; compare Laplacian variance per file |
| F3 | Cancel after shot 2 (half-press / MENU / mode dial) | No further drive; lens at last position or start (as designed); normal shooting works |
| F4 | Remove lens or switch to manual lens during a run | Run stops, no hang |
| F5 | Film burst / burst on | Feature refuses or stops (D5); no film burst overlap |
| F6 | RAW+JPEG, then `cd tools && uv run --no-project --with pillow --with rawpy python -I photo_check.py "/Volumes/NO NAME/DCIM"` | 0 errors; file count = N; EXIF consistent |
| F7 | Regression: `docs/camera-checklist.md` rows 1-13; AF still works after a run (10 AF cycles) | All pass |
| N1-N8 | Negative: no lens, manual lens, MF off with the gate, magnify, movie, AF busy, playback, menu open | Feature does nothing; no setting changed; stock behaviour |

## 9. Decide before build

| Id | Decision | Options / what settles it |
|---|---|---|
| D1 | How the shutter fires | A: call from code (depends on #81, not researched); M: owner presses, we advance (needs only capture-finished). Recommend M first |
| D2 | Which task calls the wrappers (blocking, timeout -1) | From `s0_lv` (display task, I) may stall or collide with AF; alternative: post to the TakeFcs task or hook inside the AF task. Settled by probe P3 / P5 (hang = no-go for this route) |
| D3 | Arm / start / cancel input | Fn edge (bit 0 of 0x601E5CE0, I) or Fn value in #28's builder or a menu row (no free setting known). Owner choice |
| D4 | Allowed lens classes | Native MFT only in v1 (class 1); Four Thirds (class 0, same commands with prefix 0xB0) after the owner agrees to a probe on that lens |
| D5 | Film burst guard | How to read the burst / film burst setting and refuse; setting id not traced here (see `docs/camera-checklist.md` row 6 for the existing guard) |
| D6 | `STEP`, `RANGE`, `SETTLE`, `N` | From P3-P6 numbers; UI units: pulses, no metres in v1 |
| D7 | Capture-finished signal | TakeFcs `release_take_end` handler (not resolved), or idle cells 0x6023EC70 / EC74 / EC76 returning to 0 after the shot (I). Probe in F1 |
| D8 | Restore at the end / on cancel | Absolute drive back to start (cmd 2) or leave the lens where it is; owner choice |
| D9 | Wrapper status values | Which nonzero codes mean error vs busy: read in P3 |
| D10 | Share one lens probe with #46 / #117 | The three probes patch the same s0 op; one combined probe build or sequential builds |

## 10. Risks and rollback

| Risk | Effect | Mitigation |
|---|---|---|
| Blocking wrapper call hangs the calling task (lost reply, shared event flag, wrong task) | Frozen display or camera | Probe first with one call per press; power cycle clears; hold OK at power-on with the stock file alone in `DCOLYMP` if the boot is damaged |
| Lens damage from over-driving | Stepper / ring mechanism stress, worst case a lens fault | The lens end stops are handled below the body (stock debug code commands +-30000, I). We only command small relative drives, clamp at RANGE from the start position, one call at a time, never loop on error, no lens-firmware commands (0xF0, 0x61, 0x8000-0x8007 untouched). **Risk is low but not zero and cannot be proven statically (U)** |
| Four Thirds lens on the adapter | Unknown response (different motor class) | Not enabled in v1 (D4); owner-approved probe only |
| Drive during AF / zoom | Corrupt AF scan, wrong position | Idle gates (D7), `busy` flag, refuse in S-AF half-press |
| Wrong position afterwards | Out-of-focus shots | Restore step (D8); AF resets on the next half-press |
| Settings | None written, no menu row | Nothing persists; power cycle resets everything |

Rollback: flash the stock file (README "Going back"); stage P and F write no camera setting.

## 11. Evidence to record

sha256 of stock and each build, lens models, probe photos and the filled table, constants chosen, test results, `photo_check` output, in `research_notes/E-P1 focus bracket/README.md` and the `bodies/e-p1/NOTES.md` test log. Failed or unrun tests stay open.
