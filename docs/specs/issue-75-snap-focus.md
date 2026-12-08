# Spec: issue #75 (ML-09) snap focus for compatible electronic lenses, builds `e-p1-v26-snapprobe` then `e-p1-v26-snap`

Issue: https://github.com/Ilia/pen-ep-mods/issues/75 (ML-09, P3, "Research"). Prerequisites named in the issue: SA-09 (#46), ML-07 (#73), CT-01 (issue number not checked, I: #28 Fn builder). Related: #82 (lens drive wrappers, probe pattern), #46 (`obj_dst`, `dist_mm`), #117 (lens poll / ring cells), #28 (Fn builder), #72 / #73 / #74 (distance entry, DoF, hyperfocal), #87 (key events), #92 (config store), #49 (compositor). Evidence from the sister project: `third_party/EPM2Mod/experiments/2026-11-28-snap-focus/` (E-PM2, camera-tested "Preset MF"). Written 2026-12-09 from static research. Nothing here is built or camera-tested on the E-P1.
Labels: **V** read from the bytes (address given) or from a cited camera log of the E-PM2, **I** inferred, **U** needs an E-P1 camera measurement or an owner choice.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Stock = `firmware/OLY_E_068_1402_0000_0000.BIN`.
"Decide before build" items (section 9) are open choices, not guesses.

## 0. Verdict

**Partly feasible, probably yes. Recommendation: BUILD the probe now (effort S), the feature after it passes (effort M). Not a defer.**
The key finding is not in #82: the lens speaks a **distance command**. Type-3 lens command **3** exists in the E-P1 table (handler 0x6F1D7DEA, wire byte 0xA3, V). On the E-PM2 the same command is "LENS_FOCUS_MODE_DST_ABS" = drive to a distance in mm, argument = mm / 5, and it was **camera-verified in live view on three M.Zuiko lenses** (17 mm f/2.8, 40-150, 45 mm f/1.8: asked 2000 mm, lens reported 2045 / 2010 / 2020 mm). So the lens converts distance to motor position itself: **no pulse calibration table, no per-lens file is needed** (the body holds none: V, the lens-info "dis_*" tables are distortion tables, section 2.4). The E-P1 has **no stock caller** of command 3 and no wrapper for it, so we write one small wrapper (a clone of 0x6F264486 with the command id 3). What static analysis cannot give (**U**): whether the E-P1 firmware 1.4 / its lens manager passes command 3 through and the lens obeys on this body; how fast `obj_dst` follows; how to switch to MF from our code in a normal live view; behaviour of clutch lenses and Panasonic lenses.
Answers to the issue questions: preset in metres = **yes, directly** (mm / 5 as u16); which lenses report distance = every native electronic lens the poll fills `obj_dst` for (E-PM2: 3 of 3 Olympus lenses tested, Panasonic untested); trigger = **Fn** (a new #28 Fn value, press = on, press = back to AF); hold MF = the lens stays where it is while the mode is MF (stock MF never moves it by itself); the 12 mm f/2 and 17 mm f/1.8 have a mechanical snap clutch, this is its electronic equivalent for all other lenses.

## 1. Goal and acceptance (from the issue)

Preset focus distance for compatible electronically driven lenses; switch to MF and recall the preset through Fn, restore the previous AF mode. No aperture-ring requirement. Stored settings unchanged when the feature is off / unavailable; validate inputs and state before changing anything; unsupported lens reports unavailable and restores AF; no uncontrolled motion or capture lock.

| Id | Criterion (issue) | Pass if |
|---|---|---|
| AT1 | Near / mid / infinity on supported lenses against measured targets, tolerance documented per lens; unsupported lens reports unavailable, restores AF; no uncontrolled motion or capture lock | Table of tape distance vs `obj_dst` vs sharpest ruler mark for >= 3 distances x 2 lenses; tolerance written to `research_notes/E-P1 snap focus/README.md` (E-PM2 saw +0.5 % to +2.5 % at 1-5 m); manual lens and Four Thirds lens: feature refuses, mode unchanged |
| AT2 | Invalid / unavailable inputs, incompatible contexts: no partial state update, no hang, baseline when disabled | Section 8 N1-N10 |
| AT3 | Regression: P/A/S/M, ART, menu, playback, capture, power cycle, file decoding | `docs/camera-checklist.md` rows 1-13; `tools/photo_check.py` 0 errors |
| AT4 | Evidence | sha256 of stock and builds, filled tables, photos, open items in `research_notes/E-P1 snap focus/README.md` and the `bodies/e-p1/NOTES.md` test log |

Non-goals: stacking / bracketing (#82), a distance scale or readout (#46), manual-lens estimates (#72), Four Thirds lenses in v1, Panasonic lenses claimed as supported (only tested ones are listed), a new persistent setting, a menu row, a new element or text.

## 2. How stock works (facts to reuse, do not re-derive)

### 2.1 The lens command path (from `issue-82-focus-bracketing.md`, re-read for this spec)

| Fact | Address | Label |
|---|---|---|
| Lens manager entry `0x6F1CF2F8(a0 = request)`: queues the request, returns at once. Wrappers then block on event 0x0A61CDAC (timeout -1); callback **0x6F26468D** (`movm [d2],(sp)`, stores the status halfword at `*(request+0)`, sets event 0x1261CDAC, bytes `cf 80 f8 fe fc f0 00 82` at block-0 0xD326D) | 0x6F1CF2F8, 0x6F26468D | V |
| Request layout built by the stock wrappers on the stack (base = sp+8): +0 pointer to the status halfword, +4 callback, +8 halfword **packet type 3**, +10 byte 0, +12 halfword **command id**, +14 halfword **argument** | 0x6F264486-0x6F2644AA | V |
| Stock absolute drive `lens_drive_abs` 0x6F264486 (block-0 0xD3066, first bytes `3c 20 08 3d 51 04`): the command id is the immediate `85 02` (`mov 2,d1`) at **0x6F2644A6** (block-0 0xD3086, then `f0 75`). Entry and exit use the caller-allocated frame: `call target,[],108`, `ret [],108` (0x6F264500). Calls inside are PC-relative, so the wrapper cannot be byte-copied: re-assemble it | 0x6F2644A6 | V |
| **Type-3 command table** at 0x6F2F3158 (8 B records `{cmd + 1, handler}`): cmd 3 = record `04 00 00 00 ea 7d 1d 6f` at **0x6F2F3178** (block-0 0x161D58), handler **0x6F1D7DEA** (block-0 0x469CA). Handler: `bus byte +14 = 0xB0 if 0x6F1D11F8(0) == 0 else 0xB1`, `bus byte +15 = 0xA3`, then the shared tail copies the argument halfword to packet +16 / +17 (0x6F1D7D42-0x6F1D7D5D) | 0x6F1D7DEA | V |
| Commands 2 (abs pulses), 4 (rel pulses), 11 (read position) have wrappers 0x6F264486 / 0x6F264409 / 0x6F264503; **no wrapper in 0x6F2640B8-0x6F264883 builds command 3** (checked the immediates before each `call 0x6F1CF2F8`). A whole-image scan of the 103 `call 0x6F1CF2F8` sites was not done | wrappers | V (range), U (rest) |
| Lens class predicate `0x6F1D11F8(0)`: 1 = native electronic MFT lens (poll cmd 69), 0 = older / Four Thirds style (poll cmd 33). Same command is sent to both with prefix 0xB1 / 0xB0 | 0x6F1D11F8 | V code, I meaning |
| Validity gate: while `0x6F1D11C3() == 1` and type 3, commands 1..7 clear the reply block instead of completing normally (code 0x6F1D6FD0-0x6F1D7050). Cmd 3 is inside 1..7. What the gate means is not traced | 0x6F1D6FD0 | V code, **U** meaning |

### 2.2 E-PM2 evidence (same lens protocol family, different body: **I** for the E-P1)

All from `third_party/EPM2Mod/experiments/2026-11-28-snap-focus/{NOTES,design}.md` and `docs/camera-log/2026-11-28..12-02-snap*.md`.

| Fact | Label |
|---|---|
| E-PM2 command 3 = `LENS_FOCUS_MODE_DST_ABS`, "drive focus to a distance in mm, 0xFFFFFFFF = infinity"; the lens call divides the value by 5 (1000 mm -> wire value 200). Same unit as `obj_dst` (u16 x 5). The E-P1 handler copies the argument unchanged to the bus, so the argument is **mm / 5** (I) | V (E-PM2 bytes), I (E-P1) |
| Camera: lens obeys while live view runs, from any start position, status 0, 5 jumps in 3 sessions (17 mm f/2.8). 2000 mm asked -> lens reported 2045 mm, EXIF FocusDistance 2.045 m. 40-150 zoom: 5000 / 1000 / 2000 asked -> 5065 / 1000 / 2010. 45 mm f/1.8: 2000 -> 2020, 1000 -> 1010 (owner tape: 0.76 m at "1 m": the lens's own distance reading is off close in) | V (E-PM2 logs) |
| `obj_dst` follows the drive about 70 ms after the reply; unit about mm from the sensor (600 / 1005 / 2310 at tape 0.5 / 1 / 2 m); -1 or 17920 at the far end; 125 at the closest | V (E-PM2) |
| E-PM2's "INFINITY" preset drives to 100 m (100000 mm = wire 20000); the check accepts a far result only when under 10 m or -1 | V (design 5.7) |
| Acceptance check used there: result within 25 % of the target, otherwise "lens not supported" and back to AF | V |
| A fw_error 0x1400F001 appeared twice when the camera was switched on again within 2 s of a power-off (a lens message cut short); not caused by the drive | V |
| Not tested there: Panasonic lenses, MF-clutch lenses (12 mm f/2, 17 mm f/1.8, PRO zooms), Four Thirds lenses | V (absence) |

### 2.3 Reading the distance and the focus mode on the E-P1

| Fact | Address | Label |
|---|---|---|
| `obj_dst` u32 at **0x601E75AC** (slot 0), parser stores u16 x 5, raw 0xFFFF -> 0xFFFFFFFF; presence u16 at **0x601E754E** (0 = no electronic lens); getter 0x6F1DB901; #46's `dist_mm()` at 0x6F336800 wraps it. Whether the E-P1 poll refreshes it in live view / MF: #46 P3 | 0x601E75AC | V cell, U refresh |
| Stock EXIF FocusDistance is filled from the lens record's `obj_dst` (ctx+9344, writer 0x6F1D9B95, #72): a photo after the drive gives `exiftool -FocusDistance` = the lens reading | 0x6F1D9B95 | V (#72), U (value) |
| Focus mode prm **0xC021** (0 S-AF, 1 MF, 2 C-AF), S-AF+MF prm 0x8DE1; getter 0x6F1C0401 (d0 prm, a0 0, d1 0), setter **0x6F1C044E** (d0 prm, a0 0, d1 0, a1 value; block-0 0x2F02E, bytes `96 87 82 b0 00 c9`); live-view flag 0x601F79AD; magnify prm 0x98D1 | focus-af.md | V |
| **The stock mode switch exists as debug code 0x6F253BA4(op)** (block-0 0xC2784): op 0 reads 0xC021 and 0x8DE1, forces the camera to plain S-AF (sets the one flag that was on back to 0) and returns the old state (16 S-AF, 17 S-AF+MF, 18 MF); op 18 / op 1 set 0xC021 = 1, op 17 sets 0x8DE1 = 1, op 16 does nothing. **Every path that writes a setting then calls `0x6F1BC9E7(0x23459873, 2, 0)`**: post message 2 (key 3 of table 0x6F30636C = `mode_update`, handler 0x6F20C4A7 -> 0x6F20C905, which re-reads 0x8C61 / 0xC021 / 0x8DE1 into the TakeFcs struct) to the TakeFcs queue 0x23459873. So "setter, then post mode_update" is the stock way to change the focus mode from code. Caller: the debug lens test 0x6F253A57 calls op 0 (force non-MF) **before** its lens drives (abs 0, scans) and op 1 (set MF) after; why it drives outside MF is **U** (possibly only because it scans) | 0x6F253BA4, 0x6F253C38, 0x6F1BC9E7 | V code; that it works in a normal live view and that a drive is accepted in either mode: **U** (E-PM2 drives in MF, V) |
| The E-P1 has **no stock "switch to MF" Fn function** (stock Fn names: FACE DETECT, PREVIEW, ONE TOUCH WB, BACKLIT LCD, MF ASSIST ... ; MF ASSIST is magnify). Which prm the AF-mode menu writes: not traced | block-1 texts | V |
| Held-Fn level: bit 0 of byte 0x601E5CE0 (stage P senses the edge); the production trigger is #28's Fn value (handler runs in the UI task, must not block) | #87, #28 | I |
| Idle cells (release / AF busy): 0x6023EC70 / EC74 / EC76, idle = 0 is U (#117 probe) | | V addr, U meaning |

### 2.4 What is NOT in the body

- No pulse-to-distance table: the lens-info dump names `min_pulse`, `af_data_pos`, `foc_mov_max` (AF scan data) and `LENS_INFO_DIST` (`dis_lc_*`, `dis_r`, `dis_m`, `dis_e_*`: **distortion** correction, copied into the capture packet by 0x6F1D9880 and used with floats at 0x6F1D5714). `laf_dis_m[8]` at 0x601E75B4 is not understood (#46 probe dumps it). Pulses are therefore not needed and not used here. **V** (negative search), **I** for `laf_dis_m`.
- No stock caller of command 3 and no stock "go to distance" feature (E-PM2's stock firmware also never sends it: only the lens shell and a factory module do, V EPM2Mod).
- The reply distance of command 3 (E-PM2 reads it at request+52): not found on the E-P1; use `obj_dst` after the settle time instead.

## 3. Design

### 3.1 Units and the preset table (data format)

`raw` = u16 = distance in mm / 5 (0 invalid, 65535 invalid). Table `PRESET[n]` of u16, n <= 8, ascending, build constant; default `{300, 500, 1000, 20000}` = 1.5 m, 2.5 m, 5 m, "INF" (= 100 m, as E-PM2). Target check value in mm = `raw * 5`.
Lens accepts or refuses the value: a nearer distance than the lens minimum is the lens's business (E-PM2 closest `obj_dst` 125 mm raw 25). The drive is only sent when the check below passes, never a raw outside 20..65534.

### 3.2 Stage P: probe `e-p1-v26-snapprobe` (from `builds/e-p1-v26-s0.json`, camera-passed)

New C `snap_probe()` (pre-tick of `s0_lv`, before `_s0_tick`). Draws decimal numbers (digits only, own 10 x 7 B font, scale 1) in the s0 plane: lens present (0x601E754E), class `0x6F1D11F8(0)`, focus mode `fw_get(0xC021)`, `obj_dst` (0x601E75AC, 0xFFFFFFFF shown as -1), last status, state, pass counter since the last send (settle time in passes), `obj_dst` at the last check, min / max `obj_dst` seen.
**One action only:** Fn edge (bit 0 of 0x601E5CE0, 0 -> 1) with all gates true (lens present, class 1, live view 0x601F79AD == 1, display gates of s0, idle cells 0, MF = `fw_get(0xC021) == 1`) sends **one** `dst_abs(PRESET[sel])` and advances `sel` (1.5, 2.5, 5, INF, 1.5 ...). No mode switch, no loop, no shutter, no write of any setting. The owner sets the mode to MF first (Live Control) and sets Fn to OFF (2000) so the stock Fn does nothing else.
Code: `dst_abs.S` (async, section 3.4) + `snap_probe.c` + font. Budget 448 B in total (about 90 wrapper + 20 callback + 70 font + 250 probe), see section 4.

### 3.3 Stage F: `e-p1-v26-snap` (feature, the build is the opt-in)

Registered pre-tick `snap_tick()` and the Fn handler `snap_fn(ctx)` (#28 descriptor `{value, handler "snap_fn", item 0}`; `snap_fn` only sets byte `req = 1`, no blocking, no lens call, as #28 section 3.3 requires).
State bytes (RAM, 16 B): `st` (0 idle, 1 mode wait, 2 sent, 3 settle, 4 check), `on` (1 = snap active), `sel`, `saved` (previous mode code 16 / 17 / 18), `n` (pass counter), `req`, `done`, `status` u16, `fail` (last failure code, for the probe digit).
Per live-view pass (runs only with the s0 display gates, same as stage 0):
1. `st == 0`, `req` set: clear `req`; `gates()` (lens present, class 1, live view, idle cells 0, not magnify, mode P/A/S/M or ART, not movie, no AF / release busy, not in the film burst); gate false -> `fail = code`, **nothing changes**.
2. `on == 0`: `saved` = state of (0xC021, 0x8DE1) as 0x6F253BA4 op 0 reads it; if `get(0xC021) != 1`: set 0xC021 = 1 and 0x8DE1 = 0 with 0x6F1C044E, post `0x6F1BC9E7(0x23459873, 2, 0)` (mode_update); `st = 1`, wait 2 passes. Stage-P-style variant (D4-A) skips this and refuses unless already MF.
3. `on == 1` and a press: next preset (`sel++`); after the last preset: **restore** (set the saved mode with the same setter + post), `on = 0`, no drive. This is the "restore previous AF mode" of the issue.
4. Send `dst_abs(PRESET[sel])`, `st = 2`; callback sets `done`, stores `status`.
5. `st == 2`, `done`: `status != 0` -> failure. else `st = 3`, `n = SETTLE` (default 30 passes, U: measure in stage P).
6. `st == 3` count down; `st == 4`: `o = obj_dst` (mm). Pass if `o != 0xFFFFFFFF` and `|o - target| * 4 <= target` (25 %, as E-PM2), or target = INF and (`o == 0xFFFFFFFF` or `o >= 10000`). Fail -> `fail = 4`, **restore the saved mode**, `on = 0`, set text "unavailable" if #49's toast exists, else nothing.
Cancel at any time (mode dial change, lens removed, class change, menu / playback entry, power-off): `st = 0`, **no further send**; if the focus mode is still the one we set, restore it once.
Guards: one request in flight (`st == 2` blocks a second send, the request buffer is static), never loop on error, no pulse commands, no lens-firmware commands (0xF0, 0x60, 0x8000-0x8007 untouched).

### 3.4 `dst_abs` (async wrapper, the only new lens code)

Assembly `dst_abs.S`: static 24-byte request in RAM, a copy of stock 0x6F264486 up to the call: `req[0] = &status`, `req[4] = snap_cb`, `req[8] = 3` (halfword), `req[10] = 0`, `req[12] = 3` (halfword, command), `req[14] = raw`; `call 0x6F1CF2F8,[],4` with a0 = request; **return at once** (no event wait, no stock event 0x0A61CDAC / 0x1261CDAC touched, so no collision with stock AF wrappers). `snap_cb(a0 = request, d0 = status)`: `*(u16*)req[0] = status; done = 1; ret` (about 16 B, preserves d2 / a2 / a3 as stock's does). The request is static, so a late completion can never write to a dead stack frame (the reason the stock wrappers wait with timeout -1). This answers #82's D2 for this feature: it never blocks the display task. **I** that the lens manager accepts a non-stack request (nothing in the stock wrappers depends on the stack: V, they only hold pointers); **U** until the probe runs.

### 3.5 Trigger options (issue: "Fn, a ring gesture, a preset list")

| Option | Verdict |
|---|---|
| **Fn (new #28 value, e.g. "SNAP"), press cycles through the preset list, last press restores AF** | **Chosen.** One hook shared with #28, no menu row, no setting. Matches the issue ("recall preset through Fn, restore previous AF mode") |
| Fn + dial changes the preset, Fn alone toggles | Later, through #34 (button + dial combos); needs no new code in this feature (`sel` is one byte) |
| Ring gesture | Rejected for v1: the ring produces no event in S-AF (#117 probe pending) and in MF it already moves the lens |
| Menu row for the distance | Rejected for v1: no free element id (#89), no free setting; the list is a build constant (D3). A later `cfg` byte in #92's store (D5) can hold `sel` and a distance index without a menu |

### 3.6 Hyperfocal and DoF preset (stage 2, optional)

An "H" entry computes the distance with #47's `hyper_calc` (entry 0x6F33E210, `coc_um` 0x6F33E218) from focal length (0x6F1E0022) and aperture (settings 0x80CA / 0xC10A, #47). Not in v1: needs #47 and #49 built. No other change to this feature.

## 4. Patch sites and new code

Block 0 offsets; every "stock" row is asserted by the builder.

| # | Address (block-0 offset) | Stock | New | Size |
|---|---|---|---|---|
| 1 | s0 `.text` op at 0x6F334200 (0x1A2DE0) | s0 op | relinked with one pre-tick call (`snap_probe` or `snap_tick`) before `_s0_tick`, as the #46 / #82 / #117 probes do (replaced by `SDK_PRE_TICK` registration once #84 exists) | about +6 B |
| 2 | **0x6F33C640-0x6F33C7BF (0x1AB220)** | 0xFF x 384 | `.text` + `.rodata`: `dst_abs`, `snap_cb`, probe or tick, font (P) or table `PRESET` (F), mode helpers (F) | budget **384 B** (P about 370, F about 330) |
| 3 | **RAM 0xAF33C7C0-0xAF33C7FF (flash image 0x6F33C7C0, 0x1AB3A0)** | 0xFF x 64 | `.data`: 24 B static request, 16 B state, 24 B spare (explicit init ops, no `.bss`) | 64 B |
| 4 (F only) | #28 descriptor row `{value, handler snap_fn}`, Fn value id and name element | per #28 | one handler, no new hook | per #28 |
| 5 | none | | **No stock byte is changed.** Stock lens, mode and EXIF code are only called or read | 0 |

Builder `research_notes/E-P1 snap focus/build_snap.py` (new folder; pattern of `build_ring.py` / `build_s0.py`, `tools/elf_ops.py`), sources `src/dst_abs.S`, `src/snap.c`, `src/snap.ld`, `src/entry.S` (copy of stage 0's with one added call). Asserts (all `expect`): range 0x6F33C640-0x6F33C7FF is 0xFF in stock and in every op of every `builds/*.json` (**V, checked 2026-12-09: no op of the 75 specs, including `parts` ops, touches 0x1AB220-0x1AB3FF**); no 32-bit word with a 0x6F / 0xAF / 0x2F alias into 0x6F33C640-0x6F33C7FF in block 0 (**V, scanned 2026-12-09: none**); the cmd-3 table record at 0x6F2F3178 equals `04000000ea7d1d6f`; handler 0x6F1D7DEA bytes `00 cd 0d 94 00 00 1c a0 00 c9 07 2c b0 00 ca 05 2c b1 00 f1 ec f8 50 0e 2c a3 00 cc` (V, contains the `2c a3` = `mov 163`); stock wrapper entry 0x6F264486 `3c2008 3d5104` and the command immediate at 0x6F2644A6 `8502f075`; callback 0x6F26468D `cf80f8fefcf00082`; setter 0x6F1C044E `968782b000c9`; post function 0x6F1BC9E7 `42049387 8001dd02`; the 0x6F253BA4 helper first bytes `1ca000c805cc8f00fccc21c0`.

## 5. Build specs

| Build spec (new files, never edit an existing one) | From | Adds |
|---|---|---|
| `builds/e-p1-v26-snapprobe.json` | ops of `e-p1-v26-s0` | rows 1-3 with `snap_probe` (stage P) |
| `builds/e-p1-v26-snap.json` | `e-p1-v26-s0` + #28's Fn builder output (value list and DISP; builder name per #28) | rows 1-4 with `snap_tick` / `snap_fn` (stage F); stage F is built only after P returns go |

No pin until the camera passes; then pin the sha256 as for the other v26 specs. The probe may be merged into one lens probe with #46 / #82 / #117 (`tools/merge_specs.py`); all of them replace the same s0 op, so they are alternatives until #84's pre-tick registry exists (D1).

## 6. Unit tests, mutation, CRAP

- Simulator (`mn10300-elf-run`, harness of `research_notes/E-P1 2.6 stage 0/test/run.sh`): the real `snap.c`, fakes of `0x6F1CF2F8` (records the request bytes, calls the callback now / later / never / with status 5), `fw_get`, `0x6F1C044E`, `0x6F1BC9E7`, cells 0x601E754E, 0x601E75AC, 0x601E5CE0, 0x601F79AD, idle cells. Cases: each gate false -> no lens call, no setter, state unchanged; one Fn edge = exactly one request with type 3, command 3, argument = `PRESET[sel]` (bytes compared, including `req[0]` = status pointer and the callback pointer); a second press while `st == 2` does nothing; late and missing callback (no second send, no write outside the buffer); status != 0 -> restore; the 25 % window at +-24.9 / 25.1 %, INF rule (-1, 9999, 10000 mm); mode switch order (setter 0xC021 = 1 then post, saved code 16 / 17 / 18) and restore only when the mode is still ours; `sel` wrap; d2 / d3 / a2 / a3 / sp preserved on every pass and in `snap_cb`; `raw` outside 20..65534 never sent.
- pytest `test/test_build_snap.py`: spec regenerated byte for byte; ops equal s0's except the replaced op; claim ranges 0xFF and inside the claim; all stock-byte asserts of section 4; the builder's refusals (overlap with another spec's range, wrong stock byte).
- Mutation (CLAUDE.md rule): `mutmut` on `build_snap.py` (target >= 90 %); the throwaway text mutator of `research_notes/E-P1 lens ring/mutate_ring.py` adapted to `snap.c` with the simulator script as oracle (the #117 run reached 94.4 %, 198 valid mutants); every survivor triaged as a missing test or an equivalent mutant with the reason. Report the numbers.
- CRAP (threshold 30): split `snap_tick` into `snap_gates()` (<= 8), `snap_start()`, `snap_check()` (<= 6), `snap_restore()`; Python by coverage.py branch data + radon; C by lizard CCN and simulator branch coverage (state that no C coverage tool is wired in the repo, as #117 does).

## 7. Free-space check (read every file in `docs/specs/` and the README after `git pull`, 2026-12-09)

Claimed: **code 0x6F33C640-0x6F33C7BF (384 B) and RAM 0xAF33C7C0-0xAF33C7FF (64 B)**, together the 448 B run 0x6F33C640-0x6F33C7FF. Evidence: 0xFF in stock; no `builds/*.json` op touches it; no word points into it; **#124's `zinv` ends at 0x6F33C63F and #124 states "leaves 0x6F33C640-0x6F33C7FF (448 B)"**; #44 states "0x6F33C500-0x6F33C7FF stays free (#105's fallback)"; #105's list names 0x6F33BF90-0x6F33C7FF only as a fallback and claims **no bytes while its stage 0 passes**; no row of the README table covers it. Neighbours: #44 stage L 0x6F33BFC0-0x6F33C4FF, #124 0x6F33C600-0x6F33C63F, #27 0x6F33C800-0x6F33CFFF.
**Not used (scarce, per the brief):** 0x6F5CC830+ (scratch RAM only), seg A tail 0x6F4BE850-0x6F4CFFFF (camera-probed), 0x6F333200-0x6F3337FF (#106 / #107 / #71 / #50), 0x6F337200-0x6F3375BF (#82's 960 B).
**Row for the README "Claimed free space" table (coordinator):** `| 0x6F33C640-0x6F33C7BF (384 B code), RAM 0xAF33C7C0-0xAF33C7FF (64 B) | #75 snap focus (probe and feature, never both; lens command 3 wrapper `dst_abs` async, no stock byte changed) |`
**Bullet for "Cross-spec clashes" (coordinator):** `- **Lens distance command (#75):** type-3 lens command 3 (handler 0x6F1D7DEA, bus byte 0xA3, argument = mm / 5, E-PM2 "DST_ABS") is sent only by #75's async wrapper `dst_abs` (static request, own callback, no stock event 0x0A61CDAC / 0x1261CDAC). #82's blocking wrappers (0x6F264409 / 0x6F264486 / 0x6F264503) and #75 must not have a request in flight at the same time: #82's `busy` flag and #75's `st == 2` are one shared byte if both are built (D6). #75 also owns the focus-mode switch sequence (setter 0x6F1C044E on prm 0xC021 / 0x8DE1, then post mode_update 0x6F1BC9E7(0x23459873, 2, 0)): #82 and #117 must reuse it, not write their own. Fn value id: 2176 proposed (2173 is #72 stage B, 2175 is asked by #81): decide in #28's merge after a reference scan.`

## 8. Camera test plan

Setup: stock file first (`firmware/OLY_E_068_1402_0000_0000.BIN` in `DCOLYMP` for the way back), then each build alone. Note each lens (model, native MFT or not). Tape measure and a flat ruler target at 45 degrees on a tripod. Photograph the screen for every reading. Lenses wanted: M.Zuiko 17 mm f/2.8 (E-PM2 reference), a zoom, a 45 mm f/1.8, any Panasonic G lens, and one MF-clutch lens (12 mm f/2 or 17 mm f/1.8) with the clutch both ways.

| # | Do this | Pass if |
|---|---|---|
| P1 | Flash `snapprobe`; FIRMWARE | BODY 2.6; normal start |
| P2 | Fn = OFF (2000). Mode MF (Live Control). Lens on, 10 s | Numbers stable: present, class 1, mode 1, `obj_dst` a real value (record it at tape 0.5, 1, 2, 5 m by hand-focus) |
| P3 | Press Fn once (target 1.5 m) | One request goes out, status 0, `obj_dst` reaches 1500 +- 25 % within the settle time (record passes) |
| P3b | Only if P3 gives status != 0 in MF: repeat in S-AF (the probe's gate then allows S-AF for this one step) | Tells whether the lens refuses in MF (order of mode switch and drive, D4) |
| P4 | Press Fn again, again, again (2.5 m, 5 m, INF) | Each target reached; INF reads -1 or >= 10000; lens moves audibly and the picture refocuses |
| P5 | Repeat 20 presses | No hang, no freeze of live view, no stuck focus, no lens error on screen |
| P6 | Tape-measure targets for 1.5 / 2.5 / 5 m, one photo at each | Sharpest ruler mark within the lens's depth of field of the tape value; EXIF `FocusDistance` equals the screen `obj_dst` (`exiftool`) |
| P7 | S-AF mode, press Fn | Gate refuses (mode is not MF in P): no request, nothing changes |
| P8 | Remove the lens, swap lens, power cycle, zoom a zoom lens | Values follow; no stale target; no hang; no request without a lens |
| P9 | Manual (no contact) lens, then a Four Thirds lens on the adapter (only if D2 allows) | Manual: refuses, no request. Four Thirds: record whether a request is sent, status, motion (stop on any odd noise) |
| P10 | MF-clutch lens: clutch forward, then back | Record state, status, `obj_dst`, motion. Verdict: does the lens accept the command with the clutch back? Never force it by hand while testing |
| P11 | Panasonic lens | Record as P3-P4 |
| P12 | Verdict | **Go:** class-1 Olympus lens, status 0, reaches the target within 25 % on >= 2 lenses, no hang. **No-go:** status != 0 or no movement on the E-P1 (record `status`, the lens, `0x6F1D11C3`): write the blocker to the README and stop |
| F1 | (stage F) Flash `snap`; Fn = SNAP. P mode, S-AF, press Fn | Mode switches to MF (Live Control shows MF), lens goes to preset 1, AF indicators as stock MF |
| F2 | Press Fn through the list | Each preset reached; after the last one the AF mode is back and the lens is **not** driven |
| F3 | Mode was S-AF+MF, C-AF, MF before | The same mode is restored (3 runs) |
| F4 | Half-press and shoot in snap mode, RAW+JPEG; `cd tools && uv run --no-project --with pillow --with rawpy python -I photo_check.py "/Volumes/NO NAME/DCIM"` | No AF hunt; photos exist; 0 errors; EXIF FocusMode MF |
| F5 | Change mode dial, open menu, playback, power off during snap | No further drive; mode restored or consistent; no hang |
| F6 | Failure cases (no lens, manual lens, refused request, far result) | AF mode restored, stored settings unchanged (read the setting back), shooting works |
| F7 | Regression: `docs/camera-checklist.md` rows 1-13 incl. film burst guard (row 6); AF still works after 10 snaps (10 AF cycles); hold OK at power-on with the stock file: the updater runs | All pass |
| N1-N10 | no lens, manual lens, MF off (P), magnify, movie, AF busy, playback, menu open, ART mode, face detection on | Feature does nothing or refuses; no setting changed; stock behaviour |

## 9. Decide before build

| Id | Decision | Options / what settles it |
|---|---|---|
| D1 | Own probe or part of one combined lens probe with #46 / #82 / #117 | One flash answers four issues; the probes patch the same s0 op (alternatives). Owner choice; recommend one combined `lensprobe` once #46 and #82 are built |
| D2 | Lens classes allowed | Native class 1 only (recommended); Four Thirds class 0 (prefix 0xB0) only after the owner agrees to a probe on that lens |
| D3 | Preset list and INF value | Default 1.5 / 2.5 / 5 m / INF = 100 m; or the street set 2 / 3.5 / 5 m / H. Owner choice; one build constant |
| D4 | Mode handling | A: refuse unless the mode is already MF (probe, safest); B: switch to MF and restore (needs the 0x6F253BA4 sequence to work outside the debug path, **U**, tested by F1 / F3). Recommend A in the probe, B in the feature |
| D5 | Persistence | None in v1 (RAM, resets at power-off, as the E-PM2 build). Optional `cfg` byte in #92 for `sel` (id not assigned) |
| D6 | One request in flight with #82 / #81 | Share a `lens_busy` byte, or document that the builds are alternatives |
| D7 | Fn value id and name | 2176 proposed; ids 2173 / 2175 contested (#72 B, #81); name text needs a stock string (candidates: FOCUS 0x21C0AA) or a #28 donor element; reference scan first |
| D8 | Settle time and timeouts | From P3 (passes to reach the target); the pass counter is the measurement |
| D9 | Accuracy statement | Per lens from F tests: the lens's own reading, not a measurement (E-PM2: +0.5 % to +2.5 %, one lens 1 m off) |
| D10 | Clutch lenses | If P10 shows the lens refuses with the clutch back: detect the state (lens state word 0x601E75A4 bits, **U**) and refuse; else nothing to do |
| D11 | On-screen text ("SNAP 2.5m") | Not in v1; #49's widget or #46's readout later |

## 10. Risks and rollback

| Risk | Effect | Mitigation |
|---|---|---|
| E-P1 fw 1.4 or the lens refuses command 3 | Probe shows status != 0 / no motion | Documented no-go; nothing else changes |
| Command 3 drives a lens outside its range | Mechanical stress, worst case a lens fault | Only distances from the build table within 20..65534 raw; the lens clamps to its own range (E-PM2 closest 125 mm, far -1 / 17920 mm, no fault in 7 camera sessions, V); one request in flight; no loop |
| Static request rejected by the lens manager | Lens task fault | Probe sends one per press; simulator checks the layout equals the stock bytes; fall back to the blocking stock-style wrapper (stack request) if the probe shows a fault (D6) |
| Lens drive accepted only outside MF on the E-P1 (the stock debug test forces non-MF first, section 2.3) | Probe P3 shows status != 0 in MF | P3 runs in MF; if refused, P3b repeats in S-AF (the build then drives first, switches to MF second; order swapped, D4) |
| Mode switch from our code corrupts the TakeFcs state (stage F) | AF stuck in MF / AF mode wrong | Debug-path sequence copied exactly (setter + mode_update); probe P stage never switches; F3 tests the restore; power cycle restores the setting from flash only if the mode was not saved: **U**, stage F restores explicitly |
| Fn press in a context the gate misses | Lens moves during AF / capture | Gate list in 3.3 and N1-N10; `st` machine; idle cells (U meaning, #117 probe) |
| Power-off within 2 s of a send | E-PM2 saw a lens-message error report, no damage | Nothing sent at shutdown; sends only from the live-view pass |
| Space clash | Overwrite | Claim row above; builder asserts 0xFF in stock and in every spec |

Rollback: the build changes no stock byte and writes no persistent setting (stage F writes the focus mode only through the stock setter, and restores it); power off, hold OK at power-on with the stock (or previous) file alone in `DCOLYMP`: the updater runs before segment B is loaded (V, stage 0 README).

## 11. Evidence to record

sha256 of stock and builds, lens models, probe photos and the filled tables (tape vs `obj_dst` vs sharp mark, settle passes), `exiftool -FocusDistance` lines, constants chosen, test and mutation results, `photo_check` output, in `research_notes/E-P1 snap focus/README.md` and the `bodies/e-p1/NOTES.md` test log. Failed or unrun tests stay open.
