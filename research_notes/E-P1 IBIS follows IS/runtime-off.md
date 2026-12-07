# E-P1 1.4: IS menu OFF stops the blinking at once, no restart (issue #3 follow-up, static study 2026-12-07)

Read-only on stock block 0 (runtime = 0x6F191420 + offset). Nothing built, flashed or committed. V = verified from bytes,
I = inferred, U = unknown. Scratch: `$SCRATCH/rt/` (`dis.txt`, `patched.bin`).

## Short answer

Yes (I until a camera test). Do not touch the stabiliser state. Hide the damage bit from the **UI status wrapper**
0x6F350C34 while the IS setting is OFF. One 5-byte hook + a 37-byte stub. Works both ways at once (ON again = blink again).

## 1. What makes the icon blink

| Item | Value | Label |
|---|---|---|
| Damage flag | 0x601F3579: 0 ok, 1 start-up check failed (0x6F1E59D3 / 0x6F1E61E2 / 0x6F1E62CC), 2 run-time error (0x6F1E6259, recovered by 0x6F1E6285, which writes 0). Cleared at `bc_init` 0x6F1E594F | V |
| Public status getter | **0x6F1E60A8**: low bits = mode (from 0x6F1E9319), `\|0x4000` if 0x6F1E4EAB != 0 (steady red, overheat), else `\|0x8000` if (0x601F3579) != 0 (0x6F1E60EC-0x6F1E60FA). Reads the flag live; no cached copy | V |
| Callers of 0x6F1E60A8 | 0x6F350C34 (UI wrapper), 0x6F214B2A (shot sequence), 0x6F217BB5 (other) | V |
| UI wrapper **0x6F350C34** | `call 0x6F1E60A8,[d2],8`, then returns bit0 (mode 1/2), bit15 (damage), bit14 (overheat). Called at 0x6F37E524, 0x6F3846D3, 0x6F384733, 0x6F39A5C9, 0x6F3C894B, 0x6F3C8B04 (no word pointers to it) | V |
| Icon state | 0x6F37E524: bit15 -> 4, bit14 -> 3, else 2 if 0x6F35188F == 1, else 0. 0x6F385673 uses it (4 -> 0x80000000, 3 -> 0x2000, 2 -> 1). 0x6F3846CD/0x6F384713: on bit15 copy the IS menu value (429: 0/1 -> 1, 2 -> 2, 3 -> 4) into byte (156,a2) | V code, I that state 4 is the blinking red icon (the draw code was not traced; matches manual "blinks red" = damage, steady red = overheat) |

Nothing in the UI tests setting 429 before showing the damage state (V: the six wrapper callers above only test bit15), so IS OFF
in stock still blinks. That is the owner's symptom.

## 2. What runs when 429 changes

- Setter 0x6F39524F(item, value): record lookup 0x6F39555A in the 156-record table at 0x6F4784B8 (60 B each, id u16 first).
  **429 has no record** (V: ids listed, 429 absent), so no item setter (+52) and no post hook (+24): generic store 0x6F394645,
  then dependants 0x6F39564E, then redraw/notify 0x6F3957DD. V.
- Dependency table 0x6F47AA18: entry 14 `{429 -> [249, 10099]}` (V). Entries 1 (35) and 7 (5) list 429 as a dependant.
  No BC command is sent on a menu change (V: I found no sender path from this setter to the BC mailbox 0x222180B8; U for
  senders of BC commands 0-2, which I did not find; the 0x6F3E462C reference is a handler table).
- The BC task is told about IS only at shot time: the shot sequence 0x6F214B2A sends BC command **5** (0x6F214B48) and **6**
  (0x6F214C0A) when the status word from 0x6F1E60A8 is 0 and bit 4 of a shot-parameter word is set. Other senders: 16-19, 25-27
  in 0x6F2117xx / 0x6F20xxxx. V. The notes' "command 4 at 0x6F1E5C9F" is table index **5** (jump table 0x6F2F526C; index 4 is
  invalid, 0x6F1E5ABA).
- So no stabiliser "stop request" exists for a menu change; on a broken body none is needed, since every handler is already
  gated by `!damage` (0x6F1E6169) (V).

## 3. The edit (smallest, stateless)

Why a UI mask and not clearing the flag: clearing 0x601F3579 would make the status word 0, so the shot sequence would
send command 5, whose handler 0x6F1E5C9F re-runs the start-up check and sends request 3 (0x6F1E86AA) to the unit (V code).
That is exactly "driving a broken unit". Masking only in 0x6F350C34 leaves 0x6F214B2A seeing the real damage (no command 5),
and no BC/hardware state changes.

| Op | Block-0 offset | Runtime | Stock | New |
|---|---|---|---|---|
| hook | 0x1BF814 | 0x6F350C34 (5 B of `dd 74 54 e9 ff 80 08`, a `call 0x6F1E60A8,[d2],8`) | `dd 74 54 e9 ff` | `dc 0c 3c e6 ff` (= `jmp 0x6F1B4840`; the 2 trailing stock bytes `80 08` become unreachable) |
| stub | 0x23420 | 0x6F1B4840..0x6F1B4864 (37 B) | 37 x `ff` (V) | below |

```
dd 68 18 03 00 80 08 82 2c 51 31 90 00 04 dd b3 bb 00 00 c0 0c a0 00 c9 08 fc e2 ff 7f ff ff 88 dc db c3 19 00
6f1b4840 call 0x6f1e60a8,[d2],8      the stock call, moved
6f1b4847 mov  d0,d2                  status
6f1b4848 mov  0x3151,d0 / mov 0,a0 / clr d1 / call 0x6f1c0401,[d2,d3],12   same raw read as the 0x6F1BAF03 stub
6f1b4855 cmp  0,d0 ; bne 0x6f1b485f   IS ON: leave status alone
6f1b4859 and  -32769,d2              IS OFF: clear bit15 (0x8000)
6f1b485f mov  d2,d0
6f1b4860 jmp  0x6f350c3b             back to the stock `mov d0,d2` after the call
```
Checked: patched image disassembled at real addresses (listing above matches); rel32: call 0x6F1E60A8-0x6F1B4840,
getter 0x6F1C0401-0x6F1B484E = `b3 bb 00 00`, jmp 0x6F350C3B-0x6F1B4860 = `db c3 19 00`; bne disp 8. Frame: the stub runs in
0x6F350C34's own frame (entered `[d2,d3],12`), the nested call has the stock `[d2],8` form and the getter call saves d2/d3,
so d2 (status) and d3 survive; it ends by returning into 0x6F350C3B. Registers clobbered: d0, d1, a0 (the wrapper's callers
reload them; stock wrapper clobbers d0, d1, d2, d3 itself).

Free space: 0x6F1B4840-0x6F1B4864 is `ff` in stock; clear of the IBIS stub 0x6F1B4800-0x6F1B481D (first 29 B), the SD loader
buffer 0x6F1B4400-0x6F1B4800, the name buffers, the peaking counters (0x6F1B1BF0, 0x6F1B1D40). No `builds/*.json` block-0 op
overlaps block offsets 0x23400-0x23500 (script check over all builds). This edit is independent of the 0x6F1BAF03 stub; keep both:
the boot stub still avoids poking the unit when IS is OFF at boot, the mask makes a later OFF immediate.

Behaviour: OFF at boot: type 0, damage 0, mask has nothing to do. ON at boot on a broken body (check fails, damage 1,
blinking) then OFF in the menu: bit15 masked at the next status read/redraw, icon stops blinking (I that the redraw
follows the setting change: 429 already feeds the icon via 0x6F37E334, and the setter ends with the notify 0x6F3957DD;
U whether the red icon is repainted at once or at the next live-view refresh). OFF to ON: blink returns at once (correct for a
broken body). Healthy body: bit15 never set, no change. Menu code reading status in 0x6F39A5C9 sees mode bits only, unchanged.

## 4. OFF to ON without a restart (not recommended)

After a boot with IS OFF the type is 0 and the BC task never ran the check; the damage flag is 0. To start the stabiliser at
run time one would store type 1 (0x60191E2C) and send BC command 5 (or re-run `bc_init` 0x6F1E5948 and the check 0x6F1E6103).
Risks: command 5 sends request 3 (0x6F1E86AA) after `6103`; with a broken unit the check fails, damage = 1, blink returns and
the unit is driven again (noise, "abnormal noise at power-on" on bodies with a stripped gear). `bc_init` also resets mailboxes
and calls other module inits while the BC task is running (U what that does to a live task); the updater's `NON_STAB` path
depends on type. Needs a camera test with a healthy body first. Verdict: keep OFF to ON = restart (a healthy body that boots
OFF does not stabilise until restart; documented).

## 5. Unknowns

- Icon redraw timing after the menu change (above); which element draws state 4 (blink) not traced.
- Whether any other reader of 0x6F1E60A8 matters: 0x6F217BB5 (status for a record, not traced) still sees damage.
- Senders of BC commands 0-2 not found.
- Tests: no code in this repo changed (notes only), so no mutation/CRAP run applies. Stub bytes need `tools/make.py` expect
  fields (`dd7454e9ff`, 37 x `ff`) and a camera test (broken body, IS ON boot, then OFF; and healthy body regression).

## Independent verification (Opus)

Second reviewer, did not design the edit. Static only, against stock block 0 (sha of the BIN matches `e-p1-v25-ibis.json`;
the scratch `p1.bin` equals block 0 of `firmware/OLY_E_068_1402_0000_0000.BIN`). Nothing built into `builds/`, flashed or committed.

**Verdict: CONFIRMED.** Bytes unchanged; two small corrections to the text above (marked *).

1. **Wrapper 0x6F350C34** (seg A). No prologue of its own: the previous function ends `ret [d2],28` at 0x6F350C31, and the
   wrapper's first instruction is `dd 74 54 e9 ff 80 08` = `call 0x6F1E60A8,[d2],8` (7 B; the `[d2],8` is the *getter's* frame).
   It ends `ret [d2,d3],12`, and all six callers enter it with `call 0x6F350C34,[d2,d3],12` (V). The hook overwrites the first
   5 B with `dc 0c 3c e6 ff` = `jmp 0x6F1B4840` (V, disassembled); `80 08` at 0x6F350C39 becomes dead. A brute-force scan of
   block 0 (every rel8 Bcc, rel16/rel32 call/jmp, and every aligned/unaligned u32) finds **no** reference to 0x6F350C35..0x6F350C3B
   other than the stock fall-through; the only references to 0x6F350C34 are the six rel32 calls (V). Equivalence at 0x6F350C3B:
   stock has d0 = getter status, d2/d3 = wrapper-entry values; the stub arrives with d0 = status (bit 15 possibly cleared),
   d2 = status, d3 unchanged, sp unchanged (jmp/jmp, all nested calls balanced). The stock code from 0x6F350C3B overwrites d1,
   d2, d3 before reading them, so the incoming d2 does not matter (V).
2. **Getter 0x6F1E60A8** (V): low bits = mode {0,1,2,4} from 0x6F1E9319/0x6F1E9322; `|0x4000` if (0x601F3520) != 0 (0x6F1E4EAB),
   *else* `|0x8000` if byte (0x601F3579) != 0. Bits are exclusive; the mask cannot touch 0x4000. "Damage"/"overheat" names are I
   (manual), the bits are V.
   *Callers: **four**, not three: 0x6F1E6365 (rel16, inside `bc_main`'s debug dump: prints "--bc_main--", "state : %d",
   "enableS: %d" through 0x6F1EA5E7), 0x6F214B2A, 0x6F217BB5, 0x6F350C34. No word pointers (V). None of the first three goes
   through the wrapper. Safety path (V): 0x6F214B2A keeps the direct status in d2 (callee-saved across the intermediate calls) and
   sends mailbox 0x222180B8 command 5 at 0x6F214B48 only if status == 0, and command 6 at 0x6F214C0A only if the same d2 == 0;
   0x6F217BB5 compares the direct status with 2 (record field). So the mask cannot cause command 5/6 to a damaged unit.
   Six wrapper callers and their use of bit 15 (V code; "UI" is I from the tables they sit in):
   - 0x6F37E524 (fn): icon state 4 (bit15) / 3 (bit14) / 2 / 0. Used by 0x6F376E58 (thunk in the GUI getter table
     0x6F345EFC), 0x6F3852DE (table 0x6F3460E8; tests only state 3), 0x6F385673 (tests 4/3/2). Display only.
   - 0x6F3846D3 / 0x6F384733 (handlers in the null-terminated handler lists 0x6F4666C8..0x6F46681C): on bit15 write the IS menu
     value mapped 0/1->1, 2->2, 3->4 into byte (156,a2). No other writer of (156,a2) in 0x6F37E000..0x6F386000. With the mask
     and IS OFF, the byte is simply not written, which is exactly what a healthy body with IS OFF produces.
   - 0x6F39A5C9, 0x6F3C894B, 0x6F3C8B04: `and -49153` (clear bits 14/15) before testing == 1. Bit 15 ignored; unaffected.
     (0x6F3C894B/0x6F3C8B04 may call 0x6F350BF6, which posts kind 1/5/6 to a GUI queue via 0x6F34B953, and write 429; the
     decision does not depend on bit 15.)
3. **Stub** (V): assembled independently with `mn10300-elf-as` (opcodes identical; rel fields computed by hand since there is no
   `ld`): call 0x6F1E60A8-0x6F1B4840 = `68 18 03 00`; call 0x6F1C0401-0x6F1B484E = `b3 bb 00 00`; bne disp 8 (0x6F1B4857 ->
   0x6F1B485F); jmp 0x6F350C3B-0x6F1B4860 = `db c3 19 00`; hook 0x6F1B4840-0x6F350C34 = `0c 3c e6 ff`. Disassembled back at real
   addresses in a patched copy: matches the listing in section 3. The settings read is the same 13-byte sequence as the v25 boot
   stub and stock 0x6F34CEEC path (stock UI reads 429 by 0x6F394668 -> 0x6F34CA1E -> ... -> 0x6F1C0401, so the stub sees the
   value the menu just stored). 0x6F1C0401 with a0 = 0: 0x6F1BFB67 lookup (frame `[d2],16`), then 0x6F1C053F (signed byte,
   `retf [],0`), `ret [d2,d3],12`, no locks, no task calls; d2 (status) and d3 survive; a2/a3 untouched.
   *Clobbered: d0, d1, a0 **and a1** (0x6F1BFB67 loads a1); all call-clobbered, and none of the six callers reads a0/a1 after
   the call (V). Extra stack below the wrapper ~28 B (+44 only on the tag-not-found log path), shallower than the stock
   0x6F394668 chain that the same callers run right after (V). If the tag lookup ever failed, 0x6F1C0401 returns 0 and the stub
   masks (fails toward "hide"); 0x3151 is registered at boot before seg A exists (README), so I it never happens at run time.
4. **Space** (V): offsets 0x23420..0x23444 are `ff` in stock; applying all 2.5 IBIS ops plus these two with `tools/make.py`'s own
   `apply()` (scratch, no output to `build/`) gives no expect failure and no byte collision; v25 leaves 0x233FD..0x2341F `ff` between
   the two stubs. No op in any `builds/*.json` writes or `copy`-reads 0x23420..0x23445 or 0x1BF814..0x1BF81B. In the v25 image no
   absolute word (either alias, 0x6F../0xAF..) points into 0x6F1B4820..0x6F1B4880 and the only rel32 into it is the hook. SD loader
   buffer is exactly 2 sectors / 1024 B at 0xAF1B4400 (`loader6.s`), ending at 0x6F1B4800; flag 0xAF1B3920, name/descriptor
   buffers 0x6F1B3930..0x6F1B4208, peaking counters 0x6F1B1BF0/0x6F1B1D40 are all clear. Kernel range 0x6F1A0000..0x6F34A000
   is copied at reset, so the stub is in RAM before seg A (and the wrapper) exists.
   Note for later builds: `E-P1 Fn film looks/README.md` lists 0x6F1B4800..0x6F1B6CF0 as free; 0x6F1B4800..0x6F1B4864 is now taken.
5. **What the mask can hide** (I): only bit 15, only while 429 == 0. A healthy body with IS ON: unaffected (mask off, bit never set).
   Overheat (bit 14): never masked. A body that booted IS ON and later hits a run-time damage (flag 2) while the menu is OFF: the
   blink is hidden until IS is set ON again; the shot path still sees damage and skips commands 5/6 as stock. That is the intended
   trade-off. No BC/hardware state changes.

Final ops (block 0):

| offset | expect | new |
|---|---|---|
| 0x1BF814 | `dd7454e9ff` | `dc0c3ce6ff` |
| 0x23420 | 37 x `ff` | `dd681803008008822c5131900004ddb3bb0000c00ca000c908fce2ff7fffff88dcdbc31900` |

Camera checks: (a) broken body, boot IS ON (blinks), set IS OFF in the menu: blinking stops (note whether at once or at the next
live-view/info refresh), take a shot (no noise from the unit, no hang); set IS ON again: blinking returns. (b) Same body, boot IS OFF:
no icon, unchanged from v25. (c) Healthy body, IS ON: stabilises, icon normal; switch OFF then ON: no blink at any point.
(d) Check the info/Super Control Panel and the IS pop-up for the IS item with IS OFF on the broken body (the (156,a2) field).
(e) Overheat is not testable on demand; nothing to do.
