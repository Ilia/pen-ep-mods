# #128 [E-P2][2.7] Stabiliser follows the IS setting: spec (research, 2026-12-24)

Labels: **V** verified (disassembly, a twin match, two methods), **I** inferred (reason given), **U** unknown (what settles it).
Body: E-P2 (E070) fw 1.3, block 0 base 0x6F181420. Everything here comes from `research_notes/E-P2 port/` on branch board/127
(`port_ep2.py`, `area_base.py`, `area_is.py`) and the address table `docs/specs/issue-127-e-p2-address-table.md` section 0.

## 1. E-P1 reference

| | |
|---|---|
| Feature | E-P1 #3 (2.5, ST-02): IS OFF = the stabiliser is not started, no blinking IS icon; IS 1/2/3 = stock. Switching IS OFF hides the damage blink at once; ON again shows it |
| "IS menu greyed" (issue title) | E-P1 #4 (ST-03) was **closed as not planned** by the owner (2026-12-07): the IS setting decides instead of greying (comment on #4). Parity therefore means #3 only; no greying op exists in E-P1 2.7 |
| E-P1 2.7 ops | `e-p1-v27-overlays14` ops 138, 139 (bc_init redirect + 29-B stub at 0x6F1B4800), 149, 150 (UI status wrapper hook + 60-B blink-mask stub at 0x6F1B4840); same bytes as xpn21 ops 140, 141, 155, 156 |
| Research | `research_notes/E-P1 IBIS follows IS/README.md` (start-up path, setting 429 / prm 0x3151), `runtime-off.md` (blink mask) |
| Today on the E-P2 | `builds/e-p2-no-ibis-v14.json` (camera-passed 2026-12-04): stabiliser type forced to 0 at the setter 0x6F1BD178 (block-0 0x3BD59 `01 -> 00`). The 2.7 build replaces this by the follower: **the v14 edit is not carried over** (as on the E-P1, where the 0x2B8FE edit was dropped) |

## 2. E-P2 addresses (all V unless marked)

| Item | E-P1 | E-P2 | Evidence |
|---|---|---|---|
| bc_init | 0x6F1E5948 | 0x6F1E69D3 | single call in the start-up task, E-P2 `dd bbb80200 0004` at 0x6F1BB118 (#127 curated, two methods) |
| bc_init call (rel32 patched) | 0x6F1BAF03 (rel32 at +1) | **0x6F1BB118 (rel32 0x6F1BB119)** | stock `dd bbb80200 0004` = `call 0x6F1E69D3,[],4`, same form as E-P1 |
| stabiliser type cell | 0x60191E2C | 0x60391EC8 | the E-P2 setter `mov 1,d0; movhu d0,(0x60391EC8)` (bodies/e-p2/NOTES.md, the v14 edit) + 2/2 references paired |
| IMAGE STABILIZER setting | 429, prm 0x3151 | 431, prm **0x3151** (same tag) | `port_ep2.setting(429) == 431` by prm tag; #166 emulator check reads id 431 -> tag 0x3151 on the E-P2 (V) |
| settings getter | 0x6F1C0401 `[d2,d3],12` | 0x6F1C1124 `[d2,d3],12` (1384 callers) | pair + run + callers + twin (sdk_map) |
| status read | 0x6F1E60A8 | 0x6F1E7129 | pair + callers 4/4 |
| UI status wrapper hook | 0x6F350C34 `dd7454e9ff 8008` | **0x6F377CC2** `dd67f4e6ff 8008` = `call 0x6F1E7129,[d2],8` | the 40 bytes decode the same with the call target masked; back address 0x6F377CC9 (`mov d0,d2`) |
| Free space | 0x6F1B4800-0x6F1B48FF (pocket A) | the same addresses, 0xFF in E-P2 stock | #127 s6.3 (pocket A identical on the E-P2) |

## 3. Patch design and placement

Reused unchanged: both stubs, instruction for instruction (relocated by `port_ep2.reloc`, which re-points every address operand and
branch and checks every call's register list and frame against the E-P2 callers of the target). Changed: only addresses
(getter, type cell, bc_init, status read, back address). The prm tag 0x3151 is the same on both bodies.

| E-P2 op (block 0 offset) | Stock bytes | New bytes | What |
|---|---|---|---|
| 0x39CF9 (0x6F1BB119) | `bbb80200` | `e896ffff` | rel32 of `call 0x6F1E69D3` -> the stub 0x6F1B4800 |
| 0x333E0 (0x6F1B4800, 29 B) | 0xFF | `2c5131 9000 04 dd1ec90000c0 0c a000 c909 00 fc83c81e3960 dcbb210300` | `mov 0x3151,d0; mov 0,a0; clr d1; call 0x6F1C1124,[d2,d3],12; cmp 0,d0; bne +; clr d0; movhu d0,(0x60391EC8); jmp 0x6F1E69D3` |
| 0x1F68A2 (0x6F377CC2, 5 B) | `dd67f4e6ff` | `dc7ecbe3ff` | `jmp 0x6F1B4840` (the 2 trailing stock bytes `80 08` are unreachable, as on the E-P1) |
| 0x33420 (0x6F1B4840, 60 B) | 0xFF | see `area_base.ports_is` output | status, raw IS value, mask bit 15 when IS == 0; set it when IS != 0 and the type cell is 0 (not started this boot) unless overheat; `jmp 0x6F377CC9` |
| plus the version marker | | | `area_base`: BODY 2.6 digits (0x6F395BCC / 0x6F395BD8) and the start-up stub at 0x6F1B1A00 reached from 0x6F1BB2FB (replays `call 0x6F54DB08`) |

Conflicts: none with the other E-P2 2.7 issues (pocket A 0x6F1B4800-0x6F1B48FF is this feature's alone; the Fn stubs start at 0x6F1B4900).
In the combined 2.7 build the start-up stub is the SDK's (`.startup`, live-view agent #136): the version marker then comes from the SDK,
and `area_base`'s stub is used in this single-feature build only (`port_ep2` allows a replaced xpn21 op only outside the whole build).

## 4. Build recipe

```sh
# links of #127 s0 (firmware/*.BIN, build/toolchain, build/OLY_E_0{68,70}_*, build/xmap-e068-e070.i32)
python3 -I "research_notes/E-P2 port/port_ep2.py" --areas area_base,area_is --name e-p2-v27-is --out builds/e-p2-v27-is.json
python3 -I tools/make.py builds/e-p2-v27-is.json
```
The porter checks: every E-P2 site's stock bytes (or the stated counterpart), new bytes over 0xFF only inside the allowed ranges, no stock
word or rel32 pointing into new bytes, `make.apply` + `make.verify`. Expected result (pinned in `test_port_ep2.py`): **8 ops, 122 bytes,
image sha256 `fda7b6a4c82fbdb601065ded58241acb57661686f590170a547b7c8294fa6ca7`**. Description: "BODY 2.6 marker, stabiliser follows IS".

## 5. Emulator checks (before the card) and camera test

Existing (#166 `emulator/check_pen.mjs`, run by `tools/make.py`): setting 431 -> tag 0x3151 lookup, EXIF serializer (unchanged path).
To add (#174, emulator parity): entry 0x6F1B4800 with the settings model IS = 0 -> the type cell 0x60391EC8 reads 0 and control reaches
0x6F1E69D3; IS = 1 -> the cell is untouched (1). Entry 0x6F377CC2 with the status read stubbed to 0x8001 (damage) and IS 0 -> returns bit 15
clear; IS 1 -> bit 15 set; status 0x0001 with IS 1 and type 0 -> bit 15 set; 0x4001 (overheat) unchanged. Fails on a candidate whose stub
reads setting 429 by id instead of the tag (control).

Camera (owner's E-P2, broken stabiliser, the body that passed v14):

| # | Do | Pass |
|---|---|---|
| C1 | Flash; MENU > FIRMWARE | BODY 2.6, normal start |
| C2 | IS OFF, power cycle | no blinking IS icon, no stabiliser noise, shots normal |
| C3 | IS OFF -> I.S. 1 in the menu (no restart) | the blink appears at once (damaged unit) |
| C4 | I.S. 1 -> OFF | the blink goes at once |
| C5 | IS OFF, power cycle with OK held and the stock file on the card | the updater runs (stock NON_STAB path, as v14) |
| C6 | Regression: P/A/S/M/ART shots, playback, menu, power off/on; `tools/photo_check.py` | all decode |

Open camera-only questions: none beyond C2-C5 (behaviour of a damaged stabiliser unit is by construction the v14 / E-P1 behaviour).

## 5.1 The owner's E-P2: broken stabiliser, runs `e-p2-no-ibis-v14` (owner, 2026-12-25)

The body shows BODY 1.4 and runs `e-p2-no-ibis-v14` (type byte 0x3BD59 `01 -> 00` and the marker). Its stabiliser is broken (red IS icon
blinks on stock). There is no stock flash first: the 2.7 candidate goes straight over v14. Going back to stock from v14 has never been
tried on this body (`bodies/e-p2/NOTES.md`, Next).

**Where the stub runs (V, disassembly of E-P2 stock).** One straight-line start-up function calls, in order: the type setter
`call 0x6F1BD178` at 0x6F1BAF04 (writes 1 to 0x60391EC8; v14 makes it write 0), bc_init `call 0x6F1E69D3` at **0x6F1BB118** (our stub
0x6F1B4800 sits in front of it), then the updater decision `call 0x6F1ECC51` at **0x6F1BB235** (returns 1: prints `[usr]firmup` and
the card updater runs; else `Usr1_1` and the normal start). There is no branch or return between them. So, as on the E-P1 (#6 section
2.3, family "PRE"), the stub runs **on the update path, before the decision**, and the updater sees whatever type the stub left. The
updater's two type tests (0x6F1ED150, 0x6F1ED671, NOTES lines 50-55) skip the stabiliser firmware step (`NON_STAB`, `BURE_FUZAI`) when
the type is not 1. Pocket A (0x6F1B4800) lies below the start-up code itself in the range copied at reset, so the stub is loaded on both
paths (the E070 gate's loaded-bytes row passes and the start runs through the stub natively).

**What the type is, measured (V, E070 lab, `research_notes/E-P2 emulator/is_updater.mjs`, one start each to live polling):**

| Image | Type after the setter | Type at bc_init | Type at the updater decision | Commands to the stabiliser unit (0x6F1E7A7D) |
|---|---|---|---|---|
| stock 1.3 | 1 | 1 | 1 | 7 |
| `e-p2-no-ibis-v14` | 0 | 0 | 0 | 0 |
| #128 build, IS OFF | 1 | **0** | **0** | **0** |
| #128 build, IS ON | 1 | 1 | 1 | 11 |

Every read of the type through its getter 0x6F1BD183 comes after bc_init (all from 0x6F1E722D), so the setter's 1 is never seen in the
IS OFF case. The lab has no stabiliser unit: commands are counted, not answered, and the IS ON count (11 against stock's 7) is not a
camera prediction.

**(a) IS OFF on this body = v14.** Same type at the start and at the decision, no command to the unit, and the #3 blink mask clears the
damage bit while IS is 0 (gate row "stabiliser: start type and UI status, 16 cases"). Camera step S1 of the test sheet confirms it.

**(b) Flashing away from the 2.7 candidate later** (to stock or to the next build). The updater that runs is the candidate's own block 0,
which is stock code. Audit of `builds/e-p2-v27-classic.json` (413 ops, 2026-12-25): no op in the updater window 0x6F1ECA00-0x6F1EE200; in the start-up function before the decision only this stub's rel32 at 0x6F1BB119; the start-up hook 0x6F1BB2FB lies in the normal-path task after the decision; the other 69 kernel-range edits are look tables and getter sites (the E-P1 audit's KERN class: loaded on both paths, reached by the updater not shown, as on the E-P1). The SDK half adds its own ops; the final combine must repeat this audit.

| IS setting when flashing away | Type the updater sees | Updater path | Evidence on this body |
|---|---|---|---|
| OFF | 0 | stabiliser step skipped (`NON_STAB` / `BURE_FUZAI`), as v14's updater will do when the candidate is flashed over v14 | V lab + V disassembly; on a camera, the v14 -> candidate flash is the first run of this path on an E-P2 (the E-P1 ran the same path for every flash from v15 to v24) |
| ON | 1 | the stock path: the updater runs its stabiliser firmware step on the broken unit | the stock updater did exactly this twice on this body (BODY 1.0 -> 1.3 and 1.3 -> v14, type 1 both times) and both updates ran to the end (NOTES test log); what the step itself did on the broken unit is not known (I: it did not stop the update) |

**Decision: no extra patch is needed**, and none is made. Forcing type 0 on the update path regardless of IS would mean a new edit in
the decision branch (for example at 0x6F1BB241, the `[usr]firmup` side), an edit on the updater path that no build has had on any body;
it would add risk to the one path that must never fail, to remove a risk the body has already passed twice. Instead the flashing guide
says: **set IMAGE STABILIZER to OFF before flashing away** (already on the E-P1 pre-flash list). If the owner forgets, the update takes
the stock path this body has completed twice. If the owner wants the forced type 0 anyway, it is a small stub at that branch plus an
OK-held camera step; ask before building it.

**(c) Camera test runs with IS OFF.** Any IS ON step is marked "working stabilisers only"; on this body IS ON shows the blinking red IS
icon (as stock), which is not a failure.

## 6. Tests and quality of the code written

`research_notes/E-P2 port/test_port_ep2.py` (56 tests, all pass): the IS build pinned by image sha256, stub content (prm 0x3151 in both
stubs), every site's stock check. Coverage (branch) of `area_base.py` 100 %, porter 86 %; CRAP: no function over 30 (see #127 s0.6).
Mutation testing not run: owner decision (2026-12-23); not needed for this issue (8 ops, every byte pinned by the sha256 test).

## Builds: reproduce and rebuild

**2.7 beta 1:** The owner confirmed IS stayed off on the first combined candidate. The beta was tested on
the same E-P2 with IS OFF. A working stabiliser remains untested. See the [pinned build and commands](issue-136-e-p2-sdk-port.md#builds-reproduce-and-rebuild).
The component results below predate the strip corrections; see `f1facbc` for those builds.

| Build | Build spec | sha256 | Pinned | State |
|---|---|---|---|---|
| `e-p2-v27-is` | `builds/e-p2-v27-is.json` (8 ops) | `fda7b6a4c82fbdb601065ded58241acb57661686f590170a547b7c8294fa6ca7` | not pinned | built; E070 gate 150 / 150 (2026-12-25); not on a camera |
| `e-p2-v27-classic` | `builds/e-p2-v27-classic.json` (413 ops) | `405080e2f09453887ccc57aa1125c542a02af9004edcad8ebc6e47886d84609c` | not pinned | built; E070 gate 164 / 164, vignette run 26 / 26, Japanese KNOWN line (2026-12-25); not on a camera |

`e-p2-v27-classic` is this issue's part merged with the other five classic parts (#128 #131 #132 #133 #134 #135) by `tools/merge_specs.py`
(0 conflicts); it is the input of the final E-P2 2.7 combine with the SDK half. Neither build is staged for a card.

1. Firmware from the build spec: `python3 -I tools/fetch.py e-p2` then `python3 -I tools/make.py builds/e-p2-v27-is.json` (unpinned, so
   `make.py` runs the E070 gate: `check_pen.mjs`, `check_e070.mjs`, `check_e070_live.mjs`, and `artvig-run.mjs` for specs with the vignette;
   through `.pen-heavy-tools/heavy.sh`). Output `build/e-p2-v27-is/card/DCOLYMP/E0709999.BIN`.
2. The build spec from its sources: `sh "research_notes/E-P2 port/make_parts.sh" builds is classic` (through `calm.sh`), run and checked on
   2026-12-25: it regenerates both specs byte for byte. The builder is `research_notes/E-P2 port/port_ep2.py` with the areas in `make_parts.sh` (needs the #127 s0 links: `firmware/*.BIN`, `build/toolchain`, `build/OLY_E_0{68,70}_*`, `build/xmap-e068-e070.i32`; checks every E-P2 site's stock bytes, new bytes only over 0xFF inside the allowed ranges, no stock reference into them, `make.apply` + `make.verify`).
