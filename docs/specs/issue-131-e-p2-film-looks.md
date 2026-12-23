# #131 [E-P2][2.7] Built-in film looks in ART slots and Picture Mode, bursts blocked, SD-card looks: spec (research, 2026-12-24)

Labels: **V** verified (disassembly, twin, two methods, identical bytes), **I** inferred (reason), **U** unknown (what settles it).
E-P2 (E070) fw 1.3, block 0 base 0x6F181420. Porter: `research_notes/E-P2 port/` on board/127 (`port_ep2.py`, `area_film.py`); ids and
tables: `docs/specs/issue-127-e-p2-address-table.md` section 0.

## 1. E-P1 reference

| | |
|---|---|
| Features | E-P1 #12, #13, #8 (2.1-2.3) and the SD look loader (2.3, `LOOKS/ARTn.LUT`): six looks (LEICA M, PRO-MIST, ORANGE & TEAL, EVERYTHING, TRI-X 400, CINE 800) in ART 1-6 and in the P/A/S/M Picture Mode list; bursts blocked while a look is active; smooth preview (#9); per-slot settings from the ART dial |
| E-P1 2.7 ops | `e-p1-v27-overlays14` ops 27-137 (= xpn21 ops 29-139; identical bytes, resolved by `port_ep2.ix`) |
| Research / builders | `research_notes/E-P1 art filters in PASM/` (route A, `a2_spec.py`), `E-P1 SD loader/` (`loader6.s`), `burst/burst_block.py`, `ep1-film-mod` tables |

## 2. What the E-P2 port changes (all from `area_film.py`, each with its check)

| Part | E-P1 | E-P2 | Label / evidence |
|---|---|---|---|
| Look tables (curves, wheels, 6-axis, matrix, WB), ops 27-41, 45-53, 61 | 0x6F2F7B60-0x6F310xxx | same tables at delta **+0xD514** (curve block) / **+0xD554** (wheel / matrix / WB block) | V: each site inside a run of 1-19 KB identical on both bodies |
| English labels (ops 42-44, 54-56) | texts 58-63 | texts **59-64** (same strings), records block 1 0x2C71A0-0x2C7224 | V: text alignment + equal strings |
| PRO-MIST blend weights (57-60) | 0x6F534A53 / 0x6F56F86A | LV 0x6F55F694 / 0x6F55F69A, still 0x6F59CB8D / 0x6F59CB93 | V: unique loosened run + twin (`located`) |
| ART live-view jump table (62, 63) | 0x6F595A98 (codes 69-84) | **0x6F5CBDA0** (codes 69-88; the E-P2 adds Diorama 86, 88), entries of codes 73 / 82 -> POP ART handler 0x6F55C1B7 | V: the 16 shared codes have the same handler classes |
| Per-slot settings stub (69) + getter sites (70-80) | 0x6F1B4000 + 11 sites | stub at **0x6F33C300** (D2: out of #85's 0x6F1B4000 claim), sites 0x6F21EF04 ... 0x6F55B215 | V: each getter call loads the same prm (0x8119, 0x9CC9, 0x8889, 0x9CD9, 0x9719) and has equal masked bytes |
| SD loader (81) | 0x6F1B3000, queue constant 0x22660EA5 | 0x6F1B3000; card-ready flag **0x60415CF8**, cache clear **0x6F1FC964**, RPC client **0x6F1BCBCE**; the E-P2 has no queue constant: `movhu (0x6F1AC86C),d0` (file-service queue id cell, file-task init 0x6F22FAB6) | V (twins of the mount code and the whole-file read path; 36 RPC callers load the cell) |
| Loader constants (64-68), per-slot descriptor (82), vignette records (83) | pocket A | same addresses; descriptor at **0x6F33C380** with E-P2 table addresses and text entries | V |
| Route A getter stub (95) + 14 getter sites (96-109) | 0x6F1B2200 | same address; **`cmp 7,d0` -> `cmp 8,d0`, `add -7,d0` -> `add -8,d0`**: the E-P2 has **7** stock Picture Modes (raw / code 7 is stock), film looks are raw values and codes **8-13** | V (value record 0x6F4D4954: 7 values of 64 B, codes 0-7) |
| Picture Mode lists (110-131) | 0x6F330600 | rebuilt from the E-P2 tables at **0x6F33B100-0x6F33BB1F**: value list 13 x 64 B, codes 13, op-52 list 17 records (entry 0x6F48E858 of setting 175), pop-up 363 with 13 rows (5 per page), six value elements | V (built by the E-P1 recipe from E-P2 stock records, shapes asserted) |
| Free elements for the six value texts | 1241-1244, 536, 537 | **1238-1241, 538, 539** (aligned; each slot points at the empty record 0x6F4878D4) | I: raw u16 occurrences in the E-P2 data area 1, 1, 4, 1, 2, 2 (the E-P1 slots, camera-passed: 1, 1, 4, 2, 6, 2); camera step C-F3 |
| Burst rules (132-137) | 48 rules, dependency table 46 | rebuilt at **0x6F33E000** (2,244 B): the E-P2 has **50** rules (Diorama) -> 68; dependency table 0x6F4A953C 47 -> 48 entries (`cmp 47` at 0x6F3BE1D5 / 0x6F3BE1D8) | V: `burst_model` replays the rule matcher (looks 8-13 block sequential, stock modes 1-7 keep bursts, bulb wins, ART incl. Diorama blocks bursts) |
| Vignette from the LUT file (84-94) | stub `vig.s` in the Pin Hole post-pass | **dropped** | the E-P2 post-pass 0x6F59CF33 is a different build (frame 52, ctx in d3, struct at (8,sp), extra cache calls, two more art codes in the chain): a rewrite of vig.s, not a relocation. Stock Pin Hole (CINE 800) keeps its vignette. Decision D1 |
| Op 101 (one getter site) | 0x6F1FEE3E region | **dropped**: the E-P1 code 0x6F1FE500-0x6F1FFC00 holding it has no E-P2 counterpart (8 vs 9 WB-gain callers, 18 vs 21 prm-0xC011 reads) | V absence; effect: none known (I) |

Ids: settings 174 -> 175 (PICTURE MODE), 168 -> 169, 261 -> 263, 35 / 65 / 5 unchanged (prm tags). Element 363 (pop-up) is the same id.

### 2.1 The loader's trigger in a single-feature build (new, to write)

On the E-P1 the loader runs from the live-view hook through its trampoline 0x6F1B3000 (`call 0x6F1B300C; jmp 0x6F1B1F20`, the peaking
trampoline replays the hook and returns). In the E-P2 2.7 build that hook is the shared C image's (`.lvhook` at **0x6F559FF4**, live-view
agent, #136), which must call **SD_BODY 0x6F1B300C** (#127 s0.2). For the **film-only test build** two ops come from `area_filmhook.py` (single-feature only: it ports xpn21 op 5 and op 430, so
`collect` refuses it next to the live-view agent's area):
1. 0x6F559FF4 (9 B, stock `00 4208 fca430094760` = `clr d0; mov d0,(8,sp); mov (0x60470930),d0`) -> `jmp 0x6F1B3000` + 4 x `cb` (nop);
2. 0x6F1B1F20 (free in this build) -> the replay `clr d0; mov d0,(8,sp); mov (0x60470930),d0; jmp 0x6F559FFD` (14 B).
The 9 replayed bytes are whole instructions and no branch targets their middle (#127 s4, I: canary C-F6 confirms).

## 3. Memory placement (E-P2, all 0xFF in stock, `port_ep2.check_free`)

pocket A 0x6F1B1A00-0x6F1B3FFF (identical addresses: start-up stub, route A stub 0x6F1B2200, loader 0x6F1B3000-0x6F1B3432 and its
constants up to 0x6F1B3B00); pocket B 0x6F33B100-0x6F33BB1F (route A data), 0x6F33C300-0x6F33C48F (per-slot stub + descriptor), 0x6F33E000-
0x6F33E8C3 (burst block). No stock word or rel32 points into them (two data hits read and recorded: 0x6F1ACB3D, 0x6F23CA9C, 0x6F32DFEE;
0x6F1BBB48 is mid-instruction). Conflicts: #85 keeps 0x6F340400-0x6F3427FF; the live-view agent's peaking / screen-aids data are at
0x6F338500-0x6F33AC90 (parked placement, #127 s6.3) and do not overlap; the SDK lvhook (#136) replaces op 1 of 2.1 in the combined build.

## 4. Build recipe

```sh
python3 -I "research_notes/E-P2 port/port_ep2.py" --areas area_base,area_film,area_filmhook --name e-p2-v27-film --out builds/e-p2-v27-film.json
python3 -I tools/make.py builds/e-p2-v27-film.json
```
Output (2026-12-24, pinned in `test_port_ep2.py`): **105 ops, 11,253 bytes, image sha256
`6c47b5bcf6528dea86ba3d68d41f741edf87789387f44a6353c765e02a34e5e5`**; 12 E-P1 ops dropped with their reason (vignette 11, op 101).
Without `area_filmhook` (the form the combined 2.7 build takes): 103 ops, sha256 `6047a944...a9b3a`.

## 5. Emulator checks and camera test

Existing (#166): setting 175 -> tag 0x9481, EXIF serializer. To add (#174, entry points and expectations):
- route A: call the getter site 0x6F21F128 with the settings model PICTURE MODE = 8..13 -> the stub 0x6F1B2200 returns ART codes
  70, 69, 71, 72, 74, 73; PICTURE MODE 1..7 -> the stock value (stock modes untouched);
- menu: the Picture Mode pop-up element 363 lists 13 rows; values 8-13 select and read back through the op-52 list;
- burst: the rule matcher 0x6F3BE1B6.. over the new block gives SEQ -> single for looks 8-13 and for ART 69-74/86; the dependency lookup
  finds 175 -> 2053 (`burst_model` is the host version of this check, already run by the porter);
- loader: with a modeled card holding `LOOKS/ART1.LUT`, the live-view hook path reaches 0x6F1B300C, reads the file through 0x6F1BCBCE with
  the queue id from 0x6F1AC86C, writes the slot descriptor 0x6F33C380.. and returns through 0x6F559FFD with the stack restored.

Camera (owner's E-P2; plans `docs/releases/` of the E-P1 2.3 / 2.6 film builds as the template):

| # | Do | Pass |
|---|---|---|
| C-F1 | Flash, FIRMWARE | BODY 2.6 |
| C-F2 | ART 1-6 each, shoot JPEG+RAW | each look as on the E-P1 (owner's reference shots); `tools/photo_check.py` |
| C-F3 | P mode, Picture Mode list | 7 stock modes, then the six looks by name; each selectable, row shows the name |
| C-F4 | P with a look, drive = sequential | bursts blocked (single); stock modes still burst |
| C-F5 | ART 2 (PRO-MIST) live view vs shot | blend weights as on the E-P1 |
| C-F6 | `LOOKS/ART1.LUT` on the card, power on, live view | the look changes to the file's; no hang; live view smooth |
| C-F7 | Regression: P/A/S/M/iAUTO/SCN/movie, playback, menus, power cycle, OK-held updater | as stock |

Open camera-only: C-F3 slot freedom of 1238-1241 / 538 / 539 (I), C-F6 (no E-P2 loader run yet), C-F2 colour equality (the ISP blocks
are the same TruePic V, I).

## 6. Decisions

| # | Decision | Default |
|---|---|---|
| D1 | Vignette from LUT files on the E-P2 | dropped for 2.7 (stock CINE 800 vignette stays); a vig.s rewrite is a follow-up issue |
| D2 | The 7th E-P2 stock Picture Mode stays first in the list, looks follow as 8-13 | yes (Fn and EXIF use 8-13 too) |

## 7. Tests

`test_port_ep2.py` pins the film + EXIF build (105 ops, sha256 `c8237139...b098a`, which contains every film op) and checks ids, the route
A stub fixes and the porter's refusals; 42 tests pass. CRAP of `area_film.py`: highest `route_a_menu` 22.4, `burst` 18.2 (under 30).
Mutation testing not run: owner decision (2026-12-23). It is not needed before the build: the tables are copied from E-P2 stock with
shape asserts and the result is pinned byte for byte.
