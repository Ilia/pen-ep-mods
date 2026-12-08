# Spec: issue #76, minimum shutter speed for Auto ISO (EX-01): `e-p1-v26-minss`

Issue: https://github.com/Ilia/pen-ep-mods/issues/76 (EX-01, P1). Prerequisite in the issue: ST-10 (#11, regression tests).
Date 2026-12-08. Static research plus a simulator test of the new code. Nothing built, nothing flashed, nothing written to `builds/` or `build/`.
Labels: **V** read from the bytes (address given) or run in `mn10300-elf-run`, **I** inferred, **U** needs a camera measurement.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Base spec for the new build: `builds/e-p1-v25.json` (never edit it).
Reference: EPM2Mod's E-PM2 study `third_party/EPM2Mod/experiments/2026-11-17-auto-iso-min-shutter/NOTES.md` (same exposure program, harness-run there).

## 1. Goal and acceptance (from the issue)

Make the slowest shutter speed that Auto ISO may use selectable, in the modes that use it, inside the ISO and exposure limits the camera already has. Stock behaviour and stored settings stay when the feature is not used.

| ID | Criterion | Pass if |
|---|---|---|
| AT1 | Decreasing light, fixed aperture (A mode, f/2.8 to f/4) | with ISO AUTO the shutter holds the chosen speed while ISO rises from DEFAULT to HIGH LIMIT; after that the shutter falls (documented fallback). Manual ISO, S and M unchanged |
| AT2 | Negative / fallback | flash on: stock exposure and sync speed; every stock SLOW LIMIT value (1/30 to 1/180) behaves exactly as stock; power cycle keeps the value; ALL RESET returns 1/60; no hang, no other setting changes |
| AT3 | Regression | `docs/camera-checklist.md` rows 1-13 on the new build, `tools/photo_check.py` 0 errors |
| AT4 | Evidence | sha256 of stock and build, EXIF readings (shutter, ISO, aperture, focal length, flash) of every test shot, open items |

Done when: Step 0 (section 8) is recorded; the build verifies (`make.py` expected bytes, unit tests, simulator test); AT1-AT4 pass on the camera; stock restore checked (ST-05, #6).

## 2. Facts

### 2.1 The setting already exists in stock (V bytes; behaviour I until Step 0)

| Fact | Where | Label |
|---|---|---|
| Custom Menu F (group 6 of screen 5) rows: FLASH MODE (24), 27, # X-SYNC. (177), **# SLOW LIMIT (273)**, 176. Row element 657 (label GUI 533 = text 477, `#` icon glyph + " SLOW LIMIT"), current value element 659, pop-up element 658 | group record 0x6F46E984; item->element table 0x6F4616D2 | V |
| Custom Menu E (EXP / ISO): EV STEP 90, METERING 2, AEL Metering 158, ISO 9, ISO STEP 221, **ISO-AUTO SET 175** (own screen: HIGH LIMIT, DEFAULT), **ISO-AUTO 360** (values [1,3]; the Korean help texts at block-1 0x53ECCC / 0x53ED0C say P/A/S only or all exposure modes), BULB TIMER, ANTI-SHOCK, BRACKETING | group record 0x6F46E960 | V (rows), I (ISO-AUTO meaning) |
| Tags (info id -> tag table 0x6F3E4850): 273 -> **0x9ABA**, 177 -> 0x94BA, 175 (HIGH LIMIT) -> 0x949A, 271 (DEFAULT) -> 0x9A9A, 360 -> 0x9FC1. They are the E-PM2's tags | table entries | V |
| Stock defaults (u32 table 0x6F49E3A8 + 4 x id): SLOW LIMIT 0x0600 = 1/60 (0x6F49E7EC), X-SYNC 0x0780 = 1/180 (0x6F49E66C), HIGH LIMIT 0x0900 = ISO 1600 (0x6F49E664), DEFAULT 0x0600 = ISO 200 (0x6F49E7E4), ISO-AUTO 1 (0x6F49E948) | table | V |
| Values are Q8 APEX: Tv 0x0600 = 1/60, 0x0780 = 1/180, 0x0800 = 1/250, 0x0900 = 1/500; Sv 0x0600 = ISO 200, 0x0B00 = ISO 6400 | lists, EPM2Mod notes | V (lists), I (scale) |
| SLOW LIMIT value list: 9 u16 at 0x6F49FE8E = 1920 1877 1792 1706 1621 1536 1450 1365 1280 = **1/180 1/160 1/125 1/100 1/80 1/60 1/50 1/40 1/30**. Value record 0x6F4A5110: `{273, 0x80, ptr 0x6F49FE8E, 0, n = 18 (bytes), 2, 0x0400, 0}` | bytes | V |
| X-SYNC list: 1/180 1/160 1/125 1/100 1/80 1/60 (6 values, 0x6F49FD46). HIGH LIMIT and DEFAULT lists: 16 values 1536..2816 = ISO 200..6400 in 1/3 steps (0x6F49FD24) | bytes | V |
| **Only one code reads tag 0x9ABA**: the settings->mode-block fill at 0x6F20B60E (`mov 0x9ABA,d0` ... `movhu d0,(24,a3)`). Other byte hits are misaligned data | scan of block 0 | V |
| op-52 value-text entry 75 at 0x6F461310: `{273, 0, list 0x6F460584, n = 9, handler 0x6F36331E}`; list = 9 x 12 B `{1, value, element}`: 1280..1920 -> elements 660..668 (draw 1/30 .. 1/180) | bytes | V |
| **Elements 669, 670, 671, 672, 673 exist for setting 273 and draw 1/200, 1/250, 1/320, 1/400, 1/500** (`{8,46,220,18,76,0xFF00,273,1,0,0, ptr}`, element pointers 0x6F400040 / 070 / 0A0 / 0D0 / 100; draw commands 0x6F3F2300 / 22EC / 22D8 / 22C4 / 22B0). No op-52 list, element list or item table names them; the only aligned hits of the ids are GUI-id fields of unrelated records. X-SYNC has the same set (elements 406-410) | element table 0x6F45AA0C | V (bytes, scans), I (unused) |
| Pop-up element 658 at 0x6F3FFCB0 (slot 0x6F45B454): 6 head records, 9 value records `{8,46,216,88,76,1, idx, 2, 0,0, cmd ptr}` (idx 0 = 1/180 ... 8 = 1/30), end record; element 659 follows at once, so it cannot grow in place | bytes | V |

### 2.2 The exposure program (V addresses; behaviour I from the E-PM2 harness)

| Part | Address | What | Label |
|---|---|---|---|
| Still-AE caller | 0x6F20B356 | builds the blocks on its stack, calls the fill (call at 0x6F20B365), two more block builders (0x6F20B83E, 0x6F20B9DE), the AE (call at 0x6F20B3A9) | V |
| Mode/set block fill | 0x6F20B3C8 .. `ret [d2,d3,a2,a3],48` at 0x6F20B83B; a3 = mode block (sp+44 is the set block) | V |
| Mode block fields | +6 `stb_onoff` (tag 0x83A1, 0x6F20B494; may be cleared at 0x6F20B505 after the tests at 0x6F20B4AB-0x6F20B4E0), +7 `strobe` = FLASH MODE (tag 0x8171, setting 24), +16 **X-Sync** (tag 0x94BA, 0x6F20B5AF), +20 HIGH LIMIT (0x949A, 0x6F20B5E8), +22 DEFAULT (0x9A9A, 0x6F20B5FB), +24 **Slow Limit** (0x9ABA, 0x6F20B60E), +38 last field (0x6F20B838). Same offsets as the E-PM2's mode block | V (bytes), I (names) |
| Still AE | 0x6F55E431 (the `exp_cal_still` of the E-PM2) | V |
| **tv_th** | 0x6F55E75A, 61 B, called at 0x6F55E482 (`call 0x6F55E75A,[d2,a2],12`), result stored at 0x6F55E48B (`movhu d0,(46,a0)`) | V |
| Rule | `t = max(256 log2(focal length equivalent), 0x0500 = 1/30)`; `tv_th = min(X-Sync, max(t, Slow Limit))`. Run in the simulator with the stock bytes against a model: 4,536 vectors, all equal | V |
| Corner resolvers | Av 0x6F55EA66, Sv 0x6F55EAB4 (mark 0x6400 -> mode+20 HIGH LIMIT, 0x6300 -> mode+22 DEFAULT, clamp ISO 100..6400), **Tv 0x6F55EAFA** (mark 0x6400 -> **mode+16 X-Sync**, 0x6300 -> tv_th, mark 0x9B00 = the user's Tv, capped by X-Sync when +6 == 1 && +7 == 1 && +9 == 0) | V |
| Program records | 21 x u16 = 42 B at 0x6F5A4E50 + 42 n: 10 Av, 4 Sv, 5 Tv corners, flag, key. **P (key 3) at 0x6F5A4ECE and A (key 4) at 0x6F5A4EA4: Tv = 1/4000 (0x0C00), X-Sync (0x6400), tv_th (0x6300), 60 s (0xFA00), tv_th**; Sport (key 8) has a fixed 1/500 (0x0900), key 41 1/250. Same records as the E-PM2 | V |
| Consequence | With flash off, P and A hold `tv_th` while ISO rises from DEFAULT to HIGH LIMIT, then the shutter falls (E-PM2 harness and its camera runs). So stock SLOW LIMIT (1/30 to 1/180) should already be a minimum shutter for Auto ISO, capped by the focal rule floor 1/30 and by X-Sync 1/180 | I (U until Step 0) |

### 2.3 Why a build is needed beyond 1/180

`tv_th = min(X-Sync, ...)` and the list stops at 1/180 = the X-Sync maximum, so stock cannot hold a faster minimum. The Tv corner "X-Sync" would also sit below a faster `tv_th`.

## 3. Design (two steps; the second is optional)

**Step A (no build)**: owner tests stock `# SLOW LIMIT` (Custom F) as the Auto ISO minimum, 1/30 to 1/180 (section 8, Step 0). If 1/180 is enough, close the issue with a README note.

**Step B (`e-p1-v26-minss`)**: five more values 1/200, 1/250, 1/320, 1/400, 1/500 in the same SLOW LIMIT row, plus 26 B of code:

- Data only: the value list, op-52 list and pop-up get five entries each; the five elements 669-673 already draw them. No new setting, no new row, no new text, no new element id (ids are scarce: #66 and #117 fight over them; 3884-3934 are not free, see section 6).
- Code: at the end of the fill, if `mode+6 == 0` (flash not on) and Slow Limit > 0x0780, copy Slow Limit into the X-Sync field (mode+16). The stock rule then returns the Slow Limit, and the Tv corner "X-Sync" becomes the Slow Limit too, so the P and A corners stay in order (1/4000, S, S, 60 s, S). Every stock value (<= 0x0780) and every flash-on case is bit-identical to stock (checked in the simulator).
- Order in the list: fastest first (1/500 ... 1/30), as the stock list runs from 1/180 down.
- Persistence: the existing setting 273 (camera saves it; ALL RESET default 1/60 unchanged, table 0x6F49E7EC). A value above 1/180 left in the camera is harmless under stock firmware (X-Sync caps it) but shows no text there; the notes say to set 1/60 before flashing other firmware.

Rejected: a new row (no dormant setting left, see #50 s2); a PEN-F-style replace rule (slower than 1/30 or 1/(2f)) needs a 640 B rewrite as in the E-PM2's `lss-core`: out of scope, D4; patching `tv_th` itself (needs a 5-B jmp over its call sequence, a replay of three instructions and does not move the X-Sync corner: the E-PM2 prototype left corners out of order).

## 4. Patch sites (all offsets block 0; `expect` = bytes read from the v25 image)

| # | Address / offset | Stock -> new | Size |
|---|---|---|---|
| 1 | 0x6F20B838 / 0x7A418 | `f8 53 26 df f0 30` (`movbu d0,(38,a3)`; `ret [d2,d3,a2,a3],48`) -> `dc 88 58 12 00 cb` (`jmp 0x6F3310C0`, nop). No branch targets 0x6F20B838-0x6F20B83B (scan of block 0) | 6 B |
| 2 | 0x6F3310C0 / 0x19FCA0 | 0xFF x 26 -> `f85326 f84706 a500 c90f f86318 18 fac88007 c305 f87310 dff030` (listing below) | 26 B |
| 3 | 0x6F331100 / 0x19FCE0 | 0xFF x 28 -> value list u16 x 14: 2304 2218 2133 2048 1962 1920 1877 1792 1706 1621 1536 1450 1365 1280 (`0009 aa08 5508 0008 aa07 8007 5507 0007 aa06 5506 0006 aa05 5505 0005`) | 28 B |
| 4 | 0x6F4A5114 / 0x313CF4 | `8e fe 49 6f` -> `00 11 33 6f` (value record 273: list pointer) | 4 B |
| 5 | 0x6F4A511C / 0x313CFC | `12 00` -> `1c 00` (n = 28 bytes) | 2 B |
| 6 | 0x6F331140 / 0x19FD20 | 0xFF x 168 -> op-52 list, 14 x `{1, value, element}` ascending by value: 1280->660 ... 1920->668, 1962->669, 2048->670, 2133->671, 2218->672, 2304->673 | 168 B |
| 7 | 0x6F461314 / 0x2CFEF4 | `84 05 46 6f` -> `40 11 33 6f` (op-52 entry 75: list pointer) | 4 B |
| 8 | 0x6F461318 / 0x2CFEF8 | `09 00 00 00` -> `0e 00 00 00` (count 14) | 4 B |
| 9 | 0x6F331200 / 0x19FDE0 | 0xFF x 504 -> pop-up 658 re-issued: the 6 stock head records, 14 value records `{8,46,216,88,76,1, idx 0..13, 2, 0, 0, ptr}` in list order (idx 0 = 1/500, ptr 0x6F3F22B0; 1/400 0x6F3F22C4; 1/320 0x6F3F22D8; 1/250 0x6F3F22EC; 1/200 0x6F3F2300; then the 9 stock records' own pointers 0x6F3F2238 ... 0x6F3FFCA4), end record | 504 B |
| 10 | 0x6F45B454 / 0x2CA034 | `b0 fc 3f 6f` -> `00 12 33 6f` (element table slot 658 -> new pop-up) | 4 B |
| 11 | version digit: 0x205E0 | take the single `8036fc82...` op of `e-p1-v26-sa-sens2` in place of v25's `8035...` (FIRMWARE shows BODY 2.6) | 18 B |

The ten data/code ops 1-10 were generated and read back (script `gen_minss_ops.py` in the scratch dir below): 735 bytes change, every one inside these ranges; the value record's other fields stay; value list, op-52 list (14 elements, each drawing the text of its value within 12 %), pop-up (idx 0..13 in order, same text as the op-52 element) all decode as expected. **Free-space claim for this spec: 0x6F3310C0-0x6F3313FF (832 B; 0x6F3310B8-0x6F332600 is 0xFF in stock and in v25, and nothing references it: the only aligned words that look like pointers into it, at 0x6F2AF2A7.. and 0x6F466909, are text fragments " 3o" / " 4o").** Used: 0x6F3310C0-0x6F3310D9, 0x6F331100-0x6F33111B, 0x6F331140-0x6F3311E7, 0x6F331200-0x6F3313F7.

### New code `minss.S` (26 B, uses d0 and d1 only, entered by the jmp at 0x6F20B838 with a3 = mode block)

```
minss:  movbu d0,(38,a3)      /* the replayed stock instruction */
        movbu (6,a3),d1       /* stb_onoff */
        cmp   0,d1
        bne   done            /* flash on, or any other state: stock */
        movhu (24,a3),d0      /* Slow Limit, Q8 Tv */
        exth  d0
        cmp   1920,d0         /* 0x0780 = 1/180, the fastest stock value */
        ble   done
        movhu d0,(16,a3)      /* X-Sync := Slow Limit */
done:   ret   [d2,d3,a2,a3],48
```

## 5. Build, tests, mutation, CRAP

- Spec `builds/e-p1-v26-minss.json` = v25's ops, with the 0x205E0 op replaced (row 11), plus rows 1-10. Builder `research_notes/E-P1 min shutter auto iso/build_minss.py` (new; helpers of `build_sa.py`: `parts_from`, `Plan`), assembles `minss.S` with `build/toolchain` at 0x6F3310C0, writes the list, runs `tools/make.py` apply + verify; every stock byte asserted (`expect`), the run asserted 0xFF in stock and v25 and unreferenced.
- pytest `test/test_build_minss.py` (read-back like the camera reads it): value record -> list of 14 values in the right order, n = 28; op-52 entry -> 14 records, every element id draws the text of its value (parse the draw commands); pop-up idx 0..13 consecutive, same text as the op-52 element; only the listed ranges differ from v25; the 9 stock values map to elements 660-668 unchanged; no op in the ranges reserved by other specs (section 6).
- Simulator test of `minss.S` + the **stock** `tv_th` bytes at 0x6F55E75A (log2 helper faked): `test/run.sh`, 4,536 vectors from a Python model of the rules above (flash 0/1/2/255 x 6 X-Sync x 21 Slow Limit values (9 stock, 8 above 1/180 up to 1/1000, and -1536, 0x0780, 0x0781, 0x7FFF) x 9 focal terms): X-Sync field, Slow Limit field, bytes +6 and +38, all other 60 bytes, d2 d3 a2 a3, sp and the `tv_th` result checked. **Run now (scratch copy): exit 0.** Lessons for the harness: gcc passes the pointer in d0, the asm wrapper must save all four callee-saved registers, and a call to a stock address needs a linker symbol (`FW_TVTH = 0x6F55E75A`). Files: `/private/tmp/claude-501/-Users-ilia-Source-shuttertime-marketing/5869423d-1ecb-4f20-98bf-3f8149e0a18a/scratchpad/research/76/sim/` (`minss.S`, `crt0.S`, `fake.S`, `test.ld`, `flat.c`, `vec.h`, `run.sh`); copy into the research folder.
- Mutation: text mutator over `minss.S` (constants +-1, branch senses, deleted instructions, store width, ret list), **done once: 25 mutants, 24 killed, 1 survivor = equivalent** (`ret [d2,d3],48` instead of the four registers: the stub never changes a2 or a3, so not restoring them changes nothing). `build_minss.py`: AST mutator, every survivor listed as a missing test or an equivalent mutant. Report the numbers with the build.
- CRAP (threshold 30; coverage.py branch + radon) over `build_minss.py`; keep each function under complexity 10 (one function per op group). The assembly has complexity 3.

## 6. Clashes with other specs

| Item | Status |
|---|---|
| Free space | 0x6F3310C0-0x6F3313FF is claimed by no spec (`docs/specs/README.md` table; others sit at 0x6F334200.., 0x6F332B00-0x6F3331FF (#66), 0x6F33A000.., 0x6F1B...). #66 (row 9) edits 0x6F331048-0x6F331088 (stock-side list B), which ends before 0x6F3310B8 |
| Hook 0x6F20B838 | no other spec patches the fill function (0x6F20B3C8-0x6F20B83B) |
| Element ids | none used. **Correction for #50/#51: ids 3884-3934 are not free; the table 0x6F4619BA uses all of them (rows 3884..3934, confirmed to 3934)**. Elements 669-673 are stock and become used by this build; nobody else may take them |
| Data lists | the 273 value record, op-52 entry 75 and element slot 658 are touched by no other spec or build (checked in all `builds/e-p1-v2*.json`) |
| Merge with s0 (0x205E0 start-up stub) | #17, #42, #49 use s0's own stub at 0x205E0; a merged build keeps theirs and drops row 11 |

## 7. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| Stock SLOW LIMIT does not hold the speed in P/A without a flash (the camera ignores it) | Step 0 fails: then the new values do nothing; read `+6 .. +9` of the mode block before building | U |
| `mode+6` is not 0 in normal no-flash shooting | the new values change nothing (stock cap 1/180 stays): safe, visible in Step 1 | U |
| `mode+6` is 0 while a flash fires | shutter above sync speed with a flash (dark band). Test with a flash if the owner has one; else document "do not use the new values with a flash" | U |
| Program line with corners (1/4000, S, S, 60 s, S) differs from the harness | wrong exposure at some brightness: AT1 reads shutter, ISO and aperture over a light sweep | I |
| 14-entry pop-up / value list stepping or wrap | glitch in the value box (the E-PM2's generic list wrapped at 40; the value stepper 0x6F35D71F was not read to the end) | U |
| ISO fallback at HIGH LIMIT | shutter falls below the minimum (stock behaviour of the program line) | I |
| A value above 1/180 stored, then stock firmware flashed | stock shows no text for it, uses X-Sync as cap | I |
| Other modes with a tv_th corner (iAUTO, scenes, ART) also hold the chosen speed | as stock does for 1/180 | I |

Rollback: power off, flash the previous file; hold OK at power-on with the card: the updater runs before segments A and B are loaded. The hook is in segment A code (reached only after the update decision, V: stage 0 README s3), the new code and lists are in an unreferenced 0xFF run of the kernel range. A broken hook cannot stop the updater (I: the fill is reached from the AE tasks, which start after the update decision).

## 8. Camera test checklist

| # | Do | Pass if |
|---|---|---|
| 0 | **On v25 or stock, no build.** Custom F: SLOW LIMIT 1/60, then 1/180. Custom E > ISO-AUTO SET: HIGH LIMIT 6400, DEFAULT 200; ISO-AUTO as is. Lens f/2.8 to f/4, A mode, same dim scene, 3 shots each. `exiftool -ShutterSpeed -ISO -FNumber -FocalLength -Flash *.JPG` | 1/180 shots: shutter 1/180 to 1/230, ISO about 3x higher than the 1/60 shots; if both sets are equal, SLOW LIMIT does nothing without a flash: stop and report |
| 1 | Flash `e-p1-v26-minss`. FIRMWARE > BODY | 2.6 |
| 2 | Custom F > SLOW LIMIT: step through all 14 values, up and down, past both ends | 1/500 ... 1/30, wraps, no glitch, texts right (**U** value box layout) |
| 3 | A mode, ISO AUTO, HIGH LIMIT 6400, dim scene, f/2.8: SLOW LIMIT 1/250, 1/500, then 1/60 (3 shots each); then a light sweep (dimmer or ND) from bright to dark at 1/500 | shutter holds the speed (or the focal rule if faster) until ISO reaches 6400, then falls; 1/60 shots equal stock |
| 4 | P mode, same | same holding; bright scene (ISO 200 reached) unchanged |
| 5 | Each of the 9 stock values, P and A | same shutter and ISO as v25 (+- 1/3 EV) |
| 6 | Manual ISO, S and M, iAUTO | unchanged; list the iAUTO/ART behaviour with 1/500 set |
| 7 | **With a flash (if available)**: P and A, SLOW LIMIT 1/500, flash on | shutter not above 1/180; no dark band |
| 8 | Power off and on; ALL RESET | value kept; ALL RESET gives 1/60 |
| 9 | Regression: `docs/camera-checklist.md` rows 1-13; `photo_check.py` | all pass, 0 errors |
| 10 | Hold OK at power-on with the card | the updater runs |

## 9. Decide before build

| ID | Decision | Options |
|---|---|---|
| D1 | Go / no-go after Step 0 | if stock 1/180 is enough, stop; else build |
| D2 | Top speed | 1/500 (recommended: no new ids); 1/640 ... 1/1000 need new elements and strings, and ids are not available (4003 is the only empty id with no reference found, I) |
| D3 | Flash gate | `mode+6 == 0` only (recommended, as written); or also `mode+7 == 0` after the camera shows what +6 .. +9 hold |
| D4 | Slower than 1/30 / replace semantics (PEN-F style) | not in this build |
| D5 | Row place | stay in Custom F "# SLOW LIMIT" (recommended); a second row in Custom E needs 2 states and a menu-table edit like the PEAKING row (M, no setting needed) |
| D6 | Label | keep (text 477, shared by 28 languages); an English rename needs the icon run kept |
| D7 | Base | v25 only, or the merged v26 once the others are built |

Dependencies: ST-10 (#11) regression suite; shares nothing with #17/#41/#42/#48-#51/#65/#66/#117 except the version-digit op. Effort: S for Step A; **M** for Step B (about 10 ops, one 26 B stub, no new ids).

## Owner decisions (2026-12-08)

- **Step 0 passed:** stock `# SLOW LIMIT` works as the Auto ISO minimum shutter without flash (camera test by the owner). The first 1/10 / ISO 800 shot hit the ISO ceiling.
- **Move the row to the ISO settings.** Show setting 273 in Custom E next to ISO-AUTO SET (HIGH LIMIT 175 / DEFAULT 271), with a label without the flash `#` (e.g. "MIN SHUTTER"; a text record must fit in place, as with PEAKING LVL in `research_notes/E-P1 screen aids/`). Decide before build: keep the Custom F row too (simplest: add an item id to the Custom E group record), or remove it there. Research needed: the Custom E group record and item→element table (the Custom F group is at 0x6F46E984, item table 0x6F4616D2), and whether one setting can appear in two groups.
