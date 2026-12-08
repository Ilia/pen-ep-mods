# Spec: issue #114 (FL-04b) one film recipe contract beyond LUT1, build `e-p1-v26-recipe`

Written 2026-12-09 from static research. Nothing here is built or camera-tested. Labels: **V** read from the bytes (address given), from a file in the PENluts repo (cited) or computed
here, **I** inferred, **U** needs a camera measurement or a PENluts answer. "Decide before build" items (section 7) are open choices, not guesses.
Milestone: E-P1 2.8 (the film-look release; PENluts goes public the day 2.8 is done). E-P2, E-P3 and E-P5 2.8 (#125, #126, #160, #137, #148, #159) align to the same contract.
Block-0 offset = address - 0x6F191420. Stock = `OLY_E_068_1402_0000_0000.BIN`. Base = `builds/e-p1-v25.json`, on top of the #119 loader (`e-p1-v26-lutcard`, not built yet).
PENluts source read: `/Users/ilia/Source/firmware/camera/code/penluts` at commit 42e2195 (pulled 2026-12-09): `docs/FORMAT.md`, `docs/recipe-contract.json`, `docs/SPEC.md`,
`profiles/e-p1-fl22.json`, `e-p2`, `e-p3`, `e-p5`, `resources/js/core/plx.ts`, `profile.ts`, `tests/fixtures/plx/*.LUT`.
Read for this spec: every file in `docs/specs/` (pulled 2026-12-09, repo at 127224d), notably #119, #90, #98-#103, #111, #112, #113, #25, #26, #27, #65, #66, #85, #138, #149;
`bodies/e-p2/NOTES.md`, `bodies/e-p3/NOTES.md`, `bodies/e-p5/NOTES.md`, `docs/look-files.md`.

## 0. Verdict

**Feasible, effort M** (contract and tooling S; loader checks inside #119; one new handler class). The contract needs **no new idea**: PENluts already published it on 2026-12-08.

1. **#119's blocker D0 is closed.** The PLX1 byte layout, the CRC rule and the section list are in PENluts `docs/FORMAT.md` (V, section 2). The earlier specs #98-#103 and #27 assumed layouts (u8 percent, 768 B curves, a 36 B wheel) that the published standard does not use. Section 3 lists each edit.
2. **The contract is: one recipe (the 48 ids of `recipe-contract.json`), compiled per body.** A body's PENluts profile says which ids it carries and where (legacy LUT1 field or PLX1 section, per slot, with ranges and steps). The file carries only what that body reads. The firmware rejects what it does not know (decision 5 of #119). "Ignore the rest safely" therefore happens **at export**, not in the camera.
3. **One real conflict found:** the PENluts profile `e-p1-fl22` declares the `crop` section, but the #119 loader has an empty `KNOWN[]` and rejects every section. The PENluts golden file `e-p1-fl22-cine-21x9.LUT` (flags 112, one CROP section) would be rejected whole by the E-P1 build as specified (file V, computed; outcome I from #119 section 3.3). Decide: drop `crop` from the profile for the first build, or build a CROP handler (section 5.4, no spec exists).
4. **A truly single file for all bodies is possible only with one change to the standard** (an OPTIONAL bit in the section directory flags, PLX1 minor 1, section 6.3). It costs about 12 B in the E-P1 loader if done now, and cannot be added to released firmware later. Owner decides (D1).
5. **Two things the standard cannot carry yet:** `deepen` (#101, no section) and the look's slot/path (#27). Draft types 14 DEEPEN and 15 PATH are in section 6.

## 1. Goal and acceptance (from the issue)

Issue text: "2.3 has a working binary look format (LUT1) ... Still open: a body-independent recipe contract (versioning, per-body capability mapping, what a recipe may ask for that a slot cannot do) shared with the external authoring tool."

| Id | Criterion | Pass if |
|---|---|---|
| FR1 | One recipe contract: every field with unit, range, neutral value and carrier | section 4.1 table, checked against `recipe-contract.json` ids by `tools/check_capabilities.py` (section 8) |
| FR2 | Versioning rules for LUT1, PLX1, sections, profile, recipe schema | section 3.2 (rules V1-V6); the loader rejects what it cannot read |
| FR3 | Per-body capability flags: E-P1 (by slot), E-P2, E-P3, E-P5 | section 4.2 table and `docs/capabilities.json`; each cell V / I / U |
| FR4 | What a recipe may ask that a body or slot cannot do | rules R6-R8, section 3.3: three outcomes (not written, accepted and ignored, rejected) |
| FR5 | Extension-section types and byte layouts, ready for PENluts `FORMAT.md` | section 6 (draft, every assumption marked) |
| AT1 | A PENluts file for the body loads; any file the body cannot read is rejected whole, never half applied | camera steps R1-R9 with the PENluts golden files |
| AT2 | Old LUT1 and 2.3 cards unchanged | #119 AT0 / AT1 repeated on the recipe build |
| AT3 | Contract and firmware cannot drift | `check_capabilities.py` compares `docs/capabilities.json` with the PENluts profiles; the loader simulator agrees with the Python oracle on every fixture |
| AT4 | Evidence | sha256 of stock and build, fixture hashes, test log in `bodies/e-p1/NOTES.md` |

Non-goals: applying any stage (each AP issue #98-#103 owns its handler), more than six looks (#27), reload (#26), 3D LUT (#104), OEMPROFILE (PEN-F class bodies), a runtime plugin or loadable code (owner rule 2026-12-07).

## 2. Facts (reuse, do not re-derive)

### 2.1 The published standard (PENluts `docs/FORMAT.md`, V; checked by parsing the golden files, computed here)

| Fact | Value | Label |
|---|---|---|
| Container | LUT1 block bytes 0-1023 unchanged (zero padded), flags bit **64** = extension, PLX1 from byte **1024**, file >= 1040 B, <= profile `maxFile` (E-P1/2/3/5: **4096**) | V |
| Header (16 B at 1024) | `'PLX1'`, major u8 (**1**), minor u8 (**0**; a higher minor is accepted), count u16 (0-13), length u32 (= file length), CRC-32 u32 | V |
| CRC | IEEE 802.3, reflected, poly 0xEDB88320, init and final xor 0xFFFFFFFF, over **the whole file with bytes 1036-1039 counted as zero**. Recomputed here with `zlib.crc32` on all 12 PENluts golden files: **all match** | V (computed) |
| Directory (16 B per entry from 1040) | `{u16 type, u16 version (1), u16 flags (must be 0), u16 reserved (must be 0), u32 offset, u32 length}`. Rising type order, each type once, first section at 1040 + 16 count, no gap, no overlap, last ends at the file end (no trailing byte) | V |
| Types | 1 TONE, 2 RGBCURVES, 3 HSL, 4 MATRIX, 5 WB, 6 VIGNETTE, 7 GRAIN, 8 GLOW, 9 MONO, 10 SETTINGS, 11 OEMPROFILE, 12 LUT3D, 13 CROP. There is no NAME and no SOURCE section | V |
| Reject rule | any failure rejects the whole file; the slot keeps its built-in look. A type the camera's profile does not declare is rejected, "never skipped" | V |
| Neutral | PENluts writes a section only when it is not neutral. A look with nothing to add gets an empty directory | V |
| One neutral file serves every body | `e-p1-fl22-neutral.LUT`, `e-p2-neutral.LUT`, `e-p3-neutral.LUT`, `e-p5-neutral.LUT` are byte-identical (1040 B, sha256 starts `92e7c6949ade`) | V (computed) |
| Order of operations a firmware should keep | WB, matrix (linear), TONE, RGBCURVES, matrix (encoded), HSL, MONO, then VIGNETTE, GLOW, GRAIN; CROP on the output frame | V |
| Capability source | the profile (`profiles/<body>.json`): per recipe id a state `native` (with `section` and `slots`), `baked` (into another id), `off` (reason), `library`; plus `extension {major, maxFile, looks, sections{name: {version, ranges, steps, zones, ratios}}}`. PENluts moves each value to `steps`, clamps to `ranges`, and refuses a look that does not fit `maxFile` | V |
| What a profile section rule cannot say | only `version`, `ranges`, `steps`, `zones`, `ratios` (`sectionProblems`, `profile.ts`) | V |

### 2.2 Where the E-P1 specs and the standard disagree (V, read side by side)

| # | Spec | Assumed | Published standard | Edit |
|---|---|---|---|---|
| 1 | #119 D0, 3.2 | layout "not published", CRC range and own-field rule U, entry size U | header and entry sizes above, CRC counts its own field as zero | close D0; implement checks 1-6 of section 5.1 |
| 2 | #119 3.3, KNOWN empty | an unknown section of any kind rejects | same, but the PENluts `e-p1-fl22` profile declares `crop` | conflict C1 (section 0 item 3, D2) |
| 3 | #98 3.4, #99 | GRAIN `{u8 amount, u8 size}`, 0-100, type U | type **7**, `{u16 amount, u16 size}`, 0-1000 each | handler reads two u16, divides by 10, rejects > 1000 |
| 4 | #100 4.2 | HALATION `{amount, red, from}`, 0-100, type U | type **8** GLOW `{u16 amount, radius, halation, halationRed, halationFrom}`, 0-1000 | E-P1 reads the last three; profile declares `amount` and `radius` with range [0, 0] (R8) |
| 5 | #101 | DEEPEN `{u8}`, type U | **no section exists** | draft type 14 (section 6.1) |
| 6 | #102 3.4 | RGBC 768 B (R, G, B u8 x 256) | type **2** `{u16 count, r, g, b: u16[count]}` | profile range `count` [256, 256] and step 257 on r, g, b; handler stores `v >> 8` (exact for multiples of 257) |
| 7 | #103 | WHEEL2 36 B `{s8 sat[12], hue[12], bri[12]}` | type **3** HSL `{u8 zones, i16 hue[z], i16 sat[z], i16 lum[z]}` in tenths (hue tenths of a degree, sat and lum tenths of a percent). **Order is hue, sat, lum** | profile `zones` [12], steps 10; handler `v / 10` into the 36 B record |
| 8 | #27 D2 | path in byte 705 or OEMPROFILE | OEMPROFILE is the PEN-F colour-profile step set, not a path | draft type 15 PATH (section 6.2), or byte 705 |
| 9 | #90 3.6 G7 | `KNOWN[] {type, max version, handler}` | profile version is **exact** | row `{type, version, check, commit}`, exact match (section 5.2) |
| 10 | #90 S8 | stage order 1 HALA, 3 RGBC, 4 WHEEL2, 5 CHROME, 6 GRAIN, vignette first | reference order puts RGBC and HSL before VIGNETTE and GLOW | D5 |
| 11 | PENluts `hsl` maker (`plx.ts`) | - | the HSL section folds `wheel6`, `wheel12`, master hue and master saturation into the zones **whatever carrier `wheel6` has in the profile** | if E-P1 also reads the legacy wheel, `wheel6` is applied twice (R3, question P3) |

### 2.3 Facts about the E-P1 loader the contract reuses

| Fact | Value | Label |
|---|---|---|
| Loader op | 0x6F1B3000-0x6F1B37FF (block-0 0x21BE0), entry 0x6F1B300C, v25 1,075 B; 0x6F1B3434-0x6F1B37FF is 0xFF in stock; #119 loader7 about 1,400 B, #26 +135 B, #27 loader8 +250 B | V (#119, #26, #27) |
| Boot buffer | 0x6F1B7000-0x6F1B7FFF (4,096 B, shared with #88 as `SD_BUF`), = PENluts `maxFile` 4096 | V (#119 D3, README row #88) |
| Native aspect setter | `0x6F39524F(item, value)`, getter 0x6F34CA1E; IMAGE ASPECT = setting 396, value codes 1 4:3, 2 3:2, 3 16:9, 4 6:6, 5 5:4, 8 21:9, 9 65:24 | V (#66, #85 sample) |
| Image seam for software stages | 0x6F56F9F0 (#90), stills only, never RAW, never live view | V (#90) |
| Stage record homes already claimed | PX 0x6F1B2C00; GRN 0x6F1B2CF0; HALR 0x6F1B6D00; DEEP 0x6F1B6D20; RGBR 0x6F5CD000; WHL2R 0x6F5CE800 | V (README rows) |

## 3. The contract

### 3.1 Two layers, one carrier per property

| Layer | What it is | Units | Who applies it |
|---|---|---|---|
| L (legacy LUT1 block, bytes 0-1023) | curve, wheel, matrix, gains, vignette table, settings, name, in the **E-P1's own units** (Q8, 0-1023, hue unit about 0.7 degrees). Frozen: no field is ever added or changed | body units | E-P1, and E-P2 / E-P3 / E-P5 if their hardware takes the same numbers (PENluts asserts it, **U**) |
| S (PLX1 sections 1-15) | the same ideas and new ones in **body-independent units**; the body's profile narrows ranges and sets steps | per mille, tenths, u16 | only the sections the body's `extension.sections` declares |

| Rule | Text |
|---|---|
| R1 | **One recipe, compiled per body.** The recipe is the 48 ids of `recipe-contract.json` (`lookSchema` 1). Each body profile maps every id to `native` (carrier, slots), `baked` (into another id), `off` or `library`. The file is the compiled result |
| R2 | The legacy block is frozen. It is always written, always 1,024 B, and loads on every loader since 2.3 |
| R3 | **One carrier per id per file.** If an id is `native` in the legacy block it is not also written in a section. The firmware applies every carrier it finds and has **no precedence logic**; the guarantee lives in PENluts (`profileProblems`) |
| R4 | **Neutral is absent.** PENluts omits a neutral section. The firmware writes the neutral record for every `KNOWN[]` row whose section is absent, so a look never inherits the previous look's grain, glow or crop (one generic loop; #98 / #100 / #101 / #102 / #103 each assumed they would write it themselves) |
| R5 | **Units in the file are body-independent; the body quantises through `steps`.** PENluts rounds every value to the profile's step. The firmware divides (toward zero) and does not check divisibility. A non-multiple is a PENluts bug found by `validateBytes`, not a reject reason |
| R6 | **Reject whole, always:** unknown type, version different from the declared one, directory flags or reserved not 0, bad length, CRC, order, gap, trailing byte, a value outside the declared range, a falling curve, a size above `maxFile`. The slot keeps its built-in look (decision 5 of #119) |
| R7 | **Known but not runnable in this slot: accept and ignore.** A section whose effect the slot cannot run (ART 5 is mono, ART 2 has fixed glow, no software stage in live view) is valid; the handler stores it and the stage is not called. PENluts does not write it (profile `slots`), but a hand-made file still loads |
| R8 | **A field the body cannot act on is declared with range [0, 0]** (E-P1 GLOW `amount` and `radius` until #25 L7 exists). PENluts clamps to 0; the firmware rejects a non-zero value (R6) |
| R9 | **A stage never loses the picture.** A software stage that fails (no heap, bad dimensions, cancel) returns the stock result and the shot is saved without the effect (stated in #100, #102, #103; not camera-proven). RAW is never touched (V, #90 F6) |
| R10 | **Order.** The reference order is the one in 2.1. Each firmware spec lists its deviations; a deviation changes PENluts' preview accuracy, not the file (D5) |
| R11 | **Reload:** the whole `LOOKS/` folder from nothing (FORMAT.md). A firmware that reloads only at power-on is still correct (#26 is separate) |

### 3.2 Versioning (rules V1-V6)

| Rule | Artefact | Text |
|---|---|---|
| V1 | LUT1 | no version field; frozen; unknown flag bits ignored; bit 64 = extension. Never changes |
| V2 | PLX1 major | 1. Another major rejects. The firmware compares major only |
| V3 | PLX1 minor | 0 today. A higher minor never changes the layout of anything major 1 defines. The firmware accepts any minor. **A new type or a new flag is a minor bump**; a body that does not implement it rejects it through R6, so a minor bump is always safe |
| V4 | section version | exact match with the profile's declared version (1 for all). A new field is a **new section version**, never an appended byte: the old reader rejects (length check) |
| V5 | profile `version` and recipe `lookSchema` | PENluts-side only. They never reach the camera. A `lookSchema` step that changes a unit also changes the compiled values; old cards stay valid because they are compiled output |
| V6 | profile `extension` | add `minor` (highest PLX1 minor the firmware implements, default 0) so PENluts can refuse to write a minor-1 feature to a minor-0 firmware (section 6.4). Firmware release name and `maxFile` stay as they are |

### 3.3 What a recipe may ask for that a body or slot cannot do

| Case | Example | Outcome | Who decides |
|---|---|---|---|
| Id is `off` for the body | `clarity`, `frames`, `grading`, `pointColour`, `lut3d` on every PEN | not written; PENluts shows the reason; "Fit to this camera" bakes what it can | profile |
| Id is slot-limited | E-P1 matrix before #111 (ART 1 only); `deepen` in mono ART 5 | not written for other slots; a hand-made file loads and is ignored (R7) | profile `slots`, firmware R7 |
| Value outside what the body can do | glow `amount` > 0 on the E-P1 | clamped to the range at export; rejected if it arrives (R8, R6) | profile `ranges` |
| Unknown or undeclared section | CROP in a build with no handler | whole file rejected (R6) | firmware `KNOWN[]` |
| Stage cannot run at the moment | heap exhausted, cancelled shot | stock picture saved (R9) | stage |

## 4. The contract fields and the capability matrix

### 4.1 Field table (carrier, unit, E-P1 conversion)

Carrier: **L** legacy field, **S n** PLX1 section n. "Handler" = the spec that owns the code. All E-P1 conversions are exact when PENluts uses the stated step (R5).

| Recipe id(s) | E-P1 carrier | Unit in file | E-P1 internal | Step / range the profile declares | Handler |
|---|---|---|---|---|---|
| toneCurve (+ contrast, brightness, highlights, shadows, midtones, blackPoint, whitePoint, gradation baked in) | L curve (bytes 16-527) | 256 x u16, 0-1023, never falling | same | - | 2.3 loader (V) |
| wheel6 sat, hue (+ masterSat, masterHue, bw baked) | L wheel (528-551) | 6 x s16 sat, 6 x s16 hue, -128..127 | same | - | 2.3 loader (V) |
| matrix (+ mixer, filterColour baked) | L matrix (552-569) | 9 x s16 Q8, -1024..1023 | same | - | 2.3 loader; #111 for ART 2-6 |
| redGain, blueGain (+ warmCool, greenMagenta baked) | L gains (570-573) | 2 x u16 Q8, 64..1023 | same | - | 2.3 loader; #112 for ART 1, 2, 4, 5 |
| vignette, vignetteTable | L vignette (574-701) | 64 x u16 Q10 | same | - | 2.3 loader; #113 for ART 2, 5 |
| sharpness, saturationStep, noiseFilter | L settings (702-704) | s8, -128 = keep | same | - | 2.3 loader |
| menuName | L name (706-721) | 1-15 ASCII + NUL | same | - | 2.3 loader |
| grain `[amount, size]` | **S 7 GRAIN** | `{u16 amount, u16 size}` 0-1000 | percent 0-100 (`v / 10`) | steps amount 10, size 10 | #98 (amount), #99 (size) |
| halation `[amount, red, from]` | **S 8 GLOW** fields `halation, halationRed, halationFrom` | u16 0-1000 | percent 0-100 | ranges `amount` [0,0], `radius` [0,0]; steps 10 | #100 |
| glow, glowRadius | S 8 GLOW fields `amount, radius` | u16 0-1000 | not built (#25 L7) | **range [0, 0]** | none in 2.8 |
| rgbCurves (+ grading baked where it can be) | **S 2 RGBCURVES** | `{u16 count, u16 r[count], g[count], b[count]}`; 1,538 B at count 256 | 3 x 256 x u8 | ranges `count` [256,256]; steps r, g, b = **257** (so `v >> 8` is exact) | #102 |
| wheel12, brightness per colour, masterHue/Sat when HSL is declared | **S 3 HSL** | `{u8 zones, i16 hue[z], i16 sat[z], i16 lum[z]}`, 73 B at 12 zones; hue tenths of a degree -300..300, sat and lum tenths of a percent -1000..1000 | 3 x 12 x s8 (36 B) | `zones` [12]; steps hue, sat, lum = 10 | #103 |
| deepen | **S 14 DEEPEN (draft)** | `{u16 amount}` 0-1000 | percent 0-100 | step 10 | #101 |
| look slot / path | **S 15 PATH (draft)** | `{u8 slot}` 1-64 | ART n | range [1, 6] | #27 |
| aspect | **S 13 CROP** | `{u16 w, u16 h}` 1-1000 | code of setting 396 | ratios [4:3, 3:2, 16:9, 6:6, 5:4, 21:9, 65:24] | **none (conflict C1)** |
| TONE (1), MATRIX (4), WB (5), VIGNETTE (6), SETTINGS (10) | not declared by the E-P1 (legacy carriers above) | - | - | - | - |
| MONO (9), OEMPROFILE (11), LUT3D (12) | not declared (mono is baked into the wheel; LUT3D needs `maxFile` > 4096, see D6) | - | - | - | - |
| clarity, texture, dehaze, skin, frames, grading, pointColour | no section exists | - | - | - | - |

Size check for an E-P1 file that uses every proposed section at once (V, computed): 1,040 + RGBCURVES 1,554 + HSL 89 + GLOW 26 + GRAIN 20 + DEEPEN 18 + CROP 20 + PATH 17 = **2,784 B**, under `maxFile` 4,096 (each section plus its 16 B directory entry).

### 4.2 Per-body capability (what each body applies at its 2.8)

Cell = state and label. "yes" = applied; "stills" = software stage on the buffered still only; the slot list is the E-P1's ART n.

| Property | E-P1 2.3 (shipped) | **E-P1 2.8** (this contract) | E-P2 | E-P3 | E-P5 |
|---|---|---|---|---|---|
| Tone curve (L) | yes, all 6 (V) | same | yes (I: profile; #85 maps 9 of 10 sampled sites; art path not researched, #125) | route found: RGB gamma block 0x6E93C730-0x6E945730 (72 x 256 x u16, start I), tone selector 0x6E7632A4, look curves by jump table 0x6E967F6C; v18-v110 prove it with data (V); card loader not built | **U**: no per-mode tone input found; only ART chroma tables proven (#149 fact 20, #153) |
| Wheel6 sat, hue (L) | ART 1-4, 6 (V) | same | I | six-axis hash 0x6E967BEC, key code - 8, stubs seen in v18 (V); unit U | 26 chroma tables (13 modes x 2 axes x 16 nodes), RC2 proved a route (V\*, third party); no six-axis wheel (U) |
| Matrix (L) | ART 1 (V) | ART 1-4, 6 (+5 option) via #111 (I) | I | **not located** (V negative, #138 3.3) | U |
| WB gains (L) | ART 3, 6 (V) | all six via #112 (I; #112 is closed on GitHub, spec only) | I | U (tint path, #148) | U |
| Vignette table (L) | ART 1, 3, 4, 6 (V), stills | + ART 2, 5 via #113 (I; U on camera) | I | U (#148) | U |
| Settings (L): sharpness, saturation, noise | six slots (V) | same | I | saturation pairs found (hash 0x6E967DEC, V); sharpness, noise U | U |
| Menu name (L) | yes (V) | yes | I | I (block-1 text; v18 renames are data) | U |
| Grain (S 7) | ART 5 fixed, no control | ART 5: amount (#98), size (#99), stills; other slots **not decided** (I; U cost, weight semantics) | U | **U** (no buffer path located) | U |
| Halation (S 8) | no | stage 1 on buffered stills, not ART 5 mono (I; U CPU time) | U | U | U |
| Glow (S 8 amount, radius) | ART 2 fixed | **no** (range [0, 0]) | no | no | no |
| RGB curves (S 2) | no | stage 3, stills (I; U cost; hardware route probably absent, #102) | U | U (RGB gamma curves exist: 72 x 256 x u16 at 0x6E93C730, V end / I start) | U |
| HSL 12 zones, lightness (S 3) | no | stage 4, stills (I; needs the shared code-space step M0, #103) | U | 12-region hash 0x6E967EEC exists (V), role I, not researched | U |
| Deepen (S 14 draft) | no | stage 5, stills (I) | U | U | U |
| Crop (S 13) | no | I: native setter (V address), **no spec**; see D2 | aspect ports #134 (U) | menu easy; pipeline L, five ratio-table copies (V, #138 3.7) | U (#156) |
| Path (S 15 draft) | by file order | needed only with #27 | I | U | U |
| 3D LUT (S 12) | no | no | no | no 3-D stage found | no (#149 fact 21) |
| Card loader | 2.3: `ART1-6.LUT` (V) | `Lnnnn.LUT` + PLX1 (#119) | #125 | #126, run-once site U | #160, file RPC from a task U |

Findings for PENluts (from this table): the profiles `e-p3` and `e-p5` mark `toneCurve`, `wheel6` and `menuName` `native`. For the E-P5 that is **not supported by any research yet** (U); for the E-P3 it is supported as a route but unbuilt. Propose `native` only after the body's first loader build proves it.

### 4.3 The E-P1 profile this contract implies (PENluts `extension` block, draft, I)

```json
"extension": { "major": 1, "minor": 1, "maxFile": 4096, "looks": 6,
  "sections": {
    "grain":     { "version": 1, "steps": { "amount": 10, "size": 10 } },
    "glow":      { "version": 1, "ranges": { "amount": [0, 0], "radius": [0, 0] }, "steps": { "halation": 10, "halationRed": 10, "halationFrom": 10 } },
    "rgbcurves": { "version": 1, "ranges": { "count": [256, 256] }, "steps": { "r": 257, "g": 257, "b": 257 } },
    "hsl":       { "version": 1, "zones": [12], "steps": { "hue": 10, "sat": 10, "lum": 10 } },
    "deepen":    { "version": 1, "steps": { "amount": 10 } },
    "crop":      { "version": 1, "ratios": [[4,3],[3,2],[16,9],[6,6],[5,4],[21,9],[65,24]] } } }
```
Each section appears only in the build whose stage exists (the profile is per firmware build; `e-p1-fl22` today = no sections, or `crop` only if D2 = build it). **Assumptions (U, PENluts):** `steps` on array fields and `ranges.count` behave as in `plx.ts` (`fitted`, `asCount`: V in the source); `deepen` and `path` need the draft types; the profile has no `minor` key yet.

## 5. Firmware side (E-P1)

### 5.1 Loader checks, exactly the published rules (replaces #119 section 3.2 `validate` extension part)

```
ext_check(file, size):                       # flag 64 set in the legacy flags
  1 size >= 1040 and size <= MAXFILE ; bytes 1024..1027 == 'PLX1' ; major (1028) == 1        # minor not compared
  2 u32(1032) == size ; crc32(file with bytes 1036..1039 as zero) == u32(1036)
  3 n = u16(1030) <= NMAX (13, or 15 with the draft types) ; 1040 + 16 n <= size
  4 expect = 1040 + 16 n ; prev = 0
    for i in 0..n-1:  e = file + 1040 + 16 i
        type  = u16(e)       ; reject unless type > prev ; prev = type
        row   = KNOWN lookup(type) ; reject if none
        reject unless u16(e+2) == row.version ; reject unless u16(e+4) == 0 (or only bit 0 if D1) ; reject unless u16(e+6) == 0
        reject unless u32(e+8) == expect ; len = u32(e+12) ; reject unless expect + len <= size
        reject if row.check(file + expect, len) != 0
        expect += len
  5 reject unless expect == size              # no byte after the last section
commit:  for each KNOWN row: p = section pointer or NULL ; row.commit(p, len, slot)        # R4, after every check passed
```
Notes: all reads are bounded by `size`; unsigned compares; `n = 0` is valid (the neutral file). Added cost over #119's sketch: order, adjacency, flags, reserved, trailing-byte, row lookup, the commit loop: **about 130 B (I)**. Checks 2 and 5 are the ones a wrong-length or padded file hits.

### 5.2 `KNOWN[]` and the handler contract

| Item | Definition |
|---|---|
| Row (12 B) | `{u16 type, u16 version, u32 check, u32 commit}`; the table ends at the first `type == 0xFFFF` (the stock 0xFF fill) or after 8 rows |
| `int check(const u8 *p, u32 len)` | 0 = ok. Validates length and every value against the declared range. No side effect (called before the whole file is known to be good) |
| `void commit(const u8 *p, u32 len, u32 slot)` | `p == NULL` means absent: write the neutral record. Otherwise write the decoded record through **both aliases** (#90 A1), then set or clear the PX stage flag. Never allocates, never waits |
| Slot | the file's ordinal 0-based (#119), or PATH when #27 and the draft type 15 exist |
| ABI | C ABI of #84 (`d0`, `d1`, `d2`; result `d0`); the loader frame already preserves `d2, d3, a2, a3` |
| E-P1 rows in 2.8 | GRAIN 7, GLOW 8, RGBCURVES 2, HSL 3, DEEPEN 14, CROP 13, PATH 15 (7 of 8) |
| #119 itself | ships the table **empty** (the first byte is 0xFF); this issue adds the lookup and commit loop |

Each AP spec supplies two small functions and one row; none of them adds a hook (#90 G7).

### 5.3 Where it goes (free-space check, section 9 has the README row)

| # | Address | Block-0 offset | Stock -> new | Size |
|---|---|---|---|---|
| 1 | 0x6F1B3000 loader op | 0x21BE0 | #119 loader7 -> loader7 + section 5.1 and 5.2 | the whole op must end at **0x6F1B379F** (1,952 B); estimate #119 1,400 + this 130 + #27 250 + #26 135 = about 1,915 B, **margin 37 B (I)** |
| 2 | 0x6F1B37A0-0x6F1B37FF | 0x22380 | 0xFF (V) -> `KNOWN[]`, 8 x 12 B | 96 B |
| 3 | 0x6F1B39F0-0x6F1B39FF (RAM, uncached alias 0xAF1B39F0) | 0x225D0 | 0xFF (V) -> section-present mask u16, saved IMAGE ASPECT u8 + valid u8, spare | 16 B, carved from #119's 0x6F1B3990-0x6F1B39FF scratch (#119 uses about 20 of 112 B, I) |
| 4 | version digit | 0x205E0 | as #119 | 1 B |

Scans (2026-12-09, V): the three ranges are 0xFF in stock block 0; **no 32-bit word in block 0 points into 0x6F1B37C0-0x6F1B3A00 (either alias)**; none of the 75 `builds/*.json` has an op overlapping 0x22380-0x223DF or 0x225D0-0x225DF; no spec in `docs/specs/` names 0x6F1B37A0-0x6F1B37FF or 0x6F1B39F0-0x6F1B39FF. No element, setting, Fn value, text id or palette entry is used.

### 5.4 The CROP handler (only if D2 = build it; **no spec exists**)

| Step | Plan | Label |
|---|---|---|
| Value | ratio pair -> code of setting 396: (4,3) 1, (3,2) 2, (16,9) 3, (6,6) 4, (5,4) 5, (21,9) 8, (65,24) 9; PENluts sends 6:6 where it says 1:1 | V (codes, #66) |
| Set | `0x6F39524F(396, code)` (stock setter, dependents, persistence) as the #66 Fn does | V (address), I (use from the loader) |
| Restore | before the first set, read the person's value with 0x6F34CA1E and keep it (RAM mask above); on leaving the look (pick a look without CROP, or none) set it back | I |
| Which task | #66 calls the setter from the Fn release handler (GUI side). The loader runs in the mov task at boot. Whether the setter is safe there is **U**; the safe place is the look pick (#27 APPLY / the route-A getter), not the boot loader | U |
| Power cycle | the saved value is RAM; after a reboot with a CROP look active the person's own aspect is lost (D2c) | I |
| Effort | M (one camera session) | I |

## 6. Draft additions for PENluts `FORMAT.md` (byte layouts; every assumption marked)

All little endian. Numbers 14 and 15 are the next free type numbers (**assumption: PENluts assigns**). Section version 1. PLX1 minor 1 would carry all four items below.

### 6.1 Type 14 DEEPEN (recipe id `deepen`, #101)

| Offset | Size | Field | Range |
|---|---|---|---|
| 0 | 2 | `amount` u16 | 0 to 1000 (the contract's percent 0-100 times ten; 0 is never written) |

Section length exactly 2. Applied after HSL, before the spatial effects (assumption: PENluts' preview folds `deepen` into the colour step, `extras.ts`). Carries `deepen`.

### 6.2 Type 15 PATH (the slot a look rides on, #27)

| Offset | Size | Field | Range |
|---|---|---|---|
| 0 | 1 | `slot` u8 | 1 to the number of the profile's `slots` (E-P1: 1-6 = ART n) |

Length exactly 1. Meaning is the body's: the processing path whose fixed effects the look inherits (E-P1: ART 2 glow, ART 5 grain and mono, #25). Absent = by file order (file k -> slot ((k - 1) mod N) + 1). **Alternative (no new type):** LUT1 byte 705, value 1-6, 0 = by order; 2.3 never reads it (V, `loader6.s`; FORMAT.md "not checked by any stage"). Recommended: the section (frozen legacy block, CRC-protected, one place for everything new).

### 6.3 Directory `flags` bit 0 = OPTIONAL (PLX1 minor 1)

| Bit | Meaning |
|---|---|
| 0 | OPTIONAL: a loader that does not read this type (or this version) **skips** the section by offset and length. All structure checks, the CRC and the order rules still apply to it. A loader that does read it checks it like any section |
| 1-15 | must be 0 |

With it, **one file serves every body**: PENluts writes the legacy block plus every section the recipe uses; sections a body may drop (grain, glow, deepen, HSL, rgbcurves) carry OPTIONAL; sections that change meaning (CROP) do not, so a body without a handler rejects the file instead of mis-framing. A minor-0 loader rejects flags != 0 (R6), so nothing already in the field misreads it. Cost in the E-P1 loader: the flag test at the row lookup, about 12 B (I). **Not free for PENluts:** the profile's capability states and the `fixedEffects` warnings still differ per body, and the legacy block's numbers are the E-P1's (R2): E-P3 and E-P5 hardware units are U, so a universal file is exact only for the sections.

### 6.4 Profile `extension.minor`

`"minor": 0|1` in the profile's `extension` block: the highest PLX1 minor the firmware implements. PENluts writes header minor = 1 only when a type 14 / 15 or an OPTIONAL flag is in the file, and refuses to write them for a profile with minor 0.

### 6.5 Rules to state in FORMAT.md (no new bytes)

| Rule | Text |
|---|---|
| a | A section that duplicates a legacy field is written only when the profile declares it (R3). For `hsl`: if the profile also marks `wheel6` native in the legacy wheel, the HSL section must **exclude** `wheel6`, master hue and master saturation (carry only `wheel12` and brightness); today the maker adds them (2.2 row 11) |
| b | A field the firmware cannot act on is declared with range [0, 0] (R8) |
| c | `steps` are applied to every element of an array field; the firmware divides and does not check divisibility (R5) |
| d | CROP: the person's own IMAGE ASPECT is restored when the look is left; a power cycle with a CROP look active does not restore it (D2c) |

## 7. Decide before build

| # | Decision | What decides it |
|---|---|---|
| D1 | Per-body files only (PENluts as today, nothing new), or add the OPTIONAL bit (6.3) so one file serves all bodies. Recommended: add the bit to the E-P1 loader now (12 B), keep per-body export for 2.8 | owner + PENluts (P1) |
| D2 | `crop` in the E-P1 profile: (a) **remove it from `e-p1-fl22` for the first build** (recommended: no spec, setter-from-boot U), or (b) build the CROP handler (5.4) in 2.8. Also D2c: restore after a power cycle (ignore, or persist the person's value in a spare, #92) | owner |
| D3 | DEEPEN type 14 and PATH type 15 (or byte 705) as drafted, or leave `deepen` off the E-P1 profile and keep six looks in file order | owner + PENluts (P2) |
| D4 | Section type numbers, section names and units in section 6 | PENluts |
| D5 | Stage order: keep #90 S8 (vignette, HALA, RGBC, WHEEL2, CHROME, GRAIN) or reorder to the reference (RGBC, HSL, DEEPEN, then vignette, then HALA, GRAIN). Reorder splits PIPE's loop in two (about 20 B). Whether the difference is visible is U (PN-24 calibration). Recommended: reorder **before** any stage is built | owner after a one-look comparison |
| D6 | `maxFile` stays 4096. A 7-point 3D LUT fits (2,059 B section); 8 points and up need 8 KB and a bigger boot buffer, no known site above 0x6F1B8000 (#119 D3) | owner (only if #104 is wanted) |
| D7 | `KNOWN[]` budget: 96 B at 0x6F1B37A0 with the loader code ending at 0x6F1B379F (margin 37 B). If #27 and #26 grow it, move the table into the tail of the 0x6F1B3434 region of the op | coordinator at merge |
| D8 | Where the decoded records of 30 looks live (#27 D5, #90 D5). Decoded size per look at most about 830 B (RGB curves 768, HSL 36, grain 4, glow 4, deepen 1, crop and path 2) | #27 |
| D9 | PENluts HSL double carry (2.2 row 11, rule 6.5a) | PENluts (P3) |
| D10 | Version digit; whether `e-p1-v26-recipe` merges with `e-p1-v26-lutcard` (recommended: one build `lutcard`, with this as its loader part) | owner |

### Owner: confirm with PENluts (P-list)

| # | Question | Why |
|---|---|---|
| P1 | One file per body (today) or one file for all with OPTIONAL (6.3)? | D1; decides whether a card moved between bodies loads |
| P2 | Add types 14 DEEPEN and 15 PATH (6.1, 6.2), numbers and units | #101 and #27 have no carrier; the draft is untested |
| P3 | HSL exclusion rule (6.5a): exclude `wheel6` / master from HSL when `wheel6` is native in the legacy wheel | otherwise the E-P1 colour wheel is applied twice |
| P4 | Drop `crop` from `e-p1-fl22` until the E-P1 has a CROP handler; keep it for E-P2 / E-P3 / E-P5 profiles only after their bodies read it | the first FL-22 build rejects any look with `aspect` set (C1); `e-p2`, `e-p3`, `e-p5` declare it too |
| P5 | `e-p3` and `e-p5` profile states `native` (tone, wheel, name, crop) are claims, not research; mark `off, reason research` until each body's first loader proves it | section 4.2 |
| P6 | E-P1 section declarations in 4.3 (ranges, steps, zones) and `extension.minor` | firmware handlers are written against them |
| P7 | Order of operations: reference vs E-P1 order (D5), and the units behind HSL hue (0.7 degree per E-P1 unit, still "to confirm in calibration") | preview accuracy |
| P8 | A look with grain amount 0 is never written: an E-P1 look in ART 5 cannot switch the fixed grain off. Use PATH (ride on another slot) or accept (#98 D3) | what the user sees |

## 8. Test plan before the camera

1. **`tools/plx.py`** (new, Python standard library, about 150 lines): `read_extension(data, rule) -> (ok, reason, sections)` implementing the six checks of 5.1 exactly as PENluts `readExtension`, a writer `make(sections, minor=0)` for fixtures, `crc32` (checked against `zlib.crc32`). Small functions, one per check (complexity <= 10 each).
2. **`tools/test_plx.py`**: (a) the 12 PENluts golden files copied to `tests/fixtures/plx/` with a sha256 manifest (skip with a message if the copy is absent): accept/reject exactly as expected for the E-P1 rule; (b) negative set made from `e-p1-fl22-neutral.LUT`: one flipped CRC bit, length +1, length -1, unknown type, version 2, flags 1, reserved 1, order swapped, gap of 1 byte, trailing byte, count 14, count too large for the file, section too short, section too long, value outside a [0,0] range, falling curve, `maxFile` + 1; (c) minor 1 accepted; (d) random single-byte mutations of every golden file, 10,000 per file, each must be rejected unless the byte lies in an ignored field (padding 705 etc.).
3. **`docs/capabilities.json`** (new) and **`tools/check_capabilities.py <penluts-profiles-dir>`**: fails if a section the firmware's `KNOWN[]` table or `capabilities.json` declares is missing from the PENluts profile (or the reverse), if a profile range or step differs, if a profile id is not in `recipe-contract.json`. Python, about 80 lines.
4. **Loader simulator** (the `mn10300-elf-run` rig of #119 section 5): the fake file RPC serves every fixture of 2 and 3b; the loader must accept and reject exactly as `plx.py`; `KNOWN[]` rows are test stubs that record `check` and `commit` calls; cases: absent section -> `commit(NULL)` for every row; reject after the third section -> no `commit` at all; 8 rows; row lookup with the 0xFF terminator; `d2, d3, a2, a3`, `sp` preserved; no write outside the buffer and the RAM mask.
5. **Mutation:** `mutmut` over `plx.py`, `check_capabilities.py` and the fixture builder (expect >= 95 %, every survivor classified); a throwaway text mutator over the loader asm (flip each branch, change each constant: 1040, 1024, 16, 13, 0x1F, 4096, the CRC polynomial) against the simulator. Report score and survivors.
6. **CRAP**, threshold 30: report per function for `plx.py`; loader routines `ext_hdr`, `ext_crc`, `ext_dir`, `ext_commit` each <= 10 complexity and each branch covered by a case above.

## 9. Camera test checklist (owner; flash from v25 or stock with OK held)

Prerequisite: #119 camera steps C0-C3 pass. Card files are the PENluts golden files copied as `LOOKS/L0001.LUT` etc.

| # | Do | Pass if |
|---|---|---|
| R1 | `e-p1-fl22-neutral.LUT` as L0001 (1,040 B, empty directory) | menu name and look as the 722 B legacy file; no hang |
| R2 | the same file with one CRC byte changed | slot keeps its built-in look and name (rejected) |
| R3 | the same file with one trailing byte (1,041 B) | rejected |
| R4 | `e-p1-fl22-cine-21x9.LUT` (CROP) | **as decided in D2**: (a) rejected, built-in look kept; (b) accepted, IMAGE ASPECT 21:9 while the look is active, restored when left |
| R5 | `every-section.LUT` (13 sections) | rejected (unknown sections), no hang |
| R6 | a file with sections out of order, and one with a gap | both rejected |
| R7 | six neutral files with distinct names L0001-L0006 | ART 1-6 show their names |
| R8 | a minor-1 header file with an empty directory | accepted |
| R9 | shoot ART 1-6 and P with a film look; `tools/photo_check.py` | 0 errors; looks as the files say |

Regression: `docs/camera-checklist.md` rows 1-13; ART files still load; OK-held updater runs (flash v25 back).

## 10. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| Loader grows past 0x6F1B379F when #26 and #27 merge | `KNOWN[]` overwrites code | I (D7); the builder asserts the op ends below 0x6F1B37A0 |
| PENluts changes a layout after we build | every extended file rejected | U (P-list); pin the golden files by sha256 |
| CROP handler calls the setter from the wrong task | hang or lost setting | U (5.4); not built unless D2b |
| HSL double carry (D9) | colour wheel applied twice on a look with wheel6 and wheel12 | V in the maker, U on camera |
| CRC cost at 4,096 B on the mov task | slow first live view | U (#119 C3) |

Rollback: hold OK at power-on with v25 or stock alone in `DCOLYMP` (as #119); set Picture Mode to a stock entry before flashing other firmware (README).

## 11. Effort and order

M. Order: (1) answer P1-P8 with PENluts, (2) `plx.py`, fixtures, `capabilities.json` (S), (3) section 5.1 into #119's loader7 (part of #119), (4) `KNOWN[]` rows arrive with #98-#103, (5) CROP handler only if D2b. Camera work: R1-R9 after #119 C0-C3.
**The build:** `e-p1-v26-recipe` = `e-p1-v26-lutcard` (#119) + section 5.1 and 5.2 + the 16 B RAM mask; new spec, never an edit of another. Builder: extend `research_notes/E-P1 SD loader/lutcard/build_lutcard.py` (to be written by #119) with `--recipe`; asserts the loader op ends below 0x6F1B37A0, `expect` 0xFF for ops 2 and 3, no overlap with any `builds/*.json` op or README row.

## 12. For `docs/specs/README.md` (the coordinator pastes; this spec edits no other file)

**Cross-spec clash bullet:**

- **Recipe contract and `KNOWN[]` (#114, #119, #26, #27, #98-#103):** the published PENluts standard (`docs/FORMAT.md`, 2026-12-08) closes #119 D0. The section types and layouts in #98 (GRAIN type 7, u16 per mille), #99, #100 (GLOW type 8), #102 (RGBCURVES type 2, u16) and #103 (HSL type 3, hue / sat / lum in tenths) replace their own assumed layouts; #101 (DEEPEN) and #27 (path) need draft types 14 / 15 (#114 section 6). `KNOWN[]` rows are `{type, exact version, check, commit}` (12 B), the table sits at 0x6F1B37A0-0x6F1B37FF, so **the merged loader op (#119 + #26 + #27 + #114) must end at 0x6F1B379F** (estimate 1,915 B of 1,952 B). The PENluts profile `e-p1-fl22` declares `crop` but no E-P1 spec reads it: the first FL-22 build rejects such a look (#114 D2).

**Claimed free space row:**

| 0x6F1B37A0-0x6F1B37FF (96 B, `KNOWN[]`, 8 rows x 12 B, sub-range of the #119 / #26 / #27 loader-growth range; loader code must end at 0x6F1B379F), RAM 0x6F1B39F0-0x6F1B39FF (16 B, section-present mask and saved aspect, carved from #119's 0x6F1B3990-0x6F1B39FF scratch; alias 0xAF1B39F0); no element, setting, text, Fn value or palette entry | #114 recipe contract (`e-p1-v26-recipe`) |
