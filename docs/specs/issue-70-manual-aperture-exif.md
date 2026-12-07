# Spec: issue #70 (ML-04) manual aperture in EXIF, build `e-p1-v26-lensfno`

Issue: https://github.com/Ilia/pen-ep-mods/issues/70 (ML-04). Builds on #67 (profile storage, `lens_find`, the one EXIF stub). Siblings: #68 lens name, #69 focal length, #71 quick selection on Fn.
Written 2026-12-08 from static research. Nothing here is built or camera-tested. Labels: **V** read from the stock bytes (address given) or from a camera-passed / Opus-verified note (cited), **I** inferred, **U** needs a camera measurement or an owner choice.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Stock = `firmware/OLY_E_068_1402_0000_0000.BIN`. "Decide before build" items (section 8) are open choices, not guesses.

## 0. Verdict

**Feasible, effort S on top of #67** (M if #67 is not built yet: this spec needs its table, `lens_find` and the serialiser stub). The write is one rational (FNumber, ctx+2264) in the **first** serialised region, the one FL-08 already proved on a camera. No new hook, no new setting, no new free space: the code is about 64 B inside #67's claimed range.

**How the user sets the aperture** (the question of the issue): v1 = **bound to the selected profile**, from the APERTURE field of `LENS/LENSES.TXT` (#67 section 3.2). One profile is one lens at one stop; an empty APERTURE field means "unknown" and the stock EXIF is kept. A per-shot change without editing the file needs either more profile lines (one per stop, picked with #71's Fn picker) or a camera facility I could not prove statically (the stock A-mode dial with a no-contact lens, measurement M3). No stock numeric setting is spare for a second axis (#17 D2, #49/#50, #67 D1). Section 3.3 lists the options.

## 1. Goal and acceptance (from the issue, ML-04)

Optionally record a user-entered manual aperture as capture metadata only. No physical aperture control. Use real electronic data first. Feature off, no profile, no value = stock behaviour. No new persistent setting unless necessary.

| Id | Criterion | Pass if |
|---|---|---|
| AT1 | Enter representative f-numbers, inspect EXIF, clear the value, check "unknown"; electronic aperture and exposure unaffected; no physical aperture change | Profiles with APERTURE 2, 2.8, 3.5, 5.6, 8 give FNumber 2.0, 2.8, 3.5, 5.6, 8.0 in JPEG and ORF; empty APERTURE gives the stock value of M2; an electronic lens keeps its own FNumber; shutter and ISO equal a v25 shot of the same scene (within 1/3 EV) |
| AT2 | Negative and fallback | APERTURE 0.5 / 100 / `abc` / `2,8` rejects the whole line (#67 rules); no file, empty file, card removed: stock EXIF; no other tag changes; no hang |
| AT3 | Regression | `docs/camera-checklist.md` rows 1-13; peaking; SD looks; Fn PICTURE MODE (v25); FL-08 name if merged; `tools/photo_check.py` 0 errors |
| AT4 | Evidence | sha256 of stock and build, exiftool output per case, `research_notes/E-P1 manual lens profiles/README.md`, `bodies/e-p1/NOTES.md` test log |

Non-goals: aperture control, ApertureValue 0x9202 (no such entry in the template, see 2.2), lens max-aperture fields (they describe the lens, not the shot), a new menu row, a new persistent setting, movie.

## 2. Facts (reuse, do not re-derive)

### 2.1 Where the aperture is written in stock

| Fact | Where | Label |
|---|---|---|
| FNumber = tag 0x829D, RATIONAL, 8 B, record **ctx+2264 (TIFF 0x8D8)**: u32 numerator at +2264, u32 denominator at +2268. Template entry `{0x829D, 5, 8, 0x8D8}` | entry 0x6F5A7438 | V |
| The entry occurs in all 5 IFD lists (JPEG types 0 and 1, ORF type 2): pointers at 0x6F5A896C, 0x6F5A89E8, 0x6F5A8F80, 0x6F5A8FEC, 0x6F5A9500 | scan of block 0 | V |
| Template default per shot: `{0, 10}` (numerator 0, denominator 10), refilled by 0x6F567136 from the template built at 0x6F56785A (writes at 0x6F567986-0x6F56798D: `mov 10,d3; add 2264,a0; mov d0,(a0); mov d3,(4,a0)`) | 0x6F567136, 0x6F567988 | V |
| Stock fills FNumber in the **maker-note filler 0x6F569186** (thunk 0x6F567149, called at the end of the shot-context builders: 0x6F218F72 seg A, 0x6F53838A, 0x6F552C1E, 0x6F553440 seg B). At 0x6F569F27-0x6F569F50 it passes `a0 = ctx+2264`, the old numerator, ctx[28312] and ctx[28314] (settings 0xC10A and 0xC36A) and a step size (256 / 128 / other) to `0x6F1BC0C0`, which rounds to a stop table and writes `{n, 10}` (0x6F1BC10A: `mov d1,(a2); mov 10,d0; mov d0,(4,a2)`) | disassembled | V code, I meaning ("quantise Av to a stop") |
| What the stock filler yields with **no electronic lens** (0, a default, or a leftover) | - | **U** (measurement M2) |
| The serialiser copies ctx[0..2364) into the TIFF (0x6F5675E5-0x6F56761D), so ctx+2264 is in the **first region**, which FL-08 proved on a camera (ImageDescription at ctx+1384). Unlike LensModel (ctx+2564, second region, not yet proven) this needs no new proof of the copy | #67 section 2.3, FL-08 README | V |
| Order: the filler runs in the shot-context builder; the serialiser is called after it (FL-08 relies on the same order for ctx[28216]) | | I (V after C2) |
| Only reader of ctx+2264 other than the filler and the serialiser: the tag getter 0x6F350A3F (`cmp 33437,d2` at 0x6F350A05 -> `add 2264,a0`), a playback / metadata API | 0x6F350A05 | V |

### 2.2 What does not exist

| Fact | Label |
|---|---|
| No ApertureValue 0x9202 and no ShutterSpeedValue in the template (tags present: 0x829A, 0x829D, 0x9204 at 0x8B8, 0x9205 at 0x8C0, 0x9207-0x9209, 0x920A). ExifTool and Lightroom derive "Aperture" from FNumber, so nothing is lost | V (scan 0x6F5A733C-0x6F5A7774) |
| No Olympus maker-note field holds the **shot** aperture. The Equipment IFD has only lens capabilities: 0x205 MaxApertureAtMinFocal (ctx+2600), 0x206 MaxApertureAtMaxFocal (+2602), 0x20A MaxApertureAtCurrentFocal (+2610), written by the lens fill 0x6F1D9B95 from the lens record (0x6F1D9C80, 0x6F1D9C8B, 0x6F1D9C92-0x6F1D9C99). Stored as APEX x 256 (ExifTool decodes 2^(v/512)) | V (table 0x6F5A76FC-0x6F5A7738, code), I (units) |
| With no electronic lens the lens fill returns early (`cmp 0,a0` at 0x6F1D9BB0, `bne` at 0x6F1D9BB2 not taken) and writes only MaxApertureValue ctx+2240 = {0, 256} and ctx+9344. So stock EXIF of a manual-lens shot has **MaxApertureValue 0 (F1.0)**, a stock quirk, not touched here | V code, I (what a viewer shows) |

### 2.3 Shared from #67 (do not re-derive)

Lens present = u16 0x601E754E != 0. `lens_find()` at 0x6F338020 returns the profile (0xAF alias) or 0; profile = `{u16 key, u16 focal, u16 f100, u16 dist, char name[32]}`; `f100` = aperture x 100, 0 = unknown, range 70-9999. The stub hooks 0x6F567151 (offset 0x3D5D31, `430c2c4949` -> `dcaf0fddff`, jmp 0x6F338100), chained with FL-08's stub if both are built.

## 3. Design

### 3.1 Behaviour

In the shared EXIF stub, after the electronic-lens test and `lens_find`:

1. If `u16 0x601E754E != 0` (electronic lens): do nothing (stock FNumber stays).
2. `p = lens_find()`; if `p == 0` or `p->f100 == 0`: do nothing.
3. `t = (p->f100 + 5) / 10` (tenths of a stop, rounded half up); write `u32 ctx[2264] = t`, `u32 ctx[2268] = 10`. Nothing else. 70 -> 7/10, 185 -> 19/10, 350 -> 35/10, 9999 -> 1000/10.

Why tenths and den 10: it is the stock format (V, 0x6F567988, 0x6F1BC10A), so every consumer, including the camera's own playback getter, sees what it sees today. #67 section 3.4 says `{f100, 100}`: both decode to the same value in ExifTool; this spec changes the contract to den 10 (decision D2).

**Gate:** lens absent only. It must **not** require "ctx FNumber numerator == 0" (as #67 D6 does for focal length): the stock filler may leave a non-zero junk value for a no-contact lens (U, M2), and the gate would then skip the write.

### 3.2 Data format

No new data. `f100` already exists in the #67 table (0xAF339500, profile +4). Output: two u32 at ctx+2264 / +2268 in the shot context (the serialiser's `a0`), nowhere else.

### 3.3 How the user sets the aperture (options)

| Option | What the user does | Cost | Verdict |
|---|---|---|---|
| **A (v1, recommended): value in the profile** | Edit `LENS/LENSES.TXT`: `HELIOS 44-2,58,2` (aperture 2), or write the same lens several times with different APERTURE and explicit keys: `HELIOS F2,58,2,55`, `HELIOS F4,58,4,56`; pick the line with the IS FOCAL LENGTH key (#67) or the Fn picker (#71) | none beyond #67; raise #67's 8 lines to 16 (D4) so one lens can have 4-5 stops | Works for fixed-aperture lenses (mirror lenses f/8, f/6.3), "always wide open" users and any user who accepts one profile per stop |
| B: stock A-mode dial with the adapter | Turn the dial; the stock filler (2.1) already writes the dialled F number if the camera lets Av change without a lens | none | **U**: needs M3 (does the screen show F-- or a value, does the dial change it, does the EXIF follow). If yes, the feature is partly stock and #70 only has to fill the gaps |
| C: our own aperture memo on the dial | Intercept the dial events in live view (0x6F3BE84C-0x6F3BE87F, mode A) and keep an own value; needs an on-screen readout (s0 overlay, #49) | M-L, clashes with stock dial handling | Not v1 |
| D: Fn picker for the stop (#71) | Fn cycles lens, a second step cycles stop | belongs to #71 | Later |
| E: new menu row | none spare (no free setting id, no free element id) | rejected | - |

### 3.4 Patch sites

Base `builds/e-p1-v26-lens.json` (the #67 build, 197 ops), new spec `builds/e-p1-v26-lensfno.json`. **Only op 4 (the `.text` op at 0x6F338000) changes**: relinked `lens.c` with the new block below. Ops 1-3, 5, 6 are the #67 rows, verbatim. If #67 and #70 ship in one build, this is one builder with a compile flag.

| # | Address | Block-0 offset | Stock -> new | Size / budget | Label |
|---|---|---|---|---|---|
| 1 | 0x6F338000-0x6F338FFF `.text` (#67 row 4) | 0x1A6BE0 | `lens_exif` + `exif_fno()` (new, about 64 B at -Os), 0xFF -> code | **256 B sub-budget** of #67's 4,096 B (#67 about 2 KB, #68 and #69 about 150 B each) | I |
| 2 | 0x6F567151 hook (#67 row 3) | 0x3D5D31 | `430c2c4949` -> `dcaf0fddff` | 5 B, unchanged | V |
| 3 | 0x6F52FB4E, 0x6F1B1A00 | 0x39E72E, 0x205E0 | #67 rows 2 and 1, unchanged | - | V |

New code (C, sketch; the real source is `research_notes/E-P1 manual lens profiles/src/lens.c`):

```c
static void exif_fno(uint8_t *ctx, const struct prof *p) {
    if (p->f100) {
        ((volatile uint32_t *)(ctx + 2264))[0] = (p->f100 + 5u) / 10u;
        ((volatile uint32_t *)(ctx + 2264))[1] = 10;
    }
}
```
Called from `lens_exif` when `*(u16*)0x601E754E == 0` and `lens_find() != 0`, independent of the #68 / #69 gates.

**Free space:** no new claim. 0x6F338000-0x6F3397FF is #67's (0xFF in stock, no reference points in, no `builds/*.json` touches it; 2026-12-08, `git pull`). Row to add to `docs/specs/README.md`: "0x6F338000-0x6F3380FF sub-budget of #67's range, 256 B for #70 (the linker places it)".

## 4. Builder and tests

1. `build_lens.py` (the #67 builder): flag `--fno` (or the `e-p1-v26-lensfno` spec name) compiles `lens.c` with `-DLENS_FNO=1`; asserts op 4 length <= 4,096 B and the claimed range stays 0xFF in stock; output `builds/e-p1-v26-lensfno.json`. No pin until the camera passes.
2. Host reference `tools/lens_profiles.py`: `tenths(f100)` = `(f100 + 5) // 10`; the C result is compared byte for byte for every f100 in 70-9999 (all 9,930 values, cheap).
3. Simulator cases (the #67 rig): f100 = 0 writes nothing; 70, 74, 75, 185, 350, 560, 800, 9999 give 7, 7, 8, 19, 35, 56, 80, 1000 with den 10; lens present (0x601E754E != 0) writes nothing; no profile writes nothing; writes only ctx+2264..2271 (canaries at 2256..2263 and 2272..2279, including the FocalLength record at 2256 that #69 writes); d2/d3/a2/a3/sp preserved; the hooked bytes replayed; the stock numerator being non-zero does not block the write.
4. Serialiser test (extend `emu_serialiser.mjs`, FL-08 / #67): ctx+2264 = {35, 10} gives a FNumber entry of 35/10 in the TIFF for types 0, 1 and 2; whole-output diff against stock only inside the 8 B at TIFF base + 2264 (V gate for 2.1).
5. Mutation: `tools/lens_profiles.py` and the builder with `mutmut` (target >= 90 %); the C block with the throwaway text mutator of s0 (operators, the `+ 5`, `/ 10`, `10`, the offsets 2264 / 2268, the lens-present compare, the `f100` test) against the simulator cases. Expected survivors: none; any is a missing test or an equivalent mutant stated with the reason. The `+ 5` mutants (`+4`, `+6`) die on f100 = 74 / 75 / 185.
6. CRAP (threshold 30): `exif_fno` complexity 2; `lens_exif` stays <= 10 (it gained one call). Report per function from the simulator coverage.
7. `python3 -I tools/make.py builds/e-p1-v26-lensfno.json` must differ from `e-p1-v26-lens` only in the op-4 bytes.

## 5. Camera test checklist (owner)

Set up: English, RAW+JPEG, empty card, manual lens on an adapter, exiftool, `tools/photo_check.py` (see `docs/camera-checklist.md`).

| # | Do | Pass if |
|---|---|---|
| **M2** (stock or v25, shared with #67) | Shoot 3 manual-lens JPEG+ORF in A and in M. `exiftool -a -G1 -s -FNumber -ApertureValue -MaxApertureValue -ExposureProgram -ExposureTime -ISO -LensType -MaxApertureAtMinFocal` | The stock FNumber (0, a default, a leftover), MaxApertureValue and the others are written down. Decides gate 3.1 |
| **M3** (stock or v25) | A mode with the adapter: read the aperture on the screen, turn the dial and the back dial in A and M, shoot at each | Written down: F-- or a number, whether it changes, whether EXIF FNumber follows. If it follows, option B of 3.3 is the stock answer |
| C0 | Flash `e-p1-v26-lensfno`, MENU > Setup > FIRMWARE | BODY 2.6 |
| C1 | No `LENS/` folder, shoot as M2 | EXIF identical to M2 |
| C2 | `LENSES.TXT` with 5 lines, APERTURE 2, 2.8, 3.5, 5.6, 8 (keys 24, 35, 50, 85, 135); select each key (IS FOCAL LENGTH or Fn), shoot JPEG+ORF | FNumber 2.0, 2.8, 3.5, 5.6, 8.0 in both files; a wrong order (maker-note filler after the stub) would show the M2 value: fail |
| C3 | Same scene and light at the same lens ring position in v25 and in the build | ExposureTime and ISO equal within 1/3 EV (the metadata does not touch exposure) |
| C4 | One line with empty APERTURE, then `0.5`, `100`, `f2`, `2,8` | Empty: the M2 value; rejected lines never appear |
| C5 | Edit the file (change a stop), power-cycle, shoot | New value; old value gone |
| C6 | Electronic lens fitted, key of a profile set | FNumber, MaxApertureValue, LensModel are the lens's own; remove the lens: the profile value returns |
| C7 | In-camera RAW redevelopment (ART filter on a stored ORF): change the profile to another aperture first | The new JPEG keeps the **original** FNumber of the ORF; if it gets the current profile's value, add a caller gate (D7) |
| C8 | `exiftool -a -G1 -s` of 10 files against M2 | No other tag differs (FocalLength, LensModel are #68 / #69's and may differ only if those are built) |
| C9 | `tools/photo_check.py` on the card | 0 errors, ORF opens |
| C10 | `docs/camera-checklist.md` rows 1-13 | All pass |
| C11 | Hold OK at power-on with v25 alone in `DCOLYMP` | Updater runs |

## 6. Regression list

Rows 1-13 of `docs/camera-checklist.md`; ART slots in all of P/A/S/M; burst guard; SD look loader and names; peaking; Fn PICTURE MODE (v25); FL-08 ImageDescription (if chained); the #68 / #69 fields (if built); playback of a manual-lens photo and zoom; RAW+JPEG decode (`photo_check.py`).

## 7. Cross-spec clashes (add to `docs/specs/README.md`)

1. **Free space:** none new. Sub-budget of #67's 0x6F338000-0x6F338FFF: 256 B for #70.
2. **Serialiser stub:** one stub for #67-#70 (and FL-08 chained). The #70 write is independent of the #68 / #69 gates: the stub must test "lens absent" for the aperture and "lens absent and focal numerator 0" for the focal length, not one common gate.
3. **#67 contract change:** FNumber `{f100, 100}` becomes `{(f100 + 5) / 10, 10}` (D2). #67 section 3.4 and #69 must use the same text.
4. **#67 line count:** raise from 8 to 16 if option A with one line per stop is wanted (D4). RAM check: header 16 B + 16 x 40 B = 656 B <= 768 B (0xAF339500-0xAF3397FF); the 1,024 B boot buffer holds about 16 short lines.
5. **#117** (ring as aperture) is for electronic lenses and writes nothing to EXIF; no clash.
6. Element ids, settings, Fn values: none used.

## 8. Decide before build

| # | Decision | Options and what decides it |
|---|---|---|
| D1 | How the user enters the aperture | A (profile field, v1) unless M3 shows B. C and D are later work |
| D2 | Denominator | 10 (stock, recommended) or 100 (#67's text) |
| D3 | Gate | Lens absent only (recommended). Decided by M2 |
| D4 | Max profile lines | 8 (#67) or 16 (RAM fits, 656 B of 768 B) |
| D5 | Label "estimated" (issue text) | Rely on #68's LensModel name. Optional: a short marker in UserComment 0x9286 (ctx+2056, 125 B), not studied (U whether stock uses it) |
| D6 | MaxApertureValue 0x9205 (ctx+2240, stock {0,256} = F1.0 for manual lenses) and Equipment 0x205 / 0x206 / 0x20A | Leave stock (they describe the lens). A later "MAXAP" profile field could fill them |
| D7 | In-camera RAW redevelopment and the other serialiser callers (0x6F57247D, 0x6F575C2C) | Decided by C7. If the current profile leaks into old files, gate on the caller (the return address in the stack frame) |
| D8 | ApertureValue 0x9202 | Not added (needs a template entry and 5 IFD list rewrites: L); viewers derive it from FNumber |

## 9. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| The maker-note filler runs after the serialiser in some path | our value overwritten by the stock one | I; C2 decides |
| Stock FNumber for a no-contact lens is junk and a viewer shows it when we skip (empty field) | none worse than stock | U (M2) |
| Wrong value in a re-serialised old file | wrong FNumber in a redeveloped JPEG | U (C7) |
| A bad write offset | corrupt neighbour (focal length record at 2256) | I; canary tests, 8 B write |
| User entered a wrong stop | wrong metadata, nothing else | by design |

Rollback: hold OK at power-on with v25 (or stock) alone in `DCOLYMP`. The hooks (0x6F52FB4E, 0x6F567151) are in segment B, after the card-update decision (V, s0 and FL-08 notes). No setting is written by this build, so nothing needs resetting before flashing other firmware.

## 10. Effort

**S** after #67 (about 15 lines of C, one test file, one flag in the builder). The camera work is M2 and M3 first (no flashing, 15 minutes), then C0-C11.
