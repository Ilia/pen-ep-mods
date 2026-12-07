# Spec: issue #74 (ML-08) hyperfocal distance indicator, build `e-p1-v26-hyper`

Issue: https://github.com/Ilia/pen-ep-mods/issues/74 (ML-08). Prerequisite named in the issue: ML-07 (#73, DoF calculation). Builds on `issue-47-depth-of-field.md` (shared DoF / hyperfocal math at 0x6F33E200, focal-length getter, aperture), `issue-46-focus-distance-indicator.md` (`dist_fmt`), `issue-49-overlay-compositor.md` (text widgets, `ov_user`), `issue-67-manual-lens-profiles.md` (+ #69, #70: manual focal length and aperture), `issue-72-manual-focus-distance.md` (not needed here).
Written 2026-12-08 from static research. Nothing here is built or camera-tested. Labels: **V** read from the stock bytes (address given), from a scratch model run (said so) or from a cited spec; **I** inferred; **U** needs a camera measurement or an owner choice.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Stock = `firmware/OLY_E_068_1402_0000_0000.BIN`. Issue #73 has no spec file yet; its role (the DoF math) is played by #47's module.

## 0. Verdict

**Feasible, effort S on top of #47 + #49 (M if those are not built).** No new hook, no new setting, no menu text, no RAM, no Fn value. The hyperfocal distance H needs only focal length and aperture, **not a focus distance**. So this feature (a) does not depend on #46's open go / no-go on the lens distance cell, and (b) can work on **manual lenses** that have a #67 profile with FOCAL and APERTURE. The near limit when focused at H is exactly H / 2 and the far limit is infinity (section 3.2), so everything shown comes from one call, `hyper_calc`, already reserved in #47's entry table.

## 1. Goal and acceptance (from the issue, ML-08)

Display the estimated hyperfocal distance and the near / far limits when focused at it, from the current valid focal length and aperture. No automatic lens movement. Unknown input hides the output. Feature off or unavailable: stock behaviour and stored settings unchanged; no new persistent setting.

| Id | Criterion | Pass if |
|---|---|---|
| AT1 | Reference values across lens / aperture combinations; update when focal length or aperture changes; unknown fields hide output; no lens movement | Section 6 table: 8 cases equal the calculator within 1 mm of H; text changes within one second of a zoom or aperture change; nothing drawn when f, N or lens is missing; no lens command issued (read-only) |
| AT2 | Invalid inputs, incompatible contexts, feature off | No lens, manual lens without profile or without APERTURE, face detection, menu, playback, magnify, HDMI: no text, no hang, no setting changed; toggle off = v25 / #49 behaviour |
| AT3 | Regression (`docs/camera-checklist.md` rows 1-13) | All pass; `tools/photo_check.py` 0 errors; no text in any JPEG / RAW |
| AT4 | Evidence | sha256 of stock and build, exiftool dumps of the test shots, results table in `research_notes/E-P1 depth of field/README.md` and `bodies/e-p1/NOTES.md` |

Non-goals: focus control or a "focus here" action, a distance source, new menu rows, new persistent settings, movie, a different CoC per lens.

## 2. What #74 adds on top of #47 (and what it only reuses)

| Piece | Source | Status for #74 |
|---|---|---|
| Fixed-point math: `muldiv`, `av_to_n1000`, `hyper_calc` (H only) | #47 section 4 row 2, module 0x6F33E200-0x6F33E3FF: `jmp` slots at +0x00 `dof_calc`, +0x08 `av_to_n1000`, +0x10 `hyper_calc`, `u16 coc_um` (15) at +0x18 | **reused, not changed.** `hyper_calc` is counted in #47's budget (about 40 B) but its C is not in #47's reference module and its prototype is not fixed: see decide D2 |
| Focal length of an electronic lens: `call 0x6F1E0022` with a0 = 0x601E9910 (mm in d0) | #47 section 2.2 | reused (V) |
| Aperture: mode A / M `av_to_n1000(fw_get(0x80CA))`, other modes `fw_get(0xC10A)` (U) | #47 section 2.1 / 3.1 | reused |
| Lens-present cell `u16 0x601E754E` | #67 / #47 | reused (V) |
| `dist_fmt` 0x6F336805 (metres, 2 decimals below 10 m, 1 below 100 m, else `---`) | #46 section 3.1 | reused for values below 100 m; **not enough** above (section 3.4) |
| Text widget, layout table, `ov_user` bit 5 (DIST) | #49 / #46 / #47 | one more row, no new bit (D1) |
| Manual-lens inputs: `lens_find()` 0x6F338020, profile `focal` (+2, mm) and `f100` (+4, 0 = unknown) | #67 section 3.3 / 3.4, #70 | reused, read-only; the **only** manual-lens path (section 3.1) |
| **New in #74:** the widget `hyp_widget` (inputs, validation, two-value text), the wide-range metre formatter `hyp_fmt`, the row `HYP` in the layout table, 5 glyphs (H, I, N, F, `~`) if not already in the shared font, one 512 B code run | this spec | about 250-300 B of C |
| **New in #74:** hyperfocal near limit rule `near = H / 2`, far = INF; no call to `dof_calc` | section 3.2 | V (scratch model) |

## 3. Design

### 3.1 Inputs (a row is hidden unless f, N and c are valid)

| Input | Electronic lens (`u16 0x601E754E != 0`) | Manual lens (`== 0`) |
|---|---|---|
| f (mm) | `call 0x6F1E0022` (a0 = 0x601E9910), valid 1..2000. **Never call it when the lens cell is 0** (the function reads lens records through 0x6F1CF5C9, which returns 0 for no lens: I) | `lens_find()` non-zero: `p->focal` (u16 at +2), valid 1..2000; else hidden. Setting 388 alone is **not** enough (no aperture, no way to know it is a manual lens profile) |
| N x 1000 | A / M (`fw_get(0xC011)` 4 / 6): `av_to_n1000(fw_get(0x80CA) & 0xFFFF)`; P / S / auto / ART: `av_to_n1000(fw_get(0xC10A) & 0xFFFF)` (U, #47 P2); valid 700..99990 | `p->f100 * 10`, valid when `f100` 70..9999; `f100 == 0` (APERTURE empty) hidden. **Setting 4 is not used for manual lenses** (whether the camera lets a no-contact lens set it is U, #70 M3) |
| c (um) | word at 0x6F33E218 (`coc_um`, 15), valid 5..50 | same |
| Marker | none | text prefix `~` = owner-entered, not telemetry (issue: label manual input). Same glyph #47 uses for macro: D5 |

Validation duplicates #47's `dof_ok` ranges (f 1..2000, N 700..99990, c 5..50) in the widget because `dof_ok` lives in #47's widget, not in its entry table (D2 offers exporting it instead). `av_to_n1000` returning INF (Av above 4096), or H = INF, hides the row.

### 3.2 Math (one call)

```
H     = f*f*1e6 / (N1000 * c_um) + f      (hyper_calc, mm, #47 section 3.2)
near  = H / 2                              (focused at H)
far   = INF
```
Why `H / 2` and not `dof_calc(s = H)`: with s = H the #47 formulas give near = H(H-f) / (2(H-f)) = H / 2 and far = INF. **V (scratch model, 2026-12-08):** over 100,000 random (f, Av, c = 15) cases from #47's `dof.py` the model's `near` at s = H equals `H >> 1` in every case (max difference 0 mm) and `far` is always INF. So no second call, no second validation, no `dof_calc` dependency. The shown near limit is therefore H / 2 truncated to 1 cm.
Accuracy: the same as #47 (N within 0.07 %, H within 0.1 %, V from its model). The **input** error dominates: 0x6F1E0022 ends with `lsr 1` of half-mm values (V, #47 section 2.2), so f is truncated to whole mm, up to 0.5 mm low; H scales with f squared, so about 7 % low at 14 mm, 3 % at 25 mm (I; U whether the value is already rounded: same number as the EXIF FocalLength, so M0 shows it).
Macro: not relevant (H is far above 11 f for any real f / N).

### 3.3 Text and layout

Text `H7.39M 3.70-INF` (H with `M`, the near limit without unit, `-INF`). 15 characters at scale 2 (12 px each) = 180 px; with the manual prefix `~` 16 characters = 192 px. Rect in #49's layout table: **HYP {x 8, y 184, w 192, h 14}** (I): disjoint from DIST {8, 200, 84, 14}, DOF {96, 200, 180, 14}, METER {100, 216, 120, 14}, the stage-0 label {8, 108}, BATT (top right). The AF frame zone (centre, about x 100-220, y 80-160) is above it. Stock OSD collisions at y 184: **U** (#49 step 6 fixes the rects). Redrawn every pass by #49 (stateless).

### 3.4 Formatter `hyp_fmt` (new, about 50 B)

`dist_fmt` prints `---` from 100 m, but H at 150 mm F8 is 187 m and at 300 mm F8 750 m, so the row would be useless on telephoto. `hyp_fmt(buf, mm)`: below 100,000 mm call `dist_fmt` (0x6F336805, 2 decimals below 10 m, 1 below 100 m); 100 m to 9,999 m integer metres (`187`, `750`); 10 km and above: row hidden. The `M` suffix is added by the widget for H only. Glyph set needed: `0-9 . - M H I N F ~` (11 digits and symbols, 5 letters). Per #47 section 2.4 the stage-0 font has `0-9 . - / A-Z %` (V, cited): it has H, I, N, F, M but **no `~`**; #47 already needs `~` for its macro prefix, so one 7 B glyph serves both (D5). #46's own 13-glyph table has no H, I, N, F: if the shared font is not in the link, #74 adds 4 x 7 B.

### 3.5 Where it draws and what turns it on

The widget is called by #49's text stage like #46's `dist_widget` (0x6F33680A): a fixed entry **0x6F337000** (`jmp hyp_widget`) in its own run, so it does not grow #49's `.text` assert (0x1000, already raised to 0x1400 by #53). Drawn only while `ov_user` bit 5 (DIST) is on (D1): no new bit, no #50 row. A manual-lens user who wants only H still enables DIST; the DIST row then shows `---` (no distance) or #72's estimate.

## 4. Patch sites and new code

Base: **`builds/e-p1-v26-dof.json`** (#47 feature build on #49's `e-p1-v26-ov`, with #46's `dist` module) once it exists; for the manual path also #67's `e-p1-v26-lens` (+ #70 `lensfno`). Until then the standalone build starts from **`builds/e-p1-v26-s0.json`** (195 ops, camera-passed) + #47's row 2 module + this spec's rows, drawing through the s0 text path. New spec only: `builds/e-p1-v26-hyper.json` (never edit an existing one).

| # | Address | Block-0 offset | Stock -> new | Size | Label |
|---|---|---|---|---|---|
| 1 | **0x6F337000-0x6F3371FF** (claimed, 512 B) | **0x1A5BE0** | 0xFF x 512 -> `jmp hyp_widget` at +0x00, widget (inputs, validation, text), `hyp_fmt`, `hyp_text`, glyphs if needed | **budget 512 B; estimate 250-300 B** | I (size), V (free) |
| 2 | #49's layout table and `ov_effective` (in #49's `.text` op) | in #49's op | one row `HYP` {8, 184, 192, 14, bit 5} and the call `0x6F337000` | about 12 B in #49's link | I |
| 3 | #47's module 0x6F33E200 | - | **none** (reads `jmp` slot +0x10 and word +0x18) | 0 | V (claimed by #47) |
| 4 | Hooks, settings, menus, Fn values, element ids, RAM, stock bytes | - | **none** | 0 | V |

Free-space proof (2026-12-08, after `git pull`, HEAD c41ee1b + the uncommitted README / #58 edits): block 0 bytes 0x6F336C00-0x6F337FFF (offsets 0x1A57E0-0x1A5FDF) are all 0xFF in the stock BIN; no op of any of the 61 `builds/*.json` (every op, `new` and `parts`, 8,505 ops) overlaps 0x6F336C00-0x6F337FFF; the only 32-bit word in block 0 with a 0x6F / 0xAF / 0x2F / 0xEF alias into that range is at offset 0x15EA47 (0xEF337FB3, an address near the top, outside 0x6F337000-0x6F3371FF; U whether it is data); no spec in `docs/specs/` names 0x6F337xxx (neighbours: #46 0x6F336800-0x6F336BFF, #67 0x6F338000+). 0x6F336C00-0x6F336FFF is left free and unclaimed. The builder re-asserts all of this.
Reads (no writes): lens cell 0x601E754E, record 0x601E9910 through 0x6F1E0022, settings tags 0x80CA / 0xC10A / 0xC011 through `fw_get` 0x6F1C0401, profile table 0xAF339500+ through `lens_find`.

## 5. Builder, tests, mutation, CRAP (before any camera)

1. `research_notes/E-P1 depth of field/build_hyper.py` (pattern of #47's `build_dof.py` and `E-P1 2.6 stage 0/build_s0.py`): loads the base spec, asserts every `expect`, assembles `src/hyper.c`, `src/entry.S`, links `hyper.ld` at 0x6F337000 with `ASSERT(SIZEOF(.text) <= 0x200)` and `ASSERT(SIZEOF(.bss) == 0)`, asserts the run is 0xFF and unreferenced in stock and in every `builds/*.json`, writes `builds/e-p1-v26-hyper.json`.
2. pytest `test_build_hyper.py`: op list = base ops + the named ops only; `jmp` slot decodes to `hyp_widget`; code inside 0x6F337000-0x6F3371FF; no op in ranges claimed by other specs; `make.py apply` + `verify` differ from stock only at listed sites.
3. Simulator tests (`mn10300-elf-run`, #47 / #67 rigs): fakes for `fw_get`, 0x6F1E0022, `lens_find`, `hyper_calc` (real C of #47), `dist_fmt`. Cases: every hide rule (lens cell 0 with and without profile, `f100` 0, f / N / c out of range, `av_to_n1000` = INF, H >= 10 km), the 8 table rows below, `hyp_fmt` at 9.99 / 10.00 / 99.99 / 100.0 / 999 / 9999 / 10000 m, text with and without `~`, plane writes only inside the rect, d2 / d3 / a2 / a3 / sp preserved, same output on two passes, **0x6F1E0022 never called when the lens cell is 0** (fake counts calls).
4. Mutation: the text mutator of #47 section 5.1 over `hyper.c` (target >= 95 %, every survivor a missing test or a stated equivalent); `mutmut` for `build_hyper.py`. Expected equivalents to check: the `>=` / `>` at range edges that no input hits (add edge cases first).
5. CRAP (threshold 30): widget functions <= 8 each (`hyp_inputs_el`, `hyp_inputs_man`, `hyp_fmt`, `hyp_text`, `hyp_stamp`); coverage from the simulator cases (no C coverage tool: report complexity, say coverage is derived from the case list); `build_hyper.py` with coverage.py + radon.
6. `python3 -I tools/release_check.py` only after a pin.

## 6. Camera test checklist (owner)

Setup: English, RAW+JPEG, empty card, exiftool, one electronic lens (state its model), ideally a zoom, a second one, and a manual lens on an adapter. Reference values (c = 15 um; H from #47's table and model, H / 2 = floor):

| f (mm) | Av (setting 4) | N | H (mm) | H / 2 (mm) |
|---|---|---|---|---|
| 12 | 1024 | 4.0 | 2412 | 1206 |
| 14 | 1280 | 5.66 | 2323 | 1161 |
| 17 | 512 | 2.0 | 9650 | 4825 |
| 25 | 1280 | 5.66 | 7390 | 3695 |
| 25 | 256 | 1.41 | 29492 | 14746 |
| 45 | 512 | 2.0 | 67545 | 33772 |
| 150 | 1024 | 4.0 | 375150 | 187575 |
| 300 | 1536 | 8.0 | 750300 | 375150 |

The model rows are V (scratch model); the camera shows them with 1 cm resolution (7.39 m, 3.69 m ...; 3695 mm prints `3.69` because the display truncates).

| # | Do | Pass if |
|---|---|---|
| M0 | Shared with #47 M0 / M1 (stock or v25, no flashing) | FocalLength and FNumber of shots match the lens and setting 4; whole-mm rounding of FocalLength noted |
| C0 | Flash `e-p1-v26-hyper`, MENU > Setup > FIRMWARE | BODY 2.6 |
| T1 | Electronic prime, A mode, F2.8 / F5.6 / F11, DIST on | HYP row = calculator H (and H / 2) for the lens focal and the set aperture, within 1 cm; text updates in under one second |
| T2 | Zoom lens, zoom through the range at fixed F | H follows f squared; the value at each stop matches a calculator using the **EXIF** FocalLength of a shot there (U zoom is live) |
| T3 | P mode, half-press, change light | N follows the AE aperture in live view or is stale until a shot; record which (decides #47 D5) |
| T4 | Turn the focus ring, AF, MF, lens with no distance | **H does not change and stays shown** (no distance dependence); with #46 / #47 on, the DIST / DOF rows keep working beside it, rects disjoint |
| T5 | Manual lens on an adapter, no profile; then a profile line with FOCAL and APERTURE selected through IS FOCAL LENGTH (#67) | no row; then `~H...` with the profile's values; APERTURE empty: no row; switch key: row changes; attach an electronic lens: its own row, no `~` |
| T6 | Practical: prime at about 25 mm, F5.6 (H 7.39 m): focus by tape at H, shoot a target at H / 2 and a distant one; 100 % view | both acceptably sharp (subjective, 15 um is about 3.5 pixels) |
| T7 | No lens, lens removed while shown, face detection, magnify x7 / x10, menu, playback, HDMI, sleep and wake | no text where the plane is not ours; no stale pixels; no hang |
| T8 | Other overlays on (peaking, zebra, meter, battery, DIST, DOF) | rects disjoint (HYP at y 184); no flicker beyond #49's result; note any stock OSD item at y 184-198 |
| T9 | RAW+JPEG, 10 photos, `cd tools && uv run --no-project --with pillow --with rawpy python -I photo_check.py "<card>/DCIM"` | 0 errors; no text in any image |
| T10 | Cadence against v26-ov without the widget (phone slow motion) | not slower (one division and about 150 plane bytes more) |
| T11 | Regression: `docs/camera-checklist.md` rows 1-13; hold OK at power-on with v25 on the card | all pass; updater runs |

## 7. Cross-spec clashes (for `docs/specs/README.md`; the coordinator adds them)

1. **#47 entry table and prototype.** `hyper_calc` slot 0x6F33E210 and `coc_um` 0x6F33E218 are read, never written. #47's reference C has no `hyper_calc`; its prototype (`u32 hyper_calc(u32 f, u32 n1000, u32 c_um)`, INF on overflow, I) must be fixed when #47 is built; #74 only calls it from C.
2. **Layout rect HYP {8, 184, 192, 14}** in #49's table (U until #49 step 6). Disjoint from DIST, DOF, METER, LABEL, BATT.
3. **`ov_user` bit 5 shared** by #46 DIST, #47 DOF and #74 HYP. No new bit. Independent toggles need #49 to widen `ov_user` to u16 (also #47 D2).
4. **Glyphs:** the stage-0 font has no `~` (V per #47 2.4); #47 (macro prefix) and #74 (manual prefix) need the same glyph: one shared 7 B entry. #46's own table has no H, I, N, F.
5. **#67 `lens_find` 0x6F338020** and profile fields +2 `focal`, +4 `f100` are read-only here; #70's rule `f100 == 0` = unknown is used as is.
6. **0x6F337000-0x6F3371FF** claimed (row below). 0x6F336C00-0x6F336FFF and 0x6F337200-0x6F337FFF stay free.

### Claimed free space (row for `docs/specs/README.md`)

| Range | Spec |
|---|---|
| 0x6F337000-0x6F3371FF (512 B, about 280 B used; no RAM) | #74 hyperfocal distance (widget `hyp_widget`, formatter) |

## 8. Decide before build

| # | Decision | Options and what decides it |
|---|---|---|
| D1 | Toggle | Recommended: HYP shown while DIST (bit 5) is on, no new bit. Independent toggle needs `ov_user` u16 in #49 and a #50 row. Owner decides |
| D2 | `hyper_calc` interface and `dof_ok` | Fix the prototype in #47's builder; either #74 keeps its own three range checks (as written) or #47 exports `dof_ok` as a fourth thunk at 0x6F33E220 (#47's range has room) |
| D3 | Row position and size | HYP {8, 184, 192, 14} proposed; final after #49 step 6 (stock OSD at that height is U) |
| D4 | CoC | 15 um as #47 D4 (one word `coc_um`); the same value must feed DoF and hyperfocal so the rows agree |
| D5 | Manual-input marker | `~` prefix (proposed, needs the glyph); alternative: `M` prefix, no new glyph |
| D6 | Text format | `H7.39M 3.70-INF` (proposed). Alternative: `HYP 7.39M` only, near / far on request; feet |
| D7 | Large H | integer metres up to 9,999 m, hidden above (proposed); alternative: `KM` units |
| D8 | P / S aperture | 0xC10A if #47 P2 shows it is live, else A / M only (same as #47 D5) |
| D9 | Manual lens without a profile | hidden (proposed, section 3.1). Alternative: use setting 388 and an Fn-picked stop list; costs a picker (#71 / #28), not planned |
| D10 | Build base | `e-p1-v26-dof` once #47 is built, else the standalone s0-based variant; names `e-p1-v26-hyper` |

## 9. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| Focal length from 0x6F1E0022 is truncated to whole mm | H low by up to 7 % at 14 mm | I (U, M0 / T2) |
| 0xC10A not live in P / S | stale H in P / S | U (T3) |
| Variable-aperture zoom clamps setting 4 | H too large by up to a stop at the long end | U (T2) |
| Manual-lens profile aperture is one stop per profile | H wrong when the owner turns the ring | I (by design, #70; labelled `~`) |
| Calling 0x6F1E0022 without a lens record | wrong value or fault | I (guard: lens cell first) |
| Row over a stock OSD item | cosmetic | U (T8, #49 step 6) |
| 512 B run overruns | builder `ASSERT` stops the build | V |
| #47 `hyper_calc` not built / different prototype | build fails at link | V (builder asserts the slot decodes to a `jmp`) |

Rollback: power off, hold OK at power-on with the previous firmware file (stock or v25) on the card. The hook 0x6F52FB4E is in segment B after the card-update decision (V: #47 section 9), and this spec adds no hook. Set Picture Mode to a stock entry before flashing other firmware (README).

## 10. Effort

**S** for #74 itself (about 280 B of C, one run, one layout row), assuming #49, #46 (`dist_fmt`) and #47 (`hyper_calc`) exist; **M** end to end if they do not. Risk is low: stateless, read-only, no hook, no stock byte. The camera work is T1 / T2 / T5, and the aperture source in P / S (T3) is shared with #47.
