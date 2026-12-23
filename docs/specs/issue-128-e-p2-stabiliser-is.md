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

## 6. Tests and quality of the code written

`research_notes/E-P2 port/test_port_ep2.py` (44 tests, all pass): the IS build pinned by image sha256, stub content (prm 0x3151 in both
stubs), every site's stock check. Coverage (branch) of `area_base.py` 100 %, porter 86 %; CRAP: no function over 30 (see #127 s0.6).
Mutation testing not run: owner decision (2026-12-23); not needed for this issue (8 ops, every byte pinned by the sha256 test).
