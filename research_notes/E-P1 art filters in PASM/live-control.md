# E-P1 Live Control: PICTURE MODE (setting 174) as an item: static study, fw 1.4 (2026-12-05)

Scope: stock block 0 (`p1.bin`, runtime 0x6F191420 + offset), checked against the block 0 of `builds/e-p1-v23-rc1`
(every stock byte below is unchanged there, and the new-data range is still 0xFF). Read-only: nothing built, flashed
or committed. Labels: **V** verified from bytes or disassembly, **I** inferred, **U** unknown.
Builder: `$SCRATCH/ep1-lc/lc_pm.py` (asserts every stock byte and the 0xFF range, prints the edit list; run
`python3 -I lc_pm.py [block0.bin]`). `$SCRATCH` = `/private/tmp/claude-501/-Users-ilia-Source-shuttertime-marketing/5869423d-1ecb-4f20-98bf-3f8149e0a18a/scratchpad`.
The full bytes are also at the end of this note, in case the scratch folder is cleared.

## Short answer

1. **Feasible as data, plus one 4-byte immediate in code. No new code.** Live Control (LC) is menu screen 39. The
   right-hand column, the bottom strip and the value text are all display-list elements looked up **by item id**.
   The strip enumerates the item's ordinary value list (for 174, A2's 12-value record 0x6F4A4328). Nothing limits the
   strip to fewer than 30 values; it scrolls 7 at a time with ◀ ▶ arrows, like WB and ISO.
2. **Adding PICTURE MODE as a 13th item (recommended): about 1.8 KB of new data at 0x6F332600 and 14 stock fields
   (52 bytes).** IS stays as it is. PICTURE MODE goes in row 3, after WB, so it is on page 1. The column pages 6 rows
   at a time, so 13 rows make 3 pages (the last one holds 122 alone). All the per-item tables have to be copied and
   grown by one entry: the state table, state map, item→state list, item list and flags, the column's
   item→element table, and the two "selected item" lists. Two element ids are needed: **4003** (free) and **593**
   (the pop-up of the dormant menu row 265).
3. **Replacing IS is smaller (7 fields, 22 bytes, same new elements)** but has two loose ends (see "Fallback").
4. **Applying the value (I/U):** the LC left/right handler sets 174 through the same generic setter the menus use
   (0x6F39524F), and the live-view task rebuilds its colour context on its settings event. So stock values 1–6
   should apply at once (I). For the film looks (7–12), the art-specific live-view set-up (0x6F531CCA) runs only when
   live view starts. So the preview may stay partly un-art until live view restarts (U, camera test). Nothing else
   depends on IS being in LC.

## Q1. How Live Control is built (V unless marked)

### Screen and states

| Part | Where | Content |
|---|---|---|
| Screen 39 descriptor | 0x6F477C54 (`0x2E6834`) | `{13 states, template 0x6F4775BC, states 0x6F4772A4, p3 0x6F4775F0, p4 0x6F4775EC, 0}` |
| Template (48 B copied to RAM 0x6023E9CC at open, 0x6F3619A9) | 0x6F4775BC | 1 group pointer (0x6F4775AC), count 1, state map 0x6F477548 at +40 |
| Group record (stays in ROM) | 0x6F4775AC | `{0x851, items 0x6F47757C, 12, flags 0x6F477594}` |
| Items (u16) | 0x6F47757C | **35, 12 WB, 2053 drive, 429 IS, 396 aspect, 14 quality, 24 flash, 9 ISO, 2 metering, 36 AF, 362 face, 122** |
| States (52 B each) | 0x6F4772A4 | s0 = open (handler 0x6F3E33C1). Row r = state r: up `0x200000\|r−1` / down `0x200000\|r+1` (wrap 12↔1) with handler 0x6F3E346A; left/right stay on r with 0x6F3E355D / 0x6F3E34E8; OK 0x6F3E36B2. Row 1 (item 35) uses left/right 0x6F3E3642 / 0x6F3E35D2 (shooting-mode set + 0x6F397058). Row 12 (122) OK = 0x6F3E36D1 |
| State map | 0x6F477548 | 13 × `0x10000 \| r << 8` |
| p3 (item→state, u16 pairs) | 0x6F4775F0 | `{2129,0},{35,1},{12,2},…,{122,12},{2000,0}`; read by 0x6F39229F (open: go to the remembered item) |
| Remembered item | settings 387 / 391 / 430 (u16, no value list; by mode 0x6F3B823A) | written on each up/down (0x6F3E34C5) |

Screen 40 (8 items, incl. 157) is the movie LC. It draws its own right column (elements 4695/4696, fixed rows), so it
does not use the tables below (I for the strip side).

Item 35 is the first row but returns 2000 in P/A/S/M (0x6F3E33EA: setting 65 == 0 and 168 != 1), so up/down skip it
and its column slot draws nothing. That is why the owner's photo starts with WB in the second slot of a
6-row page (I, consistent with the 6-row layout below).

### Drawing (per item id)

The LC display is elements **4645 + 4648**, from the layer table at 0x6F3EB354 (movie: 4693 + 4694).

| What | Element / record | Lookup |
|---|---|---|
| **Right column** (icons) | 4648 `{8,103, 0,0, 43, 6, list 0x6F458CF8}`: sub-op 103 (0x6F36CD7D) draws rows page-wise. Page size 6, x 273, y 28/56/84/112/140/168. Page start = ((r−1) div 6)·6 from the state map | item → element via **table 43 = 0x6F461E62** (`{item, element}` u16 pairs, 2000-ended; picked by `mov 0x6F461E62,a2` at **0x6F36CEF8**): 35→4649, 12→4657, 2053→4661, **429→4663**, 396→4667, 14→4669, 9→4677, 24→4675, 2→4679, 36→4681, 362→4687, 122→4689, 157→4691. The table ends at 0x6F461E96, followed by ASCII, so there is no room to append |
| Column cell (IS) | 4663: `{8,43, item 429, 4, 0x6F458E40}`, `{8,207, x19 y14, item 429, info 429, 51, n 4, list 0x6F459178}` | sub-op 207 (0x6F375D67): key = 0x6F394668(info) (the **code**), list `{code, GUI}` pairs, no header, unmatched = 730 (blank). Highlighted when the cursor row is this item |
| Up/down arrows | 4648 `{8,212,…,6,…}` (0x6F37656A) | pages = (group count + 5) div 6: generic |
| **Selected item's strip + text** | 4648 `{8,88, kind 11, n 13, list 0x6F458D0A}` (record 0x6F458DB8) | kind 11 = item of the current state (0x6F391BAF). 429→**4664** = `{8,88, kind 57, [(429→4665),(388→4666)]}` (kind 57 = LC display item 0x6F3E33B8; 163/388 are the WB/IS sub-variants). 4665 = `{21,2787 strip},{21,2948 text}` |
| Per-item background | 4645 `{8,88, kind 11, n 13, list 0x6F458C18}` (record 0x6F458C4C) | every item → 4646 (35 → 4647); 4646 = `{8,88, kind 4 on setting 65: 0→1096, 1→1117}` |
| Item title text | 4395 `{8,88, kind 3, n 83}` | already contains **174 → 4435 "PICTURE MODE"** |

**Strip element** (WB 2784, IS 2787, art 2791):

```
{8,218, 0,0, 2000}                 enable/grey each value (0x6F376A00 → 0x6F36256C, max 30 values)
{21, 1090}                          strip background (1090 = 7 slots + arrows; 1103 = 5 slots; 1088 = art)
{8,189, x40,y220, step39, 2000, visible 7, n, …, list}   values: list = {51, 22} header + (n−1) {code, GUI} pairs
{8,190, 21,206, 39, 1091}           cursor box
{8,191, x40,y220, step39, 2000, 0, n, …, list}           the current value, highlighted
{8,217, 3,213, 296,213, 2000, 0, 511,2047, 0x6F41F8B4}   ◀ ▶ "more" arrows (WB, ISO)
```

How values are enumerated (0x6F37425C, V): the slot count is the item's **value-list count** (0x6F3CD0FB(item) →
info, 174 → 174; 0x6F3955A7 → count of record 0x6F4A4328 = 12 in A2). Slot i shows the list entry whose code has
display index (scroll + i). The 189 list is only a code→icon map, so its order and completeness do not matter, and a
code with no entry draws nothing. The scroll offset 0x60243FF4 and visible count 7 (0x6F3CD14A: 5 for item 14, else
7) are kept by 0x6F3CD07C / 0x6F3CD158 / 0x6F3CD1F7 / 0x6F3CD276. **Value text** (IS 2948, art 3051):
`{8,185, 156,187, 0,0, 2000, n, 511,767, list}`, with list = `{51,0}` + `{code, text GUI}` pairs (IS: 204 "IS OFF" …).

## Q2. WB icons and ▶ paging; text instead of icons

- WB's strip 2784: 11 values `{0→1408 AUTO, 8→1136, 10→1135, 9→1129, 1→1137, 5→1457, 6→1458, 7→1459, 20→1456,
  15→1460, 11→1455}`. 7 are visible, and 217 draws ◀ ▶ when more exist (V). The value text above the strip comes
  from the 185/193 element of the item.
- **Text in the strip: possible but impractical.** 189/191 draw each GUI id with 0x6F373392 → 0x6F3626E5 (size) +
  0x6F37E7C9 (draw). That is the same pair the 185 value text uses for text GUIs, so a text id would render (I). But
  the slots are 39 px apart, and "PALE&LIGHT COLOR" would overlap its neighbours. No stock LC strip shows text (V for
  the strips listed above). So: icons in the strip, and the **name as the value text** (texts 114–119, which the SD
  loader re-points to the film names).
- Icons that exist: picture-mode icons by code 0→972, 1→966, 2→962, 3→960, 5→968, 6→952 (elements 365–368/693/694,
  V). The ART-filter icons from item 35's LC column/strip, drawn over the tile 1033 with the colour set 1100/1099
  (strip) or `{8,175,…,0x6F458BFC / 0x6F458CE4}` (column): 70→1348, 69→1349, 71→1350, 72→1351, 74→1352, 73→1353
  (V, elements 2791 and 4653). So codes 7–12 (POP ART, SOFT FOCUS, PALE, LIGHT TONE, GRAINY, PIN HOLE slots) get
  1348–1353, the icon of the ART slot each film look replaces.

## Q3. The edit: add PICTURE MODE as row 3 (recommended)

New order: **35, 12, 174, 2053, 429, 396 | 14, 24, 9, 2, 36, 362 | 122**. In P/A/S/M, page 1 shows WB, PICTURE MODE,
drive, IS and aspect; quality moves to page 2. To keep page 1 as it is, append 174 at the end instead: change `ORDER`
in the builder. With wrap-around, UP from WB then reaches it in one press.

New data, **0x6F332600–0x6F332D28 (1,832 B, block-0 `0x1A11E0`)**: region B (0x6F32E3B8–0x6F33C800, reset copy,
no references, code-space-hooks.md). Stage B ends at 0x6F3304B8 and A2 at 0x6F330F60. Checked: 0xFF in stock and in
rc1, and no u32 or 0xAF-alias reference into it.

| Item | Address | Size | Content |
|---|---|---|---|
| items | 0x6F332600 | 26 | the 13 ids above |
| flags | 0x6F33261C | 26 | 13 × 1 |
| states | 0x6F332638 | 728 | s0 stock; each row r a copy of its item's stock state (174 copies WB's, the generic one), links rebuilt: up r−1 (1→13), down r+1 (13→1), left/right stay r. Rows 1 (35) and 13 (122) keep their special handlers |
| state map | 0x6F332910 | 56 | 14 × `0x10000 \| r << 8` |
| p3 | 0x6F332948 | 60 | `{2129,0}`, `{item, row}` × 13, `{2000,0}` |
| column table 43 | 0x6F332984 | 60 | stock pairs with `{174, 4003}` inserted after WB |
| 4645 list | 0x6F3329C0 | 56 | stock 13 + `{174, 4646}` |
| 4648 list | 0x6F3329F8 | 56 | stock 13 + `{174, 593}` |
| column icon lists (207) | 0x6F332A30 / 48 / 60 | 3 × 24 | PM codes 0–6 → 972…; codes 7–12 → 1033; codes 7–12 → 1348–1353 |
| strip lists (189) | 0x6F332A78 / 94 / B0 | 3 × 28 | `{51,22}` + the same three maps |
| value text (185) | 0x6F332ACC | 52 | `{51,0}` + 0→692 VIVID, 1→693 NATURAL, 2→463 MUTED, 3→512 MONOTONE, 5→694 PORTRAIT, 6→513 CUSTOM, 7→117, 8→114, 9→116, 10→118, 11→119, 12→115 (the film names via the SD loader) |
| element 4003 (column cell) | 0x6F332B00 | 168 | `{8,43,174,4,0x6F458E40}`, `{207 PM}`, `{8,175,1,4,0x6F458BFC}`, `{207 tile}`, `{207 art}`, `{8,175,1,4,0x6F458CE4}`, end. These are 4663's and 4653's records with item/info 174 |
| element 593 (strip + text) | 0x6F332BA8 | 384 | `{218}`, `{21,1090}`, `{189 PM}`, `{21,1100}`, `{189 tile}`, `{189 art}`, `{21,1099}`, `{190}`, `{191 PM}`, `{21,1100}`, `{191 tile}`, `{191 art}`, `{21,1099}`, `{217 arrows}`, `{185 text, n 13}`, end. This is WB's strip geometry; each 189/191 layer has n 7 |

Stock edits (all asserted by the builder; block-0 offset in brackets):

| Address | Stock → new | What |
|---|---|---|
| 0x6F477C54 (`0x2E6834`) | `0d000000` → `0e000000` | screen 39: 13 → 14 states (the RAM state array is sized from it at open, 0x6F3619BC) |
| 0x6F477C5C (`0x2E683C`) | `a472476f` → `3826336f` | state table |
| 0x6F477C60 (`0x2E6840`) | `f075476f` → `4829336f` | p3 |
| 0x6F4775E4 (`0x2E61C4`) | `4875476f` → `1029336f` | template: state map |
| 0x6F4775B0 (`0x2E6190`) | `7c75476f` → `0026336f` | group: items |
| 0x6F4775B4 (`0x2E6194`) | `0c000000` → `0d000000` | group: 12 → 13 items |
| 0x6F4775B8 (`0x2E6198`) | `9475476f` → `1c26336f` | group: flags |
| 0x6F36CEFA (`0x1DBADA`) | `621e466f` → `8429336f` | imm32 of `mov 0x6F461E62,a2` (0x6F36CEF8, `fcde…`) in sub-op 103: column table 43 → copy |
| 0x6F458C58 (`0x2C7838`) | `0d00` → `0e00` | 4645 list count |
| 0x6F458C60 (`0x2C7840`) | `188c456f` → `c029336f` | 4645 list |
| 0x6F458DC4 (`0x2C79A4`) | `0d00` → `0e00` | 4648 list count |
| 0x6F458DCC (`0x2C79AC`) | `0a8d456f` → `f829336f` | 4648 list |
| 0x6F45E898 (`0x2CD478`) | `f0a2456f` → `002b336f` | element 4003 (empty list 0x6F45A2F0; no reference found) → column cell |
| 0x6F45B350 (`0x2C9F30`) | `d8e63f6f` → `a82b336f` | element 593 (pop-up of dormant row 265, referenced only by row 592) → strip + text |

Element ids: the stock empty ids are 0, 536, 537, 1239–1244, 3884–3934, 4003, 4005 and 4014. Ids 1239–1244, 536 and
537 are used by peaking and A2. 3884–3934 are referenced by a table at 0x6F4619BC, and 4005/4014 by code (`mov
4014,d0` …). That leaves 4003 (V: its only u16 hit is inside a call displacement at 0x6F27EC88). The second id is
taken from dormant row 265 (I: 265 is in no screen list, like 264). It has no overlap with rc1's edits.

No limit hit (V): strip flags ≤ 30 values, the scroll offset is u16, the 189 loop is bounded by the list's n and the
value count, and the column paging is generic. Untouched: 0x6F3CD0FB (174 maps to itself), 0x6F3CD14A (7 visible),
and the 35/14/36/122 special cases in 0x6F3E3413/0x6F3E346A.

### Fallback: replace IS (row 4) in place

Use the same new data minus the states/map/p3/items/flags/table copies. Repoint the IS elements instead of using new
ids:

| Address | Stock → new |
|---|---|
| 0x6F477582 (`0x2E6162`) item list | `ad01` → `ae00` |
| 0x6F477600 (`0x2E61E0`) p3 key | `ad01` → `ae00` |
| 0x6F461E6E (`0x2D0A4E`) column table key | `ad01` → `ae00` (still → 4663) |
| 0x6F458C24 (`0x2C7804`) 4645 key | `ad01` → `ae00` |
| 0x6F458D16 (`0x2C78F6`) 4648 key | `ad01` → `ae00` (still → 4664) |
| 0x6F45F2E8 (`0x2CDEC8`) element 4663 | `8891456f` → column cell |
| 0x6F45F2EC (`0x2CDECC`) element 4664 | `8498456f` → strip + text |

Loose ends: (a) a remembered LC item of 429 (settings 387/391/430) is no longer in p3, so LC opens on the default
row, not on IS (I, harmless). (b) Any user of 4648's list for item 429 outside photo LC (the list also contains movie
item 157) would show nothing (U, cosmetic; IS is off anyway). Adding avoids both.

## Q4. Does it apply at once; does anything need IS in LC

- Left/right on a generic row: 0x6F35D71F(174) (greyed? 174's conditions [4,8,9,10,11] grey it in ART/SCN, as in the
  menu) → 0x6F394534 / 0x6F39445D step the 64-byte value records of 0x6F4A4328, skipping disabled entries →
  **0x6F39524F**, the generic set + dependency + notify path the menus use → redraw (V for the calls; I that the
  menu pop-up uses the same setter). A2's 7–12 records have 60 zero bytes after the value. That works in the menu
  only if this setter is fine with it, and the LC path is the same.
- Live view: the mov task (0x6F52F9A3, in the wrapper 0x6F52FB4E we already hook) rebuilds the colour context
  0x6F530CAA on event bit 1 (V). That covers Picture Mode 1–6 and, through the A2 stub, lv[87]/lv[91] (I). **The art
  live-view set-up 0x6F531CCA (0x6025D408 code, flags) runs only at LV start** (callers 0x6F531F6D, 0x6F53214F; V).
  Stock LC's item 35 forces that with 0x6F397058 in its own handlers; the generic handler does not. So a switch to or
  from a film look in LC may preview partly until LV restarts (menu, playback, mode dial) (U, the first camera check).
  If it does, the fix is a small custom left/right handler for row 3 that also triggers the LV restart path (not
  designed here).
- **Nothing depends on IS being in LC (V for the LC code):** the LC code tests only 35, 14, 36, 122, 24, 2053, 163 and
  388. The `cmp 429` sites in segment A (0x6F37B014, 0x6F3B8486, 0x6F3BF07B, 0x6F3C348F, 0x6F3C67AE, 0x6F3C87C6, …)
  are outside the LC functions and are not changed by the "add" plan.

## Risks

| Risk | Label |
|---|---|
| Icon widths at the 39-px step: the art icons were laid out at 45 px (x 44) in stock and may touch. The picture-mode icons' size in a strip has never been seen. Tunable: x/step bytes in the 189/191/190 records of element 593 (0x6F332BD8…) | U |
| Colour set 1100/1099 around only the art layers (stock wraps the whole art strip) | I |
| Live view not switching art processing until restart (Q4) | U |
| Element 593 reuse if dormant row 265 is ever shown | I (no list shows it) |
| PICTURE MODE in iAUTO/ART/SCN: greyed by its conditions, like the menu | I |

## Camera checks

1. P mode, OK: page 1 = WB, PICTURE MODE (icon), drive, IS, aspect; ▼ to pages 2 and 3; wrap from 122 to 35/WB and back.
2. On PICTURE MODE: the strip shows 7 of 12 with ▶, ◀▶ scroll, the name above the strip, and the column icon follows.
3. Pick each film look: name text (SD-loader name), art icon. Watch whether the live view changes now or only after
   MENU/back (Q4). Take a JPEG.
4. Back to NATURAL etc.: LV and JPEG match. A/S/M the same. ART/SCN: row greyed. Movie LC unchanged.
5. Power cycle: LC reopens on the last item (incl. PICTURE MODE); the value is kept.

## New data bytes (0x6F332600, block-0 `0x1A11E0`, 1,832 B; ff = gap)

```
23000c00ae000508ad018c010e0018000900020024006a017a00ffff0100010001000100010001000100010001000100010001000100ffffffff000000000000
ffff000000000000ffff00000000000002000000c1333e6fffff000000000000ffff000000000000400100000d0020006a343e6f020020006a343e6f01002000
42363e6f01002000d2353e6fffff0000b2363e6fffff00000000000040010000010020006a343e6f030020006a343e6f020020005d353e6f02002000e8343e6f
ffff0000b2363e6fffff00000000000040010000020020006a343e6f040020006a343e6f030020005d353e6f03002000e8343e6fffff0000b2363e6fffff0000
0000000040010000030020006a343e6f050020006a343e6f040020005d353e6f04002000e8343e6fffff0000b2363e6fffff0000000000004001000004002000
6a343e6f060020006a343e6f050020005d353e6f05002000e8343e6fffff0000b2363e6fffff00000000000040010000050020006a343e6f070020006a343e6f
060020005d353e6f06002000e8343e6fffff0000b2363e6fffff00000000000040010000060020006a343e6f080020006a343e6f070020005d353e6f07002000
e8343e6fffff0000b2363e6fffff00000000000040010000070020006a343e6f090020006a343e6f080020005d353e6f08002000e8343e6fffff0000b2363e6f
ffff00000000000040010000080020006a343e6f0a0020006a343e6f090020005d353e6f09002000e8343e6fffff0000b2363e6fffff00000000000040010000
090020006a343e6f0b0020006a343e6f0a0020005d353e6f0a002000e8343e6fffff0000b2363e6fffff000000000000400100000a0020006a343e6f0c002000
6a343e6f0b0020005d353e6f0b002000e8343e6fffff0000b2363e6fffff000000000000400100000b0020006a343e6f0d0020006a343e6f0c0020005d353e6f
0c002000e8343e6fffff0000b2363e6fffff000000000000400100000c0020006a343e6f010020006a343e6f0d0020005d353e6f0d002000e8343e6fffff0000
d1363e6fffff0000000000004001000000000100000101000002010000030100000401000005010000060100000701000008010000090100000a0100000b0100
000c0100000d010051080000230001000c000200ae00030005080400ad0105008c0106000e000700180008000900090002000a0024000b006a010c007a000d00
d0070000230029120c003112ae00a30f05083512ad0137128c013b120e003d12090045121800431202004712240049126a014f127a0051129d005312d0070000
230027120c00261205082612ad0126128c0126120e002612090026121800261202002612240026126a0126127a0026129d002612ae00261223002a120c003212
05083612ad0138128c013c120e00401218004412090046120200481224004c126a0150127a0052129d005412ae0051020000cc030100c6030200c2030300c003
0500c8030600b8030700090408000904090009040a0009040b0009040c0009040700440508004505090046050a0047050b0048050c004905330016000000cc03
0100c6030200c2030300c0030500c8030600b803330016000700090408000904090009040a0009040b0009040c00090433001600070044050800450509004605
0a0047050b0048050c004905330000000000b4020100b5020200cf01030000020500b602060001020700750008007200090074000a0076000b0077000c007300
08002b0000000000ae0004000000000000000000408e456f0800cf0013000e00ae00ae003300060000000000302a336f0800af00000000000100040000000000
00000000fc8b456f0800cf0013000e00ae00ae003300060000000000482a336f0800cf0013000e00ae00ae003300060000000000602a336f0800af0000000000
010004000000000000000000e48c456f0000000000000000000000000000000000000000000000000800da0000000000d0070000000000000000000000000000
1500420400000000000000000000000000000000000000000800bd002800dc002700d0070700070000000000782a336f15004c04000000000000000000000000
00000000000000000800bd002800dc002700d0070700070000000000942a336f0800bd002800dc002700d0070700070000000000b02a336f15004b0400000000
000000000000000000000000000000000800be001500ce00270043040000000000000000000000000800bf002800dc002700d0070000070000000000782a336f
15004c0400000000000000000000000000000000000000000800bf002800dc002700d0070000070000000000942a336f0800bf002800dc002700d00700000700
00000000b02a336f15004b0400000000000000000000000000000000000000000800d9000300d5002801d500d0070000ff01ff07b4f8416f0800b9009c00bb00
00000000d0070d00ff01ff02cc2a336f000000000000000000000000000000000000000000000000
```

No repository code changed (this note only). Mutation testing and CRAP do not apply.
