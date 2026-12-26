# #176 [E-P2][2.7][P0] Emulator: start-up to live polling and full live-view replay for E070

Body: E-P2, stock 1.3 (`firmware/OLY_E_070_1302_0000_0000.BIN`, E070, block 0 at 0x6F181420). Host tooling only: no camera firmware here.
Labels: **V** verified (disassembly or an emulator run), **I** inferred, **U** unknown.

## State / next step

- **Done.** Stock E070 runs from reset to live polling on both cores; the gate `emulator/check_e070_live.mjs` runs from `tools/make.py` for every
  unpinned E070 spec (and for pinned ones with `--check`). Section 5 lists each check, section 6 what a build still has to switch on.
- **Next, in the build issues:** battery % row test (section 5, B3) runs for real with the first build that hooks both icon paths; the marks
  check (M) with the first marks body; #133's Fn rows with `area_fn.py`. The exact marks oracle is the build's own C-model test (#129 S1).
- Mutation testing not run (owner decision); not needed for readiness: every check has a broken image or a unit case that flips it.

## 1. How it boots

Core: the pinned `third_party/om-emu` (291b4ab), unchanged. `emulator/ep2/gen_e070.py` generates the body `e070.mjs` and the OSD engine
`e070osd.mjs` from om-emu's E-PM2 (E101) boot lab: every E101 address goes through `xlate-e101-e070.json` (om-emu's cross-build matcher, 231,708
instruction pairs, `xlate101.mjs`) plus a few hand-placed ones, then exact text edits that refuse drift. `e070dev.mjs` holds the devices.

**Why #174 stopped at 0x6F1A43E3:** the E070 is dual-core. Its reset stores CPU 1's entry 0x6F18B608 at 0x99A00140 and writes 1 to 0x990000F0; the poll
waits for CPU 1's kick. The kernel and drivers are the E-PM2's family, the devices are the E-P1's SoC (all V, by the run):

| Unit | E070 |
|---|---|
| Interrupt controller | banks 0x9A400000 (CPU 0) / 0x9A600000 (CPU 1), 108 IRQs, presented +0x200, kick +0x310 / +0x314 (IRQ 107), +0x400 before a halt |
| Kernel timer | 0x99200000, channels 0-4 on IRQ 65-69, microseconds +0x50 (down from 0x3FFFFFFF) |
| GIO | 0x9CE00000: one-shot timers IRQ 14-19, deferred calls +0xF4 / F8 / FC = IRQ 20 / 21 / 22, key pins |
| System controller | 0x99C00000: wake bit 0 = the ON/OFF button (event 12); any other wake makes the GUI power off again. Port 2 is the **cable**, not the card |
| Display / OSD engine | 0x9BE00000, IRQ 13 / 0x9CC00000, IRQ 98: fill has 3 words, widths at bit 12, strides in 32 bytes (E-PM2: 4 words, bit 11, 64 bytes) |
| Camera front end | sequencer 0x9AC00000 (IRQ 3 / 4 / 6), statistics 0x9B000000 / 0x9B200000 (IRQ 8 / 9), image engine 0x9B600000 (IRQ 95) |
| ADC / NAND / clock | 0x99800000 / 0x80000000 / +0x98 of the system controller |

Stand-ins (not the camera's own code): the serial, I2C, SD-command, flash and PWM drivers' transfer calls, the image job wait (S-IMG), the NAND id
(A-FLASHID). Native: both kernels, all tasks, the GUI, the file system, the battery check, the key decoder, the camera sequencer and the frame path. **Not modelled:**
sensor data, statistics, the picture, lens, D-cache, physical timing. Lab time follows the instruction count.

## 2. Start-up (stock, V)

| Lab time | Event |
|---|---|
| ~14 ms | both cores up, wake event |
| ~25 ms | GUI starts; prompt `:-)`, `Usr1_1`, `Pr2` |
| 268-409 ms | TAKE_FUNC queue 111 command 0x19: live view starts natively |
| ~500 ms | 0x6F55A129 sets the wait time-out 0x60470930 to **30000** |
| from ~584 ms | one frame every 16.7 ms: 0x6F559F90 sets bit 0 of the mov task's flag, the wait wrapper 0x6F559FF4 returns |

1.5 s of lab time takes about 3.3 s. The screen, menus and Live Control are drawn by the camera (`research_notes/E-P2 emulator/keys.mjs`).
Errors stock leaves in this lab: 0x2A001001 (no adjustment data), 0x0A012003 and 0x25000502 (no sensor); any other code fails a candidate.

**Correction to #174:** 0x6F1AC790 (51) is an **event flag**, not a message queue: bit 0 = new frame, bit 1 = command.

## 3. The hook site on real passes

`mov` task loop 0x6F559EAD, `call 0x6F559FF4,[],12` at 0x6F559EB8. On stock (control) the site is turned into a `jmp` to a trampoline that replays
`004208fca430094760` and returns to 0x6F559FFD. Every pass is checked: sp, d2, d3, a2, a3 at 0x6F559EBD; (8,sp) = 0 and d0 = time-out at 0x6F559FFD.
59 passes in 1.5 s, 55 with the frame bit. The hook runs **once per displayed frame**.

## 4. Live readings (V, stock, running camera)

| What | Reading | Was |
|---|---|---|
| Wait time-out 0x60470930 | 30000 in live view, -1 before it and in MENU | expected 30000 |
| TAKEFCS_MF 0x603F85E1 / LV 0x603F85EA | 0 / 1 (S-AF, live view); struct pointer 0x603F85DC = 0x603F85E0 | I |
| Plane, id 0x1F01 | **0xAEDF0400** from the camera's own buffer table; its clear 0x6F5594CB clears exactly 76,800 B; empty in stock live view | I |
| Frame buffers 0x6F5CC004 | 0xAE607400, 0xAE9FBC00, 0xAE212C00; shown = `FRAMES[(idx + 2) % 3]` with idx = 0x60470E64, on every frame against the display register 0x9BE00028 | I |
| "Frame-pointer cell" (E-P1 0x6F595BE8) | entry 2 of that table: **0x6F5CC00C** | U |
| Fonts 0xAFCB72A4 | 11 pointers into block 1 | I |
| Layout 0x60453D24 | **5** in plain live view (not 1), 8 in Live Control, 1 in MENU and in one INFO style | 8 was I |
| Gate byte 0x6046F5BC | **1 while the live picture is shown; the gate 0x6F54F803 allows drawing when it is not 0**. #136 2.3 states the opposite; code that calls the gate is right as it is | U |
| 0x6046F5C4 / C5 | 0 / 0 on the LCD (meaning of 1 still U) | U |
| Face detection by Fn | SHOWN_KIND 0x6046F5C6 = 1, FACE_OWNER 0x6046D1C5 = 0; off: owner 1 | V |
| Palette 0x604707AC | 1 white, 2 green, 3 orange; 4-7 free | V |
| Picture top 0x60470836 / 0x60470830 | 0 / 320 at 4:3 | |

**Battery icon.** The GUI mark 0x6F3A5374 (#42's first hook, #136 E4) is **never called** in live view, Live Control or MENU, and answering 255 in the picker
0x6F3A6721 does not hide the icon (it is still drawn, in colour 15). Two paths draw it, the exact twins of `issue-42-battery-percentage.md` "As built: the stock
icon itself"; `research_notes/E-P2 emulator/icon.mjs` switches each off:

| Path | E-P1 | E-P2 | Off alone |
|---|---|---|---|
| GUI op table entry 1 (battery element), main plane | 0x6F461F9C `d334366f` -> 0x6F3634D3 | **0x6F48F824 `b1b3386f` -> 0x6F38B3B1** (table 0x6F48F820, cell 0x6F416C7C) | main plane empty |
| Icon bits, second plane | 0x6F37FEA4 `cdc5e4c00c`, back 0x6F37FEA9 | **0x6F3A825C `cdc5e4c00c`**, back 0x6F3A8261, in 0x6F3A8248 | second plane empty, main still drawn |

The battery build must take **both**, on the E-P1 overlays16 design (hide only while BATTERY % is ON and the level is not 1).

## 5. The checks

`check_e070_live.mjs CANDIDATE.BIN` runs stock (control) and the candidate in separate processes and prints one line per row. What a build contains is read from its
bytes, so a build switches its own checks on.

| Check | Entry points | Expected on stock | Expected on a build |
|---|---|---|---|
| **Start-up** | 0x6F1BB2FB -> 0x6F54DB08; sections 2, 3 | passes | same, through the build's own hook |
| **Loaded bytes** | every byte that differs from stock | none | inside a range the camera's own loaders copied (the raised segment-A end 0x6F1BB2D4 included) |
| **Tail canary** (#89) | 0x6F4EF780-0x6F4F8000 | a pattern set at 0x6F1BB2FB survives | the build's tail (or the pattern behind its end) survives |
| **Settings, cells** | 0x6F1C1124, 0x6F373A3A, section 4 | read | equal to stock; a rows build declares PEAKING LVL 1 -> 0 |
| **Plane, palette, fonts** | 0x6F2045D1, 0x6F5594CB, 0x604707AC, 0xAFCB72A4 | section 4 | equal; entries 4-7 are the build's |
| **M: marks and flicker** (#129 #130 #136 E5) | an edge kept in the three frame buffers, PEAKING / ZEBRA / both off, 100 samples over 3 passes | plane empty | marks only at the edge (4 / 5) or in the bright half (6 / 5); no pixel changes during a pass; nothing written beside the plane |
| **B1: battery check** | 0x6F1E2120, raw 900 / 700 / 560, mode 1 / 0 | 512 | same d0 |
| **B2: mark and picker** | 0x6F3A5374, 0x6F3A6721, 72 cases each | the disassembled rule | the same with the row OFF |
| **B3: icon paths** | 0x6F48F824, 0x6F3A825C | both stock; icon on both planes | both hooked, never one; row OFF: icon drawn; start with BATTERY % ON: 0 pixels on both planes |
| **Keys** (#133 #134) | the OK switch and key ladder, decoded by the camera; the descriptor 41 / 42 state counts while the OK body 0x6F3F0452 runs | Fn toggles face detection; Fn = 398 / 175 does nothing; INFO, OK (layout 8, 13 states), MENU | with #133: Fn = 398 steps the aspect, 175 opens the one-row screen (2 states, layout 8; posted in software, so not judged by the key decoder), OK leaves it, plain OK opens 13 states |
| **Look files** (#131) | a FAT16 card with `LOOKS/ARTn.LUT`, 0x6F1B300C, RECTAB 0x6F1B3E84 | card read, no file curve in the tables | every pass calls the loader; 4 valid files loaded, vignette records 1 / 2 / 6, falling curve refused, missing file keeps the look |
| **Vignette, six slots** | `artvig-run.mjs` (#131 8.5) on the spec | | loader to photo, all slots |
| **EXIF name** (#132) | 0x6F59364C, 16 art codes, **English** | description kept | the look names |
| **Menu rows** (#136 9.1: R1-R6, R8, R9) | entry points there | stock row 269; rows greyed in ART | all six rows |
| **Aspect** (#134 A-E1, A-E2) | 0x6F59C005, 0x6F59C34A, 0x6F59CFFA, 0x6F5829A8, codes 1-9 | stock heights | 6 / 8 / 9 = 2016 / 1728 / 1488 |
| **Stabiliser** (#128) | 0x6F1BB118, 0x6F377CC2, 16 cases | setting ignored | follows the IS setting |
| **Face detection in MF** (#135, added 2026-12-25) | info getter 0x6F373A3A, engine reads 0x6F2168A2 / 0x6F220728 / 0x6F23D74B / 0x6F25AF9C, grey condition 19 by its table word 0x6F411790, 16 cases | AF mode changes nothing | in MF: 0, greyed, no 0x9111 read; grey tables as stock but condition 19 |

**Known failing case, not a gate (owner, 2026-12-24):** E-P2 2.7 stays identical to E-P1 2.7. With the Japanese pack the EXIF stub faults at 0x6F33DD23 (12 of 16 codes:
it reads the English table 0xAFEBF29C). The command prints it as a `KNOWN` line; the fix for every body is #178 (2.8).

`check_e070.mjs` (#174) runs first. It refused **every** image with a live-view hook (it pinned the site's stock bytes); it now accepts a whole `jmp` + nops into block 0 at the
wrapper, mark and battery check, and leaves the hooked routine to the live check.

## 6. Not covered on the host

- #136's film name, focus meter and percentage **pixels** need the overlay build and its glyph expectations (E-P1 `widgets.mjs`); the plane, fonts, passes, capture entry and
  flicker rows are ready for it. Exact crop-border marks per aspect likewise (`ep1/crop.mjs` oracle, LV_Y above).
- #136 R7 (labels as text) and R10 (walk through the tabs) are read back by `test_rows_e070.py`, not run on the screen; `keys.mjs` with `BIN=` shows the menus.
- #134 A-E3 to A-E5 (live-view chains, rectangle table, icon 1118), #133's picker data; #135's whole grey test (one condition polls a timer register the lab lacks: the check calls condition 19 alone).
- INFO pressed in the multi-view style and then MENU stops the lab with a fault on stock (no image engine): a lab limit.
- Sensor, picture, lens, save time, heat, real card speed: camera only.

## 7. Results

Full gate (`check_e070.mjs`, then `check_e070_live.mjs`) on 2026-12-25. These images were made for the emulator only; none was staged for a card.

| Image | Rows passed | Note |
|---|---|---|
| film looks (`area_base,area_film,area_filmhook`) with the menu rows | 162 / 162 | the build's own live-view hook, look loader and six rows |
| film looks with the EXIF name | 162 / 162 | prints the `KNOWN` Japanese line |
| aspect; `e-p2-v27-sdkstub-lv` (#177); `e-p2-no-ibis-v14` | 150 / 150 each | the SDK stub's live-view hook runs on every frame |
| combined core with rows, no live-view hook | 154 / 162, **refused** | correct: nothing calls the look loader 0x6F1B300C, so no look file loads |

- **Tests:** `live.test.mjs` 23, `host.test.mjs` 4, `body.test.mjs` 1, `osd.test.mjs` 5, `units.test.mjs` 13, `e070.test.mjs` 14, `artvig.test.mjs` 7,
  `test_gen_e070.py` 3, `test_tools.py Make` 18. All pass.
- **Broken images that are refused:** wrapper frame, time-out 29999, icon level 76, palette colour, a byte nothing loads, a hook that writes one plane pixel, the battery
  icon hidden on one or both paths, the film build without its hook, the EXIF stub off by one, three rows images, two aspect images, two stabiliser images.
- **CRAP** (threshold 30, V8 coverage merged per byte over all processes, `research_notes/E-P2 emulator/crap-176.txt`): 439 functions, none over 30, highest 28.0
  (`probeChecks`, complexity 28, fully covered). The generator `gen_e070.py` has tests but no CRAP figure.
- **Run time:** the live gate takes about 1 to 2 minutes on a calm machine. The emulator tests with coverage took between 25 minutes and 2 hours, depending on load.

## 8. Commands

```sh
python3 -I tools/oe.py unpack firmware/OLY_E_070_1302_0000_0000.BIN firmware/OLY_E_101_1600_0000_0000.BIN
python3 -I emulator/ep2/gen_e070.py                                              # regenerates e070.mjs and e070osd.mjs
heavy.sh node emulator/check_e070_live.mjs CANDIDATE.BIN [--json OUT]            # the live gate
python3 -I tools/make.py builds/<name>.json [--check]                            # the whole gate; --check for a pinned build
python3 -I "research_notes/E-P2 emulator/image.py" SPEC.json OUT.BIN             # an image for the emulator only
E070_LIVE_INTEGRATION=1 heavy.sh node --test --test-concurrency=1 emulator/ep2/live.test.mjs emulator/ep2/body.test.mjs
mkdir -p build/shots; BIN=OUT.BIN LANG_ID=1 heavy.sh node "research_notes/E-P2 emulator/keys.mjs" build/shots k85@1200,ok@1700 2500    # k85 = MENU; one picture per key
```

Needs the links #174 lists (`build/node`, `build/toolchain`, `build/ep1-lab`, `firmware/*.BIN`, om-emu). The tests that use `build/ep2-specs` images skip without them:
build the specs with `port_ep2.py` / `rows_e070.py`, then `image.py`.

## 9. Added for the E-P2 2.7 builds (2026-12-25, #136)

- **Widgets** (`emulator/ep2/widgets.mjs`, host check in `check_e070_live.mjs` when the core region and both icon paths are in the image): the section 6 gap for text,
  meter and percentage pixels is closed (#136 14.4). The film name is read from the candidate's own English texts; with the look loader in the image it must be
  the six look names.
- **Version** (`emulator/ep2/version.mjs`, with `--version` from `tools/make.py`) and the digit after the start-up to live polling.
- **Marks (M)** runs on a real body; its planted edge moved 2 samples into cell 80 (on the boundary the cell rule cannot see it).
- **Rows**: BATTERY % has three values (RAW); it moved to the R6 group, junk values still read OFF, a stored 2 reads 2 for 7040 only.
- `artvig-run.mjs` reads `parts` ops (rows builds have them).
- Unit tests: `widgets.test.mjs` 6 passed (with `E070_SDK_BIN`, 6 + 3 broken images refused).

## Builds: reproduce and rebuild

This issue has no firmware build. The images in section 7 come from the #127 porter, `rows_e070.py`, #177's stub spec and the v14 spec, through `image.py`.

The [pinned E-P2 2.7 beta](issue-136-e-p2-sdk-port.md#builds-reproduce-and-rebuild) passed 173/173 live checks
and 23/23 vignette checks. These do not model the timing of the progress display during an actual save.
