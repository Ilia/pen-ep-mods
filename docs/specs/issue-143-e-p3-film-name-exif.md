# #143 [E-P3][2.7] Film look name in EXIF: spec (research, 2026-12-23)

Issue: https://github.com/Ilia/pen-ep-mods/issues/143. Body: E-P3, E085 fw 1.6, block 0 base 0x6E601420 (block-0
offset = address - 0x6E601420). Foundation: `docs/specs/issue-138-e-p3-baseline-site-map.md` (s3.4 EXIF serialiser,
s12 route A code space, s13 getter). Labels **V** / **I** / **U** as there. Static research: nothing built or flashed.

## 1. E-P1 reference

E-P1 #16 (FL-08, released in 2.6, kept in `e-p1-v27-overlays14`): the active film look's menu name in the EXIF
ImageDescription of the JPEG and the ORF; a stock Picture Mode keeps "OLYMPUS DIGITAL CAMERA". Mechanism: a 5-byte hook
at the EXIF serialiser entry 0x6F567151 (`43 0c 2c 49 49` = `mov a0,(12,sp); mov 0x4949,d0`, replayed) jumps to a
stub that maps the shot's art code (ctx[28216]) to the slot, copies the slot's live menu name into ctx+1384 (32 B,
space padded, NUL at byte 31) and returns. ArtFilter in the maker note is left as the slot's filter. Sources:
`research_notes/E-P1 film name EXIF/` (README, `desc.s`, emulated 26/26 and real-serialiser 37/37 checks),
`docs/specs/issue-91-shared-exif-api.md`, op 0x3D5D31 of `builds/e-p1-v26-fl08.json`.
TruePic VI twin, camera-tested: EPM2Mod `films-look-exif` (E-PM2): Picture Mode prm 0x9481 -> film name into the
ImageDescription template, emulator and camera (EPM2Mod `experiments/2026-11-20-film-name-exif/NOTES.md`, and
`2026-12-01-raw-edit-film-name`: RAW Data Edit develops with the current Picture Mode, so the current prm 0x9481 is
the right key there too).

## 2. E-P3 sites

| What | E-P3 | Evidence | Label |
|---|---|---|---|
| EXIF serialiser | **0x6E8D7B5D**, entered `call [d2,d3,a2,a3],36` from 0x6E8E4DF2, 0x6E8EA1F9 (still recording) and 0x6EB5AFF8 (segment 2); a0 = EXIF record, a1 = output | E-PL3 exif_serialize 0x6E8DBAF2 pair 12/12 (#138 s3.4); callers read | V |
| Its first bytes | `43 0c 2c 49 49` (`mov a0,(12,sp); mov 0x4949,d0`), then `movhu d0,(a1)` (the "II" header), `mov (12,sp),a0`, `mov a1,a3`: **the same five bytes as the E-P1 hook site**; fovea hooks the E-PL3 serialiser with the same relocation | disassembly; fovea `[exif_serialize.hook]` | V |
| Nothing branches into 0x6E8D7B5E-0x6E8D7B61 | no jmp/bra/b<cc>/call target there in all of segment 1 (objdump of 0x6E69E000-0x6EA6C974, grep); the previous function ends `ret [],4` at 0x6E8D7B5A | scan | V (segment 1; the entry's 3 callers are calls to 0x6E8D7B5D itself) |
| ImageDescription | **record + 0x5A8**, 32 B: the IFD0 tag record at **0x6E9F7900** = `0e 01 02 00 20 00 00 00 a8 05 00 00` {0x010E, ASCII, 32, 0x5A8}; the same record and offset on the E-PL3 (0x6E9FBFD4; fovea FOVEA_EXIF_DESC 0x5A8) and E-PM2 (0x7E84EF68) | read | V |
| Stock text | "OLYMPUS DIGITAL CAMERA" filled by the template routine 0x6E8D84AF (string 0x6E9F9F72, `mov 32,d0`, copy 0x6E8DA623) | #138 s3.4 | V |
| Key: Picture Mode | prm **0x9481** (setting 169). mcon value-list record **0x6EA15C50** (info 169, composite, 17 values): stored 7 i-Enhance, 1 Vivid, 2 Natural, 3 Muted, 4 Portrait, 5 Monotone, 6 Custom, **100-109 = the ten ART entries** (GUI 8-17) | read (raw[] 0x6EA13158, gui[] 0x6EA0E740) | V |
| Which ART entry is which value | 100 Pop Art, 101 Soft Focus, 102 Pale & Light Color, 103 Light Tone, 104 Grainy Film, 105 Pin Hole, 106 Diorama, 107 Cross Process, 108 Gentle Sepia, 109 Dramatic Tone | E-PM2's label table for the same 100-109 (EPM2Mod 09a s1.2); the E-P3 has the same ten filters (camera-checked, NOTES) | I (camera C2 settles each used slot) |
| Core id | u32 at **0x8050** (0 = CPU0) | fovea `core_id`; the crash handler reads it (E-PM2 map s1) | V (E-PL3/E-PM2), I E-P3 |
| Getter | 0x6E630D6B, keeps a2/a3 (callee-saved, Panasonic ABI) | #138 s13 | V |
| Code space | route A, claim **0x6E87A700-0x6E87A8FF** (after #139's 0x6E87A677-0x6E87A6FF) | #138 s12 | V twin / I E-P3 |

## 3. Patch design

One hook, one stub, one name table. With a film in the shot's ART entry the ImageDescription is its name; otherwise
the record is untouched. ArtFilter and every other tag stay stock (E-P1 parity; ArtFilter Off as EPM2Mod does is
decision D2). The stub runs at each serialiser call on CPU0; on CPU1 (a caller fovea marks unproven) it does nothing.

| # | Address (offset) | Stock | New | Note |
|---|---|---|---|---|
| R0 | 0x6E87A518 (0x2790F8) | `cdc5000004` | `cbcbcbcbcb` | route A, shared with #139 (one copy in a merged build) |
| H | 0x6E8D7B5D (0x2D673D) | `430c2c4949` | `dca32bfaff` | `jmp 0x6E87A700` |
| S | 0x6E87A700 (0x2792E0), 99 B | printer code | `430c9297305080a000c951fccc81940000900004dd5766dbffc00c1c289ca00ac63a5454fcdc80a7876ef160f044a500c82afad2a8058a1f8f10f044a500c80cf05641492aff2bffc9f28520aa00c809f056492affcaf704f0569d2c4949dc04d40500` | listing: `research_notes/E-P3 film name EXIF/README.md` |
| T | 0x6E87A780 (0x279360), 160 B | printer code | 10 x 16 B, entry = value - 100, ASCII name NUL padded, empty = stock text | generated from #142's slot assignment; the example in `desc.S` = v110/v18 (102 Velvia, 103 Tri-X, 107 Portra 400) |

Stub, in order (assembled from `desc.S` + `desc.ld`, V): replay `mov a0,(12,sp)`; a2 = record, a3 = output; if
`(0x8050) != 0` go out; d0 = getter(0x9481, 0); `exthu`; d0 -= 100; unsigned `>= 10` -> out; a0 = T + 16 x d0; empty
-> out; copy up to 16 non-NUL bytes to record + 0x5A8, pad with spaces to 31, NUL at byte 31; out: a1 = a3, replay
`mov 0x4949,d0`, `jmp 0x6E8D7B62`. Registers: d2, d3, a2, a3 are saved by the serialiser's call and set by it before
any use (it was entered with `[d2,d3,a2,a3]`); a1 (output) survives the getter in a3; a0 is reloaded from (12,sp) by
the serialiser at 0x6E8D7B64; d1 is clobbered, as the stock first instructions do not read it (V: 0x6E8D7B62-0x6E8D7B8B
read d0, a0, a1 only).

Names: ASCII, at most 16 characters (the E-P1 SD names are 15). The built-in names come from #142 (its slot table is
the single source; its builder writes T). With the #142 SD-card loader the loader writes T in RAM after loading
(T is in segment 1 RAM: writable through the uncached alias, I as on the E-PM2 where SD-loaded names are written into
segment data at run time).

Conflicts: none with #139 (disjoint parts of route A), #142 (data in other tables; T is its output), #144/#145 (other
sites). fovea-style lens EXIF is not planned.

## 4. Build recipe

New spec `builds/e-p3-v27-exif.json` (or the #142 film build plus these ops): base stock E085 1.6 + v17's marker ops
with L"%X.E"; ops R0, H, S, T with stock `expect`. Builder to write: `research_notes/E-P3 film name EXIF/build_desc.py
OUT.json [--slots slots.json]`: assembles `desc.S` with `desc.ld`, fills T from the slot table, checks the stock sha256,
every expect, the claim, that H disassembles to `jmp 0x6E87A700` and S ends `jmp 0x6E8D7B62`, then `tools/make.py`
apply + verify. Tests: pytest (T encoding: 16-byte limit, NUL padding, refusal of non-ASCII and of names over 16,
value order) and CRAP < 30 (mutation testing: owner decision).

## 5. Emulator checks (for #175)

| # | Check | Expected |
|---|---|---|
| E1 | harness: call 0x6E8D7B5D as `call [d2,d3,a2,a3],36` with a record (0x3F28 B, the stock template at +0x5A8) and an output buffer; prm 0x9481 = 2, 100, 102, 103, 107, 109, 7; core id 0 | 102/103/107 -> "Velvia"/"Tri-X"/"Portra 400" + spaces + NUL in the TIFF's ImageDescription; 2, 100, 109, 7 -> "OLYMPUS DIGITAL CAMERA"; all other output bytes equal stock's run |
| E2 | same with (0x8050) = 1 | output equal to stock for every value |
| E3 | a0/a1 garbage-free: compare the full TIFF of stock vs build for a non-film value | identical |
| E4 | `check_e085.py` 10/10 | pass |

## 6. Camera test

Flash the build (with #142's films, or v110's slots for this test). RAW+JPEG.

| # | Step | Pass |
|---|---|---|
| C1 | P mode, Picture Mode Natural, shoot | ImageDescription "OLYMPUS DIGITAL CAMERA" |
| C2 | ART: Tri-X entry (Light Tone slot), Velvia (Pale & Light), Portra 400 (Cross Process), each one JPEG+ORF | JPEG and ORF ImageDescription = the film name (`exiftool -ImageDescription -ArtFilter -PictureMode`) |
| C3 | P mode, Picture Mode = a film entry (quick menu, ART entry in the Picture Mode list), shoot | the film's name |
| C4 | Natural right after a film shot | stock text again (the template is refilled per shot, I) |
| C5 | Playback > RAW Data Edit of a Tri-X ORF with Picture Mode Velvia | "Velvia" (the current Picture Mode, as on the E-PM2) |
| C6 | `tools/photo_check.py` on all files; ORF opens in a raw converter | 0 errors |

## 7. Decide before build

| # | Decision | Default |
|---|---|---|
| D1 | Names: built-in per slot from #142 (and SD names when #142's loader lands) | yes |
| D2 | ArtFilter tag: keep the slot's filter (E-P1) or write Off (EPM2Mod) | keep (E-P1 parity) |

## 8. Ready-to-build status

All sites V except the ART value -> filter order (I from the E-PM2's identical 100-109 list; camera C2 per slot) and
the core-id cell (I on the E-P3, V on the E-PL3/E-PM2; a wrong cell only disables the name). No U blocks the build.

## Tests, mutation, CRAP of the code in this spec

The stubs are MN10300 assembly, assembled and disassembled back (listing in the research folder). Their behavioural
tests are the emulator checks of section 5 (harness runs on the om-emu CPU core, to be added by the E-P3 emulator issue
#175). There is no mutation tool for MN10300 assembly in this repository (`sdk/tools/cmut.py` mutates C only); the
emulator harness must include a negative control (a corrupted stub fails), as the E-P1 film-name stub's harness did
(26/26, corrupted 17/26). The builder named in section 4 is Python and gets pytest and CRAP when it is written. Mutation testing not run:
owner decision (2026-12-23); not needed before this spec is ready, since the stub bytes are pinned by assembly and
disassembly and their behaviour is checked by the emulator harness with a negative control. The evidence library
(`research_notes/E-P3 site map/e3map.py`, `loadmap.py`) is tested under #138 (section 15).

## Builds: reproduce and rebuild

| Build | Build spec | sha256 | Pinned | State |
|---|---|---|---|---|
| `e-p3-v27-exif` | `builds/e-p3-v27-exif.json` (to write, s4) | - | no | not built |
