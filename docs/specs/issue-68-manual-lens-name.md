# Spec: issue #68 (ML-02) manual lens name in EXIF, build `e-p1-v26-lensname`

Issue: https://github.com/Ilia/pen-ep-mods/issues/68 (ML-02). Written 2026-12-08 from static research plus two emulator runs. Nothing here is camera-tested.
Labels: **V** read from the stock bytes (address given), from a cited verified note, or from a run of the real code in the emulator or simulator named; **I** inferred; **U** needs a camera measurement or an owner choice.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Stock = `firmware/OLY_E_068_1402_0000_0000.BIN`. "Decide before build" items (section 8) are open choices, not guesses.
Depends on #67 (`docs/specs/issue-67-manual-lens-profiles.md`: profile table, `lens_find` at 0x6F338020). Siblings: #69 focal length, #70 aperture (`issue-70-manual-aperture-exif.md`). **One stub serves all three** (section 3.4).

## 0. Verdict

**Feasible, effort S** on top of #67 (62 bytes of code, one 4-byte hook op). The name goes into the Olympus maker-note **Equipment LensModel** (tag 0x203, ASCII[32] at ctx+2564), a field the stock serialiser already writes for JPEG and ORF (V, emulated: section 2.4). The standard **Exif LensModel 0xA434 does not exist** in the stock tables; adding it is **optional tier 2** (7 data ops, no new layout), and costs one stock tag (FlashpixVersion).
Two findings change #67 and #70 (section 7): (1) their lens-present address 0x601E7E4E is wrong, the bytes say **0x601E754E**; (2) a better hook exists than the shared serialiser entry: the call at **0x6F218F72**, which runs only for real shots, after the stock fills FNumber, and does not touch FL-08's hook.

## 1. Goal and acceptance (issue ML-02)

Write the selected manual lens name into lens metadata on still capture when no electronic lens identity is available. Preserve electronic lens tags, encoding and maker notes. Disabled / unavailable / invalid = stock. No new persistent setting.

| Id | Criterion | Pass if |
|---|---|---|
| AT1 | No-contact lens, two profiles, then an electronic lens | `exiftool` reports the right name for each profile in JPEG and ORF, no truncation, no other tag changed against the stock baseline (M2); the electronic lens keeps its own name; no profile = LensModel as M2 ("unknown stays unset") |
| AT2 | Negative / fallback | no file, empty profile, card removed, name of 1 and 31 chars: no hang, no partial write, no other setting changed; feature absent (stock file) = stock behaviour |
| AT3 | Regression | `docs/camera-checklist.md` rows 1-13; FL-08 name if merged; `tools/photo_check.py` 0 errors |
| AT4 | Evidence | sha256 of stock and build, exiftool output per case in `research_notes/E-P1 manual lens EXIF/README.md` and `bodies/e-p1/NOTES.md` |

Non-goals: LensType / LensSerialNumber / any Equipment capability field, FocalLength (#69), FNumber (#70), movie, a new menu row.

## 2. Facts (reuse, do not re-derive)

### 2.1 How a shot's EXIF context is built (all V, disassembled)

| Step | Address | Fact |
|---|---|---|
| Template refill | 0x6F567136 (called 0x6F218016, 0x6F553064) | copies the 28,640 B template into the per-shot ctx; FocalLength ctx+2256 = {0,10}, FNumber ctx+2264 = {0,10}, MaxApertureValue ctx+2240 = {n,100} (builder 0x6F56795F-0x6F5679A4) |
| F1 | 0x6F21800F (`[d3,a2,a3],16`, 4 callers 0x6F213685, 0x6F2146F3, 0x6F215B90, 0x6F215CB0) | gets the ctx slot (`0x6F2154A3(id)`), refills, copies settings |
| S2 | 0x6F21883A (`[d2,d3,a2,a3],36`, from handler 0x6F217AFA) | ends with `call 0x6F1D9B95,[d2,d3,a2,a3],40` at **0x6F218E78**, the **only caller** of the lens fill |
| Lens fill | 0x6F1D9B95 | if `0x6F1CF5C9(0)` is 0 (no lens) it writes only ctx+2240 = {0,256} and ctx+9344, then returns (0x6F1D9BA6-0x6F1D9BD0). Else: FocalLength ctx+2256 = {mm,1}, LensType ctx+2526 (6 B), serial ctx+2532 (32 B), **LensModel ctx+2564 (32 B, via 0x6F1D9756)**, Equipment values ctx+2596..2626 |
| **F2** | **0x6F218E82** (`[d2,d3,a2,a3],20`, sole caller: handler 0x6F217B03) | fills more ctx, then at **0x6F218F71-0x6F218F78** `mov a2,a0` / `call 0x6F567149,[],4` (7 B `dd d7 e1 34 00 00 04`) and at 0x6F218F79 `ret [d2,d3,a2,a3],20`. Nothing reads d2, d3, a2, a3 after the call |
| Thunk | 0x6F567149 (`cd 3d 20 f0 80 df 00 04`) | `call 0x6F569186,[d2,d3,a2,a3],128` (maker-note filler: **computes FNumber**, ArtFilter, ...) then `ret [],4`. 4 callers: 0x6F218F72 (F2), 0x6F53838A and 0x6F552C1E (template-only ctx with den 10 / 100), 0x6F553440 (seg B, ctx built from settings, no lens fill) |
| Serialiser | 0x6F567151 (FL-08's hook, 4 callers 0x6F538315, 0x6F552908, 0x6F57247D, 0x6F575C2C) | runs after all of the above; JPEG types 0/1, ORF type 2 |
| I | | handlers 0x6F217AF1 / AFA / B03 run in that order per shot (F1 -> S2 -> F2): adjacent entries of one dispatcher. Seg B and the template-only ctx look like non-capture paths (re-encode of a stored file): **U** |

So the F2 call is: after the lens fill (S2), after the stock FNumber (thunk), before the serialiser, and reached only by the capture pipeline.

### 2.2 No electronic lens

| Fact | Label |
|---|---|
| Lens present = u16 at **0x601E754E** (+2 per lens index), read by `0x6F1CDCED` (bytes `fc dc 4e 75 1e 60` = imm32 0x601E754E at 0x6F1CDCEF; `0x6F1CF5C9(0)` returns the record only when it is non-zero). **#67 and #70 write 0x601E7E4E: that is a typo (0x900 higher)** | V |
| With a no-contact lens the stock ctx keeps: FocalLength {0,10}, LensType zeros, LensModel the template's (zeros expected), MaxApertureValue {0,256} | V code, **U** values (measurement M2) |
| Whether a dumb adapter leaves 0x601E754E at 0 | **U** (M2: LensType / FocalLength zero in the stock file proves it) |

### 2.3 Tag rows and lists (V, table scan 0x6F5A7330-0x6F5A778C, 12-byte rows `{u16 tag, u16 type, u32 size, u32 ctx offset}`)

| Row | Address | Content |
|---|---|---|
| Olympus Equipment LensModel | 0x6F5A76E4 | `{0x203, ASCII, 32, 0xA04}`; in the 3 Equipment lists (pointers 0x6F5A8AC0, 0x6F5A90A0, 0x6F5A95B4), so JPEG types 0/1 and ORF type 2 all carry it |
| Exif LensModel 0xA434 | none | no row in the table |
| FlashpixVersion | 0x6F5A74EC | `{0xA000, UNDEF, 4, 0x7F1}`; referenced only by the 5 Exif lists (pointers 0x6F5A89A8, 0x6F5A8A24, 0x6F5A8FB8, 0x6F5A9024, 0x6F5A9538) |
| The 5 Exif lists (pointer arrays, sorted by tag) | 0x6F5A8968 (31), 0x6F5A89E4 (32, with 0xA500), 0x6F5A8F7C (27), 0x6F5A8FE8 (28, with 0xA500), 0x6F5A94FC (28, ORF) | counts are immediates in the serialiser (31, 32, 27, 28, 28): **a tag cannot be added, only swapped** |

### 2.4 The serialiser output (V: real 0x6F567151 run in the emulator, `emu_lens.mjs`, 10/10 cases)

| Fact | Value |
|---|---|
| Region 1 = ctx[0..2364) lands at TIFF +692 (type 0), +668 (type 1), +644 (type 2); region 2 = ctx[2368..) lands at TIFF 6392 / 6368 / 7508 (`d3` = 6392 and 6368 read at 0x6F5671EC and 0x6F567378; type 2 from the run) | V |
| ctx+2564 (LensModel) therefore sits at TIFF 6588 / 6564 / 7704 and the Equipment value is MN-relative = ctx offset + 968 (3532 for types 0/1, 4696 for ORF) | V (emulated) |
| Stock 0x6F567151 already writes Equipment 0x203 = ctx+2564 for JPEG types 0, 1 and ORF type 2, with ctx[28234] 0 or 1, for a 12 and a 31 character name (10/10, stock block 0). **This proves #67's "second region" for the three types** | V (emulated; negative control: stock without the name fails) |
| An Exif-IFD row with the offset 0xA04 would point at TIFF ctx+2564+692 = 3256, which is junk. A row for the same bytes needs the offset **5896** (TIFF 6588 - 692, also 6564 - 668) for types 0 and 1 and **7060** (7704 - 644) for ORF | V (emulated) |

## 3. Design

### 3.1 Behaviour (tier 1)

At the F2 call, after the stock thunk returned:
1. `u16 0x601E754E != 0` (electronic lens): leave everything.
2. `u32 ctx[2256] != 0` (the lens fill wrote a focal length): leave everything.
3. `p = lens_find()` (#67, 0x6F338020; returns the profile or 0; keeps d2, d3, a2, a3): `p == 0`: leave everything.
4. Copy the 32 bytes at `p + 8` (ASCII, 1-31 printable chars, NUL padded: guaranteed by the #67 loader) to ctx+2564; force ctx+2595 = 0 whatever the table holds.
Nothing else is written. #69 adds `ctx[2256] = {focal,1}`, #70 `ctx[2264] = {(f100+5)/10, 10}` in the same function, each with its own gate (#70 section 7 item 2: the aperture must not need gate 2).

### 3.2 Why this hook, not the serialiser entry (decision D1)

| | F2 call 0x6F218F72 (recommended) | serialiser 0x6F567151 (as #67 / #70 text) |
|---|---|---|
| Patch | 4 bytes (rel32 of one `call`) | 5 bytes, **already FL-08's**: chain through FL-08's stub |
| Runs for | real shots only (V: sole caller of F2 is the capture handler) | also the template-only and seg-B callers, i.e. possibly re-encodes of stored photos (I): the current profile could be written into an old file (#70 D7 / C7) |
| Order vs FNumber | after the thunk by construction (V) | after (I) |
| Reach | one pipeline stage per shot; **U** whether every shot type (burst, self-timer, RAW+JPEG, ART) reaches F2 (C-tests below) | every file |
| Fallback | if a shot type misses F2: use the serialiser chain, with the gate "ctx[2244] == 256" (only the lens-fill path writes den 256; V 0x6F1D9BBB, 0x6F1D9C09) | - |

### 3.3 Tier 2: standard Exif LensModel 0xA434 (optional, decision D2)

Reuse the FlashpixVersion slot (no stock code reads it: V, only the 5 lists point at it): turn row 0x6F5A74EC into `{0xA434, ASCII, 32, 5896}` (JPEG types 0/1), add an ORF row `{0xA434, ASCII, 32, 7060}` at 0x6F33E1F0, and re-sort the 5 pointer arrays so the tags stay ascending (the new row goes after 0xA40A, before 0xA500). V (emulated, 10/10): the real serialiser then writes Exif 0xA434 = the name for types 0, 1, 2, FlashpixVersion is gone, the Exif IFD stays ascending, counts unchanged. Costs: FlashpixVersion (EXIF 2.2 "mandatory", not read by common viewers: I); every file gets an A434 field (32 NULs = empty string when there is no lens name; with an electronic lens it carries the lens's own Equipment string: a gain). Wanted if the owner's viewers read Exif:LensModel (macOS Photos / Preview, Windows, Lightroom: U).

### 3.4 One stub for #68 / #69 / #70

All three write ctx fields after the stock fill, behind the same gates. Build them as one function `lens_exif(ctx)` called from the F2 stub (or the serialiser chain, D1). Free space: this spec claims **0x6F33E100-0x6F33E1FF** (256 B): `ml` 0x6F33E100-0x6F33E19F (budget 160 B, room for the #70 write), bring-up stand-ins 0x6F33E1A0-0x6F33E1E7 (section 5), tier-2 ORF row 0x6F33E1F0-0x6F33E1FB. **#69's spec already claims 0x6F33E000-0x6F33E0FF** and hooks the serialiser: no byte overlap, but two stubs for one job (D9). When #67's C code exists, the F2 stub shrinks to `call lens_exif` and the 62 B below is the reference for the #68 part.

## 4. Patch sites (base `builds/e-p1-v25.json`, 193 ops; new spec, never edit an existing one)

| # | Address | Block-0 offset | Stock -> new | Size | Label |
|---|---|---|---|---|---|
| 1 | 0x6F1B1A00 start-up stub | 0x205E0 | v25 op (digit `5`) -> `8036fc8273da36afdd26ed36000004df0004` (digit `6`, as FL-08 / #67) | 18 B | V |
| 2 | **0x6F218F73** (F2 call rel32) | 0x87B53 | `d7e13400` (-> 0x6F567149) -> **`8e511200`** (-> 0x6F33E100). Bytes before / after unchanged: `dd` ... `00 00 04` | 4 B | V (checked with `make.apply`) |
| 3 | 0x6F33E100 `ml` | 0x1ACCE0 | 0xFF x 62 -> `93dd489022000004fcac4e751e60a000c92bfa03d008a000c923dd069fffff0000b000c818200825040af17d85087061505129ffc9fa00fa53230adf0004` (reference sketch, section 9; relink if 0x6F567149 or 0x6F338020 move) | 62 B, budget 160 (to 0x6F33E19F) | V (assembled and linked with `build/toolchain`, `make.apply` + `verify` clean) |
| 4 (tier 2) | 0x6F5A74EC FlashpixVersion row | 0x4160CC | `00a007000400000f1070000` -> `34a402002000000008170000` | 12 B | V (emulated) |
| 5 (tier 2) | 0x6F33E1F0 ORF row | 0x1ACDD0 | 0xFF x 12 -> `34a4020020000000941b0000` | 12 B | V (emulated) |
| 6-10 (tier 2) | 5 pointer arrays, from the former position of 0x6F5A74EC to the array end | 0x417588 (60 B), 0x417604 (64 B), 0x417B98 (48 B), 0x417C04 (52 B), 0x418118 (52 B) | stock = the pointers in stock order (`ec745a6f` first). New = same pointers shifted up one, the swapped row last before 0xA500 (`...a0755a6f ec745a6f [ac755a6f]`); in the ORF array (0x6F5A94FC) the row pointer is **0x6F33E1F0** (`f0e1336f`) instead | 276 B | V (emulated) |

If #67 and #68 ship together: drop op 1's duplicate, keep #67's other ops. In a build with FL-08 nothing chains (different hook). Digit op: one build, one digit.

Checked 2026-12-08 (scratch spec of 202 ops, `tools/make.py` `apply` + `verify`: no failures): rows 2-10 touch no byte of v25, FL-08, s0, ar*, sa* ops; no `builds/*.json` op overlaps 0x6F33E000-0x6F33E3FF; the range is 0xFF in stock (run 0x6F32E3B2-0x6F341FFF); other claims: #67 0x6F338000-0x6F3397FF, #69 0x6F33E000-0x6F33E0FF, #117 0x6F33D000-0x6F33DBFF, FL-08 0x6F33A000+, aspect 0x6F33A100-0x6F33B800, screen aids 0x6F33B800-0x6F33C800: **no overlap**. Add to `docs/specs/README.md`: "0x6F33E100-0x6F33E1FF | #68 (F2 stub, bring-up stand-ins, ORF row)".

## 5. Bring-up without #67 (decision D4)

So that the EXIF path can be tested on a camera before #67's loader exists: a stand-in `lens_find` at 0x6F33E1A0 (`mov 0x6F33E1C0,a0` / `retf [],0`, 9 B) and one fixed profile at 0x6F33E1C0 (`{key 50, focal 50, f100 0, dist 0, name "TEST LENS 50/1.4"}`, 40 B); `ml` calls the stand-in instead of 0x6F338020. Build `e-p1-v26-lensname-fixed`. Shows whether F2 is reached for every shot type, whether the name reaches both files, and the M2 baseline question, with no card file and no selection.

## 6. Tests before the camera

1. **Simulator** (`mn10300-elf-run`, rig as `E-P1 2.6 stage 0/test/run.sh`): real `ml` bytes at 0x6F33E100, fakes at 0x6F567149 (counts, clobbers d0, d1, a0, a1, optionally wipes LensModel[0..2] to prove the order) and 0x6F338020 (returns a chosen pointer, clobbers d0, d1, a1). Cases (all passed in research): name written once after the stock thunk ran once; lens flag 1 or 0x8000: nothing; focal numerator byte 0..3 non-zero: nothing; no profile: nothing; 31-char name; corrupt table without NUL: byte 31 forced 0; empty name = 32 zeros; bytes just outside 0xA04..0xA23 untouched; a profile replaces the template bytes. **12 hand mutants all killed** (flipped branches, 2564 -> 2568, `add 8` -> `add 4`, count 8 -> 7 / 9, 2595 -> 2594, flag address 0x601E754E -> 0x601E7E4E, 2256 -> 2260, dropped thunk call, dropped final NUL).
2. **Serialiser emulator** (`emu_lens.mjs`, pattern of FL-08's `emu_serialiser.mjs`): put a name at ctx+2564, run the real 0x6F567151 for types 0, 1, 2 x ctx[28234] 0, 1 x names of 12 and 31 chars; read Equipment 0x203 (IFD0 -> 0x8769 -> 0x927C -> MN+12 -> 0x2010 -> 0x203, MN-relative); tier 2 also Exif 0xA434, ascending tags, no 0xA000. Result: stock and tier 1 10/10 (Equipment), tier 2 10/10; negative controls fail 0/10 both ways. Copy the script into `research_notes/E-P1 manual lens EXIF/`.
3. **Builder** `build_lensname.py` (pattern `E-P1 film name EXIF/fix.py` and `build_s0.py`): reads `builds/e-p1-v25.json`, asserts every `expect`, adds rows 1-3 (and 4-10 with `--tier2`), asserts the free range is 0xFF in stock and unreferenced, writes `builds/e-p1-v26-lensname.json` (no pin). pytest: op list = v25 + the named ops only; rel32 arithmetic; digit op; tier-2 lists sorted and the same length; every old / new pointer set equal.
4. **Mutation** (rule in CLAUDE.md): `mutmut` on the builder (>= 90 %, every survivor triaged); the 12 hand mutants above (stub). **CRAP**: stub straight-line, 6 branches, covered by the cases: CRAP = complexity ~7 (< 30); builder functions <= 10 each; report numbers.
5. `python3 -I tools/make.py builds/e-p1-v26-lensname.json` differs from stock only at the listed sites.

## 7. Cross-spec items (for `docs/specs/README.md` and #67 / #70)

1. **Wrong address** in #67 (2.2, 3.4, D6), #69 (2.3, 3.2 `.set LENS`) and #70 (2.3, 3.1): lens present is **0x601E754E**, not 0x601E7E4E (bytes at 0x6F1CDCEF).
2. **Hook**: recommend F2 call 0x6F218F72 for `lens_exif` (D1). Then #67's "EXIF stub at 0x6F567151, chained with FL-08" and clash 2 go away, and #70's D7 / C7 (old files relabelled) is answered by construction.
3. **#69** (focal length): same stub, gate "lens absent and ctx[2256] == 0", writes ctx[2256] = {mm, 1} (the lens fill's own format, V 0x6F1D9C37-0x6F1D9C3F).
4. **FL-08**: independent (different hook, ctx+1384). **#117**, **#119**, aspect, screen aids: no overlap.
5. Persistent settings, Fn values, element ids: none used.

## 8. Decide before build

| # | Decision | Options and what decides it |
|---|---|---|
| D1 | Hook site | F2 call (recommended, section 3.2) or the serialiser chain. Decided by C7 (every shot type reaches F2) |
| D2 | Tier 2 (Exif 0xA434) | Owner: which viewers matter (macOS Photos / Preview, Lightroom, Capture One, ExifTool only)? Tier 1 is enough for ExifTool. Tier 2 gives up FlashpixVersion |
| D3 | "Empty" Exif LensModel on photos without a name (tier 2) | accept an empty A434, or leave tier 2 off. Not conditional in tables |
| D4 | Bring-up build without #67 | recommended first camera build (section 5) |
| D5 | Lens-absent gate | flag 0x601E754E == 0 and ctx[2256] == 0 (as written). Settled by M2; if a dumb adapter sets the flag, use the ctx-identity test (LensType 6 B == 0 and LensModel[0] == 0, simulated in research) |
| D6 | LensType (Equipment 0x201) | left zero; viewers that decode lenses from LensType (Lightroom on ORF: U) may say "unknown lens" while LensModel is set |
| D7 | Name charset | whatever #67 validates (printable ASCII, no comma); the stub copies 32 B verbatim |
| D8 | Version digit | 6 as FL-08 / #67 |
| D9 | Two stubs for one job | #69 puts its focal-length stub at the serialiser entry (0x6F33E000, hook 0x3D5D31), this spec at the F2 call (0x6F33E100). They do not overlap and do not chain, so both can be built, but a merged `lens_exif` should be one function behind one hook: move #69 to F2 as well (its gates are the same) |

## 9. Reference sketch (assembles with `build/toolchain/bin/mn10300-elf-as`, 62 B, simulated)

```
# entered by `call ml,[],4` from 0x6F218F72 (rel32 patched), a0 = shot ctx
ml:     mov     a0,a3                   # d2,d3,a2,a3 are dead after the call (0x6F218F79 is F2's own ret [d2,d3,a2,a3],20)
        call    stock_fill,[],4         # = 0x6F567149, the stock thunk (maker-note fill, FNumber)
        movhu   (0x601E754E),d0         # electronic lens attached?
        cmp     0,d0
        bne     done
        mov     (2256,a3),d0            # FocalLength numerator: written by the lens fill only
        cmp     0,d0
        bne     done
        call    lens_find,[],0          # = 0x6F338020 (#67): a0 = profile or 0
        cmp     0,a0
        beq     done
        add     8,a0                    # profile +8 = name[32]
        mov     2564,a1                 # ctx + 0xA04 = Equipment LensModel
        add     a3,a1
        mov     8,d1
cp:     mov     (a0),d0
        mov     d0,(a1)
        inc4    a0
        inc4    a1
        add     -1,d1
        bne     cp
        clr     d0
        movbu   d0,(2595,a3)            # byte 32 is always NUL
done:   ret     [],4
```

## 10. Camera test checklist (owner; flash as always, OK-held updater)

Set up: English, RAW+JPEG, empty card, manual lens on an adapter, `exiftool` on the computer. **Keep the stock M2 files**.

| # | Do | Pass if |
|---|---|---|
| **M2** (stock or v25, shared with #67 / #70) | 3 manual-lens JPEG+ORF. `exiftool -a -G1 -s -LensModel -LensType -LensSerialNumber -FocalLength -FNumber -MaxApertureValue` | Baseline written down. Expected (I): LensModel empty, LensType 0, FocalLength 0. **If FocalLength or LensType are not zero, the lens flag is set for the adapter: use D5's ctx-identity test or stop** |
| C0 | Flash `e-p1-v26-lensname-fixed`, MENU > Setup > FIRMWARE | BODY 2.6 |
| C1 | Shoot as M2 | `Olympus:LensModel` = `TEST LENS 50/1.4` in JPEG and ORF; every other tag of that list equals M2 (FNumber, MaxApertureValue, LensType, serial, ImageDescription) |
| C2 | Shoot in P, A, S, M, ART 1-6, a 3-shot burst, self-timer, RAW+JPEG, a film look in P | **Every** file has the name (this decides D1) |
| C3 | Fit an electronic lens, shoot | LensModel, LensType, FocalLength are the lens's own; remove the lens: the name returns |
| C4 | Play back a photo, then use in-camera RAW Data Edit and JPEG Edit (resize / trim) on a stored shot; change nothing in the profile | Re-encoded file shows the original lens fields of the source or none; **never the test name on an old photo** (when #67 is in, switch the profile first) |
| C5 | #67 build (when ready): two profiles, 1-char and 31-char names, no profile, key with no profile | Right name per profile; 31 chars full; stock value for none; neighbours (0x204 LensFirmwareVersion, 0x205-0x20A) unchanged |
| C6 (tier 2) | `exiftool -a -G1 -s -LensModel -FlashpixVersion`; open one JPEG and one ORF in Preview / Photos / Lightroom | `EXIF:LensModel` = the name in JPEG and ORF, no FlashpixVersion, the viewer shows the lens; photos without a name: empty LensModel |
| C7 | `tools/photo_check.py` on the card | 0 errors, ORF opens |
| C8 | Power off/on, shoot | Same result |
| C9 | Regression: `docs/camera-checklist.md` rows 1-13; with FL-08 merged: ImageDescription still the film name | All pass |
| C10 | Hold OK at power-on with v25 or stock alone in `DCOLYMP` | Updater runs |

## 11. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| A shot type misses F2 | no name in those files | U (C2); fallback in 3.2 |
| The adapter sets the lens flag | feature never writes | U (M2); D5 |
| `lens_find` clobbers d2, d3, a2 or a3 (#67 contract says it keeps them) | wrong ctx pointer | I; the simulator fake mimics the contract; test it in #67's build |
| Tier 2: a viewer needs FlashpixVersion | none known | I |
| Tier 2: ORF row sits in the free run | a build that moves 0x6F33E1F0 breaks ORF lists | builder asserts |
| ORF base 7060 / JPEG 5896 are emulator-derived | wrong A434 on a camera | V emulated; C6 |

Rollback: hold OK at power-on with v25 (or stock) alone in `DCOLYMP`. The only code change is in the still-capture pipeline (runtime), after the card-update decision (I, same argument as FL-08 and #67). No setting is written; nothing to reset before flashing other firmware.

## 12. Effort

**S** (tier 1, on top of #67 or with the bring-up stand-in); tier 2 **+S** of ops, decided by the viewers question.
