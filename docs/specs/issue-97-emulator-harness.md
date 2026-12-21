# Spec: issue #97 (PL-15), host test harness that runs E-P1 firmware code: `emulator/ep1/`, no firmware build

## 2026-12-22: Nostalgia-OM integration (host only)

The [E068 checks](../../emulator/ep1-nostalgia-om.md) reuse the upstream
worker and CPU rather than reimplementing the VM. This is an alternative to
the proposed library below. The earlier bare-memory startup probe still
describes that experiment. With the external device model we can now
exercise a bounded **assisted** application interaction, not a full boot.
The [cases](../../emulator/ep1/cases.json) specify the expected outcomes;
the [runner](../../emulator/check_e068.mjs) checks output identity and
retains separate traces. No build is produced or flashed by these checks.

| Input | Host evidence | Not established |
|---|---|---|
| [Released BODY 2.6](../../builds/e-p1-v26.json) · `772f95cddabbc1875fbc87313cdcab21aec2bb925c0035cdca3d0bbe8a7e1f1d` | Default run: 6/6, stock 37/37, candidate 63/63, both card outcomes and both startup observations. | Cold boot, native display, power-cycle persistence or hardware. |
| [2.7 ring probe 5b](../../builds/e-p1-v27-ringprobe5b.json) · `a9ca13343033a61ad09d6d357a74c461419cf8c24d6d955e83a0d3b2fac2421b` | `--build e-p1-v27-ringprobe5b --menu-only`: 3/3, including stock control, known strict stop, Fn setting 2 → 3 once and menu closed | Lens response, aperture or capture. Film-name hook absent. |
| Local XPN/2:1 development spec `e-p1-v26-xpn21` · `ce4c846b9c8e8757b61a35734b80830177dc64c52ea977a6f52c64a76f3c98ec` | `--build e-p1-v26-xpn21 --expect <digest>`: 6/6, including 63 candidate EXIF cases, virtual ART2 name and malformed-curve fallback | Local unpinned input outside this branch. No crop or border verdict. |

The checks do not implement general instruction coverage, arbitrary entry
points, an updater model, or a whole-memory write audit. The single-write
assertion covers the fixture's Picture Mode event stream only. A new build
that changes the sampled sites needs its own address review. See the
[original board request](https://github.com/Ilia/pen-ep-mods/issues/97).

Adapter checks: 5/5. StrykerJS (one worker) on `replay.mjs`: 61 killed,
one non-terminating loop (`i--`), one equivalent survivor after retrying
with a longer timeout. Removing the equal-block shortcut only scans more
bytes; identical blocks still produce no edits. Corrected score 62/63
(98.41%). c8: 100% lines and branches on the adapter; maximum per-function
CRAP 7 (`edits`), none above 30.

## Original research and proposed design

Issue: https://github.com/Ilia/pen-ep-mods/issues/97 (PL-15 "Emulator or partial target execution harness", P2, "feasibility investigation; implementation conditional on evidence"). Date 2026-12-08. Static research plus host-only runs in a scratch dir (`.../scratchpad/research/97/`); nothing built, flashed or committed, `builds/` untouched.
Labels: **V** read from bytes, code or a run (address, file or command given), **I** inferred, **U** needs a camera measurement or an owner decision.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Stock = `firmware/OLY_E_068_1402_0000_0000.BIN`; its block 0 is `build/OLY_E_068_1402_0000_0000/b0.bin` (5,373,888 B, sha256 `e9530ead9854f41c959952d2ea9a849adbad5d21ad5014b898f86378bbc0d63d`, V computed today), block 1 is `b1.bin` (14,680,000 B).

**Framing (owner, 2026-12-07).** Features are built into the firmware; there are no runtime plugins in 2.x (#83 / #84 framing). So "loader validation, event state, math" in the issue means the **built-in routines** that carry those jobs: the SD look loader (#119 `loader7`, #26, #27), the shared SD API (#88), the key / dial contract (#87), the shared EXIF writers (#91), the DoF / distance maths (#46, #47, #72-#74), the aspect chains (#57, #58, #65). It does not mean a plugin loader (#83 is future research). The harness is a **test tool**: it adds no byte to the camera.

## 0. Verdict

**Feasible, partly already done, and it needs no firmware.** The issue's baseline ("no suitable TruePic V emulator identified") is out of date for bounded routines: the om-emu MN10300 core in `third_party/om-emu` already runs the real E-P1 block 0 (V, section 2.1). Three ad-hoc scripts do it today. The work is to turn them into one reusable, guarded library with fakes, write-set checks, coverage, a fixture format and a regression gate (**level L2**, effort M). A full E-P1 boot (L3, like the E-P3 boot lab) is **not recommended now**: a probe got 2.3 M instructions in, then needs a flash-controller stand-in and more (section 2.3). Decision D1 records the go / no-go.

## 1. Goal and acceptance

From the issue, mapped to what a host harness can prove:

| ID | Issue wording | Pass if (this spec) |
|---|---|---|
| FR1 | partial harness for bounded routines, explicit coverage limits, no whole-camera claim | `emulator/ep1/` runs named stock and patched routines with fixtures; `emulator/ep1/LIMITS` text printed by every run lists what is not modelled (section 3.7); no document says "emulated camera" |
| FR2 | native behaviour and stored settings kept when the feature is off; no new persistent setting | host-only: no camera setting, no `builds/` change. A run of the **stock** block 0 through every fixture is the control and must give the stock result |
| FR3 | validate inputs before changing state; unsupported input takes a safe fallback, never partial mutation | the harness refuses (exit 1, writes nothing outside its scratch dir) on a wrong stock sha, an unknown region, an access outside the declared map, a fault, a budget overrun, an unfaked stock call (section 3.4) |
| AT1 | reference routines give expected outputs for positive and negative fixtures; unsupported instructions and hardware fail explicitly; compare with camera evidence; document unmodelled peripherals | the first-wave suites of section 6 pass; every fault is a named `HarnessError` (pc, address, kind); calibration rows C1-C3 (section 6.3) agree with camera-passed facts; unmodelled list in section 3.7 |
| AT2 | invalid inputs, incompatible contexts: no partial update, hang or unrelated setting change | each routine's negative fixtures plus a **write-set check**: every byte of block 0 and scratch RAM that changed is inside the case's declared output ranges (section 3.5); a hang = budget error, not a pass |
| AT3 | regression gates; for host-only use deterministic fixtures instead of flashing | `node --test emulator/ep1/` green with the repo's `build/node/bin/node` (v26.7.0, V) and the system node (v25.2.1, V both ran emu_serialiser 37/37); `tools/release_check.py` and the pytest set unchanged |
| AT4 | exact hashes, inputs, expected vs actual, limits, physical evidence; failed or unrun stay open | each run prints stock b0 sha256, patched b0 sha256, the list of differing ranges versus stock, case counts, coverage; a case that was not run is listed as skipped, never silent |
| DoD last box | never mark an emulator result as camera verification | every report line says `host model`; the harness never writes "PASS (camera)"; a feature's C-step list still decides |

Non-goals: whole-camera emulation, image quality, timing, mechanical or sensor behaviour, movie, E-P2 / E-P3 (the E-P3 boot lab stays as is), flashing or changing a pinned spec, a plugin runtime, external LUT management.

## 2. Facts

### 2.1 What exists (all V unless marked)

| Fact | Where | Label |
|---|---|---|
| **om-emu** (vendored, `third_party/om-emu`, MIT-style LICENSE): `emu/src/core/{cpu,interp,mem}.mjs` = MN10300 / AM33 core (626 + 607 + 443 lines) with paged memory, region aliases, breakpoints, watchpoints, exec trace and coverage hooks | `third_party/om-emu/emu/src/core/` exports: `initMemory, addRegion, st8/16/32, ld8/16/32, memSnapshot, setWatchpoints, setMmioTrace`; `R, S, run, setBreakpoints, setCoverage, setExecTrace, setFetchGuard`; `it.RUN_BP = 1, RUN_FAULT = 2, RUN_LIMIT = 3` | V |
| **The real E-P1 stock block 0 runs on that core, today**: `research_notes/E-P1 film name EXIF/emu_serialiser.mjs` runs the real serialiser 0x6F567151 from a synthetic `call ...,[d2,d3,a2,a3],36` and parses the TIFF it writes. Run today on the stock b0 / b1: **37/37 ok** in 1.4 s, on both node 25.2.1 and the repo's node 26.7.0 | `node "research_notes/E-P1 film name EXIF/emu_serialiser.mjs" build/OLY_E_068_1402_0000_0000/b0.bin .../b1.bin stock` | V |
| A second script runs a 152-byte patch stub standalone (26 / 26 cases and a corrupted-stub negative control that fails 17 / 26) | `research_notes/E-P1 film name EXIF/emu_desc.mjs` | V (README of that folder) |
| #68 (10/10), #69 (`emu_focal.mjs`) and #91 (section 6) used the same pattern; their scripts are in scratch dirs, not in the repo | `docs/specs/issue-91-shared-exif-api.md` line 143, 188-190 | V (cited) |
| Memory layout those scripts use: block 0 at 0x6F191420 (K_RAM), block 1 at 0xAFC6F920 (the text table 0xAFE8F234 = block 1 offset 0x21F914), scratch for the shot ctx and output at 0x60200000 / 0x60300000 | `emu_serialiser.mjs` lines 12-14 | V (layout of the scripts; the scratch addresses are harness choices, not camera facts) |
| **Cached and uncached aliases work**: two `addRegion` calls on the same DRAM offset (0x6F191420 and 0xAF191420) give shared bytes: a write through 0xAF is read back at 0x6F (probe `proto.mjs`) | scratch `.../97/proto.mjs` | V |
| **A fake for a stock function can be entered the stock way**: breakpoint at the fake's address; the caller's 7-byte `dd rel32 mask imm8` is found by scanning the stack for a word `w` with `ld8(w-7) == 0xdd` and `w-7+rel32 == fake`; the fake is left through a 3-byte trampoline `df mask imm8` (`ret [mask],imm8`). d2 / d3 / a2 / a3 and sp come back exactly (probe: caller set d2..a3, fake clobbered them, all four and sp restored) | scratch `proto.mjs` | V |
| Stock calls are the 7-byte `dd rel32 reglist imm8` form (the four serialiser callers, the file task 0x6F1BC9E7 `call ...,[d2,d3,a2,a3],76`) and return with `ret [regs],N` | `emu_serialiser.mjs` line 33; `issue-88-sd-card-access-api.md` line 38 | V |
| **Layer L1, simulator** for new C / asm: `mn10300-elf-run` (GDB 17.2, assertion patched) with `fake.S`, `harness.c`, `crt0.S`, `test.ld`, `run.sh` (stage 0); #84 makes it generic; #86-#88, #90, #95 each specify a simulator test | `research_notes/E-P1 2.6 stage 0/test/`; `build/toolchain/bin` has `mn10300-elf-{gcc,as,ld,objdump,run,gcov,...}` | V |
| **Layer L3, E-P3 boot lab**: `emulator/boot-e085.mjs`, `check_e085.py` (10 / 10, 3 min), `gen_e085.py` (E101 -> E085 address translation with om-emu's `buildMap`), 88 addresses translated (77 by pair map, 4 by hand). It proves install / way-back flows of E-P3 builds. No menus, photos, live view | `bodies/e-p3/NOTES.md` "Check 3" | V |
| `bodies/e-p1/NOTES.md` rows "3, emulator: none (no emulator for this generation)" and TODO line 89 "An emulator for TruePic V ... None exists; every E-P1/E-P2 code change is checked only on a camera" are **stale for L2** | `bodies/e-p1/NOTES.md:324`, `TODO.md:89` | V |
| Stock firmware bytes are Olympus data and are not in git (`firmware/*.BIN`, `build/` git-ignored; `make.py` ops quote `expect_sha256` for long runs) | `.gitignore`, `tools/make.py` docstring | V |
| `oe.py unpack BIN` writes `build/<stem>/b0..b3.bin`; `make.py` writes `build/<name>/card/DCOLYMP/E0689999.BIN` | `tools/oe.py` main, `make.py` | V |
| JS test tooling: none in the repo (`node_modules` absent, `stryker` not found); mutmut + pytest only for the Python tools | `tools/pyproject.toml` | V |

### 2.2 Probe: a boot of the E-P1 on the same core (scratch only, V runs today)

`boot2.mjs`: block 0 at its base (cached + uncached alias), RAM 0x60000000-0x61FFFFFF with its 0xA0 alias, PC = 0x6F191420, sp = 0x60FF0000. Each refused access adds one 64 KiB plain-storage block (the "H-PLAINREG" method of the E-P3 lab) and the run resumes.

| Step | Instructions | Fault / stop | Reading |
|---|---|---|---|
| 1 | 5 | store to 0x00008000 at pc 0x6F19142C | on-chip low memory block; plain storage added (I: the E-PM2 lab calls 0x8040 a halt word) |
| 2 | 35 | access to 0x47000D60 at pc 0x6F19149B | on-chip SRAM, as the E-PM2 reset stack 0x47001FFC (I: same SoC family) |
| 3 | 2,297,078 | access to 0x99A00110 at pc 0x6F1916C3 | after a 2.3 M-instruction copy / clear loop (a0 = 0xA022373C); 0x99A00000 is a block the E-PM2 lab also lists ("camera power-up driver", I) |
| 4 | 2,298,765 | access to 0x8001E000 at pc 0x6F1984DF | the flash memory controller (E-PM2: 0x80000000, start block +0x1E498; I) |
| 5 | 300,000,000 (limit) | no fault, spinning at 0x6F19B539 | disassembly (objdump): `setlb` loop on `movhu (0x8001E482),d1 / and d3,d1 / cmp d3,d1 / lne`, then a poll of 0x8001E49C against 4: a **flash-controller status wait** (V bytes, I meaning) |

**Address translation E-P3 -> E-P1 (V run, 329 s, om-emu `buildMap`, script `xl.mjs` in scratch):** of the 65 block-0 addresses the E-P3 lab names, 33 pair directly, 5 more by call votes, **27 have no E-P1 counterpart**; only 274,005 instructions were walked (E101 -> E085 walked 2,357,710). The E-P3 lab cannot be ported by address translation the way E101 -> E085 was; the E-P1 addresses would be found by hand.

Result: the E-P1 boot path starts like the E-PM2's and is stopped by the flash controller model. 45 s for 300 M instructions on this Mac. A real port needs the flash stand-in (`src/boot/flash.mjs` + `e101dev.mjs` `systemController`), the MMIO list, key pins, timers and the kernel idle addresses, none of which is E-P1-verified. **I**, not V.

### 2.3 Which layer proves what

| Layer | Runs | Needs | Can prove | Cannot prove | State |
|---|---|---|---|---|---|
| L1 simulator `mn10300-elf-run` | our new C / asm linked with hand-written fakes | toolchain in `build/toolchain` | our code's logic, calling convention, register and sp preservation, write limits | that the stock function really behaves as the fake says; the patch bytes at the real site | exists, per-spec |
| **L2 call harness (this spec)** | **the real stock b0 / b1 or a built patched b0, one routine per call, fakes for stock calls we do not want to run** | node + om-emu core + the user's own stock BIN | the patched hook bytes decode and jump where intended; stock routine + our stub together on fixture state (EXIF serialiser, key post, aspect chains, loader parse); write sets; no-op equivalence (stub gated off = stock result) | cache behaviour, timing, interrupts, tasks, any MMIO, DMA, sensor, display, card hardware | scripts exist (3), library missing |
| L3 boot lab | whole firmware from reset | per-body MMIO and stand-ins (E-P3 done) | install / way-back flows, start-up traffic | menus (not drawn), shooting, live view, mechanics | E-P3 only; E-P1 probe only |

### 2.4 Camera facts the harness can be checked against (calibration)

| # | Camera-passed fact | Model run | Source |
|---|---|---|---|
| C1 | `e-p1-v26-s0` / canary: the 18-byte stub at 0x6F1B1A00 writes '6' (0x36) to 0xAF36DA73 and the FIRMWARE screen showed BODY 1.6 / 2.6 | run the stub in L2 with a fake for 0x6F52072E: byte 0x36 lands at 0x6F36DA73 through the alias; nothing else changes | `bodies/e-p1/NOTES.md` lines 301-302, 335, 370 (V) |
| C2 | v23 loader: a look file with a neutral curve and saturation -128 in `LOOKS/ART6.LUT` gave black-and-white ART 6 photos, and a bad file kept the built-in look | feed the same two files to the loader through a fake card read; compare the result tables with `tools/port_ep1_film_mod.py` / `docs/look-files.md` | `NOTES.md` line 352 (V camera); host model U (the file-task fake is new work) |
| C3 | stock serialiser: a stock RAW+JPEG carries "OLYMPUS DIGITAL CAMERA" in ImageDescription | stock run of the serialiser, `emu_serialiser.mjs stock` (37 / 37) | FL-08 README (V host); camera comparison of a stock shot with `exiftool` is U (one photo, no build) |

C3's camera half costs one stock photo: shoot, `exiftool -ImageDescription`. It is the only new camera measurement this issue wants, and only to prove the model reads the right bytes.

## 3. Design

### 3.1 Files (all new, all host-only; nothing under `builds/`, `firmware/` or `build/`)

```
emulator/ep1/machine.mjs     load(b0, b1) -> machine; regions, aliases, stock-sha guard, scratch RAM
emulator/ep1/call.mjs        callFn(machine, entry, regs, stack, opts) -> result; synthetic caller; budget; HarnessError
emulator/ep1/fakes.mjs       fake(machine, addr, handler): breakpoint + stock-style return (section 3.3)
emulator/ep1/writes.mjs      before / after region digests, allowed-range check, diff list
emulator/ep1/cover.mjs       instruction coverage and branch-both-ways of a code range from the exec / coverage hooks
emulator/ep1/cases/*.json    fixtures: inputs, expected outputs, declared write ranges. No firmware bytes
emulator/ep1/suites/*.mjs    serialiser.mjs, desc_stub.mjs (ports of the two scripts), then one per routine
emulator/ep1/test/*.test.mjs unit tests of the library (node:test) plus the suites, run by `node --test emulator/ep1/`
emulator/ep1/run.mjs         CLI: --b0 --b1 [--stock b0] [--suite NAME] [--cover RANGE]
```

Keep `emu_serialiser.mjs` and `emu_desc.mjs` where they are until the ported suites give the same counts (37 and 26); then delete them in the same commit, not before.

### 3.2 Machine (V layout from the scripts, I for anything else)

| Region | Base | Size | Notes |
|---|---|---|---|
| block 0 cached | 0x6F191420 | 5,373,888 | K_RAM, DRAM offset X |
| block 0 uncached alias | 0xAF191420 | same | same DRAM offset X (V alias probe) |
| block 1 | 0xAFC6F920 | 14,680,000 | text tables (V from FL-08); a cached 0x6FC6F920 alias is not used by the scripts (U) |
| scratch (ctx, output, stack, trampolines) | 0x60200000-0x6031FFFF, alias 0xA0200000 | 1 MiB | harness choice. **Not a camera claim** |
| everything else | none | | any access = bus fault = `HarnessError` (V: rc 2 in the probe) |

The guard `load()` takes: stock b0 sha256 must equal the pinned value, **or** the patched b0 must differ from stock only inside ranges the caller names (printed in the report). A patched b0 comes from `python3 -I tools/make.py builds/X.json` then `python3 -I tools/oe.py unpack build/X/card/DCOLYMP/E0689999.BIN` (writes `build/E0689999/b0.bin`; V).

### 3.3 Calls and fakes

- `callFn(entry, {d0, d1, a0, a1}, {stack, regsMask, argBytes})` builds `dd rel32 mask N` in scratch (the form of all stock callers, V), sets sp, runs to the instruction after it, returns d0, d1, a0, a1 and the register / sp check (d2, d3, a2, a3 and sp must equal their entry values, as `ret [regs],N` guarantees).
- A **fake** replaces a stock function by a handler `(regs, mem) -> {d0, ...}`. Mechanism proven in section 2.1. Every fake logs its arguments (d0, d1, a0, a1 and the first stack words) for the assertions.
- **Unfaked stock calls** are allowed only for a routine marked `pure` (touches only its arguments and declared RAM). The harness lists every function entered that is not in the case's allow-list (from the exec trace) and fails the case on one. This is what makes "unsupported hardware fails explicitly" true instead of lucky.
- Return into a call site that is not the 7-byte `dd` form (a `cb` 5-byte call or a `calls`): `HarnessError('unsupported call form')` (D5).

### 3.4 Explicit failure (AT1 "unsupported ... fail explicitly")

`HarnessError{kind, pc, addr, insns}` with kinds: `bus` (access outside the map; V: probe), `limit` (budget; V: rc 3), `fault` (any other `S.fault`), `unfaked` (section 3.3), `undecoded` (U: what the core does on an AM33 opcode it lacks must be measured in step M0 with a table of the four fault classes; do not assume it faults), `stock-sha`, `unexpected-write`. A case never reports pass after one of these. The CLI exits 1 and prints the kind.

### 3.5 Write-set check (AT2)

Digest block 0 (5.3 MB), scratch RAM and any declared RAM before and after (a straight `Buffer` compare; no snapshot of the 432 MiB machine). Every changed byte must be inside the case's `writes` ranges, else `unexpected-write` with the first offending address. Because 0xAF339E00-style state bytes **are** bytes of block 0 (alias), a feature's RAM state shows up in this diff (I, from V alias).

### 3.6 Coverage (feeds CRAP for assembly stubs)

`cover.mjs` records, for a range (a stub's `[lo, hi)`), executed instruction starts and, for each conditional branch, taken / not taken. Output: instruction %, branch % and the unexecuted addresses. Uses `setCoverage` / `setExecTrace` (exist, V in `cpu.mjs`; **U**: their exact semantics, one call per decode or per execution, to be pinned by a unit test in M0). CRAP for a stub = comp² x (1 - cov)³ + comp with comp = branches + 1 from the same trace's static decode.

### 3.7 What the harness does NOT model (printed by every run)

Instruction and data cache (the camera needs uncached writes and flushes; a stale-cache bug is invisible here, NOTES line 302 is U), all MMIO, interrupts, timers, the uITRON kernel and task switches (a routine runs in one context; kernel calls must be faked), DMA and the image engine, the SD card (fake the file task), flash, time, power, sensor, display, mechanics. Block 1 only as data. Only block 0 / block 1 code that a case calls is executed.

### 3.8 Fixture rules

JSON cases: `{name, routine, regs, mem: [{addr, hex}], fakes: [...], expect: {regs, mem, writes}, kind: positive|negative}`. Input memory is quoted as **our** data (ctx fields, LUT bytes, a 32-byte name), never Olympus bytes. A case that needs stock data reads it from the loaded b0 at run time.

## 4. Patch sites (firmware bytes)

**None.** No address of the camera image changes, no `e-p1-v26-*` build is needed, `builds/` is not touched. The first-wave routines and the **hook sites they test** (all quoted from other specs, V there):

| Routine | Address | Defined by | What the suite checks |
|---|---|---|---|
| Exif serialiser | 0x6F567151 (callers 0x6F538315, 0x6F552908, 0x6F57247D, 0x6F575C2C) | FL-08, #91 | TIFF output for types 0 / 1 / 2 (37 cases, exists) |
| FL-08 desc stub | 0x6F33A000 (+ table 0x6F33A080) | FL-08 | 26 cases, exists; negative control |
| Key post tap | 0x6F1C201F, 5 B; returns 0x6F1C2024 / 0x6F1C2027 | #87 | event state: hook jumps, d0 preserved, replay flag; `kev_obs` against a model |
| SD file task RPC (fake) | 0x6F1BC9E7 `call ...,[d2,d3,a2,a3],76` | #88 | request fields byte for byte; no write on a reject (needs the fake of 3.3) |
| LCD rect / aspect chains | 0x6F56ECE2, 0x6F56F04E, 0x6F56F9B7, crop 0x6F5567DD | #57, #58, #65 | pure compare chains: every aspect code 1-9 against a table |
| Pipeline seam | 0x6F56F9F0, 7 B (`dd ...`) | #90 | `PIPE` calls the vignette function for code 69-74 / 78-83 only |
| Distance and DoF maths | 0x6F336800 (`dist_mm`), 0x6F33E200 (DoF module) | #46, #47 | pure maths over RAM fixtures; **also** host `-DHOST` (#84 3.4) for gcov |

Only the first two exist today; the others are written when their spec is built (each spec already lists the same cases for the simulator). Listing them here fixes the order, not a promise.

## 5. Build spec and builder

No `builds/` spec. If the owner wants a camera calibration for C3 only: use the **pinned stock BIN** (no build). If a stage of the harness ever needs a probe build, name it `e-p1-v26-emucal` and start from `builds/e-p1-v26-s0.json`; **not planned**.

Builder: `emulator/ep1/run.mjs` (JS). No Python change. Optional thin wrapper `tools/test_emu_ep1.py` that runs `node --test` and skips when `firmware/*.BIN` or `build/<stem>/b0.bin` is missing, so `tools/release_check.py` can call it (D3).

## 6. Tests, mutation and CRAP

### 6.1 Unit tests of the library (`emulator/ep1/test/`)

| # | Test | Kills |
|---|---|---|
| U1 | `machine.load`: right sha loads; wrong sha, short b0, missing b1 refuse; patched b0 outside the declared ranges refuses | guard bypass |
| U2 | alias: write 0xAF read 0x6F and back; access at 0x6F6B13E0 (one past block 0) = `bus` | wrong size / base |
| U3 | `callFn` on a 3-instruction routine built in scratch: arguments in d0 / d1 / a0 / a1, results back, d2 / d3 / a2 / a3 and sp preserved; a routine that clobbers d2 is reported | register bookkeeping |
| U4 | `fake`: finds the call site, returns through `df mask N`; mask 0x00, 0xF0 and 0xF8 and N 0, 4, 76; a `cb` call = `unsupported call form` | return emulation |
| U5 | `HarnessError` kinds: bus, limit (infinite loop), unfaked, unexpected-write each produced by a tiny routine | silent pass |
| U6 | write-set: a store one byte outside the declared range fails; inside passes; a store through the other alias counts once | boundary |
| U7 | coverage: a 4-branch routine, each of taken / not taken seen; instruction % exact | hook semantics |
| U8 | fixture loader rejects Olympus-looking blobs: a `mem` entry larger than 4 KiB without `"ours": true` is refused (keeps stock data out of git) | copyright leak |
| U9 | the ported suites give 37 / 37 and 26 / 26; the **corrupted stub negative control** gives 17 / 26 as before | port drift |
| U10 | every report line contains `host model`; no line contains `camera` as a verdict | DoD wording |

### 6.2 Mutation and CRAP (to report when built; section 6 of every spec asks for numbers)

JS tooling is not in the repo (V). Plan: StrykerJS with the command runner (`node --test emulator/ep1/`) over `emulator/ep1/{machine,call,fakes,writes,cover}.mjs`; **U**: install route (network, `npx`), none is wired. Target >= 90 % killed, every survivor named equivalent (message text, formatting) or answered with a test; report the number in the same message as the change. If StrykerJS cannot be installed offline, say so and fall back to the stage-0 text mutator pattern on the five files. CRAP: from `node --test --experimental-test-coverage` function and branch maps (I: Node 26 prints per-file line / branch / function numbers; the per-function map needs the lcov reporter, U); threshold 30; complexity by counting branches per function with a small script. `callFn` and `fake` are the likely over-30 candidates if written as one function: split them (return emulation is its own function).
Assembly stubs get instruction and branch coverage from 3.6 instead.

### 6.3 Calibration suite (AT1 "compare with camera evidence")

C1 and C3 first (both need only existing facts), C2 after the #88 file-task fake. Each run prints expected (camera fact, source line) next to actual.

### 6.4 Hang and negative control

Every suite carries one mutated-bytes control (a stub with one wrong operand), expected to fail N cases, as `emu_desc.mjs` already does (17 / 26).

## 7. Camera checklist

**None for L2.** It runs on the host. Three rules instead:

1. An emulator result is "host model" evidence only; the issue's DoD ("never mark a sibling or emulator result as camera verification") stands. A feature spec still lists its own C-steps.
2. C3 (optional, one photo): stock firmware, any scene, `exiftool -ImageDescription file.JPG` shows `OLYMPUS DIGITAL CAMERA`. Pass = equals the model's stock result.
3. Any later build that uses harness numbers: normal gates (`docs/camera-checklist.md` rows 1-13, `tools/photo_check.py` on the shots, stock restoration).

## 8. Rollback

Delete `emulator/ep1/` (and the optional pytest wrapper). Nothing is flashed, nothing in `builds/`, `firmware/` or `build/` was written. The three old scripts stay until the ports match.

## 9. Decide before build

| # | Question | Default if the owner does not answer |
|---|---|---|
| D1 | **L3: a full E-P1 boot lab?** Probe (section 2.2) shows it needs a flash-controller stand-in, MMIO list, key pins, timers and kernel idle addresses, more than the E-P3 port (27 of 65 lab addresses have no pair, section 2.2) and no camera log to compare against | **No-go for now.** Revisit when an install-flow question needs it (way-back on E-P1 is the only one in TODO line 36). Stop rule: if the flash stand-in does not get past 0x6F19B539 in one session, record the no-go in NOTES |
| D2 | Where do the cases live: `emulator/ep1/cases/` (this spec) or next to each feature's research folder | `emulator/ep1/`, so one gate runs them all |
| D3 | Add the node tests to `tools/release_check.py` (needs `build/node` and the stock BIN, so skipped without them) | add as a skipped-when-absent row |
| D4 | Mutation tool for JS: StrykerJS (needs a network install) vs the stage-0 text mutator | StrykerJS, say plainly if it cannot be installed |
| D5 | Support only the `dd` 7-byte call form for fakes (all stock callers seen use it) or also `cb` / `calls` | `dd` only; add the others when a spec needs a fake called that way |
| D6 | `undecoded` behaviour of the core (U): measure in M0 what happens on an AM33 opcode the core lacks; if it neither faults nor logs, add a decode sweep that runs `insnLength` over each case's executed range | measure first |
| D7 | Cache model: none. Is a "stale instruction cache" check wanted for patches that write code through 0xAF? It needs a camera answer (NOTES line 302 U), not an emulator | no model; keep the existing camera step |
| D8 | ISA coverage sweep: decode every instruction start of b0 and report opcodes the core cannot decode (can be done offline, once) | do it in M0, publish the count in NOTES |
| D9 | PL-03 (#85) and ST-10: #85 gives address maps for E-P2 and says its `fw_api.toml` rows exist per body; the harness reads addresses from each case file, so an E-P2 run needs only a different b0 and case set. ST-10 has no issue title in the repo's list | E-P1 only; note the E-P2 reuse path in the suite README |

## 10. Proposed `docs/specs/README.md` additions (the coordinator edits the README; this file does not)

Clash index:

- **Host harness (#97, `issue-97-emulator-harness.md`):** host-only, no camera byte, no claimed range. Its scratch RAM (0x60200000-0x6031FFFF and alias) is an emulator address and is **not** camera free space; no spec may cite it. Fixtures live in `emulator/ep1/cases/`; per-spec "simulator" and "emulator" test lists (#86-#88, #90, #91, #95, #87) should use `emulator/ep1/` for runs of the real stock routine and `mn10300-elf-run` (#84) for new C / asm. Fakes of stock functions use the 7-byte `dd` call form only; a spec that hooks a stock call through another form says so.

Claimed free space: add one row:

| Range | Spec |
|---|---|
| none (host-only: `emulator/ep1/`; the harness's scratch RAM 0x60200000-0x6031FFFF exists only in the emulator) | #97 emulator / call harness |

Free-space check done for this spec: every row of the README table above and every spec file in `docs/specs/` read on 2026-12-08 (`git pull` first). No camera range is needed, so no clash with 0x6F1B5F00, 0x6F334200, 0x6F336E00 or the 0x6F33xxxx pockets. Block 0 is mapped whole in the harness (0x6F191420-0x6F6B13E0), so every claimed range, including #83's 0x6F5CC830-0x6F625200, is inside it and runs in L2 when built. No element id, setting id or Fn value is used.

## 11. Slices and effort

| Slice | What | Effort |
|---|---|---|
| M0 | `machine`, `call`, `fakes`, `writes`, `HarnessError`, U1-U7; pin the hook semantics (3.6), the `undecoded` behaviour (D6) and the ISA sweep (D8) | S |
| M1 | port `emu_serialiser.mjs` and `emu_desc.mjs` to suites; U9; C1, C3 | S |
| M2 | `cover.mjs`, CLI, `LIMITS` text, NOTES.md and `TODO.md` line 89 updated, optional release_check row | S |
| M3 | per-feature suites as their specs are built (#87, #88, #91 W1-W4, #57 / #58 / #65, #46 / #47) | S each |
| M4 (D1) | E-P1 boot lab | L, not recommended now |

Total for this issue (M0-M2): **M**.
