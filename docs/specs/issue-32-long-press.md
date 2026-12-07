# Spec: issue #32, configurable long-press actions (CT-05): `e-p1-v26-longp`, probe `e-p1-v26-longpp`

Issue: https://github.com/Ilia/pen-ep-mods/issues/32 (CT-05). Prerequisites in the issue: #31 (CT-04 single press), #37 (CT-10, original assignments preserved).
Related: #28 (CT-01 Fn list builder), #29 (CT-02 extra buttons), #50 / #51 / #66 / #71 (actions a long press can call), #51 (shares the key hook).
Date 2026-12-08. Static research, nothing built, nothing flashed. Specs of #28, #29 and #31 were not yet in `docs/specs/` when this was written; re-check them before building.
Labels: **V** read from the bytes (address given), **I** inferred, **U** needs a camera measurement.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Stock = `firmware/OLY_E_068_1402_0000_0000.BIN`, unpacked block 0.

## 1. Goal and acceptance (from the issue)

Optional long-press action on a button, with a documented threshold, short/long precedence and cancellation; normal shutter events are never delayed. With the feature off or not configured, every button behaves exactly as stock (CT-10).

| ID | Criterion | Pass if |
|---|---|---|
| C1 (AT1) | Just below / just above threshold, hold across a mode transition, release, repeated press | one action per long hold, none for a tap, no stuck state; responsiveness measured against stock |
| C2 (AT2) | Invalid / unavailable inputs, incompatible contexts | no hang, no unrelated setting change; feature off = stock behaviour |
| C3 (AT3) | Regression | `docs/camera-checklist.md` rows 1-13; P/A/S/M, ART, menu, playback, capture, power cycle; `tools/photo_check.py` 0 errors |
| C4 (AT4) | Evidence | sha256 of stock and builds, readings, open items in `research_notes/E-P1 long press/README.md` |

Non-goals: LUT authoring actions (issue text), movie, new persistent setting (FR2), changing any pinned spec, binding OK / shutter / power / mode dial.

## 2. Facts the design stands on

### 2.1 Key events (press and release are separate: answered)

| Fact | Address | Label |
|---|---|---|
| All key events are posted by one function. Entry bytes `82 aa 00 c9 05` (`mov d0,d2; cmp 0,d2; bne 0x6F1C2027`), fall-through 0x6F1C2024 is `ret [d2,a2],44`. Block-0 offset of the entry 0x30BFF. 4 callers, each `call 0x6F1C201F,[d2,a2],44` | 0x6F1C201F; callers 0x6F1C16E4, 0x6F1C1B3B, 0x6F1C1BAB, 0x6F1C1F59 | V |
| Event builder `0x6F1C1FC8`: table type 2 (button): bit == polarity gives `code or 0x02000000` (press), else `code or 0x02010000` (release). Type 1 (switch): `code or 0x02020000` on a change (none when code 0x20 goes inactive) | 0x6F1C1FE5-0x6F1C2017 | V |
| `0x0202xxxx` is **not** a repeat. A held button produces no further event. (The Fn study found no `0x0202000D` record in any state table.) | same; Fn study | V |
| Key table: 5 port groups, records `{u32 code, u8 type, u8 polarity, u16 0}`; group index records (12 B) at 0x6F2DC4EC | table read | V |
| Group 0x6F2DC40C, 9 bits, type 2, polarity 1: codes `0x0D 0x83 0x85 0x86 0x0E 0x08 0x07 0x05 0x06` | 0x6F2DC40C | V |
| Group 0x6F2DC358: `0x101 0x04 0x10A` (type 2, polarity 0) and `0x501 0x50A` (type 1). Group 0x6F2DC2F8: `0x0C 0x100 0x400(sw) 0x87 0x509(sw)`. Group 0x6F2DC454: 8 bits, all code 0x20, type 1 (I: mode dial). Group 0x6F2DC3F8: `0x500` | tables | V |
| Which codes are shutter half / full, power: **not identified** (0x100, 0x101, 0x0C are candidates) | | U |
| Fn = key 0x0D (I from the key to setting table 0x6F3E9470 `0x0D -> 71`, and the shell's `0x0200000D` / `0x0201000D`). Press handler 0x6F3B78E1, release handler 0x6F3B7A3C; function code of a key from 0x6F361C5E (d0 = key) | Fn study | V (code), I (physical button) |
| Hold-type Fn functions (codes 0x138, 0x13B; group 0x10E, 0x139, 0x13A) use press and release: a delayed press changes them | Fn study, 0x6F361E73 | V (code), I (names) |
| Press filter: when flag 0x60189828 is 1, a `0x0200` press of keys 5-8 returns without posting; releases pass. Flag read by 0x6F1C136F, set by 0x6F1C1378 with a 200 ms timer (0x6F1C13CC clears it) | 0x6F1C2034-0x6F1C2062, 0x6F1C1378-0x6F1C13D9 | V |
| Raw ADC / dial path: a second ring at 0x601E5A40 (6-byte entries) via 0x6F1C21B4; not through 0x6F1C201F | 0x6F1C21B4 | V; out of scope |

### 2.2 Timer source (answered)

| Fact | Address | Label |
|---|---|---|
| Soft timer start: `0x6F29E528` with d0 = type (0 = OS alarm, **1 = 10 ms countdown list**), d1 = ms (u16), a0 = callback, a1 = arg. Form `call 0x6F29E528,[d2],8`. Returns the id in d0 (u16; the id is the slot number + 1; **0 = no free slot**, stock tests it at 0x6F1C13B5) | 0x6F29E528 (0x10D108), type 1 -> 0x6F29E7C8 | V |
| Type 1 list: 16 slots x 20 B at 0x60234DB0: +0 id u16, +4 state u16 (0 free, 1 used), +8 callback, +12 arg, +16 countdown u16 = `ms / 10 + 1` | 0x6F29E78D-0x6F29E7C7, 0x6F29E7C8-0x6F29E84B | V |
| Driver: 0x6F29E84E re-arms itself as a type 0 alarm of 10 ms (0x6F29E861: `d1 = 10`), counts every used slot down, and calls `callback(a0 = arg)` with `calls (a1)` when it reaches 0 | 0x6F29E84E-0x6F29E8FC | V (code), **U (real period, jitter)** |
| Cancel: `0x6F29E549(d0 = 1, d1 = id)`, form `call ...,[],4`, runs 0x6F29E8FD (frees the slot, decrements the live count) | 0x6F29E549 (0x10D129); stock use 0x6F1C138E | V |
| Live count 0x60234EF2 and **high-water mark 0x60234EF6** (u16): read them to see how many of the 16 slots stock uses | 0x6F29E804-0x6F29E825 | V |
| Deferral to a task: `0x6F29D48C(a0 = fn, a1 = arg)`, form `[d2,a2,a3],16`; 16-entry ring at 0x602343AC, write index 0x60234628, read index 0x6023462A; consumer 0x6F29D32C calls `fn(a0 = arg)` | 0x6F29D48C (0x10C06C), 0x6F29D32C | V (code), I (consumer runs in a task) |
| Stock precedent: 0x6F1C1B6B arms a 200 ms type 1 timer (callback 0x6F1C1B8D); that callback calls 0x6F29D48C with fn 0x6F1C1BA2, which posts `0x02000000` through 0x6F1C201F | 0x6F1C1B6B-0x6F1C1BB0 | V |
| A free-running tick counter / get-time call: **not found** (OS wrappers are `trap` stubs at 0x6F1A04xx, not decoded). Not needed. If one is wanted: decide D6 | | U |
| Alternative clock: the live-view hook 0x6F52FB4E runs once per pass, at least every 60 ms, in live view only (stage 0). Too coarse and not available in menus / playback | stage 0 README s4 | V |
| ABI: `call` stores the return address at (0,sp) without moving sp; a stub that calls C does `add -12,sp` first. Callback entry gets its arg in **a0**, C wants d0: a 2-instruction thunk `mov a0,d0; jmp c_fn` | stage 0 README s1, #51 s2.3 | V |

### 2.3 Actions a long press can run

| Action kind | How | Label |
|---|---|---|
| Stock function by event | post `0x02000000 or code` through the key post (thunk `call 0x6F1C201F,[d2,a2],44`, the same form as the four callers). Codes (value -> code table 0x6F3E94B0): face detect 0x113, MF 0x137, RAW 0x151, 0x150, 0x138, 0x13B, 0x10E, 0x139, 0x13A, 0x123. A state without a handler for the event ignores it | V (table), I (ignore) |
| New action (our code) | direct call of the action routine of #28 (174 film look), #50 (175 overlay toggles), #51 (CLEAN, `ov_user ^= 0x80`), #66 (aspect), #71 (lens). No Fn value or menu row needed | I (those specs are not built) |

## 3. Design

### 3.1 State machine (one eligible key in v1: Fn 0x0D)

```
RAM (0xAF33E7C0, 8 B):  u16 tid;  u8 st (0 idle, 1 armed, 2 fired);  u8 pad;  u32 spare
int lp_key_c(unsigned ev):             /* called from the stub; returns 1 = swallow the event */
    key = ev & 0xFFFF;  hi = ev >> 16
    if key != LP_KEY(0x0D) return 0               /* every other event: untouched */
    if hi == 0x0200:                              /* press */
        lp_cancel();                              /* a lost release must not leak a timer */
        tid = timer(1, LP_MS, lp_cb_thunk, 0);    st = tid ? 1 : 0
        return MODE_D ? 1 : 0                     /* mode D holds the press back */
    if hi == 0x0201:                              /* release */
        fired = (st == 2);  lp_cancel();  st = 0
        if MODE_D and not fired: replay_press();  return 0   /* the release then passes */
        return fired && SWALLOW_RELEASE            /* mode P: pass; mode D: swallow */
    return 0
void lp_cb(void)  { defer(lp_fire, 0); }          /* in timer context: only the stock deferral */
void lp_fire(void){ if (st == 1) { st = 2; tid = 0; run_action(); } }   /* in the task */
```
`lp_cancel()` = if `tid` then `cancel(1, tid)`; `tid = 0`. `replay_press()` = key post thunk with `0x0200000D`. Complexity of each function stays under 8.

### 3.2 Modes (decide D1)

| Mode | Press | Release | Cost | Use |
|---|---|---|---|---|
| **P parallel** (recommended first) | passes to stock at once | passes (a fired long press is still released to stock) | no delay at all | Fn FUNCTION = OFF (stock does nothing), or a tap function the user accepts to fire as well |
| **D deferred** | swallowed, armed | tap: replay press then pass release; long: swallow both | tap reaches stock late by its hold time (I: 80-200 ms); breaks hold-type Fn functions | exact short/long precedence |
Mode D must not be used when `0x6F361C5E(0x0D)` is a hold-type code (0x138, 0x13B, 0x10E, 0x139, 0x13A): the stub then behaves as mode P (V for the codes, decide D2).

### 3.3 Cancellation rules (the issue's wording)

- Release before the threshold: timer cancelled, nothing runs.
- Second press while armed or fired: state restarted (the old timer is cancelled first).
- Timer expired but `st != 1` when the task runs (released meanwhile): `lp_fire` does nothing.
- Power off, mode dial turn, menu entry while held: the release still reaches the stub (same function posts it); if it never does (the arrow hold-off, I), the next press restarts the state. A one-shot timer cannot fire twice.
- Never touches: shutter (not in the whitelist), OK / updater key (code 4 excluded), any key other than `LP_KEY`.

## 4. Patch sites

New spec `builds/e-p1-v26-longp.json` and probe `builds/e-p1-v26-longpp.json`. Start: the ops of `builds/e-p1-v26-s0.json` (stage 0: C toolchain, `tools/elf_ops.py`, start-up stub). Never edit an existing spec.

| # | Address / block-0 offset | Stock -> new | Size | Build |
|---|---|---|---|---|
| 1 | 0x6F1C201F / 0x30BFF | `82 aa 00 c9 05` -> `dc <rel32>` = `jmp lp_key`, rel32 = target - 0x6F1C201F. `expect` = the 5 stock bytes. **Shared with #51 (key stub B) and #31 / #29**: one stub with a filter chain; `lp_key_c` is one link of it | 5 B | probe, final |
| 2 | `lp_key` stub + C + thunks in `0x6F33E400-0x6F33E7BF` (block-0 offsets 0x1ACFE0-0x1AD39F; 0xFF in stock and in all 70 builds, V) | 0xFF -> code. Link script like stage 0's `s0.ld` with `.text` here. Budget 960 B, expected about 350 B | about 350 B | probe, final |
| 3 | RAM `0xAF33E7C0-0xAF33E7FF` (the end of the same run, uncached alias; 64 B reserved, 8 used) | `.data` ops with explicit zero init (`.bss` forbidden, stage 0 rule) | 8 B | probe, final |
| 4 | `lp_key` stub (asm, entered by the jmp; d0 = event; d2, a2 saved by the caller's `call ...,[d2,a2],44`) | `add -12,sp; mov d0,d2; call lp_key_c; add 12,sp; cmp 0,d0; bne .sw; mov d2,d0; cmp 0,d2; beq .r0; jmp 0x6F1C2027; .r0: jmp 0x6F1C2024; .sw: jmp 0x6F1C2024` | about 30 B | both |
| 5 | thunks (`fw.S`, 4-5 lines each): timer start 0x6F29E528 `[d2],8`; cancel 0x6F29E549 `[],4`; defer 0x6F29D48C `[d2,a2,a3],16`; key post 0x6F1C201F `[d2,a2],44`; Fn code 0x6F361C5E `[d2],8` (mode D only; arg convention I, check against 0x6F3B78E1); callback entry `mov a0,d0; jmp _lp_cb` | code | about 70 B | both |
| 6 | start-up stub and digit ops | as stage 0 / #49 (take s0's `.startup`) | | both |
| 7 | menus, settings, texts | **none** (the action and threshold are build constants) | 0 | both |

Free-space check (read the other specs, 2026-12-08): claimed ranges nearest to mine are #68 0x6F33E100-0x6F33E1FF, #69 0x6F33E000-0x6F33E0FF, #117 0x6F33D000-0x6F33DBFF, #67 0x6F338000-0x6F3397FF, #48 0x6F336000 (512 B), s0 0x6F334200-0x6F339E00 (0xAF339E00 RAM top). 0x6F33E200-0x6F33E3FF is left as slack for #68 / #69; **0x6F33E400-0x6F33E7FF is claimed here** (1 KB: code to 0x6F33E7BF, RAM state 0x6F33E7C0-0x6F33E7FF). Stock has 0xFF from 0x6F33E200 to 0x6F342000 and no build writes there (checked 2026-12-08). Clash: the key hook site 0x6F1C201F is also #51's (5 B hook). Decide D3. Element ids, settings and Fn values: this spec uses none.

## 5. Build, unit tests, mutation, CRAP

1. New folder `research_notes/E-P1 long press/`: `build_longp.py` (imports the stage 0 helpers and `tools/elf_ops.py`), `src/lp.c`, `src/lp_entry.S`, `test/`. The coordinator writes the specs to `builds/`.
2. Builder asserts: `expect` = the 5 stock bytes at 0x30BFF; rel32 resolves into the link's `.text`; the stub's replay bytes equal the stock semantics (`mov d0,d2; cmp 0,d2; bne 0x6F1C2027; ret` at 0x6F1C2024); no op overlaps the claimed ranges of other specs or the other candidate builds' ops except the documented start-up stub; `make.py apply` + `verify` pass; probe build has `LP_MS = 0` and no action.
3. pytest `test/test_build_longp.py`: op list = base ops + exactly rows 1-6; jump targets; byte-exact stub; nothing in 0x30BFF-0x30C5F except ours (or the shared #51 stub if merged); constants (`LP_KEY`, `LP_MS`, `MODE_D`, action) land in the image.
4. Simulator (`mn10300-elf-run`, stage 0 harness, fakes entered the stock way and clobbering every register their caller saved): `lp_key_c` against a C model. Sweep: events (Fn press / release / the other key codes of section 2.1 x 0x0200 / 0x0201 / 0x0202), states (idle, armed, fired), fake timer returning id 0 / 1, mode P and D, hold-type and tap Fn code. Check: only `LP_KEY` events change state; the swallow result per table 3.2; at most one timer live; cancel called on every release and re-press; `lp_fire` runs the action once; d3, a3, sp and (0,sp) preserved; stub ends at 0x6F1C2024 (event 0 or swallow) or 0x6F1C2027; d0 is the original event on pass.
5. Mutation: no C mutation tool for MN10300 here; use the stage 0 text mutator (operators, constants, branch senses) on `lp.c` and the stub. Target: no survivor in `lp_key_c`, `lp_fire`, the `hi` compares. Each survivor is a missing test (write it) or an equivalent mutant (say why). `build_longp.py`: mutmut (`tools/pyproject.toml`).
6. CRAP (threshold 30): every C function complexity under 8; report simulator branch coverage or say it is not measured. `build_longp.py`: coverage.py branch + radon.
7. Evidence in the README: sha256 of stock and builds, test inputs, expected versus actual.

## 6. Camera test checklist (first flash is stock or v25; one build at a time)

### 6.1 Probe `e-p1-v26-longpp` (answers the U facts; it swallows nothing and runs no action)

The probe draws on the live-view plane (stage 0 font, 8 px rows): `K` last event (u32), `N` event count, `T` timer state, `H` slot high-water 0x60234EF6, `L` live count 0x60234EF2, `A B C D` for four parallel timers armed on Fn press at 300 / 500 / 800 / 1200 ms (each shows `1` once fired). Tick source and callback context are tested by the same rows.

| # | Do | Pass if |
|---|---|---|
| P1 | Flash, FIRMWARE > BODY | 2.6, normal start-up |
| P2 | Live view, AF, face detection off; press and release each button once | row K shows `0200xxxx` then `0201xxxx` for each; write down the code of every button (shutter half / full, INFO, playback, MENU, delete: answers 2.1 last U) |
| P3 | Hold Fn for 5 s | K shows one press, no events while held (no repeat) |
| P4 | Hold Fn 0.2, 0.4, 0.7, 1.0, 1.5 s, 5 times each, filmed in phone slow motion | rows A-D fired exactly when hold time exceeds their value, within 40 ms (timer accuracy); no row fires after release |
| P5 | Read H and L before and after pressing everything | H below 16 with margin of at least 4 (timer slots available) |
| P6 | Hold Fn, turn the mode dial, release; hold Fn, open MENU, release | the release is seen (K shows `0201000D`); no stuck row |
| P7 | Hold OK at power-on with the card | updater runs (the key hook did not break it) |

### 6.2 Final `e-p1-v26-longp` (after the probe passes)

Setup: Fn FUNCTION = OFF (menu), long Fn = face detect (first action), `LP_MS` from P4 (default 500).

| # | Do | Pass if |
|---|---|---|
| L1 | 20 Fn taps (about 100 ms) | face detect never toggles |
| L2 | 20 holds at 0.3 s (below) | never toggles |
| L3 | 20 holds at 1.0 s (above) | toggles exactly once per hold, while still held; nothing at release |
| L4 | hold at the threshold minus 50 ms and plus 50 ms, 20 each | document the split (timing evidence, not pass / fail) |
| L5 | hold, turn the mode dial, release; hold, MENU, release; hold, half-press shutter, release | no hang, no second action, no stuck state; next tap and next long hold work |
| L6 | repeated presses: tap-tap-hold, hold-tap | each decided on its own |
| L7 | Fn FUNCTION = each stock value, long action OFF in the constants | tap behaves as `e-p1-v25` (hold-type functions included) |
| L8 | mode D build only: Fn tap with FUNCTION = MF (tap type) | MF toggles on release; measure the delay on slow-motion video against v25 (expect press to action + hold time) |
| L9 | shutter half press and full press, burst, shutter during a long Fn hold | exactly as v25; no delay on the shutter (phone video) |
| L10 | menu, playback, Live Control (OK), arrows, INFO, delete | exactly as v25 |
| L11 | 10 JPEG + RAW shots; `cd tools && uv run --no-project --with pillow --with rawpy python -I photo_check.py "<card>/DCIM"` | 0 errors |
| L12 | power off with Fn held; power-save wake with Fn held | no hang |
| L13 | Regression `docs/camera-checklist.md` rows 1-13; hold OK at power-on with the card | all pass; updater runs |

## 7. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| Timer callback context is the 10 ms alarm, not a task | a long action there could hang | I; the callback only defers through 0x6F29D48C (stock does this); P5 / L5 test it |
| Real timer period or jitter off | threshold wrong by a few tens of ms | U (probe P4) |
| Key stub on the update path | OK-held updater fails | I: Fn only, own RAM only; P7 and L13 test it. If P7 fails the hook is NO-GO |
| Slot headroom | 16 shared slots, none free: `tid` = 0, no long press, nothing else changes | V code, U headroom (P5) |
| Stub clobbers d3 / a3 / (0,sp) | hang on the first key | I (simulator test, same frame rule as stage 0) |
| Mode D: late tap, hold-type function broken | usability | V code (hold-type bypass, D2) |
| Posted function event is not handled in the current state | action silently skipped | I (safe fallback by design) |
| Lost release (arrow hold-off, state change) | state stays `fired` / `armed` until the next press | I (restart rule, section 3.3) |

Rollback: power off, flash the previous file; hold OK at power-on with the card: the updater runs before segment B; the hook is in the kernel range, restored from flash at every reset (stage 0 README s2); the other changes are unreferenced 0xFF runs.

## 8. Decide before build

| ID | Decision | Options |
|---|---|---|
| D1 | Mode | P (recommended; no delay) or D (exact precedence; tap delayed, hold-type bypass) |
| D2 | Mode D with a hold-type Fn function | bypass to mode P (recommended) or refuse to build |
| D3 | Key hook 0x6F1C201F | one shared stub with #51 / #31 / #29 (who writes it first; order of the filter chain), or this spec waits |
| D4 | Action in the first build | face detect 0x113 (stock, handled by the state tables) or an action of #50 / #51 (needs those built); first build can carry a placeholder |
| D5 | How the action is chosen | build constant (recommended first), card file read at start-up (needs its own spec; #51 lists a card config file as a non-goal), menu row (a new stored setting: avoided by FR2) |
| D6 | Threshold default | 500 ms until P4; a tick counter instead of the timer only if P4 shows the timer is unusable (none found) |
| D7 | Eligible keys | Fn 0x0D only (v1). Arrows 5-8 (hold-off flag, native fixed actions, #29), OK 4 (updater key) excluded |
| D8 | SWALLOW_RELEASE after a fired long press in mode P | pass (stock sees the release of a press it already got; recommended) or swallow |
| D9 | Probe rows | as 6.1; merge with the #51 key probe (one probe build for both) |

## 9. Dependencies

- Shares the key hook with #51 (stub B, probe), #31 and #29: one shared stub and filter chain. The probe key log also answers #51's INFO key code and the "Fn key code" unknown.
- Needs #28 / #50 / #51 / #66 / #71 only for actions of our own; a stock function event needs nothing.
- Needs stage 0 (C toolchain, `tools/elf_ops.py`, start-up stub) as base; does not need #49 (the probe's plane text can reuse stage 0's tick, or be dropped in favour of the FIRMWARE-screen trick of the fovea notes).
- Effort: probe S; final mode P M; mode D adds S.
