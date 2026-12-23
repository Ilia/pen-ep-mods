# #146 [E-P3][2.7] Face detection off in MF: build spec (research, 2026-12-23)

Issue: https://github.com/Ilia/pen-ep-mods/issues/146. Milestone E-P3 2.7. Body: E-P3, E085 fw 1.6 (`OLY_E_085_1600_0000_0000.BIN`),
block 0 runtime base 0x6E601420, block-0 offset = address - 0x6E601420. Static research; nothing built, nothing flashed.
Labels: **V** read from the bytes or disassembly (address given; every V row is re-checked by
`python3 -I "research_notes/E-P3 live view/e3lv.py" check`), **I** inferred (reason given), **U** unknown (what settles it).

## 1. E-P1 reference

| E-P1 | What | Where |
|---|---|---|
| #120 `e-p1-v26-fdmf` | the face engine and face task stop in MF: the settings-getter call inside the face predicate 0x6F2116D3 (and three exposure-packet reads) goes to a stub that answers 0 for FACE DETECT (prm 0x9111) while the AF mode is MF | `research_notes/E-P1 face detect MF/` (README, `fdget.S`, `build_fdmf.py`) |
| #122 `e-p1-v26-fdmf2` (in 2.6 and in E-P1 2.7 `e-p1-v27-overlays14`) | the same, MF read live (info 36) instead of the TakeFcs copy; the info getter's own getter call 0x6F34CEEE also retargeted, so the menu, Live Control and the info icon read OFF in MF; grey condition 16 (used by FACE DETECT only) answers "grey" in MF | `fdmf2.S`, `build_fdmf2.py`, `test_fdmf2.py`, `run2.sh` |

The user's stored value is never written: it is back the moment the AF mode leaves MF.

## 2. E-P3 sites

| Item | E-P3 | E-P1 | Label |
|---|---|---|---|
| FACE DETECT ("Face Priority" on the E-P3, text 130) | **setting 358, prm 0x9121** (setting -> prm table 0x6E9B2B60, entry 358) | setting 362, prm 0x9111 | V |
| AF mode | **setting 35, prm 0xC021** (0 S-AF, 1 MF, 2 C-AF); S-AF+MF is setting 111, prm 0x8DE1 (0xC021 stays 0) | 36 / 0xC021, 115 / 0x8DE1 | V (table), I (values: same prm as E-P1, and the E-P3 code compares 0xC021 with 2 for C-AF at 0x6E788679 and 1 in the take_focus copy) |
| Settings getter `(d0 prm, a0 0, d1 index) -> d0` | **0x6E630D6B**, entered `call ...,[d2,d3],12` by all 1,986 callers | 0x6F1C0401 | V |
| Face predicate 1 (FACE DETECT == 1 and ctx+6 != 1) | **0x6E78862F**, instruction for instruction the E-P1 0x6F2116D3 (masked compare, 0x24 bytes); 5 callers 0x6E78800F, 0x6E7880E7, 0x6E7886A0, 0x6E78872E, 0x6E7891A0, each `call ...,[a2],8` | 0x6F2116D3, 6 callers | V |
| its getter call | **0x6E788639** `dd 32 87 ea ff c0 0c` (block 0x187219), preceded by `mov 0x9121,d0; mov 0,a0; clr d1` | 0x6F2116DD | V |
| Face predicate 2 (E-P3 only: FACE DETECT == 1, or AF mode C-AF with prm 0x6761 == 1, then the same ctx+6 test) | **0x6E788653**, 2 callers 0x6E786F2E, 0x6E7874E9 | none | V |
| its FACE DETECT getter call | **0x6E78865D** `dd 0e 87 ea ff c0 0c` (block 0x18723D) | none | V |
| Every load of prm 0x9121 in block 0 | 0x6E77AD5C, 0x6E782BA6, 0x6E788630, 0x6E788654, 0x6E795E2E, 0x6E8CA324, 0x6E8DC2C9, 0x6E8E45CB, 0x6F332948, 0x6F332E12 (10) | 9 on the E-P1 | V |
| Grey rule: setting records (12 B: setting, list pointer, length) 0x6EE88DF0, 410 records; check table 0x6EE882A4, 104 slots, read only by four readers that take the number from a list byte and enter the check with `calls (a0)`: 0x6EC0ADA7, 0x6EC0AE41, 0x6EC0B326, 0x6EC0C3E8 | as listed | 0x6F35D71F engine, table 0x6F3E7780 | V |
| Setting 358's record and list | record 0x6EE89354, list **0x6EE88817 = [2, 16, 17, 20, 24, 25, 79]** | item 362 `[4,11,14,15,16,62]` | V |
| A check only 358 uses | **none**: each of its checks is in 151 to 322 lists | condition 16 (362 only) | V |
| Checks in no list at all | 57, 58, 59, 63, 64, 65; each slot function's only reference is its table slot | | V |
| Slot 57 / stock function | **0x6EE88388** = 0x6EC0B874 (block 0x886F68) | | V |
| Check 79 (the last of 358's list) | 0x6EC0BE06: `movm [d2]; ... 0x6EC0C5CB() & 16 == 16 -> 1` | | V |
| The list bytes are read only through the records (no word outside the record table points into 0x6EE88434-0x6EE88DF0) | | | V |
| Info getter (menu, Live Control, info icon) | 0x6E85E1D8, 1,678 callers `[d2,d3],16`; for a plain setting it reads the value through a cached prop pointer (0x6E85E302 -> `prop_get_obj` 0x6E630D48), **not** through the settings getter | 0x6F34CA1E -> `call 0x6F1C0401` at 0x6F34CEEE | V |

Consequence of the last row: fdmf2's "the menu reads OFF in MF" (its fifth retarget) has no one-call equivalent on the E-P3.
This spec greys the row in MF (the same rule engine, new check) and leaves the displayed value as stored (section 3, D1).

## 3. Patch design

Two stubs, 73 bytes, assembled from `research_notes/E-P3 live view/fdmf3.S` at **0x6EA6CA00** (linker symbols GETTER = 0x6E630D6B,
CHK79 = 0x6EC0BE06):

```
fdget3 (0x6EA6CA00): entered by the two retargeted `call ...,[d2,d3],12` (d0 = 0x9121, a0 = 0, d1 = 0)
  mov 0xC021,d0 ; call GETTER,[d2,d3],12        ; AF mode, live (a0 = 0, d1 = 0 as the site set them)
  cmp 1,d0 ; beq MF
  mov 0x9121,d0 ; mov 0,a0 ; clr d1 ; jmp GETTER  ; not MF: the stock read; the getter's ret returns to the site
MF: clr d0 ; ret [d2,d3],12                      ; MF: FACE DETECT reads 0, the stored value untouched
cndmf (0x6EA6CA23): check 57, entered by `calls (a0)` from the four rule readers
  add -4,sp ; mov 0xC021,d0 ; mov 0,a0 ; clr d1 ; call GETTER,[d2,d3],12
  cmp 1,d0 ; beq G ; mov 0x6EC0BE06,a0 ; calls (a0) ; bra R    ; not MF: stock check 79's answer
G: mov 1,d0
R: ret [],4
```

Bytes (73): `fccc21c00000dd6543bcffc00ca001c810fccc21910000900004dc5143bcff00dfc00c` (fdget3, 35 B)
`f8fefcfccc21c00000900004dd3c43bcffc00ca001c80cfcdc06bec06ef0f0ca048001df0004` (cndmf, 38 B).
`objdump` of the linked stub shows `call 6e630d6b <GETTER>,[d2,d3],12` at 0x6EA6CA06 and 0x6EA6CA2F and `jmp 6e630d6b` at 0x6EA6CA1A (V).

| # | Address (block-0 offset) | Stock -> new | Role | Label |
|---|---|---|---|---|
| R | 0x6E60190A (0x4EA) | `fc cd 74 c9 a6 6e` -> `fc cd 00 00 a8 6e` | the boot loader's main-code segment copy ends at 0x6EA80000 instead of 0x6EA6C974, so the stubs' file bytes are in RAM (the E-P3 code region, #147 spec 2.1; the **same op in every E-P3 code build**) | V bytes; I effect (section 4) |
| S | 0x6EA6CA00 (0x46B5E0) | 73 x `ff` -> the stubs | code | V (0xFF) |
| 1 | 0x6E788639 (0x187219) | `dd 32 87 ea ff c0 0c` -> `dd c7 43 2e 00 c0 0c` | predicate 1 reads 0 in MF: no face engine start, no face task draws (required) | V |
| 2 | 0x6E78865D (0x18723D) | `dd 0e 87 ea ff c0 0c` -> `dd a3 43 2e 00 c0 0c` | predicate 2 reads 0 in MF; its C-AF branch is false in MF anyway (required: else predicate 2 can still start face work in MF) | V |
| 3 | 0x6EE88388 (0x886F68) | `74 b8 c0 6e` -> `23 ca a6 6e` | check 57 = cndmf | V |
| 4 | 0x6EE8881D (0x8873FD) | `4f` -> `39` | setting 358's list ends with check 57 instead of 79 (cndmf contains 79) | V |

Left stock on purpose (as on the E-P1): the AF-side readers (0x6E77AD5C, 0x6E782BA6), the exposure-packet copy 0x6E795E2E
(byte +58 of a packet, the counterpart of E-P1's dropped-able hardening rows), the face engine's own reads (0x6E8CA324,
0x6E8DC2C9, 0x6E8E45CB) and the GUI reads 0x6F332948 / 0x6F332E12, and the stored value and its setter.

**D1 (owner, optional stage 2):** the menu row shows the stored value (ON) greyed in MF, where E-P1 2.7 shows OFF. The E-P3
equivalent of fdmf2's fifth retarget is a 5-byte hook on the info getter entry 0x6E85E1D8 (`83 00 42 04 1f` = `mov d0,d3; clr d0;
mov d0,(4,sp); exthu d3`, whole instructions) answering 0 for id 358 in MF. It is on the path of 1,678 callers and of whatever
saves a Myset (**U** whether Myset save reads through it): not in this build; decide after the camera test.

### Memory placement and conflicts

- 0x6EA6CA00-0x6EA6CA48 inside the E-P3 code region 0x6EA6C980-0x6EA7FFFF (#147 2.1, row added to `docs/specs/README.md`
  "Claimed free space"); this spec owns **0x6EA6CA00-0x6EA6CAFF**.
- Op R is byte-identical in every E-P3 code build (#140, #141, #147): merging is a no-op on it. A build that needs more than
  0x6EA80000 raises it once for all, in the #147 layout.
- No other E-P3 spec writes 0x6E788639, 0x6E78865D, slot 57 or list 0x6EE88817 (the 1.9/1.10 IS edit is setting 425's list
  0x6EE886BD/BE, 0x15A bytes away; checked against `builds/e-p3-*.json` by the builder, section 5).
- Interplay with #140 / #141 / #147 (overlay plane): with FACE DETECT ON and MF, no face frames are drawn, so the frame plane
  is not the face task's (the E-P1 reason for fdmf: peaking continuous in MF with FACE DETECT ON).

## 4. Facts the design rests on, and what is not proven statically

| Claim | Label |
|---|---|
| The boot loader at 0x6E601916 copies flash 0x4035CC00 -> RAM 0xAE69E000, length `0x6EA6C974 - 0x6E69E000` (the immediate at 0x6E60190A, its only use); RAM and file are linear (`flash = RAM - 0x2E341400`), so a larger length copies the next file bytes. The gaps between the loaded segments (0x6EA6C977-0x6EAEEE00 among them) are never copied: an image byte there is not in RAM unless a segment is extended | V (loader code 0x6E601735-0x6E601916, `e3lv.py` rows "main segment ...") |
| RAM 0x6EA6C974-0x6EA80000 is not used by the firmware after boot | I: fovea loads its payload into the same place on the E-PL3 (its 0x6EA70000-0x6EAEA000, "clean in two short camera runs"), the same code base; E-P3 camera: the #147 P0 canary checks it every pass. Emulator check E1 below |
| The getter may be called from inside the predicates' frames (stack) | I: the stub adds one getter frame (12 B + 2 regs), smaller than the getter's normal depth below these callers; the E-P1 fdmf2 does the same (camera-passed in 2.6) |
| A face task / engine already running when the user switches to MF stops at once | **U** (E-P1 same open row): camera step 3 |

## 5. Build recipe

New build **`e-p3-v27-fdmf`**, base **`builds/e-p3-no-ibis-v17.json`** (pinned, camera-tested). Builder to write:
`research_notes/E-P3 face detect MF/build_fdmf3.py` (model: `research_notes/E-P1 face detect MF/build_fdmf2.py`):

1. assemble `fdmf3.S` with `build/toolchain/bin/mn10300-elf-as`, link at 0x6EA6CA00 with `--defsym GETTER=0x6E630D6B --defsym
   CHK79=0x6EC0BE06`, `objcopy -O binary`; assert 73 bytes equal the hex in section 3;
2. ops = the base's ops + R, S, 1-4, each with its stock bytes as `expect` (table above);
3. assert: every `expect` matches stock; the stub range and 0x6EA6CA49-0x6EA6CAFF are 0xFF in stock; no `builds/e-p3-*.json`
   writes any op range of this build except op R (identical bytes allowed); the four call / slot / list contexts of section 2
   (bytes before each site: `mov 0x9121,d0; mov 0,a0; clr d1`);
4. `tools/make.py apply` + `verify`; write `builds/e-p3-v27-fdmf.json` (unpinned).

```sh
python3 -I tools/fetch.py e-p3
python3 -I tools/oe.py unpack firmware/OLY_E_085_1600_0000_0000.BIN
python3 -I "research_notes/E-P3 face detect MF/build_fdmf3.py" builds/e-p3-v27-fdmf.json
python3 -I tools/make.py builds/e-p3-v27-fdmf.json
```

Tests to write with it (models: `test_fdmf2.py`, `run2.sh`, `harness2.S`): `mn10300-elf-run` with the real stub at 0x6EA6CA00, a
fake getter at 0x6E630D6B (clobbers a0 / a1 / d1, answers per prm) and a fake check 79 at 0x6EC0BE06: MF (0xC021 == 1) -> fdget3
returns 0 and never asks for 0x9121; 0, 2, 3, 255 -> the getter gets d0 = 0x9121, a0 = 0, d1 = 0 and its value comes back;
cndmf: MF -> 1 without calling check 79; otherwise check 79's value; d2 / d3 / sp preserved. Then mutation (text mutator on
`fdmf3.S`, AST mutator on the builder, as fdmf2) and CRAP; numbers into this spec.

## 6. Emulator checks (for the E-P3 emulator issue #175)

| # | Entry / setup | Expected |
|---|---|---|
| E1 | Boot `e-p3-v27-fdmf` from reset as `emulator/check_e085.py` does | RAM 0x6EA6CA00..0x6EA6CA48 = the stub bytes after the loader (op R works); 0x6EA6CA49..0x6EA7FFFF = 0xFF; boot report equal to the base's; way back to stock passes |
| E2 | Call 0x6E78862F with a0 = a ctx whose +6 != 1, RAM model: the settings store answering prm 0x9121 = 1 and 0xC021 = 1 | d0 = 0 (stock build: 1) |
| E3 | Same with 0xC021 = 0, then 2 | d0 = 1 (stock behaviour) |
| E4 | Call 0x6E788653 with 0x9121 = 1, 0xC021 = 1 | d0 = 0; with 0xC021 = 2 and prm 0x6761 = 1: stock answer |
| E5 | Run the rule reader for setting 358 (0x6EC0AE30 path, or the menu draw that greys rows) with 0xC021 = 1 | grey (check 57 answers 1); with 0xC021 = 0: check 79's answer |

E2-E5 need the emulator to set settings values (the prop store behind 0x6E630D6B); if the lab cannot yet, E1 is the gate and
E2-E5 are covered by the simulator tests of section 5.

## 7. Camera test plan (`e-p3-v27-fdmf` alone; switch-away settings first: 4:3, Natural)

| # | Do | Pass if |
|---|---|---|
| 1 | Flash; MENU > Setup > FIRMWARE | BODY as the base (1.7); start-up time as the base |
| 2 | Face Priority ON, S-AF, P, a face in frame, half-press | face frames and face-priority AF as stock |
| 3 | Switch to MF (Live Control and the menu, both ways), face still in frame | face frames vanish at once, or at the next half-press: write down which (U row of section 4) |
| 4 | Back to S-AF, then C-AF | face frames return; AF as stock |
| 5 | MF: MENU > Custom Menu > Face Priority row; Live Control Face Priority item | row and item greyed, cannot be changed; value shows the stored one (D1) |
| 6 | MF + Face Priority ON: half-press, 5 shots, a burst, a face against a bright window | no hang, no stray frames, exposure as with Face Priority OFF |
| 7 | Power cycle in MF, then S-AF | stored value unchanged (ON) and active again in S-AF; Myset save in MF then load in S-AF keeps ON |
| 8 | S-AF+MF with Face Priority ON | stock face frames |
| 9 | iAUTO; ART LV; movie 5 s; playback; magnify in MF | as stock, no freeze |
| 10 | Power off, hold OK, power on with the base's file on the card | the updater starts (way back) |

Rollback: flash `e-p3-no-ibis-v17` (or stock) with OK held.

## 8. Ready-to-build checklist

E-P1 reference (1) yes; every site V (2, `e3lv.py check` 69/69); patch, placement, conflicts (3); recipe and checks (5); emulator
(6) and camera (7) plans. Open: section 4 row 2 (RAM region use) is covered by E1 and camera step 1 / 6; row 4 is camera step 3.

## Builds: reproduce and rebuild

| Build | Build spec | sha256 | Pinned | State |
|---|---|---|---|---|
| `e-p3-v27-fdmf` | `builds/e-p3-v27-fdmf.json` (to be written by the builder of section 5) | not built | no | spec ready |

1. Firmware from the build spec: `python3 -I tools/fetch.py e-p3` then `python3 -I tools/make.py builds/e-p3-v27-fdmf.json`.
2. The build spec from its sources: `python3 -I "research_notes/E-P3 face detect MF/build_fdmf3.py" builds/e-p3-v27-fdmf.json`
   (needs `build/toolchain` binutils and the unpacked stock block 0; checks listed in section 5).
