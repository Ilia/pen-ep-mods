# #138 [E-P3][2.7] Baseline and site map for the 2.x feature stack

The original research below predates the 2.7 work. For the current reset check see section 8 and the
[extended load map at `f4b15ce`](https://github.com/Ilia/pen-ep-mods/blob/f4b15ce/docs/specs/issue-138-e-p3-baseline-site-map.md#12-load-map-and-code-space-2026-12-23-replaces-section-38).
Labels: **V** read from the bytes or disassembly (address given), **I** inferred, **U** needs a camera measurement or a search not done yet.
Issue: https://github.com/Ilia/pen-ep-mods/issues/138. Unblocks #126, #139-#148.
Base: stock E-P3 fw 1.6 (`firmware/OLY_E_085_1600_0000_0000.BIN`, E085, TruePic VI). Block 0 = main code, runtime base **0x6E601420** (container address 0x402C0000), uncached alias +0x40000000 (0x6E.. = 0xAE..). Block-0 offset = address - 0x6E601420. (V, `bodies/e-p3/NOTES.md` check 2.)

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

P1 uses the camera-tested fixed-IS-OFF 1.7 image. The boot loader does
not copy the whole MAIN block. Three changes relative to 1.7 test the
additional range with data alone:

1. At `0x6E60190A`, change the end of the segment-1 read from
   `0x6EA6C974` to `0x6EA80000` (exclusive). That adds **79,500 bytes**.
2. Store the UTF-16 format `%X.P` and its terminator at `0x6EA7F000`.
3. Point only the BODY formatter at that address. The native `1.P`
   output occupies exactly eight bytes including its terminator.
   `1.P1` would overrun the stock allocation.

On 2026-12-27 the packed P1 replay started with the marker absent. All
79,500 bytes matched flash immediately after the read at `0x6E60191B`
and again at live view. Setup → Firmware supplied 1 and 6 to the
formatter and drew `1.P` with its terminator. The named replay passed
without skips, boot and updater passed 10/10 and live view passed 77/77.
Stock and P1 both ran CPU 1 and reached 813 requests and 283 MOV wakes.
Rollback restored every stock block. The damaged file left flash intact.

The original unpinned P1 spec SHA-256 was `f75625218acece99107088c01a1c913791cf3b3de136496246e41a8fa3a8e136`.
Only 30 MAIN bytes differ from stock. The packed file and local staging
copy matched byte for byte. Targeted mutations: 13/13 builder, 15/15
replay selection, 30/30 guest observation. No survivors. Maximum CRAP
was 24 in the Python staging driver and 3 in the JavaScript replay.

The repeat run checked that all 79,500 bytes started clear, not just
the marker. It required exactly one reset read and retained a snapshot
of that first copy. Packed P1 passed again (1/1, no skips). The revised
replay caught 26/26 mutations. The shared reset and low-battery checks
caught 13/13. Both normal and low-battery 1.Z starts passed, including
the CPU 1 and device checks on the native low-battery error path.
Maximum CRAP was 27.8 in the Custom Menu startup helper.

**Camera check after emulator verification:** start cold, reach shooting,
inspect BODY **1.P**, switch off and repeat. Stop on a blank display,
restart loop or incorrect text. For recovery see section 11. A visible
marker proves access to the string only. It does not prove execution in
the added range or the availability of the overlay buffers.

**Camera pass, 2026-12-28:** The owner confirmed that Setup → Firmware
showed **BODY 1.P** and live view worked again after switching off and
back on. The uncached read from the second card matched the P1 firmware
hash below. This confirms the camera could read the marker at `0x6EA7F000`.
Only the emulator compared all 79,500 bytes.

- Tests for scripts: `tools/test_e3_audit.py`, 13 tests, run `python3 -I tools/test_e3_audit.py`. Mutation (mutmut, scratch copy, `e3_audit.py` only): 157 mutants, 157 killed, 0 survivors. CRAP (coverage 98 % lines+branches, 100 % per function; complexity `audit` 13, `runs` 6, `pointers` 4, `kind` 4, `main` 3): max CRAP 13, threshold 30, none over. The one uncovered line is `sys.exit(main(...))` under `__main__`.

## 9. Decide before build

1. Owner: does the E-P3 2.8 candidate keep 1.10's names Tri-X / Velvia in Light Tone / Pale & Light slots, or are other slots preferred (the E-PM2 evidence says Light Tone is clean, Pale & Light is not)?
2. Use the P1 reset check in section 8 before any combined camera test.
3. Code region for the first E-P3 code spec: proposed sub-range of 0x6EA70000-0x6EAEA000 (I); size budget to be set by #126. Nothing here claims bytes.
4. Where the run-once card read hooks in (3.5): `cw_updateDisplay` gated on `fat_mounted` (I) vs a start-up site not yet found.
5. Free setting ids, text ids and menu rows (3.2) are unchecked: the first spec that needs one must check every table.
6. Key probe: a one-off camera run to log key codes (Fn, buttons, touch) before #144.

## 10. Regression list (every build after this)

P/A/S/M, ART modes and each art filter, ART BKT, menu (all pages), playback, RAW Data Edit, card update path (way back to stock with OK held), movie start/stop, power cycle, Myset save/load, Reset. Photos checked with `tools/photo_check.py`.

## 11. Rollback

Flash `firmware/OLY_E_085_1600_0000_0000.BIN` as `DCOLYMP/E0859999.BIN` alone on the card with OK held at power-on (emulator way-back check passes for every build, NOTES check 3; camera-proven stock -> 1.7 only), or flash `e-p3-no-ibis-v17`.

## Builds: reproduce and rebuild

Checked 2026-12-09 for 1.7–1.10 and 2026-12-27 for P1 on the Mac mini: the `make.py` and builder commands below were run and gave the sha256 in the table (the stock
files and the toolchain were already in place). The firmware files stay on that machine in `build/<name>/` (git-ignored, never published); the build spec is all that is needed to make one again.

| Build | Build spec | sha256 of `DCOLYMP/E0859999.BIN` | Pinned | State |
|---|---|---|---|---|
| `e-p3-no-ibis-v17` | `builds/e-p3-no-ibis-v17.json` | `f704fd5e9f262d8bc9a305f8e71205030f99892a11fefd77b02da8ecb5dfe464` | yes | camera-tested (BODY 1.7); the base of the three below |
| `e-p3-no-ibis-portra-v18` | `builds/e-p3-no-ibis-portra-v18.json` | `8a89e5b232f7de0e714e52399157a92bfe99ffb2140efa63a2056177158dc229` | no | camera-tested 2026-12-04 (BODY 1.8); the Portra look is still being judged, so not pinned |
| `e-p3-no-ibis-portra-v19` | `builds/e-p3-no-ibis-portra-v19.json` | `770c8ac44c19f8e418531aa3a9a38415924e4b3d0c8228ff3541c8f78a53ec2a` | no | built, never flashed |
| `e-p3-no-ibis-films-v110` | `builds/e-p3-no-ibis-films-v110.json` | `5828f18a6067a5396cdf3d429652b3293dd572f880d0d413cb469b58dbffe820` | no | built, never flashed |
| `e-p3-v27-loadprobe` | `builds/e-p3-v27-loadprobe.json` | `16cdbe3847e32df0dcfb70d1e4f1634b67fa42cfc2b25b386c62cc3cf6f4b60c` | yes | passed on camera 2026-12-28: BODY 1.P and live view after restart |

### 1. Firmware from the build spec

For P1, use the emulator submodule and local `build/node/bin/node`.
No MN10300 toolchain is required. The builder verifies the SHA-256 of
the stock file and the 1.7 spec, reproduces the pinned 1.7 binary and
checks the new image's changed bytes against the six operations.
Both the builder and `make.py` require the camera-tested firmware hash.
The pinned JSON has SHA-256 `0895d0e50520d3983bf525929b232b2b1cfa358f217e651f98503d5992fd2a3f`.

```sh
python3 -I tools/fetch.py e-p3
python3 -I "research_notes/E-P3 live view/build_loadprobe.py" builds/e-p3-v27-loadprobe.json
python3 -I "research_notes/E-P3 live view/test_loadprobe.py"
python3 -I emulator/test_loadprobe_gate.py
python3 -I tools/make.py builds/e-p3-v27-loadprobe.json
```

Earlier builds:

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
