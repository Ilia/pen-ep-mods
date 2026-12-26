# #131 [E-P2][2.7] Built-in film looks in ART slots and Picture Mode, bursts blocked, SD-card looks, look vignette: spec (research, 2026-12-24)

**Owner, 2026-12-24: D1 reversed.** A look's vignette is in E-P2 2.7, in all six art slots, ART 2 and ART 5 included; the look decides, no menu
switch. Section 8 is that design. It replaces the "dropped" row of section 2.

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
| Vignette from the LUT file (84-94) | stub `vig.s` in the Pin Hole post-pass, #113 gates | **rewritten for the E-P2, section 8** (owner, 2026-12-24) | section 8 |
| Op 101 (one getter site) | 0x6F1FEE3E region | **dropped**: the E-P1 code 0x6F1FE500-0x6F1FFC00 holding it has no E-P2 counterpart (8 vs 9 WB-gain callers, 18 vs 21 prm-0xC011 reads) | V absence; effect: none known (I) |

Ids: settings 174 -> 175 (PICTURE MODE), 168 -> 169, 261 -> 263, 35 / 65 / 5 unchanged (prm tags). Element 363 (pop-up) is the same id.

### 2.1 The loader's trigger in a single-feature build

On the E-P1 the loader runs from the live-view hook through its trampoline 0x6F1B3000 (`call 0x6F1B300C; jmp 0x6F1B1F20`, the peaking
trampoline replays the hook and returns). In the E-P2 2.7 build that hook is the shared C image's (`.lvhook` at **0x6F559FF4**, live-view
agent, #136), which must call **SD_BODY 0x6F1B300C** (#127 s0.2). For the **film-only test build** two ops come from `area_filmhook.py` (single-feature only: it ports xpn21 op 5 and op 430, so
`collect` refuses it next to the live-view agent's area):
1. 0x6F559FF4 (9 B, stock `00 4208 fca430094760` = `clr d0; mov d0,(8,sp); mov (0x60470930),d0`) -> `jmp 0x6F1B3000` + 4 x `cb` (nop);
2. 0x6F1B1F20 (free in this build) -> the replay `clr d0; mov d0,(8,sp); mov (0x60470930),d0; jmp 0x6F559FFD` (14 B).
The 9 replayed bytes are whole instructions and no branch targets their middle (#127 s4, I: canary C-F6 confirms).

## 3. Memory placement (E-P2, all 0xFF in stock, `port_ep2.check_free`)

pocket A 0x6F1B1A00-0x6F1B3FFF (identical addresses: start-up stub, route A stub 0x6F1B2200, loader 0x6F1B3000-0x6F1B3432 and its
constants up to 0x6F1B3B00); pocket B 0x6F33B100-0x6F33BB1F (route A data), 0x6F33C300-0x6F33C48F (per-slot stub + descriptor), 0x6F33C500-0x6F33C6FF
(vignette module, 324 B used), 0x6F33E000-0x6F33E8C3 (burst block). No stock word or rel32 points into them (two data hits read and recorded: 0x6F1ACB3D, 0x6F23CA9C, 0x6F32DFEE;
0x6F1BBB48 is mid-instruction). Conflicts: #85 keeps 0x6F340400-0x6F3427FF; the live-view agent's peaking / screen-aids data are at
0x6F338500-0x6F33AC90 (parked placement, #127 s6.3) and do not overlap, and neither do its claims of 2026-12-24 (0x6F354600-0x6F354E1F, 0x6F363B00-0x6F363BFF, 0x6F342800-0x6F342BFF, 0x6F359600-0x6F35B5FF,
0x6F4F0000-0x6F4F7FFF); the SDK lvhook (#136) replaces op 1 of 2.1 in the combined build.

## 4. Build recipe

```sh
python3 -I "research_notes/E-P2 port/port_ep2.py" --areas area_base,area_film,area_filmhook --name e-p2-v27-film --out builds/e-p2-v27-film.json
python3 -I tools/make.py builds/e-p2-v27-film.json
```
Output (2026-12-24, pinned in `test_port_ep2.py`): **119 ops, 11,762 bytes, image sha256
`1a6bc2f55c3c494946d23e143fe3842cac2fc01e73f0c92831c879245b6e5fd2`**; two E-P1 ops have no E-P2 op (92: covered by the class table, section 8.3; 101).

**Area list:** `area_film` contains the vignette (it calls `area_vig`). Do not add `area_vig` to `--areas`: the porter refuses its ops as "ported
twice". In the combined 2.7 build leave out `area_filmhook` as well, because the SDK's live-view hook takes its place:
`--areas area_base,area_is,area_film,area_exif,area_aspect` (357 ops, sha256 `34b7bb4f819fbbd905bb348c9f0ef97c8acb714405f18af46c43415382d46cb5`), plus `area_fn`
(#133) when it is written. The builder needs `build/toolchain` (as, ld, objcopy, objdump) for `src/vig_ep2.S`.

## 5. Emulator checks and camera test

Existing (#166): setting 175 -> tag 0x9481, EXIF serializer. To add (#174, entry points and expectations):
- route A: call the getter site 0x6F21F128 with the settings model PICTURE MODE = 8..13 -> the stub 0x6F1B2200 returns ART codes
  70, 69, 71, 72, 74, 73; PICTURE MODE 1..7 -> the stock value (stock modes untouched);
- menu: the Picture Mode pop-up element 363 lists 13 rows; values 8-13 select and read back through the op-52 list;
- burst: the rule matcher 0x6F3BE1B6.. over the new block gives SEQ -> single for looks 8-13 and for ART 69-74/86; the dependency lookup
  finds 175 -> 2053 (`burst_model` is the host version of this check, already run by the porter);
- loader: **runs now** (section 8.5: the loader body 0x6F1B300C on six modeled files). Left for #176: reaching it from the live-view hook on a real
  pass and returning through 0x6F559FFD;
- vignette: section 8.5.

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

Vignette steps V1-V9: section 8.6.

Open camera-only: C-F3 slot freedom of 1238-1241 / 538 / 539 (I), C-F6 (the real card and file service), C-F2 colour equality (the ISP blocks
are the same TruePic V, I).

## 6. Decisions

| # | Decision | Default |
|---|---|---|
| D1 | Vignette from LUT files on the E-P2 | **decided by the owner 2026-12-24: in 2.7, all six slots, the look decides** (section 8) |
| D2 | The 7th E-P2 stock Picture Mode stays first in the list, looks follow as 8-13 | yes (Fn and EXIF use 8-13 too) |

## 7. Tests

`test_port_ep2.py` pins the film build (119 ops) and the film + EXIF build (121 ops) and checks ids, the route A stub fixes, the vignette
module and the porter's refusals; 56 tests pass. CRAP of `area_film.py`: highest `route_a_menu` 22.4, `burst` 18.2 (under 30).
Mutation testing not run: owner decision (2026-12-23). It is not needed before the build: the tables are copied from E-P2 stock with
shape asserts and the result is pinned byte for byte.

## 8. The look's vignette in all six art slots

E-P1 reference: `research_notes/E-P1 SD loader/vignette.md` and `stage5/vig.s` (ART 1, 3, 4, 6; E-P1 2.7 ops 84-94) and E-P1 #113 on branch
board/113 (`docs/specs/issue-113-art-2-5-vignette.md` "As built", `research_notes/E-P1 art vignette/src/artvig.S`: gates SS / GS for ART 2 and
ART 5). A vignette is for photos only on both bodies; live view never shows it. File format unchanged (`docs/look-files.md`: flag bit 3, 64 x
u16 Q10 gains at +574).

### 8.1 How the E-P2 differs (V, disassembly of stock block 0)

1. **One class predicate instead of six-compare chains.** `class(ctx)` **0x6F59C70C** (a0 = ctx, `call ..,[],0`, changes only d0 and a0) reads the
   art code at ctx + 28416 and jumps through the table **0x6F5E53D0** (codes 69-88, one reference, 0x6F59C71B): 1 = light filter, 2 = Pin Hole
   (73 / 82), 3 = Soft Focus, Grainy, Diorama (69, 78, 74, 83, 86, 88), 0 = none. Its 38 callers make only these tests: `> 0` (an art still),
   **`> 1` (buffered)** at 0x6F59F850, 0x6F59FCE8, 0x6F5A433B, and `> 2` (always 4032 x 3024) at 0x6F59BFA3, 0x6F59C2EF, 0x6F59C84A, 0x6F59C9B7. The two
   `cmp d2,d0` callers (0x6F59E755, 0x6F5A3F30) have d2 = 0 (last write `clr d2` at 0x6F59E728 / 0x6F5A3EA1). So changing a slot between 1 and 2
   changes exactly the three buffered decisions, which are the E-P1 sites B, C and D (main JPEG, second encode, rec view).
2. **Dispatcher 0x6F59BEEF** (one caller, 0x6F5A2DC5): d1 = code, a0 = obj, a1 = ctx, a2 = done-flag pointer, d2 = 256, d0 = 0; tests 69, 78, 73, 82, 74, 83,
   86, 88; calls Soft Focus 0x6F59CA41 `[d2,a2],80`, Pin Hole 0x6F59CF33 `[d2,d3,a2,a3],52`, Grainy 0x6F59D0C5 `[d2,a2],80`, Diorama 0x6F59CBB7
   `[d2,d3,a2,a3],104`; common exit 0x6F59BF41.
3. **Pin Hole post-pass 0x6F59CF33, frame 52:** ctx in **d3**, (4,sp) = obj, (8,sp) = struct pointer = sp + 12; struct: (12,sp) map 0x63604A60, (16,sp)
   image, (20,sp) w, (22,sp) h, (24,sp) cw, (26,sp) ch, (28,sp) stride, (32,sp) cancel pointer. Map key test at 0x6F59CF50. Tail from **0x6F59CFED** (needs
   d0 = h, d3 = ctx, a2 = &w, a1 = &cw, (4,sp), (8,sp), (12,sp), (32,sp)): ch = h, stride, aspect crop of ctx[28474], map build 0x6F1EE578
   `[d2,d3,a2,a3],80`, apply 0x6F1EE8E3 `[d2,d3,a2,a3],72`, preview, `ret [d2,d3,a2,a3],52`. Preview-only exit **0x6F59D0B8**.
4. **The extra calls round the apply are a cache protocol.** 0x6F2A3E97 `[d2],4` turns the image address 0xA1E2D260 into its cached alias 0x61E2D260, so the
   apply works through the D-cache; after it, at interrupt level 1 (0x6F19092F(1) ... 0x6F190950(old)), 0x6F2A3E45 `[d2],8` writes back and
   invalidates the whole D-cache. A frame that takes the stock tail gets all of it. **This also settles, for the E-P2, the question that stays open
   on the E-P1** (dirty map lines written over the next still's scratch): the map lines are written back before the preview is made.
5. **Grainy reuses its texture; the E-P1 does not.** 0x6F59D0CD: `cmp 74 ; beq skip ; cmp 83 ; beq skip` with d0 = the previous still's code, where the
   E-P1 test can never skip. The texture lies at 0xA3604A60, **the same memory as the vignette map**. So after an ART 5 still with a vignette, a
   second ART 5 still would blend the vignette map as grain. The E-P1 design needs one more gate on the E-P2 (GK, 8.3).
6. **UI:** the setting-37 tests are U1 0x6F3FBE9D (69, 73, 74, 86, 78, 82, 83, 88) and U2 0x6F4099F8 (69, 73, 74, 86). A third one is new on the E-P2: U3
   0x6F3E784B (69, 73, 74, 86; setting 412 = E-P1 410 while setting 410 = E-P1 408 is 1: the same busy screen, I: the art filter of an in-camera RAW
   edit). A scan of every compare list with 73 or 82 and without 70-72 finds no other test of the buffered set on the E-P2.

### 8.2 Address map

| Item | E-P1 | E-P2 | Label |
|---|---|---|---|
| map build / apply | 0x6F1ED58F / 0x6F1ED8FA | 0x6F1EE578 / 0x6F1EE8E3 | V (twins, same call forms 80 / 72) |
| header clear / table getter T / dither | 0x6F1ED57E / 0x6F1ED575 / 0x6F1ED554 | 0x6F1EE567 / 0x6F1EE55E / 0x6F1EE53D | V (twins); T's only caller is the build (0x6F1EE5F7) |
| stock Pin Hole table | 0x6F2F7B60 | 0x6F305074 | V |
| map, cached / uncached | 0x633E4A60 / 0xA33E4A60 | **0x63604A60 / 0xA3604A60** | V: named at 0x6F59CF35; uncached refs in Soft Focus (0x6F59CB31, 0x6F59CB60), Grainy (0x6F59D14D, 0x6F59D255), Diorama |
| image | 0xA1C0D260 | 0xA1E2D260 | V |
| key code / size / aspect | 0x602682F0 / F2 / F4 | **0x6047CBF4 / F6 / F8** | V: store 0x6F59C736 (caller 0x6F5A29FA, after every still with class > 0), clear 0x6F59C757 (callers 0x6F55A0A1, 0x6F578E7F) |
| ctx code / size / aspect | 28216 / 28220 / 28274 | 28416 / 28420 / 28474 | V |
| preview | 0x6F56F682 | 0x6F59C9A5 `[d2,d3,a2,a3],60` | V (four callers) |
| Soft Focus preview call S / return | 0x6F56F89A / 0x6F56F89F | **0x6F59CBAE** `cdf7fdf03c` / 0x6F59CBB3 (`exthu d0`) | V |
| Grainy preview call G / return | 0x6F56FB15 / 0x6F56FB1A | **0x6F59D1D2** `cdd3f7f03c` / 0x6F59D1D7 (`mov d0,d2`) | V |
| slot records, VPTR, RECTAB, stubs | 0x6F1B3A00, 0x6F1B3E80, 0x6F1B3E84, 0x6F1B3EC0 | same addresses (0xFF in E-P2 stock) | V |

### 8.3 Design (source `research_notes/E-P2 port/src/vig_ep2.S`, `vig_ep2.ld`; builder `area_vig.py`, called by `area_film.py`)

One 324-B module at **0x6F33C500** (budget 0x6F33C500-0x6F33C6FF, 0xFF in stock) and eleven patched sites. Every site is whole stock instructions, no branch in
block 0 lands inside one (rel8 / rel16 / rel32 scan of the sites, V), and the builder refuses any other stock bytes.

| Site | E-P2 | Stock bytes | New | E-P1 counterpart |
|---|---|---|---|---|
| dispatcher | 0x6F59BF0D (8 B) | `a549c81f a552c81b` (cmp 73, cmp 82) | `jmp ta` | A |
| class table, codes 70-73 / 79-82 | 0x6F5E53D4, 0x6F5E53F8 (16 B each) | 1, 1, 1, 2 (0x6F59C725 / 0x6F59C729) | `cls` x 4 | B, C, D |
| map key test | 0x6F59CF50 (10 B) | `a049 4720 c806 a052 c91e` | `jmp pk` | P |
| table getter | 0x6F1EE55E (6 B) | `fcdc7450306f` | `mov (VPTR),a0` | T |
| Soft Focus preview | 0x6F59CBAE (5 B) | `cdf7fdf03c` | `jmp ss` | #113 S |
| Grainy preview | 0x6F59D1D2 (5 B) | `cdd3f7f03c` | `jmp gs` | #113 G |
| Grainy texture reuse | 0x6F59D0CD (8 B) | `a04ac812 a053c80e` | `jmp gk` | **none, E-P2 only** |
| UI | 0x6F3FBE9D (32 B), 0x6F4099F8 (16 B) | setting-37 chains | `call vh,[a2],4 ; cmp 0,d0 ; ...` | U1, U2 |
| UI | 0x6F3E784B (16 B) | setting-412 chain | same | **none, E-P2 only** |

| Routine | What it does | Registers |
|---|---|---|
| `vh` (code in d0) | 1 for the always-buffered codes 69, 74, 78, 83 and Diorama's 86, 88; else `sel` | `call ..,[a2],4`; only d0 changes |
| `sel` | RECTAB[code - 69] -> slot record; enable word 0 -> 0; else VPTR = record + 2 and 1 | same |
| `cls` | reached from the class table with d0 = 4 x (code - 69): enable 0 -> class 1, else class 2, through the stock returns | d0, a0, as stock |
| `ta` | a slot with its vignette on -> Pin Hole's post-pass; all others go back to the stock tests 74, 83, 86, 88 with d0 = 0 | a0, d1, a1, a2, d2 kept |
| `pk` | replays `mov a1,(32,sp)`; the map is kept only after a still of the **same code** (then the stock size / aspect test); sets VPTR either way | a0, d0, d1, a1: all reloaded by the stock code |
| `vig` | `call vig,[d2,d3,a2,a3],52` with a0 = obj: fills Pin Hole's frame (8.1 item 3), clears the map header, w = cw = 4032, h = ch = 3024, `jmp 0x6F59CFED` | frame saved by the call |
| `ss` / `gs` | enable word 0 -> the stock preview call and return (the slot stays stock); else `ts` / `tg` -> `vig` -> the same return point | d1 only |
| `gk` | last still not Grainy -> make the texture (stock). Last still Grainy: enable word 0 -> reuse it (stock), else **make it again**, because the vignette map was built over it | d1 only |

Consequences, the same as on the E-P1: Pin Hole's slot (ART 6) without a vignette in its look takes the direct path and has none; a slot with one is a
buffered still (Pin Hole's develop, map, apply; slower save). RECTAB has no entry for Diorama, so ART 7 and codes 85-88 stay stock.
In P / A / S / M the art code in ctx comes from route A, so a Picture Mode look gets its vignette too; the UI tests read setting 37 and do not
follow there (as on the E-P1).

Data (pocket A, unchanged from the E-P1): records 0x6F1B3A00 + 192 x slot (image bytes 0 = off; ART 2 = 0x6F1B3AC0, ART 5 = 0x6F1B3D00), VPTR 0x6F1B3E80
(first value 0x6F305074), RECTAB 0x6F1B3E84. The SD loader fills the records from `LOOKS/ARTn.LUT`, unchanged (op 81, descriptor 0x6F33C380). REC2 / REC5 are
read from RECTAB by the builder, not typed in.

### 8.4 Map, key and scratch over a sequence of stills

| Previous -> next still | Map | Why |
|---|---|---|
| same slot, ART 1 / 3 / 4 / 6, vignette on | reused | same code, size, aspect; the table is fixed per boot |
| other slot with a vignette -> ART 1 / 3 / 4 / 6 | rebuilt | the key holds the other code |
| anything -> ART 2 / ART 5 with a vignette | rebuilt | `vig` clears the header; Soft Focus / Grainy wrote over the area |
| ART 5 -> ART 5 with a vignette | grain made again, then the map rebuilt | `gk` |
| ART 5 -> ART 5 without a vignette | grain reused | stock |
| ART 2 / ART 5 with a vignette -> Diorama (ART 7) | Diorama keeps its own key test (86 / 88) and struct | stock |

### 8.5 Emulator check (exists: `emulator/ep2/artvig.mjs`, `artvig-run.mjs`; for #176 to wire into `make.py`)

```sh
node emulator/ep2/artvig-run.mjs builds/e-p2-v27-film.json --self-test      # a few minutes; any E-P2 spec that contains area_film
node emulator/ep2/artvig-run.mjs builds/e-p2-v27-film.json --quick          # codes, UI tests, loader chain: seconds
```
It runs on the E-P1 lab's CPU core (`build/ep1-lab/core/emu`) with the **candidate's own bytes**: loader, dispatcher, class predicate, the three
post-passes, the module, map build with its dither, apply at 4032 x 3024, key store. The control is the same spec without the module's ops.
Final run on the committed files: film build 26 of 26 lines ok (self-test included), combined build 23 of 23.
Exports for #176: `checkCodes`, `checkLoader`, `checkGates`, `runStills`, `checkStill`, `breakImage`, `broken`.
Modeled: develop, resize, blend and grain-texture jobs, heap, kernel pool, file service, the cache write-back (its place in the order is checked), preview.

| Check | Expected | Result 2026-12-24 (film build / combined build) |
|---|---|---|
| Class predicate and three UI tests, codes 60-95, look off and on | light and Pin Hole codes 1 / 2 by the look; 69, 74, 78, 83, 86, 88 = 3; 85, 87 = 1; others 0; d1, a1, stack kept | pass / pass |
| Loader to photo: six files (vignette + name, vignette, name only, none, a gain of 1025, vignette) | requests `LOOKS`, `ARTn    LUT`; records 1, 2, 6 on in both aliases, 3, 4, 5 off; the stills follow; the card is read once | pass / pass |
| Three gates, all 65,536 enable values | 0 -> stock call and return; else the module; texture gate also by last code 74 / 83 / 0 / 70 | pass / pass |
| Slot off: ART 2, ART 5, ART 5 again | same RAM, scratch and preview as the control; 5, 8, 11 instructions more; grain made once, then reused | pass / pass |
| Slot off: ART 1, ART 6 | no post-pass (direct path) | pass / pass |
| Slot on: ART 1-6, codes 69-74, 78, 79, 83, enable 1 and 0x8000 | corner / centre = the slot's table (0.044-0.685, within 0.02), chroma and centre unchanged, order build, apply, write-back, preview | pass / pass |
| Sequence: same slot, other slot, after ART 2 / 5, other aspect | map kept only for the same slot, size and aspect | pass / pass |
| ART 5 twice with a vignette | grain texture made both times; the blend reads grain, not the map | pass / pass |
| Crops: 16:9; code 9; code 8 | the corner sits at the crop corner (film: 2268 x 3024, 4032 x 2880; combined: **XPN 4032 x 1488, 21:9 4032 x 1728**) | pass / pass |
| Self-test: texture gate removed; plain jump at Soft Focus; map key always "same" | each rejected | 3 of 3 rejected |

Cost in instructions: map build + apply 235 M per still, 134 M when the map is kept (ART 1, 3, 4, 6 repeated). Stock Pin Hole: 217 M with the built-in table.

Not in the emulator: the D-cache itself, hardware jobs, encoder, burst machinery (bursts stay blocked), CPU clock, task stack size, U3's screen.

### 8.6 Camera steps (test looks: the E-P1 set on board/113, `research_notes/E-P1 art vignette/looks/`, same file format)

| # | Do | Pass |
|---|---|---|
| V1 | Set `none/`: one shot each in ART 2, ART 5, ART 6, ART 1 | no dark corners beyond the lens's own; ART 2 glow, ART 5 grain and black and white; ART 6 has **no** vignette and saves faster than stock |
| V2 | Set `vig/`: ART 6, then ART 2, then ART 5 | the same strong dark corners in the photo, rec view and playback; no freeze |
| V3 | The `vig/` ART 6 file copied as `ART1.LUT`, `ART3.LUT`, `ART4.LUT`: one shot in each | vignette in each; ART 1 in colour |
| V4 | `vig/`: **three shots in a row in ART 5** | grain the same in all three, no smooth or ring-shaped pattern in the 2nd and 3rd (E-P2 texture gate) |
| V5 | Order ART 5, 2, 6, 1, 2, 5, 1, 3, 4, then 20 shots alternating ART 2 / 5 / 6 | each slot its own look, no blotches in glow or grain, no freeze or reset (stack depth) |
| V6 | Stopwatch, three shots each in ART 2, 5, 6, shutter to card lamp off | write down; no reset |
| V7 | ART 7 (Diorama) before and after an ART 5 vignette shot | as stock |
| V8 | P with a look that has a vignette; sequential drive in ART 2 / 5 | vignette in the photo; one photo per press |
| V9 | In-camera RAW edit with an ART filter whose look has a vignette | result has the vignette, busy screen shows, no hang (U3, I) |

On the computer: `tools/photo_check.py` 0 errors; `vig_measure.py` (board/113): ART 2 and ART 5 within 0.05 of ART 6's corner / centre.

**Open, camera only:** save time (V6); still-task stack depth (the ART 2 / 5 path is about 80 B deeper than stock Pin Hole's, V5); the direct path with
codes 73 / 82, which stock never takes (camera-passed on the E-P1, V1); what U3's screen is (V9). No U blocks the build.

### 8.7 Tests and CRAP

`test_port_ep2.py` (class `TestVignette`, 13 cases): sites, whole instructions, module text, class table, RECTAB records, refusals of another stock image and of
a bad link. `area_vig.py`: coverage 100 %, CRAP at most 11.0 (`check_stock`). `emulator/ep2/artvig.test.mjs`: 7 tests. JavaScript CRAP (V8 block coverage of the unit tests plus codes, loader and gates;
`js_crap.py` from board/113): highest `checkCodes` 10.0, `checkGates` 9.0, none over 30.
Mutation testing not run: owner decision (2026-12-23); not judged needed: the running check covers every enable value and rejects the three broken images that
matter.

## Builds: reproduce and rebuild

**Beta 1 camera retest, 2026-12-26.** On `builds/e-p2-v27-beta1.json` (SHA-256
`fcd77e99284e0c104fa0afaa04e72f102f27771c28c8dac0c31c56ea89558212`, on camera, pinned as `e-p2-v2.7-beta1`),
the owner still saw a black LCD and no progress indicator while saving ART photos with vignettes.
The photos saved and played back correctly. The affected slots and the length of the blackout were not reported.
To reproduce this in the emulator, trace whether a shutter press reaches the review progress calls and shows
screen 81 during processing. Drawing that screen directly skips the decision to show it.
See the [combined build and commands](issue-136-e-p2-sdk-port.md#builds-reproduce-and-rebuild).

**Camera finding, 2026-12-26.** On `4ba1020e…598c`, the owner saw a black LCD during a heavy-vignette save instead of the
E-P1 progress bar. All six ART JPEGs saved with the expected names; ART 2, 5 and 6 showed the test vignettes. Calling
the E-P2 review progress routine at 30 and 100 and drawing screen 81 gave byte-identical planes on stock and that candidate.
This only tests drawing. The lab does not model the real capture and card-write events that trigger the display.
The cause is open; the beta does not change the save path. See the [combined build](issue-136-e-p2-sdk-port.md#builds-reproduce-and-rebuild)
and [short camera retest](../releases/e-p2-v2.7-candidate-test.md). The classic half below predates the strip changes (spec at `f1facbc`).

| Build | Build spec | sha256 | Pinned | State |
|---|---|---|---|---|
| `e-p2-v27-film` | `builds/e-p2-v27-film.json` (119 ops) | `1a6bc2f55c3c494946d23e143fe3842cac2fc01e73f0c92831c879245b6e5fd2` | not pinned | built; E070 gate 162 / 162, vignette run 26 / 26 (2026-12-25); not on a camera |
| `e-p2-v27-classic` | `builds/e-p2-v27-classic.json` (413 ops) | `405080e2f09453887ccc57aa1125c542a02af9004edcad8ebc6e47886d84609c` | not pinned | built; E070 gate 164 / 164, vignette run 26 / 26, Japanese KNOWN line (2026-12-25); not on a camera |

`e-p2-v27-classic` is this issue's part merged with the other five classic parts (#128 #131 #132 #133 #134 #135) by `tools/merge_specs.py`
(0 conflicts); it is the input of the final E-P2 2.7 combine with the SDK half. Neither build is staged for a card.

1. Firmware from the build spec: `python3 -I tools/fetch.py e-p2` then `python3 -I tools/make.py builds/e-p2-v27-film.json` (unpinned, so
   `make.py` runs the E070 gate: `check_pen.mjs`, `check_e070.mjs`, `check_e070_live.mjs`, and `artvig-run.mjs` for specs with the vignette;
   through `.pen-heavy-tools/heavy.sh`). Output `build/e-p2-v27-film/card/DCOLYMP/E0709999.BIN`.
2. The build spec from its sources: `sh "research_notes/E-P2 port/make_parts.sh" builds film classic` (through `calm.sh`), run and checked on
   2026-12-25: it regenerates both specs byte for byte. The builder is `research_notes/E-P2 port/port_ep2.py` with the areas in `make_parts.sh` (needs the #127 s0 links: `firmware/*.BIN`, `build/toolchain`, `build/OLY_E_0{68,70}_*`, `build/xmap-e068-e070.i32`; checks every E-P2 site's stock bytes, new bytes only over 0xFF inside the allowed ranges, no stock reference into them, `make.apply` + `make.verify`).
