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

### C (sdk/tools/cmut.py)

**The tool was wrong at first.** `cmut.py` gave each mutant a quarter of the suite's cycles (`cycles // 4`). The `widgets` suite needs more than a
quarter of its 4-billion-cycle cap, so even the unchanged file hit the cap (exit 5) and every mutant of `pct.c`, `film.c`, `meter.c`, `osd.c` and `ov.c`
counted as killed: the first run reported 100 % for all five. Shown by putting the unchanged `meter.c` through the mutant path (cycles/4: exit 5,
full: 0). Fixed in 11e4869: a mutant gets the suite's full cycles, and before the run the unchanged file goes through the same path and must
survive, or `cmut.py` refuses (`test_cmut_judges_with_the_full_cycles_and_refuses_a_suite_that_kills_the_unchanged_file`). All numbers below are
from the fixed tool. (The C mutation numbers in the 2.7 issue specs are not relied on here.)

Each file ran against every simulator and host suite that compiles it (host suites first: a mutant is killed as soon as one suite fails):

| file | suites | mutants (valid) | killed | survived | score | in the 2.7 image |
|---|---|---|---|---|---|---|
| rt/rt.c | h_rt, rt | 12 | 12 | 0 | 100 % | yes |
| hook/tick.c | h_canary, tick, tick0, tickdef | 5 | 5 | 0 | 100 % | yes |
| rt/text.c | h_ov, h_batt, h_sdk0, ov, batt | 74 | 72 | 2 | 97.3 % | yes (`sdk_text` is not called by 2.7; `sdk_text_solid` by nothing) |
| rt/osd.c | h_curve, h_widgets, widgets | 266 | 242, then 249 | 24, then 17 | 91.0 % -> 93.6 % | yes |
| features/ov/ov.c | h_ov, h_batt, h_widgets, ov, batt, widgets | 319 | 304 | 15 | 95.3 % | yes |
| features/film/film.c | h_widgets, widgets | 120 | 114 | 6 | 95.0 % | yes |
| features/meter/meter.c | h_widgets, widgets | 166 | 155 | 11 | 93.4 % | yes |
| features/batt/pct.c | h_curve, h_widgets, widgets | 113 | 92 | 21 | 81.4 % | yes |
| features/canary/canary.c | h_canary, h_ov, h_sdk0, ov, sdk0 | 63 | 58 | 5 | 92.1 % | yes |
| features/batt/batt.c | h_batt, batt | 64 | 60 | 4 | 93.8 % | no: only `e-p1-v26-batt-diag` (battdiag.toml) |
| hook/lazy.c | lazy@e085 | 6 | 5 | 1 | 83.3 % | no: E-P3 only (no start-up hook) |

`text.c` first scored 36 / 74: `sdk_text_solid` had no test and no caller. It is not linked into any image (`--gc-sections`, nothing references
it), so this was untested dead code, not a firmware fault. Test added (`t_ov.c` `test_text_solid`, checks 86 / 87); then 72 / 74.

Not mutated: hand-written assembly (`hook/entry.S`, `features/batt/batt_cap.S`, `features/batt/mark.S`, `hook/none.S`): `cmut.py` mutates C
only. `mark.S` (the two stock-battery-icon hooks of overlays16) is covered by `emulator/ep1/batticon.mjs`, which fails when either hook is
reverted (#42 spec, As built). `features/demo/demo.c` is in no 2.7 image (stage 0 / sdk0 only) and was not repeated.

Survivors and triage (all equivalent after the new tests; none is a firmware fault):

| file:line | change | triage |
|---|---|---|
| text.c 16 | `col < 5` -> `<= 5` / `< 6` | equiv: `0x10 >> 5 == 0`, the sixth column never has a dot |
| osd.c 24 (x4) | header bytes of our '%' glyph: height 12 -> 13 or +256 rows, byte 3 = 1 changed | equiv: the boxes that draw it are 12 rows; its ink already spans columns 0-9, so a longer scan cannot widen it; byte 3 is only checked for the camera's glyphs |
| osd.c 30 (x5) | initial values of `runs[]` | equiv: every field is written before it is read |
| osd.c 46 | `c <= 0x20` -> `<` | equiv: the space's table entry is the blank glyph, refused by the next test |
| osd.c 67 | `l = 255` -> 254 / 256 | equiv: no column reaches 254 (cells are at most 20 wide); with no ink, `lo > hi` either way |
| osd.c 67 | `r = 0` -> 1 | test: `test_ink` "LO" (a glyph whose ink is column 0 only) |
| osd.c 73 | `nib >> 2 & 1` -> `>> 3` / `& 2` (outline not ink) | test: `test_ink` "OJ", "O" (a glyph whose outermost ink is outline, as the camera's are) |
| osd.c 75, 76 | `<` / `>` -> `<=` / `>=` in the extent update | equiv: equal values give the same extent |
| osd.c 99 | `s->left < s->w - col` -> `<=` | equiv: equal values give the same run length |
| osd.c 118 | `w > OSD_ROW` -> `>=` | equiv: w = 192 is set to 192 |
| osd.c 124, 125 | width or height of a missing glyph 0 -> 1 | equiv: the other one stays 0, so `glyph_row` is never entered (h 0) or reads nothing (w 0) |
| osd.c 134 | `lo > hi` -> `>=` | test: `test_ink` "J" (one-column glyph, its column must be the box's first) |
| osd.c 135 | `lo = hi = 0` deleted | test: `test_ink` "EO" (a glyph without ink) |
| osd.c 135 | `lo = hi = 1` | equiv: a glyph without ink draws nothing wherever it starts, and the pen ends where it was |
| ov.c 28, 29 | range `[36 ... 37]` -> `38`, `[77 ... 81]` -> `82` | equiv: the next designator writes rows 38 and 82 again (the later one wins) |
| ov.c 43 | `span[0]` -> `span[1]` in `sizeof` | equiv: all four sets have the same size |
| ov.c 61 (x3) | `pal_fixed[8 - PAL_FIRST][3]` dimensions | equiv: a larger array; the loop and the designated initialisers are unchanged |
| ov.c 147, 151 (x4) | outline loops start at 1 / end one early | equiv: only in builds without OV_WIDGETS (probe outlines); each corner pixel is drawn by both loops |
| ov.c 177, 255 | `ov_refresh(.., 1)` -> 2 | equiv: `all` is only tested for truth |
| ov.c 212, 255 | `ov_refresh(0, ..)` / `: 0` -> 1 | equiv: 1 is OV_PEAK, no widget bit: the same resets |
| ov.c 212 | `ov_refresh(0, 0)` -> `(0, 1)` | equiv: with no widget wanted every branch resets, `all` is not read |
| film.c 12, 13, 68 | array sizes +1 | equiv: never indexed past the old size |
| film.c 19 | `half()`: `<< 8` -> `<< 9` | equiv: the high byte is 0 for a length and for ASCII; any other character is >= 256 either way and shows '?' |
| film.c 45 | `n > FILM_MAX` -> `>=` | equiv: n = FILM_MAX is set to FILM_MAX |
| film.c 47 | `i < n` -> `<=` | equiv: the extra character lands on `out[n]`, which the terminator overwrites; `out` has FILM_MAX + 1 bytes |
| meter.c 15, 56 | `ref` reset to 1 instead of 0 | equiv: the next sample takes max(ref - ref/32, raw, METER_FLOOR) = the same |
| meter.c 16, 59 | `shown` "unset" 0xFF -> 0xFE | equiv: the level is at most METER_BAR (96), never either |
| meter.c 20, 46, 48 | `>` / `<` -> `>=` / `<=` | equiv: equal values give the same result |
| meter.c 67 | `pass++` -> `pass--` | equiv: every second pass either way (bit 0 alternates) |
| meter.c 95 | caption clear one column wider | equiv: that column is the bar's first, written right after |
| meter.c 101 | `b < METER_BAR + 2` -> `<=` / `+ 3` | equiv: the rect is 124 = 26 + 96 + 2 wide, so b never reaches 98 |
| pct.c 15, 16, 18, 19 | initial values of the capture cells, `last[]`, `seq` | equiv: `last[]` is filled before the median reads it; an initial `seq` of 1 only consumes the image's 0xFFFF "no reading", which `take` refuses |
| pct.c 23, 25 | `>=` / `<=` at BATT_FULL / BATT_LOW | equiv: the line gives 100 % / 1 % there too |
| pct.c 32, 38, 53, 55 | strict / non-strict comparisons | equiv: equal values give the same result |
| pct.c 48 | `got < 3` -> `<=` / `< 4` | equiv: only `got == 1` and `got == 2` are tested; 3 and 4 both take the median |
| pct.c 69 | `||` -> `&&` in the battery class test | equiv on the E-P1 (and E-P2): BATT_CLASS_A = BATT_CLASS_B = 512. **Not on the E-P3** (0x200 / 0x400): its port needs a widgets case with the second class |
| pct.c 85, 92 | `s[5]` -> 6; terminator `s[4] = 1` | equiv: with BATT_ADV 8 the fifth cell starts at x + 32 (character 1: no glyph, draws nothing) and any later one at x + 40, outside the 36-wide rect |
| canary.c 9 (x2) | `weights[4]` size, the unused fourth weight | equiv: the loop reads three |
| canary.c 14, 19 | `init_ran` / `tick_ran` = 2 | equiv: truth values |
| canary.c 64 | `sum % 10` -> `% 11` | equiv: sum is 6 |
| batt.c 12 | `drawn` = 0xFFFFFFFE, or 0 (0x100000000 truncated) | equiv on the camera: key() = 0 needs class 0, but BATT_CLASS is always 256 or 512; 0xFFFFFFFE needs class 0xFFFF |
| batt.c 13 | `line[19]` | equiv: larger buffer |
| batt.c 56 | class "other" 10 -> 11 | equiv: both show '-' in the one-character field |
| lazy.c 12 | `ran = 2` | equiv: truth value |

osd.c after the new test (`t_widgets.c` `test_ink`, checks 160-165: hand-made glyphs with outline edges, one column of ink, no ink), each survivor
run again through cmut's mutant path against h_widgets: the 7 marked "test" are killed, the 17 equivalents survive (249 / 266).

### Python, research_notes (mutmut 3.10)

`source_paths` checked against the 2.7 code: the overlay toggles project lists `build_rows.py` (the 2.7 build line); the menu contract lists
`menu.py` and `build_menu.py`; the cfg store lists `cfg_model.py` (the cfg store, #92, has no op in overlays16: its model is mutated because the
project is configured, its builder `build_cfg.py` is checked by hand mutants as its README says). Nothing of 2.7 was missing from these lists;
`artvig.py` had no project and got one (above). The overlay toggles project had no memory-cap `conftest.py`: added (d41aabb).

**mutmut and cached fixtures.** mutmut 3.10 runs the tests in workers forked from one process that has already imported the tests. A test that
reads a module-level `lru_cache` filled before the fork (art vignette `made()`, overlay toggles `base()` / `linked()`) sees the unmutated
result, so mutants on that path survive although the test would catch them in a normal run. The new tests call the function afresh.

#### cfg store (cfg_model.py)

| run | mutants | killed | survived | score |
|---|---|---|---|---|
| 1 | 339 | 232 | 107 | 68.4 % |
| after the new tests (b762914) | 339 | 335 | 4 | 98.8 % |

Run 1's survivors were real gaps: `get` was only ever asked for field values that happened to be equal in both slots, `set_` was never checked to
keep the other fields of the active slot, a short field list's padding was not checked, and nothing pinned the generator of the simulator's
vectors (`vectors()` 84 survivors: the C test reads whatever it makes). New tests: `test_get_reads_the_field_of_the_active_slot`,
`test_set_keeps_the_other_fields_of_the_active_slot`, `test_a_short_field_list_is_filled_with_zeros`, `test_the_default_vectors_are_the_pinned_ones`
(sha256 of the packed default vectors). The 4 left are equivalent: `r.random() < .5 / .4 / .4 / .15` -> `<=`, which no draw of the pinned seed
hits (the vectors' sha256 is unchanged).

#### menu contract (menu.py, build_menu.py)

| run | file | mutants | killed | survived | timeouts | no tests | score of the tested |
|---|---|---|---|---|---|---|---|
| 1 | menu.py | 1260 | 1207 | 52 | 1 | 0 | 95.9 % |
| 1 | build_menu.py | 322 | 142 | 5 | 0 | 175 | 96.6 % |
| 2 (b762914) | menu.py | 1260 | 1213 | 46 | 1 | 0 | 96.3 % |
| 2 (b762914) | build_menu.py | 322 | 205 | 5 | 0 | 112 | 97.6 % |

The 112 "no tests" are `build_menu.main`: it builds three full images and is tested by `test/test_menu_build.py` (34 tests, 86 s), which the
project's `pytest_add_cli_args_test_selection` leaves out of the mutation run on purpose; it passed (2026-12-24). Tests added after run 1:
`build_one` per stage (feature order, the stage 1 tables), `image` (blocks 0 and 1 of patched and stock), the stock source of the table copies,
the order of notes of writes at one address, the note of an element without one, the message of an unallocated id; after run 2:
`test_rename_text_reads_the_first_1500_entries_only` (3ed50f6), checked by hand to kill `rename_text` 25.

Survivors of run 2, all equivalent:

| mutant | change | why equivalent |
|---|---|---|
| 31 note / message texts (`relocate_elements` 22, 23, 34, 35, 47, 48; `raise_seg_a_end` 3-5, 15-17; `put_element` 8, 9, 19-21; `relocate_tables` 15, 34, 35, 46, 47, 69, 95, 96, 107, 108; `set_group` 28, 29, 43, 44) | case or `XX` | journal notes and refusal texts: no byte of an image depends on them, the tests match their meaning |
| `check_id` 7 | `ALLOC[0][0]` -> `[0][1]` in the message | both are 4708 (the first range is one id) |
| `text_record` 10, 14 | `<2h`; codec name case | lengths < 2^15; codec names ignore case |
| `pairs` 3, `relocate_tables` 73, `set_pair` 3 | `ITEMS_REFS[0]` -> `[1]` | both references hold the same table (written together, checked by `test_op52_and_item_copies_decode_to_the_old_tables`) |
| `relocate_tables` 7 | count read as 2 bytes, first used | the first byte is the same |
| `set_group` 73 | `pf < CLAIM[0]` -> `<=` | only adds a site name; the arena starts above `CLAIM[0]`, so `pf == CLAIM[0]` never happens |
| `Screen.move` 64 | renumber rows `> idx` -> `>= idx` | the only states at row `idx` are the moved row and its list state, both written again at the end of `move` |
| `rename_text` 26, 27, 47 | record start bounds `0 <` -> `1 <` / `0 <=`; `< size` -> `<=` | no text record starts at block-1 offset 0 or 1, or at the end of the block |
| `merge_ops` 95, 96 | cut points `s < x` -> `<=`, `x < e` -> `<=` | `s` and `e` are already in the set |
| `build_menu.features` 9, `readme_rows` 6, 7 | path names in upper case | case-insensitive file system |
| `readme_rows` 11 | `index` -> `rindex` of the heading | the heading is in the README once |
| `check_claims` 14 | message slice 100 -> 101 | message text |

The timeout (`_repiece` 54, `j += 1` -> `j = 1`: an endless loop) counts as killed.

#### art vignette (artvig.py, make_looks.py)

| run | file | mutants | killed | survived | score |
|---|---|---|---|---|---|
| 1 | artvig.py | 328 | 273 | 55 | 83.2 % |
| 1 | make_looks.py | 94 | 79 | 15 | 84.0 % |
| 2 (a1d25ff) | artvig.py | 328 | 295 | 33 | 89.9 % |
| 2 (a1d25ff) | make_looks.py | 94 | 89 | 5 | 94.7 % |

Tests added after run 1: `ops` called afresh against overlays15's three ops with their notes and into a missing folder; ART 5's two codes need one
record and not zero; the 62-byte pocket limit (62 accepted, 63 refused); the look header word, a look without a name, names of 1 and 15
characters, `main` into a missing folder and over its own files. The 38 left are equivalent:

| mutant | why equivalent |
|---|---|
| `u32` 8, `rel` 13 (signed / unsigned) | addresses are below 2^31; the rel32 targets TS / TG go back to lie ahead of them (positive displacement), and any other target is refused either way |
| `records` 23, 24, 41, 42, 71, 72, 97, 98, 119, 121, `ops` 37 | refusal texts |
| `records` 48, 56, 61, 69 (`width` None / 5) | any width but 2 selects the 32-bit form |
| `records` 96, 108, 118 | `bytes.fromhex` ignores case |
| `records` 149, 151, 155, 156 (`rec[0]` for `rec[1]`, `rec[2]` for `rec[3]`) | the same assert demands that the two are equal |
| `assemble` 4, 14, 15, 20, 30, 35, 38, 42 | path names in another case: case-insensitive file system |
| `ops` 78 | `// 2` -> `/ 2` of an even hex length |
| `make_looks.look` 24, 32, 47 | signed 16-bit packing of values <= 1024 |
| `make_looks.look` 59 | codec name case |
| `make_looks.look` 62 (`0 < len(n)` -> `<=`) | an empty `n` means no name, which the `or not name` accepts anyway |

#### overlay toggles (build_rows.py, the 2.7 build line)

820 mutants: 629 killed, 39 survived, 152 "no tests". The 152 are `build_rows.main`: its test `test_a_rebuild_gives_the_pinned_file` makes two full
builds and is skipped inside mutmut's copy on purpose; it compares the whole spec, op notes included, with the pinned overlays16. Score of the
tested code 94.2 % (629 / 668); after the tests of 2ed45f7 94.6 % (632 / 668).

| mutant | change | triage |
|---|---|---|
| `key_function` 23 | takes the first op-52 entry that is **not** the model's | test: `test_the_key_function_is_read_from_the_models_own_entry`. In the stock table entry 0 has the same key function, so the 2.7 bytes are right |
| `op52_entry` 5, `move_table` 5 | `alloc` with the default alignment 2 instead of 4 | test: `test_new_tables_are_word_aligned_wherever_the_arena_stands` |
| 20 notes -> `None` or changed (`add_elements` 40, 45; `op52_entry` 10; `move_table` 9, 15, 16, 19; `grow_screen` 58, 142, 150; `link_row` 27, 35, 44, 53, 62, 71, 79, 92; `set_label` 9, 17) | journal notes | no byte of the image; the notes in the spec are pinned by the rebuild test |
| `grow_screen` 54, 64, 65, 87, 88, `marks_body` 40 | refusal texts and names of write sites | equiv: a site only has to be named |
| `grow_screen` 85 | new state-map words 1 instead of 0 | equiv: `link_row` writes both words of every new row |
| `swap` 13, `op52_entry` 29 | signed struct formats | equiv: ids and values are below 2^15 |
| `key_function` 7 | count read as 2 bytes, first used | equiv |
| `assemble` 4, `stubs` 14, 16, `marks_body` 18, 19, 21 | path names in another case | equiv: case-insensitive file system |

### CRAP (comp² × (1 − cov)³ + comp, threshold 30), 2026-12-25

No function is over 30. C from gcov over all host suites (`sdk/tools/crap.py`), Python from coverage.py line + branch data
(`research_notes/E-P1 2.7 mutation/pycrap.py`), after the new tests:

| code | highest | next | tests |
|---|---|---|---|
| SDK C (all of rt, hook, features) | `osd_text` 14.0 | `ov_refresh`, `meter_corners`, `sdk_text`, `s0_tick` 10.0 | 35 / 35 simulator and host suites |
| sdk Python | `gen_ld.validate` 15.0 | `gen_fw.check_func` 12.0 | 204 passed; the other SDK tests 33 passed |
| tools | `merge_specs.merge` 29.0 | `make.verify` 20.0 | 189 passed |
| overlay toggles | `grow_screen` 9.0 | `add_rows` 7.0 | 31 passed, the rebuild included |
| menu contract | `menu.merge_ops` 27.0 | `menu._repiece` 17.0 | 132 passed |
| cfg store | `vectors` 14.0 | `vectors.spoil` 7.0 | 18 passed (test_cfg_model.py) |
| art vignette | `records` 8.0 | `ops` 7.0 | 33 passed |

C functions are at 100 % line and branch coverage except `lazy.c:lazy` (6.0; E-P3 only, run by the simulator suite, no host suite).
`merge_specs.merge` (complexity 29) and `menu.merge_ops` (27) pass only because they are fully covered: two more branches push `merge` over the
line at any coverage. Split them the next time either is changed.

### Firmware bytes and closing checks, 2026-12-25

* `python3 -I tools/make.py --check builds/e-p1-v27-overlays16.json`: every emulator check passed, image and card file sha256
  `077f4fb76c294f6d5c7253949c814b5660d8842c16b425cb24a26d150c5da157` = pinned. `builds/e-p1-v27-beta1.json` has the same ops and sha256.
  The check needs the built `e-p1-v26`, `e-p1-v27-crop` and `e-p1-v27-fnar` in `build/`; without `build/e-p1-v26` it stops with ENOENT.
* `emulator/check_e068.mjs` picks its 2.7 checks by build name (`e-p1-v27-overlaysN`). `e-p1-v27-beta1` matches none of the patterns (tag
  `e-p1-v2.7-beta1` and board/49), so `make.py --check builds/e-p1-v27-beta1.json` would leave out the Fn aspect, widgets, rows, battery icon,
  vignette and crop checks (read from the code, not run). Use the overlays16 spec for `--check` until the release names are added.
* `sdk/test/test_repro.py`: 14 / 14 (`e-p1-v26-ov`, `e-p1-v26-batt-diag` and the others byte for byte).
* No firmware source changed on this branch: only tests, `sdk/tools/cmut.py`, mutmut configuration, `pycrap.py` and documents, plus `tools/make.py`
  through the merge of board/164-flash.
* **Hand mutants and stale bytecode.** A mutant of the same length, restored within the same second, leaves a `.pyc` that Python still takes as
  current. That happened here with `make.py` (`+ 65`) and `menu.py` (`1501`): two of the new tests failed on correct sources until the caches were
  removed. Set `PYTHONDONTWRITEBYTECODE=1` for hand mutants. Both files and `test_repro` were run again on clean caches.

### Not mutated

* Assembly: `cmut.py` mutates C only (see the C section).
* JavaScript emulator checks (`emulator/*.mjs`, `emulator/ep1/*.mjs`): no StrykerJS in this repository. Not set up; offered to the owner.
* `build_menu.main` and `build_rows.main`: "no tests" inside mutmut by design, covered by the full-build tests.
* Lens ring: 2.8.

**Result: no survivor points to a fault in the 2.7 firmware.**
