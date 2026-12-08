# E-P1 2.7 memory probe: is data above the seg A copy end loaded? (#89 M0, #27 D12, #35, #83 D1, #102, #103), 2026-12-08

Build `builds/e-p1-v27-memprobe.json` (v25 + the 2.6 digit op + 7 ops). **Built and unit-tested, never on a camera, not pinned.**
Builder `build_memprobe.py`, tests `test_memprobe.py`. Labels: **V** read from the bytes (address given), **I** inferred,
**U** needs the camera. Block-0 offset = address - 0x6F191420; block 1 loads at 0xAFC6F920.

## 1. What it answers

One flash, one look at one menu page:

| Question | Answer from the camera |
|---|---|
| Is data placed above the old seg A copy end 0x6F4BE850 present and read at run time, in the three places the specs want: 0x6F4BF000 (#27, #35), 0x6F4C9000 (#89 element table), up to 0x6F4CFFFF (end of #89's claim)? | the three row labels below |
| Does the M0 raise (one 4-byte immediate) work? | same three labels: a label can only show if the bytes were copied |

Not answered (U, stays open): whether **code** can run from the tail (no cache or MPU reason found, not tested); the stock behaviour
without M0 (V that the stock copy ends at 0x6F4BE850, so I that the tail is not loaded; a no-M0 flash is the same build minus op 1).

## 2. Findings

| # | Finding | Label |
|---|---|---|
| F1 | Seg A is loaded by task uS2_2 with the DMA helper 0x6F1BE54D: `mov 0x6F4BE850,d0` at 0x6F1BB0C1 (`fc cc imm32`), `add 0x90CB6000,d0` (length = end - 0x6F34A000 = 0x174850), a0 = 0xAF34A000 (uncached destination), a1 = 0x80218C00 (flash source), d1 = 259. The imm32 is at 0x6F1BB0C3 = block-0 offset 0x29CA3 (`50 e8 4b 6f`) | V |
| F2 | The flash source is the block-0 image itself: flash = 0x80060020 + block-0 offset (0x80218C00 = offset 0x1B8BE0 = 0x6F34A000; seg B's source 0x803DAC00 = offset 0x37ABE0 = 0x6F50C000). So raising the length reads more of the same image; no new flash address is involved | V |
| F3 | Stock bytes 0x6F4BE853-0x6F50BFFF are 0xFF (317,357 B, seg A tail up to seg B); 0x6F4BE850-0x6F4BE852 are `de 00 00`, the last 3 data bytes, which the stock copy (ends at 0x6F4BE850, exclusive) leaves out. The raise copies them too | V |
| F4 | No instruction or table refers to the range other than F1 (#83 scan; my re-scan of every dword in 0x6F4BE851-0x6F50BFFF / 0xAF... gave only text and unaligned look-alikes). So nothing in stock uses that RAM | V (scan), I (no dynamic use) |
| F5 | The new length 0x186000 is 4.7 % larger than the stock 0x174850 (both 16-byte multiples). DMA length ceiling: unknown (kernel call, trap 35 / 0x6F1A6B4E) | U |
| F6 | English text table: entry = 16 B at block-1 0x21F914 + 16 t, word 0 = pointer to a record `{u16 n, u16 1, n x UTF-16, u16 0}`; the other three words are the same for every entry (`16 00 00 00 2e 00 00 00 10 00 00 00`). A pointer into 0xAF... RAM is drawn: the SD loader (stage 5, tested) points entries at an uncached name buffer in block 0 | V (bytes), V (precedent) |
| F7 | Texts 322 EV STEP (GUI 378), 336 AELMetering (GUI 392), 383 ISO STEP (GUI 439) are used by exactly two elements each: their Custom Menu E row and its pop-up (269/271, 291/293, 386/387); items 90, 158, 221 are 1st, 3rd, 5th in group E (0x6F46E960: 90 2 158 9 221 175 360 272 261 2215). So a bad record can only be drawn when Custom Menu E (or one of those pop-ups) is open, never at boot, in live view or in the shooting menus | V |
| F8 | uS2_2 is created only on the no-update branch of 0x6F1BB018; with the stock BIN on the card the updater task runs and uS2_2 (and the seg A copy) is not reached | V (fl08 note) |
| F9 | **Hazard of the reader:** the text drawer follows the record's `n` and kind; I did not read its code. If the tail is not loaded, RAM there holds whatever SDRAM held (not 0xFF): `n` could be large | U |

## 3. Design (smallest probe that answers visibly)

- **M0 is included**, as one op (F1): 0x6F4BE850 -> 0x6F4D0000 (length 0x186000). It is the value #89 / #102 / #103 need (end of #89's claim 0x6F4CFFFF); nothing wider (the reserve 0x6F4D0000-0x6F4DFFFF stays unloaded, so the DMA grows by 71,088 B only).
- **Why not a marker above the new end as a negative control:** it would make the camera read RAM that is garbage by design (F9). A garbage `n` on a row label is the only hang risk in this build; I will not plant a certain one. The old-end case is I from F1; the build is "M0 + markers": a positive result answers both questions the specs ask ("is it read once the copy end is raised").
- **Three markers** (UTF-16 records `{n, 1, chars, 0}`, 22 B each, 8 chars, the string is the address it sits at): `T 4BF000` at 0x6F4BF000 (first page above the old end; also catches a DMA that stops short), `H 4C9000` at 0x6F4C9000 (start of #89's element table), `E 4CFFFF` at 0x6F4CFFEA-0x6F4CFFFF (its last byte is the last byte below the new end, so a length that is short by even one byte fails).
- **Reader:** three block-1 text table pointers (word 0 only) -> the records through the uncached alias 0xAF..., as the SD loader does. Rows: Custom Menu E, 1st EV STEP -> T, 3rd AELMetering -> H, 5th ISO STEP -> E. Each label is used only by its row and pop-up (F7): a failure can only show in that menu.
- **No code, no RAM, no setting, element, Fn value, text id beyond those three entries.** English only: in another language the rows keep their stock names and tell nothing.

## 4. Patch table (all `expect` bytes are stock, asserted by `tools/make.py`)

| # | Block / offset | Address | Stock | New | What |
|---|---|---|---|---|---|
| 0 | 0 / 0x205E0 | 0x6F1B1A00 | `ff` x 18 | `8036fc8273da36afdd26ed36000004df0004` | v25's start-up stub with digit 6, copied from `e-p1-v26-fl08` (op 0x205E0 verbatim): FIRMWARE shows BODY 2.6; v25's own 0x20600 body etc. unchanged |
| 1 | 0 / 0x29CA3 | 0x6F1BB0C3 | `50e84b6f` | `00004d6f` | M0: copy end 0x6F4BE850 -> 0x6F4D0000 |
| 2 | 0 / 0x32DBE0 | 0x6F4BF000 | `ff` x 22 | `0800 0100 "T 4BF000" 0000` (`08000100540020003400420046003000300030000000`) | marker T |
| 3 | 1 / 0x220D34 | 0xAFE8F234 + 16 x 322 | `fed0e8af` | `00f04baf` | text 322 (EV STEP) -> 0xAF4BF000 |
| 4 | 0 / 0x337BE0 | 0x6F4C9000 | `ff` x 22 | `0800 0100 "H 4C9000" 0000` (`08000100480020003400430039003000300030000000`) | marker H |
| 5 | 1 / 0x220E14 | text 336 | `44d2e8af` | `00904caf` | text 336 (AELMetering) -> 0xAF4C9000 |
| 6 | 0 / 0x33EBCA | 0x6F4CFFEA | `ff` x 22 | `0800 0100 "E 4CFFFF" 0000` (`08000100450020003400430046004600460046000000`) | marker E |
| 7 | 1 / 0x221104 | text 383 | `e8dbe8af` | `eaff4caf` | text 383 (ISO STEP) -> 0xAF4CFFEA |

The other 192 ops are v25's. Bytes that change: 3 of op 1 (the 0x6F byte stays), 3 x 22, 3 x 4 (the pointer's 0xAF byte stays), one digit byte; `tools/make.py` verify clean; the whole build differs from stock in 23,044 file bytes (v25's own edits, these ops, and the checksum / scrambling bytes). Claims: `docs/specs/README.md` row "#89 memory probe". Overlap check: no other `builds/e-p1-v2[5-7]*.json` op writes any of these bytes; merge with `e-p1-v26-s0` (`--take` s0 for the shared 0x205E0 stub) and with `e-p1-v26-fdmf2`: 0 conflicts (`merge_specs.py`, tests). Merge with the other 2.7 probe, `python3 -I tools/merge_specs.py --base builds/e-p1-v25.json --name X --description T --take builds/e-p1-v27-ringprobe.json OUT builds/e-p1-v27-memprobe.json builds/e-p1-v27-ringprobe.json` (checked 2026-12-08 against the ringprobe spec then in `builds/`): 204 ops, 0 conflicts, my 18-byte start-up stub dropped for the ringprobe's (s0's) 23-byte one, the 7 probe ops kept; the merged card file then carries both probes. It stays clear of s0's 0x6F334200-0x6F335FFF, #117's 0x6F33D000-0x6F33DBFF and the claimed first-copy free space (it uses none of it).

## 5. Owner test steps

Flash `e-p1-v27-memprobe` the usual card way (full battery, small card formatted in the camera, `DCOLYMP` holding only that file). Camera language **English**.

| # | Do this | Look at / photograph | Meaning |
|---|---|---|---|
| 1 | Power on | Does it reach the normal shooting screen? | a black screen or hang here = the longer DMA did not work (F5): recovery below, write "no boot" |
| 2 | MENU > Setup (wrench tab) > FIRMWARE | BODY **2.6** | sanity: this is the probe build |
| 3 | MENU > Custom Menu (gear tab) > the group **E** page (it lists EV STEP, METERING, AEL METERING, ISO, ISO STEP, ISO-AUTO SET ...). Do not press OK on any row | **Photograph the whole page** (rows 1-5 visible), then scroll down once and photograph again | read rows **1, 3, 5** (below) |
| 4 | Leave the menu. Take 3 photos (JPEG + RAW), look at one in playback, open Custom Menu E again | photograph rows 1-5 again | the texts are still there: nothing re-used that RAM after boot |
| 5 | Power off and on, open Custom Menu E | photograph | same texts after a cold start |
| 6 | Optional: press OK on row 1 (EV STEP), look at the pop-up title, Back | pop-up title photo | the pop-up reads the same record (second reader of the same text) |

What rows 1, 3, 5 show:

| Row 1 / 3 / 5 | Meaning |
|---|---|
| `T 4BF000` / `H 4C9000` / `E 4CFFFF` exactly | **loaded and read**, all three places up to the last byte 0x6F4CFFFF: M0 works; #89 stage 0 (table at 0x6F4C9000), #27 D12 (0x6F4BF000), #35 (0x6F4C7000), #83 D1 may place **data** in the seg A tail up to 0x6F4CFFFF. Code from the tail is still U |
| row 1 shows T, row 3 or 5 blank / garbage | the copy stops short (DMA length ceiling, F5): write which rows; the highest shown text tells how far it goes |
| one row shows other characters / cut text | a part of the range is copied wrong: close-up photo |
| the rows show their stock names EV STEP / AEL METERING / ISO STEP | the pointers were not applied: wrong file or not English |
| the rows are blank | the tail is **not** loaded or was overwritten before the menu was drawn (M0 not honoured: then #89 option B, #27 RAM holes) |
| the menu freezes or the screen corrupts when Custom E opens | not loaded and the drawer met a garbage record (F9): same verdict as blank; **do not open Custom E again**, power off (battery out if needed) |

Write down for each of steps 3-5: row 1 / 3 / 5 text as shown, or "blank", "garbage", "freeze".

## 6. Risk and recovery

| Risk | Likelihood / effect | Recovery |
|---|---|---|
| The longer DMA (+71,088 B, F5) fails and seg A (menus, kernel data) is missing | I: low (the same helper, 1.5 MB already, only +4.7 %); effect: no boot | stock `DCOLYMP/E0689999.BIN` on the card + hold OK at power-on: the update branch does not run uS2_2 (F8) |
| The raise overwrites RAM that stock uses between boot and shutdown | I: low (F4: no reference to the range; the area is 0xFF filler in the image; the copy runs before seg B); effect: random failure | the same, flash stock |
| A garbage record when the tail is not loaded (F9) | only if M0 fails; effect: Custom E freezes / garbled, never boot | power cycle without opening Custom E; flash stock |
| Camera shows the 2.6 digit | display only | none needed |

Everything is one file; the previous build (v25 / any v26) stays flashable the same way.

## 7. Tests, mutation, CRAP (2026-12-08)

`test_memprobe.py`: 14 tests, run `uv run --no-project --with pytest python -m pytest test_memprobe.py -q` (about 70 s: `make.verify` walks the 21 MB image). Every expected byte is written by hand from the stock dump:

| Test | What it pins |
|---|---|
| hand records, constants and addresses | the UTF-16 records, T / H / E addresses, E ends at 0x6F4D0000, the uncached alias |
| ops | v25 ops + only the digit replaced (fl08's, verbatim) + exactly 7 ops in order, each `expect` / `new` |
| builder output | `B.main` regenerates the committed JSON byte for byte; no `sha256` (not pinned); command line |
| copy-end instruction | the 20 bytes at 0x6F1BB0C1 (`mov imm,d0 / add 0x90CB6000,d0 / mov 259,d1 / call 0x6F1BE54D`), a0 / a1 set-up, both lengths, flash = 0x80060020 + offset |
| stock context | marker bytes 0xFF, tail 0xFF to 0x6F50C000, `de 00 00` before it, old imm `50e84b6f` |
| round trip | patched block 1 pointer -> block 0 record -> decoded text; only word 0 of each entry changes; the stock text of each entry is the named row |
| diff | block 0 changes exactly: digit, 3 imm bytes, three records; block 1 exactly three words; blocks 2-3 unchanged |
| usage | each GUI is used by exactly its two elements, items 90 / 158 / 221 -> those rows, group E list |
| clash | no other `builds/e-p1-v2[5-7]*.json` op overlaps; merges with s0 (take) and fdmf2: 0 conflicts; README claim row present |

`test_memprobe.py` now has 14 tests (all green, about 40-65 s). Machine-checked, 2026-12-08:

| Target | Mutants | Killed | Survivors, triaged |
|---|---|---|---|
| `build_memprobe.py` (throwaway in-process AST mutator: every int +1, every bytes literal first byte xor 1, every string + `x`, `==` / `!=` / `<` / `<=` ... flips, `+` / `-` swaps, `and` / `or`; docstrings skipped; `pytest -x` against `test_memprobe.py`, builder copied to `research_notes/.mut_tmp*`, removed afterwards) | 123 | 119 (96.7 %) | **4**: (a) `and` -> `or` in the assert `out.count(digit) == 1 and len(out) == len(v25)` (both halves are true for any real v25 / fl08 pair: **equivalent**, the assert is a guard); (b) `sys.path.insert(0, ...)` -> `insert(1, ...)` in `stock_pointers` (no module of that name earlier on the path: **equivalent**); (c) `sys.argv[1:2]` -> `[1:3]` (the script takes one argument: **equivalent**); (d) the default output path string `builds/e-p1-v27-memprobe.json` + `x`: **missing test, fixed** (`test_default_output_path` runs `main()` against a temp copy of the repo layout), re-run: killed |

CRAP (comp^2 * (1-cov)^3 + comp, threshold 30; coverage.py branch coverage of `build_memprobe.py` 95 %, radon complexity): `ops` 7 (cov 100 %), `where` 2, `stock_pointers` 2, `main` 2, `record` 1, `spec` 1. None over 30. The only uncovered line is the `__main__` guard (runs in a subprocess by `test_command_line`).

No C or assembly in this build (no code in the camera), so no simulator test applies.

## 8. Open points (U)

- Can **code** run from the seg A tail? (#102, #103 need it.) A later probe would put a 6-byte function there and hook it; not done here (more risk, no need for #89).
- DMA length ceiling above 0x174850 (F5): only the camera tells (step 1).
- What a garbage text record does to the drawer (F9): only matters if step 3 fails; the photo of a failure answers it.
- Stock behaviour without M0: I, not tested (see section 1).
