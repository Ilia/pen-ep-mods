# Spec: issue #46 (SA-09) focus distance indicator, builds `e-p1-v26-distprobe` then `e-p1-v26-dist`

Issue: https://github.com/Ilia/pen-ep-mods/issues/46 (SA-09). Related: #49 (compositor, prerequisite), #50 (toggle), #47 (SA-10 DoF indicator), #73 (ML-07 DoF calc),
#74 (ML-08 hyperfocal), #117 (ring probe), #67 (manual profiles). Written 2026-12-08 from static research. Nothing here is built or camera-tested.
Labels: **V** read from the bytes (address given), **I** inferred, **U** needs a camera measurement or an owner choice.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Stock = `firmware/OLY_E_068_1402_0000_0000.BIN`.
"Decide before build" items (section 8) are open choices, not guesses.

## 0. Verdict

**Feasible in principle, effort M (probe S, feature M), gated by one camera measurement.** The stock lens manager already holds an object-distance value
for the mounted lens (`obj_dst`, a u32 at 0x601E75AC, 0xFFFFFFFF = unknown) and the stock firmware passes it to the capture engine through a one-call
getter (0x6F1DB901). Reading it costs one call. What static analysis cannot tell: whether the lens fills it with a useful number while the ring is turned
in live view, how often it refreshes, its true unit, and its resolution. So: **stage P** (probe, numbers on screen) decides go / no-go and the unit;
**stage F** (feature) is a small widget in #49's compositor. A documented no-go is a valid result (issue FR1, AT1).

## 1. Goal and acceptance (from the issue, SA-09)

Show an estimated focus distance only when a supported electronic lens reports a usable position / distance, or an explicit manual entry exists. Unknown shows "unavailable". No new persistent setting unless necessary. Overlay data must never reach still files. Compare cadence with pinned 2.3.

| Id | Criterion (issue) | Pass if |
|---|---|---|
| AT1 | Supported lens at measured near / mid / infinity, lens swap; unsupported lens never shows a fabricated value; accuracy limits reported | Table of tape-measured vs shown distance for >= 3 distances x 2 lenses; no-lens and unsupported lens show `---`; limits written to `research_notes/E-P1 focus distance/README.md` |
| AT2 | Invalid / unavailable inputs, incompatible contexts | No partial state change, no hang, no setting changed; feature off = stock behaviour |
| AT3 | Regression: P/A/S/M, ART, menu, playback, capture, power cycle, file decoding | `docs/camera-checklist.md` rows 1-13; `tools/photo_check.py`: 0 errors; no overlay pixels in JPEG / RAW |
| AT4 | Evidence | sha256 stock + build, tape measurements, photos of the screen, open items listed |

Non-goals: DoF maths (#47, #73, #74; they consume `dist_mm()` of section 4), manual-lens distance entry UI (D6), a new menu row, aperture / focal length sources.

## 2. How stock works (facts to reuse, do not re-derive)

### 2.1 Where the lens distance lives

| Fact | Address | Label |
|---|---|---|
| Lens slot record getter `0x6F1CF5C9(d0 = slot)`: returns a0 = record base, or 0 when the slot's presence word is 0. Slot 0 base **0x601E75A0**, slot 1 base 0x601E9A5C. Presence = u16 table at **0x601E754E** + 2 x slot (reader 0x6F1CDCED); same cell the specs #67 / #69 / #70 use | 0x6F1CF5C9, 0x6F1CDCED | V |
| Record "state" at base + 4 (= **0x601E75A4**), filled by the lens reply parser `0x6F1D200D(d0 = packet, a0 = slot kind, d1 = n)` (one caller 0x6F1D8B7C, command ids 69 and 75) and by the cmd-33 parser 0x6F1D0145. Field map below | 0x6F1D200D, 0x6F1D0145 | V |
| Poll command: `0x6F1DC20C` sets halfword 0x601F3054 = **33** when `0x6F1D11F8(0) == 0`, else **69**. `0x6F1D11F8(slot)` = 1 when the lens-type halfword (table at 0x601E9A52, indexed by slot) is not 2826 and bit 10 is set. Poll starter 0x6F1DC740 (sends 69, flag 0x601F305C = 1 while a reply is pending), started by a timer callback 0x6F1DFC3E (flag 0x601F330A) | 0x6F1DC20C, 0x6F1DC740, 0x6F1DFC3E | V code; meaning of the two classes (cmd 69 = native electronic MFT lens, cmd 33 = older Four Thirds style) **I** |
| Poll period | not found (the timer arguments were not traced) | **U** |
| Stock getter **`0x6F1DB901`**: `call 0x6F1DB901,[],4`, no args, result d0 = `*(u32*)(base + 12)` if the slot-0 record exists (clamped: only 0xFFFFFFFF stays -1), else `*(u32*)(0x6F1CF628(0) + 8)` (a default record). Bytes at block-0 0x4A4E1: `00 dd c7 3c ff ff 80 08 b0 00 c8 0d f8 00 0c a0 ff c4 11 80 ...` | 0x6F1DB901 | V |
| Companion latch `0x6F1DB926`: copies obj_dst to **0x601E9EE4** (u32) and a per-zoom u16 `near limit` to **0x601E9EE8**, returns -1 | 0x6F1DB926 | V |
| Stock users of the getter: expose packet +48 (0x6F219A8D, builder fn 0x6F2198B9), still-capture packets (0x6F28FB68, 0x6F28FC59), exposure module (0x6F5610A9: distance ratio -> index, flash-like maths). So the value goes to the camera core and exposure, not to any GUI | callers | V |
| Lens manager change detector: 0x6F1CFD85-0x6F1CFDB6 compares obj_dst (u16 compare) with the last value 0x601E9B48 and sets flag 0x601E9B4C = 1 on change | 0x6F1CFD8B | V |
| The maker-note template has a FocusInfo IFD (entry 0x2050 at 0x6F5A766C) with tags 0x0300-0x0308 and **0x0305 FocusDistance, rational, 8 data bytes at maker-note offset 0x2480** (entry at 0x6F5A78E8). Whether stock fills it from obj_dst: the filler was not found | 0x6F5A766C, 0x6F5A78E8 | V template; fill **U** |
| No stock distance bar, scale or readout found: "distance" strings occur only in AF debug prints ("Nearest_Target_Distance %d[mm]" 0x6F313C62, "select_distance" 0x6F30FA23). The MF ring-turn path opens MF Assist (magnify), see #117 | strings | V (negative search), I (no stock bar) |

### 2.2 Lens state field map (slot 0; state = 0x601E75A4)

Parse order read from 0x6F1D200D; names from the dump function 0x6F1D3009 and the string table at 0x6F2F226E-0x6F2F2335.

| Address | Size | Name (stock dump) | Parser |
|---|---|---|---|
| 0x601E75A4 | u32 | `state` flags (bit 15 forced, 0x601E9B44 mask tests) | u16 LE at packet +0 (cmd 33) / u32 (cmd 69) |
| 0x601E75A8 | u8 | `zm_enc` (event 0x04060051 fires when it changes, see #117) | packet byte |
| 0x601E75A9 | u8 | `fc_enc` (cmd 33 path stores 0) | packet byte |
| **0x601E75AC** | **u32** | **`obj_dst`** | **u16 LE x 5; raw 0xFFFF -> 0xFFFFFFFF** |
| 0x601E75B0 | u16 | `av_effect` | u16 |
| 0x601E75B2 / B3 | u8 / u8 | `dis_zm_enc` / `dis_fc_enc` (cmd 33 path stores 0) | bytes |
| 0x601E75B4-0x601E75C3 | 8 x u16 | `laf_dis_m[0..7]` | u16 each |
| 0x601E75C4 | u8 | `valid_pls_num` | byte (cmd 33: 1) |
| 0x601E75C6.. | u16 each | `pulse[valid_pls_num]` (focus pulse count; used by #117) | u16 each |
| base + 630 + 16 x zm_enc = 0x601E7816 + 16 x zm_enc | u16 | near limit of the lens at that zoom (AF debug print "Nearest_Target_Distance %d[mm]") | from lens info block, not traced |

Unit of obj_dst: the x5 scale and the -1 "unknown" sentinel match the Olympus FocusInfo FocusDistance tag (millimetres) **I**; raw unit 5 mm or the lens's own step **U**.

### 2.3 Drawing: facts from #49 and stage 0 (not re-derived)

Plane 0xAEE20000 320x240 1 B/pixel, index 0 transparent, 1 white; hook 0x6F52FB4E -> `s0_lv` 0x6F334200 (camera-passed in v26-s0); text blitter 5x7 font, scale 2 used by "2.6"; context guards `0x6025D328 == 60`, `0x601F79AD == 1`, `0x60266769 != 0`, `fw_display_lcd() == 0`, gate 0x6F5220CB == 0 (all in `s0_tick`). #49 designs one enable byte `ov_user` at 0xAF339E02 (bit 5 reserved), a layout table `{x, y, w, h, bit}`, one draw order, restamp after the marks body every pass (stage 1). The widget below is one more row of that table. **V** (cited specs).

## 3. Design

### 3.1 Source module (the reusable part): fixed-address entries at 0x6F336800

Own tiny link (like #48's `pip.S`), three 5-byte `jmp` thunks so that #47 / #73 / #74 / #49 call fixed addresses and need no link coupling:

| Entry | Signature | Behaviour |
|---|---|---|
| 0x6F336800 `dist_mm` | `u32 dist_mm(void)`, result d0, clobbers d0-d1, a0-a1 | `0xFFFFFFFF` (unknown) unless the lens-present cell `*(u16*)0x601E754E != 0`; else `call 0x6F1DB901`. Never writes to the camera. Anything >= 0xFFFFFFFE or > 327,675 (raw 65,535 x 5) is unknown. (Manual entry hook: D6) |
| 0x6F336805 `dist_fmt` | `int dist_fmt(char *buf /* a0, >= 8 B */, u32 mm /* d0 */)` returns length | unknown -> `---`; < 10,000 mm -> `D.DDM` (truncated cm); < 100,000 mm -> `DD.DM`; else `---` (D4) |
| 0x6F33680A `dist_widget` | `void dist_widget(void)` | called by #49's text stage when bit 5 is enabled and the context is safe; formats and draws into the plane inside its layout rect (scale 2, index 1) |

Digits, '.', 'M', '-' : 13 glyphs x 7 B = 91 B own table (or the shared `font5x7.h` of #17 if it is already in the link). No RAM in v1 (stateless: the compositor restamps every pass); D5 if the camera shows flicker or a need to hold the last value.

### 3.2 Widget row for #49

`{x 8, y 200, w 84, h 14, bit 5}` (I, to be fixed by #49's probe, D3; the meter proposes x 100..220, y 216..230, battery x 256..312, y 8..22, label x 8, y 108). Bit 5 of `ov_user` / `ov_effective` is the "reserved" bit in #49 section 3.1: name it `DIST`. Default off (`OV_DEFAULT` bit 5 = 0); #50's toggle flips it. Needs: one row in the layout table, `ov_effective` maps bit 5 to `dist_widget`, `#define DIST_W 0x6F33680A`. No other change to #49.

### 3.3 Stage P: probe `e-p1-v26-distprobe` (from `builds/e-p1-v26-s0.json`, camera-passed)

New C `dist_probe()` called from `s0_lv` before `_s0_tick`; draws hex cells at scale 1 in the s0 plane (own copy of the s0 font; digits and A-F). **Reads only; no lens command, no post, no write to the camera.** Cells (one row each, label + value): 0x601E754E (u16), `0x6F1D11F8(0)` (class), 0x601E75A4 (u32), 0x601E75A8 / A9 (u8), **0x601E75AC (u32)**, getter result, 0x601E75B0 (u16), 0x601E75B2 / B3, `laf_dis_m[0..7]` (8 x u16), 0x601E75C4, `pulse[0..1]`, 0x601E7816 + 16 x zm_enc (u16), 0x601E9B4C change flag, `fw_get(0xC021)` (focus mode), count of obj_dst changes since power-on, min and max non-(-1) value seen. Same pattern as #117's `ring_probe`: **decide D1 whether to build one shared `lensprobe`** (the two probes read overlapping cells and both patch the s0 `.text` op, so they are alternatives, not mergeable).

## 4. Patch sites

Base for stage P: `builds/e-p1-v26-s0.json`. Base for stage F: `e-p1-v26-ov` (spec #49, not yet built). New specs `builds/e-p1-v26-distprobe.json` and `builds/e-p1-v26-dist.json`; never edit an existing one.

| # | Address | Block-0 offset | Stock -> new | Size | Label |
|---|---|---|---|---|---|
| 1 (P) | s0 `.text` op at 0x6F334200 | 0x1A2DE0 | s0's op relinked with `call dist_probe,[],0` before `_s0_tick` in `s0_lv` | 843 B + about 12 B | V base |
| 2 (P, F) | 0x6F336800-0x6F336BFF | **0x1A53E0** | 0xFF -> module of section 3.1 (P: probe code, about 600 B; F: thunks + `dist_mm`, `dist_fmt`, `dist_widget`, glyphs, about 350 B). Stock run is all 0xFF; no `builds/*.json` op touches it (checked 2026-12-08, all builds, interval compare) | <= 1,024 B | V |
| 3 (F) | #49's layout table and `ov_effective` | in #49's `.text` op | add row 5 / `DIST` and the call (+ about 24 B in #49's link, inside its 0x1000 assert) | about 24 B | I |
| 4 (F) | RAM | none | v1 has no RAM. If D5 asks for state: 0xAF339FC0-0xAF339FFF (64 B; flash image 0x6F339FC0, block-0 offset 0x1A8BA0, all 0xFF in stock, no build op touches it) | 0-64 B | V free |

Stock getter, lens parser and all lens RAM are **read only**; no stock byte is changed by this spec. Hook site 0x6F52FB4E belongs to s0 / #49 (one dispatcher, see `README.md` clashes).

## 5. Free-space check (read every file in `docs/specs/`, 2026-12-08)

Claimed here: **0x6F336800-0x6F336BFF** (1,024 B) and optional RAM **0xAF339FC0-0xAF339FFF** (64 B). Neighbours: #48 0x6F336000-0x6F3361FF, #49 / #50 text 0x6F334200-0x6F335200 (assert 0x1000), #17 / #42 grow in the same s0 run (their code must stay below 0x6F336000 or move), #67 0x6F338000-0x6F3397FF, #52 RAM 0xAF339E60-0xAF339E7F, #42 RAM 0xAF339E10-0xAF339E5F, #49 RAM 0xAF339E00-0xAF339E15. No spec names 0x6F336200-0x6F3367FF or 0x6F336C00-0x6F337FFF. **Clashes to watch:** #17 + #49 + #50 + #42 together may exceed the 0x6F334200-0x6F336000 window; #51's probe RAM (44 B, address not given) must not use 0xAF339FC0+. Add one row to `docs/specs/README.md` "Claimed free space" (coordinator).

## 6. Build and tests

1. `research_notes/E-P1 focus distance/build_dist.py` (pattern of `E-P1 2.6 stage 0/build_s0.py`): reads the base spec, asserts every `expect`, asserts the section-4 ranges are 0xFF in stock and in every op of the base, refuses overlap, `make.py apply` + `verify` pass; spec JSON written by the coordinator.
2. Simulator test (`mn10300-elf-run`, harness of stage 0): the real `dist.c` with fakes of the getter 0x6F1DB901 and cells for 0x601E754E / 0x601E75AC; entered the stock way; d2/d3/a2/a3/sp preserved. Cases: lens absent, present with raw 0..65,535 (all values: sweep), 0xFFFFFFFF, values 4,999 / 5,000 / 9,999 / 10,000 / 99,999 / 100,000, buffer bounds (7 B + NUL), the plane write stays inside the rect.
3. Host model: Python `dist_fmt` model equals the C by exhaustive sweep of raw u16 x 5.
4. Mutation (CLAUDE.md rule): no tool for MN10300 C; use the stage-0 throwaway text mutator against the simulator test; `mutmut` on `build_dist.py` (target >= 90 %). List every survivor as a missing test or an equivalent mutant with the reason.
5. CRAP (threshold 30): keep `dist_fmt` complexity <= 10 (split `fmt_m2`, `fmt_m1`); builder functions by coverage.py branch data + radon. No C coverage tool: report simulator branch coverage or say it is not measured.

## 7. Camera test checklist (first flash is stock or v25, as always)

Lenses: note each model. At least one native electronic MFT lens (the kit zoom and a prime if you have them) plus, if available, a Four Thirds lens on the adapter. Tape measure, flat target.

| # | Do | Pass / fail |
|---|---|---|
| P1 | Flash `distprobe`, MENU > Setup > FIRMWARE | BODY 2.6, normal start-up |
| P2 | No lens, then lens on, AF live view, 10 s | Cells stable; record all; `0x601E754E` != 0 with lens |
| P3 | MF, turn the ring slowly through the whole range, both ways | **Decisive:** does `obj_dst` follow the ring? Record raw (hex), the 5 mm steps, and where it reads FFFFFFFF. Pass for go: obj_dst changes monotonically with the ring |
| P4 | Half-press AF on a target at 0.5 m, 1 m, 3 m (tape); read after lock | obj_dst vs tape: record the table (unit and resolution) |
| P5 | MF to the same distances using focus peaking or magnify | Same table; is MF agreeing with AF? |
| P6 | Zoom lens: repeat at wide and tele | Does obj_dst depend on zoom? Which cells (`dis_zm_enc`, near limit) change |
| P7 | Turn the ring fast, then stop; time to a stable number | Refresh period and latency (phone slow-motion video) |
| P8 | Ring to infinity, then to near stop | What the cell shows at both ends (decides INF vs `---`, D4) |
| P9 | Swap lens, remove lens, power cycle | No stale value after the first poll; no hang |
| P10 | Take a photo at each of 0.5 / 1 / 3 m; `exiftool -FocusDistance -FocusStepCount` on the JPEG / ORF | Does stock write FocusDistance from obj_dst? Compare with the screen reading |
| P11 | Verdict | Go: obj_dst follows the lens in MF and AF with a stable monotonic map. No-go: write the blocker in the README and stop |
| F1 | (stage F) Flash `dist`; toggle DIST on (#50 or build default) | `---` with no lens; correct reading with the lens; matches P4 within the stated limit |
| F2 | MF ring sweep, AF, zoom | Updates within the P7 latency; no flicker over peaking / zebra |
| F3 | Menu, playback, Live Control, face detection on, HDMI / EVF if available, magnify, sleep and wake | Overlay absent or clean as #49 requires; no stale pixels; no hang |
| F4 | RAW + JPEG shots with DIST on; `cd tools && uv run --no-project --with pillow --with rawpy python -I photo_check.py "/Volumes/NO NAME/DCIM"` | 0 errors; no overlay pixels in the files |
| F5 | Cadence against v26-sa-both2 and pinned 2.3 (phone slow motion, moving subject) | No slower |
| F6 | Hold OK at power-on with the previous firmware on the card | The updater runs |

Regression: `docs/camera-checklist.md` rows 1-13 (BODY digit 2.6), plus #49's step list on the merged build.

## 8. Decide before build

| ID | Decision | Options |
|---|---|---|
| D1 | One shared lens probe with #117 or two | Shared `lensprobe` (one flash) or `ringprobe` and `distprobe` separate. Needs the owner |
| D2 | Go / no-go | After P3-P5. If obj_dst is -1 or flat in MF, stop (documented no-go) |
| D3 | Final rect and size | After #49's layout probe; start x 8, y 200, scale 2 |
| D4 | Format and range | Metres with 2 / 1 decimals (this spec); feet option; show `INF` at the far stop only if P8 proves the cell reads -1 exactly there; > 100 m shows `---` |
| D5 | Hold last value / smoothing | Stateless (default). Add a 16 B state only if P7 shows flicker or jitter |
| D6 | Manual entry ("explicit manual entry exists") | v1: none (lens-reported only). Later: a profile `dist` (cm, reserved field of #67, 0xFFFF = infinity) for a manual lens, set through #71's Fn selection; `dist_mm` would return it when the presence cell is 0 and a profile is active. Needs #67, #71 |
| D7 | Value shown | Raw lens value truncated (default), or rounded to 2 significant digits if P4 shows the low digits are noise |
| D8 | Default state | Off in releases; bit 5 of `OV_DEFAULT` = 0 |

## 9. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| obj_dst not updated in MF / live view, or coarse (a few steps) | Indicator useless -> documented no-go | U |
| Unit is not millimetres | Wrong numbers; the P4 table fixes the scale (build constant) | U |
| Poll stops while live view runs | Frozen value; shown as stale | U |
| Getter reads a default record when the lens is gone | Stale value; avoided by the presence-cell guard | V guard |
| Plane z-order or layout clash with stock OSD (INFO rows, histogram) | Text over stock items | U (#49 step 6) |
| #17 / #49 / #50 / #42 text growth reaches 0x6F336800 | Overlap | I (section 5) |
| Restamp every pass costs time | Slower live view | U (F5) |

Rollback: power off, hold OK at power-on with the previous firmware file on the card; the updater runs before segment B is loaded. The new bytes sit in unreferenced 0xFF runs. Stage P and F write nothing to the camera's settings. Pinned v26-s0, sa-sens, sa-zebra stay untouched.

## 10. Shared points with #47, #73, #74

- They call `dist_mm()` (0x6F336800): one source, mm, 0xFFFFFFFF = unknown. They must treat unknown as "no DoF", never as infinity (the lens cannot say which, section 2.1) unless D4 proves -1 = beyond the far stop for a given lens.
- Focal length and aperture are separate sources (not in this spec): focal length of the mounted lens comes from 0x6F1DFF23 (used in the same still-capture packet builder, I), the manual one from #69's tag 0x9122 path; aperture from the stock setting that #117 / #70 discuss.
- Accuracy limit of `dist_mm` is the lens's distance encoder, not a measurement: the DoF features must say "approximate".
