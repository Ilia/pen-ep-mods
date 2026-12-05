# E-P1 Live Control: hide PICTURE MODE outside P/A/S/M; "can't change ART in LC" (fw 1.4, BODY 2.3), 2026-12-05

Scope: stock block 0 (`p1.bin`) and the block 0 of the release `builds/e-p1-v23.json` (decoded from
`build/e-p1-v23/card/DCOLYMP/E0689999.BIN`). Read-only: nothing built, flashed or committed. **V** = verified from
bytes/disassembly, **I** = inferred, **U** = unknown. Follows `live-control.md` (the PICTURE MODE row, `lc/lc_pm.py`).
Scratch check script: `$SCRATCH/lcm/` (`lcm.s` source, `fix.py` resolves relocations, `apply.py` applies the delta to a
copy of v23 block 0 and asserts every old byte).

## Short answer

1. **Stock hides item 35 with code, not data (V).** Three places, all keyed on the item id:
   - **Navigation:** the up/down handler 0x6F3E346A runs *after* the engine has already moved to the new row. For item
     35 it calls 0x6F3E2AC3, which returns 2000 when the row must not show. The handler then returns **4**. The menu
     engine (0x6F391316: `cmp 4,a2` → 0x6F391830(event)) feeds the same key again from the new row, so the cursor goes on
     to the next row. Up and down both skip it this way (V code, I that 4 = "repeat the key", consistent with stock).
   - **Open:** the open handler 0x6F3E33C1 reads the remembered item (0x6F3B823A), maps 35 → 2000 when hidden
     (0x6F3E33EA) and asks 0x6F39229F to go to that item's row. 2000 is in no row, so the screen stays on the
     default row of the open transition (s0 entry `{2, 0, 0x6F3E33C1}`: row 2 = WB).
   - **Column cell:** item 35's column element 4649 is `{8,193, 0,0, n 5, k 4, list 0x6F458DE8}`. Op 193 (0x6F374556)
     reads settings 65, 168 and 408 (type 0 = setting value) and picks an element from a row table:
     `[65=0,168=1,408=0] → 4651`, `[65=0,168=1,408=1] → 4653`, `[65=1,*,*] → 4655`. No match draws element 0
     (nothing). That is the empty top slot in P/A/S/M.
   - The strip (4648 → 593) and the background (4645 → 4646) are drawn only for the selected item, so they need nothing.
2. **P/A/S/M test = setting 65 == 0 and setting 168 == 0** (burst-block.md: P/A/S/M are the only non-movie modes with
   168 = 0; 65 is the movie flag, the stock LC code switches on it for 14/36 and the background). Item 35 itself is
   hidden on 65 == 0 and 168 != 1, which is P/A/S/M and iAUTO.
3. **Smallest edit: 92 B of code, 66 B of data, 5 pointer changes. No stock code byte changes.** One stub as the
   handler of the two transitions *into* row 3 (WB ↓ and drive ↑), one replacement open handler, and an op-193
   gate around element 4003 that uses the dormant element 594. Details below.
4. **Q2: no mechanism in our edits blocks the ART selector (V).** The owner's photo shows the PICTURE MODE row
   *selected* in ART mode. On that row ◀ ▶ do nothing: 174's grey conditions include predicate 8 (ART), so
   0x6F35D71F refuses it. The cursor was there because the remembered LC item is shared by P and ART (setting 387).
   The edit above fixes that too: in ART, LC opens on WB, and the PICTURE MODE row cannot be reached.

## Q1. The edit

### Navigation: stub H on the two transitions into row 3

Row 3 is entered only from row 2 (WB, ↓) and row 4 (drive 2053, ↑); left/right stay on the row and the wrap is
13 ↔ 1. The transition handler is a field of the *source* state, so H replaces 0x6F3E346A in those two entries only:

```
H (0x6F1B431C):  add -4,sp
                 call NP,[],4          ; d0 != 0 unless P/A/S/M
                 cmp 0,d0
                 bne skip
                 add 4,sp
                 jmp 0x6F3E346A        ; P/A/S/M: stock up/down handler
skip:            mov 4,d0              ; elsewhere: repeat the key from row 3 → next row
                 ret [],4
NP (0x6F1B4300): mov 65,d0  / call 0x6F394668,[d2,d3,a2,a3],20 / exthu d0 / cmp 0,d0 / bne out
                 mov 168,d0 / call 0x6F394668,[d2,d3,a2,a3],20 / exthu d0
out:             ret [],4
```

Skipping the body on "4" is safe: the stock 35 path runs the body too, but the repeated key lands on the next row,
whose own handler runs the body again (display item, settings 430/387, redraw). In iAUTO both 35 and 174 are hidden;
they are not next to each other, so every press still ends on a visible row (WB ↑ → 35 hidden → 13 (122)).

### Open: replacement handler J for s0

```
J (0x6F1B4335):  add -4,sp
                 call 0x6F3B823A,[],4  ; remembered item
                 exthu d0
                 cmp 174,d0
                 bne stock
                 call NP,[],4
                 cmp 0,d0
                 bne rest
stock:           add 4,sp
                 jmp 0x6F3E33C1        ; stock open handler, unchanged
rest:            jmp 0x6F3E33D9        ; stock handler after its "go to item" call (same frame: sp = entry−4)
```

So a remembered 174 outside P/A/S/M behaves like stock's remembered 35 in P/A/S/M: the screen stays on WB. The
setting keeps 174, so back in P/A/S/M LC reopens on PICTURE MODE.

### Column cell: op-193 gate on element 4003

Element 4003 becomes `{8,193, 0,0, n 3, k 3, list L}`. With k = 3 there are 2 keys (types at L[0..1], settings at
L[3..4]); with n = 3 there is 1 row of 3 u16 (2 keys + result): `[65 = 0, 168 = 0] → 594`. Element 594 points at the
existing cell (0x6F332B00). No match draws element 0, the same as 4649 in P/A/S/M.

Element 594 is the second pop-up of the dormant row 592 (item 265), the sibling of 593 that live-control.md already
reuses (I, same reasoning: 592 is in no screen list). Its other u16 hits are text ids (elements 3131, 3724, 3733: ops
20/72 and type 3), not element references (V).

### Bytes

Code, **0x6F1B4300–0x6F1B435C** (92 B, region A; 0xFF in stock and in v23, below the 0x6F1B6CF0 reference limit):

```
8041dd66031e00f0141ca000c90d2ca800dd57031e00f0141cdf0004f8fefccde1ff0004a000c90af8fe04dc3ff122008004df0004f8fefcdd02
3f200000041cfac8ae00c90bcdbaff0004a000c90af8fe04dc6ff02200dc82f02200
```

NP = 0x6F1B4300, H = 0x6F1B431C, J = 0x6F1B4335 (disassembly checked at the target address).

Data, **0x6F332D40–0x6F332D82** (66 B, region B, right after the LC data that ends at 0x6F332D28; 0xFF in stock and
v23; below 0x6F333000):

| Address | Bytes | What |
|---|---|---|
| 0x6F332D40 | `0800c10000000000000003000300000000000000702d336f` + 24 × `00` | op-193 record + end record |
| 0x6F332D70 | `0000 0000 0000 4100 a800 0000` `0000 0000 5202` | L: types 0,0; settings 65,168; row [0,0 → 594] |

Pointer changes:

| Address (block-0 offset) | Stock | v23 | New | What |
|---|---|---|---|---|
| 0x6F332654 (`0x1A1234`) | `ff` | `c1333e6f` | `35431b6f` | LC state 0, open entry: 0x6F3E33C1 → J (in lc_pm.py's state table) |
| 0x6F3326AC (`0x1A128C`) | `ff` | `6a343e6f` | `1c431b6f` | row 2 (WB) ↓ entry (target 3): 0x6F3E346A → H |
| 0x6F33270C (`0x1A12EC`) | `ff` | `6a343e6f` | `1c431b6f` | row 4 (drive) ↑ entry (target 3): 0x6F3E346A → H |
| 0x6F45E898 (`0x2CD478`) | `f0a2456f` | `002b336f` | `402d336f` | element 4003 → op-193 gate |
| 0x6F45B354 (`0x2C9F34`) | `b0e73f6f` | `b0e73f6f` | `002b336f` | element 594 → the PICTURE MODE column cell |

In `lc/lc_pm.py` terms: the three state fields are its own data (s0 entry 3, row-2 ↓ and row-4 ↑ handlers), and
the 4003 pointer is its own stock edit with a new value. The only new stock field is 594's pointer.

### Not changed

- Strip, value text, background: drawn for the selected item only (kind 11), so unreachable means invisible.
- The ▲▼ page arrows and page count (generic, 13 rows → 3 pages). Outside P/A/S/M page 1 shows a blank third slot,
  as stock shows a blank first slot in P/A/S/M.
- Stock code: no byte of 0x6F3E33C1 / 0x6F3E346A / 0x6F3E2AC3 changes.

## Q2. "With a profile selected I can't change ART in Live Control"

Checked every path from our edits to the ART selector (row 1, item 35 shown as 409 ART / 410 SCN):

| Candidate | Finding | Label |
|---|---|---|
| Getter stub 0x6F1B2200 | Called only from 11 pipeline sites (LV colour context, art LV set-up, capture), not from the UI getter 0x6F394668. It maps Picture Mode 7–12 only when 0xC011 is 3–6 (P/A/S/M). In ART 0xC011 is 69–74 and passes through | V |
| Stub 0x6F1B4000 | Per-slot capture settings for modes 69–74 / 78–83; reads, never writes settings | V |
| Drive rules (2053 list) | The 12 new rules need 168 == 0, so they never match in ART | V |
| Dependency {174 → 2053} | Fires only when 174 changes. The ART handlers change 409/410 and 153, then 0x6F397058 | V |
| ART row's handlers 0x6F3E3642 / 0x6F3E35D2 | Kept on row 1 in the v23 state table. Their only gate is 0x6F35D71F(409/410), whose predicates [4, 20, 50] (409) and [4, 20, 50] (410) do not read 174 | V |
| **The PICTURE MODE row being selected** | Up/down write the remembered item to settings 430 and 387. 0x6F3B823A reads 391 (setting 412 class 3), 430 (class 5) or else 387, so P and ART share it. Leave LC on PICTURE MODE in P, turn to ART, open LC: the cursor is on PICTURE MODE (the owner's photo). Its conditions [4, 8, 9, 10, 11] include 8 = ART (168 == 1 and 408 == 1), so 0x6F35D71F refuses ◀ ▶. Nothing changes, whatever the stored Picture Mode is | V code; matches the photo |

So it is most likely just the row: ◀ ▶ were pressed on PICTURE MODE, not on the ART row (two presses of ▲ away,
past WB). With the Q1 edit, LC in ART opens on WB and the row cannot be reached, so this goes away. A quick camera check
on the current build: in ART, press ▲ to the top "ART n" row, then ◀ ▶. It should change.

## Camera checks (after the edit)

1. P: LC shows PICTURE MODE in row 3; ▲▼ reach it from WB and drive; LC reopens on it.
2. ART, SCN, iAUTO, movie: no icon in the third slot; ▲▼ go WB ↔ drive directly; with the remembered item 174, LC opens
   on WB; ◀ ▶ on the ART row change the filter.
3. Back to P: LC reopens on PICTURE MODE (the setting kept 174).

| Risk | Label |
|---|---|
| Return 4 repeats the key from the new row (stock 35 relies on it) | I |
| Element 594 is free (dormant row 592 only) | I |
| 168 ≠ 0 in iAUTO/SCN/ART, 65 = 1 in movie | I (V for P/A/S/M = 168 0 from the tables) |

No repository code changed (this note only). Mutation testing and CRAP do not apply.
