# sdk/: the shared C build layer for in-firmware features (#84)

One toolchain recipe, one stock-function table, one link layout, one builder and one test harness for every feature that
puts C into the camera's free RAM. Spec: `docs/specs/issue-84-c-build-layer.md`. There are no runtime plugins: a feature is
compiled into the build that ships it. The reference it reproduces byte for byte is the camera-passed `e-p1-v26-s0`.

```
python3 -I sdk/build.py sdk/specs/<recipe>.toml <ABSOLUTE scratch dir> [--write-spec] [--pin]   # build and prove
python3 -I tools/make.py builds/<name>.json                                                      # make the card file
python3 -I sdk/test/run_all.py <ABSOLUTE scratch dir>                                            # simulator + host suites
uv run --no-project --python cpython-3.12-macos-aarch64-none --with pytest python -m pytest sdk/test   # pytest
```

`--write-spec` writes `builds/<name>.json` unpinned; `--pin` writes it with `sha256` after `stock_sha256`. The builder
writes only inside the scratch dir (and `builds/<name>.json` on request). Any broken rule: one message, exit 1.

## What it refuses (T9)

A compiler, assembler or flag set other than `sdk/VERSIONS`; an edited `fw_api.toml` (one hash per body); a recipe
without a `body`; a base over another body's stock file; a hook site or named op whose stock bytes are not there; a region that
is only in RAM with a named op (`needs`) in a build without that op; a thunk whose stock callers disagree
with its row (frame, register list, count, signature bytes); a `probe` row linked into a build the recipe does not call
`diagnostic`; a relative scratch path; a `.su` file missing; a `.bss`; `.text` or `.data` over the recipe's budget; a
symbol that moved from its fixed address; a section outside a declared region, over bytes that are not 0xFF in stock, in
`keep_out`, or a hook region not written whole; a base build that already writes a region; a changed number of references
into the code region (`expect.refs`); a hook site whose stock bytes are not the replayed ones; merge conflicts; and a
result that `make.apply` + `make.verify` do not prove.

## Layout

| Path | Contents |
|---|---|
| `bodies/<code>/`, `body.py` | one folder per camera body (`e068` E-P1, `e070` E-P2, `e085` E-P3), see "Bodies" |
| `bodies/<code>/fw_api.toml` | the stock-function table: address, register list, frame, callers, signature bytes, argument mapping, constants, status (`camera` seen working, `spec` from reading code, `probe` not yet seen) |
| `gen_fw.py` | table -> `fw_thunks.S` (one thunk per row), `fw_gen.h`, `fw_syms.ld`, the simulator fakes and the host fakes; `check_stock` scans block 0 for the callers |
| `bodies/<code>/layout.toml`, `gen_ld.py` | the regions an sdk build may write (core code, data windows, the hook sites: start-up, live view, #42 battery check), `keep_out` ranges of other builds, the three canary bytes; link script and `layout_gen.h` |
| `build.py`, `VERSIONS`, `specs/*.toml` | the builder, the pinned versions, one recipe per build |
| `hook/` | `entry.S` (start-up stub and the live-view chain), `tick.c` (registry walk) |
| `rt/` | `memcpy`/`memset`/`memcmp`/`strlen`, 5x7 text |
| `features/` | `canary` (start-up self test), `demo` (stage 0's "2.6"), `ov` (#49 compositor), `batt` (#42 capture hook and BATT widget, with `OV_WITH_BATT`) |
| `include/` | `fw.h` (addresses, `RB`/`RW`, `SDK_PRE_TICK`, `SDK_INIT`), `sdk.h` |
| `ref/s0/` | the frozen stage-0 sources the reproduction gate builds |
| `test/` | simulator and host suites, pytest, the fake generator driver |
| `tools/cmut.py`, `tools/crap.py` | C mutation testing and CRAP |

## The contract for a feature

* `void f(void)` or `int f(void)` only. GCC passes d0/d1 and the hook cannot spill more. Stock functions are called through
  the generated thunks (`fw_*`), which open a word, make the stock call with the function's own register list and frame, and
  restore. A new stock function is a row in the body's `fw_api.toml`.
* No `.bss`: nothing zeroes it. Every variable has an initial value. Data goes to the data windows of the body's `layout.toml`.
* Work that runs every live-view pass registers with `SDK_PRE_TICK(name, fn)` (run in the order of the names) and start-up
  work with `SDK_INIT(name, fn)`. Name `00_canary` is the canary's. A build with one feature that owns the plane names
  `owner` (and `post`) in its recipe's `[link]`: the chain is pre-ticks, owner; if the owner returns 0, the stock peaking
  body, then `post`; then the replayed hook bytes and a jump back.
* Stack: the live-view task has little. The builder prints the deepest frames (today at most 56 bytes, `ov_draw`).

## Bodies

| File of `bodies/<code>/` | Holds | Reaches the C as |
|---|---|---|
| `body.toml` | stock file and sha256, block-0 and RAM range, `[const]` numbers with their evidence | `body_gen.h` (`#ifndef` / `#define`), `body_gen.inc` (`.set`) |
| `fw_api.toml` | stock functions with this body's register list, frame, caller count and signature; symbols; data cells | thunks, `fw_gen.h` |
| `layout.toml` | regions, hook sites with their stock bytes (`stock`), `keep_out`, named ops (`[op.*]`), `[default_sym]` | link script, `LV_REPLAY` |
| `ctx.h` | the questions the C asks (`LV_RUNS()`, `FOCUS_IS_MF()`, `PLANE_IS_FREE()` ...) and the plane calls | included by `fw.h` |

* **No number of one body in `features/`, `rt/`, `hook/`, `include/`**, and no `#ifdef SDK_BODY_...` there: a feature asks for a
  number or a question by name (`test_body.py` checks both). A number a body does not have is absent, so the feature does not compile for it.
* **A new body**: copy a folder; `gen_fw.py --body <code> --check` until every row matches its stock file; put the table's hash under
  `[api_table]` in `VERSIONS`; add the code to `CODES` in `test/test_body.py` and its suites to `test/run_all.py`; write the golden
  files with `UPDATE_GOLDEN=1` and read them; link a stub recipe (`specs/e070-stub.toml`) and run it through the body's emulator checks.
* **A body without a start-up site** (E-P3) has no `[region.startup]`: add the unit `hook/lazy.c`, which runs the canary and the
  `SDK_INIT` entries in the first live-view pass. **A base without an SD loader or marks body**: add the unit `hook/none.S`.

## Adding things

* **A stock function**: add a `[[func]]` row (address, `regs`, `frame`, `callers`, `sig`, `args`/`set`/`ret`, `status`,
  `src`). `python3 -I sdk/gen_fw.py <scratch> --body <code> --check` compares it with stock block 0. Update the body's hash under `[api_table]` in `VERSIONS` (the
  builder prints the hash it wants) and rebuild the reproduction gate.
* **A feature**: a folder under `features/`, a recipe in `specs/` (`name`, `body`, `description`, `base`, `replaced`, `ops`,
  `[expect]`, `[link]`, `[define]`, `[merge]`, and a `[[unit]]` per source: kind `asm`, `c` or `thunks`), tests in `test/`.
* **A region**: only in the body's `layout.toml`, and only after `docs/specs/README.md` "Claimed free space" has the row.

Recipe fields: `body`, `base` (the spec the ops go over; absent = the body's stock file), `replaced` (block-0 offsets of the base
ops this build rewrites), `ops` (named ops of the layout the base does not have), `[link] drop` (hook regions left alone) and
`[link.sym]` (addresses for the layout's `[default_sym]` names), `[expect] sha256`/`ops`/`refs`, `[link] registry owner post text_budget data_budget fixed`, top-level `diagnostic` (allows `probe` rows) and `digit` (the FIRMWARE minor digit the canary computes, 0-9, default 6, #179),
`[define]` (C macros), `[merge] specs` (other builds merged over the same base; the recipe's own change wins).

## Tests

* `test/run_all.py`: simulator suites (`abi rt tick tick0 tickdef sdk0 ov batt`, `mn10300-elf-run`, fakes entered the stock way
  that clobber what a stock callee may and log every argument) and host suites (`h_*`, the same sources under cc with a RAM
  model, for gcov and for the failure paths the simulator cannot reach, such as a RAM window that does not hold).
* pytest: `test_gen_fw.py` (T1-T4), `test_gen_ld.py` (T5), `test_build.py` (T6, T9), `test_repro.py` (T7 reproduction gate
  and the pinned builds), `test_sim.py` (the suites above).
* `tools/cmut.py <suites> <source> <scratch>`: C mutation testing, the simulator and host suites are the oracle.
  `tools/crap.py <scratch of run_all>`: CRAP = comp^2 (1 - cov)^3 + comp from gcov line and branch coverage and a decision
  count. Python: `cd sdk && nice uv run --no-project --python cpython-3.12-macos-aarch64-none --with mutmut --with pytest mutmut run --max-children 2`
  (needs temporary symlinks `sdk/firmware`, `sdk/builds`, `sdk/build` to the repository's; remove them and `sdk/mutants`).

## Evidence (AT4), 2026-12-09

| Item | Value |
|---|---|
| Stock | `OLY_E_068_1402_0000_0000.BIN`, sha256 `5d132d8482714294a8157f3dc857a93550fdd9a3c3e2cb42714daf4c2dcbe654` |
| SDK version | 0.1 |
| Compiler / assembler | `mn10300-elf-gcc (GCC) 16.2.0`, `GNU assembler (GNU Binutils) 2.43.1` |
| Flags | `-Os -ffreestanding -mno-mult-bug -fno-common -ffunction-sections -fdata-sections -fno-zero-initialized-in-bss -fstack-usage -Wall -Wextra` |
| API table | 22 rows, 14 thunks, sha256 `43c7d6848f7e5dd6a475108bb4bcf05704ad4483ffe45efb7c1c63cfe18aef7e` |
| Reproduction | `s0-repro.toml`: 195 ops, sha256 `ed100c41c38efd3d96bccc6136d2e7ccbb5c721135d5b03af452bcff3aa7601f` = `e-p1-v26-s0` |
| `e-p1-v26-sdk0` | sha256 `6027e513a29815b30aa173598df7e4d74a3ad25baa7fe481322852d792d04653`, 195 ops; `.startup` 23 B, `.lvhook` 9 B, `.text` 1184 B (budget 0xA00), `.data` 4 B |
| `e-p1-v26-ov` | sha256 `9827bd6d07ade9f2f11290343d9277dd6da626fcaef25cc92bb794956bd01c5e`, 235 ops (merged over `e-p1-v26-sa-both2`); `.text` 1764 B (budget 0xC00), `.data` 6 B |
| `e-p1-v26-batt-diag` | sha256 `809e3987b74030cd076369e339747f9e4070bd532456ca19d8e1ce6b8ce27653`, 236 ops (ov + the #42 hook `.battcap` 6 B at 0x6F1E0FA5); `.text` 2220 B (budget 0xC00), `.data` 32 B; API table sha256 `60ff1eb2b92c786c2a1709188af1c4ae32641582d9f64abc8195f557cfaf5c07` (2 `[[sym]]` + 1 `[[data]]` row added) |

`core_cold` (0x6F336200-0x6F3367FF, README row #84) is not declared in `layout.toml`: row #92 (0x6F336400-0x6F3366FF) lies
inside it. No sdk build writes it until the owner says who gives way.

## Test results (2026-12-09)

| Layer | Result |
|---|---|
| Simulator + host suites | `run_all.py`: abi, rt, tick, tick0, tickdef, sdk0, ov and h_canary, h_ov, h_sdk0, h_rt all pass |
| pytest | 196 tests (gen_fw, gen_ld, build, build flow, exact wording and golden files, tools) pass; `test_repro.py` / `test_sim.py` need the toolchain and the stock file and also pass |
| C mutation (`tools/cmut.py`, simulator + host suites as oracle) | ov.c 224 mutants, 97.3% killed; text.c 38, 94.7%; demo.c 51, 98.0%; canary.c 63, 92.1% before the host failure-path suite was added; rt.c 12/12; tick.c 5/5. Every survivor is equivalent: array dimensions never indexed (`pal_fixed[7][3]`, `weights[4]`), corner pixels drawn by both outline loops, `0x10 >> 5 == 0` in the font column bound, boolean flags set to 2 instead of 1, `% 10` of a sum of 6 |
| Python mutation (mutmut, gen_fw / gen_ld / build) | 2170 mutants, 2155 killed (99.3%), 15 survivors, all equivalent or layout-bound: file names in upper case (macOS file system ignores case: `versions`, `FW_API.TOML`, `FIRMWARE`, `BUILDS`, `.SU`), `<i` vs `<I` of a 32-bit displacement masked to 32 bits, and 8 in `gen_fw.main` that change how the tool finds `tools/` and the stock file (killed by `test_check_runs_standalone...` in the real layout, which the mutmut copy cannot run) |
| CRAP (threshold 30) | C: max 10.0 (`demo.c:s0_tick`, `text.c:sdk_text`), `ov_tick` 7.0, all functions at 100% line and branch coverage from the host (gcov) runs. Python (coverage.py branch + radon): max 15.0 (`gen_ld.validate`), none over 30 |
