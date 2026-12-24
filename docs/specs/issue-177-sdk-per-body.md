# #177 SDK per-body address tables (E068, E070, E085)

Issue: https://github.com/Ilia/pen-ep-mods/issues/177. Branch `board/177` (from board/49 at overlays15; board/174 and board/175 merged in).
Inputs: #136, #127 (E-P2), #147, #138, #140, #141 (E-P3). Labels as there: **V** stock bytes, **I** inferred, **U** unknown.

## State / next step

- **Done** (2026-12-24): everything in the issue's scope. No camera build was made and none is needed: the E-P1 bytes did not change.
- **Next, in their own issues:** the E-P2 and E-P3 feature builds. Section 6 is what they must know.
- **After any change here:** `heavy.sh python3 -I "research_notes/SDK per body/identity.py" "$PWD/build/identity"` must print `same` five times.

## 1. Design

One folder per body, `sdk/bodies/<code>/`: `body.toml` (stock file, ranges, `[const]` numbers with their evidence), `fw_api.toml` (stock
functions, symbols, cells), `layout.toml` (regions, hook sites with stock bytes, `keep_out`, named ops), `ctx.h` (what "live view",
"manual focus", "the plane is free" mean, and the plane calls). A recipe says `body = "e070"`; `base` is optional (absent = over stock).

- **Numbers reach the C by name** through generated `body_gen.h`, the assembly through `body_gen.inc`. A number a body does not have is
  absent, so a feature that needs it fails to compile and names it; no feature can run with another body's value.
- **Behaviour that differs is a question in `ctx.h`**, not an `#ifdef` in a feature. E-P1 and E-P2 share `include/ctx_truepic5.h`.
- **The live-view replay is generated** from the hook region's `stock` bytes, and every build compares those with stock block 0.
- **Named ops** (`[op.*]`): fixed edits a recipe asks for when its base lacks them. **`needs`**: a region that is only in RAM with such an op.
- **`[default_sym]` / `[link.sym]`**: `SD_BODY` and `PEAK_BODY` are `sdk_none` (hook/none.S) until the recipe names the base's addresses.
- **`hook/lazy.c`**: canary and `SDK_INIT` in the first live-view pass, for a body without a start-up site (E-P3).

## 2. What moved

| Was | Is |
|---|---|
| `sdk/fw_api.toml`, `sdk/layout.toml` | `sdk/bodies/e068/` (table unedited, same hash; the layout gained `stock` bytes and the test harness origin) |
| `api_table` in `VERSIONS` | `[api_table]`, one hash per body |
| `[hook] site / replay` in recipes | the layout's `[region.lvhook]` |
| block-0 base, stock name, RAM bound 0x60400000 in the generators | `body.toml` (`block`, `ram`; E-P2 to 0x60500000, E-P3 to 0x60800000) |
| section list, entry symbol, assert texts, harness 0x6F350000 in `gen_ld.py` | from the layout |
| time-out 60 (`ov.c`, `demo.c`) | `LV_THROUGH`: 60 / 30000 / 1000 |
| palette 2, 3, 4 | `PAL_PEAK` / `PAL_ZEBRA` / `PAL_OUTLINE`: 2, 3, 4 / 4, 6, 5 / 5, 6, 4; entries below `PAL_FIRST` are never written |
| plane 0xAEE20000, 320 x 240 | `PLANE_ADDR`, `PLANE_W`, `PLANE_H`, `PLANE_PITCH` (E-P3 360 wide, 448 a row); rects and marks holes derive from them |
| battery 552-745, class 512 | `BATT_LOW` / `BATT_FULL`: 552-745 / 584-745 (I) / absent; `BATT_CLASS_A`, `_B` |
| frame table and format, layout cell, font, texts, look ids, marks state | `FRAMES`, `LV_*`, `OSD_FONTS`, `FILM_*`, `PICTURE_FIRST`, `SA_*` |

Golden files: the eight E-P1 files whose first line names their source changed in that one comment line; nothing else. The E070 and E085
files and `e068_body_gen.*` are new.

## 3. Acceptance

| # | Result |
|---|---|
| 1 E-P1 byte identity | `identity.py`: op lists and sha256 of the five builds of section "Builds" equal their pins, after every step |
| 2 golden files | section 2 |
| 3 E070 stub | `e-p2-v27-sdkstub` through `tools/make.py`: `check_pen.mjs` and `check_e070.mjs` (#174) pass. That boot model ends before the start-up task, so `stub_e070.mjs` enters the stub itself: canary digit '6', stock call re-issued once, windows restored |
| 3 E070 with the live-view hook | `e-p2-v27-sdkstub-lv` **does not pass `check_e070.mjs`, by that check's design**: `checkSites` wants the stock bytes at 0x6F559FF4 ("the wrapper's first 9 bytes"), so it refuses every hooked image. Its live-view checks themselves pass through the hook (`stub_e070.mjs`: wrapper x4, info tags, 72 marks, battery check). The candidate form of the check is #176's |
| 3 E085 stub | `e-p3-v27-sdkstub` through `tools/make.py`: `check_pen`, `check_e085.py` and `check_e085_lv.mjs` (#175) pass, **75/75**; the hook is taken at all 13 waits. `stub_e085.mjs`: canary digit '6' after live polling, `.text` in RAM through the raised copy end, windows restored |
| 4 suites | `run_all.py`: 35 of 35 (22 simulator, 13 host). E070 runs every suite but the body-free `rt`; E085 the ABI, the chain and the late start-up |

## 4. Tests and CRAP

| Suite | Result |
|---|---|
| `pytest sdk/test` | 279 passed (one was failing before this branch: `test_batt.py` did not list overlays15 among the builds with the #42 hook; added) |
| `research_notes/E-P1 overlay toggles/test` | 29 passed (includes the full overlays15 rebuild) |
| `tools/test_tools.py` | 46 passed, 3 skipped |

Not from this branch: seven tests in four older E-P1 folders fail with the same messages at its starting commit e62db75. `test_artmenu2`, `test_fdmf`,
`test_fdmf2` and `test_memprobe` expect no other build in ranges that later E-P1 builds now use; `test_build_ring2`, `3` and `5` need the folder
`build/e-p1-v26`, which this worktree does not link.

Coverage (branch): `body.py` 100 %, `gen_fw.py`, `gen_ld.py`, `build.py` 99 %. CRAP (threshold 30): Python max **15.0** (`gen_ld.validate`), C max
**14.0** (`osd_text`); none over 30. `stub_e070.mjs`, `stub_e085.mjs` and `identity.py` are evidence scripts, run, without unit tests of their own.

**Mutation testing not run: owner decision (2026-12-23).** Worth one run when the owner allows it: `body.py` and the new checks of
`build.py` (`check_sites`, `check_needs`, `check_hook`) are what stops a build with another body's bytes. The E-P1 output does not depend on it.

## 5. Evidence commands

```sh
heavy.sh python3 -I "research_notes/SDK per body/identity.py" "$PWD/build/identity"
heavy.sh python3 -I sdk/test/run_all.py "$PWD/build/suites" ; python3 -I sdk/tools/crap.py "$PWD/build/suites"
heavy.sh uv run --no-project --python cpython-3.12-macos-aarch64-none --with pytest python -m pytest sdk/test
heavy.sh build/node/bin/node "research_notes/SDK per body/stub_e070.mjs" build/e-p2-v27-sdkstub/card/DCOLYMP/E0709999.BIN
heavy.sh build/node/bin/node "research_notes/SDK per body/stub_e085.mjs" build/e-p3-v27-sdkstub/card/DCOLYMP/E0859999.BIN 0xaea75001
```

## 6. What the E-P2 and E-P3 builds must know

**E-P2**
- **The FIRMWARE digit site is not a constant in stock.** 0x6F395BD8 is `movbu (37,sp),d0`; the start-up stub writes its middle byte. Without op
  `body_digit` (or a base that has the same edit, as #127's `area_base`) the stub would corrupt that instruction.
- With #127's base, drop `ops = ["startcall", "body_digit"]` (the base has both), list the base's own start-up stub op in `replaced`, and set
  `[link.sym] SD_BODY = 0x6F1B300C`, `PEAK_BODY = 0x6F354600` as the base brings them.
- Nothing is drawn while a guard byte 0x6046F5C4 / C5 is 1 (`PLANE_MAY_SHOW`): meaning U, camera stage 0.
- `BATT_FULL` 745, `LV_CONTROL` 8 and the frame format are I. LV_Y is **0x60470836**. No other E070 cell of these tables was among #127's corrections.
- The marks body (`sa.S`) is not part of the SDK: it needs its own per-body constants (#129).

**E-P3**
- **Route B is not camera-proven.** Every SDK image lies in it and needs `ops = ["copy_end"]`; the builder refuses one without.
- Compiles today: `ov.c` (without the 2.7 widgets), `demo.c`, `text.c`. Missing by name: `OSD_FONTS`, `FILM_*`, `PICTURE_FIRST`, `LV_CELL_*`, `LV_LINE`, `LV_NEXT_Y`,
  `SA_*`, `BATT_LOW` / `BATT_FULL`, `LV_LAYOUT`: settled by probe P0, the battery log and #138 / #140.
- The build must supply `plane_shown`, `plane_clear`, `plane_show`, `plane_hide` (`ctx.h`): path A or B is P0's decision. No link of `ov.c` for E085 was tried.
- `GUI_STATE` read **1** in the lab's live view; `LIVE_CONTROL()` counts only 3, 4, 5, 9 and 11 as plain live view (#147, I). P0 must record state 1, or the widgets may stay hidden.
- The battery mark there returns an icon index and its hook is 8 bytes: `mark.S` does not fit, `mark_e085.S` is still to write (#147).
- The marks must read the aspect with `fw_get(PRM_ASPECT)` (0x3081), not through 0x6F0FDBAE, which #145 hooks.
- `keep_out` holds #142's 0x6EA7D800-0x6EA7DFFF and #145's 0x6EA7E000-0x6EA7E7FF.

**Merging:** `tools/make.py` and `tools/test_tools.py` are byte for byte #176's union of the #174 / #175 tables. A recipe added on another branch needs
`body = "e068"` and no `[hook]`; edits to `sdk/fw_api.toml` / `sdk/layout.toml` go to `sdk/bodies/e068/`.

## Builds: reproduce and rebuild

| Build | Recipe | sha256 | State |
|---|---|---|---|
| `e-p1-v26-s0` (reproduction gate) | `s0-repro.toml` | `ed100c41c38efd3d96bccc6136d2e7ccbb5c721135d5b03af452bcff3aa7601f` | pinned, unchanged |
| `e-p1-v26-sdk0` | `sdk0.toml` | `6027e513a29815b30aa173598df7e4d74a3ad25baa7fe481322852d792d04653` | pinned, unchanged |
| `e-p1-v26-ov` | `ov.toml` | `9827bd6d07ade9f2f11290343d9277dd6da626fcaef25cc92bb794956bd01c5e` | pinned, unchanged |
| `e-p1-v26-batt-diag` | `battdiag.toml` | `809e3987b74030cd076369e339747f9e4070bd532456ca19d8e1ce6b8ce27653` | pinned, unchanged |
| `e-p1-v27-overlays15` | `overlays.toml` + `build_rows.py` | `80d7ae7800ba1984040a28ee32ad7ff049825746d746cbe4c7bb3562548204d2` | pinned, unchanged |
| `e-p2-v27-sdkstub` | `e070-stub.toml` | `711931975dee2dd073fbcbdf2491f951dec8cf01865f8b00855112c32a8f1df5` | pinned, emulator only, not for a camera |
| `e-p2-v27-sdkstub-lv` | `e070-stub-lv.toml` | `e8fd5a56c178007b02501f61a6844ad48c610f439fd601f24a4df8591664ce26` | pinned, emulator only; `make.py` refuses it (section 3) |
| `e-p3-v27-sdkstub` | `e085-stub.toml` | `1ad7e5f22450a2b179f46684678e64bfa1b53c2a5bee8bd6d07dc37ae9750d6e` | pinned, emulator only, not for a camera |

1. Firmware from the build spec: `python3 -I tools/fetch.py <body>`, then `heavy.sh python3 -I tools/make.py builds/<name>.json`.
2. The build spec from its sources: `python3 -I sdk/build.py sdk/specs/<recipe>.toml <absolute scratch dir> --pin`; overlays15:
   `python3 -I "research_notes/E-P1 overlay toggles/build_rows.py" <absolute scratch dir> --write`. Needs `build/toolchain` (GCC 16.2.0, binutils
   2.43.1) and the body's stock file.
