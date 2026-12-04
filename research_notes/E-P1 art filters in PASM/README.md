# E-P1 art filters in P/A/S/M via the Picture Mode list ("route A"): static study, fw 1.4 (2026-12-05)

Scope: `firmware/OLY_E_068_1402_0000_0000.BIN`, block 0 (runtime 0x6F191420 + offset). Read-only: nothing built,
flashed or committed. Labels: **V** verified from bytes or disassembly, **I** inferred, **U** unknown.
Scratch: `$SCRATCH/ep1-art/` (`lib.py` element/value-list helpers, `vl_all.txt` every value list,
`asm/stub.s` + `asm/fix.py` the stub below). `$SCRATCH` = `/private/tmp/claude-501/-Users-ilia-Source-shuttertime-marketing/5869423d-1ecb-4f20-98bf-3f8149e0a18a/scratchpad`.
Not covered: the Pin Hole live-view processing (0x6F534990–0x6F534D00, 0x6F1ED575), studied separately.

## Short answer

1. **The hypothesis is wrong (V).** The art filter is not stored in Picture Mode. It is a **shooting-mode code**:
   69 SOFT FOCUS, 70 POP ART, 71 PALE&LIGHT COLOR, 72 LIGHT TONE, 73 PIN HOLE, 74 GRAINY FILM (78–83 are the
   same six in movie mode). The code lives in setting 37 (prm 0x85C1, saved) and its runtime copy, setting 35
   (prm 0xC011). P/A/S/M are codes 3/4/5/6 of the same settings (I). So "ART" and "P/A/S/M" are mutually
   exclusive values of one byte, and every art-specific part of the pipeline tests that byte.
2. **Route A is feasible, but not as data only.** You need menu data for the shooting-menu row, and you also need a
   102-byte code stub. Fourteen getter calls in the image pipeline are redirected to it (4 bytes each). The stub
   makes the pipeline see "mode = art code" when you are in P/A/S/M and Picture Mode is one of 6 new values. The
   exposure logic still sees P/A/S/M, because its getter calls are left alone. The pipeline also sees Picture Mode =
   NATURAL for those values (stock ART leaves Picture Mode at whatever the user chose; NATURAL is the safest choice).
3. **The shooting-menu row can be done** with about 2.4 KB of new data and 12 stock fields (46 bytes) changed. The six
   free element ids that are needed exist (V). **The Super Control Panel / Live Control part is U.** The SCP's
   picture-mode grid (elements 1660/1661, I) has a fixed 3×2 layout for 6 names, and Live Control (screen 39) has
   no PICTURE MODE item. It has item 35 (the shooting mode), whose display keys on mode codes. Do the menu row and
   the stub first, test them on the camera, then study SCP/LC.

## Correction to the brief: text ids (V)

`eng_p1.txt` numbers the string runs, not the text table. The table (`ep1-menu/txt.py`, `0x21F914`) gives
**PICTURE MODE = text 368 = GUI 424** (element 362's label is GUI 424), **ART FILTER = 496 = GUI 552**, and the art
names **SOFT FOCUS 58 (GUI 114), PIN HOLE 59 (115), PALE&LIGHT COLOR 60 (116), POP ART 61 (117), LIGHT TONE 62
(118), GRAINY FILM 63 (119)**. Picture modes: {483} VIVID GUI 692, {484} NATURAL 693, {480} MUTED 463, {485}
PORTRAIT 694, MONOTONE 465, CUSTOM 236. No new texts are needed.

## Q1. Settings and values

| Setting | prm | Values | Notes |
|---|---|---|---|
| **174 PICTURE MODE** | **0x9481**, 1 B, default 2 | 1 VIVID, 2 NATURAL, 3 MUTED, 4 PORTRAIT, 5 MONOTONE, 6 CUSTOM (V: value list 0x6F4A2AA4, 6 × 64-B records, first u32 = value; popup 363 order) | "Code" list 0x6F4A3ED4 = [0,1,2,5,3,6] (V). `0x6F39BCD9` gives code = codes[index of value]; UI and op-52 key on the code (V) |
| 311 | 0x9D11, default 2 | 1–5 | CUSTOM's base mode. Read instead of 0x9481 when 0x9481 = 6 (V: 0x6F2184B6, 0x6F55329B, 0x6F530EAB) |
| **410 art filter choice** | **0x2891**, 1 B, default 70 | list [70, 69, 71, 72, 74, 73] (V) = POP ART, SOFT FOCUS, PALE&LIGHT, LIGHT TONE, GRAINY, PIN HOLE (V: name table 0x6F44B4B4 `{code, GUI}` pairs) | Only remembers the choice. It reaches the pipeline only through setting 37/35 |
| 409 scene choice | 0x2881, default 9 | 19 scene codes | |
| 408 SCN-or-ART | 0x2871, default 1 | 0 SCN, 1 ART (I: 0x6F396EFE, 0x6F3D0FC1 pick 409 or 410 by it) | |
| **37 shooting mode** | **0x85C1**, default 3 | 74 codes: 3…61, 70, 69, 71, 72, 74, 73, 67, 76…83 (V: 0x6F4A4AF8) | |
| **35 runtime mode** | **0xC011** | same list | what the pipeline reads (V) |

So **they are two settings, and art is not a Picture Mode value (V).** The processing context's c27 (art 9–13) is
derived from the mode code, not from Picture Mode (V, below).

## Q2. How the ART position sets up shooting

- Dial handler 0x6F396EE0 / 0x6F3970E0 / 0x6F3971E5 / 0x6F397285 (V): a dial category of 2 gives setting 408 ? 410
  : 409. That value is mapped by 0x6F3989B3 (35-list index → 37-list value, which is the identity) and written to 37
  (0x6F39719E) and 35. Picture Mode is not touched (V: no setter of 174 on this path).
- Menu gating (V data, I semantics): item 174's condition list (table 0x6F3E7DA8, `{n, item, ptr}`;
  for 174 n = 5 → [4, 8, 9, 10, 11]) indexes the predicate table 0x6F3E7780. Predicate 8 = 0x6F35DB4E
  (168 == 1 and 408 == 1, i.e. ART), 9 = 0x6F35DBD9 (mode 78–83), 10 = SCN except 14, 11 = mode 14. So PICTURE MODE
  is greyed out in ART, and is enabled in P/A/S/M.
- **Processing reads the mode byte (V):**
  - Live-view colour context: 0x6F530E0B reads 0xC011 into lv[87]; lv[91] = 0x9481 (or 0x9D11 for CUSTOM).
  - Image task 0x6F1F7B86 copies lv[87] to c32. **c27 = jump table 0x6F303084 on c32: 69/78 → 9, 70/79 → 10,
    71/80 → 11, 72/81 → 12, 73/82 → 13, else 0** (0x6F1F7CC1–0x6F1F7D03). c28 (0x6F1F7D1F): 69–73 → 8–12.
    GRAINY (74/83) is handled separately (0x6F1F7ED6). c37 = table 0x6F302FE8 [0,0,1,2,3,4,0,0][pm]
    (0x6F1F7B9A). **The table has only 8 entries; pm ≥ 8 reads code bytes**, so pm must never reach it as 7–12.
  - Live-view art path: 0x6F531CCA reads 0xC011 (0x6F531CD5). If the code is 69–84, it sets 0x6025D408 = code,
    0x6025D3D8 |= 0x20000000, and 0x6025D435. 0x6F531E84 then picks per-filter live-view parameters. It runs at
    live-view (re)start (callers 0x6F531F6D, 0x6F53214F from the LV state machine 0x6F5304xx–0x6F5307xx).
  - 0x6F53D14E reads 0xC011 (0x6F53D15B) and tests 69/78/74/83/73/82 at 0x6F53D2F4 and 0x6F53D52C: the slow filters
    in live view.
  - Still context: 0x6F21800F (seg A, 0x6F21819C) and 0x6F55305E (seg B, 0x6F5531D7) write 0xC011 to
    ctx[28216]/[28218] and Picture Mode to ctx[28235]. The still pipeline 0x6F56E…0x6F576… tests ctx[28216] against
    69–83 in about 20 places (soft focus 0x6F56F878, pin hole 0x6F56F9D9, …).
  - WB gains for PALE (71/80) and PIN HOLE (73/82), 0x6F2028BE, take the mode from 0xC011 read at 0x6F1FEE3E,
    0x6F20682D, 0x6F206B96 and 0x6F206E4B.
- **Exposure reads 0xC011 at separate sites (V reads, I purpose):** 0x6F1FE6D0, 0x6F1FEA90, 0x6F1FFA44,
  0x6F20AC7A, 0x6F20B40C, 0x6F20B7BD, 0x6F20BF67, 0x6F21957A (`cmp 6 / 58`, the M test), plus the UI predicates
  through the info getter 0x6F34CA1E. These are the reads that must keep seeing 3–6.
- So **P/A/S/M + art value would not process as art in stock (V).** Nothing outside the pipeline reads Picture
  Mode for art.

## Q3. The Picture Mode list

**Shooting menu (screens 1 and 4, group 1; V):**

- Row element **362**: `{8,43 bind 174}`, label `{8,45, GUI 424}`, `{8,49, 364, 363}`.
- Current value **364**: `{8,52, info 174}` → op-52 table entry 30 at **0x6F461040** `{174, list 0x6F45FEB8,
  count 10, key fn 0x6F36331E}`. The key function returns 0xFFFF, so the key is the code (0x6F370444 →
  0x6F394668). The list has 12-byte records `{u16 kind, u16 0, u32 code, u32 element}`: kind 1 code 0/1/2/3/5/6 →
  elements 365/366/367/368/693/694 (icons 972/966/962/960/968/952), and kind 22 codes 0–3 → 3523/3522/3524/3525
  (names).
- Pop-up **363** (0x6F3F8F10, 28 records, 672 B): header `{21,62}`, title `{3,424}`, 6 slots `{8,43,150,y,idx,2,5}`,
  6 × (`{8,43 …8376}` + arrow `{8,45,280,…,1011,5,idx,64}`, which opens the per-mode sub-settings), 6 names
  `{8,45,216,y,GUI,5,idx,2}`, `{21,52}`, end. **Paging is 5 per page.** idx 5 sits at the first row again
  (slot y = 38 + 32·(idx mod 5), text y = 54 + 32·(idx mod 5)). The "5" in each record is probably the page size (I).
- Range: the value list record **0x6F4A4328** `{174, 0x80, values 0x6F4A2AA4, codes 0x6F4A3ED4, n 0x180 bytes,
  width 0x40, 0x600}` (V). The mode controller finds it through 0x6F39C268. value→index is 0x6F39BD49, and
  code = codes[index] (0x6F39BCD9, V). Stepping uses the same record (I).
- Elements that already show art names: none bound to 174. Names come from texts GUI 114–119, and the free element
  ids **1241, 1242, 1243, 1244, 536, 537** all point to the empty list 0x6F45A2F0 (V; 1239 and 1240 are taken by the
  peaking menu build).

**Super Control Panel / Live Control (mostly U):**

- Screen 23 (21 items, includes 174) is the SCP (I). Elements **1660** (sub-op 92) and **1661** (sub-op 110) are a
  3×2 grid of the six picture-mode names at x 80/208, y 113/150/187 (V bytes). No data references them; they are
  reached from code (U). Twelve entries need a new grid layout, and the selection logic is not read yet (U).
- Screen 39 (12 items) is Live Control (I). It has **item 35** (shooting mode), not 174. Item 35's op-52 list
  (entry 27, 0x6F461010) keys on mode codes 3, 4, 5, 6, 58, scenes and 69–74, to elements 1687/1688/1689
  (sub-ops 189–191). What it offers in P/A/S/M is U. Picture Mode may not be reachable from Live Control at all.
- UI switches on the picture-mode code mostly fall through to a default for unknown codes (I, sampled at
  0x6F3E2BF0 → "no sub-item" 2000, 0x6F3C8B73, 0x6F385862, 0x6F3A4C6D). Not checked: 0x6F399B88…0x6F399D96 and
  0x6F3A4B54 (U).

## Q4. Persistence and resets

- 0x9481 is an ordinary saved 1-byte setting (I, like setting 264 in the peaking menu).
- No setter of 174 on the dial path (V). The only code setters are at 0x6F3C7649/0x6F3C774F. That pair saves the
  code, forces code 1 (NATURAL) and P (37 = 35 = 3), does its work, then restores. It runs only when 168 == 1 and
  408 == 1 (ART), so it does not touch P/A/S/M (V).
- CUSTOM RESET / reset tables return 174 to its default 2 (I).
- **Downgrade risk (I):** stock firmware with a stored 7–12 indexes c37's 8-byte table past its end
  (bytes 0x00, 0xDC, 0x75, 0x1F, 0x6F, 0xDC). Set Picture Mode to a stock value before flashing stock or any build
  without the stub.

## Q5. Minimal edit plan

New Picture Mode values **7 POP ART, 8 SOFT FOCUS, 9 PALE&LIGHT, 10 LIGHT TONE, 11 GRAINY FILM, 12 PIN HOLE**
(ART-menu order), codes 7–12.

### Part 1: processing stub (102 B at 0x6F1B2200, block-0 offset `0x20DE0`)

0x6F1B2200–0x6F1B2400 is 0xFF with no reference on 0x6F or 0xAF (V). This is after the peaking stubs
(0x6F1B1A00–0x6F1B20AF and counters). Source: `$SCRATCH/ep1-art/asm/stub.s`; branches and calls were resolved by
`fix.py` and disassembled (V).

```
stub:  mov d0,d2 ; call 0x6F1C0401,[d2,d3],12 ; extbu d0
       cmp 0x9481,d2 ; bne 1f ; cmp 7,d0 ; bcs 9f ; mov 2,d0 ; bra 9f        ; pm 7-12 -> NATURAL
1:     cmp 0xC011,d2 ; bne 9f ; mov d0,d3 ; add -3,d0 ; cmp 4,d0 ; bcc 8f      ; only modes 3-6
       mov 0x9481,d0 ; mov 0,a0 ; clr d1 ; call 0x6F1C0401,[d2,d3],12 ; extbu d0
       add -7,d0 ; cmp 6,d0 ; bcc 8f ; mov 0x6F1B2260,a0 ; movbu (d0,a0),d0 ; bra 9f
8:     mov d3,d0
9:     ret [d2,d3],12
0x6F1B2260: 46 45 47 48 4A 49            ; 70 69 71 72 74 73
```
bytes: `82dd00e20000c00c14fcca81940000c90aa007c4378002ca33fcca11c00000c92b8328fda004c623fccc81940000900004ddd0e10000c00c1428f9a006c60cfcdc60221b6ff400ca038cdfc00c` + 0xFF to 0x60 + `464547484a49`.

It is entered with the caller's own `call …,[d2,d3],12` frame (same as the getter), so the stub's `ret` matches.

**14 call sites.** Each is stock `dd <rel32> c0 0c` (call 0x6F1C0401,[d2,d3],12; V for every site). Only the
rel32 changes, to 0x6F1B2200 − site:

| Site (offset) | Stock 7 B | Reads | Why |
|---|---|---|---|
| 0x6F21819C (`0x86D7C`) | `dd6582faffc00c` | 0xC011 | still ctx[28216/28218], seg A |
| 0x6F5531D7 (`0x3C1DB7`) | `dd2ad2c6ffc00c` | 0xC011 | still ctx, seg B |
| 0x6F530E13 (`0x39F9F3`) | `ddeef5c8ffc00c` | 0xC011 | LV ctx lv[87] → c27 |
| 0x6F531CD5 (`0x3A08B5`) | `dd2ce7c8ffc00c` | 0xC011 | LV art path |
| 0x6F53D15B (`0x3ABD3B`) | `dda632c8ffc00c` | 0xC011 | LV heavy-filter timing |
| 0x6F1FEE3E (`0x6DA1E`) | `ddc315fcffc00c` | 0xC011 | WB art gains |
| 0x6F20682D (`0x7540D`) | `ddd49bfbffc00c` | 0xC011 | WB art gains |
| 0x6F206B96 (`0x75776`) | `dd6b98fbffc00c` | 0xC011 | WB art gains |
| 0x6F206E4B (`0x75A2B`) | `ddb695fbffc00c` | 0xC011 | WB art gains |
| 0x6F2182BE (`0x86E9E`) | `dd4381faffc00c` | 0x9481 | still ctx[28235] |
| 0x6F553274 (`0x3C1E54`) | `dd8dd1c6ffc00c` | 0x9481 | still ctx[28235], seg B |
| 0x6F530EA4 (`0x39FA84`) | `dd5df5c8ffc00c` | 0x9481 | LV lv[91] (custom test) |
| 0x6F530FF2 (`0x39FBD2`) | `dd0ff4c8ffc00c` | 0x9481 | LV lv[91] |
| 0x6F5692D7 (`0x3D7EB7`) | `dd2a71c5ffc00c` | 0x9481 | pm switch, default = MONOTONE branch |

Not redirected: the exposure sites listed in Q2; 0x6F219938 and 0x6F2358C5 (they store the mode in a record next to
other shot data, probably EXIF/maker note, so they would record P/A/S/M: cosmetic, I); 0x6F53C4A1 (tests 82 only);
0x6F5346D7 (a debug setter); 0x6F5342EE (0x9481; only == 6 matters, so 7–12 behave like VIVID–MONOTONE, harmless).

### Part 2: shooting-menu row (new data at 0x6F330600, block-0 offset `0x19F1E0`)

0x6F3304B8–0x6F3324B8 is 0xFF with no references (V). Stage B ends at 0x6F3304B8.

| New data | Size |
|---|---|
| Values: stock 6 × 64 B from 0x6F4A2AA4 + 6 records `{u32 7…12, 60 × 0}` | 768 |
| Codes: [0,1,2,5,3,6,7,8,9,10,11,12] as u32 | 48 |
| op-52 list: the 6 stock kind-1 records, then kind 1 codes 7–12 → elements 1241, 1242, 1243, 1244, 536, 537, then the 4 stock kind-22 records | 192 |
| 6 value elements (copy of 365 `{8,45,220,16,GUI,65280,174,1,0,0,…}` + end), GUI 117, 114, 116, 118, 119, 115 | 288 |
| Pop-up: copy of 363 with 6 more slots (idx 6–11, y 70,102,134,166,38,70), 6 more `{8,43 …8376}` records without arrows, 6 more names (y 86,118,150,182,54,86) before `{21,52}` | 1,104 |

| Stock edit | Stock → new |
|---|---|
| 0x6F4A432C (`0x312F0C`) values ptr | `a42a4a6f` → new values |
| 0x6F4A4330 (`0x312F10`) codes ptr | `d43e4a6f` → new codes |
| 0x6F4A4334 (`0x312F14`) n | `8001` → `0003` |
| 0x6F461044 (`0x2CFC24`) op-52 list | `b8fe456f` → new list |
| 0x6F461048 (`0x2CFC28`) op-52 count | `0a000000` → `10000000` |
| 0x6F45AFB8 (`0x2C9B98`) element 363 | `108f3f6f` → new pop-up |
| 0x6F45BD70/74/78/7C (`0x2CA950`…) elements 1241–1244 | `f0a2456f` → new elements |
| 0x6F45B26C/70 (`0x2C9E4C`, `0x2C9E50`) elements 536, 537 | `f0a2456f` → new elements |

Totals: about 2.4 KB of new data + 102 B of stub; 12 stock fields (46 B) in the menu + 14 × 4 B at the call sites.
No text changes. The pieces are independent of the peaking builds (different element ids, free ranges past theirs).

### Risks

| Risk | Label |
|---|---|
| Art processing in stock assumes things decided from the mode by code we did not redirect: buffer sizes, drive/sequential limits, busy time, RAW+art. A P/A/S/M exposure with art processing is a state stock never makes | U (biggest) |
| A missed pipeline reader of 0xC011/0x9481 (computed tag, or a copy in RAM such as 0x601F6BC8) | I: refs come from an immediate scan |
| Pop-up with 12 entries / 3 pages: RAM or layout limits in the pop-up code | U |
| UI code switches on pm code 0–6 with no default branch | I (sampled ones have defaults) |
| Live view picks up a changed Picture Mode only at the next LV (re)start | I: 0x6F531CCA runs at LV start |
| Long art names at x = 220 in the row overflow | I |
| SCP/LC show nothing, or the wrong name, for 7–12 | U |
| Downgrade with a stored 7–12 (see Q4) | I |

### Camera checks

1. P mode, MENU → camera 1 → PICTURE MODE: 12 entries, pages scroll, the row shows the art name. Each stock entry
   still opens its sub-settings (→), and the art entries do nothing on →.
2. Select POP ART in P: live view looks like POP ART after leaving the menu. A still JPEG is processed as POP ART.
   The exposure is P (program shift works). Repeat in A, S and M: the aperture/shutter controls behave as in stock.
3. Check each filter, especially PIN HOLE and PALE (the WB-gain path), SOFT FOCUS and GRAINY (separate still passes),
   with RAW+JPEG, sequential shooting, and a burst until the buffer fills.
4. Power off/on: the value stays. Turn the dial ART → P: the value stays. Dial ART: the stock art menu still works.
5. Open the SCP/Live Control and record what Picture Mode shows (expected: wrong or missing name).
6. Set a stock picture mode before downgrading.

## Still open (U)

- SCP selection logic and grid (1660/1661, sub-ops 92/110) and Live Control item 35 in P/A/S/M.
- Whether mode code 58 (tested next to 6 in the M checks) and iAUTO need the same treatment; the stub only covers
  3–6.
- The pop-up pager's limits, and UI switches 0x6F399B88…0x6F399D96 / 0x6F3A4B54 for codes ≥ 7.
- Which unredirected still-path decisions (memory, drive) depend on art. Only a camera test or a read of
  0x6F552897 / 0x6F213685 callers answers that.

No repository code changed (this note only). Mutation testing and CRAP do not apply.
