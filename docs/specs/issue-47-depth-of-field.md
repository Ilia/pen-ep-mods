# Spec: issue #47 (SA-10) depth of field indicator, builds `e-p1-v26-dofp` (probe) then `e-p1-v26-dof`

Issue: https://github.com/Ilia/pen-ep-mods/issues/47 (SA-10). Prerequisites named in the issue: SA-09 (#46 focus distance), ML-07 (#73 DoF calculation). Follow-up that reuses the math: #74 (ML-08 hyperfocal).
Written 2026-12-08 from static research. Nothing here is built or camera-tested. Labels: **V** read from the stock bytes (address given), from a compiled and simulated scratch program (said so) or from a camera-passed / Opus-verified note (cited); **I** inferred; **U** needs a camera measurement or an owner choice.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Stock = `firmware/OLY_E_068_1402_0000_0000.BIN`. The distance comes from #46 (`issue-46-focus-distance-indicator.md`, read 2026-12-08): the shared `dist_mm()` entry at 0x6F336800. Section 2.3 only adds what this study found beyond it.

## 0. Verdict

**Partly feasible, effort M.** The math is easy and proven: fixed point, 284 bytes, no FPU, no libgcc, run on the MN10300 simulator against a float reference (section 5.1). Drawing rides on the #49 overlay compositor (a text widget). Two inputs are free: focal length (a stock getter) and aperture (setting 4 in A/M). The **third input, the focus distance, is the open part**: #46 found the lens-reported object distance (`obj_dst`, u32 at 0x601E75AC, getter 0x6F1DB901), but its unit, its freshness in live view and whether MFT / adapted 4/3 lenses report it at all are **U** (#46's probe P3-P5; the no-flash exiftool check M0 below answers the unit and the lens question first). **Manual lenses (no contacts) have no distance source at all**, so v1 is electronic lenses only; manual-lens DoF needs an owner-entered distance, which has no spare setting (section 8, D3).

## 1. Goal and acceptance (from the issue, SA-10)

Display estimated near / far depth-of-field limits given valid focal length, aperture and focus distance; infinity handled explicitly. Missing data hides the output. Feature off or unavailable: stock behaviour and stored settings unchanged; no new persistent setting unless necessary (none is).

| Id | Criterion | Pass if |
|---|---|---|
| AT1 | Compare near / far with an independent calculator across focal lengths and distances; missing data hides output; infinity and macro limits labelled | Section 6 table: 8 cases within the stated tolerance; INF shown as `INF`; a `~` prefix when s < 11 f; nothing drawn when a lens, aperture or distance is missing |
| AT2 | Invalid / unavailable inputs and incompatible contexts: no partial state update, hang or unrelated setting change; baseline available when disabled | No lens, manual lens, distance 0 / garbage, face detection, menu, playback, magnify, HDMI: no text, no hang; widget off = v25 / #49 behaviour |
| AT3 | Regression (`docs/camera-checklist.md` rows 1-13, P/A/S/M, ART, menu, playback, capture, power cycle, file decode) | All pass; `tools/photo_check.py` 0 errors; no text in any JPEG / RAW |
| AT4 | Evidence | sha256 of stock and build, exiftool dumps (M0), probe photos, results table in `research_notes/E-P1 depth of field/README.md` and `bodies/e-p1/NOTES.md` |

Non-goals: a distance **sensor** for manual lenses, focus control, new menu rows, new persistent settings, movie.

## 2. Facts

### 2.1 Aperture (V unless marked)

| Fact | Where |
|---|---|
| Setting 4 (aperture) = tag **0x80CA** (id-to-tag table 0x6F3E4850 + 4 x 4). Value record 0x6F4A447C `{info 4, flags 0x80, list 0x6F49F824, 0, n 54 B, width 2}`; list = 27 u16: 0, 128, 256 ... 3328 (step 128). Default **1280** (info table, also in #51 spec). Unit: Av x 256, so N = 2^(Av/2) (1280 = Av 5 = F5.6, 512 = F2.0): **I** for the unit, V for the numbers | `b0.bin` |
| Setting 4 enters the still-AE input block (+4) at 0x6F20B3C8..0x6F20B83B (#116 spec) | #116 |
| Exposure-result handler 0x6F20BAxx-0x6F20BBxx copies a result packet into settings: tag **0xC10A** (49418) from packet +14 at 0x6F20BB44 and tag **0xC36A** (50026) from +18 at 0x6F20BB59 | disassembled |
| Shot-context builder copies them: 0xC10A -> ctx+28312 (0x6F21837C), 0xC36A -> ctx+28314 (0x6F218392); the EXIF FNumber filler 0x6F569F3A passes both to the stop-rounding function 0x6F1BC0C0 (target ctx+2264) | disassembled |
| So the **shot** aperture in P / S / auto is the AE result in 0xC10A (**I**: same Av x 256 scale as setting 4). Whether that result is refreshed every live-view frame, or only per shot: **U** (probe, P2) | |
| In A / M the owner's setting 4 is what the lens will use (clamped to the lens range by stock): **I**. A variable-aperture zoom may clamp it: **U** | |

### 2.2 Focal length (V)

| Fact | Where |
|---|---|
| `0x6F1E0022(a0 = 0x601E9910)` returns the current focal length in **mm** in d0; its only caller is the EXIF lens fill 0x6F1D9B95 (call at 0x6F1D9C32), which stores `{d0, 1}` as FocalLength (0x6F1D9C37-0x6F1D9C42). The argument is the constant returned by `0x6F1D14B0` (`mov 0x601E9910,a0; retf`) | 0x6F1E0022, 0x6F1D14B0 |
| It reads the lens records through `0x6F1CF5C9(0)` / `(1)` and the zoom byte at arg+4; the wide / tele end values are `u32 0x601F3328 / 0x601F332C` (half-mm units, the function ends with `lsr 1`). No store in the function (read from the disassembly 0x6F1E0022-0x6F1E011E and 0x6F1DFEE5-0x6F1DFF20) | disassembled |
| Lens present: `u16 0x601E754E != 0` (39 literal references; #67 / #69 / #70 fixed it 2026-12-08) | #67 |
| Manual lens: focal length only from #67's profile (`lens_find()` at 0x6F338020, field `focal`) or from IS FOCAL LENGTH (setting 388, tag 0x9122, 36 values 8..1000, default 50) | #67, #69 |

### 2.3 Focus distance (source = #46; extra findings of this study)

| Fact | Where | Label |
|---|---|---|
| Source for this spec: `dist_mm()` at **0x6F336800** (#46 section 3.1): u32 mm, 0xFFFFFFFF = unknown, never writes. #46's map: `obj_dst` = u32 at 0x601E75AC (slot-0 record 0x601E75A4 +8), poll u16 x 5, raw 0xFFFF -> 0xFFFFFFFF, read by the stock getter 0x6F1DB901 (guard: `u16 0x601E754E != 0`) | #46 | V (cited) |
| Answer to #46's open "does stock fill FocusDistance": **yes**. The EXIF lens fill 0x6F1D9C16-0x6F1D9C2E copies `(8,a0)` of the record returned by `0x6F1D14B0` (**0x601E9910**) to ctx+9344, rec+4 (byte) to ctx+9332 and rec+34 (u16) to ctx+9334. Template records (12 B `{tag, type, size, ctx offset}`): 0x6F5A78E8 `{0x305, RATIONAL, 8, 9344}`, 0x6F5A78AC `{0x300, SHORT, 2, 9332}`, 0x6F5A78B8 `{0x301, SHORT, 2, 9334}`. In ExifTool's Olympus FocusInfo these are FocusDistance 0x305, ZoomStepCount 0x300, FocusStepCount 0x301 (names **I**) | disassembled | V bytes, I names |
| Two records, one parser: `0x6F1D200D(d0 = packet, a0 = kind, d1)` stores `rec+8 = (u16 == 0xFFFF) ? -1 : u16 x 5` into **0x601E75A4** for kind 0 (command 69, call 0x6F1D8B66-0x6F1D8B7C) and into **0x601E9910** for kind 1 (command 75, 0x6F1D8B74-0x6F1D8B7C) (0x6F1D2022-0x6F1D2034). #46's getter reads the first; the EXIF tag comes from the second. Whether command 75 is a capture-time poll and whether both hold the same number: **U** (#46 P10 compares the screen with `exiftool -FocusDistance`) | disassembled | V code, U meaning |
| Template default for ctx+9344 is `{0, d3}` with d3 = 10 (0x6F567A9C-0x6F567AA1; d3 set at 0x6F567986 and not changed in between) | disassembled | I (the file value would be rec+8 / 10 in the EXIF unit) |
| With no lens record the EXIF fill returns early after writing ctx+9344 = `(8,a0)` of the record from `0x6F1CF628(0)` = 0x60189D34 (0x6F1D9BC2-0x6F1D9BCC); not traced what it holds | disassembled | V code, U value |
| The poll dump 0x6F1D2D4D (ZM_ENC +48, FC_ENC +50, OBJ_DST +44, AF_POS) belongs to a command-reply struct (stored by 0x6F1DB700-0x6F1DB7B9), not to the poll records | disassembled | V |
| **Unit of the poll value, freshness in live view, whether MFT lenses and adapted 4/3 lenses report it** | none | **U** (#46 P3-P6, M0) |

### 2.4 Overlay and hook (reuse, do not re-derive; from #49 and #41)

Hook = the mov-task wait wrapper 0x6F52FB4E (block-0 offset 0x39E72E, 9 B, `jmp 0x6F334200`, camera-passed in v26-s0), plane 0xAEE20000 (320 x 240, 1 B per pixel, index 0 transparent, 1 white), palette at 0x6025D1CC, contexts `0x6025D328 == 60`, `0x601F79AD == 1`, `0x60266769 != 0`, LCD only, gate 0x6F5220CB == 0. The 5x7 font `research_notes/E-P1 2.6 stage 0/src/font5x7.h` already has `0-9 . - / A-Z %` (V: `FONT_CHARS`), enough for `DOF 2.84-3.91M` and `INF`. #49's one enable byte `ov_user` has **bit 5 reserved** (0xAF339E02 byte; section 3.1 of #49).

## 3. Design

### 3.1 Inputs, per lens type (a widget row is hidden unless all four are valid)

| Input | Electronic lens (`u16 0x601E754E != 0`) | Manual lens |
|---|---|---|
| f (mm) | `fw_focal()` = `call 0x6F1E0022` with a0 = 0x601E9910, valid 1..1000 | #67 profile `focal` if `lens_find() != 0`, else hidden |
| N x 1000 | mode A / M (`fw_get(0xC011)` == 4 / 6): `av_to_n1000(fw_get(0x80CA))`; mode P / S / auto / ART: `av_to_n1000(fw_get(0xC10A))` (U, P2); valid 700..99990 | #70 profile `f100` x 10 if non-zero, else hidden |
| s (mm) | `call 0x6F336800` (#46 `dist_mm`); 0xFFFFFFFF = **unknown, hidden** (#46 section 10: unknown is never read as infinity, unless #46's P8 proves -1 is the far stop for that lens; then it is infinity); 0 or a value below f = hidden | **none: hidden** (D3) |
| c (um) | build constant `COC_UM` = 15 (word in the module, section 4 row 2) | same |

`fw_get` = 0x6F1C0401 (d0 tag, a0 0, d1 0; returns a signed halfword for tags with bit 8 set, mask with `exthu`), as in s0. Mode setting 35 = prm 0xC011 (P 3, A 4, S 5, M 6; #117).

### 3.2 Math (fixed point, `u32`, all lengths in mm)

```
H     = f*f*1e6 / (N1000 * c_um)  + f            (hyperfocal)
near  = s*(H-f) / (H + s - 2f)                   0 when s <= f
far   = s*(H-f) / (H - s)                         INF when s >= H
s >= 2^30 (infinity): near = H - f, far = INF
```
`1e6` and the 64-bit product come from `mulu` (MDR:Dn) and `divu` with MDR as the high word (stock uses `mulu` at 0x6F2081CE and `mov d2,mdr; divu` at 0x6F1E0093-0x6F1E0095, so both instructions run on the camera; a non-zero MDR high word in `divu` is **I**, covered by C1). `muldiv` returns INF when the quotient needs more than 32 bits, so an overflow can never become a small wrong number. Input limits that keep every intermediate in range: f 1..2000, N1000 700..99990, c_um 5..50 (H <= 1.2e9 mm); the caller validates (`dof_ok`) before calling and treats INF from `av_to_n1000` as invalid (`n1000 * c_um` would wrap).
N from Av: N1000 = 1000 * 2^(Av/512): 33-entry table of 2^(k/32) in Q12 with 4-bit linear interpolation, result rounded; Av above 8 x 512 = 4096 returns INF (the shift would overflow; real range is 0..3328).
Accuracy (host model, 300,000 random cases, f 8..1000 mm, N F1.0..F90, s from 2 f to 31 km, H > 1 m): N within 0.07 %; H within 0.1 %; near within 1.0 % and far within 1.0 % **including** the 1 mm quantisation (the worst cases are s about 100 mm); far for s above 0.8 H is ill-conditioned (one mm of H moves it by percent) and is only compared away from that region. Display resolution 1 cm.

Macro: the thin-lens formulas above ignore pupil magnification. For s < 11 f (magnification above 0.1) the text gets a `~` prefix and is not claimed accurate (I).
CoC: 15 um (sensor 17.3 x 13.0 mm, diagonal 21.6 mm / 1440): **I**, owner confirms (D4).

### 3.3 Text and layout

`DOF 2.84M-3.91M`: near and far are formatted with #46's `dist_fmt` (0x6F336805: below 10 m two decimals, below 100 m one, else `---`, D4 of #46); a far limit of INF prints `INF`; a near limit of 0 cannot occur (s > f). Hidden otherwise. Scale 2 (as the stage-0 "2.6"), 15 characters = 180 x 14 px. Proposed rect in #49's layout table: **x 96, y 200, w 180, h 14**, on the same row as #46's DIST row {8, 200, 84, 14} (disjoint from it), disjoint from #41 METER {100, 216, 120, 14}, the stage-0 label {8, 108} and #42 BATT (top right). Stock OSD collisions: **U** (#49 step 6 fixes the rects). Redrawn every pass by #49's `ov_post` (no state needed here).

### 3.4 Reuse for #73 and #74

The math is one module with a fixed entry table so later specs call it without relinking (section 4 row 2): `dof_calc` (#73: near, far, H), `hyper_calc(f, n1000, c_um)` = H only (#74; its near limit at s = H is `H/2`, far INF, both come from `dof_calc` with s = H), `av_to_n1000`. #73 owns the independent-calculator test table; #74 owns its own text (`H`, `H/2-INF`).

## 4. Patch sites and new code

Base: **`builds/e-p1-v26-ov.json`** when #49 exists (ops of sa-both2 + s0 merged; never edited). Until then the standalone probe and feature builds start from **`builds/e-p1-v26-s0.json`** (195 ops, camera-passed) and add rows 1-3 below. New specs only: `e-p1-v26-dofp` (probe, row 5), `e-p1-v26-dof` (feature).

| # | Address | Block-0 offset | Stock -> new | Size | Label |
|---|---|---|---|---|---|
| 1 | 0x6F1B1A00 start-up stub, digit | 0x205E0 | the s0 / fl08 op (digit 6, BODY 2.6) | 18 B | V |
| 2 | **0x6F33E200-0x6F33E3FF** (512 B, claimed) | 0x1ACDE0 | 0xFF x 512 -> entry table (3 x `jmp`, 5 B each, at +0x00 `dof_calc`, +0x08 `av_to_n1000`, +0x10 `hyper_calc`), `u16 coc_um` at +0x18 (value 15), code and the 66 B table | **budget 512 B; measured 284 B for `muldiv` + `av_to_n1000` + `dof_calc`; +about 40 B `hyper_calc`, +15 B table of jumps** | V (284 B compiled), I (rest) |
| 3 | `.text` of #49's compositor (not this range) | in #49's `.text` | widget `ov_dof()` (inputs of 3.1, `dof_ok`, text assembly with #46's `dist_fmt`, stamp): `fw_focal` thunk (`call 0x6F1E0022,[d2,a2,a3],16`), one layout row, drawn only while `ov_user` bit 5 (#46 DIST) is on | **about 300 B, inside #49's 0x1000 assert; if it does not fit, it goes into #46's 0x6F336800 run (1,024 B, about 350 used) by agreement, not by default** | I |
| 4 | RAM | - | **none** (stateless; all temporaries on the stack) | 0 | V |
| 5 | probe build only (or extra cells in #46's `dist_probe`; #46 D1 prefers one shared lens probe) | in s0's `.text` | `dof_probe()` called from `s0_lv` before `_s0_tick`: draws hex of fw_get(0x80CA), fw_get(0xC10A), fw_get(0xC011), `fw_focal()`, `u16 0x601E754E`, rec 0x601E9910 +4 (byte), +8, +34 (u16), rec 0x601E75A4 +8, then the computed H / near / far; reads only | <= 1,024 B | I |
| 6 | menus, texts, settings, Fn values, element ids | - | **none** | 0 | V |

Free-space check, 2026-12-08, after `git pull`: stock 0x6F33E200-0x6F33E3FF is 0xFF; no op of any `builds/*.json` (every file, all op kinds) touches it; no 32-bit word with a 0x6F / 0xAF / 0x2F / 0xEF alias and no `dc` / `dd` relative jump in block 0 points into it; no spec in `docs/specs/` claims it (neighbours: #68 0x6F33E100-0x6F33E1FF, #32 0x6F33E400-0x6F33E7FF; #29's text says 0x6F33E200 is free, its own range starts 0x6F33E800). The builder re-asserts all of this. **Not usable (checked, for the next author): 0x6F340C00-0x6F341D3F is #27's, 0x6F333800-0x6F334097 is v25's burst-rule op (0xFF in stock but not free in any v25-based build).**

Reference module (compiled with the repo toolchain, `-Os -ffreestanding -mno-mult-bug -fno-common -ffunction-sections`, 284 B, simulated):

```c
typedef unsigned int u32;
#define INF 0xFFFFFFFFu
struct dof { u32 h, near, far; };

u32 muldiv(u32 a, u32 b, u32 c)             /* a*b/c, 64-bit intermediate; INF if the quotient needs > 32 bits */
{
	u32 hi;
	__asm__("mulu %2,%0\n\tmov mdr,%1" : "+d"(a), "=&d"(hi) : "d"(b) : "mdr", "cc");
	if (hi >= c)
		return INF;
	__asm__("mov %1,mdr\n\tdivu %2,%0" : "+d"(a) : "d"(hi), "d"(c) : "mdr", "cc");
	return a;
}
static const unsigned short p2[33] = {          /* round(4096 * 2^(k/32)), k = 0..32 */
	4096,4186,4277,4371,4467,4565,4664,4767,4871,4978,5087,5198,5312,5428,5547,5668,5793,5919,6049,6182,
	6317,6455,6597,6741,6889,7039,7194,7351,7512,7677,7845,8016,8192 };
u32 av_to_n1000(u32 av256)                  /* 1000 * 2^(Av/2), Av in 1/256 EV */
{
	u32 ip = av256 >> 9, fr = av256 & 511, k = fr >> 4, r = fr & 15;
	u32 q = p2[k] + (((p2[k + 1] - p2[k]) * r) >> 4);
	if (ip > 8)                              /* 1000 * 8192 << 9 overflows 32 bits */
		return INF;
	return (((1000 * q) << ip) + 2048) >> 12;
}
void dof_calc(struct dof *o, u32 f, u32 n1000, u32 c_um, u32 s)
{
	u32 h = muldiv(f * f, 1000000, n1000 * c_um) + f;
	o->h = h;
	if (s >= 0x40000000) { o->near = h - f; o->far = INF; return; }
	o->far  = (s >= h) ? INF : muldiv(s, h - f, h - s);
	o->near = (s <= f) ? 0 : muldiv(s, h - f, h + s - 2 * f);
}
```
`muldiv` is exported only so the simulator test can reach it; make it `static` in the build. Caller contract: `dof_ok(f, n1000, c_um)` (ranges above) before `dof_calc`, and `s` already validated.

## 5. Builder, tests, mutation, CRAP (before any camera)

### 5.1 Already done in this study (scratch, not in the repo; the implementer re-creates it)

- Python model (`dof.py`, same operations as the C): 300,000-case comparison with a float reference (section 3.2 accuracy).
- Simulator (`mn10300-elf-run`, crt0 of the stage-0 test): the C above against **3,972 vectors** from the Python model, all 3,329 setting-4 values plus out-of-range Av (4607, 4608, 5119, 5120, 9728, 10240, 65535), boundaries s = f-1, f, f+1, H-1, H, H+1, 0x3FFFFFFF, 0x40000000, 0x40000001 for four (f, N) pairs, infinity, and three direct `muldiv` cases (quotient exactly 2^32, just below, small): **all equal**. This is V for the simulator's `mulu` / `divu` / MDR semantics, not for silicon (C1).
- Mutation of the C (text mutator, 80 mutants: operators, constants +-1, branch senses; 66 compile): **63 killed (95.5 %)**; 3 survivors, triaged: (a) `+2048` -> `+2049` rounding constant: equivalent over the input domain (all 3,329 real Av values and the out-of-range ones give the same result); (b) `s >= h` -> `s > h` in `far`: equivalent, because at s == h `muldiv(.., 0)` returns INF (`hi >= 0`); (c) a constraint character mutated in the asm (`=&d` -> `=|d`): not a code mutant. The `ip > 8` clamp was fixed after a first run showed `ip > 19` overflows 32 bits; the out-of-range Av vectors now kill all four mutants of that line.

### 5.2 To build

1. `research_notes/E-P1 depth of field/`: `build_dof.py` (pattern of `E-P1 2.6 stage 0/build_s0.py`: load the base spec, assert every `expect`, assemble with `build/toolchain`, link `dof.ld` at 0x6F33E200 with `ASSERT(SIZEOF(.text) <= 0x200)` and `ASSERT(SIZEOF(.bss) == 0)`, assert the range is 0xFF and unreferenced in stock and in every `builds/*.json`, write `builds/e-p1-v26-dofp.json` / `-dof.json`), `src/dof.c`, `src/entry.S` (the three `jmp` and `coc_um`), `src/widget.c`, `test/` (simulator harness as 5.1), `tools` unchanged.
2. pytest `test_build_dof.py`: op list = base ops + the named ops only; hook bytes unchanged; the entry table jumps decode to the three functions; `coc_um` = 15; code inside 0x6F33E200-0x6F33E3FF; `make.py apply` + `verify` differ from stock only at listed sites; no op in ranges claimed by other specs.
3. Simulator tests (extend 5.1): the widget with fakes of `fw_get`, `0x6F1E0022`, `lens_find`; cases: every hide rule (no lens, manual lens without profile, f / N / s out of range, s below f, distance 0, 0xFFFF), `INF` text, `~` prefix at s = 10.9 f and 11 f, metre formatting at 9.99 / 10.00 / 99.9 / 100 m, plane writes only inside the layout rect, d2 / d3 / a2 / a3 / sp preserved, same output on two passes (stateless).
4. Mutation: the text mutator of 5.1 over `dof.c` and `widget.c` (target >= 95 %, every survivor a missing test or a stated equivalent); `mutmut` for `build_dof.py` and the Python model. CRAP (threshold 30): `dof_calc` complexity 4, `av_to_n1000` 2, `muldiv` 2, widget functions split to <= 8 each (`dof_ok`, `fmt_m`, `fmt_line`, `stamp`); coverage from the simulator cases (no C coverage tool: report complexity and say coverage is derived from the case list); `build_dof.py` with coverage.py + radon.
5. `python3 -I tools/release_check.py` only after a pin.

## 6. Camera test checklist (owner)

Setup: language English, RAW+JPEG, empty card, a tape measure, exiftool, one electronic lens (state its model), ideally a second one and a manual lens on an adapter.

Independent calculator values to compare against (c = 15 um; any calculator with that CoC; values in mm; fixed-point result / float result):

| f | N | s | H | near | far |
|---|---|---|---|---|---|
| 25 | 5.66 (F5.6) | 2000 | 7390 / 7391 | 1577 / 1577 | 2732 / 2733 |
| 25 | 5.66 | 500 | 7390 / 7391 | 469 / 470 | 534 / 534 |
| 14 | 5.66 | 1000 | 2323 / 2324 | 700 / 701 | 1745 / 1745 |
| 45 | 2.0 | 3000 | 67545 | 2874 | 3137 |
| 17 | 2.0 | 10000 | 9650 | 4910 / 4911 | INF |
| 150 | 4.0 | 5000 | 375150 | 4936 | 5065 / 5066 |
| 25 | 1.41 | infinity | 29492 | 29467 (H - f) | INF |

| # | Do | Pass if |
|---|---|---|
| **M0** (stock or v25, no flashing, 20 min) | Electronic lens, S-AF, shoot RAW+JPEG at 0.5, 1, 2, 5 m (tape) and at two zoom positions or two primes, then one at infinity. `exiftool -a -G1 -s -FocalLength -FNumber -FocusDistance -ZoomStepCount -FocusStepCount -LensModel *.JPG *.ORF` | FocusDistance is present and tracks the tape within 10 %; the **unit** (num / 10 = mm?) is written down; infinity gives 0xFFFFFFFF / "inf". **If it is 0 or flat, #47 stops here (no distance: documented no-go for this lens).** Repeat with a manual lens: expected 0 or stale |
| M1 (stock) | Shoot 3 shots each in A at F2.8, F5.6, F11 and in P; read FNumber | FNumber matches setting 4 in A (confirms 3.1 unit); P / S FNumber is the AE result (confirms 0xC10A) |
| C0 | Flash `e-p1-v26-dofp`, MENU > Setup > FIRMWARE | BODY 2.6 |
| P1 | Electronic lens, A, MF and S-AF: read the probe | `fw_get(0x80CA)` = 1280 at F5.6 (512 at F2.0); focal value equals the EXIF FocalLength of a shot at the same zoom |
| P2 | In P, half-press, change light, zoom | 0xC10A follows the AE aperture in live view, or is stale until a shot (decides 3.1) |
| P3 | Turn the focus ring (MF) and run S-AF before and after half-press | rec+8 changes with the ring, is stable at lock, and agrees with M0 within 10 %; note when it is 0 / -1 |
| P4 | Manual lens (no contacts), then remove the lens | `u16 0x601E754E` = 0; rec+8 value noted; the widget rule hides the row |
| C1 | Probe known-answer line (H / near / far for f 25, F5.6, s 2000) | 7390 / 1577 / 2732 exactly: this is the silicon check of `mulu` / `divu` with a non-zero MDR |
| T1 | Flash `e-p1-v26-dof` with `OV_DEFAULT` including DOF. A mode, lens at 5 positions of the section 6 table (use the measured distance, not the table s, and compare with the calculator) | near and far within 2 % + 1 cm of the calculator at the **reported** distance; at the **true** distance the error is the lens's distance error (record it) |
| T2 | Aperture F2 -> F11 in A, then M; zoom through the range | Text updates within one second; far / near widen with F and narrow with zoom-in |
| T3 | Focus at infinity, then at the closest distance (macro) | `INF` as far limit at infinity; `~` prefix near the minimum distance; no crash |
| T4 | Manual lens, no profile | No DoF text; no hang. With #67 profile + #70 aperture: still no text (no distance), by design |
| T5 | No lens, lens removed while shown, face detection on, magnify x7 / x10, menu, playback, HDMI, sleep and wake | No text where the plane is not ours; no stale pixels after return; no hang |
| T6 | Other overlays on (peaking, zebra, battery, meter) | Rects disjoint, no flicker beyond #49's stage-1 result |
| T7 | Shoot RAW+JPEG, 10 photos, `cd tools && uv run --no-project --with pillow --with rawpy python -I photo_check.py "<card>/DCIM"` | 0 errors; no text in any image |
| T8 | Cadence against v26-ov without the widget (phone slow-motion) | Not slower (the widget adds 3 divisions and about 200 plane bytes) |
| T9 | Regression: `docs/camera-checklist.md` rows 1-13; hold OK at power-on with v25 alone in `DCOLYMP` | All pass; updater runs |

## 7. Cross-spec clashes (for `docs/specs/README.md`)

1. **`ov_user` bit 5** (#49): #46 already names it `DIST`. This spec adds **no bit**: the DoF text is drawn only while DIST is on (D2). A separate DoF toggle would need #49 to widen `ov_user` to u16.
2. **Layout table rects** (#49): DOF {96, 200, 180, 14} next to #46's DIST {8, 200, 84, 14}; both U until #49 step 6.
3. **`0x6F1E0022` / rec 0x601E9910** are read-only here; #46, #67-#70 read the same record. No writer.
4. **Aperture units**: #70 writes FNumber tenths into the shot ctx; this spec reads setting 4 (Av x 256) and #70's `f100`. N1000 = `f100` x 10.
5. **Free space:** 0x6F33E200-0x6F33E3FF claimed (row below). #73 and #74 add no space of their own; they link to the entry table.

### Claimed free space (row for `docs/specs/README.md`)

| Range | Spec |
|---|---|
| 0x6F33E200-0x6F33E3FF (512 B, about 340 B used; no RAM) | #47 depth of field (shared DoF / hyperfocal math for #73, #74) |

## 8. Decide before build

| # | Decision | Options and what decides it |
|---|---|---|
| D1 | **Distance source and unit** | Decided: `dist_mm()` of #46 (0x6F336800). Which of the two records (0x601E75A4 live, 0x601E9910 EXIF) tracks the ring is #46's P3 / P10. If #46 ends as a no-go, this issue closes as a documented no-go |
| D2 | One toggle or two | Recommended: DoF shown only while #46's DIST bit is on (no new bit, one row of #50). Independent toggle needs #49 to widen `ov_user` to u16 |
| D3 | Manual lenses | v1 hides the row (no distance). Option: a preset-distance picker on an Fn value (1, 1.5, 2, 3, 5, 10 m, INF) through #28's builder; costs a value-list entry and a name element. Owner decides if manual-lens DoF matters without a distance sensor |
| D4 | Circle of confusion | 15 um proposed (diagonal / 1440). Alternatives 14.4 um (diag / 1500), 18 um (looser). One word `coc_um` in the module |
| D5 | P / S aperture | 0xC10A if P2 shows it is refreshed in live view; otherwise hide in P / S / auto, show in A / M only |
| D6 | Where the widget code lives | inside #49's `.text` (section 4 row 3) or, by agreement with #46, in its 0x6F336800 run |
| D7 | Text format | `DOF 2.84-3.91M` (proposed). Alternative: two short lines, or near / far in feet |
| D8 | Macro rule | `~` when s < 11 f (proposed). Alternative: hide below 10 f |
| D9 | Version digit and build names | 6 (as s0 / fl08); `e-p1-v26-dofp`, `e-p1-v26-dof` |

## 9. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| The lens reports no usable distance (MFT, adapters, or only after AF) | feature has no input: no-go | **U** (M0) |
| Unit of the poll value differs from mm (x 5 and den 10 in stock) | every DoF wrong by a constant factor | **U** (M0, P3) |
| `divu` with a non-zero MDR behaves differently on silicon | wrong H / near / far, never a hang (no trap used) | I (simulator V; C1 decides) |
| Calling 0x6F1E0022 from the mov task | wrong focal or a stall | I (read-only code, no lock; P1) |
| 0xC10A not live in P / S | stale aperture | U (P2) |
| Aperture of a variable-aperture zoom clamped by the lens | N too small by up to a stop | U (T2) |
| Widget over stock OSD / collisions | cosmetic | U (#49 step 6) |
| 512 B module overruns | builder `ASSERT` stops the build | V |

Rollback: power off, hold OK at power-on with the previous firmware file (stock or v25) on the card. The hook 0x6F52FB4E is in segment B after the card-update decision (V: s0 README, #49 section 7), so the updater runs first. Set Picture Mode to a stock entry before flashing other firmware (README).

## 10. Effort

**M.** Math: S (done in scratch, 284 B). Widget and probe: S each on top of #49. The cost and the risk are in M0 / P3 (the distance) and in waiting for #49 and #46. If #49 is late, the standalone `e-p1-v26-dofp` on the stage-0 base can run the probe and the first camera session without it.
