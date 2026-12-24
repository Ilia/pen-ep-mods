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
| after the new tests | 2738 | 2718 | 20 | 0 | 0 | 0 | 99.3 %; the 20 left are equivalent or layout-bound (below), so every non-equivalent mutant is killed |

Recheck (2026-12-24 evening, mutmut run of the ten named mutants with the new tests): `body.load` 18, `gen_fw.body_arg` 13 and 17, `gen_fw.main` 5,
`build.body_ops` 10 and 12, `build.check_needs` 37, `build.build` 16, 18 and 38: all 10 killed.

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
| `build.build` 38 (suspicious) | `ROOT / "firmware" * b.stock` | killed in the recheck |
| `gen_fw.main` 5 (suspicious) | `argv[0].startswith(None)` | killed in the recheck |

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

Files repeated in run 2 / 3 (make.py after the merge, and the three whose tests now run):

| file | mutants | killed | survived | timeouts | score | after the new tests |
|---|---|---|---|---|---|---|
| make.py | 475 | 472 | 3 | 0 | 99.4 % | 473 killed (`verify` 79 killed in the recheck); 2 equivalent left |
| port_film_xp.py | 878 | 852 | 26 | 0 | 97.0 % | all 26 equivalent |
| photo_check.py | 572 | 564 | 6 | 2 | 98.6 % (timeouts counted as killed) | 565 killed (`check_jpg_file` 10); 5 equivalent left |
| epm2mod_luts.py | 302 | 291 | 11 | 0 | 96.4 % | all 11 equivalent |

(`make.apply` / `make.part`, unchanged by the merge, were run again in run 4: 106 / 106 killed. The recheck of the tested mutants of run 1,
`oe.main` 20-27 and `merge_specs` span 17 / merge 54, killed all of them.)

tools/ total after the new tests: 3597 mutants, 3521 killed, 2 timeouts, 74 survivors, all equivalent: **97.9 % (timeouts counted as killed), every non-equivalent killed**.

Survivors of the repeated files:

| mutant | change | triage |
|---|---|---|
| `make.verify` 79 | the allowed checksum range one byte longer (`+ 65`) | test: `Make.test_only_the_four_checksum_bytes_after_an_edited_block_may_change` (the tail's first byte after the last block) |
| `make.check_pen` 31, 33 | body-check table `.get(code, [])` -> `None` / no default | equiv: the result is only tested for truth (`if body:`), `None` and `[]` are both false |
| `port_film_xp.ops` 19, 84, 100, `slot_ops` 46, 71, 107 | `<256H` / `<2H` -> signed | equiv: tone values <= 1023, gains small and positive |
| `port_film_xp.slot_ops` 14, 25, 127, 153 | `<8I` / `<II` / `<I` -> signed | equiv: E-P3 addresses and the six-axis values are below 2^31 |
| `port_film_xp.ops` 30, 39 | 9 default columns read instead of 8 | equiv: `zip` with the 8 film columns, and only `dB[0..7]` are used |
| `port_film_xp.names` 5, 8, 17 | codec name `UTF-16-LE` | equiv: Python codec names ignore case |
| `port_film_xp.fit` 21, 25 | `.npy` header searched from byte 11 | equiv: byte 10 is the header's `{`, the searched text starts later |
| `port_film_xp.fit` 65 | gain `<q` -> `<Q` | equiv: the gain is positive |
| `port_film_xp.main` 7, 8, 15, 16 | stock file names in another case | equiv: case-insensitive file system |
| `epm2mod_luts.npy` 11, 15 | header length `<h`; header from byte 11 | equiv: length < 2^15; `{` at byte 10 |
| `epm2mod_luts.look` 7, 38, 42, 49 | `ASCII`; `<hh`; flags `1 | 33`; `<256h` | equiv: codec name case; small values; `1 | 33 == 1 | 32 == 33`; tones <= 1023 |
| `epm2mod_luts.film_look` 5, 6, `main` 29 | path names in another case | equiv: case-insensitive file system |
| `epm2mod_luts.main` 51, 53 | printed name slice to 723; `rstrip(bytes(2))` | equiv: the file is 722 bytes; `rstrip` takes a set of bytes, both are {0} |
| `photo_check.tiff_tags` 133 | codec `ASCII` | equiv: codec name case |
| `photo_check.jpeg_structure` 76 | SOF range end 0xCF -> 0xD0 | equiv: 0xD0-0xD7 are handled (skipped) before this test |
| `photo_check.check_make_model` 10, 22 | default of a missing tag `""` -> `"XXXX"` | equiv: neither contains `OLYMPUS` / `E-P1`, the verdict is the same |
| `photo_check.check_jpg_file` 10 | `w and h` -> `w or h` | test: `test_a_frame_with_a_zero_dimension_is_not_judged_by_aspect` |
| `photo_check.check_dir` 23 | `res += ...` -> `res = ...` for the ORF | equiv: `res` is still empty there (the no-ORF branch is the other arm) |

#### research_notes builders not in a mutmut project

`artvig.py` / `make_looks.py` got a project for this run (below). Three more builders wrote ops of the 2.7 image and have no mutmut project; each
was mutated when it was written and is unchanged since (`git log`), so those results stand and were not repeated: `E-P1 aspect ratios/build_ar7.py`
(2:1; 508 mutants, 504 killed, 1 gap fixed, 3 equivalent), `E-P1 Fn aspect/build_fnar.py` (78 / 78, builder and assembly), `E-P1 screen aids/build_crop.py`
(issue #163: 20 / 20 assembled variants plus the builder's checks). `E-P1 aspect ratios/icons.py` never had a finished run (85 of 328 mutants, 2026-12-10; the
owner ruled then that one-off data builders are not mutated); its output is pinned by the image sha256.
Lens ring (`research_notes/E-P1 lens ring/`) is 2.8: skipped.
