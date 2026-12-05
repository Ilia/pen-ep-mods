# E-P1 1.4: sharpness, contrast, saturation, gradation and noise filter in the ART pipeline (2026-12-05)

Static study of `firmware/OLY_E_068_1402_0000_0000.BIN`, block 0 (runtime = 0x6F191420 + offset). Read-only: nothing
built, flashed or committed. Labels: **V** verified from bytes or disassembly, **I** inferred, **U** unknown.
Scratch helpers: `$SCRATCH/pd2.sh A B` (disassemble), `$SCRATCH/ann.py` (annotate prm tags), `$SCRATCH/rt.py`
(read ROM / data-image tables), `$SCRATCH/pp_el.py` (find menu elements by label). `$SCRATCH` =
`/private/tmp/claude-501/-Users-ilia-Source-shuttertime-marketing/5869423d-1ecb-4f20-98bf-3f8149e0a18a/scratchpad`.

## Short answer

| Parameter | In ART (69–74) the pipeline uses | Per-slot by data write? | Smallest per-slot route |
|---|---|---|---|
| CONTRAST | **nothing**: each art has a fixed stage-2 Y curve chosen by code immediates (V) | yes, the curve itself | bake contrast into the slot's stage-2 curve (`0x6F2FE374 + 0x200·k`), as stage 3 already does |
| GRADATION | **nothing** (same switch skips it, V). AUTO part: U | yes, the curve itself | as contrast |
| SATURATION | the **user's** value (+ picture-mode offset) for every art (V), times the art's own 6-axis wheel | partly: the art wheel is per slot (5 slots, not GRAINY) | uniform `axis_sat` in the slot's wheel = per-slot saturation gain (1 + s/128) |
| SHARPNESS | the **user's** value (+ picture-mode offset) for 69–73 (V). GRAINY: fixed **zero** tables (V) | no table is indexed by art, except GRAINY's own 2 × 8 bytes | code: getter-redirect stub (below). GRAINY only: write 0x6F302E42 / 0x6F302E4A |
| NOISE FILTER | the **user's** value for every art, no art forcing (V) | no | code: the same getter-redirect stub |

Still and live view both feed the **same** kernel code (0x6F1F7B0F → 0x6F1F7E00/0x6F1F9770) from a parameter block
with identical layout, so one answer covers both (V for LV, V/I for still, see Q2).

## Q1. Settings

Menu labels found by text id (GUI = text + 56): SHARPNESS 212, CONTRAST 214, SATURATION 215, GRADATION 374, NOISE
FILTER 369, NOISE REDUCT. 152. Elements bind settings with `{8,43,info}` (V, `pp_el.py`).

**Per-picture-mode sub-settings** (each a signed 16-bit prm, value list [-2,-1,0,1,2], default 0; V value list
0x6F4A4918). Picture-mode *code* is codes[index of 0x9481 value], codes = [0,1,2,5,3,6] (README):

| Picture mode (0x9481 value / code) | Contrast | Sharpness | Saturation | Other |
|---|---|---|---|---|
| VIVID (1 / 0) | 182 0x954A | 183 0x955A | 184 0x956A | |
| NATURAL (2 / 1) | 185 0x957A | 186 0x958A | 187 0x959A | |
| MUTED (3 / 2) | 188 0x95AA | 189 0x95BA | 190 0x95CA | |
| MONOTONE (5 / 3) | 191 0x95DA | 192 0x95EA | – | 193 0x95F1 filter, 194 0x9601 tone |
| (code 4, not offered on E-P1) | 195 0x961A | 196 0x962A | – | 197 0x9631, 198 0x9641 |
| PORTRAIT (4 / 5) | 281 0x9B39 | 282 0x9B49 | 283 0x9B59 | |
| CUSTOM (6 / 6) | 305 0x9CB9 | 306 0x9CC9 | 307 0x9CD9 | 308 0x9CE9 gradation record, 309/310 mono, 311 0x9D11 base mode |

Elements 1903–1971 bind 284–304 (contrast/sharpness/saturation/**gradation** per mode); E-P1 menus do not reach them
(I, dormant sets of the family).

**Runtime copies the pipeline reads** (all signed 8-bit; written by 0x6F3999AC when Picture Mode or a sub-setting
changes, called through the mode controller's dependency tables 0x6F464FCC…, V for the writes, I for the trigger):

| Info | prm | Meaning | Values | Source in 0x6F3999AC |
|---|---|---|---|---|
| 10 | **0x8119** | sharpness | −2…+2 | 183/186/189/192/196/282/306 by pm code |
| 11 | **0x82A9** | contrast | −2…+2 | 182/185/188/191/195/281/305 |
| 83 | **0x8889** | saturation | −2…+2 | 184/187/190/283/307 (MONOTONE: (4,sp)=0) |
| 161 | **0x8EB9** | gradation key | 0 normal/auto, 1 high key, −1 low key | value-list record of 313 (308 for CUSTOM) |
| 312 | 0x9D29 | from 314 (315 for CUSTOM); read by AE (0x6F20AD9A) and stored in ctx[6140] | ? | probably the AUTO-gradation (shadow adjust) part (I/U) |
| 199 / 200 | 0x9651 / 0x9661 | mono filter / tone | | 193/194 or 197/198 |

| Setting | prm | Values | Notes |
|---|---|---|---|
| 313 GRADATION (shooting menu, element 538) | 0x9D39 | 4 records of 64 B at 0x6F4A3424: AUTO {0,1}, NORMAL {0,0}, HIGH KEY {1,0}, LOW KEY {−1,0} (word0 = key, word1 = auto) | V |
| **223 NOISE FILTER** (element 484) | **0x9719** s8 | −2 OFF, −1 LOW, 0 STANDARD (default), 1 HIGH (value list 0x6F4A4F08, V) | read directly by the pipeline |
| 51 NOISE REDUCT. (element 179) | 0x8441 | default 16; code tests 1 and 16 (0x6F56A6F2) | long-exposure dark frame; not part of this study |
| 253 | 0x9961 | 0 | c42; ≠0 forces a flat stage-2 curve (I: special mode) |

## Q2. Where the pipeline takes the values

### Parameter blocks (V)

| Path | Builder | p84 | p85 | p86 | p87 | p88 | p89 | p91 | p92/93 | p95 |
|---|---|---|---|---|---|---|---|---|---|---|
| Live view | 0x6F530E0B…0x6F530FFB (LV (re)start) | 0x8119 | 0x82A9 | 0x8EB9 | 0xC011 | 0x8889 | 0x9719 | 0x9481 | 193/194 | 0x9961 |
| Live view, Picture Mode = CUSTOM | 0x6F530EF0… | 306 0x9CC9 | 305 0x9CB9 | 308 0x9CE9 | | 307 0x9CD9 | | 311 | 302/303 | |
| Still | 0x6F5738DA… from the still ctx | ctx[28206] | ctx[28210] | ctx[28212] | ctx[28216] | ctx[28232] | ctx[28224] | ctx[28235] | ctx[28236/7] | ctx[28214] |

The still ctx fields are read from the same prms **per shot** in 0x6F21800F (seg A: 0x8119 @0x6F21809A, 0x82A9
@0x6F218144, 0x8EB9 @0x6F21815A, 0x9719 @0x6F2181B6, 0x8889 @0x6F2181E2) and 0x6F55305E (seg B: 0x6F55319B,
0x6F5531AF, 0x6F5531C3, 0x6F55321E, 0x6F55324C). Each is `dd rel32 c0 0c` = `call 0x6F1C0401,[d2,d3],12` (V).
The still ctx starts as a copy of a template built once at boot (0x6F56710A from 0x6F1BB555 → 0x6025F750,
28,640 B; copied by 0x6F567136 at 0x6F218016, V).

The shared builder **0x6F1F7B0F** turns the block into the "c" struct (V): c29 = p84 sharpness, c30 = p85 contrast,
c31 = p86 gradation, c32 = p87 mode, c33 = p88 saturation, c35 = p89 noise filter, c37 = table 0x6F302FE8[p91]
(VIVID 0, NATURAL 1, MUTED 2, PORTRAIT 3, MONOTONE 4), c42 = p95, c27 = art index (69/78 → 9 … 73/82 → 13, else 0;
jump table 0x6F303084), c34 = from block[103], c24 = block u16[46] (ISO axis). Still jobs reach it through the job
dispatcher 0x6F1F751B (table 0x6F302FF0: types 0/1/4 → 0x6F1F75DC, which also calls 0x6F1F7FA1, a function that
reads still-ctx offsets 28144/28192 through block word 0, V). That still and LV share the code is also what the
ep1-film-mod hardware tests show (I, strong).

**No art override of these inputs (V):** no setter of 0x8119/0x82A9/0x8889/0x8EB9/0x9719 outside the picture-mode UI
code 0x6F399xxx and 0x6F3B17F1; the still and LV builders copy them unconditionally. The art forcing at
**0x6F56A605** (69…75, 84: ctx[2286]=1, ctx[2306]/[2308]/[2310] = 0/1/2, ctx[2250]=255) writes only the
maker-note style record ctx+2250…3320 (`{value,min,max}` triplets, e.g. 3164 saturation, 3172 contrast,
3178 sharpness, 3206 gradation, 3214 noise filter; read back only by the by-id getter 0x6F350A7A in seg A). It does
not reach the c struct (I, strong: no other reader of those offsets).

Note: in ART the picture-mode offsets still apply, because p91 is the user's Picture Mode (V). VIVID gives art +1
sharpness and +1 saturation; MUTED −1 sharpness; PORTRAIT −1 sharpness.

### Consumers in the shared code (V)

| Parameter | Function | Selection | Art handling | Output |
|---|---|---|---|---|
| **Contrast + gradation** (stage-2 Y curve) | **0x6F1FA4C6** | jump table **0x6F3031B4** (u32 per code 8–83). Normal codes → 0x6F1FA5A1: c42≠0 → flat 0x6F2FB774 (0x6F2FB974 if c41); **c31 = 1 → 0x6F2FDF74 (HIGH KEY), c31 = −1 → 0x6F2FE174 (LOW KEY)**; else idx = s8 0x6F300D86[c37] ([0,0,−1,0,0,0]) + c30 → `*(0x6018A5A0 + 20 + 4·idx)` (PORTRAIT: `0x6018A5CC`), idx 0 → 0x6F2FB774/B974 | **art codes jump to fixed curves; c30/c31 are not read**: 69/78 → 0x6F2FE374 (imm32 at 0x6F1FA554), 70/79 → E574 (0x6F1FA55D), 71/80 → E774 (0x6F1FA566), 72/81 → E974 (0x6F1FA56F), 73/82 → EB74 (0x6F1FA578), 74/83 → 0x6F2FF374 if c34 = 2 (0x6F1FA584), else the normal flat curve | 256 u16 (0…1023), then remapped per ISO through 0x6F2FF586/0x6F2FFD86/0x6F300586 into 0x601F6898; **recomputed on every call** |
| Contrast pointers (normal modes only) | RAM 0x6018A5A0 (data image 0x6F342EC0) | idx −3…+2 → CB74, CD74, CF74, (B774), D174, D374; others 0 | – | idx outside −3…+2 is a null pointer |
| **Saturation** (global Cb/Cr gain) | **0x6F1FA201** | idx = s8 0x6F302DDC[c37] ([1,0,0,0,0,…]) + c33 → `*(0x6018A574 + 20 + 4·idx)` → u16 pair at 0x6F302DB0 + 4·(idx+5): 128,154,179,205,230,**256**,282,307,333,358,384 | **none** | ×144>>8 / ×182>>8 → hw (160). Only on change |
| **Saturation** (colour matrix) | **0x6F1F98C2** | idx = s8 0x6F302A56[c37] (all 0) + c33 → `*(0x6018A36C + 20 + 4·idx)` → 3×3 s16 at 0x6F302990 + 18·(idx+5) | Pop Art (70/79) also × 0x6F302AB6; mono (c38≠0) × `*(0x60189FF8 + 4·c39)` | matrix product |
| 6-axis wheel | 0x6F1FA141 / 0x6F1FA1A1 | c27≠0: sat `*(0x6018A41C + 76·c36 + 4·c27)`, hue `*(0x6018A4DC + …)` → **0x6F302D08 + 0x18·k** (sat) / +12 (hue), k = 0 SOFT … 4 PIN HOLE, same for c36 0 and 1. c27 = 0 (incl. GRAINY): by c37 (0x6018A3F4 / 0x6018A4B4) | per art | only on change of c36/c37/c27 |
| **Sharpness** gain | **0x6F1F9F67** | idx = u8 0x6F302E52[c37] ([6,5,4,4,6,0]) + c29; gain = ISO-interp(0x6F302E1A c34=1 / 0x6F302E2A c34=2,4 / 0x6F302E3A else) × u16 0x6F302E58[idx] >> 8; table = 64,96,128,160,208,**256**,304,352,400,448,512 | **GRAINY (74/83): ISO-interp of 0x6F302E4A only, no user term**; 0x6F302E4A = 8 × 0 | hw u16 (78). On change of c29/c37 (and c24/c34/c32) |
| Sharpness threshold | 0x6F1F9F03 | ISO-interp 0x6F302E22 (c34=1) / 0x6F302E32 (2,4) / 0x6F302E12 (else) = 7,7,8,9,11,14,18,18 | GRAINY: 0x6F302E42 = 8 × 0 | hw u16 (76) |
| **Noise filter** | **0x6F1FA690 / 0x6F1FA6AC** | `*(0x6018A5F8 + 8 + 4·c35)` → hw (232); `*(0x6018A608 + 8 + 4·c35)` → hw (240). c35 −2…1: T1 = F64/1024/EA4/10E4 (64 u16), T2 = FE4/10A4/F24/1164 (32 u16) for OFF/LOW/STD/HIGH | **none** | on change of c35 |

ISO axes for the sharpness curves: (20,c) = 0x6F302E02 / 0x6F302DF2 / 0x6F302DE2 (u16 × 8, by c34) (V).
Noise-filter tables are byte pairs (two u8 per u16, I). In them OFF, LOW and STANDARD are identical; only HIGH
differs (V bytes). So the stock noise filter as seen through these two slots changes only at HIGH (the still JPEG
may have more NR stages: U).

### Current per-art values (stock, V)

| Slot | Stage-2 curve | Art wheel sat (R Y B G C M) | hue | Sharpness | Saturation (global) | Noise filter |
|---|---|---|---|---|---|---|
| 69 SOFT FOCUS | 0x6F2FE374 | 15 26 17 5 12 8 | −1 0 11 3 −6 −5 | user + pm offset | user + pm offset | user |
| 70 POP ART | 0x6F2FE574 | 64 80 112 48 0 32 | 2 0 16 8 24 −8 | user + pm | user + pm, × Pop matrix 0x6F302AB6 | user |
| 71 PALE&LIGHT | 0x6F2FE774 (stage 1 0x6F2FAD74/0x6F2FA374) | −4 10 −5 3 4 0 | −1 0 7 4 0 −5 | user + pm | user + pm | user |
| 72 LIGHT TONE | 0x6F2FE974 (stage 1 0x6F2FAF74/0x6F2FA574) | 4 14 −5 8 4 0 | −1 0 7 4 0 −5 | user + pm | user + pm | user |
| 73 PIN HOLE | 0x6F2FEB74 | 14 20 19 −3 12 8 | −1 0 11 3 −6 −5 | user + pm | user + pm | user |
| 74 GRAINY FILM | 0x6F2FF374 (c34 = 2) else normal flat | none (picture-mode wheel by c37) | | **0** (zero tables) | user + pm (output is monochrome: U how) | user |

## Q3. Smallest per-slot route for a loader after boot

| Parameter | Write | Format and safe range | Label |
|---|---|---|---|
| Contrast, gradation | the slot's stage-2 curve **0x6F2FE374 + 0x200·k** (k = 0 SOFT, 1 POP, 2 PALE, 3 LIGHT, 4 PIN), GRAINY 0x6F2FF374 | 256 u16, 0…1023, never falling. Write both the cached address and the 0xAF… alias, like stage 3. The per-ISO remap runs after it | V |
| Saturation (SOFT…PIN) | the slot's wheel sat 0x6F302D08 + 0x18·k (6 × s16) | add the same s to all six: gain × (1 + s/128); keep each −128…127 (−128 = no chroma). Stage 3's `wheel` section already writes this | V address, formula from ep1-film-mod hardware tests (I) |
| Saturation (GRAINY) | none needed if the output is monochrome | – | U |
| Sharpness (GRAINY only) | 0x6F302E4A (gain) and 0x6F302E42 (threshold), 8 bytes each, one per ISO step | normal gains are 37…24, thresholds 7…18; 0 = no sharpening. Only GRAINY reads them (V refs: 0x6F1F9F18, 0x6F1F9F8C and the RAW record copy 0x6F1F81DE/0x6F1F820C) | V address; u8 interpolation by 0x6F1FBC50 I |
| Sharpness (69–73), noise filter (all), saturation (GRAINY or exact) | **no art-indexed data** | needs code, below | V |

**Code route (needed for sharpness and noise filter):** a getter-redirect stub, the same pattern as the
PASM stub in `E-P1 art filters in PASM/README.md`. Redirect these `call 0x6F1C0401,[d2,d3],12` sites (rel32 only):

| prm | Still seg A | Still seg B | LV | LV, CUSTOM |
|---|---|---|---|---|
| 0x8119 sharpness | 0x6F21809A | 0x6F55319B | 0x6F530F9E | 0x6F530EF9 (0x9CC9) |
| 0x8889 saturation | 0x6F2181E2 | 0x6F55324C | 0x6F530FDD | 0x6F530F38 (0x9CD9) |
| 0x9719 noise filter | 0x6F2181B6 | 0x6F55321E | 0x6F530E28 | – |

Stub: call the real getter; if the tag is one of these and 0xC011 is 69–74 (78–83 for movie), and the slot's
override byte ≠ 0x80 (= "use the user value"), return the override instead. A 6 × 3-byte RAM table (in a free
kernel-range gap, stored as 0x80 bytes in the image so the reset copy starts it neutral) is what the loader fills from the look file. Safe override ranges:
sharpness −4…+4 (idx 0x6F302E52[c37] + v must stay 0…10), saturation −5…+4 (idx must stay −5…+5 with VIVID +1),
noise filter −2…+1 (c35 = 2 or 3 reads a **null** pointer from the 0x6018A608 table). The override also lands in the
maker-note record (ctx 3164/3178/3214), which is then truthful. Contrast/gradation sites (0x82A9, 0x8EB9) need no
redirect for art, and AE reads them at other sites (0x6F20AC89, 0x6F20B3F0, 0x6F20AD74, 0x6F20B58B) that must stay.

Not recommended: making user contrast apply in ART by pointing the art entries of 0x6F3031B4 to 0x6F1FA5A1. That
throws away the art curve (the art would then use the normal contrast curves).

## Q4. Noise filter and sharpening: where strength is chosen

- **Noise filter (V):** setting 223 (0x9719, −2…1) → still ctx[28224] / LV lv[89] → c35 (0x6F1F7B8D) →
  0x6F1FA690 / 0x6F1FA6AC → two table pointers into the hw context (232/240) from RAM 0x6018A5F8 / 0x6018A608
  (data image 0x6F342F18 / 0x6F342F28). **No art forces it** (no mode test on the path). A first-run flag
  (cache byte 19) loads fixed tables 0x6F300DE4 / 0x6F300E64 into the other two slots (236/244).
  Separate: NOISE REDUCT. 0x8441 (dark frame), ctx[3188] = 1/8 (0x6F56A6F2).
- **Sharpening (V):** setting 0x8119 → c29 → 0x6F1F9F67 (gain) and 0x6F1F9F03 (threshold); scale table
  0x6F302E58 indexed by pm offset + c29. **GRAINY forces 0** through its own zero tables. Soft Focus and Pin Hole
  keep the user sharpening under their blend / vignette.

## Q5. What makes a write after boot ineffective

| Item | Effect | Label |
|---|---|---|
| RAM pointer tables 0x6018A36C…0x6018A620 | copied at reset from the data image (RAM + 0xF1B8920 = 0x6F342C8C…). Edit the **RAM** copy; editing 0x6F342xxx after boot does nothing | V |
| ROM-address tables 0x6F2F…/0x6F30… | live in RAM (kernel range copied at reset); write cached + 0xAF… alias as stage 3 does | V copy, I alias need |
| c-struct cache **0x601F665C** (also 0x601F6670, 0x601F6684) | 6-axis, saturation, matrix, sharpness and noise-filter tables are recomputed only when their inputs change (0x6F1F96B6, 0x6F1F9770). A table written while LV runs in the same slot shows only after a slot/ISO/picture-mode change. **0x6F1F74F7** (`call 0x6F1F74F7,[],4`) invalidates all three caches; calling it from the loader's task is U | V mechanism |
| Stage-2 Y curve | rebuilt on every call (0x6F1F9851): curve edits apply to the next frame/shot | V |
| LV parameter block | built at LV (re)start (0x6F530E0B); stub overrides for LV apply after the next LV restart | V/I |
| Still ctx | rebuilt per shot from prms (0x6F21800F / 0x6F55305E) | V |
| Still template 0x6025F750 | built once at boot from ROM tables (sat matrices, gsat pairs, art wheels, sharpness table; 0x6F567E40…0x6F568260). It is copied into every shot's ctx, but these parts are the RAW-development record (ORF), not the JPEG path (I). A RAW DATA EDIT of a shot would use the boot-time copies (U) | I |
| Code immediates (art curve choice 0x6F1FA554…) | in kernel-range RAM; patching at runtime needs I-cache invalidation | U |

## Open (U)

- Gradation AUTO: what 312/0x9D29 (from 314/315) drives (ctx[6140], AE (30,a3)) and whether it acts in ART.
- GRAINY: how the monochrome conversion is done (c38/c39 or the curve) and so whether saturation matters there.
- Whether the still JPEG has noise-reduction stages beyond the two c35 tables (seg B 0x6F56E…0x6F576…).
- The u8 ISO interpolation in 0x6F1FBC50 (d0 = 1/2 meaning) and c24 units.
- Calling 0x6F1F74F7 from the loader's context, and I-cache maintenance for runtime code patches.
- c34 (block[103]) and c36 (block[90]) meanings; c36 = 2 indexes past the art wheel table (not used, I).

No repository code changed (this note only). Mutation testing and CRAP do not apply.
