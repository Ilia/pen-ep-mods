# E-P1 Fn button: a "FILM LOOK" action that steps Picture Mode (issue #18 stage 1): static study, fw 1.4 (2026-12-07)

Read-only study of `firmware/OLY_E_068_1402_0000_0000.BIN` (block 0, runtime 0x6F191420 + offset; stock copy `p1.bin`) and
`builds/e-p1-v24.json` (built image `build/e-p1-v24/…BIN`, decoded block 0 used for all "v24" facts). Nothing built, flashed or
committed; no repo file changed except this note. Labels: **V** read from bytes/disassembly, **I** inferred, **U** unknown.
Scratch (`$SCRATCH` = `/private/tmp/claude-501/-Users-ilia-Source-shuttertime-marketing/5869423d-1ecb-4f20-98bf-3f8149e0a18a/scratchpad`):
`ep1-fn/stub.s` + `fix.py` (assembles the stub and patches the PC-relative relocations), `ep1-fn/stub_fixed.bin`,
`ep1-fn/b0_fn.bin` (v24 block 0 with every edit below applied, every stock byte asserted), `ep1-fn/` helper scripts.
Disassembly: `mn10300-elf-objdump -D -b binary -m am33-2 --adjust-vma=0x6F191420 …`.

## Short answer

1. **The Fn button is key 0x0D and its assignment is setting 71 (prm 0x8612, 2 bytes, default 362 = "Fn FACE DETECT").** A key→setting
   table (0x6F3E9470) ties key 0x0D to setting 71. The press event 0x0200000D is delivered to the shooting states' event tables, where
   the record `{0x0200000D → 0x6F3B78E1}` is the **Fn press handler**. That one function (3 tables, 0x6F4B3480 / 0x6F4B3B7C /
   0x6F4B3ED8) is the only place a hook is needed.
2. **A new value is feasible as pure data + one 104-byte stub + one 5-byte hook.** Add value **174** (the id of the Picture Mode item;
   no stock code or table uses it as a function value) to setting 71's value list (10 → 11 entries), to its current-value list
   (16 → 17 records) with a new element showing the text "FILM LOOK" (English text 456 overwritten, GUI id 512). The stub, entered from the
   handler's first 5 bytes, steps Picture Mode through the **same generic setter 0x6F39524F** that the menu and Live Control use (so the
   dependency table fires: `{174 → 2053}` burst block) when setting 71 == 174, and otherwise runs the stock handler unchanged.
3. **No stock toast was found.** The Fn handlers of stock functions open modal sub-states, not a timed message. Minimum for the name: own
   text on our overlay plane (needs a ~25-glyph bitmap font, ~400 B), planned as stage 1b. Not written here.
4. **Biggest unknown (camera check): how the Fn assignment screen lays out an 11th entry.** The row itself cycles through a list screen
   whose layout was not decoded. See "Unknowns".

Size: 22 + 204 + 48 B data, 104 B stub, 9 in-place field edits (30 B), one 24-byte text edit in block 1. All in free space verified 0xFF
in v24.

## Q1. The Fn assignment setting, its list, its row and the dispatch

### Which setting is the Fn button (V unless marked)

| Fact | Where | Label |
|---|---|---|
| Key → setting table, 8-byte records `{u32 key, u16 setting, u16 0}` ended by key 0: `0x0D→71`, `4→72` (OK), `0x112→74`, `5→77`, `6→78`, `7→79`, `8→80`, then `0→71` (end) | 0x6F3E9470 (8 records = 0x6F3E9470–0x6F3E94AF) | V |
| Key 0x0D is the debug shell's "AEL" key: `app key a` posts event `0x0200000D` (press) and `0x0201000D` (release); `u,d,l,r,o` are keys 5,6,7,8,4 (arrows, OK), so 0x0D is the 6th "app key" and the only non-arrow button besides the pad. The same table pairs 0x0D with setting 71 | 0x6F379D0D (`mov 33554445,d0`), 0x6F379D1B (`mov 33619981,d0`) | V code; I that this is the physical Fn button (no label in the firmware; the setting's default 362 = face detect and the text "Fn FACE DETECT" (text 495) fit the E-P1's Fn default) |
| Setting 71: prm tag 0x8612 (size nibble 2 = u16), default 362 | info table line `71 8612 … d=362` (`ep1-menu/info.txt`); key 4 → 72 and key 7 → 79 are the pad's own functions (setting 79 = ◀ pad button, values 424/426/2/24/418/429) | V tag, I default meaning |
| Value list record (mode controller, 20 B): `{info 71, flags 0x80, ptr 0x6F49FA7A, 0, n 0x14 (bytes), width 2, x 0x0500}` at **0x6F4A4800** (v24 = stock). **kind = byte +17 = 5 ≠ 6 → kind 2 = a plain stored value** (Picture Mode, 174, has x 0x0600 → kind 1 = composite record, see Q2) | 0x6F4A4800, kind rule at 0x6F39C041 | V |
| The 10 selectable values (u16 at 0x6F49FA7A): `362 162 121 2123 129 33 2097 178 418 2000` | `6a01 a200 7900 4b08 8100 2100 3108 b200 a201 d007` | V |
| The next bytes at 0x6F49FA8E belong to another list (`0508 7608 …`), so the list cannot be extended in place | 0x6F49FA8E | V |

### The value → function code table (V)

12-byte records at **0x6F3E94B0** `{u16 value, u16 0, u32 code, u32 alt}`, 52 records, ended by `{2000, 0, 0}` at 0x6F3E9714 (then
a different record at 0x6F3E9720). Helpers: key→setting 0x6F361C9F, value→code (+4) 0x6F361CD8, value→alt (+8) 0x6F361D14, code→value
0x6F361DAB, **key→function code 0x6F361C5E**. A value that is not in the table gives code 0, exactly like 2000 (OFF) (V: both loops
end on the 2000 record and return 0).

| Value (setting 71) | Code | Meaning (what is certain) |
|---|---|---|
| 362 | 0x113 | face detect (default; text "Fn FACE DETECT"). Event handler 0x6F3C8D52 (records `{0x02000113, 1, 0x6F3C8D52, 0}` at 0x6F4B1DA8 …) |
| 129 | 0x137 | MF (list icon GUI 539 = text "MF"). Handler 0x6F3C5694 (0x6F4B1D88) |
| 33 | 0x151 | "RAW" (GUI 538 = text 482 "RAW{479}") (I) |
| 2123 | 0x150 | unnamed (icon only). Handler 0x6F3C5E72 (0x6F4B1D78) |
| 162, 246 | 0x138, 0x13B | hold-type functions (the press path treats codes 312/315 specially via 0x6F39CC7D) (I; names U: preview / AE-lock family) |
| 121, 2097, 178 | 0x10E, 0x139, 0x13A | one group in the hold test at 0x6F361E73 (names U) |
| 418 | 0x123 | unnamed |
| 2000 | 0 | OFF |
| other table values (2021, 0, 246, 35, 150, 398 …) | | are in the display list but not selectable on the E-P1 |

The names of the icon-only functions were not decoded (the list entries are bitmaps, GUI ids ≥ 730).

### The menu row (V)

- Custom Menu B (screen 5 group 2, row 5; also screen 7): item 71 → element **225** (label GUI 510 = text 454 "{47c}FUNCTION",
  `{8,49,0,0,304,0,71}`: current-value element 304, **pop-up element 0, so no pop-up** like MF ASSIST has).
- Row state 20 of screen 5: right/OK have no target state, only the handler **0x6F3BC88F** (state-table words at 0x6F46D070/0x6F46D078).
  It calls the generic "open the value list" 0x6F391F7A (→ 0x6F3CF9E2, event 0x02000085), reads setting 71 before and after, and runs side effects
  when the value changes to or from 150/129/2123/33 (0x6F3BC8B8…0x6F3BC948). A new value 174 matches none of them (V).
- Current value (element 304): `{8,52,info 71}` → op-52 table entry 22 at **0x6F460FC0** `{71, 0, list 0x6F45F9F0, n 16, key fn 0x6F36331E}`.
  List = 16 records `{u32 1, u32 value, u32 element}`: 2000→333, 2021→334, 162→336, 129→709, 121→339, 2097→340, 178→341, 0→335, 246→337,
  2123→708, 33→710, 35→711, 150→712, 362→342, 398→343, 418→894 (elements are one `{8,45,220,16,GUI,0xFF00,71,1,…}` record each:
  333 = OFF GUI 156 text at x 220, y 16).
- The assignment screen itself (list of function icons) is built by code around 0x6F36212D (finds the current value's index in a
  screen's u16 list at 0x6F3621B5, steps with 0x6F394534 / 0x6F39445D at 0x6F362206 / 0x6F362213). **Not decoded** (U).
  Element 1539 holds three `{8,88}` value→element lists for item 71 (10 and 15/15 entries; kinds 10, 15, 15). They contain no entry for 174.

### Where the press is dispatched (V)

1. `ui_key` posts events through 0x6F1C201F (4 call sites 0x6F1C16E4, 0x6F1C1B3B, 0x6F1C1BAB, 0x6F1C1F59); the event's low 16 bits are the key
   code, the high half 0x0200 = press, 0x0201 = release (V for the shell's synthetic 0x0200000D/0x0201000D; the matrix tables at 0x6F2DC2F8… were
   not decoded to the physical button, so the identification of 0x0D with the Fn button rests on the key→setting table, I).
2. State event tables (records `{event, handler}`, 8 B, or `{event, 1, handler, 0}`, 16 B). Records for `0x0200000D`:

| Record | Handler | Table / role |
|---|---|---|
| 0x6F4B3480 `{0200000D, 6F3B78E1}`, release at 0x6F4B3488 `{0201000D, 6F3B7A3C}` | **Fn press 0x6F3B78E1** | a state table in 0x6F4B3240–0x6F4B34xx (start not pinned, I) |
| 0x6F4B3B7C / 0x6F4B3B84 | same pair | table 0x6F4B394C, installed by 0x6F3BFB6E |
| 0x6F4B3ED8 / 0x6F4B3EE0 | same pair | table installed by 0x6F3C13E1 |
| 0x6F4B146C (16-byte records) | 0x6F3B8994 / 0x6F3B89D7 | other state (tests 0x6F36252D == 122) |
| 0x6F4AEB4C | 0x6F3A8FEA | another state |
| 0x6F4B8A74 | 0x6F3D2EFD | another state |
| 0x6F4B5034 | 0x6F3D853F | no-op state |

   The three states using 0x6F3B78E1 are probably the live-view shooting states (I; they also handle keys 0x13F and 0x0E; the firmware does not name them). Repeat events (`0x0202000D`) have no record in these tables, so a held Fn is one press (V; CT-04 single press).
3. **0x6F3B78E1** (`movm [d2],(sp)`; `add -8,sp`; body from 0x6F3B78E6, ends `ret [d2],12` at 0x6F3B792C): reads the function code of key 13 via
   0x6F361C5E, then for codes 275/311 sets the pending word 0x60243E58 = 2000 and returns/posts event `0x02000000 | code` (0x6F3B79AF–0x6F3B79B8),
   handled by the per-function handlers above; hold-type codes (312/315) and 0 take other branches; **code 0 (OFF or any unknown value) returns 0 at
   0x6F3B79CA…** (V by reading the code; the unknown-value case relies on the table lookup above).
4. The release handler 0x6F3B7A3C with code 0 and pending == 2000 does what it does for OFF (V by reading).

## Q2. Adding one value and the handler

### Value id

**174** (the Picture Mode item id). It is not in the 0x6F3E94B0 table, in no comparison chain of the press/release path, and not in the
Fn lists (V searched), so every stock code path treats it as "no function" (V reading, I behaviour). Other free ids work as well (for example
2171); 174 was picked so that the reverse lookup 0x6F361D78 (key assigned to an item) answers "Fn" for Picture Mode (I, harmless).

### Text (English only)

Text index **456** ("{492} MONOTONE", GUI **512** = 456 + 56) has 0 references from element records (cmd 3 and 8/45) in v24 and is not in the
peaking edits (451, 422, 421). Block 1 `0x21E95A` (30 B record; ptr/entry as in menu.md). **Not scanned:** `{code, GUI}` pair lists (sub-op 207), code
immediates (I that it is unused). Other languages show their stock word for the row (a "MONOTONE" label).

### New data (free space, v24 verified 0xFF; ranges 0x6F330F60–0x6F333800 and 0x6F334098–0x6F33C800)

| Item | Address (block-0 offset) | Bytes |
|---|---|---|
| value list of 71, 11 entries (174 before 2000) | 0x6F330F60 (0x19FB40), 22 B | `6a01a20079004b08810021003108b200a201ae00d007` |
| op-52 list, 17 records: the 16 stock ones copied from 0x6F45F9F0 (192 B) + `{1, 174, 3884}` | 0x6F330F78 (0x19FB58), 204 B | stock 192 B, then `01000000 ae000000 2c0f0000` |
| element 3884 = copy of element 333 (0x6F3F4F28) with the GUI word 156 → 512 | 0x6F331048 (0x19FC28), 48 B | `08002d00dc001000 0002 00ff47000100000000004c203f6f` + 24 × 00 |
| stub | 0x6F334100 (0x1A2CE0), 104 B | below |

Element id **3884** is one of 56 empty elements 3884–3939 (element-table pointers = the empty list 0x6F45A2F0; chance-level hits of the
number in code, only `mov 3900,d0` at 0x6F56A394 and `mov 3928,a2` at 0x6F66248F are other uses) (I free). v24 uses 536, 537, 1239–1244.

### Edits of stock/v24 bytes

| Address (block-0 offset) | Stock (= v24) → new | What |
|---|---|---|
| 0x6F4A4804 (0x3133E4) | `7afa496f` → `600f336f` | value list ptr of record 71 |
| 0x6F4A480C (0x3133EC) | `1400` → `1600` | count in bytes 20 → 22 |
| 0x6F460FC4 (0x2CFBA4) | `f0f9456f` → `780f336f` | op-52 entry 22: list ptr |
| 0x6F460FC8 (0x2CFBA8) | `10000000` → `11000000` | op-52 entry 22: n 16 → 17 |
| 0x6F45E6BC (0x2CD29C) | `f0a2456f` → `4810336f` | element-table slot 3884 → the new element (table base 0x6F45AA0C + 4 × 3884) |
| block 1 0x21E95A | `0100460092040900010020004d004f004e004f0054004f00` (24 of 30 B) → `09000100460049004c004d0020004c004f004f004b000000` | text 456 → "FILM LOOK" (run `{9,1}` + 9 UTF-16 chars + 0000) |
| **0x6F3B78E1 (0x2264C1)** | `cf80f8fef8` → `dc1fc8f7ff` | the hook: `jmp 0x6F334100` (rel −538593). The next instruction, 0x6F3B78E6, is untouched |

The hook replaces two whole instructions (`movm [d2],(sp)` 2 B + `add -8,sp` 3 B). No pointer or branch targets 0x6F3B78E2–E5 (V search of
the disassembly and of all words). Another function enters the body at 0x6F3B78E6 with `call …,[d2],12` (0x6F3B78D7, not via 0x78E1); that path is
not hooked (no caller found; I unused).

### The stub (assembled, relocations patched, disassembled; 104 B)

```
6f334100: cf 80                 movm  [d2],(sp)          ; the two displaced stock instructions (frame identical to stock)
6f334102: f8 fe f8              add   -8,sp
6f334105: 80 47                 mov   71,d0
6f334107: dd 17 89 01 00 c0 0c  call  0x6f34ca1e,[d2,d3],12   ; raw value of setting 71 (the same call as stock 0x6F395D6B)
6f33410e: 1c                    exthu d0
6f33410f: fa c8 ae 00           cmp   174,d0
6f334113: c8 07                 beq   film
6f334115: dc d1 37 08 00        jmp   0x6f3b78e6               ; STOCK PATH: continue at the stock body, same frame
film:
6f33411a: 2c ae 00              mov   174,d0
6f33411d: 85 01                 mov   1,d1
6f33411f: 90 01 / 91            mov   1,a0 ; mov a0,a1
6f334122: dd fd 95 02 00 f0 18  call  0x6f35d71f,[d2,d3,a2,a3],24  ; "item greyed?" as the menu step 0x6F391E17 (1,1,1)
6f334129: 1c / a0 00            exthu d0 ; cmp 0,d0
6f33412c: c9 36                 bne   done                    ; greyed in iAUTO/ART/SCN/movie: do nothing
6f33412e: 2c ae 00              mov   174,d0
6f334131: dd ed 88 01 00 c0 0c  call  0x6f34ca1e,[d2,d3],12   ; raw Picture Mode r (1..12)
6f334138: 1c / 81               exthu d0 ; mov d0,d1
6f33413a: a5 07 / c0 0a         cmp 7,d1 ; blt to7            ; r < 7 (stock mode or Natural) -> 7
6f33413e: a5 0b / c1 0a         cmp 11,d1 ; bgt to2           ; r = 12 (last look)             -> 2 (Natural)
6f334142: 29 01 / ca 08         add 1,d1 ; bra set            ; 7..11                          -> r+1
to7: 6f334146: 85 07 / ca 04    mov 7,d1 ; bra set
to2: 6f33414a: 85 02            mov 2,d1
set: 6f33414c: 29 ff            add   -1,d1
6f33414e: f8 c1 06              asl   6,d1                    ; index * 64
6f334151: fc a4 2c 43 4a 6f     mov   (0x6f4a432c),d0         ; value-record array of the Picture Mode list (0x6F330600 in v24)
6f334157: e1                    add   d0,d1                   ; d1 = pointer to record n
6f334158: 2c ae 00              mov   174,d0
6f33415b: dd f4 10 06 00 f0 14  call  0x6f39524f,[d2,d3,a2,a3],20   ; generic set + dependents + notify
done:
6f334162: 00                    clr   d0                      ; return 0 = no event
6f334163: dc c9 37 08 00        jmp   0x6f3b792c              ; the stock `ret [d2],12`
```

Hex (104 B, `ep1-fn/stub_fixed.bin`):
`cf80f8fef88047dd17890100c00c1cfac8ae00c807dcd13708002cae008501900191ddfd950200f0181ca000c9362cae00dded880100c00c1c81a507c00aa50bc10a2901ca088507ca04850229fff8c106fca42c434a6fe12cae00ddf4100600f01400dcc9370800`

### Why this is the right setter call (V)

- **0x6F39524F(item, value)** `[d2,d3,a2,a3],20`: gets the item kind (0x6F39C041), calls the item's own setter or the generic one, then
  `0x6F39564E(item)` (dependency table: for 174 → 2053 burst-block rule, composite {174, 59}) and 0x6F3957DD (notify/redraw)
  (0x6F395299–0x6F3952B6). The LC and menu steppers 0x6F394534 / 0x6F39445D call it the same way (0x6F3944C5, 0x6F39450B).
- **Picture Mode is a composite (kind 1): the "value" argument is a pointer to a 64-byte record, not an integer.** The stock stepper
  copies the next record from the list, then `mov a2,d1 … call 0x6F39524F` (0x6F3944E8–0x6F39450B); 0x6F394801 then writes each component
  (174 and 59) with 0x6F394645. The record array is the u32 at 0x6F4A432C (v24 0x6F330600, 12 × 64 B, first word = raw value 1…12); the
  stock record 2 (Natural) is at +0x40. The stub points d1 straight at the record in place (read-only use).
- The raw value of 174 (1..12) is read with 0x6F34CA1E (the burst-block rules do the same). 0x6F394668 would return the display code
  (codes list `0,1,2,5,3,6,7…12`), which is not the raw value: not used.
- Order: any stock mode or Natural → 7 (LEICA M), 7→8 (PRO-MIST), 8→9 (ORANGE & TEAL), 9→10 (EVERYTHING), 10→11 (TRI-X 400), 11→12 (CINE 800),
  12 → 2 (Natural). Names by GUI id 117, 114, 116, 118, 119, 115 (elements 1241–1244, 536, 537; texts 61, 58, 60, 62, 63, 59 in block 1 v24).
  Back to the previous stock mode instead of Natural needs one byte of state in free RAM (not done; matches "Natural → six looks → Natural").
- Burst block (V from burst-block.md): with 174 in 7–12 the rules clear sequential drive in P/A/S/M; this runs inside 0x6F39524F.
- Live view: the mov task rebuilds the colour context on the settings event (README of the art-filter study, I). A switch inside live view (not from a
  menu) previewing wrongly until LV restarts is U (camera check); if so, add `call 0x6F397058` (stock LC item 35 forces the LV set-up that way) (not designed).

### Frame and register correctness

- The hook is the first instruction, so the stack is as at the stock entry. The stub repeats the stock prologue (5 B), so the stock `ret [d2],12` at
  0x6F3B792C restores d2 and pops 12 bytes exactly as the stock epilogue (V: 0x6F3B792A `04 84 df 80 0c 80`: `mov d1,d0` at 0x792B, `ret [d2],12` = `df 800c` at 0x792C).
- The stub uses d0, d1, a0, a1 itself; d2/d3/a2/a3 are saved by each `call …,[regs],N` frame, which are copied from stock call sites
  (0x6F34CA1E `[d2,d3],12` at 0x6F395D6B; 0x6F35D71F `[d2,d3,a2,a3],24` at 0x6F391E17; 0x6F39524F `[d2,d3,a2,a3],20` at 0x6F3BC901). The stock body clobbers d0/d1/a0/a1
  before using them (0x6F3B78E6 `mov 13,d0`; the callee arguments are not read), so the handler has no inputs (V).
- The stock path `jmp 0x6F3B78E6` enters with exactly the post-prologue state (the same state the stock fall-through has).
- Size/placement: the stub and data are in free space copied at reset with the rest of the image (as v24's stubs); the hook site is in segment A,
  loaded only on the normal path, so the update recovery path never runs the stub (V by the layout in code-space-hooks.md).

## Q3. Name feedback

- **No stock toast was found (U that none exists).** What was traced: (a) the stock Fn functions open modal sub-states (0x6F3C8D52 sets the pending
  word 0x60243E58 = 362, runs the event loop 0x6F3D82FD and redraws), not a timed message; (b) texts "FACE DETECT ON/OFF" (GUI 162/163) are not
  referenced by any element record (cmd 3/45), so they are drawn by code I did not trace; (c) the OSD interpreter 0x6F39DFCB `(d0, d1 = element id, stack x, y)`
  has 68 callers in the info-display code (0x6F3634C8–0x6F39F6AE), none looked at as a transient message. The Picture Mode names exist as GUI
  texts 114–119 (v24) and in the LC/menu elements 1241–1244, 536, 537, but no known API draws one at a given place for ~1 s.
- **Minimum with our overlay plane (design only, not built):** on the stub's success path call a "toast" routine with d0 = the new raw value: write the name into
  the face-plane buffer (id 0x1F01 = 0xAEE20000, 320 × 240 bytes, palette index 1 = white, index 0 transparent; overlay.md), show it with
  `0x6F520F17(2, 0x1F01)` (gate 0x6F5220CB must return 0), and hide it after ~16 live-view passes (60 ms each) from the existing hook chain at 0x6F52FB4E with
  `0x6F520F17(4, 0)`. Needs: a bitmap font (the 25 glyphs `A C E G H I L M N O P R S T U V X Y - & 0 4 8` plus space, 5 × 7 = ~130 B), a draw loop
  (~100 B), the 7 name strings (~60 B), a counter byte, plus the hide logic (~80 B): about 400 B, in the 0x6F334100+ free run. **Conflict:** the peaking stub uses the same
  plane in MF live view (its clear/redraw would erase the toast; the toast would erase peaking until the next pass): needs a decision or a separate buffer id (U).
  Plane visibility outside MF live view is also untested (fovea README Q3/U4).
- Alternative B (larger): a modal "direct function" state for item 174 like the stock ones for item 362 (new state table records, a handler that shows the element
  of the Picture Mode row and times out). Not analysed.

## Q4. Edit plan summary and camera checks

| # | Block / address (offset) | Size | Content |
|---|---|---|---|
| 1 | 0 / 0x6F330F60 (0x19FB40) | 22 B | value list `…418, 174, 2000` |
| 2 | 0 / 0x6F330F78 (0x19FB58) | 204 B | op-52 list + `{1,174,3884}` |
| 3 | 0 / 0x6F331048 (0x19FC28) | 48 B | element 3884 |
| 4 | 0 / 0x6F334100 (0x1A2CE0) | 104 B | stub |
| 5 | 0 / 0x6F4A4804, 0x6F4A480C (0x3133E4, 0x3133EC) | 4 + 2 | value list ptr, count |
| 6 | 0 / 0x6F460FC4, 0x6F460FC8 (0x2CFBA4, 0x2CFBA8) | 4 + 4 | op-52 entry 22 |
| 7 | 0 / 0x6F45E6BC (0x2CD29C) | 4 | element-table slot 3884 |
| 8 | 1 / 0x21E95A | 24 | English text 456 |
| 9 | 0 / 0x6F3B78E1 (0x2264C1) | 5 | hook |

Total: 378 B of new data/code, 23 B of edited stock bytes (+ the 24-byte text). Free-space check: every range above is 0xFF in the v24 file (V,
`0x6F1B4870–0x6F1B6CF0 (0x6F1B4800–0x6F1B4864: IS stubs; 0x6F1B4900–0x6F1B4A34: option B)`, `0x6F330F60–0x6F333800`, `0x6F334098–0x6F33C800` all `ff`). The stub region 0x6F334100–0x6F334167 lies in the third run.
All stock/v24 bytes quoted above were asserted when applying the edit set to the v24 block (`ep1-fn/b0_fn.bin`).
Mutation testing and CRAP do not apply (no repository code changed; the stub is firmware bytes).

### Camera checks (each is an assumption)

1. Custom Menu B, row "Fn FUNCTION": OK opens the function screen; **the new 11th entry "FILM LOOK" appears and can be chosen** (layout, paging, icon-less text at x 220
   in the row, highlight). If the screen shows 10 entries only or draws garbage, the screen needs its own element (U, see Unknowns).
2. After choosing it, the row shows "FILM LOOK"; power off/on: value kept; Custom Reset returns to Fn FACE DETECT (default 362).
3. Every stock Fn value still works: face detect (362), MF (129), RAW (33), the hold-type ones (162/246/121/2097/178/418), OFF. (#37)
4. With FILM LOOK assigned, in P/A/S/M live view: each Fn press steps NATURAL → 7 … 12 → NATURAL; the picture changes; MENU > Picture Mode shows the same value; a burst is blocked
   with a look (rule {174→2053}); a JPEG carries the look.
5. A press from VIVID/MUTED/… goes to LEICA M (7). In iAUTO/ART/SCN/movie the press does nothing and nothing else breaks (item greyed).
6. A held Fn gives exactly one step. Fn in playback/menus is unchanged (other states' handlers).
7. Live view updates at once (or only after LV restart: then add 0x6F397058).

## Unknowns

1. **The Fn function-selection screen:** how it builds its rows (probably from value list 0x6F49FA7A and per-value elements; code at 0x6F36212D; the three op-88 lists in element 1539),
   whether it pages or caps at 10, and what it draws for an unknown value. Decoding it needs either a camera check or another study. A fallback is to put the Fn entry on an existing slot of that screen.
2. Whether any code validates the stored value of setting 71 (the write path 0x6F394645 → 0x6F34CA65 has no range check, V; load/reset/My Mode recall paths were not read).
3. Whether the three states are all the shooting states that handle Fn (others, 0x6F3B8994 etc., are different states: the key may be handled by them with their own code when, for example, a
   direct-function pop-up is open).
4. Name feedback (Q3): no stock API; overlay conflicts with peaking.
5. Text 456 unreferenced (I); element 3884 unreferenced (I); value 174 unreferenced as a function value (V in the searched code).
6. Names of stock Fn values 162, 246, 121, 2097, 178, 418, 2123 (icons only).
7. Whether the physical Fn button is key 0x0D (I; strong: key 0x0D pairs with the setting whose default is face detect, event 0x0200000D is the "AEL" app key).

## Independent verification (Opus)

2026-12-07, a second reader re-derived the findings from the bytes: stock `p1.bin` (= block 0 of the official file, checked) and
v24 block 0 decoded from `build/e-p1-v24/card/DCOLYMP/E0689999.BIN`. Nothing was built, flashed or committed. Scratch:
`$SCRATCH/ver/` (`build.py` applies the corrected set below to v24 block 0 and asserts every stock byte and every 0xFF
range; `stub/stub.s` + `fix.py` assemble the stub; output `b0_fn_opus.bin`).

**Verdict: CONFIRMED WITH CHANGES.** The tables, the dispatch and the setter call are right. Three changes are needed:
the text edit would corrupt a stock Picture Mode name, element 3884 is not free, and the Fn function screen needs one more list
entry to show the new value. The hook also moves, so the stock gating stays in place.

### 1. What was re-checked and holds (V)

- Key→setting table 0x6F3E9470 (`0x0D→71` first, 8 records with the `0→71` end); value list record 0x6F4A4800
  `47008000 7afa496f 00000000 1400 0200 0005 0000` (kind byte +17 = 5 → kind 2); 10 values at 0x6F49FA7A, followed directly by
  another list; value→code table 0x6F3E94B0 (51 records + `{2000,0,0}` at 0x6F3E9714, no 174). The lookups 0x6F361C9F / 0x6F361CD8 /
  0x6F361D14 / 0x6F361C5E behave as described: an unknown value gives code 0.
- Op-52 entry 22 at 0x6F460FC0 `{71, 0, 0x6F45F9F0, 16, 0x6F36331E}`; slot 3884 at 0x6F45E6BC and slot 4003 at 0x6F45E898 are
  both the empty list 0x6F45A2F0 (stock and v24).
- The press records `{0x0200000D, 0x6F3B78E1}` + `{0x0201000D, 0x6F3B7A3C}` at 0x6F4B3480 / 0x6F4B3B7C / 0x6F4B3ED8. They are the only
  three word references to 0x6F3B78E1.
- The author's 104-byte stub disassembles as listed. Its branches, frames and replayed prologue are correct, and so is
  `ret [d2],12` at 0x6F3B792C.
- **Setter convention (V):** 0x6F39524F(d0 = item, d1 = value). For kind 1 (174) d1 is a pointer to a 64-byte record. 0x6F394801
  reads word i of the record into each component of 0x6F3953C6(item) via 0x6F394645 and never writes the record. The stock LC/menu
  stepper 0x6F39445D (kind 1 branch 0x6F3944CC–0x6F39450B) copies the next list record into a stack buffer (0x6F39BBEF) and passes
  `mov a2,d1`. Passing the list record in place is equivalent, because stock records also hold only word 0 (stock 0x6F4A2AA4:
  `01000000` + 60 × 00). In v24, (0x6F4A432C) = 0x6F330600: 12 × 64 B, word 0 = 1…12. Dependents fire inside the setter
  (0x6F39564E, then the item hook at +24, then notify 0x6F3957DD).
- **The greyed check is the LC one (V):** stock LC left/right 0x6F3E34E8 / 0x6F3E355D call exactly `0x6F35D71F(item, 1, 1, 1)`,
  then the stepper.
- **Free space (V):** v24 data ends at 0x6F330F60 (A2 element 537). 0x6F330F60–0x6F331200 and 0x6F334100–0x6F334200 are 0xFF in
  stock and v24, and no v24 op touches them (the burst rules start at 0x6F333800). There is no overlap with the 2.5 stub at
  0x6F1B4800 (29 B, also 0xFF) or with the 2.3 LC data range 0x6F332600–0x6F332D28.

### 2. Discrepancies

| # | README claim | Bytes say | Label |
|---|---|---|---|
| D1 | Text 456 ("{492} MONOTONE", GUI 512) is unused | **Used.** Element 4470 = `{8,88, kind 4 on setting 174, n 6, list 0x6F456458}` maps Picture Mode codes 0,1,2,3,5,6 → elements 4471–4476. 4474 = `{8,177, 256,85, 9,1, GUI 512, 51}` at 0x6F456530. The texts 692/693/463/512/694/513 are the glyph-prefixed Picture Mode names. 4470 is included by element 4452 (`{21,4470}` at 0x6F455E04). So with Picture Mode = MONOTONE, that display would read "FILM LOOK". The scan missed sub-op 177 | V (which screen 4452 is: U) |
| D2 | Element 3884 is free | **Not free.** Table 0x6F4619BA (50 × `{u16 key, e1, e2, e3}`, read at 0x6F36C4B6 / 0x6F36C8F0) holds `{3, 3884, 3885, 3886}`, and 3885–3934 are all in it. Key 3 is shooting mode P (0xC011 numbering; 69–74 / 78–83 are the ART slots in the same table). Repointing 3884 would draw our text on that mode display in P | V table, I key meaning |
| D3 | The Fn function screen was not decoded; the value would "probably" appear | **Decoded (below):** the value is reachable automatically, but the screen shows nothing for it without one more list entry | V/I |
| D4 | Q1 point 3 describes the press handler as "reads the function code …" | The body first calls 0x6F3C978A (clears setting 418 when Fn is not 418) and gates on 0x6F37E1CC(122) (if it returns 0, the press becomes event 0x0200010A). Only then (0x6F3B792F) does it read the code. The author's hook at the entry skips both | V |

### 3. The Fn function screen (handler 0x6F3BC88F) (V unless marked)

- 0x6F3BC88F → 0x6F391F7A → `0x6F35D71F(71,1,1,1)` → **0x6F3CF9E2(event 0x02000085, item 71)**. That function looks up the item in two
  registries of 116 records: 0x6F4B5FBC (10 B; record 76 at 0x6F4B62B4 = `{71, 185, 34, 33, 32}`) and 0x6F4B8AB0 (12 B; record 76 at
  0x6F4B8E40 = `{71, 0, 0x6F4B7C00, 0}`). It then runs the generic modal value editor 0x6F3CFADE. That editor stores the item in
  0x602440AC, and its key handlers call the generic per-item editors with that item: 0x6F394A7E / 0x6F394B53 (prev/next: kind 2 →
  0x6F39AFB8 and 0x6F39BC2A / 0x6F39BBEF, which walk **the item's value-list record**, skipping values for which 0x6F396DB2 returns 256),
  0x6F395584 (commit) and 0x6F394F16 (index; cap 30). The same 0x6F4B7C00 state table serves 79, 74, 360, 364, 251, 398, 399, 30, 396, 414 and 388.
  **So the grown list (0x6F4A4800 → 11 values) makes 174 reachable and storable with no screen edit** (I for the commit path, V for
  the walkers). 174 has no per-value grey rule that I found (I).
- **The screen is element 1539** (`{21,968}` background, then three `{8,88, 0,0, kind 2, info 71, n, list}` records and two
  texts). Kind 2 = the value being edited (I: it is the only keyed record set for 71 on that screen). The lists are:
  A icon at 58,71 (n 10, 0x6F429A0C, e.g. 362→1574 `{3, GUI 1095, 58,71}`), **B name at 178,71** (n 15, 0x6F429A34, e.g. 362→1554
  `{3, 551 "Fn FACE DETECT", 178,71}`, 2000→1547 "OFF"), C description at 44,108 (n 15, 0x6F429A70). A value with no entry draws
  nothing (I, as the other op-88 lists). So without an edit, FILM LOOK is a blank page that can still be selected.
- **Minimum edit:** a copy of list B with `{174 → 4003}` appended (the lists are packed back to back up to element 1539 at 0x6F429AAC,
  so there is no room in place). Count 15 → 16, and the pointer moves to the copy. Element 4003 = 1547's record with GUI 424
  "PICTURE MODE" (an existing text, so every language reads correctly and no block-1 edit is needed). The icon (A) and description (C)
  stay blank (stage 1b if wanted).
- Element 4003 is the id the LC study verified free, and v23 shipped it (LC column cell) and was camera-tested with no stray drawing.

### 4. Hook moved to the code-0 path (recommended)

Hooking 0x6F3B78E1 bypasses 0x6F3C978A and the 0x6F37E1CC(122) gate (D4). The better site is **0x6F3B7938**: the return point of
`call 0x6F361C5E` (function code), with bytes `82 aa00 c905` = `mov d0,d2; cmp 0,d2; bne 0x6F3B7940`. No branch or word targets
0x6F3B7938–0x6F3B793F (V). The 3-byte `jmp 0x6F3B79CA` at 0x6F3B793D becomes dead. The stub replays the three instructions. With code 0
and setting 71 == 174 it steps Picture Mode exactly as the author's stub does. It always leaves through the stock "no function" tail
0x6F3B79CA (pending = 2000, 0x6F34AB05(0x6F4B11D4), return d2 = 0), so OFF and unknown values behave as in stock. Same frame as stock
(no prologue replay), 103 B:

```
6f334100 mov d0,d2 / cmp 0,d2 / beq zero / jmp 0x6f3b7940          ; replay; code != 0 -> stock
zero:    mov 71,d0 / call 0x6f34ca1e,[d2,d3],12 / exthu d0 / cmp 174,d0 / bne out
         mov 174,d0 / mov 1,d1 / mov 1,a0 / mov a0,a1 / call 0x6f35d71f,[d2,d3,a2,a3],24 / exthu d0 / cmp 0,d0 / bne out
         mov 174,d0 / call 0x6f34ca1e,[d2,d3],12 / exthu d0 / mov d0,d1
         r<7 -> 7 ; r>11 -> 2 ; else r+1 ; d1 = (0x6f4a432c) + (n-1)*64
         mov 174,d0 / call 0x6f39524f,[d2,d3,a2,a3],20
out:     jmp 0x6f3b79ca                                              ; stock tail, d2 = 0
```
Hex: `82aa00c807dc3b3808008047dd12890100c00c1cfac8ae00c94a2cae008501900191ddfd950200f0181ca000c9362cae00dded880100c00c1c81a507c00aa50bc10a2901ca088507ca04850229fff8c106fca42c434a6fe12cae00ddf4100600f014dc68380800`
(sha256 `db810e62…7ce629b`).

### 5. Corrected edit list (block 0 only; all asserted against stock and v24 by `ver/build.py`)

| Address (offset) | Stock → new / content |
|---|---|
| 0x6F330F60 (0x19FB40) | new 22 B: `6a01a20079004b08810021003108b200a201ae00d007` |
| 0x6F330F78 (0x19FB58) | new 204 B: stock 0x6F45F9F0 (192 B) + `01000000ae0000006e010000` = {1,174,**366**} (the existing Picture Mode icon element at x220,y16, GUI 966. It replaces new element 3884, because a 12-letter text at x220 may overflow the row) |
| 0x6F331048 (0x19FC28) | new 64 B: stock 0x6F429A34 (60 B) + `ae00a30f` = {174, 4003} |
| 0x6F331088 (0x19FC68) | new 48 B: `0300a801b20047000000000022000000ffffff0600000000` + 24 × 00 (element 4003) |
| 0x6F334100 (0x1A2CE0) | new 103 B: stub above |
| 0x6F4A4804 / 0x6F4A480C | `7afa496f`→`600f336f` / `1400`→`1600` |
| 0x6F460FC4 / 0x6F460FC8 | `f0f9456f`→`780f336f` / `10000000`→`11000000` |
| 0x6F429AE8 / 0x6F429AF0 (0x2986C8 / 0x2986D0) | element 1539 list B: `0f00`→`1000` / `349a426f`→`4810336f` |
| 0x6F45E898 (0x2CD478) | slot 4003: `f0a2456f`→`8810336f` |
| 0x6F3B7938 (0x226518) | `82aa00c905`→`dcc8c7f7ff` (`jmp 0x6F334100`; MN10300 jmp displacement is from the instruction start) |
| ~~block 1 0x21E95A, slot 3884, hook 0x6F3B78E1~~ | dropped (D1, D2, D4) |

### 6. Live view after the step

The stub's call is the same as LC's generic left/right (0x6F3E34E8: `0x6F35D71F` → stepper → 0x6F39524F, with no 0x6F397058). The
2.3 LC PICTURE MODE row was camera-tested ("works in P, A, S and M", rc4), so the generic setter is enough for the preview (I).
0x6F397058 is called only by the ART/shooting-mode handlers (0x6F3E3622/3692, 0x6F37BBA8…). Keep it as the fallback, added before
`out:`, only if camera check 4 shows a stale preview.

### 7. The owner's strip variant (Fn opens a Live-Control-style Picture Mode strip)

- **How LC opens (V):** OK press `{0x02000004, 1, 0x6F3B7203}` (0x6F4B10E8) → 0x6F3B720E → if (0x60243E4C) == 1:
  **0x6F3CF9E2(0x02000085, key 39, a0 = handler argument, a1 = 0)**. This is the same modal opener as the Fn screen. Registry record 2:
  `{39, 30, 34, 33, 32}` / `{39, 0, 0x6F4B717C, 0}`. LC's open handler 0x6F3E33C1 goes to the remembered item (settings 387/430/391 via
  0x6F3B823A) through p3 and 0x6F39229F.
- **(a) Recommended: Fn opens stock LC on the PICTURE MODE row.** The pieces exist: the 2.3 LC row data (`lc/lc_pm.py`, 1,832 B at
  0x6F332600 + 14 fields, camera-tested in 2.3) and the 2.4-rc1 hide-outside-P/A/S/M stubs (live-control-modes.md: navigation stub H,
  open handler J, op-193 gate on element 594). New for Fn is a small stub on the same code-0 hook. When 71 == 174 and P/A/S/M, it writes
  the remembered item = 174 (the setting 0x6F3B823A selects), then calls 0x6F3B720E with the handler's a0, then jumps to 0x6F3B79CA.
  Name and preview come for free: the value text shows the film names, and the strip pages 7 at a time.
  "Row only when entered via Fn" = H's predicate also tests a RAM flag that the Fn stub sets and LC exit clears (where to clear: U).
  Unknowns: what a0 the 8-byte-table dispatcher passes to 0x6F3B78E1, and whether 0x6F3B720E needs the OK state's context (U). If
  0x60243E4C != 1 (the SCP display style), 0x6F3B720E opens the other panel instead (U).
  Element ids: (a) uses 4003 (column cell) and 593 (strip), and rc1's gate uses 594. So the Fn-screen name element above must then move
  to another id (candidates with no u16 or `mov` reference in v24: 827, 959, 1085 …, I) or stay blank.
- **(b) A separate one-item screen: not recommended.** It needs a new screen descriptor (the table at 0x6F4778AC has no free
  index: screen 185 is `{0,0,0,0x6F396191}`, and entries past the end are other data). It also needs a new registry key in both 116-record
  tables (relocation + the two `cmp 116` immediates in 0x6F3CF9E2, and the 0x6F3CFA57 variant). On top of that come a template, group, state
  table and layer entry for the new screen id (0x6F3EB354), whose sizing and RAM state array (0x6F3619BC) were not decoded. Many U's for the
  same visible result as (a).
- **Step-through vs strip:** the strip (a) gives the owner names and the preview, using camera-tested data. Step-through gives no name feedback
  (README Q3), and its only gain is one press per look. I would build (a) and treat step-through as the fallback (the edits in §5).

### Camera checks (corrected set)

1. Custom Menu B > Fn FUNCTION: ◀▶ walk 11 values; the 11th shows "PICTURE MODE" at the name position (icon and description blank);
   select it; the row shows the Picture Mode icon. MENU > Picture Mode > MONOTONE still reads MONOTONE everywhere (D1 not hit).
2. P mode, mode display: nothing new is drawn (D2 not hit).
3. Stock Fn values unchanged (face detect, MF, RAW, the hold types, OFF). Function 418 still resets when Fn is reassigned.
4. FILM LOOK, P/A/S/M: each press steps NATURAL → 7 … 12 → NATURAL; the preview changes at once (else add 0x6F397058); MENU shows the same
   value; bursts are blocked with a look. iAUTO/ART/SCN/movie: nothing changes (greyed). A held Fn gives one step.

No repository code changed except this section. Mutation testing and CRAP do not apply (firmware bytes, no repo code).
