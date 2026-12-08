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
