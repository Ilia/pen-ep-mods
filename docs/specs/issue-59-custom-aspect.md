# Spec: issue #59 (AR-06) custom aspect ratio from a card file, build `e-p1-v26-arcard`

Issue: https://github.com/Ilia/pen-ep-mods/issues/59. Related: #57 (2:1) and #58 (4:5) ask the same aspect-code question, #65 / #66 (aspect and film, aspect on Fn), #119 (card LUT loader).
Written 2026-12-08 from static research. Nothing here is built or camera-tested. Labels: **V** read from the bytes (address given) or from a camera-passed note,
**I** inferred, **U** needs a camera measurement. "Decide before build" (section 10) items are open choices, not guesses.
Block-0 offset = address - 0x6F191420. Stock = `OLY_E_068_1402_0000_0000.BIN`. Base = `builds/e-p1-v26-ar6x.json` (352 ops, camera-passed, pinned `132d0e59...ed187a`).
Prior art: `research_notes/E-P1 aspect ratios/README.md` stages 1-6 (`build_ar2.py` has every per-code table of a height-cut aspect), `release-2.3/loader6.s`, `docs/specs/issue-119-lut-card-standard.md`, `issue-58-aspect-4-5.md`.
Scratch of this research: `/private/tmp/claude-501/-Users-ilia-Source-shuttertime-marketing/5869423d-1ecb-4f20-98bf-3f8149e0a18a/scratchpad/research/59/` (`derive.py`, `cells.py`, `stubs.s`, `rows.py`).

## 1. Goal and acceptance (issue AR-06 plus the AR-11 criterion folded in)

One aspect code can be re-defined by the owner with a ratio `N:D` written in a file on the card. Only ratios whose every derived value passes validation are enabled; anything else leaves the built-in ratio.

| Id | Criterion | Pass if |
|---|---|---|
| AT1 | Valid extreme and ordinary ratios, zero, overflow, unsupported alignment, orientation | file `2:1`, `16:7`, `21:9`, `65:24` load; `0:1`, `1:0`, `100:1`, `3:1` (above the proven range), `4:3`, `1:2` (wrong class), `65 : 24` garbage, 200 B file, no file: rejected, the built-in XPAN (65:24) stays, nothing else changes. Sizes: every JPEG width multiple of 16, height multiple of 8 (thumbnail 4). Portrait shot keeps the same pixel size (the orientation tag rotates it, as for stock aspects) |
| AT2 | Negative and fallback | bad file: live view moves, shots work, menu unchanged, no hang; card absent: same; `ASPECT.TXT` absent: build behaves exactly as `ar6x` (size-for-size) |
| AT3 | Regression | `docs/camera-checklist.md` rows 1-13; 4:3, 3:2, 16:9, 6:6, 5:4, 21:9 live view + one shot each, sizes unchanged; power cycle; burst with a film look; ART 2 / 5 live view at the custom ratio |
| AT4 | Evidence | sha256 of stock, base and build; card file bytes; sizes and AspectFrame of every shot; open items |
| AR-11 | RAW stays full frame | ORF of a custom-ratio shot is 4032x3024 (+ border), same IFD layout and within scene noise of the size of a 4:3 ORF (V: job code 1, 0x6F573A58; only the AspectFrame values differ, as for 21:9) |
| FR2 | No new persistent setting | setting 396 / prm 0x3081 only; the ratio lives in the file, not in a setting |

Non-goals: a menu to type the ratio on the camera; a new aspect code; a ratio per shot; PC-side file editor beyond a 20-line script; tall ratios in stage B (stage C, section 9).

## 2. Verdict

**Feasible for wide (height-cut) ratios, effort M. Partly for tall (width-cut) ratios (stage C, U).** There is no code left for a new aspect (README: codes 1-5, 8, 9 used; decided: #58 = code 7, #57 = code 6, no code 10 left).
So #59 is **a re-definable code, not a new one: code 9 (XPAN) keeps 65:24 as the built-in default and the card file overrides it.**
Every value of a height-cut aspect is one of three kinds (all V, section 3): a table cell (about 56 cells, 230 B, fixed addresses), an immediate in five code blocks (4 multiplier constants and one height), or a text label.
The cells follow closed integer formulas of `N:D` that reproduce the camera-passed rows of codes 8 and 9 exactly (`derive.py`, section 4). The five immediates become reads of a 16-byte parameter block (five stubs, about 140 B).
A loader step `AR` (about 1 KB, I) reads `LOOKS/ASPECT.TXT`, parses, validates, derives into a scratch area, validates the derived cells, and only then writes them in one pass. A bad file changes nothing.

Cross-issue effect: with the wide slot, #57 (2:1) is a one-line file and needs no code and no class flip, and code 6 stays free for a fixed ratio. XPAN and 2:1 are then not selectable at the same time (one wide code). If the owner wants a fixed 2:1 next to XPAN, #57 keeps code 6 (with the class flip) and #59 still only re-defines code 9 (D1, D9).

## 3. How the stock firmware holds an aspect (V, all addresses from `ar6x` block 0)

Per code 9 (height class). Row = code - 1. "Cell" = bytes the loader writes; "alias" = cached 0x6F.. and uncached 0xAF.. (add 0x40000000) are both written, as the 2.3 loader does.

| # | Value | Address of the code-9 cell | Bytes | Today (XPAN 65:24) | Kind |
|---|---|---|---|---|---|
| 1 | LV ratio `{num,den}` u8, idx 8 | 0x6F595280 (ops 222 covers 0x6F59527E, 4 B) | 2 | 41 18 (65,24) | table |
| 2 | LV rect record `{code,w,h,x,y}` u16, idx 8 | 0x6F33A280 (inside ar5p op 349, 90 B at 0x6F33A230) | 10 | (9,320,118,0,61) | table, the 0x0 freeze table (ar5 note) |
| 3 | AF area row `{x0,x1,y0,y1}` | 0x6F5AD384 | 8 | 0,320,61,179 | table |
| 4 | face-frame row (16 B) | 0x6F5AD4BC | 16 | 0,61,320,118,39,61,279,179 | table |
| 5 | LCD bars element 3207 (op-7 rectangles `{x,y,w,h}`): top h, bottom y, bottom h | 0x6F410D1E (top rect is `(0,0,320,h)` from 0x6F410D18), 0x6F410D32, 0x6F410D36 (bottom rect at 0x6F410D30 = `0,179,320,61`) | 3 x 2 | 61, 179, 61 | element data (the ar6 ops are 0x6F410D1C, 4 B, and 0x6F410D30, 8 B) |
| 6 | W row, H row (18 u16 each, only 11 non-zero) | 0x6F5ADDD0, 0x6F5ADF14 | 2 x 36 | 4032x1488 ... 160x60 | table |
| 7 | `{code,0,w,h}` size lists, keys 0, 4, 5, 6, 7, 8, 11, 13, 17 | w,h at +4 of the code-9 record of each key list (key table 0x6F3EEB8C): 0x6F3EE6C8, 0x6F3EEB30, 0x6F3EEAE0, 0x6F3EEA90, 0x6F3EEA40, 0x6F3EE9F0, 0x6F3EE900, 0x6F3EE860, 0x6F3EE720 | 9 x 4 | same as the rows, key 4 = 304x112 | table |
| 8 | RAM size sets (ROM image + 36; RAM = image - 0x0F1B8920) | images 0x6F344954, 0x6F34497C, 0x6F344A48, 0x6F344A1C, 0x6F344A70, 0x6F3449A4, 0x6F344A98, 0x6F3449CC, 0x6F3449F4, 0x6F344AC0; RAM 0x6018C034, 5C, 128, FC, 150, 84, 178, AC, D4, 1A0 | 10 x 4 | 1920x712 ... 160x60 | RAM copy (mapping I) |
| 9 | tables A-H, index 8: A 0x6F5AE07A, B 0x6F5AE08C, C 0x6F5AE09E, D 0x6F5AE0B0, E 0x6F5AE0C2, F 0x6F5AE0E6, G 0x6F5AE15C, H 0x6F5AE16E | | 8 x 2 | 80, 29, 320, 118, 4032, 1488, 0, 30 | table |
| 10 | crop box T1 / T2 (u8) 0x6F5AD8F4 / 0x6F5AD8FD, pair 0x6F5A3528 (u16 x 2) | | 6 | 18, 13, (18,13) | table (U: which job reads them) |
| 11 | area % (shots remaining), 18 rows, stride 9, code-9 byte at 0x6F5ADFC8 + 9r + 8 | | 18 x 1 | 49 at typical rows | table |
| 12 | still crop (sensor rectangle) | stub hook 0x6F5567F3 (7 B, block-0 0x3C53D3) -> stub `h*32/65` | code | immediate 65, 32 | code |
| 13 | scaled-frame crop chains 1-3 | hooks 0x6F56ECF4 (7 B, 0x3DD8D4), 0x6F56F062 (9 B, 0x3DDC42), 0x6F56F9C9 (6 B, 0x3DE5A9) -> stubs `w*24/65` | code | immediates 24, 65 | code |
| 14 | playback cap, height | hook 0x6F54FF1F (11 B, 0x3BEAFF) -> stub `w > 2560 -> 2560 x 944` | code | 944 | code |
| 15 | label | text 534 = GUI 590, record at block-1 0x21EFE6 (28 B slot, record 14 B "XPAN"), table entry block-1 0x221A74 = RAM 0xAFE91394 holding pointer 0xAFE8E906 | 4 (pointer) | "XPAN" | text |

Unchanged for any code-9 ratio (V, ar2 / ar6 notes): class list 0x6F5767E6 (code 9 -> height branch), AspectFrame jump table 0x6F5ADB58 + 32 (height handler 0x6F572368), op-161 playback icon list (code 9 -> text 590), LV class tables 0x6F595B28 / 0x6F595AD8 (idx 8 = height handler), the LV chains at 0x6F5322A7, 0x6F532417, 0x6F53314C, 0x6F5336D5, 0x6F533BA4, 0x6F532BEB (they compute window cells from the u8 ratio of #1), AF target limits and box margins (code 9 := code 8's, ar4a-opus, cosmetic), EXIF tag 0x1112 value 9, AspectFrame 0x1113 (computed from rows 6 by the jump-table handler, V stage 2).

**The freeze lesson (V, ar5):** the 4-record rect table at 0x6F595288 was read with `index * 10` and index 8 hit zeros: a 0 x 0 destination froze live view at selection. Cell 2 is the only table whose bad value freezes; the code field (`9`) must equal prm 0x3081 (face task, 0x6F56C548).

## 4. Derivation (wide ratio `N:D`, `3N > 4D`; `f = 4D / (3N)`) and its proof against the camera-passed rows

Rounding: `rnd8(x)` = nearest multiple of 8 (ties up in the asm; ties to even in `build_ar2.py`, they differ only on exact ties, none for the listed sizes), `rnd4` for the thumbnail.
Widths are the fixed menu columns: cols 0, 4, 17 = 4032; 2 = 160; 3 = 1920; 5 = 640; 6 = 1024; 7 = 1280; 8 = 1536; 11 = 2560; 13 = 3200.

| Value | Formula | Check against `ar6x` (`derive.py`, V) |
|---|---|---|
| H of every column | `rnd8(w*D/N)`; thumbnail col 2 `rnd4(160*D/N)` | codes 8 (21:9) and 9 (65:24) W/H rows: **identical, all 11 columns** |
| E, F | 4032, `H(col 0)` | identical (1728, 1488) |
| A, C, G | 80, 320, 0 | identical |
| B | `floor(60*H0/3024)` | 34, 29 identical (also 45 for 16:9) |
| H (thumb y offset) | `(120 - Hthumb)/2` | 26, 30 identical |
| LV picture height | `rh = 2*round(160*D/N)`, `y = (240 - rh)/2`, rect `(code,320,rh,0,y)` | 138 / y 51 and 118 / y 61 identical |
| AF row, face row, bars | `(0,320,y,240-y)`, `(0,y,320,rh,39,y,279,240-y)`, top h `y`, bottom `(240-y, y)` | identical for 21:9 and 65:24 |
| D | `rh` | 118 identical; 21:9 differs by 1 px (137 vs 138, ar2 note) |
| T2 and pair | `floor(8 + 10f + 0.5)` | 14, 13 identical; also 16:9 -> 16 and 3:2 -> 17 (stock rows) |
| T1 | 18 | identical |
| area % | `floor(100f)` in all 18 rows | 57, 49 at the typical rows; stock rows vary a few % by size (cosmetic, shots-remaining estimate) |
| sensor crop multiplier | `M1 = 4D`, `Dv1 = 3N` (h * M1 / Dv1) | 3024*96/195 = 1488 = ar2's `32/65` |
| scaled-frame chains | `M2 = D`, `Dv2 = N` (w * M2 / Dv2) | 24/65 identical |
| cap height | `rnd8(2560*D/N)` | 1096 (21:9), 944 (65:24) identical |
| key-4 / 320 set | width 336, height `rnd16(336*D/N)` (I) | ar2 used a 21 x 16 search (`fit16`); the simple rule gives 336x144 for 21:9 (same) and 336x128 for 65:24 (ar2: 304x112). Cosmetic: quick-view sets only |

Independent cross-check: the same formulas at 2:1 give the numbers of the #57 spec (`issue-57-panoramic-2to1.md`: rows 4032x2016 ... 160x80, B 40, D 160, E 4032, F 2016, H 20, rect `(code,320,160,0,40)`), written by a different agent from the stock tables.

All arithmetic is `mul`, `div`, add, and: no loop except over the 11 columns and the 56 cells. 32-bit `mul` (`udf01`) and `ext; div` are what the stock chains use (V, 0x6F5331F8-0x6F533208, 0x6F5567E3-0x6F55681E). Largest product: 3024 * 4 * 99 = 1.2 M (fits).

## 5. Design

### 5.1 File

`LOOKS/ASPECT.TXT` (FAT short name `"ASPECT  TXT"`, directory `"LOOKS      "` already in the image at 0x6F1B3800, V), ASCII, at most 64 B:
`N:D` then optional spaces and CR / LF. N, D are 1-2 digits (1..99; the LV ratio is a u8 pair and the proven values are <= 65). Nothing else is accepted (no BOM, no second line in stage B). A tall-class `N:D` is rejected in stage B.
Examples: `2:1`, `16:7`, `21:9`, `65:24`.

### 5.2 Run

Hook: the 12-byte trampoline at 0x6F1B3000 (`call C,...; jmp 0x6F1B1F20`, V). Its `jmp` rel32 (block-0 0x21BE8, `19efffff`) is retargeted to `AR_ENTRY` (12 B: `call AR,[d2,d3,a2,a3],20; jmp 0x6F1B1F20`). Registers d0, d1, a0, a1 are free here (the trampoline's own target reloads them, V as the 2.3 loader).
`AR` runs once: `ARFLAG` (0xAF33A5F0, 0xFF at boot as the loader's flag) and card mounted (u16 0x602090CC != 0), else it returns at once without clearing the flag. It runs after the 2.3 loader on the same pass (same task, no interleaving).
Read: `call 0x6F1BC9E7,[d2,d3,a2,a3],76` with d0 = 0x22660EA5, d1 = 114, a0 = 48-byte request on the stack (+4 = 1, +6 = 0, +8 = -1, +12 = 0x6F1B3800, +16 = name, +20 = buffer 0xAF33A600, +24 = 1 sector, +28 = 512 in / size out), status in d0 (V, loader6.s and `file-api.md`).
Status 0x0E0C (no file) or 0x0E00 or anything else: return, nothing changes, **no error**.
In a merged build with s0 the call is made from `s0_lv` after `SD_BODY` instead (the trampoline is then not used; D4).

### 5.3 Validation (all before the first write; any failure = return with nothing written)

| # | Check | Stops |
|---|---|---|
| V1 | status 0, size 3..64 | missing / empty / huge file |
| V2 | syntax: 1-2 digits, `:`, 1-2 digits, then spaces / CR / LF / end only | garbage, `1e2:1`, negative, text |
| V3 | `1 <= N, D <= 99` | zero, overflow (the u8 ratio, 32-bit products) |
| V4 | class and range: `3N > 4D` and `24N <= 65D` | 4:3 and narrower (wrong class, no pillar slot in stage B), wider than the camera-proven 65:24 (U) |
| V5 | `y >= 4` (`rh <= 232`) and `rh >= 118` | zero-height bars, a window below the proven 118 rows |
| V6 | every derived cell nonzero; `0 < w <= W43[col]` and `0 < h <= H43[col]` against the code-1 row (buffers are sized from the 4:3 row, V 0x6F575487); heights multiple of 8 (thumb 4); `cap` <= 2560 x 1920 | an arithmetic bug writing a 0 or an oversize picture |
| V7 | rect record: `w = 320`, `0 < h < 240`, `x = 0`, `y + h <= 240`, code field = 9 | the 0 x 0 freeze, an out-of-screen window |
| V8 | RAM size-set cells: current RAM word == current ROM-image word (the unchanged default) for every one of the 10 sets, else skip the sets only (mapping check, I) | a wrong RAM address (no write through an unproven mapping) |
| V9 | destinations are an assembled constant table; no address is computed from file data | no arbitrary write |

Commit order: size tables (6-9, 11), params (12-14), then LV tables (1, 3-5), the rect record (2) last of the LV data, label (15) last. All writes both aliases. No cell is ever written 0 (V6).

### 5.4 Stubs (about 140 B, assembled in `stubs.s`)

The five code-9 blocks keep their hooks; the stubs read the parameter block `PM` (0xAF33A500, uncached read, as the settings stub reads 0xAF1B3960):

| Stub | Today | New |
|---|---|---|
| still crop | `movhu (a2),d0; mov 65,d1; udf00 32,d0; jmp 0x6F55681E` | `movhu (a2),d0; movhu (PM+0),d1; mul d1,d0; movhu (PM+2),d1; jmp 0x6F55681E` (21 B) |
| chain 1 | `movhu (94,sp),d1; mov 65,d0; udf00 24,d1; jmp 0x6F56ECBB` | `movhu (94,sp),d1; movhu (PM+4),d0; mul d0,d1; movhu (PM+6),d0; jmp 0x6F56ECBB` (22 B) |
| chain 2 | same shape, `(94,sp)` d0 / d1 swapped, tail 0x6F56F02F | 22 B |
| chain 3 | `movhu (a1),d0 ...`, tail 0x6F56F9A4 | 21 B |
| cap | `mov 944,d0` | `movhu (PM+8),d0` (+4 B) |

`PM` = `{M1, Dv1, M2, Dv2, capH}` u16 at 0x6F33A500, defaults baked (96, 195, 24, 65, 944 = the XPAN values), so without a file every stub computes exactly what it does in `ar6x` (V by arithmetic, test T-A0).
Old stub ops at 0x6F1B4B00-0x6F1B4B52 are dropped (area back to 0xFF, free for #58's optional stub 0x6F1B4B60); new stubs sit at the start of the code run (section 6).

### 5.5 Label

"N:D" (<= 5 chars) written as a record `{n u16, 1 u16, UTF-16, 0}` in a 24 B buffer at 0xAF33A5C0, and the text-534 table entry 0xAFE91394 pointed at it, only if it still holds the base pointer 0xAFE8E906 (the 2.3 loader's rule for ART names, V on camera). Absent file: "XPAN" stays. All users of GUI 590 (menu row and pop-up, SCP, Live Control strip, op-161 playback info) read the pointer when they draw (I: ART names prove it for the menu).

## 6. Patch sites and space

| # | Address (offset) | Stock / base -> new | Size |
|---|---|---|---|
| 1 | 0x6F1B3008 (0x21BE8) | `19efffff` -> rel32 to `AR_ENTRY` (inside the 1,075 B loader op: the builder splits the op; with #119 / #26 / #27 the head of the loader op is the same 12 bytes, apply on top) | 4 B |
| 2 | 0x6F5567F3, 0x6F56ECF4, 0x6F56F062, 0x6F56F9C9, 0x6F54FF1F | the five base hook ops: `jmp` target changed to the new stubs (same lengths 7, 7, 9, 6, 11) | 5 ops |
| 3 | 0x6F1B4B00-0x6F1B4B52 | the five base stub ops dropped (0xFF again) | -82 B |
| 4 | 0x6F33A500 (0x1A90E0) | `PM` defaults, 16 B | 16 B |
| 5 | 0x6F33A800-0x6F33A88F | five stubs, `AR_ENTRY` | about 160 B |
| 6 | 0x6F33A890-0x6F33AFFF | `AR` code (parse, validate, derive, commit, label) about 900 B (I), destination table (56 entries `{addr u32, len u8, src u8}` about 340 B), column table, name "ASPECT  TXT" | <= 1,900 B |
| 7 | RAM 0xAF33A5F0 (flag), 0xAF33A5C0 (label buffer 24 B), 0xAF33A600-0xAF33A7FF (512 B file buffer, uncached, sector aligned) | runtime only, 0xFF in the image | 544 B |
| 8 | the 56 destination cells | base values stay as the defaults (they are XPAN's proven cells); the loader overwrites in RAM only | 0 ops |

Claimed: **0x6F33A500-0x6F33AFFF** (2,816 B, inside the aspect run 0x6F33A100-0x6F33B800). Checked 2026-12-08: 0xFF in stock and `ar6x`, no op of any `builds/*.json` writes it, no 32-bit word points into it (scan: the only hit 0x6F1D8F37 is an opcode byte, known from ar5). Not touched: #58's 0x6F33A300-0x6F33A47F and 0x6F1B4B60-0x6F1B4B7F and block-1 0x21EFF4-0x21EFFF, #65's 0x6F33A290-0x6F33A2EF, the rect table 0x6F33A230-0x6F33A289, #27's 0x6F1B4C00-0x6F1B577F, the screen-aids body 0x6F1B5F00+, the s0 run 0x6F334200-0x6F339E00.

Reads of the stock, not edited by this spec: all of section 3 "unchanged" list.

## 7. Builds and tests

Specs (new, nothing existing is modified):

| Build | What | Purpose |
|---|---|---|
| `e-p1-v26-arbake` (stage A) | `ar6x` ops + 5 new stubs + `PM` + every derived cell for a ratio given to the builder (`--ratio 2:1`, default 65:24), no loader | proves the formulas and the stubs on the camera with no card code; `--ratio 65:24` must equal `ar6x` in behaviour; a ratio is baked per build |
| `e-p1-v26-arcard` (stage B) | `arbake` at 65:24 + hook + `AR` | the card file |
| stage C (not specified) | tall slot on code 7 | section 9 |

Builder `research_notes/E-P1 aspect ratios/build_arcard.py` (structure of `build_ar6.py`: base op list, `Edit`, every `expect` asserted, `make.apply` + `verify`); reference model `aspect_model.py` (the section 4 formulas, validation V1-V7, the cell table of section 3, a function that returns the 56 cells for any `N:D`).

Unit tests (pytest, `uv run --no-project --with pytest`):
1. golden: the model at 21:9 and 65:24 reproduces codes 8 and 9 rows of `ar6x` cell by cell (the table of section 4, in code);
2. model range: for every `N, D` in 1..99 the accept / reject decision equals V1-V7 written independently; accepted ratios give heights multiple of 8, `h <= H43`, `rh` even, `y >= 4`;
3. builder: op list = `ar6x` ops with exactly the sites of section 6 changed, stock 0xFF asserted for new ranges, no overlap with other specs' ranges, pointer scan of the new range, `PM` bytes = XPAN's;
4. stubs decode back (objdump) to the section 5.4 instruction lists, `jmp` targets right.

Asm tests (`mn10300-elf-run` rig as `research_notes/E-P1 screen aids/test/run.sh`, fake `0x6F1BC9E7` serving file bytes and statuses): accepted file -> the 230 B of cells equal the model for every `N:D` accepted in 1..99 (about 2,000 cases, loop in the harness), rejected -> a memory hash of all destinations unchanged, file larger than 64 B, no CR, trailing text, status 0x0E0C / 0x0E00 / 0x0D0E, card unmounted, run twice (flag), registers d2/d3/a2/a3 and sp preserved, label buffer decodes, V8 skip when the RAM word differs.
Mutation: builder and model with the repo's AST mutator (>= 95 %, every survivor classified); `AR` with a text mutator over the `.S` (flip each branch, change each constant, drop each check) against the simulator suite, expect every check V1-V9 to be killed by a case. CRAP: split `AR` into `parse`, `validate_in`, `derive`, `validate_out`, `commit`, `label`, each complexity <= 10 and every branch covered by a simulator case; report per routine. Nothing over 30.
`tools/photo_check.py`: `ASPECTS` is a fixed table (a custom ratio is a warning): add an optional `--aspect N:D` (test) so the check is exact.

## 8. Camera test checklist (owner; set 4:3 before every flash; do not power off with the custom code selected)

| # | Do | Pass if |
|---|---|---|
| T-A0 | flash `arbake --ratio 65:24` | XPAN behaves as `ar6x`: LV moves, L 4032x1488, S 640x240, rec-view ends, playback ok (stub regression) |
| T-A1 | flash `arbake --ratio 2:1` (and 21:9) | LV 320x160 window (bars 40 each), AF / face inside; L 4032x2016, 3200x1600, 2560x1280 ..., S 640x320; `photo_check.py --aspect 2:1` 0 errors; ORF 4032x3024; AspectFrame `0 504 4031 2519` |
| T-B1 | `arcard`, no file, card in | start-up and LV as `ar6x`; XPAN label; all sizes as `ar6x` |
| T-B2 | file `2:1` written as `LOOKS/ASPECT.TXT`, restart, select the 9th aspect | label "2:1"; LV, sizes and bars as T-A1 (**first: with the code selected at power-on, does LV already show 2:1? U (boot order)**) |
| T-B3 | files `21:9`, `65:24` (default values), `16:7`, `1:1`, `3:1`, `4:3`, `0:1`, `99:1`, `abc`, 200 B file, empty file, `2:1` + 70 B of spaces | first three load; the rest are rejected: label XPAN, XPAN sizes, LV fine |
| T-B4 | change the file, restart: shoot at ratio A, change to B, play the A files | playback shows them (**U: the reverse size lookup 0x6F362D99 returns 128 for sizes not in the lists**); if it fails, record what the camera shows |
| T-B5 | ART 2 / 5 (art-task LV), ART 6 (vignette), P with a film look at 2:1 | LV moves, framing right, shot completes |
| T-B6 | RAW+JPEG at 2:1, all 7 sizes, portrait and landscape | sizes per section 4; orientation tag set by the camera; ORF unchanged (AR-11) |
| T-B7 | card removed at power-on; card inserted later | boots, built-in XPAN |
| T-B8 | regression AT3 | all pass |

Pass criteria are exact: no hang, no freeze, sizes as in section 4, ORF unchanged.

## 9. Stage C: tall slot (not specified, U)

Same mechanism on code 7 after #58: five width-class blocks become stubs (still crop 0x6F5567E8, chain blocks 0x6F56ECEA, 0x6F56F058, 0x6F56F9C0, cap 0x6F54FEF4, V from disassembly), cells of index 6 (LV ratio 0x6F59527C, rect record 6, AF row 7 0x6F5AD374, face row 7, bars 3205, W/H row 7 at 0x6F5ADD88 / 0x6F5ADECC), default = #58's 4:5. The stock tall rows do not follow one rule (5:4 3776x3024 / 3040x2432, 6:5 912x760, 7:6 3536x3024), so the loader rule is "H = the 4:3 row height, W = round16(H*N/D)" (I). Camera-proven pillar window: 1:1 and 5:4 only; 4:5 (192 px wide) has never run (U).

## 10. Decide before build

| Id | Decision | Default |
|---|---|---|
| D1 | Which code is the wide slot: 9 (XPAN becomes the default, one wide aspect at a time; no flip needed), or code 6, which gets the class flip for #57 anyway (the #57 draft still says 7, the decision is 6): XPAN, 2:1 and a custom one all selectable, M more effort | 9 |
| D2 | File format: text `N:D` (loader derives, about 900 B asm) or a binary blob made by a PC script (loader only validates and copies, no division on camera, hand-editing impossible) | text |
| D3 | Upper limit: 65:24 (camera-proven window of 118 rows). Wider (3:1, 21:6) is a separate camera test with the limit as one constant | 65:24 |
| D4 | Hook: trampoline `jmp` (stand-alone, merge with the loader op) or a call from `s0_lv` (merged builds) | trampoline for the stand-alone build |
| D5 | Label: dynamic "N:D", or fixed "CUST" (no text pointer write) | dynamic |
| D6 | Boot order U: if LV is configured before `AR` runs, accept "right after the first shot / menu", or force a restart (no restart call known) | accept, T-B2 decides |
| D7 | Quick-view set rule (336 x rnd16) vs the 21 x 16 search of ar2 | simple rule |
| D8 | Stage A first (bake) or straight to stage B | stage A first: five camera rounds were needed for ar2-ar6 |
| D9 | #57 builds a fixed 2:1 anyway (then it needs code 6 or 7 and #58 cannot also have 7), or 2:1 is only a file value of the wide slot | file value |
| D10 | `ASPECT.TXT` beside #119's `Lnnnn.LUT` in `LOOKS/`: no name clash (V by the 8.3 names) | yes |

## 11. Risks and rollback

| Risk | Label |
|---|---|
| `AR` writes a wrong value into a table the camera reads (freeze, hang) | validated twice (V5-V7), asm tested in the simulator, stage A proves the formulas without code first |
| Playback of files shot at another ratio fails (reverse size lookup returns 128) | U (T-B4) |
| RAM size-set mapping (image - 0x0F1B8920) wrong | I; V8 skips the write instead of corrupting |
| LV already running with the default window at the first pass | U (T-B2); a restart (menu, shot) fixes it |
| Stock 7:5 / 3:4 already gone (ar1 note); stored code 9 read by stock firmware: set 4:3 before downgrading | V |
| Loader cost: one extra file request at boot (a missing file costs one RPC) | U (measure with the loader's C3) |
| Text-534 pointer write conflicts with another spec | none found (#58 uses text 538) |

Rollback: flash `ar6x` or stock with the updater; hold OK at power-on enters it. The loader sits after the update decision 0x6F1BB018 (V, NOTES), so a bad build cannot block the updater. Delete `ASPECT.TXT` to get the built-in XPAN.

## 12. Free space and clashes (read all docs/specs/*.md and README, 2026-12-08)

Claims: **0x6F33A500-0x6F33AFFF**; RAM 0xAF33A5C0-0xAF33A7FF; the 4-byte trampoline retarget at 0x6F1B3008; the five code-9 hook ops and five stub ops of `ar6x` (replaced / dropped).
Clashes to settle: (1) the loader trampoline head 0x6F1B3000-0x6F1B300B is shared with #119 / #26 / #27 (head stays 12 B; one 4-byte post-edit); (2) #65's second rect table (0x6F33A290) holds record 8 = 21:9's window: `AR` must write record 8 there too if #65 is built (add its address as destination 57); (3) #58 = code 7, #57 = code 6 (decided); with a programmable code 9 #57 becomes optional (D9); (4) text 534 pointer: only this spec writes it; (5) `photo_check.py` `ASPECTS` table; (6) #66 value list stays `[1,3,2,4,5,7,8,9]`: no new value.
