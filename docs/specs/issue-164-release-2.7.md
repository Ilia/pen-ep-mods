# E-P1 2.7 release: test quality

Release under test: `e-p1-v27-overlays16`, sha256 `077f4fb76c294f6d5c7253949c814b5660d8842c16b425cb24a26d150c5da157`, camera-passed
(builds/e-p1-v27-overlays16.json, branch board/49 at 6430946). Component evidence: [issue-164-ep1-27-integration.md](issue-164-ep1-27-integration.md).

## Mutation testing, 2026-12-24

Owner-approved release-wide run (2026-12-24) on branch `board/164-mutation`. Every heavy job went through
`.pen-heavy-tools/heavy.sh` one at a time; mutmut 3.10.0 with `--max-children 2` (uv, CPython 3.12); C with `sdk/tools/cmut.py`
(capped at 2 workers). Firmware bytes were not changed: only tests, test infrastructure and mutmut configuration.

Score = killed / (mutants that compile or import). mutmut "suspicious" (slow, killed late) and "no tests" counts are given
separately; every survivor is listed with its triage: **test** = a missing test, written and the mutant rerun and killed;
**equiv** = an equivalent mutant (cannot change behaviour), with the reason.

### Setup notes

* The sdk mutmut copy (`sdk/mutants/`) resolves the repository root to `sdk/` (`build.py`: `ROOT = HERE.parent`), so it needs
  `build`, `firmware`, `builds` and `research_notes` reachable from `sdk/`: untracked symlinks `sdk/build -> ../build`,
  `sdk/firmware -> ../firmware`, `sdk/builds -> ../builds`, `sdk/research_notes -> ../research_notes` for the run (removed after).
* mutmut 3.10 stops the whole run when importing a `conftest.py` raises (pytest exit code 4), which `sdk/test/conftest.py` did under
  mutmut's forced-fail check (`body.load("e068")` at import). It now loads `E068` / `BASE` on first use (module `__getattr__`), commit 32d90cf.
* `research_notes/E-P1 art vignette/` had no mutmut configuration although `artvig.py` makes three ops of the release; added
  `pyproject.toml` (artvig.py, make_looks.py) and the memory-cap `conftest.py`, commit 58d93a6.

### Python (mutmut 3.10)

#### sdk/ (body.py, gen_fw.py, gen_ld.py, build.py)

`source_paths` covers every Python module of the SDK build (the per-body tables `body.py` are new since 2.6 and listed); `sdk/tools/cmut.py`
and `crap.py` are test tools (tested by `sdk/test/test_tools.py`, not in the release path) and stay out.

| | mutants | killed | survived | suspicious | timeouts | no tests | score |
|---|---|---|---|---|---|---|---|
| first run | 2738 | 2708 | 28 | 2 | 0 | 0 | 98.9 % (2708 / 2738; suspicious counted as not killed) |

Survivors and triage:

| mutant | change | triage |
|---|---|---|
| `body.Body.table` 4, `Body.layout` 4, `load` 12, `outputs` 16 | `fw_api.toml`, `layout.toml`, `body.toml`, `ctx.h` in upper case | equiv: the macOS file system ignores case |
| `body.load` 18 | the field list joined by `'XX, XX'` in the "must have exactly" message | test: the exact message (`test_load_refuses_unknown_bodies_and_malformed_files`) |
| `gen_fw.call_sites` 49 | `<i` -> `<I` of the call displacement | equiv: the sum is masked to 32 bits |
| `gen_fw.body_arg` 13 | `argv[i + 2:]` -> `argv[i - 2:]` | test: `--body` in the middle and first with five words (`test_the_command_lines_take_a_body`) |
| `gen_fw.body_arg` 17 | the code after a trailing `--body`: `""` -> `"XXXX"` | test: the refusal names the body `''` |
| `gen_fw.main` 19, 23, 25 | `sys.path.insert` of `tools/`: `None`, `str(None)`, `XXtoolsXX` | layout-bound: the mutmut copy has `tools/` on the path from conftest; in the real layout each one fails `test_check_runs_standalone_with_nothing_on_the_import_path` (checked by hand: `python3 -I` of the mutated file with `--check` exits 1, unmutated 0) |
| `gen_fw.main` 22 | `sys.path.insert(1, ...)` | equiv: entry 0 is the script's own `sdk/`, which has no `oe.py`; checked by hand, exits 0 |
| `gen_fw.main` 26, 31 | `TOOLS`, `FIRMWARE` | equiv: case-insensitive file system |
| `build.compile_unit` 45 | `.su` -> `.SU` | equiv: case-insensitive file system |
| `build.refs` 45 | `<i` -> `<I` of a displacement masked to 32 bits | equiv |
| `build.check_hook` 18, 43 | refusal text wrapped in `XX` | equiv: message wording; the tests match the text inside it |
| `build.body_ops` 10, 12 | `lay.get("op", {})` -> `None` / no default | test: a layout with no `[op]` table refuses a named op (`test_body_ops_are_the_layouts_named_ops_in_the_recipes_order`) |
| `build.check_needs` 18 | default `new` of an op without one: `""` -> `"XXXX"` | equiv: a needed op's `new` is non-empty lower-case hex, never either default |
| `build.check_needs` 36 | `len // 2` -> `len / 2` | equiv: `new` is whole bytes of hex (even length), so the float is the same number |
| `build.check_needs` 37 | `len // 2` -> `len // 3` | test: an op that overruns a `needs` region is in no region (`test_check_needs_wants_the_op_that_brings_a_region_into_ram`) |
| `build.image` 5 | `VERSIONS` -> `versions` | equiv: case-insensitive file system |
| `build.build` 16, 18 | `spec.get("link", {})` -> `None` / no default | test: a recipe without `[link]` selects with `{}` (`test_a_recipe_without_link_selects_with_an_empty_link_table`) |
| `build.build` 41, 165 | `FIRMWARE`, `BUILDS` | equiv: case-insensitive file system |
| `build.build` 38 (suspicious) | `ROOT / "firmware" * b.stock` | killed late (TypeError on every build); rerun below |
| `gen_fw.main` 5 (suspicious) | `argv[0].startswith(None)` | killed late (TypeError on every call with an argument); rerun below |

#### tools/ (oe.py, make.py, elf_ops.py, merge_specs.py, release_check.py and the 2.0-2.6 porters)

`source_paths` covers the tools of the 2.7 build path (`make.py`, `oe.py`, `elf_ops.py`, `merge_specs.py`, `release_check.py`). Not listed and
not mutated: `fetch.py` (downloads stock files from the maker's catalogue; network, unchanged since 2026-12-09, not in the build of an image
from its spec), `compare_dis.py` (an objdump wrapper for research), `e3_audit.py` (E-P3 research, mutated on its own in #138: 157 / 157).

Run 1 (whole set, before board/164-flash): 3568 mutants, 2751 killed, 86 survived, 731 "no tests", 0 timeouts. The 731 "no tests" were
in `port_film_xp.py`, `photo_check.py` and `epm2mod_luts.py`, whose tests skip here without the EPM2Mod data (`third_party/EPM2Mod` is
an empty submodule in this worktree) and pillow (not in the header's environment). Run 2 repeats `make.*` (after merging board/164-flash:
a pinned build skips the emulator unless `--check`) and those three files with the EPM2Mod data linked in and `--with pillow`; the other
files keep their run-1 results:

| file | mutants | killed | survived | no tests | score |
|---|---|---|---|---|---|
| oe.py | 174 | 168 | 6 | 0 | 96.6 % |
| elf_ops.py | 118 | 112 | 6 | 0 | 94.9 % |
| merge_specs.py | 378 | 363 | 15 | 0 | 96.0 % |
| release_check.py | 179 | 176 | 3 | 0 | 98.3 % |
| check_no_ibis_v.py | 161 | 159 | 2 | 0 | 98.8 % |
| no_ibis_sites.py | 77 | 77 | 0 | 0 | 100 % |
| port_ep1_film_mod.py | 283 | 278 | 5 | 0 | 98.2 % |

Survivors (run 1, files not repeated):

| mutant | change | triage |
|---|---|---|
| `oe.unpack` 16 | block length `<I` -> `<i` | equiv: block lengths are far below 2^31 |
| `oe.main` 20, 23, 24, 26, 27 | `check`: "OK" whatever the result, "FAILED" text, `sys.exit(None)` / `sys.exit(2)` on a failed round trip | test: `Cli.test_check_reports_a_failed_round_trip_and_exits_1` (exact line, exit code 1) |
| `elf_ops.sections` 13, 29, 40 | `<H` / `<I` / `<3H` -> signed | equiv: e_machine, e_shoff and the section header counts are far below the sign bit |
| `elf_ops.main` 11, 13, 21 | `indent=1` -> `None` / none / `2` of the printed JSON | equiv: print layout of a CLI for people; the ops are the same |
| `merge_specs.canon` 21, 44 | expect / new / part hex in upper case instead of lower | equiv: `canon` is only an identity key, compared with other `canon` results; any one case is as good |
| `merge_specs.canon` 42, 43 | the key `hex` of a part renamed | equiv: same reason |
| `merge_specs.span` 17 | `len(hex) // 2` -> `/ 2` for a part | test: `test_where` of a parts op (a float end cannot be formatted with `#x`) |
| `merge_specs.merge` 54 | `continue` -> `break` after a pair of changes that do not touch | test: `test_an_overlap_after_a_pair_that_does_not_touch_is_still_found` |
| `merge_specs.built_sha` 5, `release_check.check` 7, `release_check.main` 21, 35, `check_no_ibis_v.main` 7, `port_ep1_film_mod.main` 9, 14, 131 | `FIRMWARE` / `BUILDS` | equiv: case-insensitive file system |
| `merge_specs.main` 2, 3, 4, 5, 28, 30, 33, 34 | argparse description and `--take` help text | equiv: help text |
| `check_no_ibis_v.check` 76 | address `<I` -> `<i` | equiv: E-P3 addresses are below 2^31, the packed bytes are the same |
| `port_ep1_film_mod.vignette` 20, 38 | 64 gains `<64H` -> `<64h` | equiv: gains are at most 1024 |
