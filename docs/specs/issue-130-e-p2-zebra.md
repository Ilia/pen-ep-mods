# #130 [E-P2][2.7] Exposure zebra: build spec (research, 2026-12-23)

Issue: https://github.com/Ilia/pen-ep-mods/issues/130. Milestone E-P2 2.7. Body E-P2, **E070 fw 1.3**, block 0 base 0x6F181420. Static
research; nothing built or flashed. Labels as in `issue-136-e-p2-sdk-port.md`. The zebra is drawn by the **same marks body as peaking**:
everything about the body, its sites, placement, chain, build and emulator harness is in **`issue-129-e-p2-focus-peaking.md`**; this spec
lists what is zebra's own.

## 1. E-P1 reference

#43 (2.6, `e-p1-v26-sa-zebra` / `sa-both2`, kept in 2.7 `e-p1-v27-overlays14`): ZEBRA row (setting 30, prm 0x81F1) OFF / LOW / NORMAL /
HIGH = luma >= 250 / 235 / 220, magenta, in AF and MF live view, together with peaking (a cell that is both shows zebra). In `sa.S`:
`a2 = 256 - T` (6 / 21 / 36, 0 = off), plane index `((Y + a2) >> 8) ? 3 : ...`, palette entry 3 = (255, 0, 255) on every first show.
Research: `research_notes/E-P1 screen aids/README.md` Part A; E-P1 ART zebra curve #124 is separate (not in 2.7).

## 2. E-P2 specifics (V unless marked)

| Item | E-P1 | E-P2 | Note |
|---|---|---|---|
| ZEBRA setting / prm | 30 / 0x81F1 | **30 / 0x81F1** | tag unique on the E-P2; one constant `mov 30,d0` before a get/set call (0x6F3DE043), the twin of the E-P1's 0x6F3B4F02 that the E-P1 verification read as no info read (I) |
| Zebra plane index / pixel pair | 3 / `and 0x0303` | **6 / `and 0x0606`** | E-P2 palette entry 3 is the face task's orange (#136 2.3); 4 (peaking) \| 6 = 6 keeps "zebra wins" |
| Palette entry written (magenta) | 0x6025D1D8 | **0x604707C4** (entry 6) | loaded with the other 7 on the first show (loader twin, 8 entries) |
| Live view in AF and MF | MOV_TIMEOUT 60 | **0x60470930 == 30000** | no MF condition for the zebra, as on the E-P1 |
| Thresholds | 250 / 235 / 220 | same: the frame buffer format and the plane are the E-P1's (#136 2.4) | |

## 3. Patch design

`sa.S` with `E070` (#129 section 3). Zebra's part: `.set PAL_ZEBRA, 6`; `PAL3 = PALETTE + 24`; with `ZEBRA_DEFAULT` the zebra `FW_GET`
block becomes `mov ZEBRA_DEFAULT,d0` (stage 2a); without it, the prm 0x81F1 read as on the E-P1 (the build with rows).

Row: ZEBRA (30: OFF / LOW / NORMAL / HIGH) in Custom Menu A after PEAKING LVL, **built as a dry run** by `rows_e070.py` (#136 section 6.1): new elements
4931-4937, label text 566, a value record of its own (setting 30 has none in stock) with raw values 0 1 2 3, and the grey record 0x6F412600
without the ART condition (#129 section 3.1), so the row works in ART. Stock's default is 0 = OFF. No dormant element or record is taken over.

## 4. Conflicts

One body with #129: one build (`e-p2-v27-sa`). Zebra also runs in AF live view, where #135 does not remove face frames: while the face task
holds the plane (FACE_OWNER 0) no zebra (E-P1 behaviour; camera step 4).

## 5. Build recipe and checks

As #129 section 5: `e-p2-v27-sa` with `--defsym ZEBRA_DEFAULT=<n>` (fallback only), or `e-p2-v27-sarows` with the row. Extra check: the assembled body holds `and 0x0606` and writes
0x604707C4-C6.

## 6. Emulator checks (#174)

#129's S1 sweep includes ZEBRA x PEAKING x PK LVL. Zebra's own expectations: Y 249/250, 234/235, 219/220 boundaries per level; a cell
with both edge and zebra = index 6; the row: #136 9.1 R6 (4 values), R8, R9; ZEBRA on in AF (MFFLAG 0) still draws; palette entry 6 = (255, 0, 255), entries 2 / 3 untouched.

## 7. Camera test plan (`e-p2-v27-sa` with ZEBRA NORMAL)

| # | Do | Pass if |
|---|---|---|
| 1 | AF and MF live view, a chart and a bright lamp | magenta on the clipped areas; with a LOW / HIGH build the boundary moves |
| 2 | Peaking and zebra together in MF | both shown, zebra wins on shared cells |
| 3 | Live view not visibly slower than stock with zebra on in AF | as stock |
| 4 | Face detection ON in AF on faces | face frames green / orange; no zebra while frames show (E-P1 behaviour) |
| 5 | MENU, playback, capture, magnify, movie | no marks, no hang, none in saved files |
| 6 | MENU > Custom A > ZEBRA, also in ART | OFF / LOW / NORMAL / HIGH switch and persist; not grey in ART |

## 8. Decide before build

| # | Decision | Default |
|---|---|---|
| D1 | Zebra index on the E-P2 (#136 D1) | 6 |
| D2 | Defaults for the stage 2a builds | OFF (peaking test), NORMAL (zebra test) |

## 9. Tests and CRAP

As #129 section 9. **Mutation testing not run: owner decision (2026-12-23)**; not needed for readiness (E-P1 `sa.S` results carry over;
the E-P2 constants are checked by the simulator sweep).

## 10. As built (2026-12-25)

In the same marks body as #129 (`e-p2-v27-sdk`), ZEBRA row in Custom Menu A after PEAKING LVL, default OFF. Index 6, palette entry 6 = (255, 0, 255). S1 covers the zebra
levels and "zebra wins" in index 6; the E070 gate's marks check shows zebra only in the bright half (from column 162). Camera-only: the clip levels on real highlights.

## Builds: reproduce and rebuild

**2.7 beta 1:** The owner confirmed zebra on the first combined candidate.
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
