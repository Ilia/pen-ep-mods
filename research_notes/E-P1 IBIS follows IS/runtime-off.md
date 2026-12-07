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
