# E-P1 1.4: stabiliser follows the IS menu setting (issue #3, ST-02): static study (2026-12-07)

Scope: stock block 0 of `firmware/OLY_E_068_1402_0000_0000.BIN` (runtime = 0x6F191420 + offset). Read-only: nothing built,
flashed or committed. Labels: **V** verified from bytes or disassembly, **I** inferred, **U** unknown.
Scratch: `$SCRATCH/isstub/` (`s.s`, `final.bin`).

## Short answer

1. The 0x2B8FE edit is the immediate of the one-shot boot setter of the "stabiliser type" word. It runs **before** the
   settings are loaded from flash, so a stub in the setter cannot read the IS menu (V order, I load). 
2. The IS menu is **setting id 429, prm tag 0x3151**, 1 signed byte, **0 = OFF, 1/2/3 = I.S. 1/2/3**.
3. Smallest edit that works: **keep the stock setter** (drop the 0x2B8FE edit) and redirect the one call to `bc_init`
   (0x6F1BAF03, after the settings load and before the stabiliser task exists) to a **29-byte stub** that stores type 0 when
   the IS setting is 0 and then tail-jumps to `bc_init`. Edit = 4 bytes (rel32 of that call) + the stub in free space.
4. Run-time OFF to ON needs a restart (I); ON to OFF on a healthy unit is stock (V by construction).
5. Main risk: the hook runs on **both** boot paths (also before the OK-held card-update decision), and with IS OFF the
   card updater takes its stock `NON_STAB` branch (the one v15 already depends on).

## 1. The stabiliser start-up path

| What | Where | Label |
|---|---|---|
| Setter | 0x6F1BCD1D: `80 01` mov 1,d0 / `fc 83 2c 1e 19 60` movhu d0,(0x60191E2C) / `de 00 00` retf. Block-0 offset of the `01` = 0x2B8FE = runtime 0x6F1BCD1E | V |
| Getter | 0x6F1BCD28: `movhu (0x60191E2C),d0` / `retf`. The only writer of 0x60191E2C in the image is the setter (grep of the disassembly: two references, both here) | V |
| Only caller of the setter | 0x6F1BACD9 `call 0x6F1BCD1D,[],0` in the `Usr`/`uS2` init (0x6F1BAC82...), before every task creation | V |
| 8 getter callers | 0x6F1E5E22, 0x6F1E5EE5, 0x6F1E5F36, 0x6F1E61A5, 0x6F1E63BA (stabiliser/BC module), 0x6F1EC133, 0x6F1EC63B (updater), 0x6F65193A (seg B, damage info) | V |
| Type values | `isStab()` 0x6F1E61A5 = (type == 1). Stock sets 1; the edit sets 0. Other values are never produced; every test is `== 1` or `!= 0` (0x6F1E5E2A `cmp 1`, 0x6F1E5EED `cmp 0`) | V |

What type 0 does (V, disassembly):

- `bc_init` 0x6F1E5948 (the BC = stabiliser module's init, called at 0x6F1BAF03): clears `disable` (0x601F3578) and `damage`
  (0x601F3579); `if isStab: call 0x6F29CBA5` (a bare `retf` on the E-P1); then sets up mailboxes and calls the other module
  inits.
- BC task, entry **0x6F1E59AA** (created at 0x6F1BAF22 with entry 0x6F1E59AA): its first act is `0x6F1E6103`. That function
  reads **prm 8177 `prm_bc_disable`** into 0x601F3578, then, only `if isStab && !disable`, sends BC request 1 through
  0x6F1E86AA (the start-up check). A non-zero result is logged (0x6F1E23E9), sets `damage` = 1 (0x601F3579) and calls
  0x6F1E1F90: this is the failure path that ends in the blinking red IS icon (I for the icon, V for the path).
- Every other BC command handler (jump table of the BC task, 0x6F1E5A23...0x6F1E5AAC) is gated on
  `0x6F1E6169` = isStab && !disable && !damage or `0x6F1E614E` = isStab && !disable; with type 0 they return code 0x8211
  (33297, "unavailable", 0x6F1E5E2E) or do nothing.
- Updater: type != 1 takes `[firmup]:NON_STAB` (0x6F1EC182) / `BURE_FUZAI` (0x6F1EC681), as in NOTES.md.
- Note: prm 8177 is a **service** parameter (`bc setprm/getprm`, `prm_bc_disable : %d` string 0x6F2F5257), not the IS menu.
  Its table is at 0x6F2B79DC (16 entries). Do not confuse it with the IS menu setting.

When the setter runs relative to the settings load (V order, I effect):

```
0x6F1BACD9  call setter (type = 1)
0x6F1BAD49  call 0x6F1BFCB3,[],48   prm module init: creates objects, clears tables, then
            the struct {cmd 0, 1,1,1,1} -> 0x6F1C0662 (init + flash load): 0x6F1BFF10  (the function is contiguous
            0x6F1BFCB3..0x6F1BFF16, one ret [],48)
0x6F1BAF03  call 0x6F1E5948,[],4    bc_init
0x6F1BAF22  create task, entry 0x6F1E59AA   (BC task: 0x6F1E6103 start-up check)
0x6F1BB018  call 0x6F1EBB33         card-update decision
```

So at the setter the prm tables are not registered (the lookup 0x6F1BFB67 returns no record and the getter returns 0 for
every tag: 0x6F1C0411 `clr d0`). A stub in the setter reading tag 0x3151 would read 0 = OFF on every unit (I: the load
being synchronous inside 0x6F1BFCB3 is inferred from the contiguous code; U: not run).

## 2. The IS menu setting

| Item | Value | Label |
|---|---|---|
| Setting id | **429** ("IMAGE STABILIZER", GUI text 157 = text 103). Menu lists: screens 1, 3, 4, 23, 39, 40 | V |
| Id to tag table | u32 table at 0x6F3E4850 (entry 264 = 0x9A21 is the PEAKING one): entry 429 at 0x6F3E4F04 = **0x3151** | V |
| Registry | 0x6F2D4A7C: `51 31 01 00 00 00 00 00` (tag, count 1; 1 byte; default byte 00, `prm.txt`) | V |
| Row element | item to element table 0x6F4616D2: 429 -> element 837 (label, value 841, pop-up 838) | V |
| Pop-up rows | element 838: text "OFF" (680) index 0, "I.S. 1" (615) 1, "I.S. 2" (616) 2, "I.S. 3" (682) 3 | V |
| Meaning of 0 | seg A 0x6F37E334 (IS on?) returns 1 only if setting 429 (via 0x6F394668) != 0; so 0 = OFF | V |
| Reading it from kernel code | `mov 0x3151,d0; mov 0,a0; clr d1; call 0x6F1C0401,[d2,d3],12`. Tag low bits 001 + bit 8 set = signed byte (0x6F1C053F: `movbu` + `extb`) | V |
| Available at the setter? | **No** (above). Available at 0x6F1BAF03? **I yes** (after 0x6F1BAD49) | V order / I load |
| Saved by | the settings save 0x6F34CD1E (seg A), flash restore by the prm init above | I |

The default 00 is OFF. If the flash restore fails the stub sees OFF: the failure direction is "stabiliser not started".

## 3. The edit

Remove the stock edit `0x2B8FE 01 -> 00` from the build (the setter keeps `mov 1,d0`), and add two ops:

| Op | Block-0 offset | Runtime | Stock | New |
|---|---|---|---|---|
| hook | **0x29AE4** | 0x6F1BAF04 (rel32 of `call 0x6F1E5948,[],4` at 0x6F1BAF03: `dd 45 aa 02 00`) | `45 aa 02 00` | `fd 98 ff ff` (= 0x6F1B4800 - 0x6F1BAF03) |
| stub | **0x233E0** | 0x6F1B4800..0x6F1B481C (29 B) | 29 x `ff` | below |

Stub bytes (V: assembled in scratch with `mn10300-elf-as`, rel32 patched, disassembled back):

```
2c 51 31 90 00 04 dd fb bb 00 00 c0 0c a0 00 c9 09 00 fc 83 2c 1e 19 60 dc 30 11 03 00
```
```
6f1b4800: mov  0x3151,d0                 2c 51 31
6f1b4803: mov  0,a0                      90 00
6f1b4805: clr  d1                        04
6f1b4806: call 0x6f1c0401,[d2,d3],12    dd fb bb 00 00 c0 0c   (settings getter; the call form of all 1,398 stock calls)
6f1b480d: cmp  0,d0                      a0 00
6f1b480f: bne  0x6f1b4818                c9 09
6f1b4811: clr  d0                        00
6f1b4812: movhu d0,(0x60191e2c)          fc 83 2c 1e 19 60   (the setter's own store, type = 0)
6f1b4818: jmp  0x6f1e5948                dc 30 11 03 00   (tail jump to bc_init, which does ret [],4)
```

Checked: call rel32 = 0x6F1C0401 - 0x6F1B4806 = 0x0000BBFB; jmp rel32 = 0x6F1E5948 - 0x6F1B4818 = 0x00031130; bne disp = 0x6F1B4818 - 0x6F1B480F = 9. `final.bin` = `2c5131900004ddfbbb0000c00ca000c90900fc832c1e1960dc30110300`, disassembled back to the lines above.

Frame and registers (V, MN10300 rules of `code-space-hooks.md`): the stub is entered through a `call ...,[],4`, so it must
leave through a `ret [],4`; it does so by `jmp` to `bc_init`, whose own end is `ret [],4` (0x6F1E59A4). It clobbers only d0,
d1, a0 (scratch; the caller saves none: list `[]`), the nested getter call saves/restores d2, d3 itself (list `[d2,d3]`,
frame 12 >= 8 as at every stock site), no `retf` after a nested call, mdr untouched (the return address of the outer
`call` is on the stack because its frame is 4, not 0).

Free space and conflicts (V): 0x6F1B4800..0x6F1B6CF0 is 9,456 bytes of `ff` in the stock file; no `builds/*.json` op overlaps
block-0 offsets 0x233E0..0x258D0, and none touches 0x29AE0..0x29AE8 (checked over all builds). e-p1-v24 uses 0x6F1B3000..0x6F1B4208 and its stage stubs lie at
0x6F1B1xxx..0x6F1B2xxx, so the slot is free there too. The kernel range is copied at reset on both paths (NOTES, code-space-hooks.md).

Why not the other places:
- Setter: settings not loaded (above).
- Getter 0x6F1BCD28 (make it return `type && IS != 0`): also affects the updater (0x6F1EC133, 0x6F1EC63B) at every call,
  and in `retf [],0` form it has no frame to call from. Rejected.
- Seg A/B hooks: run after the BC task has started, too late to skip the start-up check.

## 4. Run-time switching (I)

- The type is decided once per boot. ON to OFF in the menu on a unit that booted with IS ON: type stays 1, stock handlers
  run, stock behaviour (a broken unit blinks, as stock). A healthy unit is stock.
- OFF to ON after a boot with IS OFF: type is 0; every BC handler returns 0x8211 or does nothing (gates above), the BC
  task did not start. **A restart is needed** (I). I did not find the IS menu's change handler: seg A reads setting 429 by
  id (0x6F394668/0x6F3946E0, 21 sites around 0x6F37E353, 0x6F382F34, 0x6F3846E6, 0x6F3C8760...) and the BC task has a
  command 4 (0x6F1E5C9F, re-runs 0x6F1E6103) but the sender was not traced (U). A hook that re-evaluated the type live
  would have to also re-run the start-up; not attempted.
- The IS icon with type 0: the camera-tested v15 shows "IS OFF" at start-up and no blinking icon with the menu left at
  whatever value (their report, NOTES.md). With the stub the OFF case is the same state (type 0 before the BC task).

## 5. Risks

- **Both paths (V).** `bc_init` runs before the card-update decision 0x6F1BB018, so the stub is on the recovery path. It is
  29 bytes with the shape of the camera-proven stubs (same getter call form); a stub bug could stop the boot with no card
  recovery. Check the bytes with `tools/make.py` expect fields, as for the other stubs.
- **Updater with IS OFF.** With type 0 the stock updater takes `NON_STAB` (skips its stabiliser step). v15 proves the camera
  accepts a modified file from stock; the way back from a type-0 boot is "untested anywhere" (NOTES.md). With IS ON the
  update path is fully stock.
- **Window with type 1.** Between 0x6F1BACD9 and the stub the type is 1; any early task that queries it sees 1 (reads only; the
  BC task is created after, 0x6F1BAF22). U whether any earlier task acts on it.
- **Broken unit, IS ON:** stock behaviour (blinking), by design; a unit whose menu is unreachable cannot be changed
  back: only the stock/old build via card.
- **Failure of the settings restore** reads OFF (default 00): stabiliser not started; not unsafe.
- Unknown: the synchronous flash restore (I); whether other modules or tasks in the window act on type 1 (U); the IS
  menu-change sender (U); the 0x6F65193A (seg B, damage info) consumer shows the type in a debug/damage bitfield only
  (V: it ORs `type << 4` into a byte).

## Verification summary

- 0x2B8FE = 0x6F1BCD1E, byte `01` in `80 01` (V, `xxd`). Setter called once, 0x6F1BACD9 (V). Getter 8 callers (V).
- Hook site 0x6F1BAF03 `dd 45 aa 02 00` -> 0x6F1E5948 (V); rel32 field = block-0 offset 0x29AE4.
- 0x6F1BAD49 (prm init) after 0x6F1BACD9 (setter), before 0x6F1BAF03 (V). Function 0x6F1BFCB3..0x6F1BFF16 has one `ret`.
- IS: id 429 -> 0x3151 at 0x6F3E4F04, element 837, pop-up 838 values 0..3 (V).

## Independent verification (Opus)

Second, independent pass (2026-12-07) against the stock block-0 image used above, with a fresh full disassembly
(`objdump -D ... --adjust-vma=0x6F191420`), a fresh assembly of the stub, and the rel32s patched into a copy of the image
and disassembled at their real addresses. Nothing built, flashed or committed. Scratch: `$SCRATCH/ver/`.

**Verdict: CONFIRMED.** The bytes, offsets, rel32s and targets are right, and the frame is right. No byte of the edit
changes. Three points in the notes above are upgraded (I/U to V), and two risks are added (below).

| # | Claim | Result |
|---|---|---|
| 1 | Setter 0x6F1BCD1D `80 01 fc 83 2c 1e 19 60 de 00 00`; getter 0x6F1BCD28 `movhu (0x60191E2C),d0; retf` | V. A raw byte search for `2c 1e 19 60` finds only these two. No other code uses 0x60191E2C, by absolute address or by pointer (no `mov 0x60191Exx,An`). No aligned word in the image points to the setter, the getter or `bc_init`. There is one caller of the setter (0x6F1BACD9) and 8 getter callers, the same 8 as above. Every getter caller tests `==1` or `!=0`, except 0x6F1E63BA (debug print `"sc_get_stabtype: %d"`, string 0x6F2F5242) and 0x6F65193A (`type<<4 & 16` into a byte) |
| 2 | Order: setter 0x6F1BACD9, prm init 0x6F1BAD49, hook 0x6F1BAF03, BC task create 0x6F1BAF22 (a0 = 0x6F1E59AA, prio a1 = 10), decision 0x6F1BB018 | V, all in one straight-line function, with no branches between 0x6F1BAC82 and 0x6F1BB018. **The load is synchronous (upgraded to V static).** 0x6F1BFCB3 builds `{cmd 0, 1,1,1,1}`, then 0x6F1C0662, then 0x6F1C0699, which calls the four object loads directly. The object that holds 0x3151 is 0x601E5964: def table 0x6F2D4974 (69 entries), 0x3151 at entry 32 = 0x6F2D4A7C. It is loaded by 0x6F1C0776, then 0x6F1BED14, then the word-copy loop 0x6F1BEF57, from memory-mapped flash 0xAFFDA000. 0x6F1BFA85 then registers the objects into the lookup table 0x60192114 that 0x6F1BFB67 searches. All of these are direct calls. There is no message, no task and no wait. Nothing between 0x6F1BAD4E and 0x6F1BAEFC touches the prm module |
| 3 | IS = id 429, tag 0x3151, signed byte, 0 = OFF; read as `mov 0x3151,d0; mov 0,a0; clr d1; call 0x6F1C0401,[d2,d3],12` | V. Stock reads id 429 this way: 0x6F394668 (class 2), then 0x6F34CA1E, then 0x6F34CB25 / 0x6F34CBAE. These look up the u32 table 0x6F3E4850, entry 429 at 0x6F3E4F04 = `0x00003151`, so tag 0x3151 and index 0. Then 0x6F34CEEC calls `0x6F1C0401(d0=tag, d1=index, a0=0)`. That is exactly the stub's call. The stub's 13-byte read sequence has the same shape, byte for byte, as the stock read of prm 8177 in the BC task (0x6F1E6104: `2c f1 1f 90 00 04 dd .. .. .. .. c0 0c`). All 1,398 calls to 0x6F1C0401 use `[d2,d3],12`. In 0x6F1C053F, tag bit 8 = 1 and low bits = 001 give `movbu`+`extb`, a signed byte. 0 = OFF is corroborated by 0x6F37E334. I did not re-derive the pop-up text rows (OFF / I.S. 1-3) |
| 4 | Frame and registers | V. Site 0x6F1BAF03 = `dd 45 aa 02 00 00 04` = `call 0x6F1E5948,[],4`. `bc_init` takes no register arguments: its first instruction is `clr d0`, and it never reads `(n,sp)` above its frame. It has a single exit, `ret [],4` at 0x6F1E59A4, and no `retf`, so the `mdr` that the nested getter call clobbers is never used. Stack walk: the hooked call puts the return address at (S) and leaves sp' = S-4. The stub's getter call writes its own return address at (sp'), which is the stub's 4-byte frame and harmless, and pushes d2,d3 below. The getter (0x6F1C0401, then 0x6F1BFB67 / 0x6F1C053F) takes only register arguments and reads nothing above its frame. `jmp` enters `bc_init` with sp', and its `ret [],4` returns to 0x6F1BAF0A with sp = S. The stub clobbers d0, d1, a0, a1 and mdr. The caller reloads d0/d1/a0/a1 before using them (0x6F1BAF0A...), and stock `bc_init` clobbers them anyway. a2 and a3 are untouched |
| 4b | Stub bytes | V. Assembled independently with `mn10300-elf-as`; rel32s patched by hand: call 0x6F1C0401-0x6F1B4806 = `fb bb 00 00`, bne +9, jmp 0x6F1E5948-0x6F1B4818 = `30 11 03 00`. The result is identical to `2c5131900004ddfbbb0000c00ca000c90900fc832c1e1960dc30110300` (29 B). Patched image disassembles to `6f1baf03: call 0x6f1b4800,[],4` and to the stub listing above. Hook rel32 0x6F1B4800-0x6F1BAF03 = `fd 98 ff ff` at block offset 0x29AE4 (stock `45 aa 02 00`) |
| 5 | Slot 0x6F1B4800 free and in the reset copy | V. The reset copy at 0x6F1915BC copies `0xAF1A0000`, length 0x1AA000, so 0x6F1A0000-0x6F34A000 holds the stub, the hook site, `bc_init` and the getter. The stock bytes are all `ff` (the run is 0x6F1B19EF-0x6F1BA000; the usable slot stops at 0x6F1B6CF0 because of the alias references in code-space-hooks.md). No aligned word on any 0x?F alias points into 0x6F1B4700-0x6F1B4900. No op in any `builds/*.json` overlaps block offsets 0x233E0-0x233FC or 0x29AE3-0x29AE9. e-p1-v24's highest op in this area ends at 0x6F1B4208. Every E-P1 build carries the 0x2B8FE op, which must be dropped |
| 6 | Hook after the update decision instead? | **Not possible here.** The BC task is created at 0x6F1BAF22, **before** the decision at 0x6F1BB018, so no hook on the normal-only path (after 0x6F1BB018, for example the 0x6F1BB0EA start hook) can run before the task's start-up check (0x6F1E59AA, then 0x6F1E6103). At best it would race with that task. The BC task is created on both paths, so its own code is no help either. 0x6F1BAF03 is the right place. The cost is that the stub runs on the recovery path. That cost is small: the stub is straight-line code, its only call is the stock getter in the stock form, and the tables it reads are already registered. If the tag were missing, the getter would log through 0x6F1E23E9 and return 0, giving type 0, which is v15's state. A wrong byte, though, bricks card recovery. Before flashing, run `tools/make.py` with `expect` set to `45aa0200` and 29×`ff`, and use the emulator if one is available |
| 7 | Type 0 and its dependants | V. Same set as above. Between 0x6F1BACD9 and the stub, type = 1, **which is the stock value**, so that window behaves exactly like stock. This closes the "U whether any earlier task acts on it" above. The isStab helpers 0x6F1E61A5, 0x6F1E614E and 0x6F1E6169 are called only from inside the BC module (0x6F1E59xx-0x6F1E63xx). After the stub with IS OFF, the state is identical to v15/v24 (camera-proven) |

New points (not in the notes above):

- **Card update on a broken unit with IS ON.** The stub also runs on the update path, so the updater now follows the
  menu. With type 1, 0x6F1EC133 and 0x6F1EC63B run the stabiliser-firmware step (0x6F1EC986 / 0x6F1ECA99). If it fails,
  the updater reports the error (0x6F1BBE51) and calls 0x6F1BA0AF(3,4) instead of taking `NON_STAB` (V branch; I: that the
  update then aborts). On a unit with a dead stabiliser, set **IS OFF before any card update** (including the way back to
  stock). Until now every build forced type 0, so `NON_STAB` was always taken. Put this in the user notes.
- **Raw value vs menu value.** The stub reads the raw stored prm. Seg A's reader 0x6F394668 can pass the value through a
  per-setting override function (record +20 from 0x6F39555A). Whether IS has one (for example in movie mode) is U. The
  user's stored choice is what matters here, so the raw read is the right one.
- The registry default for 0x3151 is 0 (OFF). Whether a settings reset or the factory flash image sets IS ON is U.
  Either way, a failed load reads OFF, and the stabiliser is not started.

Corrected edit: **none needed**, apply it as written. Drop block-0 0x2B8FE `01->00`, and add
0x29AE4 `45aa0200 -> fd98ffff` and 0x233E0 29×`ff` -> `2c5131900004ddfbbb0000c00ca000c90900fc832c1e1960dc30110300`.
