# #143 [E-P3][2.7] Film look name in EXIF: spec (research, 2026-12-23)

Issue: https://github.com/Ilia/pen-ep-mods/issues/143. Body: E-P3, E085 fw 1.6, block 0 base 0x6E601420 (block-0
offset = address - 0x6E601420). Foundation: `docs/specs/issue-138-e-p3-baseline-site-map.md` (s3.4 EXIF serialiser,
s12 route A code space, s13 getter). Labels **V** / **I** / **U** as there. The research below
describes the original example. BODY 1.E tests the intended names with stock ART processing in the
emulator. It is not a camera build.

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

`build_desc.py` takes the reviewed BODY 1.I spec, which already disables the printer dispatch.
It changes the marker to `%X.E` and adds H, S and T. It assembles `desc.S` with `desc.ld`
and takes only the 99 bytes of code. The example `.tab` is for the stock research test only.
`NAMES` supplies T in Picture Mode order. Modes 100–105 use LEICA M, PRO-MIST, ORANGE & TEAL,
EVERYTHING, TRI-X 400 and CINE 800. Mode 107 uses Portra 400. The three remaining entries are
empty. This changes the descriptions without claiming that the camera applies those looks.

## 5. Emulator checks (for #175)

| # | Check | Expected |
|---|---|---|
| E1 | harness: call 0x6E8D7B5D as `call [d2,d3,a2,a3],36` with the stock template at +0x5A8 and an output buffer; prm 0x9481 = 2, 7, 99–110; core id 0 | BODY 1.E writes the seven names in section 4, padded with spaces and terminated by NUL. The example writes only Velvia, Tri-X and Portra 400. Other modes and all other output bytes match stock. |
| E2 | same with (0x8050) = 1 | output equal to stock for every value |
| E3 | a0/a1 garbage-free: compare the full TIFF of stock vs build for a non-film value | identical |
| E4 | `check_e085.py` 10/10 | pass |

## 6. Camera test

Use the eventual combined build with matching films, not the metadata test image. Set RAW+JPEG.

| # | Step | Pass |
|---|---|---|
| C1 | P mode, Picture Mode Natural, shoot | ImageDescription "OLYMPUS DIGITAL CAMERA" |
| C2 | ART 1–6 and Cross Process, each one JPEG+ORF | JPEG and ORF ImageDescription = the name in section 4 (`exiftool -ImageDescription -ArtFilter -PictureMode`) |
| C3 | P mode, Picture Mode = a film entry (quick menu, ART entry in the Picture Mode list), shoot | the film's name |
| C4 | Natural right after a film shot | stock text again (the template is refilled per shot, I) |
| C5 | Playback > RAW Data Edit of a TRI-X 400 ORF with Picture Mode LEICA M | "LEICA M" (the current Picture Mode, as on the E-PM2) |
| C6 | `tools/photo_check.py` on all files; ORF opens in a raw converter | 0 errors |

### Camera evidence: 1.V lettering trial, 29 December

Both files in each of the [eight pairs](issue-145-e-p3-aspect-ratios.md#body-1v-lettering-revision)
had the expected 32-byte IFD0 ImageDescription, including space padding
and terminator. Natural immediately after LEICA M restored `OLYMPUS DIGITAL CAMERA`.
For ART 1–6 the `(effect, strength)` pairs in `0x052F` were `(2,1280)`,
`(1,2304)`, `(3,1280)`, `(4,1280)`, `(6,1280)` and `(5,2304)` in both
outputs. JPEG `0x0529` agreed; ORF `0x0529` was zero throughout. All
eight ORFs contained the CMIO record. This set did not exercise Cross
Process, RAW Data Edit or the later combined naming hook.

## 7. Decide before build

| # | Decision | Default |
|---|---|---|
| D1 | Names: built-in per slot from #142 (and SD names when #142's loader lands) | yes |
| D2 | ArtFilter tag: keep the slot's filter (E-P1) or write Off (EPM2Mod) | keep (E-P1 parity) |

## 8. Ready-to-build status

All sites V except the ART value -> filter order (I from the E-PM2's identical 100-109 list; camera C2 per slot) and
the core-id cell (I on the E-P3, V on the E-PL3/E-PM2; a wrong cell only disables the name). No U blocks the build.

## Tests, mutation, CRAP of the code in this spec

The bounded `emulator/check_pen.mjs` test runs the original serializer prologue for a reference
and checks the full result against a stock 1.6 SHA-256. It then runs the candidate's jump,
code and table. Only the Picture Mode getter is simulated. Both the example and installed
hook passed 28 full TIFF comparisons: 14 modes on two core IDs. The expected change is confined
to the 32 description bytes on CPU 0. The core ID page has separate backing memory from the
record. This matters after merging the larger E126 memory layout.

`emulator/check_e085.py` requires the named virtual-card replay when it detects the jump,
stub, table or 1.E marker independently. The test uses Live Control, the shutter contacts,
the real settings service and each guest-written JPEG's primary TIFF directory. Image
pixels and ORF output are outside this check.

BODY 1.E passed all nine captures in one boot. Modes 100–105 and 107 wrote the seven
names, including `ORANGE & TEAL`. Diorama (106) and Natural (2) wrote the stock text.
All nine files reported 4032×3024. Changing the expected name failed on every file.
The committed IS replay, 10/10 boot and updater checks and 77/77 live checks passed.
The local image and staged card file had the same SHA-256.

## Combined image review

The [combined image at `8f77c03`](issue-201-e-p3-min-shutter.md#reset-prefix-and-exif-review)
added a guard for the exact 32-byte Olympus description. BODY 1.E keeps
its original 99-byte code. Both versions ask for the **current** Picture
Mode (`0x9481`) and write the name into the **source** record. Passing a
test with the same mode in the getter and the record does not prove that
the right name survives bracketing or a second output from that record.

On E085, `0x6E8E2D44` chooses a bracket entry, resolves Custom (6) from
the following byte and writes the mode at +14947 and variant at +15596.
RAW Data Edit reads `0x9481` at `0x6EB5B8AB` and resolves Custom through
`0x9D11`. It can then reset ART to Natural and clear the variant at
`0x6EB5BB15..46`. The serialiser has two still callers (`0x6E8E4DF2`
and `0x6E8EA1F9`) and an edit caller (`0x6EB5AFF8`).

The E085 constructor distinguishes variants in the full effect pair at
+3540. Modes 100, 102 and 104 use effects 16, 15 and 19 when the variant
is not 1. Mode 105 uses 17 for variant 2 and 18 for other non-first
variants. For RAW, the preparation routine clears the first pair at
+3398. Check the recorded mode, variant and full pair before naming a
RAW output. The [prepared output replay](../../emulator/e085/exif-output.mjs)
follows both pairs into the CameraSettings directory. It exercises
the first variant and matching settings only.

An output-only trial uses `0x6E8D8007`, immediately after the serialiser
copies 623 words from the record. At this point `a2 - 1044` addresses
the output description. The next loop needs `d2 = 1`. Compare the full
output and the record against a native run: the serialiser writes layout
fields back to its input even without a name hook. This trial was not
part of `8f77c03`.

In the packed hook trial the bracket selector resolved Custom to 104
(TRI-X 400), while the test getter returned 100. Both the input and the
output then contained `LEICA M`. The output-only trial passed 72 RAW
Data Edit selection cases and 18 bracket cases, including Custom and
reset to Natural. Another 144 serialisations reused the same record
within each sequence, retaining the original or owner description in
the input. These tests execute the selection and serialisation routines,
not the complete RAW Data Edit user interface.

### Recorded mode hook

The revised 2.7 spec restores the original five-byte prologue and
installs `output.S` at the post-copy site. On CPU 0 it checks all 32
bytes of the **output** against the original template, including nine
spaces and a NUL. It uses +14947 for the recorded mode, and +15596
only for the four modes with variants. For RAW it requires `0x0529`
to be clear and checks **both** words of `0x052F` against the recorded
mode. A mismatched RAW effect leaves the native text. Diorama has an
empty name row. Both formats keep the native text for an alternate
variant, owner description or a call on CPU 1.

`recorded-name.mjs` runs the bracket and edit selection code, then
compares the installed output and source record with native serialisation
of the same input. The card replay checks each ORF and JPEG separately,
including the earlier files after every shutter release. See the
[combined build and commands](issue-201-e-p3-min-shutter.md#builds-reproduce-and-rebuild).

The packed `15818364…` hook passed 18 bracket and 72 RAW Data Edit
selections. The JPEG constructor check now verifies that both effect
pairs were rebuilt. The selection and output checks caught 33/33
mutations and the name-site checks caught 14/14. The installed hook
trial caught 227/228 byte changes. The survivor at `0x6E87A758` is
equivalent for execution: the unconditional jump at `0x6E87A753`
skips that padding byte and the name route returns at `0x6E87A759`.
The separate installed-code digest covers the padding too.
The paired-file and RAW descriptor checks caught 57/57 mutations,
including altered dimensions, earlier-file hashes and strip bounds.

## Builds: reproduce and rebuild

| Build | Build spec | sha256 | Pinned | State |
|---|---|---|---|---|
| `e-p3-v27-exif`, BODY 1.E | `builds/e-p3-v27-exif.json` | `4af4a69745a3f3af64d63967a91bba674905bb353004ebb638db1d42200df59c` | no | built, emulator passed; metadata only |
| Combined BODY 2.7 | `builds/e-p3-v27.json` | `15818364612284a2136d85222a24190acfde8838e0779fabbe89f1c5042c2790` | yes | built, recorded mode hook, [combined staging passed](issue-175-e-p3-emulator-parity.md#cold-boot-comparison-2026-12-28), emulator only |

For 2.7 use the [combined toolchain, base and checks](issue-201-e-p3-min-shutter.md#builds-reproduce-and-rebuild).
The builder links `output.S` and checks both sections before routing the name lookup.

```sh
python3 -I tools/fetch.py e-p3
python3 -I "research_notes/E-P3 live view/build_v27.py" builds/e-p3-v27.json
python3 -I tools/make.py builds/e-p3-v27.json
```

For BODY 1.E, from the repository root with the om-emu submodule and `build/node/bin/node`:

```sh
python3 -I tools/fetch.py e-p3
python3 -I tools/make.py builds/e-p3-v27-exif.json
```

Regeneration requires `build/toolchain/bin/mn10300-elf-gcc` and `builds/e-p3-v27-ibis.json`.
The builder verifies stock, the base spec, the linked stub, disjoint edit ranges and the
repacked image. The tests decode the two jump targets independently.

```sh
python3 -I "research_notes/E-P3 film name EXIF/build_desc.py" build/rebuild-desc.json
cmp build/rebuild-desc.json builds/e-p3-v27-exif.json
python3 -I "research_notes/E-P3 film name EXIF/test_desc.py"
```
