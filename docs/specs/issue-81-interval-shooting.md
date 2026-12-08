# Spec: issue #81, interval shooting (EX-06): `e-p1-v26-intvl`, probe `e-p1-v26-intvlp`

Issue: https://github.com/Ilia/pen-ep-mods/issues/81 (EX-06, P2). Date 2026-12-08. Static research, nothing built, nothing flashed.
Related: #82 (EX-07 focus bracketing, reuses the release call of this spec), #28 (Fn builder: start / stop value), #32 (long press, optional start), #49 / s0 (overlay text for progress, optional), #42 (battery level read).
Labels: **V** read from the bytes (address given), **I** inferred, **U** needs a camera measurement.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Stock = `firmware/OLY_E_068_1402_0000_0000.BIN`, unpacked block 0 (`build/OLY_E_068_1402_0000_0000/b0.bin`).

## 1. Goal and acceptance (from the issue)

Interval shooting: interval, count, start / cancel and visible progress; no overlap during saves; native drive states, AE / AF, ISO and shutter limits and the film burst guard preserved; feature off = stock behaviour (FR2: no new persistent setting unless needed).

| ID | Criterion | Pass if |
|---|---|---|
| AT1 | Small sequence with count / interval, cancel, low battery / full card, slow vignette, film guard | no overlap, no lost frame; file count and timestamps match; cancel stops within one interval; low battery or full card ends the run cleanly |
| AT2 | Invalid / unavailable inputs, incompatible contexts | no hang, no unrelated setting change; feature off = stock; refused in menu, playback, movie, bulb |
| AT3 | Regression | `docs/camera-checklist.md` rows 1-13; P/A/S/M, ART, menu, playback, power cycle; `tools/photo_check.py` 0 errors |
| AT4 | Evidence | sha256 of stock and builds, readings, open items in `research_notes/E-P1 interval/README.md` |

Non-goals: time-lapse movie, new menu rows, mechanical-shutter-count limits, changing a pinned spec, E-P2 / E-P3.

## 2. Verdict

**Partly feasible, effort L.** The E-P1 has **no interval engine** (V: no "lapse" / interval strings except the stabiliser's `INTERVAL,%d` at 0x6F2F50B3 and the ultrasonic-filter shell `usf cont <count> <interval>` at 0x6F32C4C6; the E-PM2 had a hidden one, EPM2Mod enabled it, the E-P1 does not carry it). So the sequencer is new code. The scheduler is stock (soft timer, section 3.2). The one thing that decides feasibility is the release: stock re-checks the **physical** shutter state while it shoots, so a synthetic press needs a small "virtual key state" hook (section 3.3, **U**). Everything else is V.

## 3. Facts

### 3.1 How stock takes a picture (V unless marked)

| What | Address | Notes |
|---|---|---|
| Shutter keys | events `0x02000100` (half press, "1st on"), `0x02000101` (full, "2nd on"), releases `0x02010101` (2nd off), `0x02010100` (1st off). Names from the trig tables | trig state tables 0x6F4BC4F8-0x6F4BC858, V. Key codes 0x100 / 0x101 are what #32 listed as candidates; now confirmed by use |
| Key post (client call, not a hook) | 0x6F1C201F `(d0 = event)`, form `call ...,[d2,a2],44` | #32 2.1. Posting a key event runs the stock handlers in the UI task |
| Half press in the shooting state | state record `{0x02000100, 0x6F3C49D6}` (tables 0x6F4B19A8, 0x6F4B1E88, 0x6F4B2248, 0x6F4B2C18) | V |
| `0x6F3C49D6` | purges events, reads setting 0 (drive / self-timer): if 4 -> 0x6F3C4AB9, else `0x6F3C4B9C(ctx a0, d0 = 0, d1 = 0)` | V |
| **Take function `0x6F3C4B9C(a0 = ctx, d0 = remote, d1 = flag)`** | block-0 0x23377C, bytes `92f8960483cdfc008008` | pre-check 0x6F3C4C9D; sets `g_remote_control` through 0x6F3DE8B1; starts the trig module with `0x6F3D7F9E(29, ...)`; **blocks inside the trig loop until the shot is finished** (loop `0x6F3DB017`, ends when state word 0x6024482C == 9). So it must run in the UI task: never call it from our task, post key events instead |
| Remote entry | state record `{0x0204000B, 0x6F3C4A8F}` -> `0x6F3C4B9C(ctx, 1, 1)` only if `0x6F3B7E15() == 1` (setting 5 == 0x8000 and setting 35 == 6, or setting 35 == 58) | V code, I meaning (0x0200000A / B come from an ADC accessory input at 0x6F35CD51 = cable release, I). Not usable in P/A/S/M as is |
| Trig module (APPS_TRIG) | enter 0x6F3DAEDE (module table 0x6F4BBEFC), states TRIG_ST_START / READY / PICTURE / TAKE_READY2 / END, handlers `__1st_off`, `__2nd_on`, `__2nd_off` | strings 0x6F4BCF28-0x6F4BD24C |
| Trig globals (names from the dbginfo at 0x6F3DFDC7; addresses by print order, I) | state 0x6024482C (u16, 9 = end), next 0x6024482E, take number 0x60244830, limit 0x60244832, trig1 flag 0x60244836, trig2 flag 0x60244837, `g_remote_control` 0x6024483C, take-picture exec 0x60244844, takepic 0x60244846, **battery-empty 0x60244850**, post-shot busy 0x60244851 | state values other than 9: **U** |
| **Physical-state poll `0x6F354310(d0 = event) -> d0`** | entry bytes `82 fc cf 00 00 00 02 8c f2 08 c8 19`, block-0 0x1C2EF0. Callers on the shot path: 0x6F3C4B35 (half), 0x6F3C4B4F (full), 0x6F3C4A2B, 0x6F3DAF50 / 0x6F3DAF71 / 0x6F3DAFA8 (trig start sync), 0x6F3DB057 / 0x6F3DB0B8, 0x6F3DD336 / 0x6F3DD369 (2nd on) | V (callers). It reads the key hardware through 0x6F1C1434 (matrix) or 0x6F1C0D13 (ADC class 0x0204 / 0x0205). Return polarity (non-zero = key NOT in the state the event describes, I from the branch senses at 0x6F3C4B3D and 0x6F3DB05F): **U** |
| Remote mode skips those polls | `g_remote_control == 1` jumps over the 2nd-key checks at 0x6F3DB024, 0x6F3DBF56, 0x6F3DD314 | V |
| 2nd press during AF | `__2nd_on` in the START state (0x6F3DBF41) sets trig2 flag 0x60244837 = 1; the machine acts on it after AF OK | V; so half then full can be posted close together |
| **Ready gate `0x6F3CBA53() -> d0`** (`get_take_ready_state`) | block-0 0x23A633, bytes `0c8022ddc80ff8ff`. Returns 1 (NG, logs `recsub::get_take_ready_stateNG1 / NG3 / NG5`) when: record-size code of setting 34 is not 0xF000 (NG1, I: no card / bad size), `0x6F34FAF8(34) == 0` (NG3, I: **no frame left, card full**), or `0x6F35FDA7()` (u16 0x6023EC64) non-zero (NG5, I: take-ready hold). Used by the stock shooting path (0x6F3C4AB9) | V code, I meanings |
| Take-ready status | 0x6F35FC65 returns u16 0x6023EC60; 0x6F35FD9C sets / 0x6F35FD92 clears 0x6023EC64 | V |
| Battery level | u16 0x601F349E (100 / 75 / 50 / **1**), class u16 0x601F34A0 (bit 0x200 = pack present), GUI mark u8 0x60244873 (255 = none) | #42 3, V. Level 1 = the stock low mark (I) |
| Remaining-shot estimate | `0x6F34FA11(d0 = setting 34)` and `0x6F34FAF8` (same body, one extra register save): record size -> 0x6F575365 / 0x6F575472 | V code, U scale (decide D5) |
| Stock shot already pings the idle timer | `0x6F34FBC9` (`call 0x6F21198B; call 0x6F35200F(0)`, block-0 0x1BE7A9) is called 18 times, including the trig handlers 0x6F3DBD49, 0x6F3DC41E, 0x6F3DDA1D | V (callers), I (effect = restarts the sleep / power-off countdown) |
| Sleep module | 0x6F3B9B80-0x6F3B9E60: arm 0x6F3B9BCE / 0x6F3B9C1D via `0x6F34FC2C` (duration class from u16 0x6023DF04: 3 -> 1, 4 -> 2, else 0), timer id u16 0x60243E94, string `[app]:control sleep` 0x6F4B17C3. **Keep-alive helper `0x6F3B9C79`** = `call 0x6F34FBC9; mov 0x04020060,d0; call 0x6F34ABFA` (purge that event), block-0 0x228859, bytes `dd505ff9ff00` | V code, I effect. What the Sleep menu values mean and whether LCD sleep is the same path: **U** |
| EPM2Mod reference | E-PM2 holds the sleep and power-off timers for the whole sequence (`startIntervalShooting` calls a hold function) | EPM2Mod interval README, V (for the E-PM2). The E-P1 equivalent of the hold function is **not found** |

### 3.2 Scheduler (reuse of #32, V)

| Fact | Address |
|---|---|
| Soft timer start `0x6F29E528(d0 = 1, d1 = ms u16, a0 = callback, a1 = arg)`, form `[d2],8`, returns id (0 = no free slot); 16 shared slots, period 10 ms | #32 2.2 |
| Cancel `0x6F29E549(d0 = 1, d1 = id)`, form `[],4`; live count 0x60234EF2, high water 0x60234EF6 | #32 2.2 |
| Deferral to a task `0x6F29D48C(a0 = fn, a1 = arg)`, form `[d2,a2,a3],16`; callback runs in the 10 ms alarm context, so it only defers | #32 2.2 |
| ms argument is u16 (65.5 s max): intervals are counted in 1 s ticks by our code, one timer at a time | I |
| ABI: stub calling C does `add -12,sp` first; callback gets its arg in a0 (thunk `mov a0,d0; jmp c_fn`) | #32 2.2 |

## 4. Design

### 4.1 The release API (shared with #82)

Entry table at 0x6F33B200 (4 x 4 B `jmp`), C in the same run:

| Entry | Meaning |
|---|---|
| `rel_ready() -> 0 ok / code` | all gates: shooting screen (the #28 `fn_gate` checks: ctx 0x60244248, top table 0x6F4B18A0, 0x6018DD3C == 0), trig state idle (U value), 0x60244851 == 0, `0x6F3CBA53() == 0`, battery level != 1, 0x60244850 == 0, mode not bulb / movie / ART-blocked, not remote drive (setting 0 != 4) |
| `rel_start() -> 0 / code` | arm the virtual hold (VHOLD = 1), post `0x02000100`; after `T_HALF` post `0x02000101`; the stock machine shoots; completion is polled (see 4.3) |
| `rel_busy() -> 0 / 1` | sequence in progress (VHOLD set or trig state != idle) |
| `rel_abort()` | VHOLD = 0, post `0x02010101`, `0x02010100`, cancel the timer |

#82 calls `rel_ready`, then its own focus step, then `rel_start`. Nothing in these four functions knows about intervals.

### 4.2 Interval sequencer (RAM state, C in the same run)

State (0xAF33B7C0, 32 B of the 64 reserved): `u8 st` (0 idle, 1 wait first, 2 wait interval, 3 releasing, 4 done), `u16 left` (frames), `u16 secs` (seconds to next), `u16 tid`, `u16 frame`, `u8 stop_reason`, `u8 vhold`.
Constants in the first build (D1): `N_FRAMES`, `INTERVAL_S`, `START_DELAY_S`.

```
tick (1 s soft timer, callback defers to task):
  if st == 2:  if --secs == 0: st = 3; if (rel_ready()) { rel_start() } else { stop(reason) }
  if st == 3:  if !rel_busy(): frame++; if --left == 0 stop(DONE) else { st = 2; secs = INTERVAL_S }
  every tick in st 1..3: keepalive()   /* 0x6F3B9C79 */
  re-arm the 1 s timer; tid == 0 (no slot) -> stop(NO_TIMER)
```
`rel_ready()` is tested at each shot; the NG gives the stop reason (card full / battery / wrong screen / refused). Start: the Fn value (#28 handler `intvl_toggle(ctx)`); stop: the same Fn value, or any ready-gate failure. "Any key stops" (D4) needs the shared key-post stub; not in the first build.

### 4.3 Virtual key state (the one hook, U)

Hook **0x6F354310** (block-0 0x1C2EF0): stock `82 fc cf 00 00 00 02` (`mov d0,d2; mov 0x02000000,d3`, 7 B) -> `dc <rel32> cb cb` (`jmp vkey`, 2 nops, `expect` the 7 B). Stub: `if (vhold && ev is 0x02000100 or 0x02000101) return "key is in that state" (0 if the polarity reading in 3.1 is right) else replay the 7 bytes and jmp 0x6F354317`. Stock 0x6F354317 is `mov d3,d0` (V). The poll is called from many places for many events: only the two shutter events are overridden and only while VHOLD = 1; release events `0x0201010x` return the stock answer. Polarity and whether 0x6F354310 is also the only reader (some code may call 0x6F1C1434 directly) are **U**: the probe measures them (6.1).
Fallback if the probe shows synthetic events are not enough: **remote mode** (`0x6F3DE8B1(1)` before the post, from the UI task; needs the UI-task context, so a second hook on the half-press record `0x6F3C49D6`), decide D2.

### 4.4 Progress display

Visible progress = frames taken / total. Options (D3): (a) text through the s0 / #49 plane (`INT 012/050`), drawn in live view only; (b) none in the first build: the stock remaining-shots counter and the card lamp already move. The LCD is off in sleep, so progress is U for long intervals.

## 5. Patch sites

New spec `builds/e-p1-v26-intvl.json`, probe `builds/e-p1-v26-intvlp.json`. Start from `builds/e-p1-v26-s0.json` (stage 0: C toolchain, `tools/elf_ops.py`, link script like `s0.ld`) as #32 does. Never edit an existing spec.

| # | Address / block-0 offset | Stock -> new | Size | Build |
|---|---|---|---|---|
| 1 | 0x6F354310 / 0x1C2EF0 | `82fccf00000002` -> `dc <rel32> cb cb`; `expect` the 7 B | 7 B | probe, final |
| 2 | 0x6F33B200-0x6F33B7BF (block-0 0x1A9DE0-0x1AA39F; 0xFF in stock, no op of any `builds/*.json` touches it, no 32-bit word with a 6F / AF / EF alias points into 0x6F33B100-0x6F33C7FF; scanned 2026-12-08) | code: API table, vkey stub, sequencer, thunks. Budget 1,472 B, expected about 600 B | about 600 B | probe, final |
| 3 | RAM 0xAF33B7C0-0xAF33B7FF (end of the same run, 64 B, 20 used), zero-init ops (the image is 0xFF) | `.data` | 20 B | probe, final |
| 4 | thunks (4-5 lines each): timer 0x6F29E528 `[d2],8`; cancel 0x6F29E549 `[],4`; defer 0x6F29D48C `[d2,a2,a3],16`; key post 0x6F1C201F `[d2,a2],44`; ready gate 0x6F3CBA53 `[d2,d3],12` (callee-saved list from its `ret`); keep-alive 0x6F3B9C79 `[],4`; battery level read of 0x601F349E (plain load) | code | about 90 B | both |
| 5 | Fn value of #28 `intvl_toggle` (one row of the #28 FNTAB) | #28 builder | 8 B + name | final |
| 6 | start-up stub, digit ops | as stage 0 | | both |

Not used: any menu row, setting id, element id, text, palette entry, Fn value of its own (Fn value id: D6).

### 5.1 Free-space check (2026-12-08, after `git pull`, README "Claimed free space" read)

Claimed by this spec: **0x6F33B200-0x6F33B7FF** (1,536 B), added to the README table. Neighbours: #57 0x6F33B000-0x6F33B0FF, #78 optional fallback 0x6F33B100-0x6F33B1FF, screen aids / s0 run from 0x6F33B800 (#17, #49, #68, #69 name 0x6F33B800-0x6F33C800 as the screen-aids row). Nothing else names 0x6F33B200-0x6F33B7FF (grep of all `docs/specs/*.md`). Hook site 0x6F354310 is new (not in the README "Cross-spec clashes"). Calls 0x6F1C201F as a client only; no key-hook stub. Element ids, settings, Fn values: none used.

## 6. Tests

### 6.1 Probe `e-p1-v26-intvlp` (no firing): answers the U facts

Overlay or FIRMWARE-screen rows (stage 0 font): `S` 0x6024482C, `B` 0x60244850 / 51, `R` 0x6F3CBA53 result, `L` 0x601F349E, `G` last `(ev, return)` of 0x6F354310 for the two shutter events, `H` 0x60234EF6.

| # | Do | Pass if |
|---|---|---|
| P1 | Flash; FIRMWARE > BODY | 2.6, normal start-up |
| P2 | Hold the half press, then full, then release, with a real finger | row G shows the return for 0x02000100 / 0x02000101 in the pressed and the released state: gives the polarity (U) |
| P3 | Watch S before, during and after a shot | the idle value of 0x6024482C, the values during START / READY / PICTURE, 9 at the end |
| P4 | Remove the card, fill the card (small card), pull the battery to the low mark, ART mode, bulb | row R / B / L change as read in 3.1 (NG1 / NG3 / battery 1) |
| P5 | Set Sleep to its shortest value, wait | note when the screen goes dark and when the camera powers off; whether a shot restarts the time |
| P6 | Press Fn / OK / MENU, hold OK at power-on with the card | updater still runs |

### 6.2 Final `e-p1-v26-intvl`

Setup: Fn FUNCTION = INTERVAL (value D6), P mode, JPEG only, `N_FRAMES = 5`, `INTERVAL_S = 5`, Sleep = shortest.

| # | Do | Pass if |
|---|---|---|
| T1 | Start on the Fn button | 5 frames, 5 s +- 1 s plus shot time apart; EXIF times and file numbers contiguous; `photo_check.py` 0 errors |
| T2 | Same with RAW+JPEG, film look with vignette (slow save), flash off | no overlap: frame n + 1 never starts before frame n is saved; no lost frame |
| T3 | Cancel during the wait and during a shot | stops within one tick; a running shot completes; no stuck half press (a real half press afterwards behaves normally) |
| T4 | Interval 90 s with Sleep = 1 min | camera does not sleep or power off during the run (or: it sleeps and the run continues; record which) |
| T5 | Small card to full | run ends on the card-full condition, no hang, last frame intact |
| T6 | Battery at the low mark (or a depleted pack) | run ends cleanly |
| T7 | Menu, playback, movie, bulb, ART, remote drive, self-timer drive (setting 0) | start refused or defined; no change to settings |
| T8 | Sequential / film burst guard with a film look | guard unchanged; the sequencer shoots single frames |
| T9 | MF with a manual lens (no AF), AF-S with AF fail | frame still taken or skipped as stock would; no hang |
| T10 | Regression `docs/camera-checklist.md` rows 1-13; hold OK at power-on | all pass |
| T11 | Shoot 10 normal shots by hand after a run | normal behaviour (the 0x6F354310 hook is transparent with VHOLD = 0) |

### 6.3 Builder tests, mutation, CRAP

New folder `research_notes/E-P1 interval/`: `build_intvl.py`, `src/intvl.c`, `src/intvl_entry.S`, `test/`. Builder asserts: `expect` at 0x1C2EF0 = the 7 stock bytes and 0x6F354317 decodes to `mov d3,d0`; rel32 resolves into `.text`; no op overlaps the claimed ranges of other specs; probe has no `rel_start`. pytest: op list = base ops + rows 1-6; stub replay bytes equal the stock 7 bytes; constants land in the image. Simulator (`mn10300-elf-run`, stage 0 harness): `tick` and `rel_*` against a C model: sweep st x (gate ok / each NG) x (vhold) x (timer id 0); check at most one timer, stop reasons, one `rel_start` per interval, abort leaves VHOLD = 0, registers preserved. Mutation: stage 0 text mutator on `intvl.c` and the stub (no survivor in `tick`, `rel_ready`, the event compares); builder with mutmut. CRAP threshold 30, each C function complexity under 8; coverage.py + radon for the builder.

## 7. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| Synthetic half / full press is rejected by the physical poll | no shot (or a half-press cancel) | U (probe P2; fallback remote mode, D2) |
| Hook 0x6F354310 is on the key path of every event poll | wrong answer = stuck or lost keys | I: only the two shutter events while VHOLD = 1; test T11, P6; if P6 fails the hook is NO-GO |
| `rel_ready` misses a busy state (buffer full while saving) | overlap, stock refuses the 2nd shot | U (T2); fall back to a longer minimum interval |
| Sleep / power-off during a run | run ends silently | U (T4); keep-alive 0x6F3B9C79 each tick (V code) |
| Timer slots exhausted (16 shared) | `tid = 0`, run stops | V code, U headroom (P5 reads 0x60234EF6) |
| Shutter wear: every frame is a mechanical cycle | owner decision | note in the README |
| Key post from the wrong task | hang | I: stock posts from a deferred task fn (0x6F1C1BA2), same as #32 |

Rollback: power off, flash the previous file; hold OK at power-on with the card: the updater runs before segment B. The hook is in kernel code restored from flash at every reset (stage 0 README s2); the rest is an unreferenced 0xFF run.

## 8. Decide before build

| ID | Decision | Options |
|---|---|---|
| D1 | Where count / interval / start delay come from | build constants (recommended first), a card file read at start-up (`LOOKS/INTERVAL.TXT`, needs the SD read path of #59), or menu rows (new stored settings, avoided by FR2) |
| D2 | Release path if P2 fails | virtual key state only (this spec) or remote mode (`0x6F3DE8B1(1)` plus a hook at 0x6F3C49D6); second hook = more risk |
| D3 | Progress display | s0 / #49 text, or none in v1 |
| D4 | "Any key stops" | needs the shared key-post stub at 0x6F1C201F (#32 / #51 / #31 / #29): not in v1; stop = the Fn value again |
| D5 | Frame estimate for the card-full stop | rely on `rel_ready` NG3 (v1) or compare the stock remaining-shot count (0x6F34FA11) |
| D6 | Fn value id and name for INTERVAL | free ids after the #28 list: the README says 2173 / 2175 / 2176 are candidates only after a reference scan; the #28 list is full at 15 slots (needs the 16-entry extension #30 asks for); element ids from #28's donor pool |
| D7 | Minimum interval | from T2 (shot-to-ready time with RAW+vignette); no number is claimed here |
| D8 | Self-timer / sequential drive during a run | refuse (recommended) or let stock add its delay |
| D9 | Sleep handling | keep-alive each tick (v1) or a hook on the sleep arm 0x6F3B9BCE (E-PM2 style hold) |

## 9. Dependencies

- #28 for the start / stop Fn value (or #32 long press later); without it a probe-style trigger (half press + OK) can be used for the first test.
- s0 (stage 0 toolchain, start-up stub) as base, like #32.
- #82 reuses `rel_ready / rel_start / rel_busy / rel_abort` unchanged; build #81's probe first, it answers #82's release question too.
- Effort: probe S, final L (new sequencer, one risky hook, camera-only validation).
