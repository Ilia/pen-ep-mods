# #140 [E-P3][2.7] Focus peaking with colour and PEAKING LVL: build spec (research, 2026-12-23)

Issue: https://github.com/Ilia/pen-ep-mods/issues/140. Milestone E-P3 2.7. Body E-P3, E085 fw 1.6, block 0 base 0x6E601420.
Includes low-light peaking (#10) and crop-aware peaking (#163). Section 7 records the implementation and supersedes the
early design in sections 3–4. Emulator only. Labels **V** / **I** / **U** as in `issue-147-e-p3-sdk-port.md` (V rows re-checked by
`python3 -I "research_notes/E-P3 live view/e3lv.py" check`). The live-view hook, the plane, the frame buffers, the code region and the
probe build P0 are specified once, in **#147 sections 2-5 and 8-10**; this spec adds the peaking body and its rows.

## 1. E-P1 reference

| E-P1 | What |
|---|---|
| #38 / #39 (2.0) | peaking in MF live view: v25 stub 0x6F1B1F20 -> body 0x6F1B1F35, the face plane, palette entry 2 |
| #40 (2.6, `e-p1-v26-sa-sens2` / `sa-both2`) | PEAKING row (setting 264, prm 0x9A21: OFF / R / Ye / W) and PEAKING LVL (setting 399, prm 0x30C1: raw 0 NORMAL threshold 40, 1 LOW 64, 2 HIGH 24) in Custom Menu A, through dormant settings and the v25 menu method |
| `research_notes/E-P1 screen aids/src/sa.S` | the body: 160 x 120 cells of 2 x 2 plane pixels; per cell `d = |Y(x+1) - Y| + |Y(y+1) - Y|`, edge if `d >= TH`, plane index 2; zebra in the same pass (#141); redraw every second pass (`MASK` 1); peaking only when MF (0x601F79A5 == 1) and live view (0x601F79AD == 1); hide when nothing is wanted; first show loads the palette (entry 2 = red, + green for yellow, + blue for white) |
| #163 (`CROP`, `GUARD`, `e-p1-v27-crop`, in 2.7) | no false lines at a crop edge: the first and last cell rows of the picture rectangle (LV_Y 0x6025D25A, from the LCD rectangle table) sample towards the picture; GUARD leaves out 2 rows at each edge |
| #49 `HOLES` (2.7) | the cells the widgets own are left out (span lists `ov_holes`, written by the compositor before each pass) |
| #10 (2.7) | camera pass in dim light on `e-p1-v27-overlays5` with LOW / NORMAL / HIGH: **no extra tuning** (no dark floor) |
| E-P1 2.7 = `e-p1-v27-overlays14` | PEAKING LVL under PEAKING in Custom Menu A |

## 2. E-P3 sites (beyond #147 section 2)

| Item | E-P3 | Label |
|---|---|---|
| Hook, pass, time-out | wait wrapper 0x6E89AF67 (9 B), back 0x6E89AF70, live view while `RW(0x60605E70) == 1000` (#147 2.2) | V |
| MF | `RB(RW(0x60575E04) + 5) == 1` (#147 2.5) | V |
| Live-view screen | gui_sm 0x607147A8: super 2 and state in {0x03, 0x04, 0x05, 0x09, 0x0B} (still live-view screens) | V address, I values (P0) |
| Magnified (MF assist / x7 x10) | camtop 0x605AED0D == 8: the frame is a 1:1 sensor window; peaking stays valid (E-P1 kept it) | V address, I value |
| Output | `disp_dev` 0x60604754 == 1 (TFT); other outputs: no peaking (as E-P1) | V |
| Plane | img3, 448 pitch x 240, 360 wide on the TFT, our buffer RAM 0xAEA80000, path A (#147 2.3) | V geometry, U path (P0) |
| Palette | 0x6067CA08 {R,G,B,pad} x 8; stock 0-3 (black, white, green, orange); **peaking = index 5** (`PAL_PEAK`), zebra 6, outline 4, warning 7 (#147 4.5) | V |
| Owner | img3 shadow 0x6034CB18 == 0 or our buffer; with #146, no face frames in MF | V |
| Shown live-view buffer | img1 shadow 0x6034CB10 (one of 0xADA76300 / 0xADB66300 / 0xAD986300) | V |
| Frame format | YUYV, pitch 1600 (fovea, E-PL3); byte order and the picture rectangle per aspect | I / **U (P0 rows 2-3)** |
| Rows | PEAKING and PEAKING LVL need two dormant settings with menu rows on the E-P3 (the #89 contract, #138). **Not setting 260 (prm 0x9A21)**: on the E-P3 the GUI reads it (0x6F059BF3, 0x6F059C73, with an index). Settings 29 (prm 0x81F1) and 395 (prm 0x30C1), the E-P1 ZEBRA / PK LVL prms, have no immediate load of their prm in block 0: candidates for #138 to confirm dormant | V (scans), I (dormant) |

## 3. Patch design

**Marks body `sa_e085.c`** (C; the E-P1 `sa.S` is camera-passed and stays frozen for the E-P1):

- Called by the E-P3 `lv_entry` (#147 5) when the compositor (`ov_tick`) returns 0, i.e. marks are wanted in a safe context; it is
  `void sa_e085(void)`, uses no stack beyond its locals (the wrapper frame is 12 B; the deepest E-P1 frame is 56 B).
- Each pass: read PEAKING (0..3, else 0) and PEAKING LVL (raw 0 NORMAL 40, 1 LOW 64, 2 HIGH 24) through `fw_get` (0x6E630D6B) with the
  E-P3 prms #138 assigns; peaking only if `AF_IS_MF()` and `LV_ON()`; the key `pk | zb << 2` changing hides once (as `sa.S`), the next
  pass shows with the new palette (entry 5 = red, + green for yellow, + blue for white; zebra entry 6 magenta).
- Cells: **180 x 120** cells of 2 x 2 plane pixels (360 x 240), cell (cx, cy) samples the shown buffer at the picture point
  `(x0 + cx * w / 180, y0 + cy * h / 120)`, Y of pixel p of a line at byte `2p` (YUYV: Y0 U Y1 V; P0 row 2 confirms or gives the
  order), right neighbour `+2` (next pixel), lower neighbour `+1600` (next line); same metric and thresholds as `sa.S`; plane bytes
  `PAL_PEAK` where edge, `PAL_ZEBRA` where zebra (zebra wins), else 0; writes two `u16` per cell (rows `y` and `y+1`, pitch 448).
  The per-cell picture offsets are a 180-entry column table and a 120-entry row table rebuilt only when the picture rectangle changes
  (no division in the loop).
- Picture rectangle `(x0, y0, w, h)` in the buffer: from the flip-table entry of the shown buffer (x, y at +4 / +8 of the 16-byte
  entry whose +0 equals the img1 shadow) and the size P0 measures per aspect (U until P0; a build-time table per aspect code, or the
  run-time width / height if P0 finds them in a register).
- **#163 CROP / GUARD on the E-P3:** cell rows outside the picture rectangle's rows (bars of 16:9 / 3:2 / 6:6 / 2:1 on the 3:2 OLED)
  are written 0; the first and last picture cell rows sample towards the picture; GUARD leaves out 2 cell rows at each edge (E-P1 2.7
  rule, from the 21:9 camera finding).
- **HOLES:** the same span-list format as `sa.S` (`ov_holes`: per cell row a kind, per kind a list "draw n, skip m, ..., 0"), sized for
  180 cells; the compositor writes the list set before each pass (#147 6, #49).
- Cadence: redraw every `MASK + 1` passes once shown; `MASK` = 1 as the E-P1 until P0 measures the pass time (the pass counter in the
  P0 panel against a stopwatch, and the body's time with the free-running timer `timer_now`, fovea 0x98900074, read in the probe).
- **#10:** LOW / NORMAL / HIGH thresholds unchanged (E-P1 camera pass, no floor). The dim-light check is a camera step (section 7, 6).

Hide rules (as `sa.S` / `ov.c`): nothing wanted, not live view (time-out != 1000), not the TFT, owner not free, gate byte
0x60604755 != 2: hide (path A kind 4) only when we showed.

### Memory placement and conflicts

`sa_e085.c` links into the SDK core region (0x6EA6D000-0x6EA74FFF) with the compositor; its state (key, counter, column / row tables:
about 0x200 B) in `.data_b` (0xAEA76000-0xAEA76FFF). The plane buffer is #147's (RAM 0xAEA80000-0xAEA9A3FF). Conflicts: none with
#146 (separate range, identical op R); the rows depend on #138's menu work (the only shared resource: the dormant settings and their
menu rows).

## 4. Build recipe

Build **`e-p3-v27-sa`** (peaking + zebra, #141), base `e-p3-no-ibis-v17`; recipe `sdk/specs/e-p3-sa.toml` (`body = "e-p3"`, units:
`hook/entry_e085.S`, `hook/tick.c`, `plane_e085.c`, `sa_e085.c`, `features/canary/canary.c`, thunks; `[link] owner = "sa_owner"`,
a small owner that returns 0 when marks are wanted, as `ov_tick` does without widgets), plus the rows' menu data from #138's
builder (merged with `[merge] specs`). Requires the per-body SDK of #147 section 4. Commands:

```sh
python3 -I tools/fetch.py e-p3
python3 -I tools/oe.py unpack firmware/OLY_E_085_1600_0000_0000.BIN
python3 -I sdk/build.py sdk/specs/e-p3-sa.toml "$PWD/build/e-p3-v27-sa-scratch" --write-spec
python3 -I tools/make.py builds/e-p3-v27-sa.json
```

Checks: #147 section 8 list (hook bytes, op R, regions, keep_out, thunk callers / frames, apply + verify).

Tests (to write with the body): host suite (`h_sa_e085`, gcc + RAM model): a synthetic YUYV frame with a vertical and a horizontal
edge, a flat noisy field (sigma 3 / 8 / 12), crop bars of each aspect; asserts: marks exactly on the edges at each level, none on the
bars nor within GUARD, the HOLES cells untouched, zebra over peaking, palette bytes per colour, key change -> one hide then show,
every refusal (not MF, time-out != 1000, not TFT, owner busy, gate) hides only when shown. Simulator suite (`mn10300-elf-run`) for
the hook entry with fakes at 0x6E888ADE / 0x6E630D6B. CRAP with `sdk/tools/crap.py`; numbers into this spec. Mutation testing
not run: owner decision (2026-12-23); the owner decides at build time whether `cmut.py` runs on `sa_e085.c` (the E-P1 marks body was
mutation-tested, and the E-P3 body is new code on a new frame format, so a run is advisable before the camera build).

## 5. Emulator checks (#175)

#147 E1, E2 and E5, plus:

| # | Entry and setup | Expected |
|---|---|---|
| S1 | `sa_e085` with the RAM model: a 1600-pitch YUYV buffer holding a black / white vertical edge at x = 400, img1 shadow pointing to it, flip entry x = y = 0, PEAKING = 1, LVL raw 0, MF | plane cells on the edge column = index 5, all others 0; palette entry 5 = (255, 0, 0); show requested once |
| S2 | Same, PEAKING = 0 and ZEBRA = 0 | hide requested (if shown), no plane write |
| S3 | Same, time-out 0x60605E70 = -1 | hide, no frame read |

## 6. Camera tests (`e-p3-v27-sa`; after P0 has fixed the frame constants and D1)

Use the native Custom Menu rows for colour and level. The extended reset copy
must be verified on the camera first.

| # | Do | Pass if |
|---|---|---|
| 1 | FIRMWARE screen; start-up | BODY 1.Z; no slower start |
| 2 | MF, PEAKING Red / Yellow / White, LVL NORMAL, textured subject, focus sweep | marks on in-focus edges in the chosen colour, they fall off out of focus; stock AF / face frames never coloured differently (indices 2 / 3 untouched) |
| 3 | LVL LOW / NORMAL / HIGH on the same scene | fewer / more marks in that order |
| 4 | S-AF, C-AF | no marks; MF again: marks |
| 5 | Aspect 4:3, 3:2, 16:9, 6:6 (and 2:1 once #145 has it): defocused flat card, then real detail at the edge | no lines along the bars or picture edges (#163), detail near the edge still marked |
| 6 | Dim room (EV 3-5), flat wall and textured target, at each level (#10) | wall nearly clean at NORMAL, target still marked |
| 7 | Magnify x7 / x10 in MF | marks follow the magnified picture or vanish; no freeze |
| 8 | MENU, playback, Live Control, sleep, HDMI | no marks over them; marks return in live view |
| 9 | Face Priority ON in MF (with #146 merged) | marks continuous, no face frames |
| 10 | 5 shots, burst, movie | no mark in any file (`tools/photo_check.py`), no hang |
| 11 | Hold OK at power-on with the base file | the updater starts |

## 7. Shared marks pass on BODY 1.B

`research_notes/E-P3 live view/marks.h` uses the native information getter
on MOV for PEAKING (7043), PEAKING LVL (7044), ZEBRA (7045) and aspect
(392). Only MF enables peaking. Red, Yellow and White use palette index 5,
with Normal, Low and High thresholds of 40, 64 and 24 respectively. Zebra
uses index 6 and takes priority over a coincident edge. DISPLAY restores
black for these two entries when it returns to the native plane. It leaves
the stock green and orange entries alone.

MOV accepts only the three known frame addresses. It samples one cell
per 4×4 LCD pixels, inside the aspect rectangle with two further cells
clear at each edge. It redraws every second pass, or immediately on a
change of settings or widget content. Widgets draw last. The builder
replaces the 1.B version label, linked overlay and initial state, now 40
bytes. The 3,016-byte overlay has SHA-256
`4355a7b29532bea9fcd40b590f5c42e438eb744801825cea80e6b32d6f2b6a69`.

The linked image passed the two guest tests for threshold boundaries,
all nine crop masks, colour, widget precedence and AF handoff. The 1.B
control also passed with its matching overlay. Installed in virtual flash,
the linked image produced the expected LCD pixels in S-AF, MF and C-AF,
including INFO hiding and restoration. These trials use supplied samples.
The physical frame origin, luma byte order, range, optical response and
cadence still require a camera test.

The builder reproduced the 580-operation spec at `767abfd` byte for
byte. Both builder tests passed. A separate pack and verification of the
stock differences produced the firmware digest below. The linked guest
rejected 60/60 mutations, and the LCD replay rejected 25/25. The highest
guest C CRAP was 27.019 in `prepare`.

The packed 1.B and 1.Z installation checks and the stock, archived,
1.O and 1.M controls passed. The stock run brings `checkMenuLayout`
from CRAP 34.12 (only the installed menu exercised) to 13 (both paths).
The BODY, reset and installation checks detected 9/9, 8/8 and 10/10
mutations respectively. The five replay selectors detected 25/25.
The builder and staging tests caught 15/15 mutations each. Three of
four linker mutations compiled and all three changed the expected
image. Removing the menu dependency from marks failed compilation
because the settings reader and meter helpers were missing. It is
excluded from the score. Maximum linker CRAP was 9.

The first packed run stopped at the Custom Menu test with High zebra
enabled. The LCD held `0xAEA80000` while MOV had published `0xAEA9A400`.
The separate shooting LCD replay passed, as did all ten bursts with 48
files. Neither result proves what happened between MOV and DISPLAY.
The follow-up test compares the two planes on a fixed frame and watches
the actual img3 register stores, including the first pending update.

The packed Custom Menu replay passed with no skips. Both 107,520-byte
planes were identical. The next DISPLAY store selected the pending
plane and both buffers reached the LCD during the 150 ms observation.
The test still rejects stale pixels or a missed publication. It caught
19/19 targeted mutations. CRAP was 2 for `checkRefresh` and 10.08 for
`shootingAids`.

Full staging at `39d1b3a` passed all 12 named replays (1, 8, 2 and 1),
with no failures, cancellations, skips or TODOs. All ten bursts produced
48 matching files. Boot and updater passed 10/10, including rollback
to stock and refusal of a damaged file. Live view passed 77/77, with
813 requests and 283 frame wakes on both images. The builder reproduced
spec SHA-256 `a5c28344bd8f381ede2946c80a9f2ea12f434068230ecef69faea0becd7fe458`.
The packed file and local card copy matched byte for byte. This run
used the 1.Z branch's checks, before the combined 2.7 startup changes.

## Builds: reproduce and rebuild

| Build | Build spec | sha256 | Pinned | State |
|---|---|---|---|---|
| `e-p3-v27-sa` | `builds/e-p3-v27-sa.json` | `1555df91e5adcc2fd8b845772d34e5c327a68e98d3fb103ef2988abd1d3f8f31` | no | built, emulator staging passed; no camera test |
| BODY 2.7 | `builds/e-p3-v27.json` at `10c828c` | `66f1c9c63bc4176f13debe3147885ca46c21bd3ccfe744e1cc3a12adbfe12c43` | no | superseded |
| BODY 2.7 | `builds/e-p3-v27.json` | `15818364612284a2136d85222a24190acfde8838e0779fabbe89f1c5042c2790` | yes | built, emulator only; [rebuild commands](issue-201-e-p3-min-shutter.md#builds-reproduce-and-rebuild) |

1. Firmware: `python3 -I tools/fetch.py e-p3` then `python3 -I tools/make.py builds/e-p3-v27-sa.json`.
2. Build spec: `python3 -I "research_notes/E-P3 live view/build_aids.py" builds/e-p3-v27-sa.json`. Requires the MN10300 toolchain under `build/toolchain` and `builds/e-p3-v27-menu.json`. Checks both input hashes, the linked overlay, stock space, overlaps and the repacked file.
