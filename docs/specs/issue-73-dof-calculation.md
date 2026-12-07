# Spec: issue #73 (ML-07) depth of field calculation, build `e-p1-v26-dofm` (manual-lens inputs on top of #47)

Issue: https://github.com/Ilia/pen-ep-mods/issues/73 (ML-07). Prerequisites named in the issue: ML-01 (#67 profiles), ML-06 (#72 manual distance). Follow-up that reuses it: #74 (ML-08 hyperfocal).
**The math, the module and the electronic-lens widget are already specified in `issue-47-depth-of-field.md` (#47). This file does not repeat them.** It says exactly what #73 adds: the manual-lens inputs, the circle of confusion, units and ranges, the accuracy table (fixed point vs exact), the display rules and the test vectors.
Written 2026-12-08 from static research, after `git pull`. Nothing here is built or camera-tested. Labels: **V** read from the bytes (address given), from a cited spec, or from a scratch Python model of #47's C (said so); **I** inferred; **U** needs a camera measurement or an owner choice.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Stock = `firmware/OLY_E_068_1402_0000_0000.BIN`.

## 0. Verdict

**Feasible, effort S on top of #47, #67, #69, #70 and #72** (M if those are not built: #73 adds no hook and no free space of its own). #47 already holds `dof_calc`, `hyper_calc` and `av_to_n1000` at 0x6F33E200 (V, cited, 284 B simulated) and the electronic-lens widget. What #47 leaves out, and #73 owns (#47 section 3.4 gives #73 the independent-calculator table):

1. the **manual-lens input path** (#47 section 3.1 hides the row for a manual lens; D3 there asked the owner): f from the #67 profile, N from #70's `f100`, s from #72's `man_dist()`;
2. the **units and ranges** contract and the **CoC** decision for Four Thirds (0.015 mm);
3. the **accuracy table** of fixed point vs exact, and the test-vector file both the simulator and pytest read;
4. the **display rules** (estimate marker, far limit above 100 m, near limit 0, precision) so no false precision is shown (AT1).

The one hardware unknown is the same as #47's (the electronic lens distance, #47 M0). The manual path needs no distance sensor: the distance is the owner's estimate from #72 and is labelled as such. So #73 can be camera-tested with a no-contact lens alone.

## 1. Goal and acceptance (from the issue, ML-07)

Calculate approximate near / far DoF from focal length, aperture, distance and a documented circle of confusion; suppress output if an input is missing. Feature off or unavailable = stock behaviour; no new persistent setting.

| Id | Criterion | Pass if |
|---|---|---|
| AT1 | Independent calculator: ordinary distances, infinity, near H, missing / invalid input; no divide-by-zero, overflow or false precision | Section 6.1 vectors: every case within the stated tolerance; INF as `INF`; a `~` prefix when s < 11 f; manual lens shows the `EST` marker; nothing drawn when an input is missing or out of range |
| AT2 | Invalid inputs, incompatible contexts | Section 4 hide rules, each one by simulator case; no hang; widget off = v25 / #49 behaviour; no stock byte, setting or EXIF value changed by #73 |
| AT3 | Regression | `docs/camera-checklist.md` rows 1-13 plus the #47, #67, #69, #70, #72 regressions; `tools/photo_check.py` 0 errors; no text in any JPEG / RAW |
| AT4 | Evidence | sha256 of stock and build, the vector file, exiftool dumps, results in `research_notes/E-P1 depth of field/README.md` and `bodies/e-p1/NOTES.md` |

Non-goals: a distance sensor, focus control, a 35 mm-equivalent display, a new menu row, a new persistent setting, EXIF writes (DoF is on screen only), movie.

## 2. Facts reused (do not re-derive)

| Fact | Where | Label |
|---|---|---|
| `dof_calc(o, f, n1000, c_um, s)`, `hyper_calc`, `av_to_n1000` at 0x6F33E200 (block-0 0x1ACDE0, 512 B claimed, about 340 B used); `u16 coc_um` at +0x18 = 15; INF = 0xFFFFFFFF; `s >= 0x40000000` means infinity (near = H - f); `dof_ok` ranges f 1..2000, N1000 700..99990, c_um 5..50 | #47 sections 3.2, 4 | V (cited) |
| Electronic inputs: f = `call 0x6F1E0022` (a0 = 0x601E9910, mm); N: setting 0x80CA (A / M) or 0xC10A (P / S, U); s = `dist_mm()` 0x6F336800; lens present = `u16 0x601E754E != 0` | #47 section 3.1, #46 | V (cited) |
| Profile (#67): `{u16 key, u16 focal, u16 f100, u16 dist, char name[32]}`, `lens_find()` at 0x6F338020 returns the active profile (0xAF alias) or 0; FOCAL 1..2000 mm; APERTURE `f100` = F x 100, 70..9999, 0 = unknown | #67 sections 3.2, 3.3 | V (cited) |
| `man_dist()` at 0x6F338080 (#72): `u16` cm code, 0 unset, 1..60000 = 0.01..600.00 m, 0xFFFF = infinity, 0 when an electronic lens is present; clobbers d0, d1, a0, a1 | #72 section 3.4 | V (cited) |
| Setting 388 (tag 0x9122, mm, 36 values 8..1000, default 50) is the **profile key** in #67, not a focal length the widget may trust | #67 section 2.1, #69 | V (cited) |
| Font has space, `% + - . / : 0-9` and `A-Z` (`FONT_CHARS`, `research_notes/E-P1 2.6 stage 0/src/font5x7.h:5`), so `EST` and `INF` can be drawn. **`~` is not in the font**, although #47 section 3.2 uses it as the macro prefix (see D3) | font5x7.h | V |
| #46 `dist_fmt` (0x6F336805): below 10 m two decimals (truncated cm), below 100 m one decimal, otherwise `---` | #46 section 3.1 | V (cited) |

## 3. Units, range and circle of confusion

| Quantity | Type, unit | Range accepted | Source |
|---|---|---|---|
| f | u32, mm (true focal length, not 35 mm-equivalent) | 1..2000 | electronic `0x6F1E0022`; manual `profile.focal` |
| N | u32, F-number x 1000 | 700..99990 | electronic `av_to_n1000(Av x 256)` (N = 2^(Av/2)); manual `profile.f100 x 10` (70..9999 maps exactly onto 700..99990) |
| s | u32, mm | f < s <= 600,000, or the INF sentinel 0x40000000 | electronic `dist_mm()`; manual `man_dist()` cm x 10; 0xFFFF -> 0x40000000 |
| c | u32, micrometre | 5..50; build constant 15 | `coc_um` word of #47 |
| H, near, far | u32, mm; 0xFFFFFFFF = INF | | `dof_calc` |

The formulas are the issue's `H = f^2 / (N c) + f` and the exact thin-lens limits near = s (H - f) / (H + s - 2f), far = s (H - f) / (H - s) (far = INF when s >= H). Every intermediate fits: worst case f 2000, N 0.7, c 5 gives H = 1.14e9 < 2^32 (V, scratch Python model of #47's C, 2026-12-08).

**Circle of confusion (decision D1, proposed 0.015 mm).** The E-P1 sensor is Four Thirds, 17.3 x 13.0 mm, diagonal 21.6 mm (I, public specification; the firmware does not hold it). Diagonal / 1442 = 0.0150 mm. 0.015 mm is the value Four Thirds / Micro Four Thirds depth-of-field calculators use (I). It is one word, `coc_um`. It is the same for 4:3, 3:2 and 16:9 crops and for JPEG and RAW (I: a crop changes the framing, not the sensor), and it is not the pixel pitch (about 4.3 um, I): at 0.015 mm the blur disc is about 3.5 pixels, a print-size criterion, not a pixel-peeping one. Alternatives: 0.0144 (diagonal / 1500), 0.018 (looser). The on-screen text must not claim more than "approximate".

**Manual-lens focal length (decision D2).** The profile `focal` field is the true mm of the lens the owner typed in `LENSES.TXT`. For an adapted lens that is the lens's marked focal length (the same number the owner sets in IS FOCAL LENGTH, which #67 uses as the key). Do **not** read setting 388 directly for DoF: the default 50 would show a plausible but wrong DoF for an untouched camera. No profile = hidden.

## 4. Input resolver (the code #73 adds)

One function in #47's widget (`.text` of #49, #47 section 4 row 3): `dof_inputs(struct dof_in *i)` returns 0 = hidden, 1 = electronic, 2 = manual (estimate). It writes `*i` only on success, reads only, never writes to the camera.

```
if (*(u16*)0x601E754E != 0)            /* electronic lens: #47 section 3.1, unchanged */
    f = fw_focal(); n = av_to_n1000(av); s = dist_mm(); kind = 1
else                                    /* no contacts: #73 */
    p = lens_find();           if (!p)               hide
    f = p->focal;              if (f < 1 || f > 2000) hide
    if (p->f100 < 70 || p->f100 > 9999)              hide      /* 0 = unknown */
    n = p->f100 * 10
    c = man_dist();            if (c == 0)           hide
    s = (c == 0xFFFF) ? 0x40000000 : (c > 60000 ? hide : c * 10)
    kind = 2
if (kind != 0 && s != INF_SENTINEL && s <= f)        hide      /* focus inside the focal length */
```

Notes: an electronic lens never takes this path (precedence, as #72 / #70 require). A removed lens or a missing card (no table) hides the row. `lens_find` clobbers d0, d1, a0, a1 and keeps d2, d3, a2, a3; the widget already saves what it needs (V cited, #67). No state is stored: every pass recomputes (stateless, as #47).

### 4.1 Display rules (decide D3 to D6 before build)

| Case | Text (scale 2, same rect as #47: x 96, y 200, w 180, h 14) |
|---|---|
| electronic lens | `DOF 2.84-3.91M` (#47) |
| manual lens (estimate) | `EST 2.62-3.49M`: `EST` replaces `DOF` so the width does not grow (15 characters = 180 px) |
| far limit infinite | `EST 4.80-INF` (no unit letter after INF) |
| s < 11 f (macro) | marker undecided (D3): `~` as written in #47 cannot be drawn with the current font |
| near or far >= 100 m | whole metres, `10.2-471M`; far >= 10,000 m prints `INF` (an effectively infinite far limit; #46's `dist_fmt` would print `---`, which reads as "unknown") |
| near 0 (only when H - f truncates to 0: f about 1 to 3 mm at small apertures) | print `0.00`, not hidden; unreachable for real lenses (f >= 8) |

Truncation (decision D5): #46's `dist_fmt` truncates to a whole cm. For near that is optimistic by up to 1 cm, for far conservative by up to 1 cm. Fine at the 0.9 % level of section 5; it is the display resolution, stated in the README.

## 5. Accuracy: fixed point vs exact (V: scratch Python model of #47's C, 2026-12-08; simulator V is #47 section 5.1)

Model operations are the C's: `muldiv` = 64-bit product, divide, INF on 32-bit overflow; `av_to_n1000` = 33-entry Q12 table with 4-bit linear interpolation. Exact = Python floats, same formulas, c = 0.015 mm.

| Input path | Check | Result |
|---|---|---|
| Electronic N | `av_to_n1000` vs 1000 x 2^(Av/512), all 27 setting-4 values (Av 0..3328 step 128) | worst 0.020 % |
| Electronic N | same, every Av 0..3328 | worst 0.066 % |
| Manual N | `f100 x 10` | exact (no rounding) |
| Sweep, electronic (25 aperture values F1.4..F90, f 8..300 mm, s from 2 f to 0.8 H, s up to 600 m, H > 1 m, 8,849 cases) | H | worst 0.082 % |
| same | near and far, near >= 100 mm | near worst 0.93 %, far worst 0.88 % |
| same | near and far, near >= 1 m | near worst 0.10 %, far worst 0.14 % |
| same | all cases (includes near of about 15 mm: 1 mm = 6 %) | near worst 6.0 %, far worst 2.5 % (the 1 mm quantisation, not the math) |
| Sweep, manual (f100 for F1.0 to F22, same grid, 5,454 cases) | H / near / far | 0.073 % / 6.1 % (same 15 mm case) / 2.5 % |
| Far limit with s > 0.8 H | ill conditioned: 1 mm of H moves far by percent | not compared; at s >= H (fixed-point H) far is INF where exact is finite and huge (50 mm, F8, s = H: exact far 1.3e9 mm) |

Single cases (fixed / exact, mm). Electronic rows use N = 2^(Av/2): **the camera's "F5.6" is Av 1280 = N 5.657**, so a calculator set to exactly 5.6 gives H 7,461 instead of 7,390 for 25 mm (1 % apart: compare with 5.66).

| Lens | f, N, s | H | near | far |
|---|---|---|---|---|
| EL | 25, F5.66, 2000 | 7390 / 7390.7 | 1577 / 1577.1 | 2732 / 2732.7 |
| EL | 25, F5.66, 500 | 7390 / 7390.7 | 469 / 469.7 | 534 / 534.5 |
| EL | 14, F5.66, 1000 | 2323 / 2323.9 | 700 / 700.8 | 1745 / 1744.8 |
| EL | 45, F2.0, 3000 | 67545 / 67545.0 | 2874 / 2874.2 | 3137 / 3137.3 |
| EL | 17, F2.0, 10000 | 9650 / 9650.3 | 4910 / 4910.9 | INF / INF |
| EL | 150, F4, 5000 | 375150 / 375150.0 | 4936 / 4936.2 | 5065 / 5065.5 |
| EL | 25, F1.41, INF | 29492 / 29487.8 | 29467 / 29462.0 | INF |
| EL | 12, F2.0, 300 | 4812 / 4812.0 | 283 / 283.0 | 319 / 319.1 |
| MAN | 50, F1.8, 1000 | 92642 / 92642.6 | 989 / 989.8 | 1010 / 1010.4 |
| MAN | 50, F8, 3000 | 20883 / 20883.3 | 2627 / 2627.9 | 3494 / 3494.9 |
| MAN | 35, F2, 1500 | 40868 / 40868.3 | 1448 / 1448.0 | 1555 / 1555.8 |
| MAN | 85, F1.4, 2000 | 344132 / 344132.6 | 1988 / 1988.9 | 2011 / 2011.2 |
| MAN | 28, F2.8, 10000 | 18694 / 18694.7 | 6517 / 6518.0 | 21469 / 21469.1 |
| MAN | 135, F2.8, 5000 | 434063 / 434063.6 | 4944 / 4944.6 | 5056 / 5056.7 |
| MAN | 24, F8, INF | 4824 / 4824.0 | 4800 / 4800.0 | INF |
| near H | 50, F8, s = H - 1000 | 20883 | 10185 / 10186.0 | 414222 / 414091.1 |
| near H | 50, F8, s = H | 20883 | 10441 / 10441.6 | INF (exact 1.3e9) |
| edge | 50, F8, s = f | | 0 | 50 |
| edge | 50, F8, s = f + 1 | | 50 / 51.0 | 51 / 51.0 |

The macro caveat of #47 stays: thin-lens formulas, no pupil magnification; below 11 f the text is "about" and not claimed accurate (I).

## 6. Test plan (before any camera)

### 6.1 Test vectors and host model

1. `research_notes/E-P1 depth of field/vectors.json`: the table of section 5 (19 rows) plus the 8 rows of #47 section 6, plus the invalid-input rows below. Each row: `f, n1000, c_um, s, near, far, h, tol`. Generated by the **float** reference (`tools/dof_model.py`, exact formulas), never by the C, so a wrong C cannot make its own expectation. The simulator harness (#47 5.1) and `test_dof_model.py` both read it. Tolerance per row: 1 mm + 1 % (near, far >= 100 mm), 0.1 % (H).
2. `tools/dof_model.py`: `exact(f, n, c, s)` (floats), `fixed(f, n1000, c_um, s)` (twin of #47's C, same operations), `av_to_n1000`, `fmt_range(near, far, kind)` (section 4.1). pytest: fixed vs exact over the section 5 sweep (assert the table's bounds), boundary cases (s = f, f + 1, H - 1, H, H + 1, 0x3FFFFFFF, 0x40000000), `fmt_range` for every branch (`0.98`, `9.99` / `10.0`, `99.9` / `100`, `9,999` m / `10,000` m).
3. Invalid input rows (no value shown): no profile; focal 0 / 2001; `f100` 0 / 69 / 10000; `man_dist` 0 / 60001 / 0xFFFE; s <= f; electronic lens present with a profile and a distance (electronic wins); `0x601E754E` = 0 and `lens_find` = 0.
4. Simulator (#47's `mn10300-elf-run` rig, fakes of `lens_find`, `man_dist`, `fw_get`, `0x6F1E0022`, `dist_mm`): `dof_inputs` for every row of 3 and every valid row, register / stack canaries (d2, d3, a2, a3, sp preserved), no store outside `*i`, same result on two passes.
5. Mutation: the text mutator of #47 5.1 over `dof_inputs` and `fmt_range` (every comparison, the `x 10`, `0xFFFF`, `60000`, `2000`, `70`, `9999`, the `0x40000000`): target >= 95 %, each survivor a missing vector or a stated equivalent. `mutmut` on `tools/dof_model.py` and the builder (target >= 90 %). The 3 survivors of #47 5.1 stay the only accepted equivalents.
6. CRAP (threshold 30): `dof_inputs` complexity about 12 -> split into `electronic_in` and `manual_in` (each <= 8); `fmt_range` <= 8 via `fmt_m` (shared with #47). No C coverage tool: report complexity and say coverage comes from the vector list; Python files with coverage.py + radon.
7. Builder pytest `test_build_dofm.py`: op list = ops of `e-p1-v26-dof` + the ops of `e-p1-v26-mfdist` (which carries #67; with #69 / #70 when built) + the widget change only; no op in ranges claimed by other specs; `make.py apply` + `verify` differ from stock only at listed sites.

### 6.2 Build

Build spec **`builds/e-p1-v26-dofm.json`** (new; never edit an existing one) = merge of `e-p1-v26-dof` (#47) and `e-p1-v26-mfdist` (#72 stage A, carries #67 and, when merged, #69 / #70). `build_dofm.py` in `research_notes/E-P1 depth of field/` imports both builders' helpers, relinks the widget `.text` with `dof_inputs`, asserts every `expect`, asserts the claimed ranges. Until a merged base exists the build cannot be made (decide D7).

## 7. Camera test checklist (owner)

Setup: language English, RAW+JPEG, a manual lens on an adapter (state it), tape measure, exiftool, `LENS/LENSES.TXT` with `HELIOS 44-2,58,2,,3` style lines (#67 / #72 grammar). Needs #47's M0 result for the electronic part.

| # | Do | Pass if |
|---|---|---|
| C0 | Flash `e-p1-v26-dofm`, MENU > Setup > FIRMWARE | BODY 2.6 |
| C1 | #47 probe known answer (25 mm, F5.66, 2000 mm: H 7390, near 1577, far 2732) | exact (silicon check of `mulu` / `divu`; owned by #47 C1) |
| M1 | Profile 50 mm, F1.8, DIST 1.0; select it (IS FOCAL LENGTH key 50), A or M mode, DIST row on | `EST 0.98-1.01M` |
| M2 | Profiles: 50 mm F8 DIST 3.0; 35 mm F2 DIST 1.5; 85 mm F1.4 DIST 2.0; 28 mm F2.8 DIST 10; 135 mm F2.8 DIST 5; 24 mm F8 DIST INF; 50 mm F8 DIST 20 | `EST 2.62-3.49M`, `EST 1.44-1.55M`, `EST 1.98-2.01M`, `EST 6.51-21.4M`, `EST 4.94-5.05M`, `EST 4.80-INF`, `EST 10.2-471M` (each within 1 cm, or 1 % at >= 10 m) |
| M3 | Compare M1-M2 with an independent calculator set to Micro Four Thirds / CoC 0.015 mm, the same f, F, distance | near / far agree within 1 % + 1 cm |
| M4 | Empty APERTURE, empty DIST, no profile selected, FOCAL 0 line | no text each time; no hang; other overlays unchanged |
| M5 | Change the key (IS FOCAL LENGTH) between two profiles; edit the file and reload | text follows the profile within one second; no stale pixels |
| M6 | Attach an electronic lens with a profile still selected | the electronic text (`DOF`, not `EST`) or nothing; the profile never overrides it |
| M7 | Shoot 10 RAW+JPEG with the row on; `cd tools && uv run --no-project --with pillow --with rawpy python -I photo_check.py "<card>/DCIM"` | 0 errors; no text in any image; EXIF identical to `e-p1-v26-mfdist` (DoF is not written) |
| R | `docs/camera-checklist.md` rows 1-13; #47 T1-T9; #67, #70, #72 camera lists; hold OK at power-on with the previous file in `DCOLYMP` | all pass; updater runs |

## 8. Decide before build

| # | Decision | Options and what decides it |
|---|---|---|
| D1 | CoC | 0.015 mm proposed (Four Thirds, diagonal / 1442). Alternatives 0.0144, 0.018. Owner confirms; one word |
| D2 | Manual focal length | Profile `focal` only (proposed). Option: raw setting 388 when no profile is selected (shows DoF for the default 50 mm silently: not recommended) |
| D3 | Macro and estimate markers | `~` is not in `FONT_CHARS` (V). Either add a glyph to the font (needs a free 5x7 bitmap, the builder asserts it), or use `.` before the numbers for macro, or hide below 10 f. Estimate marker `EST` replaces `DOF` (proposed); alternative a trailing `E` |
| D4 | Far limit >= 100 m | Whole metres, INF from 10 km (proposed); or #46's `---` (reads as unknown); or `INF` from 100 m (wrong for a finite far limit) |
| D5 | Rounding | Truncate (proposed, #46's `dist_fmt`); or near rounds up and far rounds down (conservative, needs its own formatter, about 30 B) |
| D6 | Whether the row shows with the DIST bit only | Inherited from #47 D2: no new `ov_user` bit. A manual-lens user may want DoF without the distance row: the bit would then need #49's widening to u16 |
| D7 | Which base spec | `e-p1-v26-dofm` needs a merged `dof` + `mfdist` base that does not exist. Options: build #47 and #72 first and merge; or write #73's resolver into a stand-alone `dofm` that links both modules |
| D8 | Hide rule when `man_dist` is 0 but the profile has focal and aperture | Hide (proposed, no distance = no DoF). Option: show only H (hyperfocal, which needs no distance) as `H 6.43M` for #74's text |

## 9. Cross-spec clashes and free space

Clash index (for `docs/specs/README.md`):

1. **#47 section 3.1 manual column** says "hidden (D3)". #73 replaces it with section 4 above; #47's widget and #73's `dof_inputs` are one function. Merge into #47's file when #47 is built.
2. **`man_dist()` unit** (#72: cm, 0xFFFF = INF) vs `dist_mm()` (#46: mm, 0xFFFFFFFF = unknown). #73 calls `man_dist()` directly and converts once (`c x 10`, 0xFFFF -> 0x40000000). If #46 adds the manual branch to `dist_mm()` (#72 section 3.4) the widget must call only one of them, not both.
3. **#46 `dist_fmt` > 100 m prints `---`**: not usable for a finite far limit (D4). #46 and #73 share one formatter; add a whole-metres branch to it.
4. **`ov_user` bit 5** (DIST): no new bit (D6). **Layout rect** {96, 200, 180, 14}: unchanged from #47.
5. **#70 FNumber den 10 / #67 den 100**: #73 reads `f100` from the profile, not the EXIF value, so it is unaffected.
6. **Font:** if D3 adds a glyph it is a change to the shared `font5x7.h` (every text widget).

Claimed free space (row for `docs/specs/README.md`): **none of its own.** #73 uses #47's 0x6F33E200-0x6F33E3FF module as is (no new entry) and adds about 160 B (I, `dof_inputs` plus `fmt_range` changes) to #47's widget budget inside #49's `.text` (assert 0x1000). If that does not fit, the sub-range **0x6F33E360-0x6F33E3FF (160 B)** at the end of #47's 512 B is the only place proposed (I: #47 uses about 340 B = up to 0x6F33E354); it needs #47's agreement and a linker `ASSERT`. Checked 2026-12-08 after `git pull`: no other spec claims 0x6F33E200-0x6F33E3FF except #47; neighbours #68 0x6F33E100-0x6F33E1FF, #32 0x6F33E400-0x6F33E7FF.

| Range | Spec |
|---|---|
| none (reuses #47 0x6F33E200-0x6F33E3FF; fallback 0x6F33E360-0x6F33E3FF, 160 B, by agreement) | #73 DoF calculation |

## 10. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| Manual distance is the owner's guess (#72) | DoF only as good as the estimate; the `EST` marker says so | I |
| CoC choice | all limits scale about linearly with c (H is 1/c); 0.015 vs 0.018 moves H by 17 % | I |
| `lens_find` called from the mov task every pass | extra work per frame; it is a table scan of up to 8 entries | I (T8 of #47 measures cadence) |
| Lens-reported distance unknown or in another unit (electronic path) | same no-go as #47 M0 | U |
| `~` glyph missing | macro marker needs D3 | V |

Rollback: power off, hold OK at power-on with the previous firmware file (stock or v25) on the card; the hook 0x6F52FB4E is after the card-update decision (V, #47 section 9). #73 changes no persistent setting.

## 11. Effort

**S** for #73 itself (resolver, formatter, vectors, host model). **M** end to end if #47, #67, #69, #70 and #72 are built first, because the build spec merges all of them.
