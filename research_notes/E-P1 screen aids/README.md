# E-P1 2.6 screen aids: peaking sensitivity (#40, #10), zebra (#43), and the design for the overlay features (2026-12-07)

Base: `builds/e-p1-v25.json` (unchanged). Labels: **V** read from bytes/disassembly or run in the simulator, **I** inferred,
**U** unknown (needs the camera). Nothing was flashed, no build spec was written, `builds/` and `build/` untouched.
Op lists (scratch, not in the repo): `$SCRATCH/sa/out/e-p1-sa-{sens,zebra,both}.json`. Regenerate:
`python3 -I "research_notes/E-P1 screen aids/build_sa.py" <out-dir>` (assembles `src/sa.S` with `build/toolchain`, builds the three
lists, runs `tools/make.py` `apply` + `verify` on each; any failure is a hard stop).

## Part A: what was built

| List | Adds to v25 | Ops |
|---|---|---|
| `e-p1-sa-sens.json` | Custom Menu A row **PK LVL** (LOW / NORMAL / HIGH) = the peaking edge threshold (#40, #10) | 215 |
| `e-p1-sa-zebra.json` | Custom Menu A row **ZEBRA** (OFF / LOW / NORMAL / HIGH) = marks pixels with luma >= 250 / 235 / 220 in live view (#43) | 215 |
| `e-p1-sa-both.json` | both rows (PEAKING, PK LVL, ZEBRA in that order) | 232 |

Each list is the v25 ops with a few replaced plus new ones; `apply` + `verify` pass; every stock byte is asserted (`expect` /
`expect_sha256`; long Olympus tables are copied from stock with `parts`, not quoted). The three lists share one live-view body
(`src/sa.S`, 559 B at 0x6F1B5F00), so `sens` also reads the zebra tag (value 0 = off) and `zebra` the sensitivity tag (raw 0 = NORMAL =
v25's threshold 40): with the rows unchanged at their defaults a list behaves exactly like v25.

### How it works (V code, simulator-tested; the camera is U)

- **Body** `sa_body` replaces v25's peaking body S (0x6F1B1F35): v25's first instruction there becomes `jmp 0x6F1B5F00` (5 B, in v25's op 38,
  the only v25 byte range changed that is not menu data). It keeps the v25 contract exactly: entered inside `call S,[d2,d3,a2,a3],20`, leaves with
  `ret [d2,d3,a2,a3],20`. So v25's own trampoline works, and so does stage 0's `call PEAK_BODY` (set `PEAK_BODY = 0x6F1B5F00` in its link script
  and drop the 5-byte jmp op when merging; both work).
- **One pass, three settings** (stock getter 0x6F1C0401, tag in d0, a0 = 0, d1 = 0): PEAKING 0x9A21 (v25), PK LVL 0x30C1, ZEBRA 0x81F1. Peaking
  counts only in MF live view (v25's guards 0x601F79A5 == 1, 0x601F79AD == 1); the zebra counts in any live view. Wanted nothing: hide (v25's path).
  The key (peaking | zebra << 2) changing hides once, then the next pass shows with the new palette (v25's logic).
- **Draw**: the v25 160x120-cell loop, with the threshold in a3 and the zebra bias in a2 instead of immediates. Per cell: edge = |Y(x+1)-Y| + |Y(y+1)-Y| >=
  TH (LOW 64, NORMAL 40 = v25, HIGH 24); zebra = Y >= 250 / 235 / 220 as `(Y + 256 - T) >> 8` (the v18 form); plane index 3 where zebra, else 2 where
  edge, else 0 (a cell that is both shows as zebra). Palette 2 = the PEAKING colour (v25), palette 3 = magenta (written on every first show).
  Peaking off uses a3 = -511 (no edge possible), zebra off uses a2 = 0 (`(Y+0)>>8` is 0): no second loop. The row counter lives in a state byte
  (0xAF1B1F12) so a2/a3 are free. Cost: about 12 more instructions per cell than v25: **U on the camera** (cadence; MASK 1 = every 2nd pass, a build-time
  constant `MASK` in `sa.S`).
- **Menu rows**: the v25 method (research_notes/E-P1 focus peaking/menu.md) once per row. Only one dormant setting has a complete row (264, used by
  PEAKING). Two more have **no reader at all** (V: no `mov id,d0` before any info getter/setter, no tag in any getter call, no immediate use):
  **30 (prm 0x81F1, default 0)** and **399 (prm 0x30C1, default 1 in the defaults table 0x6F49E3A8, 0 in the prm image: patched to 0)**. Their rows lack
  a pop-up and a value record, so: the value record is **taken over from dormant 265 / 266** (rewrite its info, list pointer, count; the records
  are used only by the menu hash built at start-up, loop 0x6F39BBB5, 275 records), the pop-up and one value element are new data, the other value elements
  are the dormant row's own, re-texted in place, and element ids 682-685 (dormant setting 279's row: referenced only by its own row, scan in the test) hold
  the new pop-ups/elements. v25's state table is extended in place (131 -> 133 / 135 states; v25 ops 8 and 9 replaced; the longer table ends 0x6F32FF6C,
  below v25's data at 0x6F3300A8), the state map, items, flags, p3, p4 are relocated into my run 0x6F33B800, and v25's 7 pointer ops are re-issued with new values.
  Raw values: PK LVL list [1, 0, 2] shows LOW, NORMAL, HIGH (so raw 0 = the default = NORMAL); ZEBRA list [0, 1, 2, 3].
- **Texts**: no new strings can be added (menu.md), so two English strings are overwritten in place, as v25 does: text 418 "DIAL P" -> **ZEBRA**, text
  419 "DIAL M" -> **PK LVL** (18 B records). Values reuse LOW (GUI 371), NORMAL (213), HIGH (370), OFF (156). These sit in the same family as the "DIAL S" /
  "DIAL MENU" strings v25 already took (elements 2899-2903 draw all five): **U** whether that screen is ever shown on the E-P1; check it.

### Free space (V, asserted by the test and the generator)

My runs 0x6F33B800-0x6F33C800 (block-0 offsets 0x1AA3E0-0x1AB3E0) and 0x6F1B5F00-0x6F1B6CF0: 0xFF in stock **and** in v25, no 32-bit word with any 0x?F
alias and no `dd`/`dc` rel32 in v25's code lands in them. Used: 0x6F1B5F00-0x6F1B612E (code, 559 B) and 1.45 KB (sens) / 1.54 KB (zebra) / 1.93 KB (both) of the first run (tables, pop-ups). Not touched:
0x6F1B4210-0x6F1B4AAF, the other agents' ranges, 0xAF33C800 and up. State bytes 0xAF1B1F10-15 are in v25's own 0xFF run next to v25's LAST/CNT. Also written in
v25-owned space: the longer state table (0x6F32E400-0x6F32FF6C), v25's old copies of the relocated lists stay as dead data.

### Checks run

- `test/test_build_sa.py` (pytest, 14 tests, about 100 s): the pieces, and each list read back as the camera reads the menu: states chain (15 -> PEAKING -> new rows -> 16 and
  back), state map, items, p3/p4, row element label and pop-up id, value record, op-52 list, value-element texts, pop-up entries, block-1 texts, defaults,
  PEAKING unchanged, only allowed places written, nothing stage 0 replaces, free runs 0xFF and unreferenced.
- `test/run.sh <scratch>` (simulator, `mn10300-elf-run`): the real `sa.S` at its real address with fakes of the four stock functions at their stock addresses
  (entered the stock way, clobbering every register their caller saved): a sweep of PEAKING x ZEBRA x PK LVL values against a C model of the spec, palette
  bytes, show arguments, hide on key change, every-second-pass cadence, sensitivity change without re-show, MF/LV-flag gating, value >= 4 = off, every refusal
  (through-run, face task, non-LCD, gate), bad buffer index, buffer choice, d2/d3/a2/a3 and sp preserved.
- Mutation: see Part C (numbers at the end).

## Part B: design notes for the overlay features (on stage 0's C framework)

Framework assumed (research_notes/E-P1 2.6 stage 0): features are C functions called from `s0_tick`, drawing into the 320x240 8-bit plane (index 0
transparent, 1 white, 2 peaking colour, **3 now zebra magenta**, 4-7 free, palette at 0x6025D1CC, 4-byte entries) and sharing it with peaking. Rules from
stage 0: functions entered from a hand-written hook take no arguments (or the hook reserves 12 B); face detection on = plane owned by the face task = no overlay.
**Coordination with this work**: while `s0_tick` returns non-zero the body above is not called, so zebra and the sensitivity only apply on passes where C does not own
the plane; the clean merge is `PEAK_BODY = 0x6F1B5F00` and the C compositor (M6) calling the body when no text is up, or porting the loop into C later.

### #42 battery percentage

- **Raw source (V)**: the A/D read 0x6F1E0CD1 (`d0` channel, `[d2,a2],12`, blocking), channel **4** = battery (5 sites; channel 11 = thermistor, 2 sites). The stock
  check calls **0x6F1E0FA5(d0 = raw u16, d1 = mode)** with the fresh channel-4 value at exactly two sites (0x6F1E08C5 mode 0, 0x6F1E0F18 mode 1).
  0x6F1E0FA5 compares the raw value with 240 and with two RAM limits (u16 at 0x601F3498 and 0x601F349A; a u16 at 0x601F34A8 and a byte at 0x601F3496 on the other
  path) and returns a class (256 / 512). The debug shell prints `vbat16` and `vbat8 = raw >> 2` (fovea notes). So the raw scale is 10 bit (I).
- **Capture hook (design)**: patch the **entry of 0x6F1E0FA5** (one site covers both callers), not the callers: its first instructions are `mov d0,d2 (82); extbu d1
  (15); cmp 1,d1 (a5 01); bne 0x6F1E0FB3 (c9 0a)` = 6 B. Replace them with `jmp stub` (5 B) + `nop` (1 B). The stub (in free space, a call site
  within 32 KB is not needed): `movhu d0,(0xAF…VBAT)`, replay the four instructions (the `bne` re-targeted: taken -> `jmp 0x6F1E0FB3`, else `jmp 0x6F1E0FAB`).
  No stock call is added, no semaphore is taken, the stock warning logic sees the same registers (it is the callee's own first instruction replayed).
  Do not call 0x6F1E0CD1 from our code (blocks on a flag; the E-PL3 needed semaphore 5; U here).
- **Raw -> %**: U until calibrated. Scale: E-PL3 9,770 uV/count with 2 cells (I for the E-P1, which has a BLS-1 7.2 V pack: full about 8.3 V, the stock low
  threshold is the RAM word 0x601F3498, set at start-up (U where)). Plan: stage A shows the raw value (and `raw >> 2`) in the plane for a discharge log
  (full, 75, 50, 25, warning, shutdown, with and without live view/AF/flash); stage B: median of 5, hysteresis (never increase except on a charge/power-cycle),
  a 6-point piecewise table in `.rodata`, `--%` when raw is 0 or 0xFFFF or the sample is under load (shutter/flash/AF in progress: gate on 0x6025D328 == 60
  and no AF flag). Display: plane text near the stock icon (position of the icon: U; stock `g_current_batt_mark` u8 0x60244873 gives the icon level (V address)). The stock
  icon and warnings are untouched (we only read), so "not weakened" holds by construction; z-order of the plane against the stock OSD is U (stage 0 camera check 5).

### #41 focus contrast meter

- **Source (V design)**: CPU, the same read as peaking. The displayed buffer `table[(idx+2) mod 3]` (table 0x6F595BE0, idx u32 0x6025D664), luma sample s of a line at byte
  `4*(s/2) + s%2`, stride 3840 B; a 160x120 cell grid reads Y at `base + 7680*cy + 12*cx`, +5 (next cell sample) and +3840 (next line). The meter is the sum of the same gradient
  `d = |dx| + |dy|` over a bounded centre window (default 64 x 48 cells = 3072 cells, 0x6F… region from the AF area later): `sum >> 10` fits u16 (max 3072 x 510 = 1.57 M < 2^21), so no overflow
  and no division; normalise to 0..100 with a running reference (peak hold with slow decay), show as a bar (index 1 on a 40 x 6 px box) + peak tick, label "RELATIVE" or an
  unlabeled bar (the issue wants it identified as relative: a fixed caption string).
- **Why not the AF unit (V)**: the contrast statistics unit (0x9AE00000, ISR 0x6F272D7F, summaries 0x602164A4...) is only fed while an AF client is attached; in MF the stock code
  attaches none (I strong, fenykl). An own client (request bit 0x20000, cmd 7, 2 slots 0x6021657C/80, private DMA buffer) is medium-hard and can stall AF: not for 2.6.
- **Cost**: the loop is the peaking loop without stores: about 3 ms per redraw, run every 4th pass. In C it shares the cell loop with peaking and zebra (M6 moves the loop into C so one pass
  computes edge flag, zebra flag and the window sum). Under stock magnify (prm 0x98D1 == 1) the image is a 1:1 sensor window (I): the meter stays valid but the absolute
  level differs: reset the reference when 0x98D1 / 0x9812[1] change.
- **Camera checks**: flat wall stays low; sweep MF on a chart peaks at focus; dim vs bright scene; with peaking off (the meter must not need the PEAKING row).

### #49 configurable overlays / #50 individual toggles

- **State source**: one byte `ov_mask` in the C data run (0xAF339E00...), bit per overlay (peaking colour is separate: setting 264), read by every feature, written only by the menu path.
- **Persistence (V constraint)**: every persistent value needs a camera setting. Settings with a complete row: 264 (PEAKING), and now 30 and 399 (this work). The remaining unreferenced infos
  are few: from the scan of the 20 blank-label rows only 30, 399 and 264 have **no** reader by constant; 73 and 74 have none either but 74's list holds codes (2053, 2166-2170), not choices, and 73 has no
  row elements; 266, 279, 265 and the rest are read. So 2.6 cannot give each overlay its own row. Design: **one row "SCREEN AIDS"** whose value list encodes presets (a byte holds 255 combinations; the multi-page
  pop-up exists, v25's PICTURE MODE list has 12 entries, 5 per page): e.g. OFF / BATT / METER / BATT+METER / ALL / ... Using one of 30 / 399 for it means giving up ZEBRA or PK LVL as separate rows:
  decide when the feature set is fixed. Alternative that needs no setting: a bit in 0xAF339E00 flipped by a key (not persistent, "respect persistent default" not met).
- **Ordering / collisions**: fixed layout table in `.rodata` (rect per overlay, in plane pixels): battery top-right, meter bottom centre, labels left (stage 0's "2.6" demo rect), zebra/peaking full plane (cell
  grid, drawn first, text above). One compositor pass: clear, marks, then text, then one show (one palette owner: this is the stage-0 plan for M6).
- **Unsafe contexts (V from stage 0)**: face task holds the plane, non-LCD output, gate 0x6F5220CB != 0, through-run not 60 (menu, playback, capture, Live Control): all of these refuse and hide.

### #51 clean live view

- **What it must hide**: only our plane contents (palette index != 0): one `ov_clean` flag makes the compositor draw nothing and hide the plane (`fw_plane_show(4, 0)`); the stock OSD (osddraw
  planes: battery icon, warnings, AF frame, shooting info) is a different set of planes we do not touch, so the essential warnings stay by construction.
- **Stock INFO display modes (U, leads)**: the INFO key cycles the shooting-info styles; the setting "INFO SETTING" (text 486 / GUI 542, row element 795, **item 2174**, pop-up element 796 with "{48c} INFO" GUI 548 and
  "LV-INFO" GUI 705) chooses which are in the cycle; item 2174 is an id >= 2000 (a computed value, not a plain prm: same class as 2053) and its state variable is **not traced**. The OSD code is `apposd::draw_osd`
  0x6F39DFCB. To tie the clean state to the stock cycle, find the variable the INFO handler changes (trace readers of item 2174, or log the key and the OSD state on the camera).
- **Key event (design, cheap first step)**: the key-post function 0x6F1C201F(d0 event) has 4 callers in ui_key; events are `key | 0x02000000` press (I). Build a canary that shows the last event code in the plane,
  press INFO / Fn / magnify / OK on the camera, and read the codes (this is the open "Fn key code" unknown too). Then a 7-byte hook on the post function entry can (a) toggle `ov_clean` on a chosen
  press and (b) let the event pass (never swallow INFO: the stock cycle still happens, "reuse native INFO mode if sufficient").
- **v1 without keys**: `ov_clean` = the SCREEN AIDS row set to OFF; restores on exit by construction (the row is the state).

### #48 picture-in-picture magnifier: **verdict NO-GO for 2.6**

- The live-view image the CPU can read is **already the LCD resolution** (960 x 240 samples = 320 x 240 pixels at 3 samples each, V from the diag build). Cropping and enlarging a window of it shows no
  more detail than the screen already has, so it is not a focus aid.
- The second 320x240 output (three 76,800 B buffers 0xADCF6400 / 0xADD09000 / 0xADD1BC00, table 0x6F595C3C, index 0x6025D6C4, published in 0x6025D6CC) is the same field of view at the
  same resolution (I: the face-detection input, Y only) - no help.
- The stock magnifier (prm 0x98D1 on/off, prm 0x9812 idx 1 ratio x100, set through the setter 0x6F1C044E; "CLIP_LV" sensor window 1:1, the expose packet field +86 `mode_through_zoom_onoff`) changes what the
  **sensor** reads out: only one stream is live at a time. A PiP would need both a full and a clipped stream: time-multiplexing the sensor mode every few frames reconfigures AF/exposure each time (hundreds of ms
  per switch, I) - no.
- A possible later route (U, cheap to test): the mov job's 640x480 input (job set-up 0x6F532C3F-0x6F532C9C). If a 640x480 buffer stays in RAM and is readable, a 160x120 centre crop shown 1:1 in a corner window
  (200x150 plane px at 1.25x, grey from palette 1-7 = 7 levels, edge-friendly) would add real detail. Canary: dump its address/format with the stage-0 text overlay; read-only. Until that exists: keep the native
  magnifier, and make peaking + the meter work while it is on (they do: the cell loop reads the displayed buffer; U on the camera).

## Part C: mutation testing and CRAP (numbers from this session)

Run with `uv run --no-project --python cpython-3.12-macos-aarch64-none --with pytest python -m pytest "research_notes/E-P1 screen aids/test"` and
`test/run.sh <scratch>`. No mutation tool is wired for assembly, and `mutmut` does not cope with a 377-site generator whose test takes 100 s on
this loaded machine (tried: 1,511 mutants, stopped after 103), so the throwaway mutators used are described honestly:

| Target | Mutants | Killed | Survivors, triaged |
|---|---|---|---|
| `src/sa.S` (text mutator: constants +/-1, branch senses, add/sub, xor/or, shifts, mask, every `.set` address digit) against `test/run.sh` | 83 | 82 | 1 **equivalent**: `mov -511,a3` -> `-512` (any value <= -511 gives no edge, d <= 510). Eight others survived the first harness and are **missing tests, fixed**: tag/value >= 4 boundary (4), Y = 255 cell with zebra off, each zebra level's edge pixel (249/250, 234/235, 219/220), the d = 510 cell (`-510` is now killed), and the buffer index 1 and 2 (the displayed buffer is `table[(idx+2) mod 3]`) |
| `parts_from`, `piece_bytes`, `utf16_record` (AST mutator, unit tests) | 29 | 27 | 2 **equivalent**: `max(j, i+1)` with `i-1`, and `while k < n` as `<=` (same output). Seven others were missing tests, fixed (min-run boundary, match right after a miss, differential test against a reference) |
| `build_rows`, `build_row`, `build_list`, `Plan.put/edit` (AST mutator, 2 random samples of 40 of 377 sites, tests = read-back of the menu) | 80 | 77 | 3 **equivalent**: `R(5)` vs `R(6)` as the pop-up template (they differ only in the fields overwritten), `a + len <= end` vs `<` in the run-full assert, a slice in a note string. Missing tests found and fixed: group A flags contents, pop-up header record, pop-up y / index fields, pop-up length (no trailing byte), alignment of the relocated tables |

CRAP (comp^2 * (1-cov)^3 + comp, threshold 30; coverage.py branch coverage of `build_sa.py` 93%, radon complexity): `build_rows` 20 (cov 100%), `parts_from` 11,
`build_row` 10, `build_list` 10 (cov 96%), `Plan.put` 6, `main` 20 (the CLI wrapper, cov 0%: it only loops over the three lists, which the tests build directly),
the rest <= 3. None over 30. `build_rows` is the one to split if it grows (state table / lists / per-row edits).

## Camera checks (first flash: stock or v25, as always)

1. v25 behaviour unchanged with the rows at their defaults: PEAKING red/yellow/white as v25, same cadence, FIRMWARE BODY 2.5 (or the merged version).
2. MENU > Custom A: after MF ASSIST and PEAKING the rows PK LVL (LOW / NORMAL / HIGH, default NORMAL) and ZEBRA (OFF default), 10 rows in A, scrolling, pop-ups with 3 / 4 entries, the choice persists across power-off, ALL RESET returns to defaults,
   rows 1-7 and group B open as before, A1 <-> I wrap. The "DIAL P/M" labels elsewhere (U: where is that screen).
3. PK LVL: dim uniform wall with peaking on in MF: marked cells LOW < NORMAL < HIGH; textured target sweep: edges still marked at LOW.
4. ZEBRA: AF and MF live view, a chart + a bright lamp: magenta on the clipped areas, boundaries move with LOW / NORMAL / HIGH; **magenta is plane index 3: if it shows black or nothing, entries 3-7 are not usable (U): switch the index to 2 and change the palette 2 colour** (`and 0x0303` and the palette-3 writes in `sa.S`).
5. With face detection on (iAUTO): no zebra (the face task owns the plane): expected.
6. Capture / burst / menu / playback / Live Control / magnify x7 x10 / movie button: no hang, no marks in the saved JPEG, picture settings unchanged for every ZEBRA / PK LVL value (settings 30 and 399 are unread by constant but share their families with real settings: U).
7. Live-view cadence with zebra + peaking both on, against v25.
8. Hold OK at power-on with the card: the updater still runs.

## Risks

| Risk | Effect | Label |
|---|---|---|
| Settings 30 / 399 are read through a computed id or a loop | a picture or exposure parameter changes with the row | I (no reader found), U |
| Plane index 3 not drawn (palette entries 3-7 black/transparent) | zebra invisible | U (stage 0 states it too) |
| Zebra draws only on passes `s0_tick` yields | none in the stage-0 build while text is up | known; see coordination |
| The value record takeover (265 / 266) breaks something that reads their records | none known: only the start-up hash and the menu use the table | I |
| Texts 418 / 419 are displayed by a real screen | 'ZEBRA' / 'PK LVL' shows there | U |
| Longer Custom A (10 rows) | menu glitch | U |
| Cadence: about 12 instructions more per cell | slower live view with peaking/zebra on | U |

## Independent verification (Opus)

Done 2026-12-07 by a separate agent that did not design the work. It checked the bytes again: stock unpacked with `tools/oe.py`, block 0 at 0x6F191420,
disassembled whole with `mn10300-elf-objdump -m am33-2`, and the three lists applied with `tools/make.py`. Scratch: `$SCRATCH/sa-opus/`.
The regenerated lists (`build_sa.py` into `sa-opus/regen/`) are byte-identical to the delivered `$SCRATCH/sa/e-p1-sa-{sens,zebra,both}.json`.
`make.apply` and `verify` pass. pytest: 14 passed. `test/run.sh`: exit 0. No op list needed correcting, so `sa-opus/` holds no corrected lists.
The text above needs the corrections below.

**Verdict: sens CONFIRMED WITH CHANGES (C2, C3), zebra CONFIRMED WITH CHANGES (C1, C4), both CONFIRMED WITH CHANGES (all).** The changes are
documentation and camera checks. No bytes change.

### What holds (V)

- **sa.S at 0x6F1B5F00 (559 B, ends 0x6F1B612E).** v25's body entry 0x6F1B1F35 is now `dc cb 3f 00 00 jmp 0x6F1B5F00`. The rest of v25's old body is dead.
  The callee frames match v25 call for call: GET `[d2,d3],12`, SHOW `[d2,d3,a2],16`, DISP `[],0`, GATE `[d2],8`. It leaves through `ret [d2,d3,a2,a3],20`
  on every path, so it matches v25's trampoline (`call 0x6F1B1F35,[d2,d3,a2,a3],20`). It also matches stage 0's `s0_lv`, which calls `PEAK_BODY` (0x6F1B1F35)
  with the same frame. That works unchanged through the jmp, or with `PEAK_BODY = 0x6F1B5F00`. The loop has the same bounds as v25:
  - Reads stay inside the buffer: last read at base + 919,668, below 921,600.
  - Writes stay inside the plane: 120 x 640 B = 76,800 B from 0xAEE20000.
  - The idx >= 3 guard is kept.
  - The stack depth is the same as v25: the same callees, and the row counter moved to a byte in memory.
  - State bytes 0xAF1B1F12-15 are 0xFF in v25, s0, fl08 and ar1. No build other than this one refers to them.
- **Palette index 3: no longer U, now I (strong).** Start-up 0x6F52DD1A clears all 8 entries of 0x6025D1CC (32 B, `call 0x6F1BD7FE` with 32) and sets entry 1 to white.
  The palette loader 0x6F522103 runs on the first show (0x6F5221B0, when 0x6025B909 != 2) and converts **all 8 entries** to YCbCr, reading RGB through
  0x6F52F4CC (index >= 8 falls back to entry 0). sa.S writes entry 3 to (255, 0, 255) before every first show.
  Entry 3 is loaded exactly like entry 2, which v25 drives on the camera. The 4th byte of each entry is never read.
- **Tags.** 0x30C1 and 0x81F1 have **no immediate in any instruction**, and no data copy outside the info table (0x6F3E4850 + 4*id, read only by
  0x6F34CB25/0x6F34CBAE) and the prm record list. Both are registered. They sit in the 69-record list 0x6F2D4974 at 0x6F2D4A34 and 0x6F2D4BD4, inline value 0,
  in the object 0x601E5964 with its flash backing. No absolute address of the storage appears anywhere.
- **Info ids.** There are 2,929 info-API call sites with a constant id (get 0x6F34CA1E, set 0x6F34CA65, reset 0x6F34CAB4, default 0x6F34CAEC): none uses 30 or 399.
  No instruction uses 399 as an immediate. Every `mov 30,d0` was followed into its call: none goes to an info, value-record or tag function. Of the 130 sites
  with a computed id, the ones read are all generic: whole-range loops 0..430 (snapshot 0x6F39AD58, ALL RESET 0x6F39B15A, bank copy 0x6F34CD05),
  the menu item from the menu tables, or the message interface 0x6F34C76E.
- **Menu read-back** (my own script, not the test). All three hold:
  - Screen 5 has 135 / 133 states, table 0x6F32E400-0x6F32FF6C / ...FF04.
  - Chain down 15 -> 129 -> 131 -> 133 -> 16 and back up. Each new row's handlers equal state 129's, and each list's handlers equal state 130's, page 0x6C.
  - State map 0x10900/0x10901/0x10A00/0x10A01. Group A has 10 items [.., 417, 264, 399, 30] with flags 1. p3 and p4 match.
  - Value records 399 [1,0,2] and 30 [0,1,2,3], byte 17 = 1.
  - Op-52 lists, pop-ups 682 and 683 (3 and 4 entries, LOW/NORMAL/HIGH and OFF/LOW/NORMAL/HIGH, indexes 0..n-1), row labels GUI 475 and 474.

  10 rows in a group is a stock case: group B has 10 rows. Items 30, 399 and 279 are in no group of the 41 screens in stock.
- **Pointers into the moved data.** In each list image, no 32-bit word (0x6F or 0xAF alias) points into 0x6F32E400-0x6F3304B8 or 0x6F33B800-0x6F33C800,
  except the re-issued ones, v25's own pointers, and one stock string fragment at 0x6F466B42 ("…-\0 3o", value 0x6F33002D, already there in v25).
  Dropping v25's op 9 returns the old state map at 0x6F32FF6C-0x6F3300A8 to 0xFF. v25's old items, flags, p3 and p4 at 0x6F3300A8+ stay in place, with no pointer to them.
- **Conflicts.** I diffed each list against the v25 image and did the same for s0, fl08 and ar1. No byte overlaps. Nothing these lists write intersects
  0x6F33A100-0x6F33A224, ar1's other edits, s0's 0x6F334200 / 0x6F339E00 / 0x6F52FB50, or fl08.
  The free runs start exactly at stage 2's announced ends: 0x6F33B800 and 0x6F1B5F00. Both bounds must stay exclusive on that side.

### Corrections (C)

1. **Cost: +8 instructions per cell, not "about 12".** v25's `setlb`..`lne` body is 24 instructions and sa.S's is 32 (+33 %): 153,600 more instructions
   per redraw, still every 2nd pass. New compared with v25: with ZEBRA on, the full loop also runs in **AF** live view, where v25 did nothing.
2. **The value records of 265/266 are not used only by the start-up hash.** `mov 266,d0; call 0x6F394668` at 0x6F36D48D asks the type through
   0x6F39C041 (a hash lookup by id) and the index through 0x6F39BCD9.
   - Before the takeover, record 266 is found (kind 2): the call returns the value's index in [0,1].
   - After it, no record: the call returns the raw `get(266)`.

   For values 0/1 the two are equal, so the behaviour is unchanged (V; 266 has no handler in the 156-entry table 0x6F4784B8).
   I checked 1,725 calls into the 82 functions that use the record hash: no other one uses a constant 265, 266, 279, 30 or 399. The 370 calls with a computed id
   come from the menu.
3. **399 has writers: the mode-bank machinery.** 399 is one of the 226 ids in the per-mode tables 0x6F49B054..0x6F49DDFC, keyed by {mode, kind = setting 168} at 0x6F49E180.
   0x6F39B310 / 0x6F39B3F1 / 0x6F39B4D8 copy bank k of 0x8B64 into the current array 0x8B54. 0x6F34CD05 then copies 0x8B54 into all live ids.
   The trigger is a mode-group change (0x6F3964CC). For 399 the table picks bank 0 in P/A/S/M and bank 1 in the kind-2 modes and most kind-1 modes.
   So PK LVL is a per-mode-group value, like MF ASSIST (417, also in the tables). ZEBRA (30) is in no table, like PEAKING (264).
   Stock reset code writes 399 = **1** (the unpatched default) to the live value and to both banks:
   - ALL RESET 0x6F39B15A, all ids;
   - reset list 0x6F49EC4C (266 ids, includes 264 and 399);
   - bank init 0x6F39B5C1 (list 0x6F49EE6A, 316 ids, includes 30 and 399).

   A camera that ran any of these on stock or v25 most likely holds 1, which is **LOW**. So after flashing, "rows at their defaults = v25" holds only after
   ALL RESET or once PK LVL is set to NORMAL. This is visible in the menu, the display matches what the camera does, and nothing reads 399. The only consequence:
   the "behaves exactly like v25" claim needs that condition.
4. **Texts 418/419 are probably on screen (I, upgraded from U).** Elements 2899 ("DIAL P") and 2900 ("DIAL M") are titles in the layout table at 0x6F3EA4FC/0x6F3EA550
   (records `{13, 1607, 2899, 0, 1608, 1606, 4131, ..}` and `{13, 1610, 2900, 0, 1611, 1609, 4132, ..}`). Element 1606 draws two dial icons and two
   value lists. Custom Menu B has DIAL FUNCTION (item 53, pop-up 421: P / A / S / M / MENU).
   The likely result: MENU > Custom B > DIAL FUNCTION > P shows the title "ZEBRA", and > M shows "PK LVL". v25 already does the same to "DIAL MENU" (now WHITE).
   Cosmetic only.
5. Elements 682-685 are also referenced by op-52 entry 77 (setting 279 -> 684/685) and by element 683 (279's value display). All of these are reachable
   only through row element 681 = item 279, which is in no menu. Fine.

### Still U (camera only)

The screen's state count of 135 against any fixed-size buffer in the menu engine: v25's 131 works, and no reader of the count was found.
Also U: cadence with both rows on, whether index 3 is opaque, and the DIAL FUNCTION title screens.
