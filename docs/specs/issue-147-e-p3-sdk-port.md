# #147 [E-P3][2.7] E-P1 2.7 features on the E-P3: SDK port plan and per-feature specs (research, 2026-12-23)

Issue: https://github.com/Ilia/pen-ep-mods/issues/147. Milestone E-P3 2.7 (owner, 2026-12-23: E-P3 at parity with E-P1 2.7 without the
lens ring; level gauge #53 not planned). Body: E-P3, E085 fw 1.6 (`OLY_E_085_1600_0000_0000.BIN`), TruePic VI, block 0 runtime base
0x6E601420, block-0 offset = address - 0x6E601420. Sections 1–14 describe the original research.
Sections 15–16 record the E085 implementation. No camera test yet.
Labels: **V** read from bytes or disassembly (every V row of this spec is re-checked by
`python3 -I "research_notes/E-P3 live view/e3lv.py" check`, 72 claims), **I** inferred (reason given), **U** unknown (what settles it).
Sibling specs: #140 peaking (`issue-140-e-p3-focus-peaking.md`), #141 zebra (`issue-141-e-p3-zebra.md`), #146 face detection in MF
(`issue-146-e-p3-face-detect-mf.md`). Non-live-view symbols (settings, info, menu tables, text table, #89 contract, rows.S hooks) are the
E-P3 baseline map's (#138, `issue-138-e-p3-baseline-site-map.md`); this spec names what it needs from there in section 7.

Evidence sources: the stock files (E085, and E086 = E-PL3 fw 1.6, the E-P3's sibling of the same release), fovea's E-PL3 tables
(github.com/leanderkuehnel0/fovea, MIT, commit 0f6a562: `sdk/arch/epl3/firmware.toml`, `fovea_body.h`, `sdk/docs/hud.md`; its addresses
are E086 and are translated by masked twin search, `e3lv.py twin` / `data`), and the E-P1 2.7 sources in this tree.

## 1. E-P1 reference

E-P1 2.7 = **`e-p1-v27-overlays14`** (board/49, sha256 `f46cb690…d220`, 572 ops): on `e-p1-v27-fnar` (2.6 + 2:1 #57 + crop-aware
peaking #163 + aspect on Fn #66) it adds #17 film name, #41 focus meter, #42 battery percentage (with the stock battery icon hook),
#49 compositor, #50 saved OFF / ON rows over the #89 menu contract, #51 clean view. Sources:

| Part | E-P1 files | Spec |
|---|---|---|
| SDK layer | `sdk/` (`fw_api.toml`, `layout.toml`, `gen_fw.py`, `gen_ld.py`, `build.py`, `hook/entry.S`, `hook/tick.c`, `rt/*`, `include/*`) | #84 |
| compositor | `sdk/features/ov/ov.c`, `ov.h` | #49 |
| rows | rows.S hooks, info ids 7040-7042 (#89 contract) | #50, #89 |
| film name | `sdk/features/film/film.c`, `rt/osd.c` (camera LV font, ink spacing) | #17 |
| focus meter | `sdk/features/meter/meter.c` | #41 |
| battery | `sdk/features/batt/batt_cap.S`, `pct.c`, `mark.S` | #42 |
| marks | `research_notes/E-P1 screen aids/src/sa.S` (HOLES, CROP, GUARD) | #140/#141 E-P1 (#38-#40, #43), #10, #163 |
| clean view | `ov.c` (info 40, LV_LAYOUT) | #51 |
| 2:1, Fn aspect | aspect tables and Fn stepper (data and small stubs) | #57, #66 |

## 2. E-P3 architecture facts (what differs from the E-P1)

### 2.1 Code space: the E-P3 loads block 0 in segments (V) and has a code region only after one extra op

The E-P3 does **not** copy block 0 whole. The reset code copies segments with 0x6E601D7C (a0 flash, a1 RAM, d1 length), and the user
start-up task copies more later with 0x6E62A4FC (V, code 0x6E601735-0x6E601916 and 0x6E709D01-0x6E70A168):

| Segment (RAM) | Loaded by | End / length from |
|---|---|---|
| 0x6E610000-0x6E69827C (vector pages, kernel) | reset, 0x6E601774 | immediate 0x6E69827C (0x6E60174D) |
| **0x6E69E000-0x6EA6C974 (main code: MOV task, display, battery, face, settings)** | reset, **0x6E601916** | **immediate 0x6EA6C974 at 0x6E60190A, its only use** |
| 0x6EAEEE00-0x6EB012B0 (.data image, then copied to RAM 0x60348B80 at 0x6E6017F5) | reset | 0x6EB012B0 (0x6E601735) |
| 0x6EB07200-0x6EB08DFC | reset | 0x6EB08DFC |
| 0x6EB09A00-0x6EF00964 (user code A: GUI, menus) | USTART, 0x6E709D1C | 0x6EF00964 |
| 0x6EFB8A00-0x6F1E9288 (user code B: GUI library, cw_updateDisplay, osddraw) | USTART, 0x6E709DF4 | 0x6F1E9288 |
| 0x6F1FEA00-0x6F2F4F84, 0x6F2FFA00-0x6F35EA78 (C, D) | USTART, 0x6E70A0E9, 0x6E70A168 | immediates |
| 0x6F362E00-0x6F3633A0 | reset | 1440 |

RAM and file are linear (`flash address = RAM - 0x2E341400`, e.g. 0x4035CC00 -> 0x6E69E000). **Every 0xFF gap between segments
(0x6EA6C977-0x6EAEEE00, 533,641 B, and the smaller ones the #138 map lists) is never copied**: image bytes placed there are not in RAM.
fovea uses the RAM of the first gap at run time on the E-PL3 (its payload is loaded from the card to 0x6EA70000-0x6EAEA000, "clean in
two short camera runs"), which says the firmware does not use that RAM (I for the E-P3: same code and layout).

**The E-P3 code region (claimed in `docs/specs/README.md`):** the baseline map (#138 section 12) found the same load map
independently and names two routes: **route A**, 1,239 B of dead debug-printer code in segment 1 (0x6E87A677-0x6E87AB4E, op R0 at
0x6E87A518; #139, #143 and #146 use it), and **route B**, this op, behind its data-only load probe **P1 `e-p3-v27-loadprobe`** (BODY
line read from 0x6EA7F000). The SDK image needs route B (5-16 KB). One op **R** raises the main segment's copy end:
0x6E60190A `fc cd 74 c9 a6 6e` -> `fc cd 00 00 a8 6e` (end 0x6EA80000, +79,500 B). Then file bytes 0x6EA6C974-0x6EA7FFFF are in RAM
after every reset (code and initialised data), on the update path too (the reset loader runs before the update decision), and RAM
0x6EA80000-0x6EAEEE00 stays a not-loaded hole for run-time buffers. Op R is identical in every E-P3 code build. The init-pointer table
that ends the main segment (0x6EA6C928, 19 entries, read with an explicit count 76 at 0x6E62416A) is not affected (V).

| Range | Use | Spec |
|---|---|---|
| 0x6EA6C980-0x6EA6CFFF | small stubs of other E-P3 specs (#146 uses #138's route A instead, 0x6E87A900, so it needs no load probe) | unclaimed |
| 0x6EA6D000-0x6EA74FFF | SDK `.text` (32 KB; E-P1 2.7 uses about 5.3 KB: `.text` 4,116 B + rows 384 B + sa_body 764 B) | #147 |
| 0x6EA75000-0x6EA76FFF (0xAEA75000 alias) | SDK `.data`, `.data_b`, canary bytes | #147 |
| 0x6EA77000-0x6EA7FFFF | left for the E-P3 menu / rows code (#138, #89) | #138 to claim |
| RAM 0x6EA80000-0x6EA9A3FF (0xAEA80000, not loaded) | the overlay plane, 448 x 240 B (section 2.3) | #147 |
| RAM 0x6EA9A400-0x6EAB47FF | second private plane in BODY 1.O | #147 |
| RAM 0x6EAB4800-0x6EABA04F | two pairs of [full-resolution label tiles](issue-211-e-p3-ten-art-slots.md#full-resolution-battery-and-film-name) | #211 |
| RAM 0x6EABA050-0x6EAEEE00 | unclaimed run-time RAM | |

### 2.2 Live-view hook: the mov task's wait wrapper, the E-P2 form (V)

| Fact | E-P3 | E-P1 | Label |
|---|---|---|---|
| Mov task loop (task entry `movm [d2,d3,a2]`) | 0x6E89AD71; at the top of every pass `call 0x6E89AF67,[],12` (0x6E89AD7C, the only caller, no pointer to it) | 0x6F52F9A3, `call 0x6F52FB4E,[a2],12` | V |
| Wait wrapper entry, 9 bytes of whole instructions | **0x6E89AF67 `00 42 08 fc a4 70 5e 60 60`** = `clr d0; mov d0,(8,sp); mov (0x60605E70),d0`; next instruction 0x6E89AF70; no branch into 0x6E89AF68-0x6E89AF6F (disassembly 0x6E89AE00-0x6E89B100, d16/d32 scan) | 0x6F52FB4E `3e 52 98 fc cc 61 d8 d7 0a` | V |
| Time-out cell | **0x60605E70**: **1000** at THROUGH_START (0x6E89B14A) and at 0x6E89C2AE, **-1** at task init (0x6E89AB46), THROUGH_END (0x6E89B161) and 0x6E89C232; read only by the wrapper (0x6E89AF6A) | 0x6025D328: 60 / -1 | V |
| Pass cadence | the loop wakes on event bit 1 (a frame: 0x6E8A80F0 ...) or bit 2 (a command: 0x6E89AF93), or after 1 s: once per live-view frame | every frame or 60 ms | V (loop), I (bit 1 = frame) |
| Through state | 0x60605E30 (1 after THROUGH_START, 10 in another state, 0 at init) | | V writes, I meaning |
| Segment | main code (reset-loaded); the task runs only once USTART has created it | seg B | V / I |

Hook: `jmp lv_entry` + 4 `nop` at 0x6E89AF67; `lv_entry` calls the C chain and then replays the three instructions **with the same sp**
(the replayed `mov d0,(8,sp)` writes the wrapper's frame) and jumps to 0x6E89AF70. The wrapper's frame is `call ...,[],12`: it saves no
register, so the chain must keep d2/d3/a2/a3 (the C ABI does). **The live-view test is `RW(0x60605E70) == 1000`, not 60.**

### 2.3 The overlay plane: img3, the face / AF frame layer of TSK_DISP_FRAME (V), and how ours is shown

The E-P1 draws into the face-detection plane (320 x 240, 8 bpp, 8 RGB palette entries) shown by 0x6F520F17(kind, id). The E-P3 has the
same layer one generation on, as the display controller's **img3** (fovea: "img3: the face / AF frames, 8 bpp palette indices, index 0
transparent; above img1, below the OSD"):

| Fact | E-P3 | E-P1 | Label |
|---|---|---|---|
| Show / hide `(d0 kind, d1 id)`, `call ...,[d2],8` | **0x6E888ADE**: kind 1 / 2 = (first time: 0x6034BA18++ and the layer set-up 0x6E88F9D5) then post "img3 = id" to the DISPLAY task (0x6E88FAD1); kind 3 = img3 off; kind 4 = img3 off, restore (0x6E88FB35), 0x6034BA18 = 0. Callers: TSK_DISP_FRAME only (0x6E88CB71, 0x6E88CF45, 0x6E88CF7D) | 0x6F520F17, same kinds | V |
| Gate inside it | kinds 1 / 2 / 4 act only if `(0x60604755) == 2` (getter 0x6E88897F) | 0x6F5220CB: display state 5 / 6 | V code, U meaning of 2 (P0) |
| Plane geometry | pitch **448**, **240** rows, source width **360** on the TFT (0x6E88FA1B, `disp_dev` 1), 320 on other outputs (0x6E88FA23); 360 x 240 shown as 720 x 480 = 2 x 2 LCD pixels | 320 x 240 | V |
| Draw / clear (stock) | draw boxes 0x6EFBDAD7 (id, count, boxes, colour; index < 8), clear 0x6EFBDB5A (id: 26,880 words = 448 x 240) | 0x6F52F2C5 (clears and draws) | V |
| Palette | **0x6067CA08**, 8 x {R, G, B, pad} (the E-P1 format); stock init 0x6EFBE03C (once, from TSK_DISP_FRAME init 0x6E88C8A5): **0 = 0,0,0, 1 = 254,254,254 white, 2 = 0,255,0 green, 3 = 255,105,0 orange, 4-7 = 0**. Converted to YCbCr (19595 / 38470 / 7471, the E-P1 maths) and loaded in the layer set-up path (0x6E88F2DE-0x6E88F367) | 0x6025D1CC, 1 = white, 2-7 = 0 | V |
| Owner | TSK_DISP_FRAME (`TSK_DISP_FRAME` string 0x6E90DE42): allocates two group-0x1F buffers at its start (0x6E88CB03, ids at 0x606051F8 / 0x606051FA), draws face **and AF** frames into the back one, shows it with kind 2, frees both after kind 4 (0x6E88CF7A); shown buffer 0x6034C6B0; img3 shadow **0x6034CB18** (0 = none) | face task, 0x60266769 | V |

Indices 2 and 3 are stock colours on the E-P3 (green and orange AF / face frames): **our indices must be 4-7** (white 1 is shared).

How ours is shown (design, two candidates; P0 picks):

- **A (preferred): img3, our own buffer, direct flip.** Our 448 x 240 buffer at 0xAEA80000 (RAM hole, 2.1). The first show calls
  0x6E888ADE(1, 0) for the stock set-up (geometry, palette from 0x6067CA08) and then writes the img3 shadow 0x6034CB18, the img3 address
  register and the layer-enable bit 0x08 of 0x9A900030 under the display update hold (fovea's `fovea_ovl_flip` for img2, camera-proven
  on the E-PL3; `disp_hold_state` 0x6034CBE8, hold 0x9A900008, release 0x9A900004, the same constants in both bodies). Hide: kind 4
  only when we showed. Same data format and palette as the E-P1, so the shared C draws unchanged bytes. The DISPLAY commit
  `disp_hw_commit` **0x6E890479** (twin of fovea's 0x6E894246) writes the three image shadows 0x6034CB10 / 14 / 18 to the address
  registers **0x9A900038 (img1), 0x9A90003C (img2), 0x9A900040 (img3)** and sets the enable bits 0x20 / 0x10 / **0x08** for each shadow
  that is not 0 and whose width register (0x9A9000A4 / B0 / BC) is at least 16 (V, 0x6E890479-0x6E8904D9): a commit keeps our img3 while
  the shadow holds our buffer. U only: that the stock set-up's width register stays valid after TSK_DISP_FRAME's own kind 4 (P0).
- **B (fallback): img2 as fovea's peaking overlay.** `api_disp_Disp_LayerCustom` **0x6E857A2E** (`[d2,d3,a2,a3],0x54`, 6 callers, the
  twin of fovea's 0x6E85C22F) for geometry, then the same direct flip on img2 (shadow 0x6034CB14, address 0x9A90003C, enable 0x10,
  format register 0x9A900198 format 3 = 4 bytes / pixel ARGB, alpha shadow 0x60605B5C). No conflict with face / AF frames, but 4 bytes a
  pixel (a 360 x 240 buffer is 345,600 B: RAM 0x6EA80000-0x6EAD4600) and every plane write in the C code becomes a 32-bit palette lookup
  (section 5).

Ownership rule (both): our plane is shown only while TSK_DISP_FRAME shows nothing (`RW(0x6034CB18)` is 0 or our buffer) — the E-P1
FACE_OWNER rule. With #146 there are no face frames in MF; AF frames in S-AF / C-AF (half-press, target display) take the layer back,
and our widgets return after them. How often AF frames hold img3 in AF live view is **U** (P0 step).

### 2.4 Live-view frame buffers (for the marks and the meter)

| Fact | E-P3 | Label |
|---|---|---|
| Three display buffers 0xADA76300, 0xADB66300, 0xAD986300 (ROM table 0x6E9E6444), 0xF0000 apart: the **same addresses as the E-PL3** (0x6E9EA990) | V |
| Index 0x6060650C; flip table **0x606065B0**, 16 B entries {addr, x, y, u8} (setter 0x6E8A8675, 8 callers in the mov display path) | V |
| Buffer on screen = img1 shadow **0x6034CB10** | V (fovea `mov_img1_shadow` twin, 7 votes) |
| Format: YUYV (Y0 U Y1 V), 800 x 600, pitch 1600 (fovea `FOVEA_DISP_LV_PITCH`); E-P1 is Y0 Y1 Cb Cr, 960 x 240 samples, pitch 3840 | I for the E-P3 (same buffers and code as the E-PL3); **U** byte order and the picture rectangle per aspect: P0 reads them |
| Picture rectangle inside the buffer: x, y from the flip-table entry of the shown buffer; width / height from the pass (fovea reads the IMG_CTRL output area) | U (P0) |
| Magnified (CLIP) live view: `camtop_state` **0x605AED0D == 8** | V address (4 votes), I value (fovea) |

### 2.5 Context: MF, live view, output, screens

| E-P1 | E-P3 | Label |
|---|---|---|
| TAKEFCS_MF 0x601F79A5 == 1 | `take_focus` pointer **0x60575E04**, u8 at **+5** == 1 (0x6E7828B1 reads +5 and compares with 1, twin of E-PL3 0x6E783422; fovea camera: 1 = MF). A pointer: C needs `RB(RW(0x60575E04) + 5)`, never a fixed cell | V |
| TAKEFCS_LV 0x601F79AD == 1 | GUI live view: gui_sm **0x607147A8** (+0 super, +1 state; super 2 = every live-view screen, fovea) together with `RW(0x60605E70) == 1000` | V address (1 of 1 reference twinned), I values (fovea E-PL3) |
| fw_display_lcd() == 0 | `disp_dev` **0x60604754** == 1 (TFT); getter 0x6E888988 (`movbu (0x60604754),d0; retf`, 51 callers). 6..0xB HDMI (fovea). The E-P3 EVF (VF-2) value is U | V |
| info 40 (INFO style) == 0 "picture only" (#51) | gui state **0x09** STILL_OFF (fovea's state names: 0x03 basic, 0x04 histogram, 0x05 highlight & shadow, 0x09 image only, 0x0B level) | I (P0 confirms) |
| LV_LAYOUT 0x60240464 == 8 Live Control | a gui state outside {0x03, 0x04, 0x05, 0x09, 0x0B} while super == 2 (Live Control, Super Control Panel) | I (P0 records the values) |

### 2.6 Battery (#42)

| E-P1 | E-P3 | Label |
|---|---|---|
| Battery check 0x6F1E0FA5 (d0 raw, d1 mode), `[d2],8`, 2 callers | **0x6E73440E**, the same code (masked compare 0x36 bytes), callers 0x6E733DEB (mode 0) and 0x6E734384 (mode 1, or 0 when 0x6E734FCB() == 4) | V |
| entry 6 B `82 15 a5 01 c9 0a`; mode 1 -> 0x6F1E0FAB `call 0x6F1E09B9,[d2],8`; bne -> 0x6F1E0FB3 `call 0x6F1E1CB0,[],0` | **`82 15 a5 01 c9 0a`**; EQ1 **0x6E734414** `call 0x6E733EDF,[d2],8` (0x6E733EDF starts `mov 11,d0`); NE1 **0x6E73441C** `call 0x6E73502E,[],0` (starts `movhu (0x6055F474),d0`): d0 is reloaded at both exits, as on the E-P1 | V |
| raw limits RAM (0x601F3498 ...) | constants 1062 (0x6E734346) and 783 (0x6E73434C): the E-P3 raw scale differs from the E-P1 (fovea E-PL3: 9,770 µV a count, AC detection > 0x30F = 783) | V |
| A/D read 0x6F1E0CD1 | `bchk_ad_read` **0x6E73422C** `[d2,a2,a3],16`, 7 callers (channel 4 battery, 11 thermistor) | V (twin) |
| BATT_CLASS 0x601F34A0 (256 / 512) | **0x6055F46C** (getter 0x6E735001; fovea `power_src`: 0x100 AC or DC, 0x200 and 0x400 battery) | V |
| BATT_LEVEL 0x601F349E (100 / 75 / 50 / 1) | **0x6055F46A** u16 (getter 0x6E734FDD; read low byte by the API 0x6E86B83D, compared with 1 / 50 / 75 at 0x6EBC88E2) | V cell, I values |
| GUI battery mark 0x6F37CFD2: first instruction `call 0x6F351CD4,[],4`, returns 100 / 75 / 50 / 1 / 255 | **0x6EBC88C3** (entered `call ...,[d2],8` from 0x6EB8BD4F, which stores the result as GUI data **0x10A02**): `clr d2; call 0x6E86B820,[],4` (8 B), then: battery class (0x200 or 0x400) -> icon index from the level: > 75 -> 1, > 50 -> 2, > 1 -> 3, else 4; not a battery -> **0** | V |

### 2.7 Camera font (#17, #41, #42)

The E-P1 `rt/osd.c` reads the E-P1 live-view font table (0xAFC9AD5C, 11 x {LCD, large} descriptors, 96 glyph pointers each, glyphs: a
3-byte cell size {h-1:12, w-1:12} + format byte 1 + 4-bit runs). The E-P3 GUI is the TruePic VI GUI (fovea's): the UI font is reached
with `gpi_get_glyph` **0x6EFD30EB** (key {u16 font id, u16 size key, u16 char} -> {u16 w, u16 h, bitmap}; font id from `gpi_font_res`
**0x606812AC** +4 -> list word 0), glyphs are the same header with **format 0x09** (one byte a run: colour bits 7-6, length-1 bits 5-0),
and the live-view digits are images of format 0x03 (six 10-bit codes a u64) in the GUI image table (fovea `hud.md` 3.1). V for the
E-PL3 (fovea, camera), I for the E-P3 (twin of `gpi_get_glyph` V). So `osd.c` keeps its layout logic (row buffer, ink spacing, crop) and
gets an E-P3 glyph source and run decoder (section 5). The UI font is drawn at 32 px on a 720-wide canvas; on the 360-wide plane a glyph
is halved (one plane pixel = 2 x 2 LCD pixels): legibility of the halved UI font is **U** (P0 shows a sample line); the fallback is the
SDK's own 5 x 7 text (`rt/text.c`, camera-passed on the E-P1).

## 3. `fw_api.toml` for the E-P3 (every E-P1 row)

| E-P1 row | E-P1 | E-P3 | Frame / note | Label | Needed by 2.7 |
|---|---|---|---|---|---|
| fw_plane_clear | 0x6F52F2C5 | none needed: our buffer is cleared by C (`memset`); stock clear 0x6EFBDB5A(id) works on ids only | | V | no thunk |
| fw_plane_show | 0x6F520F17 | **0x6E888ADE** (kind, id) | `[d2],8`, 3 callers; kind 1 = set-up (path A) and 4 = hide | V | yes |
| fw_plane_gate | 0x6F5220CB | data cell **0x60604755 == 2** (getter 0x6E88897F `[],0` leaf `retf`) | | V | yes |
| fw_display_lcd | 0x6F5342AD | **0x6E888988** returns `disp_dev`; TFT = **1** (the E-P1 returns 0 for the LCD) | `[],0` leaf | V | yes (inverted test) |
| fw_get | 0x6F1C0401 | **0x6E630D6B** | `[d2,d3],12`, 1,986 callers, `set d1 = 0, a0 = 0` | V | yes |
| fw_info | 0x6F34CA1E | **0x6E85E1D8** | `[d2,d3],16`, 1,678 callers (the E-P1 frame is 12) | V | yes (#50 rows, #51) |
| fw_key_post | 0x6F1C201F | `appevent_post` 0x6EA6C8EA (#138 map) | | V (#138) | no |
| fw_buf_addr | 0x6F200057 | 0x6E76CB82 | `[d2,d3,a2,a3],44`, 130 callers | V | no |
| fw_dist, fw_keepalive, fw_take_ready, fw_lens_rec, fw_focal_mm, fw_stepper, fw_set, fw_timer, fw_timer_cancel, fw_defer, fw_file, fw_fn_code, fw_task_create, fw_lens_drive | E-P1 | not used by the 2.7 live-view features; #138 / later features map them (lens: `lens_attached` 0x60552206, `lens_obj_dst` 0x6055226C, V twins) | | | no |
| api_disp_Disp_LayerCustom (new) | none | **0x6E857A2E** | `[d2,d3,a2,a3],0x54`, 6 callers | V | path B only |
| `[[sym]]` SD_BODY, PEAK_BODY | v25 bodies | **none**: the E-P3 has no v25; the chain calls the E-P3 marks body directly | | | |
| LV_BACK | 0x6F52FB57 | **0x6E89AF70** | | V | yes |
| UPDATE_CHECK_NEXT (start-up stub) | 0x6F52072E | **none**: no start-up hook on the E-P3 (D2) | | | |
| BATT_CHK_EQ1 / NE1 | 0x6F1E0FAB / 0x6F1E0FB3 | **0x6E734414 / 0x6E73441C** | | V | yes |
| BATT_MARK_CLASS / BACK | 0x6F351CD4 / 0x6F37CFD9 | replay `clr d2; call 0x6E86B820,[],4`, back **0x6EBC88CB** | | V | yes |
| `[[data]]` MOV_TIMEOUT | 0x6025D328 (60) | **0x60605E70 (1000)** | | V | yes |
| TAKEFCS_LV | 0x601F79AD | gui_sm super **0x607147A8** == 2 (with MOV_TIMEOUT) | | V / I | yes |
| TAKEFCS_MF | 0x601F79A5 | **`*(u32 *)0x60575E04 + 5`** | pointer | V | yes |
| FACE_OWNER | 0x60266769 | img3 shadow **0x6034CB18** (0 or ours = free) | | V | yes |
| SHOWN_KIND | 0x6025B909 | our own state byte (path A) / 0x6034BA18 (stock set-up done) | | V | yes |
| PALETTE | 0x6025D1CC | **0x6067CA08** (same format; entries 4-7 ours) | | V | yes |
| LV_BUF_IDX (+ FRAMES 0x6F595BE0) | 0x6025D664 | index **0x6060650C**, table 0x6E9E6444; shown buffer **0x6034CB10** | | V | yes (#41, marks) |
| LENS_PRESENT | 0x601E754E | 0x60552206 (u16) | | V | no |
| BATT_LEVEL | 0x601F349E | **0x6055F46A** | u16 | V | yes |
| BATT_CLASS | 0x601F34A0 | **0x6055F46C** | u16 | V | yes |
| FOCAL_NOW, LENS_REC, KEY_HELD | E-P1 | not needed for 2.7 | | | no |
| new data | | `disp_dev` 0x60604754, camtop 0x605AED0D, flip table 0x606065B0, img2 shadow 0x6034CB14, img2 alpha 0x60605B5C, hold state 0x6034CBE8, frame palette 0x6067CA08, frame-plane width 0x6067C59A, gui_sm 0x607147A8 | | V | yes |

Evidence for the frame / register list column comes from the callers' own `call` bytes (`e3lv.py`; the generator's `check_stock` will
re-check them, section 4).

## 4. `layout.toml` for the E-P3, and what gen_ld / gen_fw / build need

| E-P1 region | E-P1 | E-P3 |
|---|---|---|
| core (code) | 0x6F334200, 0x1E00 | **0x6EA6D000, 0x8000** (loaded by op R) |
| data_a / data_b | 0xAF339E00 / 0xAF339E90 | **0xAEA75000, 0x1000 / 0xAEA76000, 0x1000** (loaded: initial values come from the image, no `.bss` rule kept) |
| canary_bytes | 0xAF339E5F, 0xAF339E90, 0xAF339FBF | last byte of data_a, both ends of data_b (0xAEA75FFF, 0xAEA76000, 0xAEA76FFF) |
| startup (hook) | 0x6F1B1A00, 0x20 | **none** (D2) |
| lvhook | 0x6F52FB4E, 9 | **0x6E89AF67, 9**, replay `004208fca4705e6060` |
| battcap | 0x6F1E0FA5, 6 | **0x6E73440E, 6**, replay `8215a501c90a` |
| battmark | 0x6F37CFD2, 7 | **0x6EBC88C3, 8**, replay `08dd5c2fcaff0004` |
| new: loader (op R) | none | **0x6E60190A, 6**, `fccd74c9a66e` -> `fccd0000a86e` |
| new: plane (RAM only, not in the image) | 0xAEE20000 (stock face buffer) | **0xAEA80000, 448 x 240** (path A) |
| keep_out | E-P1 ranges | 0x6EA6CA00-0x6EA6CFFF (#146 and small stubs), 0x6EA77000-0x6EA7FFFF (#138 reserve) |

Parameterisation (to write before the first E-P3 SDK build):

1. **Per-body tables.** `sdk/bodies/e-p1/{fw_api,layout}.toml` (today's files, moved) and `sdk/bodies/e-p3/{fw_api,layout}.toml`; a
   recipe names its body (`body = "e-p3"`). `VERSIONS` keeps one `api_table` hash per body.
2. **gen_fw.py:** the stock file, its sha256, the block-0 base (0x6F191420 / 0x6E601420) and offset come from the body; `check_stock`
   scans that body's block 0 (frames, caller counts, signature bytes); new row fields: `ret_inverted` is not needed (the TFT test is
   done in C), `leaf` already exists.
3. **gen_ld.py:** the section list is fixed today (`.startup .lvhook .battcap .battmark`) and `ENTRY(s0_startup)`: make both come from
   the layout (a hook region declares its section; no `.startup` on the E-P3; `ENTRY` = the first hook's symbol). Add region kind
   `"op"` for op R (written by the builder, not linked) and `"ram"` for the plane (declared so that `keep_out` / overlap checks see it,
   no bytes written). The simulator `harness` origin (0x6F350000) becomes a layout field.
4. **build.py:** base build and stock per body; the "hook site whose stock bytes are not the replayed ones" check works unchanged with
   the E-P3 replay bytes; a new check that op R is present whenever any linked section lies above 0x6EA6C974 (and that every linked
   byte is below the R end). The reproduction gate (`s0-repro.toml`) stays E-P1 only.
5. **fw.h / sdk.h:** `PLANE`, `PLANE_W` (360 on the TFT), `PLANE_PITCH` (448; the E-P1 has pitch = width 320), `PLANE_H` 240, the
   palette indices (`PAL_WHITE` 1, `PAL_PEAK`, `PAL_ZEBRA`, `PAL_OUTLINE`, `PAL_WARN`: E-P1 2, 3, 4, 5; E-P3 4, 5, 6, 7), and context
   macros `LV_ON()`, `AF_IS_MF()`, `OUT_IS_TFT()`, `PLANE_FREE()` per body.

## 5. Shared C and assembly: unchanged, changed, new

| File | E-P3 | Why |
|---|---|---|
| `hook/tick.c`, `rt/rt.c` | unchanged | no body address |
| `rt/text.c` (5 x 7) | unchanged but for `PLANE_PITCH` in the row address (today `PLANE_W`) | pitch 448 != width 360 |
| `hook/entry.S` | E-P3 variant: no `.startup`; `lv_entry`: `call _sdk_lazy_init` (once, flag in `.data`), `_sdk_pre`, `_sdk_owner`, the E-P3 marks body if the owner returned 0, `_sdk_post`, replay the 9 bytes, `jmp LV_BACK` | no v25 chain, no start-up site |
| `features/ov/ov.c` | `ov_context_ok` -> the context macros; `ov_palette` -> `PAL_*` indices; layout rects for the 360-wide plane; `OV_INFO_STYLE` / `LV_LAYOUT` tests -> gui-state macros (2.5) | context cells and palette differ |
| `features/canary/canary.c` | unchanged logic, E-P3 canary bytes; at the first live-view pass instead of start-up | no start-up hook |
| `rt/osd.c` | split: layout (row buffer, ink spacing, crop) shared; glyph source and run decoder per body (E-P1 fmt 1 4-bit runs from the table; E-P3 `gpi_get_glyph` fmt 0x09 8-bit runs, halved) | 2.7 |
| `features/film/film.c` | the text table address and the six look slots and text ids per body (#138: E-P3 text table, the 10 art filters and the 1.10 film slots) | different looks and tables |
| `features/meter/meter.c` | frame addressing per body: shown buffer = `RW(0x6034CB10)`, Y of pixel (x, y) at `x*2 + y*1600` (YUYV), the window in picture coordinates from the flip-table x / y (U byte order and rectangle: P0) | YUYV 1600 pitch |
| `features/batt/batt_cap.S` | unchanged source; the E-P3 `[[sym]]` values | same code |
| `features/batt/pct.c` | `BATT_FULL`, `BATT_LOW`, `BATT_WARN` per body (E-P3 scale: the check's own limits are 1062 and 783; calibrate on the camera with the P0 / stage-A log, as #42 did on the E-P1); class test `== 0x200 \|\| == 0x400` | scale and class values |
| `features/batt/mark.S` | E-P3 variant `mark_e085.S`: at 0x6EBC88C3; level (`0x6055F46A` low byte) <= 1 -> stock; BATTERY % row ON -> `clr d0; ret [d2],8` (index 0, no icon: U whether the GUI then shows nothing, P0); else replay `clr d2; call 0x6E86B820,[],4; jmp 0x6EBC88CB` | the E-P3 returns an icon index |
| `sa.S` (marks) | E-P3 body `sa_e085.c` (C, not hand assembly): the cell loop over the shown YUYV buffer into the 448-pitch plane, indices `PAL_PEAK` / `PAL_ZEBRA`, HOLES lists for the widgets, GUARD on the picture rectangle; see #140 / #141 | frame and plane formats differ |
| plane path (new) | `plane_e085.c`: show (stock set-up 0x6E888ADE(1, 0), then the direct flip), hide (kind 4), `PLANE_FREE()`; path B variant behind `-DPLANE_IMG2` | 2.3 |

Assumption to keep in the tests: every C function the hook calls is `void f(void)` / `int f(void)` (E-P1 rule; the E-P3 wrapper frame
has 12 bytes, of which (8,sp) is written by the replay after our calls: nothing of ours may live there).

## 6. Per-feature E-P3 notes

| Feature | E-P3 design | Depends on | Label of the gating facts |
|---|---|---|---|
| #49 compositor | ov.c over plane path A (B fallback); owner rule = img3 free; hide = kind 4 when we showed | 2.2, 2.3 | V sites, U path (P0) |
| #50 rows | FILM NAME, FOCUS METER, BATTERY % rows: the #89 menu contract on the E-P3 and the row info ids | #138 (menu tables, rows hooks) | from #138 |
| #17 film name | film.c with E-P3 looks and text ids; osd.c E-P3 glyph source; rect on the top row right of the mode icon (E-P3 icon positions **U**: P0 photo) | 2.7, #138 text table | U font legibility (P0) |
| #41 focus meter | meter.c on the YUYV buffer, window inside every aspect's picture, MF only (`AF_IS_MF()`) | 2.4 | U format (P0) |
| #42 battery % | batt_cap.S at 0x6E73440E (V), pct.c with E-P3 scale (calibration log), mark_e085.S at 0x6EBC88C3 (V); shown only on battery power (class 0x200 / 0x400) | 2.6 | V sites, U curve (camera log), U index-0 icon (P0) |
| #51 clean view | hide all of ours in gui state 0x09 (image only) and outside the still live-view states (Live Control, Super Control Panel) | 2.5 | I (P0 confirms) |
| #57 2:1 | the aspect itself is #145's (five ratio-table copies, #138 3.7); live-view side here: the marks GUARD uses the picture rectangle of the shown buffer, not a fixed 4:3 one | #145, 2.4 | U rectangle per aspect (P0) |
| #66 aspect on Fn | the Fn stepper and key codes are #138 / #144's (Fn key code U there); live-view side: nothing beyond #57's GUARD | #138 | |
| #10 low-light peaking, #163 crop-aware peaking | in #140 | #140 | |
| #53 level gauge | not planned (owner) | | |

## 7. What this needs from the E-P3 baseline map (#138)

`fw_info` semantics for the row storage (E-P1 info ids 7040-7042 written by rows.S), the #89 menu contract on the E-P3 (dormant or free
settings for PEAKING / PEAKING LVL / ZEBRA / FILM NAME / FOCUS METER / BATTERY %: E-P1 settings 264, 399, 30 and the info ids), the
text table (block 1, 0x59CD54, #138 3.2) for the film names, the E-P3 look slots (10 art filters, 1.10 films), Fn key codes for #66.
If #138 has not mapped one when a build needs it, the build's spec maps it and notes it for #138 (none was needed for #146).

State on 2026-12-23 (#138 section 14, read from its tree): the E-P3 menu engine is the E-PM2's (settings by id through `fw_info` /
`fw_info_set` 0x6E85E22A, check lists, a Custom Menu item table 0x6F1DAAAC of 16-byte rows, row constants `cmp 72` / `cmp 73` in the
page code). Mapped V: the item table, its 9 loads and data word, the row constants. Still to map (static, not camera): the child list /
page records, the list descriptors and value -> text lists, a dormant setting id per row, the run-time row text. #138 hands these to
the #147 builder (with the E086 pair map); section 7.1 keeps what this spec found towards them.

**So the builds are staged on the rows (D5):** every live-view build of this spec, #140 and #141 first ships with **build-time
defaults** instead of rows (the E-P1 #49 D2a rule: `-DPEAK_DEFAULT`, `-DPKLVL_DEFAULT`, `-DZEBRA_DEFAULT`, `-DOV_DEFAULT` baked into
`.data`, one build per default set for the camera test), and the rows are added by a later build once the row pieces above are mapped
(the E-PM2 recipe, camera-tested there as EPM2Mod `custom-menu-rows-6` with Peaking in Custom A). The code reads its settings through
one function per value (`sa_peak()`, `sa_pklvl()`, `sa_zebra()`, `ov_row(bit)`), which is a constant in the first builds and `fw_info`
of the row's setting afterwards: no other code changes when the rows arrive.

### 7.1 Leads towards the row pieces (fovea E-PL3 names translated with `e3lv.py data`, 2026-12-23)

| fovea (E086) | E-P3 | Label |
|---|---|---|
| `custom_cur_item` 0x603537BE (Custom Menu cursor, index into the item table) | **0x603536A2** (8 votes) | V |
| `menulist_vtable` 0x6F150894 (class of the menu list view, panel 0x3B) | 0x6F1419B4 (1 vote) | V address (1 of 1), I role |
| `custom_menu_kid70` 0x6F1EA084, `custom_panel` 0x603537B8, `menu_matrix` 0x6F1C9A6C, `menu_actions` 0x6F1C96FC, `menu_evmap` 0x6F1C94DC, `osd_lang_cur` 0x605FC9C0 | no operand vote (they are reached as data words or base + offset): to place with the E086 pair map (#138 queued it) | U (static) |

These and the #138 section 14 list are the inputs of the rows build (D5); none is needed by P0 or the default-setting builds.

## 8. Build plan

| Stage | Build (base `e-p3-no-ibis-v17`, pinned) | Content | Gate |
|---|---|---|---|
| P1 | #138's `e-p3-v27-loadprobe` | op R + a BODY string at 0x6EA7F000 | #138 s12.1 (route B proven) |
| P0 | **`e-p3-v27-p0`** (diagnostic, `diagnostic = true`) | op R; SDK canary; lvhook chain; batt_cap stub; a probe panel drawn alternately through plane path A (label "A", 5 s) and path B ("B", 5 s) in white 5 x 7 text: pass counter, MOV_TIMEOUT, gui super / state, disp_dev, gate byte 0x60604755, take_focus +5, camtop, img1 shadow, its flip-table x / y, 8 Y samples of the shown buffer (offsets 0, 1, 2, 3 of a 2 x 2 grid, so YUYV vs Y0Y1CbCr shows), img3 shadow, TSK ids, battery raw / mode / sequence, level, class, the canary digit; one line of the halved UI font ("ABC 123 %") | emulator E1-E3; camera P0 plan |
| 1 | `e-p3-v27-fdmf` | #146 (route A, no P1 needed) | its spec |
| 2 | `e-p3-v27-sa` | #140 + #141 marks (sa_e085.c), PEAKING / PEAKING LVL / ZEBRA rows (#138 menu work) | #140 / #141 specs |
| 3 | `e-p3-v27-ov` | compositor + film name + meter + battery % + rows + clean view over stage 2, merged with stage 1 | this spec 6, 10 |

Builder: `sdk/build.py` with the per-body tables (section 4); recipes `sdk/specs/e-p3-p0.toml`, `e-p3-sa.toml`, `e-p3-ov.toml`:

```sh
python3 -I tools/fetch.py e-p3
python3 -I tools/oe.py unpack firmware/OLY_E_085_1600_0000_0000.BIN
python3 -I sdk/build.py sdk/specs/e-p3-p0.toml "$PWD/build/e-p3-v27-p0-scratch" --write-spec
python3 -I tools/make.py builds/e-p3-v27-p0.json
```

It checks (as on the E-P1, plus): every hook site's stock bytes equal the replay; op R present and the only change outside the code
region and the hooks; every linked byte inside a declared region, 0xFF in stock and below the R end; no section in `keep_out`; the
callers / frames of every thunk row against E085 block 0; `make.apply` + `make.verify`.

## 9. Emulator checks (for the E-P3 emulator issue #175)

| # | Entry and setup | Expected |
|---|---|---|
| E1 | Boot each E-P3 code build from reset (`emulator/check_e085.py`) | RAM 0x6EA6C980-0x6EA7FFFF equals the file bytes after the reset loader (op R); boot report equal to the base's; way back to stock passes |
| E2 | After boot, run the mov task loop to the wrapper (or call 0x6E89AF67 from a frame `call ...,[],12` with 0x60605E70 = 1000) | the chain runs once (a marker byte in `.data` increments), the replayed instructions leave (8,sp) = 0 and d0 = 1000 on the way into 0x6E89AF70, d2 / d3 / a2 / a3 / sp as at entry |
| E3 | Call 0x6E73440E with d0 = 700, d1 = 1 and 0 | the capture cells hold 700 / mode / seq+1; d0 on return equals the stock build's (256 / 512 rule) |
| E4 | Call 0x6EBC88C3 with the BATTERY % row ON / OFF and 0x6055F46A = 75 / 1, 0x6055F46C = 0x200 | ON and level 75: 0; OFF: 2; level 1: 4 (stock) |
| E5 | Plane path A in isolation: call `plane_show` with 0x60604755 = 2 | the DISPLAY queue receives the stock set-up message (as for a stock kind-1 call); the img3 shadow 0x6034CB18 = our buffer in the same address form a stock show stores there (the value 0x6E76CB82 returns for a stock id; compare with a stock show in the lab), 0x9A900040 = the same, bit 0x08 of 0x9A900030 set |

RAM model: the cells of sections 2.2-2.6 (MOV_TIMEOUT, gui_sm, disp_dev, take_focus pointer, img1 / img3 shadows, flip table, battery
cells). The lab runs no live view, so frame contents and display output are camera steps (P0).

## 10. Camera test plan

**P0 (`e-p3-v27-p0`)**, after E1-E3 pass. Owner photographs the panel in each row; the photos are the data.

| # | Scene / do | Read off / pass if |
|---|---|---|
| 1 | Flash, power on, live view, P, S-AF | the panel appears with label A or B (or both alternating): which path shows; canary digit = '6'; no freeze for 2 minutes |
| 2 | Same, 4:3: grey card, then a black / white edge across the centre | Y samples (byte order), flip x / y, img1 shadow among the three buffers |
| 3 | Aspect 16:9, 3:2, 6:6 | flip x / y per aspect (picture rectangle) |
| 4 | MF, S-AF, C-AF, S-AF+MF; half-press in S-AF | take_focus +5 values; img3 shadow / TSK ids during and after AF frames (ownership) |
| 5 | INFO cycle (all styles), Live Control, Super Control Panel, magnify x7 / x10 | gui state per screen; camtop 8 when magnified; panel hidden by the rules |
| 6 | MENU, playback, sleep, HDMI if available, VF-2 if available | panel gone in each; disp_dev per output; gate byte values |
| 7 | Battery: just charged, then every 15 minutes of live view to the warning | raw / mode / level / class each time (the #42 curve) |
| 8 | The halved UI font line | legible or not (decides the #17 / #42 font) |
| 9 | Shoot 5 stills, a burst, a 10 s movie with the panel on | panel never in a saved file; no hang |
| 10 | Power off, hold OK, power on with the base on the card | the updater starts (way back) |

Stages 1-3 have their camera plans in #146, #140 / #141 and below (stage 3):

| # | Stage 3 (`e-p3-v27-ov`) | Pass if |
|---|---|---|
| 1 | FILM NAME / FOCUS METER / BATTERY % rows ON one at a time and together, in P and ART, 4:3 and 16:9 | each widget at its place, no overlap with stock items, no flicker |
| 2 | BATTERY % ON | the stock icon is gone outside the warning band; at the warning band the stock icon blinks and our number gives way |
| 3 | MF focus meter on a chart | the bar peaks at focus; flat wall stays short |
| 4 | Image-only INFO style, Live Control | none of ours shown; back on leaving |
| 5 | Peaking / zebra together with the widgets | marks leave the widgets' cells out (HOLES), no flicker |
| 6 | Regression list of #138 section 10 | as the base |

## 11. Conflicts

- The E-P3 code region (route B) is new and shared: this spec (0x6EA6D000-0x6EA76FFF, RAM 0x6EA80000-0x6EA9A3FF), #138's P1 marker
  (0x6EA7F000, inside the #138 / #89 reserve 0x6EA77000-0x6EA7FFFF). Op R must have one value across all E-P3 builds (0x6EA80000,
  as #138's P1). Route A (0x6E87A677-0x6E87AB4E): #139, #143, #146 (0x6E87A900-0x6E87A97F).
- #138's no-ibis builds (1.9, 1.10) edit setting 425's list, the BODY label and look tables: no overlap with any op here.
- img3 is TSK_DISP_FRAME's: our plane yields to face / AF frames (2.3); #146 removes face frames in MF.
- The E-P2 port (#127 / #129) is another body; nothing shared but the SDK changes of section 4, which must keep the E-P1 builds byte
  identical (the reproduction gate and the pinned builds' tests in `sdk/test/test_repro.py`).

## 12. Decide before build

- **D1** plane path: A (img3, E-P1 byte format) unless P0 shows only B. (Recommendation: A; B only if A's direct flip does not show.)
- **D2** no start-up hook: the canary and `SDK_INIT` work run once at the first live-view pass (no E-P3 start-up site is needed for
  2.7; the E-P3 BODY label is the data edit of the no-ibis builds).
- **D3** fonts: halved UI font if P0 row 8 says legible, else 5 x 7 for the battery number and the film name.
- **D4** #146 menu value in MF (its D1).
- **D5** rows: first builds with build-time defaults, rows in a later build (section 7). Owner: which defaults for the first camera
  builds (proposal: PEAKING Red, PEAKING LVL NORMAL, ZEBRA OFF, FILM NAME / FOCUS METER / BATTERY % ON).

## 13. Evidence and tools

`research_notes/E-P3 live view/`: `e3lv.py` (twin / data / callers / imm / claims check, 72 claims, PASS on stock), `fdmf3.S` (#146),
`xmap.mjs` (om-emu cross-build map for E086 / E068 -> E085, heavy, not needed by the claims; the #138 agent builds the E086 map in its
tree), `test_e3lv.py` (section 14).

## 14. Tests, mutation and CRAP of the code written here

`e3lv.py`: 48 unit tests (synthetic images) pass, plus the slow stock check (72/72 claims). Branch coverage 97 % (uncovered: the
I/O wrappers `image`, `insns` and `__main__`, run by the slow test). CRAP (radon complexity x per-function coverage, threshold 30):
max 22.0 (`run`), then `main` 12, `kept` 9, `xdata` 8; none over 30. **Mutation testing not run: owner decision (2026-12-23)**; not
needed for readiness (an evidence reader; every claim is re-checked against the bytes). `fdmf3.S` is assembled and disassembled
(`objdump` shows the intended calls); its simulator tests belong to the #146 builder.

## 15. BODY 1.O: film name and AF priority

This development build extends [BODY 1.T](issue-202-e-p3-sd-looks.md).
It uses the existing DISPLAY commit rather than either direct flip in
section 2.3. A nonzero stock shadow is normal even with no AF marks.
MOV prepares a private plane at `0x6EA6D000`, then enters the existing
SD loader. A delayed mount invalidates the cached name when the loader
publishes that slot's name bit. The two state words at `0x6EA75000`
hold the published address and the last label key.

- `0x6E8904C3` is the native img3 register store. The replacement enters
  `0x6EA6D014` and resumes at `0x6E8904C9`. It leaves the native shadow,
  layer enables, palette and AF buffers under firmware control.
- The private buffers are `0xAEA80000` and `0xAEA9A400`, each 448 × 240
  bytes. MOV withdraws its publication before choosing a buffer. It avoids
  the displayed buffer and, while AF owns the display, the pending one.
  DISPLAY checks the publication again after examining the AF pixels.
- A single nonzero pixel in the 360 visible columns gives the whole
  plane back to AF. The 88 padding bytes on each row do not count.
  The hook checks TFT, gate, live timeout, still shooting, GUI 2/3 or 2/4,
  and agreement between img1 shadow, register and a flip-table entry.
- The first packed trial showed the face icon over the right-hand end of
  two labels. The revised label is centred on LCD rows 56–91. Tests compare
  the final LCD pixels against independent 5×7 glyph rasters for seven
  built-ins and six custom names. A one-pixel obstruction must fail.
  Stock white and black use indices 1 and 4. Green and orange stay native.

The guest replay checks INFO, MENU and Live Control, then calls the native
AF rasteriser with a 32 × 24 box and replays the installed register store.
It expects 832 green LCD pixels and the label to return after a native
clear. This exercises the handoff, not optical autofocus. Physical scanout,
frame timing and the extended reset copy still need a camera test.

The packed 1.O image passed eight named replays without skips: Fn assignments,
nine named or fallback captures, Drive selection and preview cadence, six
custom looks and a mixed-card restart, AF handoff and INFO, MakerNotes,
reset and aspect navigation, and committed IS. It also passed 10/10 boot
and updater checks and 77/77 live checks. The Drive replay switches modes;
it does not test sequential exposures. The firmware and local card copy
both hashed to `12cb01567dd31d0144e88fd7f0c5307e59b075fd8b5395465e08a5b90b2a2255`.
The marker, installation and LCD checks rejected 11, 17 and 21 targeted
mutations respectively. Both the stock control and the candidate ran
through `checkE085Art` (CRAP 16.80). `checkLabel` scored 4.
The guest tests killed all 71 targeted changes to the overlay (50 C,
16 assembly and five linker mutations). Three builder and 14 staging
tests passed, killing 20/20 builder and 10/10 staging mutations. Python
coverage was 99% and the highest CRAP score was 24.

## 16. Focus meter and battery probes

These optional guest routines are **not in 1.O**. `link(meter=True)`
adds the MF meter. `link(battery=True)` includes both. The latter has
three additional entry points relative to `0x6EA6D000`:

| Entry | Site and continuation | What runs |
|---|---|---|
| `+0x80` | `0x6E733DDE` → `0x6E733DE3` | Save the startup channel-4 result, reload the mode byte and copy d0 to a3. |
| `+0xB0` | `0x6E734370` → `0x6E734376` | Save the periodic channel-4 result, copy d0 to d3 and replay the call to `0x6E734FCB`. |
| `+0xE0` | `0x6EBC88C3` → `0x6EBC88CB` or return | Keep the stock icon unless DISPLAY selected a percentage and the low level byte is above 1. |

The two ADC sites follow calls to `0x6E73422C`. Recording the return
value there leaves the battery classifier, its thresholds and shutdown
logic intact. Each store combines the 16-bit reading with a 16-bit
sequence number. MOV counts a reading only once, even across a counter
wrap. The estimate uses the first valid sample and then the median of
three. It never rises during a session. The 552 lower endpoint comes
from the first threshold pair at `0x6E934434` (138 after shifting right
by two). The 745 upper endpoint is provisional, inherited from E-P1.
Neither 783 nor 1062 is a measured full E-P3 battery. A discharge log
and an on-camera check of icon timing are outstanding.

The MF meter reads 64 × 48 cells every other eligible MOV pass, from a
known displayed frame. The synthetic chart assumes a centred 720 × 480
view at 1,600 bytes per line, with Y at even offsets. The bar uses the
E-P1 floor of 24 and a 1/32 decay. The tests compare all bar rows, the
REL caption, the corners, the film name and the battery percentage.
Physical luma order, crop alignment and optical focus are unverified.

Reproduce the isolated checks from the repository root with the same
toolchain as 1.O. The binary contains only the linked guest routines.

```sh
python3 -I - <<'PY'
from pathlib import Path
import sys
sys.path.insert(0, 'research_notes/E-P3 live view')
from build_overlay import link
Path('build/battery.bin').write_bytes(link(battery=True))
PY
E085_BATTERY=build/battery.bin build/node/bin/node --test --test-reporter=tap emulator/e085/overlay-abi.test.mjs
```

The 2,346-byte probe (`1aa2bdb5038e2ad6d61847c15892d1415faeceae2e41a1cb3c4802f90b1b8738`)
passed ten tests without skips. Host LLVM coverage gave a maximum
guest C CRAP of 18.02 (`prepare`), with no function above 30.
The battery tests killed 68/68 targeted mutations: 41 in the filter
and raster, 14 in assembly, five in the compositor and eight in the
linker addresses. The booted meter trial reached the focus row (35)
through Live Control. Two RIGHT inputs changed both the getter and
the live focus byte from 0 to 2 to 1. No focus byte was forced. The
flat and full-contrast charts produced levels 0 and 96. Clean INFO
and MENU removed the meter; both shooting layouts displayed it.

## 17. BODY 1.M: relative focus meter

The meter build replaces the 1.O code and expands its reset state from
eight bytes to twelve. Both hooks and all other operations except the
BODY marker stay in place. The call to `prepare` at `0x6EA6D003`
distinguishes the two linked images independently of the marker.

The booted trial used three supplied YUYV frames. In the flat, full and
decaying cases the displayed bar measured 0, 96 and 52 pixels on the
360-wide plane. In the last case MOV had already prepared level 54
in the other buffer. The regression checks the displayed bar against
the preceding sample only when the register still points to that buffer.
Steady frames require identical published and displayed addresses.
It checks the final LCD caption, all four corners, bar and footprint
(11,280 pixels). All 30 targeted changes to the LCD checker were caught.
The test does not supply a lens or measure optical focus.

The packed image passed all nine named replays without skips, 10/10
boot and updater checks and 77/77 live checks. Live Control selected
MF via S-AF and C-AF. The bar disappeared in clean INFO, MENU and
after returning to C-AF. Both the image and the local card file had
SHA-256 `f5b7375170f988c759fa77c9400d4fae230d2aa593e881470dd9fd006e0fd1cb`.
The Drive replay checks mode selection, not sequential capture.

The later sequential capture gate at `55b3964` failed on this same
image. ART 1–5 saved 7, 4, 7, 6 and 4 files and matched the stock
pause/resume counts. ART 6 sent one pair instead of two, as on 1.T.
The assertion stopped the test before the last file checks. The expanded
replay at `58dedd3` passed on the same 1.M image. It checked 48 files
across ten bursts and both [native review paths](issue-202-e-p3-sd-looks.md#sequential-replay-added-after-the-original-staging-run).
Use `55b3964` for the old assertion or `58dedd3` for the expanded check:

```sh
E085_EXIF_IMAGE=build/e-p3-v27-meter/OLY_E_085_1600_0000_0000.BIN build/node/bin/node --test --test-reporter=tap --test-name-pattern='^E085: sequential capture saves each exposure in the six film slots$' emulator/e085/session.test.mjs
```

Both builder tests and all 14 staging tests passed, with 98% combined
Python coverage. The tests rejected 15/15 builder and 11/11 staging
mutations. The JS checks rejected 17/17 marker, 25/25 installation,
30/30 meter LCD, 21/21 film label and 23/23 restart mutations. The
highest measured CRAP scores were 24 for Python and 22 for JS.

## 18. Custom Menu: row layout and settings probes

These probes are separate from the meter image. `custom_rows.py` inserts
rows after a **stock** index, so adding rows to A cannot change where the
builder inserts a row in D. The seven-row layout test places three rows
after MF Assist, two after Info Settings, one after Histogram Settings
and one after ISO-Auto. It checks every stock item and child, including
Eye-Fi. It does not implement MIN SHUTTER.

| Data | Stock | Probe |
|---|---|---|
| Items, 16 bytes each | `0x6F1DAAAC` | `0x6EA75100` |
| Children, 8 bytes each | `0x6F1DBB3C` | `0x6EA75700` |
| Visibility and availability, 2 bytes each | `0x60716328` | `0x6EA75A00` |
| Extra mode controller nodes | none | `0x6EA75B00` |

All ten item references, ten child pointers and six state references
move together. The ten tab sizes come from `0x6EAF9908` (RAM
`0x60353688`). The constructor at `0x6F0DF21A` clears two bytes per
item. In addition to the six compared bounds, two instructions load the
last index directly: `0x6F0DF3EA` and `0x6F0DF440`. Both need updating
for UP to wrap correctly. At `0x6F0DF996` the renderer reads the next
item's tab even after the last row. The relocated table needs its own
sentinel. The 728-byte list model has space for 20 items of 36 bytes
after the eight-byte header.

`row_store.S` uses info IDs 7040–7045 for battery, meter, film label,
peaking, peaking level and zebra. Their respective value counts are
2, 2, 2, 4, 3 and 4. Reads outside the range return zero. Writes outside
the range skip the parameter setter. The getter at `0x6E85E1D8` and
setter at `0x6E85E22A` keep their original 16- and 20-byte frames.
The additional records link at the end of the stock 402-record loop
(`0x6E8FA6B6`). Each bucket retains its old chain.

The probe uses tag `0x85D4`, indices 10728–10733, before the proposed
64-word SDK store. The apparent references to that tag at `0x6EB8C2A7`
and `0x6F3275D6` fall inside relative call displacements. The debug
dump at `0x6E85688B` reads four entries. The stock bank copy loops
move 1,162 entries per slot. The intended spare space still needs a
camera check across reset, Myset and power-off.

In a virtual flash run on BODY 1.O, all 402 original records remained
reachable through the 128 hash buckets. The six extra records preceded
the existing chains in buckets 0–5. The info setters saved 1, 1, 1, 3,
2 and 3 and rejected the next higher value for each. Words 10727 and
10734 and stock settings 35, 114, 413, 392 and 169 were unchanged.
The values survived a bank commit and a second boot given only the
written flash pages. The three boots recorded 283, 284 and 284 MOV
wakes and no denied device accesses.

The first native popup trial showed why a separate row is insufficient.
The item renderer used the row's setting, but node 107's popup still read
and wrote MF Assist (413). The setter call at `0x6F0CB7F9` always received
413. In a separate six-row experiment the popup used the tab and absolute
cursor at `0x603536A0/A2` to select the private setting. The stock renderer
accepted two, three and four choices. The GUI setter at `0x6F0FDBC4`
received the expected six IDs, and still received 413 for MF Assist.
UP from Off wrapped to White, and cancelling a subsequent change with
MENU kept White. UP from the first row selected Touch Screen Settings
in J; Eye-Fi was visible but unavailable on this card. DOWN wrapped
back to A. The experiment supplied English text after the last stock
directory entry. That experiment did not connect the menu values to the
shooting overlays.

### 18.1 Private text and native popups

The second word of the language resource points to the font list
immediately after the 1,341 string pointers. Its first 74 bytes are
zero, but they are not spare space. The revised probe leaves the resource
alone. At `0x6EFE8CB7` in the string getter, `row_text.S` handles only
IDs 1341–1355. It returns a 64-byte UTF-16LE slot at `0xAEA75E00`
plus the private index times 64. Other IDs resume at `0x6EFE8CBD`
with the original directory base and language selector. All 45,594
stock lookups (1,341 × 34) returned the expected pointers without a
write to the resource. The private strings are English in both banks.
This checks lookup, not glyph coverage in other languages.

`row_popup.S` and `row_popup.c` redirect the show, UP, DOWN and save
paths at `0x6F0CB6BB`, `0x6F0CB71C`, `0x6F0CB723` and `0x6F0CB731`.
The key handlers use the original MF Assist code for stock rows.
The private lists at `0x6EA75C00`, `0x6EA75C80` and `0x6EA75D00`
use empty value-directory entries 180–182. Sensitivity shows Low,
Normal and High but saves 1, 0 and 2 respectively. A stale selection
reloads the saved value and cannot reach the setter. The six-row
probe has 79 items; update the cursor bound before adding another.

On the virtual 1.M image the revised popup reproduced the inspected
English frames, including Eye-Fi, the three popup lengths and cancellation.
INFO on PEAKING displayed “Mark edges in MF.” and pressing INFO again
restored the exact previous pixels. The six settings and MF Assist
survived a bank commit and flash-only restart. The row, popup and
text payloads are 348, 642 and 42 bytes. The row hooks rejected 92/92
mutations, including a jump two bytes before the stock loop. The popup
rejected 43/43 C, 15/15 assembly and 11/11 linker mutations. The table
builder rejected 56/56 mutations. Maximum CRAP was 12 for the table
suite, 8 for the popup C and 7 for the isolated JS checks.

### 18.2 Overlay switches

`link(menu=True)` reads battery, film name and (in MF) focus meter
through the same info getter as the menu. The isolated guest replay
executes the row getter with all eight combinations of the switches and
out-of-range values. It checks the three pixel regions separately, the
stock icon decision and the combined label and meter footprint. The
2,410-byte payload has SHA-256
`e69e6ed32ef0862e6bec3d3960495c62244dd3cc0cd3b3f3c4549b212bc34acf`.
The earlier overlay, meter and standalone battery payloads still link
byte for byte. Peaking and zebra are settings only in this probe.

The ADC service uses logical channels. `0x6E635D1E` searches six
16-byte entries at `0x6E682CDC`. Channel 4 has mask 1, so the driver
at `0x6E634A81` reads `0x98C0003C` (`e.adc[0]`). Channel 11 has mask
2. Setting `e.adc[4]` instead left the battery input at 512. With
the substitute AC classifier removed, stock and the battery probe
then both reported level 1, error `0x1D001009` and no MOV wakes.
That run did not test the requested 745 or 649 readings.

With distinct inputs the channel-4 call returned 640 after five reads
of register 0, and the channel-11 call returned 641 after five reads
of register 1. With the corrected input, both stock and the standalone
battery probe reached 283 MOV wakes, battery class `0x200` and levels
100 and 50 at readings 745 and 649. Both still stopped at 512. These
are simulated inputs, not camera calibration.

At 745 the first composite exposed an overlap. Although the GUI getter
already returned zero, the stock green icon still covered the first
digit of “100%” at startup and after cycling INFO. The menu-controlled
probe places the percentage at LCD x=48–151, y=12–47, clear of the
icon. The standalone battery probe retains its original position for
comparison. The replay compares final RGB pixels, not only the img3
glyphs or the icon getter.

The switched replay passed on the virtual 1.M image. At 745 and 649
the disabled probe matched stock icons 1 and 3. After a flash-only
restart the enabled probe displayed 100% and 50% respectively. Both
3,744-pixel crops matched at startup, in INFO 2/4, on return from clean
INFO 2/9 and on return from MENU. In the two hidden layouts the stock
icon getter resumed and img3 contributed no pixels. At 512 both stock
and the enabled probe reported `0x1D001009` and zero MOV wakes.

With the normal AC input, selecting ART 1 and MF after restart showed
LEICA M and the zero-level meter together. A native AF box displaced
the film name with 832 green pixels and clearing the box restored it.
With blank settings neither aid appeared. These checks use emulated
flash banks and a synthetic video frame. Physical startup, power-off
persistence, icon timing and battery calibration are still open.

Run the table tests and isolated guest checks with decoded stock MAIN
and the MN10300 toolchain:

```sh
python3 -I "research_notes/E-P3 live view/test_custom_rows.py"
python3 -I "research_notes/E-P3 live view/test_row_popup.py"
python3 -I "research_notes/E-P3 live view/row_popup.py" build/menu-probe.json
python3 -I - <<'PY'
from pathlib import Path
import sys
sys.path.insert(0, 'research_notes/E-P3 live view')
from custom_rows import link_store
from row_popup import link_popup
from build_overlay import link
Path('build/row-store.bin').write_bytes(link_store())
Path('build/row-popup.bin').write_bytes(link_popup())
Path('build/battery.bin').write_bytes(link(battery=True))
Path('build/switched-clear.bin').write_bytes(link(menu=True))
PY
E085_ROWS=build/row-store.bin build/node/bin/node --test --test-reporter=tap emulator/e085/row-store.test.mjs
E085_POPUP=build/row-popup.bin build/node/bin/node --test --test-reporter=tap emulator/e085/row-popup.test.mjs
E085_MENU_OPS=build/menu-probe.json build/node/bin/node --test --test-reporter=tap emulator/e085/row-text.test.mjs
E085_SWITCHED=build/switched-clear.bin E085_MENU_OPS=build/menu-probe.json E085_BATTERY=build/battery.bin build/node/bin/node --test --test-reporter=tap emulator/e085/overlay-abi.test.mjs
E085_ROW_PROBE=build/row-store.bin build/node/bin/node --test --test-reporter=tap --test-name-pattern='^E085: six private settings' emulator/e085/probes.test.mjs
E085_MENU_IMAGE=build/e-p3-v27-meter/OLY_E_085_1600_0000_0000.BIN E085_MENU_OPS=build/menu-probe.json E085_SWITCHED=build/switched-clear.bin build/node/bin/node --test --test-reporter=tap emulator/e085/custom-menu.test.mjs
```

## 19. BODY 1.B: packed Custom Menu and battery percentage

The menu candidate combines the six rows from section 18 with the
switched overlay. It changes the 1.M marker, replaces its overlay and
expands its zeroed state to 32 bytes. It adds three battery jumps and
the same 58 edits as the virtual flash trial. The default is Off for
all five on/off or colour/threshold choices, and Normal for sensitivity.
Peaking and zebra save their settings but do not draw marks in 1.B.

The staging check drops inherited `E085_` trial settings before passing
each test its packed image. It checks the menu hooks, table pointers,
tab sizes, wraps, scan limits, code and initial data. The independent
film and meter replays enable one aid through the guest info service.
Only the full menu replay changes those settings with keys. The SD replay
must restore the enabled film name from flash after a malformed ART 6 file.

In the five-second virtual flash trial the first copy matched all 79,500
bytes. The six nodes pointed to private records starting at `0x6EA710E4`
and retained stock records 10, 71, 21, 65, 57 and 60 as their successors.
The AC classifier left a sample of 512, sequence 5 and no battery history.
Only those links, the sample and sequence words, the last LUT digit and
the loader's started flag may differ at the end of this boot.

The builder regenerated the spec byte-for-byte. The packed image passed
container verification. Decoded installation checks passed on stock,
archived 1.10, 1.O, 1.M and 1.B, including damaged controls. The two
builder and 14 staging tests passed with 99% combined Python coverage.
They rejected 17 builder and 14 staging mutations. The reset checks
rejected all 24 targeted mutations and all 160 changes to initial or
running state and links. These results do not establish a successful
packed shooting replay or physical reset.

The first packed staging run passed the decoded MAIN checks. The host
suspended the job under load and the Fn replay stopped with `HALF:
maxMs` in the reversed assignment sequence. No card file was staged.
The post-boot watchdog had counted suspended time. It now uses 60
seconds of process CPU time per run, keeping the guest time limits and
the two-million-instruction service limit. A simulated two-minute host
pause left the budget intact. The watchdog test still rejected timeouts
on the first key, at idle and in a service call. The stock dial and
CUSTOM constructor replays passed. All 31 targeted timing mutations
were caught; the highest measured CRAP was 5.58.

Three focused replays passed without skips on the packed 1.B image,
byte-identical to the builder output. The Custom Menu replay changed
all six settings with keys, checked stock MF Assist independently and
restored all seven values from flash alone. It also passed the simulated
battery, simultaneous film name and meter, and AF handoff checks in
section 18.2. The other two replays checked the meter through Live
Control and the label through AF, INFO, MENU and Live Control. The
selection and setup tests for these replays caught 20/20 targeted mutations.
The highest CRAP for those changes was 21.22 (`start`). Run separately:

```sh
E085_EXIF_IMAGE=build/e-p3-v27-menu/OLY_E_085_1600_0000_0000.BIN build/node/bin/node --test --test-concurrency=1 --test-reporter=tap emulator/e085/{custom-menu,meter,overlay}.test.mjs
```

### Full staging and sequential review

The rerun passed all 11 named replays (including reversed Fn assignments),
10/10 boot and updater checks and 77/77 live checks. All four TAP summaries
had zero failures, cancellations, skips and TODOs. The load wrapper reported
145 after suspension. The builder finished staging and the two local files
matched the SHA-256 below.

Across five pairs of bursts the guest saved 48 matching files. With the
same ART 5 lead-in, ART 6 issued two pause/resume pairs when HALF opened
at 1,050 ms and one at 770 ms. At 850 ms the packed image took the quick
release path. A non-stopping probe samples the HALF contact before the
guest branches. Both paths must match their exact native sequence, including
a 4,900–5,100 ms review, successful replies and return to shooting.
The observer, shutter and schedule checks rejected 32/32, 4/4 and 16/16
mutations. Maximum CRAP was 17.24 (`press`); the replay scored 12.19.
Stock 1.6 passed the expanded control with 48 files in ten bursts. It
issued two pairs at the 850 ms boundary. Physical timing and the extended
reset copy still need a camera check.

## Builds: reproduce and rebuild

| Build | Build spec | sha256 | Pinned | State |
|---|---|---|---|---|
| `e-p3-v27-p0` | `builds/e-p3-v27-p0.json` (from `sdk/specs/e-p3-p0.toml`, after section 4) | not built | no | spec ready |
| `e-p3-v27-ov` | `builds/e-p3-v27-ov.json` (from `sdk/specs/e-p3-ov.toml`) | not built | no | after P0 |
| BODY 1.O | `builds/e-p3-v27-overlay.json` | not pinned | no | built, emulator only |
| BODY 1.M | `builds/e-p3-v27-meter.json` | `f5b7375170f988c759fa77c9400d4fae230d2aa593e881470dd9fd006e0fd1cb` | no | built, expanded sequential replay passed, emulator only |
| BODY 1.B | `builds/e-p3-v27-menu.json` | `3662ba5886230894f0e11381706df1bfb7d6de1ca9a5783de031202e0613bc61` | no | built, staging passed, emulator only |
| BODY 2.7 | `builds/e-p3-v27.json` at `38cae74` | `6f1376fdb972376bf982c33379b9582fea697d1bb778b60bd7d2d64d86c16ab3` | no | superseded |
| BODY 2.7 | `builds/e-p3-v27.json` at `eed3722` | `2428db5f9eb7a573c78dc323bb58a29627d396f67c13f1f365885ac64b8ddb5e` | no | superseded; MF displays failed |
| BODY 2.7 | `builds/e-p3-v27.json` at `10c828c` | `66f1c9c63bc4176f13debe3147885ca46c21bd3ccfe744e1cc3a12adbfe12c43` | no | superseded |
| BODY 2.7 | `builds/e-p3-v27.json` | `15818364612284a2136d85222a24190acfde8838e0779fabbe89f1c5042c2790` | yes | built, emulator only |

For BODY 2.7 see the [combined build commands and input checks](issue-201-e-p3-min-shutter.md#builds-reproduce-and-rebuild).

BODY 1.O uses the E085-specific builder with the MN10300 toolchain in
`build/toolchain`, the SDK font and the committed BODY 1.T spec. It checks
both input hashes, the linked image, original img3 store, loader jump,
blank code and state space, operation overlaps and the repacked image.
The 519-operation spec has SHA-256 `8dcefe0ccaed5f31f02f41f52c21b08fc39d22bb1c2b64896b5983286621e8dc`.

```sh
python3 -I tools/fetch.py e-p3
python3 -I "research_notes/E-P3 live view/build_overlay.py" build/rebuild-overlay.json
cmp build/rebuild-overlay.json builds/e-p3-v27-overlay.json
python3 -I tools/make.py builds/e-p3-v27-overlay.json
```

BODY 1.M uses the same toolchain, the SDK meter constants and the
1.O spec above. The builder checks the stock and source digests,
the 1,776-byte linked image, the enlarged code and state ranges,
operation overlaps and the repacked firmware.
The 519-operation spec has SHA-256 `6976852fe5e8f82f3605ec56fb333b7c59ffce90f2dc0d5e772e8332436b6a31`.

```sh
python3 -I tools/fetch.py e-p3
python3 -I "research_notes/E-P3 live view/build_meter.py" build/rebuild-meter.json
cmp build/rebuild-meter.json builds/e-p3-v27-meter.json
python3 -I tools/make.py builds/e-p3-v27-meter.json
```

BODY 1.B requires the 1.M spec, stock E085 1.6, the same MN10300 tools
and the SDK font and meter constants. The builder checks both input
hashes, the linked overlay, store, popup and text code, the original
tables and displaced instructions, blank space, edit overlaps and the
repacked file. The 580-operation spec has SHA-256
`b92c9d94da37025eed13e06f079f8e1da20d81386121ad7d96a250b65fa72e47`.

```sh
python3 -I tools/fetch.py e-p3
python3 -I "research_notes/E-P3 live view/build_menu.py" build/rebuild-menu.json
cmp build/rebuild-menu.json builds/e-p3-v27-menu.json
python3 -I tools/oe.py unpack firmware/OLY_E_085_1600_0000_0000.BIN
python3 -I "research_notes/E-P3 live view/test_menu.py"
python3 -I tools/make.py builds/e-p3-v27-menu.json
```

Original SDK proposals, for reference:

1. Firmware from the build spec: `python3 -I tools/fetch.py e-p3` then `python3 -I tools/make.py builds/<name>.json`.
2. The build spec from its sources: `python3 -I sdk/build.py sdk/specs/<recipe>.toml <absolute scratch> --write-spec` (needs
   `build/toolchain` GCC 16.2 / binutils 2.43.1 of `sdk/VERSIONS`, the unpacked E085 block 0, the per-body tables of section 4).
