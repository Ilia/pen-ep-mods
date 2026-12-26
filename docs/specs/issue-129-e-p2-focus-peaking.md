# #129 [E-P2][2.7] Focus peaking with colour and PEAKING LVL: build spec (research, 2026-12-23)

Issue: https://github.com/Ilia/pen-ep-mods/issues/129. Milestone E-P2 2.7. Body E-P2, **E070 fw 1.3**, block 0 base 0x6F181420. Includes
low-light peaking (#10) and crop-aware peaking (#163, with HOLES for the overlay widgets). Static research; nothing built or flashed.
Labels **V** / **I** / **U** as in `issue-136-e-p2-sdk-port.md`; every V address here is a row of
`python3 -I "research_notes/E-P2 live view/map_lv.py"` (65 rows pass on stock). The hook, the plane, the frame buffers, the regions and the
diagnostic stage 0 are specified once, in **#136 sections 2-4 and 8-10**; this spec adds the peaking body and its rows. Zebra (#130)
shares the body.

## 1. E-P1 reference

| E-P1 | What |
|---|---|
| #38 / #39 (2.0, v25) | peaking in MF live view: v25 hook, stub 0x6F1B1F20 -> body 0x6F1B1F35, the face plane, palette entry 2 |
| #40 (2.6, `e-p1-v26-sa-sens2` / `sa-both2`) | PEAKING row (setting 264, prm 0x9A21: OFF / R / Ye / W) and PEAKING LVL (setting 399, prm 0x30C1: raw 0 NORMAL threshold 40, 1 LOW 64, 2 HIGH 24) in Custom Menu A, on dormant settings by the v25 menu method (`research_notes/E-P1 screen aids/build_sa.py`, `README.md`) |
| `research_notes/E-P1 screen aids/src/sa.S` | the body: 160 x 120 cells of 2 x 2 plane pixels; `d = |Y(x+1) - Y| + |Y(y+1) - Y|`, edge if `d >= TH`; zebra in the same pass (#130); redraw every 2nd pass; peaking only in MF live view; hide when nothing is wanted; first show loads the palette |
| #163 (`CROP`, `GUARD`, in 2.7) | first / last picture cell rows sample towards the picture (LV_Y); GUARD leaves out 2 rows at each edge |
| #49 `HOLES` (2.7) | the cells the widgets own are left out (span lists written by the compositor) |
| #10 (2.7) | camera pass in dim light on `e-p1-v27-overlays5`: **no extra tuning** (PEAKING LVL is enough) |
| E-P1 2.7 = `e-p1-v27-overlays14` | sa_body (HOLES) 764 B at 0x6F1B5F00, called by the SDK chain as `PEAK_BODY`; PEAKING LVL right under PEAKING in Custom A |

## 2. E-P2 sites (V unless marked; all are `map_lv.py` rows)

| `sa.S` symbol | E-P1 | E-P2 | Note |
|---|---|---|---|
| FW_GET (`call ...,[d2,d3],12`) | 0x6F1C0401 | **0x6F1C1124** | same form |
| FW_SHOW (`[d2,d3,a2],16`) | 0x6F520F17 | **0x6F54E2EF** | same form; the E-P2 adds two show guards (#136 2.3, stage 0 reads them) |
| FW_GATE (`[d2],8`) | 0x6F5220CB | **0x6F54F803** | same form |
| FW_DISP | 0x6F5342AD `[],0` | **0x6F55E9CA `[d2],16`** | **call form changes** |
| THROUGH, value | 0x6025D328 == 60 | **0x60470930 == 30000** | `cmp 30000,d0` (imm16) |
| MFFLAG / LVFLAG | 0x601F79A5 / 0x601F79AD | **0x603F85E1 / 0x603F85EA** | debug-dump field names |
| FACEPLANE | 0x60266769 | **0x6046D1C5** | |
| SHOWN | 0x6025B909 | **0x6046F5C6** | |
| IDX / FRAMES | 0x6025D664 / 0x6F595BE0 | **0x60470E64 / 0x6F5CC004** | same `[(idx + 2) % 3]` rule |
| PLANE | 0xAEE20000 | **0xAEDF0400** | buffer 0x1F01 |
| PAL2 (peaking) | 0x6025D1D4 (entry 2) | **0x604707BC (entry 4)** | entry 2 is the E-P2's green face frame (#136 2.3, D1) |
| PAL3 (zebra) | 0x6025D1D8 (entry 3) | **0x604707C4 (entry 6)** | entry 3 is the E-P2's orange |
| pixel pairs | `and 0x0202` / `and 0x0303` | **`and 0x0404` / `and 0x0606`** | 4 \| 6 = 6: a cell that is both reads zebra, as before |
| LV_Y | 0x6025D25A | **0x60470836** | crop guard |
| TAG_PK / TAG_SN / TAG_ZB | 0x9A21 / 0x30C1 / 0x81F1 | **same tags**: E-P2 settings **266 / 401 / 30** (tags unique, V) | none has a reader by constant id or tag on the E-P2 (scan of every `mov` of the id / tag followed by a call of the six get / set / reset / default functions within 14 bytes: 266 0, 401 0, tags 0; 30 has one hit, 0x6F3DE043, the twin of the E-P1's 0x6F3B4F02 that the E-P1 verification followed and found not to be an info read: I) |
| state bytes LAST CNT ROWC PK ZB SN ZT SET HOLES SPAN | 0xAF1B1F10-0xAF1B1F1F (v25's run) | **0xAF354E10-0xAF354E1F** (same low byte) | 0xFF in stock, copied at reset, no byte-level reference (`map_lv.py` region row) |
| sa_body | 0x6F1B5F00 | **0x6F354600** (budget 0x800; E-P1 HOLES body 764 B) | no byte-level reference; PEAK_BODY of the E-P2 SDK chain |

The E-P2 has no v25 peaking stubs (0x6F1B1A20 overlay stub, 0x6F1B1AE0 zebra stub, 0x6F1B1C00 / 0x6F1B1F20 peaking stubs, E-P1 2.6
ops 3, 5, 6, 184): the SDK chain (#136 section 2.2) calls the body directly, so those ops are not ported.

## 3. Patch design

**Body:** `research_notes/E-P1 screen aids/src/sa.S` assembled with an E-P2 `.set` block (section 2), as one source for both bodies:

- `.ifdef E070`: the `.set` values of section 2; `cmp 60,d0` -> `cmp THROUGH_ON,d0` (`.set THROUGH_ON, 30000`; E-P1 60);
  `call FW_DISP,[],0` -> `call FW_DISP,[d2],16`; the palette writes go to `PAL2 = PALETTE + 4 * PAL_PEAK`, `PAL3 = PALETTE + 4 * PAL_ZEBRA`;
  `and 0x0202` / `and 0x0303` -> `and PAL_PEAK * 0x101` / `and PAL_ZEBRA * 0x101`. The E-P1 assembly stays byte for byte (its pinned
  builds' tests).
- **Defaults (stage 2a, D1):** with `PEAK_DEFAULT`, `PKLVL_DEFAULT` (and #130's `ZEBRA_DEFAULT`) defined, each of the three `FW_GET`
  blocks becomes `mov <default>,d0` (same following code: the `cmp 4` clamp, the MF / live-view rule); without them the body reads the
  tags as on the E-P1 (the build with rows).
- Entry and exit unchanged: entered inside the caller's `call PEAK_BODY,[d2,d3,a2,a3],20` (hook/entry.S), leaves with
  `ret [d2,d3,a2,a3],20` on every path; a2 / a3 free in the loop.
- `HOLES`, `CROP` and the GUARD exactly as in E-P1 2.7 (the plane, the cell grid and the buffer format are the E-P1's: #136 2.3 / 2.4).
- Sensitivity unchanged: LOW 64, NORMAL 40, HIGH 24; no low-light floor (#10's camera result).

**Chain:** `PEAK_BODY = 0x6F354600` in the E-P2 body table; owner `sdk_zero` in stage 2 (marks alone), `ov_tick` in #136 stage 3.

**Rows: built as a dry run (2026-12-24), `research_notes/E-P2 live view/rows_e070.py`, #136 section 6.1.** The table maps the E-P1 ops; the builder
makes new elements and records instead of taking over dormant ones. PEAKING (266: OFF / R / Ye / W) and PEAKING LVL (401: LOW / NORMAL / HIGH, raw 0 NORMAL) are rows of
Custom Menu A (E-P2 group A [36, 258, 259, 119, 269, 55, 419], #127 0.3), by the v25 method of `build_sa.py` with #127's E-P2 menu
constants. The E-P1 menu ops and their E-P2 counterparts (#127 `table.json`; DESC / groups / op-52 / element table from #127 0.3):

| E-P1 op | What | E-P2 | Label |
|---|---|---|---|
| 7-15 | new items, flags, p3, p4, values, op-52 list, YELLOW / WHITE value elements, 4-entry pop-up (data in free space) | rebuilt in the #89 arena 0x6F4F0000- (#136 6.1) | V |
| 16, 185, 191-193 | screen 5: state table copy, count, row-state / list-state lists | DESC **0x6F4A5FD4** (130 states, table 0x6F49A6B4, lists 0x6F49C5A8 / 0x6F49C4E4) | V (#127 0.3) |
| 194-197 | Custom Menu template state map, group A items / count / flags | state map cell 0x6F49C4DC, group A 0x6F49C340 | V (#127 0.3) |
| 17-18, 210-212, 230-232 | value records: 264's list / count; dormant 265 / 266 records taken over for 399 / 30 | 266's stock record **0x6F4D578C** (list and count); 401 and 30 have no stock record and get new ones in the row stubs; 267 / 268 are left alone | V |
| 19-20, 208-209, 228-229 | op-52 value -> element lists of 264 / 399 / 30 | entries 68 / 102 / 105 of the moved copy of table **0x6F48E678** (found by key) | V |
| 21-25, 198-207, 217-227 | elements: pop-ups, value elements, row labels (dormant and free ids re-used) | new elements 4918-4937 for the three rows; no stock element changes | V |
| 26-27, 213-215, 233 | English texts re-used for the labels and W | texts 564-566 and 570 (print sizes B1-B3, B7) point to new records; the DIAL FUNCTION titles stay stock | V |
| 216 | default of 399: 1 -> 0 | defaults table **0x6F4CE560** (u32 per id; twin of its three readers 0x6F3C3E7E / 0x6F3C3FEC / 0x6F3C42E5), entry of 401 = **0x6F4CEBA4**, stock `01000000` -> `00000000`; 266 and 30 are already 0 | V |
| 401 | Custom Menu variant 0x6F3E1FBB (mask 8) | **0x6F40BEAA `c9 30` -> `c9 2b`** (3.1) | V |
| 402-405 | grey-condition records of 30 / 264 / 399 and the predicate list | records of 30 / 266 / 401 at **0x6F412600 / 0x6F412390 / 0x6F4125AC**, new lists without condition 10 (3.1) | V |

### 3.1 The three items of the 2.6 ART menu work on the E-P2 (V, 2026-12-24)

**Custom Menu variant.** The variant function 0x6F3E1F60 is **0x6F40BE51** (unique masked run of its first 48 B; the rest read by hand,
the E-P2 compiler ordered it differently). Mask 8, item 2107 (Custom Menu), called from the tab handler 0x6F3E5E69 (twin of 0x6F3BC9A7)
through 0x6F40B95E. In ART (setting 169 == 1, tag 0x8F31) with setting 410 (tag 0x2871) != 0, `bne 0x6F40BEDA` at **0x6F40BEAA**
returns variant 2; the context table 0x6F4EEDFC (48 entries of 24 B, E-P1 0x6F4BDF30 / 44) sends item 2107 variants 0 / 1 / 2 to
screens **5 / 6 / 7** (entries 28-30), as on the E-P1 (26-28), and our rows are on screen 5 only. The patch retargets the branch to
0x6F40BED5 (`clr d0; cmp 88,d1; bne` return): d1 holds setting 410's value 1, so ART returns variant 0. SCN (410 == 0) keeps variant 1;
movie ART (setting 35 in 78-83, 87, 88) keeps 2.

**Grey conditions.** Records `{item, list pointer, count}` of 12 B, table **0x6F411DD8** (270 records, E-P1 0x6F3E7DAC / 256), byte lists of
condition numbers into the function table **0x6F411744** (E-P1 0x6F3E7780). **The condition numbers differ on the E-P2**: 0-4 are the
same, then it has extra conditions of its own (setting 35 == 76, 77, 88). By function body: E-P1 3 / 4 / 8 / 9 / 10 / 11 = E-P2 **3 / 4 / 10 / 11 / 13 / 14**.

| Item | Record | Stock list | New list |
|---|---|---|---|
| 30 (ZEBRA) | 0x6F412600 | 0x6F411BDA [3, 4, 10, 11, 13, 14] | [3, 4, 11, 13, 14] |
| 266 (PEAKING) | 0x6F412390 | 0x6F411ADE [4, 10, 11, 13, 14] | [4, 11, 13, 14] |
| 401 (PEAKING LVL) | 0x6F4125AC | 0x6F411BB9 [4, 10, 11, 13, 14] | [4, 11, 13, 14] |

Condition 10 is ART (169 == 1 and 410 == 1): with it, the rows would be grey in ART. The new list is 5 B in free space, 266 / 401 point at
its tail; pointer and count of each record change (5 B at record + 4), as in E-P1 ops 403-405. Never copy a condition number from the E-P1.

## 4. Memory, conflicts

- Code 0x6F354600-0x6F354DFF and state 0xAF354E10-0xAF354E1F (#136 2.8): 0xFF, unreferenced, outside every other E-P2 claim.
- Shares `sa_body` with #130 (one body); `HOLES` lists come from #136 stage 3's compositor.
- Palette entries 4 and 6 are ours; 1 (white) is shared with stock; 2 / 3 stay the face task's.
- The face task owns the plane when face detection is on: no marks then (E-P1 rule); with #135 there are no face frames in MF.

## 5. Build recipe

Stage 2a `e-p2-v27-sa` (defaults): `sdk/build.py sdk/specs/e-p2-sa.toml` over #136 stage 0's base: hook chain (owner `sdk_zero`), canary,
and the marks body op from `sa.S` (`--defsym E070=1 --defsym HOLES=1 --defsym PEAK_DEFAULT=1 --defsym PKLVL_DEFAULT=0`, linked at
0x6F354600 by an E-P2 `sa.ld`), added by the recipe's merge (as `build_rows.py` adds the E-P1 body). Defaults proposal: PEAKING Red (1),
PEAKING LVL NORMAL (raw 0); one build per default set the owner wants on the camera.

```sh
python3 -I tools/fetch.py e-p2
python3 -I sdk/build.py sdk/specs/e-p2-sa.toml "$PWD/build/e-p2-v27-sa-scratch" --write-spec
python3 -I tools/make.py builds/e-p2-v27-sa.json
```

Checks: #136 section 8, plus: the body op lies in 0x6F354600-0x6F354DFF over 0xFF; the assembled body disassembles with the E-P2 call
forms (`call 0x6F55E9CA,[d2],16` once, `call 0x6F1C1124,[d2,d3],12` zero times with defaults / three times without); E-P1 `sa.S`
without `E070` assembles to the pinned bytes (0x24AE0 op of overlays14).

Rows `e-p2-v27-sarows`: the same without the defaults (the body reads its tags), then `rows_e070.py` over that spec (#136 6.1). It adds all six
rows; for a marks-only build the overlay rows of its `ROWS` table are left out (they would switch nothing).

## 6. Emulator checks (#174)

| # | Entry | Expected |
|---|---|---|
| S1 | The `sa.S` simulator harness (`research_notes/E-P1 screen aids/test/run.sh`, fakes of the four stock functions entered the stock way) built with `--defsym E070=1` and E-P2 memory regions (0x6F354600, 0xAF354E00, 0x60470000, 0x603F8000, 0x6046D000, 0xAEDF0400, 0xAE200000-0xAEA00000) | every case of the E-P1 sweep (PEAKING x ZEBRA x PK LVL, cadence, hide on key change, MF / LV gating, refusals for MOV_TIMEOUT != 30000, face task, non-LCD, gate) passes; plane indices 4 / 6, palette entries 4 / 6 written, 2 / 3 untouched; the FW_DISP fake checks it was entered with `[d2],16` |
| S2 | #136 E5 on the built image (hook at 0x6F559FF4, frame pattern at FRAMES[(idx + 2) % 3]) | plane 0xAEDF0400 equals the C model of the cell rule |
| S3 | Boot (#136 E1) | unchanged boot report |
| S4 | Menu rows: #136 9.1, R1-R3, R6-R11 | as listed there |

## 7. Camera test plan (`e-p2-v27-sa`, after stage 0 and S1-S3)

| # | Do | Pass if |
|---|---|---|
| 1 | MF, live view, textured target, focus sweep | red marks on in-focus edges, gone out of focus; live view not visibly slower than stock |
| 2 | AF (S-AF, C-AF) | no marks |
| 3 | Face detection ON, iAUTO / AF: frames | face frames **green / orange** before and after peaking was on |
| 4 | Dim light, uniform wall and textured target (#10) | wall stays almost clean at NORMAL, edges still marked |
| 5 | 16:9, XPN, 2:1, 21:9 (with #134) | no line along the crop edges (GUARD) |
| 6 | MENU, playback, magnify x7 / x10, movie, VF-2 / HDMI if at hand | no marks off the LCD, no hang |
| 7 | Shoot stills / burst | no marks in saved files (`tools/photo_check.py`) |
| 8 | With the rows: MENU > Custom A > PEAKING (OFF / R / Ye / W) and PEAKING LVL (LOW / NORMAL / HIGH) | rows switch, values kept over power-off, marks follow; also reachable and not grey in ART. A camera that never had ALL RESET since the flash may start at LOW (stock stored 1) |
| 9 | Hold OK at power-on | updater starts |

## 8. Decide before build

| # | Decision | Default |
|---|---|---|
| D1 | Rows from the first marks build, or build-time defaults first | rows (the builder exists and is read back over the real base); defaults are the fallback |
| D2 | Palette indices (#136 D1) | peaking 4, zebra 6 |
| D3 | Defaults for 2a | PEAKING Red, PEAKING LVL NORMAL |

## 9. Tests and CRAP of code written for this spec

The row builder and the evidence tools are #136's (`research_notes/E-P2 live view/`: 63 tests, coverage 97-99 %, CRAP max 14). The `sa.S` change is a
build-stage task with its simulator harness (S1). **Mutation testing not run: owner decision (2026-12-23)**; the E-P1 `sa.S` mutation
results (83 mutants, 82 killed, the survivor equivalent: screen aids README Part C) carry over to the unchanged loop; the E-P2 `.set`
block is checked by S1.

## 10. As built (2026-12-25)

- **In `e-p2-v27-sdk`** (#136 14.1), with the rows (D1 taken: rows from the first marks build; no defaults build). `sa.S` assembled with `E070` and `HOLES`, 766 B at
  0x6F354600 (budget 0x800), state 0xAF354E10-1F, called by the SDK chain as `PEAK_BODY`. Peaking index 4, zebra 6 (D2); PEAKING LVL default NORMAL.
- **One source for both bodies:** the E-P1 bytes of all four `sa.S` variants are unchanged (compared after the edit; E-P1 identity `same`).
- **S1** (`run_e070.sh`, the harness in E070 mode: E-P2 cells, palette 4 / 6, entries 2 / 3 checked untouched, a display fake that returns `[d2],16`, the E-P1 time-out
  60 refused): exit 0. The E-P1 run (`run.sh`) still exit 0.
- **S2 = #176's marks check (M), now on a real body:** peaking 480 pixels at columns 160-161, zebra from 162, no change during a pass. A build with peaking in palette 2 is
  refused (lab run, `{"2":480}`). The check's planted edge moved 2 samples into a cell (on a cell boundary the cell rule sees nothing).
- Camera-only: real edges and the sensitivity steps, frame rate with marks on, MF / AF switching, face frames' colours afterwards: `docs/releases/e-p2-v2.7-candidate-test.md`.

## Builds: reproduce and rebuild

**2.7 beta 1:** The owner confirmed peaking and PEAKING LVL on the first combined candidate.
See the [pinned build and commands](issue-136-e-p2-sdk-port.md#builds-reproduce-and-rebuild).
The component results below are from before the BATTERY % menu change (`f1facbc`).

| Build | Build spec | sha256 | Pinned | State |
|---|---|---|---|---|
| `e-p2-v27-sa` / `e-p2-v27-sarows` | none | | | **not built**: the marks went straight into the SDK half with their rows (D1: rows from the first build) |
| `e-p2-v27-sdk` (SDK half, #136) | `builds/e-p2-v27-sdk.json` | `da41628abba174f3cde249f84f95735fedbd48374582e46c476fcc6125d0972f` (rebuilt 2026-12-25, BATTERY % RAW redraw fix; before: `6e4a049a8cd23997070aeadbdf0478b31430413f94d2e1174b30615f5420703a` | no | built; E070 gate 154/154 |
| `e-p2-v27` (final candidate) | `builds/e-p2-v27.json` | | no | after the patch half (#136 14.5) |

1. Firmware from the build spec: `python3 -I tools/fetch.py e-p2`, `python3 -I tools/oe.py unpack firmware/OLY_E_070_1302_0000_0000.BIN`, `python3 -I tools/make.py builds/e-p2-v27-sdk.json`.
2. The build spec from its sources: `python3 -I "research_notes/E-P2 live view/build_sdk_e070.py" <absolute scratch> --write` (toolchain of `sdk/VERSIONS`); the marks
   body alone: `build/toolchain/bin/mn10300-elf-as --defsym E070=1 --defsym HOLES=1 "research_notes/E-P1 screen aids/src/sa.S"`, linked by `sa_e070.ld`.
   S1: `sh "research_notes/E-P1 screen aids/test/run_e070.sh" <absolute scratch>` (exit 0).
