# E-P3 2.7: built-in film looks in ART slots and Picture Mode

Issue: https://github.com/Ilia/pen-ep-mods/issues/142. Body: E-P3, E085 fw 1.6, block 0 base 0x6E601420 (block-0
offset = address - 0x6E601420). Foundation: `docs/specs/issue-138-e-p3-baseline-site-map.md` (s3.3 art-filter
parameter path, s12 load map and code routes, s13 getters, s14 menu contract) and `bodies/e-p3/NOTES.md` (v18/v110
slot studies). Labels **V** / **I** / **U**. BODY 1.L and 1.C are emulator development builds.
The original research below also describes later work. See the build table for the installed changes.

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

| ART entry | Stored prm 0x9481 | Main code (LV code) | Module (E-PM2 twin) | Before BODY 1.L |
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
| Look curve (jump table 0x6E967F6C, code - 8) | 0x6E948A64 | 0x6E948C64 | 0x6E948E64 | 0x6E949064 | 0x6E949264 | three variants at stub 0x6E76571A |
| Saturation (32-slot hash 0x6E967DEC, key code - 68) | own stub 0x6E764F26 | own 0x6E764F2F | own 0x6E764F38 (pair 0x6E950D38) | own 0x6E764F41 (0x6E950D3C) | own 0x6E764F4A | default (none for key 6) |
| Six-axis (64-slot hash 0x6E967BEC, key code - 8) | own stub 0x6E764AA4 | own 0x6E764AB3 | own 0x6E764AC2 | own 0x6E764AD1 | own 0x6E764AE0 | default 0x6E764C4B |
| 12-region (16-slot hash 0x6E967EEC) | default | default | default | default | default | default |
| Effect module data | sharp/blur 150/106 (s2.7) | - | - | - | vignette table **0x6E93BBA4** (V, s2.6) | grain (block 2, stock) |

Modes 69–73 have individual Y, saturation and six-axis records. Grainy Film has no separate
saturation or six-axis record. The tone of 69, 70, 73 and 74 is the shared default record (Natural's and the other
picture modes'): a film there needs a new tone record and a selector change (s3.2), which is code.
Section 2.8 describes the separate matrix and white balance selectors.
BODY 1.L leaves both at stock values.

### 2.3 Picture Mode in P/A/S/M (V)

The Picture Mode setting's mcon list holds the ten ART entries (GUI 8–17 → stored
100–109, `0x6EA15C50`). In M, BODY 1.L showed all ten in Live Control. Starting
from Natural, the right key selected 3, 4, 5, 6, 100–109, 7, 1 and 2. Each English
name and the ART number on both the strip and side column were inspected in the
720×480 RGB frames. `emulator/e085/description.test.mjs` checks the entire frame
against those references. This does not check the separate Picture Mode menu or
the ART dial. Camera check C3 covers those routes.

### 2.4 Bursts (verified settings data; camera test C5 pending)

A film here changes only the tables that the stock processing of the same code reads; no post-pass, buffer or module
is added (the vignette of s3.4 adds a stock stage; its burst case is there). So each film slot keeps its stock drive rules and buffer use: what stock allows in Soft Focus / Grainy /
Pin Hole (buffered modules) or in the ISP-only slots is what the film allows. The E-P1 needed its own guard because
its films were new Picture Modes (route A) that no stock rule covered, and its buffered post-pass used a fixed frame
buffer. ST-07 FR1 ("prevent incompatible sequential shooting while a modified film look is active") is met if each
film slot's stock burst works: camera C5 checks a burst in each film slot; a failing slot gets a drive rule (the mcon
rule table of Drive item 2073, only if C5 fails).

`0x6E8FA4E8` returns the 78-entry rule table at `0x6EA0BCC0`. The Drive record at
`0x6EA0BF04` points to 42 rules at `0x6EA001E8`. None tests Picture Mode 169.
The dependency lookup at `0x6E8FA4F6` returns `0x6EA0C438` (76 entries).
Picture Mode's 13 dependencies at `0x6EA0C3A0` do not include Drive. The composite
at `0x6EA17938` starts with setting 50 (tag `0x8391`). The first two raw tuples
at `0x6EA0E9D8` differ only in this setting, 0 for single and 1 for sequential.
`check_pen.mjs` checks these records, the Drive value lists, conditions and maps
against the stock 1.6 digest. This does not establish burst throughput or file integrity.

On stock and packed 1.L, in M, the Live Control replay selected all ten ART
slots and returned to Natural. For each mode it moved from Picture Mode
(169) to Drive (2073), selected sequential, closed and reopened the panel
and returned to single. Both cursor tags, setting 50 and its saved value
agreed. The replay does not press the shutter in sequential mode.

The separate sequential shutter replay counts command 7 exposure packets
with primary callback `0x6E792F12`. Stock stalled at TAKE_MAIN state 14
after one file until the lab supplied the between-frame events. For primary
`0x6E7931D0`, secondary `0x6E79317E` and mask `0x440000`, send `0x400000`
then `0x40000` at +1 and +3 ms, alongside the ordinary S-CAM completion.
The release packet (`0x6E7930DA`) must not get the exposure interrupts.

In ART 1, stock and packed 1.C each submitted seven exposure packets, six
between-frame packets and one release. Each wrote seven 4032×3024 files
with the expected description, returned to shooting GUI 2/3, TAKE_MAIN 0
and dispatcher `0x5100`, without a new firmware error. Queue 113 received
one pause/resume pair (`0x1B`, `0x1C`) for the burst, not a second pair for
review. The replay requires distinct event IDs and one successful reply
per request in order. Single shots still require all four requests.
Frame timing is a lab input, not a measurement of camera throughput.

The six-slot control starts a fresh 64 MiB card for each pair of slots.
It holds the full contact for 300 ms. The diagnostic recorded these
counts, with a matching JPEG per exposure:

| ART slot | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---:|---:|---:|---:|---:|---:|
| Stock exposures | 7 | 4 | 7 | 6 | 4 | 4 |
| Packed 1.C exposures | 7 | 4 | 7 | 7 | 4 | 4 |
| Pause/resume pairs on both | 1 | 2 | 1 | 2 | 2 | 2 |

The review count depends on more than the selected effect. With the
first two slots reversed, stock ART 2 produced four files with one
pair, then ART 1 produced eight with two pairs. A fresh ART 5 still
required two pairs. The [ART 6 release trace](issue-202-e-p3-sd-looks.md#sequential-replay-added-after-the-original-staging-run)
shows why the extra pause can occur: when HALF is still down at the
end of the burst, the firmware restarts live view before pausing for
review. A quick release keeps it paused. Both paths display one review.
The regression checks every preparation, exposure, advance and release
in order. It requires at least two exposures, checks the description
and dimensions of each new file, and verifies the size and SHA-256
of each earlier file before accepting the second burst.

The strict replay reproduced the diagnostic counts on both images:
32 stock files and 33 on 1.C. Every burst ended with TAKE_MAIN idle,
shooting GUI 2/3 and controller `0x5100`. This checks the file structure,
not the JPEG scan, RAW processing or physical card timing.

### 2.5 Smooth preview (#9)

The E-P1 moved its film slots off the 180–470 ms frame-capped handler.
E-P3 1.L keeps the stock cadence. Sample the img1 shadow (`0x6034CB10`)
and display register (`0x9A900038`) together when MOV wakes for a frame
(`0x6E89AD81`, d0 bit 0). Require img1 enabled and its address in the
three distinct live buffer descriptors at `0x606065B0`, stride 16.
The first sample establishes the buffer, then
count a change only when the address changes. A mid-frame read at the start
of the test can already see the next buffer. It cannot date that refresh.

In one second per mode, stock and packed 1.L submitted 171–172 command 7
requests, had 59–60 frame wakes, and agreed on both addresses at every
sample. The longest gaps in the diagnostic runs were:

| Picture Modes | Display ticks per change | Stock | 1.L |
|---|---:|---:|---:|
| Natural, ART 1, 3, 4 | 1 | 17.15 ms | 17.15 ms |
| ART 5, 6, 8, 9 | 4 | 67.02 ms | 67.02 ms |
| ART 2, 7, 10 | 6 | 100.54 ms | 100.54 ms |

`emulator/e085/drive.test.mjs` checks the gap against that number of
16.683 ms ticks plus 2 ms for scheduling, including both ends of the sample.
This checks guest buffer updates over substitute video. It does not show
that new pixels were processed or that real preview is smooth. C4 measures
the display on the camera.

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

### 2.7 PRO-MIST blend (installed in 1.C)

The E-P1 changes sharp/blur from 150/106 to 218/38 for both live view and
stills. The E-P3 getter `0x6E74CB31` returns 150. Its two callers store
the result and 256 minus that result at job offsets 32 and 34:

| Path | Start at call | Fixture | Stop before submission |
|---|---|---|---|
| Live | `0x6E8A1D78` | `a2` points at the output job | `0x6E8A1DD9` |
| Still | `0x6E8DEA17` | `d3` points at a buffer descriptor, `0x606101FC` points at width and height, job starts at `sp+76` | `0x6E8DEA74` |

Stock and 1.L produced 150/106 and bytes 16/0 at +36/+37 in both jobs.
The still dispatcher tests for filter 101 at `0x6E8DD4A9` and `0x6E8DD5AB`.
The live handler also runs for other modes: `0x6E8A1B60` reads the code at
`0x606062A8`, then compares it with 69 and 78. Changing the getter globally
would change the other path too. Redirecting only the calls in memory gave
218/38 for the still job and live codes 69 and 78, and 150/106 for the other
254 live byte values. This checks job construction, not which modes submit
the job in a full session or what the image processor draws.

There is another route into the still job. `0x6E8E1181` calls `0x6E8DE8E7`
when either the stored mode is 101 **or** shot byte 15591 is 1. That routine
saves the job in `d3`. BODY 1.C checks the mode again through `*(d3+76)`
at offset 14947. This keeps the optional effect at 150/106 outside PRO-MIST.
The replay checks all 256 modes with flag values 0, 1 and 2 up to buffer
setup, then tests both job builders separately with conflicting live and
still settings. The original getter is intact.

### 2.8 White balance and matrix (installed in 1.C)

The E085 tint routine `0x6E76F869` takes a record in `a0`. It reads the
ART code at +8, Picture Mode at +10 and variant at +16. The caller at
`0x6E77592C` uses tags `0xC011`, `0x9481` and `0x44C1`; the one at
`0x6E8E978B` uses shot offsets 14928, 14947 and 15596. The routine
multiplies red and blue (offsets 0 and 6 in the pointed-to gain array)
by the selected pair, shifts right eight and caps each result at 1023.

| ART code or Picture Mode | Variant | E085 address | Stock R/B | RAM test R/B |
|---|---|---|---|---|
| 71/80 or 102 | except 2 | `0x6E95056C` | 192/276 | 276/238 |
| 73/82 or 105 | except 2 and 3 | `0x6E950570` | 250/231 | 232/284 |
| 71/80 or 102, or 145/146 or 110 | 2 for 71/80 or 102; any for 145/146 or 110 | `0x6E950574` | 266/221 | stock |
| 73/82 or 105 | 2 | `0x6E950578` | 235/282 | stock |
| 73/82 or 105 | 3 | `0x6E95057C` | 311/254 | stock |

The first two stock pairs differ from E-P1. The variant 2 pair for
ORANGE & TEAL is shared. On both stock and 1.L, before and after the
two RAM edits, 156 cases passed: 13 selector combinations, variants
0–3 and three gain inputs (including clipping). The other gains stayed
intact.

The E-P1 stock Pop Art matrix occurs twice in E085. Starting the selector
at `0x6E76404D`, with an identity input at `a3+24`, verified that 70/79
use `0x6E9506FA`, but 102/103 use `0x6E95070C`. At `0x6E76411A` check
the pointer in `a1`, then run the guest multiply and read all nine signed
coefficients through `a2` at `0x6E764123`. Only 70/79 gave three rows
of `[102, 128, 26]` after changing the first copy in RAM. Both `0x10000`
and `0x20000` in the flags at +20 bypass this selection. All 256 mode
bytes passed with each of the three flag values on stock and 1.L, before
and after the RAM change.

The other reader builds the shot's 4,288-byte `CMIO` record. The call at
`0x6E8D8776` passes the shot pointer plus 9,532 to `0x6E7538CD`. Its
initialiser copies the two WB pairs to offsets 44 and 48, then the two
matrices to 898 and 916 (`0x6E75766B` and `0x6E757682`). On stock and
1.L the guest produced identical records before and after the RAM edits
apart from the intended eight WB bytes and 18 matrix bytes. The duplicate
matrix at 916 stayed stock.

For the update at `0x6E7538E0`, load the reset data image from
`0x6EAEEE00–0x6EB012B0` (end exclusive) at `0x60348B80`. Test the input
halfwords `[v, 256 + v, 319]` with `v` = 0, 1, 100, 256, 1023 and 4096,
the rest zero. On each image all six updated records differed only in
the two intended ranges. The reverse call at `0x6E7538E8` returned the
three inputs and gave the same output with and without these edits.
This checks the record layout, not a saved ORF, RAW redevelopment or
the resulting colour.

## 3. Patch design

### 3.1 Looks and slots (decision D1)

Default (E-P1 parity): the E-P1 slot of each look is the same filter slot on the E-P3: LEICA M -> Pop Art (100),
PRO-MIST -> Soft Focus (101), ORANGE & TEAL -> Pale & Light (102), EVERYTHING -> Light Tone (103), TRI-X 400 ->
Grainy (104), CINE 800 -> Pin Hole (105). Cross Process keeps Portra 400 (v18, camera-tested); Diorama, Gentle Sepia
and Dramatic Tone stay stock. v110's Tri-X and Velvia (in 103 and 102) are replaced by EVERYTHING and ORANGE & TEAL
(the owner may keep them instead: D1).

### 3.2 BODY 1.L: data per slot

1. **Tone.** The E-P1 recipes for ORANGE & TEAL and EVERYTHING copy Natural. Each of the
   eight E085 columns in records `0x6E9677D4` and `0x6E9677F4` copies the corresponding
   stock column from `0x6E967794`. Other new looks keep their default RGB pointers.
2. **Luminance.** The builder takes the six 256-sample Y curves directly from the E-P1
   recipes, in ISP order starting at E-P1 offset `0x16CF54`. It follows the E085
   selector loads for 69–73. Older notes placed Pale & Light and Light Tone one table too
   far along. The archived 1.10 image fails the strict Y check for 71/80 and 73/82.
   Grainy Film's loads at `0x6E765724`, `0x6E765732` and `0x6E76573D` now point at
   `0x6EA7F200`. Two of the three original tables each have five other references.
   The guest tests compare the stock pointer and table digest over the other 125 switch
   entries with three argument combinations per entry.
3. **Colour.** Both Cb/Cr gains for 69–73 are 256 except LEICA M (zero). The builder
   copies the corresponding six signed saturation and six hue coefficients in E-P1
   hardware order. The guest checks all twelve outputs. The stock selector at
   `0x6E764DB9` packs adjacent pairs without reordering them. As a cross-check,
   compare the five stock wheels at E-P1 offset `0x1718E8` and E-P3 `0x6E950BC2`
   as five rows of twelve signed 16-bit values. Of the 720 ways to reorder the six
   axes identically for saturation and hue, keeping the order gives the smallest
   sum of squared differences (2,998; next 3,328). Dropping Pop Art changes the
   winner. This is a clue, not proof: the physical axis order, units and visual
   match still need C2. TRI-X 400 keeps the native Grainy Film path.
4. **Names.** The EXIF table supplies the seven English names. Both plain and icon-prefixed
   labels fit in place, including the full `ORANGE & TEAL`. The test independently
   follows the twenty English pointers, including the three unchanged names.
5. **Limits.** No custom white balance, matrix, blur weights, vignette or SD loader.
   Stock effect processing and drive rules remain in effect. Burst behaviour is unverified.

Of the 29 E-P1 `ep1-film-mod` MAIN edits in `e-p1-v27-overlays14`, 1.L ports
the seven luminance edits (both TRI-X curves are identical), ten colour wheel
edits and four Natural tone copies. The eight outstanding edits are two white
balance pairs, one monochrome matrix, four PRO-MIST blend weights and one
CINE 800 vignette. The E-P1 recipes do not replace the RGB tables for 69, 70,
73 or 74. Private RGB tables for those slots would be an extension.

Phase 2 (optional, after probe P1 of #138 s12.1; route B): a selector stub on the tone chain so 69, 70, 73 and 74 get their
own records: hook 0x6E7632BF (10 B: `cmp 102,d1; beq; cmp 103,d1; beq; bra 0x6E763316`) -> `jmp TS` + 5 nops; TS
re-does the 102/103 test (-> 0x6E76330E), maps 69/78, 70/79, 73/82, 74/83 to their new records (a0), `jmp 0x6E763327`,
else `jmp 0x6E763316`. About 60 B of code (route A or B), 4 records x 8 table pointers and 32 tables x 512 B (16 KiB,
route B). BODY 1.L retains the shared RGB tables for those four slots.

### 3.3 SD-card loader (E-P1 2.3 format)

The [six-slot implementation](issue-202-e-p3-sd-looks.md) supersedes
the proposal below. BODY 1.S uses the live wait wrapper, not the Fn
constructor. It supports the primary WB pairs and the first matrix,
and validates but does not apply the three optional settings.

#### Original proposal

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
- **Built-in looks:** CINE 800 (105) is the only planned custom vignette. BODY 1.L retains
  the stock table: changing `0x6E93BBA4` alone would also change the user's Add Pin-Hole
  Effect on unrelated filters. The per-slot work belongs with #203.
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
- The original vignette addresses in s3.4 **overlap** the new aspect icons from
  `0x6EA7D800` to `0x6EA7D98F` inclusive. Relocate and relink before use. The existing
  Fn constructor also owns `0x6F1E9284`; the loader in s3.3 must preserve it.
- Route A: phase 1 needs none; phase 2's selector stub (60 B) takes 0x6E87A980-0x6E87A9FF if route B is not used (0x6E87A900-0x6E87A97F is #146's, docs/specs/README.md on board/140).

## 5. Build recipe

BODY 1.L starts with BODY 1.W (setting-controlled IS, Fn and nine aspects), installs
the three BODY 1.E EXIF operations and copies the 26 Portra colour operations from
BODY 1.8. It adds the six E-P1 looks and English labels described above. The builder
checks stock and all four source spec hashes, curve bounds and order, single references
to the five in-place Y and sixteen RGB destinations in MAIN, original labels and sizes,
and disjoint edit ranges. It applies the changes and verifies the repacked image.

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
| C1 | ART menu, English | LEICA M, PRO-MIST, ORANGE & TEAL, EVERYTHING, TRI-X 400, CINE 800, Diorama, Portra 400, Gentle Sepia, Dramatic Tone |
| C2 | grey card + colour chart + skin, each film vs Natural, JPEG + RAW; `tools/photo_check.py`; compare with the E-P1 2.7 shots of the same scene | each film recognisably the E-P1 look (tone, saturation); TRI-X black and white with grain; CINE 800 with the stock pin-hole vignette; PRO-MIST with the stock soft-focus glow; no WB cast on the grey card |
| C3 | P/A/S/M: Live Control and the Picture Mode menu | the film names appear as Picture Modes; a P shot in a film = the ART shot's look |
| C4 | live view in each film | the look shows; note the frame rate per slot |
| C5 | sequential drive in each film slot, 10 frames, JPEG+RAW | either all frames decode with the look, or the camera itself refuses sequential in that slot (stock rule); no truncated file |
| C6 | RAW Data Edit of one ORF in each film | the film's look |
| C7 | Myset save/load and Reset with a film selected | as stock |
| C9 | after #203: CINE 800, grey wall | the E-P1 look's vignette in photo and live view |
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
probe P1, like phase 2. The blur weights are left stock in 1.L (s2.7).
Open: the six-axis unit mapping (I, C2). Phase 2 and the
loader depend on probe P1 (#138 s12.1), a camera step. No U blocks the phase-1 build.

## Builds: reproduce and rebuild

| Build | Build spec | sha256 | Pinned | State |
|---|---|---|---|---|
| `e-p3-v27-films`, BODY 1.L | `builds/e-p3-v27-films.json` | `630dfb74e88eab0fa520c38906e47e48d61acf122ff9840422c2e0cb61a263b1` | no | built, emulator staging passed |
| `e-p3-v27-colour`, BODY 1.C | `builds/e-p3-v27-colour.json` | `aa4230019ac48586a930e604b33c707e8d7996041091cf62b696f770cbf1e61b` | no | built, emulator staging passed |

The 494 operations regenerated byte for byte (spec SHA-256
`2bae1c70e6bf508c1dcb9c5e9ca7a577b7f96fa7b371fef0b410c08ca0ccf037`).
The decoded MAIN passed the 28 TIFF comparisons, 14 Y selections, 112 RGB
selections, 14 saturation and six-axis checks and 375 stock Y controls.
The checks rejected all 50 changes to the film tables, selectors and
Drive data. The English directory checks rejected
100 altered strings or pointer bytes. The RGB replay rejected 40 altered
frames or references and ten changes to the button and page checks.

The first packed replay passed both Fn assignments, the ten English ART
frames, nine virtual-card descriptions and the MakerNote test. Image Aspect
then failed to reopen after capture: GUI `2/3` instead of `3/4`. Staging
stopped before committed IS, updater and live regression checks.

After the [frame validity correction](issue-145-e-p3-aspect-ratios.md#body-1w),
the same packed 1.L passed all six named replays: Fn, descriptions,
Drive, MakerNotes, nine captures with first-press MENU reopening and
committed IS. Boot and updater passed 10/10, live checks 77/77. The
local card copy matched the firmware SHA-256 above.

The separate Drive and preview replay passed on stock and the packed 1.L
image (sections 2.4–2.5). It rejected 39 damaged inputs, including a
disabled layer, aliased descriptors and an address outside the display
buffer list. The staging check now requires this replay for BODY 1.L.

From the repository root with stock E085, the om-emu submodule and `build/node/bin/node`:

```sh
python3 -I tools/fetch.py e-p3
python3 -I tools/make.py builds/e-p3-v27-films.json
```

The builder uses `e-p3-v27-ar2`, `e-p3-v27-exif`, `e-p3-no-ibis-portra-v18` and
`e-p1-no-ibis-peaking-films-v21` from `builds/`. It needs no assembly toolchain.

```sh
python3 -I "research_notes/E-P3 film looks/port_ep1_looks.py" build/rebuild-looks.json
cmp build/rebuild-looks.json builds/e-p3-v27-films.json
python3 -I "research_notes/E-P3 film looks/test_looks.py"
```

BODY 1.C changes the 1.L version string and adds six operations: two WB
pairs, one matrix, the 47-byte getter and its two calls. It covers 28 of
the 29 E-P1 MAIN changes by function. CINE 800 still has the stock vignette.
The builder needs `build/toolchain` (MN10300 GCC and binutils), the 1.L
and E-P1 `e-p1-no-ibis-peaking-films-v21` specs and stock E085. It checks
source and getter digests, overlaps and the repacked file. Spec SHA-256:
`c79ad5349481691060d10de06b15e4e6a28839a347a6eb7bdf23b680378cd5c3`.

The firmware and local card copy matched. The packed image passed 156 WB
cases, 768 matrix cases, 512 blend jobs, the CMIO record, the 1.L film and
TIFF checks, all six named replays without skips, 10/10 boot and updater
and 77/77 live checks. The separate dispatch check in decoded MAIN passed
768 cases. Neither test checks physical colour or sharpness.

The later sequential replay passed separately on stock 1.6 and the
same 1.C file. Staging now requires this additional named replay for
1.L and 1.C. Run just that check with:

```sh
E085_LV_INTEGRATION=1 build/node/bin/node --test --test-reporter=tap --test-name-pattern='^E085: sequential capture saves each exposure in the six film slots$' emulator/e085/session.test.mjs
E085_BURST_IMAGE=build/e-p3-v27-colour/OLY_E_085_1600_0000_0000.BIN build/node/bin/node --test --test-reporter=tap --test-name-pattern='^E085: sequential capture saves each exposure in the six film slots$' emulator/e085/session.test.mjs
```

```sh
python3 -I tools/fetch.py e-p3
python3 -I tools/make.py builds/e-p3-v27-colour.json
python3 -I "research_notes/E-P3 film looks/build_colour.py" build/rebuild-colour.json
cmp build/rebuild-colour.json builds/e-p3-v27-colour.json
python3 -I "research_notes/E-P3 film looks/test_looks.py"
```

Historical vignette research on `board/138` (not part of 1.L or 1.C; see the address conflict in s4):
Tests (2026-12-24): `test_vignette.py`, 8 tests, all pass (synthetic records, the stubs executed from the patched image by
`E-P3 site map/am33run.py`). CRAP: `vignette_ops.py` max 6.0, `am33run.py` max 12.0, none over 30. Mutation testing not run:
owner decision; not needed before the issue is ready.
