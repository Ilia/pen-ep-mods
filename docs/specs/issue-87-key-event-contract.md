# Spec: issue #87 (PL-05), the one key / dial event contract of the firmware: `e-p1-v26-kev`, probe `e-p1-v26-kevp`

Issue: https://github.com/Ilia/pen-ep-mods/issues/87 (PL-05 "Shared button event API", P1 in the roadmap, owner moved it to P2 on 2026-12-07). Date 2026-12-08. Static research, nothing built, nothing flashed.
Related (all read after `git pull`): #28 (Fn builder, DISP), #29 (extra buttons), #30 (quick panel), #31 (single press), #32 (long press), #33 (double press), #34 (button + dial combos), #35 (dial assignments), #51 (clean view, key stub B), #71 (Fn lens), #79 (ISO dial in M), #81 / #82 (interval, bracketing: shutter poll), #84 (C build layer, `sdk/`), #117 (lens ring posts dial events).
Labels: **V** read from the bytes (address given) or a verified note, **I** inferred, **U** needs a camera measurement or an owner choice.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Stock = `firmware/OLY_E_068_1402_0000_0000.BIN`, unpacked block 0 (`build/OLY_E_068_1402_0000_0000/b0.bin`).

**Framing (owner, 2026-12-07).** Features are built into the firmware. There is no runtime plugin, no loader, no run-time register / unregister. So #87 is **not** an API for plugins. It is the **one in-firmware contract** for key and dial events that #28-#35, #51, #71, #79, #81 and #82 already half-define: one table of event codes, one order of dispatch, one owner per hook site, one build-time way to register an action. The issue's prerequisite PL-03 (plugin loader, #83) is dropped by the owner's rule; CT-10 (#37, originals preserved) is folded in as in the other specs.

## 0. Verdict

**Feasible; effort M (probe S).** Every hook address this contract needs was already verified by another spec; I re-read the stock bytes of all of them (section 2.1). The contract adds **one new patch site of its own** (the key-post tap, 5 B, and it is observer-only), about 170 B of code and tables, and a generator step in the #84 `sdk/` layout. The hard part is not code but agreement: it fixes who writes which site and settles the one open clash (section 3.1).

**Clash resolved: gestures sense Fn at the DOWN / UP sites (0x6F3B7938 / 0x6F3B7A67), not at the key-post tap.** The tap stays, as a passive observer shared by #51, #29-4, #81 and the probe. Reasons in section 3.1.

## 1. Goal and acceptance (from the issue, read in the in-firmware sense)

Issue wording: expose button event subscription / action registration with context, priority and cancellation; preserve original controls; avoid blocking handlers. Plan text: "wrap verified native event dispatcher; document down / up / repeat and ownership; no plugin action for reserved events unless validated".

| ID | Issue test (PL-05-AT1..4) | Pass if (this spec) |
|---|---|---|
| C1 (AT1) | example action registers / unregisters, invalid id rejected, disabled plugin restores stock, menu / shutter events continue, no event consumed twice | **Build time**: a feature with a `[[bind]]` block gets its row; a build without it has no row and the stored value does nothing (stock code 0, V #28 F2). The builder rejects an invalid binding (section 5). On the camera: the example consumers (#51 observer, #71 row, or the probe's own rows) fire once per event; menu, playback, shutter and power events reach stock unchanged; a swallowed event is never also acted on by stock |
| C2 (AT2) | invalid / unavailable inputs, incompatible contexts | no hang, no partial state; an empty table build behaves as the base build; reserved keys cannot be bound |
| C3 (AT3) | regression | `docs/camera-checklist.md` rows 1-13; P/A/S/M, ART, menu, playback, capture, power cycle; OK-held updater; `tools/photo_check.py` 0 errors |
| C4 (AT4) | evidence | sha256 of stock and builds, probe readings, results in `research_notes/E-P1 key events/README.md` |

Non-goals: runtime plugins, a loader, run-time unregister, a new stored setting (FR2), binding OK / shutter / power / MENU / playback / delete / mode dial, movie changes, LUT authoring actions, changing any pinned spec.

## 2. Facts

### 2.1 Stock bytes of every hook site (read from b0.bin on 2026-12-08)

| Site | Address / block-0 offset | Stock bytes | Meaning | Spec that writes it | Label |
|---|---|---|---|---|---|
| Key post entry | 0x6F1C201F / 0x30BFF | `82aa00c905` | `mov d0,d2; cmp 0,d2; bne 0x6F1C2027`; fall-through 0x6F1C2024 = `ret [d2,a2],44`. 4 callers, each `call 0x6F1C201F,[d2,a2],44` | none yet (#51, #32, #29-4, #31 all asked) | V |
| Fn press, DOWN | 0x6F3B7938 / 0x226518 | `82aa00c905` | in handler 0x6F3B78E1; d0 = function code from 0x6F361C5E(13); `bne 0x6F3B7940` | none (checked: no `builds/*.json` writes it) | V |
| Fn release, UP | 0x6F3B7A67 / 0x226647 | `82aa00c832` | in handler 0x6F3B7A3C; d0 = function code; code 0 ends at 0x6F3B7A9C | #28 DISP (v25 wrote it as `jmp R`, ar5p op 172) | V |
| Dial entry A | 0x6F3BE890 / 0x22D470 | `430c4208dd82b9fbff0000` (11 B) | live-view main dial handler | #34 | V |
| Dial entry B | 0x6F3BE97E / 0x22D55E | `430c4208dd94b8fbff0000` (11 B) | second family (states U) | #34 | V |
| Dial entry C | 0x6F3C63B8 / 0x234F98 | `430c4208cdce330004` (9 B) | third family (states U) | #34 | V |
| Function-id tail | 0x6F3B908D / 0x227C6D | `881cdf8008` | common exit of lookup 0x6F3B9042 (`mov d2,d0; exthu d0; ret [d2],8`) | #79 (and #35 D3, #34 D10 name it) | V |
| Arrow release returns | 0x6F3B7BE9 / 0x2267C9, 0x6F3B7C1B / 0x2267FB, 0x6F3B7C4D / 0x22682D, 0x6F3B7C7F / 0x22685F | `fccd05000102`, `fccd06000102`, `fccd06000102`, `fccd05000102` | arrow 5 / 6 / 7 / 8 release, after the code lookup | #29 step 2 | V |
| Shutter poll | 0x6F354310 / 0x1C2EF0 | `82fccf00000002` (7 B) | physical-state poll `(d0 = event) -> d0` | #81 (and #82 through the release API) | V |

Scan of `builds/*.json` (62 specs, block 0, all ops, 2026-12-08): the only one of these sites any build writes is the UP site (24 builds, v25 and its descendants; #28 re-issues it). The key-post entry, DOWN, the three dial entries, the lookup tail, the four arrow returns and the poll are untouched in every build. The ranges 0x6F336C00-0x6F336FFF and 0x6F337600-0x6F337FFF are untouched and read 0xFF in stock. **V**

### 2.2 Event words and where they pass (reused, not re-derived)

| Fact | Address | Source | Label |
|---|---|---|---|
| Key events: press `0x0200kkkk`, release `0x0201kkkk`, level change of a switch / dial group `0x0202kkkk` (**not a repeat**: a held key gives one press and one release). Built by 0x6F1C1FC8, posted through 0x6F1C201F | 0x6F1C1FC8-0x6F1C2017 | #32 2.1, #31 | V |
| Dial detents `0x02030040 .. 0x02030043`; **not** posted through 0x6F1C201F: a separate poster 0x6F1C1170 (3 callers) from the jog table 0x601E597C. The event has no direction and no count; the count is read by `0x6F35446B(event)` (signed, clears the accumulators). #117's lens ring posts the same events | 0x6F2DC254, 0x6F1C10DE, 0x6F35446B | #34 2.1, #117 2.2 | V |
| Key codes: Fn 0x0D, OK 4, arrows 5 (up) 6 (down) 7 (left) 8 (right), soft key 0x112; shutter events 0x02000100 (half) / 0x02000101 (full) with releases 0x02010101 / 0x02010100 | tables 0x6F2DC40C / 0x6F2DC358 / 0x6F3E9470; trig tables | #29 2.1, #81 | V; INFO, MENU, playback, delete, +/- codes **not identified (U)** |
| Held-key level byte 0x601E5CE0 (Fn = bit 0; arrows: key 5 bit 7, key 6 byte 1 bit 0, key 7 bit 6, key 8 bit 5). The scanner stores the byte **before** it posts the per-bit events. 3 literal references in block 0: 0x6F1C2443, 0x6F1C2859, 0x6F2DC538 | 0x6F1C1EDD-0x6F1C1EF5 | #34 2.3 (re-checked by a literal scan) | V (layout), I (debounced level), U (camera) |
| Press filter inside the key-post function **after** the entry: flag 0x60189828 = 1 drops a `0x0200` press of keys 5-8 (200 ms hold-off). A tap at the entry sees events before the filter | 0x6F1C2034-0x6F1C2062 | #32 2.1 | V |
| Fn press / release handlers sit in the state tables that hold an Fn record (0x6F4B3480, 0x6F4B3B7C, 0x6F4B3ED8); menu / playback / Live Control have their own Fn records (0x6F4B146C, 0x6F4B3774, 0x6F4B49C4), so the DOWN / UP sites are not reached there | tables | #33 2.1, #31 3.1 | V (tables), I (behaviour) |
| Handler result 0 = event consumed. DOWN swallow = `clr d2; jmp 0x6F3B79CA`; UP swallow = `clr d2; jmp 0x6F3B7A9C` (what stock does for code 0) | 0x6F3B79CA, 0x6F3B7A9C | #33 2.2 | V |
| Code substitution: d0 at 0x6F3B7940 (DOWN) or d2 at 0x6F3B7A6C (UP) selects the function; an action then runs as if Fn were assigned to it, in the UI task, with every stock gate | 0x6F3B7940, 0x6F3B7A6C | #33 2.2 | V (flow), I (effect) |
| Timer 0x6F29E528 (type 1 = 10 ms list, 16 shared slots), cancel 0x6F29E549, deferral 0x6F29D48C; stock posts a key event from a deferred task (0x6F1C1B6B-0x6F1C1BB0) | | #32 2.2 | V (code), U (period, jitter, headroom) |
| Dial function per (mode, event): lookup 0x6F3B9042 with lists at 0x6F4B15C4 (events 0x40 / 0x42) and 0x6F4B15E4 (0x41 / 0x43); id 2000 = ignore | | #34, #35, #79 | V |
| Stock stub frame rule (`add -12,sp` before a C call), callee-saved d2 / d3 / a2 / a3, d0 / d1 are the only C argument registers; stock-function thunks come from `sdk/fw_api.toml` rows with the stock register list and frame | | #84 2.2 | V |

### 2.3 What is **not** known (all **U**, all answered by the probe `kevp` of section 6)

1. The task / context in which 0x6F1C201F runs for each of its 4 callers (so an observer must only write its own RAM; no call, no block).
2. Whether the Fn DOWN / UP handler is reached in every shooting state (half-press, AF lock, ART, iAUTO) and in none of menu / playback / Live Control.
3. Codes of INFO, MENU, playback, delete, record, +/-, half / full shutter in the key table.
4. Whether 0x601E5CE0 bit 0 is the debounced held level and returns to 0.
5. Timer period, jitter and slot headroom; whether a replayed Fn press / release posted through 0x6F1C201F reaches both handlers.
6. Dial: which of 0x42 / 0x43 hardware ever posts; sign convention of `0x6F35446B`.

## 3. Design

### 3.1 The clash: which sensor senses Fn gestures

Situation (README "Cross-spec clashes" and #33 D1): #32 as written senses long press at the **key-post tap** 0x6F1C201F; #31 reserved the **DOWN site** 0x6F3B7938 for #32 / #33; #33 proposes both use DOWN / UP with one `gest` module.

**Decision: DOWN 0x6F3B7938 and UP 0x6F3B7A67 are the one gesture sensor. #32 is rewritten to use them (one module `gest`, merged with #33). The key-post tap does not carry gesture logic.**

| # | Reason | Evidence |
|---|---|---|
| 1 | v1 eligible key is Fn only (#32 D7, #33 D12, #29 D9). The tap's reach over all keys buys nothing for gestures | #32 `LP_KEY = 0x0D` |
| 2 | DOWN / UP run in the UI task, inside the stock handler, only in states that have an Fn record: no live-view / context guard to write, menus and playback are excluded by the state tables | V tables (2.2), I behaviour |
| 3 | Hold-back is the stock value for "no function" (`clr d2; jmp ...`). At the tap a held-back press must be re-posted into the same hook (re-entrancy, a `rp` flag in the tap path) and the swallow happens upstream of the queue | #33 2.2, #32 3.2 |
| 4 | Native actions (ISO, WB, flash, drive ...) run by substituting the code at d0 / d2: stock path, stock gates, no event re-post | #33 2.2, #31 3.3 |
| 5 | The tap sits on the key path that the OK-held updater uses; #29, #32 and #51 each list "updater fails" as a NO-GO risk. A tap that never swallows and only writes RAM keeps that risk to the minimum; a gesture machine there would not | #32 s7, #51 s6 |
| 6 | The tap sees arrow presses before the 200 ms hold-off filter (V), so a machine there would count presses stock drops. DOWN / UP see what stock acts on | 0x6F1C2034-0x6F1C2062 |
| 7 | UP is already #28's single writer (DISP). DOWN is its mirror and no build writes it | 2.1 |

What the tap still does: **observer chain only** (section 3.3). It never swallows. That removes the clash: #51 stub B, #29 step 4, #81 "any key stops" and the probe log are links in one chain, written once.

Cost of this choice: gestures exist for Fn only. Arrows get single presses through #29's release returns (no gesture); other keys get observers only. Wanting gestures on more keys later is a new decision with its own handler site, not a reason to put the machine at the tap.

### 3.2 Event codes (the contract's one table)

Stock words are V (2.2). The contract ids are C-level and exist only in our code.

| Id | Name | Stock word / cause | Hook site (owner) | Context | Payload | Consumable (swallow)? | Users |
|---|---|---|---|---|---|---|---|
| 1 | `KEV_KEY_DOWN` | `0x0200kkkk`, any key | tap 0x6F1C201F (#87) | unknown (U 2.3-1): own RAM only | event word | **no** | #51 CLEAN key, #29-4, #81 stop-any, probe |
| 2 | `KEV_KEY_UP` | `0x0201kkkk` | tap | same | event word | no | probe, `held` mask |
| 3 | `KEV_KEY_LVL` | `0x0202kkkk` | tap | same | event word | no | probe only |
| 4 | `KEV_FN_DOWN` | Fn press reaches its handler | DOWN 0x6F3B7938 (#32 merged `gest`) | UI task, state has an Fn record | d0 = code | **yes**: pass / swallow / substitute code | `gest`, native single presses (#31) |
| 5 | `KEV_FN_UP` | Fn release reaches its handler | UP 0x6F3B7A67 (#28 DISP prologue `gest_up`, then `fn_dispatch`) | UI task, gated by `fn_gate` | d0 = code, ctx | yes: stock tail, chain to R (174) | #28 rows: #30 177, #50 175, #51 176, #66 396, #71 388, #26 2171 |
| 6 | `KEV_TAP` | single press, after the window if a double exists | `gest` (replay, section 3.4) | UI task | value | n/a | #31, #33 |
| 7 | `KEV_LONG` | held >= `L_MS` (500, U) | `gest` | UI task (deferred) | value | n/a | #32 |
| 8 | `KEV_DBL` | second press within `W_MS` (300, U) | `gest` | UI task | value | n/a | #33 |
| 9 | `KEV_TURN` | dial batch `0x02030040..43` | dial entries A / B / C (#34) | UI task | event, count via `0x6F35446B` | yes, **only** for a `KEV_COMBO` match | #34, #35 |
| 10 | `KEV_COMBO` | `KEV_TURN` while a modifier is held | same stub (`cmb_c`) | UI task | row index, signed n | yes (drain + `clr d0; ret [d2,d3,a2,a3],32`, stock's own exit) | #34 actions |
| 11 | `KEV_ARROW_UP` | arrow 5-8 release with code 0 and a shared Fn value | arrow returns (#29 step 2) | UI task | key, ctx | yes (stock tail) | #29 |
| 12 | `KEV_FNID` | function id from 0x6F3B9042 | tail 0x6F3B908D (#79 stub is the chain owner) | UI task | mode / event / id | substitute id | #79, #35 D3, #34 D10 |
| - | virtual shutter state (an **output**, not an event) | poll 0x6F354310 | #81 (only #81, #82 uses its API) | any | answer for 0x02000100 / 0x02000101 while VHOLD | n/a | #81, #82 |

Rules that keep "no event consumed twice" true:
1. A stock event takes exactly one of: PASS (stock continues, observers saw it), SWALLOW (our code answers "consumed"), SUBSTITUTE (our code changes the code or id and stock continues).
2. Swallow and substitute exist **only** at `KEV_FN_DOWN`, `KEV_FN_UP`, `KEV_COMBO`, `KEV_ARROW_UP`, `KEV_FNID`. The tap never does either.
3. Reserved events are never bound: shutter (0x100 / 0x101 / U 0x10A), power, OK (4, updater key), MENU, playback, delete, mode dial, command dial. The builder enforces a whitelist of bindable keys: Fn 0x0D (all gestures), arrows 5-8 (single press), observers on any key (read-only).
4. A press that produced a combo is not also a tap, long or double: the shared flag `cmb_used` (set by `cmb_c`, tested in `gest_up` and `gest_dn`) cancels the gesture.
5. Replayed events (gesture replay through 0x6F1C201F) carry the `replay` flag (kev RAM, set around the post); observers skip them.
6. A hold-type function (codes 0x138, 0x13B, 0x10E, 0x139, 0x13A; V in #32 2.1) bypasses the gesture machine.

### 3.3 One dispatch order

Per physical action, in the order stock reaches each point. Within a chain the order is fixed by this table; a new feature joins at a named place, never writes its own `jmp`.

**Key press / release (any key)**

| Step | What | Where | Notes |
|---|---|---|---|
| K1 | scanner stores the new held byte, then posts per-bit events | 0x6F1C1ECA-0x6F1C1EF5 (V) | `kev_held()` may read it |
| K2 | **tap chain**, observers in this order: (a) `kev_sync` (clears `replay` after a replay, counts `seq`), (b) probe log (probe builds only), (c) #51 `ov_key_c` (CLEAN key), (d) #29 step 4 extra keys, (e) #81 stop-any (D4 of #81) | stub at 0x6F1C201F, then replay of the 5 stock bytes | passive; each link tests key, event half and its own context guard (live view: 0x6025D328 == 60 and 0x601F79AD == 1, as #51); own RAM only; never swallows |
| K3 | stock queue, UI task, state table | stock | |

**Fn (after K3)**

| Step | What | Where |
|---|---|---|
| F1 | stock prelude 0x6F3C978A (not touched) | |
| F2 | **DOWN**: `gest_dn(code)`: replay bit, then `cmb_used` reset, then disabled / hold-type bypass, then WAIT (double), then arm L, then hold-back decision. Returns pass / substituted code / swallow | 0x6F3B7938 |
| F3 | stock press path for code != 0 (natives run here, at press); code 0 returns | |
| F4 | **UP**: `gest_up(code)` first (replay, `cmb_used` skip, state table), then DISP: code != 0 goes to the stock path; code 0 goes to `fn_dispatch` | 0x6F3B7A67 = #28 DISP |
| F5 | `fn_dispatch` -> `fn_act(value, ctx)`: FNTAB row if `fn_gate` passes; else chain to R (PICTURE MODE 174) | #28 |

**Dial turn (does not pass K2)**

| Step | What | Where |
|---|---|---|
| D1 | jog accumulators, consumer 0x6F1C10DE posts `0x0203004x` | stock |
| D2 | UI task state table calls entry A / B / C: `cmb_c(ev)`: `kev_held()`, COMBO rows; a match peeks, acts, sets `cmb_used`, swallows; no match passes | 0x6F3BE890 / 0x6F3BE97E / 0x6F3C63B8 (#34) |
| D3 | stock lookup 0x6F3B9042; at its tail 0x6F3B908D the fnid chain: (a) #79 `iso_swap` (acts only for id 4), (b) #35 D3 no-contact swap, (c) #34 D10 | #79's stub, one `jmp` |

Precedence between gestures: **combo > long > double > single** (#33); native priority for capture, power, menu, playback is kept by rule 3.

**Shutter**: not a dispatch. #81's poll hook overrides two shutter events only while its virtual-hold flag is set; every other event gets the stock answer.

### 3.4 Gesture module (the one `gest`, owned by #32, configuration from #33)

The state machine of `issue-33-double-press.md` 3.1 and its replay-with-substitution of 3.2 are taken as written. Changes needed for the merge, all listed so nobody finds them at build time:
- #32's tap-based `lp_key` (patch row 1, stub row 4) is **dropped**; `LP_KEY` becomes the Fn gesture at DOWN / UP. #32's mode D is `held` of #33. #32's timer / cancel / defer thunks and C stay.
- One module, one claim: 0x6F33E400-0x6F33E7BF (#32's range, 960 B; merged size expected about 600 B). #33's claim 0x6F340400-0x6F3407FF is released (#33 D2 already allows it). RAM: the 8 B of #33 join #32's at 0xAF33E7C0.
- Timer budget: L, W and the clean-up timer are at most 3 of the 16 shared slots (U headroom, probe P8).
- At fire time the module re-checks the live-view guard (0x6025D328 == 60, 0x601F79AD == 1) before it replays: a long press that expires after the camera left live view must not post a replayed Fn press into a menu (the menu's Fn handler would act on it). I.

### 3.5 How a feature registers (build time, no runtime registry)

One descriptor block per action, in the feature's `feature.toml` (#84 layout; #28's JSON descriptor is the same data with `site = "fn_up"` implied). `sdk/gen_kev.py` (new, about 150 lines, same shape as `gen_fw.py`) reads all blocks of a build spec and emits the tables and constants; `sdk/layout.toml` supplies the regions.

```toml
[[bind]]
site    = "fn_up"        # key_obs | fn_up | gesture | combo | arrow_up
value   = 175            # fn_up / gesture / arrow_up: Fn value id, absent from 0x6F3E94B0 (native values need no handler)
handler = "ov_fn_release"   # C symbol in the feature's own link map, inside its claimed range
item    = 0              # fn_up: item for the greyed test (#28 3.2), 0 = none
key     = "0x0D"         # key_obs: key code; arrow_up: 5..8; combo: modifier ("FN")
gest    = "long"         # gesture only: tap | long | dbl (the value to run)
ev      = "0x40"         # combo only: dial event 0x40..0x43
prio    = 50             # key_obs only: position in the chain (section 3.3 K2)
```

| Site | Handler signature | Emitted | Called by |
|---|---|---|---|
| `key_obs` | `void h(unsigned ev)` | `OBS[]`, 8 B per row `{u8 key, u8 half (0 down, 1 up, 2 any), u8 prio, u8 0, void (*h)(unsigned)}`, ends with key 0 | `kev_obs` from the tap stub |
| `fn_up` | `void h(void *ctx)` (#28 as written) | `FNTAB[]` rows `{u16 value, u16 item, handler}`, value list, lists A / B / C / R and donors (#28 3.4-3.5) | `fn_act` |
| `gesture` | none: the value is run through `fn_act` (row) or substitution (native) | build constants `LONG_VALUE`, `DBL_VALUE`, `L_MS`, `W_MS` | `gest` |
| `combo` | `void act(int n)` (#34 3.4, n signed) | `COMBO[]`, 8 B per row (#34 row 6) | `cmb_c` |
| `arrow_up` | `void h(void *ctx)` through `fn_dispatch_key(ctx, setting)` (#29 D4) | uses `FNTAB` | arrow thunks |

Contract for every handler (extends #28 3.3): not blocking; no modal screen; no write to stock planes; may call the stock setters 0x6F39524F / 0x6F34CA65 and flip its own RAM; a `key_obs` handler additionally must not call anything (context U) and must test its own context guard.

Builder asserts (`gen_kev.py`): (a) at most one bind per `(site, key, gest, value, ev)`; (b) a `fn_up` / `gesture` value is absent from 0x6F3E94B0, from the stock list and from every other bind, and is not 178, 174 (gesture), 2000; (c) a native value in `gesture` has a press record in table 0x6F4B1988 (#31 3.3); (d) `key` is in the whitelist of rule 3 and not a reserved key; (e) the handler address lies inside the claimed range of its feature and its symbol exists in the link map; (f) a `combo` modifier is Fn (v1); (g) `OBS` prio is unique; (h) an empty bind set generates tables that make every stub return the stock result.

### 3.6 Priority, context, cancellation (the issue's three words)

| Word | Meaning here |
|---|---|
| priority | observers: `prio` order in the chain; gestures: fixed combo > long > double > single; everything else: one owner per value, enforced by assert (a) / (b), so there is nothing to rank |
| context | `fn_up`: `fn_gate` (#28 3.2: depth 0, ctx singleton 0x60244248, top table 0x6F4B18A0, settings 65 / 168, greyed item, default table); `gesture`: the same gate at replay plus the live-view guard; `key_obs`: its own guard; `combo`: live-view dial families only |
| cancellation | `gest` rules of #32 3.3 (release before threshold, second press, expired timer with `st != 1`, lost release restarts on the next press); `cmb_used` cancels a gesture; a release always reaches the stub |

## 4. Patch sites (new specs `builds/e-p1-v26-kev.json`, probe `builds/e-p1-v26-kevp.json`; never edit an existing spec)

The contract itself writes **one** site and one run. The other sites are listed with their owner so the merged build has one writer per row.

| # | Address / block-0 offset | Stock -> new | Size | Owner | Build |
|---|---|---|---|---|---|
| 1 | 0x6F1C201F / 0x30BFF | `82aa00c905` -> `dc <rel32 kp_chain>` (`expect` = the 5 stock bytes) | 5 B | **#87** | probe, final |
| 2 | 0x6F336C00-0x6F336DFF (512 B, block-0 offsets 0x1A57E0-0x1A59DF): `kp_chain` stub (about 30 B: `add -12,sp; mov d0,d2; call kev_obs; add 12,sp; mov d2,d0; cmp 0,d2; beq .r0; jmp 0x6F1C2027; .r0: jmp 0x6F1C2024`, as #51 3.5), `kev_obs` + `kev_sync` + `kev_held` C (about 90 B), `OBS[]` (8 rows + end = 72 B), reserved-key mask (16 B), spare to 0x6F336DFF | 0xFF -> code | about 210 B used | **#87** | probe, final |
| 3 | RAM 0xAF33E7F0-0xAF33E7FF (16 B inside #32's reserved 64 B; `last_ev` u32, `seq` u16, `held` u16, `cmb_used` u8, `replay` u8, 4 B spare), explicit `.data` init, no `.bss` | 0xFF -> init | 16 B | **#87** | probe, final |
| 4 | 0x6F3B7938 / 0x226518 | `82aa00c905` -> `dc <rel32 gdn>` | 5 B | #32 merged `gest` (in the final build: pass-through `gest_dn`, `LONG_VALUE = DBL_VALUE = 0`) | probe, final |
| 5 | 0x6F3B7A67 / 0x226647 | `82aa00c832` -> `dc <rel32 DISP>` (DISP gets the `gest_up` prologue) | 5 B | #28 | final |
| 6 | 0x6F3BE890 / 0x22D470, 0x6F3BE97E / 0x22D55E, 0x6F3C63B8 / 0x234F98 | 11 / 11 / 9 B -> `jmp` + nop | 31 B | #34 | not in `kev`; later builds |
| 7 | 0x6F3B908D / 0x227C6D | `881cdf8008` -> `dc <rel32 iso_swap>` | 5 B | #79 | later builds |
| 8 | 0x6F3B7BE9, 0x6F3B7C1B, 0x6F3B7C4D, 0x6F3B7C7F | 6 B each -> `jmp` + nop | 24 B | #29 | later builds |
| 9 | 0x6F354310 / 0x1C2EF0 | `82fccf00000002` -> `jmp` + 2 nop | 7 B | #81 | later builds |
| 10 | thunks (rows in `sdk/fw_api.toml`): `fw_key_post` 0x6F1C201F `[d2,a2],44`, `fw_timer` 0x6F29E528 `[d2],8`, `fw_timer_cancel` 0x6F29E549 `[],4`, `fw_defer` 0x6F29D48C `[d2,a2,a3],16` (all four already rows in #84 2.4), **new row `fw_dial_peek(event)` 0x6F35446B `[],8`** (V from #34; entry bytes `04f89704f897`; the generator's caller scan must confirm one `(regs,frame)`) | thunks | about 40 B | #84 | final |

Free-space claim of this spec: **0x6F336C00-0x6F336DFF (512 B)** and **RAM 0xAF33E7F0-0xAF33E7FF (16 B)**. Check (2026-12-08): after `git pull`, every file in `docs/specs/` read; grep of all specs for 0x6F336C-0x6F336F and 0x6F3376-0x6F337F finds only #84 ("stays free"), #74 ("0x6F336C00-0x6F336FFF and 0x6F337200-0x6F337FFF stay free") and #82 (0x6F337200-0x6F3375BF); nearest claims #46 0x6F336800-0x6F336BFF (ends one byte below) and #74 0x6F337000-0x6F3371FF; #84's `core_cold` 0x6F336200-0x6F3367FF ends below. 0x6F336C00-0x6F337000 reads all 0xFF in stock; no `builds/*.json` op touches it. The RAM bytes are the tail of #32's 64 B block (8 B used by #32, 8 B by #33 after the merge: 0xAF33E7C0-0xAF33E7CF; 0xAF33E7D0-0xAF33E7EF stay spare). 0x6F336E00-0x6F336FFF stays free. Element ids, settings, Fn values, texts: this spec adds **none**.

## 5. Builder, unit tests, mutation, CRAP

1. New folder `research_notes/E-P1 key events/`: `build_kev.py` (imports `sdk/` helpers and `tools/make.py`), `sdk/gen_kev.py`, `src/kev.c`, `src/kp_entry.S`, `test/`. The coordinator writes the specs to `builds/`.
2. Builder asserts: `expect` = the 5 stock bytes at 0x30BFF (and at 0x226518 for the pass-through DOWN stub); rel32 resolves into the claimed run; the stub's replay equals stock (`mov d0,d2; cmp 0,d2; bne 0x6F1C2027`, fall-through 0x6F1C2024); the claimed range is 0xFF in stock and in every base op; no op overlaps another spec's range in `docs/specs/README.md`; the section 3.5 asserts (a)-(h); `make.py apply` + `verify` pass; an empty `[[bind]]` set gives a build equal to the base except the stubs and tables.
3. pytest (`test_kev_gen.py`, `test_build_kev.py`): golden `OBS` / `COMBO` / constants for a 3-bind fixture; each assert rejects its bad input (duplicate bind, native value in FNTAB, reserved key 4 / 0x100 / power, handler outside the range, missing symbol, prio clash, combo modifier not Fn); op list = base + rows 1-4 exactly; byte-exact stub; nothing written in 0x30BFF-0x30C5F except ours.
4. Simulator (`mn10300-elf-run`, #84 harness, fakes entered the stock way and clobbering every register their caller saved): `kev_obs` against a C model. Sweep: events (every key class x 0x0200 / 0x0201 / 0x0202 / 0), OBS with 0 / 1 / 8 rows, handler order, `replay` set / clear. Check: stub ends at 0x6F1C2024 for event 0 and 0x6F1C2027 otherwise; d0 equals the original event on return; d3, a3, sp, (0,sp) preserved; each observer called at most once per event, in `prio` order; the event is never swallowed.
5. Mutation: Python (`gen_kev.py`, `build_kev.py`) with mutmut in the `tools/pyproject.toml` env, target at least 95 % (the #84 and #28 builders reached 91.7-97.8 %), every survivor named equivalent (format strings, message text) or answered with a test. C (`kev.c`, stub) with the #84 text mutator `cmut.py` (operators, constants, branch senses, deleted statements): target no survivor in `kev_obs`, the half test, the `prio` loop and the replay skip. Report the real score and every survivor.
6. CRAP (threshold 30): every C function complexity at most 6 (`kev_obs` about 5); Python from coverage.py branch + radon, builder functions under 10; simulator branch coverage reported or "not measured". Report per function.
7. Evidence in the README of the new folder: sha256 of stock and builds, probe readings, expected versus actual.

## 6. Camera test checklist (first flash is stock or v25; one build at a time)

### 6.1 Probe `e-p1-v26-kevp` (from `builds/e-p1-v26-s0.json`; swallows nothing, runs no action; merge with #32 / #33 / #34 / #51 probes as in their D9)

Rows on the live-view plane (s0 font): `K` last event word, `N` key-post count, `S` last `seq`, `D` DOWN count, `U` UP count, `H` byte 0x601E5CE0 / E1, `M` tap-derived held mask, `T` timer high-water 0x60234EF6 and live 0x60234EF2, `R` replay test result.

| # | Do | Pass if |
|---|---|---|
| P1 | Flash, FIRMWARE > BODY | 2.6, normal start-up; hold OK at power-on with the card: updater runs |
| P2 | Live view: press and release each button once (INFO, MENU, playback, delete, record, +/-, Fn, 4 arrows, OK, shutter half and full), mode dial, command dial | row K shows `0200xxxx` then `0201xxxx`; write down the code of each button (answers 2.3-3); dial detents do **not** change N (V claim 2.2) |
| P3 | Hold Fn 5 s; hold each arrow 2 s | one press, one release, no event between; N rises by 2 per cycle; for arrows note whether N counts a press that stock then drops (hold-off) |
| P4 | Hold Fn; read H and M; release | H bit 0 = 1 and M bit 0 = 1 while held, both 0 after (answers 2.3-4) |
| P5 | Fn tap in P, A, S, M, ART, iAUTO live view; half-press held; AF lock | D and U each rise by 1 per tap; the tap's `seq` is lower than the DOWN's (K2 before F2) |
| P6 | Fn tap in MENU, playback, Live Control (OK), magnify | D and U do not change (answers 2.3-2); N does (the tap sees everything) |
| P7 | Hold Fn, turn the dial each way | N unchanged by the turns; M bit 0 stays 1 |
| P8 | Post `0x0200000D` + `0x0201000D` once from a deferred task (a flag stops a loop) | D and U rise by 1 each; the observer sees both with `replay = 1`; no hang (answers 2.3-5); read T: high-water at most 11 |
| P9 | Hold OK at power-on with the card again after P2-P8 | updater runs |

### 6.2 Final `e-p1-v26-kev` (after the probe passes; base = `e-p1-v26-fnb`; no visible feature)

| # | Do | Pass if |
|---|---|---|
| K1 | Repeat #28's F0.1-F0.7 | identical to `fnb`: 11 values, PICTURE MODE (174) in P/A/S/M, greyed in iAUTO / ART / SCN, power cycle, updater |
| K2 | Fn = each stock value, 20 taps each | acts as v25; tap latency equal to v25 (phone slow-motion, 20 taps); hold-type values (162, 121, 2097, 178) unchanged |
| K3 | An example observer (`prio` 90, counts `0x0200000D` into the probe row) and an example `fn_up` row (#66 396 step, #28 F1) | observer count equals presses; the row fires once per tap at release; neither fires in menu / playback |
| K4 | Menu, playback, Live Control, arrows, INFO, delete, shutter half / full, burst | exactly as v25; no delay on the shutter |
| K5 | 10 JPEG + RAW shots; `cd tools && uv run --no-project --with pillow --with rawpy python -I photo_check.py "<card>/DCIM"` | 0 errors |
| K6 | Power off with Fn held; power-save wake with Fn held | no hang |
| K7 | `docs/camera-checklist.md` rows 1-13; hold OK at power-on with the card | all pass; updater runs |

### 6.3 Regression list

Fn press and release for every stock value, PICTURE MODE, arrows and the left-arrow list, dial in P/A/S/M (both functions), DIAL FUNCTION menu, shutter half / full, burst, OK-held updater, ART, Live Control, menus, playback, power cycle, and later each consumer's own checklist (#32 L1-L13, #33 D1-D16, #34 C1-C12, #51 F-rows, #29 B-rows, #81 T-rows) with this contract's builds as the base.

## 7. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| Key-post stub on the update path | OK-held updater fails | I (observer-only, own RAM only, no call); P1, P9, K7 test it. If P9 fails the tap hook is NO-GO and #51 / #29-4 / #81 stop-any fall back to the Fn sites or are dropped |
| Observer runs in a context where even RAM writes are unsafe | hang on the first key | I; section 3.2 rule: own RAM only; simulator frame test |
| Stub clobbers d3 / a3 / (0,sp) | hang on the first key | I (simulator test, stage 0 frame rule) |
| DOWN / UP not reached in some shooting state | gesture does not fire there | U (P5); safe: nothing runs |
| DOWN / UP reached in a state where a replay is wrong | stray Fn action | I (live-view guard at fire time, 3.4); P6, P8 |
| RAM alias 0xAF33E7F0 not writable | observer state lost, probe rows show 0 | U: only 2 B of the reset-copied run (0xAF339E00-01) are proven on the camera (#84 2.3). The probe writes and reads it back before the final build is allowed |
| #32 rewritten to the DOWN / UP sites while its text says tap | spec inconsistency | decide D1; coordinator edits #32 |
| Held byte is not the held level | false combo | U (P4); `kev_held()` falls back to the tap-derived mask |

Rollback: power off, flash the previous file; hold OK at power-on with the card: the updater runs before segment B (V, stage 0 README). The tap and the Fn / dial sites are in segment A code restored from flash at every reset (stage 0 README s2); the rest is unreferenced 0xFF runs.

## 8. Decide before build

| ID | Decision | Options |
|---|---|---|
| D1 | Gesture sensor (the clash) | **DOWN / UP (recommended, section 3.1)**, or the tap (then #31 / #33 / #28 change, the tap gets swallow and re-entry, the updater risk grows) |
| D2 | Tap is observer-only | yes (recommended), or allow one swallow link (needs a rule against double consumption) |
| D3 | Merge #32 and #33 into one module in 0x6F33E400-0x6F33E7BF and release 0x6F340400-0x6F3407FF | yes (recommended, #33 D2), or two builds |
| D4 | Held-state source for combos (`kev_held()`) | byte 0x601E5CE0 (default, #34 D1 S) or tap-derived mask; probe P4 decides |
| D5 | `cmb_used` lives in the kev RAM block (0xAF33E7F0+), not in #34's 0xAF340BC0 | yes (recommended; #28 / `gest` / #34 all read it) |
| D6 | Whitelist of bindable keys in v1 | Fn (gestures), arrows 5-8 (single, #29 step 2), observers on any key; extra keys only after probe P2 names their codes |
| D7 | Who writes the key-post stub | this spec (recommended); #51 / #29 / #81 then add `[[bind]] site = "key_obs"` blocks instead of their own `jmp` |
| D8 | Who writes the fnid chain at 0x6F3B908D | #79's stub (README) with later users adding tests; the generator does not own it in v1 |
| D9 | #28 accepts the `gest_up` prologue, `ovr`, `fn_has` and `fn_dispatch_key` | needs the #28 author's agreement before build (#33 D11, #29 D4) |
| D10 | Plugin-style items of the issue (unregister, hot swap, priorities between third parties) | not built: build time only (owner rule) |
| D11 | Build order | `kevp` -> `kev` -> #32 / #33 on top -> #34 -> #51 / #29 / #81 observers |
| D12 | RAM alias proof for 0xAF33E7F0 | before the final build, by the probe (U) |

## 9. Dependencies and effort

- Needs #84 (`sdk/`, thunks, simulator, `cmut.py`; slice S1-S2) and stage 0 (`e-p1-v26-s0`); the final build needs #28 (`fnb`, DISP). It does not need #49, #50, #66, #71 code. The consumers need it, not the reverse.
- Effort: probe S; generator + stub + tables M; the merged `gest` (#32 / #33) and #34 are their own M items.

## 10. Proposed `docs/specs/README.md` additions (the coordinator edits the README; this file does not)

Clash index:
- **Key / dial event contract (#87, `issue-87-key-event-contract.md`):** one event table, one dispatch order, one owner per hook site. **Decided (proposal): gestures sense Fn at DOWN 0x6F3B7938 / UP 0x6F3B7A67 (#32 merged with #33, one `gest` module); the key-post tap 0x6F1C201F is an observer-only chain written once by #87** (links: probe log, #51 CLEAN key, #29 step 4, #81 stop-any). #32's tap-based `lp_key` is dropped; the "Key post hook" and "Fn DOWN site" lines above are superseded by this one. `cmb_used` is in the kev RAM block 0xAF33E7F0-0xAF33E7FF.
- **#33 claim 0x6F340400-0x6F3407FF is released** when #32 and #33 merge into 0x6F33E400-0x6F33E7BF.

Claimed free space row:

| Range | Spec |
|---|---|
| 0x6F336C00-0x6F336DFF (512 B, about 210 used: key-post stub, `kev_obs`, `OBS[]`), RAM 0xAF33E7F0-0xAF33E7FF (16 B, inside #32's block); hook 0x6F1C201F, 5 B | #87 key / dial event contract (`e-p1-v26-kev`) |
