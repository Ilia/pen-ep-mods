# E-P1 2.6: focus mode MF behaves as FACE DETECT OFF (issue #120, `e-p1-v26-fdmf`)

Static research and build, 2026-12-08, fw 1.4 (E068), block 0 base 0x6F191420. Labels: **V** verified from bytes or disassembly, **I** inferred, **U** unknown (camera).
Nothing here has run on a camera. Build: `python3 -I tools/make.py builds/e-p1-v26-fdmf.json` (not pinned).

## Short answer

FACE DETECT is **setting 362, prm 0x9111** (1 B, 0 / 1; V). The face engine and the face task are started only through one predicate, **0x6F2116D3**, which reads
the value with the settings getter 0x6F1C0401. The patch makes that read (and three exposure-packet reads of the same value) return 0 while the focus mode copy
**0x601F79A5 == 1 (MF)**. No new stored byte is written, so the menu value cannot change. The patch is a 25-byte stub plus four retargeted `call` displacements. No hook
into live code, no RAM, no element, no text, no new setting.

## Findings

| Fact | Evidence | Label |
|---|---|---|
| FACE DETECT is setting 362: menu element 721 `{8,43 bind 362}`, label `{8,45, GUI 161}` (" FACE DETECT", text 105); info table 0x6F3E4850 + 4 x 362 = prm **0x9111** | element table 0x6F45AA0C, `tools` text-table walk (GUI = text + 56); table read like 0x6F34CB25 | V |
| Focus mode: prm **0xC021**, 0 S-AF, 1 MF, 2 C-AF; TakeFcs copy at **0x601F79A5** (struct 0x601F79A4 +1), refreshed at TakeFcs mode_start 0x6F20C80A (`get(0xC021)` -> +1, 0x6F20C83F-0x6F20C84F). S-AF+MF is prm 0x8DE1 = 1 with 0xC021 = 0, copied to +2: the copy at +1 is **0** there, so S-AF+MF stays stock | `research_notes/E-P1 focus peaking/focus-af.md` Q1; v25 peaking already tests this byte | V |
| `mov 37137,d0` (prm 0x9111) occurs 8 times in code (a whole-file byte scan finds one more hit, 0x6F62F86C, which is data) | scan + disassembly | V |
| **0x6F2116D3(a0 = ctx)** = (prm 0x9111 == 1) && ctx+6 != 1. Callers: 0x6F2108DD (starts the face engine: message **type 1** to queue 0x22608CA5), 0x6F2116F8 inside **0x6F2116F7** (the draw predicate; sends message **type 6**), 0x6F210C7C, 0x6F2112CC and 0x6F211362 (the last two also call the face-engine API 0x6F56B22A / 0x6F56B1C2), 0x6F211E11 (function 0x6F211E0B, called from 0x6F219CA3 and 0x6F21A453) | disassembly of 0x6F2106C3 (TakeFcs cycle start, `ret [..],116`) and 0x6F2112xx | V |
| The senders post to queue id 0x22608CA5 (the receive queue of the face engine task, 0x6F56BA85) with d1 = 1, 6, 7, 2 (0x6F2108E8, 0x6F210910, 0x6F2109AF, 0x6F2109D9). In the task's dispatcher (0x6F56AEE1) message 6 sets the face task command byte 0x60266768 = 1 (0x6F56B73F) and 7 sets 0 (0x6F56B74A) (I that d1 is that message type). The task (0x6F56B6F5) draws only while the command is 1, and sets the plane owner byte **0x60266769 = 0** after its first draw. That byte is the "face task owns the plane" test of peaking, zebra and the stage-0 overlay | `E-P1 focus peaking/overlay.md` Q3, disassembly 0x6F56AEE1-0x6F56B033, 0x6F56B6F5-0x6F56B74A | V (the type link I) |
| The stop messages (types 7 and 2) are sent from the cycle end (0x6F21095E ff.) from state bits 0x80000 / 0x40000 in the TakeFcs state word, **not** from the predicate: so a switch to MF stops a running face task and a restart is decided by 0x6F2116D3 again | 0x6F2109A1-0x6F2109EE | V |
| Other readers of prm 0x9111: 0x6F20BEB3 (AF face-priority predicate, called from the AF code 0x6F20A91E...0x6F20BF43), 0x6F20EB53 (face-priority AF start: calls the face API 0x6F56B05B), 0x6F20F02B (AF request packet), 0x6F56E4BA (message 0x1003 record copy, loops over the face engine's count) -> **kept stock** (AF only, no AF runs in MF; the last one reads the engine's own results) | disassembly | V reads, I "no effect in MF" |
| Exposure packet fills 0x6F219B36, 0x6F235A4C (field +83 = face detect) and 0x6F2530C2 (byte 14) copy the value into packets for the exposure task, which keeps `face_data.num` of the last engine run: with the engine stopped but the value still 1 it could keep weighting a stale face | strings "mode_face_scan", "return 1 (face Off)", "return 1 (face zero)" at 0x6F309A3C... | I (stale data) |
| The FACE DETECT menu row / value display reads the setting through the info getter 0x6F34CA1E -> 0x6F34CEEC (`call 0x6F1C0401` at **0x6F34CEEE**), which is **not** patched: the menu shows and stores the real value | disassembly | V |
| Fn button value 362 ("Fn FACE DETECT") is a **key action** (event 0x02000113), not a read of the setting; it reaches the setter, not these sites | `E-P1 Fn film looks/README.md` | V |
| Re-evaluation when the focus mode changes in live view: the focus-mode copy is refreshed in mode_start, whose follow-on (0x6F20ED53, arg 256) and the cycle-start calls 0x6F21051F / 0x6F21062F / 0x6F2106B8 re-run the predicate. Whether a Live Control / menu change of S-AF <-> MF in live view goes through mode_end + mode_start (so boxes stop and return at once) is **not** established | partial | **U** (test rows 3 and 4) |
| iAUTO: how iAUTO turns the face engine on (it may not use prm 0x9111 at all) and whether MF is possible there | not traced | **U** (test row 10) |

## What the patch does

`fdget` (fdget.S, 25 B at 0x6F32E3D0, 0xFF in stock, unreferenced, unclaimed) is entered by the same `call ...,[d2,d3],12` as the getter, so its frame is the getter's:

```
movbu (0x601f79a5),d0 ; cmp 1,d0 ; beq MF
mov 37137,d0 ; jmp 0x6F1C0401          ; any other mode: the stock getter, same a0 / d1, its own ret returns to the site
MF: clr d0 ; ret [d2,d3],12            ; MF: 0, the getter is not called, the stored value is not touched
```

| # | Site (stock `dd <disp> c0 0c` = `call 0x6F1C0401,[d2,d3],12`) | Block-0 op | Role |
|---|---|---|---|
| 1 | 0x6F2116DD in 0x6F2116D3 | 0x802BD | **required**: face engine start (type 1), face task draw (type 6 via 0x6F2116F7), the two face-API calls |
| 2 | 0x6F219B3F in 0x6F219B36 | 0x8871F | exposure packet field +83 |
| 3 | 0x6F235A55 in 0x6F235A4C | 0xA4635 | exposure packet field +83 |
| 4 | 0x6F2530CB in 0x6F2530C2 | 0xC1CAB | packet byte 14 |
| stub | 0x6F32E3D0-0x6F32E3E8 | 0x19CFB0 | `fdget`, `expect` 25 x 0xFF |
| digit | 0x205E0 | 0x205E0 | start-up op "2.6" (identical to fl08 / ar6bx / sa-both2) |

Each site op quotes all 7 stock bytes (`dd`, displacement, `c0 0c`; `tools/make.py` refuses another file) and changes only the 4 displacement bytes. Rows 2-4 are
hardening against stale exposure data (I); if the camera shows an exposure problem in MF with FACE DETECT on, drop them first (the spec stays valid with row 1 only).
Everything else of the face system, AF face priority and the stored value stay stock.

## Free space

0x6F32E3D0-0x6F32E3E8: inside the stock 0xFF run 0x6F32E3B2-0x6F341FFF, directly below sa-both2's first byte (0x6F32E400); no other `builds/*.json` writes there and no 32-bit word of
stock points into it (both tested). Row added to `docs/specs/README.md` "Claimed free space". 0x6F32E3B2-0x6F32E3CF and 0x6F32E3E9-0x6F32E3FF stay free.

## Tests

`uv run --no-project --python cpython-3.12-macos-aarch64-none --with pytest python -m pytest test_fdmf.py -q` (about 25 s) and `run.sh <scratch>` (the simulator alone):

| Test | Proves |
|---|---|
| stub bytes = assembled `fdget.S` linked at 0x6F32E3D0 = `build_fdmf.stub()` | the source and the spec agree |
| `run.sh` (mn10300-elf-run, the real bytes at the real address, fake getter at 0x6F1C0401) | MF (also with stored value 7 and 0) gives 0 and never calls the getter; S-AF, C-AF and the values 3 / 255 reach the getter with d0 = 0x9111 and a0 / d1 untouched and return its value; d2, d3, sp are the caller's |
| ops = v25 ops with only the 0x205E0 op replaced, plus 5 ops; committed JSON = regenerated | no stray edit |
| block 0 diff v25 -> fdmf = digit bytes, the stub, the changed displacement bytes | nothing else |
| stock context of every site, all 8 stock readers of prm 0x9111 listed | sites are what the notes say; no reader missed |
| patched disassembly (objdump) | stub and four `call 0x6f32e3d0,[d2,d3],12` |
| free space, `merge_specs` with fl08 + sa-both2 + ar6bx | no clash |

### Mutation and CRAP (2026-12-08)

| Target | Mutants | Killed | Survivors, triaged |
|---|---|---|---|
| `build_fdmf.py` (AST mutator: every int +1, every bytes literal first byte xor 1, `==` / `!=` / `<` / `<=` flips, `+` / `-` swaps, every string <= 20 chars: keys, names; notes and the description are not mutated) against `test_fdmf.py` | 91 | 90 | 1 **equivalent**: `sys.argv[1:2]` -> `[1:3]` (the script takes one argument). Six survived the first run (the `print` text, the `__main__` guard and the argv slice) and were a **missing test, fixed** (`test_command_line_writes_the_named_file`) |
| `fdget.S` (text mutator: constants, branch sense, each instruction deleted or replaced, `ret` register list and frame) against the simulator alone (`run.sh`) | 15 | 14 | 1 **equivalent**: `ret [d2],12` instead of `ret [d2,d3],12` on the MF path: the stub never changes d2 or d3, so not restoring d3 is not observable (the frame size 12 is kept, sp is checked). The listed form is kept because it is the getter's own frame |

CRAP (comp^2 * (1-cov)^3 + comp, threshold 30; coverage.py branch coverage of `build_fdmf.py` 95%, radon complexity): `ops` 8 (cov 100%), `main` 2, every other function 1. None over 30. The only
uncovered lines are the `__main__` guard, which runs in a subprocess.

## Camera test plan (fdmf alone on 2.5)

Build `builds/e-p1-v26-fdmf.json` (sha256 below), flash by the usual card route (README, Flashing). fdmf alone has **v25's peaking** (colour R / Ye / W; no PEAKING LVL, no ZEBRA row).
Set Image Aspect 4:3, Picture Mode Natural, IS OFF first. Record pass / fail / what was seen.

| # | Do this | Pass if |
|---|---|---|
| 1 | MENU > Setup > FIRMWARE | BODY **2.6** |
| 2 | FACE DETECT ON (Custom Menu), focus mode S-AF, P mode, a face in frame, half-press | Face box(es) and face-priority AF as 2.5 (the same on a 2.5 camera) |
| 3 | Same, then switch to MF (the AF-mode control in live view or menu), face still in frame | Face boxes **vanish** at once (or at the latest after leaving the menu / half-press: write down which) |
| 4 | From MF back to S-AF, then C-AF | Face boxes return (note how long / after which action); AF as stock |
| 5 | FACE DETECT ON, MF, PEAKING Red / Yellow / White, textured subject, then a face in frame | Peaking shows **continuously** (not only on half-press) in each colour, same as with FACE DETECT OFF; no face boxes |
| 6 | FACE DETECT OFF, MF, PEAKING | Peaking as in 5 (reference; same cadence) |
| 7 | MF + FACE DETECT ON: half-press, shutter release, 5 shots, a burst | No hang, no stray boxes, exposure as with FACE DETECT OFF (face against bright / dark background: no face-weighted exposure) |
| 8 | MENU > FACE DETECT after steps 3-7 and after a power cycle in MF | Still **ON** (unchanged); switch OFF / ON by hand works; Fn button FACE DETECT (if assigned) toggles as stock |
| 9 | S-AF+MF with FACE DETECT ON | Face boxes as stock |
| 10 | iAUTO, with and without MF if the camera allows it | As 2.5; note whether MF in iAUTO shows boxes |
| 11 | ART 1-6 (live view), movie mode (record 5 s), playback, magnify x7 / x10 in MF, AF-assist lamp | As 2.5, no freeze |
| 12 | Power off, hold OK, power on | The firmware updater starts |
| 13 | **If a build with PEAKING LVL / ZEBRA (sa-both2) is flashed instead:** MF + FACE DETECT ON, PEAKING LVL LOW / NORMAL / HIGH and ZEBRA LOW / NORMAL / HIGH | Behave as with FACE DETECT OFF; no boxes |

U that can block camera testing: only row 3 / 4's timing (the focus-mode change may need a half-press to re-evaluate, see Findings). If boxes stay after S-AF -> MF until some other action,
the fix is a second hook on the TakeFcs focus-mode change (not built).

## Not done / out of scope

- Face-priority AF and AE in S-AF / C-AF / S-AF+MF are untouched (stub is the identity there).
- The 4 AF-side and the 0x6F56E4BA readers are not patched on purpose.
- rc3 (merge with fl08, sa-both2, ar6bx) is deferred by the coordinator; `test_no_conflict_with_the_other_2_6_parts` shows 0 conflicts today.


---

# fdmf2: FACE DETECT disabled and greyed in MF (issue #122, `e-p1-v26-fdmf2`)

Static research and build, 2026-12-08, same labels (**V** verified from bytes / disassembly / simulator, **I** inferred, **U** unknown, camera). Replaces `e-p1-v26-fdmf` (which stays as built; it only
stopped the face engine and left the menu showing ON). Build: `python3 -I tools/make.py builds/e-p1-v26-fdmf2.json` (not pinned), sha256 `e0e2ba8f5a8e5da0b2bcd29f809e0b41651b7a993466cadfd3c93d2eaf316065`. Nothing here has run on a camera.

## Short answer

Stock already has the machinery, so there is **no new menu data, element, setting or text**:

1. **Grey rule engine (V).** `0x6F35D71F(item, 1, 1, 1)` answers "is this item greyed?": it reads the shooting mode (setting 34), finds the item's record in the 12-byte table 0x6F3E7DAC
   (`{item, ptr to a list of condition numbers, count}`, 256 records) and calls each condition (`calls (a0)`, function table 0x6F3E7780, one u32 per number); the first one that returns 1 greys the item.
   124 call sites use it: the menu row drawer (0x6F37AA4F, only for items whose descriptor in 0x6F465B1C has flag 0x10), the menu value-change handlers (0x6F391E17, 0x6F391E45, 0x6F391EB0, ...), Live Control
   left/right (0x6F3E34FA, 0x6F3E356F), the Fn picker steps and the film-look Fn press (`E-P1 Fn film looks`). **FACE DETECT (item 362) has descriptor flag 0x10 and a record `[4, 11, 14, 15, 16, 62]`**: it is already
   greyed by stock in some modes (11: setting 35 == 14, 14: setting 65 == 1, 15: setting 168 == 2, 16: setting 35 == 67). Condition 16 is used by **item 362 only**, and its function has no other reference than its table slot.
2. **Value display (V).** Every read of a setting by id (menu value cell, Live Control, the info icon at 0x6F3AB7C0 / 0x6F3AD48A, the face-frame code at 0x6F35653D, 0x6F35A33F, 0x6F35A481, 0x6F35BA0D, 0x6F3AA70B, 0x6F3AA78D,
   0x6F3AE3BC, 0x6F3B4C4F ...) goes through the info getter 0x6F34CA1E -> 0x6F34CEEC -> **`call 0x6F1C0401` at 0x6F34CEEE**. The write side (0x6F34CA65 -> 0x6F1C044E) does not read it.
3. **Fn FACE DETECT (V / I).** Fn value 362 is `{362, 0x113}` in 0x6F3E94B0; the press (0x6F3B792F) posts event 0x02000113, registered in 0x6F4B1DA8 as handler 0x6F3C8D52, which makes 362 the current Fn item and runs the generic value
   picker; its steps are the same greyed-checking handlers as the menu (I that the picker uses them; **U** on the camera).
4. **Focus mode (V).** Setting 36 = prm 0xC021 (0 S-AF, 1 MF, 2 C-AF); setting 115 = prm 0x8DE1 (S-AF+MF) leaves 0xC021 at 0; tag table 0x6F3E4850.

The patch makes **"MF" = info(36) == 1, read live** (not the TakeFcs copy 0x601F79A5, which lags until TakeFcs runs and may never be refreshed while the menu is open) and uses it in two places:

| What | How | Effect |
|---|---|---|
| `fdget2` replaces the target of **five** `call 0x6F1C0401,[d2,d3],12`: fdmf's four (face engine start/draw predicate, three exposure packet fills) **and the info getter's own call 0x6F34CEEE** | prm != 0x9111: stock getter, nothing touched. prm == 0x9111: info(36) == 1 -> return 0, else the stock getter with the same d0 / d1 / a0 | In MF FACE DETECT **reads OFF everywhere**: no face engine / task / boxes, plane free for peaking and zebra, menu value cell, Live Control, info icon, face-frame drawing. The stored value is never written, so AF's value returns when the mode returns |
| `cnd16` replaces **grey condition 16** (function table slot 0x6F3E77C0) | info(36) == 1 -> 1 (greyed), else the stock condition (`calls` into 0x6F35DB34) | the stock rule engine greys item 362 in MF: the Custom Menu row cannot be opened or changed, Live Control and the Fn picker refuse left/right |

No hook into live code besides the five retargeted calls, no RAM, no state, no copy of the focus mode. (c) "takes effect at the focus-mode change": there is nothing to refresh, every read sees the new mode at once.
For the engine the predicate 0x6F2116D3 is re-evaluated by TakeFcs; TakeFcs itself refreshes its copy not only in `mode_start` (0x6F20C80A) but also in **`mode_update` 0x6F20C905** (message key 3 of the table 0x6F30636C
-> 0x6F20C4A7, rewrites +0 prm 0x8C61, +1 0xC021 at 0x6F20C937, +2 0x8DE1, +3 0x8551 and calls 0x6F20ED53(256 / 257 / 259)); the earlier note that mode_start is the only writer was incomplete (V).
Who posts mode_update on a setting change was not traced (**U**).

## Patch table (block 0, base 0x6F191420; every op quotes its stock bytes, `tools/make.py` refuses another file)

| # | Address (block-0 op) | Stock | New | Role |
|---|---|---|---|---|
| code | 0x6F32E3B2 (0x19CF92), 69 B | 69 x 0xFF | `fdget2` 42 B + `cnd16` 27 B (`fdmf2.S`) | run 0x6F32E3B2-0x6F32E3FF is 0xFF, unreferenced, unclaimed; reuses fdmf's region |
| 1 | 0x6F2116DD (0x802BD) | `dd 24 ed fa ff c0 0c` | `call fdget2` (same frame) | face start / draw predicate (**required**) |
| 2 | 0x6F219B3F (0x8871F) | `dd c2 68 fa ff c0 0c` | `call fdget2` | exposure packet fill (hardening, as fdmf) |
| 3 | 0x6F235A55 (0xA4635) | `dd ac a9 f8 ff c0 0c` | `call fdget2` | exposure packet fill (hardening) |
| 4 | 0x6F2530CB (0xC1CAB) | `dd 36 d3 f6 ff c0 0c` | `call fdget2` | packet byte 14 (hardening) |
| 5 | **0x6F34CEEE (0x1BBACE)** | `dd 13 35 e7 ff c0 0c` | `call fdget2` | **the info getter: display, Live Control, icon, face-frame code** |
| slot | 0x6F3E77C0 (0x2563A0) | `34 db 35 6f` (0x6F35DB34) | `dc e3 32 6f` (0x6F32E3DC `cnd16`) | **grey condition 16 (item 362 only)** |
| digit | 0x205E0 | v25 | 2.6 | start-up op, identical to fl08 / sa-both2 / ar6bx |

The three exposure rows are droppable if the camera shows an exposure problem (spec stays valid with row 1, 5 and the slot).
Left stock on purpose: the AF face-priority readers (0x6F20BEB3, 0x6F20EB53, 0x6F20F02B), 0x6F56E4BA, and the setter / persistence path.

A found trap (simulator): a function entered by `calls` that makes its own `call` must have a frame (`add -4,sp ... ret [],4`); a bare `rets` after a nested call does not return. `cnd16` follows the stock shape; `fdget2` is entered by `call`, like the getter.

## Free space

0x6F32E3B2-0x6F32E3F6 (69 B), inside the stock 0xFF run 0x6F32E3B2-0x6F341FFF below sa-both2's first byte 0x6F32E400; no other `builds/*.json` except fdmf and rc3 (which contains fdmf) writes there, no 32-bit word of stock
points into it (both tested). The slot 0x6F3E77C0 is written by no other build. Row added to `docs/specs/README.md`. **fdmf2 replaces fdmf: never merge both** (same bytes, different stub).
`merge_specs.py` with fl08 + sa-both2 + ar6bx + artmenu + fdmf2: 0 conflicts (checked in `test_no_conflict_with_the_other_2_6_parts`, not committed).

## Tests

`uv run --no-project --python cpython-3.12-macos-aarch64-none --with pytest python -m pytest test_fdmf2.py -q` (about 15 s) and `run2.sh <scratch>` (the simulator alone, mn10300-elf-run, the real bytes at their addresses with fakes of the
getter 0x6F1C0401, the info getter 0x6F34CA1E and stock condition 0x6F35DB34; the fakes clobber a0 / d1 / d2 / d3 like the real ones):

| Test | Proves |
|---|---|
| code = assembled `fdmf2.S` = `build_fdmf2.code()` = hand-written hex | source, builder and spec agree |
| simulator: `fdget2` | MF (even with stored value 7 / 0): 0, the getter is never asked for 0x9111; S-AF, C-AF, 3, 255: the getter gets d0 = 0x9111 and the caller's a0 / d1 and its value comes back; other prm (0x8DE1, 0x9110, 0x9112): straight to the getter, info never asked, nothing changed; d2, d3, sp the caller's; info asked for setting 36 only; the getter never asked for 0xC021 |
| simulator: `cnd16` | setting 36 == 1: 1 without calling the stock condition (also when it would say 0); 0, 2, 3: the stock condition's value, called once; info asked once, for 36; d2, d3, sp preserved |
| ops = v25 ops with only the 0x205E0 op replaced + code + 5 sites + slot; committed JSON = regenerated; command line | no stray edit |
| block 0 diff v25 -> fdmf2 = digit bytes, code, the changed displacement bytes, the slot | nothing else |
| stock context: engine sites (`mov 37137,d0 / mov 0,a0 / clr d1`), info getter bytes, tag table (362 -> 0x9111, 36 -> 0xC021, 115 -> 0x8DE1) | sites are what the notes say |
| grey rule data: record of 362 = `[4,11,14,15,16,62]`, 16 is used by 362 only, slot 16 = 0x6F35DB34 is the only reference, stock condition bytes, descriptor flag 0x10 for 362 and 36, rule engine call bytes | the grey hook touches nothing else |
| all 8 stock readers of prm 0x9111 listed | no reader missed |
| patched disassembly (objdump) | both stubs and five `call 0x6f32e3b2,[d2,d3],12` |
| free space, merge with fl08 + sa-both2 + ar6bx + artmenu | no clash |

### Mutation and CRAP (2026-12-08)

| Target | Mutants | Killed | Survivors, triaged |
|---|---|---|---|
| `build_fdmf2.py` (AST mutator in-process: every int +1, every bytes literal first byte xor 1, `==` / `!=` / `<` / `<=` flips, `+` / `-` swaps, every string <= 20 chars; pytest fail-fast) against `test_fdmf2.py` | 152 | 151 | **1 equivalent**: `sys.argv[1:2]` -> `[1:3]` (the script takes one argument). First run: 6 survivors: (a) `AF_ID = 36` was an unused constant (the code wrote `\x24` literally): **dead code, fixed** (the builder now uses it); (b) two `print` text pieces: **missing test, fixed** (`test_main_reports_the_file_and_the_op_count`), both killed on re-run; (c) three in the `if __name__ == "__main__"` guard and the argv slice (`==` -> `!=`, the name string, `[1:2]` -> `[2:2]`): an in-process run cannot reach the guard, so each was re-run as a mutated copy of the script through the command-line check: **all three killed** |
| `fdmf2.S` (text mutator: each instruction deleted, branch sense flipped, each immediate +1 (`cmp 0x9111`, `mov 36`, `cmp 1`, `add -4`, `ret [],4`, frame sizes), `ret` / `call` register lists, `mov` register swaps d2 <-> d3) against the simulator alone (`run2.sh`) | 45 | 45 | none. First run: **1 survivor, a missing test, fixed**: deleting `mov d2,a0` (restoring the caller's a0 before the tail call) survived because the fake info getter left a0 alone; the real one clobbers a0 / d1, the fake now does too (`0x7777`, `0x6666`), the mutant dies |

CRAP (comp^2 * (1-cov)^3 + comp, threshold 30; coverage.py branch coverage of `build_fdmf2.py` 96%, radon complexity): `ops` 8 (cov 100%), `code` 2, `main` 2, every other function 1. None over 30. The only uncovered line is the `__main__` guard (runs in a subprocess).
`test_fdmf.py` was touched in one place (its free-space scan now also skips fdmf2 and rc3, which contains fdmf; it failed on rc3 before): the whole folder runs 25 tests, all green.

## Camera test plan (fdmf2 alone on 2.5)

Build `builds/e-p1-v26-fdmf2.json` (sha256 above), flash by the usual card route. fdmf2 alone has **v25's peaking** (colour R / Ye / W; no PEAKING LVL, no ZEBRA row). Set Image Aspect 4:3, Picture Mode Natural, IS OFF first.

| # | Do this | Pass if |
|---|---|---|
| 1 | MENU > Setup > FIRMWARE | BODY **2.6** |
| 2 | AF mode S-AF, Custom Menu FACE DETECT ON, a face in frame, half-press | face boxes and face-priority AF as 2.5 |
| 3 | Switch to MF in live view (control or menu), face still in frame, **no half-press** | boxes vanish at once (write down: at once / after leaving a menu / after half-press); LV info FACE DETECT icon shows off (write down if it lags) |
| 4 | In MF: open Custom Menu and look at FACE DETECT; press OK / right | row **greyed and shows OFF**; cannot be opened or changed |
| 5 | In MF: Live Control / Super Control Panel, FACE DETECT item, left / right | greyed, shows OFF, does nothing |
| 6 | In MF with Fn set to FACE DETECT: press Fn, then arrows | nothing changes (picker may open greyed or not open: write down which); value stays |
| 7 | Back to S-AF, then C-AF, then S-AF+MF, **no half-press** | row ungreyed and shows **ON** (the AF value from step 2), boxes return, AF as stock; change it OFF and ON by hand: works |
| 8 | Set OFF in AF, go to MF, back to AF | still OFF (the MF period never writes) |
| 9 | Power cycle in MF, then in AF | MF: greyed OFF; AF: the stored value |
| 10 | MF, PEAKING Red / Yellow / White, textured subject, then a face | peaking continuous, no boxes (as fdmf) |
| 11 | MF: half-press, shutter, 5 shots, a burst | no hang, no stray boxes, exposure as with FACE DETECT OFF |
| 12 | MF + stored ON: switch to iAUTO, ART 1-6 (live view), movie (record 5 s), playback, magnify x7 / x10, AF-assist lamp; MENU > RESET / ALL RESET and the custom reset banks if used | as 2.5, no freeze; note FACE DETECT value after leaving iAUTO (iAUTO writes setting 362 itself, 0x6F38D261 / 0x6F38D38D) |
| 13 | Power off, hold OK, power on | the firmware updater starts |

## U that can block or change a camera test

- **Engine re-evaluation timing** (row 3): the engine stops when the predicate 0x6F2116D3 is next evaluated; if boxes only go at the next half-press, add a hook at TakeFcs `mode_update` (0x6F20C905 / its re-start call 0x6F20ED53); not built.
- **Fn picker** (row 6): it should refuse through the greyed check (I); if it still toggles, add one gate at the Fn event handler 0x6F3C8D52 (`info(36) == 1` -> `jmp 0x6F3B78B7`, the stock "close" path); not built.
- **LV info icon** (row 3): drawn at redraw from the value; may lag until the next redraw (U).
- **MYSET / custom reset banks and ALL RESET read the value through the info getter**: a bank saved while in MF would store OFF for FACE DETECT (I; not tested). The persistence layer itself is not patched.
- iAUTO / ART / movie with a stored AF mode of MF: FACE DETECT is greyed and reads OFF there too (stock AF mode rules not traced).
