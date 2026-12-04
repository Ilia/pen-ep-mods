# E-P1 menu row "PEAKING" (Off / Red / Yellow / White): static study, fw 1.4 (2026-12-05)

Scope: `firmware/OLY_E_068_1402_0000_0000.BIN`, block 0 (runtime 0x6F191420 + offset) and block 1 (languages).
Read-only: nothing built or flashed. Labels: **V** verified from bytes or disassembly, **I** inferred, **U** unknown.
Builders: `stubs/stageB_menu_row.py` (stage B edit list, asserts every stock byte) and `stubs/stage5_peaking_menu.py`
(stage C stub). Scratch: `$SCRATCH/ep1-menu/` (`txt.py`, `regs.py`, `refs.py`, `menus.py`, `elem.py`, `lab2.py`).

## Short answer

1. **The row is feasible, with no new code in the menu.** The E-P1 already has a **dormant row** for setting
   **264 (prm 0x9A21)**: 1 byte, default 0. It has a complete row display (element 587, label blanked to
   "nothing"), an OFF/ON pop-up (588), a current-value display (589), and its entries in the value-text and
   item→display tables. But it is in no menu list, and no code reads it by constant (V). Re-enabling it in Custom
   Menu A (AF/MF) after MF ASSIST as "PEAKING: OFF / RED / YELLOW / WHITE" takes **17 field edits (62 bytes) in
   segment A, 8.4 KB of new data in free space, and 2 in-place English text edits** (stage B). Stage C is a
   400-byte stub v2 at 0x6F1B1F20 and a 9-byte hook.
2. **Setting 344 is not dormant (V):** screen 24 shows it (with 334–345, 336 and 337). Use 264.
3. **How the menu works (V):** a menu screen is a state machine (52-byte states) plus a template of groups. Each
   group lists **setting ids**. Each id has a display element (a 24-byte-record display list) that draws the label,
   the current value and the pop-up. Texts are **GUI id = text index + 56** (0x6F52BEEA).
4. **Texts:** OFF (GUI 156), "R:RED" (429), "Ye:YELLOW" (427) exist. There is no PEAKING and no WHITE, and the GUI
   cannot reach new ids (anything ≥ 730 is an image). So two existing English strings are overwritten in place:
   "EYEPIECE SHUTTER" (451) → PEAKING and "DIAL MENU" (422) → WHITE. As far as found, neither is used (I).
5. **Recovery (V static):** all menu edits are segment-A data or new data used only by segment A. The language is
   loaded only by segment-B code (0x6F52BBE3…), after the card-update decision. A broken menu leaves the OK-held
   update working.

## Stage 0 findings (2026-12-05)

### Text ids (V; corrects the first version of this note)

- 0x6F52BFC6/0x6F52BEEA turn a GUI id g into a text index: g < 31 → index g; 31 ≤ g < 87 → image; **87 ≤ g < 730 →
  index g − 56**; g ≥ 730 → image. The text table comes from (0x6018BF14)+0x10, the loaded language header.
  Example: MF ASSIST is text 498 = GUI 554; OFF is text 100 = GUI 156.
- The first version searched for raw text indices, which is why it found nothing. Appending new text ids is not
  possible (they would land in the image range). Overwriting in place is the only cheap way.
- Language load: 0x6F293250 type 0/1 (load a language entry to 0xAFE5F100) is called only from segment B
  (0x6F52BBE3, 0x6F52BC3B, 0x6F52BC8B). The pre-decision call 0x6F29313D only reads resource directory headers
  (V). The loader accepts sizes < 0x13AB00 (0x6F29340D).

### Menu structure (V)

| Part | Where | Format |
|---|---|---|
| Screen descriptors | 0x6F4778AC, 41 × 24 B (0x6F392900, index 1–40) | `{u32 n_states, template, state table, p3, p4, flag}`. **Screen 5 = the Custom Menu** (9 groups A–I; 129 states). Screens 6 and 7 are reduced variants; screens 1–4 are the main menu (5 tabs) for different modes |
| Template (copied to RAM when the screen opens) | screen 5: 0x6F46EA0C | 9 group pointers, u32 group count, state map pointer, 0 |
| Group record | group A: 0x6F46E898 | `{u32 header item, ptr items (u16[n]), u32 n, ptr flags (u16[n])}`. A = [36 AF MODE, 256 AF AREA, 257 {⋯} SET UP, 118 RESET LENS, 267 BULB FOCUSING, 55 FOCUS RING, 417 MF ASSIST] |
| State table | screen 5: 0x6F46CC44, 129 × 52 B | 13 words `{up, h, down, h, left, h, right, h, OK, h, back, h, page 0x6C}` (target state, handler). States 0–8 = tabs A–I, 9–72 = rows, 73–128 = value lists. A value-list state's up/down are 0x200000 + its own index (stay, the handler changes the value) |
| State map | 0x6F46E678, u32 per state | g << 16 \| r << 8 \| (1 for a value list). 0x6F391BAF gives the item = group[g−1].items[r−1] |
| p3 / p4 | 0x6F46EB00 / 0x6F46EA3C | `(state << 16 \| item)` for row states / list states, ended by 2000 |
| Item → row element | 0x6F4616D2, 125 × `{u16 item, u16 element}`, ended by 2000; read at 0x6F365C69/0x6F365C97 | the row drawer 0x6F365BEE draws this element at each row position |
| Elements | pointer table at (0x6F3ECA80) = 0x6F45AA0C; drawn by 0x6F39DFCB | display lists of 24-byte records, cmd 0 = end. cmd 3 = text/image `{3, GUI id, x, y}`. cmd 8 = callback by sub-op (table 0x6F461F98): 43 bind a setting, 45 text, 49 `{current-value element, pop-up element}`, 52 value text via table 0x6F460E60 (122 × 16 B), 88 value → element list |
| Value lists (mode controller) | 0x6F4A40A8, 275 × 20 B | `{u16 info, u16 flags, ptr values, ptr, u16 n, u16 width, u16}` |
| Empty element ids | 536, 537, 1239–1244 → the empty list 0x6F45A2F0 | free for new elements (I) |

**Decoded row: MF ASSIST (setting 417, prm 0x4FB1, values 0/1).** It is in group A, row 7 → state 15 (down 16,
right/OK → list state 78). Item→element: 847. Element 847: `{8,43, info 417}` binds it, `{8,45, x 6, y 16, GUI 554
"MF ASSIST"}` is the label, `{8,49, 849, 848}` holds the current value (849) and the pop-up (848). Element 849 uses
`{8,88, kind 4, info 417, 2 → [0→850, 1→851]}`; 850 and 851 draw OFF (156) and ON (154). Pop-up 848 has a title
`{3, 554}`, 2 cursor slots and `{8,45, 216, 86/118, OFF/ON, idx 0/1}`. State 78 has handlers 0x6F391E33/0x6F391E05
(change value), 0x6F391EE9 (OK) and 0x6F391F4D (back).

**Decoded row with 3+ values: USB MODE (setting 119, prm 0x8951, values 255/0/4/2).** It is in group D, element
281. Its current value uses op 52: table entry 13 at 0x6F460F30 → list 0x6F45F84C `{1,0,value,element,0}` ×6.
Pop-up 283 has 4 entries (AUTO, STORAGE, MTP, PRINT). The 3-value {⋯} SET UP pop-up 603 is the layout copied below.

### Setting 344 and the alternative (V)

| Setting | prm | Shown? | Code reads (constant) | Values | Verdict |
|---|---|---|---|---|---|
| 344 | 0x9EA1 | **yes**: screen 24's list (334–345) | 0 | 1–4 | not dormant |
| 336/337 | 0x9E21/0x9E31 | **yes**, the same list | 0 | 1–5, 0 | not dormant |
| **264** | **0x9A21** (1 B, default 0, registered 0x6F2DBD44) | **no** list on any of the 40 screens | **0** setting-id, **0** prm-tag | [0,1] → [0,1,2,3] | **use it** |

264 is one of 20 "blank-label" dormant rows (all labels 730), probably features of the E-P2/E-620 family left in
the code (I). It is the only one with no code reader. Saved at power-off like its neighbours: I, checked by
stage B.

## Stage B: the row alone (appears, changes, persists; the stub ignores it)

Builder `stubs/stageB_menu_row.py`; every stock byte below is asserted.

**New data (8,376 B) at 0x6F32E400–0x6F3304B8.** This is free space: 0xFF, unreferenced, copied at reset (see
code-space-hooks.md).

| Item | Address | Size |
|---|---|---|
| State table: a copy of screen 5's, with state 15 down → 129, state 16 up → 129, new row state 129 (up 15, down 16, left 0, right/OK 130, the handlers of state 15) and list state 130 (a copy of 78 with self 130, back/OK 129) | 0x6F32E400 | 6,812 |
| State map + 0x10800, 0x10801 | 0x6F32FE9C | 524 |
| Group A items (+264) and flags (+1) | 0x6F3300A8 / 0x6F3300B8 | 16 + 16 |
| p3 + (129 << 16 \| 264), p4 + (130 << 16 \| 264) | 0x6F3300C8 / 0x6F3301F4 | 300 / 200 |
| Value list [0, 1, 2, 3] | 0x6F3302BC | 4 |
| Op-52 list: 0→590 OFF, 1→591 RED, 2→1239 YELLOW, 3→1240 WHITE | 0x6F3302C0 | 48 |
| Elements YELLOW, WHITE (copies of 590 with the text changed) | 0x6F3302F0 / 0x6F330320 | 48 + 48 |
| Pop-up, 4 entries, in the layout of 603: title PEAKING, OFF / R:RED / Ye:YELLOW / WHITE at y 54–150 | 0x6F330350 | 360 |

**Edits of stock bytes (block-0 offset in brackets):**

| Address | Stock → new | What |
|---|---|---|
| 0x6F477924 (`0x2E6504`) | `81000000` → `83000000` | screen 5: 129 → 131 states |
| 0x6F47792C (`0x2E650C`) | `44cc466f` → `00e4326f` | state table |
| 0x6F477930 (`0x2E6510`) | `00eb466f` → `c800336f` | p3 |
| 0x6F477934 (`0x2E6514`) | `3cea466f` → `f401336f` | p4 |
| 0x6F46EA34 (`0x2DD614`) | `78e6466f` → `9cfe326f` | state map |
| 0x6F46E89C / A0 / A4 (`0x2DD47C`…) | `7ce8466f`, `07000000`, `8ae8466f` → `a800336f`, `08000000`, `b800336f` | group A items, 7 → 8 rows, flags |
| 0x6F4A5074 / 7C (`0x313C54`, `0x313C5C`) | `6afe496f`, `0200` → `bc02336f`, `0400` | value list of 264 |
| 0x6F4612A4 / A8 (`0x2CFE84`, `0x2CFE88`) | `b804466f`, `02000000` → `c002336f`, `04000000` | op-52 list of 264 |
| 0x6F45B33C (`0x2C9F1C`) | `b0e43f6f` → `5003336f` | element 588 → 4-entry pop-up |
| 0x6F45BD68 / 6C (`0x2CA948`, `0x2CA94C`) | `f0a2456f` ×2 → `f002336f`, `2003336f` | free elements 1239, 1240 → YELLOW, WHITE |
| 0x6F3FE440 (`0x26D020`) | `da02` → `fb01` | row 587 label 730 (blank) → GUI 507 (text 451) |
| 0x6F3FE620 (`0x26D200`) | `9a00` → `ad01` | element 591: ON → R:RED |
| block 1 `0x21E8C0` | text 451 "EYEPIECE SHUTTER" → `0700 0100` "PEAKING" `0000` (20 of 38 B) | label (English only) |
| block 1 `0x21E664` | text 422 "DIAL MENU" → `0500 0100` "WHITE" `0000` (16 of 24 B) | value (English only) |

Not changed: screens 6 and 7 (the reduced Custom Menus; when they are used is U, and the row is absent there),
other languages (they show their old words for ids 451 and 422).

**Camera test.** 1. MENU → Custom → A, page 2: PEAKING, value OFF. 2. Set RED, YELLOW, WHITE: the pop-up and the row
show them. 3. Power off/on: the value stays. 4. Rows 1–7 of A and group B open as before, and wrap-around
(A1 ↔ I last) still works. 5. Peaking is still red, because the stub ignores the row.

## Stage C: wire the stub (`stubs/stage5_peaking_menu.py`)

stage4_peaking_yy plus, at S: `get(0x9A21)` via 0x6F1C0401 (frame `[d2,d3],12`, as 0x6F34CEEE).
- 0 or ≥ 4 → a local copy of the OFF path (hide).
- A value different from LAST (0xAF1B1F10, 0xFF at boot) → store it and hide, so the next pass takes FIRST.
- FIRST writes palette entry 2: R = 255, G = 255 if value ≥ 2, B = 255 if value = 3. Red, yellow and white are
  values 1, 2 and 3.

400 B at **0x6F1B1F20–0x6F1B20AF** (block-0 `0x20B00`); counter 0x6F1B1F11; hook 0x6F52FB4E (`0x39E72E`)
`dcd223c8ffcbcbcbcb`. The region 0x6F1B1F10–0x6F1B20B0 is 0xFF in stock (V). Disassembled: branches land on
instructions (V). The stock OFF block in the copy is now unreferenced (dead, harmless). Tunables: T at 0x6F1B2073
(`0x20C53`), MASK at 0x6F1B1FCA (`0x20BAA`).

## Risks

| Risk | What the camera shows | Label |
|---|---|---|
| A wrong state link | the cursor jumps to a wrong row, or the menu hangs; the OK-held update still works (segment A only) | I |
| Handlers or code that assume screen 5 has 129 states or a fixed list order (p3/p4 order, RAM sized by state count: 0x6F3619BC allocates n bytes at open) | menu glitch | U |
| The 4-entry pop-up layout copied from 603 (field 0) and its cursor callbacks | drawing glitches in the pop-up | I |
| 451/422 used somewhere not found (code tables, Fn lists) | that place shows PEAKING/WHITE | I |
| 264 read by computed id, or reset by a mode rule | the value changes by itself | I (no reader found) |
| Screens 6/7 | no row in those menu variants | V for the lists, U for when they are used |

The first version's Q1–Q5 are replaced by this note. Kept from it: settings layer (Get_CameraInfo 0x6F34CA1E, Set
0x6F34CA65, info→tag 0x6F3E4850, defaults 0x6F49E3A8, prm image 0x6F2D4950), the block-1 format (directory,
English entry `0x1EF7E0`, table `0x21F914`, string runs), stage A (build-time colour bytes at 0x6F1B1C7B).
No repository code changed (notes and two research builders); mutation testing and CRAP do not apply.
