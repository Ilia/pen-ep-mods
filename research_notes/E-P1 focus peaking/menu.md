# E-P1 menu row "PEAKING" (Off / Red / Yellow / White): static study, fw 1.4 (2026-12-05)

Scope: `firmware/OLY_E_068_1402_0000_0000.BIN`, block 0 (runtime 0x6F191420 + offset) and block 1 (languages).
Read-only: nothing built or flashed. Labels: **V** verified from bytes or disassembly, **I** inferred, **U** unknown.
Scratch scripts: `$SCRATCH/ep1-menu/` (`txt.py` text ids, `regs.py` prm image, `refs.py` reference counts,
`lab.py` table dumper); outputs `ids.txt`, `info.txt`, `inforefs.txt`, `prm.txt`.

## Short answer

1. **Texts (V):** block 1 has one entry per language; English is loaded at 0xAFE5F100 and its header word +0x10
   points to a table of 674 16-byte records `{ptr, w, h, x}`; text id = record index (I, strong). English has "OFF"
   (99, 100, 624) and "ON" (97, 98). No "PEAKING", "RED", "YELLOW" or "WHITE" on their own; there are "R:RED" (373),
   "Ye:YELLOW" (371), "N:NEUTRAL" (370), "R" (665), "Ye" (663) (B&W filter words). 172 zero bytes follow the English
   table: room for four new ids (674–677) and their strings.
2. **Settings (V):** the GUI uses 431 "CameraInfo" ids (Get 0x6F34CA1E, Set 0x6F34CA65), each mapped to a prm tag
   (table 0x6F3E4850) with a default (0x6F49E3A8) and a per-mode value list (0x6F4A40A8). It matches focus-af.md:
   info 36 = prm 0xC021, 252 = 0x98D1, 245 = 0x9812[1].
3. **Dormant setting:** best candidate **info 344 = prm 0x9EA1**: 1 byte, values {1, 2, 3, 4}, default 1, no code
   reads it by constant (V). Whether a menu shows it is **U**: it is in about 70 data lists that were not decoded.
4. **Menu rows: U.** The E-P1's row tables were not found. Searched and ruled out: E-P3/E-PM2-style
   `{item, label, help, kind, param}` records, label-id runs at any stride up to 64 B, and label ids with flag bits.
   The GUI is a set of state-machine screens (0x6F390F2A), not the newer table-driven menu. So I cannot list the
   edits for a new row yet. **Adding the row is not small. It first needs the row table found** (stage 0 below).
5. **Fallback, cheap and ready now:** keep "Off = not MF" (the stub already hides outside MF) and set the colour
   as a build-time byte in the stub: White = 1 byte, Yellow = 7 bytes, both at 0x6F1B1C7B (block-0 `0x2085B`).
   A menu-driven colour needs a v2 stub (≈60 B more) that reads one prm tag per pass. That stub is designed in Q4.

## Q1. Menu system and texts

### Block-1 text format (V)

| Item | Fact | Label |
|---|---|---|
| Directory | block-1 offset 0: 16-byte records `{u32 flash address, u32 size, 0, 0}`. File offset = flash − 0x40700020 (block 1 sits at 0x40700000 with a 32-byte header) | V |
| Language entries | entries 3.. each start with `{u32 lang id, char[4] code, 6 × u32 runtime pointers}`. English: id 1, "ENU", flash 0x408EF800, file `0x1EF7E0`, size 0x32B54. Every entry's pointers assume the same base: **the selected language is loaded at 0xAFE5F100** (code 0x6F293420 uses 0xAFE5F100) | V bytes; the load I |
| Text table | header +0x10 = 0xAFE8F234 → file `0x21F914`: 674 records `{u32 ptr, u32, u32, u32}` (22/46/16 for most labels, 23/46/17 for the help texts). Ids 236–266 have ptr 0 (icon-only records `{0, code, code, 70}`) | V |
| String record | runs `{u16 n, u16 kind, n × u16}` ended by u16 0. kind 1 = UTF-16 text (CR = new line), kind 0x46 = icon codes (e.g. 0x447 = face icon in "{447} FACE DETECT"). The pool is `0x21AFE4`–`0x21F914` | V |
| Id = index | consistent across the whole table (674 records, every pointer lands on a string start). The code that indexes it was not traced (0x6F2933C6/0x6F293473 index 16-byte *font* tables at 0x60232E38, not this one) | I (strong) |
| Slack | `0x222334`–`0x2223E0` (172 B) between the English table end and the German entry are 0 | V |

English ids worth knowing (V): 97/98 ON, 99/100/624 OFF, 101 IMAGE STABILIZER, 103 AF MODE, 105 "{447} FACE
DETECT", 106/107 FACE DETECT ON/OFF, 447 LIVE VIEW BOOST, 459–467 the Custom Menu group names (AF/MF … UTILITY),
495 Fn FACE DETECT, 496 ART FILTER, 497 BACKLIT LCD, 498 MF ASSIST, 351–367 the help texts ("AF mode direct
setting" 356 …), 370 N:NEUTRAL, 371 Ye:YELLOW, 373 R:RED, 663 Ye, 665 R. Full list: `ids.txt`.

### Where rows are defined: U

| Searched | Result | Label |
|---|---|---|
| u16 runs of the group names 459–467 at strides 2–48 B, plain and with flag bits 0x1000/0x2000/0x4000/0x8000, and as u32 | only linear 0..N tables (0x6F2FF8DC …) | V negative |
| u16 runs of ≥ 5 known row labels (61 labels) at strides 4–64 B | only per-language glyph and layout lists (0x6F490000–0x6F49E000) and sorted lists of info ids. Info ids and text ids share the range 0–673, so many hits are info lists | V negative |
| label/help pairs (e.g. 101 with 367 "Sets Image Stabilizer.") | not adjacent anywhere | V negative |
| Text ids as code immediates | 447 and 495 appear only as display-timing values (0x6F543274, 0x6F543292) | V |

What the GUI looks like instead (V unless marked):

- Screens are state machines. 0x6F390F2A(a0 = state table of 52-byte records, d0 = screen id such as
  0x02000085, d1 = first state) creates a 28-byte screen object in the stack at 0x60240F9C/0x60240FC4.
  Example: 0x6F3865AC starts screen 0x02000085 with table 0x6F471A58.
- 0x6F391087 ("appmenu::appmenu", string 0x6F469FCC) runs a screen from a context. Contexts are built at
  0x6F3618D9 → 0x6023ECFC, 0x6F3620B2 → 0x6023ED34, 0x6F386550 → 0x602406AC.
- Per-setting tables keyed by info id. They are not rows, but a row will point into them (I):
  - value lists 0x6F4A40A8–0x6F4A5624: 275 × 20 B `{u16 info, u16 flags, ptr A, ptr B, u16 n, u16 w, u16}`. With
    w = 1 or 2, A holds n byte or halfword values; with w = 64, A is an n × 64 per-mode bitmap.
  - dependency lists of 34 B ending in 2000 (0x6F47AD16…). Example: `{36, 36, 115, 2000}` = AF mode → S-AF+MF.
  - records `{34, 33, 32, info, group}` at 0x6F4B6740….

**No fully decoded example row** can be given. Next static step: follow the MENU key's screen (the screen ids
compared at 0x6F391204–0x6F391247 dispatch through the 8-byte table 0x6F469FF4) down to the code that draws a
row's label, and read the table it indexes.

## Q2. Persistent settings

| Layer | Fact | Label |
|---|---|---|
| CameraInfo (GUI) | ids 0–430. Get **0x6F34CA1E** (d0 = info) → tag 0x6F34CB25, index 0x6F34CBAE → prm getter. Set **0x6F34CA65** (d0 info, d1 value) → 0x6F1C044E. Ids 1000–1026 and 3000–3015 use small extra tables; 6000 is a RAM word. 3,134 constant-id call sites cover 284 of the 431 ids | V |
| Map | 0x6F3E4850: 431 × `{u16 prm tag, u16 index}` (`info.txt`). Defaults 0x6F49E3A8: 431 × u32 (0x6F39B6D2) | V |
| Per-user / bank / My Mode | USER = prm 0x8B54[info] (0x6F34CCC6); BANK = 0x8B64[bank·431 + info] (0x6F34CC7C, 2 banks); MY = 0x85D4[info + k·431] (k = 0..3, dump 0x6F38F6CE) | V |
| prm tags | bits 0–2 = element size (1/2/4), bit 3 = signed, tag >> 4 = slot in the RAM directory 0x60182114 (8 B per slot: `{tag, count, data ptr}`), or 0x6018A114 when 0x60192110 ≠ 0 (0x6F1BFB67). Getter 0x6F1C0401 → 0x6F1C053F | V |
| Registration image | 0x6F2D4950–0x6F2DC074 (kernel range): 534 records `{u16 tag, u16 count, defaults padded to 4}` (`prm.txt`). Registered by 0x6F1BFAB7… into the directory. The bank of a tag follows its data address (0x6F1C0327: 1–7) | V |
| Saved at power-off | flash banks with checksums (strings "Mode_Bank0/1", "Bank0 chksum OK", 0x6F1B1785…). CameraInfo settings survive power-off as on every body | V strings, I mechanism |

**Cross-check (V):** focus-af.md's prm 0xC021 is info 36 here, and 37 call sites load 0xC021 before the getter, as
it says. 0x98D1 is info 252 (values 1, 0) and 0x9812[1] is info 245. 0x5021, the E-PM2's AF-mode menu value, is
info 424 here (values: a 4 × 64 bitmap). It has no constant reader, which fits focus-af.md's "U" for it.

**Dormant candidates.** Criteria: no constant-id Get/Set and no constant-tag prm call (98 of 431 infos pass,
`inforefs.txt`); a 1-byte tag; a value list with ≥ 4 values.

| Info | Tag | Values (list) | Default | Note | Label |
|---|---|---|---|---|---|
| **344** | 0x9EA1 (1 B) | 1, 2, 3, 4 | 1 | exactly 4 values; registered (0x6F2DBF84) | V tables; dormant U |
| 336, 337 | 0x9E21, 0x9E31 | 1, 2, 3, 4, 5, 0 | 0 | a pair (same group in 0x6F4B6790) | V; U |
| 345 | 0x9EB1 | 0, 1, 2 | 0 | 3 values only | V |

"No code reads it" is V for constant ids only. These infos are in about 70 data lists each (per-mode lists
0x6F49B358…, 0x6F4ABF86, 0x6F4ACC6C, 0x6F4B6822 …). A menu row would reach its setting through such a list, so
**whether any shown row uses 344 is U** until the row table is known. Do not use it before that is checked.

A new tag is **not** simple (I): the registration image lives in the kernel range and runs at boot (0x6F1BFAxx),
on the same path as the updater decision. A changed image also changes the size and checksum of the flash bank
image, and the stock code may then reset the settings. Spare array slots exist (0x8B54[431..499], 0x8B64[862..999],
0x85D4[1724..4999], 4 B each), but no info id reaches them, so a row cannot bind to one.

## Q3. Cheapest way to add the row

The exact edits are **U** because the row table was not found. By analogy with EPM2Mod and the E-P3 (I), they
would be: an enlarged copy of the page's row table with one new row, the loads of its address re-pointed, the row
count, last-index and row-state constants, the group size, a value list (reuse an existing 4-value one if one with
values 1–4 exists, e.g. info 344's own list), and the label ids. Until the table is found the size cannot be
estimated; EPM2Mod's took 44 edits and 2.2 KB.

Texts:

| Option | Cost | Risk | Label |
|---|---|---|---|
| Reuse: OFF 99, "R:RED" 373, "Ye:YELLOW" 371, "N:NEUTRAL" 370 for white; no label word exists, so the row name still needs a new text | 0 B for the values | "N:NEUTRAL" reads oddly | V ids |
| Append 4 records (ids 674–677: PEAKING, RED, YELLOW, WHITE) in the 172 B slack after the English table: 64 B of records + ≈ 66 B of strings | ≈ 130 B, English only | the directory size (block-1 `0x34`, 0x32B54) must grow, or the bytes are never copied. Whether the loader checks an id count, and whether something else uses the RAM just past 0xAFE5F100 + 0x32B54, is U. The language load may run before the updater decision (U), so a bad size could stop the start-up before recovery is possible | I |
| Overwrite strings in place (as EPM2Mod) | no size change | needs texts that are never shown. None identified | U |

## Q4. How the stub reads the value and applies the colour

- **Read:** call the prm getter once per pass at the top of the stub: `mov TAG,d0` (`fc cc` imm32, because tags
  ≥ 0x8000 must not be sign-extended), `mov 0,a0` (`90 00`), `clr d1` (`04`), `call 0x6F1C0401,[d2,d3],12` (the
  frame of the stock caller 0x6F34CEEE). Cost ≈ 25 instructions (directory lookup and one load). Next to the
  19,200-cell loop this is nothing. The data pointer is fixed after registration (I), so a cached address would
  also work, but it is not needed.
- **Colour:** the palette is taken when the plane is shown (stub comment, camera-tested): the FIRST path writes
  entry 2 (0x6025D1D4–D6) and then shows. So a colour change has to go through hide → FIRST:

```
    v = get(TAG)
    if v not in {Red, Yellow, White}: goto OFF        ; Off = hide, as when not MF
    if v != LAST: LAST = v; goto OFF                   ; hides; the next pass takes FIRST with the new colour
    (existing MF / live-view / display-size / face-task guards)
FIRST: R = 255; G = (v != Red) ? 255 : 0; B = (v == White) ? 255 : 0 ; store D4, D5, D6; show
```

  LAST is one byte in the free run, e.g. 0x6F1B1F10, accessed through 0xAF1B1F10 as the counters are. It is 0xFF
  at boot, so the first pass always resets. Off = "treat as not MF" is the existing OFF path. Size: about
  +60 B over the 306 B stub. Put v2 at 0x6F1B1F20 (free 0xFF up to 0x6F1B6CF0 in stock). Hook 0x6F52FB4E as
  now.

## Q5. Staged plan

**Stage 0 (study, no build): find the row table.** Start from the MENU screen's draw code (Q1 leads). Decode one
Custom Menu row: label id, info id, value list, help, group. List every reader of the table's address and of its
counts. Then check whether info 344, 336 or 337 appears in any row or page list. Without this, stages B and C
cannot be specified.

**Stage A (now, no menu): build-time colour.** On `e-p1-no-ibis-peaking-yy` (or its successor), at the FIRST path:

| Colour | Address (block-0 offset) | Stock | New |
|---|---|---|---|
| Red | – | – | unchanged |
| White | 0x6F1B1C7B (`0x2085B`) | `00` (clr d0) | `cb` (nop): G = B = 255 |
| Yellow | 0x6F1B1C7B–81 (`0x2085B`–`0x20861`) | `00 fc 82 d5 d1 25 60` | `fc 82 d5 d1 25 60 00`: store G = 255, then clr, then B = 0 |

No branch lands inside these 7 bytes (they are straight-line code between FIRST's gate call and `bra DRAW`, V from
the builder). Risk: none beyond the current build. A wrong byte gives a wrong colour or none.

**Stage B (after stage 0): the row alone, read but unused.** Add the row bound to the chosen dormant info. The stub
is unchanged. Proof: the row shows OFF/RED/YELLOW/WHITE, the value survives power-off, and the other rows are
unchanged. Edits: from stage 0 (U). Camera shows if wrong: wrong row text, a row that opens the wrong list, or a
menu crash or hang.

**Stage C: wire it.** The stub v2 from Q4 at 0x6F1B1F20, with the hook 0x6F52FB4E re-pointed. Mapping for info 344
(values 1–4, default 1 after a full reset): 1 Off, 2 Red, 3 Yellow, 4 White. A camera that has never set it gets
Off (I: the stored value on the owner's camera is unknown).

**Risks and recovery.**

| Risk | Label |
|---|---|
| Menu and row-table edits are seg A/B data. Seg A/B are copied only on the normal start, after the OK-held decision 0x6F1BB018, so a broken menu cannot stop the card updater (code-space-hooks.md) | V static |
| Block-1 edits: the E-P3's block-1 text change flashed and ran (bodies/e-p3). On the E-P1, when the language is loaded relative to the decision is U. Keep block-1 edits in place or inside the entry; a changed entry size is the risky one | I |
| A new prm tag or a changed registration image: kernel range, start-up path, flash-bank layout | I, avoid |
| Using info 344 while some screen or mode rule also uses it | U until stage 0 |
| The getter in the mov task: read-only, no lock (EPM2Mod does the same on the E-PM2) | I |

Not changed: no build, tool or emulator file. Mutation testing and CRAP do not apply: no code in the repository was
changed (scratch scripts only).
