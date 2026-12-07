# E-P1 Fn film looks, option C: a dedicated one-row menu for Fn (issue #18, owner findings 2026-12-07), design for candidate 3

Static design on top of `builds/e-p1-v25-rc2.json` (fw 1.4, block 0, runtime 0x6F191420 + offset). Nothing built into `builds/`, flashed or committed.
**V** = read from bytes/disassembly, **I** = inferred, **U** = unknown (camera). Builder, assembler sources, nav test and outputs (scratch, not in the repo):
`$SCRATCH/fnc/` with `$SCRATCH` = `/private/tmp/claude-501/-Users-ilia-Source-shuttertime-marketing/5869423d-1ecb-4f20-98bf-3f8149e0a18a/scratchpad`:
`build.py` (writes `ops_rc3.json`, the full 176-op list for candidate 3, and `b0_rc3.bin`), `asm/rc3.s` (R + SUB), `asm/is.s` (IS blink stub), `test_nav.py`,
`mk.py` (applies an op list with `tools/make.apply` + `make.verify`). `ops_rc3.json` passes `make.apply`/`make.verify` (22,542 changed bytes, no failures),
every stock byte asserted (`expect` / `expect_sha256`); patched file sha256 `1f664fa7a6aee3bcac23e97beec8db53ed80357678d9ecafc1c21861e4cc92a4`.

## Finding 2a: why Live Control is broken after an Fn session (V from bytes, class value I)

Live Control remembers its row in settings **387, 430 and 391**, but different code reads and writes different ones:

| Code | Reads / writes | Settings |
|---|---|---|
| `0x6F3E3A28` (push-time init of the Live Control screen, group 0x851) | reads `0x6F394668(430)`, maps it (`0x6F3E33EA`), looks it up in the screen's item->state list (p3, `0x6F3928D3`; **65535 = not in the list -> default `0x6F39B6D2(430)`**), goes to that state `0x6F391D1F`, writes `430 := item` (`0x6F3946E0`) | **430 only** |
| up/down handler `0x6F3E346A` | writes both | 430 and 387 |
| `0x6F3B823A` REMGET / `0x6F3B8274` REMSET (open handler `0x6F3E33C1`, `0x6F3E3413`; option B's J and SUB) | pick **one** by `setting 412 & 15`: 3 -> 391, 5 -> 430, else 387 | one of the three |

Option B (rc2) put 174 in the item->state list (`{174,13}`) and kept the group count at 12 outside the session. The Fn session's open handler wrote 174 with REMSET into
the setting chosen by class 412 *inside* Live Control (class 5 -> 430, I: the open path 0x6F3B8B26/0x6F3B8CE8 reads 430 for group 0x851). SUB then read and restored
through REMGET *outside* Live Control, where the class selects a different setting (387), unchanged and not 174, so the restore was skipped (`bne rest`) and **430 stayed 174**.
Next OK press: `0x6F3E3A28` reads 430 = 174, finds `{174,13}` in the p3 list of rc2, and goes to state 13 while the group count is 12 = no 13th cell, so the right column
is empty and the page arrows show (3 pages by row), and the strip/pop-up draw the PICTURE MODE item: exactly the owner's photo. Stock cannot do this: its p3 list has no 174, so a stray
174 is rejected and the default row is used. (U: the value of 412 & 15 at SUB time; the symptom needs it to differ from the class inside Live Control. Both J and SUB used REMGET, so
they were consistent with each other and wrong together.)

The brief "full Live Control" (V code order, I drawing): the push-time init above goes to the *remembered* row first (stock layout, 13/12 rows), and only the state-0 open event
(J, option B) then jumped to row 13. With option C the push-time lookup already lands on the only row.

## Option C design

The Fn press shows its own Live Control screen: one group, one item (174), one state. Normal Live Control is **byte-identical to stock** again (the 13-state table, the 13-item
copies, H and J are gone; `test_nav.py` asserts equality of descriptor 39, template, group, items, flags, 13 states, state map, p3 with stock).

New data (1,128 B at 0x6F332600, all 0xFF in stock and v25): items `{174}` (a 0 pad u16 before it), flags `{1}`, group record `{0x851, items, 1, flags}`, a 48-byte copy of the stock template
with +0 -> the Fn group and +40 -> the Fn state map `{0x10000, 0x10100}`, 2 states (state 0 = stock open entry with target row 1 and the **stock handler 0x6F3E33C1**; state 1 = the stock
generic row, up/down `{0xFFFF, no handler}` (no transition), left/right self with the stock handlers 0x6F3E355D / 0x6F3E34E8, OK/back unchanged), p3 `{0x851,0},{174,1},2000`.
Kept from option B (never reached by the stock screen): sub-op 103 item->element table + `{174,4003}`, 4645/4648 lists + 174, elements 4003 and 593 (PICTURE MODE cell, strip and names).
Pointer edits: only those four plus the three kept count edits.

R + SUB (400 B at 0x6F1B4900, hook 0x6F3B7A67 -> jmp 0x6F1B4900 as in option B; gates unchanged: ctx singleton, top table 0x6F4B18A0, Fn = 174, 65 = 0, 168 = 0, 174 not greyed, default shooting table).
After the gates SUB:
1. saves 387, 391, 430 (raw getter 0x6F34CA1E) and the current-item word 0x60244C16;
2. writes **174 into all three** (0x6F39524F, the setter REMSET and 0x6F3946E0 end in) so that whichever one the open path reads gives 174, which the Fn p3 maps to row 1 and the stock open handler goes to;
3. writes four words of descriptor 39 (0x6F477C54): state count 13 -> 2, template -> Fn template, state table -> Fn table, p3 -> Fn p3;
4. `calls 0x6F3C6DC7` (the stock OK handler, as option B);
5. writes the four stock words back (constants, asserted equal to stock by the builder), restores 387, 391, 430 and 0x60244C16.
Every exit of Live Control (OK, back, half-press, MENU, 8 s timer, mode change) returns through that call (it is a blocking modal, V as option B), so steps 5 always run. A power cut inside the session
is also safe: the swapped words live in RAM (segment A is re-copied from flash at boot); the three settings may stay 174, which the stock p3 rejects (default row) and which the other classes treat the same way (I).
**The camera of the owner may already hold 430 = 174 from rc2: rc3 self-heals at the first OK press (stock p3 rejects it).**

Not changed: the group count is no longer touched (12 always in the stock group; the Fn group has its own count 1), no `0x6F4775B4` write.

Checks (`python3 -I fnc/test_nav.py`): stock data identical; stock p3 gives 65535 for 174 and a row for each of the 12 stock items; Fn open event -> state 1; remembered 174 -> row 1; up/down stay; left/right stock handlers; a stray stock item never selects a row in the Fn menu.

## Finding 1: IS OFF -> ON after a boot with IS OFF should blink (stub 0x6F1B4840, now 60 B, hook 0x6F350C34 unchanged)

```
6f1b4840 call 0x6f1e60a8,[d2],8 ; mov d0,d2 ; mov 12625,d0 ; mov 0,a0 ; clr d1 ; call 0x6f1c0401,[d2,d3],12     (as before: status, raw IS value)
6f1b4855 cmp 0,d0 ; bne on
6f1b4859 and -32769,d2 ; bra fin                    IS OFF: clear bit 15 (as before)
on:      movhu (0x60191e2c),d0 ; cmp 0,d0 ; bne fin  stabiliser started (type != 0): leave the status alone
         mov d2,d0 ; and 0x4000,d0 ; bne fin         overheat (bit 14, steady red) wins
         or 0x8000,d2                                not started this boot: blink
fin:     mov d2,d0 ; jmp 0x6f350c3b
```
bytes: `dd681803008008822c5131900004ddb3bb0000c00ca000c90afce2ff7fffffca17fcac2c1e1960a000c90d88fae00040c906fae6008088dcc4c31900` (60 B, ends 0x6F1B487B; 0x6F1B487C-0x6F1B48FF stay 0xFF).
Type 0x60191E2C: set to 1 by 0x6F1BCD1D (boot), cleared to 0 by the IBIS boot stub 0x6F1B4800 when IS is OFF (V); so type 0 = "not started this boot". `or imm16` zero-extends (assembler picks imm32 for -32768).
UI only: the shot path reads 0x6F1E60A8 directly and still sees no damage. The two writers of (156,a2) (0x6F3846D3/0x6F384733) then store the IS menu value for the blinking icon (V code). U: icon repaint timing on the menu change.

## Camera checks (priority order)

1. P, live view, Fn = PICTURE MODE: press and release Fn: one PICTURE MODE row (icon in the first slot, no page arrows), strip with the picture modes and film looks, names above; no full Live Control first. If the screen is empty or the first slot is wrong, element placement for a one-item page (U).
2. ◀ ▶ change the look; ▲ ▼ do nothing (U: the engine treats target 0xFFFF with no handler as "ignore"; fallback: target 0x200001 with handler 0).
3. Leave with OK / half-press / MENU / 8 s: live view. Then OK: stock Live Control, opens on the row remembered before the Fn session (or on the default row after rc2's 430 = 174). Repeat Fn then OK several times.
4. Fn in A, S, M; nothing in iAUTO/ART/SCN/movie; Fn inside any screen: nothing.
5. IS OFF at boot, then menu IS = I.S.1/2/3: the icon blinks; back to OFF: no blink; IS ON at boot: no blink, stabilises.

Mutation testing and CRAP do not apply (no repository code changed; firmware bytes and scratch builder).

## Independent verification (Opus)

Verdict: **CONFIRMED WITH CHANGES**. The changes are to this note only: the bytes are unchanged. Final op list: `$SCRATCH/fnc/ops_rc3.json`, sha256 `fc9276d6…4d14`, 176 ops.
It passes `make.apply`/`make.verify` from the stock file, gives the same block 0 as `b0_rc3.bin`, and the patched file sha256 is `1f664fa7…92a4`. The rc2->rc3 diff touches only 0x6F1B4858-87B, 0x6F1B4900-A8F,
0x6F332600-D27 and the pointer/count words listed above. Checks: `fnc/test_nav.py` PASS, plus `$SCRATCH/fnc-opus/test_nav_opus.py` PASS. Three mutant images (restore count 14, IS `or` dropped, Fn ▲ target 1) are each caught. `fnc-opus/verify_ops.py` and `fnc-opus/cmp_elems.py` show that elements 4003/593 and the three 174-lists are equal to rc2's, with pointers followed.

Corrections:
1. **Root cause: how 430 became 174 (I, not as written above).** REMGET and REMSET take the same `412 & 15` inside and outside the session. Nothing in the session writes 412, except the dial path of 0x6F3B8B26 (0x6F3B8C7E). So rc2's save and restore through REMGET agreed with J's REMSET.
   The unconditional writer is the ▲▼ handler **0x6F3E346A**: it writes **430** (0x6F3E34C1) and **387** (0x6F3E34CC) to the item it lands on. In rc2 the cursor entered row 13 through ▼ on row 12, ▲ on row 1, and WB ▲, which skips the hidden row 1 by re-dispatch (return 4 does not undo the move). Each time, both settings became 174, and rc2 restored only one of them (387 in P). Whether the owner pressed ▲▼ is U.
   The state-13 screen (V from the data: count 12, smap 0x10D00 gives page 3 and items[12] = 174) needs a reader of 430 with no 174 guard. There are two: 0x6F3E3A28, the tail of push 0x6F3E38B4, which only 0x6F3B8B26 calls, and 0x6F3E3B91, through 0x6F3B8CE8 for class 5. The first, modal Live Control run (0x6F3E1A6D, called from 0x6F3B86BB) reads only REMGET, in its open handler. Option C restores all three settings raw, plus 0x60244C16, whichever code wrote them, so the fix stands either way.
2. The pad u16 before the Fn item is not used. At state 0, 0x6F391BAF computes `exthu(0 - 1) * 2`, which is items + 0x1FFFE, not items[-1]. Stock reads the same way, and nothing uses the value, because state 0 always leaves before 0x6F391BAF.
3. Self-heal: Live Control's p3 rejects 174. 0x6F3E33C1 then stays on the open target, state 2 = WB, and REMSET(12) heals; 0x6F3E3A28 and 0x6F3E3B91 fall back to the default. **The SCP p3 (descriptor 23, group 412 key 2) contains 174**, so a stray 387 = 174 (after a power cut during a session) opens the SCP on PICTURE MODE. That is a real row and does no harm.
4. With dial functions 268/269 customised (not 255), a dial step in the Fn row walks p3 (0x6F39275C/0x6F392665) and stays on row 1. No state pair targets row 1, so the engine calls the default handler 0x6F392203 (0x6F392245(174): greyed check). I expect that to be harmless.

Confirmed (V):
* The descriptor table 0x6F4778AC is read only through 0x6F392900 (by id), and group 0x851 maps to 39 only with key 0. Key 1 (setting 65 != 0) maps to descriptor 40, which is untouched, and SUB gates on 65 == 0.
* The callers that resolve 39 are the two pushes (0x6F3E1ACC, 0x6F3E3929) and 0x6F3E3BE2. All run inside the OK handler. Each push copies the template, state count, p3/p4 and state-table pointer into per-level RAM (0x602448CC/9BC/9D0/9E4), and the engine keeps its own state-table pointer. Drawing, timers and the dial path use those copies, so restoring after `calls 0x6F3C6DC7` is safe.
* No code refers to the stock group, items, flags, template, state table or p3 by absolute address.
* From the first descriptor store to the last restore, SUB is one straight line with no branch. The restore words equal stock `{13, 0x6F4775BC, 0x6F4772A4, 0x6F4775F0}`. The saves and restores pair up as 387/(4), 391/(8), 430/(12) and 0x60244C16/(16), all inside the 24 bytes of locals.
* The callees (GETRAW, GETDISP, GREY, SET, PTAB, OKH) never touch the caller's frame.
* Engine (0x6F3912AF-0x6F391338): a pair target is taken as a u16. 0xFFFF means no state change, and handler 0 is not called (it returns 0, so the engine keeps waiting). Stock state 0 already uses that encoding. Only handler return 5 undoes a move.
* The grey-flag array (0x6F392314, allocated with the state count) is indexed by p3 state, and the Fn p3 has states {0, 1}, both below the count of 2. Descriptor word 4 (p4 0x6F4775EC) stays stock: an empty `{2000}` list.
* IS stub: the bytes match. It keeps d2 and d3 across calls (`call …,[d2,d3]`), and d0/d1/a0 are caller-saved at the hook. 0x60191E2C is a u16, written only by 0x6F1BCD1D (single caller, 0x6F1BACD9, at boot) and by the boot stub 0x6F1B4800-81C, which does not overlap the IS stub.
* Placement: block 0 holds no other reference into 0x6F1B4840-0x6F1B4A8F. The SD-loader references end at 0xAF1B46C2 and the name buffers at 0xAF1B42D8.

Camera checks (priority order): the five above, plus:
(2b) Turn either dial in the Fn row, also with a custom dial function: nothing should change.
(3b) In P, after an Fn session, press OK, then ▲ from WB and ▼ from the last row: the cursor wraps and skips the hidden row as stock does.
(3c) INFO/SCP toggle inside the Fn row: on exit, OK shows stock Live Control.
