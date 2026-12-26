# #135 [E-P2][2.7] Face detection off in MF: build spec (research, 2026-12-23)

Issue: https://github.com/Ilia/pen-ep-mods/issues/135. Milestone E-P2 2.7. Body E-P2, **E070 fw 1.3**, block 0 base 0x6F181420. Static
research; nothing built or flashed. Labels **V** / **I** / **U** as in `issue-136-e-p2-sdk-port.md`; the V rows are rows of
`python3 -I "research_notes/E-P2 live view/map_lv.py"` (65 rows pass on stock).

## 1. E-P1 reference

`builds/e-p1-v26-fdmf2.json` (#120, #122, 2.6 release, camera-passed; part of 2.7 unchanged): `research_notes/E-P1 face detect MF/`
(`fdmf2.S`, `build_fdmf2.py`, `README.md`). FACE DETECT reads OFF while the stored AF mode (setting 36, prm 0xC021) is 1 (MF), and its
menu row is greyed; S-AF, C-AF and S-AF+MF (prm 0x8DE1, leaves 0xC021 at 0) stay stock; the user's value is kept for AF.

- `fdget2`: replaces the target of five `call 0x6F1C0401,[d2,d3],12` (the face-engine / exposure-packet reads and the info getter's own
  call); prm != 0x9111 -> the stock getter, untouched; prm == 0x9111 -> 0 if info(36) == 1, else the stock getter with the same d0 / d1 / a0.
- `cnd16`: grey-rule condition 16 (function table slot 16, stock "setting 35 == 67", item 362 only): 1 also when info(36) == 1.
- 69 B of code, five call displacements, one table word.

## 2. E-P2 sites (V)

| Item | E-P1 | E-P2 | Evidence |
|---|---|---|---|
| settings getter (jmp target of `fdget2`) | 0x6F1C0401 | **0x6F1C1124** | unique masked run + twin, 1384 callers `[d2,d3],12` |
| info getter | 0x6F34CA1E | **0x6F373A3A** | unique masked run + twin, 2810 callers `[d2,d3],12` |
| FACE DETECT prm | 0x9111 (setting 362) | **0x9111** (setting **364**) | prm tags are body-independent; #127 3.2: 362 -> 364 (12 of 12 paired getter calls) |
| AF mode | setting 36 (prm 0xC021), 1 = MF | **36** (same tag 0xC021, unique) | `map_lv.py` tag row; #127: 39 of 39 paired getter calls |
| site 1 face start / draw predicate | 0x6F2116DD | **0x6F2168A2** `dd 82 a8 fa ff c0 0c` (= `call 0x6F1C1124,[d2,d3],12`) | #127 table V; bytes re-read by `map_lv.py` |
| site 2 exposure packet fill | 0x6F219B3F | **0x6F220728** | same |
| site 3 exposure packet fill | 0x6F235A55 | **0x6F23D74B** | same |
| site 4 packet fill | 0x6F2530CB | **0x6F25AF9C** | same |
| site 5 the info getter's own getter call | 0x6F34CEEE | **0x6F373F0A** | same |
| grey condition 16 (stock function) | 0x6F35DB34 | **0x6F3855D7** | twin (26 B: `mov 35,d0; call info; cmp 67,d0` ...) |
| grey-condition function table, this condition's word | 0x6F3E77C0 (= 0x6F35DB34), **condition 16** of table 0x6F3E7780 | **0x6F411790** (= 0x6F3855D7), **condition 19** of table 0x6F411744 (the E-P2 has three conditions more before it) | word read; the table base is the one its two readers load (0x6F38521D, 0x6F3852E4) |
| code (69 B) | 0x6F32E3B2 | **0x6F363B00-0x6F363B44** | 0xFF, no byte-level reference (`map_lv.py` region row); not in #127's pocket B (whose 0x6F33DD00 slot has stray hits) |

## 3. Patch design (same as the E-P1, E-P2 addresses)

`fdmf2.S` unchanged, linked with `info = 0x6F373A3A`, `getter = 0x6F1C1124`, `cond16 = 0x6F3855D7` at 0x6F363B00 (`fdget2`) /
0x6F363B2A (`cnd16`). Assembled and linked (2026-12-23, `build/toolchain`), the 69 bytes are:

```
fcc811910000c91b87f1d28024dd2dff0000c00ca001c810fccc119100008df1e8dc03d6e5ff00dfc00c
f8fefc8024dd0bff0000c00ca001c80afcdcd755386ff0f0df0004
```

| Op | Offset (block 0) | expect (stock) | new |
|---|---|---|---|
| code | 0x1E26E0 (0x6F363B00) | `ff` x 69 | the 69 bytes above |
| site 1 | 0x95482 (0x6F2168A2) | the stock `call 0x6F1C1124,[d2,d3],12` (7 B) | `dd5ed21400c00c` |
| site 2 | 0x9F308 (0x6F220728) | same | `ddd8331400c00c` |
| site 3 | 0xBC32B (0x6F23D74B) | same | `ddb5631200c00c` |
| site 4 | 0xD9B7C (0x6F25AF9C) | same | `dd648b1000c00c` |
| site 5 | 0x1F2AEA (0x6F373F0A) | same | `ddf6fbfeffc00c` |
| condition 19 word | 0x290370 (0x6F411790) | `d755386f` | `2a3b366f` (cnd16) |

Frames: every site stays `[d2,d3],12` (the getter's own `ret [d2,d3],12` returns to the site after the `jmp`); `cnd16` keeps the stock
non-leaf shape (`add -4,sp ... ret [],4`), as the E-P1 simulator required. No hook replay is needed (displacements and one word only).

Conflicts: none with #129 / #130 / #136 (other bytes); the five getter sites and the condition word are touched by no other E-P2 spec (#127 lists
them only for this issue). With face frames gone in MF, the marks (#129) and the compositor own the plane in MF.

Only FACE DETECT uses this condition (V, 2026-12-24): of all 270 item records (table 0x6F411DD8) and the 24 of the second table (0x6F412AC4),
only item 364's list [4, 14, 17, 18, 19, 65] holds condition 19 (E-P1: only item 362 holds condition 16). No other row is greyed by the patch.

## 4. Build recipe

Builder: an E-P2 variant of `research_notes/E-P1 face detect MF/build_fdmf2.py` (constants of section 2 and the code address; the code is
assembled from `fdmf2.S` and compared with its own byte-level copy, as the E-P1 builder does), writing `builds/e-p2-v27-fdmf.json` over
the E-P2 base (#127's `e-p2-v27-base`, or for a lone camera test `builds/e-p2-no-ibis-v14.json`). Alternatively `area_fd.py` in #127's
`port_ep2.py` (its `reloc` re-points the three call targets and re-decodes): either gives the ops of section 3.

```sh
python3 -I tools/fetch.py e-p2
python3 -I "research_notes/E-P2 face detect MF/build_fdmf2_e070.py" <absolute scratch> --write   # writes builds/e-p2-v27-fdmf.json
python3 -I tools/make.py builds/e-p2-v27-fdmf.json
```

Checks: every `expect` is the stock bytes (the five sites decode as `call 0x6F1C1124,[d2,d3],12`, condition 19's word 0x6F411790 = 0x6F3855D7); the code range is
0xFF and unreferenced; the assembled blob equals the table above; `make.apply` + `make.verify`.

## 5. Emulator checks (#174)

| # | Entry | Expected |
|---|---|---|
| F1 | Boot (E070 gate) | boot report equal to the base's |
| F2 | Call 0x6F363B00 (`fdget2`) from `call ...,[d2,d3],12` with d0 = 0x9111, d1 = 0, a0 = 0 and the RAM value of setting 36 = 1 (through the info store), then = 0 | MF: d0 = 0 and the stored FACE DETECT value unchanged; AF: d0 = the stock getter's result for 0x9111; d2 / d3 / sp as at entry |
| F3 | Same with d0 = another prm (0xC021) | the stock getter's result, identical registers to a direct call |
| F4 | Call condition 19's function (0x6F363B2A) by `calls` with setting 36 = 1 and 0, setting 35 = 67 and not | 1 when 36 == 1; else the stock 0x6F3855D7 result |

The E-P1 simulator harness (`research_notes/E-P1 face detect MF/harness2.S`, `run2.sh`) runs F2-F4 with E-P2 addresses unchanged in shape.

## 6. Camera test plan (`e-p2-v27-fdmf`)

| # | Do | Pass if |
|---|---|---|
| 1 | FACE DETECT ON, AF mode S-AF, live view on faces | face frames as stock |
| 2 | Switch AF mode to MF | no face frames; MENU > Custom D (or the E-P2 FACE DETECT row) greyed and showing OFF; Live Control the same |
| 3 | Back to S-AF, C-AF and S-AF+MF | FACE DETECT is ON again (user value kept), frames return |
| 4 | Browse every Custom Menu page in MF | no other row greyed than in stock |
| 5 | Shoot in MF and AF; check EXIF / exposure | no change against stock in AF; MF shots as stock with face detection off |
| 6 | Hold OK at power-on | updater starts |

## 7. Decide before build

| # | Decision | Default |
|---|---|---|
| D1 | Base for the lone camera test | `e-p2-no-ibis-v14` (the current E-P2 release); merged into #136 stage 3 afterwards |

## 8. Tests and CRAP

No new code beyond #136's evidence tools (63 tests, coverage 97-99 %, CRAP max 14); the E-P2 builder is a constants change of the
camera-passed E-P1 builder and keeps its tests (`test_fdmf2.py`, simulator `run2.sh`). **Mutation testing not run: owner decision
(2026-12-23)**; the E-P1 `fdmf2.S` and builder results carry over; not needed for readiness.

## 9. As built (2026-12-25, board/ep2-27-a)

- Builder `research_notes/E-P2 face detect MF/build_fdmf2_e070.py` (part over stock, 7 ops; no start-up stub or marker), simulator run
  `run_e070.sh` (the E-P1 harness2.S at the E-P2 addresses: pass; a broken source fails), tests `test_fdmf2_e070.py` 14 pass, coverage 99 %,
  CRAP highest `check_stock` 9.0.
- **Gate rows added** (`emulator/ep2/fdmf.mjs`, run by `check_e070_live.mjs` on every E070 candidate; F2-F4 of section 5 on the image):
  the info getter (through its re-pointed own call), the four engine reads run from their `mov 0x9111,d0`, and grey condition 19 called by
  `calls` through the candidate's own table word, over 16 cases (FACE DETECT 0 / 1, AF mode 0-3, setting 35 = 0 / 67): in MF 0, greyed,
  the getter never asked for 0x9111; otherwise as stock. Second row: the condition table and both rule tables equal stock but for
  condition 19's word, which only item 364 lists. The whole grey test 0x6F3851BE is not run on item 364: another of its conditions polls
  the timer register 0x98E0001C, which the lab does not model. `fdmf.test.mjs` 4 pass (seven broken images refused); JS CRAP highest 6.0.
- Not checked by the emulator: the menu row and Live Control drawn greyed, the face frames themselves (camera steps).

## Builds: reproduce and rebuild

**2.7 beta 1:** The owner confirmed that face detection switched off in MF on the first combined candidate.
See the [pinned build and commands](issue-136-e-p2-sdk-port.md#builds-reproduce-and-rebuild).
The results below predate the strip corrections and BATTERY % menu change (`f1facbc`).

| Build | Build spec | sha256 | Pinned | State |
|---|---|---|---|---|
| `e-p2-v27-fdmf` | `builds/e-p2-v27-fdmf.json` (7 ops) | `cc0bcddbe3c40c8126c633fda9af8173be0951f5b32241f7885df50aeec2f4db` | not pinned | built; E070 gate 152 / 152 (2026-12-25); not on a camera |
| `e-p2-v27-classic` | `builds/e-p2-v27-classic.json` (413 ops) | `405080e2f09453887ccc57aa1125c542a02af9004edcad8ebc6e47886d84609c` | not pinned | built; E070 gate 164 / 164, vignette run 26 / 26, Japanese KNOWN line (2026-12-25); not on a camera |

`e-p2-v27-classic` is this issue's part merged with the other five classic parts (#128 #131 #132 #133 #134 #135) by `tools/merge_specs.py`
(0 conflicts); it is the input of the final E-P2 2.7 combine with the SDK half. Neither build is staged for a card.

1. Firmware from the build spec: `python3 -I tools/fetch.py e-p2` then `python3 -I tools/make.py builds/e-p2-v27-fdmf.json` (unpinned, so
   `make.py` runs the E070 gate: `check_pen.mjs`, `check_e070.mjs`, `check_e070_live.mjs`, and `artvig-run.mjs` for specs with the vignette;
   through `.pen-heavy-tools/heavy.sh`). Output `build/e-p2-v27-fdmf/card/DCOLYMP/E0709999.BIN`.
2. The build spec from its sources: `sh "research_notes/E-P2 port/make_parts.sh" builds fdmf classic` (through `calm.sh`), run and checked on
   2026-12-25: it regenerates both specs byte for byte. The builder is `research_notes/E-P2 face detect MF/build_fdmf2_e070.py` (assembles the E-P1 `fdmf2.S` at the E-P2 addresses with `build/toolchain`, checks every site, the condition word, the free range and that only item 364 lists condition 19, then `make.apply` + `make.verify`).

### Final candidate `e-p2-v27` (2026-12-25, board/ep2-27)

| Build | Build spec | sha256 | Pinned | State |
|---|---|---|---|---|
| `e-p2-v27` | `builds/e-p2-v27.json` (545 ops: `e-p2-v27-classic` + the SDK half) | `4ba1020ed84c611fc7f5dc81ec746b7ce97018c0393b985ce5d9427f7eb3598c` (rebuilt 2026-12-25 with #136's BATTERY % RAW redraw fix; first build `cf0c4393…1606` superseded) | not pinned | built; E070 gate 168 / 168 and vignette run 23 / 23; BODY 2.7; not on a camera. Camera test: `docs/releases/e-p2-v2.7-candidate-test.md` |

1. Firmware: `python3 -I tools/fetch.py e-p2` then `python3 -I tools/make.py builds/e-p2-v27.json` (through heavy.sh; the gate runs). Card file
   `build/e-p2-v27/card/DCOLYMP/E0709999.BIN`.
2. The spec: `python3 -I "research_notes/E-P2 live view/build_sdk_e070.py" <absolute scratch> --base=builds/e-p2-v27-classic.json --name=e-p2-v27 --digit=7 --write`
   (needs `build/toolchain` and the classic spec; `make_parts.sh` rebuilds that).

**The two halves meet at the grey rules, compatibly (V, 2026-12-25).** #135 changes only condition 19's word of the condition table
0x6F411744 (listed by FACE DETECT 364 alone); #136's rows repoint the grey records of PEAKING 266, PEAKING LVL 401 and ZEBRA 30
(0x6F412394, 0x6F4125B0, 0x6F412604) to copies of their lists without condition 10 (ART), lists that hold no 19. No byte is written by both.
The first gate run failed two rows because each half's check required stock where the other half changes something: the face-detection
check required the rule tables to equal stock, and the rows check R2 required the stock getter log for 364, where #135's getter reads the
AF mode (prm 0xC021) first by design. Each check now accepts exactly that change (`fdmf.mjs` `rowsArtRecord`, `rows.mjs` `fdRead`); seven
broken images are refused (`fdmf.test.mjs`: a rows list that drops another condition or lists 19, FACE DETECT's own record changed, another
item repointed, another condition word, fdget2 treating S-AF as MF, the info site back to stock). CRAP: `checkRows` 12.0, `tablesAsStock` 11.0.
