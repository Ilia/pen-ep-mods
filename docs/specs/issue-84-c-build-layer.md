# Spec: issue #84 (PL-02), the shared C build layer for in-firmware features: `sdk/`, build spec `e-p1-v26-sdk0`

Issue: https://github.com/Ilia/pen-ep-mods/issues/84 (PL-02 "Shared C plugin SDK", P2). Date 2026-12-08. Static research; nothing built, flashed or committed (one reproduction build ran in a scratch dir, section 2.1).
Labels: **V** read from bytes or run (address or command given), **I** inferred, **U** needs a camera measurement or a decision.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Stock = `firmware/OLY_E_068_1402_0000_0000.BIN`, block 0 unpacked in `build/OLY_E_068_1402_0000_0000/b0.bin`.

**Framing (owner, 2026-12-07; #83 spec, "Framing").** Features are built into the firmware. There are no runtime plugins in 2.x. So #84 is **not** a plugin ABI with capability negotiation and a lifecycle. It is the **shared C build layer** that our in-firmware features already use through `research_notes/E-P1 2.6 stage 0/` (camera-passed as `e-p1-v26-s0`), made reusable: one toolchain recipe, one stock-function table, one link layout, one builder, one test harness. The 2.6 overlay features #41, #42, #49 and #17 (and #46, #47, #48, #50-#53, #67, #81, #82, #117) all say "start from the s0 build, copy it to a new folder". Without #84 each makes its own fork of `build_s0.py`, `fw.S`, `s0.ld` and `entry.S`, and they all write the same 843-byte `.text` op at 0x6F334200. `tools/merge_specs.py` cannot merge two such forks (overlapping different ops, refused).

## 1. Goal and acceptance

From the issue (PL-02-AT1..AT4) mapped to the in-firmware reading:

| ID | Issue wording | Pass if (this spec) |
|---|---|---|
| AT1 | build and inspect the example binary, verify calling convention and stack, reject an incompatible ABI; canary init/deinit and disabled boot leave stock intact | The SDK rebuilds `e-p1-v26-s0` **byte for byte** (sha256 `ed100c41c38efd3d96bccc6136d2e7ccbb5c721135d5b03af452bcff3aa7601f`, host only). The builder refuses a wrong stock sha, a wrong compiler version or flag set, a thunk whose callers disagree with the table, a section outside its region, a `.bss`. The simulator suite passes (registers and sp preserved across every thunk and entry). Camera: `e-p1-v26-sdk0` shows BODY 2.6 and passes stage-0 checks 1-7. "Disabled boot" = a build without the feature, which is the pinned stock-plus-v25 bytes (no runtime switch exists or is needed) |
| AT2 | invalid input, no partial state, no hang | Builder refuses (exit 1, writes nothing in `builds/`) on every violation in the AT1 list; a stale `.su`, a relative scratch path and a missing tool are errors, not crashes (section 6, T9) |
| AT3 | regression | `docs/camera-checklist.md` rows 1-13 and s0 README section 5 checks 1-7 on `e-p1-v26-sdk0`; `tools/photo_check.py` 0 errors on the shots taken (no change expected: the plane is a display layer, I) |
| AT4 | evidence | stock sha, SDK version, compiler version, API-table hash and every `.text`/`.data` size printed by the builder and recorded in `sdk/README.md` and `bodies/e-p1/NOTES.md` |

Non-goals (skipped, add only if the owner reverses the no-plugin rule): runtime capability negotiation, plugin lifecycle callbacks, error-code ABI, loader, relocation, an exported-function table for third parties (#83 section 2.5 names that as a #84+ question; it stays one). Also not here: the feature code of #41/#42/#49/#17, E-P2/E-P3, a second toolchain.

## 2. Facts

### 2.1 What exists (all V unless marked)

| Fact | Where | Label |
|---|---|---|
| Toolchain in `build/toolchain/bin` (git-ignored): `mn10300-elf-gcc` **16.2.0**, `as`/`ld`/`objdump`/`objcopy`/`size` **binutils 2.43.1**, `mn10300-elf-run` (GDB 17.2 simulator, assertion patched out) | `ls build/toolchain/bin`; recipes `tools/toolchain/build-gcc.sh` (sha256 e6738e29...c3, about 3.5 GB scratch, 15-30 min), `build-ld.sh` (sha256 13f74202...2dfd), `build-sim.sh` (sha256 1c036c0d...3228c) | V (installed today) |
| Flags: `-Os -ffreestanding -mno-mult-bug -fno-common -ffunction-sections -fdata-sections -fno-zero-initialized-in-bss -fstack-usage`; base MN10300, **never `-mam33`/`-mam33-2`, never `-mrelax`**; link `--gc-sections`, `.bss` forbidden | `build_s0.py` `CFLAGS`; s0 README section 1 | V (flags). Base ISA: I from the decode counts in `E-P1 E-P2 fovea port/README.md`; `-mam33` was **not** tried on the camera. It only changes code shape (`mov_mov` pairs appear in `-mam33` output, V this session) |
| Reproduction: `python3 -I s0copy/build_s0.py <absolute scratch>` on a copy of the stage-0 folder gives 195 ops, `.text` 843 B (0x34B), `.data` 2 B, `.startup` 23 B, `.lvhook` 9 B, and **sha256 ed100c41...7601f = the pinned camera-passed `e-p1-v26-s0`; all 195 ops identical to `builds/e-p1-v26-s0.json`** | run 2026-12-08 in the scratchpad | V |
| `build_s0.py` fails with a relative scratch path (it runs gcc with `cwd=src`) and writes `src/s0.su` into the repo for a moment | run 2026-12-08 | V (bug, fix in the SDK builder) |
| One ELF to ops: `tools/elf_ops.py` (`to_ops`: one op per allocated PROGBITS section, `expect` = stock bytes, addresses 0x6F../0xAF.. are one RAM). mutmut 112/118, survivors equivalent | s0 README | V |
| Simulator suite `test/run.sh <scratch>` with `fake.S` (fakes entered the stock way, clobber d2/d3/a2/a3, leave with the matching `ret [regs],N`), `harness.c`, `crt0.S`, `test.ld`; exit 0 = pass | `research_notes/E-P1 2.6 stage 0/test/` | V |
| The only camera-passed C: stage 0 (`s0.c` 78 lines; canary with multiply and `divu`, `.data` write-back, "2.6" text). BODY 2.6 and all checks passed 2026-12-07 | `bodies/e-p1/NOTES.md` line 370 | V camera |
| Hand-assembled code is built three ways today: (a) `as` + `objcopy` + a per-folder `fix*.py` for rel32 (SD loader `fix5.py`/`fix6.py`, Fn film looks, aspect builders); (b) `as` + `ld` with a script (screen aids `sa.ld` at 0x6F1B5F00 length 0xDF0; stage 0 `s0.ld`); (c) C through (b). Only (c) and the screen-aids (b) use `elf_ops.py` | `research_notes/*/` | V |
| Merge tool: `tools/merge_specs.py` (three-way against a base spec, refuses overlapping different ops, `--take SPEC`). Untracked at the time of writing, used for `builds/e-p1-v26-rc1.json` | `tools/merge_specs.py` | V |
| `tomllib` is in the host python (3.15); `mutmut` runs in the `uv` 3.12 env of `tools/pyproject.toml`; `lizard` is **not** installed, `gcov` is | this session | V |

### 2.2 Calling conventions: GCC port vs stock (V this session, compiled with the installed gcc)

| Item | Stock firmware (hand code, `call F,[regs],N`) | GCC `mn10300-elf` 16.2.0 (base MN10300) |
|---|---|---|
| Call | `call F,[regs],N`: return address stored at **(0,sp) without moving sp**, regs pushed below it, sp drops N; `ret [regs],N` undoes it; `rets` jumps to (0,sp); `retf` jumps to MDR | `call f,[],0` and `rets` (leaf) or `ret [],N` (V: `_callit` compiled to `call _g,[],0 ... ret [],28`). GCC owns a free word at (0,sp) |
| Argument registers | d0, d1 (integers), a0, a1 (pointers), more at (4,sp)... (file-api.md) | **only d0, d1**, pointers included. Argument 3 and up at (12,sp), (16,sp), (20,sp) of the callee (V: `many()` reads `(12,sp)`, `(16,sp)`, `(20,sp)`). (4,sp) and (8,sp) are the caller's spill slots for d0 and d1 |
| Result | d0 (some return a pointer in d0, some in a0, per function) | d0 for integers; **a0 for pointers** (V: `retptr` is `mov d0,a0; rets`); 64-bit in d0:d1 (V: `ret64` clears d1); struct by hidden pointer in d0, returned in a0 |
| Callee-saved | d2, d3, a2, a3 (what `[regs]` lists) | d2, d3, a2, a3 (V: `movm [d2],(sp)` / `ret [d2],4`). **d0, d1, a0, a1 and MDR are scratch** (V: divide uses MDR) |
| Spill trap | n/a | GCC may spill d0/d1 into the caller's (4,sp) and (8,sp). A C function entered from a hook inside a stock frame must be `void f(void)`/`int f(void)`, or the hook reserves 12 B with `add -12,sp`. Found by the Opus check of stage 0 (s0 README, discrepancy 4) |
| `call` register list | each stock function has **one** list and frame, the same at all its callers (V, section 2.4: every one of 24 checked functions has a single `(regs,frame)` over 4 to 2,767 callers) | none: C code calls through a **thunk** that makes the stock call with that function's own list and frame |
| Integer ops the compiler emits | n/a | `mul`, `div`/`divu` (MDR), `-mno-mult-bug`; 64-bit divide or `memcpy` would call libgcc or libc, **neither is linked** (`-ffreestanding`, no `-lgcc`): link fails loud, `rt/` supplies `memcpy`, `memset`, `memcmp`, `strlen` |
| Stack | task stacks are fixed at creation: mov task **2,368 B** (V, task created at 0x6F1BB27D with entry 0x6F52F9A3, s0 README verification); deepest s0 path about 390 B | `-fstack-usage` gives per-function bytes (s0 `tick` 40 B + 4 B slot) |

### 2.3 Free space the layer needs (read from `docs/specs/README.md` and every spec, 2026-12-08)

| Fact | Evidence | Label |
|---|---|---|
| The shared C image (s0 + #49 + #50 + #51 + #17 + #42 + #53 + the #46/#47 text widgets) is linked as **one** `.text` from 0x6F334200. #49 and #48 assert **0x1000** (end 0x6F335200); #53 asks 0x1400 (inside, 0x6F335400-0x6F3355FF); #51 0x1200; #50 +256 B. Estimated sum: s0 843 B + #49 about 2.2 KB + #17 about 2.2 KB + #42 about 0.5-1 KB + #53 512 B + #47 about 300 B + #50/#51 about 400 B = **6.5-7.5 KB**, more than 0x1000 | specs #49 s.5, #48 s.5, #53 s.5, #17 3.2, #42 4.3 | I (sizes are the specs' own estimates) |
| Claimed neighbours: #48 0x6F336000-0x6F3361FF; #46 0x6F336800-0x6F336BFF; #74 0x6F337000-0x6F3371FF; #82 0x6F337200-0x6F3375BF; #67 0x6F338000-0x6F3397FF; #36 0x6F339800-0x6F339DFF | README table | V |
| **Unclaimed and all 0xFF in stock (read now from b0.bin):** 0x6F334200-0x6F335FFF (7,680 B, includes everything the shared image needs), 0x6F336200-0x6F3367FF (1,536 B), 0x6F336C00-0x6F336FFF (1,024 B), 0x6F337600-0x6F337FFF (2,560 B), 0x6F339E00-0x6F339FFF (512 B, the RAM window) | `b0.bin` scan | V |
| RAM windows in the same reset-copied run (written through 0xAF..): claimed 0xAF339E60-0xAF339E7F (#52), 0xAF339E80-0xAF339E8F (#53), 0xAF339FC0-0xAF339FFF (#46). **Free: 0xAF339E00-0xAF339E5F (96 B) and 0xAF339E90-0xAF339FBF (304 B)**. Wanted by the shared image: #49 16 B, #42 80 B, #51 probe 44 B, #17 1 B, #53 16 B = about 160 B, over the 96 B that #49/#42/#48 all point at. Only 2 B of this run (0xAF339E00-01) has been proven writable on the camera | specs #49 3.1, #42 4.3, #51 s.5, #53 s.5 | V (map), U (writability beyond 2 B) |
| `.data` is initialised from the image (stock fill is 0xFF, so every variable has an explicit initial value) and **resets at every power-up**: no persistence from this layer (FR2: no new setting) | s0 README section 2 | V |

### 2.4 Stock-function header: what is identified and checked (V this session)

I scanned all of stock block 0 for `cd rel16` and `dd rel32` calls to each address and read the register list and frame operand. Every function below has **one** `(regs,frame)` at all its callers, so a thunk can copy it exactly. Entry bytes are the first 10 bytes at the address. "Spec" is the document that identified the meaning; "camera" = used in a camera-passed build.

| C name | Address | Call form (callers) | Entry bytes | Meaning (source) | Status |
|---|---|---|---|---|---|
| `fw_plane_clear(id, colour)` | 0x6F52F2C5 | `[d2,d3,a2,a3],68` (1) | f1d6f89b24431c861cdd | draw with 0 boxes = clear plane (overlay.md) | in s0, camera |
| `fw_plane_show(kind, id)` | 0x6F520F17 | `[d2,d3,a2],16` (3) | f1e68308178ccdae1180 | kind 2 show, 4 hide | in s0, camera |
| `fw_plane_gate()` | 0x6F5220CB | `[d2],8` (1) | 08cd9cee000014a005c8 | 0 = display state 5/6 | in s0, camera |
| `fw_display_lcd()` | 0x6F5342AD | `[],0` (6), leaf `retf` | fca941d4256000a501c8 | 0 = LCD | in s0, camera |
| `fw_get(prm)` | 0x6F1C0401 | `[d2,d3],12` (1,398), a0 0, d1 0 | 8782b000c9121ccd5ff7 | settings getter | in s0, camera |
| `fw_set(prm, idx, val)` | 0x6F1C044E | `[d2,d3,a2],16` (193) | 968782b000c90f1ccd11 | settings setter (args I, fovea) | new, **frame found now (not in any spec)** |
| `fw_info(id)` | 0x6F34CA1E | `[d2,d3],12` (2,767) | 831f2d7017a7c015a7c1 | INFO/Fn state getter (#51, #53, #71, #79) | spec |
| `fw_key_post(event)` | 0x6F1C201F | `[d2,a2],44` (4) | 82aa00c905dfa02cfca5 | post a key event (#32, #51, #81) | spec |
| `fw_timer(type, ms, cb, arg)` | 0x6F29E528 | `[d2],8` (118) | 081ca8c808a001c80dca | soft timer start (#32, #81); 4 args: needs a pointer-block wrapper | spec |
| `fw_timer_cancel(type, id)` | 0x6F29E549 | `[],4` (62) | 1ca000c808a001c80dca | #32 | spec |
| `fw_defer(fn, arg)` | 0x6F29D48C | `[d2,a2,a3],16` (17) | 80029792dd5f3df0ff00 | run `fn(arg)` in a task (#32, #81) | spec |
| `fw_file(cmd, req)` | 0x6F1BC9E7 | `[d2,d3,a2,a3],76` (342), d0 queue 0x22660EA5 constant | 420493878001dd0248fe | whole-file RPC: cmd 0x72 read (camera), 0x71 write (U, #52) | spec; read in camera |
| `fw_focal_mm(rec)` | 0x6F1E0022 | `[d2,a2,a3],16` (1), a0 = 0x601E9910 | 9300dda5f5feff8008f1 | focal length mm (#47) | spec |
| `fw_dist()` | 0x6F1DB901 | `[],4` (5) | 00ddc73cffff8008b000 | focus distance mm (#46) | spec |
| `fw_lens_rec(n)` | 0x6F1CF5C9 | `[d2],8` (192) | 821eaa02c22588cd1de7 | lens state record, returns a pointer (a0) | spec (fovea) |
| `fw_take_ready()` | 0x6F3CBA53 | `[d2,d3],12` (4) | 0c8022ddc80ff8ffc00c | 1 = not ready (#81) | spec |
| `fw_keepalive()` | 0x6F3B9C79 | `[],4` (3) | dd505ff9ff0004fccc60 | restart sleep timer (#81) | spec |
| `fw_buf_addr(id)` | 0x6F200057 | `[d2,d3],20` (116) | 831f2eff00f20e2aff8c | buffer id to address (overlay.md) | spec |
| `fw_fn_code(...)` | 0x6F361C5E | `[d2],8` (16) | cd4100e00c1cddbaadfe | Fn code lookup (args I, #32) | spec, args **U** |
| `fw_task_create(...)` | 0x6F1BBAB0 | `[d2,d3,a2,a3],52` (83) | 4704460893f1e20c8c08 | file-api.md | spec; not for C use yet |
| `fw_stepper(item)` | 0x6F394534 | `[d2,d3,a2,a3],92` (33) | 831f8c850224d007cd11 | menu stepper, 128 = greyed (#31) | spec |
| `fw_lens_drive(...)` | 0x6F264409 | `[],108` (16) | 3c20083d5104f89704fc | lens drive wrappers (#82) | spec |

Not callable from C, listed so nobody thunks them: 0x6F1E0CD1 battery A/D read (blocks on a flag, #42), 0x6F3C4B9C take function (blocks in the trig loop until the shot ends, #81), 0x6F354310 shutter poll (a hook site, #81), 0x6F1E0FA5 battery check (hook site, #42), 0x6F567151 EXIF serialiser (hook site, #67-#70). `0x6F1B2200` (`fw_mode`, route A getter, #17) is a **v25 stub**, not stock: 0 stock callers, so no caller check; the builder instead asserts the 14 stub bytes against the v25 op.
Data cells the specs share (addresses from the specs, read by C as `RB`/`RW`): 0x6025D328 mov time-out (60 = live view), 0x601F79AD live view flag, 0x601F79A5 MF, 0x60266769 face-plane owner, 0x6025B909 plane shown kind, 0x6025D1CC palette, 0x6025D664 live-view buffer index, 0x601E754E lens present, 0x601F349E battery level, 0x601F3324 focal now, 0x601E7EA0 lens record, 0x601E5CE0 held-key state. Per-cell checks stay in their own specs (V there); the table copies them with the spec number.

## 3. Design

### 3.1 Layout (decide D1: top-level `sdk/`; the stage-0 folder stays frozen as the pinned reference)

```
sdk/README.md                 contract, versions, how to add a function / feature / region (about 60 lines)
sdk/fw_api.toml               THE stock table: [[func]] name addr regs frame args ret sig status src; [[data]] name addr width src
sdk/gen_fw.py                 fw_api.toml -> build/sdk/{fw_gen.h, fw_thunks.S, fw_syms.ld, fake_gen.S}; --check = section 2.4 caller scan + sig bytes
sdk/include/fw.h              hand-written: RB/RW/PLANE macros, #include "fw_gen.h", SDK_VERSION
sdk/include/hw.h              -DHOST shim: RB/RW map to an array so pure logic compiles on the host (gcov)
sdk/rt/                       memcpy, memset, memcmp, strlen (C, no libc)
sdk/hook/entry.S              s0_startup, s0_lv (the chain), HOOK_ENTER / HOOK_LEAVE macros (12 B reserve)
sdk/hook/tick.c               sdk_pre(): runs the registered pre-ticks; SDK_PRE_TICK(fn) puts a pointer in section .sdk_tick
sdk/layout.toml               regions: machine form of the README "Claimed free space" rows the builder may write, plus KEEP_OUT
sdk/gen_ld.py                 layout.toml + a spec's unit list -> link script with ASSERTs
sdk/features/<name>/          *.c, *.S, feature.toml (unit, region, hooks, exports, ram bytes)
sdk/specs/<spec>.toml         build spec recipe: base json, replaced ops, feature list, output name
sdk/build.py <spec>           compile, link, elf_ops, merge, prove (generalised build_s0.py); never writes builds/ unless --write-spec
sdk/test/                     harness.c, crt0.S, run.py (simulator), one test_*.py per python module
sdk/tools/cmut.py             C text mutator + simulator/host runner (the s0 throwaway, committed)
```
`fw_api.toml` replaces the five hand-written thunks of `fw.S`, the `FW_*` lines of `s0.ld`, the `fw.h` prototypes and the `FW_*` labels of `fake.S`: one row, four generated artefacts, so a prototype, a thunk and a fake cannot disagree. Every other spec's own thunk lines (#32, #46, #47, #51, #53, #67, #81, #82, #117...) become rows in this table.

### 3.2 Thunk rules (generated, V against s0 `fw.S`)

1. `add -4,sp` (own free word), move C d0/d1 into the stock registers the row names (`mov d0,a0`, ...), constants (`clr d1`, `mov 0,a0`, queue id), `call F,[regs],N` with the row's list and frame, `add 4,sp`, `rets`.
2. At most **two C arguments** (d0, d1). A stock function that takes more gets a row with `args = "block"`: C passes one pointer to a struct, the thunk loads the registers from it (as the file RPC already uses a 48-byte request). Decide D4.
3. `ret = "ptr"` and the stock result is in d0: the thunk ends with `mov d0,a0` (GCC reads pointers from a0, V section 2.2). Without it a C caller reads a stale a0.
4. Leaf `retf` functions (`fw_display_lcd`) are still called with `call`; the call sets MDR.
5. `status` = `camera` | `spec` | `probe`; a `probe` row may only be used by a build whose spec says it is a diagnostic.

### 3.3 Linker and hooks

- One link per build spec. All C features of the spec go into **one** `.text` in region `core` (so the single op at 0x6F334200 that merge_specs cannot merge exists exactly once). Asm satellites that own a claimed range (sa body at 0x6F1B5F00, #46's `dist_mm` at 0x6F336800, #67's entry table at 0x6F338000, #47's table at 0x6F33E200) are separate units with their own region and an exported symbol list; the generated `sdk_syms.ld` gives other units those symbols, so no feature ever hard-codes another feature's address. A fixed entry address is an `ASSERT(ADDR(.sec) == 0x...)`.
- `core` = **0x6F334200-0x6F335FFF** (7,680 B), `core_cold` = **0x6F336200-0x6F3367FF** (1,536 B; `.rodata`, fonts, rarely used text, via `-ffunction-sections` plus a name prefix), `data_a` = 0xAF339E00-0xAF339E5F, `data_b` = 0xAF339E90-0xAF339FBF. Assert: `.bss` empty, `.text` fits, hook sizes fixed (`.lvhook` 9 B, `.startup` <= 0x20 B).
- **Tick registry.** Today every feature that must run each live-view pass edits `s0_lv` (#46 `dist_probe`, #82 `fb_probe`/`fb_tick`, #117 `ring_probe`/`ring_tick`, #67 `lens_tick`, #49 `ov_post`). Instead `s0_lv` calls `_sdk_pre` once (`void f(void)`, satisfies the spill rule), which walks a linker-sorted table of `void fn(void)` pointers (`.sdk_tick.NN_name`), then calls the one **owner** `s0_tick` (returns 1 = owns the plane, skip peaking), as in s0 today. Cost per pass: a loop over the table, about 6 B per feature (I). Decide D3.
- Hooks stay hand-written `jmp` stubs per spec with the sizes the specs already fix; the SDK only provides the macros and the symbol.
- Start-up: `s0_startup` calls `_sdk_init` (canary first, then each `SDK_INIT(fn)` entry, none by default).

### 3.4 Test layer

- **Simulator** (V pattern): the real C and thunks linked with fakes that are generated from `fw_api.toml` (each fake enters the stock way, clobbers d2/d3/a2/a3, logs arguments, returns a scripted value, leaves with the matching `ret [regs],N`). One generic check set for every row: registers and sp preserved, arguments reach the stock registers, pointer results arrive in a0 and d0. Per-feature checks go in `sdk/features/<name>/test_*.c`.
- **Host** (`-DHOST`): pure logic (`batt_pct`, DoF maths, text layout, name parsing) compiles with the host `cc -m64` against `hw.h`, gives line and branch coverage with `gcov`, and complexity with a small `ast`-free counter (`lizard` is not installed; D5). The simulator stays the ABI authority; the host build is only for coverage numbers (I: 32-bit `int` assumptions are rejected with `_Static_assert(sizeof(int)==4)`).
- **Builder tests** (pytest, `sdk/test/`): see section 6.

## 4. Patch sites (firmware bytes)

The layer changes **no bytes of its own**. `e-p1-v26-sdk0` has the same four site types as `e-p1-v26-s0` (V, ops read from `builds/e-p1-v26-s0.json`); stock bytes are the `expect`.

| # | Address | Block-0 offset | Stock | New | Size |
|---|---|---|---|---|---|
| 1 | 0x6F1B1A00 start-up stub (v25 wrote 18 B, stage 0 replaces v25's op) | 0x205E0 | ff x 23 | s0: `dd7a2818000000fc8273da36afdd21ed36000004df0004` (23 B); sdk0: `s0_startup` with `call _sdk_init` in place of `call _s0_canary` | 23 B, limit 0x20 |
| 2 | 0x6F52FB4E mov-task wait wrapper | 0x39E72E | `3e5298fccc61d8d70a` | `dcb246e0ffcbcbcbcb` (`jmp 0x6F334200`, 4 nop), unchanged | 9 B |
| 3 | 0x6F334200 `.text` | 0x1A2DE0 | 0xFF | linked image, `s0_lv` first (`.text.entry`) | <= 7,680 B (assert) |
| 4 | 0x6F336200 `.text.cold` / `.rodata` | 0x1A4DE0 | 0xFF | linked, optional | <= 1,536 B |
| 5 | 0xAF339E00-0xAF339E5F and 0xAF339E90-0xAF339FBF `.data` | 0x1A89E0, 0x1A8A70 | 0xFF | initial values | <= 96 B + 320 B |
| 6 | v25 ops 0x205E0 and 0x39E72E | | | replaced (stage 0 does the same: `REPLACED`) | |

Order of builds: **S1** reproduces s0 (no new spec file); **S2** `e-p1-v26-sdk0` adds the tick registry, the generated thunks, the two RAM windows and an extended canary (section 7, C1). Neither is merged with another spec until each passes alone.

New settings, menu rows, texts, element ids, Fn values: **none**.

## 5. Build spec and builder

| Item | Value |
|---|---|
| New specs | `builds/e-p1-v26-sdk0.json` (camera candidate, written by the coordinator, unpinned until the camera passes). Later consumers: `e-p1-v26-ov` (#49, #50, #51, #17, #42, #53 as one image) etc., each a new file. **Never edit `e-p1-v26-s0.json` or any pinned spec** |
| Starts from | `builds/e-p1-v26-s0.json` (195 ops) and `research_notes/E-P1 2.6 stage 0/{src,test}` (copied, not edited, into `sdk/features/canary/` and `sdk/hook/`) |
| Replaces | the same two v25 ops as stage 0 (`REPLACED = {0x205E0, 0x39E72E}`), nothing else |
| Builder | `sdk/build.py` = `build_s0.py` with: absolute scratch path required and a no-write-in-repo build (`-fstack-usage` output to the scratch dir, not `src/`); regions from `layout.toml` (the `FREE`, `HOOKS`, `KEEP_OUT` constants of `build_s0.py` move there); the 0xFF-in-stock-and-base check, reference scan (`refs`) and replay-bytes check kept; SDK version, gcc `--version`, flag string and API-table hash printed and checked against `sdk/VERSIONS`; `gen_fw.py --check` run first |
| Deps | none at run time. Consumers: #49 first (it is the compositor the others plug into), then #17, #42, #41 (C parts only), #53, #46, #47; asm-only stubs (#76-#80, #28, #32...) may stay as they are |

## 6. Unit tests, mutation and CRAP

| # | Test (pytest, `sdk/test/`) | Kills |
|---|---|---|
| T1 | `gen_fw.py` on a 3-row fixture table: golden thunk text for an int, a pointer-result, a `block` and a `retf` row; header prototypes; syms | wrong register move, missing `mov d0,a0`, wrong frame |
| T2 | table validation: duplicate name or address, bad `regs`, frame not a multiple of 4, `args > 2` without `block`, `status=probe` in a non-diagnostic spec | silent bad rows |
| T3 | `--check` against a synthetic block with callers that agree, disagree, and zero callers (v25 stub rows) | scan off-by-one (`cd` 5 B vs `dd` 7 B), regs mask decode |
| T4 | `--check` on the real `b0.bin` for the section 2.4 rows (skipped if `build/` is absent) | table drift |
| T5 | `gen_ld.py`: overlapping regions, a unit outside every region, a `KEEP_OUT` overlap, `.bss`, fixed-entry ASSERT text | layout holes |
| T6 | `build.py` on a tiny C feature in a tmp scratch: op count, `expect` = stock, no op in KEEP_OUT, refuses non-0xFF stock, refuses a second op over the same bytes | merge collisions |
| T7 | **reproduction gate**: SDK build of the canary + demo feature equals `builds/e-p1-v26-s0.json` (195 ops, sha256 above). Skipped without the toolchain, required in CI of the release gate | any regression of the layer |
| T8 | tick registry in the simulator: order by name, zero entries, one entry that clobbers d0/d1, owner return value reaches `s0_lv` | spill trap, ordering |
| T9 | builder refuses: relative scratch path, wrong gcc version, missing `.su`, stale ELF, wrong stock sha, `.bss` | silent success |
| T10 | simulator generic check set over every row of the real table | thunk register and sp bugs |

Expectations (report real numbers when built): builder Python files (`gen_fw.py`, `gen_ld.py`, `build.py`) added to `tools/pyproject.toml` `source_paths` and `test_selection`; mutmut score target **>= 95%**, every survivor named as equivalent (formats, `indent=`, message strings) or answered with a test. C: `sdk/tools/cmut.py` (operators, constants, branch senses, deleted statements) over `rt/`, `hook/tick.c`, each feature, run against the simulator suite and the host build; s0's own baseline is 85/93 with 8 documented equivalents, so the target is **all non-equivalent killed**. CRAP threshold 30: Python from coverage.py branch coverage plus radon (as the other builders); C from `gcov` branch coverage on the host build plus a per-function complexity count. Known weight: `s0_tick` is about 18 (s0 README), so #17 and #49 must split it (specs #17 3, #42 note) before they pass 30. The layer's own functions are small (`sdk_pre` complexity 2, thunks 1); `build.py` `main` must be split like `build_s0.py` `main` (about 20).

## 7. Camera checklist (first flash: stock or v25, as always; one change per flash)

C1 is the only new risk. S1 (host reproduction) needs no flash.

| # | Step | Pass |
|---|---|---|
| C1 | Flash `e-p1-v26-sdk0`. FIRMWARE: BODY. The extended canary writes one byte in each RAM window (0xAF339E01 as now, 0xAF339E5F, 0xAF339E90, 0xAF339FBF), reads them back, runs one registered tick and one init entry | **BODY 2.6**. 2.5 = the stub did not write, 2.? = a RAM window or a table failed to hold writes (U: windows beyond 0xAF339E01 are untested), hang = see rollback |
| C2 | Live view in P, A, S, M, ART 1-6, iAUTO: "2.6" at the left edge as in s0 (the demo feature) | same pixels and position as `e-p1-v26-s0` (compare a screen photo); no change in live-view cadence by eye |
| C3 | MF with PEAKING off and on; face detection on and off | text and peaking exactly as s0 checks 3-4 |
| C4 | MENU, playback, Live Control, half-press, photo, burst, sleep and wake | no text over menus, no hang, photo saved; `tools/photo_check.py` on the new files: 0 errors |
| C5 | Movie, magnify x7/x10, HDMI | no hang, no text in the movie |
| C6 | Stack: with GCC's `-fcallgraph-info=su` (V: writes a `.ci` file with this gcc) the builder prints the deepest C path (s0: about 390 B including the stock show path); run C2-C5 with the most nested feature set | no hang; U: stacks of the UI and file tasks, which only matter for features that call C from key or timer hooks (not this build) |
| C7 | Recovery: hold OK at power-on with the card; updater runs | pass |

Regression: `docs/camera-checklist.md` rows 1-13, s0 README section 5 checks 1-7, `e-p1-v26-s0` behaviour identical.

## 8. Rollback

Flash `builds/e-p1-v26-s0.json` output or `e-p1-v25` (both pinned) with the card update; hold OK at power-on if the body does not start (the start-up stub sits after the update decision, V s0 README section 3). No setting, text or menu data is changed by this layer, so no stored state needs restoring.

## 9. Decide before build

| ID | Decision | Default if the owner does not answer |
|---|---|---|
| D1 | Folder: top-level `sdk/` or `tools/sdk/` | `sdk/` (firmware code, not host tooling) |
| D2 | Extend the shared `.text` assert from 0x1000 to 0x1E00 (end 0x6F335FFF) and claim `core_cold` 0x6F336200-0x6F3367FF. #49, #48, #50, #51, #53 text says 0x1000/0x1200/0x1400 | yes; the README rows are the proposal in section 10; #53's 0x6F335400 row becomes "inside core" |
| D3 | Tick registry (`SDK_PRE_TICK`) instead of each feature editing `s0_lv` | registry |
| D4 | More than two C arguments to a stock function: block-pointer thunk (default) or a stack-argument thunk | block pointer |
| D5 | C complexity and coverage: host build plus `gcov` and a counter script, or install `lizard` | host + gcov, no new install |
| D6 | RAM state in the core is linker-placed in `data_a`/`data_b`; specs #49/#50/#51/#42 quote fixed bytes (0xAF339E02, 0xAF339E10-5F, ...). They move to linker symbols | yes. Fixed addresses stay only for satellites that need them (e.g. `ov_user` read by an asm unit uses the exported symbol) |
| D7 | Stack budget per context. Only the mov task is known (2,368 B). UI, file and the 10 ms alarm contexts: task create sites of 0x6F1BBAB0 (83 callers) not read | none: C may run only in the mov task and the start-up task until read (U) |
| D8 | Whether asm-only satellite stubs (#76-#80, #78, #28, #32, #33, #34) adopt `layout.toml` and `elf_ops` (they currently use `as` + `objcopy` + `fix.py`) | later, one at a time; not part of S1/S2 |
| D9 | `-mam33`: never, unless a camera test shows a gain | never |
| D10 | Keep the stage-0 folder untouched as the pinned reference after the port | yes |

## 10. Proposed `docs/specs/README.md` additions (the coordinator edits the README; this file does not)

Clash index:

- **Shared C image (#84):** s0, #49, #50, #51, #17, #42, #53 and the #46/#47 text widgets link as **one** `.text` at 0x6F334200 through `sdk/build.py`; nobody copies `build_s0.py`, `fw.S` or `s0.ld`. The `.text` assert is **0x1E00** (end 0x6F335FFF), not 0x1000/0x1200/0x1400; overflow and read-only data go to 0x6F336200-0x6F3367FF. Stock-function thunks are rows of `sdk/fw_api.toml`, not per-spec `fw.S` lines.
- **`s0_lv` edits (#46, #67, #82, #117, #49):** replaced by registered pre-ticks (`SDK_PRE_TICK`); only the owner tick (`s0_tick` / #49's compositor) keeps its return value. Write no `call _x,[],0` into `entry.S`.
- **RAM window 0xAF339E00-0xAF339E5F is too small for #49 + #42 + #51 (about 140 B):** the shared image also uses 0xAF339E90-0xAF339FBF. Fixed bytes quoted in #49/#50/#51/#42 (0xAF339E02, E10-E5F) become linker symbols; #52 (0xAF339E60-7F), #53's 16 B and #46 (0xAF339FC0-FF) stay where they are.

Claimed free space:

| Range | Spec |
|---|---|
| 0x6F334200-0x6F335FFF (7,680 B, the shared C image; #53's 0x6F335400-0x6F3355FF is inside it), 0x6F336200-0x6F3367FF (1,536 B, `core_cold`), RAM 0xAF339E00-0xAF339E5F and 0xAF339E90-0xAF339FBF (linker-placed) | #84 shared C build layer (`e-p1-v26-sdk0`; used by #17, #42, #49, #50, #51, #53, #46/#47 widgets) |

Everything in 0x6F336C00-0x6F336FFF (1,024 B) and 0x6F337600-0x6F337FFF (2,560 B) stays free.

## 11. Slices and effort

| Slice | Content | Effort | Needs the camera |
|---|---|---|---|
| S1 | `fw_api.toml` + `gen_fw.py` + `gen_ld.py` + `build.py`; reproduction gate T7; T1-T6, T9 | M | no |
| S2 | tick registry, `rt/`, generated fakes (T8, T10), extended canary, `e-p1-v26-sdk0` | M | one flash (C1-C7) |
| S3 | host shim, `cmut.py`, CRAP script | S-M | no |
| S4 | port #49 as the first consumer; then the others in the order their specs are built | per spec | per spec |

Overall **L** (as the roadmap says P1/L for a platform), but S1 alone is M and unblocks the four overlay specs. Dependencies: PL-01 (#83) is **not** needed; PL-03/PL-11/PL-12 of the issue's prerequisites are plugin-side and drop out under the in-firmware framing (I; owner to confirm in the comment).

## Builds: reproduce and rebuild

Checked 2026-12-09 on the Mac mini: the `make.py` and builder commands below were run and gave the sha256 in the table (the stock
files and the toolchain were already in place). The firmware files stay on that machine in `build/<name>/` (git-ignored, never published); the build spec is all that is needed to make one again.

| Build | Build spec | sha256 of `DCOLYMP/E0689999.BIN` | Pinned | State |
|---|---|---|---|---|
| `e-p1-v26-sdk0` | `builds/e-p1-v26-sdk0.json` | `6027e513a29815b30aa173598df7e4d74a3ad25baa7fe481322852d792d04653` | yes | **passed on a camera 2026-12-10** (owner: all steps working; no photos sent); plan `docs/releases/e-p1-v2.7-sdk0-test.md` |
| `e-p1-v26-s0` | `builds/e-p1-v26-s0.json` | `ed100c41c38efd3d96bccc6136d2e7ccbb5c721135d5b03af452bcff3aa7601f` | yes | camera-passed; the build the layer must reproduce |

### 1. Firmware from the build spec

Python 3.9+, macOS or Linux; no compiler.

```sh
python3 -I tools/fetch.py e-p1            # the stock file OLY_E_068_1402_0000_0000.BIN into firmware/, sha256 checked
python3 -I tools/make.py builds/e-p1-v26-sdk0.json builds/e-p1-v26-s0.json
```

`tools/make.py` checks the stock file's sha256 and every `expect` byte, writes `build/<name>/card/DCOLYMP/E0689999.BIN` and prints its
sha256, which must equal the table. For a pinned spec it refuses to write anything else.

### 2. The build spec from its sources

Needs the C toolchain in `build/toolchain` (git-ignored, not in the repository): binutils 2.43.1 `as` / `objdump` for `mn10300-elf` (configure line in the README, "Layout"), then `tools/toolchain/build-ld.sh <scratch>` and `tools/toolchain/build-gcc.sh <scratch>` (GCC 16.2.0, 15-30 min); `tools/toolchain/build-sim.sh <scratch>` only for the simulator tests. `sdk/VERSIONS` pins the versions and flags.

```sh
python3 -I sdk/build.py sdk/specs/sdk0.toml <ABSOLUTE scratch dir>                      # build and prove; writes only in the scratch dir (about 40 s)
python3 -I sdk/build.py sdk/specs/sdk0.toml <ABSOLUTE scratch dir> --write-spec --pin   # the same, and writes builds/e-p1-v26-sdk0.json
python3 -I sdk/build.py sdk/specs/s0-repro.toml <ABSOLUTE scratch dir>                  # reproduction gate: 195 ops, the sha256 of e-p1-v26-s0
```

Sources: the recipe `sdk/specs/sdk0.toml` (units `sdk/hook/entry.S`, `hook/tick.c`, `rt/rt.c`, `rt/text.c`, `features/canary/canary.c`,
`features/demo/demo.c`, thunks generated from `sdk/fw_api.toml`) over the base `builds/e-p1-v25.json` (its ops at 0x205E0 and 0x39E72E
are replaced). The builder prints the sha256 of what the ops build; it must equal the table. `e-p1-v26-s0` itself was written by
`research_notes/E-P1 2.6 stage 0/build_s0.py`; the gate above is the supported way to make it again.
