# Spec: issue #96 (PL-14) firmware build configurator, `tools/configure.py`, sample build `e-p1-v26-kit`

Issue: https://github.com/Ilia/pen-ep-mods/issues/96 (PL-14 "Firmware build configurator", P2, owner 2026-12-07: "features are built into the firmware, not loaded as plugins; kept for later"). Date 2026-12-08. Static research plus host-only runs of the existing tools in a scratch dir; nothing built in the repo, flashed or committed.
Labels: **V** read from bytes, code or a run (address, file or command given), **I** inferred, **U** needs a camera measurement or an owner decision.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Stock = `firmware/OLY_E_068_1402_0000_0000.BIN`.

## 0. Verdict

**Feasible now, effort M, host only. No firmware byte of its own.** The hard part (a three-way merge of build specs) already exists: `tools/merge_specs.py`. #96 adds the layer on top of it that the issue asks for: a catalogue of features with variants, a dependency and conflict graph, a default that keeps the stabiliser working, and a manifest with hashes.
V (run 2026-12-08, host): `merge_specs.merge` over `e-p1-v25` of `e-p1-v26-fl08` + `e-p1-v26-sa-both2` + `e-p1-v26-ar6bx` gives 394 ops, 0 conflicts, and `make.apply` + `make.verify` give sha256 `e2d7711c09ae9711d19595a3f17432345a27c85670f3cf7478ef02ae461ca84f`, which is the sha recorded for `e-p1-v26-rc2` (`docs/releases/e-p1-v2.6-rc2-camera-test.md`). So a configurator can reproduce a known release candidate byte for byte (about 20 s for merge, apply and verify).

What the byte merge cannot do, and the catalogue must: (a) say which parts exclude each other for reasons that are not bytes, (b) rank "tested" from pins, (c) own the defaults, (d) subtract a base op (IBIS off), (e) write the manifest. Section 3.

Under the owner's rule, features that need C go through #84's shared link (one `.text` op at 0x6F334200). The configurator therefore has two part kinds: `spec` (a finished build spec, merged) and `sdk` (a feature name handed to #84's `sdk/build.py` once for all selected C features). Only `spec` is needed for S1; `sdk` waits for #84 S1 (`sdk/` does not exist in this checkout, V: `ls`).

## 1. Goal and acceptance

| ID | Issue wording | Pass if (this spec) |
|---|---|---|
| FR1 | select exact target, verified feature variants and compatible dependencies; default working IBIS; reject conflicts; emit manifest/hash | `configure.py --body e-p1 [--set slot=variant]...` resolves, merges, builds in memory, verifies, then writes spec + BIN + manifest. Default (no `--set`) = `e-p1-v25`: output sha `840790c416a77de986c06245274c78ac931b5ea788b163f30a4687fc28951b0a` (V, pinned). Wrong body, unknown slot or variant, a missing `requires`, a declared or byte conflict: exit 1, nothing written |
| FR2 | keep native behaviour and stored settings when not selected; no new persistent setting | The tool changes no firmware bytes itself. A part not selected contributes no op. No setting, element, text or Fn value is added by #96 |
| FR3 | validate inputs and state before changing anything; never partial mutation | Everything is computed in memory; files are written only after `make.verify` returns no failure, to a temp name then renamed, and only to new names (an existing `builds/*.json` is never replaced; a pinned one never) |
| AT1 | repeatable build; incompatible overlap, missing prerequisite, wrong target rejected; manifest lists IDs, source hash, variants, patch ranges, output hash | Same selection in any argument order gives the same spec bytes, manifest bytes and output sha (test). The rejects above are tests. Manifest fields in 3.5 |
| AT2 | invalid inputs: no partial state, baseline available when disabled | Tests T5-T9; default = base = pinned v25 |
| AT3 | regression | Host-only: deterministic fixtures (T1-T14) plus two reproduction gates (default = v25 sha, three parts = rc2 sha). Any configured build that is not byte-equal to a pinned build is **untested** and says so (3.6) |
| AT4 | evidence | Manifest records stock sha, base sha, each part's file sha and build sha, output sha, ranges; camera status is `false` unless the output sha equals a pinned spec's |

Non-goals: new firmware features; a GUI; E-P2/E-P3 catalogues (#85 adds them later; this tool takes `--body`); editing any existing spec; pinning (stays a manual step after a camera test, as today); external LUT management (issue non-goal).

## 2. Facts

### 2.1 What exists (V)

| Fact | Where |
|---|---|
| `merge(base_ops, {name: ops}, take)` three-way merge: an op verbatim in the base is unchanged, every other op is the spec's change; refuses overlapping different changes unless `take` names a spec whose op covers the other; refuses a spec that leaves out a base op without a change touching those bytes ("drops base op ... without replacing it"). Returns `(ops, report{dups, superseded, dropped, conflicts})` | `tools/merge_specs.py` line 58; helpers `canon`, `span`, `touch`, `covers` |
| `merge_specs.main` also refuses specs over a different stock file or sha, and writes an **unpinned** spec (no `sha256`) whose description lists each part's own build sha | `tools/merge_specs.py` main |
| `make.apply(stock, ops)` (checks every `expect`, refuses two ops on one byte), `make.verify` (block headers/trailers, only edited bytes and checksums change, model bytes), `make.build(spec_path)` (writes `build/<name>/` and `card/DCOLYMP/E0689999.BIN`, refuses a pinned spec whose result differs) | `tools/make.py` |
| `release_check.runs(offsets)`, `report(spec, blocks)` (changed ranges per block, runtime address for block 0), `BASE["068"] = 0x6F191420` | `tools/release_check.py` |
| `tools/pyproject.toml` lists the mutmut sources and test files; `test_merge_specs.py` builds fake OE images with `test_tools.image` | `tools/` |
| Pinned parts over `e-p1-v25` (193 ops, `840790c4...`): `e-p1-v26-fl08` (195 ops, `c8049bdc...`), `e-p1-v26-ar6bx` (352 ops, `a7aee05d...`), `e-p1-v26-s0` (195, `ed100c41...`), `e-p1-v26-sa-sens2` (216, `a4f8ebd9...`), `e-p1-v26-sa-zebra` (215, `1248d60b...`). Unpinned: `e-p1-v26-sa-both2` (233, `37d75adc...` own build), rc1 (396), rc2 (394) | `builds/*.json` (counted today) |
| Every one of those parts carries the whole v25 op list except the ops it replaces (fl08 omits 1, ar6bx 1, s0 2, sa-* 11-12); so each is a full op list over the v25 base, which is what `merge` expects | counted today |
| Python: `merge_specs.py` line 58 uses `str \| None` (3.10+); README says "Python 3.9+" | file, README |
| `bodies/e-p1/` holds only `NOTES.md`; no ROADMAP.md or specs folder in this checkout | `ls` |

### 2.2 What the byte merge does and does not catch (V runs, 2026-12-08)

| Combination over v25 | Merge result | Meaning |
|---|---|---|
| fl08 + sa-both2 + ar6bx | 394 ops, 0 conflicts, sha = rc2's `e2d7711c...` | clean, reproduces rc2 |
| sa-sens2 + sa-zebra | 8 conflicts (the shared live-view body 0x1AA5F4-0x1AA813 and more) | they exclude each other; `sa-both2` is the one part that provides both. Catalogue: one slot `screen-aids` with variants none / sens2 / zebra / both2 |
| fl08 + s0 | conflict at block 0 0x205E0 (fl08 18 B vs s0 23 B start-up stub); with `take = s0`: 197 ops, 1 dropped, 0 conflicts | the start-up stub (0x6F1B1A00) is written by every part; the digit op is identical in fl08, sa-*, ar6bx, and s0 replaces it with a longer stub. One part may be `take` |
| fl08 + sa-both2 + ar6bx + s0, `take = s0` | 396 ops, 0 conflicts (this is rc1) | **bytes are clean, behaviour is not**: rc1 on the camera made ZEBRA run only in MF with PEAKING on, because s0's overlay owns the plane (`docs/releases/e-p1-v2.6-rc2-camera-test.md`). No byte check sees this: it must be a declared conflict (`overlay=s0` conflicts `screen-aids=zebra|both2`) until #49's compositor replaces s0 |

Also V: `sa-both2` is not a byte sum of sens2 + zebra (156 bytes differ from both, 391 are in neither; rc2 doc), so "tested alone" does not carry to a bundle. The catalogue must keep a bundle's own status.

### 2.3 Where the parts write (V, delta against v25, block 0 runtime addresses)

| Part | Ranges outside v25's own (merged, 64-byte gaps) |
|---|---|
| fl08 | 0x6F1B1A00 (18 B), 0x6F33A000 (152 B stub), 0x6F567151 (5 B hook) |
| sa-both2 | 0x6F1B1A00, 0x6F1B1F20-0x6F1B20B0, 0x6F1B5F00-0x6F1B6131, 0x6F32E400-0x6F32FF6C, 0x6F33B800-0x6F33BF8C, element and text data at 0x6F401854-0x6F4020C6, 0x6F45B4B4, 0x6F4614C4-0x6F4614FC, 0x6F46E89C, 0x6F46EA34, 0x6F477924, 0x6F49E9E4, 0x6F4A5084-0x6F4A50A6; block 1 0x21E61C-0x21E662, 0x221354, 0x221364 |
| ar6bx | 0x6F1B1A00, 0x6F1B4B00-0x6F1B4B52, 0x6F33A100-0x6F33A28A, 0x6F344950-0x6F344AC4, about 50 small data and code patches 0x6F3E5804-0x6F5AE170; block 1 0x21EFE6, 0x21F026 |
| s0 | 0x6F1B1A00 (23 B), 0x6F334200 (843 B), 0x6F339E00 (2 B), 0x6F52FB4E (9 B) |

I (manual comparison with the README "Claimed free space" table): no overlap with any claimed row. But none of these shipped parts has a row in that table (fl08, sa-both2, ar6bx), so the table is incomplete as a lint source. #96 derives the ranges from the ops instead (3.4).

### 2.4 IBIS in the base (V)

v25 (`e-p1-v25`, #3 ST-02) holds the "stabiliser follows IS" ops: block-0 0x29AE4 (4 B, rel32 of the bc_init call at 0x6F1BAF03 to stub 0x6F1B4800), 0x233E0 (29 B stub at 0x6F1B4800), 0x1BF814 (5 B hook in status wrapper 0x6F350C34 to 0x6F1B4840), 0x23420 (60 B blink-mask stub at 0x6F1B4840). The no-IBIS variant (v15 / v24) is one byte: block-0 0x2B8FE (imm of the mov at 0x6F1BCD1D) `01` -> `00`, stabiliser type 0 always; pinned in `builds/e-p1-no-ibis-v15.json`. The two are exclusive: v24 holds 0x2B8FE and none of the four; v25 holds the four and not 0x2B8FE.
"Default working IBIS" = the default configuration is the base as it is (follows IS: IS 1/2/3 stock, OFF = not started). The no-IBIS variant is for bodies with a broken stabiliser only, and must be asked for.

## 3. Design

### 3.1 Files

| File | New / changed | What |
|---|---|---|
| `bodies/e-p1/features.json` | new | the catalogue (3.2). JSON, not TOML: README promises Python 3.9+ and `tomllib` is 3.11+ |
| `tools/configure.py` | new | about 300 lines: load, validate, resolve, merge (imports `merge_specs.merge`), apply and verify (`make`), derive ranges (`release_check.runs`), write |
| `tools/test_configure.py` | new | T1-T14 below |
| `tools/pyproject.toml` | changed | add `configure.py` to mutmut `source_paths` and `test_configure.py` to the test selection |
| `README.md`, `bodies/e-p1/NOTES.md`, `TODO.md` | changed (implementer) | one Layout row, one quick-start line, the catalogue and how to add a part; roadmap status update (U: ROADMAP.md is not in this checkout) |

No existing spec, `make.py`, `merge_specs.py` or `release_check.py` is edited. If an import needs a small public function (for example `merge_specs.built_sha`), call it as is: it exists.

### 3.2 Catalogue (`bodies/e-p1/features.json`)

```
{ "body": "e-p1", "model": "0680", "stock": "OLY_E_068_1402_0000_0000.BIN", "stock_sha256": "5d132d84...",
  "base": "e-p1-v25",
  "slots": {
    "ibis":        {"default": "follows-is", "variants": {
        "follows-is": {"issue": 3, "base": true},
        "off":        {"issue": 3, "removes": ["0x29AE4","0x233E0","0x1BF814","0x23420"],
                       "ops": [{"block":0,"offset":"0x2B8FE","expect":"01","new":"00","note":"..."}],
                       "needs_flag": "--accept-no-stabiliser"}}},
    "film-name":   {"default": "none", "variants": {"none": {}, "fl08": {"issue": 16, "spec": "e-p1-v26-fl08"}}},
    "screen-aids": {"default": "none", "variants": {"none": {}, "sens2": {"issue": 40, "spec": "e-p1-v26-sa-sens2"},
                    "zebra": {"spec": "e-p1-v26-sa-zebra"}, "both2": {"spec": "e-p1-v26-sa-both2"}}},
    "aspect":      {"default": "none", "variants": {"none": {}, "ar6bx": {"issue": "54-63", "spec": "e-p1-v26-ar6bx"}}},
    "overlay":     {"default": "none", "variants": {"none": {}, "s0": {"spec": "e-p1-v26-s0", "take": true, "diagnostic": true,
                    "conflicts": ["screen-aids=zebra", "screen-aids=both2"]}}}
  } }
```
Part fields: `spec` (a file `builds/<name>.json` over the base) or `ops` + `removes` (inline, for a variant that subtracts); `requires` (list of `slot=variant`), `conflicts` (list), `take` (at most one selected part), `needs_flag`, `issue`, `diagnostic`, `kind` (`spec` default or `sdk`, 3.7). No hashes are stored: a part's pin and build sha are read from its spec file when the tool runs (a stored copy goes stale). The catalogue's own sha256 goes in the manifest.
Each slot holds one variant. A "bundle" (sa-both2) is its own variant: that is how the sens2/zebra exclusion is expressed without a rule.

### 3.3 Resolve and merge (in this order; the first failure stops with exit 1 and a one-line reason, nothing written)

1. Body, stock file and sha: catalogue `body` equals `--body`; `firmware/<stock>` sha equals the catalogue's; every selected spec has the same `stock` and `stock_sha256` (the check `merge_specs.main` does, repeated because the tool does not call `main`); the base spec exists and is pinned, and its rebuild equals its pin.
2. Selection: every `--set slot=variant` names a known slot and variant; a slot given twice is an error; unset slots take their default.
3. Graph: for every selected part, each `requires` entry is selected; no `conflicts` entry is selected; at most one `take`; `needs_flag` present.
4. Subtract: base' = base ops minus the canon keys of every selected part's `removes` (each offset must be the start of a base op, else error); the same keys are filtered out of every selected spec's ops (they carry the base ops unchanged, so without this they would re-add them).
5. Merge: `merge_specs.merge(base', {part: ops}, take)`, parts in catalogue order (not argument order), so the output op order is repeatable. Any `conflicts` in the report: print them, exit 1.
6. Claim check (new): derive each selected part's written ranges (3.4); two selected parts whose ranges intersect while the merge accepted them (identical dups are fine) is an error; a part that writes a range inside another **catalogue** part's derived range (selected or not, not declared exclusive) is a lint finding (3.4).
7. Build in memory: `make.apply` then `make.verify` (empty list), sha256.

### 3.4 Ranges, claims, lint

`configure.py --body e-p1 --derive PART` prints a part's written ranges (changed ops against the base, merged with a 16-byte gap, block-0 runtime addresses as `release_check.report` does). `--lint` derives every part in the catalogue, then fails on: a pair of parts that are not in the same slot (so not exclusive) with intersecting ranges and different bytes; a `take` part that is not the only one; a part whose spec is not over the base. Today's run would pass (2.2: the four parts merge clean). The README table stays the human index; the lint is what stops a spec from writing bytes that another catalogue entry already owns. (Whether the README rows become machine-readable too is decision D5.)

### 3.5 Manifest (`build/<name>/manifest.json`, outside `card/`: `DCOLYMP` must hold the one BIN)

Canonical JSON (sorted keys, no timestamp, no absolute paths), so the same inputs give the same bytes:

| Field | Content |
|---|---|
| `manifest_version`, `tool` | 1, `configure.py` |
| `body`, `model_bytes`, `card_file` | E-P1, `0680`, `DCOLYMP/E0689999.BIN` |
| `stock` | file name, sha256 |
| `base` | spec name, spec file sha256, pinned build sha256 |
| `catalogue_sha256` | sha256 of `features.json` |
| `selection` | slot -> variant, defaults marked |
| `features` | per selected variant: id, issue, spec name, spec file sha256, part build sha256, `pinned` (true/false) |
| `merge` | counts of dups, superseded, dropped; the `take` part |
| `ranges` | per block: first, last, bytes (block 0 also runtime address) |
| `ops`, `bytes_changed_vs_stock` | counts |
| `spec_sha256`, `output_sha256` | of the written spec file and the BIN |
| `camera_tested` | `true` only if `output_sha256` equals the `sha256` of a pinned spec in `builds/` (its name goes in `tested_as`); otherwise `false` |

"Source hash" of the issue = `stock.sha256` + `catalogue_sha256` + every `spec_file_sha256`.

### 3.6 Tested versus untested

A part being pinned does not make a combination tested (rc1, rc2 lesson: "the merge itself has never run on a camera"; sa-both2 is not a sum of its parts). The tool prints, last line and in the manifest: `camera_tested: true (= e-p1-v26-fl08)` or `UNTESTED combination: flash only with a camera test plan (docs/releases/...)`. The spec it writes is unpinned. It never writes a `sha256`. Writing the pin after a camera pass stays a manual commit. An untested combination is allowed (D3).

### 3.7 `sdk` parts (after #84 S1, not in S1 of this spec)

`kind: "sdk"` entries name a feature under `sdk/features/<name>/`. The configurator collects all selected `sdk` features, calls #84's `sdk/build.py` **once** with that list (one `.text` op at 0x6F334200, `core_cold`, the RAM windows), takes its ops as one synthetic part named `sdk` over the base, and merges that with the `spec` parts. A feature may list `requires: ["sdk-core"]` (#84's canary/tick registry is the base of every C feature). The C features share one link, so two `sdk` parts can never be merged as finished specs: the merge refuses them (overlapping different ops at 0x6F334200, #84 section 3.3). `layout.toml` (#84) stays the regions source for the C link; the lint in 3.4 covers the asm/data parts.

## 4. Patch sites

None. #96 writes no firmware byte of its own and claims no firmware range or RAM. The configured builds are made of the parts' bytes only. The inline `off` variant is the one op `0x2B8FE 01 -> 00` of the pinned v15 and the removal of four v25 ops (2.4); it is camera-covered only as v15/v24 (without v25's Fn menu): the combination "no IBIS + v25 Fn menu" has never flashed (U).

## 5. Build spec and builder

| Item | Value |
|---|---|
| Sample build | `builds/e-p1-v26-kit.json` (unpinned, written by `configure.py --write-spec`, never hand-edited) = `--set film-name=fl08 --set screen-aids=both2 --set aspect=ar6bx`, which must equal rc2's output sha `e2d7711c...` (V, reproduced). A second gate: no `--set` equals v25 `840790c4...` |
| Output rule | the tool writes `build/<name>/{spec.json, manifest.json, <stock name>, card/DCOLYMP/E0689999.BIN}` through `make.build`'s own layout; `--write-spec builds/<name>.json` copies the spec into `builds/` only if that file does not exist. Name must match `^e-p1-v\d+-[a-z0-9-]+$` and not be the name of an existing pinned spec |
| Starts from | `tools/merge_specs.py` (`merge`, `canon`, `span`), `tools/make.py` (`apply`, `verify`, `build`), `tools/release_check.py` (`runs`, `report`, `BASE`) |
| Order of work | S1 catalogue + resolver + manifest, spec parts only; S2 `--lint`, `--derive`; S3 `sdk` parts after #84 S1 |

## 6. Unit tests, mutation and CRAP

`tools/test_configure.py`, unittest, same style as `test_merge_specs.py` (fake stock via `test_tools.image`, no real firmware needed, so it runs in CI):

| # | Test | Kills |
|---|---|---|
| T1 | catalogue validation: unknown slot in `requires`, default not among variants, two `take`, `removes` offset that is not an op start, spec name missing | silent bad catalogue |
| T2 | resolve: defaults fill unset slots; argument order does not change the result; a slot twice rejected | order dependence |
| T3 | `requires` missing and `conflicts` present rejected (exact messages); `needs_flag` absent rejected | graph holes |
| T4 | byte overlap with different bytes rejected (reuses merge conflicts); identical dup kept once | merge wiring |
| T5 | wrong body, wrong stock sha, a part over another stock: exit 1, no file written | FR3 |
| T6 | `removes` drops the base op and also from the parts that carry it; inline `ops` applied; result equals a hand-made spec | subtractive variants |
| T7 | existing `builds/<name>.json` (pinned or not) is not overwritten; bad name refused | clobbering |
| T8 | failure after resolve (verify fails) leaves no file, no temp file | partial state |
| T9 | spec and manifest bytes identical on two runs and with permuted arguments; no timestamp, no absolute path | AT1 repeatable |
| T10 | `camera_tested` true only when output sha equals a pinned spec's; unpinned parts stay `pinned: false` | claiming tests |
| T11 | ranges: runs merged with the gap, runtime address only for block 0; claim intersect rejected | range maths |
| T12 | lint: exclusive slot pair ignored, non-exclusive intersect reported | lint rules |
| T13 | **reproduction gate** (skipped without `firmware/`): default = `840790c4...`; fl08 + sa-both2 + ar6bx = `e2d7711c...` | any regression |
| T14 | `diagnostic` parts hidden from `--list` unless `--all`; `take` s0 over fl08 gives the 197-op result | s0 handling |

Expectations (report real numbers when built): `configure.py` joins `tools/pyproject.toml` mutmut; target score >= 95%, every survivor named equivalent (message strings, `indent=`, sort keys on already sorted data) or answered with a test; the existing files stay at their scores. CRAP: branch coverage from coverage.py plus radon per function, threshold 30; keep every function at complexity <= 10 by splitting `validate`, `select`, `check_graph`, `subtract`, `claims`, `manifest`, `write`. A function over 30 complexity cannot pass at any coverage: split it.

## 7. Camera checklist

The tool changes no firmware, so there is no camera step for the tool itself. Camera steps exist only for a **configured build that is not byte-equal to a pinned one**.

| # | Step | Pass |
|---|---|---|
| H1 | `python3 -I tools/configure.py --body e-p1 --name e-p1-v26-kit-default` | prints output sha `840790c4...`, `camera_tested: true (= e-p1-v25)`; no flash needed |
| H2 | `... --name e-p1-v26-kit --set film-name=fl08 --set screen-aids=both2 --set aspect=ar6bx` | output sha `e2d7711c...` = rc2; manifest says `camera_tested: false` (rc2 is unpinned) |
| H3 | Rejects: `--set screen-aids=sens2 --set screen-aids=zebra` (slot twice); `--set overlay=s0 --set screen-aids=zebra` (declared conflict); `--set ibis=off` without the flag; `--body e-p2`; `--set aspect=nope`; reuse of `e-p1-v25` as `--name` | each exits 1 with one line; `builds/` and `build/` unchanged (`git status`) |
| H4 | Flash the H2 build as rc2: follow `docs/releases/e-p1-v2.6-rc2-camera-test.md` (same sha, so that test is this test) | that plan's pass criteria; then pin by hand |
| H5 | Only if D4 keeps the `off` variant: configure `--set ibis=off --accept-no-stabiliser`, flash | BODY shows the build's label; IS icon never blinks with IS 1/2/3 (stabiliser type 0); Fn menu (v25) works; photos sharp |
| H6 | Any other new combination: its own plan modelled on the rc2 doc, with parts, shas and the "merge never ran on a camera" note | per plan |

Regression, any flashed config: `docs/camera-checklist.md` rows 1-13; `python3 -I tools/release_check.py` ends `0 failed, 0 skipped` (the tool must not change what it checks: it reads only pinned specs, and a configured spec is unpinned); `tools/photo_check.py` on the new photos, 0 errors. Never mark an emulator or sibling result as camera verification.

## 8. Rollback

Host side: delete `build/<name>/` and the new files; nothing in `builds/` or `firmware/` was edited. Camera side (a flashed configured build): flash the pinned stock or `e-p1-v25` the usual way (updater, card file `DCOLYMP/E0689999.BIN` alone, hold OK at power-on); the update runs from the updater code before the patched start-up stub. Set IS OFF (or a stock Picture Mode) first when moving between builds that treat the stabiliser or the film-look entries differently (README "Before flashing any other firmware").

## 9. Decide before build

| ID | Decision | Default if the owner does not answer |
|---|---|---|
| D1 | Catalogue format and place | JSON at `bodies/e-p1/features.json` (3.9 compatible); #85's `adapter.toml` is a different file (addresses) |
| D2 | Python floor: `merge_specs.py` already needs 3.10 (`str \| None`) while README says 3.9+ | raise README to 3.10, no workaround |
| D3 | Untested combinations: allowed with a loud line, or refused without `--allow-untested` | allowed with the warning; the spec is unpinned anyway |
| D4 | Keep the `ibis=off` variant at all (v15/v24 lineage covers bodies with a broken stabiliser; the Fn menu + off combination is new) | keep, behind `--accept-no-stabiliser`, H5 before it is advertised |
| D5 | Claims source: derive from ops (this spec) only, or also transcribe the README table into the catalogue, or reuse #84's `layout.toml` | derive only; the README table stays prose |
| D6 | Start-up stub / version label op 0x205E0 is in every part: keep "identical in all selected parts or one `take`", or let the tool write the label itself | keep the rule; revisit when a part needs a different label |
| D7 | Where a configured spec lives: `build/<name>/spec.json` (git-ignored) or `builds/` | `build/` always; `--write-spec` copies into `builds/` for a build that will be tested or pinned |
| D8 | `sdk` parts: pass #84 a feature list (`sdk/build.py --features a,b`) or generate the `sdk/specs/<spec>.toml` recipe | feature list; one source of truth is the catalogue |
| D9 | A part that is a rebase of another (#89 menu stages start from sa-both2, #91 `exif` replaces fl08's hook at 0x6F567151, #90 pipe): model as a variant of the same slot (so the exclusion is structural) and make dependants `requires` it | slot variants + `requires` |
| D10 | Label for configured builds: all show the parts' digit (2.6); the manifest sha tells them apart | keep; one display digit cannot hold a selection |

## 10. Proposed `docs/specs/README.md` additions (the coordinator edits the README; this file does not)

Clash index:

- **Start-up stub 0x6F1B1A00 (block-0 0x205E0) is written by every part** (fl08, sa-*, ar6bx: the same 18 B; s0: 23 B). #96's rule: identical in all selected parts, or exactly one `take` part. A new spec that writes it differently must be declared `take` in `bodies/e-p1/features.json` and must not be combined with another `take`.
- **Byte-clean is not compatible (rc1):** s0 + zebra merge without a byte conflict and still break ZEBRA outside MF + peaking. Every spec that owns a shared resource (overlay plane, key hooks, EXIF hook) states its behavioural conflicts so they go into the catalogue's `conflicts`. The README clash index is the source for them until #96 exists.
- **Shipped 2.6 parts are missing from "Claimed free space":** fl08 (0x6F33A000-0x6F33A097), sa-both2 (0x6F32E400-0x6F32FF6C, 0x6F33B800-0x6F33BF8C, 0x6F1B5F00-0x6F1B6131), ar6bx (0x6F1B4B00-0x6F1B4B52, 0x6F33A100-0x6F33A28A, 0x6F344950-0x6F344AC4). No overlap with a claimed row was found (manual); #96's `--derive` and `--lint` make it a check.
- **Variants that replace a part (D9):** #91 `exif` replaces fl08's hook; #89's builds start from sa-both2; #90 and the SDK parts add stages. The catalogue models each as a slot variant plus `requires`, never as two parts that both write the same hook.

Claimed free space:

| Range | Spec |
|---|---|
| none (host only: `tools/configure.py`, `tools/test_configure.py`, `bodies/e-p1/features.json`; no firmware range, no RAM, no element, setting or Fn value) | #96 build configurator (sample build `e-p1-v26-kit`) |

## 11. Slices and effort

| Slice | Content | Effort | Camera |
|---|---|---|---|
| S1 | catalogue for the five E-P1 slots, resolver, merge, verify, manifest, T1-T14, reproduction gates | M | no |
| S2 | `--derive`, `--lint`, mutmut + CRAP numbers, README/NOTES/TODO rows | S | no |
| S3 | `sdk` parts (needs #84 S1), E-P2 catalogue (needs #85) | M | per config |

Overall **M**. Prerequisites in the issue: ST-02 (#3) is in v25, ST-10 (#11) `release_check` and `photo_check` exist, PL-03 (#85) only matters for a second body. #83 is not needed (no runtime loader).
