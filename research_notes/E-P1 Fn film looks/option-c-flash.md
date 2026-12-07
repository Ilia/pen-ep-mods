# E-P1 Fn film looks, option C (rc3) camera findings 2026-12-07: stock-Live-Control flash, power-off hang (static study, nothing proven)

Labels: **V** read from bytes, **I** inferred, **U** unknown (needs camera). Stock block 0 = `p1.bin`, runtime 0x6F191420 + offset.
Scratch: `$SCRATCH/fnd/` (`build.py`, `asm/skip.s`, `ops_rc4.json`, `b0_rc4.bin`, `test_nav.py`). Nothing written to `builds/`, flashed or committed.

## 1. The flash: what is ruled out (V) and the leading candidate (I)

* **(a) Fn press path: ruled out.** Setting 71 = 174 is not in the value->function table 0x6F3E94B0 (V), so key 13 gives function code 0. The press handler
  0x6F3B78E1 then runs `jmp 0x6F3B79CA`: it writes 2000 to 0x60243E58, calls 0x6F34AB05 on the list 0x6F4B11D4 and returns 0 (V). No draw, no event. The release handler
  0x6F3B7A3C with code 0 goes to 0x6F3B7A9C (the hook), and only after SUB returns does its tail call 0x6F34AB05(0x6F4B11DC) and 0x6F34ABFA(0x4020060).
* **(b) a second Live Control entry reading unswapped data: not supported.** The descriptor 39 is chosen in the modal run only through the record table 0x6F4BDF30
  (24 B records): key 2129 value 0 -> id 39, value 1 (setting 65 != 0) -> id 40 (V, records 42/43, handler +12 = 0x6F3E3839 exit handler, **no init handler**, flags 0).
  The modal run (0x6F3E1A6D) copies the template, state count, p3/p4 and state table of the swapped descriptor into per-level RAM, then starts the engine 0x6F391087 (V). The record of
  key 412 (ids 23/24/0 = SCP) is used instead when `setting 412 & 15 != 5` (0x6F3B867D): then our swap would have no effect, so the owner's camera is in class 5 (I).
* **(c) draw before the state-0 open handler: not inside the engine.** The engine draws only after a handled event: at 0x6F391706 (`d3 == 0` and redraw flag) it calls the level
  callback (+4) and `0x6F39D9BE(elem 320)`. Every state of the stock table has element 320 in word +48 (V). Elements 320 and 321 are one record each, `{8,45,220,16,GUI 790 / 791,0xFF00,55,1}`
  (V): a text/bitmap item at (220,16) with GUI 790 and 791, **not** a per-row list, and they read no group, template or p3 data.
  The group/column readers (0x6F36CD7D etc.) take their counts live from the level template copy (option-b.md line 288), so they cannot show 12 rows with the Fn template (I).
* **Leading candidate (I): the class-5 pre-draw in the OK handler before the modal run.** In 0x6F3B859B, for `setting 412 & 15 == 5` (0x6F3B85E5), the code does
  `0x6F37E40C(0)`, `0x6F37C7A9(8)` (set info-display screen type 8 through the layout table 0x6F466828) and **`0x6F3C9687` at 0x6F3B8604**, which draws **element 321 twice** with an
  OSD fade counter (3 bytes at 0x6F3632A1 -> 0x6F23F4EE..) and then `0x6F37C416(19)`/`0x6F37BE7A` (V). All of that runs before the swapped descriptor is read by anything and takes no
  data from descriptor 39. The ordering matches "a full panel for a split second, then our one-row menu". **U**: what GUI 791 actually looks like (a bitmap of the whole stock panel is
  the one reading that fits). Not proven; the camera can decide it.

## 2. rc4 = rc3 + one experiment (flash only; 178 ops, passes `make.apply`/`make.verify`, `test_nav.py` PASS)

* Stub `0x6F1B4A90` (16 B): `mov (0x6F477C54),d0 / cmp 2,d0 / bne real / ret [d2,a2],16 / real: jmp 0x6F3C9687`. Descriptor 39 word 0 (state count) is 2 only inside the Fn session (stock = 13), so no new RAM cell.
* Edit: the call at 0x6F3B8604 (`call 0x6F3C9687,[d2,a2],16`, disp32 at 0x6F3B8605) now targets the stub; stock disp asserted.
* Placement: 0x6F1B4A90-A9F, was 0xFF in rc3 (asserted); outside 0x6F1B4400-4800, 0x6F1B4210-4300, 0x6F1B4800-487B, R+SUB 0x6F1B4900-4A8F and the data 0x6F332600-D27.
* **Risk U**: 0x6F3C9687 also executes `0x6F37C416(19)`, which may be what makes the OSD plane visible. If rc4 shows **no menu at all** (or a menu without background), the pre-draw is needed:
  then revert to rc3 and the flash cause is the 790/791 bitmap drawn by the engine or by the fade, and the fix must be the *content* (see camera checks).
* Camera checks separating the cases: (1) rc4: flash gone and menu fine -> confirmed. (2) rc4: menu missing -> pre-draw needed; next experiment is to skip only the two `0x6F39D9BE(321)` calls (fade without
  the bitmap). (3) rc4: flash still there -> the frame comes from the engine redraw (element 320) or from a path not found here; then film the transition or test with Fn menu entered from an info
  display class != 5 (then OK opens the SCP and our swap is unused: confirms the class-5 reading).

## 3. Power-off hang with the Fn menu open (no cause pinned)

What is V:
* The stock OK handler is a **type-1 record `{0x02000004, 1, 0x6F3C6DC7, 0}`** (0x6F4B19F0) of a table-stack state, run by 0x6F3D8069 (`calls (a2)` after 0x60244218 = 1). The Fn press/release handlers are **8-byte
  records** of the live-view state tables (0x6F4B3480 etc.), run by the hook dispatcher 0x6F3D8497 (globals 0x60244238.., `calls (a1)`, then: result == event -> next hook, else the result replaces the event and the loop ends). Both
  handler kinds return an event/exit word in d0. The globals 0x60244218-44 are written only by those dispatchers and read only by a debug dump (V grep): no logic depends on them.
* The same live-view tables contain `{0x040B0090 -> 0x6F3D853A}` and `{0x040B0091 -> 0x6F3D853A}` (0x6F4B3488+); 0x6F3D853A is `mov 1,d0 / retf` = return 1. The Live Control mode table 0x6F4BE360 has the same handler for events 3, 0x3010005, 0x2000083, 0x2000085. A return of 1 ends the engine (exit codes 1 and 2, 0x6F391785), OKH returns it
  unchanged (0x6F3C6F8B) and R/SUB hand it to the Fn release tail 0x6F3B7A9C, which returns d2.
* Whether the camera's power switch is event 0x040B0090/91 or one of the others is **U** (not decoded; the power task, "swPower" and "poweroff" strings only appear in the debug shell tables).

What is not found: any difference in the return value or in the exit sequence between the stock OK path and the hook path that would block a shutdown. SUB restores descriptor 39 and settings 387/391/430 after OKH returns, so it cannot
leave anything swapped **if OKH returns**. The symptom (screen stays, no button works, power switch dead) says OKH did not return or the UI task is blocked afterwards (I). Candidates, in order:
1. (I) the shutdown handshake waits for the UI task, which is inside the modal run entered from a **release-event hook** instead of the OK-event handler; the unhandled power event reaches the engine through 0x6F3D8069 which
   re-posts it (0x6F3D82E2: `0x6F351D56(0x1000000, event)`) and then spins; stock gets out of this through the live-view state's hook for it, which in the hook path is *the hook list currently being iterated* (0x6F3D8497 frame) (I, not proven).
2. (I) the power event is consumed by the engine and the "1" return propagates through a release hook whose caller does not treat it as quit (hooks: `result != event` ends the loop with the result as the new event; the outer
   3D8497 caller then posts it as an ordinary event instead of leaving the main loop).
3. (U) SUB has settings 387/391/430 = 174 and descriptor 39 swapped while a shutdown callback inside the modal run (settings save, 0x6F3E3839 exit handler, 0x6F37E40C) runs.

**Not fixed in rc4.** A fix needs one fact I could not read from bytes: how the main loop leaves on power-off. Design that removes candidates 1 and 2 by construction (not built, I): make the hook only *post* the stock OK press
(`0x6F32E35D(0x02000004,0)`, the call the debug shell uses for key 5-8/0x0D, V at 0x6F379D14) after setting a one-byte "Fn session" request, and put the swap/restore in a stub at the OKH entry 0x6F3C6DC7 (5 bytes `movm [d2,d3,a2],(sp)` + `add -16,sp`), so the modal run,
its exits (including power-off) and its return value go through the stock type-1 dispatch exactly as for a real OK press. Cost: a request flag needs a RAM byte that is surely free (U: not located), a stale-request rule (clear on the next
press or after 1 s) and the posted press must be accepted by the state (live view P/A/S/M, already gated). If the owner agrees I will build it as rc5.

Camera checks for the hang: (1) Fn menu open, power switch off, then **remove the battery** (not another switch): does the next start show 387/391/430 = stock row (Live Control opens normally on OK)? if the menu items are stuck, candidate 3.
(2) Stock OK Live Control + power off: works (owner). Fn menu open + **half-press** then power off: if the half-press exit works but power-off hangs only while the menu is open, candidate 1/2. (3) Does the Fn menu auto-close after 8 s with power-off pressed in the last second? (timing of the same hang).

## 4. rc5 = rc4 (skip stub kept) + deferred OK press (built, not tried on the camera)

Files: `$SCRATCH/fnd/ops_rc5.json` (179 ops, `make.apply`/`make.verify` clean, `test_nav.py` PASS), `build.py`, `asm/rc5a.s`, `asm/rc5b.s`, `b0_rc5.bin`. rc5 vs rc3 ops: the rc3 R+SUB op is replaced by part A and part B, plus the OKH entry hook and the SK call redirect (rc4). Nothing else changed; the Fn FUNCTION picker, the IS stub and everything at 0x6F334098+ are untouched.

**Flow (V from the assembled bytes, disassembled from `b0_rc5.bin`)**
1. Fn release, function code 0 (hook 0x6F3B7A67 -> R, unchanged jump): R writes 0xFF to the flag, runs GATE (the rc3 SUB gates, unchanged), and only if they hold writes 0x5A and posts the stock OK press with `0x6F32E35D(0x02000004, 0)` (the call the debug shell uses for its keys, V 0x6F379D14/0x6F379EBE; returns the status of the queue send 0x6F1A04C5, `< 0` = error as at 0x6F1C2090). On an error it writes 0xFF back. R returns d2 = 0 through the stock tail 0x6F3B7A9C (the release handler returns 0, like stock for function 0).
2. The OK press is delivered by the stock dispatcher to the type-1 record `{0x02000004,1,0x6F3C6DC7,0}`. The first 5 bytes of 0x6F3C6DC7 are now `jmp H`. H replays them (`movm [d2,d3,a2],(sp)` / `add -16,sp`), **reads the flag and always writes 0xFF**; if it was not 0x5A it jumps to 0x6F3C6DCC (stock, a0 intact). If it was 0x5A and GATE holds again (same ctx singleton, top table 0x6F4B18A0, Fn == 174, 65 == 0, 168 == 0, 174 not greyed, default shooting table) it calls BODY, then does the stock epilogue `ret [d2,d3,a2],28` with d0 = BODY's result. If GATE fails: stock.
3. BODY is the rc3 SUB after its gates, instruction for instruction: save 387/391/430 and 0x60244C16, write 174 into the three, swap the four words of descriptor 39, `calls 0x6F3C6DC7` (re-enters H, flag already 0xFF, goes straight into stock), put the four stock words back, restore the settings, return the OKH result.

**Flag**: the byte 0x6F1B4AA0, always accessed as 0xAF1B4AA0 (uncached alias, as the run-once flags 0x6F1B31F0 / 0xAF1B3920, V research_notes SD loader). 0xFF at boot (stock bytes asserted 0xFF), so "no request"; 0x5A = requested. V: stock block 0 contains no 32-bit reference into 0x6F1B4A00-0x6F1B4AFF (or 0xAF alias) and none into the loader buffer 0x6F1B4400-47FF, so nothing in stock reads or writes it; the builder asserts the ops do not touch it and keep it out of the runtime buffers (0x6F1B4400-4800, 0x6F1B4210-4300, 0x6F1B4800-487B, 0x6F1B4900-4A8F ours). Placement: part A (148 B) at 0x6F1B4900-4993 (RAM-resident), the skip stub inside it at 0x6F1B4980; part B (GATE + BODY, 354 B) at 0x6F332B00 (0xFF in stock, after the Fn data 0x6F332600-0x6F332A67, below 0x6F333800; the other agent's region 0x6F334098+ is not used).

**Stale rule (as built)**: the flag is cleared by every Fn release that reaches R (before the gates), by H on every OK dispatch (consumed or not), and on a send error. Not done: clearing in the Fn press handler (it would need a second hook at 0x6F3B78E1, which the Fn FUNCTION work may also want; I did not touch it). Residual (U, low): the OK is enqueued but dropped before dispatch -> the next real OK press in the live view opens the Fn menu once (it clears the flag, a second OK is stock). No ctx snapshot was added: the ctx is a singleton, the screen id is not stored in it (V: the gate uses it only for identity).

**Power-off, from the bytes (what is proven and what is not)**
* V: BODY has no branch between `calls 0x6F3C6DC7` (0x6F332C01) and its `ret` (0x6F332C61): the descriptor words, the three settings and 0x60244C16 are restored on every return of the stock OK handler, whatever it returns (OK/back/half-press/MENU/8 s, and the events whose handler is `0x6F3D853A` = return 1: 0x040B0090/91 in the live-view tables, 3/0x3010005/0x2000083/0x2000085 in the Live Control mode table 0x6F4BE360). H then returns to the stock dispatcher with `ret [d2,d3,a2],28`, exactly the stock epilogue, so the value goes to 0x6F3D8069 (`mov d0,d2`, 0x60244224 := result) and from there to the event loop, as for a real OK press. In rc5 nothing of ours is on the stack of the release handler any more: R has already returned to the key task before the OK press is dispatched.
* I: this removes the two rc3 differences I could name (the modal run executing inside a release-hook dispatch 0x6F3D8497, and its return value being passed on as a hook result). It does **not** prove the hang is gone: (U) it is still unknown which event the power switch posts and whether stock returns from the modal run at all on power-off. If stock shuts down from inside the modal run without returning, BODY's restore cannot run (settings 387/391/430 may be saved as 174, descriptor 39 stays swapped until the RAM copy is dropped at power-off: harmless, stock p3 rejects 174, I).
* Camera checks: (1) Fn -> menu opens as in rc3 (U: through a posted OK; one extra queue hop, expect no visible difference); (2) menu open, power off: expect normal shutdown; if it still hangs, the cause is in the modal run itself, not in the hook context, and the next step is to log the event (then ask for the owner's observation whether the screen stays or the lens retracts); (3) a real OK press right after an Fn session: stock Live Control; (4) OK pressed during Fn release hold: nothing special; (5) flash: as in section 2 (SK).

## Independent verification (Opus), rc5

Verdict: **CONFIRMED WITH CHANGES**. One change, in GATE: an engine-depth guard. Final op list: `$SCRATCH/fnd-opus/ops_rc5o.json`, 179 ops, sha256 `7911e41b…66cb`.
It passes `make.apply`/`make.verify` with no failures, gives block 0 sha `6ddc23be63fe7256…`, `fnd-opus/test_nav.py` passes, and it applies cleanly together with `fne/ops_icons.json`.
`fnd/ops_rc5.json` rebuilds byte for byte from `fnd/build.py` (sha `8e0b5fbb…5479`, b0 `127558b3…`) and passes `test_nav.py`. Compared with rc3 it changes only the R+SUB op, part B, the OK-entry hook and the SK redirect. `ops_rc6_merged.json` contains all 179 rc5 ops, plus 14 others.
The icon ops are at 0x6F334100 and above, and use element slots 595 and 596 (rc5 uses 593 and 4003), so they do not overlap rc5 (V).

**Change (I, strong): GATE must refuse while any engine screen is open.** GATE now starts with `mov (0x6018DD3C),d0 / cmp 0,d0 / bne no`. 0x6018DD3C is the Live Control/SCP engine depth. It is incremented only at 0x6F3E1BBF and 0x6F3E39F6 (pushes) and decremented only at 0x6F3E1C7C and 0x6F3E3AE2 (pops; "back to 0" skips the parent redraw). All 52 references are in 0x6F3E1A..0x6F3E3B. The guard is needed because, inside the modal run, unhandled events go 0x6F391679 -> 0x6F3D8069 -> 0x6F3D81C2 -> level walk (V). The live-view level tables, Fn release 0x6F4B3488 -> 0x6F3B7A3C, are still on the ctx stack, and the top table is still 0x6F4B18A0, so without the depth test GATE can pass while the Fn menu or stock Live Control is open. Then an Fn press would post an OK inside the open screen, which closes it, and leave the flag at 0x5A, so the next real OK in live view opens the Fn menu once. (rc3 would have run a nested OKH there.) At H time (OK dispatch in live view) the depth is 0, so the normal path is unchanged.
Risk (U): if the depth were not 0 in idle live view, the Fn menu would never open (a safe failure, and stock OK still works).

Confirmed (V unless marked):
* (a) Displaced bytes: 0x6F3C6DC7 `cfe0f8fef0` = `movm [d2,d3,a2],(sp)` / `add -16,sp`. Nothing branches into 0x6F3C6DC8-CB. Stock epilogue: `ret [d2,d3,a2],28`. Callers: the only absolute reference is the type-1 record {0x02000004,1,0x6F3C6DC7,0} at 0x6F4B19E8 (handler word 0x6F4B19F0).
  0x6F3D8069 calls it at 0x6F3D80E3 with a0 = ctx (a3) and d0 = 1. OKH reads only a0 (`mov a0,a2` at 0x6F3C6DCC; 0x6F3C978A takes d0 = 418). H's d1 clobber is therefore harmless.
  **There is a second entry**: 0x6F3C2EF1 `call 0x6F3C6DCC,[d2,d3,a2],28` in 0x6F3C2EB2, the OK record {0x2000004 -> 0x6F3C2EB2} of another state's table at 0x6F4B4734. It bypasses H, so it always runs stock and does not consume the flag (see the stale cases below).
  The H stock path has the same frame and regs as stock. The 0x5A path: same 28-byte frame; GATE and BODY are entered with `call [d2,d3,a2,a3]`, so a3 is preserved like stock. `ret [d2,d3,a2],28` restores the caller's regs, d0 = OKH result. BODY's `calls 0x6F3C6DC7` re-enters H with a0 = ctx and flag 0xFF -> `jmp 0x6F3C6DCC`.
* (b) Flag 0xAF1B4AA0: stock block 0 has no 32-bit reference to 0x6F1B4900-0x6F1B4AFF or its 0xAF alias, and no op touches the byte (builder RUNTIME list). It is in the same free span as the camera-proven loader flag 0xAF1B3920 and buffer 0xAF1B4400 (SD loader notes: 0x6F1B3400-0x6F1B6CF0). rc3's code at 0x6F1B4900-4A8F ran on the camera. The flag is accessed only through the uncached alias, so the cached line is never loaded.
* (c) POST 0x6F32E35D(d0 = event, d1 = u16 param) builds {param, event, 0} and sends to queue 0x221816D4 with timeout -1. That is the same queue the key module (0x6F354171/0x6F3542AD) and the release tail drain (0x6F34AF8F) use. UI-task handlers already self-post this way (0x6F3C3692 in handler 0x6F3C366F of table 0x6F4B18A0).
  The debug shell posts press 0x02000004 *and* release 0x02010004. rc5 posts only the press. That matches rc3 (OKH saw no OK events at all) and is harmless: table 0x6F4B1988 has no 0x02010004 record, and the class-5 open path purges 0x02000004/0x02010004 from the ring anyway (0x6F3B8630, list 0x6F4B150C).
  Order: R posts. The release tail 0x6F3B7ABF `0x6F34AB05({0x0201000D})` drains the queue into the ring 0x6023E490 and removes only Fn releases, so the OK survives. Then 0x6F34ABFA(0x4020060) adds the refresh event. Stock OKH also emits this refresh after every run (0x6F3C6F84).
  Of the 0x6F34AB05 lists that purge 0x02000004, none run in live view between R and H.
* (d) 0x6F3C9687 is self-contained. It sets the phase bytes 0x6023F4EE-F0 to {0,1,0} and draws element 321, flushes (0x6F37BE7A), sets {0,2,0} and draws 321 again, then sets effect 19 (0x6F37C416 -> 0x6F37CACF), flushes, sets effect 0, and resets the phase to {0,0,0}. Effect 19 is not in the effect table 0x6F46632C (ids 0-10), so it only marks 0x60240468/0x6024046A. The only reader of the previous effect, 0x6F37CD01, ignores values outside 1..16.
  So the call is a two-frame opening animation of element 321 (the "full panel" flash fits this, I). Skipping it leaves the phase/effect state as it was, and no later screen depends on it. The caller ignores d0. SK's `ret [d2,a2],16` matches `call …,[d2,a2],16`. U: whether the engine's first draw reaches the panel without that flush (rc4 risk, unchanged).
* (e) Power-off, rc3 (I, concrete): R called OKH from inside the level walk (0x6F3D8268 `calls (a2)`), and returned OKH's result as the handler result. In 0x6F3D8291-82A4, result 1 means "pop": ctx(0) := the dispatched event (0x0201000D, Fn release) and ctx(+4) := level-1. Any other non-zero result is returned as a substituted event.
  In stock, OKH's result leaves through the type-1 path (0x6F3D80E5) unchanged, and OKH itself re-posts its exit event (0x6F3C6FC5/0x6F3C6FCD). So in rc3 every exit of the session went through a level pop that stock never does, carrying the Fn release instead of the real reason. A power-off exit (if it returns 1 or an event) would be misreported.
  rc5: R returns d2 = 0 like stock code 0, and OKH runs from the stock dispatch with the stock return path. The power-switch event itself was not identified: 0x4020060 (key 31 / 0x6F3531C9) is a generic refresh, 0x2020020 is the mode dial, and 0x40B0090/91 are internal. Whether stock returns from the modal run on power-off is still U. If it does not, rc5 behaves like stock Live Control plus the swapped words, which is harmless (stock p3 rejects 174).
* (f) Placement: part A 0x6F1B4900-4993, part B 0x6F332B00-0x6F332C6F (rc5o), data 0x6F332600-0x6F332A67, flag 0x6F1B4AA0. These do not overlap the loader buffer 0x6F1B4400-47FF, the name buffers 0x6F1B4210-42FF, the IS stubs 0x6F1B4800-487B, the loader flags, or 0x6F334098+.

Residual stale-flag cases (I, low; no change made): (1) The state changes between R and the OK dispatch to the 0x6F3C2EB2 table: its OK runs stock Live Control and the flag stays until the next Fn release or H. (2) The queue send fails after 0x5A is written: R resets the flag to 0xFF. (3) The UI queue is full: POST blocks (timeout -1), as any UI self-post would.

Camera checks (priority order):
1. P, live view: press Fn: one PICTURE MODE row, no flash (SK). If no menu or no background appears, SK is the cause (see section 2).
2. Fn menu open, power switch off: normal shutdown. Then power on and press OK: stock Live Control.
3. Fn menu open, **press Fn again**: nothing happens (rc5o). Then leave the menu with OK and press OK once more: stock Live Control, not the Fn menu.
4. Stock Live Control open (OK), press Fn: nothing happens. Leave, press OK: stock Live Control.
5. Fn then OK repeatedly, plus half-press, MENU and 8 s exits: always stock Live Control on OK.
6. The section 4 checks: A/S/M, iAUTO/ART/SCN/movie (no menu), IS blink.
