# Spec: issue #119 (FL-22) read the PENluts card standard, build `e-p1-v26-lutcard`

Written 2026-12-08 from static research. Nothing here is built or camera-tested. Labels: **V** read from the bytes (address given) or from a
camera-passed research note (cited), **I** inferred, **U** needs a camera measurement. "Decide before build" items (section 4) are open
choices, not guesses: settle each with the owner before writing code. Binding input: the owner decision comment on #119 (2026-12-08); it
overrides the issue body where they differ (section 1, "Where the issue body is superseded").

## 1. Goal and acceptance

Make the E-P1 loader read the PENluts card standard: `LOOKS/L0001.LUT`, `L0002.LUT`, ... in numeric order, the LUT1 block unchanged in bytes
0-1023, an optional `PLX1` extension from byte 1024 (flag bit 64), and **always reject** a file that is bad or unfamiliar (the slot keeps its
built-in look). Old cards (`ART1-6.LUT`, 722-byte files) behave exactly as on 2.3.

Where the issue body is superseded by owner decision 5: "skip unknown sections" and "unknown REQUIRED section falls back to the legacy 1 KB block"
(FR2, AT2) become "an unknown section of any kind rejects the whole file". The REQUIRED flag is read but changes nothing on the E-P1.

| Id | Criterion | Pass if |
|---|---|---|
| AT0 | On **pinned 2.3 / v25** (no build): a 4096-byte LUT1 file with flag 64 and an appended dummy `PLX1` loads exactly like the 722-byte original | same menu name and same look in an identical-scene pair, no hang, same start-up time |
| AT1 | `LOOKS/L0001-L0012.LUT` | ART 1-6 get files 1-6 in order, 7-12 ignored (the E-P1 has six slots until #27). Missing numbers, bad-CRC, over-size and wrong-name files are skipped safely; the slot of a rejected file keeps its built-in look; an `ART`-only card works as on 2.3 |
| AT2 | Extension policy | unknown section type or version, bad CRC, bad structure, out-of-range value, size above `maxFile` = whole file rejected. An extension with an empty directory and a valid CRC loads like the legacy file |
| AT3 | Regression | `docs/camera-checklist.md` rows 1-13 with `L` files and with `ART` files; updater still runs |
| AT4 | Evidence | sha256 of stock and build, test log in `bodies/e-p1/NOTES.md`, results in `research_notes/E-P1 SD loader/lutcard/README.md` |

Non-goals: applying any new section (curves per channel, HSL zones, grain, glow, mono filter, OEMPROFILE, 3D LUT): each needs its own body research;
the E-P1 known-section table is **empty** in this build. More than six looks (#27). Reload without restart (#26). UTF-8 names (decision 6: none).

## 2. How stock and 2.3 work (facts to reuse, do not re-derive)

| Fact | Value | Label |
|---|---|---|
| Loader entry | 0x6F1B3000 (block-0 offset 0x21BE0) = 12-byte trampoline (`call C,[d2,d3,a2,a3],20` + `jmp 0x6F1B1F20`); body `C` at **0x6F1B300C**; 1075 B, ends 0x6F1B3433. In `e-p1-v26-s0` it is called as `SD_BODY` from `s0_lv` | V (`release-2.3/loader6.s`, v25 and s0 op lists, #49 spec) |
| Hook chain | mov-task wrapper 0x6F52FB4E (offset 0x39E72E) -> 0x6F1B3000 (v25) | V |
| Run-once and mount gate | flag byte 0xAF1B3920 (0xFF at boot); card mounted = u16 0x602090CC != 0 | V |
| File read | `call 0x6F1BC9E7,[d2,d3,a2,a3],76` with d0 = 0x22660EA5, d1 = 114, a0 = 48-byte request; d0 = u16 status | V (`file-api.md`) |
| Request fields used | +4 = 1, +6 = 0, +8 = -1 (cwd), +12 = path "LOOKS      " (0x6F1B3800), +16 = 11-byte name, +20 = buffer (uncached), +24 = sectors, +28 = bytes in / **file size out** | V |
| 2.3 sizes | buffer `BUF` = 0xAF1B4400 (1024 B), +24 = 2, +28 = 1024 | V (loader6.s) |
| **Sectors read** | `min(ceil(filesize/512), +24)`: 0x6F225C9D computes `lsr 9` + round up, then `cmp d0,d2; bls; mov (a0),d2` (0x6F225CB3). Size comes from the directory entry (callback 0x6F225C6C-0x6F225C7B) into +28. A bigger file than the buffer is cut, never overflowed | V (disassembled) |
| What 2.3 checks | size >= 528; `LUT1`; curve; per flag bit 1, 2, 4, 16, 8, 32: minimum size and ranges. **Bit 64, bytes 722-1023 and everything from 1024 are never read** | V (loader6.s) |
| Status codes | 0 ok; **0x0E0C** file not found; 0x0E00 directory not found; 0x0D0E not mounted | V (0x6F225C4C, 0x6F224C46, 0x6F2222BD) |
| Missing vs bad (2.3) | status != 0: next slot, no error; bad content: error flag, slot keeps its look | V |
| Name match | exact on the 11-byte upper-case short name (`"L0001   LUT"`); `?`, `#` and `*` act as wildcards (pattern read finds only the first match, so they are no help for ordering) | V (`file-api.md`) |
| Slot descriptors | DESC 0x6F1B4100, 6 x 44 B `{file, curve, curve2, wheel, matrix, wb, settings, vignette, name buf, text entry, stock ptr}` | V (loader6.s) |
| Cache clear at the end | `call 0x6F1F74F7,[],4` | V |
| Mov task stack, cost of one RPC | not known | U |

## 3. Implementation

### 3.1 Patch sites (all in block 0; runtime = 0x6F191420 + offset)

| # | Address | Offset | Stock | New | Size / budget |
|---|---|---|---|---|---|
| 1 | 0x6F1B3000 | 0x21BE0 | v25 op "SD loader" (1075 B) | `loader7.s` binary, same 12-byte head, entry 0x6F1B300C | op grows to <= 2048 B (0x6F1B3000-0x6F1B37FF; 0x6F1B3434-0x6F1B37FF is 0xFF in stock, V). `expect` of the longer op = old bytes + 0xFF |
| 2 | 0x6F1B3990-0x6F1B39FF | 0x22570 | 0xFF (V) | scratch: 12-byte name `"L0000   LUT"` + NUL, counters (ordinal, probe n, found) | <= 112 B. No 32-bit word in block 0 points there (scanned 2026-12-08, V) |
| 3 | 0xAF1B7000 (= 0x6F1B7000) | 0x25BE0 | 0xFF (V) | boot-only file buffer, uncached alias, 4096 B (8 sectors) | 0x6F1B7000-0x6F1B7FFF. No 32-bit word in block 0 points into 0x6F1B6F00-0x6F1B8000 (scanned, V); no `builds/*.json` op overlaps 0x6F1B6CF0-0x6F1BA000 (scanned, V); no spec in `docs/specs/` claims it (they stop at 0x6F1B6CF0). **Hard limit 0x6F1B8000**: stock code uses 0xAF1B8304, 0xAF1B8308, 0xAF1B8334, 0xAF1B8788, 0xAF1B8E4C as RAM (words at 0x6F36562B, 0x6F387FBE, 0x6F2319D6, 0x6F2319CE, 0x6F21FD8B; the image there is 0xFF), so the 0xFF run to 0x6F1BA000 is **not** all free (V) |
| 4 | version digit | 0x205E0 | v25 `mov 0x35,d0` start-up stub | digit `6` (or the digit the owner picks, D6) | 18 B, as v25 op 3 |

Unchanged: DESC (0x6F1B4100), name data (0x6F1B3800, 0x6F1B3810 `ART1..6`), neutral tables 0x6F1B3930-0x6F1B3986, vignette slots, settings stub 0x6F1B4000, all hooks. The old
`BUF` 0xAF1B4400-0x4800 is no longer read or written by the new loader (it may be released, but nothing in this spec does so: D5).

### 3.2 Loader flow (`loader7.s`; every legacy check is copied from `loader6.s`)

```
C: gates as 2.3 (flag, 0x602090CC); frame 60 B as 2.3; name buffer is static (no extra stack)
found = 0 ; ord = 0
for n = 1 .. LSCAN:                       # LSCAN: D1
    if ord == NSLOT(6): break
    NAME = "L" + 4 decimal digits of n + "   LUT"
    st = read(NAME, BUF, 8 sectors)       # +24 = 8, +28 = 4096; size comes back in +28
    if st == 0x0E0C: continue             # gap
    if st != 0: break                     # 0x0E00 no LOOKS dir, 0x0D0E card gone, anything else: stop, not an error
    found++ ; slot = ord++                # a rejected file still uses its slot
    validate(file) ; if ok: apply(slot) else mark error
if found == 0: run the 2.3 ARTn loop (6 fixed names, slot = n)       # FR4
clear caches (0x6F1F74F7); return
validate(file):
    size = +28 ; reject if size < 528 or size > MAXFILE (4096)       # FR3
    2.3 checks on BUF (LUT1, curve, flags 1/2/4/8/16/32 with their size minimums and ranges), unchanged
    if flags & 64:
        reject if size < 1024 + PLX_HDR
        reject unless magic 'PLX1' at 1024, major == 1 (D0), length field == size
        reject unless CRC-32 over the file == stored CRC            # polynomial 0xEDB88320, bitwise, D0
        for each directory entry (D0): reject if offset/length outside [dir end, size]
                                      reject if type not in KNOWN[] (empty table in this build)
    # flag 64 clear: bytes after the legacy block are ignored, as on 2.3 (D4)
```
All reads of BUF are bounded by `size`; no check reads past `size`. Estimated new code: name builder 40 B, scan loop 80 B, header/dir checks 120 B, CRC-32 45 B,
buffer/size changes 30 B = about 320 B over loader6 (I); budget 2048 B total.

### 3.3 Data formats

| Item | Format | Label |
|---|---|---|
| Legacy block, bytes 0-1023 | exactly the LUT1 layout of `docs/look-files.md` (bytes 722-1023 padding, not checked) | V |
| Flag word (u16 at +6) | bit 64 = extension present | decision 1 |
| Extension | from 1024: `PLX1` header (major/minor, length, CRC-32 over the file) and section directory (type, version, flags, offset, length) | decision 1; **byte layout U: not published** (D0) |
| Names | 15 ASCII characters, LUT1 name field at +706, no other name section | decision 6 |
| Card | `LOOKS/L0001.LUT` ..., 8.3 upper case, no index file; `ARTn.LUT` kept | decision 4 |
| E-P1 known sections | none (table `KNOWN[]` has zero rows; a later issue adds `{type, max version, handler}` rows) | decision 5, 7 |
| E-P1 `maxFile` | 4096 B proposed (buffer 0x6F1B7000-0x6F1B7FFF; hard limit 0x6F1B8000) | D3 |

## 4. Decide before build

| # | Decision | What decides it |
|---|---|---|
| D0 | `PLX1` byte layout, CRC-32 variant (assumed IEEE reflected 0xEDB88320, init and final xor 0xFFFFFFFF), the range the CRC covers and how its own field is treated, directory entry sizes, major version accepted | penluts `docs/FORMAT.md` (not yet published; nothing in the penluts repo mentions `PLX1`). Blocks the build. The section 3.2 checks are written against names, not offsets |
| D1 | `LSCAN` (highest `Lnnnn` probed) and the gap rule. Proposal: 40 (covers #27's ~30 files plus gaps), stop at 6 found | camera measure of the cost of one missing name (camera test step C3) |
| D2 | Does a rejected file consume its slot (proposed: yes, "the slot keeps its built-in look") or does the next file take it | owner |
| D3 | E-P1 `maxFile`: 4096 proposed (the AT0 file fits exactly; more needs a new buffer site, none known free above 0x6F1B8000) | owner; PENluts profile `extension.maxFile` must match |
| D4 | Flag 64 clear with trailing bytes: ignore (as 2.3) or reject; bytes 722-1023 must-be-zero or not checked | owner |
| D5 | Free space: 0x6F1B7000-0x6F1B7FFF (this spec) is not claimed by any other spec; **no clash today**. 0x6F1B3434-0x6F1B37FF and 0x6F1B3990-0x6F1B39FF sit inside the loader's own area. Specs claim 0x6F1B5F00-0x6F1B6CF0 (screen aids, #10, #41), 0x6F334200-0x6F339E00 (s0 and #17/#42/#48/#49/#50/#51), 0x6F33A000+ (FL-08, aspect, screen aids): untouched here. Later specs must keep off 0x6F1B7000-0x6F1B7FFF. Optionally release old BUF 0x6F1B4400-0x6F1B47FF to other specs | coordinator |
| D6 | Version digit and whether the build merges with s0 | owner |
| D7 | Card with `Lnnnn` files that are all bad: ignore `ARTn` (proposed) or fall back | owner |

## 5. Test plan before the camera

1. Builder `research_notes/E-P1 SD loader/lutcard/build_lutcard.py` (pattern of `E-P1 screen aids/build_sa.py`): reads `builds/e-p1-v25.json`, asserts every `expect`, replaces the loader op, adds ops 2-4, writes `builds/e-p1-v26-lutcard.json` (no pin). Asserts: new loader <= 2048 B; no byte of ops 2-3 outside the ranges in 3.1; stock bytes 0xFF there; the listed ranges do not overlap any other op.
2. pytest `test_build_lutcard.py`: op list = v25 ops + exactly the changed/added ones; entry 0x6F1B300C unchanged and the head 12 bytes equal v25's; `python3 -I tools/make.py builds/e-p1-v26-lutcard.json` differs from stock only at the listed sites.
3. Fixture generator `lutcard/make_fixtures.py` (standard library): valid 722 B, 1024 B padded, flag 64 + empty directory + CRC, bad CRC, bad magic, size = maxFile and maxFile + 1, unknown section type, unknown section version, directory entry outside the file, out-of-range curve, gaps (L0001, L0003), 12 files, ART-only card, mixed card. Replace with PENluts golden fixtures when published; cross-check CRC with `zlib.crc32`.
4. **Simulator**: `mn10300-elf-run` rig as `E-P1 screen aids/test/run.sh`, with a fake `0x6F1BC9E7` that serves the fixtures by name (status 0x0E0C for others, 0x0E00 for "no directory", 0x0D0E), a fake `0x6F1F74F7`, and a register/stack canary. Cases: AT1 and AT2 rows; slot k gets file k; probe count equals the expected (misses, stop on non-0x0E0C status); 12 files -> exactly 6 applied; DESC tables hold the file's curve; no write outside the buffer and the DESC area; d2/d3/a2/a3 and sp preserved; the 2.3 files give byte-identical DESC contents to the loader6 run (differential test).
5. **Mutation**: builder and fixtures: `mutmut` as in `tools/pyproject.toml`. Loader: throwaway text mutator over `loader7.s` (flip each branch condition, change each constant and compare size, drop each check) run against the simulator test; as for s0. Report score and every survivor; classify each as missing test (write it) or equivalent (say why).
6. **CRAP**, threshold 30: split the asm into routines `probe`, `build_name`, `validate_legacy`, `validate_ext`, `crc32`, `apply`, each with complexity <= 10 and each branch covered by a simulator case; report per routine. `C` itself only sequences.
7. Check the CRC routine against `zlib.crc32` on random buffers of 1 .. 4096 B in the simulator.

## 6. Camera test checklist (owner; flash from v25 or stock with OK held, as always)

Set up: language English, RAW+JPEG, tripod, fixed light.

| # | Do | Pass if |
|---|---|---|
| C0 (AT0, **on v25, before any build**) | `LOOKS/ART3.LUT` = 722 B original, shoot an ART 3 photo, menu name seen; replace by the 4096 B twin (same 722 B but flag |= 64, zeros to 1024, `PLX1` + zeros to 4096), restart, shoot again. Also a 65,536 B twin | same menu name; the two photos differ only by the noise between two shots of one file; no hang; same start-up time. If it fails, the 2.3 loader reads more than 1 KB: stop and report |
| C1 | Flash the build; MENU > Setup > FIRMWARE | BODY shows the new digit |
| C2 | Card with `ART1-6.LUT` only (2.3 files) | looks and names as 2.3 (checklist row 10) |
| C3 | Empty `LOOKS/` (and no `LOOKS`). Time power-on to live view (phone video 240 fps) against v25; repeat with `LSCAN` 40 and 99 builds if D1 is open | extra delay < 0.5 s (else lower `LSCAN`) |
| C4 | `L0001-L0012.LUT`, distinct names | ART 1-6 show names of files 1-6; 7-12 never appear |
| C5 | Gaps (L0001, L0003, L0004); a bad-CRC `L0002`; a 5 KB file; `L2.LUT`; `l0005.lut` written lower case by the computer | gaps load in order; bad/over-size/wrong-name skipped, those slots keep built-in names; nothing hangs |
| C6 | Both `L` and `ART` files on one card | `L` files win (D7) |
| C7 | Unknown section type; unknown section version; valid empty directory | first two rejected whole; third loads as the legacy file |
| C8 | Shoot ART 1-6 and P with a film look; `tools/photo_check.py` | 0 errors; looks as the files say |

Regression: `docs/camera-checklist.md` rows 1-13 on this build; OK-held updater still runs (C9: flash v25 back); card removed at power-on boots with built-in looks.

## 7. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| Cost of missing names and of reads and CRC at start-up (mov task blocked) | late first live view, once | U (C3) |
| mov-task stack: frame stays 60 + 76 B as 2.3 (static name buffer) | hang at live view | I |
| `PLX1` / CRC variant differs from PENluts | every extended file rejected | U (D0) |
| A card for another body is rejected whole | built-in looks, by decision 5 | V (policy) |
| 0x6F1B7000 run turns out to be used by a later spec | corrupted data | V today (D5) |

Rollback: hold OK at power-on with v25 (or stock) alone in `DCOLYMP`; the loader sits after the update decision 0x6F1BB018 (V). Set Picture Mode to a stock entry before flashing other firmware (README).

## 8. Effort

M. Loader rewrite about 320 B over 2.3 plus a simulator rig (reuse), fixtures, builder (copy). Camera work: C0 and C3 first; they settle AT0 and `LSCAN`. The build is blocked only by D0.
