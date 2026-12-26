# #127 [E-P2][2.7] Address table for the 2.x feature stack (foundation): implementation spec (research, 2026-12-08, 2.7 addendum 2026-12-23)

## 0. E-P2 2.7 addendum (2026-12-23): the tables the 2.7 builds read first

**Status 2026-12-24: ready.** Every symbol, region and site the 2.7 stack uses is mapped V or I with its evidence (0.2-0.4), the U rows
left (`fw_task_create`, `LENS_REC`, `KEY_HELD`, `fw_focal_mm`'s a0) are not used by any 2.7 build; the per-feature ports run (0.6).

Milestone **E-P2 2.7** (owner, 2026-12-23): E-P2 at parity with E-P1 2.7 = `builds/e-p1-v27-overlays14.json` (572 ops; branch board/49),
without the lens ring. This section is the current table; sections 1-13 below are the 2026-12-08 research on the 2.6 build and stay as
the record (their corrections are in 0.1). Labels as before: **V** two methods agree or a twin match / disassembly, **I** one method,
**U** open (with what settles it). Every row is produced by a script in `research_notes/E-P2 port/` (read-only on both stock files):
`sdk_map.py` (0.2, writes `sdk_map.json`), `menu_map.py` (0.3, writes `menu_map.json`), `port_v26.py` + `area_*.py` (the per-op port).
Reproduce: symlink `firmware/OLY_E_06{8,70}_*.BIN`, `build/toolchain`, `build/OLY_E_0{68,70}_*` (unpacked blocks) and
`build/xmap-e068-e070.i32` from the main checkout, then `python3 -I "research_notes/E-P2 port/sdk_map.py"` (about 9 s) and
`python3 -I "research_notes/E-P2 port/menu_map.py"` (about 50 s).

### 0.1 Corrections to sections 1-13 (from the parked port, board/e-p2-v26 76dbfde, re-checked here)

| Item | Section 3 said | Correct (E-P2) | Label |
|---|---|---|---|
| English text table, block 1 | 0x2CAC38 | **0x2CAC3C** (16-B entries, word 0 = record pointer; record pointer - 0xAFBF4660 = block-1 offset; RAM entry of text t = 0xAFEBF29C + 16 t) | V |
| GUI id of an English text | not stated | **GUI = text + 58** (E-P1 text + 56): 303 of 310 aligned text elements agree | V |
| ctx art-code offset (route A writers, EXIF) | not stated | **28416** (E-P1 28216): seg A 0x6F2181A5 / 0x6F21F00F `movhu d0,(28416,a0)` | V |
| Element 2557 / 4586 | 2555 / 4722 | **2554 / 4718** | V |
| Picture Modes | not stated | the E-P2 has **7** stock Picture Modes (E-P1 6): film looks are codes / raw values **8-13** (E-P1 7-12); value record 0x6F4D4954 | V |
| ART codes | not stated | Diorama adds code **86**: the drive-rule table has 50 rules (entry 0x6F4BE9F8), the ART live-view jump table 0x6F5CBDA0 holds codes 69-88 | V |
| Item ids | "+1 / +2" | item = info id below 1000 and follows the prm-tag map (`port_v26.setting`): 116 -> 117, 118 -> 119, 256 -> 258, 267 -> 269, 270 -> 272, 273 -> 275, 417 -> 419, 422 -> 424 ...; virtual items 2020, 2098-2100, 2174, 2204, 2215 are the same numbers; the Custom D list differs (0.3) | V |
| Live-view hook | V | unchanged: 0x6F559FF4, replay `clr d0; mov d0,(8,sp); mov (0x60470930),d0`, back 0x6F559FFD | V |

### 0.2 The shared C layer on the E-P2 (`sdk/fw_api.toml`, `sdk/layout.toml`)

`sdk_map.py`: for each E-P1 row, the pair map, the unique loosened masked run (`find2`), the paired callers' vote and an
instruction-by-instruction `twin` over the first 32 bytes; call forms and caller counts read from the E-P2 image (the counts include
data that decodes as a call; they agree with the #84 E-P1 counts within a few). **A thunk generated from the E-P1 row is wrong
wherever the E-P2 call form differs** (marked **form**).

| fw_api name | E-P1 | E-P2 | Label | Methods | E-P2 call form (callers) | Note |
|---|---|---|---|---|---|---|
| fw_plane_clear | 0x6F52F2C5 | 0x6F5594CB | V | #127 s5.2 + fovea port | [d2,d3,a2,a3],**28** (1) | **form** (68 on E-P1); body differs from its 2nd instruction: live-view agent (#136) |
| fw_plane_show | 0x6F520F17 | 0x6F54E2EF | I | #127 s5.2 | [d2,d3,a2],16 (3) | body differs at its 2nd instruction (`mov d0,d3` / `clr d3`): arguments U, live-view agent |
| fw_plane_gate | 0x6F5220CB | 0x6F54F803 | I | pair | [d2],8 (1) | twin refused: `cmp 5,d0` (E-P1) / `cmp 6,d0` (E-P2): the display-state value differs, live-view agent |
| fw_display_lcd | 0x6F5342AD | 0x6F55E9CA | V | pair+callers+twin | [d2],16 (6) | **form**: E-P1 rows say leaf, frame 0; the E-P2 callers use `[d2],16`: re-read before a thunk |
| fw_get | 0x6F1C0401 | 0x6F1C1124 | V | pair+run+callers+twin | [d2,d3],12 (1384) | settings getter (prm tag in d0, index d1, a0 0) |
| fw_info | 0x6F34CA1E | 0x6F373A3A | V | pair+run+callers+twin | [d2,d3],12 (2810) | info getter (id in d0) |
| fw_set | 0x6F1C044E | 0x6F1C1171 | V | pair+run+callers+twin | [d2,d3,a2],16 (193) | settings setter |
| fw_key_post | 0x6F1C201F | 0x6F1C2CA7 | I | pair+callers | [d2,a2],**40** (4) | **form**: frame 40 (E-P1 44): `ret [d2,a2],40` at +5 |
| fw_dist | 0x6F1DB901 | 0x6F1DCA65 | V | all four | [],4 (7) | |
| fw_keepalive | 0x6F3B9C79 | 0x6F3E2EEE | V | pair+callers+twin | [],4 (3) | |
| fw_take_ready | 0x6F3CBA53 | 0x6F3F5100 | V | all four | [d2,d3],12 (4) | |
| fw_buf_addr | 0x6F200057 | 0x6F2045D1 | V | all four | [d2,d3],20 (113) | |
| fw_lens_rec | 0x6F1CF5C9 | 0x6F1D07BA | V | all four | [d2],8 (201) | |
| fw_focal_mm | 0x6F1E0022 | 0x6F1E11AA | V | all four | [d2,a2,a3],16 (1) | its `set a0 = 0x601E9910` (lens record) is not mapped: U, not a 2.7 need |
| fw_stepper | 0x6F394534 | 0x6F3BCEBC | V | pair+callers+twin | [d2,d3,a2,a3],92 (35) | menu stepper |
| fw_timer | 0x6F29E528 | 0x6F2AAAD6 | V | all four | [d2],8 (122) | |
| fw_timer_cancel | 0x6F29E549 | 0x6F2AAAF7 | V | all four | [],4 (63) | |
| fw_defer | 0x6F29D48C | 0x6F2A86CF | V | all four | [d2,a2,a3],**28** (18) | **form** (16 in fw_api.toml) |
| fw_file | 0x6F1BC9E7 | 0x6F1BCBCE | I | callers (5/5 paired) | [d2,d3,a2,a3],76 (298) | entry differs (`mov d0,(4,sp)` / `mov a0,(12,sp)`); the E-P2 has no queue constant 0x22660EA5: queue id = u16 cell **0x6F1AC86C** (#131 loader) |
| fw_fn_code | 0x6F361C5E | 0x6F389B3C | V | all four | [d2],8 (16) | |
| fw_lens_drive | 0x6F264409 | 0x6F26C2B1 | I | pair+callers | [],88 (16) | **form** (108); 2nd instruction `add 8,a0` / `add 16,a0`; not a 2.7 need |
| fw_task_create | 0x6F1BBAB0 | **U** | U | | | kernel range 0x6F1BA000-0x6F1BC000 is unpaired and the entry bytes occur nowhere on the E-P2; no 2.7 build calls it |

| fw_api sym / data | E-P1 | E-P2 | Label | Evidence |
|---|---|---|---|---|
| SD_BODY / PEAK_BODY | 0x6F1B300C / 0x6F1B1F35 | same | V | v25 code placed at its E-P1 address (pocket A identical on the E-P2, 0xFF in stock) |
| LV_BACK | 0x6F52FB57 | 0x6F559FFD | V | hook + 9 |
| UPDATE_CHECK_NEXT | 0x6F52072E | 0x6F54DB08 | V | the call of the E-P2 start-up site 0x6F1BB2FB |
| BATT_CHK_EQ1 / BATT_CHK_NE1 | 0x6F1E0FAB / 0x6F1E0FB3 | 0x6F1E2126 / 0x6F1E212E | V | pair+run+twin / pair+twin (#42 capture hook, battcap region E-P2 0x6F1E2120) |
| BATT_MARK_CLASS / BATT_MARK_BACK | 0x6F351CD4 / 0x6F37CFD9 | 0x6F378DFE / 0x6F3A537B | V | pair+callers+twin / pair+run+twin (#42 mark hook, battmark region E-P2 0x6F3A5374) |
| MOV_TIMEOUT | 0x6025D328 | 0x60470930 | V | the hook's replayed operand + 1 twinned reference |
| TAKEFCS_LV / TAKEFCS_MF | 0x601F79AD / 0x601F79A5 | 0x603F85EA / 0x603F85E1 | I | struct 0x603F85E0 + 10 / + 1 (#127 s5.4): live-view agent |
| FACE_OWNER | 0x60266769 | 0x6046D1C5 | V | unique init pattern (#127 s5.6) |
| SHOWN_KIND | 0x6025B909 | 0x6046F5C6 | V | 2/2 twinned references |
| PALETTE | 0x6025D1CC | 0x604707AC | V | 3/3 twinned references (settles section 5.4's U for entry 0; entries at +4n) |
| LV_BUF_IDX | 0x6025D664 | 0x60470E64 | V | 7/7 |
| LENS_PRESENT | 0x601E754E | 0x603E7D06 | V | 33/33 |
| BATT_LEVEL / BATT_CLASS | 0x601F349E / 0x601F34A0 | 0x603F3C62 / 0x603F3C64 | V | 3/3, 3/3 |
| FOCAL_NOW | 0x601F3324 | 0x603F3AE8 | V | 6/6 |
| LENS_REC, KEY_HELD | 0x601E7EA0, 0x601E5CE0 | U | U | no twinned reference; not 2.7 needs (#47, #34) |

`sdk/layout.toml` on the E-P2 (the E-P1 regions 0x6F334200 / 0xAF339E00 are **stock code** on the E-P2):

| Region | E-P1 | E-P2 | Label | Note |
|---|---|---|---|---|
| core (code) | 0x6F334200 +0x1E00 | **0x6F340400 +0x1E00** | V free | #85's claim for the shared C image (README row), 0xFF in E-P2 stock |
| data_a + data_b | 0xAF339E00 +0x60, 0xAF339E90 +0x130 | **0xAF342C00 +0x200** (data_a 0xAF342C00 +0x60, data_b 0xAF342C90 +0x130, canary bytes 0xAF342C5F / 0xAF342C90 / 0xAF342DBF) | V free, I size | #85 claims 0xAF342C00-0xAF342CFF (256 B); the 2.7 image needs 400 B: **the claim grows to 0xAF342C00-0xAF342DFF** (0xFF in stock, inside 0x6F338429-0x6F369000) |
| cold | (core_cold not declared) | 0x6F342200 +0x600 | V free | #85 |
| startup hook | 0x6F1B1A00 +0x20 | 0x6F1B1A00 +0x20 | V | pocket A identical; reached from the start-up site 0x6F1BB2FB (area_base op 3) |
| lvhook | 0x6F52FB4E +9 | **0x6F559FF4 +9** | V | replay `clr d0; mov d0,(8,sp); mov (0x60470930),d0`, entry form `[],12` |
| battcap | 0x6F1E0FA5 +6 | 0x6F1E2120 +6 | I | BATT_CHK_EQ1 - 6; the 6 bytes must be re-read (live-view agent, #136) |
| battmark | 0x6F37CFD2 +7 | 0x6F3A5374 +7 | I | BATT_MARK_BACK - 7 (`call 0x6F378DFE,[],4`); re-read (#136) |
| keep_out | E-P1 builds' data | the E-P2 placements of 0.5 | | |

### 0.3 The menu contract (#89) and the saved rows (#50 / #92) on the E-P2

`menu_map.py`. Code sites: a window of whole E-P1 instructions around the site is located (pair map, unique run, hint) and twinned;
"constants differ" names the instructions whose non-address constant is body-specific. The replay column is the E-P2 bytes a hook
replaces (whole instructions).

| Name (menu.py / rows.ld) | E-P1 | E-P2 | Label | E-P2 instruction(s), bytes | Body difference |
|---|---|---|---|---|---|
| ELEM_CELL / ELEM_COUNT | 0x6F3ECA80 / 84 | **0x6F416C74 / 0x6F416C78** | V | the one aligned word = 0x6F487FF0 followed by 4846 | 4846 elements (E-P1 4708) |
| element pointer table | 0x6F45AA0C | 0x6F487FF0 | V | | |
| EMPTY (unused slot record) | 0x6F45A2F0 | **0x6F4878D4** | V | 63 slots point at it on both bodies | |
| END_IMM (seg A copy end, imm32 at +2) | 0x6F1BB0C1 (imm 0x6F1BB0C3) | **0x6F1BB2D2 (imm 0x6F1BB2D4)** | I (hint + twin; the window ends at the V start-up site) | `fccc7cf74e6f mov 0x6F4EF77C,d0; add -0x6F371000,d0` | OLD_END **0x6F4EF77C**; seg A 0x6F371000-, seg B loads at 0x6F533000 (dest a0 0xAF533000): gap 0x6F4EF77C-0x6F533000 |
| OP52_REF (imm32 at +2) / OP52_COUNT (imm8 at +1) | 0x6F3633D6 / 0x6F3633F2 | **0x6F38B2B4 / 0x6F38B2D0** | V (run+twin) | `mov 0x6F48E678,a0` / `cmp 122,d1` | table 0x6F48E678, still 122 entries |
| ITEMS_REFS (imm32 at +2) | 0x6F365C69 / 0x6F365C97 | **0x6F38DBEC / 0x6F38DC1A** | V | `mov` / `add 0x6F48EEEA,a1` | item -> element table 0x6F48EEEA |
| DESC (screen 5) | 0x6F477924 | **0x6F4A5FD4** | V (the one record pointing at the group list) | n states **130** (129), state table 0x6F49A6B4, row-state list 0x6F49C5A8, list-state list 0x6F49C4E4, word 6 58 (59) | one more state |
| group list / count / STATE_MAP_CELL | 0x6F46EA0C / +36 / 0x6F46EA34 | **0x6F49C4B4 / 0x6F49C4D8 / 0x6F49C4DC** | V | 9 groups; state map 0x6F49C11C | |
| GROUPS A / B / C / D / E / F / G / H / I (ids 2107-2115, same) | 0x6F46E898 / 8D0 / 8E8 / 928 / 960 / 984 / 9B4 / 9DC / 9FC | **0x6F49C340 / 378 / 390 / 3D0 / 408 / 42C / 45C / 484 / 4A4** | V | records {id, items, n, flags} | **Custom D differs**: E-P2 items [2237, 1013, 28, 48, 120, 52, 364, 2174, 429, 400, 158, 82] vs E-P1 [422, 1013, 28, 48, 119, 52, 362, 2174, 427, 149, 398, 157] (12 rows both). A [36, 258, 259, 119, 269, 55, 419]; E [91, 2, 159, 9, 222, 176, 362, 274, 263, 2215]; F [24, 27, 178, 275, 177] |
| hget (info getter entry, 5 B) / GET_BACK | 0x6F34CA1E / 0x6F34CA23 | **0x6F373A3A / 0x6F373A3F** | V | `83 1f 2d 70 17` = `mov d0,d3; exthu d3; mov 6000,d1` | none (same bytes) |
| hset (5 B) / SET_BACK | 0x6F34CA65 / 0x6F34CA6A | **0x6F373A81 / 0x6F373A86** | V | `87 82 1e aa 09` = `mov d1,d3; mov d0,d2; exthu d2; cmp 9,d2` | none |
| hlink (6 B) / LINK_LOOP / BUCKETS | 0x6F39BBE6 / 0x6F39BBB5 / 0x60242AB4 | **0x6F3C490A / 0x6F3C48D9 / 0x604564B8** | V (run+pair+twin) | `fa c9 21 01 c4 cb` = `cmp 289,d1; bcs 0x6F3C48D9`, then `retf [d2,a2,a3],12` | **289 value records** (E-P1 275): rows_link's `cmp 275` becomes `cmp 289` |
| hwga / WGA_BACK | 0x6F39AFB8 / BD | **0x6F3C3CDC / 0x6F3C3CE1** | I (pair+twin; the run has 2 hits, A and B) | `08 1c a8 c0 13` then `cmp 451,d0`; table A 0x60455498 | **ids 0-451** (E-P1 0-430) |
| hwsa / WSA_BACK | 0x6F39AF50 / 55 | **0x6F3C3C74 / 0x6F3C3C79** | I (as above; getter and setter A read the same table 0x60455498) | `1c a0 00 c0 13` | ids 0-451 |
| hwgb / WGB_BACK | 0x6F39B089 / 8E | **0x6F3C3DAD / 0x6F3C3DB2** | I (table B 0x60455CA8 in both) | `08 1c a8 c0 13` | ids 0-451 |
| hwsb / WSB_BACK | 0x6F39B021 / 26 | **0x6F3C3D45 / 0x6F3C3D4A** | I | `1c a0 00 c0 13` | ids 0-451 |
| hfa (7 B) / FA_LOOP / table A 4000-part | 0x6F39ADCF / B6 / 0x602422AC | **0x6F3C3AF3 / 0x6F3C3ADA / 0x60455C58** | V | `af 14 c0 e5 df c0 0c` = `cmp 20,d3; blt; ret [d2,d3],12` | none |
| hfb (7 B) / FB_LOOP / table B 4000-part | 0x6F39AE4D / 34 / 0x60242A64 | **0x6F3C3B71 / 0x6F3C3B58 / 0x60456468** | V | same bytes; the loop calls 0x6F373CE2 (E-P1 0x6F34CCC6) | none |
| tag 0x85D4 default record | 0x6F2D4E24 | **0x6F2E1F2C** | V | count 5000 | none |
| 0x85D4 slot geometry | slot * 862 + bank * 431 + id, ids 0-430 | **slot * 904 + bank * 452 + id, ids 0-451** | V (three slot functions twinned: 0x6F373C03, 0x6F373C37, 0x6F373C6B) | | stock uses indices 0-**4519** (E-P1 0-4309): **4520-4999 spare** (480). The #50 slots 4928-4935 and the #92 store 4936-4999 stay outside stock's range (V); the other E-P2 references to the tag (aligned literals 0x6F373C0C, 0x6F373C50, 0x6F3A1014, 0x6F3B7CB8, 0x6F3B7CF8) are I (the same debug-dump pattern as on the E-P1) |
| info ids 7040-7047 | free | **free** | V | no real instruction with an immediate 7040-7047 in E-P2 block 0 (sync-checked decode; the same check gives none on the E-P1) | |

What the E-P2 port of `menu.py` / `build_rows.py` / `rows.S` changes (a per-body constant set, nothing else):
- `rows.S`: `cmp 275,d1` -> `cmp 289,d1`; `BUCKETS` 0x604564B8; `PRM_GET` 0x6F1C1124, `PRM_SET` 0x6F1C1171, `INFO_GET` 0x6F373A3A and the
  rows.ld addresses above; the working tables' stock range check is 0-451, our 7040-7047 test is unchanged; `fill` calls the info getter
  0x6F373A3A with `[d2,d3],12` (same form).
- `menu.py`: the constants above; **element ids >= 4846 are new on the E-P2** (E-P1 4708): the ALLOC table moves up by 138 (canary 4846,
  #28 4847-4877, #27 4878-4917, rows 4918-4955, ID_LIMIT 4956; #136 uses 4918-4952) - D3 of section 11; `TABLE_SLOTS` 5120 still covers it.
- **The #89 claim on the E-P2: 0x6F4F0000-0x6F4F7FFF (32 KB, 0xFF in stock, V; #136 needs up to 0x6F4F742C), NEW_END 0x6F4F8000** (seg A end raised from 0x6F4EF77C;
  inside the seg A / seg B gap, which ends at 0x6F533000). Whether the gap RAM survives the raised copy is a camera question on the E-P2
  (the E-P1 answer came from e-p1-v27-probe1): the #89 stage-0 canary (element 4846 = clone of the PEAKING row, its item pair pointing to it)
  is the camera step, after an emulator start-up run.
- Custom D on the E-P2 already holds 12 rows of other items (2237 first, 82 last): FILM NAME / BATTERY % go after item 82.
- Model row: BULB FOCUSING is item **269** on the E-P2 (E-P1 267); its five elements and label are re-read by the E-P2 builder (element
  alignment + record kind check), not copied.

### 0.4 Id maps the porter provides (V unless marked; `port_ep2.py`)

| Space | Rule | Examples |
|---|---|---|
| settings / info ids | by prm tag (`setting`) | 71, 35, 65 same; 168 -> 169, 174 -> 175, 264 -> 266, 265 -> 267, 387 -> 389, 391 -> 393, 396 -> 398, 399 -> 401, 429 -> 431, 430 -> 432 |
| item ids < 1000 | = info id; virtual items (2020, 2098-2100, 2107-2115, 2129, 2174, 2204, 2215) the same numbers | |
| Fn values | renumbered with the items | 162 -> 163, 129 -> 130, 121 -> 122, 178 -> 179, 246 -> 247, 362 -> 364, 418 -> 420, 150 -> 151 (key only) |
| English texts | difflib alignment, accepted only on equal strings (`text`) | 58-63 -> 59-64, 350 -> 360, 368 -> 380, 396 -> 408, 534 -> 549 |
| text GUI ids | text + 58 (E-P1 + 56); class bounds E-P2 89-748 (E-P1 87-729), id-class function 0x6F555FB3 | |
| image GUI ids | **renumbered**: by decoded pixels of both sizes (`image`); E-P2 images 749-1480, table 0xAFCA7A94 (block 1 0x23774), load base 0xAFC84320 on both | 1172-1179 -> 1114-1121, 1389 -> 1286, 1348-1353 -> 1247-1252, 1033 -> 994, 1090 -> 1048, 730 -> 749 (blank); the E-P1 picture-mode icons 952-972 have no twin (redrawn on the E-P2) |
| element ids | difflib alignment of the id-ordered tables, same kind and size (`element`), list pointers by the records that hold them (`elem_ptr`) | 593-601 -> 595-603, 711 / 712 -> 713 / 714, 1539 -> 1536, 2773 same, 4645 / 4648 -> 4779 / 4782, 363 same |
| Live Control | E-P1 descriptor 39 -> E-P2 descriptors **41** (PICTURE MODE first) and **42** (the E-P1 list), descriptor base 0x6F4A5F5C, 24 B each (#133) | |

### 0.5 Placement of the E-P2 2.7 build (all 0xFF in E-P2 stock; `port_ep2.check_free` checks every byte and every stock reference)

| E-P2 range | Content | Owner |
|---|---|---|
| 0x6F1B1A00-0x6F1B3FFF | start-up stub, overlay / peaking stubs (parked layout), route A 0x6F1B2200, SD loader 0x6F1B3000-0x6F1B3B00 | #131 / live view |
| 0x6F1B4210-0x6F1B61FF | IS 0x6F1B4800-0x6F1B48FF, Fn R / H / SK 0x6F1B4900-0x6F1B4993 (flag 0xAF1B4AA0), aspect stubs 0x6F1B4B00-0x6F1B4BCA, sa_body 0x6F1B5F00- | #128 / #133 / #134 / live view |
| 0x6F338500-0x6F33AC8F | peaking / zebra / screen aids data (parked layout) | live view (#129 #130) |
| 0x6F33B100-0x6F33BB1F, 0x6F33C300-0x6F33C48F, **0x6F33C500-0x6F33C6FF**, 0x6F33E000-0x6F33E8C3 | route A menu data, per-slot stub + descriptor (D2), **vignette module (324 B)**, burst block | #131 |
| 0x6F33DD00-0x6F33DD97, 0x6F33DDA0-0x6F33DF33 | EXIF stub; aspect strip, rect copy 0x6F33DE60, lists 0x6F33DEC0 | #132 / #134 |
| 0x6F340400-0x6F3427FF, RAM 0xAF342C00-0xAF342DFF | shared C image (core 0x6F340400 +0x1E00, cold 0x6F342200), data_a / data_b | #85 / live view (#136) |
| 0x6F342800-0x6F342BFF | #50 rows `.text` (<= 0x300) and `.data` (<= 0x100, at 0xAF342B00) | live view (#136) |
| 0x6F343000-0x6F343FFF | Fn data, one-row Live Control, film-look list copies, GATE' / BODY, key function | #133 |
| 0x6F344000-0x6F3444E3 | the six new aspect pictures + records | #134 |
| 0x6F354600-0x6F354DFF, state 0xAF354E10-0xAF354E1F; 0x6F363B00-0x6F363BFF | marks body `sa_body`; fdmf2 | live view (#129 #130; #135) |
| 0x6F359600-0x6F35B5FF | menu state table (142 states), small lists | live view (#136) |
| 0x6F4F0000-0x6F4F7FFF (seg A end raised to 0x6F4F8000) | #89 menu-contract tables | live view (#136) |

Element ids taken by this stack on the E-P2: 595-598, 602, 603 (Fn), 1238-1241, 538, 539 (film value texts), and the #89 range from 4846.
Fn values taken: 175 (PICTURE MODE), 398 (IMAGE ASPECT).

### 0.6 Per-issue builds, porter checks and tests

The [combined beta and rebuild commands](issue-136-e-p2-sdk-port.md#builds-reproduce-and-rebuild) cover the
released 542 operations. The aspect and Fn hashes below include the 26 December Live Control corrections.

| Build (areas) | Ops | Image sha256 | Spec |
|---|---|---|---|
| area_base,area_is | 8 | fda7b6a4...4fa6ca7 | #128 |
| area_base,area_film,area_filmhook | 119 | 1a6bc2f5...5b6e5fd2 | #131 (film looks **with** the vignette) |
| area_base,area_film,area_filmhook,area_exif | 121 | 2e80fb49...ce2f645d | #132 |
| area_base,area_aspect | 238 | 04444a5f...e689f12 | #134 |
| area_base,area_is,area_film,area_exif,area_aspect | 357 | 34b7bb4f...82d46cb5 | combined core (no SDK, no Fn) |
| area_base,area_film,area_filmhook,area_fn | 164 | 946ff21c...a1b4d6f | #133 |
| area_sa, SDK image, #89 / #50 rows | | | live-view agent (#129 #130 #135 #136) |

**`area_film` calls `area_vig`:** never name `area_vig` in `--areas` (the porter refuses the ops as ported twice).

`research_notes/E-P2 port/test_port_ep2.py`: 56 tests pass (heavy.sh, about 3 min), the per-issue builds pinned by sha256. Coverage
(branch): `port_ep2.py` 86 %, `sdk_map.py` 97 %, `menu_map.py` 91 %, `area_aspect.py` 87 %, `area_film.py` 89 %, `area_vig.py` 100 %, `area_base.py` 100 %,
`fn_facts.py` 94 %. CRAP (`crap.py`, threshold 30): no function over 30; highest `setup_maps` 29.5, `xwords` 25.5, `route_a_menu` 22.4
(`reloc` was 37.9 at complexity 35 and is now split into four helpers). Mutation testing not run: owner decision (2026-12-23).

**Corrected 2026-12-24.** Six RAM addresses in 0.3 and 0.7 (and #134 s2.3) had been converted from decimal by hand and were wrong: the live-view
picture-top cell (0x60470A36 -> 0x60470836, found by the live-view agent; its neighbour 0x60470A30 -> 0x60470830) and the menu working tables
(A 0x60455498, B 0x60455CA8; E-P1 4000-parts 0x602422AC, 0x60242A64). No script, porter rule or op held any of them, so no build changed. Every 0x60 /
0x61 / 0x63 / 0xA0 / 0xA1 / 0xA3 address in this section and in the #128, #131-#134 specs was then searched for in both stock images; the only
ones not found as a word are struct offsets (TAKEFCS_MF), the cached alias 0x61E2D260 (computed at run time) and `LENS_REC` (U).

### 0.7 For the E-P2 live-view agent (#129 #130 #135 #136)

- The SDK `.lvhook` on the E-P2 (0x6F559FF4) must call **SD_BODY 0x6F1B300C** (the film looks' SD loader; in a film-only build
  `area_filmhook` does it) and replay `clr d0; mov d0,(8,sp); mov (0x60470930),d0` before 0x6F559FFD.
- Crop-border peaking (#163) on the E-P2 reads the rect copy **0x6F33DE60** (records {code,w,h,x,y}) and the RAM cell **0x60470836**
  (u16; E-P1 0x6025D25A, record offset 8; V: both stock writers, 0x6F55D260 and 0x6F55D3F9, name it); details in `issue-134-e-p2-aspect.md` 2.3.
- The Fn release hook 0x6F3E0CC5 and OK handler 0x6F3F044D are #133's; a clean-view Fn value (#51) must fall through R, as on the E-P1.
- `fw_api` forms that differ on the E-P2 (0.2): plane clear frame 28, key post frame 40, defer frame 28, display_lcd `[d2],16`.

Static research only. Nothing built, flashed or committed. Labels: **V** read from the bytes (address given) or two agreeing methods, **I** inferred (one method), **U** needs a camera measurement or a decision.
Issue: https://github.com/Ilia/pen-ep-mods/issues/127 (unblocks #125, #128-#137). Base: stock E-P1 fw 1.4 (E068, block 0 base 0x6F191420) and stock E-P2 fw 1.3 (E070, block 0 base 0x6F181420). Block-0 offset = address - base.
Scratch and raw output: `/private/tmp/claude-501/-Users-ilia-Source-shuttertime-marketing/5869423d-1ecb-4f20-98bf-3f8149e0a18a/scratchpad/research/127/`.
The deliverable of the research is in the repo: `research_notes/E-P2 address table/` (`table.json`, `gen_table.py`, `addrmap.py`, `pairmap.mjs`, `crap.py`, `test_gen_table.py`). The table is a host-side research artefact. It is **not** read by `tools/make.py` yet (see D1).

## 1. Goal and acceptance criteria

- FR1: a machine-readable table that maps every stock address, data cell, setting id, tag, menu element and hook site used by the E-P1 2.6 build (`builds/e-p1-v26.json`, 406 ops, 82 of them new code) to the E-P2, each row with method(s) and confidence V / I / U, plus the list of what does not map.
- FR2: the live-view hook question is answered (section 4).
- FR3: the 2.8 order is fixed: stabiliser / IS, film looks + SD loader + Picture Mode list, film name in EXIF, peaking / zebra, aspect, face detect, Fn (section 8).
- FR4: free space on the E-P2 is recorded per body with sub-ranges and size budgets that do not clash with other specs (section 6).
- AT1: `python3 -I "research_notes/E-P2 address table/gen_table.py"` regenerates `table.json` from the two stock images (about 2.5 min; needs `build/xmap-e068-e070.i32` from `pairmap.mjs`, about 35 s).
- AT2: the table's own tests pass, mutation score and CRAP are reported (section 9).
- AT3: no E-P1 file or build changes. `e-p1-v26*.json` and its pinned sha256 stay as they are.
- Non-goals: any feature port, any build spec, flashing, changing `tools/make.py`.

## 2. What exists (reuse, do not re-derive)

| Fact | Where | Label |
|---|---|---|
| Both stock files unpack with `tools/oe.py`; block 0 is 5,373,888 B on both; `tools/make.py apply(stock, ops)` returns the patched image and the edit map | `tools/` | V |
| Pair map of the two images (1,403,697 instruction starts) | `research_notes/E-P2 address table/pairmap.mjs` -> `build/xmap-e068-e070.i32` (git-ignored) | V |
| About 35 E-P2 addresses already verified | `research_notes/E-P1 E-P2 fovea port/README.md` | V |
| Spec #85 describes the five mapping methods and E-P2 free space | `docs/specs/issue-85-body-adapters.md` | V |
| E-P1 2.6 build and its parts (fl08, sa-both2, ar6bx, fdmf2, artmenu2, v25 ops) | `builds/e-p1-v26.json` | V |

## 3. Method and results

Methods used by `gen_table.py` (each row lists the ones that agreed): **pair** (instruction pair map), **call** (map the callee, then the caller between paired neighbours, matching the `d0` immediate), **run** (masked instruction run between paired neighbours), **anchor** (unique 24-byte windows give a piecewise-constant delta), **fuzzy** (best local delta with address words masked), **pointer** (translate neighbouring address words, find the holder), **data-vote** (cells by their referencing instructions), **call-vote** and **tag-table** (setting ids), **pointer-xlate + table-holder** and **record-scan** (menu elements), **content / delta** (block 1 text).
Rule: **V** = two methods agree or an exact masked match; **I** = one method; a single paired reference vote is only I; **U** = not found or ambiguous.

### 3.1 Coverage (rows of `table.json`, 464 rows; mapped = V + I)

| Area (2.8 order) | Rows | V | I | U | Mapped |
|---|---|---|---|---|---|
| stabiliser / IS | 9 | 8 | 1 | 0 | 9 |
| film looks + SD loader + Picture Mode list | 114 | 61 | 22 | 31 | 83 |
| film name in EXIF | 2 | 2 | 0 | 0 | 2 |
| peaking / zebra | 92 | 33 | 35 | 24 | 68 |
| aspect | 173 | 120 | 32 | 21 | 152 |
| face detect | 11 | 10 | 0 | 1 | 10 |
| Fn | 59 | 30 | 20 | 9 | 50 |
| version marker | 4 | 3 | 1 | 0 | 4 |
| **Total** | **464** | **267** | **111** | **86** | **378** |

Row kinds: 308 patch sites, 69 referenced stock addresses and cells, 50 menu elements, 16 block-1 text sites, 11 setting ids, 10 prm tags. The `unmapped` list in the file has the 86 U rows.

### 3.2 Id spaces (V unless marked)

| Space | E-P1 -> E-P2 | Evidence |
|---|---|---|
| Setting ids | 30, 35, 36, 71 unchanged; 174 -> 175 (PICTURE MODE), 264 -> 266, 265 -> 267, 362 -> 364, 399 -> 401, 429 -> 431 (IS). 30, 264, 399, 429 are I (tag table only) | getter 0x6F34CA1E -> 0x6F373A3A call votes + tag table 0x6F3E4850 -> 0x6F40E774 |
| Setting 2107 | **U**: virtual tag 0x2000005, no E-P2 counterpart found | |
| prm tags (for example 0x80CA, 0xC10A, 0xA03A, 0xC011) | equal on both bodies | same id in both info -> tag tables |
| Element ids (pointer table 0x6F45AA0C -> 0x6F487FF0) | 587 -> 589, 764 -> 767, 721 -> 724, 1539 -> 1536, 2144 -> 2141, 2557 -> 2555, 2773 -> 2773, 3203 -> 3276, 3312 -> 3385, 4586 -> 4722, 4703 -> 4839 | record translated, holder slot found; record-scan for the rest |
| Free element slots | **do not map**: the E-P1 build uses dormant slots (536, 537, 1239-1244, 4003). On the E-P2 63 slots share one empty record, so ids must be re-picked after checking every table that uses an id (rule from the README) | U |
| Text table, block 1 (E-P1 0x21F910 / E-P2 0x2CAC38) | anchored on text 105 " FACE DETECT"; pointer constants 0xAFC6D2BC -> 0xAFBF1DDA; strings tail-share | V |
| Value records (20 B: 0x008000 + setting id, list ptr, display ptr, size, 0x600) | id 174 record 0x6F4A4328 -> 0x6F4D4954 (setting 175); id 71 0x6F4A4800 -> 0x6F4D4E40 | V |

## 4. Live-view hook (resolved, V bytes, I behaviour)

- E-P1 hook 0x6F52FB4E (in use since v23) maps to **E-P2 0x6F559FF4**. Evidence: the E-P2 task loop at 0x6F559EAD matches the E-P1 loop 0x6F52F9A3; the pair map's candidate 0x6F55A037 is the dispatcher receive tail (= E-P1 0x6F52FBA6), a false pairing; the fovea-port README reached the same address independently (two methods: V).
- Replayed instructions (9 bytes, whole instructions): `clr d0; mov d0,(8,sp); mov (0x60470930),d0`; resume at 0x6F559FFD; entered by `call ...,[],12` (E-P1: `[a2],12`). The timeout cell is 0x60470930 (not 0x6025D328). Live-view gate constant 30000 sits in handler 0x6F55A126. Units: U on camera.
- No direct branch into the 9 bytes was found (I; a camera canary is the test).

## 5. Findings per area (what the 2.8 specs need first)

### 5.1 Stabiliser / IS (9 of 9 mapped)
| Item | E-P1 | E-P2 | Label |
|---|---|---|---|
| bc_init | 0x6F1E5948 | 0x6F1E69D3 (one caller each; call at 0x6F1BB118, rel32 site 0x6F1BAF04 -> 0x6F1BB119) | V |
| type cell | 0x60191E2C | 0x60391EC8 | V |
| IS setting | 429 | 431 | I |
| blink mask wrapper | 0x6F350C34 | 0x6F377CC2 (calls 0x6F1E7129) | V |
| isStab | | 0x6F1E7226 | I |
| start-up call site | 0x6F1BB0EA | 0x6F1BB2FB (callee 0x6F52072E -> 0x6F54DB08, I; bodies differ, so the stub must replay `call 0x6F54DB08`) | V site, I callee |

### 5.2 Film looks, SD loader, Picture Mode list (83 of 114)
- Mapped: getter / setter and prm ids, PICTURE MODE setting 174 -> 175 and its value record (V), the text table (V), EXIF serializer 0x6F567151 -> 0x6F59364C (V, fovea-port), overlay plane draw 0x6F52F2C5 -> 0x6F5594CB (body V, **frame 28 not 68**), plane show 0x6F520F17 -> 0x6F54E2EF (V shape).
- **Not mapped (31)**: vignette sites A, B, C, D, U1, U2, P (0x6F56EB80, 0x6F57212E, 0x6F5725BD, 0x6F576647, 0x6F3D2650, 0x6F3DFB16, 0x6F56F8C2) because the E-P2 bodies differ; the ART live-view jump table entries 0x6F595AA8 / 0x6F595ACC; route A getter call 0x6F1FEE3E; the PICTURE MODE pop-up 0x6F45AFB8; free element slots (see 3.2); jump-back points and stub refs 0x6F56EBA5, 0x6F56F89F, 0x6F56F8CA, 0x6F56F8E6, 0x6F56F95A, 0x6F56F9FD.

### 5.3 Film name in EXIF (2 of 2)
EXIF serializer 0x6F567151 -> 0x6F59364C, entry `43 0c 2c 49 49`, 4 callers (V). EXIF tag table rows are in the fovea-port README (I for the E-P2 record offsets).

### 5.4 Peaking / zebra (68 of 92)
- TakeFcs struct pointer cell 0x601F79A0 -> 0x603F85DC (V); struct base 0x601F79A4 -> 0x603F85E0; MF copy 0x601F79A5 -> 0x603F85E1 (I); live-view flag 0x601F79AD -> 0x603F85EA (I, +10 on the E-P2 instead of +9).
- Palette cells 0x6025D1D4-D6 / D8-DA: **U** (neighbour 0x6025D1D0 -> 0x604707B0, delta inconsistent).
- **Not mapped (24)**: stage-B menu rows (screen 5 state tables 0x6F477924 / 930 / 934, free elements 1239 / 1240), op-52 table of setting 399 (0x6F4614C4 / C8), default 0x6F49E9E4, grey-condition records 0x6F3E8368 / 0x6F3E8584 / 0x6F3E85D8, Custom Menu variant 0x6F3E1FBB, setting 2107.

### 5.5 Aspect (152 of 173)
Not mapped (21): crop chains 0x6F56ECC8 / ECF4 / F02B / F9C9, class list 0x6F5767E6, crop box 0x6F5AD8FC / FD, AF and face area rows (0x6F5AD364, 0x6F5AD384, 0x6F5AD47C, 0x6F5AD4AC, 0x6F5AD4BC), LV jump tables 0x6F595AF8 / 0x6F595B48, LV chain 0x6F5323A8, `mov 0x6F595288` 0x6F532CB9, icon list 0x6F4054A6 / AE. These sit in seg B code whose bodies differ; each needs a disassembly pass on the E-P2, not a table lookup.

### 5.6 Face detect (10 of 11)
Face task cells 0x60266768 / 0x60266769 -> 0x6046D1C4 / 0x6046D1C5 (V, unique init pattern E-P1 0x6F56B6CF / E-P2 0x6F54C0BD). fdmf2 grey-rule slot 16 0x6F3E77C0 -> 0x6F411790 holding the translated getter 0x6F35DB34 -> 0x6F3855D7 (V). Not mapped: setting 2107.

### 5.7 Fn (50 of 59)
Mapped: the Fn function table 0x6F3E94B0 -> 0x6F413594 (values renumbered: 162, 246, 129 become 163, 247, 130) and key to function code 0x6F361C5E -> 0x6F389B3C are V in #85 (their rows are not separate lines of `table.json`). Not mapped (9): element 4648 list 0x6F458DC4 / DCC, element 4003 0x6F45E898, class-5 pre-draw 0x6F3B8605 (rc4 experiment), refs 0x6F3C6DC7, 0x6F4772A4, 0x6F4775BC, 0x6F4775F0, free element 4003.

## 6. Free space on the E-P2 and clashes (V static; recorded per body)

Read every file in `docs/specs/` and README "Claimed free space" first. **E-P1 claims are E-P1 addresses**; the E-P2 is a separate image.

### 6.1 E-P2 all-0xFF runs (V)
| Range | Size | Note |
|---|---|---|
| 0x6F1ACD04-0x6F1BA000 | 54,012 B | in the reset-copied kernel range. #85 says clean gaps 0x6F1B136A-0x6F1B38E2 and 0x6F1B3A5B-0x6F1B832F; decoded references at 0x6F1B38E3 and 0x6F1B3A57 are unchecked (I) |
| 0x6F338429-0x6F369000 | 199,639 B | clean; #85 claims 0x6F340400-0x6F3427FF inside it |
| 0x6F36EED8-0x6F371000 | 8,488 B | near the end of the copy range |
| 0x6F4EF77F-0x6F533000 | 276,609 B | **not copied** (copy size would need raising) |
| 0x6F18B69B-0x6F190000 | 14,725 B | below the copy range, **not usable** |

E-P1 for comparison (own image): 0x6F19B704 (14,620 B), 0x6F1B19EF-0x6F1BA000 (34,321 B), 0x6F32E3B2 (80,974 B), 0x6F346660 (14,752 B), 0x6F4BE853, ...

### 6.2 What E-P1 2.6 uses (new code 22,470 B in 82 ops)
| Area | Bytes |
|---|---|
| peaking / zebra | 11,687 |
| film looks | 7,778 |
| Fn | 2,219 |
| aspect | 458 |
| film name EXIF | 152 |
| stabiliser | 89 |
| face detect | 69 |
| version marker | 18 |

E-P1 regions: pocket A 0x6F1B1A00-0x6F1B6131 (about 5,200 B) and pocket B 0x6F32E3B2-0x6F33BF8C (about 17,270 B, including the identical-address blocks 0x6F33A000-0x6F33A28A and 0x6F33B800-0x6F33BF8C).

### 6.3 Proposed E-P2 layout for `e-p2-v28-*` (size budgets are hard limits)
Pocket A keeps the E-P1 addresses (so stubs port unchanged), inside the clean gaps:
| Sub-range | Budget | Content | Used on E-P1 |
|---|---|---|---|
| 0x6F1B1A00-0x6F1B1DFF | 1,024 B | version + overlay / zebra stubs | 748 |
| 0x6F1B1F00-0x6F1B20FF | 512 B | stubs | 400 |
| 0x6F1B2200-0x6F1B22FF | 256 B | stubs | 102 |
| 0x6F1B3000-0x6F1B37FF | 2,048 B | SD loader | 1,075 |
| 0x6F1B3800-0x6F1B38DF | 224 B | stubs, **must end before 0x6F1B38E3** | 112 |
| 0x6F1B4800-0x6F1B48FF | 256 B | stabiliser | 89 |
| 0x6F1B4900-0x6F1B49FF | 256 B | Fn | 148 |
| 0x6F1B4B00-0x6F1B4B7F | 128 B | aspect | 76 |
| 0x6F1B5F00-0x6F1B61FF | 768 B | sa_body | 561 |

Pocket B is E-P2 only (the E-P1 pocket 0x6F32E3B2 is stock on the E-P2), contiguous from 0x6F338500 and ending below #85's claim:
| Sub-range | Budget | Content | Used |
|---|---|---|---|
| 0x6F338500-0x6F33B0FF | 11,264 B | peaking / zebra pocket-B code | 9,996 |
| 0x6F33B100-0x6F33C6FF | 5,632 B | film look lists | 4,600 |
| 0x6F33C700-0x6F33D2FF | 3,072 B | Fn | 2,071 |
| 0x6F33D300-0x6F33DCFF | 2,560 B | relocated ops 70 / 83 and the 0x6F1B3930 / 0x6F1B3A00 stubs | 1,889 |
| 0x6F33DD00-0x6F33DFFF | 768 B | film name EXIF 152 + aspect 382 + face detect 69 | 603 |

Headroom 0x6F33E000-0x6F3403FF stays free. #85 keeps 0x6F340400-0x6F3427FF and RAM 0xAF342C00-0xAF342CFF. All of this is I until the bytes of each range are re-read at build time (`expect` = 0xFF for every byte).

### 6.4 Clashes with other specs
| Clash | Detail | Proposal |
|---|---|---|
| #85 claims E-P2 0x6F1B4000-0x6F1B41FF (512 B) | overlaps E-P1 2.6 op 70 (0x6F1B4000-0x6F1B4073, 115 B) and op 83 (slot descriptor 0x6F1B4100-0x6F1B4208, 264 B) | #127 relocates ops 70 / 83 to 0x6F33D300 (B4); or #85 moves its stubs (decide, D2) |
| Pocket-A stubs 0x6F1B3930-0x6F1B3986 (84 B) and 0x6F1B3A00-0x6F1B3F92 (1,426 B) straddle #85's decoded-reference spots 0x6F1B38E3 and 0x6F1B3A57 | | relocate both (1,889 B) to B4 |
| #85 pocket A range 0x6F1B0AD0-0x6F1B832F is narrower than the real all-FF run | | use the real run, keep #85's gaps clean |
| README line 86: hook 0x6F52FB4E has no accepted E-P2 counterpart | resolved: 0x6F559FF4 | update the README when the spec is committed |
| Many E-P1 specs claim pocket-A addresses (#119 0x6F1B3000-0x37FF and buffer 0x6F1B7000-0x7FFF, #25 0x6F1B2300-0x25FF, #27, #90 0x6F1B2C00-0x2FFF, #98-#101 0x6F1B6D00-0x9FFF) | an E-P2 port of those specs would sit at identical addresses | any later E-P2 spec must pick from the sub-ranges above or from B, not claim pocket A freely |

## 7. Patch sites and data formats

The patch sites are the 308 `patch` rows and 82 new-code ops in `table.json` (`rows[].kind == "patch"`, `new_code[]`). Row fields: `e_p1`, `e_p2`, `methods[]`, `conf`, `op`, `area`, `note`, plus `cascade_e_p2` when a curated finding overrides the cascade.
- Build spec name: `e-p2-v28-<short>` per feature spec (new, never modify an existing one). #127 itself produces **no** build spec.
- Curated rows (hand-checked, named in `gen_table.py`): live-view hook 0x6F52FB4E -> 0x6F559FF4; IBIS rel32 0x6F1BAF04 -> 0x6F1BB119; start-up site 0x6F1BB0EA -> 0x6F1BB2FB; callee 0x6F52072E -> 0x6F54DB08 (I); cells 0x60266768 / 9, 0x601F79A5, 0x601F79AD; overlay 0x6F520F17 / 0x6F52F2C5 (fovea-port).
- Rule for consumers: only rows with `conf` V are used without a camera check; I rows need the check list in section 8; U rows are blockers, not guesses.

## 8. 2.8 priority order and what each step needs

| # | Area | Needs first | Mapped | Open before build |
|---|---|---|---|---|
| 1 | stabiliser / IS | rows 5.1 | 9 / 9 | callee 0x6F54DB08 (I); camera: IS icon + shake behaviour |
| 2 | film looks + SD loader + Picture Mode list | text table, setting 175, value record, EXIF plane | 83 / 114 | vignette sites (7), pop-up element, free-element re-pick |
| 3 | film name EXIF | serializer 0x6F59364C | 2 / 2 | EXIF tag offsets on E-P2 (I) |
| 4 | peaking / zebra | TakeFcs cells, palette cells | 68 / 92 | palette cells (U), menu stage-B rows, grey records |
| 5 | aspect | crop chains, LV tables | 152 / 173 | seg B disassembly of 21 sites |
| 6 | face detect | task cells, grey slot | 10 / 11 | setting 2107 |
| 7 | Fn | function table, key code | 50 / 59 | element 4648 / 4003 re-pick |

## 9. Tests, mutation and CRAP (real numbers from the final run)

- `test_gen_table.py`: 181 tests (the stock-E068 test skips when the stock image is not unpacked) on synthetic MN10300 images (fake mapper decision tables, exact-row checks for each mapper, assembly wiring, edge-address fixtures for every comparison and range in `addrmap.py` / `gen_table.py`) plus table.json invariants (skip when the file is missing).
- Run: `uv run --no-project --python cpython-3.12-macos-aarch64-none --with pytest pytest "research_notes/E-P2 address table"`.
- Coverage (line): addrmap.py 99 %, gen_table.py 99 %, crap.py 79 % (its CLI main is not run).
- CRAP (threshold 30): no function above 30. Highest: `map_ref` **27.0** (complexity 27, 100 % covered; under the line but **split it before adding any branch**), `site_call` 16.0, `site_candidates` 14.0, `elem_site` 13.0. `map_patch_site` (was 29.0) is split into `site_candidates` (the cascade, 14.0), `site_conf` (the V/I/U grade, 11.0) and `map_patch_site` (6.0); output is unchanged (181 tests, table.json untouched).
- Mutation (mutmut 3.10, files `addrmap.py`, `gen_table.py`, `crap.py`, run on a scratch copy outside the repo with `build/`, `firmware/`, `tools/`, `builds/` symlinked in so no test skips; arm64 Python 3.12, the x64 build has no libcst wheel): **3,594 mutants, 3,492 killed + 19 timeouts, 83 survived = 97.7 %**, above the 95 % target of the #85 tools. Before: the same run on the 112-test suite and the unsplit code was 3,576 mutants, 3,162 killed + 20 timeouts, 394 survived = 89.0 % (the 88.6 % figure of the first run). The 311 survivors that went were the comparison / range-edge mutants (`<` vs `<=`, `range(... + 1)`, default arguments, `max(0, ...)` bounds), the cosmetic label / note / key mutants (now exact-row tests) and the build_table / main wiring.
- All 83 survivors are equivalent (no test can tell them from the original), in groups:
  - 17 case-insensitive APFS paths or a redundant import path: `build_table` x14 (`BUILDS/E-P1-V26.JSON`, `BUILD/...`, `oly_e_...`, `B0.BIN`, `B1.BIN`, and its own `sys.path.insert(0, tools)`, which `apply_block0` repeats and has its own test for), `apply_block0` x2 (`TOOLS`, `FIRMWARE`), `main` x1 (`TABLE.JSON`).
  - 2 `json.dumps(..., default=hex)` in `main` (`None` / removed): the table holds only ints, strings and lists, so `default` is never called.
  - 4 `lis` (`[+1]`, `[-2]`, `else -2` x2): `-1` and `-2` both end the chain walk, and `prev[i]` is overwritten before it is read.
  - 10 `most_common(...)` size variants whose `[0]` / `[1]` element is the same: `info_votes` x4, `shared_record` x2, `map_func` x2, `site_by_pointer` x2.
  - 2 `map_func`: `cand[t] = 3` on a fresh `Counter` equals `+= 3`, and `rstrip("XX+XX")` strips the same `+` from `pair+` (the strings never contain `X`).
  - 2 float thresholds, `sc - sc2 > 0.1` (`site_candidates`) and `top[0][0] - top[1][0] > 0.1` (`map_element`): the difference of two ratios is never exactly `0.1` in double precision (checked for every denominator 5..64).
  - 2 `map_patch_site` `"call"` tie-break label: dict order already puts `call` ahead of every method it could tie with, and `pair` has its own key.
  - 7 `elem_site` `"63 slots"` / `"note"` label and default variants: the note of a shared record always contains `shared record`, which the second operand tests.
  - 7 `record_site`: `reach` 17 and `reach + 2` give the same 4-byte steps, `(a1 + k) % 4` equals `(a1 - k) % 4` since `k % 4 == 0`, `else 1` reads as no id word (`1 >> 12 == 0`), `<i` since the id word is below `2**31`, `rfind` / `j + 2` since only the number of hits matters.
  - 6 default-string and codec variants: `code_refs` x2 (`t` is never empty), `note_ids` x1 (`"XXXX"` matches no id pattern), `text_strings` x2 (`UTF-16-LE` is the same codec; a 97-byte slice cannot add a char because the loop needs two bytes), `align` x1 (`autojunk=None` is falsy, same as `False`).
  - 24 window / bound arithmetic that cannot change the result: `vote_data` `0 <= o2` x2 (o2 is at least the prefix length), `Anchors` `range(len(c2) + w)` (truncated windows never match a full one), `insn_start` x3 (no AM33 instruction is 8 bytes or longer; the stop address does not move the first instruction), `site_pair` `or True` (a paired start always has a target), `xlate_ptr` explicit default, `referrers` `lo = 1` (`max(0, lo - base)`), `site_by_pointer` signed pack (top byte is 0x6F), `masked_equal` x3 (window `+ 9`, mask value `2`, `pos > n`), `site_call` `>= 1` (one candidate stays one), `operand_diffs` and `d0_imm` window `+ 1`, `map_ref` x3 (`/ 20` against an integer difference, and two `or` / `and False` where `val` and `votes` always agree), `map_info` `range(3500)`, `record_scan` x2 (`continue` / `or True`: the slots after an out-of-image one are out too, and a missing record is shorter than `n`), `map_b1_site` x2 (the initial `hits`, and `len(hits) >= 1` after the single-hit branch).
- Reproduce: copy the folder to a scratch tree that also holds the `build/`, `firmware/`, `tools/`, `builds/` symlinks, add a `setup.cfg` (`[mutmut] source_paths = addrmap.py gen_table.py crap.py`, `also_copy = table.json`, one entry per line), `MN10300_OBJDUMP=<repo>/build/toolchain/bin/mn10300-elf-objdump uv run --no-project --python cpython-3.12-macos-aarch64-none --with pytest --with mutmut --with coverage mutmut run`; about 2 minutes. CRAP: `coverage run -m pytest .; coverage json; python3 -I crap.py cov.json addrmap.py gen_table.py crap.py`.

## 10. Risks and rollback

- The table is research, not a guarantee: an I row can be wrong. A wrong E-P2 address writes into stock code. Each feature spec must run a bytes / callers / calling-form check (the #85 `check`) before any flash.
- Kernel-range hooks run on the update path; the E-P2 kernel layer differs. Keep stubs self-contained.
- Rollback is the card updater (hold OK at power-on, `DCOLYMP/E0709999.BIN`). **Going back to stock from a modified build was never run on the E-P2 (U)**: do that first (#85 step C0).
- The frame differs on E-P2 for the overlay plane draw (28 not 68) and the IS call form: thunks generated from E-P1 rows would crash. Store `regs` and `frame` per body.

## 11. Decide before build

| # | Decision | Default |
|---|---|---|
| D1 | Where the table lives for the builder: keep `research_notes/E-P2 address table/table.json` as research only, or fold it into `bodies/e-p2/adapter.toml` (#85) | fold into #85's adapter when it is built |
| D2 | Who moves for 0x6F1B4000-0x6F1B41FF (#127 ops 70 / 83 vs #85's 512 B stubs) | #127 relocates to 0x6F33D300 |
| D3 | The 63 shared element slots: new ids to pick per feature, after checking every table that uses an id | one id range per feature spec, listed in each spec |
| D4 | Pocket-A addresses already claimed by E-P1 specs: allow identical addresses on the E-P2 | yes, only inside the sub-ranges of 6.3 |
| D5 | Whether the 21 unmapped aspect sites and 7 vignette sites are worth a disassembly pass before the camera shows the first four areas working | no: 2.8 order first, aspect and vignette later |
| D6 | Palette cells 0x6025D1D4-DA: camera probe or disassembly of the E-P2 palette routine | disassembly |

## 12. Camera checklist (nothing ran; every row is open)

| # | Step | Pass | Result |
|---|---|---|---|
| C0 | Flash stock 1.3 over any modified build (rollback proof, #85 C0) | FIRMWARE shows BODY 1.3 | open |
| C1 | Canary with the 0x6F559FF4 hook: a white mark in MF live view | mark shown, no flicker, timeout cell intact | open |
| C2 | IS canary (disable IBIS stub via 0x6F1BB2FB) | no blinking IS icon, no crash | open |
| C3 | Regression: P / A / S / M shots, ART, menu, playback, power cycle; `tools/photo_check.py` on the files | all decode, no change vs stock | open |

## 13. Regression list and rollback files

- E-P1: `e-p1-v26-s0` (sha ed100c41...a7601f) and the other pinned specs rebuild byte for byte (nothing in `tools/` changed).
- E-P2: stock `OLY_E_070_1302_0000_0000.BIN` and `e-p2-no-ibis-v14` stay the rollback images.
