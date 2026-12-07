# Spec: issue #28, expand the native Fn assignment menu (CT-01): the shared Fn builder `e-p1-v26-fnb`

Issue: https://github.com/Ilia/pen-ep-mods/issues/28 (CT-01, with the acceptance criterion folded in from #37 / CT-10). Date 2026-12-08. Static research, nothing built, nothing flashed.
This spec is the **one Fn-value builder** that #50 (SCREEN AIDS), #51 (CLEAN VIEW), #66 (IMAGE ASPECT) and #71 (LENS) all need. It replaces their separate edits of the same ops. Specs it touches: `issue-50-overlay-toggles.md`, `issue-51-clean-live-view.md`, `issue-66-aspect-fn.md`, `issue-71-fn-lens-selection.md` (value 388); callers of the same action table: `issue-29-extra-buttons.md` (arrows, `fn_act`) and `issue-32-long-press.md`.
Labels: **V** read from the bytes (address given) or a verified note, **I** inferred, **U** needs a camera measurement.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. "ar5p op N" = index N in `builds/e-p1-v26-ar5p.json` (352 ops; checked 2026-12-08). Base = ar5p (pinned, camera-passed, has v25's Fn PICTURE MODE and the aspect ops).

## 1. Goal and acceptance (issue + comments)

Make the Fn assignment list grow in a controlled way: new actions are opt-in values, the stock values keep working, and every later feature adds its Fn value through one table, not through its own edit of the list.

| ID | Criterion | Pass if |
|---|---|---|
| AT1 | Original choices + each new action | the 9 stock values and PICTURE MODE (174) act as in ar5p; each new value, once assigned, survives a power cycle and runs its action; an unknown or unbuilt value does nothing and hangs nothing |
| AT2 | Negative / fallback | Fn in menu, playback, Live Control, magnify, during half-press, movie, HDMI: no change, no hang, no other setting changed; value not in the dispatch table = stock "no function" |
| AT3 | Regression | `docs/camera-checklist.md` rows 1-13; PICTURE MODE (v25) unchanged; `tools/photo_check.py` 0 errors on a shoot made with the new build |
| AT4 | Evidence | sha256 of stock and builds, readings, open items in `research_notes/E-P1 Fn builder/README.md` |
| CT-10 | (folded in from #37) | with the feature unused every button and stock Fn value behaves as stock; a new action is an opt-in value, never a replaced stock function |

Non-goals: new assignable buttons (#29), single / long / double press (#31-#33), the actions themselves (those are #50 / #51 / #66 / #71), new menu rows, a new persistent setting (FR2: setting 71 already persists).
The issue's "further actions on Fn" = the four consumers above. **Unlocking stock-only values (150, 246, 398, 2021, 2053, 429) is not part of this spec** (I: they belong to other bodies; U on the E-P1; see D11).

## 2. Facts

### 2.1 The Fn value, its list and its dispatch

| Fact | Where | Label |
|---|---|---|
| Fn = key 0x0D; assignment = setting 71 (prm 0x8612, u16, no range check on write). Default 362 FACE DETECT | Fn film looks README Q1; #66 s2 | V |
| Value record of 71: `{0x800047, list ptr, 0, size u16 + elt size 2, 0x500, ...}` at 0x6F4A4800. Pointer **0x6F4A4804** (ar5p: 0x6F330F60), size u16 **0x6F4A480C** (ar5p: 0x16 = 11 entries). The stepper walks the list by that size; byte +16 of the record is 0 (I: no wrap, the picker stops at the ends, as stock) | ar5p ops 164, 165; record dump | V (bytes), I (wrap) |
| Stock list: `362 162 121 2123 129 33 2097 178 418 2000` (10). ar5p adds 174 before 2000 (11). 2053 and 2166 follow in stock but are outside the size | stock 0x6F49FA7A; ar5p 0x6F330F60 | V |
| Function table 0x6F3E94B0: 52 records `{value, code, extra}` (12 B). **Absent: 174, 175, 176, 388, 396**. An absent value gives code 0 = no function. Present values to avoid: 0-5, 9, 12, 14, 24, 25, 33-36, 40, 41, 50, 51, 59, 63, 64, 70, 99, 121, 122, 126, 129, 150, 153, 162, 178, 246, 362, 398, 418, 424, 426, 429, 2000, 2021, 2053, 2062, 2097, 2123, 2166-2170, 10013, 10041. **178 is stock, do not reuse it** | table parse, 52 records | V |
| Release handler 0x6F3B7A3C. At 0x6F3B7A60 `call 0x6F361C5E,[d2],8` returns the function code in d0; stock continues `mov d0,d2; cmp 0,d2; beq 0x6F3B7A9C` at **0x6F3B7A67** (5 B). Code != 0 continues at 0x6F3B7A6C (needs d2 = code); code 0 ends at 0x6F3B7A9C with d2 = 0 | stock bytes `82 aa 00 c8 32` | V |
| ar5p hook op 172: 0x6F3B7A67 -> `dc 99 ce df ff` = `jmp R`, R = 0x6F1B4900 (148 B, ar5p op 168). R: `mov d0,d2; cmp 0,d2; beq z; jmp 0x6F3B7A6C`; z: clears flag 0xAF1B4AA0, `mov (12,sp),a0` (= ctx), `call GATE 0x6F332B00,[d2,d3,a2,a3],20`; 0 -> `clr d2; jmp 0x6F3B7A9C`; non-zero -> flag 90 + post OK (0x02000004) | ar5p 0x6F1B4900-0x6F1B4944 | V |
| GATE 0x6F332B00 (ar5p op 170) returns 1 only if: `(0x6018DD3C) == 0`, `a0 == 0x60244248` (ctx singleton), `u16 (ctx+6)` in 1..40 and `(ctx + 8*n) == 0x6F4B18A0` (top table), setting 71 == 174, `0x6F394668(65) == 0`, `0x6F394668(168) == 0`, `0x6F35D71F(174,1,1,1) == 0` (not greyed), `0x6F3BA35A() == 0x6F4B1988`. Else 0. Meaning of settings 65 and 168: not decoded | disassembled | V (code), U (65 / 168) |
| OK-time hook 0x6F3C6DC7 -> H 0x6F1B494C calls GATE again, then BODY 0x6F332B88 with d0 = GATE's return | disassembled | V |
| The Fn FUNCTION row handler 0x6F3BC88F reads setting 71 before and after and runs side effects only for 150 / 129 / 2123 / 33. A value 174, 175, 176, 388 or 396 matches none | disassembled | V |
| Other readers of setting 71 (`mov 71,d0`, 11 sites in block 0): the picker 0x6F36212D (index finder 0x6F3621B5, steppers 0x6F394534 / 0x6F39445D), 0x6F37E0F9, 0x6F38E5B6, 0x6F395D69 (150), 0x6F39A848 (== 362), 0x6F3BC895 / 0x6F3BC8AF, 0x6F3C6CD6, 0x6F1F4BD3 (not code). None decides on a value outside the stock set except the ones above | scan + reads | V (sites), I (no other effect) |

### 2.2 The assignment screen and the row (what a new value needs)

| Fact | Where | Label |
|---|---|---|
| The assignment screen is element 1539 at 0x6F429AAC: `{21,968}` background + three `{8,88, 0,0, kind 2, item 71, n, list}` records. Each record looks the **current** value of item 71 up in a list of u16 pairs `{value, element}` and draws that one element at a fixed place: A icon (58,71), B name (178,71), C help (44,108). Counts / pointers: A **0x6F429AD0 / 0x6F429AD8**, B **0x6F429AE8 / 0x6F429AF0**, C **0x6F429B00 / 0x6F429B08**. A value with no pair draws nothing for that part | stock bytes; ar5p ops 157, 158, 183-186 | V |
| So the picker shows **one value at a time** with fixed positions: the number of values does not change its layout. (The old "12 entries U" of #50 / #66 shrinks to: stepping through 15 values works, and the picker draws the new name.) | element 1539 | V (fixed x,y), I (single-value screen), U (camera) |
| Row value in Custom Menu B: element 304 `{8,52,item 71}` -> op-52 table entry 22 at 0x6F460FC0 `{71, list ptr @+4 0x6F460FC4, count @+8 0x6F460FC8, key fn @+12 0x6F460FCC}`. List = records `{u32 1, u32 value, u32 element}`. Stock key fn 0x6F36331E returns 65535 = "use the current value as key". Element = `{8,45,220,16,GUI,0xFF00,71,1}`. ar5p: list copy 0x6F330F78 (17 records), key fn 0x6F3341D0 (174 -> key 35 -> element 711 with GUI 1348) | ar5p ops 154, 162, 163, 189-191 | V |
| The element table is 0x6F45AA0C + 4 * id; ids 0..4707 are valid. Slots 536, 537, 1239-1244, **3884-3934**, 4003, 4005, 4014 all point at one all-zero element, but **3884-3934 are read by the shooting-mode table 0x6F4619BA** (rows `{mode, e1, e2, e3}`: `{3,3884,3885,3886}`, `{22,3887,...}`, `{10,3890,...}`, ...). Making them real would draw our elements in that widget for those modes. **They are not free** (#50 s2 and #51 s2 say they are: wrong) | slot scan; table 0x6F4619BA rows | V |
| **Dead Fn values** (in the stock lists, not in the E-P1 value list): 2021, 0, 246, 35, 150, 398. Their elements are used only by their own list pairs, so they can be reused without touching the slot table (list below) | list dumps, u16 scans | V (lists), I (no other user) |
| Clean donor elements (each 48 B = one 24 B record + zero end record, own address, only referenced by its dead pair): row-value R **337** (0x6F3F4FE8, dead 246), **343** (0x6F3F51F8, 60 B, dead 398), **712** (0x6F3F5198, dead 150), **334** (0x6F3F4F58, dead 2021; #71 uses it too), **335** (0x6F3F4F88, dead 0, spare); picker A **1573** (0x6F42A1E4), **2261** (0x6F42A244); picker B **2262** (0x6F42A094); C-role records that can be rewritten as B: **2263** (0x6F429DC4), **1565** (0x6F429D34), **1564** (0x6F429D04). **Not clean, do not reuse: 1552, 1553, 1554, 1555** (composite elements 4487-4490 point at them with `{8,177,282,130,21,1,id,51}`), 1542, 1551, 1566 (other `{x,1,id,8}` / `{65535,1791,id}` hits, meaning unknown) | scans, slot table | V (addresses, hits), I (meaning) |
| Existing texts: GUI **528 "OVERLAY"**, GUI **702 "LENS"**, GUI **452 "IMAGE ASPECT"**, GUI 705 "LV-INFO", GUI 424 "PICTURE MODE" (text index = GUI - 56). Text 456 (GUI 512, block 1 0x21E95A, 30 B, stock "MONOTONE") is free (no element references it, v25 does not edit it); an 11-character name fits. A row value (R) may be a text GUI (stock OFF uses GUI 156, 129 uses 539) | block-1 text table decode | V (texts), I (456 free) |
| No free help text exists (350 is v25's). The new values get no help line (list C has no pair for them) | fn-picker-icon.md | V |

### 2.3 Free space

| Range | State | Label |
|---|---|---|
| 0x6F331400-0x6F3317FF (1,024 B) | 0xFF in stock and ar5p; **no op of any of the 59 `builds/*.json` (7,827 block-0 ops) touches it**; no aligned 32-bit word (0x6F / 0xAF / 0xEF alias) points into it (the only hits are unaligned chance bytes for 0x6F332000 / 0x6F332020, outside the claim); no spec claims it | V |
| 0x6F331800-0x6F3325FF (3,584 B) | also 0xFF, **not claimed** by this spec (spare; a fifth value or relocated lists could use it) | V |
| 0x6F330F60-0x6F331087 and 0x6F334160-0x6F3341CF | v25's Fn data (ar5p ops 153-155, 181, 182). This spec drops those ops: the ranges return to 0xFF | V |
| #76 claims 0x6F3310C0-0x6F3313FF, #66 claims 0x6F332B00-0x6F3331FF | no overlap with this spec | V |

## 3. Design

### 3.1 One value-list layout (setting 71)

15 slots at most, OFF last. Built from the enabled features only (CT-01-FR1: no unsupported action is shown). Reference layout with all four consumers:

| Pos | Value | Meaning | Source |
|---|---|---|---|
| 1-9 | 362 162 121 2123 129 33 2097 178 418 | stock (FACE DETECT, ...) | stock |
| 10 | 174 | PICTURE MODE | v25 (the 2.5 entry) |
| 11 | **175** | SCREEN AIDS / overlay ring | #50 |
| 12 | **396** | IMAGE ASPECT (396 = its item id) | #66 |
| 13 | **388** | LENS (profile quick select; 388 = IS FOCAL LENGTH item id) | #71 |
| 14 | **176** | CLEAN VIEW | #51 |
| 15 | 2000 | OFF | stock |

Order `... 174 175 396 388 <#51> 2000` is the one `docs/specs/README.md` and #71 already use. Hex (u16 LE, 30 B): `6a01 a200 7900 4b08 8100 2100 3108 b200 a201 ae00 af00 8c01 8401 b000 d007`. Record 71: pointer 0x6F4A4804 -> new list, size u16 0x6F4A480C = 2 x entries (0x1E for all four). The list moves out of 0x6F330F60 because 12 entries is the most that fits there (V: the next data starts at 0x6F330F78).
Value ids are fixed by this table (388 is absent from 0x6F3E94B0, V, as #71 read it); a feature that wants another id picks one absent from the table (D2).

### 3.2 One dispatch at 0x6F3B7A67

Everything else stays: R, GATE, BODY, H, the OK hook, the flag 0xAF1B4AA0 (ar5p ops 168-171). **Only the hook (ar5p op 172) is re-issued**: `jmp DISP` instead of `jmp R`. DISP generalises #50's NR.

```
DISP:   mov   d0,d2                 ; replay of the 5 stolen bytes
        cmp   0,d2
        beq   z
        jmp   0x6F3B7A6C            ; code != 0: stock path, d2 = code (as R)
z:      mov   (12,sp),d0            ; ctx, same slot R reads (V 0x6F1B4913)
        add   -12,sp                ; stage-0 frame rule (call stores the return PC at (0,sp))
        call  fn_dispatch,[],0      ; C: int fn_dispatch(void *ctx)
        add   12,sp
        cmp   0,d0
        bne   chain
        clr   d2
        jmp   0x6F3B7A9C            ; stock "no function" tail (as R 0x6F1B4943)
chain:  clr   d0
        jmp   0x6F1B4900            ; R: PICTURE MODE (174) and every value not in the table
```
```c
struct fnrow { uint16_t value; uint16_t item; void (*fn)(void *ctx); };   /* 8 B, FNTAB ends with value 0 */
int fn_act(uint16_t v, void *ctx) {                /* the shared action API (#29, #32 may call it) */
    for (const struct fnrow *r = FNTAB; r->value; r++)
        if (r->value == v) {
            if (fn_gate(ctx, r->item)) r->fn(ctx);  /* a refused gate = no-op */
            return 1;                               /* value is a table value */
        }
    return 0;
}
int fn_dispatch(void *ctx) {                        /* DISP's only C call: 0 = done (stock tail), 1 = chain to R */
    return !fn_act(fw_get(71), ctx);                /* raw getter 0x6F34CA1E */
}
static int fn_gate(void *ctx, uint16_t item) {     /* = GATE's checks without "== 174" */
    if (*(volatile uint32_t *)0x6018DD3C) return 0;
    if (ctx != (void *)0x60244248) return 0;
    uint16_t n = *(uint16_t *)((char *)ctx + 6);
    if (n < 1 || n > 40) return 0;
    if (*(uint32_t *)((char *)ctx + 8 * n) != 0x6F4B18A0) return 0;
    if (fw_disp(65) || fw_disp(168)) return 0;      /* 0x6F394668; meaning U (D5) */
    if (item && fw_grey(item)) return 0;            /* 0x6F35D71F(item,1,1,1) */
    return fw_deftable() == 0x6F4B1988;             /* 0x6F3BA35A */
}
```
Why this shape: (a) PICTURE MODE and #66's strip stay on the camera-passed R / GATE / BODY path byte for byte; (b) direct actions (#50, #51, #66-S, #71) are one table row each, called from the same place R runs, with the same safety gate; (c) #50's `0x601F79AD == 1` check and any other feature rule stay inside the feature's own handler (they are not part of the shared gate).
Rows with `item != 0` get the greyed test (iAUTO / ART / SCN / movie): #66 uses item 396; #50, #51, #71 use 0.
`fn_act(value, ctx)` is the one place that maps an action value to code. #29 (arrow buttons, "`fn_act(value)`") and #32 (long press) call it with the value of their own key setting. The gate reads the Fn-release context `ctx`; for other call sites the same `ctx` must be passed (U, their own D items); a caller that has no such ctx must not call `fn_act` without its own gate.

### 3.3 Handler API and how a feature registers

A handler is `void h(void *ctx)` in C (GCC mn10300 ABI: d0 = ctx, callee-saved d2/d3/a2/a3; stage-0 rules). It runs in the UI task inside the Fn release handler, after `fn_gate` passed. It must: not block, not open a modal screen, not write stock planes. It may call the setters 0x6F39524F(item,value) / 0x6F34CA65(id,value) and flip its own RAM state. Its return is ignored (the key press is consumed either way).

Registration = a descriptor file, no run-time registry (YAGNI):

```json
{ "value": 175, "handler": "ov_fn_release", "item": 0,
  "name_gui": 528, "row_gui": 528, "icon_gui": null, "link_map": "<feature>.map" }
```
`build_fnb.py --feature a.json --feature b.json ...` resolves `handler` from the feature's link map (`nm`), asserts the address is inside the feature's own claimed range, orders the value list by `value` position in 3.1, emits FNTAB, the lists, the donor edits (3.5) and the code. Each consumer spec replaces its Fn rows by one such file:

| Consumer | Descriptor | Handler | Notes |
|---|---|---|---|
| #50 | value 175, name GUI 528 "OVERLAY" (or text 456 "SCREEN AIDS", D3), item 0 | `ov_fn_release` (ring step, toast) in #49's compositor run | #50 drops its rows 1, 2a (NR), 3, 4, 5, 6, 7, 8 (text only if 456 is chosen), keeps row 2b (the C function) |
| #51 | value 176, name = new text 456 "CLEAN VIEW" (block-1 op, 30 B) or GUI 705 "LV-INFO", item 0 | `ov_clean_toggle` (XOR bit 7 of `ov_user`) | mode C of #51; modes A / B stay as in #51 |
| #66 | value 396, name GUI 452, item 396 | S: `aspect_step` (#66 s3.2 stepper code, 0x6F394534(396) + wrap) as a row; L: no row, R / GATE' / BODY' stay as in #66 | #66 drops its rows 1-15 (list, key function, lists, counts, elements 594-style data except the optional icon element 600); keeps GATE' / BODY' / one-row data only for L |
| #71 | value 388, name GUI 158 "FOCAL LENGTH" (its default) or GUI 702 "LENS" (V: text 646 "LENS" exists, #71 D3 says none is known), item 0 | `lens_step` (#71 s3.1, already C in #67's `.text`) | #71 drops its rows 1 and 2 (GATE hook 0x6F332B37 and EXT, it would collide with GATE' of #66), 5-16 (value list, key function, element 599, lists, pointers); keeps rows 3 and 4 and its optional icon element 598. Its 0x6F333500-0x6F3336FF claim shrinks to the element 598 (48 B) or goes away |
| 2.5 | 174 PICTURE MODE | none: R path | its A / B / C / R elements (596, 594, 595, 711) and the key function (ar5p ops 189-191) stay untouched |

### 3.4 What the list ops become (all four lists rebuilt from the stock lists, in the new run)

Rule (builder function `emit_list`): start from ar5p's list, **delete the pairs of the dead values and of the donor ids that get a new meaning**, append the new pairs. Reference fixture, all four consumers, no A pair for 388 (its icon element 598 is #71's optional extra):

| List | New content | Entries |
|---|---|---|
| R (op-52, records `{1,value,element}`) | stock 16 minus {2021, 0, 246, 150, 398} (35 stays: v25's key function uses `{1,35,711}`), plus `{1,174,366}` (v25, unused) kept, plus `{1,175,337} {1,176,343} {1,396,712} {1,388,334}` | 16 x 12 B = 192 B |
| A icon pairs | stock without {246,1573} {398,2261} {150,1553}, plus `{174,596}`, `{175,1573} {176,2261} {396,600}` | 11 x 4 B = 44 B |
| B name pairs | stock without {0,1542} {246,1552} {398,2262} {35,1551} {150,1553}, plus `{174,594}`, `{175,2262} {176,2263} {396,1565} {388,1564}` | 15 x 4 = 60 B |
| C help pairs | stock minus the pairs of the donors 2263, 1565, 1564 ({398,..} {150,..} {35,..}), keeps `{174,595}`; no pair for new values | 13 x 4 = 52 B |

Counts and pointers re-issued (A 0x6F429AD0 / AD8, B 0x6F429AE8 / AF0, C 0x6F429B00 / B08, R 0x6F460FC8 / FC4). The key function (0x6F3341D0 / 0x6F460FCC) and element 711's GUI (ar5p op 189) stay as in v25.
A feature without a picker icon has no A pair. Icons are optional (D4); default = none, the name text is also the row value (R GUI = name GUI).

### 3.5 Donor edits (in place, no slot-table edit)

| Role | Element (address) | Edit | Stock bytes |
|---|---|---|---|
| R (row value) | 337 @0x6F3F4FE8, 343 @0x6F3F51F8, 712 @0x6F3F5198, 334 @0x6F3F4F58 | u16 at +8 (GUI): 0x6F3F4FF0, 0x6F3F5200, 0x6F3F51A0, 0x6F3F4F60 -> the feature's `row_gui` | 969, 1163, 730, 730 |
| B (name) | 2262 @0x6F42A094 | first 24 B record := `{3, name_gui, 178, 71, 0, 0, 34, 0, 0xFFFFFF06 ...}` (copy ar5p element 594 @0x6F331088, change the GUI) | `0300ed01b20047...` |
| B (name) from a C-role record | 2263 @0x6F429DC4, 1565 @0x6F429D34, 1564 @0x6F429D04 | same 24 B record as above (they are `{3,730,44,108,0,0,0,0,...07}`: x, y, +12 and the style byte all differ, so rewrite the whole record) | `0300da022c006c00...` |
| A (icon), optional | 1573 @0x6F42A1E4, 2261 @0x6F42A244 | 24 B record := ar5p element 596 (@0x6F334100) with the GUI changed | `0300c9033a0047...`, `03008b043a0047...` |

Every edit is an op with `expect` = the stock bytes. Distinct donors per value; #66's optional icon uses its own element 600 (D6). Per value: 1 R op + 1 B op (+1 A op).

## 4. Patch sites (spec `builds/e-p1-v26-fnb.json`, new; base = every ar5p op except the dropped ones)

Dropped ar5p ops (16): 153 (value list), 154 (R list copy), 155 (B list), 157 / 158 (B count / ptr), 162 / 163 (R ptr / count), 164 / 165 (record 71 ptr / size), 172 (hook), 181 (A list), 182 (C list), 183 / 184 (A count / ptr), 185 / 186 (C count / ptr). Their old ranges return to stock 0xFF.

| # | Address / offset | Stock -> new | Size |
|---|---|---|---|
| 1 | 0x6F3B7A67 / 0x226647 | `82aa00c832` -> `dc <rel32>` = `jmp DISP`, rel32 = DISP - 0x6F3B7A67 (LE). expect = stock bytes | 5 B |
| 2 | 0x6F331400 / 0x19FFE0 | 0xFF -> value list (3.1), 2 x n B, padded to 32 | 32 B |
| 3 | 0x6F4A4804 / 0x3133E4 | `600f336f` (ar5p) -> pointer to #2 | 4 B (stock `7afa496f`) |
| 4 | 0x6F4A480C / 0x3133EC | `1600` -> 2 x n (0x1E for n = 15) | 2 B (stock `1400`) |
| 5 | 0x6F331420 / 0x1A0000 | list A (3.4), budget 48 B | <= 48 B |
| 6 | 0x6F331460 / 0x1A0040 | list B, budget 64 B | <= 64 B |
| 7 | 0x6F3314A0 / 0x1A0080 | list C, budget 64 B | <= 64 B |
| 8 | 0x6F3314E0 / 0x1A00C0 | list R, 12 B records, budget 204 B (17 x 12) | <= 204 B |
| 9 | 0x6F3315C0 / 0x1A01A0 | FNTAB, 8 B rows + end row, budget 48 B (5 rows) | <= 48 B |
| 10 | 0x6F3315F0 / 0x1A01D0 | DISP, budget 48 B (about 40 B) | <= 48 B |
| 11 | 0x6F331620 / 0x1A0200 | `fn_dispatch` + `fn_gate` + 3 getter thunks (C, `-Os`, linked at this address), budget 224 B | <= 224 B |
| 12 | counts / pointers: A 0x6F429AD0 (`0b00`->n) / AD8, B 0x6F429AE8 / AF0, C 0x6F429B00 / B08, R 0x6F460FC8 / FC4 | stock `0a00`, `0f00`, `0f00`, `10000000` for the counts, ar5p pointer values re-pointed to #5-#8 | 8 ops, 2-4 B each |
| 13 | donor edits (3.5), per feature | stock -> feature GUI / record | 2 or 24 B each |
| 14 | text (only if chosen): block 1 0x21E95A, 30 B, text 456 -> "CLEAN VIEW" or "SCREEN AIDS" (28 B, 3-run record as #50 s4 row 8) | stock `Ғ MONOTONE` record | 30 B |

Run layout (all inside 0x6F331400-0x6F3317FF, 0x6F331700-0x6F3317FF spare): list 0x6F331400, A 0x6F331420, B 0x6F331460, C 0x6F3314A0, R 0x6F3314E0, FNTAB 0x6F3315C0, DISP 0x6F3315F0, C code 0x6F331620.
Builder asserts: every `expect` is the stock / ar5p byte; no byte touched twice; every range 0xFF in stock; `.text` size <= budget; values unique, absent from 0x6F3E94B0 and from the stock list; k <= 4 consumers (donor limit, D10); every `{value, element}` resolves to an element whose first record has cmd 3 or 8; list counts equal the emitted pairs; record 71 size = 2 x list entries; list order = 3.1; 174 present exactly once.

## 5. Free space and clashes

| Item | Decision |
|---|---|
| New claim | **0x6F331400-0x6F3317FF** (1,024 B): the shared Fn builder (about 450 B used) |
| 0x6F330F60-0x6F331087, 0x6F334160-0x6F3341CF | v25's Fn ops re-issued by this spec; freed to 0xFF. Nobody else claims them. #76's note "next to the Fn list" is moot: the list no longer ends at 0x6F330F78 |
| #50 rows 1 (hook to NR), 2a, 3-7 | superseded: hook = DISP, no NR, no key-function change, no new element run; **#50 s2 / s4 free ids 3884-3939 are wrong (V, table 0x6F4619BA): remove** |
| #51 mode C | uses a table row; same correction for ids |
| #66 rows 1-15 | superseded by 3.1-3.5 (value 396, donors, lists); #66 keeps rows 16-17 (GATE' / BODY' / one-row data) only for the L mode. #66's optional icon element 600 stays its own (slot 0x6F45B36C), its element 601 is not needed (B uses donor 1565) |
| #71 (`issue-71-fn-lens-selection.md`) | value 388, R donor 334, B donor 1564; its rows 1-2 (GATE patch at 0x6F332B37, EXT at 0x6F333500) and 5-16 are withdrawn (D7). Its README note "element ids 598 / 599" is then only 598 (optional icon) |
| #29 / #32 | call `fn_act(value, ctx)` (3.2); no Fn hook of their own. #29 s2.3's four release call-site hooks stay theirs |
| Hook 0x6F3B7A67 | exactly one writer: this spec (DISP) |
| Element ids | only donor ids from 2.2; 3884-3934 forbidden; 595 / 596 / 594 / 593 / 4003 / 711 stay v25's |
| Wait hook 0x6F52FB4E, 0x6F334200 run, 0x6F1B5F00 | not touched |

## 6. Build and tests before any flash

1. New folder `research_notes/E-P1 Fn builder/`: `build_fnb.py` (loads ar5p, `emit_list`, `donor_ops`, `table`, `hook`; reuses `tools/make.apply` / `verify` and the s0 builder's C link helper `tools/elf_ops.py`), `src/fnb.c`, `src/fnb.S` (DISP), `features/*.json`, `test/`. Specs `builds/e-p1-v26-fnb.json` (no feature: behaviour = ar5p) and `builds/e-p1-v26-fnbar.json` (+ 396 step) are written by the coordinator.
2. pytest `test/test_fnb.py`: dropped ops are exactly the 16 named; the op set equals ar5p minus those plus the rows of section 4; list builder: deleted pairs absent, new pairs present, counts = pairs, record 71 size = 2 x entries, 174 once, OFF last; donors: stock bytes asserted, edits only in the named fields; FNTAB decode; hook rel32 resolves to DISP; DISP disassembly: its first four instructions equal R's, the `chain` branch ends at 0x6F1B4900 and the tail at 0x6F3B7A9C; k = 0 build differs from ar5p only by the hook, the relocated lists and the new code (no byte of R / GATE / BODY / H changes); no op in 0x6F331800+ or in another spec's claimed range.
3. Simulator (`mn10300-elf-run`, stage-0 harness `research_notes/E-P1 2.6 stage 0/test/`, fakes in `fake.S`): `fn_dispatch` and `fn_gate` against a C model. Cases: value in / not in the table, 0, 174, 2000; gate refusals one by one (depth != 0, wrong ctx, n = 0 / 41, wrong top table, 65 or 168 != 0, grey, wrong default table); handler called exactly once on pass and never on refusal; return 0 for a row, 1 for no row; handler argument = ctx; d2 / d3 / a2 / a3 / sp preserved; (0,sp) intact at DISP.
4. Mutation: AST mutator over `build_fnb.py` (ints +1, hex last digit, arithmetic / compare swaps; prior builders reached 91.7-97.8 %), text mutator over `fnb.c` / `fnb.S` (compare constants, branch senses, the six gate tests, `n < 1 || n > 40`). Target: every survivor listed as a missing test (write it) or an equivalent mutant (say why).
5. CRAP (threshold 30): `fn_dispatch` <= 5, `fn_gate` <= 9, builder functions < 10 (coverage.py branch + radon). Report the numbers.

## 7. Camera test checklist (one build at a time; set Fn = FACE DETECT first)

Stage F0 = `e-p1-v26-fnb` (no consumer; must behave like ar5p). Stage F1 = `e-p1-v26-fnbar` (396 step as the first visible consumer). Later stages are the consumer specs' own builds.

| # | Do | Pass if |
|---|---|---|
| F0.1 | Flash, FIRMWARE > BODY | 2.6, normal start |
| F0.2 | Custom Menu B > Fn FUNCTION > OK, step through all values and back | 11 values as in ar5p, same names / icons / help; stops at the ends; picker draws each |
| F0.3 | Row in the menu for each value | icon as in ar5p (PICTURE MODE shows ART 1) |
| F0.4 | Fn = PICTURE MODE in P/A/S/M, then iAUTO / ART / SCN | one-row Live Control opens and exits as in ar5p; greyed modes do nothing |
| F0.5 | Fn = each stock value | acts as stock (FACE DETECT, MF assist, etc.) |
| F0.6 | Power off and on with Fn = PICTURE MODE | still assigned and working |
| F0.7 | Hold OK at power-on with the card | updater runs |
| F1.1 | Flash `fnbar`; Fn FUNCTION list | 12 values, IMAGE ASPECT before OFF; every other as F0.2 (**U**: name shows, row value shows) |
| F1.2 | Assign it; P mode live view; Fn x 8 | aspect steps as #66 s7 row 4 |
| F1.3 | Power cycle with Fn = IMAGE ASPECT | assignment kept (**U**: no load-time check against the list), still works |
| F1.4 | Menu, playback, Live Control (OK), magnify, half-press, iAUTO / ART / SCN, movie, HDMI: press Fn | nothing happens, no hang, no other setting changed |
| F1.5 | Fn = PICTURE MODE again | exactly F0.4 |
| F1.6 | Shoot JPEG+RAW at three aspects; `cd tools && uv run --no-project --with pillow --with rawpy python -I photo_check.py "<card>/DCIM"` | 0 errors |
| F1.7 | `docs/camera-checklist.md` rows 1-13 | all pass |
| F2 | Unbuilt value: flash `fnb` (F0) after having Fn = IMAGE ASPECT stored | Fn does nothing, no hang (stock code 0); the Fn row shows blank or default (**U**), the camera is usable; set Fn back to FACE DETECT |
| FX | Per consumer (#50, #51, #71) | the consumer's own checklist, plus the F2 check for its value |

Regression list (every stage): rows 1-13 of the checklist; PICTURE MODE; peaking / zebra rows if in the base; `photo_check.py` 0 errors; hold OK at power-on.

## 8. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| Moving the value list, A, B, C, R changes camera-passed v25 structures | picker or row broken | I (same mechanism as v25's copies); F0 build isolates it before any consumer |
| Settings 65 / 168 gate blocks a consumer in a useful mode | Fn does nothing there | U (D5) |
| A donor element is referenced by something the scan did not see | wrong icon or text elsewhere | I (u16 scan of 0x6F3E0000-0x6F4B0000 + code immediates; ids 1552-1555 excluded because of a hit); full reference scan before build (D6) |
| Row value for 175 / 176 / 388 / 396 not drawn (the stock row uses the current-value getter 0x6F394668, v25's key function used the raw getter) | blank row value | U (F1.1) |
| DISP clobbers a live register or (0,sp) | hang on first Fn press | I (simulator; same frame rule as stage 0) |
| Stored value of an unbuilt feature | Fn does nothing | V (code 0), U (row display) |
| Downgrade to stock with Fn = 175 / 396 | code 0 = no function | V |

Rollback: power off, flash ar5p (or stock) from the card; hold OK at power-on with the file on the card: the updater runs before segment B is loaded (V, stage 0 README). If the camera boots, set Fn to FACE DETECT first.

## 9. Decide before build

| ID | Decision | Default / options |
|---|---|---|
| D1 | Feature set of the first build and value positions | F0 = none; F1 = 396 step; table 3.1 |
| D2 | Value ids | 175, 396, 388, 176 (any id absent from 0x6F3E94B0, never 178) |
| D3 | Name texts | #50 GUI 528 "OVERLAY" (no block-1 edit) or custom "SCREEN AIDS" in text 456; #51 text 456 "CLEAN VIEW" or GUI 705; #66 GUI 452; #71 GUI 158 (stock) or GUI 702 "LENS". Only one custom text fits (456) |
| D4 | Picker icons (list A) | none by default; #66: aspect pictures 1172-1179 / 1389 (which is which: U, owner's photos) via its element 600; others: owner picks from existing GUI images |
| D5 | Meaning of settings 65 and 168 in the shared gate | keep as GATE; measure (read both in the plane probe of #51) and relax per row if they block |
| D6 | Reference scan of every record of elements 0..4799 for the donor ids (and 597-601 for #66's 600) | before build; fallback ids 334 (R), 597-599, or one merged name+icon element per value |
| D7 | #50 NR / key-function / element rows, #66 rows 1-15 and #71 rows 1-2, 5-16 are withdrawn in favour of this spec | needs the owner's OK; the coordinator edits those specs |
| D8 | #66 mode | S = row `aspect_step`; L = R path with GATE' / BODY' (no row). Either is compatible |
| D9 | Help line (list C) for new values | none (no free text) |
| D10 | A fifth consumer | builder stops at 4 donors. Options then: more donor pairs (5 dead R records exist: 334 spare), or the dormant ids 597-601 after D6 |
| D11 | Unlock stock-only values (150, 246, 398, 2021, 2053, 429) as an optional probe | not in this build; needs a camera probe of each function code |
| D12 | Handler budgets | each consumer states its own byte budget in its own claimed range |
| D13 | `fn_act` gate for #29 / #32 call sites | they pass the Fn-release `ctx` or run their own gate; decide when #29 / #32 are built |

## 10. Dependencies and effort

- Needs ar5p (or any ar5 base with v25's Fn ops). No dependency on #49, #50, #51, #66, #71 code: F0 and F1 build without them. The consumers depend on this spec for their Fn value.
- Shares nothing with the wait hook. Ends the clash "Fn value list 0x6F330F60 (setting 71)" and the wrong "free ids 3884-3939" in `docs/specs/README.md`.
- Effort: **M** (one C unit of about 40 lines, one 40-byte stub, a list builder with 16 dropped ops, about 20 ops; the camera work is F0 and F1).
