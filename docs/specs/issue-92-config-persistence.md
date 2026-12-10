# Spec: issue #92 (PL-10), feature configuration that survives power-off: one versioned, checksummed, two-slot record in the camera's own settings store. Builds `e-p1-v26-cfg0` (probe), `e-p1-v26-cfg`, `e-p1-v26-cfgr`

Issue: https://github.com/Ilia/pen-ep-mods/issues/92 (PL-10 "Plugin configuration persistence", P2). Prerequisites named in the issue: PL-03, PL-06 (#88), PL-12; PL-03 and PL-12 drop out under the in-firmware framing (I).
Date 2026-12-08. Static research. Nothing built, flashed or run on the camera. The scratch reads are in `scratchpad/research/92/` (disassembly helpers, list walker); the repo was not edited except this file.
Labels: **V** read from the bytes (address given) or a camera-passed note, **I** inferred, **U** needs a camera measurement.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Stock = `OLY_E_068_1402_0000_0000.BIN`.

**Framing (owner, 2026-12-07, comment on #92):** features are built into the firmware. There are no runtime plugins. "Plugin configuration" therefore means **the saved preferences of built-in features** (overlay toggles, Auto ISO limits, interval defaults, ...). This spec is the one place that stores them, so no feature invents its own byte, and none takes a stock setting that stock code reads.

## 0. Verdict

| Question | Answer |
|---|---|
| Feasible? | **Yes, with one camera measurement (C0).** The camera already saves a 5,000-entry table (tag 0x85D4) in its settings store, and 690 of its entries are never used (V). Our code can keep one record there. Whether power-off saves it with no menu action is **U** (C0). |
| Where does it live? | **Stock settings store (the MODE device), not the SD card.** It is camera-saved, needs no card, no file write, no new hook. SD write is unproven (#88 stage B) and a card file cannot be replaced atomically (V, #88 2.1). The SD mirror is an optional later stage (D6). |
| Hooks | **None** in the base build (lazy init, no tick). One optional 7-byte hook for ALL RESET (stage `cfgr`). |
| Size | code <= 512 B (estimate 340 B, I), RAM 8 B, **no new setting, menu row, element, text or Fn value**. |
| Effort | **S** for the probe (`cfg0`), **M** for the store (needs the #84 C layer, S1). |
| Finding that changes other specs | **Setting 265 (tag 0x9A31) and 279 (tag 0x9B11) are read by stock code** (section 2.3). #50's P1 (3 bits in 265) would feed a stock code path. Use this store (field F0) instead. |

## 1. Goal and acceptance (issue PL-10-AT1..AT4 mapped)

Persist feature configuration using versioned bounded records with integrity checks, safe defaults and recoverable interrupted writes; no LUT management (FR1). Native behaviour and stored settings unchanged when the feature is off; no new persistent *setting* (FR2). Validate before changing state; never a partial mutation (FR3).

| ID | Issue wording | Pass if (this spec) |
|---|---|---|
| AT1 | valid config survives restart; malformed version / checksum and interrupted write use last valid or default; disabled plugin ignored; no unrelated settings damaged | Simulator: cut the write after each of its 32 stores, then "boot": result is the old record or the new one, never a mix (section 6.3). Flip any bit of either slot: the other slot or the defaults. Camera: T2, T3, T5. "Disabled plugin ignored" = a field no built feature reads is carried but never acted on. |
| AT2 | invalid inputs, incompatible contexts, baseline when disabled | `id >= 30` rejected, no write; unknown version = defaults, nothing written until the first `cfg_set`; build without any consumer = zero writes to the table (T1, simulator log of every prm call) |
| AT3 | regression | `docs/camera-checklist.md` rows 1-13, ALL RESET, Reset1/2, Myset recall, power cycle, OK-held updater (section 7) |
| AT4 | evidence | sha256 of stock and each build, simulator log, digit table of T1-T6, open items listed |

Non-goals: LUT data (#119 / #26 / #27 own the card), card write (#88), user-editable text files (#59, #67, #29, #30, #36 keep their own parsers), per-feature menus, a settings UI, config import / export (D6), encryption.

## 2. Facts the design stands on

### 2.1 The stock settings store (V from bytes, 2026-12-08)

| Fact | Address | Label |
|---|---|---|
| Tag layer. **Getter** `0x6F1C0401`: d0 = tag, d1 = index (u16), a0 = 0 (then it finds the record with `0x6F1BFB67` and uses its data pointer, `(4,rec)`); returns d0. **Setter** `0x6F1C044E`: d0 = tag, d1 = index, a0 = 0, a1 = value. Element width from the tag: `tag & 7` = 4 -> u32, 2 -> u16, else u8 (`0x6F1C053F` get, `0x6F1C057E` set). **No bounds check on the index and no dirty flag**: the setter is a plain store into the RAM copy | 0x6F1C0401-0x6F1C0422, 0x6F1C044E-0x6F1C046C, 0x6F1C053F-0x6F1C059C | V |
| Info API `0x6F34CA1E` (get id) / `0x6F34CA65` (set id, value) map ids 0-430 to tags with the table `0x6F3E4850` (4 B per id: tag u16, index u16): 264 -> 0x9A21, 265 -> 0x9A31, 279 -> 0x9B11. Not used by this spec | 0x6F34CA1E, 0x6F34CA65, 0x6F3E4850 | V |
| Four saved devices, each with a ROM registration list and a RAM copy. Set up at start-up: FLASH handle 0x601E5958, list 0x6F2B8C74, copy 0x601A5950 (128 KB); CPRAM 0x601E595C, list 0x6F2B0944, copy 0x601A4114 (6 KB); EEROM 0x601E5960, list 0x6F2D298C, copy 0x601C5950 (64 KB); **MODE 0x601E5964, list 0x6F2D4974, copy 0x601D5950 (64 KB)** | 0x6F1BFCB3-0x6F1BFE56; size test 0x6F1C03A2-0x6F1C03B1 | V |
| List layout: 8-byte header, then records `{tag u16, count u16, default bytes, padded to 4}`, ended by tag 0. Walked for the MODE list: **530 records, ends 0x6F2DC074, 30,456 B** of the 65,536 B copy. It holds the settings the owner knows: 0x3081 aspect (0x6F2D4A14), 0x81F1 zebra (0x6F2D4BD4), **0x85D4 (0x6F2D4E24, count 5000, u32, 20,004 B)**, 0x8612 Fn assignment (0x6F2D9C60), 0x8B54 (500, u32), 0x8B64 (1000, u32), 0x9481 picture mode (0x6F2DBA6C), 0x9A21 PEAKING, 0x9A31, 0x9B11 (0x6F2DBD44 / 4C / BC) | lists above | V (walk reproduces every known record and ends on a zero tag) |
| Command entry `0x6F1C0662(a0 = 6 u16 words {op, CPRAM, FLASH, EEROM, MODE, x})`: op 0 load (0x6F1C0699; the start-up call at 0x6F1BFF10 passes `{0,1,1,1,1,1}`), **op 1 save** (0x6F1C07BC; its device writer 0x6F1BEDAE is called at 0x6F1C07CA, 0x6F1C0842, 0x6F1C087D), ops 2 and 3 other (0x6F1BEFC4, 0x6F1C08AB). Op 1 = save is I from the callers (see the next rows); loading copies each saved record into the RAM copy at start-up (0x6F1BFFF5 loop) | 0x6F1C0662-0x6F1C0698 | V |
| **Two stock handlers save the MODE device and nothing else, then call `0x6F1A11EF(0)` and spin** (`bra self`): `0x6F28F7AF` (call 0x6F28F7D3) and `0x6F565150` (call 0x6F565171); struct `{1,0,0,0,1,0}`. Both have no direct caller (entered by table or jump). That is the shape of a power-off path | 0x6F28F7AF-0x6F28F7E2, 0x6F565150-0x6F565180 | V (code), **I** (power-off) |
| Other saves: `0x6F34CD1E` saves EEROM + MODE (13 callers, e.g. 0x6F34C7D1, 0x6F34D1FC, 0x6F377A32, 0x6F3B5386); `0x6F350686` saves EEROM only (callers 0x6F3A07F2, 0x6F3CDF76) | as listed | V |
| Camera-passed: a menu-chosen dormant setting (264, same MODE list) **is kept across power-off** | `bodies/e-p1/NOTES.md` 2026-12-05 `e-p1-no-ibis-peaking-menu-row` | V camera |
| What the camera test did **not** show: whether a value written by *our code* with no menu action is saved. The menu path probably commits on menu exit (0x6F34CD1E), the setter does not | - | **U** (C0) |

### 2.2 The spare entries of tag 0x85D4

| Fact | Address | Label |
|---|---|---|
| 0x85D4 is the slot array: index = slot * 862 + bank * 431 + id, slots 0-4 (RESET1/2, MY MODE1/2, current), ids 0-430. Largest index used = 4 * 862 + 861 = **4309**; the copy loops move exactly 862 entries | 0x6F34CBE7 (slot -> working), 0x6F34CC1B (working -> slot), 0x6F34CC4F (slot get) | V |
| The tag is named by 12 literal references in block 0: the three above plus 0x6F378D26, 0x6F378D57, 0x6F378D88, 0x6F37902A, 0x6F379623, 0x6F38F7BF, 0x6F38F7DD, 0x6F38F7FF, 0x6F38F821. The four I read (0x6F378D26, 0x6F37902A, 0x6F379623, 0x6F38F7BF) are debug dumps with index `slot * 431 + id`. No info id maps to 0x85D4. ALL RESET (0x6F38D4DC) clears slots 1-4 and writes defaults for ids 0-430 in slots 0 and 1 only | as listed | V (four read), I (the other eight follow the pattern) |
| **Indices 4310-4999 = 690 u32 = 2,760 B are never read or written by stock code.** They are already inside the 20,004 B record, so using them adds **zero bytes** to the saved image | - | V (no reader found), U (that stock never indexes them: C1 reads them all as 0) |
| Default of every entry is 0 (inline defaults all 0) | 0x6F2D4E24 | V |

### 2.3 Why not a stock setting byte (new, corrects #49, #50, #67, #77)

| Fact | Address | Label |
|---|---|---|
| **Setting 265 (tag 0x9A31) has stock readers:** `0x6F38607D` and `0x6F386151` (function-pointer entries 0x6F4675E0 and 0x6F4675F4) and the function at `0x6F3863C3` start with `mov 265,d0; call 0x6F34CA1E; cmp 0; bne; ret`. With 265 == 0 they return at once; non-zero lets the stock path run (it reads settings 36, 41, 40, 252, 61, 122 and calls 0x6F386477) | 0x6F386080, 0x6F386156, 0x6F3863C8 | V (code), **I** (effect) |
| **Setting 279 (tag 0x9B11) is read** by the tag getter at 0x6F2055F8, 0x6F20AE88 and 0x6F218718 (the 0x6F20xxxx live-view exposure code) | as listed | V (code), I (effect) |
| #50 P1 stores 3 bits in 265 and #49 / #67 / #77 count 265 / 279 as candidates. Both would change stock behaviour when non-zero | `issue-50-overlay-toggles.md` 3.2 | Consequence: the spare-entry store below, not 265 / 279 |

### 2.4 Contracts reused and what each gives (no new hooks)

| Contract | Use here |
|---|---|
| #84 C layer | the C module links into `core_cold` through `sdk/build.py`; three `fw_api.toml` rows (below); no `.bss`, every variable has an initial value; **no tick**: init is lazy |
| #88 SD | **not used** in base builds. Stage 2 (D6) only, through `sd_put` |
| #86 overlay, #87 keys, #90 pipeline | **not used**. #50 reads its field with `cfg_get` and writes with `cfg_set` from its own tick |
| s0 canary digit 0xAF36DA73 (FIRMWARE minor digit) | the probe's and the store's self-test result |

New `fw_api.toml` rows (one row = thunk + prototype + fake): `prm_get` 0x6F1C0401 (d0 tag, d1 index, a0 = 0, ret d0), `prm_set` 0x6F1C044E (d0 tag, d1 index, a0 = 0, a1 = value; the thunk loads a1 from a third argument block, #84 D4), `prm_save` 0x6F1C0662 (a0 = struct pointer; only for D3).

## 3. Design

### 3.1 The record (u32 words in tag 0x85D4)

Two slots at the **tail** of the array, 32 words (128 B) each. Slot A = indices **4936-4967**, slot B = **4968-4999**. Indices 4310-4935 (626 words) stay unclaimed.

| Word | Content |
|---|---|
| w0 | header = `0x4350 << 16` (magic "PC") `\| ver << 8 \| seq`; `ver` = 1; `seq` u8, wraps |
| w1-w30 | **fields F0-F29**, u32 each. **0 means "default" for every field** (rule 4 below) |
| w31 | CRC-32 (poly 0xEDB88320, init and xor-out 0xFFFFFFFF) over w0-w30 as 124 little-endian bytes |

Rules.
1. A slot is **valid** iff magic and ver match and the CRC matches. Anything else is invalid.
2. **Boot choice:** both valid -> the one with the newer `seq` (`(a - b) & 0xFF` in 1..127); equal -> A. One valid -> it. None -> defaults (all fields 0), `act = 0`.
3. **Write** (`cfg_set`): never touches the active slot. Copy the 30 words of the active slot (zeros if none) into the other slot with field `id` replaced, feed w0 (new seq) and the 30 words to the running CRC, store w1-w30, **then w31, then w0**. `act` flips only after the last store. A stock save that snapshots the table mid-write sees the old slot intact (valid) and the new one incomplete (CRC fails): the old record wins. That is the "recoverable interrupted write".
4. **Field encoding:** each owner defines its field so that 0 = its default. New fields use words that were 0 before: **adding a field needs no version bump**. `ver` changes only if the meaning of an existing field changes.
5. Unknown `ver` (a record written by a newer build): treated as invalid, defaults used, and the next `cfg_set` overwrites (D5 default).
6. `cfg_set` of the value already stored writes nothing (no churn).
7. **Task rule:** `cfg_set` and `cfg_reset` only from the mov-task tick (one writer, like #88 R1); `cfg_get` from any task (reads only the active slot; `act` is a single byte flipped last).

### 3.2 API (C, shared image conventions of #84; d0 / d1 arguments only)

```c
#define CFG_N 30
uint32_t cfg_get(uint8_t id);              /* 0 when id >= CFG_N or no valid record */
uint8_t  cfg_set(uint8_t id, uint32_t v);  /* 0 stored, 1 bad id, 2 unchanged (nothing written) */
void     cfg_reset(void);                  /* hdr of both slots := 0: defaults */
/* optional, D3: */ void cfg_commit(void); /* prm_save with {1,0,0,0,1,0}: MODE device now */
```
State, 4 B plus spare: `inited`, `act` (0 none, 1 A, 2 B), `seq`, spare. Linker-placed in `data_b` (8 B budget, D8). `cfg_get` / `cfg_set` call `cfg_init()` first when `inited == 0` (two CRC checks over 124 bytes; idempotent, so a first call from two tasks is harmless).

### 3.3 Field registry (proposal, one table `sdk/features/cfg/cfg_fields.toml`, ids never reused)

| Id | Owner | Content | Default 0 means | Label |
|---|---|---|---|---|
| F0 | #50 / #49 | `ov_user` bits 2 BATT, 3 METER, 4 LABEL (CLEAN bit 7 is **not** saved) | all three off = v25 behaviour | proposal |
| F1 | #77 step C | per-mode HIGH / DEFAULT ISO limits (4 x 8 bit list indices) | stock limits | proposal |
| F2 | #81 | interval seconds (low 16) and count (high 16) | file values | proposal, optional |
| F3-F29 | free | | | |

A feature adopts a field in its own spec. Until then the field is unused and costs nothing.

### 3.4 ALL RESET (stage `cfgr`, D4)

Stock ALL RESET (0x6F38D4DC; callers 0x6F38FE99 and 0x6F652EE2, so one hook covers both) does not clear indices >= 4310 (V). Without a hook, overlay toggles survive an ALL RESET while every other setting returns to default. The hook: the call `dd 4e fc fb ff 00 04` (`call 0x6F34D155,[],4`) at **0x6F38D507** becomes a call to a 16-byte stub that runs `cfg_reset` and then the stock call. The stub must preserve d0, d1, a0, a1 because it is not known whether 0x6F34D155 reads them (U, simulator test). Reset1 / Reset2 / Myset recall copy ids 0-430 only (V, section 2.2) and leave the record alone: intended.

## 4. Patch sites (new specs; none edits an existing spec)

Base for `cfg0`: a copy of `research_notes/E-P1 2.6 stage 0/` (throwaway, as #52 plans) on `builds/e-p1-v26-s0.json`. Base for `cfg` and `cfgr`: `e-p1-v26-s0` through `sdk/build.py` (#84 S1).

| # | Build | Address | Block-0 offset | Stock -> new | Size / budget |
|---|---|---|---|---|---|
| 1 | cfg0 | probe C in the s0 pre-tick (20 lines) and the digit store. Once per boot: read indices 4310-4999 (any non-zero outside the two probe cells -> digit `4`); cells `P0` = 4936, `P1` = 4999: both 0 -> write `0xC0DE0001` / `0xC0DE0002`, digit `1`; `P0 == 0xC0DE0001` and `P1 == 0xC0DE0002` -> `P0 = 0xC0DE0003`, digit `2`; `P0 == 0xC0DE0003` -> both := 0, digit `5`; anything else -> digit `3` | in the s0 image | `s0_lv` pre-tick -> probe call | <= 192 B inside the stage-0 `.text` (0x6F334200..., its own assert) |
| 2 | cfg | `cfg` unit: `cfg_crc`, `cfg_slot`, `cfg_init`, `cfg_get`, `cfg_set`, `cfg_reset` (+ `cfg_commit` if D3) | 0x1A4FE0 | 0xFF -> code and rodata | **<= 512 B**: 0x6F336400-0x6F3365FF (estimate 340 B, I) |
| 3 | cfg | RAM state | 0x1A8A70 + linker offset | 0xFF -> explicit initial values (`inited = 0`, `act = 0`, `seq = 0`) | 8 B linker-placed in `data_b` 0xAF339E90-0xAF339FBF (D8) |
| 4 | cfg | digit self-test (build-time option): `cfg_set(29, 0x600DCAFE)` once, read back, digit = `'2'` ok / `'3'` fail | in row 2 | | +40 B inside the 512 B |
| 5 | cfgr | stub `cfg_reset_hook` | 0x1A51E0 | 0xFF -> code | 16 B at 0x6F336600-0x6F33660F (0x6F336600-0x6F3366FF held for it) |
| 6 | cfgr | 0x6F38D507 | 0x1FC0E7 | `dd 4e fc fb ff 00 04` -> `dd <rel32 to the stub> 00 04` | 7 B |

Free-space check (2026-12-08, after `git pull` at 0e7682b; every file of `docs/specs/` and the README table read): 0x6F336400-0x6F3366FF is 0xFF in stock (V, `b0.bin`) and inside #84's `core_cold` (0x6F336200-0x6F3367FF); #88 holds 0x6F336200-0x6F3363FF and #46 starts at 0x6F336800, so 0x6F336400-0x6F3367FF is unclaimed (grep of every spec for `0x6F3364`-`0x6F3367`: only #84 and #88 name this window). This spec takes 0x6F336400-0x6F3366FF (768 B: 512 B code + 256 B reserve for the `cfgr` stub and `cfg_commit`). **Clash to settle:** RAM. `data_b` is 320 B; #86 claims 0xAF339EC0-0xAF339F3F (128 B); #49 / #42 / #51 need about 140 B (README); that leaves 176 B before this spec's 8 B. No clash if #49's estimate holds; **decide before build D8**. The 690-entry table region is not a memory range: no other spec may take indices 4936-4999 of tag 0x85D4 (claimed in the README row).

## 5. New settings, menu, text, elements, Fn values

None. FR2 holds: no new persistent *setting* (the record lives inside an existing, unused part of an existing setting array), no menu row, no text id, no element id, no Fn value, no palette entry.

## 6. Build, tests, mutation, CRAP

1. Builder `research_notes/E-P1 cfg store/build_cfg.py` (pattern of `build_s0.py`, later `sdk/build.py`): asserts every `expect` (0x6F38D507 bytes for `cfgr`), the claimed range 0xFF in stock and in the base, no overlap with any README range, unit <= 512 B, `.bss` empty, the constants `TAG = 0x85D4`, `A = 4936`, `B = 4968` against the emitted code.
2. pytest: op list = base + rows exactly; the rel32 at 0x6F38D507 decodes to the stub; refuses a base with a changed `expect`. Reference model `cfg_model.py` (slot validity, choice, write order, CRC) equals the C result on 2,000 random record states.
3. Simulator (`mn10300-elf-run`, stage-0 rig, fake `prm_get` / `prm_set` over a 5,000-entry array; every call logged):
   - **cut after k stores, k = 0..32**, reboot (fresh `cfg_init`): value is old or new, never mixed;
   - flip each bit class (hdr, a body word, crc) of the active slot: the other slot or defaults; both slots bad: defaults, **no write** on boot;
   - `seq` 254, 255, 0, 1 order; equal `seq`; unknown `ver`; wrong magic;
   - `id` 0, 29, 30, 255; `cfg_set` with the stored value writes nothing (zero `prm_set` calls);
   - **every `prm_get` / `prm_set` has tag 0x85D4 and index in 4936-4999** (no other setting touched);
   - `cfg_reset` then `cfg_get` = 0 for all ids; `cfg_set` after reset alternates slots; d2 / d3 / a2 / a3 / sp preserved;
   - `cfgr` stub: d0, d1, a0, a1 preserved, then the stock call target reached.
4. Mutation: the repo's C text mutator over the unit (#84 S3 `sdk/tools/cmut.py`, or the stage-0 throwaway); target no survivor in the CRC polynomial / init / xor, the magic and ver compares, the `seq` compare, the index bases, the `id` bound, the store order (w31 and w0 last), the "unchanged" shortcut. `build_cfg.py` and `cfg_model.py`: mutmut. Every survivor named as missing test or equivalent. **Not run here: nothing is built.**
5. CRAP (threshold 30), estimated: `cfg_crc` 3, `cfg_slot` 5, `cfg_init` 6, `cfg_get` 3, `cfg_set` 7, `cfg_reset` 2, all far below 30 at full branch coverage (each branch has a simulator case). Measured with host gcov as #84 3.4. **Not measured here.**

## 7. Camera test checklist (owner; one stage per flash; spare card not needed, no SD use)

Digit = FIRMWARE minor digit (BODY 2.N). Read it from MENU > Setup > FIRMWARE after each power-on.

| # | Do | Pass if |
|---|---|---|
| **C0** (`cfg0`) | Flash. Power on, read digit. Power off **by the switch**, on, read. Again, on, read | boot 1 `1` (fresh, probe wrote two cells at indices 4936 and 4999), boot 2 `2` (**kept across power-off with no menu action**), boot 3 `5` (kept again, probe clears the cells), boot 4 `1`. If boot 2 shows `1`: **stop**, the store does not persist without a commit: go to D3 (`cfg_commit`) and repeat |
| C0b | After boot 1 pull the battery instead of switching off | expected digit `1` (value lost) or `2`; **record which**: this is the data-loss window |
| C0c | After boot 1 do ALL RESET, switch off, on | `2` expected (stock ALL RESET does not clear it, V code); record |
| C0d | After boot 1 set Reset1, Myset1 and recall them, switch off, on | `2` |
| C0e | Probe also reads all 690 spare entries at boot (indices 4310-4999) | all 0 on a never-probed camera (`1` path); otherwise the digit is `4` and the offending index is shown: **stop** |
| C0f | Stock firmware and back: flash stock after boot 1, then `cfg0` | record the digit (does a reflash wipe the MODE area?) |
| T1 (`cfg`) | Flash. FIRMWARE | BODY 2.2 (self-test ok), normal start, no consumer built = zero stored writes (simulator log) |
| T2 | With a test build that has a consumer on F0 (or the self-test): change, switch off, on | value kept; digit shows it |
| T3 | Corrupt one slot on purpose (a test build option writes a bad CRC into the active slot, then switch off, on) | falls back to the other slot or defaults; the digit says which; no hang |
| T4 | 20 power cycles with a change each time | `seq` runs, no growth in start-up time (phone at 240 fps vs `e-p1-v26-s0`) |
| T5 | Interrupted write: a build option makes the writer stop after k stores and spin; pull the battery; power on | old or new record, never a mix; digit says which |
| T6 (`cfgr`) | ALL RESET, then power-cycle | field back to default; every other setting as a stock ALL RESET (PEAKING LVL LOW is stock) |
| R | `docs/camera-checklist.md` rows 1-13; 10 RAW+JPEG shots then `photo_check.py` (no file path is touched, but run it); OK-held updater; menu, playback, Custom Menu A / B, Fn assignment, Myset / Reset save and recall | all pass; settings the owner had before are unchanged |

Regression list: rows 1-13, every stock setting after a round trip through MENU, ALL RESET and the Reset1/2 / Myset slots (they share the array), the OK-held updater, start-up time.

## 8. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| Power-off does not save with no menu action | config lost at power-off | U (C0); fallback D3 `cfg_commit` |
| A stock path indexes the array at >= 4310 | our record or a stock slot gets damaged | V none found in 4 of 12 sites read; U (C0e reads all 690 as 0; the simulator proves our indices) |
| Another task preempts a multi-store write | torn record | handled by the two-slot rule (V by design); simulator k-cut test |
| A stock save races our write | torn snapshot | same, I |
| A reflash or firmware reset wipes the MODE area | config back to defaults | U (C0f); harmless by design |
| Stock changes its mind on the table size in a later body | none: E-P1 only, stock 1.4 | V |
| `cfg_commit` blocks while the device writes | live view stalls | U (only if D3 is chosen; measure first) |
| ALL RESET hook breaks stock reset | settings not reset | I (7 B, preserved registers, simulator and T6); `cfgr` is a separate build |
| RAM claim collides in `data_b` | build refuses (linker assert) | V by builder |

Rollback: power off, hold OK at power-on with the previous file (stock or v25) in `DCOLYMP` (the card updater runs before any of this code, as for s0). The record is inside an existing array and cleared by `cfg_reset` or by the next build's C0 clear. Nothing on the card is touched. Pinned builds stay untouched.

## 9. Decide before build

| ID | Decision | Options / default |
|---|---|---|
| D1 | Backend | **stock array tail (default)**; SD A/B file (needs #88 stage B); settings 265 / 279 (**rejected**: stock readers, 2.3) |
| D2 | Geometry | 2 slots x 32 words at 4936-4999, 30 fields (default); more fields = bigger slots, nothing else changes (0 = default rule) |
| D3 | Explicit commit | none (default; rely on the stock power-off save, C0 decides); `cfg_commit` when C0 boot 2 shows `1`, called from the tick at most once per 2 s after a change and never in a capture (latency **U**) |
| D4 | ALL RESET | **decided 2026-12-10 (owner): leave the record alone in 2.7** (the stored feature settings survive CUSTOM RESET SETTING > RESET); a reset hook on the menu's real reset path is a later item. Releases take the store from `cfg`, without the `cfgr` hook |
| D5 | Unknown `ver` | overwrite on next set (default) or read-only until reset |
| D6 | SD mirror (#88 `sd_put`, files `CFG_A` / `CFG_B`, import only when the array record is invalid) | no (default); decide after C0f |
| D7 | Checksum | CRC-32 (default, 40 B) or CRC-16 |
| D8 | RAM 8 B | linker-placed in `data_b`; confirm with #49 / #42 / #51 totals |
| D9 | #50 P1 | move #50's persistence to F0 and drop the 265 byte (default); #50 must re-read 2.3 |
| D10 | Field table owner | `cfg_fields.toml`, one row per field, reviewed with the spec of the feature that adopts it |

## 10. For `docs/specs/README.md` (the coordinator adds these)

Clash index:

- **Feature configuration store (#92):** the one persistent home for built-in feature preferences is **tag 0x85D4, indices 4936-4999** (two 128-B slots, CRC-32, `cfg_get` / `cfg_set`, 0x6F336400-0x6F3365FF). No spec takes another index of 4310-4999 and none writes a stock setting for its own preference. #49 D2, #50 D1 (P1), #67 D1, #77 D4 and #17 D2 point here.
- **Settings 265 (tag 0x9A31) and 279 (tag 0x9B11) are not free (V):** stock reads 265 at 0x6F386080 / 0x6F386156 / 0x6F3863C8 (guards of functions at 0x6F38607D, 0x6F386151, 0x6F3863C3) and tag 0x9B11 at 0x6F2055F8, 0x6F20AE88, 0x6F218718. #50 P1 and the "dormant ids 265 / 279" notes in #77 and #49 are superseded.
- **ALL RESET 0x6F38D4DC (call at 0x6F38D507, block-0 0x1FC0E7, 7 B):** only #92 stage `cfgr` hooks it.
- **Power-off save:** stock saves the MODE device (settings, tag 0x85D4 included) in the handlers 0x6F28F7AF and 0x6F565150; nobody else hooks them.

Claimed free space:

| Range | Spec |
|---|---|
| 0x6F336400-0x6F3366FF (768 B: `cfg` unit <= 512 B at 0x6F336400-0x6F3365FF; `cfgr` stub and `cfg_commit` reserve 0x6F336600-0x6F3366FF), RAM 8 B linker-placed in `data_b`, **stock array tag 0x85D4 indices 4936-4999** (no image bytes), 7 B patch at 0x6F38D507 (`cfgr`) | #92 configuration persistence (`e-p1-v26-cfg0`, `e-p1-v26-cfg`, `e-p1-v26-cfgr`) |

## Builds: reproduce and rebuild

Checked 2026-12-09 on the Mac mini: the `make.py` and builder commands below were run and gave the sha256 in the table (the stock
files and the toolchain were already in place). The firmware files stay on that machine in `build/<name>/` (git-ignored, never published); the build spec is all that is needed to make one again.

| Build | Build spec | sha256 of `DCOLYMP/E0689999.BIN` | Pinned | State |
|---|---|---|---|---|
| `e-p1-v26-cfg0` | `builds/e-p1-v26-cfg0.json` | `f445236c574f831eb50e1e55ed2a717d51ece046161f3cce1993e5989ff0372a` | yes | not flashed alone: its question (does a stored value survive power-off?) answered yes by `e-p1-v26-cfgr` on a camera 2026-12-10; plan `docs/releases/e-p1-v2.7-cfg0-test.md` |
| `e-p1-v26-cfg` | `builds/e-p1-v26-cfg.json` | `6f04b6e5a32b8261a127843f3cf954f200308ac1c5f441cb07289a39ffd707e3` | yes | not flashed alone: covered by `e-p1-v26-cfgr` (2026-12-10), which contains it; **the store passed** (T1, T2, T5); plan `docs/releases/e-p1-v2.7-cfg-test.md` |
| `e-p1-v26-cfgr` | `builds/e-p1-v26-cfgr.json` | `0be44ae032c6eb075f9d301e86fdb4d629ad590f5370ae9f8c51b8b13de8d7d9` | yes | on a camera 2026-12-10: **store passed** (2.2, then 2.7 after power-off and a battery pull); the ALL RESET hook **not exercised**: the owner's Shooting 1 > CUSTOM RESET SETTING > RESET does not run 0x6F38D4DC (I). Hook dropped from 2.7 (owner); plan `docs/releases/e-p1-v2.7-cfgr-test.md` |

### 1. Firmware from the build spec

Python 3.9+, macOS or Linux; no compiler.

```sh
python3 -I tools/fetch.py e-p1            # the stock file OLY_E_068_1402_0000_0000.BIN into firmware/, sha256 checked
python3 -I tools/make.py builds/e-p1-v26-cfg0.json builds/e-p1-v26-cfg.json builds/e-p1-v26-cfgr.json
```

`tools/make.py` checks the stock file's sha256 and every `expect` byte, writes `build/<name>/card/DCOLYMP/E0689999.BIN` and prints its
sha256, which must equal the table. For a pinned spec it refuses to write anything else.

### 2. The build spec from its sources

Needs the C toolchain in `build/toolchain` (git-ignored, not in the repository): binutils 2.43.1 `as` / `objdump` for `mn10300-elf` (configure line in the README, "Layout"), then `tools/toolchain/build-ld.sh <scratch>` and `tools/toolchain/build-gcc.sh <scratch>` (GCC 16.2.0, 15-30 min); `tools/toolchain/build-sim.sh <scratch>` only for the simulator tests. `sdk/VERSIONS` pins the versions and flags.

```sh
python3 -I "research_notes/E-P1 cfg store/build_cfg.py" <scratch dir>           # builds and checks all three in the scratch dir (about 2.5 min)
python3 -I "research_notes/E-P1 cfg store/build_cfg.py" <scratch dir> --write   # the same, and writes the three pinned specs to builds/
```

Sources: `research_notes/E-P1 cfg store/src/` over the base `builds/e-p1-v26-s0.json` (its four ELF-built ops are replaced). The
builder prints one line per build with its sha256; each must equal the table.
