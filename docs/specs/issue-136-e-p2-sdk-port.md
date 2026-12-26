# #136 [E-P2][2.7] E-P1 2.7 features on the E-P2: SDK port plan and per-feature notes (research, 2026-12-23)

Issue: https://github.com/Ilia/pen-ep-mods/issues/136. Milestone **E-P2 2.7** (owner, 2026-12-23: E-P2 at parity with E-P1 2.7 without the
lens ring; level gauge #53 not planned). Body: E-P2, **E070 fw 1.3** (`OLY_E_070_1302_0000_0000.BIN`, sha256 `c2b0adb1…1df7`), TruePic V,
block 0 runtime base **0x6F181420** (block-0 offset = address - 0x6F181420). Static research; nothing built or flashed.

Labels: **V** read from bytes or disassembly; every V row of sections 2-4 is re-checked by
`python3 -I "research_notes/E-P2 live view/map_lv.py"` (65 rows: 64 V, 1 I, all pass on stock; output `e070_lv.md` / `e070_lv.json` and the
draft `fw_api_e070.toml` in the same folder), **I** inferred (reason given), **U** unknown (what settles it).
Sibling specs: #129 peaking (`issue-129-e-p2-focus-peaking.md`), #130 zebra (`issue-130-e-p2-zebra.md`), #135 face detection in MF
(`issue-135-e-p2-face-detect-mf.md`). Non-live-view symbols (settings, info, menu tables, text table, the #89 contract, the rows.S hooks,
the per-op porter) are the E-P2 core agent's: `docs/specs/issue-127-e-p2-address-table.md` section 0 on branch board/127. This spec
takes those rows from there and does not repeat them (section 7). Model: the E-P3 plan `issue-147-e-p3-sdk-port.md` (board/140).

## State (2026-12-26)

The [beta 1 build](#builds-reproduce-and-rebuild) replaces the first camera candidate. It removes the RAW diagnostic option
and corrects the two Live Control strips. The research and earlier test results below describe the original implementation.

### First candidate (2026-12-25)

- **Final candidate:** `builds/e-p2-v27.json`, sha256 `4ba1020ed84c611fc7f5dc81ec746b7ce97018c0393b985ce5d9427f7eb3598c`, E070 gate 168 / 168, vignette run 23 / 23 (rebuilt 2026-12-25 with the BATTERY % RAW redraw fix; Builds section). The notes below are the state before the combine.
- **Built, not camera-tested:** `builds/e-p2-v27-sdk.json`, the SDK half of the one E-P2 2.7 candidate (owner's plan A, 2026-12-25), over stock.
  E070 gate (`tools/make.py`): **154 of 154** checks pass. sha256 of the card file `6e4a049a8cd23997070aeadbdf0478b31430413f94d2e1174b30615f5420703a`, not pinned.
- **Plan A replaces stage 0:** there is no `e-p2-v27-sdk0` probe flash. What it was to read is shown by the candidate itself, only on request:
  BATTERY % has a third value, **RAW** (section 14.3).
- **Next:** the final combine with the patch half (`builds/e-p2-v27-classic.json`, the other agent) by
  `build_sdk_e070.py --base=builds/e-p2-v27-classic.json --name=e-p2-v27 --digit=7` (section 14.5). A rehearsal over #127's film build passes
  the gate (166 of 166, vignette replay all passed). Camera steps: `docs/releases/e-p2-v2.7-candidate-test.md` (draft).

> **Corrections from the running emulator (#176, 2026-12-25; `issue-176-e-p2-emulator-full.md` section 4).** (1) Gate byte 0x6046F5BC: the gate allows drawing when it is
> **not 0** (it reads 1 in live view), the opposite of 2.3. (2) LV_LAYOUT is **5** in plain live view; 8 = Live Control is confirmed. (3) The battery mark 0x6F3A5374 (2.6, E4)
> does not control the live-view icon: hook the two drawing paths **0x6F48F824** and **0x6F3A825C**. (4) The wait at the hook site is an event flag, once per frame.

## 1. E-P1 reference

E-P1 2.7 = **`e-p1-v27-overlays14`** (board/49, sha256 `f46cb690…d220`, 572 ops): `e-p1-v27-fnar` (2.6 + 2:1 #57 + crop-aware peaking #163
+ aspect on Fn #66) + the SDK image of `sdk/specs/overlays.toml` (#49 compositor, #17 film name, #41 focus meter, #42 battery percentage
with the capture and mark hooks) + `research_notes/E-P1 overlay toggles/build_rows.py` (#89 menu contract, #50 rows, the HOLES marks body).

| Part | E-P1 files | E-P1 spec |
|---|---|---|
| SDK layer | `sdk/` (`fw_api.toml`, `layout.toml`, `gen_fw.py`, `gen_ld.py`, `build.py`, `hook/entry.S`, `hook/tick.c`, `rt/*`, `include/*`) | #84 |
| compositor, clean view | `sdk/features/ov/ov.c`, `ov.h` (info 40 style, LV_LAYOUT) | #49, #51 |
| rows | `research_notes/E-P1 overlay toggles/` (`build_rows.py`, `src/rows.S`), info ids 7040-7042 | #50, #89 |
| film name | `sdk/features/film/film.c`, `sdk/rt/osd.c` (camera font 9, ink spacing) | #17 |
| focus meter | `sdk/features/meter/meter.c` | #41 |
| battery | `sdk/features/batt/batt_cap.S`, `pct.c`, `mark.S` | #42 |
| marks | `research_notes/E-P1 screen aids/src/sa.S` (HOLES, CROP, GUARD) | #38-#40, #43, #10, #163 (E-P2: #129, #130) |
| 2:1, Fn aspect | aspect tables, Fn stepper (no live-view code beyond LV_Y) | #57, #66 (E-P2 aspect: #134, Fn: #133) |

## 2. E-P2 facts (what differs from the E-P1)

### 2.1 Code space and copies (V)

Block 0 is loaded in three parts. The reset image runs up to 0x6F371000; the start-up task then copies two segments
(0x6F1BB2BA-0x6F1BB2F6, `call 0x6F1BF219` twice; the E-P1 twin is 0x6F1BB0A9-0x6F1BB0E5):

| Part | E-P2 | E-P1 |
|---|---|---|
| reset image | up to 0x6F371000 | up to 0x6F34A000 |
| copy 1 ("seg A" in #127) | 0x6F371000 + 0x17E77C (to 0x6F4EF77C), from flash 0x8024FC00 | 0x6F34A000 + 0x174850 |
| gap, never copied | 0x6F4EF77C-0x6F533000 | 0x6F4BE850-0x6F50C000 |
| copy 2 ("seg B") | 0x6F533000 + 0xD13C0, from flash 0x80411C00 | 0x6F50C000 + 0xC082C |

The start-up site 0x6F1BB2FB (`call 0x6F54DB08,[],4`, 7 B) follows both copies, as E-P1 0x6F1BB0EA does. The SDK regions (2.8) lie in the
reset image's all-0xFF run 0x6F338429-0x6F369000, as the E-P1 core 0x6F334200 lies in its reset image (I: same loader shape; the E-P1
region is camera-passed).

### 2.2 Live-view hook (V; settles #85's sample 9)

| Fact | E-P2 | E-P1 |
|---|---|---|
| Mov task loop | 0x6F559EAD, `call 0x6F559FF4,[],12` at 0x6F559EB8, the wrapper's only caller (no pointer to it) | 0x6F52F9A3, `call 0x6F52FB4E,[a2],12` |
| Wait wrapper, 9 B whole instructions | **0x6F559FF4 `00 42 08 fc a4 30 09 47 60`** = `clr d0; mov d0,(8,sp); mov (0x60470930),d0`; back **0x6F559FFD**; no branch into 0x6F559FF5-0x6F559FFC (decode from 0x6F559EAD, rel16/rel32 image scan) | 0x6F52FB4E `3e 52 98 fc cc 61 d8 d7 0a` |
| The other candidate of #85 | 0x6F55A037 is the dispatcher's receive tail (twin of E-P1 0x6F52FBA6), not the wrapper | |
| Wait | the E-P2 wrapper waits on a queue (id u16 0x6F1AC790) with time-out cell 0x60470930; returns the message or 0 | event flag 0x0AD7D861, time-out 0x6025D328 |
| Time-out cell | **0x60470930**: **30000** at the through-run start (0x6F55A126), **-1** at task init (0x6F559CC9) and stop (0x6F55A13D) | 0x6025D328: **60** / -1 |

Hook: `jmp s0_lv` + 4 `nop` at 0x6F559FF4; the chain, then the three replayed instructions **at the entry sp** (the replayed
`mov d0,(8,sp)` writes the wrapper's local) and `jmp 0x6F559FFD`. The caller saves **no** register (`[],12`): the chain must keep
d2 / d3 / a2 / a3 (every C function and every `call X,[regs],n` does). d0 / d1 / a0 / a1 are dead at the entry (the wrapper starts with
`clr d0`; d1, a0, a1 are set before use). **The live-view test is `RW(MOV_TIMEOUT) == 30000`, not 60.** The pass cadence (OS time-out
unit) is a camera observation, not a blocker: the hook runs once per loop pass, as on the E-P1.

### 2.3 The plane (V)

| Fact | E-P2 | E-P1 | Label |
|---|---|---|---|
| Plane buffer, id 0x1F01, 320 x 240 x 1 B | **0xAEDF0400**: the buffer-layout start-up loop stores 0xAEDF0400 + 76,800 i for ids 0x1F01.. (twin of E-P1 0x6F1FFF2A, which stores 0xAEE20000) | 0xAEE20000 | V |
| Show / hide (kind, id) | **0x6F54E2EF** `[d2,d3,a2],16`, 3 callers; kinds 1-4 as the E-P1 (2 = buf_addr(id) + show 0x6F54F8EC, 4 = hide 0x6F54F97E). **New:** the kind is recorded in SHOWN_KIND only while bytes **0x6046F5C4 / 0x6046F5C5** are 0, and kind 2 returns 0 at once while either is 1 | 0x6F520F17 | V code, **U meaning** of the two bytes (an output state; read on the camera, stage 0) |
| Gate (0 = may show) | **0x6F54F803** `[d2],8`: display state (getter 0x6F54E3E1) 6, 7 or 9 and byte 0x6046F5BC 0 | 0x6F5220CB: 5 or 6, 0x6025B900 | V |
| Clear (draw with 0 boxes) | **0x6F5594CB** `[d2,d3,a2,a3],28` (frame **28**, E-P1 68); buf_addr(id), 19,200-word clear, `cmp 0,d2; bne; ret` when d1 = 0. The E-P2 draw takes a 5th (stack) argument, read only when the count is not 0 | 0x6F52F2C5 | V |
| Kind of the last call | SHOWN_KIND **0x6046F5C6** | 0x6025B909 | V |
| Palette | **0x604707AC**, 8 x {R, G, B, pad}; the loader converts all 8 entries (0x6F54F83F, twin) | 0x6025D1CC | V |
| **Stock palette at start-up** | 0x6F557DFD: clear 32 B, **1 = white, 2 = (0, 255, 0) green, 3 = (255, 75, 0) orange**; the face task draws its frames with index 2 or 3 (0x6F54C4E7 / 0x6F54C4F4, `mov 3,a1` / `mov 2,a1`) | 1 = white, 2-7 = 0 | V |
| Owner | FACE_OWNER **0x6046D1C5** (0 = the face task holds the plane) | 0x60266769 | V |
| Output | `fw_display_lcd` **0x6F55E9CA**, **`[d2],16`, not a leaf**: output byte 0x60470A4D 1 -> 0 (LCD), 2 -> 1 / 2, 4 -> 3 / 4 / 5 by panel size (800 x 600 = 3: the **VF-2 EVF**, I) | 0x6F5342AD, leaf `[],0` | V code, I EVF value |

Consequence (**design change, D1**): on the E-P2 our marks must not use palette indices 2 and 3, or the face frames shown after peaking
would keep our colours (the stock palette is written only at start-up). E-P2 indices: **peaking 4, zebra 6, outline 5** (4 | 6 = 6, so a
cell that is both still reads zebra, the `sa.S` rule), 7 spare, 1 white shared with stock. Per-body macros `PAL_PEAK`, `PAL_ZEBRA`,
`PAL_OUTLINE` (E-P1 2, 3, 4: unchanged bytes for the E-P1 builds).

### 2.4 Live-view frame buffers (V)

| Fact | E-P2 | E-P1 |
|---|---|---|
| FRAMES table | **0x6F5CC004** = {0xAE607400, 0xAE9FBC00, 0xAE212C00} (each E-P1 buffer - 0x2FC00) | 0x6F595BE0 |
| Index | LV_BUF_IDX **0x60470E64**; displayed buffer = `FRAMES[(idx + 2) % 3]` (twin of the reader 0x6F535792 / 0x6F560739) | 0x6025D664 |
| Format | Y0 Y1 Cb Cr, 960 x 240 samples, pitch 3840: same buffer size and the same reader code (I: E-P1 format camera-read; E-P2 identical layout code) | V on the E-P1 |
| Picture top (crop window) | LV_Y **0x60470836** (u16, twin of the normal live-view set-up writer, E-P1 0x6025D25A) | 0x6025D25A |

### 2.5 Context

| Use | E-P2 | E-P1 | Label |
|---|---|---|---|
| MF | TAKEFCS_MF **0x603F85E1**: field 1 'mode_focus' of the TakeFcs struct (base 0x603F85E0, pointer cell 0x603F85DC) — the firmware's own debug dump names every field (E-P2 0x6F214D2E..) | 0x601F79A5 | V |
| Live view (focus side) | TAKEFCS_LV **0x603F85EA**: 'focus_lv' at **+10** (E-P2 inserts 'mode_af_tracking' at +4) | 0x601F79AD (+9) | V |
| INFO style | info **40** 'g_mode_simple_disp', tag 0x8321, same id | 40 | V id, I value 0 = picture only (camera, stage 0) |
| Layout type | LV_LAYOUT **0x60453D24** (u16; setter 0x6F3A4B47, twin); callers pass 1, 8, 9 at the twinned sites | 0x60240464 | V cell, I value 8 = Live Control (stage 0) |

### 2.6 Battery (#42) (V)

| E-P1 | E-P2 |
|---|---|
| check 0x6F1E0FA5, 6 B `82 15 a5 01 c9 0a`, 2 callers `[d2],8` | **0x6F1E2120**, the same 6 bytes and code (unique masked run + twin), callers 0x6F1E1A40 (mode 0) / 0x6F1E2093 (mode 1) after the channel-4 A/D read 0x6F1E1E50 |
| EQ1 0x6F1E0FAB (`call 0x6F1E09B9`, starts `mov 11,d0`), NE1 0x6F1E0FB3 (`call 0x6F1E1CB0`, starts `movhu (cell),d0`) | **0x6F1E2126** (callee 0x6F1E1B34 `mov 11,d0`), **0x6F1E212E** (callee 0x6F1E2D4B `movhu (0x603F3C6C),d0`): d0 reloaded at both exits, as on the E-P1 |
| BATT_LEVEL 0x601F349E, BATT_CLASS 0x601F34A0 | **0x603F3C62**, **0x603F3C64** (getters 0x6F1E2CE8 / 0x6F1E2D0C, called by the mark's two wrappers) |
| GUI mark 0x6F37CFD2, first instruction `call 0x6F351CD4,[],4` (7 B), back 0x6F37CFD9 | **0x6F3A5374** `dd 8a 3a fd ff 00 04` = `call 0x6F378DFE,[],4`, back **0x6F3A537B**; same code (unique masked run + twin), 4 callers `[],4` |
| flash threshold table 0x6F2F3F6C (raw >> 2), lowest 138 | **0x6F301308**: the high entries (152-171) equal, **the low ones 141 (rows 0-1) / 146 (rows 2-5)**: the E-P2 stock warning sits higher than the E-P1's |

### 2.7 Font and texts (V)

| E-P1 | E-P2 |
|---|---|
| font table 0xAFC9AD5C (common bank, block 1 offset 0x16A3C, runtime = 0xAFC84320 + offset) | **0xAFCB72A4** (block 1 offset 0x32F84, same base): twin of the font getter (E-P2 0x6F555DB1), and **all 11 LCD fonts are byte for byte the E-P1's** (sizes and the 96 glyphs). `rt/osd.c`, its glyph format and `pct_glyph` port unchanged |
| English text table 0xAFE8F234 (FILM_TEXTS) | **0xAFEBF29C**: field +0x10 of the English language entry (block 1 0x29B7E0, directory row 3) |

### 2.8 Free space (V)

The core agent's layout (#127 0.2: #85's claim, grown) is adopted here, so both specs name one layout. Its byte-level hits were read:
none is an instruction operand in any decode (`map_lv.py` `not_operand`); the aligned ones are text ("..o4 .." at 0x6F2BBAD8 ..).

| Region | E-P2 | Content |
|---|---|---|
| core (code) | **0x6F340400 + 0x1E00** | `.text` (E-P1 2.7: 4,116 B) |
| menu-row stubs | **0x6F342800 + 0x400** (code to 0x6F342AFF, data 0xAF342B00 + 0x100) | `rows.S` for the E-P2 (6.1; #127 0.5) |
| menu-row state table and small lists | **0x6F359600-0x6F35B5FF** | screen 5's 142 states, value and grey lists (6.1); no byte-level hit |
| cold | 0x6F342200 + 0x600 | not used by 2.7 (#85) |
| data_a / data_b | **0xAF342C00 + 0x60 / 0xAF342C90 + 0x130** | canary bytes **0xAF342C5F, 0xAF342C90, 0xAF342DBF** |
| marks body (#129) | **0x6F354600-0x6F354DFF**, state bytes **0xAF354E10-0xAF354E1F** | `sa.S` (HOLES): no byte-level hit at all |
| fdmf2 (#135) | **0x6F363B00-0x6F363BFF** | 69 B; no byte-level hit |
| start-up stub | 0x6F1B1A00 + 0x20 | pocket A, 0xFF |

Other E-P2 claims (#127 0.3 / 6.3): pocket B 0x6F338500-0x6F33DFFF + headroom to 0x6F3403FF (2.6 port), the #89 arena
0x6F4F0000-0x6F4F7FFF (in the copy gap, raised copy end; **32 KB, 6.1**, #127 0.3 says 28), pocket A sub-ranges. None overlaps the regions above.

## 3. `fw_api.toml` for the E-P2 (every E-P1 row)

Draft rows with register list, frame, caller count and signature read from E-P2 block 0: `research_notes/E-P2 live view/fw_api_e070.toml`.

| E-P1 row | E-P1 | E-P2 | E-P2 form (callers) | Label | 2.7 needs it |
|---|---|---|---|---|---|
| fw_plane_clear | 0x6F52F2C5 | **0x6F5594CB** | `[d2,d3,a2,a3],`**28** (1) | V | yes (`set d1 = 0, a0 = 0` as now) |
| fw_plane_show | 0x6F520F17 | **0x6F54E2EF** | `[d2,d3,a2],16` (3) | V | yes |
| fw_plane_gate | 0x6F5220CB | **0x6F54F803** | `[d2],8` (1) | V | yes |
| fw_display_lcd | 0x6F5342AD | **0x6F55E9CA** | `[d2],16` (6), **not a leaf** | V | yes |
| fw_get | 0x6F1C0401 | **0x6F1C1124** | `[d2,d3],12` (1384) | V | yes |
| fw_info | 0x6F34CA1E | **0x6F373A3A** | `[d2,d3],12` (2810) | V | yes |
| fw_buf_addr | 0x6F200057 | 0x6F2045D1 | `[d2,d3],20` (113) | V | no |
| fw_set, fw_dist, fw_keepalive, fw_take_ready, fw_lens_rec, fw_focal_mm, fw_stepper, fw_timer, fw_timer_cancel, fw_fn_code | E-P1 | 0x6F1C1171, 0x6F1DCA65, 0x6F3E2EEE, 0x6F3F5100, 0x6F1D07BA, 0x6F1E11AA, 0x6F3BCEBC, 0x6F2AAAD6, 0x6F2AAAF7, 0x6F389B3C | as `fw_api_e070.toml` | V | no |
| fw_defer | 0x6F29D48C | 0x6F2A86CF | `[d2,a2,a3],`**28** (E-P1 16) | V | no |
| fw_key_post, fw_file, fw_lens_drive, fw_task_create | E-P1 | #127 0.2 (I / U) | | | no |
| `[[sym]]` SD_BODY | 0x6F1B300C | the SD loader of the E-P2 film port (#131, #127 area_film; pocket A, same address) | | I (#131) | if #131 is in the base |
| PEAK_BODY | 0x6F1B1F35 (v25 body, jmp to sa_body) | **the marks body itself, 0x6F354600** (no v25 peaking stubs on the E-P2, #129) | | V free | yes |
| LV_BACK | 0x6F52FB57 | **0x6F559FFD** | | V | yes |
| UPDATE_CHECK_NEXT | 0x6F52072E | **0x6F54DB08** (the call of 0x6F1BB2FB) | | V | yes |
| BATT_CHK_EQ1 / NE1 | 0x6F1E0FAB / 0x6F1E0FB3 | **0x6F1E2126 / 0x6F1E212E** | | V | yes |
| BATT_MARK_CLASS / BACK | 0x6F351CD4 / 0x6F37CFD9 | **0x6F378DFE / 0x6F3A537B** | | V | yes |
| `[[data]]` MOV_TIMEOUT | 0x6025D328 | **0x60470930** | | V | yes |
| TAKEFCS_LV / TAKEFCS_MF | 0x601F79AD / 0x601F79A5 | **0x603F85EA / 0x603F85E1** | | V | yes |
| FACE_OWNER | 0x60266769 | **0x6046D1C5** | | V | yes |
| SHOWN_KIND | 0x6025B909 | **0x6046F5C6** | | V | yes |
| PALETTE | 0x6025D1CC | **0x604707AC** | | V | yes |
| LV_BUF_IDX | 0x6025D664 | **0x60470E64** | | V | yes |
| BATT_LEVEL / BATT_CLASS | 0x601F349E / 0x601F34A0 | **0x603F3C62 / 0x603F3C64** | | V | yes |
| LENS_PRESENT, FOCAL_NOW | | 0x603E7D06, 0x603F3AE8 (#127 0.2) | | V | no |
| LENS_REC, KEY_HELD | | U (#127) | | | no |
| new `[[const]]` | | LV_THROUGH 30000, PLANE 0xAEDF0400, FRAMES 0x6F5CC004, OSD_FONTS 0xAFCB72A4, FILM_TEXTS 0xAFEBF29C, LV_LAYOUT 0x60453D24, LV_CONTROL 8, LV_Y 0x60470836, VERSION_DIGIT 0xAF395BD9, PAL_PEAK / ZEBRA / OUTLINE 4 / 6 / 5, BATT_LOW / BATT_FULL (2.6, section 6), PICTURE_FIRST 8, FILM_TEXT_ID0 59 | | V / I as rows | yes |

## 4. `layout.toml` for the E-P2, and what the generators need

| E-P1 region | E-P1 | E-P2 |
|---|---|---|
| core | 0x6F334200, 0x1E00 | **0x6F340400, 0x1E00** |
| data_a / data_b | 0xAF339E00 / 0xAF339E90 | **0xAF342C00 (0x60, reserve_tail 1) / 0xAF342C90 (0x130)** |
| canary_bytes | 0xAF339E5F, 0xAF339E90, 0xAF339FBF | **0xAF342C5F, 0xAF342C90, 0xAF342DBF** |
| startup (hook) | 0x6F1B1A00, 0x20 | 0x6F1B1A00, 0x20 (base build: 0x6F1BB2FB -> `call 0x6F1B1A00,[],4`, #127 area_base) |
| lvhook | 0x6F52FB4E, 9 | **0x6F559FF4, 9**, replay `004208fca430094760` |
| battcap | 0x6F1E0FA5, 6 | **0x6F1E2120, 6**, replay `8215a501c90a` |
| battmark | 0x6F37CFD2, 7 | **0x6F3A5374, 7**, replay `dd8a3afdff0004` |
| keep_out | E-P1 builds' data | 0x6F338500-0x6F3403FF (2.6 port pocket B + headroom), 0x6F342200-0x6F3427FF (cold), 0x6F354600-0x6F354E1F (marks body and state), 0x6F363B00-0x6F363BFF (fdmf2), 0x6F342800-0x6F342BFF and 0x6F359600-0x6F35B5FF (rows), 0x6F4F0000-0x6F4F7FFF (#89) |

Parameterisation (written before the first E-P2 SDK build; the E-P1 builds stay byte identical: `sdk/test/test_repro.py`):

1. **Per-body tables.** `sdk/bodies/e-p1/{fw_api,layout}.toml` (today's files, moved) and `sdk/bodies/e-p2/{fw_api,layout}.toml`; a recipe
   names `body = "e-p2"`. `VERSIONS` holds one `api_table` hash per body. (The E-P3 plan, #147 section 4, makes the same move: one change for
   both bodies.)
2. **gen_fw.py:** `BLOCK_BASE` (0x6F191420 / 0x6F181420), the stock file name and the RAM bound come from the body. **The RAM bound
   `0x60000000-0x60400000` in `validate` rejects every E-P2 cell (0x603F.. - 0x6047..)**: per body, E-P2 0x60000000-0x60500000. New
   table kind `[[const]]` (name, value, src) rendered as `#define` in `fw_gen.h` and `.set` in `fw_syms.ld`/asm, so body numbers leave the C
   sources. `check_stock` scans the body's block 0 (it already does what the E-P2 needs: one form at all callers, the caller count, sig).
3. **gen_ld.py:** the assert texts name E-P1 addresses ("0x6F52FB4E", "0x6F1E0FA5", "0x6F37CFD2", "0x6F1B1A20"): take them from the layout.
   The section list (`.startup .lvhook .battcap .battmark`) and the sizes 9 / 6 / 7 already fit the E-P2. The harness origin 0x6F350000 is a
   layout field (E-P2: any FF range outside the regions; the simulator does not care).
4. **build.py:** `BASE`, `STOCK` per body; `check_hook` compares the E-P2 replay; `check_refs` counts byte-level hits into the core region
   (E-P2: 11 byte-level hits into 0x6F340400-0x6F3421FF, all read in 2.8 (text or instruction tails): `expect.refs = 11`, as the E-P1 recipe's 3).
5. **hook/entry.S:** the replay and the back address from the body (`LV_REPLAY` macro: E-P1 `mov sp,a2; inc4 a2; mov a2,a0; mov
   0x0AD7D861,d0`, E-P2 `clr d0; mov d0,(8,sp); mov (MOV_TIMEOUT),d0`); `VERSION_DIGIT` from `[[const]]`; `call SD_BODY` only when the body
   table has the row (E-P2 builds without #131 leave it out).
6. **fw.h / sdk.h:** `PLANE` from `[[const]]`; `PAL_PEAK`, `PAL_ZEBRA`, `PAL_OUTLINE`; `LV_THROUGH`.

## 5. Shared C and assembly: unchanged, changed, new

| File | E-P2 | Why |
|---|---|---|
| `hook/tick.c`, `rt/rt.c`, `rt/text.c` | unchanged | no body number (text.c writes palette index 1) |
| `rt/osd.c` | `OSD_FONTS` from `[[const]]`; outline value 4 -> `PAL_OUTLINE` | fonts identical (2.7) |
| `features/canary/canary.c` | unchanged; canary bytes from layout_gen.h | |
| `features/ov/ov.c` | `RW(MOV_TIMEOUT) == 60` -> `== LV_THROUGH`; palette loop writes `PAL_*` entries only (never 2 / 3 on the E-P2); `pal_fixed` per index macros | 2.2, 2.3 |
| `features/ov/ov.h` | `LV_LAYOUT` from `[[const]]`; `SA_SET` / `SA_HOLES` = state base + 7 / + 8 (E-P2 0xAF354E17 / 0xAF354E18) | 2.8 |
| `features/film/film.c` | `FILM_TEXTS` from `[[const]]`; `p = fw_get(PRM_PICTURE) - PICTURE_FIRST` (E-P2 **8**: 7 stock Picture Modes, #127 0.1 V); `text_id[i] = FILM_TEXT_ID0 + {0,3,2,4,1,5}` (E-P2 59: texts shift +1, #127 0.1 V); ART codes 69-74 and `by_picture` unchanged (the E-P2 ART table holds codes 69-88, the shared 16 handler classes match, #127 0.1 V; the route A stub table of #131 is ported unchanged, I) | 2.7 |
| `features/meter/meter.c` | `FRAMES` from `[[const]]`, outline `PAL_OUTLINE` | same buffer format |
| `features/batt/batt_cap.S` | unchanged source; E-P2 `[[sym]]` values | same code |
| `features/batt/mark.S` | `LEVEL` = BATT_LEVEL from fw_gen.h (E-P2 0x603F3C62), `ROW` 7040 unchanged; `call FWA_fw_info,[d2,d3],12` same form | same code |
| `features/batt/pct.h` | `BATT_LOW`, `BATT_FULL` per body (section 6) | thresholds differ |
| marks `sa.S` | `.set` block per body (#129 section 3); `cmp 60` -> `cmp LV_THROUGH`; `call FW_DISP,[],0` -> `call FW_DISP,[d2],16` on the E-P2; `and 0x0202` / `0x0303` -> `PAL_PEAK * 0x101` / `PAL_ZEBRA * 0x101`; palette writes at entries `PAL_PEAK` / `PAL_ZEBRA` | 2.2-2.5 |

Every C function the hook calls stays `void f(void)` / `int f(void)`; the wrapper's (8,sp) is written by the replay after our calls, so
nothing of ours may live there (it does not: the chain only calls).

## 6. Per-feature E-P2 notes

| Feature | E-P2 design | Gating facts |
|---|---|---|
| #49 compositor | ov.c unchanged but for 5's macros; owner rule FACE_OWNER; hide = kind 4 when we showed | V; U the two new show guards (stage 0) |
| #50 rows | six rows and MIN SHUTTER: **6.1**, builder written and run | V |
| #17 film name | film.c with the 5 changes; font 9 at the E-P1 place {40, 6, 154, 12} (the E-P2 GUI is the E-P1's generation: mode icon position I, camera photo) | V font; I position |
| #41 focus meter | meter.c unchanged (same buffer format and window); MF via TAKEFCS_MF | V |
| #42 battery % | batt_cap.S at 0x6F1E2120, mark.S at 0x6F3A5374 (both V); pct.c curve per body: **BATT_LOW = 584** (146 x 4: the same cell of row 5 of the threshold table that gave the E-P1 its 552) and **BATT_FULL = 745** (I: the high thresholds are equal on both bodies, so the A/D scale is the same; the E-P1 value is the owner's camera reading); camera log refines both (stage 3 row 2) | V hooks; I curve |
| #51 clean view | info 40 == 0 and LV_LAYOUT == 8 as on the E-P1 | V cells; I values (stage 0) |
| #57 2:1, #66 aspect on Fn | the aspect tables and the Fn stepper are #134 / #133 (#127's porter areas); live-view side: the marks body's CROP / GUARD read LV_Y 0x60470836 (V) and the LCD rectangle table of the E-P2 aspect port (#134); the meter window lies inside the XPN picture as on the E-P1 (same 320 x 240 plane) | #134 |
| #10 low-light, #163 crop-aware | #129 | |

### 6.1 The menu rows (#50, #89, #129, #130): built as a dry run, 2026-12-24

Builder **`research_notes/E-P2 live view/rows_e070.py`** (with `src/rows_e070.ld`). It uses the E-P1's own `menu.py`, `build_rows.py` and `rows.S`
with E-P2 constants, takes any E070 base spec, and proves its ops with `make.apply` + `make.verify`. It never writes `builds/`. Run over
stock (124 ops) and over #127's base (area_base, area_is, area_film with the vignette, area_exif, area_aspect: 357 ops, sha256
`34b7bb4f...`), giving 481 ops with no conflict. The read-back tests pass on both.

| Tab | Rows after the change (new ones in bold; places as E-P1 2.7) |
|---|---|
| Custom A | 36, 258, 259, 119, 269, 55, 419, **266 PEAKING, 401 PEAKING LVL, 30 ZEBRA, 7041 FOCUS METER** (11, as the E-P1) |
| Custom D | the 12 stock rows, **7042 FILM NAME, 7040 BATTERY %** (14, as the E-P1) |
| Custom E | the 10 stock rows, **275 MIN SHUTTER** (stock SLOW LIMIT, from Custom F; 11, as the E-P1) |
| Custom F | 24, 27, 178, 177 |

| Row | Values in pop-up order (raw value: text) | Stored in | Default |
|---|---|---|---|
| PEAKING 266 | 0 OFF, 1 R, 2 Ye, 3 W | its own setting (tag 0x9A21) | OFF |
| PEAKING LVL 401 | 1 LOW, 0 NORMAL, 2 HIGH | its own setting (tag 0x30C1) | NORMAL (default word 1 -> 0) |
| ZEBRA 30 | 0 OFF, 1 LOW, 2 NORMAL, 3 HIGH | its own setting (tag 0x81F1) | OFF |
| FOCUS METER 7041, FILM NAME 7042, BATTERY % 7040 | 0 OFF, 1 ON | saved array 0x85D4, entries 4929 / 4930 / 4928 | OFF |

What differs from the E-P1 build, and why:

- **Every row has elements of its own**, ids 4918-4952 (35), cloned from BULB FOCUSING (item 269: elements 610 row, 612 help, 611 pop-up, 613 / 614
  values); 3 and 4 value pop-ups use the layout of stock element 605 (the E-P1's 603). So no dormant element, no value record of settings
  267 / 268 and no DIAL FUNCTION title is taken over, as the E-P1 2.6 rows had to. The `rows` id range is 4918-4955 (#127 0.3 gave 4918-4945), ID_LIMIT 4956.
- **Value records:** 266 has a stock record (0x6F4D578C, its list and count change). **401 and 30 have none**, so they get records in the
  stubs beside the three overlay rows (five nodes behind stock's 289).
- **Labels:** seven texts that only the PictBridge print sizes B1-B7 use (564-570, one element each) point to records in the arena; the
  E-P1 build used B1-B3 the same way. R (683), Ye (681), LOW (325), NORMAL (161), HIGH (324), OFF (103) and ON (101) are stock texts. W is ours (570).
  MIN SHUTTER replaces text 491 in its own record (only the row, element 659, and its pop-up, 660, show it). English only, as on the E-P1.
- **State table:** stock's 130 states cannot grow in place (E-P1: 129, already moved by v25). Copied to 0x6F359600, 142 states; stock's
  own 3 and 4 value rows use the same handler words as the model row (V).
- **ART:** Custom Menu variant, grey records and default: #129 section 3.1.
- `rows.S` changes: `cmp 275` -> `cmp 289`, bucket array 0x604564B8, the two extra records. The nine hooks replace the E-P1's bytes exactly, but
  for that 289.
- **The #89 claim grows to 0x6F4F0000-0x6F4F7FFF** (seg A copy end 0x6F4F8000; the arena is used to 0x6F4F742C). The gap runs to 0x6F533000.
- The #89 stage-0 canary (element 4846) is not needed: every one of the six rows already depends on the moved element table.

## 7. What this takes from the core agent (#127, board/127)

Section 0.2 / 0.3 of `issue-127-e-p2-address-table.md`: the menu contract (DESC 0x6F4A5FD4, groups, element table, op-52, END_IMM and the
#89 arena), the rows.S hooks (hget 0x6F373A3A, hset 0x6F373A81, hlink 0x6F3C490A, the working-table hooks, hfa / hfb), the 0x85D4 slot
geometry, the Custom D difference, the model row, the text table and GUI = text + 58, and the porter (`port_ep2.py`) that turns
`e-p1-v27-fnar`'s non-SDK ops into the E-P2 base. This spec's rows that #127 also lists agree with #127 0.2 (same addresses); #127 marks
fw_plane_show / gate, TAKEFCS and battcap / battmark I and hands them to this agent: they are **V** here (`map_lv.py`), and #127's
"PEAK_BODY same as E-P1" is replaced by section 3 (no v25 peaking stubs on the E-P2).

## 8. Build plan

| Stage | Build (base: `e-p2-v27-base` = #127's porter output of `e-p1-v27-fnar`'s non-SDK areas: area_base, area_film, aspect, Fn) | Content | Gate |
|---|---|---|---|
| 0 | **`e-p2-v27-sdk0`** (diagnostic) | SDK canary + start-up stub + lvhook chain (owner `sdk_zero`, post `sdk_nop`, no marks body yet) + a probe panel in white 5 x 7 text (rt/text.c, index 1 = stock white): pass counter, MOV_TIMEOUT, info 40, LV_LAYOUT, bytes 0x6046F5C4 / C5 / BC, display state (0x6F54E3E1 result), `fw_display_lcd()`, FACE_OWNER, SHOWN_KIND, TAKEFCS_MF / LV, battery raw / mode / seq (batt_cap.S), level, class | E1-E3; camera stage 0 |
| 1 | `e-p2-v27-fdmf` | #135 (its spec) | independent of the SDK |
| 2 | `e-p2-v27-sa` | #129 + #130: marks body, defaults first, then the rows (their specs) | #129 / #130 |
| 3 | **`e-p2-v27-overlays`** | compositor + film name + meter + battery % + clean view + rows (#50) over stage 2, merged with stage 1 | this spec, section 10 |

Stage 0 is #127's camera canary C1 ("a mark in live view with the 0x6F559FF4 hook") with the readings that settle this spec's I / U rows.

Builder: `sdk/build.py` with the per-body tables (section 4); recipes `sdk/specs/e-p2-sdk0.toml`, `e-p2-sa.toml`, `e-p2-ov.toml`; the rows
by `rows_e070.py` (6.1) over the spec `sdk/build.py` writes, then the marks-body op in its HOLES variant as on the E-P1:

```sh
python3 -I tools/fetch.py e-p2
python3 -I tools/oe.py unpack firmware/OLY_E_070_1302_0000_0000.BIN
python3 -I "research_notes/E-P2 port/port_ep2.py" --areas area_base,area_film,... --out builds/e-p2-v27-base.json     # #127
python3 -I sdk/build.py sdk/specs/e-p2-sdk0.toml "$PWD/build/e-p2-v27-sdk0-scratch" --write-spec
python3 -I tools/make.py builds/e-p2-v27-sdk0.json
python3 -I "research_notes/E-P2 live view/rows_e070.py" "$PWD/build/e-p2-rows" <base spec>.json     # adds the menu rows (6.1)
```

Checks (as on the E-P1): toolchain and flags of `sdk/VERSIONS`; the E-P2 fw_api rows against E070 block 0 (forms, counts, sig); every
hook site's stock bytes equal the replay; every new byte in a declared region over 0xFF stock and outside keep_out; the base leaves the
regions alone; byte-level hits into core = `expect.refs`; `make.apply` + `make.verify`; and `map_lv.py` passes (65 rows).

## 9. Emulator checks (for the E-P2 emulator issue #174)

| # | Entry and set-up | Expected |
|---|---|---|
| E1 | Boot each E-P2 build from reset (`emulator/check_pen.mjs` E070 gate) | boot report equal to the base's; the start-up stub ran once (canary byte set, FIRMWARE minor digit at 0xAF395BD9 = the build's digit); way back to stock passes |
| E2 | Call 0x6F559FF4 from a frame `call ...,[],12` with RAM 0x60470930 = 30000, 0x603F85EA = 1, 0x603F85E1 = 1, 0x6046D1C5 = 1, output byte 0x60470A4D = 1, display state 6 | the chain runs once (pass counter in `.data` + 1); on the way into 0x6F559FFD: (8,sp) = 0, d0 = 30000, d2 / d3 / a2 / a3 / sp as at entry |
| E3 | Call 0x6F1E2120 with d0 = 700, d1 = 1 and d1 = 0 | capture cells = 700 / mode / seq + 1; d0 at return equals the stock build's (256 / 512 rule) |
| E4 | Call 0x6F3A5374 with the BATTERY % row (info 7040) ON / OFF, 0x603F3C62 = 75 / 1, 0x603F3C64 = 512 | ON and 75: 255; OFF: stock (75); level 1: stock (1) |
| E5 | Stage 2/3: E2's frame with 0x60470E64 = 0 and a frame buffer pattern at 0xAE212C00 (= FRAMES[2]) | plane 0xAEDF0400 holds the expected marks (index 4 / 6 per the C model of #129); palette entries 4 / 6 written, entries 2 / 3 untouched |

### 9.1 Checks of the menu rows (for #176)

The E-P1's `emulator/ep1/rows.mjs` with the E-P2 addresses. **Reference:** the same image with stock's bytes back at the nine hooks, and the
stock OFF / ON row BULB FOCUSING (item **269**). **Input:** the image `rows_e070.py` gives (over stock or over a base) until a build exists.

| Role in `rows.mjs` | E-P1 | E-P2 | Call form |
|---|---|---|---|
| link (value-record hash builder) | 0x6F39BB98 | **0x6F3C48BC** | `[d2,a2,a3],12` |
| find / kind | 0x6F39C268 / 0x6F39C041 | **0x6F3C4F8C / 0x6F3C4D65** | `[],0` / `[],4` |
| shown / select | 0x6F394668 / 0x6F3946E0 | **0x6F3BCFF0 / 0x6F3BD068** | `[d2,d3,a2,a3],20` / `[d2,d3,a2],16` |
| next / previous | 0x6F39BC2A / 0x6F39BBEF | **0x6F3C494E / 0x6F3C4913** | `[d2,a2],24` |
| open / ok | 0x6F394A6C / 0x6F394A5A | **0x6F3BD43A / 0x6F3BD428** | `[],4` / `[d2],8` |
| cursor | 0x6F394D5C | **0x6F3BD72A** | `[d2,d3],16` |
| down / up | 0x6F394A7E / 0x6F394B53 | **0x6F3BD44C / 0x6F3BD521** | `[d2,d3,a2,a3],92` |
| get / set (hooked) | 0x6F34CA1E / 0x6F34CA65 | **0x6F373A3A / 0x6F373A81** | `[d2,d3],12` / `[d2,d3,a2],16` |
| wga / wsa / wgb / wsb (hooked) | 0x6F39AFB8 / AF50 / B089 / B021 | **0x6F3C3CDC / 0x6F3C3C74 / 0x6F3C3DAD / 0x6F3C3D45** | `[d2],4` / `[],0` |
| modelled: prm get / set | 0x6F1C0401 / 0x6F1C044E | **0x6F1C1124 / 0x6F1C1171** | |
| modelled: allowed (two), redraw | 0x6F396D4D, 0x6F396DB2, 0x6F3A01BF | **0x6F3BF88B, 0x6F3BF8F0, 0x6F3C8EA5** | |
| modelled: ISO conversion (id 9) | 0x6F1BC9B0 / 0x6F1BC9B4 | **0x6F1BCACB / 0x6F1BCACF** | |
| cells: id 6000, buckets, nodes, word behind stock's nodes | 0x6023DE5C, 0x60242AB4, 0x60242CB4, + 8 x 275 | **0x604516D8, 0x604564B8, 0x604566B8, 0x60456FC0** | |
| value record table, count | 0x6F4A40A8, 275 | **0x6F4D46D4, 289** | |
| nine hook sites | | 0x6F373A3A 5, 0x6F373A81 5, 0x6F3C490A 6, 0x6F3C3CDC 5, 0x6F3C3C74 5, 0x6F3C3DAD 5, 0x6F3C3D45 5, 0x6F3C3AF3 7, 0x6F3C3B71 7 | bytes each |
| raised copy tail (cleared while link runs) | 0x6F4BE850-0x6F4D0000 | **0x6F4EF77C-0x6F4F8000** | |

`test_rows_e070.py` checks code and call form of every function in this table's first part against the E-P1's.

| # | Check | Expected |
|---|---|---|
| R1 | link, with the raised tail cleared | every stock record found as before; find(401 / 30 / 7040 / 7041 / 7042) gives our records, 266 stock's; nothing written behind the nodes at 0x60456FC0 |
| R2 | get / set for every id 0-1099, 5970-6029, 6900-7199, 0xFFF8, 0xFFFF and dirty upper halves | as stock, but for 7040-7047: array 0x85D4 entry 4928 + (id - 7040); get gives 1 only for a stored 1 |
| R3 | working tables: open, then read, write and read back, ids 0-**452**, 999-1027, 2999-3016, 3999-4020 (stock ranges and one past each edge) | as stock; 7040-7047 hold their own entries in both tables; 7039, 7048, 7055, 0xFFFF read 0 and write nothing behind the tables |
| R4 | session on 7041 / 7042 / 7040: kind, shown, next and previous from 0 and 1 (**wrap**), select 1, 1, 0, 1 | the same answers and redraw requests as item 269; only this row's array entry is written |
| R5 | pop-up on each: open on the saved value, down, ok, open, up, ok (**save and read back**) | as item 269: 0 1 1 1 1 0 0 0; open shows the saved value whatever the tables held |
| R6 | the same for 266 and 30 (4 values) and 401 (3), against a stock row with as many values | cursor steps through every line and wraps as stock's; ok stores raw 0 1 2 3 / 0 1 2 3 / **1 0 2** in the row's own setting; shown gives the line back |
| R7 | labels, values and pop-ups through the OSD text routine | the texts of 6.1; MIN SHUTTER in Custom E and as its pop-up's title |
| R8 | the grey test 0x6F3851BE for 266 / 401 / 30 with 169 = 1, 410 = 1 (ART), then movie (setting 35 = 78) | not grey in ART; grey in movie, as stock |
| R9 | variant 0x6F40BE51 (d0 = 2107, d1 = 8): P / A / S / M, ART (169 = 1, 410 = 1), SCN (169 = 1, 410 = 0), movie ART (35 = 78) | 0, **0** (stock 2), 1, 2 |
| R10 | walk down and up through all nine tabs from the first row of A | every row once, back to the start; the tab of each row is right |
| R11 | broken-image controls: a hook's bytes back to stock, count 288, a zeroed node | R1, R2 or R4 fails |

RAM model: the cells of sections 2.2-2.6. The lab runs no live view, so frame contents and output are camera steps.

## 10. Camera test plans

**Stage 0 (`e-p2-v27-sdk0`)**, after E1-E2. Photos of the panel are the data.

| # | Do | Read off / pass if |
|---|---|---|
| 1 | Flash, power on, live view P | panel shown; FIRMWARE shows the build's BODY digit; no freeze for 2 minutes; MOV_TIMEOUT reads 30000 |
| 2 | INFO cycle (all styles), Live Control, the Fn picker, magnify x7 / x10 | info 40 and LV_LAYOUT per screen: picture-only style = 0? Live Control = 8? |
| 3 | MF, S-AF, C-AF, face detection ON in iAUTO | TAKEFCS_MF / LV; FACE_OWNER 0 while face frames show; the face frames stay **green / orange** |
| 4 | VF-2 EVF if at hand, HDMI if at hand, MENU, playback | `fw_display_lcd()`, bytes 0x6046F5C4 / C5 / BC per output; panel gone off the LCD |
| 5 | Battery: just charged, then every 15 min of live view to the stock warning | raw / mode / level / class (the E-P2 curve for #42) |
| 6 | 5 stills, a burst, a 10 s movie with the panel up | the panel never in a saved file; no hang |
| 7 | Power off, hold OK, power on with the base on the card | the updater starts |

**Stage 3 (`e-p2-v27-overlays`):**

| # | Do | Pass if |
|---|---|---|
| 1 | FILM NAME / FOCUS METER / BATTERY % ON one at a time and together; P, A, ART, film looks; 4:3, 16:9, XPN, 2:1 | each widget at its E-P1 place, no overlap with the stock icons, no flicker; film name = the menu's look name |
| 2 | BATTERY % ON from a full charge to the warning | the stock icon gone outside the warning band; ~97-100 % just charged; 1-5 % when the stock icon starts to blink |
| 3 | MF meter on a chart; flat wall | bar peaks at focus; wall stays short |
| 4 | Picture-only INFO style, Live Control | nothing of ours (marks included in the picture-only style); back on leaving |
| 5 | Peaking / zebra with the widgets; face detection afterwards in AF | marks leave the widgets' cells out; face frames green / orange |
| 6 | MENU > Custom A, D, E, F: each new row, its pop-up, OFF / ON or its values; A to I and back with the up and down keys; the same in ART; power off and on | labels, places and values of 6.1; values kept; rows usable in ART; no wrong text anywhere in Custom Menu |
| 7 | Regression: #127 section 12 C3 (P / A / S / M, ART, menu, playback, power cycle, `tools/photo_check.py`) | as the base |

## 11. Conflicts

- Regions: section 2.8 (shared with #127's layout; #85 grown). The #89 arena and pocket B are #127's.
- The start-up stub site 0x6F1B1A00 is written by both the base's area_base (version stub) and the SDK (canary stub): the SDK recipe lists
  the base op in `replaced`, as the E-P1 recipe does (`0x205E0`).
- #134 / #133 own the aspect and Fn ops; the marks body only reads LV_Y.
- The E-P3 plan (#147) changes the same generator files (per-body tables): one change for both bodies, E-P1 builds byte identical.

## 12. Decide before build

| # | Decision | Default |
|---|---|---|
| D1 | Palette indices on the E-P2 (stock 2 / 3 are face-frame colours) | peaking 4, outline 5, zebra 6 (per-body macros) |
| D2 | Per-body tables layout (`sdk/bodies/<body>/`) shared with #147 | yes, one change for both |
| D3 | BATT_LOW / BATT_FULL for the first E-P2 % build | 584 / 745, refined from the stage-0 log |
| D4 | Rows first or defaults first for #129 / #130 (their D1) | **rows from the first marks build** (the row builder exists, 6.1); the defaults build stays the fallback if a row fails on the camera |

## 13. Evidence and tools; tests and CRAP

`research_notes/E-P2 live view/`: `lvmap.py` (body loading, `callers`, `refs`, `refs_into`, `jumps_to`, `branches_into`, `twin`, `find2`,
`located`, `whole`; command line `dis` / `callers` / `refs` / `find2` / `twin`), `map_lv.py` (the 65 rows with their checks, the
markdown table, the draft E-P2 fw_api rows), `test/test_lv.py`, outputs `e070_lv.json`, `e070_lv.md`, `fw_api_e070.toml`.
Reproduce: `python3 -I "research_notes/E-P2 live view/map_lv.py" "research_notes/E-P2 live view"` (needs `firmware/` with both stock files
and `build/toolchain`; about 15 s).

- `rows_e070.py` with `src/rows_e070.ld` (6.1) and `test/test_rows_e070.py`: a reader that shares no code with the builder walks groups, elements,
  texts, value lists, value records, the state chain (both ways, all nine tabs), the grey records and the stubs. `E070_BASE=<spec.json>`
  runs the same tests over a base; do that for every base the rows are merged into.
- Tests: `uv run --no-project --python cpython-3.12-macos-aarch64-none --with pytest python -m pytest "research_notes/E-P2 live view/test"` (through
  `calm.sh`, about 4.5 min): **63 passed** over stock; the 28 row tests also pass over #127's 357-op base.
- Coverage: `lvmap.py` 97 %, `map_lv.py` 99 %, `rows_e070.py` 99 %. **CRAP** (threshold 30): max **14.0** (`map_lv.main`), `lvmap.main` 13.0,
  `rows_e070.tables` and `lvmap.twin` 12.0; none over 30.
- **Mutation testing not run: owner decision (2026-12-23).** Not needed for readiness: every address row is re-checked against the stock bytes, the
  rows are read back from the finished image by separate code, and #176 runs them.

## 14. As built (2026-12-25)

### 14.1 What is in `e-p2-v27-sdk`

| Part | Source | Where (E070) |
|---|---|---|
| start-up stub (self-check, digit), live-view chain, battery capture, GUI battery mark | `sdk/hook/entry.S`, `features/canary`, `features/batt/batt_cap.S`, `mark.S` | 0x6F1B1A00 (23 B), 0x6F559FF4, 0x6F1E2120, 0x6F3A5374 |
| **both drawing paths of the stock battery icon** (#176 4) | `mark.S` `batt_op`, `batt_icn_tramp` (unchanged source) | op table entry 0x6F48F824 -> `batt_op`; 0x6F3A825C -> trampoline, back 0x6F3A8261 |
| compositor, film name, meter, percentage, clean view, RAW panel | `ov.c`, `film.c`, `meter.c`, `pct.c`, `diag.c` (new), `rt/osd.c`, `rt/text.c` | `.text` 5,864 B at 0x6F340400 (of 0x1E00), `.data` 0xAF342C00 (budget 0x50 of 0x5F), `.data_b` 288 of 304 B |
| marks (peaking, PEAKING LVL, zebra; HOLES, CROP guard) | `research_notes/E-P1 screen aids/src/sa.S` with `E070`, `sa_e070.ld` | 0x6F354600, 766 of 2,048 B; state 0xAF354E10-1F |
| menu rows | `rows_e070.py` (#136 6.1) | 36 elements 4918-4953, stubs 0x6F342800, states 0x6F359600, arena to 0x6F4F74B0 |
| FIRMWARE digits | named ops `startcall`, `body_digit` (0x6F395BD8, the camera-tested v14 site), **`body_major`** (0x6F395BCC, new, I) | screen shows BODY 2.6 (test build) |

Recipe `sdk/specs/e070-ov.toml` (the E-P1 `overlays.toml` with `body = "e070"`, `OV_DIAG_ROW`, `PEAK_BODY = 0x6F354600`, `hook/none.S` for `SD_BODY` over stock);
builder `research_notes/E-P2 live view/build_sdk_e070.py`. All memory is inside the claims of `docs/specs/README.md` row 270 (#129 / #130 / #136); nothing new is claimed.

### 14.2 Changes to shared sources (E-P1 bytes unchanged: `identity.py` prints `same` for all five pinned E-P1 builds)

- `sa.S`: an `.ifndef E070 / .else` block of cells; `cmp THROUGH_ON`, `call FW_DISP,[d2],16` on the E-P2, `and PAL_PEAK * 0x101` / `PAL_ZEBRA * 0x101`. The four
  E-P1 variants (plain, HOLES, CROP, both) assemble to the same bytes as before.
- `ov.h` / `ov.c`: RAW (`OV_DIAG`), all inside `#ifdef OV_DIAG_ROW`, which only the E070 recipe defines.
- `rows_e070.py`: BATTERY % values OFF / ON / RAW (stock text 535 "RAW"; 496 has a second part); `rows.S`'s getter returns a stored 2 for 7040 only, every
  other value and every other id as before ("1 only for a stored 1"); value record of 7040 with 3 values.

### 14.3 BATTERY % RAW: the probe readings without a probe flash

MENU > Custom Menu D > BATTERY % > RAW. With RAW: no percentage, the stock battery icon stays (on all three paths), no peaking or zebra marks (they would draw over
the panel), and three lines of white 5 x 7 text at x 8, y 140 / 156 / 172:

| Line | Fields | Answers |
|---|---|---|
| `R712 M1 S23 L75 C512` | raw A/D of the last battery sample, mode, sample counter, stock level (100 / 75 / 50 / 1), class | BATT_LOW / BATT_FULL of the E-P2 (584 / 745 are I): photograph just charged, every 15 min, and when the stock icon starts to blink |
| `P79 D0/3 O1/4` | the percentage the curve gives; `fw_display_lcd()` now / most since power-on; output byte 0x60470A4D now / most | the values for the VF-2 EVF and HDMI (I: 3-5 and 1-2) |
| `A0/1 B0/1 G1/0` | guard bytes 0x6046F5C4, 0x6046F5C5 now / most; gate byte 0x6046F5BC now / least | when the two guards become 1 (U), when the gate closes |

Nothing is drawn while the picture is on the EVF or HDMI or while a guard is 1, so the "most" values are taken on every live-view pass from power-on and read
on the LCD afterwards. The panel is drawn again whenever any value on it changes (the redraw-key fix of 2026-12-25, Builds section). Cost in normal use: no menu row, one more info read a frame. Not taken from the probe: MOV_TIMEOUT, TAKEFCS, FACE_OWNER, SHOWN_KIND,
LV_LAYOUT (read by #176's emulator: V), and the INFO-style values (the clean-view camera step tests the result directly).

### 14.4 Checks added to the E070 gate (`emulator/check_e070_live.mjs`)

| Check | File | Refuses (shown on broken images) |
|---|---|---|
| widgets: film name in ART and Picture Mode (camera font 9, the candidate's own English texts; with the looks, the six look names), meter (REL, corner marks, bars 0 / 25 / 96), peaking under the widgets with no flicker, clean view, EVF / guards / gate / face task / live view off, percentage (median, never up, warning band), the three icon paths over 90 cases against the stock file, RAW panel text pixel by pixel incl. the maxima | `emulator/ep2/widgets.mjs` | name one row lower, meter one row lower, capture hook stock, icon-bits path stock, RAW read as OFF, peaking in palette 2 (6 of 6) |
| FIRMWARE screen (the image's stub, then the camera's own screen routine 0x6F395ADF): 2.5 without the stub, the build's digits with it, `2.?` after a second self-check, another digit with a wrong weight | `emulator/ep2/version.mjs` | wrong weight, stub writing beside the digit, major 3 (3 of 3) |
| digit at 0xAF395BD9 after the emulated start-up to live polling | `check_e070_live.mjs` | start-up call left stock: digit 5 (lab run) |
| marks (M), now on a real marks body: peaking 480 pixels at columns 160-161, zebra from 162 | `emulator/ep2/marks.mjs` | peaking in palette 2 (lab run: `{"2":480}`) |

The marks check's planted edge was on a cell boundary, where the cell rule (samples 0 and 3 of a cell) sees nothing; it is now 2 samples into cell 80. `tools/make.py`
passes `--version` to the gate: a final release its own digits, a 2.7 test build 2.6 (`gate_version`).

### 14.5 The final combine

```sh
python3 -I "research_notes/E-P2 live view/build_sdk_e070.py" "$PWD/build/e-p2-v27-scratch" --base=builds/e-p2-v27-classic.json --name=e-p2-v27 --digit=7 --write
python3 -I tools/make.py builds/e-p2-v27.json
```

Over a base the builder asks only for the named ops the base lacks (a different byte there is refused), replaces the base's start-up stub (0x6F1B1A00) and a
film-only live-view hook (0x6F559FF4 and its return 0x6F1B1F20), and links `SD_BODY = 0x6F1B300C` when the base has the look loader. The rows go last,
over the whole result. **Rehearsal** over #127's `area_base,area_film,area_filmhook` (sha256 `1a6bc2f5…`, the stand-in for the patch half): 251 ops, gate
166 of 166 (looks loaded on every pass, film names PRO-MIST ... TRI-X 400) and the vignette replay all passed, after `artvig-run.mjs` learned `parts` ops.
Risks for the combine: a patch half that uses the #89 arena or element ids 4918-4955 (the rows' own) would collide; `make.py` would refuse overlapping ops.

### 14.6 Tests and CRAP

- SDK: `run_all.py` 46 of 46 suites (new: `diag@e070`, `h_diag@e070`, `widgets_diag@e070`, `h_widgets_diag@e070`); `pytest sdk/test` 309 passed.
- Rows and builder: `research_notes/E-P2 live view/test` 63 passed over the SDK base (`E070_BASE`), `test_build_sdk_e070.py` 6 passed.
- `tools/test_tools.py` 59 passed, 3 skipped (EPM2Mod submodule). `emulator/ep2/widgets.test.mjs` 6 passed (with `E070_SDK_BIN`: every broken image refused).
- `sa.S` S1 harness: `run_e070.sh` and `run.sh` exit 0.
- CRAP (threshold 30): C max 14.0 over the SDK, touched functions `ov_refresh` 13, `ov_rows` 10, `ov_tick` 10, `ov_effective` 8, `diag.c` all <= 5, all
  at 100 % line and branch coverage; Python `build_sdk_e070.adapt` 18.0, `main` 12.1, `rows_e070.tables` 12.0. The JavaScript checks have no CRAP tool;
  their unit tests and broken images are listed above.
- Mutation testing not run (owner's instruction for this task). Functions changed, for a scoped run: `diag.c` (all), `ov.c` `ov_rows`, `ov_effective`,
  `ov_refresh`, `ov_tick`; `sa.S` (E070 block); `rows_e070.stub_source`; `build_sdk_e070.py` (all); `tools/make.py` `shown_version`, `gate_version`,
  `check_version`, `check_pen`; `emulator/ep2/widgets.mjs`, `version.mjs`, `rows.mjs` `checkRows`, `marks.mjs` `frame`, `artvig-run.mjs` `image`.

### 14.7 What the emulator cannot check (camera steps)

Glyph positions against the real stock OSD (mode icon, battery icon place), colours and legibility on the LCD, the real battery A/D scale (RAW readings),
the EVF / HDMI values, the meaning of the guard bytes, live-view frame rate with marks, real sensor edges for peaking / zebra, the clean-view INFO style
value on the camera, saved rows over power-off, ART menu use of the rows.

## Builds: reproduce and rebuild

### E-P2 2.7 beta 1 (2026-12-26, tag `e-p2-v2.7-beta1`)

| Build spec | sha256 | State |
|---|---|---|
| `builds/e-p2-v27-beta1.json` | `fcd77e99284e0c104fa0afaa04e72f102f27771c28c8dac0c31c56ea89558212` | pinned beta, BODY 2.7; on camera, partial retest |
| `builds/e-p2-v27.json` | `fcd77e99284e0c104fa0afaa04e72f102f27771c28c8dac0c31c56ea89558212` | same 542 ops, not pinned |
| `builds/e-p2-v27-sdk.json` | `75c065704863fb702bba8dcd6d4fa17670016ceea1d7bd5c89b2ae31b38cfb0c` | SDK half only, built, not pinned; development marker 2.6 |

1. Firmware from the spec: `python3 -I tools/fetch.py e-p2`, then `python3 -I tools/make.py builds/e-p2-v27-beta1.json`.
   The card file is `build/e-p2-v27-beta1/card/DCOLYMP/E0709999.BIN`. With the emulator installed, use `python3 -I tools/make.py --check builds/e-p2-v27-beta1.json` to rerun the gate on the pinned beta.
2. Rebuild the specs with the toolchain and checks below. The classic half includes the corrected Live Control strips (#133, #134).
   Both full names require BODY 2.7 from the bytes and the running firmware; the beta has no separate version patch.

```sh
python3 -I "research_notes/E-P2 live view/build_sdk_e070.py" "$PWD/build/e-p2-v27-scratch" --write
python3 -I "research_notes/E-P2 live view/build_sdk_e070.py" "$PWD/build/e-p2-v27-scratch" --base=builds/e-p2-v27-classic.json --name=e-p2-v27 --digit=7 --write
python3 -I "research_notes/E-P2 live view/build_sdk_e070.py" "$PWD/build/e-p2-v27-scratch" --base=builds/e-p2-v27-classic.json --name=e-p2-v27-beta1 --digit=7
```

The last command leaves the development spec in the scratch directory. It must report 542 operations and
the published hash. The tagged beta adds a release description and pin; verify the full spec with:

```sh
python3 -I - <<'PY'
import json
from pathlib import Path
name = "e-p2-v27-beta1.json"
generated = json.loads((Path("build/e-p2-v27-scratch") / name).read_text())
release = json.loads((Path("builds") / name).read_text())
generated.update(description=release["description"], sha256=release["sha256"])
assert generated == release
PY
```

**Beta 1, 2026-12-26:** E070 checks 173/173, vignette checks 23/23. On camera the stray squares disappeared
when changing to the new aspect ratios. ART photos with vignettes saved and played back correctly.
The LCD still went black without a progress indicator during processing. The revised BATTERY % OFF/ON menu and the
scrolling Picture Mode strip passed in the emulator; neither has a separate camera confirmation on beta 1.

On `4ba1020e…598c` the owner confirmed BODY 2.7, IS staying off, peaking and its level, zebra, focus meter, battery percentage,
film name, Fn, clean view, film looks in ART and P, single shots with a look, and face detection off in MF. The six ART JPEGs had
the expected look names, the three test looks had dark corners, and all four added JPEG crops had the expected dimensions.
`liveControlChecks` failed on the extra boxes in P and iAUTO and on the Picture Mode frame in P. The heavy-vignette save
screen is still a camera check: forcing the progress display in the lab does not simulate the capture and save events.

At the owner's request BATTERY % now has only OFF and ON. `OV_DIAG_ROW` and `diag.c` are out of the recipe. The E-P1
getter treats a saved 2 as OFF. The menu and widget checks both reject the previous candidate. The percentage remains an
estimate: the endpoints are inferred, not measured on this E-P2. Retest: `docs/releases/e-p2-v2.7-candidate-test.md`.

### Earlier SDK builds (superseded; specs at `f1facbc`)

| Build | Build spec | sha256 | Pinned | State |
|---|---|---|---|---|
| `e-p2-v27-sdk0` | none | | | **dropped** (owner's plan A, 2026-12-25): its readings are BATTERY % RAW (14.3) |
| `e-p2-v27-sdk` | `builds/e-p2-v27-sdk.json` (from `sdk/specs/e070-ov.toml` + marks body + rows, `build_sdk_e070.py`) | `da41628abba174f3cde249f84f95735fedbd48374582e46c476fcc6125d0972f` | no | rebuilt 2026-12-25 with the redraw-key fix (below); its gate is not run again: the final candidate carries the same SDK code and passes. Before the fix `6e4a049a8cd23997070aeadbdf0478b31430413f94d2e1174b30615f5420703a` (gate 154/154), spec at commit 4942522: superseded |

1. Firmware from the build spec: `python3 -I tools/fetch.py e-p2`, `python3 -I tools/oe.py unpack firmware/OLY_E_070_1302_0000_0000.BIN`, then
   `python3 -I tools/make.py builds/e-p2-v27-sdk.json` (runs the E070 gate: `check_e070.mjs`, `check_e070_live.mjs --version 2.6`).
2. The build spec from its sources: `python3 -I "research_notes/E-P2 live view/build_sdk_e070.py" <absolute scratch> --write` (needs `build/toolchain` GCC 16.2 /
   binutils 2.43.1 of `sdk/VERSIONS` and the E070 stock file). It compiles the recipe (all `sdk/build.py` checks), assembles `sa.S` (E070, HOLES), adds the rows
   and proves the result with `make.apply` + `make.verify`; `test_build_sdk_e070.py` checks that `builds/e-p2-v27-sdk.json` is exactly what it makes.

### Final candidate `e-p2-v27` (2026-12-25, board/ep2-27)

| Build | Build spec | sha256 | Pinned | State |
|---|---|---|---|---|
| `e-p2-v27` | `builds/e-p2-v27.json` at `f1facbc` (545 ops) | `4ba1020ed84c611fc7f5dc81ec746b7ce97018c0393b985ce5d9427f7eb3598c` | not pinned | on camera 2026-12-26; superseded by beta 1 after the Live Control finding; E070 gate 168 / 168 and vignette run 23 / 23 before the new checks |
| `e-p2-v27` (first build) | the same spec at commit 4942522 | `cf0c43936b4d35a9699f4be479059ecb5644c28e4f7960109026fa3258631606` | not pinned | **superseded** before any flash: BATTERY % RAW redraw bug (below); gate 168 / 168, vignette 23 / 23 |

1. Firmware: `python3 -I tools/fetch.py e-p2` then `python3 -I tools/make.py builds/e-p2-v27.json` (through heavy.sh; the gate runs). Card file
   `build/e-p2-v27/card/DCOLYMP/E0709999.BIN`.
2. The spec: `python3 -I "research_notes/E-P2 live view/build_sdk_e070.py" <absolute scratch> --base=builds/e-p2-v27-classic.json --name=e-p2-v27 --digit=7 --write`
   (needs `build/toolchain` and the classic spec; `make_parts.sh` rebuilds that).

**BATTERY % RAW redraw fix (2026-12-25, found by the mutation run before the flash).** `diag.c`'s redraw key was the mixed word with bit 0
forced on (`k | 1`, so that 0 could mean "nothing drawn"). That threw away bit 0 of the last word mixed in, the display's highest value since
power-on, so a change of that maximum alone from even to odd (4 -> 5, two panel sizes on output 4) left the panel showing the old value until
another reading changed (host repro: `diag_lines` gave `D0/5`, `diag_stale()` 0). Now `return k ? k : 1;`: every single reading changes the key,
and only a mix of exactly 0 or 1 share key 1. New suites `diagkey@e070` / `h_diagkey@e070` (`t_diagkey.c`, failed at check 5 on the old code)
and two `t_diag.c` checks. Byte difference to `cf0c4393…1606`: `key()` is one byte longer (`bne` + `mov 1` for `or 1`), so the SDK code after
it moves by 1 byte and its data by 2; the other changed bytes of the `.text` op (0x6F340400, 5860 bytes, size unchanged by alignment) are
41 bytes of references to the moved code and data (calls to `diag_*`, `_weights`, the battery hook stubs' jumps, absolute data addresses, the registry
words), and the four hook sites `.battcap` 0x6F1E2120, `.battmark` 0x6F3A5374, `.battop` 0x6F48F824, `.batticn` 0x6F3A825C, whose call or jump
displacement into the moved stubs changes by one. Every object but `12_diag.o` is byte-identical (`14_mark.o` differs only in the unused
in-place field of a RELA relocation). The first build rebuilt from commit 4942522 gives `cf0c4393…1606` again, so the difference is the fix alone.

**The two halves meet at the grey rules, compatibly (V, 2026-12-25).** #135 changes only condition 19's word of the condition table
0x6F411744 (listed by FACE DETECT 364 alone); #136's rows repoint the grey records of PEAKING 266, PEAKING LVL 401 and ZEBRA 30
(0x6F412394, 0x6F4125B0, 0x6F412604) to copies of their lists without condition 10 (ART), lists that hold no 19. No byte is written by both.
The first gate run failed two rows because each half's check required stock where the other half changes something: the face-detection
check required the rule tables to equal stock, and the rows check R2 required the stock getter log for 364, where #135's getter reads the
AF mode (prm 0xC021) first by design. Each check now accepts exactly that change (`fdmf.mjs` `rowsArtRecord`, `rows.mjs` `fdRead`); seven
broken images are refused (`fdmf.test.mjs`: a rows list that drops another condition or lists 19, FACE DETECT's own record changed, another
item repointed, another condition word, fdget2 treating S-AF as MF, the info site back to stock). CRAP: `checkRows` 12.0, `tablesAsStock` 11.0.

## Mutation testing, 2026-12-25 (E-P2 2.7 candidate)

Owner-approved run before the first flash, branch `board/ep2-27-mut`. Every heavy job went through `heavy.sh`, one at a time; mutmut 3.10.0 (uv,
CPython 3.12), C with `sdk/tools/cmut.py`. Scope: the code that changed for this candidate and for #179. Unchanged functions of the same files were
covered by the E-P1 release-wide run of 2026-12-24 (`issue-164-release-2.7.md`) and were not repeated.

**Result: one firmware bug found, the BATTERY % RAW redraw key ("BATTERY % RAW redraw fix" in the Builds section). It was fixed and the candidate
rebuilt before any flash.** All numbers are for the fixed code. **equiv** = the mutant cannot change behaviour.

| file or project | mutants | killed first run | killed now | left | timeouts | score | workers |
|---|---|---|---|---|---|---|---|
| `features/batt/diag.c` (all) | 156 (157 before the fix) | 97 / 157 | 146 | 10 equiv | - | 93.6 % | 2 |
| `features/ov/ov.c` (from `ov_rows` to the end of the file) | 144 | 132 | 135 | 9 equiv | - | 93.8 % | 2 |
| `features/canary/canary.c` (all) | 72 | 60 | 68 | 4 equiv | - | 94.4 % | 2 |
| `sdk/build.py` `with_digit`, `build` | 245 | 241 | 243 | 2 equiv | 0 | 99.2 % | 2 |
| `tools/make.py` `shown_version`, `gate_version`, `check_version`, `check_pen`, `build`, `main`; `release_check.check` | 486 | 437 | 478 | 8 equiv | 0 | 98.4 % | 2 |
| E-P2 live view: `build_sdk_e070.py`, `rows_e070.stub_source` | 540 | 459 | 516 | 24 equiv | 0 | 95.6 % | 2, survivors again at 4 |
| E-P2 face detect MF: `build_fdmf2_e070.py` | 526 | 462 | 507 | 19 equiv | 0 | 96.4 % | 4 |
| E-P1 overlay toggles: `build_rows.main`, the lines #179 changed (by hand) | 11 | not run | 11 | 0 | - | 100 % | 1 |
| E-P2 port: `area_fn.py`, `port_ep2.main`, `setup_placement`, `sdk_map.py` | 3122 | 2429 at 4 workers, not relied on (shared scratch files) | 3038 | 84 equiv | 2 (endless loops, counted as killed; run at 2 workers) | 97.3 % | 2 (clean rerun); 405 of `sdk_map` kept from the 4-worker run |

The porter's 2 timeouts are `refs_to`'s search restarting at 0 (an endless loop). The 405 `sdk_map` kills kept from the 4-worker run were not repeated:
the shared-file race touched only tests that assemble (`asm1`, `area_vig.link`), so a false kill there is unlikely but not ruled out.

`cmut.py` counts a mutant as killed when a suite fails or hangs and does not separate the two. For ov.c the three late kills, and for canary.c the
eight, were confirmed mutant by mutant against the new or named test, not by a second whole run. `build_rows.main` cannot run inside mutmut (two full
builds a test): the 11 hand mutants are the lines #179 changed.

**E070 and E068.** ov.c and canary.c ran against the suites of both bodies, diag.c against the E070 ones (the row exists only there).

### Survivors

| mutant | change | triage |
|---|---|---|
| diag.c 28, 41 | `>` / `<` -> `>=` / `<=` in the maxima and the minimum | equiv: equal values give the same result |
| diag.c 56 (x2) | `bpct_now() << 24` -> `>> 24` / `<< 25` | equiv: the percentage changes only with a new sample or the class, and both are in the key; 100 < 128, so no bit is lost at 25 |
| diag.c 76, 84 (x2) | `d[5]` -> 6; `n < 5` -> `<= 5` / `< 6` | equiv: every value is 16 bits, at most 5 digits |
| diag.c 101 | padding one character further | equiv: the terminator overwrites it |
| diag.c 138 (x2) | `out[3]` of a parameter | equiv: a parameter's first dimension has no effect |
| ov.c 158, 162 (x4) | outline loops start at 1 or end one early | equiv: probe outlines only; both loops draw each corner |
| ov.c 194, 229 (x2), 276 (x2) | `ov_refresh` arguments 1 -> 2, 0 -> 1 | equiv: `all` is a truth value; bit 1 is OV_PEAK, no widget; with no widget `all` is not read |
| canary.c 18 (x2) | size and value of the unused fourth weight | equiv for the self-check: the loop reads three. (`shown_version` reads the 0x40: the gate and `make.py` would refuse 0x41) |
| canary.c 23, 28 | `init_ran` / `tick_ran` = 2 | equiv: truth values |
| `build.build` 45, 169; `release_check.check` 7 | `FIRMWARE`, `BUILDS` | equiv: case-insensitive file system |
| `make.check_pen` 36, 38 | default of the body table `None` | equiv: only tested for truth |
| `make.check_pen` 84 | default note `"XXXX"` | equiv: it does not hold `src/vig_ep2.S` either |
| `make.gate_version` 27, `shown_version` 8 | slice `+ 3` -> `+ 4` with step 2 | equiv: bytes 0 and 2 either way |
| `make.shown_version` 26 | stub slice one byte longer | equiv: only the first 13 bytes are read |
| `make.shown_version` 44 | `find` -> `rfind` | equiv: more than one match is refused |
| live view `adapt` 126, 137, 145, 151, 158, 161 | replace count removed or 2 | equiv: the recipe has each line once |
| live view `adapt` 95, `marks_body` 75 | `// 2` -> `/ 2` | equiv: whole bytes of hex |
| live view `build` 16, 17, 36, 41; `main` 77; `marks_body` 4, 5, 23, 24, 29, 39, 44, 47, 58 | file names: scratch name, upper or lower case | equiv: used consistently, or the file system ignores case |
| live view `marks_body` 36 | `ld -T` -> `-t` | equiv here: `ld` reads the script as an input file and gives the same bytes |
| `rows_e070.stub_source` 12 | `cmp` / `d1` in capitals | equiv: the assembler gives the same bytes |
| fdmf `assembled` 9-16, `main` 18 | scratch names, `FIRMWARE` | equiv: used consistently; case |
| fdmf `code` 28, 49, 91, `ops` 61, 69, `u16` 8, `u32` 8 | signed instead of unsigned | equiv: the values are below the sign bit |
| fdmf `code` 94 | `and` -> `or` in the length assertion | equiv: both sides are true for the fixed code, whose bytes a test pins |
| fdmf `words_into` 48, 54 | `\x6F` for `\x6f`; no `re.S` | equiv: the same byte; the pattern has no unescaped `.` |
| port `area_fn.assemble`, `code` (25) | scratch and source file names in other case or with `XX`; `t in "XXtTXX"`; `ld -t` | equiv: used consistently; case-insensitive file system; the same characters plus X; `ld` reads the script either way |
| port `area_fn.one_row` 7, 20; `pairs` 6; `picker_element` 20, 35; `ports` (signed packs) | signed instead of unsigned | equiv: the values are below the sign bit |
| port `area_fn.one_row` (range 4) | reads a fourth state | equiv: read, never used |
| port `area_fn.one_row` (padding `None` / 256) | the pad byte | equiv: every part is already word-aligned, the pad never runs (`None` would raise) |
| port `area_fn.ports` (`E2["SD"][1]` for the one-row recipe) | descriptor 42 instead of 41 | equiv on E-P2 1.3: the recipe copies its template and states by value, and the two descriptors' are equal (the whole part spec is unchanged) |
| port `area_fn.ports` (`P2.at(.., 5)`), `0x82` -> 131 | the stock bytes a patch checks against; one more byte of the gate's layout | equiv: the check reads the bytes it compares with; the extra byte has the same layout on both bodies |
| port `area_fn.picker_element` 43, 69; `check_calls` (message) | the stock record set from lists 1, 3, 3 or with `or`; `form2(None)` in a refusal text | equiv for E-P2 1.3 (inferred from survival): every needed shape is in lists 1 and 3; message text |
| port `area_fn.ports` (mkdtemp prefix / folder) | scratch folder name | equiv |
| port `port_ep2.main` 42 | `FIRMWARE` | equiv: case-insensitive file system |
| port `sdk_map.locate` 89, 92, 93 | the `I` / `U` grade text when no method agrees | equiv: `methods` always holds the method that gave the winning answer |
| port `sdk_map.call_index` (scan end +-) | the last bytes of block 0 | equiv for these images (the table test pins every row) |
| port `sdk_map.refs_to` (back order, `+ 5`, `i + 2`) | where the instruction before a word is searched; overlapping matches | equiv for the E-P1 table: the same instruction starts are found (pinned by the table test) |
| port `sdk_map.main` (json `default`, separator) | `default=None`; `"XX; XX"` | equiv: no value needs `default`; no row has two E-P2 call forms |
| port `sdk_map.map_cell` 1 | (docstring line) | equiv |

### Tests added

- `t_diagkey.c` (`diagkey@e070`, `h_diagkey@e070`): the redraw key from power-on. Failed at check 5 on the old code.
- `t_diag.c`: the display value as shown, no fourth line. `t_widgets.c` `test_diag`: RAW through the compositor.
- Host canary suites at digits 0 and 9; `with_digit`'s refusal in full.
- `test_tools.py`: the version given to the live check, final names, table at the region's start, the vignette run's `check=True`.
- `test_build_sdk_e070.py`: among others, `builds/e-p2-v27.json` must be exactly what the builder makes over the classic half.
- `test_rows.py`: `write=False` leaves `builds/` alone. `test_fdmf2_e070.py`, `test_area_fn.py`, `test_port_ep2.py`: whole part specs with notes, refusals on
  another stock, tool failures, messages.

### Faults of the test set-up

- **Shared scratch files.** `port_ep2.asm1` and `area_vig.link` write fixed names into `build/ep2-port`. Parallel workers could read each other's files, so
  the porter's first run (4 workers) could hold false kills. Its `conftest.py` now gives each process its own folder.
- **A test that overwrote its own reference.** `test_sdk_map_main` wrote `sdk_map.json`, which a new test then compared with. It writes to a temporary folder
  now. The committed table was also out of date: four battery symbols were missing; no other row changed and no build reads it.
- **Skipped tests hide gaps.** `test_the_e070_digits_are_read_at_its_own_sites` skips when `tools/firmware` is missing in mutmut's copy: 25 of the first 49
  survivors in tools/ came from that. Link `firmware` and `builds` into `tools/` for a run.
- **Caches filled before mutmut forks** hid mutants again (`sdk_map._IDX`, `EP2_ONLY`); the new tests start from empty ones.

### CRAP (threshold 30)

No function is over 30.

| code | highest | tests |
|---|---|---|
| SDK C | `osd_text` 14.0, `ov_refresh` 13.0, `ov_rows` 10.0 | 52 / 52 simulator and host suites |
| sdk/build.py | `check_hook` 10.0 (`with_digit` 6.0) | 85 passed |
| make.py, release_check.py | `verify` 20.0, `build` 16.0, `check_pen` 11.0 | 80 passed, 3 skipped |
| E-P2 live view | `adapt` 18.0 | 46 passed |
| E-P2 port | `area_fn.ports` 25.0 | 123 passed |
| E-P2 face detect MF | `check_stock` 9.0 | 19 passed |
| overlay toggles | `grow_screen` 9.0 | 32 passed, both rebuilds included |

### Closing checks

| check | result |
|---|---|
| `make.py builds/e-p2-v27.json` (unpinned, the gate runs) | `4ba1020e…598c`, 168 / 168 |
| `artvig-run.mjs builds/e-p2-v27.json` | 23 / 23 |
| `make.py builds/e-p1-v27.json` | `e551666f…1a7b`, 13 / 13 (needs the built `build/e-p1-v26`) |
| `release_check.py` | 73 pinned builds, 0 failed, 0 skipped, `e-p1-v27-beta1` included |

Only tests, test configuration, documents and `sdk_map.json` changed after the rebuild.

### Not mutated

- **Assembly:** the E070 block of `sa.S`, `mark.S`, `batt_cap.S`, `entry.S`, the Fn and face-detection sources. `cmut.py` mutates C only.
- **JavaScript:** no StrykerJS in this repository, and it was not set up. A run would cover the checks the gate relies on: `emulator/ep2/` widgets, version, fdmf,
  `rows.checkRows`, the marks frame, `live.runKeys` / `keyChecks`, the artvig-run image, and `emulator/ep1/` select and version. Their only proof today is the
  broken images each check refuses.
- **The rest of `build_rows.main`:** covered by the rebuild tests, which compare the whole spec.
