# #85 Camera-specific firmware adapters (PL-03): implementation spec (research, 2026-12-08)

Static research only. Nothing built, flashed or committed. Labels: **V** read from the bytes (address given), **I** inferred, **U** needs a camera measurement or a decision.
Issue: https://github.com/Ilia/pen-ep-mods/issues/85 (P2, "kept for later"). Base: stock E-P1 fw 1.4 (E068, block 0 base 0x6F191420) and stock E-P2 fw 1.3 (E070, block 0 base 0x6F181420).

**Framing (owner, 2026-12-07):** features are built into each firmware. No runtime plugins in 2.x. So an "adapter" is **not** code that runs on the camera. It is a **build-time per-body table**: for every stock function, data cell and hook site a feature source uses, the E-P1 address and the E-P2 address (plus ids, free space and the expected stock bytes). One feature source, two bodies, one table per body. The issue's wording ("capability flags", "service ownership", "absent service returns unsupported") becomes: a build refuses a feature when the body table lacks a row it needs.

Scratch scripts and raw output of this study: `/private/tmp/claude-501/-Users-ilia-Source-shuttertime-marketing/5869423d-1ecb-4f20-98bf-3f8149e0a18a/scratchpad/research/85/` (`map12.py`, `bycall12.py`, `callers.py`, `idmap.py`, `xmap1270.mjs`, `lookup.py`).

## 1. Goal and acceptance criteria (from the issue, PL-03, reframed)

- FR1: one table per body with exact stock sha256, model bytes, block-0 base, every function / data cell / hook address with the **expected stock bytes**, calling form (`regs`, `frame`), the owning spec of each hook, and a derived "supported features" list. Other bodies live in their own table.
- FR2: no feature is enabled on a body unless every row it needs exists and was checked. E-P1 builds do not change (byte-identical, see AT3).
- FR3: bad input never produces a partial build: wrong stock file, wrong body, drifted bytes, missing row all stop the build with a message.
- AT1 (reframed): the adapter selects only the exact stock image (sha256 + model bytes); the E-P1 table against the E-P2 image fails; a flipped byte at any hook fails `check`; a feature with a missing row is refused with the row names.
- AT2: no partial output: failed `check` or build writes nothing under `builds/` or `build/<name>/`.
- AT3: every pinned E-P1 build (v25, `e-p1-v26-s0` sha `ed100c41...a7601f`, other pinned specs) rebuilds byte for byte after the table exists. The E-P2 canary build passes the camera plan (section 8).
- AT4: evidence: stock and build hashes, the sample-hit table (section 3), tool outputs, camera results. Unrun tests stay open.
- Non-goals: runtime loading, E-P3 / E-PM2 tables (same method, later), movie, new UI, any feature port itself (each feature is its own spec on the E-P2).

## 2. What exists (reuse, do not re-derive)

| Fact | Where | Label |
|---|---|---|
| Both stock files unpack with `tools/oe.py`: block 0 is 5,373,888 B on both; model bytes `0680` (E-P1) / `0700` (E-P2); updater file `DCOLYMP/E0689999.BIN` (E-P1) / `E0709999.BIN` (E-P2); block 3 differs (1,572,800 vs 1,966,016 B) | `tools/oe.py unpack`, `bodies/e-p2/NOTES.md` | V |
| Block-0 offset = address - base (E-P1 0x6F191420, E-P2 0x6F181420) | both `build/OLY_E_0xx/b0.bin` | V |
| E-P2 layout: kernel range 0x6F190000-0x6F371000 copied at reset; seg A 0x6F371000-0x6F4EF77C and seg B 0x6F533000-0x6F6043C0 copied only on the normal path after the update decision (0x6F1ECC51 at 0x6F1BB235). E-P1: kernel 0x6F1A0000-0x6F34A000, seg A 0x6F34A000-0x6F4BE850, seg B 0x6F50C000-0x6F5CC82C | `research_notes/E-P1 E-P2 fovea port/README.md` Q2, #83 s2.1 | V |
| About 35 E-P2 addresses already found and checked (settings getter 0x6F1C1124, EXIF serialiser 0x6F59364C, key post 0x6F1C2CA7, lens getter 0x6F1D07BA, start-up call 0x6F1BB2FB, BODY marker 0x6F395BD8, ...) | fovea-port README Q2 / Q3 tables | V |
| E-P2 "no IBIS" build `e-p2-no-ibis-v14` camera-tested (sha `27200420...627e9c`); **going back to stock never done** | `bodies/e-p2/NOTES.md` test log | V camera |
| Pattern-search tools, E101 -> E085 only: `emulator/findpat.py` (masked-operand run search), `emulator/bycallers.py`, `emulator/xdata.py` (data cells by referencing instructions), `emulator/xlate.mjs` (om-emu `buildMap`, instruction pair map) | `emulator/` | V |
| #84 plans `sdk/fw_api.toml` (one row per stock function: addr, regs, frame, sig, status), `sdk/layout.toml` (free regions), `sdk/gen_fw.py` (rows -> thunks) | `issue-84-c-build-layer.md` s3.1 | I (not built; `sdk/` does not exist yet) |
| About 1,745 distinct stock 0x6F addresses (outside the free pockets) and 144 RAM cells 0x60xxxxxx are quoted in the 2.6 specs | scan of `docs/specs/issue-*.md`, 2026-12-08 | V |

## 3. Method and measured hit rate (V, run 2026-12-08 on the two stock images)

### 3.1 Five ways to place an E-P1 address in the E-P2

| # | Method | Use for | Weak spot |
|---|---|---|---|
| M1 | **Masked-run search.** Disassemble N bytes at the E-P1 address (`mn10300-elf-objdump -m am33-2`), mask operands (16/32-bit immediates, displacements, call targets) as `emulator/findpat.py` does, regex over E-P2 block 0. Accept only exactly one hit; try 24, 60, 120 B | function entries, hook sites that start an instruction run | fails when the E-P2 compiler chose other registers or frame (key post: `ret [d2,a2],44` vs `,40`) |
| M2 | **Callers vote.** Each E-P1 call site (call opcode + 36 B after it, masked) is matched in the E-P2; the unique hits vote for the target | functions with many callers | needs >= 1 paired caller |
| M3 | **Callee / tail anchor.** Match a callee or a short unique tail signature (e.g. `f85326dff030`) that is unique file-wide in both images, then walk back/forward | mid-function hook sites | signature must be unique in both images |
| M4 | **Pair map.** `emulator/xlate.mjs`'s `buildMap` (om-emu `xmap.mjs`) run on E-P1 -> E-P2: 1,403,697 instruction starts paired, **35 s** on this Mac (the E101 -> E085 run is quoted as 7 min) | second opinion for anything; bulk first pass | short generic runs can pair wrongly (sample 9) |
| M5 | **Data cells.** Every E-P1 instruction holding the 32-bit address is matched by M1 (20 B); the E-P2 instruction at the same offset gives the E-P2 immediate; vote. Cross-check: reference counts equal | RAM cells, ROM tables | few refs = few votes |

A result is **accepted** when two methods agree, or one method plus an invariant (caller count within 5 %, same calling form, same entry bytes, same neighbouring constants). Otherwise **U**.

### 3.2 Ten addresses from the 2.6 specs (the sample)

Picked across specs and hook classes after a first pass over 24 entry addresses (3.3); the hard cases were kept in on purpose.

| # | E-P1 address (spec) | E-P2 address | Block-0 offset E-P1 -> E-P2 | Methods | Evidence | Result |
|---|---|---|---|---|---|---|
| 1 | 0x6F34CA1E info getter (#36 / #51 / #30) | **0x6F373A3A** | 0x1BB5FE -> 0x1F261A | M1 (24 B), M4 | callers 2,767 / 2,810; first 10 bytes identical | hit |
| 2 | 0x6F39524F item setter (#30 / #36 / #71) | **0x6F3BDC1D** | 0x203E2F -> 0x23C7FD | M1, M4 | callers 410 / 422 | hit |
| 3 | 0x6F361C5E key to function code (#28 / #29 / #32) | **0x6F389B3C** | 0x1D083E -> 0x20871C | M1, M4 | callers 16 / 16 | hit |
| 4 | 0x6F1E0022 focal length of an electronic lens (#47 / #69 / #74) | **0x6F1E11AA** | 0x4EC02 -> 0x5FD8A | M1, M4 | 1 / 1 caller; E-P2 caller 0x6F1DAE83 is followed by the same `mov 2256,a1` (ctx FocalLength), argument cell 0x601E9910 -> 0x603EA0D4 (4 / 4 refs) | hit |
| 5 | 0x6F3B7A67 Fn release hook site, 5 B `82aa00c832` (#28) | **0x6F3E0CC5** | 0x226647 -> 0x25F8A5 | M1 (8 B), M4 | first 16 bytes identical | hit |
| 6 | 0x6F20B838 fill-end hook, 6 B `f85326dff030` (#76 / #77) | **0x6F20FC83** | 0x7A418 -> 0x8E863 | M3 | M1 fails, M4 unpaired. Tail signature unique in both images; E-P2 site is preceded by a call to the E-P2 getter 0x6F1C1124; enclosing function 0x6F20B3C8 -> 0x6F20F82C by callers (M2) | hit |
| 7 | 0x6F354310 shutter-key poll, 7 B (#81 / #82) | **0x6F37B525** | 0x1C2EF0 -> 0x1FA105 | M2, M4 | M1 fails (a later branch byte differs). 55 / 55 caller votes; callers 287 / 297; the 7 hook bytes `82fccf00000002` identical | hit |
| 8 | 0x6F55AC8B zone builder, hook call 0x6F55AC9C `cd3200f030` (#78) | **0x6F586E41**, call at 0x6F586E52 | 0x3C986B -> 0x405A21 | M3 (callee 0x6F55ACCE -> 0x6F586E84), M4 | callers 3 / 3; the 5 hook bytes are identical, **but the layout moved**: `(140,a2)` -> `(144,a2)`, `(120,a3)` -> `(116,a3)`, `movhu d0,(8,a3)` -> `(6,a3)` | address hit, **stub must be re-derived** |
| 9 | 0x6F52FB4E live-view wait hook (s0 / #17 / #42 / #49 / #67) | **U** | | M4 gives 0x6F55A037; the fovea-port study gives function 0x6F559FF4 (39 / 40) | M1 fails. 0x6F55A037 calls 0x6F56296B with `clr d0`: no load of the timeout cell (E-P1: `mov (0x6025D328),d1`; E-P2 cell 0x60470930 is read at 0x6F559FF7). The two answers differ. 0x6F559FF4 reads the cell but its body has another shape (one wait call, returns); 0x6F55A037 has the same opening three instructions as E-P1 but no cell load | **unresolved (U)** |
| 10 | 0x601E754E lens-present cell, u16 (#46 / #67 / #69 / #70) | **0x603E7D06** | (RAM) | M5 | 39 literal refs on E-P1, 39 on E-P2; lens record 0x601E75A0 <-> 0x603E7D64 (fovea-port) is consistent; `0x601E75AC` -> 0x603E7D70 (2 / 2 refs) | hit |

**Hit rate: 9 of 10 resolved and cross-checked; 1 of 10 unresolved (the one with the most dependents).** The plain masked search (M1, what `findpat.py` does) found only 5 of the 9 code addresses (1-5); the other four needed M2 or M3. One of the nine (8) is an address hit whose function body differs. That is the honest rate of "address found" vs "port done".

### 3.3 Wider tally (same run)

| Set | Result |
|---|---|
| 24 function / hook addresses tried with M1 at 60 B | 16 unique hits; a further one at 24 B; 7 misses (key post 0x6F1C201F, 0x6F3BE890, 0x6F354310, 0x6F55AC8B, 0x6F20B838, 0x6F5631A4 and 0x6F3C6DC7 at 60 B). M2 / M3 / M4 resolved 5 of the 7: 0x6F1C201F -> 0x6F1C2CA7 (equals the fovea-port V value), 0x6F3BE890 -> 0x6F3E7DF0 (callers 4 / 4), 0x6F354310, 0x6F55AC8B, 0x6F20B838. 0x6F3C6DC7 (OK handler hook) matches at 30 B -> 0x6F3F044D (the call operand differs, bytes otherwise equal). 0x6F5631A4 (#116 hook, 0 callers, mid-function): **not found** (U) |
| Known-good checks (fovea-port V values) | 0x6F1C0401 -> 0x6F1C1124, 0x6F567151 -> 0x6F59364C, 0x6F1CF5C9 -> 0x6F1D07BA, 0x6F36DA72 -> 0x6F395BD8: all four reproduced by M1 and M4. Start-up call site 0x6F1BB0EA is unpaired by M4 but known (0x6F1BB2FB, same call shape `dd .. 04`) |
| Data cells (M5) | 0x601E754E -> 0x603E7D06; 0x602090CC -> 0x60415CF8 and 0x601F3324 -> 0x603F3AE8 (both equal fovea-port V); 0x6025D328 -> 0x60470930 (consistent with the E-P2 live-view code; **E-P2 has 4 refs, E-P1 has 7: U**); 0x6025B909 -> 0x6046F5C6 (5 / 5 refs); 0x60266769 -> 0x6046D1C5 (2 votes of 6 refs: **U**) |
| ROM tables (M5) | Fn function table 0x6F3E94B0 -> 0x6F413594 (4 votes of 8), default shooting table 0x6F4B1988 -> 0x6F4E2360, dial list 0x6F4B15C4 -> 0x6F4E1F8C, element list 0x6F4619BA -> 0x6F48F1D2: found, **contents differ (section 4)** |
| Pair map over every address in the specs | of 1,745 distinct stock 0x6F addresses outside the free pockets: 890 (51 %) sit on a paired instruction (code range 0x6F19-0x6F4A: 693 of 1,154; seg B: 194 of 470; ROM data 0x6F4A-0x6F5C: 3 of 121). The rest are data tables (need M5), mid-function addresses (need M3) or range ends |

## 4. What a bare address map does not cover (V unless marked)

1. **Ids are renumbered.** The first column of the Fn function table (value ids): E-P1 `e5 07, a2 00, f6 00, 81 00` (2021, 162, 246, 129) is E-P2 `e5 07, a3 00, f7 00, 82 00`: +1 from about 129 (2000+ unchanged). Dial lookup list 0x6F4B15C4: setting 107 / 111 / 109 / 113 -> 108 / 112 / 110 / 114. Info getter ids at 687 paired call sites (M2 + idmap): 47 of 181 distinct ids unchanged (mostly 1xxx, 3xxx, 4xxx), ids about 129-270 are +1, about 270-430 are +2, **with exceptions** (294 -> 288, 298 -> 292, 10116 -> 10114, 31616 -> 31872) and the 10xxx ids are -1. So a formula is wrong; the id table must be a mapping per id from the tables. **Spec ids quoted for the E-P1 (Fn values 174-177, 2171, settings 387 / 391 / 430, items 65 / 168) are E-P1 numbers.** I (687 sites sampled, not all 2,767).
2. **Element ids** in the menu element list 0x6F4619BA: E-P1 3884, 3885, ... -> E-P2 +96 in the first 12 entries (0xF2C -> 0xF8C, 0xEED -> 0xF4D, 0xF15 -> 0xF75). I (one list).
3. **prm ids (parameter ids) look stable**: the `fc cc <id> 00 00` load counts of 0x80CA (8 / 8), 0xC10A (2 / 2), 0xA03A (5 / 5), 0x9481 (6 / 6), 0x9122 (1 / 1) are equal on both bodies; 0xC021 (37 vs 42) and 0xC011 (26 vs 31) differ by extra uses. I.
4. **Struct offsets move** (sample 8: +4, -4, -2). Any stub that reads a stock struct needs the matched function pair compared instruction by instruction; the porter reads the list of differing displacements.
5. **Calling forms can differ**: key post `[d2,a2],44` -> `[d2,a2],40`; plane draw `[..],68` -> `[..],28`; RPC 0x6F1BC9E7 -> 0x6F1BCBCE (same frame, other body). So `regs` and `frame` are stored **per body**, and every thunk is generated from the body row, never copied.
6. **Kernel layer differs**: task create, sleep, allocator, queue primitives not matched (fovea-port Q2). A feature that only reads state and draws (the 2.6 overlay features) ports with rows; one that creates tasks does not.
7. **Free space differs** (section 6).

## 5. Design

### 5.1 Files (decide D1: keep the data in `bodies/`, let #84's `sdk/` read it)

```
bodies/e-p1/adapter.toml     generated once from the specs and #84's fw_api.toml; hand-reviewed
bodies/e-p2/adapter.toml     new; produced by tools/port_addrs.py, promoted row by row
tools/port_addrs.py          M1-M5 + check (generalises emulator/findpat.py, bycallers.py, xdata.py to any body pair)
tools/port_ids.py            id tables from table walks and paired call sites (the idmap method)
tools/test_port_addrs.py     unit tests (tiny synthetic images + the section 3.2 sample as a fixture)
```
`adapter.toml` (sketch; one block per row, evidence is part of the row):

```
[body]   name="e-p2"  stock="OLY_E_070_1302_0000_0000.BIN"  stock_sha256="c2b0adb1..."  model="0700"  base=0x6F181420
[[func]] name="settings_get"  e-p1={addr=0x6F1C0401, regs="d2,d3", frame=12, sig="..."}  e-p2={addr=0x6F1C1124, regs="d2,d3", frame=12, sig="...", callers=1384, via="M1+M4", status="V"}
[[hook]] name="fn_release"  owner="#28"  e-p1={addr=0x6F3B7A67, expect="82aa00c832"}  e-p2={addr=0x6F3E0CC5, expect="82aa00c832", status="V"}
[[data]] name="lens_present" width=2  e-p1=0x601E754E  e-p2={addr=0x603E7D06, refs=39, via="M5", status="V"}
[[id]]   kind="fn_value"  e-p1=174  e-p2=175
[[region]] name="core"  e-p2={start=0x6F340400, size=0x1E00, kind="code"}
```
A row with no `e-p2` block means "not on this body". A feature's `feature.toml` lists the names it needs; `port_addrs.py check --body e-p2 --feature X` prints the missing names. That is the whole "capability flag".

### 5.2 Rules for feature sources (so one source serves both bodies)

- C and asm refer to stock things **by name** (`fw_get`, `ID_FN_PANEL`, `REG_LENS_PRESENT`); never by address. #84's `fw_api.toml` is the single place for this; #85 adds the second body column. Where a feature quotes an address today (the 2.6 asm satellites), the spec's row moves into `adapter.toml` when that feature is ported, one at a time (as #84 D8).
- Hook stubs that read a stock struct take the offsets from the table (`OFF_ZONE_P`, ...), not literals.
- Menu / element / Fn value ids come from the `[[id]]` rows through the build script, never typed into ops.
- Free space comes from `[[region]]`; no feature hard-codes 0x6F33xxxx.

### 5.3 Check (`port_addrs.py check`)

Per row, on the stock image of the body: (a) bytes at `addr` equal `expect` / `sig`; (b) callers (calls with `cd` / `dd` and the same target) equal the stored count; (c) the `regs,frame` of every caller equal the row; (d) for a hook, no branch targets the bytes the patch overwrites except the entry (as the E-P1 specs already scan); (e) no two rows of two specs own the same hook (service ownership). Exit non-zero on any failure; writes nothing.

## 6. Free space on the E-P2 (separate image; no E-P1 range is claimed by this spec)

Read every file in `docs/specs/` (53 including the README) and README "Claimed free space" first: **every claimed range there is an E-P1 address and means nothing on the E-P2.** The E-P1 pocket 0x6F330F60-0x6F341FFF (69 KB, most claims) is stock code or data on the E-P2.

| E-P2 range | Size | Evidence | Label |
|---|---|---|---|
| 0x6F1B0AD0-0x6F1B832F | 30,816 B | all 0xFF; no `mov imm32` / aligned-word reference (fovea-port); decoded operand refs only at 0x6F1B0B6B, 0x6F1B135A, 0x6F1B135E, 0x6F1B1366, 0x6F1B38E3, 0x6F1B3A57 (sources lie in non-0xFF data decoded as code, I). Clean gaps without any: 0x6F1B136A-0x6F1B38E2, 0x6F1B3A5B-0x6F1B832F (18,645 B) | V static |
| 0x6F338430-0x6F3402BD | about 32 KB | all 0xFF; 20 decoded jmp / call refs into it from 0x6F32xxxx-0x6F338xxx and 0x6F36Axxx (data decoded as code, I; not checked) | V static, U use |
| **0x6F3402BE-0x6F368FFF** | **167,234 B** | all 0xFF, **no decoded reference at all**; ends below the data image 0x6F36B000 (copy range 0x6F190000-0x6F371000). The E-P1 has nothing this large in its reset-copied range | V static, U (runtime use through computed addresses, as on the E-P1) |
| 0x6F4EF77F-0x6F532FFF | 276,609 B | 0xFF, between seg A and seg B, **not copied** (copy size immediate would need raising, as #27 does on the E-P1) | V static, U |
| RAM windows | | the 0xAF alias of the above, inside the same runs | I |

**Claim by this spec (E-P2 image, for the first flashable `e-p2-v26-s0`):** 0x6F1B4000-0x6F1B41FF (512 B: start-up stub 256 B + live-view chain stub 256 B), 0x6F340400-0x6F3421FF (7,680 B reserved for the shared C image, the E-P1 assert 0x1E00; the canary uses <= 1 KB), 0x6F342200-0x6F3427FF (1,536 B cold), RAM 0xAF342C00-0xAF342CFF (256 B). All inside clean runs above. Nothing else is claimed; 0x6F3427FF-0x6F368FFF stays free for the E-P2 ports of other specs.

## 7. Patch sites and build spec

**Build spec name:** `e-p2-v26-s0` (new; starts from the ops of `builds/e-p2-no-ibis-v14.json` and nothing else; the E-P1 `e-p1-v26-s0` is the reference for the canary). The brief's pattern `e-p1-v26-<short>` does not apply: no E-P1 spec changes. Stage S0-S1 below produce host tools and tables only (no flashable file).

| # | Site (E-P2) | Block-0 offset | Stock -> new | Label |
|---|---|---|---|---|
| 1 | 0x6F395BD8 BODY minor digit (`f8b825` -> `2c3400` as v14: '4') ; for 2.6 canary '5' | 0x2147B8 | `f8b825` -> `2c3500` | V (bytes), the op exists in v14 |
| 2 | 0x6F395BCC BODY major digit | 0x2147AC | `f8b824` -> `2c3200` ('2') | V bytes, I same site shape as E-P1 0x6F36DA66 |
| 3 | stabiliser byte (Disable IBIS) | 0x3BD59 | `01` -> `00` | V, from v14 |
| 4 | start-up call 0x6F1BB2FB `dd0d2839000004` -> `call` the stub 0x6F1B4000 | 0x39EDB | 7 B call, same form as the E-P1 0x6F1BB0EA | V bytes, I the stub contract |
| 5 | live-view hook | | **U (sample 9)**: 0x6F559FF4 (9 B whole instructions, `jmp` + trampoline) vs 0x6F55A037. Decide before build (D3) | U |
| 6 | stub 0x6F1B4000 / chain 0x6F1B4100 / core 0x6F340400.. | | new code; `expect` = 0xFF for every byte | I |

New code: the E-P1 s0 start-up stub and `s0_lv` chain re-linked against E-P2 rows (thunks generated from the E-P2 rows: `fw_plane_clear` frame 28 on the E-P2 (args I), `fw_plane_show` 0x6F54E2EF, gate 0x6F54F803, plane draw 0x6F5594CB). Size <= 1 KB for the canary.

## 8. Tests

### Host (no camera)
- T1: fixture of the section 3.2 sample: each row maps E-P1 -> E-P2 with the stated method; sample 9 asserts "unresolved".
- T2: synthetic images (two 4 KB byte arrays with moved functions, a different register, a moved struct offset): M1 finds the move, misses the register case, M2 / M3 resolve it, M5 maps a cell; two hits for one pattern -> "ambiguous", no output.
- T3: `check` on the real E-P2 table: all rows pass; flip one byte of `expect` -> exit 1 and the row named; E-P1 table against the E-P2 image -> exit 1 (sha256).
- T4: id tables: idmap reproduces the section 4 example pairs; the generator refuses a formula ("no ids by arithmetic").
- T5: E-P1 regression: `make.py` on the pinned E-P1 specs gives the pinned sha256 (v25, `e-p1-v26-s0` ed100c41...). No code of the E-P1 build path changes in S0-S1.
- Mutation + CRAP: add `tools/port_addrs.py`, `tools/port_ids.py` to `tools/pyproject.toml` (`source_paths`, `test_selection`); mutmut (uv 3.12 env) score **>= 95 %**, every survivor named as equivalent or covered; CRAP threshold 30 per function (split the matcher into small functions: disassemble, mask, search, vote, verify). Report real numbers when built.

### Camera (E-P2 body, owner)
| # | Step | Pass | Fail / stop |
|---|---|---|---|
| C0 | **Rollback proof first:** with `e-p2-no-ibis-v14` installed, flash the **stock** `OLY_E_070_1302_0000_0000.BIN` as `DCOLYMP/E0709999.BIN` (hold OK at power-on) | update runs to the end, FIRMWARE shows BODY 1.3 (closes the open item in `bodies/e-p2/NOTES.md`) | any other result: stop, no ported build is flashed |
| C1 | Flash `e-p2-no-ibis-v14` again | BODY 1.4, no blinking IS icon | |
| C2 | Flash `e-p2-v26-s0` | FIRMWARE shows **BODY 2.6** (E-P1 s0 canary meaning: 2.5 = stub not run, 2.? = self-check failed) | 2.5 or 2.?: go back (C0 path), report |
| C3 | MF live view (only if D3 settled) | white "2.6" overlay in the corner, sharp image, no flicker | overlay missing: hook wrong |
| C4 | Regression: P / A / S / M shots, ART, menu, playback, power cycle; copy the files and run `tools/photo_check.py` | all files decode; no change from v14 | any difference |
| C5 | Flash stock again | BODY 1.3 | |

## 9. Risks and rollback

- A wrong E-P2 address writes into stock code. The `check` step (bytes, callers, calling form) is the guard; every hook row needs two agreeing methods or an invariant (section 3.1).
- Kernel-range hooks (key post, battery) run on the update path. On the E-P2 the kernel layer differs: keep stubs self-contained, as the fovea-port README says. **No such hook in `e-p2-v26-s0`.**
- Rollback: the card updater (hold OK at power-on, `DCOLYMP/E0709999.BIN`). It took the stock 1.3 file and the v14 file; **returning to stock from a modified build was never run (U)**: C0 is first.
- Ids by formula would mis-assign menu items silently: the generator refuses it (T4).

## 10. Decide before build

| # | Decision | Default |
|---|---|---|
| D1 | Tables in `bodies/<body>/adapter.toml` (read by #84's `sdk/`) or inside `sdk/` | `bodies/` (a body is more than the SDK) |
| D2 | E-P2 free-space layout: relocate the E-P1 layout by a constant, or an own `[[region]]` set | own regions (the pocket of the E-P1 is stock code on the E-P2) |
| D3 | E-P2 live-view hook: 0x6F559FF4 or 0x6F55A037 (sample 9). Needs a disassembly of both functions with the E-P1 0x6F52FB4E / task 0x6F52F9A3, or one camera probe (a canary byte written from each) | decide by disassembly first |
| D4 | Which feature ports first. Suggest data-only and read-only overlay features (peaking, film looks per TODO; the #49 overlay), not task-creating ones | owner |
| D5 | Hook 0x6F5631A4 (#116) and the `fn` / element id tables are not mapped yet | map when the feature is ported |
| D6 | Whether `idmap` should walk all 2,767 getter call sites (it sampled 687) and the ROM tables, before any menu feature is ported | yes, as part of S1 |

## 11. Stages and effort

| Stage | Content | Effort | Needs camera |
|---|---|---|---|
| S0 | `port_addrs.py` (M1-M5, check), tests, `bodies/e-p2/adapter.toml` seeded from the fovea-port tables and this sample | S-M | no |
| S1 | `port_ids.py`, id tables, E-P2 free-space layout, `bodies/e-p1/adapter.toml` from #84 rows; E-P1 pins unchanged | M | no |
| S2 | `e-p2-v26-s0` canary (needs D3, depends on #84 S1 for thunks, or a hand-written canary like the E-P1 v22 stubs) | M | yes (C0-C5) |
| S3+ | one E-P2 spec per ported feature, each with its own camera test | L in total | per spec |

Overall: **L** (S0-S1 are S-M and need no camera; the port of the 2.6 feature set is per-spec work). Dependencies: #84 (rows for thunks; S0-S1 do not wait for it), #28 / #49 only as the first things to port; **not** #83 (no plugins).
