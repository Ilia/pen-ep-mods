# #83 SD-card executable plugin loader (PL-01): implementation spec (research, 2026-12-08)

Static research only. Nothing built, flashed or committed. Labels: **V** read from the bytes (address given), **I** inferred, **U** needs a camera measurement.
Issue: https://github.com/Ilia/pen-ep-mods/issues/83 (P2). Base: stock E-P1 fw 1.4, block 0 runtime base 0x6F191420.

**Framing (owner, 2026-12-07):** features are built into the firmware, not loaded as plugins. This spec is for a *possible future* (third-party or field-patchable code, after 2.x). It is **not** part of the 2.x plan and no other spec depends on it. #84-#92 would build on it only if the owner reverses that rule. Scope here is the loader only.

## 1. Goal and acceptance criteria (from the issue, PL-01)

- Boot-time SD executable loading, studied separately from LUT1 data (#119). Exact target match, verified code/data bounds, explicit opt-in, harmless fallback.
- AT1: malformed / truncated / wrong-target / oversized payload is rejected before execution. No file, or loader disabled = baseline behaviour. A harmless canary loads on the exact body. Recovery is proven independently before any release.
- AT2: invalid inputs leave no partial state, no hang, no changed settings.
- AT3: regression: P/A/S/M, ART, menu, playback, capture, power cycle, photo files decode (`tools/photo_check.py`).
- AT4: record stock and build hashes, inputs, expected vs actual. Failed or unrun tests stay open.
- Non-goals: other cameras, movies, LUT management, any UI beyond a canary indication, any plugin that does real work (#84-#92).

## 2. Findings (all V unless marked)

### 2.1 Stock precedent for "code arrives at run time"

| Fact | Address | Label |
|---|---|---|
| Reset copies the kernel range 0x6F1A0000-0x6F34A000 flash to RAM through the **uncached alias 0xAF...**, then runs it through the cached address 0x6F... No cache call in between | copy call 0x6F1915BC | V |
| `uS2_2` copies seg A (0x6F34A000-0x6F4BE850) and seg B (0x6F50C000-0x6F5CC82C) with the DMA helper 0x6F1BE54D into 0xAF34A000 / 0xAF50C000, then calls into seg B. No cache call | 0x6F1BB0D0, 0x6F1BB0E5, 0x6F1BB0EA | V |
| **Overlays are loaded at run time, on demand**: overlay 1 to 0xAF625200 (56,596 B), overlay 2 to 0xAF650E00 (204,800 B), same helper, mask bits in 0x601896E0, then executed through 0x6F... No cache call. Only caller 0x6F351DA8 | 0x6F1BB410-0x6F1BB4C1 | V |
| The only cache driver in the image: CHCTR at 16-bit absolute 0x8070 (I: name from fovea notes), touched only by 0x6F298DDA-0x6F298E9B. **No call, jump or 32-bit literal anywhere in block 0 points at any entry** (scanned all of block 0). It is dead code | see 2.3 | V |
| Stock never needs a cache step for code that was copied into a region that has not run before | | I |

### 2.2 The file read the loader would reuse (research_notes/E-P1 SD loader/file-api.md, #119)

- RPC 0x6F1BC9E7(d0 = 0x22660EA5, d1 = 114, a0 = request 48 B), `[d2,d3,a2,a3],76`, status in d0, 0 = OK. Request fields +4 = 1, +6 = 0, +8 = -1, +12 dir (11 B + NUL), +16 name (11 B), +20 buffer (uncached, 512-aligned), +24 sector cap, +28 bytes in / **file size out**. Read = `min(ceil(size/512), +24)` sectors, **whole sectors**. V (file-api.md).
- Card ready flag u16 0x602090CC (1 = mounted). V. Run-once pattern on the live-view hook 0x6F52FB4E, gated on that flag: camera-proven (v23 loader, BODY digit canary). V camera.
- A `+24` cap of 1 reads only the first sector: **the header can be validated from a 512 B staging buffer before any byte reaches the plugin region.** V (cap rule), I (use).

### 2.3 Cache routines (the brief asked for the stock one)

`0x6F1F74F7` is **not** a CPU cache routine: it clears the 3 image-parameter caches (60 B of RAM; #119 uses it). The CPU cache driver is:

| Entry | What | Frame / use | Label |
|---|---|---|---|
| 0x6F298DDA | CHCTR = 0x30 (invalidate I and D), then CHCTR = 3 (enable I and D); `rets` | leaf, `calls` form | V bytes |
| 0x6F298E65 | `(d0 = 0 I-cache, else D-cache)`: disable (0x6F298E49), wait until busy bit (4 / 8) clears (0x6F298E8B), set invalidate bit (0x10 / 0x20); `ret [d2],8` | `call 0x6F298E65,[d2],8` | V bytes |
| 0x6F298E35 | `(d0)`: re-enable (CHCTR \|= 1 or 2); `retf [d2],4` | `call 0x6F298E35,[d2],4` | V bytes |

Full I-cache refresh = `call 0x6F298E65` with d0 = 0, then `call 0x6F298E35` with d0 = 0 (I; never run on this camera, U). A "purge" (write-back) entry for the D-cache was not found; whether the D-cache is write-through is U.
Nobody in block 0 writes CHCTR except this driver, and nothing calls it, so **whether the caches are on at all is set outside block 0 (IPL) or never** (U). The decisive camera read is test T0.

### 2.4 RAM for plugin code

| Region (cached address) | Size | Evidence | Label |
|---|---|---|---|
| **0x6F5CC830-0x6F625200** (after seg B, before overlay 1) | **362,960 B** | 0xFF in the file; not copied by uS2_2 (seg B ends 0x6F5CC82C); **0 real references** (mov imm32 forms and aligned words, both aliases); no `builds/*.json` op overlaps (7,332 ops checked); no spec names it | V (references), I (that RAM backs it: it sits between two RAM-loaded segments) |
| 0x6F4BE853-0x6F50C000 (seg A tail) | 317,357 B | 1 real reference: the copy-end immediate 0x6F4BE850 at 0x6F1BB0C1. #27 wants 0x6F4BF000-0x6F4C6FFF and #35 0x6F4C7000-0x6F4C7FFF there | V |
| 0x6F632F17-0x6F650E00 (between overlays) | 122,601 B | 0 references | V |
| 0x6F683243-0x6F6B13E0 (after overlay 2) | 188,829 B | 1 real reference: buffer address 0xAF684300 as a destination in the stock decoder code at 0x6F29361A (the other hit, 0x6F686F47 at 0x6F477C14, is ASCII). **In use, do not take** | V |
| 0x6F6B13E0-0x6F800000 (above the image) | about 1.3 MB | no reference until 0x6F6DDD1C; probably the heap (stock `scheap` + `sbrk` shell command): **do not use** | I |
| 0x6F800A30-0x6F83B8F0, 0x6FC3CD70-0x6FF4DD22 | | image / JPEG buffers named by literals | V: in use |
| In-image runs (reset-copied) after every spec claim (README table) | largest 7,424 B (0x6F333700-0x6F3353FF), and v25 data and s0 `.text` (0x6F334200-0x6F339E00) overlap it | **too small and too contested for plugins** | V |

**Answer:** the largest executable RAM region free at run time is **0x6F5CC830-0x6F625200, 362,960 B** (about 354 KB). Pool proposed: **0x6F5D0000-0x6F61FFFF (327,680 B)**, loader state in the guard bytes below it (0xAF5CF000-0xAF5CF0FF, 256 B). Guards: 14 KB below, 20 KB above (overlay 1 lands at 0x6F625200). U: that nothing uses the pool through a computed address (heap): test T1.

### 2.5 Relocation, ABI (I, from fovea and the stock code)

- Fixed link address, no relocation, as fovea (`FNL2`: load, size, entry, sum32, model[8]) and our s0 (`research_notes/E-P1 2.6 stage 0/src/s0.ld`, GCC 16.2 `mn10300-elf`, `fw.S` / `fw.h` thunks). Each plugin links at its own slot in the pool. A stock relocation helper exists (0x6F627067 adds a base to words listed by offset) but the fixed-address model needs none.
- Calls: `call T,[regs],N` pushes registers and drops sp by N; d2, d3, a2, a3 are callee-saved; args d0, d1, a0, a1, then (4,sp)...; result d0 (V, file-api.md). Plugin entry is called from the loader stub the fovea way (`call x,[],0` after reserving 12 B; never a non-empty register list in the stub). The v22 stubs' frame-12 bug (16 B list with a 12 B frame) must not be copied.
- Services: entry receives a0 = pointer to a read-only table of u32 stock addresses (version first). Table contents are a #84+ question; the canary needs none.
- The loader itself must be built from the s0 link (C + `fw.S`) or hand assembly (the canary stub is about 150 B).
- Stock also has a card reader in overlay 1 (`RCUOLYMP/R0240001.RCU`, uncached buffer 0xADC7BC00, 16,384 B cap, "rcu_loader", "flash_mem:write_error", 0x6F626C8A-0x6F6274FF). It copies and relocates data and prints; **purpose U, not traced, no jump to loaded code seen**. Trace it before building (it may be a stock "code from card" path, or a flash writer).

## 3. Design

### 3.1 Plugin file

Name: `PLUGINS/PLUGIN01.PLG` (dir `"PLUGINS    "`, name `"PLUGIN01PLG"`; up to `PLUGIN04`; decide D3). 64-byte header, payload follows, whole file is read to `load` as is.

| Off | Size | Field | Rule |
|---|---|---|---|
| 0 | 4 | magic `PEPL` | exact |
| 4 | 2 | format = 1 | exact |
| 6 | 2 | flags = 0 | non-zero rejected |
| 8 | 4 | model `E068` | exact |
| 12 | 4 | stock id = 5d 13 2d 84 (first 4 B of the stock sha256) | exact |
| 16 | 4 | load address | in pool, 512-aligned |
| 20 | 4 | size (header + payload) | 65..slot size, equals the file size from the request |
| 24 | 4 | entry (absolute) | in [load + 64, load + size) |
| 28 | 4 | API version | = loader's |
| 32 | 4 | sum32 of payload | checked after the read |
| 36 | 4 | sum32 of bytes 0..35 | checked before the read |
| 40 | 24 | name (ASCII, for the status text) | not trusted |

### 3.2 Boot sequence (run-once link in the shared wait hook)

1. Hook 0x6F52FB4E (seg B, normal path only: V that the updater never reaches it, code-space-hooks.md). One more link in the shared dispatcher (README clash "Wait hook"): `plg_lv`.
2. Gate: run-once byte (0xAF5CF000) and u16 0x602090CC == 1. Mark done **before** reading (a crash cannot loop inside one boot).
3. Read sector 0 of the file into the 512 B staging buffer (+24 = 1). Status != 0 (0x0E0C not found, 0x0E00 no dir, 0x0D0E not mounted) = silent exit.
4. Validate header (3.1). Any failure = exit, nothing written outside staging.
5. Read the whole file (+24 = ceil(size/512), +20 = 0xA0000000 | load) into the pool (uncached alias). Check size out, sum32. Failure = zero the first 64 B of the slot, exit.
6. Cache: for a never-run slot nothing (I); loader always calls 0x6F298E65 / 0x6F298E35 with d0 = 0 in the first version, because the slot may have held an earlier plugin (T3 decides whether to keep it).
7. `call entry` once (init). Status byte 0xAF5CF001 = 1 (loaded), error code on reject. Optional (D5): entry returns a tick pointer; `plg_lv` calls it each live-view pass.

### 3.3 Safety model

- No MMU or memory protection is known on this core (I): a plugin has full CPU power, including flash and settings writes. **The loader cannot sandbox. The safeguard is opt-in, exact match and recoverability, not isolation.**
- Opt-in = a build with the loader (`e-p1-v26-plug`) **and** a file in `PLUGINS/`. A stock or normal build never reads the directory.
- Recovery (all V by design, U by test): hold **OK** at power-on = stock updater, which never loads seg B, so the hook never runs (V: 0x6F1BB018 decision, code-space-hooks.md Q1). A hung plugin: remove the card or the file on a computer, power cycle. The plugin lives on the card, not in flash.
- The one real brick path is a plugin that writes flash or settings. The loader hands out **no** write API. A signed or checksum-pinned allow list is D4.
- Crash loop guard: RAM is cleared at power-off, so a hanging plugin hangs every boot. Only the card can carry a breadcrumb (needs #52 `sd_put`, never run on the camera). First version has none; recovery is the card.

## 4. Patch sites (new spec `e-p1-v26-plug`, starts from `builds/e-p1-v26-s0.json` for the C link; or hand assembly on v25)

| # | Address | Block-0 offset | Stock -> new | Size |
|---|---|---|---|---|
| 1 | 0x6F52FB4E (wait hook) | 0x39E72E | stock `3e5298fccc61d8d70a`; in s0 `dcb246e0ffcbcbcbcb` (jmp 0x6F334200). **No change if the s0 chain is used**: `plg_lv` is one more call in `s0_lv` | 0 B, or 9 B on a build without s0 |
| 2 | loader code `plg_lv` (about 500-700 B, I) | see D1 | new, 0xFF in stock | 1,024 B budget |
| 3 | strings `"PLUGINS    "`, `"PLUGIN01PLG"` etc. | with the code | new | 64 B |
| 4 | RAM: state 0xAF5CF000-0xAF5CF0FF; staging buffer 512 B at 0xAF5CF200 | none (0xFF, 0 references) | no image change | 768 B |
| 5 | pool 0x6F5D0000-0x6F61FFFF | none | runtime only | 327,680 B |
| 6 | canary payload `CANARY.PLG` (host built) | card file | `mov 0x37,d0; movbu d0,(0xAF36DA73); ret` plus header (V: the BODY digit write is camera-proven, NOTES 2026-12-04) | 80 B |

**D1 (decide before build): home of the loader code.** All in-image free runs are claimed (README table; largest unclaimed run 7,424 B at 0x6F333700 and the s0 `.text` budget 0x6F334200-0x6F339E00 is shared). Options: (a) 1 KB at **0x6F4C8000-0x6F4C83FF** in the seg A tail, valid only if #27's seg A copy extension (its D12, immediate 0x6F1BB0C1) is built and proven; (b) a 1 KB sub-range of the s0 `.text` budget; (c) the stub in a kernel-range hole and the rest from (a). Do not claim the same bytes as #27 / #35 (0x6F4BF000-0x6F4C7FFF).

## 5. Build spec and tests

- Build spec: `builds/e-p1-v26-plug.json` (new; never edit an existing spec). Stages: `-plug0` (CHCTR digit), `-plug1` (RAM canary), `-plug2` (loader + canary file), `-plug3` (reload / stale test), `-plug4` (negative files). Each its own spec.
- Host tool `tools/plugin_pack.py`: header + payload packer and a reference validator (same rules as 3.1). Unit tests `tools/test_plugin_pack.py`: every rejection row (bad magic, format, flags, model, stock id, load unaligned, outside pool, overlap, size 0 / 64 / > slot, file size mismatch, entry outside, sum32 payload, sum32 header, truncated file), plus one accept. Expectation: mutation score 100% on the validator (each boundary has a test at n-1, n, n+1), CRAP < 30 for every function (the validator is a flat list of checks; split per field if complexity nears 15). Report surviving mutants as findings.
- Loader asm: simulator test as #119: `mn10300-elf-run` with a fake 0x6F1BC9E7 (serves files by name and sector cap, status 0x0E0C / 0x0E00 / 0x0D0E) and fake cache routines; cases = the unit-test list; check no write outside staging on any reject, d2/d3/a2/a3/sp preserved, entry called exactly once.
- `tools/make.py` and `tools/release_check.py`: expect-bytes for every op; pin only after the camera passes.

## 6. Camera test checklist (pass / fail)

Setup: v25 flashed and working; card with `PLUGINS/`. Stock file kept on a second card for recovery.

| # | Do | Pass | Fail |
|---|---|---|---|
| T0 | Flash `-plug0`. Power on, MENU > Setup > FIRMWARE | BODY digit = CHCTR bits 0-1 (0 = both caches off, 3 = both on): record it | camera does not start (then recover, section 7) |
| T1 | `-plug1`: 4 KB pattern at 0xAF5D0000. Shoot P/A/S/M, an ART burst, playback with zoom, menus, 10 min live view; digit | digit shows the pattern intact | pattern damaged = pool is used (change pool, pick region 0x6F632F17+) |
| T2 | `-plug2`, `CANARY.PLG` on the card | BODY digit = 7 | stays at the built-in digit; check dir and name |
| T3 | `-plug3`: load A (digit 7), overwrite the same slot with B (digit 8) via 0xAF, execute again, with the cache calls off | digit 8 = no stale I-cache (calls may stay out); digit 7 = stale: keep the calls | hang |
| T4 | `-plug4`: one run per file: wrong model, wrong stock id, bad magic, sum32 off by one, truncated, 65 B, size beyond pool, load outside pool, no `PLUGINS/` dir, no card | each: camera starts normally, digit unchanged, settings unchanged (read MENU before and after) | any change |
| T5 | Plugin that loops forever | live view freezes or the camera is dead to keys | n/a: record |
| T6 | After T5: remove the file on a computer, power on | normal start | camera still hangs (card needs formatting) |
| T7 | After T5 with the file in place: hold OK, power on, flash the stock file | updater runs, camera starts stock | updater does not run = loader reached before the decision (stop, release nothing) |

Regression (every stage, as docs/camera-checklist.md rows 2-13): P/A/S/M shooting, ART 5-2-6-1 order, film looks, burst, Live Control, peaking, playback, power cycle, `photo_check.py` `0 errors`. Never on a body used for real shooting before T6 and T7 pass.

## 7. Rollback

Remove the file (or the card). Flash the previous tag (v25) the normal way, or the stock file, with OK held at power-on. The loader writes nothing to flash or settings (no write API).

## 8. Decide before build

| ID | Question | Default |
|---|---|---|
| D1 | Loader code home (4) | seg A tail 0x6F4C8000 if #27 D12 is built; else s0 sub-range |
| D2 | Pool: 0x6F5D0000-0x6F61FFFF, or the seg A tail / between-overlay runs | 0x6F5D0000 after T1 |
| D3 | File names and count (one fixed name vs `PLUGIN01-04`), directory name | `PLUGINS`, 01-04 |
| D4 | Allow list (hash pinned in a `PLUGINS/ALLOW.TXT`) or trust the header | header only in v1 |
| D5 | Tick registration (needed for anything useful, beyond "loader only") | out of scope here; one u32 return value reserved |
| D6 | Skip-plugins key at power-on (a button held during boot). OK is taken by the updater; the gio group state byte is 0x601E5D48, the ADC byte 0x601E5CE0 (#34, both I) | none in v1 |
| D7 | Owner confirms the loader is wanted at all after the "built-in features" rule | wait for the owner |
| D8 | Trace the stock RCU reader (2.5) first | yes |
| D9 | Roadmap prerequisites PL-03, PL-06, PL-11, PL-12 are not mapped to issue numbers here | owner |

## 9. Free-space check (2026-12-08, after `git pull` at 773d579)

Read every file in docs/specs/ and the README table. Claimed here: **pool 0x6F5D0000-0x6F61FFFF, state 0xAF5CF000-0xAF5CF3FF** (no spec or build touches it) and, only if D1 (a) is chosen, 0x6F4C8000-0x6F4C83FF. No clash with #27 (0x6F4BF000-0x6F4C6FFF), #35 (0x6F4C7000-0x6F4C7FFF), #119 (0x6F1B3000-0x6F1B37FF, 0x6F1B7000-0x6F1B7FFF boot buffer, not used here), s0 (0x6F334200-0x6F339E00).

README row to add (the coordinator may paste it): `| 0x6F5D0000-0x6F61FFFF (runtime plugin pool, no image bytes), RAM 0xAF5CF000-0xAF5CF3FF; loader code 1 KB at 0x6F4C8000-0x6F4C83FF only if #27's seg A extension is built (D1) | #83 SD plugin loader (future research, not 2.x) |`
Clash-index line to add: `**Wait hook 0x6F52FB4E:** #83 adds one link (run-once `plg_lv`) to the shared dispatcher; seg A tail above 0x6F4C8000 depends on #27 D12.`
