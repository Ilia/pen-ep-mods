# #142 [E-P3][2.7] Built-in film looks in ART slots and Picture Mode, bursts blocked (+ the SD-card look loader): spec (research, 2026-12-23; vignette in every ART slot added 2026-12-24, section 3.4)

Issue: https://github.com/Ilia/pen-ep-mods/issues/142. Body: E-P3, E085 fw 1.6, block 0 base 0x6E601420 (block-0
offset = address - 0x6E601420). Foundation: `docs/specs/issue-138-e-p3-baseline-site-map.md` (s3.3 art-filter
parameter path, s12 load map and code routes, s13 getters, s14 menu contract) and `bodies/e-p3/NOTES.md` (v18/v110
slot studies). Labels **V** / **I** / **U**. Static research: nothing built or flashed.

## 1. E-P1 reference

| Feature | E-P1 2.7 (`e-p1-v27-overlays14`, from 2.1-2.3) | Source |
|---|---|---|
| Six built-in looks in ART 1-6 | LEICA M (ART 1 = Pop Art slot), PRO-MIST (ART 2 = Soft Focus slot, its blur weights), ORANGE & TEAL (ART 3 = Pale&Light), EVERYTHING (ART 4 = Light Tone), TRI-X 400 (ART 5 = Grainy, its grain), CINE 800 (ART 6 = Pin Hole, its vignette); menu names in the English text table | `tools/port_ep1_film_mod.py` (MrJoshMurray/ep1-film-mod, MIT), `research_notes/E-P1 SD loader/`, `E-P1 art filters in PASM/`, `docs/specs/issue-27-more-film-looks.md`, #111 |
| Looks in the P/A/S/M Picture Mode list | route A: Picture Modes 7-12 map to the art codes (stub 0x6F1B2200) | `E-P1 art filters in PASM/README.md` |
| Bursts blocked while a look is active | 12 + 6 drive rules (item 2053) making sequential single for the film modes, because the buffered post-pass works in a fixed frame buffer | `burst-block.md`, `docs/specs/issue-110-burst-film-looks.md` |
| Smooth preview (#9) | ART LV jump-table entries of the film slots moved to the direct handler (no frame cap) | v25 ops 0x404688 / 0x4046AC |
| SD-card loader (2.3) | `LOOKS/ART1.LUT .. ART6.LUT` (format `LUT1`: tone 256 x u16, 6-axis sat/hue, matrix, WB, vignette 64 x u16, settings, 16 B name), read once after the card mounts, copied into the slot tables; an invalid file keeps the built-in look | `research_notes/E-P1 SD loader/release-2.3/loader6.s` |

## 2. E-P3 facts

### 2.1 Slots, values, codes (V)

| ART entry | Stored prm 0x9481 | Main code (LV code) | Module (E-PM2 twin) | Today on the E-P3 builds |
|---|---|---|---|---|
| Pop Art | 100 | 70 (79) | ISP only | stock |
| Soft Focus | 101 | 69 (78) | soft-focus effect | stock |
| Pale & Light Color | 102 | 71 (80) | ISP only | Velvia (v110, untested) |
| Light Tone | 103 | 72 (81) | ISP only | Tri-X (v110, untested) |
| Grainy Film | 104 | 74 (83) | rough monochrome + block 2 noise | stock |
| Pin Hole | 105 | 73 (82) | pin hole effect (vignette) | stock |
| Diorama | 106 | 86 (88) | diorama | stock |
| Cross Process | 107 | 85 (87) | ISP only | Portra 400 (v18, camera-tested) |
| Gentle Sepia | 108 | 91 | gentle sepia | stock |
| Dramatic Tone | 109 | 96 | dramatic tone | stock |

Evidence: mcon value list of info 169 (prm 0x9481) at **0x6EA15C50** (stored 100-109 for GUI 8-17); value -> code
table **0x6EA15360** = `70 69 71 72 74 73 86 85 91 96` (u8, read); LV codes = main + 9 for 69-74 (the look-curve jump
table 0x6E967F6C has the same stub for 69/78, 70/79, ... V); modules from the E-PM2's identical code list (EPM2Mod
09 s2: Pop Art, Pale&Light, Light Tone, Cross Process are ISP only) (I for the E-P3 module of each code, V for the
codes). The entry names per value: I from the E-PM2 (same 100-109), camera C1.

### 2.2 Colour stages per slot (V, read from the selectors)

| Stage (selector) | 69 Soft Focus | 70 Pop Art | 71 Pale&Light | 72 Light Tone | 73 Pin Hole | 74 Grainy |
|---|---|---|---|---|---|---|
| Tone (RGB gamma, 8 tables per record; compare chain **0x6E7632A4**) | **shared default** (0x6E9677B4 / 0x6E967794) | **shared default** | own record 0x6E9677D4 | own record 0x6E9677F4 | **shared default** | **shared default** |
| Look curve (jump table 0x6E967F6C, code - 8) | own stub 0x6E7656ED | own 0x6E7656F6 | own 0x6E7656FF (table 0x6E949064) | own 0x6E765708 (0x6E949264) | own 0x6E765711 | own 0x6E76571A |
| Saturation (32-slot hash 0x6E967DEC, key code - 68) | own stub 0x6E764F26 | own 0x6E764F2F | own 0x6E764F38 (pair 0x6E950D38) | own 0x6E764F41 (0x6E950D3C) | own 0x6E764F4A | default (none for key 6) |
| Six-axis (64-slot hash 0x6E967BEC, key code - 8) | own stub 0x6E764AA4 | own 0x6E764AB3 | own 0x6E764AC2 | own 0x6E764AD1 | own 0x6E764AE0 | default 0x6E764C4B |
| 12-region (16-slot hash 0x6E967EEC) | default | default | default | default | default | default |
| Effect module data | blur weights: U | - | - | - | vignette table **0x6E93BBA4** (V, s2.6) | grain (block 2, stock) |

So, data only (in place, like v18/v110): look curve, saturation and six-axis for all six slots, and the tone record
for 71 and 72 (and 85/87). The tone of 69, 70, 73 and 74 is the shared default record (Natural's and the other
picture modes'): a film there needs a new tone record and a selector change (s3.2), which is code. The E-P3 has no
art matrix stage found (#138 s3.3, U) and no WB-per-slot path found: those parts of an E-P1 look are left out, as v110
left them out.

### 2.3 Picture Mode in P/A/S/M (V)

The Picture Mode setting's mcon list already holds the ten ART entries (GUI 8-17 -> stored 100-109, 0x6EA15C50), so
on the E-P3 a film in an ART entry is a Picture Mode in P/A/S/M without E-P1's route A (I that the stock Live Control
and the Picture Mode menu show them in P/A/S/M: the E-PL3/E-P3 generation offers ART in Picture Mode; camera C3).

### 2.4 Bursts (I, by construction)

A film here changes only the tables that the stock processing of the same code reads; no post-pass, buffer or module
is added (the vignette of s3.4 adds a stock stage; its burst case is there). So each film slot keeps its stock drive rules and buffer use: what stock allows in Soft Focus / Grainy /
Pin Hole (buffered modules) or in the ISP-only slots is what the film allows. The E-P1 needed its own guard because
its films were new Picture Modes (route A) that no stock rule covered, and its buffered post-pass used a fixed frame
buffer. ST-07 FR1 ("prevent incompatible sequential shooting while a modified film look is active") is met if each
film slot's stock burst works: camera C5 checks a burst in each film slot; a failing slot gets a drive rule (the mcon
rule table of the Drive item 2073, located when needed: U, only if C5 fails).

### 2.5 Smooth preview (#9)

The E-P1 moved its film slots off the 180-470 ms frame-capped LV handler. On the E-P3 the LV art handler per code is
U (the LV handler 0x6E75A7B0 is mapped, its art table is not). The ISP-only slots run as stock filters; Soft Focus,
Grainy and Pin Hole keep their stock LV rate. Camera C4 records the preview rate per slot; a change is a follow-up.

### 2.6 The still vignette (2026-12-24, all V unless marked; read from the bytes)

**The E-P3 already has "Add Pin-Hole Effect" (text 765) for any filter, as a stage of its own.** So the every-slot vignette
needs no new post-pass, unlike the E-P1 (#113). Source names in the image: `img_art_ef_shading.c`, `img_art_ef_function.c`.

| Part | E-P3 |
|---|---|
| Record bytes | +14947 Picture Mode value (100-109 = ART), +14986 aspect, **+15590 effect master**, +15591 soft focus, **+15592 pin hole**, +15593, +15594, +15595 other effects |
| Settings | prm 0x6201 (id 541) master, 0x61C1 (538), **0x61D1 (539) pin hole**, 0x61E1 (540), 0x6A01, 0x6B11 |
| Filled by | the shot, 0x6E793FBF-0x6E794030 (record d2); RAW edit, 0x6EB5BA5B-0x6EB5BADD (record a2; filter at 0x6EB5B8B2); ART bracketing, 0x6E8E2D44 (entry -> record a0), entries packed from the base record at 0x6E794DD0 |
| Post-pass dispatcher | 0x6E8DD438 (one caller, 0x6E8E4845): filter 101 -> 0x6E8DE8D2, 105 -> 0x6E8DEAC0, 104 -> 0x6E8DEEF1, 106 -> 0x6E8DF2C6, 108 -> 0x6E8DF6A0, 109 -> 0x6E8DF929, **others only if master = 1**; then the effect chain 0x6E8DCF8D |
| Pin-hole stage in the chain | 0x6E8E0BD4: runs 0x6E8DEC94 if +15592 = 1 **or the filter is 105**; the preview's twin 0x6E8E0BF4 -> 0x6E8DEDDE |
| Map build | 0x6E74421A(struct {map, w, h, cw, ch}) -> 0x6E744090(table, scale 0x60E64000 / ((cw^2 + ch^2) / 4)); one table, **0x6E93BBA4**, 64 x u16, 1024 = 1.0, loaded at 0x6E744249. Still callers **0x6E8DED23** (main) and **0x6E8DEE43** (preview); live view 0x6E8A2420 |
| Index | entry = 24.2 x (r / corner)^2: **the E-P1's law, so its tables and the `LUT1` vignette section fit unchanged** (entry 24 = the corner) |
| Map size | **128 x 96** at most (per aspect, 0x6E93A230, #145), applied by an image-hardware job. The E-P1's CPU pass over 12 MP does not exist here |
| Map memory and cache | own allocations (0x6034D114; 0x606101C8, 3 words), not the filters' scratch; kept while filter, aspect and all effect bytes match (key 0x606101E0-EC, test 0x6E8DE1A5, written 0x6E8DE273), freed otherwise |
| Buffer plan of a shot | 0x6E8E6178 reads the settings, not the record: heavy filter or master <> 0 -> 0x6E8E6267 |
| Drive rules | no mode-controller rule names 538-541, so the mode controller allows sequential shooting with the effect on |

The E-P1's hazards: the map under glow / grain scratch (**absent**: own memory); a stale map after a slot change (**absent**:
the filter is in the key, and the tables are fixed after start-up).

## 3. Patch design

### 3.1 Looks and slots (decision D1)

Default (E-P1 parity): the E-P1 slot of each look is the same filter slot on the E-P3: LEICA M -> Pop Art (100),
PRO-MIST -> Soft Focus (101), ORANGE & TEAL -> Pale & Light (102), EVERYTHING -> Light Tone (103), TRI-X 400 ->
Grainy (104), CINE 800 -> Pin Hole (105). Cross Process keeps Portra 400 (v18, camera-tested); Diorama, Gentle Sepia
and Dramatic Tone stay stock. v110's Tri-X and Velvia (in 103 and 102) are replaced by EVERYTHING and ORANGE & TEAL
(the owner may keep them instead: D1).

### 3.2 Data per slot (phase 1: no code; phase 2: tone records for 69, 70, 73, 74)

How the E-P3 tables are made from the E-P1 looks (builder `research_notes/E-P3 film looks/port_ep1_looks.py`, to
write; method of `tools/port_film_xp.py`, whose v18 output passed the camera):
1. **Tone.** For each E-P1 look and channel c, the E-P1 look curve L_c (its slot's RGB gamma tables in
   `e-p1-v27-overlays14`, read from the built image) and the E-P1 Natural curve N_c give G_c = L_c(N_c^-1(x)) on 0..1023
   (monotone check, linear between known values). The E-P3 tables of the slot := G_c applied to the E-P3 default
   record's table of the same column (as `slot_ops`: clamp 0..1023, refuse if not rising). Single-record slots (71, 72
   have one record for all three channels) take the mean of the three G (v110's rule); per-channel looks get a
   three-record slot only where the E-P3 has one (85/87) or in phase 2.
2. **Look curve.** The E-P1 slot's stage-2 Y curve (`0x6F2FE374 + 0x200 k`, picture-params.md) relative to the E-P1
   Natural Y curve gives G_Y; the E-P3 slot's look-curve table := G_Y applied to the E-P3 identity look curve
   (film-portra-xp's identity table, `port_film_xp.py`). In place: each slot's table is referenced only by its stub
   (V for 71, 72, 85: NOTES; the builder checks the reference count for 69, 70, 73, 74 with `e3_audit`'s pointer scan).
3. **Saturation.** The E-P1 slot's saturation gain -> the slot's pair (256 = 1.0; 0 = black and white for TRI-X).
   Pairs of 69, 70, 73: read from their stubs (0x6E764F26/2F/4A) by the builder (`mov imm32,a0` decode), V method.
4. **Six-axis.** The E-P1 6-axis wheel (6 sat + 6 hue, the `LUT1` +528 section) -> the E-P3 six-axis entry's
   values (the stub loads a 12-value record: 0x6E764AC2 = sat 0, 25, 0, 15, -5, 5; hue 0, 2, 0, 0, 2, -2 for 71, NOTES).
   Unit and axis order R Y G C B M vs R Y B G C M: I; the builder maps by name and the camera check C2 judges.
5. **Names.** English text records of the ten ART names (block 1): each slot's name replaced in place (the "@A0xx@"
   icon prefix kept, NUL padded; `port_film_xp.names`): "LEICA M", "PRO-MIST", "ORANGE&TEAL" (11 chars; the stock
   names are 10-16 chars, so all fit in place), "EVERYTHING", "TRI-X 400", "CINE 800" (V method: v18's 20 renames
   passed on the camera). The same names feed #143's table T.

Phase 2 (after probe P1 of #138 s12.1; route B): a selector stub on the tone chain so 69, 70, 73 and 74 get their
own records: hook 0x6E7632BF (10 B: `cmp 102,d1; beq; cmp 103,d1; beq; bra 0x6E763316`) -> `jmp TS` + 5 nops; TS
re-does the 102/103 test (-> 0x6E76330E), maps 69/78, 70/79, 73/82, 74/83 to their new records (a0), `jmp 0x6E763327`,
else `jmp 0x6E763316`. About 60 B of code (route A or B), 4 records x 8 table pointers and 32 tables x 512 B (16 KiB,
route B). Until phase 2 these four looks have the slot's own look curve, saturation and six-axis over the default
tone: their contrast and colour, not their per-channel tone (stated in the release notes).

### 3.3 SD-card loader (E-P1 2.3)

Port of the E-P1 2.3 loader behaviour with the E-P1 file format `LUT1` (so one card works on both bodies), on the
E-P3's file RPC and start point:
- Files: `LOOKS/ART1.LUT .. ART10.LUT` (the file name picks the ART entry 100..109); sections used on the E-P3: tone
  (+16, into the slot's tone tables by the s3.2 step 1 rule), 6-axis (+528, into the six-axis record), vignette (flags bit 3, +574: s3.4), name (+706, into
  the English text record and #143's table T), saturation setting (+702 byte 2, into the saturation pair). Matrix and WB
  sections are ignored (no E-P3 stage found, U) and reported as such in the release notes.
- Start point: segment 3's constructor entry 0x6F1E9284 (#138 s13.2: runs in Usr1 after the segment-3 copy, normal
  start only; the E-PM2 applies its stored looks at the same point, camera-proven) and a retry on the first GUI state
  when the card is not yet mounted (`fat_mounted` u16 0x6059C92C). File calls: open 0x6E7B7518, read 0x6E7B75D8, close
  0x6E7B7540 (fovea's E-PL3 signatures: `fopen(path, mode)`, `fread(buf, size, n, fp)`; I on the E-P3 by the twin)
  from a task that may block (EPM2Mod and fovea both load from their own task; E-M10 mod: a GUI callback froze, so
  never from the GUI handler: the start routine creates a task with OlyTaskCreate and returns).
- Space: about 1.5 KiB of code and a 1 KiB file buffer: **route B only (needs probe P1)**. Tables written in place
  (they are in segment 1, RAM at run time).
- Checks as the E-P1: every section validated before anything is copied; an invalid or missing file keeps the
  built-in look; the run-once flag in RAM.
This part is "ready" only as far as P1: if P1 fails, the loader moves to route C (#138 s12) and this section is redone.

### 3.4 The look's vignette in every ART slot (owner decision 2026-12-24; after probe P1)

**Rule:** the look decides, no menu switch. A look with a vignette sets the stock effect bytes for its shots, and the stock
stage draws it with the look's own table. Sources: `research_notes/E-P3 art vignette/vig.S`, `vignette_ops.py` (7 ops, stock bytes
asserted).

| Op | Site (block-0 offset) | Stock -> new | What |
|---|---|---|---|
| data | 0x6EA7D800 (0x47C3E0), 1,748 B | 0xFF -> image | stubs, `VTAB` 0x6EA7D92C (10 pointers), stock table copy 0x6EA7D954, ten slot tables 0x6EA7D9D4 + 128 k |
| S1 | 0x6E79402B (0x192C0B) | `f1e8fa50eb3c` -> `dc17982e00cb` | shot record filled: look flag |
| S2 | 0x6EB5BADA (0x55A6BA) | `f1e8f0502cc144` -> `dc7a1df2ffcbcb` | RAW edit record filled: look flag |
| S3 | 0x6E8E2DBE (0x2E199E) | `fa50eb3cca11` -> `dca8aa1900cb` | ART bracketing: settings again, then this filter's look |
| W | 0x6E8E61E4 (0x2E4DC4) | `16aa00c804ca7e` -> `dcbc761900cbcb` | buffer plan: a vignette look counts as an effect |
| T1 | 0x6E8DED23 (0x2DD903) | `ddf754e6ffe018` -> `dda0eb1900e01c` | main map build with the slot's table |
| T2 | 0x6E8DEE43 (0x2DDA23) | `ddd753e6ffe018` -> `dd84ea1900e01c` | preview map build with the slot's table |

- `VTAB[k]` = 0: the look has no vignette and the slot is stock (including the user's own Add Pin-Hole Effect, drawn with
  the stock table copy). Not 0: +15590 = +15592 = 1. If the master was off, the other effect bytes are cleared, so forcing
  it on enables nothing else.
- **ART 6 (Pin Hole, 105)** always runs the stage in stock. Its table stays at 0x6E93BBA4, so live view shows it too: a look's
  table is written there, and a look **without** a vignette writes 64 x 1024 (gain 1.0).
- **W is needed for safety:** without it an ISP-only slot would run buffered stages on the plan of a direct shot.
- **Built-in looks:** CINE 800 (105) carries the only one: 0x6E93BBA4 := the table of the E-P1 2.7 image (0x6F2F7B60). That
  op is data only and goes into **phase 1**; the code ops go with phase 2 (P1).
- **Card loader (s3.3):** flags bit 3 -> copy +574 (64 x u16, 0..1024, not rising) to the slot's table and set `VTAB[k]`
  (k = 5: to 0x6E93BBA4). No bit 3: `VTAB[k]` = 0 (k = 5: the 1024 table).
- **Photos only in the other slots,** as on the E-P1. Live view has the same stage, but its map is cached by aspect only
  (0x606062C0, test 0x6E8A23B1), so per-slot tables there need an extra key: a possible follow-up, not part of 2.7 (D4).
- The file's art-effect tags will probably name the pin-hole effect (0x6E8DD379 fills an array from the record; its use
  as the maker-note tag is I): C13.
- With #145 the map follows the new aspects through table 0x6E93A230; no byte is shared.

## 4. Conflicts

- v110's ops in 71/72 (tone tables, look curves, saturation pairs, six-axis entries, names) are replaced by this
  build's: one film per slot. v18's Portra 400 ops stay.
- #143 reads the slot names (table T); #144 opens the Picture Mode list where these entries appear; #145 does not touch
  these tables.
- Vignette (s3.4): 0x6EA7D800-0x6EA7DFFF (route B). No byte shared with v17-v110 or #145 (checked op by op).
- Route A: phase 1 needs none; phase 2's selector stub (60 B) takes 0x6E87A980-0x6E87A9FF if route B is not used (0x6E87A900-0x6E87A97F is #146's, docs/specs/README.md on board/140).

## 5. Build recipe

Phase 1: new spec `builds/e-p3-v27-films.json`: base stock E085 1.6; v17's marker ops (L"%X.F"); the no-ibis ops are
**not** included (#139 decides the stabiliser); v18's 26 Portra ops and 20 name ops (unchanged, copied by
`port_film_xp.py`); the six slots' ops from `port_ep1_looks.py` (s3.2 steps 1-5), every op with its stock `expect`.
Builder checks: input sha256 (E-P1 stock and the E-P1 2.7 image, E-P3 stock), monotone 0..1023 tables, reference count
1 for each table written (pointer scan of all blocks, `tools/e3_audit.py`), the six-axis/saturation stubs decode to the
expected `mov imm32,a0` before their records are written, names fit in place, no op outside the slot data and names,
then `tools/make.py` apply + verify. Tests: pytest for each step (curve inversion and composition, clamp/refusal,
the name fit, the six-axis mapping) and CRAP < 30 (mutation testing not run: owner decision).
Phase 2 and the loader: after P1; same builder with `--phase 2`, an assembled `ts.S` and `loader.S`.

## 6. Emulator checks (for #175)

| # | Check | Expected |
|---|---|---|
| E1 | `check_e085.py` 10/10 on the phase-1 image | boot report = stock's (the stabiliser lines aside if #139/no-ibis are merged), way back writes stock, damaged file refused |
| E2 | colour-stage harness (as EPM2Mod `emu_look.py`): call the tone selector 0x6E7632A4, the look-curve stub of each code, the saturation and six-axis lookups for codes 69-74, 78-83, 85, 87 | each film code returns its new tables/values; every other code returns the stock pointers (byte-equal to stock) |
| E3 | phase 2: same harness through the selector stub | 69/70/73/74 (and LV codes) -> their records; 102/103 -> 0x6E967874; others -> 0x6E9677B4/0x6E967794 as stock |
| E5 | vignette: S1 / S2 with every filter and flag state; S3 over ten filters with prm 0x6201 / 0x61D1 stubbed; W for every filter | as `test_vignette.py`: +15590 / +15592 set only for `VTAB` slots, bracketing never carries the base look over, W agrees with the record |
| E6 | vignette: 0x6E8DD438 for filters 100-109, hardware jobs (0x6E7403A8, 0x6E8E62D4) recorded, tables with corners 47, 256, 512 | the map comes from the slot's table (corner / centre = entry 24 / 1024); an unset slot gives the stock job list; a second shot in the slot reuses the map, another slot rebuilds it |
| E4 | loader (after P1): a card image with `LOOKS/ART3.LUT` valid and `ART4.LUT` corrupt | ART 3 tables and name = the file's; ART 4 built-in; no file write |

## 7. Camera test

| # | Step | Pass |
|---|---|---|
| C1 | ART menu, English | LEICA M, PRO-MIST, ORANGE&TEAL, EVERYTHING, TRI-X 400, CINE 800, Diorama, Portra 400, Gentle Sepia, Dramatic Tone |
| C2 | grey card + colour chart + skin, each film vs Natural, JPEG + RAW; `tools/photo_check.py`; compare with the E-P1 2.7 shots of the same scene | each film recognisably the E-P1 look (tone, saturation); TRI-X black and white with grain; CINE 800 with the stock pin-hole vignette; PRO-MIST with the stock soft-focus glow; no WB cast on the grey card |
| C3 | P/A/S/M: Live Control and the Picture Mode menu | the film names appear as Picture Modes; a P shot in a film = the ART shot's look |
| C4 | live view in each film | the look shows; note the frame rate per slot |
| C5 | sequential drive in each film slot, 10 frames, JPEG+RAW | either all frames decode with the look, or the camera itself refuses sequential in that slot (stock rule); no truncated file |
| C6 | RAW Data Edit of one ORF in each film | the film's look |
| C7 | Myset save/load and Reset with a film selected | as stock |
| C9 | vignette table (phase 1): CINE 800, grey wall | the E-P1 look's vignette in photo and live view |
| C10 | vignette code (after P1), table with corner 512 in each of the ten slots, one single shot each, grey wall, against the same slot without it | corner / centre ratio equal in all slots within 0.05; rec view and playback show it; glow, grain, diorama and sepia still there |
| C11 | no vignette in any slot: ten shots, then the menu's own Add Pin-Hole Effect on Pop Art | as stock |
| C12 | with the vignette: sequential, 10 frames RAW+JPEG, in an ISP-only slot (Pop Art) and in Grainy; ART bracketing over all filters; 20 alternating single shots | no hang, no cut file; only the looks with a vignette have one |
| C13 | RAW edit of an ORF with the look; the file's art-effect tag in a viewer | vignette there; tag noted |
| C8 | after P1 (loader): `LOOKS/ART3.LUT` from the E-P1 kit | ART 3 shows the file's name and look after power-on; removing the card keeps the look until the next power-on |

## 8. Decide before build

| # | Decision | Default |
|---|---|---|
| D1 | Looks and slots | E-P1 parity (s3.1); Portra 400 kept in Cross Process; Tri-X/Velvia of v110 dropped |
| D2 | Phase 1 now (four looks without their own tone until phase 2) or wait for P1 | phase 1 now |
| D4 | Vignette in live view for slots other than Pin Hole | no (photos only, E-P1 parity) |
| D3 | Loader file format | E-P1 `LUT1` (one kit for both bodies) |

## 9. Ready-to-build status

Phase 1: every site V (selectors, stubs, records, names); the derivation of the E-P3 tables from the E-P1 looks is a
builder step with tests, and the look fidelity is a camera judgement (C2), as for v18. The vignette in every slot (s3.4)
is specified to the byte: every site V, the stubs assembled and run on the host for every filter and flag state; it needs
probe P1, like phase 2. Open: the blur weights are left stock (U, not needed for phase 1); the six-axis unit mapping (I, C2). Phase 2 and the
loader depend on probe P1 (#138 s12.1), a camera step. No U blocks the phase-1 build.

## Builds: reproduce and rebuild

| Build | Build spec | sha256 | Pinned | State |
|---|---|---|---|---|
| `e-p3-v27-films` | `builds/e-p3-v27-films.json` (to write, s5) | - | no | not built |

Vignette ops: `python3 -I "research_notes/E-P3 art vignette/vignette_ops.py" out.json` (needs the unpacked stock block and the
toolchain). The film builder takes them in phase 2 and writes the tables and `VTAB`.
Tests (2026-12-24): `test_vignette.py`, 8 tests, all pass (synthetic records, the stubs executed from the patched image by
`E-P3 site map/am33run.py`). CRAP: `vignette_ops.py` max 6.0, `am33run.py` max 12.0, none over 30. Mutation testing not run:
owner decision; not needed before the issue is ready.
