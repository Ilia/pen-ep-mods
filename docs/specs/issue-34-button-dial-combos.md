# Spec: issue #34, button and dial combinations (CT-07): `e-p1-v26-combo`, probe `e-p1-v26-combop`

Issue: https://github.com/Ilia/pen-ep-mods/issues/34 (CT-07). Prerequisites in the issue: #31 (CT-04), #35 (CT-08, dial assignments; no spec yet), #37 (CT-10, original assignments preserved).
Related: #28 (Fn builder, `fn_act`), #29 (extra buttons), #32 (long press), #33 (double press), #117 (dial events), #51 (key probe).
Date 2026-12-08. Static research, nothing built, nothing flashed. Read: #28, #29, #31, #32, #33, #117 and `docs/specs/README.md`.
Labels: **V** read from the bytes (address given), **I** inferred, **U** needs a camera measurement.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Stock = `firmware/OLY_E_068_1402_0000_0000.BIN`, unpacked block 0.

## 1. Goal and acceptance (from the issue)

A selected button held while the dial turns invokes an assigned action. Only the intended dial events are consumed; every other turn rotates as stock. Native priority for capture, power, menu, playback. Feature off, unconfigured or unavailable = stock (FR2, CT-10). No LUT authoring actions. No new persistent setting unless needed (FR2).

| ID | Criterion | Pass if |
|---|---|---|
| AT1 | Each direction with / without the modifier, release mid-turn, change mode | correct action and step count; no unintended aperture / shutter / EV change |
| AT2 | Invalid inputs, incompatible contexts | no hang, no partial state; build with an empty combo table = stock |
| AT3 | Regression | `docs/camera-checklist.md` rows 1-13; P/A/S/M, ART, menu, playback, capture, power cycle; `tools/photo_check.py` 0 errors |
| AT4 | Evidence | sha256 of stock and builds, probe readings, results in `research_notes/E-P1 button dial combos/README.md` |

Non-goals: movie, LUT authoring actions, new persistent setting, binding OK / shutter / power / mode dial, changing a pinned spec, combos in menu / playback / Live Control (v1: live view shooting only).

## 2. Facts the design stands on

### 2.1 How a dial turn reaches the application

| Fact | Address | Label |
|---|---|---|
| Dial events: `0x02030040`, `41`, `42`, `43`. Table of 4 rows `{u32 event, u8 b4, u8 b5, u8 b6, 0}`: `0x40 {0,0,2}`, `0x41 {1,0,1}`, `0x42 {2,1,1}`, `0x43 {3,1,1}` | 0x6F2DC254 | V |
| Jog table: 4 entries x 28 B at 0x601E597C. Entry +12 queue id, +16 type, +18 last raw, **+20 / +22 accumulators (one per direction)**, +24 registered event code | 0x6F1C0F4B-0x6F1C0F5E, 0x6F1C0D33 | V |
| Hardware poll callback 0x6F1C0F9C (arg = channel) registers only the rows with b5 == 0 (`cmp 0` at 0x6F1C0DA8), so **hardware channels 0 and 1 feed events 0x40 and 0x41**. Whether 0x42 / 0x43 are ever posted by hardware is not shown by the code | 0x6F1C0DA0-0x6F1C0DB4, 0x6F1C0FBF | V (code), U (0x42 / 0x43) |
| The consumer 0x6F1C10DE posts one event per batch with `0x6F1C112D(code, 3)` = `0x02030000 or code` only if entry +24 (code) is non-zero and +16 == 1. The code is set by `0x6F1C0E4F(event)` (called from 0x6F354407) and cleared by `0x6F1C0E84` (0x6F354425). So **the state machine switches dial events on per state** | 0x6F1C10DE-0x6F1C10F7, 0x6F1C0E4F, 0x6F1C0E84 | V |
| The event carries no direction and no count. The count is read later by `0x6F35446B(event)` -> `0x6F1C0F2E`: returns `acc[+22] - acc[+20]` (signed, `exth`) and clears both. Called with `call 0x6F35446B,[],8`, d0 = full event | 0x6F35446B, 0x6F1C0F2E-0x6F1C0F73 | V |
| Poster of the queue: 0x6F1C1170, 3 callers (0x6F1C10F3, 0x6F1C11DA, 0x6F1C1222). It does not know the application state | 0x6F1C1170 | V |

### 2.2 The live-view handlers (where a combo can be taken)

| Fact | Address | Label |
|---|---|---|
| Live-view main state table: records `{event, 1, handler, 0}` at 0x6F4B3CBC (0x40), 0x6F4B3CCC, 0x6F4B3CDC, 0x6F4B3CEC; handlers 0x6F3BE84C / 5D / 6E / 7F: `add -4,sp; mov event,d0; call 0x6F3BE890,[d2,d3,a2,a3],32; ret [],4` | 0x6F4B3CBC | V |
| Two more families, same shape: wrappers 0x6F3C1E50 (records 0x6F4B4034-0x6F4B4064) call **0x6F3BE97E**; wrappers 0x6F3C6374 (records 0x6F4B1C68 and 0x6F4B1EF8, two states) call **0x6F3C63B8** (which calls 0x6F3C6580 for the function lookup). What states they are (half-press, AF lock, ART) is **U** | 0x6F3C1E50, 0x6F3C6374 | V (code), U (states) |
| Other dial tables (menus, playback, magnify, MF assist, Live Control) are separate records with other handlers (0x6F38805C, 0x6F3A9089, 0x6F3B82CB ...). They are not touched | list from a scan of block 0 | V |
| Function 0x6F3BE890 (d0 = event, a0 = ctx arg): prologue `43 0c` `mov a0,(12,sp)`, `42 08` `mov d0,(8,sp)`, `dd 82 b9 fb ff 00 00` `call 0x6F37A216,[],0` (= 11 B), continues at **0x6F3BE89B** `mov d0,d2`. Mode = `get(35)`, function id = `0x6F3B9042(mode, event)` | 0x6F3BE890-0x6F3BE8B9 | V |
| 0x6F3BE97E prologue is the same shape: `43 0c 42 08 dd 94 b8 fb ff 00 00` (11 B), continues at its `mov d0,d3` after the call (0x6F3BE989). 0x6F3C63B8 prologue: `43 0c 42 08 cd ce 33 00 04` (`call 0x6F3C978A,[],4`, 9 B), continues at 0x6F3C63C1 | 0x6F3BE97E, 0x6F3C63B8 | V |
| **Stock's own "ignore this event" exit** at 0x6F3BE90D-0x6F3BE917: `mov (8,sp),d0; call 0x6F35446B,[],8; clr d0; ret [d2,d3,a2,a3],32`. A stub that drains the event itself and does `clr d0; ret [d2,d3,a2,a3],32` is therefore exactly stock's own swallow | 0x6F3BE90D | V |
| Dial function per (mode, event): lists `{u16 mode, u16 setting}` at 0x6F4B15C4 (events 0x40 / 0x42) and 0x6F4B15E4 (0x41 / 0x43): P 107 / 108, A 111 / 112, S 109 / 110, M 113 / 114. Defaults 123 / 123, 4 / 4, 5 / 5, 5 / 4 (info table). Direction is flipped by setting 364 == 16 for functions 4, 5 (and 2122 with event 0x43) | 0x6F3B9042, 0x6F37AF53 | V |
| Arrows are also dial inputs in the same chain: events 0x02000005 / 6 go to 0x6F37AEB6, 0x02000008 / 7 to 0x6F37AEF7 (dial-1 / dial-2 style). So the arrows are not a clean modifier (see D3) | 0x6F37ABBA-0x6F37ABF1 | V |
| An active dial context: 0x6F3BE890 sends the event to 0x6F37AA6B on the **current** context when `0x6F37E058(ctx) != 0`, whatever 0x6F3B9042 returned. A hook at 0x6F3B9042 can therefore be bypassed in an active context; the hooks of 3.1 sit before this | 0x6F3BE8CD-0x6F3BE8F5 | V (code), I (effect) |

### 2.3 Held-button state

| Fact | Address | Label |
|---|---|---|
| Key scanner: descriptors `{table ptr, state ptr, packed}` from 0x6F2DC4F8, 12 B each. ADC group (9 keys: codes 0x0D Fn, 0x83, 0x85, 0x86, 0x0E, 0x08, 0x07, 0x05, 0x06; type 2, polarity 1 for all) has **state bytes 0x601E5CE0 / 0x601E5CE1**; gio group (0x101, 0x04 OK, 0x10A, 0x501, 0x50A; polarity 0) 0x601E5D48; power group 0x601E5D5C; poll group 0x601E5D54; mode dial 0x601E5CE2 | 0x6F2DC4F8-0x6F2DC548, 0x6F2DC40C | V |
| The scanner compares new bits with the state byte and, on a change, stores the new byte **before** it posts the per-bit events (0x6F1C1EDD-0x6F1C1EF5); press = `bit == polarity` (0x6F1C1FE5) | 0x6F1C1ECA | V |
| So Fn is held when bit 0 of byte 0x601E5CE0 is 1; arrows: key 5 = bit 7, 6 = bit 8 (byte 1 bit 0), 7 = bit 6, 8 = bit 5 (record index = byte * 8 + bit). That the byte is stable and is the debounced level is **I** | | V (layout), I (meaning), U (read on camera) |
| Alternative: track presses in the shared key-post chain at 0x6F1C201F (`0x0200cccc` press, `0x0201cccc` release): #32, #51, #31, #29 already share this hook | 0x6F1C201F | V |
| Fn press handler 0x6F3B78E1 acts at press for tap-type stock values; release handler 0x6F3B7A3C; #28 dispatches its own values at release (0x6F3B7A67). Hold-type codes 0x138, 0x13B, 0x10E, 0x139, 0x13A | #32 / #28 | V |
| Which button is half-press, INFO, MENU, playback, delete, +/-: codes **not identified** (#29 / #51 probe) | | U |

## 3. Design

### 3.1 Three hook sites, one stub family

At each of the three function entries of 2.2 the prologue is replaced by `jmp <stub>`; the stub replays the displaced instructions and returns to the stock continuation. The stub is entered inside the callee frame (caller's `call ...,[d2,d3,a2,a3],32` saved d2, d3, a2, a3), so d2, d3, a2, a3 are free scratch there and `ret [d2,d3,a2,a3],32` returns for the stock function.

```
cmb_X:                          ; entry: d0 = event, a0 = ctx arg
    mov d0,d2 ; mov a0,a2       ; keep
    add -12,sp                  ; ABI: call stores the return address at (0,sp)
    call cmb_c,[],0             ; int cmb_c(unsigned ev): 1 = consumed
    add 12,sp
    cmp 0,d0
    bne .eat
    mov a2,a0 ; mov d2,d0       ; pass: replay the stock prologue
    <displaced instructions, call target re-assembled>
    jmp <stock continuation>    ; 0x6F3BE89B / 0x6F3BE989 / 0x6F3C63C1
.eat:
    clr d0
    ret [d2,d3,a2,a3],32
```

C (budget 300 B, complexity under 8 per function):

```
int cmb_c(unsigned ev) {
    unsigned mod = held();                          /* bit0 Fn (D3), from 0x601E5CE0 */
    for (const struct row *r = COMBO; r->mod; r++)
        if ((r->mod & mod) && r->ev == (ev & 3)) {  /* ev & 3 = 0..3 */
            int n = peek(ev);                       /* 0x6F35446B: drains, signed count */
            if (n) act(r->act, n);                  /* act: one detent step per call, D5 */
            return 1;                               /* stock's own swallow exit */
        }
    return 0;                                       /* every other turn: stock, untouched */
}
```
The peek drains the accumulators, as stock's exit does; a queued second event of the same code later finds count 0 and does nothing (stock behaviour for an ignored event, V 2.2). `COMBO` is a build constant table (D8), ends with `mod == 0`. An empty table makes `cmb_c` return 0 at once: identical to stock apart from 2 reads.

### 3.2 Held-state source (decide D1)

| Option | How | Cost | Risk |
|---|---|---|---|
| **S, state byte (recommended first)** | `held()` reads 0x601E5CE0 bit 0 (Fn) | 0 hooks, 12 B | meaning of the byte is I; probe P3 proves it |
| K, key-post chain | one link in the shared stub at 0x6F1C201F sets / clears a bit in own RAM | needs the shared stub (#32 / #51 / #31 / #29), about 24 B | build order dependency |

### 3.3 The modifier's own action (decide D4)

Fn tap actions run at press (stock values) or at release (#28 values). A combo must not also fire them:
- v1 rule: combos are meant for Fn with FUNCTION = OFF (value 2000, code 0, nothing happens) **or** a #28 value, where `cmb_used` (1 byte of RAM) is set by `cmb_c` and tested by `fn_dispatch` (release) to skip the tap action once. #28's `DISP` gets one extra test (D4).
- #32 / #33 (long and double press on Fn) must also ignore a press that produced a combo: `cmb_used` is their cancel flag. If those are built, this is a link in their shared gesture module.

### 3.4 Actions (decide D5)

`act(id, n)`: `id` indexes a build table; each entry is a C function `void a(int n)`; `n` signed (sign convention U, probe P5).

| id | Action | Source | Label |
|---|---|---|---|
| 1 | Step the film look (174) by sign | #28 FNTAB value 174 handler, needs a "step" entry (today toggle / next) | I |
| 2 | Step the overlay ring (175) | #50 `ov_fn_release` | I |
| 3 | Step the aspect ratio | #66 | I |
| 4 | Post a stock key event N times (`0x02000005` / `6` = dial-1 up / down in the dial chain) | key post thunk `call 0x6F1C201F,[d2,a2],44` as #32 | V (route), U (what it does in the current state) |
| 5 | Run another stock dial function (aperture / shutter / program shift) | substitute at 0x6F3B9042 (alternative, 3.5) | I |

v1 first build: action 4 or 1 (one of them), chosen by D5. No action changes a stored setting in its own code.

### 3.5 Alternative hook (not recommended first)

0x6F3B9042 (3 callers, 0x6F3BE8B4, 0x6F3BE996, 0x6F3C6581; first 5 B `8a 04 1c a0 3a` = `mov 4,d2; exthu d0; cmp 58,d0`, a whole-instruction 5 B patch; `call ...,[d2],8` frame) is the function-id lookup. Returning 2000 makes stock ignore the event (drain, return 0, 2.2); returning another id (4 / 5 / 123) runs that stock dial function with stock UI. It is a smaller patch and it covers the three families at once, but the active-context path (2.2) can bypass it and it only offers stock functions. Shared with #35 (dial assignments): if #35 uses it, one stub.

## 4. Patch sites (new specs `builds/e-p1-v26-combo.json`, probe `builds/e-p1-v26-combop.json`; never edit an existing spec)

Start: probe = ops of `builds/e-p1-v26-s0.json` (overlay plane text, as #117's `ring_probe`); final = ops of `builds/e-p1-v26-ar5p.json` or the merged #28 build (when `fn_act` actions are used). Free space checked against `docs/specs/README.md` after `git pull` (2026-12-08).

| # | Address / block-0 offset | Stock -> new | Size | Build |
|---|---|---|---|---|
| 1 | 0x6F3BE890 / 0x22D470 | `430c4208dd82b9fbff0000` -> `dc <rel32 cmb_a> cb cb cb cb cb cb` (jmp + 6 nop). `expect` = the 11 stock bytes | 11 B | both |
| 2 | 0x6F3BE97E / 0x22D55E | `430c4208dd94b8fbff0000` -> `dc <rel32 cmb_b>` + 6 nop | 11 B | both |
| 3 | 0x6F3C63B8 / 0x234F98 | `430c4208cdce330004` -> `dc <rel32 cmb_c3>` + 4 nop | 9 B | both |
| 4 | stubs `cmb_a`, `cmb_b`, `cmb_c3` | 0xFF -> code (3.1); replayed `call` targets re-assembled by the builder (0x6F37A216 twice, 0x6F3C978A once) | about 3 x 44 B | both |
| 5 | C `cmb_c`, `held`, `peek`, `act`, thunks | 0xFF -> code in the same run | about 300 B | both |
| 6 | `COMBO` table, action table | data, 8 B per row (`u8 mod, u8 ev, u8 act, u8 flags, u32 arg`), 8 rows | 64 B | both |
| 7 | RAM state: `cmb_used` and (probe only) ring | 0xAF340BC0-0xAF340BFF (uncached alias of the same flash-copied run; explicit `.data` ops, no `.bss`) | 64 B | both |
| 8 | probe: log in the three stubs (set, event, byte 0x601E5CE0 / E1, accumulators of the entry) into a 16-record ring, drawn on the s0 plane by a call added before `_s0_tick` in `s0_lv` | code | about 500 B | probe |

**Free-space claim of this spec: 0x6F340800-0x6F340BFF (1,024 B; code and data 0x6F340800-0x6F340BBF = block-0 offsets 0x1AF3E0-0x1AF79F, RAM 0xAF340BC0-0xAF340BFF).** Checked 2026-12-08 against every file in `docs/specs/` and the README: nearest claims are #116 0x6F340000-0x6F3400FF and #33 0x6F340400-0x6F3407FF (RAM 0xAF3407C0-0xAF3407FF); #29 ends at 0x6F33FFFF. Stock is 0xFF from 0x6F33EF00 to 0x6F341FFF (V, bytes read; #33 and #116 state the same). No spec claims 0x6F340800-0x6F341FFF. The builder must re-assert it (no `builds/*.json` op overlaps, 0xFF in stock).
Hook sites 0x22D470, 0x22D55E, 0x234F98 are not written by any spec in `docs/specs/` or any `builds/*.json` (V for specs, to be re-asserted by the builder; the sites are inside 0x6F3BE890-0x6F3BE89A, 0x6F3BE97E-0x6F3BE988, 0x6F3C63B8-0x6F3C63C0).
Element ids, settings, Fn values: this spec adds none (D8).

## 5. Build, unit tests, mutation, CRAP

1. New folder `research_notes/E-P1 button dial combos/`: `build_combo.py` (imports stage 0 helpers and `tools/elf_ops.py`), `src/combo.c`, `src/entry.S`, `test/`.
2. Builder asserts: `expect` for rows 1-3; the replayed bytes of each stub equal the stock bytes (same `call` targets after re-assembly, `mov a0,(12,sp)`, `mov d0,(8,sp)`); the three `jmp` targets lie in the claimed run; every stock byte of the run is 0xFF; no op overlaps another spec's range or a `builds/*.json` op; `make.py apply` + `verify` pass; an empty `COMBO` leaves `cmb_c` returning 0.
3. pytest `test/test_build_combo.py`: op list = base + rows 1-7 exactly; jump targets; byte-exact stubs; table encoding (every row decodes to the table given); nothing outside the claim.
4. Simulator (`mn10300-elf-run`, stage 0 harness, fakes entered the stock way, clobbering every register their caller saved): `cmb_c` against a C model. Sweep: held byte (0, Fn bit, other bits), event 0x40-0x43 and non-dial codes, table rows (none, one, two with the same modifier and different events), peek result (0, positive, negative), action table index out of range. Check: pass returns 0 and calls nothing; a match calls `peek` exactly once and `act` once with the sign; d2, d3, a2, a3, sp, (0,sp) preserved; stub pass path lands on the three stock continuation addresses with d0 and a0 as at entry; `.eat` path returns 0.
5. Mutation: text mutator of stage 0 on `combo.c` and `entry.S` (constants, branch senses, masks, the `& 3`). Target: no survivor in `cmb_c`; each survivor a missing test or an equivalent mutant with the reason. `build_combo.py`: mutmut (`tools/pyproject.toml`).
6. CRAP, threshold 30: every C function complexity under 8; branch coverage from the simulator (or say it is not measured); Python from coverage.py + radon. Report per function.
7. Evidence in the README: sha256 of stock and builds, probe photos, expected versus actual.

## 6. Camera test checklist (flash from stock or v25; one build at a time)

### 6.1 Probe `e-p1-v26-combop` (answers the U facts; swallows nothing, runs no action)

| # | Do | Pass if |
|---|---|---|
| P1 | Flash, FIRMWARE | BODY 2.6, normal start-up; hold OK at power-on with the card: updater runs |
| P2 | P, A, S, M, ART, iAUTO live view: turn the dial slowly one detent each way, 5 times | log rows show set (A / B / C), event, and accumulators; write down which event and which sign for each direction (answers U: direction, 0x42 / 0x43) |
| P3 | Hold Fn, release; hold each other button once (INFO, MENU, playback, delete, +/-, half-press) | byte 0x601E5CE0 / E1 / 0x601E5D48 shown: bit 0 of E0 is 1 only while Fn is held and returns to 0; other buttons: record which bit moves |
| P4 | Hold Fn, turn the dial each way | held bit set in the log row; same events as P2 |
| P5 | Half-press, AF lock; turn the dial; start-up default and after a mode change | which of the three sets (A, B, C) fires in each state (answers U 2.2) |
| P6 | Fast spin (20 detents), one direction, then reversal | accumulators and the count are consistent (one batch or several), no lost sign |
| P7 | Menu, playback, magnify, Live Control (OK): turn the dial | the log gets no new rows (hooks not reached) |

### 6.2 Final `e-p1-v26-combo` (after the probe passes)

Setup: Fn FUNCTION = OFF; one row: Fn + event E -> action from D5.

| # | Do | Pass if |
|---|---|---|
| C1 | Empty table build (or Fn not held): turn the dial in P, A, S, M, both directions, 20 turns | aperture / shutter / program shift exactly as v25; step counts equal |
| C2 | Hold Fn, turn E each way, 1 / 3 / 10 detents | the action steps the signed count; the stock function does not move (no aperture, shutter, EV change) |
| C3 | Hold Fn, turn the other three events / the other dial | stock function runs as without Fn |
| C4 | Hold Fn, turn, release mid-turn, keep turning | after the release the stock function resumes; no stuck state |
| C5 | Fn tap (no turn) | as v25 for the FUNCTION value in use; after a combo, no stray tap action |
| C6 | Hold Fn, change mode dial, turn | no hang; combo or stock per mode |
| C7 | Half-press shutter, shoot, burst, while Fn is held | exactly as v25; no delay on the shutter (phone video) |
| C8 | Menu, playback, magnify, Live Control with Fn held and dial turned | stock |
| C9 | Dial context active (turn once, then Fn + turn within the context timeout) | combo still wins (hook sits before 0x6F37AA6B) |
| C10 | 10 JPEG + RAW shots; `cd tools && uv run --no-project --with pillow --with rawpy python -I photo_check.py "<card>/DCIM"` | 0 errors |
| C11 | Power off and on with Fn held; power-save wake | no hang |
| C12 | `docs/camera-checklist.md` rows 1-13; hold OK at power-on | all pass; updater runs |

## 7. Regression list

Dial in P / A / S / M (both functions), program shift, exposure compensation, DIAL DIRECTION (364) reversed and normal, DIAL FUNCTION menu changes, Fn press and release for every stock value, arrows, movie button, ART, Live Control, menus, playback, power cycle, OK-held updater, #28 / #32 / #33 / #51 hooks when merged.

## 8. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| State byte 0x601E5CE0 is not the held level (shared with raw ADC, or updated late) | false or missed combo | I; probe P3; fall back to option K |
| Hooks sit on a function used outside live view | combo in a wrong state | U (P5, P7); stub gated by the three families only |
| Stub clobbers d3, a3 or (0,sp) | hang at the first dial turn | I; simulator test, stage 0 frame rule |
| Drained events lost (count read twice) | a stock turn misses a detent when the modifier is not held | none: no drain unless a row matches (V in 3.1) |
| Fn tap action fires with the combo | double action | D4 |
| #35 hooks 0x6F3B9042 too | stacked hooks | D10 (disjoint sites: this spec hooks the function entries, not 0x6F3B9042) |

Rollback: power off, flash the previous file; hold OK at power-on with the card: the updater runs before segment B. The three hooks are in segment A code restored from flash at every reset (stage 0 README s2, same argument as #29 / #32); the rest is unreferenced 0xFF runs.

## 9. Decide before build

| ID | Decision | Options |
|---|---|---|
| D1 | Held-state source | state byte 0x601E5CE0 (recommended first) or key-post chain (shared stub) |
| D2 | Hook scope | LV main set only (site 1), or all three (sites 1-3; probe P5 decides) |
| D3 | Modifiers in v1 | Fn only (bit 0). Arrows excluded (also dial inputs, hold-off flag 0x60189828, #32 D7). Half-press / INFO / +/- after the key probe names their codes |
| D4 | Fn's own action | require FUNCTION = OFF, or add the `cmb_used` test to #28's `fn_dispatch` and to #32 / #33's gesture module |
| D5 | First action | key event post (id 4), film look step (id 1, needs a step entry in #28), or both; the table is a build constant |
| D6 | Direction | raw sign of `peek`, or flip with setting 364 == 16 like stock |
| D7 | Steps per batch | all N, or capped (for example +-3) |
| D8 | Configuration | build-constant table (recommended; no new setting, FR2), card file (#67 loader pattern, own spec), or a menu row (new stored setting: avoided) |
| D9 | Events 0x42 / 0x43 | rows only for events the probe saw |
| D10 | Substitution hook 0x6F3B9042 | not used here; shared with #35 if that spec needs it |
| D11 | Shutter half-press as modifier | out of v1 (issue: native priority for capture) |

## 10. Dependencies and effort

- Needs stage 0 (C toolchain, `tools/elf_ops.py`); the probe needs s0's plane text; the final build needs none.
- Actions of our own need #28 (`fn_act`, a step entry) and #50 / #66; a stock key-event action needs nothing.
- Shares the Fn modifier with #32 / #33 (`cmb_used` cancel) and #28 (`fn_dispatch`); #35 may share 0x6F3B9042 (not used here).
- Effort: probe S, final M (stock-event action), M to L with the #28 actions.
