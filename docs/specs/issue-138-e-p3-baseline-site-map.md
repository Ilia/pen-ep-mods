# #138 [E-P3][2.7] Baseline and site map for the 2.x feature stack: implementation spec (research, 2026-12-08, revised 2026-12-23)

Static research only. Nothing built, flashed or committed. Labels: **V** read from the bytes or disassembly (address given), **I** inferred, **U** needs a camera measurement or a search not done yet.
Issue: https://github.com/Ilia/pen-ep-mods/issues/138. Unblocks #126, #139-#148.
Base: stock E-P3 fw 1.6 (`firmware/OLY_E_085_1600_0000_0000.BIN`, E085, TruePic VI). Block 0 = main code, runtime base **0x6E601420** (container address 0x402C0000), uncached alias +0x40000000 (0x6E.. = 0xAE..). Block-0 offset = address - 0x6E601420. (V, `bodies/e-p3/NOTES.md` check 2.)

**Revision 2026-12-23 (branch board/138, milestone E-P3 2.7).** Sections 12-14 are new: the load map (which bytes of
block 0 the camera ever has in RAM), the E-P3 rows of `sdk/fw_api.toml` and `sdk/layout.toml`, and the menu contract
(#89) and settings store (#92) as the E-P3 needs them. **Section 3.8 below is corrected by section 12:** the 0xFF run
0x6EA6C977-0x6EAEEE00 and every other 0xFF run of section 3.8 lies outside every boot copy, so bytes a build writes
there are never in RAM. Evidence scripts: `research_notes/E-P3 site map/` (`e3map.py`, `loadmap.py`, `xmap.mjs`).
Twin sources: the E-PM2 (E101 1.6, EPM2Mod, camera-tested builds) through om-emu's pair map
`build/xmap-e101-e085.i32` (emulator/xlate.mjs, 2,357,710 instruction pairs) and the E-PL3 (E086 1.6, fovea
`sdk/arch/epl3/firmware.toml`, commit 2d9d3b8). "twin 12" = 12 following instructions equal with every number masked
(`e3map.twin`).

## 1. Goal and acceptance criteria (from the issue)

1. Camera-test `e-p3-no-ibis-portra-v19` (1.9) and `e-p3-no-ibis-films-v110` (1.10), never flashed. Pin each (sha256 in its spec, test-log row in NOTES) or fix it. Section 6 is the checklist.
2. Map the E-P3 equivalents of the E-P1 2.x hooks (section 3) and record V/I/U per site in `bodies/e-p3/NOTES.md`. Section 3 is the draft of that section; the implementer copies it and replaces U with V as the camera answers.
3. Done when: 1.9 and 1.10 have a pass/fail row each, every row of section 3 is V or an explicit U with the measurement that closes it, and the "decide before build" list (section 9) is answered by the owner.

Non-goals: any new feature build; changing `builds/e-p3-*.json`; flashing from this issue's research.

## 2. CPU, instruction set, toolchain (V unless marked)

- CPU: Panasonic **MN10300 family, AM33/2** instruction set, little-endian, two cores (CPU0, CPU1) under uITRON. Evidence: `mn10300-elf-objdump -m am33-2` (binutils 2.43.1, `build/toolchain/bin`) decodes the whole of block 0 with 0 undecodable lines (1,957,029 lines); `-m mn10300` and `-m am33` also give 0. The E-P1 (2,138,149 lines) likewise. The three listings differ from line 137,100, so the AM33/2 coprocessor-type opcodes (`udf*`, 4,776 `udf00` in E085) are real code.
- Compiler: GCC 16.2.0 `mn10300-elf-gcc`, built for the **base MN10300 ISA only** (`tools/toolchain/build-gcc.sh`, fovea's recipe), freestanding C (#84). No AM33 flags, so no `call`/`ret [regs]` frames of the AM33 form unless hand-written. No E-P3 build has any new code yet: all four (`e-p3-no-ibis-v17`, `-portra-v18`, `-portra-v19`, `-films-v110`) are data and byte ops made by `tools/make.py` / `tools/port_film_xp.py` and pinned by sha256.
- Tools used here: `tools/oe.py` (container), `tools/compare_dis.py`, `emulator/xlate.mjs` (om-emu `buildMap`), `tools/e3_audit.py` (new, section 7).

## 3. Site map: E-P3 equivalents of the E-P1 2.x hooks

How the addresses were found: **E-PL3** = E086 fw 1.6, fovea's body (`firmware.toml` addresses), the E-P3's sibling, same release; **E-PM2** = E101 (EPM2Mod, same TruePic VI family). Each pair was found by instruction-pair matching and then verified by comparing 12 following instructions with addresses masked (`exact 12/12`) unless another result is stated. "Read" = read from the E085 bytes directly.

### 3.1 Live-view loop and overlay plane (E-P1: peaking, zebra, level, overlays)

| Item | E-P3 | Found by | Label |
|---|---|---|---|
| `cw_updateDisplay` (the overlay hook point; E-PL3 0x6EFDB6E3) | **0x6EFD271C** | E-PL3 pair 12/12 | V |
| `gpi_flush` | 0x6EFD229D | pair 12/12 | V |
| OSD layer buffers `gpi_layer_vram` (ptr table `[layer*2+buf]`) | 0x60681288 | data votes (M5) 28/28 refs | V |
| `gpi_draw_buf` u8, `gpi_hide_mask` u16, one-layer override mode/layer/buf | 0x6034D844, 0x6034D860, 0x6034D862 / 0x6034D864 / 0x6034D866 | M5 23/23, 3/3, 8/8, 6/6, 13/13 | V |
| OSD palettes (layer 1: 256 entries of Y,Cb,Cr,A) / layer bpp / font / glyph | 0x606056F8 / 0x6F117530 / 0x606812AC / 0x6EFD30EB | M5 + pair | V |
| Output device `disp_dev` | 0x60604754 | M5 7/7 | V |
| Layer-1 geometry (896 B pitch, 600 lines, 8 bpp, 720x480 canvas, palette indices < 0x80 reach the display) | not read on E085 | E-PL3 fovea docs `hud.md` | **I** (U: pitch and canvas on this body) |
| Live-view image pass: `img_exec` 0x6E7403A8, `img_ctx_build` 0x6E74905C, dispatcher 0x6E75A3C6, still handler 0x6E75A4AE, live-view handler 0x6E75A7B0, `mov_yc_resize_pass` 0x6E8A03EF | listed | pairs 12/12 | V |
| LV frame buffers and the second-pass control block for peaking/zebra (E-PL3 `main_peak.c`) | not located | | U |

Hook shape (I): the E-P1 2.x features draw in a `cw_updateDisplay` hook; fovea proves the same hook on the E-PL3. Needs code in RAM: see 3.8.

### 3.2 Menu tables, setting ids, grey rules (E-P1: IS menu grey, Fn, aspect rows, film rows)

| Item | E-P3 | Found by | Label |
|---|---|---|---|
| Setting -> prm tag table (581 ids, 4 B each, u16 tag), read by `setting_get` 0x6E85E1D8 -> 0x6E85E302 | table **0x6E9B2B60** | code read (`mov 0x6E9B2B60,a0` at 0x6E85E31D) | V |
| Tags: setting 425 (Image Stabilizer) = 0x3151; 392 (Image Aspect) = 0x3081; 169 (Picture Mode / ART) = 0x9481; 396 = 0x30D1 | from the table | read | V |
| Setting records, 12 B, 410 of them (`+0` setting, `+4` check list ptr, `+8` list length) | 0x6EE88DF0.. | NOTES (v19) | V |
| Check function table / its readers | 0x6EE882A4 / 0x6EC0ADA7, 0x6EC0AE41, 0x6EC0B326, 0x6EC0C3E8 | read | V |
| Check 79 (in 130+ lists; E-PM2 check 84) / check 98 (`mov 1,d0; retf`, always grey) | 0x6EC0BE06 / 0x6EC0C2C7 | read | V |
| Record of 425: 0x6EE890A8, list at **0x6EE886BD = [2, 79]** (v19: second byte 0x6EE886BE 0x4F -> 0x62 = [2, 98]); of 392: 0x6EE8909C, list 0x6EE886B8 = [2,17,20,21,79]; of 169: 0x6EE88E14, list 0x6EE88465 = 13 checks | | read | V |
| Shooting menu rows (10 B `{label, help, kind, param}`): Picture Mode 0x6F1E01C6 `{203, 394, 1, 169}`; Image Aspect 0x6F1E01DA `{70, 396, 2, 392}`; Image Stabilizer 0x6F1E01EE `{147, 399, 2, 425}` | | read (+ NOTES) | V |
| Custom (Camera) menu table, 75 rows of 16 B (E-PL3 0x6F1E8EB0) | **0x6F1DAAAC** | M5 9/10 + read | V |
| Button-function rows (label 96/379-382/1169) 20 B each | 0x6F1D1818.. (e.g. 0x6F1D1832 `Button Function` rows) | read | V (role I) |
| Text table: English array of u32 pointers, id = index, 1,341 ids, in block 1 at 0x59CD54 (pointer base 0xAFF7D000 = block-1 offset 0x58F3E0) | | read | V |
| Text ids: Image Aspect 70 (563 "Aspect"), values 291 "16:9", 292 "4:3", 293 "3:2", 294 "6:6"; Picture Mode 203; Image Stabilizer 147 (help 399); Face Priority 130 (131 Off, 132 On); ART BKT 710; Level Gauge 866; Info Off 541; Function 379-382, 1169, 1334 | | read | V |
| Free setting ids / free text ids / free menu rows | **not checked** | | U (E-P1 rule: check every table before claiming) |

Grey rule: a row is grey when any check of its list returns not 0 (V, read; E-PM2 identical). The setting-record and list layout equals the E-PM2's; check 79 is shared by ~130 lists, so editing 79 itself would grey most of the menu: edit the list byte of the one setting (what v19 does).

### 3.3 Art-filter parameter path (E-P1: film looks, PENluts, EXIF name)

| Stage | E-P3 | Label |
|---|---|---|
| 72 RGB gamma curves, 256 x u16 (0..0x3FF), 0x200 apart: **0x6E93C730-0x6E945730** | end from pair/votes 0x6E945730 (E-PL3 `img_rgb_curves_end`), start = end - 72 x 0x200 | V (end), I (start by arithmetic) |
| Brightness (Y) curves: 0x6E945864-0x6E948E64; set selector 0x6E7658F6, compose 0x6E7658E5, derive 0x6E76592F | pairs | V |
| Tone selector chain 0x6E7632A4 (codes 71, 80, 72, 81, 85, 87, 102, 103); tone records of 8 table ptrs: 71/80 = 0x6E9677D4 (one record for all channels), 72/81 = 0x6E9677F4, 85/87 = R 0x6E967814, G 0x6E967834, B 0x6E967854 | NOTES + read | V |
| Look curve: jump table 0x6E967F6C (code - 8), stubs 0x6E7656FF (71), 0x6E765708 (72), 0x6E76574D (85/87); saturation: 32-slot hash 0x6E967DEC (key code - 68), pairs at 0x6E950D38 (71/80 = 256), 0x6E950D3C (72/81 = 281), 0x6E950D48 (85/87 = 281); six-axis: 64-slot hash 0x6E967BEC (key code - 8, reader 0x6E764882, empty -> 0x6E764C4B); 12-region: 16-slot hash 0x6E967EEC (key code - 20) | NOTES (v18, v110) | V |
| Gamma select into the gamma state (+0x14/+0x18/+0x1C) 0x6E7629AF; IMG_PARAM printer 0x6E8AA7FB; still tone copy 0x6E7621CC; fill step 0x6E761D78 | pairs | V |
| Art matrix (EXIF ColorMatrix, E-P1/E-PM2 compare chain `0x7E56C6AE`, `0x7E56C6B2`) | the E-PM2 immediates have no near match on E085 (0/12 around 0x6E7640A4) | **not located, U** |
| ART code prm 0x9481 (setting 169): immediate loads of 0x9481 in the first 3.4 MB of block 0 | 18 candidates, first 0x6E775908, 0x6E779D0C, 0x6E787D19, 0x6E793CC4 (E-P1 patches 14 getter calls) | V (scan), I (all are getters) |
| 10 art filters (camera-checked, NOTES) | each extra film takes the place of one | V |

### 3.4 EXIF serialiser (E-P1: film name in ImageDescription, ArtFilter Off)

| Item | E-P3 | Found by | Label |
|---|---|---|---|
| `exif_serialize` (E-PL3 0x6E8DBAF2) | **0x6E8D7B5D**, callers 0x6E8E4DF2, 0x6E8EA1F9, 0x6EB5AFF8 | pair 12/12 | V |
| Defaults template fill, called from 0x6E8D7B1F (function 0x6E8D7B19) | **0x6E8D84AF**, same shape as E-PM2 0x7E708F24 (copies a template, then fills fields with a copy routine 0x6E8DA623) | read, both bodies | V |
| String "OLYMPUS DIGITAL CAMERA" at 0x6E9F9F72, loaded at **0x6E8D8519** (`mov imm32,a1`) with `mov 32,d0` before the copy call 0x6E8D8521: the 32-byte ImageDescription field | | read | V (field role I: the E-PM2 template does the same) |
| Other copies of the string 0x6E9E98FC (ref 0x6E8B221C); "ArtFilter" strings 0x6E9E9C71 (ref 0x6E8AE78D), 0x6E9F0F49 (ref 0x6E8BFF62) | | read | V (role U) |
| ART code at the moment of writing / MakerNote art tag | not located | | U |

Hook shape (I, from EPM2Mod `2026-11-20-film-name-exif`): redirect the string pointer at 0x6E8D8519 to a RAM string holding the film name, and write ArtFilter Off. A fixed name per slot can be data only (v18/v110 style); a name read from the card needs code.

### 3.5 File task, SD read/write (E-P1: PENluts cards, #119 `LOOKS/Lnnnn.LUT`)

| Item | E-P3 | Found by | Label |
|---|---|---|---|
| File RPC (queue commands 0x10001-0x10007): fopen 0x6E7B7518 (cmd 0x10001), fclose 0x6E7B7540 (0x10002), fwrite 0x6E7B7571 (0x10003), cmd 0x10004 at 0x6E7B75A7, **fread 0x6E7B75D8 (0x10005)**, fremove 0x6E7B7670 | | E-PL3 pair 12/12 and read of the command constants | V |
| Queue send 0x6E70B8F4, queue id u16 at 0x6E697D0A (read by every wrapper) | | read | V |
| Card mounted flag `fat_mounted` | 0x6059C92C | M5 9/9 | V |
| `recfile_alloc` 0x6E76DFB9, `recfile_free` 0x6E76E027 | | pair 12/12 | V |
| Hook site for a run-once read (E-PL3 Usr1 site 0x6E70A0AB) | **does not pair** (0/10, near 0x6E70A091) | | U |
| Alternative run-once site (I): the `cw_updateDisplay` hook gated on `fat_mounted`, as the E-P1 loader (#83 section 2.2) | 0x6EFD271C | | I |
| Which task may call the RPC without blocking the display | | | U |

### 3.6 Key handling (E-P1: Fn opens film looks, peaking keys)

| Item | E-P3 | Found by | Label |
|---|---|---|---|
| `appevent_post` | 0x6EA6C8EA | pair 12/12 | V |
| Event hook (`appevent_call_hook1`) 0x6E85BED5, reset 0x6E85BEC5, setter 0x6E85BEF9; slot word **0x605FD608** | | pair 12/12; slot M5 4/4 | V |
| Key state 0x6E70FB61, inject level 0x6E70FC4D, ring push 0x6E710BB3, ring write/read ptr 0x60551694 / 0x60551698 | | pair 12/12; M5 5/5 | V |
| Mode dial table 0x6E9105B0, dial raw 0x60551944, shutter-trigger snapshot 0x605519C4 | | M5 | V |
| Fn key code, key code of each button, touch-panel events (the E-P3 has a touch screen) | | | **U** (needs a key probe run, as fovea did on the E-PL3) |
| Settings-change callback: `usrset_change_cb` slot 0x6034CF44 (stock target 0x6EC0A65D), caller 0x6E8CF45E | | pair 12/12; M5 3/3 | V |
| SettingController vtable 0x6EE3F778 (save/clear/load Myset slots) | | M5 2/2 | V |

### 3.7 Aspect / Image Aspect (E-P1: 5:4, 21:9, 65:24; #145)

| Item | E-P3 | Label |
|---|---|---|
| Setting 392, prm 0x3081 (the E-P1 setting is 396 with the **same prm 0x3081**), row 0x6F1E01DA, list [2,17,20,21,79], value texts 291-294 | read | V |
| Ratio table (10 pairs `(4,3)(3,2)(16,9)(6,6)(5,4)(7,6)(6,5)(7,5)(3,4)(16,9)`, the same nine codes as the E-P1) as **five copies**: 0x6E9E1E5C (readers 0x6E89E3B4, 0x6E89ED28, 0x6E8A033A, 0x6E8A0A6A), 0x6E9E2884 (0x6E8A08A5, 0x6E8A0D09, 0x6E8A0E95, 0x6E8A0F4D, 0x6E8A10F9), 0x6E9E29AC (0x6E8A2224), 0x6E9E376C (0x6E8A339F), 0x6E9E9030 (0x6E8ACDC6, 0x6E8ACF27) | read | V |
| Code 5 = 5:4 exists in the pipeline already (E-P1 finding) | | I (U: output size tables W/H not located) |
| prm 0x3081 immediate loads in block 0 | 16 candidates (E-P1: 12 getters), first 0x6E714AFA, 0x6E752A47, 0x6E779D21 | V (scan), I |
| Output size tables, LV crop jump tables, AF/face-frame area table, still crop branches, playback caps | not mapped | U |

### 3.8 Code space and load behaviour (for every feature that needs code)

| Item | E-P3 | Label |
|---|---|---|
| 0xFF run **0x6EA6C977-0x6EAEEE00**, 533,641 B, directly after main code (E-PL3 `main_code_end` 0x6EA6D29C = E-P3 0x6EA6C974 by votes). No pointer to its start or to any object boundary found. The raw word matches (149 aligned, 654 unaligned) seen are byte ramps such as 0xAEADACAB or code operands (I; not every hit was read) | | V (run), I (unused) |
| E-PL3 fovea runs its code, data and `.bss` in **0x6EA70000-0x6EAEA000** (488 KiB) on a real camera; same position, same run on E085 | | I (V on E-PL3) |
| Other 0xFF runs with no pointer into them: 0x6F363206-0x6F3813E0 (123,354 B), 0x6F1E928B-0x6F1FEA00 (87,925 B), 0x6F2F4F87-0x6F2FFA00 (43,641 B), 0x6F35EA7B-0x6F362E00 (17,285 B). 0x6EF00967-0x6EFB8A00 has pointers (data tables up to 0x6EFB70xx) | | V (runs); U (live use) |
| Is block 0 copied whole to RAM at 0x6E601420 so that file bytes in the hole appear at run time, and is the hole untouched by heap/bss? | | **U** (probe, section 8) |
| Cache: does code written to RAM need an I-cache invalidate (E-P1 #83 section 2.3)? | | U |

Cross-spec check (`docs/specs/` read 2026-12-08): every claimed range is an E-P1 address (0x6F...) in the E-P1 address space; no spec claims anything on E085. #149 (E-P5) is another body. So section 3.8 clashes with nothing. The first E-P3 code spec (#126) must take its sub-range from here.

## 4. Per-feature verdict (E-P3, from the map)

| Issue | E-P1 reference | Verdict | Effort | Blocker |
|---|---|---|---|---|
| #139 IS follows setting, menu grey | v25 | Partly done: grey is 1.9 (data). The stabiliser never reads prm 0x3151 (0 immediate loads, V scan), so "follow IS" needs a hook at the type setter 0x6E70C20D (called once from Usr0 at 0x6E709194) or at request 30 (0x6E738FCE) | M | Is the setting loaded before Usr0 calls the setter (U); 1.9 result |
| #143 film name in EXIF | #31 style | Feasible; site V (3.4) | M | Code region proof (U); ART code at EXIF time (U); fixed names per slot could be data only |
| #142 films in ART slots, bursts blocked | v25/v26 | Feasible by data (v18/v110 prove the route); more slots = more of 10 | S per film, M for "bursts blocked" | Pale&Light is not WB-clean on the E-PM2 (U on E085); burst predicate not looked at |
| #126 PENluts cards | #119 | Feasible in principle, largest | L | Code in the hole (U); run-once site (U); read-from-task (U); how LUT1 sections map to 1-D tone + saturation + six-axis + 12-region (the E-P3 has no 3-D LUT stage found) |
| #148 matrix, tint, vignette, reload, more looks | 2.8 | Mostly unknown | L | Art matrix not located; WB tint path; vignette path |
| #144 Fn opens film looks | | Feasible | M | Fn/touch key codes (U) |
| #140 / #141 peaking, zebra | #140/#141 E-P1 | Feasible (fovea proves the technique on the E-PL3) | L | Code region; LV frame buffers and a second pass (U); palette indices |
| #145 aspect 5:4, 21:9, XPAN | 2.6 | Menu part easy; pipeline part L: five ratio-table copies | L | Size / crop / AF tables not mapped |
| #146 face detection off in MF | | Feasible | S-M | MF predicate (U): `take_focus_ptr` 0x60575E04, `take_fcs_af_mode2fcs` 0x60575F11; face functions `face_fd_postprocess` 0x6E8C9FBC, `fd_hw_shutdown` 0x6E8C7A41 |
| #147 2.7 overlays, focus ring, level, 2:1 | 2.7 | Feasible after the overlay and key sites | L | As #140 plus the level sensor read |

## 5. Patch-site table: the existing 1.9 and 1.10 edits (read back with `tools/e3_audit.py`; nothing new is patched by #138)

Block-0 offset = address - 0x6E601420. Stock -> new bytes for the small edits (V, read from the built files):

| Edit | Address | Offset | Stock -> new | Build |
|---|---|---|---|---|
| Stabiliser type | 0x6E70C20E | 0x10ADEE | 01 -> 00 | 1.7+ |
| Request 30 | 0x6E738FD9 | 0x137BB9 | C9 16 -> CB CB | 1.7+ |
| Setting 425 list byte (IS grey) | 0x6EE886BE | 0x88729E | 4F -> 62 | 1.9+ |
| BODY label text (1.10) | 0x6EF001C0 | 0x8FEDA0 | 12 B RCS stamp -> L"%X.10" (`25 00 58 00 2E 00 31 00 30 00 00 00`) | 1.10 |
| Label object size `mov 936,d0` -> `mov 1024,d0` | 0x6F0027AD | 0xA0138D | A8 03 -> 00 04 | 1.10 |
| Body line format pointer | 0x6F058326 | 0xA56F06 | 08 88 18 6F -> C0 01 F0 6E | 1.7+ |
| Six-axis entries (71, 72) to Natural's stub 0x6E764C4B | 0x6E967BF0, 0x6E967C30 (+0x6E967C3A), 0x6E967DE8 | 0x3667D0, 0x366810, 0x3669C8 | D1 4A / C2 4A -> 4B 4C | 1.10 |
| Tone tables (16 x 512 B), look curves, saturation pairs, 20+2 menu names (block 1) | see NOTES | | | 1.8 / 1.10 |

Totals (V, `e3_audit`): 1.9 = block 0: 11 runs, 12,805 B; block 1: 20 runs, 500 B; blocks 2 and 3 unchanged. 1.10 = block 0: 16 runs, 22,058 B; block 1: 22 runs, 618 B; blocks 2, 3 unchanged. sha256: 1.9 `770c8ac44c19f8e418531aa3a9a38415924e4b3d0c8228ff3541c8f78a53ec2a`, 1.10 `5828f18a6067a5396cdf3d429652b3293dd572f880d0d413cb469b58dbffe820` (match the files in `build/`).

## 6. Camera checklist for 1.9 and 1.10 (pass/fail)

Start: camera on 1.8 (look test of 1.8 still to be logged: do it first, step 0). Card as in the test log: file alone in `DCOLYMP/E0859999.BIN`, hold OK at power-on, check the file on the card (read uncached) against the sha256 above.

| # | Build | Step | Pass |
|---|---|---|---|
| 0 | 1.8 | Same scene in Natural and Portra 400 (ART), and RAW Data Edit of one ORF both ways | Portra is soft, lower contrast, not cross-processed; note it in the log |
| 1 | 1.9 | Flash. FIRMWARE screen | Update runs to the end; BODY 1.9 |
| 2 | 1.9 | MENU -> Shooting Menu 2 | Image Stabilizer grey, cursor skips it; Drive and Bracketing not grey |
| 3 | 1.9 | Live Control (OK in shooting) | Note: IS item grey or changeable (open U in NOTES) |
| 4 | 1.9 | Power-on, 10 shots, one movie | IS icon steady, no blink, no start-up sound, photos sharp |
| 5 | 1.9 | Open Image Aspect, Picture Mode, Custom menu, Myset save/load, Reset | All as 1.8, nothing else grey that was not |
| 6 | 1.10 | Flash from 1.9. FIRMWARE screen, open and leave 3 times | BODY 1.10 fully shown (U: 5 characters in the box); no freeze (the label object grew 936 -> 1024 B) |
| 7 | 1.10 | Language English; ART menu | Tri-X where Light Tone was, Velvia where Pale & Light was (other languages keep the old names: expected) |
| 8 | 1.10 | Grey card + colour scene, Natural / Tri-X / Velvia, JPEG + RAW, `tools/photo_check.py` | Tri-X black and white, R=G=B within a few levels (no WB cast); Velvia more saturated and contrasty than Natural; grey card stays grey in Velvia |
| 9 | 1.10 | Live view in each of the three; ART LV mode | Preview shows the same look (U: the LV handler 0x6E75A7B0 may differ) |
| 10 | 1.10 | Every other art filter once; ART BKT; burst in Tri-X | Stock looks; BKT shoots; note burst behaviour (open U) |
| 11 | 1.10 | RAW Data Edit of one ORF in each look | Same look as in camera |
| 12 | stock | Way back: flash `firmware/OLY_E_085_1600_0000_0000.BIN` | BODY 1.6, menus stock. Not yet done on this body for a patched build: do it once |

Fail on any of: freeze or reset on the FIRMWARE screen, a WB cast on the grey card in Tri-X, any other art filter changed, IS row not grey. Rollback: flash stock (step 12) or `e-p3-no-ibis-v17` with OK held at power-on.

## 7. Static risks found in 1.9 / 1.10 (V from the byte comparison) and the script

`tools/e3_audit.py` (new, with `tools/test_e3_audit.py`): lists every changed run of a built file against stock and, for block 0, every 32-bit word (either alias, any alignment) in stock that points into the run from outside, split into data (4-aligned), imm32 (after `FC`) and noise.

| Finding | Meaning |
|---|---|
| The 16 tone tables (4 runs of 5,119 B, 0x6E93CF30 / 0x6E93F330 / 0x6E941730 / 0x6E943B30) are pointed at only by the tone records 0x6E9677D4, 0x6E9677F4 and the 1.8 Cross Process records 0x6E967814 / 834 / 854 (10 + 20 + 10 + 10 record words) | No other reader at a table start. The other aligned hits (2 in the first run, 12 in the second) hold values inside table bodies (0x6E93DD04, 0x6E93F8xx): chance words in code, I |
| Look-curve runs 0x6E949066 and 0x6E949866 are read only by `FC` imm32 operands in the stubs 0x6E7656xx | No foreign reader |
| Saturation pairs 0x6E950D38 / 3C / 48: each is read by its stub (0x6E764Fxx) and by one whole-table copy (0x6E757D2E..0x6E757E14), which also feeds a data table at 0x6EAF1158.. | Expected (NOTES: same copy exists on the E-PM2). What the copy's RAM table feeds is U |
| IS list byte 0x6EE886BE: the neighbouring lists 0x6EE886B8 (392) and 0x6EE886BF (2216) start outside it; check 98 is already in setting 2217's list | v19 changes only 425 |
| Check 79 is in ~130 lists; v19 edits one list | Correct; editing check 79 would grey the menu |
| Only one `new(936)` site in block 0 (0x6F0027AC -> 0x6EFD81B1); the 8-byte value buffer at obj+928 cannot hold L"1.10" + end mark (10 B) | The 936 -> 1024 edit is needed; the object is allocated at one site only (V). On the E-PM2 the same edit is camera-tested |
| Pale & Light on the E-PM2 changes WB (406/510 instead of 520/470) and its compares re-key; Light Tone was clean (EPM2Mod §26.5-26.6) | Velvia may keep a WB cast on the E-P3 (U): checklist step 8 |
| Blocks 2 (ARTFIL) and 3 (FRAME) are unchanged in all builds | The look edits are all in block 0 |

## 8. New build spec, probe, tests

- #138 itself builds nothing. If the owner wants the free-run answered before #126, name the probe **`e-p3-v28-probe`** (new spec, from `e-p3-no-ibis-films-v110` with its sha256 pinned as the base; never modify an existing spec). It is a decide-before-build item (9.2), not a requirement.
- Probe design (I): put a recognisable word at 0x6EA70000 in the file and make the BODY line print it (data + 2 small edits), then the line shows the byte if block 0 is copied whole and the hole is untouched. Second step: a 12-byte stub in the hole called from the label code, to show that code in the hole runs (and whether an I-cache invalidate is needed).
- Tests for scripts: `tools/test_e3_audit.py`, 13 tests, run `python3 -I tools/test_e3_audit.py`. Mutation (mutmut, scratch copy, `e3_audit.py` only): 157 mutants, 157 killed, 0 survivors. CRAP (coverage 98 % lines+branches, 100 % per function; complexity `audit` 13, `runs` 6, `pointers` 4, `kind` 4, `main` 3): max CRAP 13, threshold 30, none over. The one uncovered line is `sys.exit(main(...))` under `__main__`.

## 9. Decide before build

1. Owner: does the E-P3 2.8 candidate keep 1.10's names Tri-X / Velvia in Light Tone / Pale & Light slots, or are other slots preferred (the E-PM2 evidence says Light Tone is clean, Pale & Light is not)?
2. Owner: run the free-run probe (`e-p3-v28-probe`, section 8) before #126, or let #126 take the risk in its first build?
3. Code region for the first E-P3 code spec: proposed sub-range of 0x6EA70000-0x6EAEA000 (I); size budget to be set by #126. Nothing here claims bytes.
4. Where the run-once card read hooks in (3.5): `cw_updateDisplay` gated on `fat_mounted` (I) vs a start-up site not yet found.
5. Free setting ids, text ids and menu rows (3.2) are unchecked: the first spec that needs one must check every table.
6. Key probe: a one-off camera run to log key codes (Fn, buttons, touch) before #144.

## 10. Regression list (every build after this)

P/A/S/M, ART modes and each art filter, ART BKT, menu (all pages), playback, RAW Data Edit, card update path (way back to stock with OK held), movie start/stop, power cycle, Myset save/load, Reset. Photos checked with `tools/photo_check.py`.

## 11. Rollback

Flash `firmware/OLY_E_085_1600_0000_0000.BIN` as `DCOLYMP/E0859999.BIN` alone on the card with OK held at power-on (emulator way-back check passes for every build, NOTES check 3; camera-proven stock -> 1.7 only), or flash `e-p3-no-ibis-v17`.

## 12. Load map and code space (2026-12-23; replaces section 3.8)

`python3 -I "research_notes/E-P3 site map/loadmap.py"` decodes every boot copy from its call site and checks the
immediates in the stock bytes (V). Two flash readers: 0x6E601D7C (reset code, `call [d2,d3,a2,a3],36`; a0 flash
source, a1 uncached destination, d1 length) and 0x6E62A4FC (tasks, `call [d2,a2],76`; a0 uncached destination, a1
flash source, d0 length, d1 0x103). Flash source of every copy = 0x402C0020 + block-0 offset (header 32 B), so the
copied bytes are the file's bytes at the same offset. Same scheme as the E-PM2 (EPM2Mod `code-space-map.md` §1).

| Copy | Runtime range | Size | When | Site (end immediate) | Label |
|---|---|---|---|---|---|
| kernel | 0x6E610000-0x6E69827C | 557,692 | reset | 0x6E601774 (end 0x6E69827C at 0x6E60174D, kept in 0x60505280) | V |
| segment-1 | 0x6E69E000-0x6EA6C974 | 3,991,924 | reset (both start paths, also the update path) | 0x6E601916 (end `mov 0x6EA6C974,d1` at **0x6E60190A**) | V |
| .data image | 0x6EAEEE00-0x6EB012B0 | 74,928 | reset, then copied word by word to RAM 0x60348B80 (loop 0x6E601807) | 0x6E601799 (end at 0x6E601735) | V |
| image-3 | 0x6EB07200-0x6EB08DFC | 7,164 | reset | 0x6E6017BE | V |
| sram-image | 0x6F362E00-0x6F3633A0 | 1,440 | reset | 0x6E6017DA | V |
| segment-2 | 0x6EB09A00-0x6EF00964 | 4,157,284 | Usr1, normal start only (I, as E-PM2) | 0x6E709D1C (end at 0x6E709D01) | V range, I when |
| segment-3 (GUI) | 0x6EFB8A00-0x6F1E9288 | 2,295,944 | Usr1, normal start only (I) | 0x6E709DF4 (end at 0x6E709DE5) | V range, I when |
| overlay-a | 0x6F1FEA00-0x6F2F4F84 | 1,009,028 | Usr2, on demand (I) | 0x6E70A0E9 | V range, I when |
| overlay-b | 0x6F2FFA00-0x6F35EA78 | 389,240 | Usr2, on demand (I) | 0x6E70A168 | V range, I when |
| (other flash) | 0x4005FC00 -> RAM 0x60541DCC, 1 KiB (Usr1); 0x40060000 -> 0x6FFBA000, 128 KiB (reset) | | | 0x6E709D4B, 0x6E601871 | V |

Constructor tables (walker 0x6E624150(segment), called after each copy, V): segment 1 0x6EA6C928 (19 entries),
segment 2 0x6EF0091C (18), segment 3 **0x6F1E9280 (2 entries: 0x6F03E182, 0x6F060562)**, called at 0x6E709E0A right
after the segment-3 copy (Usr1). The E-PM2's camera-proven start point is an entry of segment 3's table pointed at a
routine that chains to the old entry (EPM2Mod firmware-dive §2): the E-P3 equivalent is the last word 0x6F1E9284.

**Never in RAM from the file** (outside every copy; V): 0x6E601420-0x6E610000 (reset code, run in place by the boot
loader), 0x6E69827C-0x6E69E000 (23,940 B), **0x6EA6C974-0x6EAEEE00 (533,644 B: the run section 3.8 proposed)**,
0x6EB012B0-0x6EB07200, 0x6EB08DFC-0x6EB09A00, 0x6EF00964-0x6EFB8A00 (753,820 B), 0x6F1E9288-0x6F1FEA00,
0x6F2F4F84-0x6F2FFA00, 0x6F35EA78-0x6F362E00, 0x6F3633A0-0x6F3813E0. fovea's E-PL3 payload RAM 0x6EA70000-0x6EAEA000
is this same gap used as **RAM** filled at run time from a card file (I for the E-P3: no stock constant points into it
except the copy end itself, 0x6E60190C; 608 aligned chance words of byte ramps and code not triaged one by one).

**0xFF runs inside copies** (>= 32 B, V): kernel 0x6E61008A-0x6E618000, 0x6E618010-0x6E620000 (the CPU0 vector page
0x6E610000; NOTES check 3), 0x6E62006A-0x6E621000 (CPU1 page 0x6E620000), 0x6E684C54-0x6E684D94 (320 B inside a data
table run: not used); segment 1: 96, 96, 92, 66, 37 B runs (0x6E904C80 is a table start pointed at by 0x6E6C199C:
in use); sram-image tail 410 B. Segments 2 and 3 have **no** 0xFF run of 32 B or more. So the E-P3, like the E-PM2,
has no clean free space in its loaded image: code needs one of the three routes below.

| Route | Where | Size | Evidence | Label | Use for |
|---|---|---|---|---|---|
| A. Reclaimed dead code, segment 1 | the `exp` debug printers [mode] 0x6E87A677, [set] 0x6E87A864, [still] 0x6E87A8ED, [bv] 0x6E87AA80: **0x6E87A677-0x6E87AB4E (1,239 B)**; each has one caller in the printer dispatcher 0x6E87A5DD, whose only caller is the shell command at **0x6E87A518** (`call 0x6E87A5DD,[],4` = `cd c5 00 00 04`) | 1,239 B | twins 12/12 of the E-PM2 printers 0x7E69E9EA-0x7E69EEAF, which EPM2Mod reclaimed the same way (lss-core nops the dispatcher call 0x7E69E858) and where its `lss-core` (641 B) and `log-movie-time` code **ran on the camera** (EPM2Mod `space-ledger/candidates.tsv`, pana-aperture-ring NOTES) | V twin, V camera on the E-PM2, I on the E-P3 | early code (hooks on Usr0 and segment-1 paths): #139 stubs, #143 EXIF name |
| B. Longer segment-1 copy | raise `mov 0x6EA6C974,d1` at 0x6E60190A (`fc cd 74 c9 a6 6e`; the value's bytes at block-0 offset 0x4EC) to 0x6EA80000: the file bytes 0x6EA6C974-0x6EA80000 (79,500 B, end exclusive) are then in RAM at every reset, on both start paths | up to 533,644 B | the end value has no other reference (V); OM-3 mod (GX1-GX4) and E-M10 mod camera-proved the same edit on other TruePic bodies; on the E-PM2 the segment-1 analogue is unprobed (EPM2Mod feasibility "longer load range: U"); fovea ran 488 KiB in this RAM on the E-PL3 | **U: camera probe P1 (section 12.1)** | everything else once P1 passes: SD loader, Fn picker, aspect code, overlays |
| C. Reclaimed strings/handlers, segments 2-3 | E-P3 counterparts of EPM2Mod rows 1-8 (`sdk` name list, `sdk api` handlers, 3D helpers) | not measured | E-PM2 V; E-P3 not mapped | U | late (GUI) code if B fails |

Decision for the 2.7 specs (#139 #142 #143 #144 #145, and proposed for #140 #141 #146 #147): **early code in route
A; all other code and data in route B behind probe P1**; route C only if P1 fails. No E-P3 spec may place a byte in a
"never in RAM" range without route B.

### 12.1 Probe P1: `e-p3-v27-loadprobe` (new spec, camera; emulator first)

Base `e-p3-no-ibis-v17`, camera-tested BODY 1.7. Keep its two stabiliser edits.
Leave its unused 1.7 string in place and replace its BODY pointer operation
rather than writing the pointer twice. Three changes relative to that base:
1. 0x6E60190A (offset 0x4EA): `fc cd 74 c9 a6 6e` -> `fc cd 00 00 a8 6e` (segment-1 copy end 0x6EA80000).
2. 0x6EA7F000: L"%X.P" (10 B including the terminator) in the file (stock 0xFF).
3. The BODY line format pointer 0x6F058326 (as v17) -> 0x6EA7F000.

The stock Firmware screen allocates 936 bytes at `0x6F0027AC`. The formatter
at `0x6F0584CD` writes to offset 928. The **output** `1.P` needs eight bytes
in UTF-16 including the terminator. `1.P1` would write two bytes past the end.

Pass: a cold start and a restart both reach shooting and show **BODY 1.P**
on the Firmware screen. This tests access to the marker. It cannot establish
that every extended byte survives startup, that the CPU can execute code
there, or that the display buffers remain free. Stop on missing or garbled
text, a blank display or repeated restarts. Recover with the stock file
and OK held at power-on.
The emulator check (for #175): boot `check_e085.py` stock and P1; P1 must reach `Usr1_3`/`:-)` with the same report
as its base, the update path must still write the stock file, and RAM 0x6EA7F000 must hold the marker after the reset
copy (stock: not the file's bytes). Then P1b (optional): a 4-byte `retf` stub at 0x6EA7F100 called from the IS blink
hook of #139, to show that code there runs (I-cache: the copy runs before the code is ever executed, so no invalidate
is needed; I).

## 13. SDK core table: E-P3 rows for `sdk/fw_api.toml` and `sdk/layout.toml` (2026-12-23)

Every row: E-P3 address, the call form all stock callers use (`e3map.callers`: regs, frame, callers counted), the first
10 bytes (sig, as gen_fw.py checks), the twin evidence. Arguments as on the E-P1 unless said.

| E-P1 row | E-P3 addr | regs, frame (callers) | sig | Evidence | Label |
|---|---|---|---|---|---|
| `fw_get` (prm getter: d0 prm, d1 index, a0 0) | **0x6E630D6B** | [d2,d3],12 (1,986) | `8782b000c9121ccd68f7` | E-PM2 prm_get 0x7E457C75 paired, twin 12; call sites load `mov tag,d0; mov 0,a0; clr d1` exactly as on the E-P1 | V |
| `fw_set` (prm setter: d0 prm, d1 index, a0 0, a1 value) | **0x6E630DB8** | [d2,d3,a2],16 (212) | `968782b000c90f1ccd1a` | E-PM2 prm_set 0x7E457CED paired, twin 12; the code moves a1 to a2 and passes it as the value | V |
| `fw_info` (info/setting id getter, d0 id; "Get_CameraInfo") | **0x6E85E1D8** | [d2,d3],16 (1,678) | `830042041f2d7017a7c0` | the body of E-PM2 0x7E67F82B, instruction for instruction (ids 6000+ read a RAM table at 0x6060..., the rest go through the id->tag table read by 0x6E85E302); the E-P3 has no `exthu` wrapper, callers call the body | V |
| (new) `fw_info_set` (d0 id, d1 value; "Set_CameraInfo", no lock test on the E-P3) | **0x6E85E22A** | [d2,d3,a2],20 (188) | `f1e6820042041eaa08c9` | the body of E-PM2 0x7E67F899 | V |
| `fw_key_post` | appevent_post **0x6EA6C8EA** | [],32 (48) | `4208460cf1d0f893043c` | section 3.6 (E-PL3 pair); key codes U (section 3.6) | V addr, U codes |
| `fw_keepalive` | not found (E-PM2 sleep-timer hold 0x7E998F12 does not pair) | | | | U (only #81 needs it; not 2.7) |
| `fw_take_ready`, `fw_defer`, `fw_lens_drive` | not 2.7; E-PM2 lens async DST_ABS 0x7E531C9F -> **0x6E72DEA2** ([a2,a3],12, 3 callers, twin 12) | | | | V (lens), U (rest) |
| `fw_dist`, `fw_lens_rec`, `fw_focal_mm`, `LENS_*`, `FOCAL_NOW` | lens_info_get **0x6E71EA58** ([d2],8, 228 callers; E-PM2 0x7E51FD09 twin 12, returns the lens record, 0 without a lens) | | `821eaa02c22588cd42e4` | | V (function); data cells: section 13.1 |
| `fw_stepper` (menu stepper / greyed) | no E-P1-style stepper. Grey: `app_check_mode` **0x6EC0AD50** ([d2,d3,a2,a3],48, E-PM2 0x7E9E8CCD twin 12) runs a setting's check list (section 3.2). Value allowed: **0x6F0FDE11**(setting, value) ([d2,d3],16, 98 callers; E-PM2 0x7EE01F3E twin 12; the picker skips a value whose answer is not 1, EPM2Mod snap-focus 5.11) | | `460482dd77f1a8ff0004` | | V |
| `fw_timer` / `fw_timer_cancel` | SC_TTIMER unregister **0x6E70C300** ([d2],8; E-PM2 0x7E50708F twin 12); register: near 0x6E70C221 (E-PM2 0x7E506FF6 does not twin: frame 48 vs 20) | | | | V cancel, U register |
| `fw_file` (whole-file RPC on the E-P1) | the E-P3 has per-call RPCs (fopen-style) instead: open 0x6E7B7518 ([],16), close 0x6E7B7540 ([],12), write 0x6E7B7571 ([],24), read 0x6E7B75D8 ([],24), remove 0x6E7B7670 ([],12); queue id u16 0x6E697D0A; card mounted u16 0x6059C92C | | | section 3.5; fovea signatures (path, mode)->fp; (buf, size, n, fp) | V addr, I args (fovea E-PL3) |
| `fw_task_create` | OlyTaskCreate **0x6E62158D** (fovea: name, entry, mode, exinf, priority, stack size, stack base; [d2,d3,a2,a3],48), OlyTaskStart 0x6E6213E0, Stop 0x6E621458, Sleep 0x6E6214FC, Wakeup 0x6E6214A4: the same addresses as the E-PL3 | | | E086 pair map twin 12 each | V |
| `fw_fn_code` | E-PM2 Fn dispatcher 0x7ECD7A61 (32-slot hash {code-21, handler}) does not pair (GUI differs): section 14 / #144 | | | | U -> #144 |
| `fw_plane_*`, `fw_display_lcd`, `fw_buf_addr`, `PALETTE`, `LV_BUF_IDX`, `MOV_TIMEOUT`, `TAKEFCS_LV`, `FACE_OWNER`, `SHOWN_KIND` | live view: the E-P3 live-view agent (#140 #141 #146 #147); this map's sections 3.1 and 3.6 | | | | - |
| (new) stabiliser | type setter 0x6E70C20D / getter 0x6E70C218, type u16 **0x60542368**; bc_init **0x6E738C37** (one call, Usr0 0x6E7094A5 `dd 92 f7 02 00 00 04`); BC status 0x6E739389 (mode, `|0x8000` damage byte 0x6055F505); UI status wrapper **0x6E867574** ([d2,d3],12, 5 callers, the call of the BC status at 0x6E867583) | | | #139 spec | V |
| (new) settings bank save | 0x6E85E6EA ([],48, 14 callers; E-PM2 bank save 0x7E680272 twin 12) | | `8001f8930404f89706f8` | | V |
| (new) constructor walker | 0x6E624150 (segment id in d0) | | | section 12 | V |
| (new) E-PL3 names on the E-P3 (fovea `firmware.toml`, E086 map 2026-12-23, twin 12 each) | rpc_fopen 0x6E7B7518, fclose 0x6E7B7540, fread 0x6E7B75D8, fwrite 0x6E7B7571, fremove 0x6E7B7670 (so the file RPC arguments of fovea hold: (path, mode) -> fp; (buf, size, n, fp)); ui_key_get_state 0x6E70FB61, ui_key_inject_level 0x6E70FC4D; gui_data_set 0x6EFD893C; prop_get_obj 0x6E630D48; lens_focal_length_now 0x6E73345A; cam_request 0x6E818246; setting_get = `fw_info` 0x6E85E1D8 (fovea's name); setting_ctl_get 0x6EB8CF8B; api_disp_Disp_LayerCustom 0x6E857A2E | | | | V |

### 13.1 Data cells (RAM)

| E-P1 row | E-P3 | Evidence | Label |
|---|---|---|---|
| `KEY_HELD` | key state function 0x6E70FB61 (section 3.6); held-key byte U | E-PL3 pair | V fn, U cell |
| `LENS_PRESENT` | lens record pointer from 0x6E71EA58 (0 = no lens) | twin | V |
| `BATT_LEVEL`, `BATT_CLASS` | battery task BCHK (E-PM2 BCHK_MAIN 0x7E53A1D0) not mapped | | U (#42 is not an E-P3 2.7 item of this agent) |
| `TAKEFCS_MF` | prm 0xC021 (focus mode, MF = 1) through `fw_get` | E-PM2 snap-focus design 2.1 | I |
| stabiliser damage / disable | 0x6055F505 / 0x6055F504 (bc_init clears both) | disassembly 0x6E738C37 | V |
| E-PL3 data names on the E-P3 (fovea, E086 data votes) | core_id 0x8050 (4/4), fat_mounted u16 0x6059C92C (36/36), lens_attached u16 0x60552206 (188/188), lens_obj_dst 0x6055226C (8/8), gui_cur_panel s16 0x60352238 (32/32), gui_app 0x6034E2C8, gui_super 0x607147A8 (4/4), menu_cur_panel 0x60352490 (1744/1744), menu_flags_ptr 0x60352F98, custom_panel 0x60353630, custom_cur_item s16 0x603536A2 (92/92), custom_menu_items 0x6F1DAAAC (36/36, = s14.1), menulist_vtable 0x6F1419B4, ss_descs 0x6F1AAA84, setting_ctl_vtable 0x6EE3F778, key ring 0x60551694/98, appevent hook slot 0x605FD608; menu code menu_act_ok 0x6F071C8B, menu_act_genifa 0x6F0795A3 | votes all agree | V |
| not carried by the map | menu_matrix, menu_actions, menu_evmap, ss_desc_menu, custom_menu_kid70, osd_lang_cur, gui_image_table, gui_state (no stock word references their start: the E-PL3 address + a nearby offset is the starting point, U) | | U |

### 13.2 `layout.toml` regions for an E-P3 SDK build

| Region | E-P1 | E-P3 | Label |
|---|---|---|---|
| `core` (code) | 0x6F334200, 7,680 B | route A 0x6E87A677-0x6E87AB4E (1,239 B, early) now; route B 0x6EA6C974-0x6EA80000 after P1 | V/I (A), U (B) |
| `data_a` / `data_b` | 0xAF339E00 / 0xAF339E90 | inside route B (uncached alias 0xAEA7xxxx) after P1; before P1 no writable image RAM is proven. RAM-only state can use the never-loaded gap as RAM (fovea's way) only after P1 shows nothing else writes it | U |
| `startup` hook | 0x6F1B1A00 (call in uS2_2) | segment-3 constructor table word 0x6F1E9284 (-> routine that ends `jmp 0x6F060562`) | V site, I behaviour (E-PM2 camera-proven pattern) |
| `lvhook` | 0x6F52FB4E | live-view agent | - |
| `battcap`, `battmark` | #42 | not mapped | U |
| crop table for peaking (#163 on the E-P1) | the LV window per aspect code | **by code, in 640 x 480 (`x, y, w, h`), the live-view rect tables 0x6E9E1E78 / 0x6E9E1FA0 (row = code - 1, `{code, w, h, x, y}` u16):** 1 `0,0,640,480`; 2 `0,27,640,426`; 3 `0,60,640,360`; 4 `80,0,480,480`; 9 (3:4) `140,0,360,480`; with the #145 build 5 (5:4) `16,0,608,480` (stock row `20,0,600,480`), 6 (2:1) `0,80,640,320`, 7 (65:24) `0,122,640,236`, 8 (21:9) `0,103,640,274`. Read the tables at run time and both stock and patched images are right. Code = prm 0x3081; do not use the GUI getter 0x6F0FDBAE, which #145 aliases | V |
| `keep_out` | | the claimed sites of sections 5 and 12; v17-v110 ops | V |

## 14. Menu contract (#89) and settings store (#92) on the E-P3

The E-P3 menu engine is the E-PM2's, not the E-P1's (no element table, no op-52 table): the GUI reads **settings by
id** through `fw_info`/`fw_info_set`, each setting has a check list (section 3.2) and the Custom Menu is an item table
of 16-byte rows. EPM2Mod adds rows this way on the E-PM2, camera-tested (`custom-menu-rows-6`: Peaking in A, Lowest S/S
Setting and Spot Metering in E, Load Looks and Debug Log in J): the item table copied and grown, its child list, the
page records that point at the child list, a list descriptor ("panel") per row, a value -> text list, the page code's
row constants (last index, count, row-state array size) and the group sizes in the `.data` image. Section 14.1 maps
each of those to the E-P3 (work in progress in this revision; the E-P3 live-view agent's rows #147 depend on it).

| E-P1 piece (#89 / #92, `rows.S`) | E-PM2 (EPM2Mod) | E-P3 | Label |
|---|---|---|---|
| element table / item -> element | none: item table rows `{group, text, setting, order, help, value list, 0}` 16 B, 0x7EBF3000 (stock) | Custom Menu item table **0x6F1DAAAC**, 75 rows of 16 B (section 3.2; E-PL3 0x6F1E8EB0, 71 rows) | V |
| op-52 value lists, value records | list descriptors (panel) `{setting, n, ptr items}`, e.g. 0x7F00BFBC; items 28 B `{.., text, .., value, ..}`; value -> text lists 24 B, table 0x7F014F90 | to map (14.1) | U |
| screen state table | page code row constants (0x7EDE9xxx) + row-state array | to map | U |
| group records (Custom E) | group sizes in the `.data` image (0x7E8EE850 + 2 g) | to map | U |
| free setting id (#92) | dormant settings with no reader (EPM2Mod look-editor `settings.md`: 653, 451, 448 ...) | candidates to scan: setting ids of the 581-entry id->tag table 0x6E9B2B60 with no reader | U |
| text (row label) | runtime write into the language table at each live-view refresh (EPM2Mod rule: "new menu texts are set at run time"); or in-place block-1 rename | block 1 English pointer array (section 3.2); runtime language table (fovea `osd_lang_cur` E-PL3 0x605FC9C0) | V table, U runtime cell |
| MIN SHUTTER in Custom E (#76 on the E-P1) | Lowest S/S Setting, Custom E (`lss-menu`, `lss-core`), camera-tested | port of lss-menu + lss-core | U (14.1) |
| PEAKING LVL, saved info-id array | Peaking list in Custom A (`peaking-menu`) | port | U (14.1) |

### 14.1 E-P3 Custom Menu facts (2026-12-23, `research_notes/E-P3 site map/menu_scan.py`)

| Piece | E-P3 | Label |
|---|---|---|
| Item table | **0x6F1DAAAC**, rows of 16 B `{u16 group, u16 label text, u16 setting, u16 0, u16 order in group, u16 help text, u32 kind}` (kind 65536 = opens a sub-page, else the value-list id); **73 rows** (0-72), then end rows with group 146 at rows 73 and 75. Groups 0-9 = Custom Menu A-J: A 11 rows (AF Mode ... Face Priority), B 6 (AEL/AFL ... Lock; row 13 Button Function, setting 1, sub-page), C 2, D 16 (HDMI ... USB Mode), **E 9** (EV Step, Metering, AEL Metering, ISO, ISO Step, ISO-Auto Set, ISO-Auto, Bulb Timer, Anti-Shock), F 3 (X-Sync., **Slow Limit** row 45 setting 269, Flash+exp.comp), G 10, H 7, I 3, J 6 (Pixel Mapping ... Eye-Fi) | V (dump; labels by `e3map.english`) |
| Item-table address loads | imm32 at 0x6F0DF2D1, 0x6F0DF40B, 0x6F0DF4B3, 0x6F0DF625, 0x6F0DF73C, 0x6F0DF747, 0x6F0DF990, 0x6F0DFA83, 0x6F0DFAF4 and the data word 0x6F0DFA94 (all in the Custom Menu page code, segment 3); no other reference | V (all aliases scanned: 9 imm + 1 data) |
| Row constants (EPM2Mod's "last index / count" edits) | `cmp 72` at 0x6F0DF2BB, 0x6F0DF49B, 0x6F0DF4EF; `cmp 73` at 0x6F0DF2C8, 0x6F0DF456, 0x6F0DF4FC | V (the E-PM2's are 83/84 at the same kind of sites: open, UP, DOWN) |
| Other tables loaded by that code | 0x6F1DB71C (at 0x6F0DF20C), 0x6F1DAF3C (at 0x6F0DF7F6, the end rows) | V loads, U meaning (the child list of EPM2Mod's design is the first candidate) |
| Group sizes | not found as a u16 array equal to the per-group counts in the .data image (the E-PM2 keeps them at 0x7E8EE850): computed from the table at run time, or stored another way | U |
| Settings read by the GUI | info getter 0x6E85E1D8 with id 392 (Image Aspect): 21 sites; with id 72 (Fn): 3 sites (0x6E8CF1E9, 0x6EC09578, 0x6EC09F8F); prm getter with 0x3081: 17 sites | V |

### 14.2 Menu internals (2026-12-23, second pass: `menu_scan2.py`, `menu_scan4.py`, fovea `sdk/lib/ui_epl3.c`)

| Piece | E-P3 | Evidence | Label |
|---|---|---|---|
| Child ("kid") list | **0x6F1DBB3C**, one 8-byte record per item row, `{u32 node, u32 avail setting}`: node = the page/list node the row opens (list rows: the row's list id, 35 of 36 list rows equal), avail = the setting whose check list greys the row (row 72 Eye-Fi = {173, 547}; fovea's E-PL3 `custom_menu_kid70` = {169, 547}, the same record one release apart). Writing avail = 0xFFF1 makes a row never grey (fovea, camera-tested on the E-PL3) | dump; fovea | V |
| Page records | 10 records of 40 B at 0x6F1DD1F8 + 40 g (g = tab A..J), word +8 = the child list (data words 0x6F1DD200 ... 0x6F1DD368: the only references to 0x6F1DBB3C) | scan | V |
| Group sizes | u16 x 10 at **0x6EAF9908** in the .data image = RAM **0x60353688** (11, 6, 2, 16, 9, 3, 10, 7, 3, 6 rows for A..J) | scan (the .data image copy rule of s12) | V |
| Row-state array | cleared with `mov 146,d1` at **0x6F0DF21A** (2 B x 73 rows) in the Custom Menu page code | scan | V |
| Item table, loads, row constants | s14.1 | | V |
| E-PM2 list descriptors / 28-byte items / value -> text table | **(WRONG, corrected in 14.4)** ~~do not exist in that form on the E-P3~~: no `{setting, count, ..., items}` descriptor is pointed at by any table for the 73 (node, setting) pairs, and no 28-byte item with the E-PM2's `2000, value, 192, 197` signature exists (0 hits; 814 on the E-PM2). The E-P3/E-PL3 generation builds each row's value text in code (fovea: `custom_menu_build` writes the 0x2D8-byte list model, GUI data slot 0xF, that the stock list view draws) | scans | V (absence), so the E-PM2 row recipe does not port |
| GUI state machine (fovea's camera-tested E-PL3 settings page) | super-state descriptors `ss_descs` **0x6F1AAA84** (16 words); **SS_MENU_MAIN = 0x6F1BB054** (15 states, 68 rows, 220 actions, 68 map rows, matrix **0x6F1BABE0**, actions **0x6F1BA870**, event map **0x6F1BA650**, wide byte 0); event map rows 5 / 6 = RIGHT 0x900A / OK 0x900C; matrix cells (row 5 / 6, state 4 StWizardMenu) = actions 12 / 13; actions 0, 1, 2 = 0x6F062017, 0x6F06201B, 0x6F06201F (no-ops), 12 = 0x6F0717B9 (RIGHT), 13 = 0x6F071C8B (OK), 200 = 0x6F0795A3 (GENIFA); super 0x0D = the stub descriptor 0x6F1B662C; GUI data store setter `gui_data_set` 0x6EFD893C; `gui_cur_panel` 0x60352238, `menu_cur_panel` 0x60352490, `custom_panel` 0x60353630, `custom_cur_item` 0x603536A2, `menu_flags_ptr` 0x60352F98, menu list view class 0x6F1419B4 | read: every one of fovea's 31 install-time stock words has its E-P3 value (E086 map, s13) | V |
| Language array in RAM (`osd_lang_cur`) | not carried by the map (fovea E-PL3 0x605FC9C0) | | U (the row-text step; see below) |

**Rows for #147: decision D-M1 made (owner, 2026-12-24): rows in the related Custom tabs, Eye-Fi stays** (placement:
#147 comment 8005708470). Route R2 placement + R1 page; checked in 14.3.

### 14.3 Rows in the Custom tabs: static check (2026-12-24, `rows_scan.py`, `rows_scan2.py`)

| Question | Finding | Label |
|---|---|---|
| Borrow a stock list? | Every row has its own node in the kid list (100-172, one per row; nodes are not table-driven lists, #14.2) and no two rows share a non-zero list id: confirmed. Kind-0 rows (Full-time AF 146 node 101, Focus Ring 56 node 106, Face Priority 358 node 129, Art LV Mode 530 node 127) also open their own node; whether a node's code reads the setting from the row (so that a new row pointing at node 101 with another setting would toggle that setting) is not read | V (structure), **U** (node code) |
| (a) Value beside a row | **(superseded by 14.4: table-driven, 0x6F1E8958)** the Custom page builds the list model in code (the GUI module around the only gui_data_set call with size 0x2D8, 0x6F093317, slot 0xF); per-row value text comes from code per node, not a table. A row whose setting word is 0xFFFFFFF1 shows no value (fovea's Eye-Fi row, camera-tested on the E-PL3) | V (model, fovea), **U** (how a new row gets a value text) |
| (b) Row-state array | **RAM 0x60716328, 146 B** (2 B x 73), cleared at 0x6F0DF21A by the page constructor 0x6F0DF204 (class 0x6F1DB71C); 6 immediates point at it (0x6F0DF213, 0x6F0DF29E, 0x6F0DF431, 0x6F0DF4D9 and two more in the page code); the next addressed RAM object is **0x607163BC** (read at 0x6F0942E2, 0x6F094315): room for **one** more row only. 8 rows need the array moved: 6 immediates re-pointed to 162 B of RAM we own (route B data, after P1). Other per-row bounds: the 6 row constants (`cmp 72` / `cmp 73`, s14.1), the group sizes (RAM 0x60353688), the 9 item-table loads + 1 word, the kid list's 10 page records | V |
| (c) Language array | **`osd_lang_cur` = 0x605FC788** on the E-P3 (`mov a0,(0x605fc788); bra; mov d0,a0; mov a0,(0x605fc784); mov (4,a0),d1` = fovea's E-PL3 code at 0x6E858D5C with 0x605FC9C0; readers 0x6E8545BF, 0x6E8545E5, 0x6E854615; the same -0x238 shift as the event slot): word 0 -> the current language's string pointers (1,341), word 1 -> their end. Labels and help of new rows: re-point unused text ids in that RAM array at our strings after each language load (fovea's method; EPM2Mod's for its rows). The ids must be texts no stock screen shows on the E-P3 (to pick by a reference scan of the text ids: not done) | V (cell), U (which ids) |
| (d) Insert mid-tab vs at the end | the item table and the kid list are index-parallel (row k <-> kid k), so an insert must go into both at the same index; the order field (u16 +8) is the position within the tab and must be renumbered for the tab's later rows; group sizes +1 per tab; the cursor `custom_cur_item` 0x603536A2 is a row index (a stale saved index after an update points at another row: harmless, I). Code that names rows by absolute index (fovea hard-codes row 70 on the E-PL3) is not yet searched on the E-P3 | V (layout), U (absolute-index users) |
| (e) OK / RIGHT per row | SS_MENU_MAIN state 4 (StWizardMenu), event-map rows 5 (RIGHT 0x900A) / 6 (OK 0x900C) -> actions 12 / 13 (0x6F0717B9, 0x6F071C8B): a cloned action table whose wrapper checks `custom_panel` 0x60353630 == `menu_cur_panel` 0x60352490 and `custom_cur_item` 0x603536A2 == one of our row indices, else the stock action (fovea's install, camera-tested on the E-PL3) | V (sites), I (E-P3 behaviour) |
| (f) MIN SHUTTER | a clone of Slow Limit (row 45, setting 269, node 146) in tab E is the stock flash slow limit, not an auto-ISO lowest shutter: the E-P1 #76 / EPM2Mod Lowest S/S behaviour needs an auto-ISO hook (EPM2Mod `lss-core`) not mapped on the E-P3. A clone row sharing node 146 with row 45: whether two kid entries may name one node is U | V (semantics), U (shared node, ISO hook) |

**Verdict: needs camera probe M1 (after P1), with R1-in-place-of-Eye-Fi as the fallback.** By static evidence the
placement works (item table, kid list, order, group sizes, row constants, moved row-state array, OK/RIGHT routing,
label strings through 0x605FC788). Three points stay U: a value text beside our rows (a: a row with setting 0xFFFFFFF1
shows none, which is acceptable if each row's value is shown on its page), whether a new row may reuse a stock node
(a / f), and absolute row indices in the page code (d). Probe **M1 `e-p3-v27-rowprobe`** (route B, so after P1): one
row in tab A after MF Assist (setting word 0xFFFFFFF1, its own label through a lent text id, OK opens a one-option
page of the R1 kind), the row-state array moved, tabs A-J opened and scrolled, Myset save/load, Reset. Pass = the row
draws, OK/RIGHT open the page, every stock row and the cursor behave as stock. A second M1 row reusing node 101 with
a dormant setting answers the node question. If M1 fails: R1 as specified (one Features page in place of the Eye-Fi
row) is the fallback. MIN SHUTTER additionally needs the auto-ISO hook (a separate study, as EPM2Mod `lss-core`).

### 14.4 CORRECTION (2026-12-24): the E-P3 menu IS table-driven; 14.2 and 14.3 were wrong on this

14.2 said the E-PM2's value -> text tables and list items "do not exist in that form on the E-P3" and that value text is
"built in code"; 14.3 (a) and the #147 comments repeated it. **That is refuted.** The searches had assumed the E-PM2's
constants and record sizes. What is there (`vtext_scan.py`, `node_scan.py`, `mcon_scan.py`):

| Piece | E-P3 | Evidence | Label |
|---|---|---|---|
| Value -> text directory | **0x6F1E8958**, one word per **node id**, 563 words, 0 = no value text. Readers 0x6F0FDCF1, 0x6F0FDDA4 (`cmp 563`), 0x6F0FDDBB: the paired twins of the E-PM2's three readers of 0x7F014614 (loads 0x6F0FDCF7, 0x6F0FDDB0, 0x6F0FDDC8) | E101 pair map, code | V |
| Its lists | 24-byte entries `{s32 value, s32 kind, s32 text, 0, 0, 0}`, end value -15: the E-PM2's layout. Shared Off/On list **0x6F1E7050** `{0, 2, 191 "Off"}, {1, 2, 198 "On"}` | read | V |
| Node table | **0x6F1DCE2C**, 40-byte records `{u32 node, s32 parent or -15, u32 page class, u32, u32, u32 -> kids, ...}`, 18 immediate references; tabs A-J = nodes 25-34, whose kids pointer is the shared child list 0x6F1DBB3C (the "page records" of 14.2) | read | V |
| A row's u16 at +12 ("list id") | **the row's node id** again where the row shows a value (102, 104, 105, 107, ...), 0 where it shows none (Full-time AF 101, Focus Ring 106): it selects the value -> text list | 36 of 36 rows | V |
| Stock Off/On rows | Reset Lens (node 104), Bulb Focusing (105), MF Assist (107), AF Illuminat. (109), AEL/AFL Memo (111), Rls Priority S / C (117, 118): **page class 23, no kids, the shared Off/On text list** | `node_scan.py` | V |
| Value lists of the settings (mode controller) | **0x6EA159D0, 402 records of 20 bytes** `{u16 info, u16 key, ptr raw, ptr gui or 0, u16 bytes, u16 width, u8 clamp, u8 type, u16}`; count read at 0x6E8FA582 and `cmp 402` at 0x6E8FA6B6; hashed at start-up into RAM 0x60610B74 (0x6E8FA668) | read, code | V |

**What this changes for #147 (rows in the Custom tabs, D-M1).** The value beside a row is **not** an open question any
more: a row whose +12 field is a node with an entry in 0x6F1E8958 gets its text from that list, and an Off/On row can
name the shared list 0x6F1E7050. So the EPM2Mod row recipe (camera-tested on the E-PM2) does apply in this form: item
row + child entry + a node id with a zero word in 0x6F1E8958 + a node record of class 23 + the setting's value record.
Open points, each static: where a class-23 page takes its selectable items from (32-byte items were seen at
0x6F1D3AF4, their descriptor not yet found); a free node id below 563 and room for its 40-byte record; whether the
setting needs a mode-controller record (402 is a compared constant). The row-state array limit of 14.3 (b) and the
language array of 14.3 (c) stand. R1 pages (14.2) are then a fallback, not the plan; probe M1 should test one class-23
Off/On row first.

**Settings store (#92) on the E-P3:** tag **0x85D4** exists with **10,800 entries** (registry record 0x6E6753AC,
`d4 85 30 2a`, defaults 0); its users index it `slot x 1162 + bank x 581 + id` (ids 0-580 = the 581 setting ids;
copy loops 0x6E85E593 / 0x6E85E5CF move 1,162 entries, slot a u8; reader 0x6E85E604 checks id <= 580). The E-P1 has
the same structure (5,000 entries, 862 per slot) and its #92 store uses the spare tail 4936-4999. On the E-P3 no
slot can reach past index 9 x 1162 - 1 = 10,457 within the 10,800 entries, so **indices 10,458-10,799 are spare**;
proposed store: **0x85D4 indices 10,736-10,799** (64 entries, the E-P1 layout of two 128-byte slots with CRC-32),
read/write with the prm getter/setter (d0 0x85D4, d1 index). Labels: layout V (code read), spare I (array bound; the
other literal users 0x6E85688B (debug dump), 0x6EB8C2A7, 0x6F3275D6 not read), power-off save U (the E-P1's camera
step C0, same here).

## 15. Evidence scripts: tests, mutation, CRAP (2026-12-23)

`research_notes/E-P3 site map/`: `e3map.py` (bodies, pair maps, objdump parsing, masked twin compare, call sites and
frames, immediate references, English texts), `loadmap.py` (boot copies, gaps, 0xFF runs, pointer scan), `xmap.mjs`
(om-emu pair maps, heavy), the read-only scanners `aspect_scan.py`, `fn_scan.py`, `menu_scan.py` (one-off evidence
dumps, no logic to test beyond the library), `crap.py`.

- Tests: `test_e3map.py`, 27 host tests on synthetic inputs (no stock file):
  `uv run --no-project --python cpython-3.12-macos-aarch64-none --with pytest --with pytest-cov pytest -q test_e3map.py --cov=e3map --cov=loadmap --cov-branch`.
  27 passed; coverage e3map 97 %, loadmap 98 % (uncovered: the file loaders `body()`, `block1()`, the objdump runner
  `dis()` and `__main__`).
- CRAP (`python3 -I crap.py cov.json e3map.py loadmap.py`): max 7.0 (`loadmap.main`, complexity 7, covered), none over
  30.
- Mutation testing not run: owner decision (2026-12-23, no mutation runs in this session; a partial run was stopped
  on the owner's instruction and its `mutants/` removed, no result is claimed). Not needed before this issue is ready:
  the scripts are read-only evidence tools whose every output used in this spec was checked against the bytes
  (disassembly listings, stock-byte `checks` in `loadmap.COPIES`), and the 27 tests cover every function but the file
  loaders. The `[tool.mutmut]` section of `pyproject.toml` is kept for a later run.

**Added 2026-12-24** (`test_aspect.py`: `aspect_ops.py`, `aspect_tables.py`, `mcon_scan.py`, `stride_scan.py`, `vtext_scan.py`, `node_scan.py`):
21 tests, 48 with `test_e3map.py`, all pass (2026-12-24); they need the unpacked stock blocks and objdump. CRAP: max 12.0
(`aspect_ops.playback`, complexity 12, 100 % covered), none over 30. Mutation testing not run: owner decision; not needed before the issues are ready (the patch list asserts every
stock byte and its code is executed by the tests).

## Builds: reproduce and rebuild

Checked 2026-12-09 on the Mac mini: the `make.py` and builder commands below were run and gave the sha256 in the table (the stock
files and the toolchain were already in place). The firmware files stay on that machine in `build/<name>/` (git-ignored, never published); the build spec is all that is needed to make one again.

| Build | Build spec | sha256 of `DCOLYMP/E0859999.BIN` | Pinned | State |
|---|---|---|---|---|
| `e-p3-no-ibis-v17` | `builds/e-p3-no-ibis-v17.json` | `f704fd5e9f262d8bc9a305f8e71205030f99892a11fefd77b02da8ecb5dfe464` | yes | camera-tested (BODY 1.7); the base of the three below |
| `e-p3-no-ibis-portra-v18` | `builds/e-p3-no-ibis-portra-v18.json` | `8a89e5b232f7de0e714e52399157a92bfe99ffb2140efa63a2056177158dc229` | no | camera-tested 2026-12-04 (BODY 1.8); the Portra look is still being judged, so not pinned |
| `e-p3-no-ibis-portra-v19` | `builds/e-p3-no-ibis-portra-v19.json` | `770c8ac44c19f8e418531aa3a9a38415924e4b3d0c8228ff3541c8f78a53ec2a` | no | built, never flashed |
| `e-p3-no-ibis-films-v110` | `builds/e-p3-no-ibis-films-v110.json` | `5828f18a6067a5396cdf3d429652b3293dd572f880d0d413cb469b58dbffe820` | no | built, never flashed |

### 1. Firmware from the build spec

Python 3.9+, macOS or Linux; no compiler.

```sh
python3 -I tools/fetch.py e-p3            # the stock file OLY_E_085_1600_0000_0000.BIN into firmware/, sha256 checked
python3 -I tools/make.py builds/e-p3-no-ibis-v17.json builds/e-p3-no-ibis-portra-v18.json builds/e-p3-no-ibis-portra-v19.json builds/e-p3-no-ibis-films-v110.json
```

`tools/make.py` checks the stock file's sha256 and every `expect` byte, writes `build/<name>/card/DCOLYMP/E0859999.BIN` and prints its
sha256, which must equal the table. For a pinned spec it refuses to write anything else.

### 2. The build spec from its sources

No compiler is needed (data only). The generator reads EPM2Mod's data and the E-PM2 stock file as well:

```sh
git submodule update --init third_party/EPM2Mod      # not --recursive
python3 -I tools/fetch.py e-p3 e-pm2
python3 -I tools/port_film_xp.py                     # writes builds/e-p3-no-ibis-portra-v18.json, -portra-v19.json and -films-v110.json
git status --short builds                            # must print nothing: the three specs come out unchanged
```

`e-p3-no-ibis-v17` has no builder script: four ops (Disable IBIS and the BODY 1.7 marker), described in `bodies/e-p3/NOTES.md`.
When v19 or v1.10 passes on the camera, pin it by adding the sha256 of the table to its spec as `"sha256"`.
