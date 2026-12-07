# Spec: issue #69 (ML-03) manual focal length in EXIF, build `e-p1-v26-focal`

Issue: https://github.com/Ilia/pen-ep-mods/issues/69 (ML-03). Prerequisites named in the issue: ML-01 (#67 lens profiles), ST-06. Siblings that share the same hook: #68 lens name, #70 aperture, #71 Fn quick select, FL-08 (#16 film name, pinned).
Written 2026-12-08 from static research. Nothing here is built or camera-tested. Labels: **V** read from the stock bytes (address given), from the emulator (said so) or from a camera-passed / Opus-verified note (cited); **I** inferred; **U** needs a camera measurement or an owner choice.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Stock = `firmware/OLY_E_068_1402_0000_0000.BIN`. "Decide before build" items (section 8) are open choices, not guesses.

## 0. Verdict

**Feasible, effort S** (one 70-byte stub, one 5-byte hook, no new setting, no new menu text). The value comes from the **stock IS FOCAL LENGTH setting** (id 388, tag 0x9122, mm, 36 list values 8..1000, default 50), so the owner needs no new UI. The stub runs at the Exif serialiser entry that FL-08 already proved on the camera. The two real unknowns are **U**: where the stock menu shows IS FOCAL LENGTH (and whether it is reachable with IS OFF), and what stock writes into FocalLength for a no-contact lens (expected 0). Both are 15-minute camera measurements on stock or v25 (section 7, M1 and M2). Policy question that needs the owner: whether to record the setting's value when the owner never touched it (default 50): D1.

## 1. Goal and acceptance (from the issue, ML-03)

Record the selected manual focal length in the standard EXIF FocalLength tag when native data are unavailable; keep an electronic lens's own value. Validate units and rational encoding; distinguish actual focal length from 35 mm equivalent and from the IBIS setting. Zero or invalid stays unknown. Disabled or unselected = stock behaviour and stored settings unchanged; no new persistent setting unless necessary (it is not).

| Id | Criterion | Pass if |
|---|---|---|
| AT1 | Shoot with IS FOCAL LENGTH set to 8, 28, 50, 135, 1000 on a lens without contacts, RAW+JPEG | `exiftool -FocalLength` of the JPEG **and** the ORF shows exactly that value (rational n/1); electronic-lens shots are unchanged |
| AT2 | Negative / fallback | Electronic lens attached: its own focal length. Value 0, above 2000 or garbage: FocalLength stays as stock. Stock build and this build agree on every other tag. No hang, no setting changed |
| AT3 | Regression | `docs/camera-checklist.md` rows 1-13; v25 behaviour (IS follows setting, Fn picture mode); FL-08 name if combined; `tools/photo_check.py` 0 errors |
| AT4 | Evidence | sha256 of stock and build, exiftool dumps for M1/M2 and each test, `research_notes/E-P1 manual focal length/README.md`, `bodies/e-p1/NOTES.md` test log |

Non-goals: 35 mm equivalent (no tag in the template, 2.3), aperture (#70), lens name (#68), profile file (#67), any menu row, focus distance.

## 2. Facts (reuse, do not re-derive)

### 2.1 Where the manual focal length lives in stock

| Fact | Where | Label |
|---|---|---|
| Setting id **388** = tag **0x9122** (id-to-tag table 0x6F3E4850 + 4 x 388 = 0x6F3E4E60 holds 0x9122), u16, registry entry 0x6F2DB8D4: tag 0x9122, 1 value, default **0x0032 = 50** | block 0 | V |
| Value record 0x6F4A537C `{info 388, flags 0x80, values 0x6F49FEDC, 0, n 72 B, width 2}`; list at 0x6F49FEDC = 36 u16: 8 10 12 16 18 21 24 28 30 35 40 48 50 55 65 70 75 80 85 90 100 105 120 135 150 180 200 210 250 300 350 400 500 600 800 1000 | block 0 | V |
| Shot setup 0x6F217B9D (one caller 0x6F2159D8) reads tag 0x9122 with the getter at 0x6F217C36, shifts it left by 5 and sets tag **0x2032** with the setter 0x6F1C044E, only when the halfword at ctx+526 is >= 2 and ctx+516 != 2. Tag 0x2032 is read by the stabiliser module (getter 0x6F1E5415). So the value is the **actual focal length in mm** given to the stabiliser (units: V from the list and default; that the stabiliser means mm and not 35 mm equivalent: I) | disassembled | V code, I meaning |
| 0x9122 is the only place the stock firmware keeps a manual focal length. No other tag, no lens record field. Settings 182-195 and 281-300 (labels IMAGE STABILIZER / FOCAL LENGTH, GUI 214 / 215) have tags 0x954A.. that no code reads (dormant rows, not the manual focal length) | scan | V |
| Menu path, and whether the row shows with IS OFF or with no lens: no item-to-element row for 388 (table 0x6F4616D2 has 124 items, none 388). Text FOCAL LENGTH is text 159 (GUI 215) | scan | **U** (M1) |
| Getter 0x6F1C0401 (d0 tag, a0 0, d1 0; frame `[d2,d3],12`) is a hash lookup with no lock (0x6F1BFB67); it masks d0 with `exthu` (0x6F1C0407). It is used per shot by the context builder (0x6F218DFA etc.) | disassembled | V |

### 2.2 FocalLength in the Exif and who fills it

| Fact | Where | Label |
|---|---|---|
| Template record FocalLength **0x920A**, RATIONAL, 8 B, ctx offset **0x8D0 = 2256** (`{u32 num, u32 den}`, little endian) at 0x6F5A74C8. It sits in all five IFD lists (JPEG 0/1 x 2 variants, ORF): pointer words 0x6F5A899C, 0x6F5A8A18, 0x6F5A8FAC, 0x6F5A9018, 0x6F5A952C | 0x6F5A7000 table | V |
| Template default: **{0, 10}** (builder 0x6F56799E-0x6F5679A4); the context is refilled from the template for every shot (0x6F567136, FL-08 note) | disassembled | V |
| With an electronic lens, 0x6F1D9B95 (one caller 0x6F218E78, in the shot-context builder) writes ctx+2256 = {value from 0x6F1E0022, **1**} (0x6F1D9C37-0x6F1D9C42). With **no** lens record (`0x6F1CF5C9(0)` = 0) it returns early and writes only ctx+2240 / ctx+9344: FocalLength stays {0, 10} | disassembled | V |
| Second writer: 0x6F538575 (ctx fill from the capture's exif block) writes ctx+2256 from block bytes +116 / +120 (0x6F538646-0x6F538679). What it writes for a no-contact lens: not traced | | **U** (M2) |
| Lens-present word: `u16 0x601E754E` (lens 0, read by 0x6F1CDCED; 0x6F1CF5C9 returns the lens record only when it is non-zero) | disassembled | V code, I meaning |
| The serialiser 0x6F567151 (`[d2,d3,a2,a3],36`, 4 callers, JPEG and ORF) copies ctx[0..2360) into the TIFF as the data area, and ctx+2256 lies in that **first region**, which FL-08 already proved on the camera (ImageDescription at ctx+1384) | FL-08 notes | V |
| **No** FocalLengthIn35mmFilm (0xA405), no SubjectDistance, no standard LensModel (0xA434) in the template (scan 0x6F5A7300-0x6F5A9C00: Exif IFD tags are 0x829A 0x829D 0x8822 0x8827 0x9000 0x9003 0x9004 0x9101 0x9204 0x9205 0x9207-0x920A 0x927C 0x9286 0xA000-0xA005 0xA300 0xA302 0xA401-0xA404 0xA406-0xA40A 0xA500) | scan | V |
| Olympus Equipment (not part of this issue): MinFocalLength 0x207 at ctx+0xA2C, MaxFocalLength 0x208 at ctx+0xA2E, u16, second region | table | V |

### 2.3 Emulated proof of the stub (2026-12-08, scratch harness, om-emu MN10300 core)

The real serialiser 0x6F567151 was run with the hook and the stub patched into a scratch copy of block 0, the getter replaced by a fake (checks d0 = 0x9122, a0 = 0, d1 = 0; returns a chosen u16; clobbers a0, a1, d1, d2, d3 like the real one). **39 cases** (types 0, 1, 2; 8, 50, 1000, 2000 written; 0, 2001, 0x8000, 0xFFFF refused; electronic-lens flag set; native focal 25/1 kept; den 0): each case's whole 32 KiB output equals the output of the **stock** serialiser run with the expected FocalLength pre-filled: **39/39 byte-identical**. The negative control (stock serialiser, no stub) fails 18 of 39. A register test (a0, a1, d1, sp, (12,sp) as on entry, d0 = 0x4949 at 0x6F567156) passes 4/4. Label: V (emulated). Not tested: the real getter with real tag tables, a real card, a real camera.

## 3. Design

### 3.1 Behaviour

At the serialiser entry, if all three hold: ctx FocalLength numerator (ctx+2256) is 0, `u16 0x601E754E` is 0 (no electronic lens), and tag 0x9122 read through the stock getter is in 1..2000, then write ctx+2256 = value and ctx+2260 = 1 (n/1, the same encoding the electronic-lens path writes). Otherwise change nothing. JPEG and ORF share the code, so both get it.

### 3.2 Stub (70 bytes, `focal.s`; assemble with `build/toolchain/bin/mn10300-elf-as`, then hand-fix the two rel32 as below, because gas does not resolve a call to an absolute address)

```
	.am33_2
	.set	FL, 2256
	.set	LENS, 0x601E754E
S:	mov	a0,(12,sp)		# replay 43 0c
	mov	a0,a2			# ctx
	mov	a1,a3			# out
	mov	d1,d3
	mov	(FL,a2),d0
	cmp	0,d0
	bne	OUT			# native value present
	movhu	(LENS),d0
	cmp	0,d0
	bne	OUT			# electronic lens attached
	mov	0x9122,d0
	mov	0,a0
	clr	d1
	call	0x6F1C0401,[d2,d3],12	# bytes dd e1 23 e8 ff c0 0c at 0x6F33E020
	exthu	d0
	mov	d0,d2
	add	-1,d2
	cmp	1999,d2			# 1..2000 mm
	bhi	OUT
	mov	d0,(FL,a2)
	mov	1,d0
	mov	d0,(FL+4,a2)
OUT:	mov	a2,a0
	mov	a3,a1
	mov	d3,d1
	mov	0x4949,d0		# replay 2c 49 49
	jmp	0x6F567156		# bytes dc 15 91 22 00 at 0x6F33E041
```

Final bytes at 0x6F33E000 (70 B): `430c929787fa02d008a000c930fcac4e7e1e60a000c926fccc22910000900004dde123e8ffc00c1c822afffacacf07c50cfa12d0088001fa12d408989d8d2c4949dc15912200`. Clobbers d0, d2, d3, a2, a3 and flags; a0, a1, d1, sp are restored (a0 and d1 are not read by the serialiser after entry, V by the emulator, kept for chaining). d2, d3, a2, a3 are saved by the callers' `call ...,[d2,d3,a2,a3],36`. No stack use beyond the getter's own frame.

### 3.3 Merged with #67 / #68 / #70

One shared serialiser stub is the plan in #67 section 3.4. Rule for #69 inside it: after the gate (`lens_find() != 0`, `u16 0x601E754E == 0`, ctx num == 0), write `ctx+2256 = profile.focal`, `ctx+2260 = 1` (the profile's true focal length, e.g. 58 for a Helios, not the stock list value 55 that selects it). Without a profile use the 0x9122 value only if D1 says so. If the stub stays separate, **chain** it: change FL-08's last `jmp 0x6F567156` (bytes `dcf4d02200` at 0x6F33A062, FL-08 stub offset 0x62, block-0 offset 0x1A8C42) to `jmp 0x6F33E000` (`dc9e3f0000`, rel32 = 0x6F33E000 - 0x6F33A062 = 0x3F9E), in a new merged spec (FL-08's own spec is pinned and stays as it is); this stub replays `mov a0,(12,sp)` again, which is harmless (a0 is unchanged), and ends with the real return.

## 4. Patch sites (base `builds/e-p1-v25.json`, 193 ops; new spec `builds/e-p1-v26-focal.json`, never edit an existing spec; result 193 + 2 new + 1 changed = 195 ops)

| # | Address | Block-0 offset | Stock -> new | Size | Label |
|---|---|---|---|---|---|
| 1 | 0x6F1B1A00 start-up stub, digit | 0x205E0 | v25 op `8035fc8273da36afdd26ed36000004df0004` -> `8036fc8273da36afdd26ed36000004df0004` (as FL-08: BODY 2.6) | 18 B | V |
| 2 | 0x6F567151 serialiser entry | 0x3D5D31 | `430c2c4949` -> **`dcaf6eddff`** (jmp 0x6F33E000; rel32 = 0x6F33E000 - 0x6F567151 = 0xFFDD6EAF) | 5 B | V bytes (as FL-08), computed rel32 |
| 3 | 0x6F33E000-0x6F33E045 stub | 0x1ACBE0 | 0xFF x 70 -> the 70 bytes of 3.2 | 70 B | V (assembled and emulated) |

**Free-space claim of this spec: 0x6F33E000-0x6F33E0FF (256 B, offsets 0x1ACBE0-0x1ACCDF); 70 B used, the rest reserved for the merged variant (D3).** Checked 2026-12-08: the free run in stock block 0 is 0x6F32E3B2-0x6F341FFF; the 256 bytes are 0xFF; no 32-bit word with the 0x6F / 0xAF / 0x2F / 0xEF alias and no `dc` / `dd` / `cc` / `cd` relative jump in block 0 points into them; no op of any `builds/e-p1*.json` touches them; no spec in `docs/specs/` claims them (nearest: #117 0x6F33D000-0x6F33DBFF, #67 0x6F338000-0x6F3397FF, screen aids 0x6F33B800-0x6F33C800). The builder must re-assert all of this. If a merge needs another place, any 70 B in 0x6F33E100-0x6F341FFF works (same checks).

## 5. Builder, tests, mutation, CRAP (before any camera)

1. `research_notes/E-P1 manual focal length/build_focal.py` (pattern of `E-P1 film name EXIF/fix.py` and `E-P1 2.6 stage 0/build_s0.py`): load `builds/e-p1-v25.json`, assert every `expect`, apply the three ops, assemble `focal.s` with the repo toolchain, patch the two rel32 (call target must decode to 0x6F1C0401, jump target to 0x6F567156), assert the range is 0xFF and unreferenced, write the spec JSON (no pin until the camera passes).
2. pytest `test_focal.py`: op list = v25 plus the three named ops and nothing else; hook bytes; stub bytes equal the assembled file; **decoded call target 0x6F1C0401 and jump target 0x6F567156** (kills the one mutant the emulator cannot, see below); every op inside its range; `tools/make.py` output differs from stock only at the three sites.
3. Emulator tests (adapt `E-P1 film name EXIF/emu_serialiser.mjs` and `emu_desc.mjs`): the 39-case real-serialiser comparison of 2.3 (whole-output equality against a stock run with the value pre-filled) and the 4-case register test. Cases to keep: types 0/1/2; values 1, 8, 50, 1000, 2000 written; 0, 2001, 0x8000, 0xFFFF refused; lens flag set; native 25/1 kept; native with lens flag; den 0.
4. **Mutation** (run 2026-12-08, byte-level, one bit flipped in each of the 69 stub bytes, the 39-case comparison plus the register test): **63 of 69 killed (91.3 %)**. Survivors, each triaged: 0x6F33E00C and 0x6F33E016 (a `bne OUT` displacement + 1 skips only `mov a2,a0`, which is a no-op on those paths: **equivalent**); 0x6F33E01B and 0x6F33E01C (upper bytes of the 32-bit `mov 0x9122,d0`; the real getter masks with `exthu`, 0x6F1C0407: **equivalent**); 0x6F33E027 (`exthu` -> `exth`: values 0x8000-0xFFFF are refused either way: **equivalent**); 0x6F33E021 (call target off by one: **missing test**, the fake getter hides it; the builder test in item 2 kills it). With that test: 64 of 69, the 5 survivors equivalent. Operator set was bit flips only; the implementer adds branch inversion and constant +1 / -1 mutants (1999 -> 2000 / 1998, 0x601E754E, 2256 / 2260) and records the result.
5. **CRAP** (threshold 30): the stub has 3 decision points (complexity 4), the 39 + 4 cases cover every instruction: CRAP = 4. The builder is straight-line Python, complexity under 10, covered by item 2.

## 6. Camera test checklist (owner)

Set up: language English, **RAW+JPEG**, an empty card, a lens without contacts on an adapter, an electronic lens, exiftool on the computer. `tools/photo_check.py` as in `docs/camera-checklist.md`.

| # | Do | Pass if |
|---|---|---|
| **M1** (stock or v25, no flashing) | With the manual lens fitted, open MENU and Live Control and find **FOCAL LENGTH** (IMAGE STABILIZER area). Try with IS OFF and IS 1. Note the path, the list shown, the default (expected 50) and whether the value is kept after power-off | Path written down. **If it is unreachable with IS OFF, D1 option G2 or #67 option B/C is needed** |
| **M2** (stock or v25) | Shoot 3 manual-lens RAW+JPEG. `exiftool -a -G1 -s -FocalLength -FNumber -MaxApertureValue -LensType -LensModel *.JPG *.ORF` | Expected FocalLength 0 (or absent / "0.0 mm"), LensType 0. This is the "native data unavailable" baseline. If stock already shows a non-zero value, the gate (ctx num == 0) must change: stop and report |
| C0 | Flash `e-p1-v26-focal`, restart, MENU > Setup > FIRMWARE | BODY shows 2.6 |
| T1 | Manual lens, IS FOCAL LENGTH = 50, shoot | JPEG and ORF: FocalLength 50.0 mm |
| T2 | Set 8, 28, 135, 1000 in turn, shoot each | Each file shows exactly that value |
| T3 | Electronic lens, shoot at two zoom positions (or two primes) | The lens's own values, identical to a v25 shot of the same scene |
| T4 | Swap manual lens, electronic lens, manual lens without power-off (if the camera allows) | No stale value from the previous shot |
| T5 | IS OFF vs IS 1 with the manual lens | Same FocalLength; IS behaviour as v25 |
| T6 | Power off and on | Setting kept; EXIF still follows it |
| T7 | `exiftool -a -G1 -s` of one M2 file and one T1 file | Only FocalLength (and the file-specific tags) differ |
| T8 | Copy the card, `photo_check.py` on DCIM | `0 errors`, ORF opens in a RAW viewer |
| T9 | ART shot and a P shot (if combined with FL-08: its ImageDescription) | As v25 / FL-08 |
| T10 | Regression: `docs/camera-checklist.md` rows 1-13 | All pass |
| T11 | Hold OK at power-on with v25 alone in `DCOLYMP` | Updater runs (recovery) |

## 7. Cross-spec clashes (for `docs/specs/README.md`)

1. **Serialiser hook 0x6F567151 (offset 0x3D5D31)**: FL-08 (pinned) and #67 / #68 / #70 use it. A merged build keeps one hook and chains stubs (3.3). This spec is **standalone** only for the first camera test.
2. **Start-up digit op 0x205E0**: FL-08, s0, #67 and this spec all set the digit to 6. One build, one digit.
3. **Free space**: this spec claims 0x6F33E000-0x6F33E0FF. Not touching #67 (0x6F338000-0x6F3397FF), #117 (0x6F33D000-0x6F33DBFF), aspect (0x6F33A100-0x6F33B800), screen aids (0x6F33B800-0x6F33C800).
4. **Setting 388 is shared with #67 and #71** (selection key). #69 only reads it (never writes).
5. **Persistent settings, Fn values, element ids**: none claimed.

### Claimed free space (row for `docs/specs/README.md`)

| Range | Spec |
|---|---|
| 0x6F33E000-0x6F33E0FF (256 B, 70 B used) | #69 manual focal length |

## 8. Decide before build

| # | Decision | Options and what decides it |
|---|---|---|
| D1 | **When may the stub write the stock value?** The setting's default is 50, so an owner who never opened the row would get 50 mm on every manual shot | **G0 (as built here):** whenever no electronic lens and native value is 0. Simple; wrong for a user who never set it. **G1:** only with a #67 profile active (`lens_find() != 0`), the issue's prerequisite; nothing is written for an unset lens. **G2:** only when the value differs from 50 (blocks genuine 50 mm lenses, not recommended). Recommended: G0 for the first camera test (it proves the path), **G1 in the merged release**. The owner decides after M1 |
| D2 | Stock list granularity (36 values, no 58 or 44 mm) | Accept for standalone; #67 gives true focal lengths (profile `focal`, selected by the nearest list value). Editing list values at 0x6F49FEDC is possible but the pop-up's labels were not found (U), so not proposed |
| D3 | Also write Olympus MinFocalLength / MaxFocalLength (ctx+0xA2C / 0xA2E, second region, not yet proven by FL-08) = the same value? | Not in v1 (issue asks for the standard tag only). Decide with #68 (it needs the second region proven) |
| D4 | Range gate 1..2000 mm | Proposed. #67 uses 1..2000 as well. Change only the constant 1999 |
| D5 | 35 mm equivalent | Not possible without a new IFD entry (no 0xA405, no room in the pointer lists); out of scope. Say so in the release notes |
| D6 | Build name and digit | `e-p1-v26-focal`, digit 6 (as FL-08, s0, #67) |

## 9. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| IS FOCAL LENGTH not reachable (IS OFF, no lens) | the owner cannot change the value on a body with a dead IBIS | **U** (M1) |
| Stock writes a non-zero FocalLength for a no-contact lens (second writer 0x6F538575) | the stub never fires (safe) or fires on a different gate | U (M2); safe failure |
| Default 50 recorded unintentionally (D1 G0) | wrong 50 mm in EXIF of unset lenses | V by design, owner decision |
| Value read at serialiser time is not the value in force at the shot | at most a mismatch if the owner changes it during burst writing | I |
| Chain with FL-08 | none if the chain edit of 3.3 is applied; two separate hooks would corrupt the entry (builder refuses overlapping ops) | V (builder) |
| The getter is called from the JPEG/ORF writer task | a hash lookup without locks, same getter the shot builder uses per shot | I |
| Serialiser hook runs on all four callers (JPEG, ORF, others) | only FocalLength changes, and only when numerator and lens flag are 0 | I |

Rollback: hold OK at power-on with v25 (or stock) alone in `DCOLYMP`. The hook is in segment B, after the card-update decision 0x6F1BB018 (V, FL-08 note), so the updater is unaffected. Set Picture Mode to a stock entry before flashing other firmware (README).

## 10. Effort

**S** for the standalone stub: about 30 lines of assembly, a builder of the fl08 pattern, emulator cases already written (2.3). Merged with #67 / #68 / #70 it is two extra lines in the shared C consumer. Camera work: M1 and M2 first (no flashing), then C0, T1-T11.
