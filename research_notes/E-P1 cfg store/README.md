# E-P1 #92: feature configuration store (2026-12-09)

Implements `docs/specs/issue-92-config-persistence.md` as three builds on `builds/e-p1-v26-s0.json` (v25 + stage 0's menus and digit ops),
with stage 0's own C code (its four ELF-built ops) replaced: `e-p1-v26-cfg0` (probe C0), `e-p1-v26-cfg` (the store and a self-test
vehicle), `e-p1-v26-cfgr` (cfg + the ALL RESET hook). Nothing existing is edited; the three specs are new and pinned.
Labels: **V** shown by the simulator tests here or read from the bytes, **I** inferred, **U** needs the camera.
`sdk/` (#84) was not landed when this was built, so it is built the stage-0 way (`build_cfg.py`, GCC 16.2, same flags and thunk
convention as `research_notes/E-P1 2.6 stage 0/`); when `sdk/build.py` lands, `src/cfg.c` moves in unchanged and the two thunks become
`fw_api.toml` rows.

## What is written where

| Where | What | When |
|---|---|---|
| **Flash, the firmware image** (by the updater, not by us) | code 0x6F334200-0x6F3343FF (hook, thunks, probe / self-test), `cfg` unit 0x6F336400-0x6F3365FF (<= 512 B, 478 B), stub 0x6F336600-0x6F336621 (`cfgr`), 8 B state image 0x6F3366F8-FF, start-up stub 0x6F1B1A00, live-view hook 0x6F52FB4E, ALL RESET call site 0x6F38D507 (`cfgr`, 7 B) | at the flash |
| **RAM, state** | `cfg` state 4 B at 0xAF3366F8 (`base` u16, `seq`, spare; 0xFFFF = not initialised) and the hook's `done` byte at 0xAF3366FC, in the claimed run itself (it is RAM, copied from the image at every reset). Not in the shared `data_b`: its 304 B are already over-booked (#86 128, perf 128, #49/#42/#51 about 140) | each boot |
| **RAM, the camera's settings array** (tag 0x85D4, the MODE device copy) | `cfg0`: indices 4936 and 4999 only (4 and 3 stores per boot cycle, see below). `cfg` / `cfgr`: indices 4936-4999 only (two slots of 32 words): 32 stores per `cfg_set` | after the first live-view pass of a boot |
| **The camera's saved settings (flash)** | **we never write flash.** Whether the values reach it is the camera's own save (stock saves the whole MODE device when it powers off, I): that is exactly what C0 measures (U) | on the camera's own save |
| **Not touched** | no other setting, no menu row, element, text, Fn value, SD card file | |

Record: slot A = indices 4936-4967, slot B = 4968-4999; word 0 = `0x4350 << 16 | ver(1) << 8 | seq`, words 1-30 = fields F0-F29 (0 = default),
word 31 = CRC-32 (zlib / 0xEDB88320) of words 0-30. A write fills the *other* slot, body first, then the CRC, then the header, so a cut at any
of the 32 stores leaves the old record valid and the new one invalid. `cfg_reset` zeroes the two headers (A then B; a cut between them can bring
back the older record: ALL RESET again clears it, 10 us window, V by test).

**Safe fallbacks and flashing back.** An absent, corrupt, foreign-version or half-written slot is invalid and reads as all-defaults; nothing is
written at boot, ever (V: every vector and bit-flip scenario asserts zero stores). Stock 1.4 and 2.6 never read or write indices >= 4310 (V in four
of twelve sites read in the spec, U for the rest; `cfg0` reads all 690 as a check and shows digit 4 if any is non-zero), and they save the array as a
whole, so a record left in the saved settings is carried unchanged and harmless. **To clear it:** flash `cfgr` and do ALL RESET (clears both
headers), or run the `cfg0` cycle (boot 3 clears its own two cells; it does *not* clear a `cfg` record: it shows 4). Whether a reflash alone wipes the
MODE area is C0f (U).

## Differences from the spec (decided here)

1. The two thunks have the tag 0x85D4 built in (`fw_cfg_rd(idx)` / `fw_cfg_wr(idx, val)`), so no 3-argument thunk is needed and the unit cannot
   touch any other tag (V: every fake call is checked for tag, index range, a0 = 0).
2. State in the claimed run (0xAF3366F8), not `data_b` (D8): no RAM claim at all.
3. `cfg_reset` does not order the two header stores by age (the unit is 478 B of 512 with it, 56 B more with ordering and init). A cut between them
   can bring back the older record; documented above, pinned by a scenario.
4. Boot choice at exactly 128 apart: A (spec: B). Unreachable: slots differ by 1 in use.
5. `cfg` build includes a self-test vehicle (F29 marker, F28 boot counter, digit 2 / 7 / 3), so one flash proves the store; the "corrupt a slot on
   purpose" and "stop the writer after k stores" camera options (T3, T5) are **not built**: the simulator cuts after each of the 32 stores and flips
   every bit of both slots instead. `cfg_commit` (D3) is not built: it depends on C0.
6. The self-test writes (it is the test vehicle); a `cfg` build without it would write nothing, which the simulator log shows (every scenario starts with
   zero stores after boot and reads).

## Tests

| Test | Result |
|---|---|
| Simulator (`test/run.sh <scratch> 1..4`): variant 1 the unit, 4 directed scenarios + the model's **2,000 random record states** (both slots valid / one / none, seq wrap, foreign ver / magic, flipped bits), exact store order and index range per write, cuts after k = 0..32 stores from three base states, every bit of both slots flipped (2,048 boots), `seq` over 300 power cycles, reset, lazy init, register and stack preservation (d2 d3 a2 a3, sp) through the real thunks with fakes that clobber what stock clobbers; 2 the self-test and `entry.S` (start-up stub, live-view hook, replayed bytes); 3 the C0 probe (1 2 5 1 2 5, every spare index, every unexpected pair); 4 the ALL RESET stub (d0 d1 a0 a1 kept, stock function reached once, frame restored) | all pass, 4 s for variant 1 |
| `pytest` (`test_cfg.py`, 25 tests, ~80 s): model vs hand records, boot choice, builder (ops = base + rows exactly, claim / write-range / call-site refusals, `cfg` and `cfgr` share the same unit bytes, ELF layout = test link layout), pinned specs, the simulator variants, host CRAP | 25 pass |
| Mutation, C (`mutate_cfg.py`, the lens-ring text mutator, simulator as oracle): `cfg.c` 119 mutants **115 killed**; `cfg_main.c` 20, **19 killed**; `cfg0.c` 40, **37 killed**; `CFG_N` 29 / 31 / 3 killed by hand | survivors below |
| CRAP (`crap_cfg.py`, host gcov line and branch coverage, comp = 1 + decisions) | all functions 100 % line and branch; max CRAP **11.0** (`probe`, comp 11); `cfg_set` 6, `cfg_init` 5, rest <= 4 |

Survivors (all equivalent, one missing test written): `s = {NOT_INITED, 0, 0}` seq 0 -> 1 and spare 0 -> 1 (`cfg_init` always overwrites `seq`; `spare` is
never read); `slot_seq` `-1` -> `-2` (only `>= 0` is tested); `done = 1` -> 2 (only tested against 0), twice; `i <= 4999` -> `<` and 4999 -> 4998 in the
probe's spare scan (4999 is the probe cell P1, skipped by the loop anyway). The fifth cfg.c survivor, `s.seq = 0` deleted in `cfg_reset`, was a
**missing test**: no scenario set a field after a reset without a power cycle; added (`scen.c`, "the sequence restarts after a reset"), and the
mutant is now killed. Hand-written assembly (`entry.S`, `fw_cfg.S`, `stub.S`) is not mutated by the text tool: tested through the simulator variants 2-4.

## Camera risks (U)

- C0: nothing in the camera saves our RAM write at power-off (then `cfg_commit` = `prm_save {1,0,0,0,1,0}`, D3, latency U, is the next build).
- Another task indexes the array at >= 4310 (C0e reads all 690 as zero first).
- The ALL RESET hook runs on the UI task, the self-test on the mov task: they never overlap in practice (self-test is once per boot); the spec's
  one-writer rule is for feature code.
- Setter / getter thunks are the stock callers' register lists and frames (V from the bytes); the getter thunk is the stage-0 one (camera-passed), the
  setter's is new (U until C0).

## Files

`src/` cfg.c cfg.h (unit), cfg0.c (probe), cfg_main.c (self-test), fw_cfg.S entry.S stub.S, cfg.ld; `build_cfg.py` (builds and pins the three specs:
`python3 -I "research_notes/E-P1 cfg store/build_cfg.py" <scratch> --write`); `cfg_model.py` (reference model, vector generator); `test/`
(simulator scenarios and harness: `scen.c` `glue_sim.c` `glue_host.c` `fake.S` `test.ld` `run.sh`); `test_cfg.py`; `mutate_cfg.py`; `crap_cfg.py`.
Owner test plans: `docs/releases/e-p1-v2.7-cfg0-test.md`, `-cfg-test.md`, `-cfgr-test.md`.
