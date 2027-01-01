# #146 [E-P3][2.7] Face detection off in MF: build spec (research, 2026-12-23)

Issue: https://github.com/Ilia/pen-ep-mods/issues/146. Milestone E-P3 2.7. Body: E-P3, E085 fw 1.6 (`OLY_E_085_1600_0000_0000.BIN`),
block 0 runtime base 0x6E601420, block-0 offset = address - 0x6E601420.
The initial probe used virtual flash. The owner later confirmed face
detection off in MF and the return to AF on the combined BODY 2.7 trial.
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

Two stubs, 73 bytes, assembled from `research_notes/E-P3 live view/fdmf3.S` at **0x6E87A900**, in **route A** of the baseline map
(#138 section 12: the dead `exp` debug printers 0x6E87A677-0x6E87AB4E of segment 1, loaded at every reset; dead once op R0 nops their
dispatcher's only call; #139 uses 0x6E87A677-0x6E87A6FF, #143 0x6E87A700-0x6E87A8FF). Linker symbols GETTER = 0x6E630D6B,
CHK79 = 0x6EC0BE06:

```
fdget3 (0x6E87A900): entered by the two retargeted `call ...,[d2,d3],12` (d0 = 0x9121, a0 = 0, d1 = 0)
  mov 0xC021,d0 ; call GETTER,[d2,d3],12        ; AF mode, live (a0 = 0, d1 = 0 as the site set them)
  cmp 1,d0 ; beq MF
  mov 0x9121,d0 ; mov 0,a0 ; clr d1 ; jmp GETTER  ; not MF: the stock read; the getter's ret returns to the site
MF: clr d0 ; ret [d2,d3],12                      ; MF: FACE DETECT reads 0, the stored value untouched
cndmf (0x6E87A923): check 57, entered by `calls (a0)` from the four rule readers
  add -4,sp ; mov 0xC021,d0 ; mov 0,a0 ; clr d1 ; call GETTER,[d2,d3],12
  cmp 1,d0 ; beq G ; mov 0x6EC0BE06,a0 ; calls (a0) ; bra R    ; not MF: stock check 79's answer
G: mov 1,d0
R: ret [],4
```

Bytes (73): `fccc21c00000dd6564dbffc00ca001c810fccc21910000900004dc5164dbff00dfc00c` (fdget3, 35 B)
`f8fefcfccc21c00000900004dd3c64dbffc00ca001c80cfcdc06bec06ef0f0ca048001df0004` (cndmf, 38 B).
`objdump` of the linked stub shows `call 6e630d6b <GETTER>,[d2,d3],12` at 0x6E87A906 and 0x6E87A92F and `jmp 6e630d6b` at 0x6E87A91A (V).
(The same source linked at 0x6EA6CA00, the #147 code region behind route B, gives the bytes with the displacements re-computed; route A
is chosen because it needs no load probe.)

| # | Address (block-0 offset) | Stock -> new | Role | Label |
|---|---|---|---|---|
| R0 | 0x6E87A518 (0x2790F8) | `cd c5 00 00 04` -> `cb cb cb cb cb` | route A: the printer dispatcher's only call (debug shell `exp`) becomes nops; **the same op as #139 / #143** (one copy in a merged build) | V bytes (#138 s12, `e3lv.py`) |
| S | 0x6E87A900 (0x2794E0), 73 B | printer code `dc02499c6e18dd3601e9ffa018f86202fcdc14499c6e18dd2501e9ffa018f86204fcdc26499c6e18dd1401e9ffa018f86206fcdc38499c6e18dd0301e9ffa018f86208fcdc4a499c6e` -> the stubs | code (dead printer bytes after R0) | V bytes |
| 1 | 0x6E788639 (0x187219) | `dd 32 87 ea ff c0 0c` -> `dd c7 22 0f 00 c0 0c` | predicate 1 reads 0 in MF: no face engine start, no face task draws (required) | V |
| 2 | 0x6E78865D (0x18723D) | `dd 0e 87 ea ff c0 0c` -> `dd a3 22 0f 00 c0 0c` | predicate 2 reads 0 in MF; its C-AF branch is false in MF anyway (required: else predicate 2 can still start face work in MF) | V |
| 3 | 0x6EE88388 (0x886F68) | `74 b8 c0 6e` -> `23 a9 87 6e` | check 57 = cndmf | V |
| 4 | 0x6EE8881D (0x8873FD) | `4f` -> `39` | setting 358's list ends with check 57 instead of 79 (cndmf contains 79) | V |

Left stock on purpose (as on the E-P1): the AF-side readers (0x6E77AD5C, 0x6E782BA6), the exposure-packet copy 0x6E795E2E
(byte +58 of a packet, the counterpart of E-P1's dropped-able hardening rows), the face engine's own reads (0x6E8CA324,
0x6E8DC2C9, 0x6E8E45CB) and the GUI reads 0x6F332948 / 0x6F332E12, and the stored value and its setter.

The first probe left the saved value visible in MF. For 2.7 the GUI
must show OFF without making the general info getter return a false
value to its 1,678 callers. Section 5 describes the two display calls.

### Memory placement and conflicts

- 0x6E87A900-0x6E87A948 for the predicates and rule, 0x6E87A949-0x6E87A979 for display. This spec claims **0x6E87A900-0x6E87A97F** (row in `docs/specs/README.md` "Claimed free
  space"); 0x6E87A980-0x6E87AB4E stays unclaimed. #139 (0x6E87A677-0x6E87A6FF) and #143 (0x6E87A700-0x6E87A8FF) are disjoint.
- Op R0 is byte-identical in #139, #143 and this build: merging is a no-op on it.
- No other E-P3 spec writes 0x6E788639, 0x6E78865D, slot 57 or list 0x6EE88817 (the 1.9/1.10 IS edit is setting 425's list
  0x6EE886BD/BE, 0x15A bytes away; checked against `builds/e-p3-*.json` by the builder, section 5).
- Interplay with #140 / #141 / #147 (overlay plane): with FACE DETECT ON and MF, no face frames are drawn, so the frame plane
  is not the face task's (the E-P1 reason for fdmf: peaking continuous in MF with FACE DETECT ON).

## 4. Facts the design rests on, and what is not proven statically

| Claim | Label |
|---|---|
| The boot loader at 0x6E601916 copies segment 1, 0x6E69E000-0x6EA6C974, at every reset (both start paths); route A (0x6E87A677-0x6E87AB4E) lies inside it, so the stubs' file bytes are in RAM before any face code runs. The gaps between segments are never copied (why the stubs are not in the 0xFF gap) | V (loader 0x6E601735-0x6E601916; #138 s12) |
| After R0 nothing reaches 0x6E87A677-0x6E87AB4E: each printer's only caller is the dispatcher 0x6E87A5DD, whose only caller is 0x6E87A518 | V (#138 s12: callers scan; the E-PM2 twins were reclaimed the same way and ran on the E-PM2) |
| The getter may be called from inside the predicates' frames (stack) | I: the stub adds one getter frame (12 B + 2 regs), smaller than the getter's normal depth below these callers; the E-P1 fdmf2 does the same (camera-passed in 2.6) |
| A face task / engine already running when the user switches to MF stops at once | **U** (E-P1 same open row): camera step 3 |

## 5. Virtual flash probe

`face.py` links the 73-byte `fdmf3.S` at `0x6E87A900`. It checks the
linked digest, original printer bytes, disabled dispatcher in the base,
both complete argument sequences and calls, setting record, rule list,
slot 57 and conflicts with the other edits. Five operations install the
stubs and change the two calls, slot and final rule index. The probe uses
BODY 1.B in virtual flash. It does not create a separate updater.

```sh
python3 -I tools/fetch.py e-p3
python3 -I tools/oe.py unpack firmware/OLY_E_085_1600_0000_0000.BIN
python3 -I "research_notes/E-P3 live view/test_face.py"
python3 -I "research_notes/E-P3 live view/face.py" build/face-ops.json
build/toolchain/bin/mn10300-elf-gcc -nostdlib -Wl,--no-relax,-Ttext=0x6e87a900,--defsym,GETTER=0x6e630d6b,--defsym,CHK79=0x6ec0be06,--oformat=binary,-e,fdget3 'research_notes/E-P3 live view/fdmf3.S' -o build/face.bin
E085_FACE_STUB=build/face.bin build/node/bin/node --test --test-reporter=tap emulator/e085/face-abi.test.mjs
E085_FACE_IMAGE=build/e-p3-v27-menu/OLY_E_085_1600_0000_0000.BIN E085_FACE_OPS=build/face-ops.json build/node/bin/node --test --test-reporter=tap emulator/e085/face.test.mjs
```

The isolated guest replay passed 60 calls. It clobbers the volatile
registers at the settings service, checks the stack and saved registers,
and executes the original rule 79 with six values of info 4013. In MF
the getter returns zero without reading the saved Face Priority, and the
rule returns one without consulting 4013. Modes 0, 2, 3 and 255 retain
the original value and the stock bit test.

### Why the first probe still shows an eye in MF

With the five edits above, the native Custom A popup changed Face Priority
from automatic eye selection to right eye. After changing S-AF to MF in
Live Control, the shooting screen still showed the right-eye symbol. The
strip still read “Face & R. Eye Priority On”. A grey rule alone does not
change the value drawn by either screen.

The composite record at `0x6EA18020` lists **358 and 571** followed by
the terminator 2000. Their parameter tags at `0x6E9B2B60 + 4 × id` are
`0x9121` and `0x69F1`. Reading `0x9122` does not verify eye selection.
The five records at `0x6EA14DD8` have a 64-byte stride and begin with
`(0,0)`, `(1,0)`, `(1,1)`, `(1,2)` and `(1,3)`. The mapped values at
`0x6EA0E908` are 0 to 4.

The general info getter must still read the saved value. The call at
`0x6E707B3A` caches it at `0x60541080` and the calls at `0x6E707CAD` and
`0x6E708468` can write it back. Masking that getter could erase the
user's choice. The GUI trial instead targets the value and index readers
at `0x6E8CD83B` and `0x6E8CDA82`. It supplies the native OFF pair for
setting 358 in MF and otherwise calls the stock composite reader at
`0x6E8CDB00`. The two native edit paths at `0x6E8CD5C5` and `0x6E8CD715`
still call the stock reader directly.

The two old calls are five bytes long. The first replacement includes
the following `mov a0,d1`. The second includes both `mov a2,d0` and
`mov a0,d1`. The wrapper saves the setting ID in `d2` and returns it in
`d0` with the pair in `a0` and `d1`. The first caller reloads the ID from
`d3`; the second uses `d0` immediately. The extra eight-byte frame is
restored before either continuation. No branch targets the displaced
moves. The new code occupies 49 bytes, leaving six in the reservation.

```sh
python3 -I "research_notes/E-P3 live view/test_face_display.py"
python3 -I "research_notes/E-P3 live view/face_display.py" build/face-display.json
E085_FACE_DISPLAY=build/face-display.json build/node/bin/node --test --test-reporter=tap emulator/e085/face-display-abi.test.mjs
E085_FACE_IMAGE=build/e-p3-v27-menu/OLY_E_085_1600_0000_0000.BIN E085_FACE_DISPLAY=build/face-display.json build/node/bin/node --test --test-reporter=tap emulator/e085/face-display.test.mjs
```

The last two commands exercise the eight virtual edits. Packed staging
must instead use the image alone. The test reads the composite service's
return buffer at `0x6E8CDB58` to distinguish a display override from a
change to the pair seen by the editors. This does not verify a Myset
save and recall on the camera.

The display ABI test passed 50 calls across two sites, five setting IDs
and five AF modes. The eight-edit virtual replay selected the right eye
in Custom A. In MF the eye symbol disappeared from the shooting LCD and
Live Control read “Face Priority Off”. RIGHT then OK returned to the same
MF screen, with settings 358 and 571 still at 1 and 2. Both GUI readers
returned zero for all five choices in MF and recovered each original
index on return to AF.

The first attempt to revisit Custom A used only two DOWN presses from
the top menu. Its screenshot showed a Playback popup even though the
saved Custom Menu cursor still said row 13. The cursor alone cannot
prove that an edit was blocked.

With three DOWN presses the firmware opened Custom A. Thirteen more
DOWN presses selected **Custom B → AEL/AFL** (tab 1, row 14), where
RIGHT and OK were accepted. Those keys edited a different row. The
return screen showed Face Priority greyed and Off in Custom A. Live
Control also stayed on the identical Off screen after RIGHT alone.
The trace saw `0x6E8CD83B` for setting 358, not the alternate custom
reader at `0x6E8CD863`. The only observed writes to 358 and 571 were
the two writes when selecting the right eye in AF.

The controlled key replay checks the inspected LCD composite and
the active menu, tab and row together. In MF, twelve DOWN presses
reached AF Illuminat (A, row 12), with Face Priority greyed and Off
below it. DOWN reached B, row 14. UP returned to A, row 12 with
identical pixels. After switching back to S-AF in Live Control,
thirteen DOWN presses reached A, row 13 again. Its pixels matched
the original right-eye selection. Settings 358 and 571 stayed at
1 and 2 throughout MF and the return to S-AF. Myset recall and face
tracking still need a camera test.

The 14-screen replay passed on virtual flash. On leaving Custom A
the exposure readout can blink between blank and −3.0. The two
accepted full frames differ only within `[305,375) × [429,463)`.
All other screens have one reference each. The replay caught 41/41
targeted mutations, including a wrong AF screen on exit. Checking the
saved frame before a nested call also caught an extra register save
that the next call had hidden. Both guest routines caught all 51
targeted mutations (25 and 26). Maximum CRAP was 14.

## 6. Emulator checks (for the E-P3 emulator issue #175)

| # | Entry / setup | Expected |
|---|---|---|
| E1 | Boot the combined image from reset as `emulator/check_e085.py` does | RAM 0x6E87A900..0x6E87A948 = the stub bytes after the reset copy; boot report equal to the base's (the debug shell's `exp` command no longer prints); way back to stock passes |
| E2 | Call 0x6E78862F with a0 = a ctx whose +6 != 1, RAM model: the settings store answering prm 0x9121 = 1 and 0xC021 = 1 | d0 = 0 (stock build: 1) |
| E3 | Same with 0xC021 = 0, then 2 | d0 = 1 (stock behaviour) |
| E4 | Call 0x6E788653 with 0x9121 = 1, 0xC021 = 1 | d0 = 0; with 0xC021 = 2 and prm 0x6761 = 1: stock answer |
| E5 | Run the rule reader for setting 358 (`0x6EC0AD50`, `[d2,d3,a2,a3],48`, `d1 = a0 = a1 = 1` as at `0x6EC091B1`) with 0xC021 = 1 | grey (check 57 answers 1); with 0xC021 = 0: check 79's answer |

The two loops use the same dispatch table but search different records.
`0x6EC0AD8D` calls `0x6EC0AE82`, which searches 410 records at `0x6EE88DF0`.
That table contains Face Priority at `0x6EE89354`. Observe the rule indices
at `0x6EC0ADB4`. The earlier test plan named `0x6EC0AE30`; its lookup
at `0x6EC0AEA8` searches only 24 records at `0x6EE8A16C`, none for 358.
An ungreyed result from that entry cannot establish stock behaviour.

The booted replay uses the native settings service. It compares both
predicates and the menu rule sequence on stock and modified firmware,
including the C-AF exception (setting 441, tag `0x6761`) with Face
Priority off. It checks that neither stored setting changes across the
mode transitions. This does not measure face tracking on real video.

## 7. Camera test plan (combined candidate; switch-away settings first: 4:3, Natural)

| # | Do | Pass if |
|---|---|---|
| 1 | MENU > Setup > FIRMWARE | BODY matches the candidate; start-up time as the base |
| 2 | Face Priority ON, S-AF, P, a face in frame, half-press | face frames and face-priority AF as stock |
| 3 | Switch to MF (Live Control and the menu, both ways), face still in frame | face frames vanish at once, or at the next half-press: write down which (U row of section 4) |
| 4 | Back to S-AF, then C-AF | face frames return; AF as stock |
| 5 | MF: check DOWN and UP skip Face Priority in Custom A. Try RIGHT and OK only in Live Control. | OFF, unavailable for editing; the saved eye selection returns in AF |
| 6 | MF + Face Priority ON: half-press, 5 shots, a burst, a face against a bright window | no hang, no stray frames, exposure as with Face Priority OFF |
| 7 | Power cycle in MF, then S-AF | stored value unchanged (ON) and active again in S-AF; Myset save in MF then load in S-AF keeps ON |
| 8 | S-AF+MF with Face Priority ON | stock face frames |
| 9 | iAUTO; ART LV; movie 5 s; playback; magnify in MF | as stock, no freeze |
| 10 | Power off, hold OK, power on with the base's file on the card | the updater starts (way back) |

Rollback: flash `e-p3-no-ibis-v17` (or stock) with OK held.

### Frame updates without face detection

At `eed3722`, turning off face detection also stopped the task that
configures the img3 palette, width and buffers. A blank AF frame and
no AF frame are different: with no frame, DISPLAY skips the store.
Restoring just the two face predicates in the lab brought the meter back
but also allowed face detection in MF.

The combined image now branches to `frame_mode.S` after the native
predicate in `0x6E7886D2`. A positive result resumes the stock checks at
`0x6E788738`. Otherwise, with the normal shooting context and both veto
bits clear, the selector asks for mode 2 when battery percentage, film
name or zebra is enabled. Peaking and the meter request it only in MF.
Sensitivity alone does not. The original context checks and earlier
mode 2 path still run. The selector returns via `0x6E788752`.

Mode 2 follows video events at `0x6E88C9DD` rather than face results.
The native task manages the buffers. DISPLAY still checks the width
and enable bits and gives visible AF pixels priority. The hook changes
neither the saved face choice nor the img3 shadow. The linked 135 bytes
have SHA-256 `e5e6492e6bf7bd86659cf75907318da10ab0c889c8d0de26d776b22d983952ac`.

In 550 ms windows the guest wrote the detector start register at
`0x6E8C7A0F` 33 times in S-AF, zero in MF, 33 in C-AF and zero on a
flash-only MF restart. BODY 1.Z wrote it 33 times in every window.
Both images selected both private planes, with 16–17 DISPLAY stores per
window. On 2.7 the saved Face Priority value remained 1 throughout.

The first selector mutation run missed seven bad calls. Five landed
one byte before the info getter, cleared `d2` and fell through. The
replay now checks each relative destination and argument, including the
focus tag and both zero arguments. It caught all 41 guest mutations.
The guard, mode, call trace and LCD checks caught 10, 20, 17 and 19
mutations respectively. Both builder tests and 16 staging tests passed;
the builder caught 12/12 mutations. No survivors. The highest CRAP
scores were 21.91 for the JavaScript checks and 24 for Python.

## Builds: reproduce and rebuild

The probe uses [the packed 1.B base](issue-147-e-p3-sdk-port.md#builds-reproduce-and-rebuild)
and the commands in section 5. The stub SHA-256 is
`5096f5ef70d3f4c248c3d6b29f24ccb124e17dd17cef2849da8330568677b8a1`.
The display wrapper SHA-256 is
`9c429a542c8221ecd7afe7df3acb87254dcb3be84b7397b5e00cde358c41a1e3`.
The two adjacent stubs together occupy 122 bytes, SHA-256
`d1ed268108922086aded3871d78e13af55693b327627d4948187f093594001ca`.
No standalone firmware build. For the camera-tested combined image, see
the [positioned build and rebuild commands](issue-211-e-p3-ten-art-slots.md#positioned-aids-and-art-timer)
and the [camera results](../releases/e-p3-v2.7-test.md#grouped-camera-trials).
The owner did not report separate results for each eye or Myset.

| Build spec | Firmware SHA-256 | Pinned | State |
|---|---|---|---|
| `builds/e-p3-v27-ten-position.json` | `42ff492d3be0972fc2f0197577e4c8514d05f18df945f0d035b89ce0e8cd3683` | yes | Face Priority passed on camera |
| `builds/e-p3-v27.json` at `38cae74` | `6f1376fdb972376bf982c33379b9582fea697d1bb778b60bd7d2d64d86c16ab3` | no | superseded |
| `builds/e-p3-v27.json` at `eed3722` | `2428db5f9eb7a573c78dc323bb58a29627d396f67c13f1f365885ac64b8ddb5e` | no | superseded; MF displays failed |
| `builds/e-p3-v27.json` at `10c828c` | `66f1c9c63bc4176f13debe3147885ca46c21bd3ccfe744e1cc3a12adbfe12c43` | no | superseded |
| `builds/e-p3-v27.json` | `15818364612284a2136d85222a24190acfde8838e0779fabbe89f1c5042c2790` | yes | built, emulator only |

The [combined build](issue-201-e-p3-min-shutter.md#builds-reproduce-and-rebuild)
uses the eight edits above after moving MIN SHUTTER. The spec builder
relinks both face stubs and the frame selector. Operations 582–589 (zero-based) match the addresses,
original bytes or digests, and replacement bytes of `face-display.json`.
