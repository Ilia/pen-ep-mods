# Spec: issue #67 (ML-01) manual lens profile management, build `e-p1-v26-lens`

Issue: https://github.com/Ilia/pen-ep-mods/issues/67 (ML-01). Consumers that share this storage: #68 lens name, #69 focal length, #70 aperture (EXIF), #71 quick selection on Fn.
Written 2026-12-08 from static research. Nothing here is built or camera-tested. Labels: **V** read from the stock bytes (address given) or from a camera-passed / Opus-verified note (cited), **I** inferred, **U** needs a camera measurement or an owner choice.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Stock = `firmware/OLY_E_068_1402_0000_0000.BIN`. "Decide before build" items (section 8) are open choices, not guesses.

## 0. Verdict

**Feasible, effort M.** Storage, SD loader and lookup need only things that already ran on the camera (the mov-task hook, the whole-file card read, a C link in free space). The one real unknown is how the owner **selects** a profile and where that choice is **stored**: no spare persistent setting exists (#17 D2, screen aids README). The best candidate needs no new setting at all: **the stock IS FOCAL LENGTH setting (id 388, prm 0x9122, found in this study)** is the key, and its menu location is still **U** (measurement M1, section 6). #67 alone shows nothing on the screen, so this build also carries the smallest consumer (#68's LensModel stub) as its readout (D2).

## 1. Goal and acceptance (from the issue, ML-01)

Manual lens profiles with name, focal length and optional aperture / focus distance, for lenses without contacts. Never override valid electronic lens data. Metadata only, no LUT management, no aperture control. Feature off, file missing or invalid = stock behaviour. Folded in from #37 (CT-10): with the feature unused, every button and dial is stock.

| Id | Criterion | Pass if |
|---|---|---|
| AT1 | Create / select / reset profiles; fit and remove an electronic lens; power-cycle; invalid values | Profiles come from `LENS/LENSES.TXT`; selecting a profile changes the EXIF LensModel to its name; an electronic lens keeps its own data; the selection survives power-off; every invalid line is rejected whole (never half-loaded) |
| AT2 | Negative and fallback | No file, empty file, file with only bad lines, card removed, 1 KB+ file, CRLF, no hang, no other setting changed, stock EXIF when nothing matches |
| AT3 | Regression | `docs/camera-checklist.md` rows 1-13; peaking; SD looks; Fn PICTURE MODE (v25); `tools/photo_check.py` 0 errors |
| AT4 | Evidence | sha256 of stock and build, exiftool output per case, `research_notes/E-P1 manual lens profiles/README.md`, `bodies/e-p1/NOTES.md` test log |

Non-goals: aperture control, focus distance in EXIF (no tag, section 2.3), 35 mm equivalent (no tag), menu rows, Fn action (#71), writing anything to the card.

## 2. Facts (reuse, do not re-derive)

### 2.1 The stock IS focal-length setting (found 2026-12-08)

| Fact | Where | Label |
|---|---|---|
| **Setting id 388 = tag 0x9122**, u16, mm. Id-to-tag table 0x6F3E4850 entry 388 = 0x9122. Registry entry 0x6F2DB8D4: tag 0x9122, 1 value, **default 0x0032 = 50 mm** | `b0.bin` | V |
| Value record 0x6F4A537C: `{info 388, flags 0x80, values ptr 0x6F49FEDC, 0, n 72 (bytes), width 2, byte+16 0, byte+17 5}`. List at 0x6F49FEDC, **36 u16 values: 8 10 12 16 18 21 24 28 30 35 40 48 50 55 65 70 75 80 85 90 100 105 120 135 150 180 200 210 250 300 350 400 500 600 800 1000** | `b0.bin` | V |
| Shot setup 0x6F217B9D reads tag 0x9122 at 0x6F217C36 (`call 0x6F1C0401,[d2,d3],12`), shifts it left by 5 and writes it with the setter 0x6F1C044E to **tag 0x2032** (read by the stabiliser module at 0x6F1E541B), only when the halfword at ctx+526 is >= 2 and ctx+516 != 2 | disassembled | V (code), I (meaning: the manual-lens focal length given to the stabiliser) |
| Items 388 and 429 (IMAGE STABILIZER) are treated as a pair by 0x6F37AFC0 / 0x6F37B03D (`cmp 388,...; cmp 429,...`) | disassembled | V (code), I (one UI control shows both) |
| Text FOCAL LENGTH = GUI 158 (text 102) occurs only in elements 839 / 840 (`{3,158,217,151,...}`), next to the IS pop-up 838. No item-to-element row for 388, no code uses the element ids 839 / 840 | element scan | V (bytes), **U** (menu path, whether it shows with IS OFF, with no lens, in Live Control) |
| Id 430 (tag 0x3162) is **not** the focal length: it is RESET1, the remembered Live Control item (0x6F3B823A) | `E-P1 Fn film looks/option-c.md` | V |
| Tag 0x9122 is read through the getter 0x6F1C0401 (d0 tag, a0 0, d1 0). Bit 8 of the tag is set, so the getter returns a **signed** halfword: mask with 0xFFFF | 0x6F1C053F rule (IBIS note) | V |
| The setter by tag 0x6F1C044E has no range check (`Fn assignment` precedent, #66) | #66 spec | V (precedent), U for 0x9122 |

### 2.2 Lens presence

| Fact | Where | Label |
|---|---|---|
| `0x6F1CDCED(d0 lens)` returns the halfword `0x601E754E[lens]`; `0x6F1CF5C9(lens)` returns the lens record (lens 0 = 0x601E7EA0) only when it is non-zero, else a0 = 0 | 0x6F1CDCED, 0x6F1CF5C9 | V (code), I (non-zero = an electronic lens is attached) |
| The EXIF lens fill 0x6F1D9B95 (one caller, 0x6F218E78, shot-context builder) returns **early** when `0x6F1CF5C9(0)` is 0: it writes only MaxAperture (ctx+2240 = 0 / 256) and ctx+9344, nothing else | disassembled | V |
| Otherwise it writes ctx+2240 (MaxApertureValue, den 256), **ctx+2256 FocalLength {mm, 1}**, ctx+2526 LensType (6 B), ctx+2532 serial (32 B), **ctx+2564 LensModel (32 B)**, ctx+2596..2626 Equipment values (0x6F1D9C37-0x6F1D9D3A) | disassembled | V |
| Template defaults, refilled for every shot by 0x6F567136: FocalLength ctx+2256 = {0, 10}; FNumber ctx+2264 = {0, 10}; MaxApertureValue ctx+2240 = {prm 0x6534, 100} (builder 0x6F56795F-0x6F5679A4, 0x6F5383D6-0x6F538433) | disassembled | V |
| So a **no-contact lens leaves FocalLength = 0, LensModel = the template's, LensType = 0** in the file | | I; **U** (measurement M2) |

### 2.3 EXIF layout and the proven hook

| Fact | Where | Label |
|---|---|---|
| Serialiser 0x6F567151 (`[d2,d3,a2,a3],36`, a0 = shot ctx), 4 callers, JPEG and ORF share it. FL-08 hooks it (5 B `43 0c 2c 49 49` -> `jmp 0x6F33A000`); camera-passed, pinned (`e-p1-v26-fl08`) | `E-P1 film name EXIF/README.md`, NOTES 2026-12-07 | V |
| It copies **ctx[0..2364)** and then **ctx[2368..end)** into the TIFF (0x6F5675E5-0x6F56761D), so every table record offset is a ctx offset. Template records (0x6F5A7000 table): FocalLength 0x920A rational at **0x8D0**, FNumber 0x829D rational at **0x8D8**, MaxApertureValue 0x9205 at **0x8C0**, Olympus Equipment **LensModel 0x203 ASCII[32] at 0xA04**, LensType 0x201 u8[6] at 0x9DE, serial 0x202 at 0x9E4 | table scan 0x6F5A733C-0x6F5A76E4 | V |
| FL-08 proved only the first region (ImageDescription, ctx+1384). The **second region (ctx+2368..) is not yet proven**: needs the emulated serialiser test with a name at ctx+2564 | | I; becomes V after `emu_serialiser.mjs` runs it (section 5, item 5) |
| The template has **no** SubjectDistance 0x9206, no FocalLengthIn35mmFilm 0xA405, no standard LensModel 0xA434 (scan of 0x6F5A7000-0x6F5A9C00) | scan | V |

## 3. Design

### 3.1 Behaviour

1. Once the card is mounted (u16 0x602090CC != 0, the v25 loader's own gate), on the **second** mounted pass of the mov-task wait wrapper (so the v25 look loader goes first), read `LENS/LENSES.TXT` with the stock whole-file read (cmd 0x72, same request as the v25 loader, 2 sectors), parse it, publish the table. Run once per power-on.
2. A **profile is selected by the stock IS FOCAL LENGTH setting** (id 388, tag 0x9122): the active profile is the one whose `key` equals that value. No new setting, no new state to save: the camera already stores 388 (I: like every other setting; U until M1).
3. `lens_find()` returns the active profile or 0. A consumer must also check that no electronic lens is present (section 2.2). This is the **only** shared API (section 4.3).
4. This build's consumer (the readout, D2): in the serialiser hook, when `lens_find()` is non-zero, no electronic lens, and ctx focal numerator is 0, write the profile name into ctx+2564 (LensModel, 32 B, NUL padded). Nothing else is written. #69 / #70 add focal length and aperture to the same stub.

### 3.2 File `LENS/LENSES.TXT` (8.3 name `LENSES  TXT`, folder `LENS       `)

```
# comment
NAME,FOCAL,APERTURE[,KEY]
HELIOS 44-2,58,2
INDUSTAR 50,50,3.5
```
One line per lens, max 8 accepted lines, file read up to 1,024 B (a longer file is cut; the cut line is rejected). LF or CRLF. Rules (all or nothing per line; a rejected line is counted, never partly stored):

| Field | Rule |
|---|---|
| NAME | 1-31 printable ASCII (0x20-0x7E) except `,`; trailing spaces trimmed; stored NUL padded to 32 B |
| FOCAL | integer 1-2000 (mm) |
| APERTURE | empty (unknown) or decimal `N`, `N.N`, `N.NN` in 0.70-99.99 (stored x100). Not validated against real lenses |
| KEY | optional integer that must be one of the 36 stock list values; **default = the stock list value nearest to FOCAL** (ties: the lower). The **key must be unique**: a later line with a taken key is rejected (the owner adds `,KEY` to resolve it) |
| Other | a 5th field, a bad number, an empty NAME, leading BOM, NUL byte = line rejected. Blank lines and `#` lines are ignored |

The key is what the stock menu can select (the stock list has no 58 mm); FOCAL is what #69 writes (the true value).

### 3.3 Data format in RAM (read and written **only through the uncached alias 0xAF…**, as v22-v25 state bytes are; never through 0x6F…)

Table at **0xAF339500**, 336 B (explicit `.data` init of the header; no `.bss`):

| Offset | Size | Field |
|---|---|---|
| +0 | u32 | `magic` = 0x534E454C ("LENS" little-endian), **written last** by the loader (a consumer that sees it sees a complete table); 0 at boot |
| +4 | u8 | `n` accepted profiles, 0-8 |
| +5 | u8 | `skipped` rejected lines (saturates at 255) |
| +6 | u8 | `status`: 0 not run, 1 loaded, 2 no file (status 0x0E0C / 0x0E00), 3 read error, other status |
| +7 | u8 | 0 |
| +8 | 8 B | reserved (0) |
| +16 | 8 x 40 B | profile: +0 u16 `key`, +2 u16 `focal` (mm), +4 u16 `f100` (0 = unknown), +6 u16 `dist` (reserved, 0; cm, 0xFFFF = infinity), +8 char[32] `name` |

Everything else of this build: boot buffer **0xAF339000-0xAF3393FF** (1,024 B, 512-aligned, boot only) plus a sentinel byte 0xAF339400; request block 0xAF339410 (48 B); state 0xAF339440 (`pass`, `done`).

### 3.4 Shared contract for #68 / #69 / #70 / #71

| Item | Contract |
|---|---|
| Entry table | `0x6F338000` hook entry `lens_lv`; **`0x6F338020` `lens_find`** (`call 0x6F338020,[],0`, returns a0 = profile pointer in the 0xAF alias or 0; clobbers d0, d1, a0, a1; keeps d2, d3, a2, a3); 0x6F338040-0x6F33807F reserved for `lens_select` / `lens_next` (#71) |
| EXIF stub | one stub at the serialiser hook, shared with FL-08 (section 7, clash 2). Apply only if `lens_find() != 0`, `u16 0x601E754E == 0` and ctx[2256..2259] == 0. #68 writes ctx+2564 (name); #69 ctx+2256 = {focal, 1}; #70 ctx+2264 = {f100, 100} when `f100` != 0 (MaxApertureValue 0x8C0 stays stock) |
| Select / reset (#71) | write the profile's `key` to tag 0x9122 (`0x6F1C044E`, or the item setter `0x6F39524F(388, key)` which also runs the dependants) and reset = any key without a profile. #71 owns the Fn value and the picker; the stock stepper 0x6F394534(388) would walk all 36 list values, so #71 must skip keys that have no profile |
| UTF-16 names for stock menus | not stored here. #71 builds `{u16 n, u16 1, UTF-16..., 0}` records from `name` if it repoints text-table entries as the SD loader does |

## 4. Patch sites (base `builds/e-p1-v25.json`, 193 ops; new spec, never edit an existing one; rows 1-2 change v25 ops in place, rows 3-6 are new: 197 ops)

| # | Address | Block-0 offset | Stock -> new | Size / budget | Label |
|---|---|---|---|---|---|
| 1 | 0x6F1B1A00 start-up stub | 0x205E0 | v25 op 2 (digit `5`, 18 B) -> same bytes with digit `6`: `8036fc8273da36afdd26ed36000004df0004` (as fl08) | 18 B | V |
| 2 | 0x6F52FB4E mov-task wrapper | 0x39E72E | v25 op 5 `dcb234c8ffcbcbcbcb` (jmp 0x6F1B3000) -> **`dcb284e0ffcbcbcbcb`** (jmp 0x6F338000, 4 nop). Stock bytes `3e5298fccc61d8d70a`. `lens_lv` calls `_lens_tick`, then `jmp 0x6F1B3000`: the v25 chain (SD loader, peaking, the 9 replayed bytes) is untouched | 9 B | V (v25 op), I (rel32 computed) |
| 3 | 0x6F567151 serialiser entry | 0x3D5D31 | `430c2c4949` -> **`dcaf0fddff`** (jmp 0x6F338100). Stub replays `mov a0,(12,sp)`, `mov 0x4949,d0`, calls the C consumer around saved a0/a1, `jmp 0x6F567156` | 5 B | V (bytes as FL-08), I (rel32) |
| 4 | 0x6F338000-0x6F338FFF `.text` (entry table first: `lens_lv` at 0x6F338000, `lens_find` at 0x6F338020, EXIF stub at 0x6F338100, C and `.rodata` after) | 0x1A6BE0 | 0xFF -> code from the ELF, `expect` = 0xFF x len | **budget 4,096 B; estimate 1.5-2.0 KB** | I |
| 5 | 0xAF339440 `.state` (`pass`, `done` = 0) | 0x1A8020 | 0xFF -> 0x00 0x00 | 2 B | I |
| 6 | 0xAF339500 `.table` header (`magic` 0, `n` 0, `skipped` 0, `status` 0, 8 reserved) | 0x1A80E0 | 0xFF -> 0x00 x16 | 16 B | I |

RAM that stays 0xFF in the image and is written at run time only: boot buffer 0xAF339000-0xAF3393FF, sentinel 0xAF339400, request 0xAF339410, table slots 0xAF339510-0xAF33964F. The camera copies the whole run from flash at reset (V, s0 README section 2), so the initial bytes are exactly the ops above. Offsets of other rows: 0x6F339000 = 0x1A7BE0.

**Free-space proof (V, 2026-12-08):** 0x6F338000-0x6F339E00 is 0xFF in stock; no 32-bit word with a 0x6F / 0xAF / 0x2F / 0xEF alias and no `dd` / `dc` rel32 anywhere in block 0 points into it; no op of any `builds/*.json` touches it (only s0 `.data` at 0x6F339E00). Fixed claim of this spec: **0x6F338000-0x6F3397FF (6,144 B: code to 0x6F338FFF, RAM 0x6F339000-0x6F3397FF)**. The builder re-asserts all of this.

## 5. Builder and tests (before any camera)

1. `research_notes/E-P1 manual lens profiles/build_lens.py` (pattern of `E-P1 2.6 stage 0/build_s0.py`): reads `builds/e-p1-v25.json`, asserts every `expect`, replaces v25 ops 2 and 5, adds ops 3-7 from the ELF with `tools/elf_ops.py`, asserts the claimed range is 0xFF and unreferenced, writes `builds/e-p1-v26-lens.json` (no pin until the camera passes). Link script `lens.ld`: `code` 0x6F338000 length 0x1000, `data` 0xAF339000 length 0x800, `ASSERT(SIZEOF(.bss)==0)`.
2. Sources `src/`: `lens.c` (parser, key rule, loader, `lens_find`, `lens_exif`), `entry.S` (`lens_lv`, EXIF stub), `fw.S` (thunks: `fw_get` 0x6F1C0401 as in s0; `fw_read_file` = `call 0x6F1BC9E7,[d2,d3,a2,a3],76` with d0 0x22660EA5, d1 114, a0 request, as `loader6.s`), `lens.ld`.
3. **Host reference** `tools/lens_profiles.py` (standard library): the same grammar and key rule in Python, used to make fixtures and to cross-check the C parser output byte for byte.
4. **Simulator tests** (`mn10300-elf-run` rig of s0, `test/run.sh`): a fake `0x6F1BC9E7` serving fixtures by name (status 0x0E0C / 0x0E00 / 0x0D0E), a fake getter returning a chosen tag 0x9122, register / stack canaries. Cases: valid 1 / 4 / 8 / 9 lines; every rejection rule one by one; duplicate key; nearest key for 25 (24), 58 (55), 32 (30), 17 (16, a tie takes the lower), 1500 and 4 (clamp to 1000 and 8); explicit KEY not in the list; CRLF, BOM, tab, NUL, 1,023 / 1,024 / 1,025 B files; no file; the table is complete before `magic` is set; `lens_find` hit / miss / `n` = 0 / key 0xFFFF (signed read); `lens_exif`: electronic lens present, focal numerator non-zero, no profile, name of 1 / 31 chars, no write outside ctx+2564..2595, d2/d3/a2/a3/sp preserved, replayed bytes reach 0x6F567156. **Differential test:** C parser output equals `tools/lens_profiles.py` for 200 generated files.
5. **Serialiser test:** extend FL-08's `emu_serialiser.mjs` to put a name at ctx+2564 and assert the TIFF holds it at the LensModel entry for JPEG types 0 / 1 and ORF type 2, with the real 0x6F567151 (this turns 2.3's "I" into "V").
6. **Mutation:** builder and `lens_profiles.py` with `mutmut` (`tools/pyproject.toml`); the C code with the throwaway text mutator of s0 (operators, constants, dropped checks) run against the simulator cases; report score and every survivor as a missing test (write it) or an equivalent mutant (say why).
7. **CRAP**, threshold 30: split into `parse_line`, `parse_int`, `parse_f100`, `pick_key`, `load`, `lens_find`, `lens_exif`, each complexity <= 10; coverage from the simulator cases; report per function.
8. `python3 -I tools/make.py builds/e-p1-v26-lens.json` must differ from stock only at the listed sites.

## 6. Camera test checklist (owner)

Set up: language English, **RAW+JPEG**, an empty card, a manual lens on an adapter, exiftool on the computer. `tools/photo_check.py` as in `docs/camera-checklist.md`.

| # | Do | Pass if |
|---|---|---|
| **M1** (stock or v25, no flashing) | Menu and Live Control with the manual lens: open IMAGE STABILIZER (OFF and I.S. 1) and look for **FOCAL LENGTH**. Note where it is, whether it shows with IS OFF and with no lens, its values, and whether the value is kept after power-off | The path and the list (expected: the 36 values of section 2.1, default 50) are written down. **If it is unreachable with IS OFF, D1 option A fails: go to B or C** |
| **M2** (stock or v25) | Shoot 3 manual-lens JPEG+ORF. `exiftool -a -G1 -s -FocalLength -FNumber -MaxApertureValue -LensType -LensModel -LensSerialNumber` | The stock values are recorded: expected FocalLength 0, LensType 0 (I). This is the "native data unavailable" baseline |
| C0 | Flash the build, restart, MENU > Setup > FIRMWARE | BODY 2.6 |
| C1 | No `LENS/` folder, shoot as M2 | EXIF identical to M2; start-up as v25 |
| C2 | `LENS/LENSES.TXT` with 4 lenses (keys 24, 35, 50, 135, one aperture empty), set IS FOCAL LENGTH to each key, shoot each | LensModel = that lens name, in JPEG and ORF; focal and aperture tags as M2 (this build writes the name only) |
| C3 | File with bad lines: empty name, FOCAL 0, FOCAL 2001, APERTURE 0.5, 6 fields, duplicate key, a 32-char name, a 9th lens | Only the valid lines act; the rest never appear; the other lenses still work |
| C4 | Power off and on with a key set | The same name appears, no re-selecting |
| C5 | Key with no profile (e.g. 55); then 50 again | Stock EXIF, then the 50 mm name |
| C6 | Fit an electronic lens, same key | LensModel, FocalLength, LensType are the lens's own (as stock); remove it: the profile name returns |
| C7 | Edge files: empty, 1,200 B, CRLF from Windows, UTF-8 BOM, card removed at power-on | No hang, stock EXIF, no other setting changed |
| C8 | Copy the card, `photo_check.py`, `exiftool` on 10 files | 0 new errors; ORF opens; **no change in any other tag** against M2 |
| C9 | Regression: `docs/camera-checklist.md` rows 1-13; ART film name still works if combined with fl08 | All pass |
| C10 | Hold OK at power-on with v25 alone in `DCOLYMP` | Updater runs (recovery) |

## 7. Cross-spec clashes (for `docs/specs/README.md`)

1. **Claimed free space:** `0x6F338000-0x6F3397FF` (code to 0x6F338FFF, RAM 0xAF339000-0xAF3397FF), #67. Inside the s0 run 0x6F334200-0x6F339E00 that #17 / #42 / #48 / #49 / #50 / #51 link as one image from 0x6F334200: **they must cap their `.text` at 0x6F337FFF** (s0.ld `code` LENGTH 0x5C00 -> 0x3E00 when merged; #49 already asserts 0x1000). Not clashing: #48 0x6F336000-0x6F3361FF, #49 0x6F334200-0x6F335200, FL-08 0x6F33A000+, #117 0x6F33D000+.
2. **Serialiser hook 0x6F567151 (offset 0x3D5D31)** is FL-08's (pinned). A merged build keeps FL-08's op and chains: FL-08's stub ends `jmp 0x6F567156`; change that final jump to the lens stub and let the lens stub end with the replay-free `jmp 0x6F567156` (the replayed bytes stay in FL-08's stub). #68-#70 must use this chain, not a second hook.
3. **mov-task wrapper hook 0x6F52FB4E (offset 0x39E72E):** v25, s0 and every s0-line spec rewrite it. In an s0-based merge drop op 2 and add `call _lens_tick,[],0` to `s0_lv` in `entry.S`.
4. **Start-up digit op 0x205E0:** fl08, s0 and this spec all set the digit. One build, one digit.
5. **Persistent settings:** this spec adds **none** (it reuses stock setting 388). Settings 30, 399, 264 stay with ZEBRA / PK LVL / PEAKING; 265 with #50 P1. Option B in D1 would need #49 / #50 to free one.
6. **Fn value ids** (#71): none claimed here. #71 picks one after checking every table (#66 warning on element ids 3884-3939).

## 8. Decide before build

| # | Decision | Options and what decides it |
|---|---|---|
| D1 | **Selection key and persistence** | **A (recommended): the stock IS FOCAL LENGTH setting 388 as the key** (this spec). Needs M1 (reachable with IS OFF and no lens?). **B:** a new row, only if #49 / #50 free setting 30 or 399 (no spare exists). **C:** a state file `LENS/ACTIVE.BIN` written with cmd 0x71: rejected for v1, because the file task has no FAT lock that was found and a write while a photo is saved could corrupt the card (U). **Not persistent** (profile 1 at every boot) fails AT1 |
| D2 | Readout of #67's own test | Recommended: include the #68 LensModel stub (this spec). Alternative: merge #67 and #68 into one issue / one build. Without a consumer nothing is visible |
| D3 | Folder and name | `LENS/LENSES.TXT` proposed; alternative `LOOKS/LENSES.TXT` (no new directory, one lookup less) |
| D4 | Max lines | 8 proposed (RAM 336 B; the key list has 36 values). More needs a bigger buffer and table |
| D5 | Duplicate focal lengths | Proposed: the nearest key, a taken key rejects the line, explicit `,KEY` resolves it. Alternative: reject duplicate FOCAL |
| D6 | "Native data unavailable" test | Proposed: lens flag 0x601E754E == 0 **and** ctx focal numerator == 0. Settled by M2 |
| D7 | Version digit | 6 (as fl08 / s0) |
| D8 | Optional focus distance | Stored as reserved `dist`, never written: no EXIF tag (section 2.3) |
| D9 | MaxApertureValue 0x8C0 for #70 | Stays stock (needs 2 log2(F) x 256 in fixed point); decide with #70 |

## 9. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| IS FOCAL LENGTH is not reachable (IS OFF, no lens) | no way to select a profile with the stock UI: D1 B / C | **U** (M1) |
| Setting 388 is also given to the stabiliser (tag 0x2032): choosing a key changes what a healthy stabiliser assumes | wrong IS focal length by at most the key step | I (V code); none on a body with IS OFF |
| The file read blocks the mov task (stack and time of one RPC in the mov task) | late first live view, once | I (the v25 loader does the same); U |
| Second EXIF region not proven on a camera | LensModel missing or a corrupt maker note | I; test 5 and C2 / C8 decide |
| ctx focal == 0 does not hold on this adapter | name written over an electronic lens, or never written | U (M2, C6) |
| A bad parser byte | wrong text in EXIF only (32 B writes, bounds tested) | I |
| Clashes in section 7 | corrupt data in a merged build | V today (asserted by the builder) |

Rollback: hold OK at power-on with v25 (or stock) alone in `DCOLYMP`. Both hooks (0x6F52FB4E, 0x6F567151) are in segment B, after the card-update decision 0x6F1BB018 (V, s0 and FL-08 notes), so the OK-held updater is unaffected. Set Picture Mode to a stock entry before flashing other firmware (README).

## 10. Effort

**M.** About 250 lines of C, 60 lines of assembly, a host parser and a builder copied from s0. Camera work is M1 and M2 first (no flashing, 15 minutes), then C0-C10. #68 is then S (the stub exists), #69 and #70 are S each, #71 is M and needs #66's Fn model.
