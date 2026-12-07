# Spec: issue #33, configurable double-press actions (CT-06): `e-p1-v26-dblp`, probe `e-p1-v26-dblpp`

Issue: https://github.com/Ilia/pen-ep-mods/issues/33 (CT-06). Prerequisites in the issue: #32 (CT-05 long press), #31 (CT-04 single press). Folded in from #37 (CT-10): original assignments preserved.
Builds on `issue-28-fn-builder.md` (DISP at the release hook 0x6F3B7A67, `fn_act`, FNTAB), `issue-31-single-press-actions.md` (native values, DOWN site 0x6F3B7938 reserved, section 3.5) and `issue-32-long-press.md` (soft timer 0x6F29E528, press/release events, thunks, hold-type rule). Also read: `issue-29-extra-buttons.md`.
Date 2026-12-08. Static research, nothing built, nothing flashed. Labels: **V** read from the bytes (address given) or a verified note, **I** inferred, **U** needs a camera measurement or an owner choice.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Stock = `firmware/OLY_E_068_1402_0000_0000.BIN`, unpacked block 0.

## 0. Verdict

**Feasible; effort M (L if the owner wants it on arrows too).** No new stock hook is needed beyond the two Fn handler sites. The hard part is that a button with a double action may not fire its single action until the double window has closed. Stock fires natives at press and rows at release; with a double action the single is **held back and replayed** after the window. Disabled double press adds no delay and no code path (one flag test).

## 1. Goal and acceptance (from the issue)

| ID | Criterion | Pass if |
|---|---|---|
| AT1 | Two presses inside / outside the window, triple press, long press, mode switch | each gesture runs its documented action exactly once; the single runs once, after the window; double disabled = baseline latency (measured against `e-p1-v25`) |
| AT2 | Negative / fallback | double = none, unknown value, hold-type function, menu / playback / Live Control / movie / iAUTO / ART / SCN: no hang, no unrelated setting changed; stock behaviour |
| AT3 | Regression | `docs/camera-checklist.md` rows 1-13; P/A/S/M, ART, menu, playback, capture, power cycle; `tools/photo_check.py` 0 errors |
| AT4 | Evidence | sha256 of stock and builds, readings, open items in `research_notes/E-P1 double press/README.md` |

Documented timing and precedence (the issue asks for both): window W (default 300 ms, U), counted from the **release** of the first press to the **next press**; long press L (500 ms, #32). Precedence: **long > double > single**. Opt-out: a build constant (`DBL_VALUE = 0`) or no double action chosen. Non-goals: LUT actions, movie, new persistent setting (FR2), pinned specs, OK / shutter / power / dial.

## 2. Facts

### 2.1 Reused from other specs (not re-derived)

| Fact | Address | Label |
|---|---|---|
| Key events: press `0x0200xxxx`, release `0x0201xxxx`, no repeat while held; all posted through 0x6F1C201F, which puts the event on a queue (`0x6F1A04C5(queue 0x601E5A48)`, V now) that the UI task consumes | 0x6F1C201F; #32 s2.1 | V |
| Soft timer 0x6F29E528 (type 1, 10 ms steps, 16 shared slots), cancel 0x6F29E549, deferral to a task 0x6F29D48C, stock precedent that posts a key event from a deferred task (0x6F1C1B6B-0x6F1C1BB0) | #32 s2.2 | V (code), U (period, jitter) |
| Fn press handler 0x6F3B78E1 (state-table record `{0x0200000D, ...}` in 0x6F4B3480, 0x6F4B3B7C, 0x6F4B3ED8), release handler 0x6F3B7A3C. **DOWN site 0x6F3B7938** (`82 aa 00 c9 05` = `mov d0,d2; cmp 0,d2; bne 0x6F3B7940`, block-0 offset 0x226518, d0 = function code from 0x6F361C5E(13)). **UP site 0x6F3B7A67** (`82 aa 00 c8 32`, offset 0x226647, #28 owns it as DISP) | disassembled again 2026-12-08 | V |
| Press handler: code 0 -> `jmp 0x6F3B79CA` (pending word 0x60243E58 := 2000, returns d2 = 0 = no event); code != 0 -> state checks, `pending := value`, returns event `0x0200<code>`. Release handler: code 0 -> tail 0x6F3B7A9C; code != 0 -> `d2 |= 0x02010000`. Handler result 0 = consumed | 0x6F3B79CA, 0x6F3B7A9C | V |
| Function code table 0x6F3E94B0, 52 records `{value, code, extra}`. Stock Fn values: 362 -> 0x113, 129 -> 0x137, 33 -> 0x151, 2123 -> 0x150, 418 -> 0x123 (tap-like, I); **162 -> 0x138, 121 -> 0x10E, 2097 -> 0x139, 178 -> 0x13A (hold-type, I)**; 246 -> 0x13B (not in the E-P1 list); 2000 -> 0 | table read | V (codes), I (types) |
| Value 174 (PICTURE MODE) is tested **inside GATE** by `setting 71 == 174` (ar5p b0) | #28 s2.1 | V |
| Fn press handler runs only in states whose table holds an Fn record; its own prelude 0x6F3C978A (clears setting 418 under a condition) runs before the DOWN site | 0x6F3B78E1-0x6F3B7931, 0x6F3C978A | V (code), I (idempotent) |

### 2.2 New in this spec

| Fact | Address | Label |
|---|---|---|
| The DOWN site is before the `code == 0` test, so a press with Fn FUNCTION = OFF or a row value (code 0) also reaches it. The site is written by no build (checked below) | 0x6F3B7938 | V |
| Swallowing a press = `clr d2; jmp 0x6F3B79CA` (exactly what stock does for code 0). Swallowing a release = `clr d2; jmp 0x6F3B7A9C` (what R does at 0x6F1B4943). With the press swallowed, pending stays 2000 and the release tail 0x6F3B7A9C skips its 0x6F37A1D5 call | 0x6F3B7A9C-0x6F3B7AB9 | V |
| A replayed Fn press + release posted through 0x6F1C201F re-enters both handlers with the stock state gates (0x6F37E1CC(122), (256), table state) at replay time | I | I |
| Function code of a value can be substituted at both sites: the DOWN stub passes d0 to the stock path (0x6F3B7940 compares d0), the UP stub sets d2 = code before 0x6F3B7A6C. A native action then runs exactly as if Fn were assigned to it for one press / release, in the UI task, with all stock gates | 0x6F3B7940, 0x6F3B7A6C | V (flow), I (effect) |
| Which task runs the timer deferral consumer 0x6F29D32C: not decoded. Replay by posting key events avoids the question for actions | | U |

## 3. Design

### 3.1 One key state machine for #31, #32, #33 (key Fn, 0x0D)

One C module `gest` (RAM 8 B) that #32 and #33 share. #31 (single press) is not a state: it is what happens when no gesture is configured or when the window closes.

Config (build constants, FR2): `LONG_VALUE` (#32, 0 = none), `DBL_VALUE` (#33, 0 = none), `L_MS`, `W_MS`, `MODE_D` (#32). Helpers: `has_single(code)` = `code != 0` or setting 71 is 174 or setting 71 is a FNTAB value (`fn_has`, new in #28); `hold_type(code)` = code in {0x138, 0x13B, 0x10E, 0x139, 0x13A}.

| Config | Press | Release | Added delay |
|---|---|---|---|
| none (stock) | pass | pass | 0 (one flag test returns code at once, no timer) |
| single only (#31) | pass | pass | 0 (no hook state) |
| long only (#32) | pass (mode P) or held (mode D) | pass; mode D replays the press first on a tap | P: 0; D: hold time |
| double only (#33) | held if `has_single`, else pass | held if the press was held; arms W | single: hold + W (native) or W (row); no single: 0 |
| long + double | as double, plus L timer on every press | | single as double; long: 0 beyond L |
| hold-type function (any config) | pass, machine bypassed | pass | 0 |

States: IDLE 0, DOWN1 1 (first press down), WAIT 2 (released, window open), DOWN2 3 (second press down), LONG 4. Flag `held` = the press was swallowed. One timer id `tid` at most, plus one 100 ms clean-up timer.

| State | Event | Action | Next |
|---|---|---|---|
| IDLE, DOWN1, DOWN2, LONG (re-press: lost release) | real press | cancel timer; `held = has_single && (DBL or MODE_D) && not hold_type`; arm L if `LONG_VALUE`; return swallow if `held` | DOWN1 |
| WAIT | real press | cancel W; **fire double** (replay with `sub = DBL`); swallow | DOWN2 |
| DOWN1 | real release | cancel L; if `DBL_VALUE`: arm W, swallow if `held`; else (no double) if `held`: replay the press, pass the release | WAIT or IDLE |
| DOWN2, LONG | real release | swallow if the press was swallowed or fired; pass otherwise | IDLE |
| DOWN1 | L expired (task) | fire long (replay with `sub = LONG`) | LONG |
| WAIT | W expired (task) | if `held`: replay the single (`sub = SINGLE`, no substitution) | IDLE |
| any | replay press / release (`rp` bits) | substitute the code of `sub`, clear the bit, return | unchanged |
| IDLE, WAIT | stray release | pass | unchanged |

Precedence in words: a press held past L is a long press, only. A press released before L is a tap. A tap followed by a second press within W is a double, fired **at the second press-down** (lower latency; D4), its release swallowed. A tap not followed in W is a single, replayed after W. A third press starts a new sequence: **triple = double, then single** (documented, D5). Mode dial turn or menu entry during the window: the replay goes through the stock gates at replay time and is ignored where Fn has no handler (I).

### 3.2 Replay with substitution (how an action runs)

Every action, single, long and double, is **a replayed Fn press and release** posted through 0x6F1C201F from the timer's task. `sub` selects what the two handler sites see:

| `sub` | DOWN site returns | UP site / DISP | Effect |
|---|---|---|---|
| SINGLE | the real code | real code, `ovr = 0` | the stock single, late |
| DBL native (`DBL_CODE != 0`) | `DBL_CODE` | `DBL_CODE` | that native function, as if Fn were assigned to it (needs a press record in table 0x6F4B1988; builder asserts, #31 s3.3 lists them) |
| DBL row (`DBL_CODE == 0`, value in FNTAB) | 0 | 0, `ovr = DBL_VALUE` | `fn_dispatch` reads `ovr` instead of setting 71, then `fn_act` runs the row with the real ctx and `fn_gate` |

`DBL_VALUE` 174 (PICTURE MODE) is **not allowed**: GATE reads setting 71 itself (V); `DBL_VALUE` must be absent from hold-type codes and from 2000. Why replay and not a direct call: the action runs in the UI task inside the stock handler, with its real `ctx` (0x60244248, V from GATE) and every stock gate; no task-context question (U in #32 s7). The 100 ms clean-up timer clears `rp`, `sub`, `ovr` if a replayed event is dropped (queue full, state without an Fn record), so a later real press can never be taken for a replay.

### 3.3 Code sketch (C, complexity each under 8)

```
struct g { u16 tid, ovr; u8 st, held, rp, sub; };      /* 8 B, RAM 0xAF3407C0 */
int gest_dn(int code) {            /* DOWN stub: returns the code to use, or -1 = swallow */
    if (g.rp & 1) { g.rp &= ~1; return g.sub == DBL ? DBL_CODE : code; }
    if (!(LONG_VALUE || DBL_VALUE) || hold_type(code)) return code;     /* disabled: no cost */
    if (g.st == WAIT) { cancel(); g.st = DOWN2; fire(DBL); return -1; }
    cancel(); g.st = DOWN1;
    g.held = has_single(code) && (DBL_VALUE || MODE_D);
    if (LONG_VALUE) g.tid = timer(1, L_MS, cb_l, 0);
    return g.held ? -1 : code;
}
int gest_up(int code) {            /* top of DISP: code or -1 */
    if (g.rp & 2) { g.rp &= ~2; if (g.sub == DBL) { g.ovr = DBL_CODE ? 0 : DBL_VALUE; return DBL_CODE; } return code; }
    ... (table in 3.1)
}
void fire(int sub) { g.sub = sub; g.rp = 3; post(0x0200000D); post(0x0201000D); arm_clean(); }   /* in the task */
```
Timer callbacks: `cb_l` / `cb_w` only defer (`0x6F29D48C`), as stock does; the task checks `st` before acting (a released or cancelled timer does nothing). `fn_dispatch` in #28 reads `ovr ? ovr : fw_get(71)` and clears `ovr`. `post()` sets no state of its own: replay events re-enter the DOWN / UP sites and are recognised by `rp`.

## 4. Patch sites (new spec `builds/e-p1-v26-dblp.json`; probe `builds/e-p1-v26-dblpp.json`)

Start: the ops of `e-p1-v26-fnb` (#28) plus the stage 0 toolchain (`builds/e-p1-v26-s0.json`). Never edit an existing spec. The probe starts from s0 only.

| # | Address / block-0 offset | Stock -> new | Size | Build |
|---|---|---|---|---|
| 1 | 0x6F3B7938 / 0x226518 | `82 aa 00 c9 05` -> `dc <rel32>` = `jmp gdn`. `expect` = the 5 stock bytes | 5 B | probe, final |
| 2 | stub `gdn` in 0x6F340400-0x6F3406FF | `mov d0,d2; add -12,sp; call gest_dn; add 12,sp; cmp -1,d0; beq .sw; mov d0,d2; cmp 0,d2; bne 0x6F3B7940; jmp 0x6F3B793D; .sw: clr d2; jmp 0x6F3B79CA`. d0 = new code at 0x6F3B7940 (stock compares d0) | about 36 B | both |
| 3 | UP: **#28's DISP gets a prologue** (not a new hook; one writer): `add -12,sp; call gest_up; add 12,sp; cmp -1,d0; bne .go; clr d2; jmp 0x6F3B7A9C; .go:` then DISP's first line (`mov d0,d2; cmp 0,d2; beq z; jmp 0x6F3B7A6C`). The probe has its own stub at 0x6F3B7A67 (`82 aa 00 c8 32` -> `jmp gup`, replays the 5 bytes) because it is built from s0, without #28 | about 24 B | final; probe |
| 4 | `fn_dispatch` (#28): value = `ovr ? ovr : fw_get(71)`; `fn_has(v)` (FNTAB lookup, 12 B) | tiny | final |
| 5 | C module `gest` + thunks (timer start `[d2],8`, cancel `[],4`, defer `[d2,a2,a3],16`, post 0x6F1C201F `[d2,a2],44`, callback entry `mov a0,d0; jmp cb`) in `0x6F340400-0x6F3406FF` (block-0 offsets 0x1AEFE0-0x1AF2DF) | 0xFF -> code. Budget 768 B, expected about 330 B | about 330 B | both |
| 6 | RAM `0xAF3407C0-0xAF3407FF` (64 B reserved, 8 used, explicit zero init, no `.bss`) | `.data` ops | 8 B | both |
| 7 | start-up stub, digit ops | as stage 0 | | both |
| 8 | menus, settings, texts | **none** (actions and times are build constants, D6) | 0 | |

If #32 and #33 are built together (recommended, D2): one module in #32's range 0x6F33E400-0x6F33E7BF (960 B) with rows 1-2 and 5-6 merged; this spec's claim is then dropped. The key-post hook 0x6F1C201F is **not used** by #33 (it only calls it); #32's `lp_key` is replaced by the DOWN / UP sites (D1).

### 4.1 Free space (all of `docs/specs/` read after `git pull`, 2026-12-08)

| Range | Claim | Evidence |
|---|---|---|
| 0x6F340400-0x6F3407FF (1,024 B: code 0x6F340400-0x6F3406FF, slack to 0x6F3407BF, RAM 0xAF3407C0-0xAF3407FF) | #33 | 0xFF in stock block 0 from 0x6F33EF00 to 0x6F341FFF (V, read); **#116 (pulled 2026-12-08) claims 0x6F340000-0x6F3400FF, so this claim starts at 0x6F340400**; no other spec lists an address in 0x6F340100-0x6F341FFF (grep of every spec; #29 stops at 0x6F33FFFF, #117 and #68 only quote the run end 0x6F341FFF); no op of the checked `builds/*.json` writes it (see 4.2); the only aligned words in block 0 that read as a pointer into the range are ASCII text (0x6F4669B8) |
| 0x6F33E400-0x6F33E7FF | #32 (not touched) | clash only if merged (D2) |
| Hook sites 0x6F3B7938 and 0x6F3B7A67 | #33 DOWN (new); UP is #28's | no build writes 0x6F3B7938 (V, 4.2) |

### 4.2 Check of the other builds (V, 2026-12-08)

All 56 `builds/*.json` specs for E068 were applied with `tools/make.py` `apply` and their edit sets compared: none writes any byte of 0x6F340000-0x6F341FFF (block-0 offsets 0x1AEBE0-0x1AFBDF; #116 will write 0x6F340000-0x6F340031 when built). The DOWN site 0x226518-0x22651C is checked the same way (result in the comment). The builder must repeat both checks on every run, against stock and every `builds/e-p1-v26-*.json`. README row added with this spec.

## 5. Builder, unit tests, mutation, CRAP

1. New folder `research_notes/E-P1 double press/`: `build_dblp.py` (stage 0 helpers, `tools/elf_ops.py`, the #28 builder), `src/gest.c`, `src/gest_entry.S`, `test/`. The coordinator writes the specs to `builds/`.
2. Builder asserts: `expect` = 5 stock bytes at 0x226518; rel32 resolves into `.text`; the stub's replay bytes equal stock semantics; `DBL_VALUE` is absent from hold-type codes, 2000 and 174; if native: present in 0x6F3E94B0 with a press record in table 0x6F4B1988; if row: in FNTAB; no op overlaps another spec's claim; `make.py apply` + `verify` pass; `DBL_VALUE = 0` build equals the base build except for the hook and stub (disabled = no-op) and the module returns the code at once.
3. pytest `test/test_build_dblp.py`: op list = base + exactly rows 1-6; jump targets; byte-exact stubs; constants land in the image.
4. **Model test first**: a pure Python model of 3.1 and a randomised sequence test (press, release, timer expiry, replay arrival, lost release, repeated press) checking: at most one action per gesture; `held` presses are replayed exactly once or fired as double, never both, never dropped; at most one timer live (plus the clean-up one); timers cancelled on every transition out of DOWN1 / WAIT; IDLE has no timer; with `DBL_VALUE = LONG_VALUE = 0` no timer call, no swallow, result = input (baseline latency); a lost release restarts cleanly.
5. Simulator (`mn10300-elf-run`, stage 0 harness; fakes clobber every register the caller saved): `gest_dn`, `gest_up`, the stubs against the model, same sweep as the model, plus fake timer returning id 0 (no slot: no gesture, press passes), fake post failing (clean-up timer clears `rp`), d3 / a3 / sp / (0,sp) preserved, stub ends at 0x6F3B7940 / 0x6F3B793D / 0x6F3B79CA.
6. Mutation: no C mutation tool for MN10300 here; use the stage 0 text mutator (operators, constants, branch senses) on `gest.c` and the stubs. Target: no survivor in `gest_dn`, `gest_up`, `fire`, the state compares. Each survivor is a missing test or an equivalent mutant (say why). `build_dblp.py`: mutmut (`tools/pyproject.toml`). Report the real score and every survivor.
7. CRAP (threshold 30): every C function complexity under 8 (split `gest_up` per state if needed); simulator branch coverage reported or "not measured"; `build_dblp.py`: coverage.py branch + radon.
8. Evidence in the README: sha256 of stock and builds, test inputs, expected versus actual.

## 6. Camera test checklist (first flash is stock or v25; one build at a time)

### 6.1 Probe `e-p1-v26-dblpp` (swallows nothing, runs no action; merge with #32's probe `longpp`, D9)

Rows on the live-view plane: `K` last Fn event, `N` count, `G1-G4` four timers armed at every Fn **release** at 150 / 250 / 350 / 500 ms, shown as `1` at the next Fn press while still running (= the gap was shorter), `H` / `L` slot high-water 0x60234EF6 / live 0x60234EF2, `Q` replay test: on Fn press post `0x0200000D` + `0x0201000D` once from the task (a flag stops a loop) and count how often the DOWN site is entered.

| # | Do | Pass if |
|---|---|---|
| P1 | Flash, FIRMWARE | 2.6, normal start-up |
| P2 | Double-tap Fn 20 times at your natural speed | rows G show the gap bucket; note the 90th percentile gap: sets W (default 300) |
| P3 | Tap Fn once and wait | no G row shows `1`; no event after the window |
| P4 | Press `Q` test once with Fn FUNCTION = FACE DETECT | DOWN site entered twice (real + replay); the replay toggles face detect once (V that a replay reaches stock; answers U in 2.2); no hang, no loop |
| P5 | Same with Fn FUNCTION = OFF, then a hold-type value (MF assist 2097 / 162) | no hang |
| P6 | Read H and L | H at most 11 (headroom 5 for L, W and clean-up timers) |
| P7 | Hold OK at power-on with the card | updater runs |

### 6.2 Final `e-p1-v26-dblp` (after the probe passes). Setup: Fn FUNCTION = FACE DETECT (362), `DBL_VALUE` = a row of #28 (e.g. IMAGE ASPECT 396) or a native (WB 12)

| # | Do | Pass if |
|---|---|---|
| D1 | 20 single taps | face detect toggles once per tap, **after** W (phone slow-motion video: press-to-toggle = hold + W); never twice |
| D2 | 20 double taps inside W | the double action runs once at the second press; face detect never toggles |
| D3 | 20 double taps just outside W (W + 50 ms) | two singles (two toggles), no double |
| D4 | 20 triple taps | one double, then one single (documented) |
| D5 | hold Fn 1 s (long press, with #32 built) | long only; no single, no double |
| D6 | tap then hold the second press 1 s | one double at the press; release swallowed; no long |
| D7 | tap, turn the mode dial inside W | single replays through the gates or is ignored; no hang |
| D8 | tap then half-press the shutter inside W; tap then MENU | no hang, no stuck state, next gesture works |
| D9 | Fn FUNCTION = OFF with a double configured | double fires on the second press; single tap does nothing; no added latency (video) |
| D10 | Fn FUNCTION = each stock value | tap values (362, 129, 33, 2123, 418) act after W; hold-type values (162, 121, 2097, 178) act as v25, no delay, no double |
| D11 | **Double disabled build** (`DBL_VALUE = 0`) | Fn tap latency equals v25 (video, 20 taps); hold-type unchanged |
| D12 | shutter half / full, burst, shutter during a Fn gesture | exactly as v25; no delay on the shutter |
| D13 | menu, playback, Live Control, arrows, INFO, delete | exactly as v25 |
| D14 | 10 JPEG + RAW shots; `cd tools && uv run --no-project --with pillow --with rawpy python -I photo_check.py "<card>/DCIM"` | 0 errors |
| D15 | power off with Fn held / during W; power-save wake | no hang |
| D16 | Regression `docs/camera-checklist.md` rows 1-13; hold OK at power-on | all pass; updater runs |

## 7. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| Replayed events do not reach the handlers, or a dropped replay leaves `rp` set | single lost; a later real press taken as a replay | U (P4); clean-up timer clears `rp`, `sub`, `ovr` after 100 ms |
| Real press arrives between the replay post and its consumption | order mix-up | I, ms-wide; test D2 / D4 at speed |
| Replayed press runs the stock prelude 0x6F3C978A twice | none if idempotent | I |
| Timer slots (16 shared) exhausted | `tid = 0`: no gesture, press passes (stock) | V code, U headroom (P6) |
| Real timer period / jitter | W off by tens of ms | U (P2) |
| Stub clobbers d3 / a3 / (0,sp) | hang on the first Fn press | I (simulator test) |
| UP hook sits inside #28's DISP | a bug there breaks PICTURE MODE and all rows | I; D11 and checklist rows |
| Held single feels laggy | usability | by design; W is a constant; double off = no delay |

Rollback: power off, flash the previous file; hold OK at power-on with the card for the updater (it runs before segment B, V in #32 s7). The two hook sites sit in the Fn handlers, which run only after an Fn press, so a bad stub cannot stop the camera booting (I); U: confirm on the probe (P1, P7).

## 8. Decide before build

| ID | Decision | Options |
|---|---|---|
| D1 | Sensor | DOWN / UP sites (recommended: UI task, state context, exact release handling needs the restart rule) or the key-post tap of #32 (`lp_key`; sees every event, no state context, needs a gate); the machine in 3.1 is the same either way, only the adapter differs. **#32 as written uses the tap; #31 reserved the DOWN site.** |
| D2 | One module for #32 and #33 | yes (recommended, one claim, one stub) or two builds |
| D3 | W default | 300 ms until probe P2 |
| D4 | Double fires at | second press (recommended) or second release |
| D5 | Triple press | double then single (default) |
| D6 | How actions are chosen | build constants (recommended), card file (needs its own spec; see #29 D3), or a stored setting (avoided by FR2; setting 74 / row 720 is dormant, U) |
| D7 | Allowed `DBL_VALUE` | natives with a press record, FNTAB rows; not 174, 2000, hold-type |
| D8 | Hold-type function with a gesture | bypass (recommended) or refuse to build |
| D9 | Probe | merge with #32's probe (one build) |
| D10 | Action path | replay with substitution (recommended) or defer + `fn_act` (task context U) |
| D11 | #28 changes (prologue in DISP, `ovr`, `fn_has`) | accepted by the #28 author before building |
| D12 | Other keys | Fn only; arrows via #29's release call sites (own handlers, own state) |

## 9. Dependencies and effort

Needs #28 (DISP prologue, `fn_has`, `ovr`), stage 0 (toolchain), #32 (shared module, timer thunks), #31 (natives as double actions). Does not need a new setting or menu. Effort: probe S, final M.
