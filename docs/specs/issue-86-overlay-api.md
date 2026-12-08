# Spec: issue #86 (PL-04), the one in-firmware overlay API ("the contract"); #49 is the implementation

Issue: https://github.com/Ilia/pen-ep-mods/issues/86 (PL-04, P2). Date 2026-12-08. Static research: nothing built, nothing flashed.
Labels: **V** read from bytes, code or a cited spec/note (address given), **I** inferred, **U** needs a camera measurement.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420.
Read for this spec: every file in `docs/specs/` (pulled 2026-12-08), `issue-49-overlay-compositor.md`, `research_notes/E-P1 2.6 stage 0/` (`s0.c`, `fw.h`, `entry.S`, `s0.ld`, `font5x7.h`, README), `research_notes/E-P1 focus peaking/overlay.md`, `research_notes/E-P1 screen aids/src/sa.S`.

## 0. Framing (owner rule, 2026-12-07)

Features are built into the firmware. There are no runtime plugins. So PL-04 is **not** an ABI for loaded code. It is the **source-level and link-level contract** that every drawing feature (#17, #41, #42, #45, #46, #47, #48, #50, #51, #52, #53, #73, #74, #81, #116) is written against, so that one build can contain all of them:

- #49 (`issue-49-overlay-compositor.md`) = the implementation: `ov_tick`, `ov_post`, `ov_effective`, the plane lifecycle, the hook flow.
- #86 (this file) = the contract: functions, widget registration, bit table, palette table, layout map, font, memory map, call order. If a feature spec disagrees with this file on any of those, this file wins (section 9 lists the edits each spec takes).
- The issue's prerequisites PL-03 (#83, SD plugin loader) and SA-12 (#49): PL-03 is **dropped** (P2, owner decision). SA-12 stays. The issue's "ABI, memory permissions, lifecycle, integrity, fallback" become: link-time asserts (section 6), run-time clipping and validation (3.4), lifecycle rules (3.6), baseline = v25 / sa-both2 behaviour when #49 is not built.

## 1. Goal and acceptance (from the issue, PL-04-FR1..FR3, AT1..AT4)

| ID | Criterion | Pass if |
|---|---|---|
| AT1 | Canary draws within a rectangle, clips edges, releases the region, handles a context change; malformed coordinates rejected; saved image unchanged | camera steps C2-C6 (section 8), host + simulator tests (section 7) |
| AT2 | Invalid or unavailable inputs, incompatible contexts, feature disabled | no partial state change, no hang, no unrelated setting changed; with every `ov_user` bit clear and PEAKING / ZEBRA OFF the picture equals v25 |
| AT3 | Regression | `docs/camera-checklist.md` rows 1-13; `tools/photo_check.py` 0 errors on every new file |
| AT4 | Evidence | sha256 of stock and build, test inputs, expected vs actual, open items |
| FR1 | Bounded service: geometry, palette allocation, redraw lifecycle, context validity; **no writes to capture buffers** | the API addresses only the plane 0xAEE20000 (V, 320 x 240, 1 B/pixel); no caller passes a buffer pointer; every primitive clips twice (box, then plane) |
| FR2 | Native behaviour and stored settings kept when disabled; no new persistent setting | this spec adds **no** setting, menu row, element, Fn value or text |
| FR3 | Validate inputs and state before changing state | 3.4 rules; refusals never write |

## 2. Facts the contract stands on (all cited, not re-derived)

| Fact | Address / source | Label |
|---|---|---|
| Plane buffer 0xAEE20000, id 0x1F01, 320 x 240, 1 B/pixel; index 0 transparent (I strong), 1 white (V: osddraw init), 2-7 RGB (0,0,0) at start-up | `overlay.md` Q1 / Q2 | V / I |
| Palette RGB source 8 x 4 B at **0x6025D1CC + 4 x index**, bytes R, G, B (V in `sa.S`: entry 2 = 0x6025D1D4, entry 3 = 0x6025D1D8). Entry 4 = 0x6025D1DC, 5 = 0x6025D1E0, 6 = 0x6025D1E4, 7 = 0x6025D1E8. Loaded into the VSC **only on a show while byte 0x6025B909 != 2** | `overlay.md` Q2; `sa.S` PAL2 / PAL3; #45 | V |
| Draw routine accepts index 1-7 only; whole-buffer clear by 0x6F52F2C5 (`fw_plane_clear`) | `overlay.md` Q2 / Q3 | V |
| Whether (0,0,0) at index 4-7 shows black or transparent | stage 0 README s4 | **U** (so every index we use gets a non-zero RGB) |
| Hook 0x6F52FB4E (block-0 0x39E72E, 9 B) -> `jmp 0x6F334200` = `s0_lv`; runs once per mov-task pass, at least every 60 ms in live view | stage 0 README, camera-passed | V |
| Contexts where the plane may be touched: `0x6025D328 == 60`, `0x601F79AD == 1`, `0x60266769 != 0`, `fw_display_lcd() == 0`, `fw_plane_gate() == 0` | `s0_tick`, camera-passed | V |
| `sa_body` (0x6F1B5F00) rewrites every cell of the plane on every 2nd pass (MASK 1), writes index 0, 2, 3 (and 5, 7 with #45) | #49 s2, `sa.S`, #45 | V |
| GCC mn10300 ABI: arguments in d0, d1 only (a C function takes at most two), d2/d3/a2/a3 callee-saved, result d0; a C function called from a hand hook is `void f(void)` / `int f(void)` or the hook reserves 12 B | stage 0 README s1 | V |
| Free run 0x6F334200-0x6F339E00 is 0xFF in stock and v25 and unreferenced; RAM top 0xAF339E00-0xAF33A000 is the same run through the uncached alias | stage 0 README s2 | V |
| Nothing in the 0x6F334200-0x6F335FFF window is claimed by any other spec (#48 starts 0x6F336000, #46 0x6F336800, #74 0x6F337000, #82 0x6F337200, #67 0x6F338000, #36 0x6F339800; 0x6F334098-0x6F3341F0 is v25's) | grep of every spec + README, 2026-12-08 | V |
| Little-endian: a u16 at 0xAF339E02 has its low byte at 0xAF339E02 (so #51's `ov_user ^= 0x80` on that byte keeps meaning bit 7) | AM33 | I |

## 3. The contract

### 3.1 Layers and palette (who may write which plane index)

Two layers. A pixel index belongs to exactly one layer, so layers cannot overwrite each other's colours.

| Index | Colour (RGB at 0x6025D1CC + 4i) | Layer / owner | Used by | Written by | Label |
|---|---|---|---|---|---|
| 0 | transparent | both (erase) | all | `ov_clear`, `fw_plane_clear` | I |
| 1 | white 255,255,255 | **text** | every text widget, meter bar | never written by us (osddraw init) | V |
| 2 | PEAKING colour (red / yellow / white by setting 264) | **marks** | #10 / sa body | sa body at first show | V (camera-passed) |
| 3 | magenta 255,0,255 | **marks** | zebra | sa body at first show | V (camera-passed) |
| 4 | outline / shadow 16,16,16 (never 0,0,0) | **text** | `OVF_OUTLINE` copy under a glyph | `ov_tick` whenever SHOWN != 2 | **U** (visible, not transparent: probe swatch, D4) |
| 5 | cyan 0,255,255 shadow warning | **marks** | #45 shadow marks | sa body at first show | I |
| 6 | green 0,255,0 "good" accent | **text** | #53 level within band (colour override), future | `ov_tick` whenever SHOWN != 2 | I |
| 7 | copy of entry 2 (PEAKING colour) | **marks** | #45: edge cell that is also shadow = 5 OR 2 = 7 | sa body at first show, same code that writes entry 2 | I |

Rules:
1. **Marks layer = {2, 3, 5, 7}**: only the screen-aids body writes them. **Text layer = {1, 4, 6}**: only `ov_text` / `ov_fill` write them. `ov_text` / `ov_fill` turn any other colour request into 1 (3.4).
2. **#49 s3.2's table (4 outline, 5 warning red, 6 green, 7 yellow) is withdrawn.** No spec consumes red or yellow. #45's OR trick needs 5 and 7 as shown (settles README clash "palette 5 / 7", #45 section 7 D4, #17 D8, #49 s3.2). If a later feature needs red, the options are D2 (priority mask in #45's loop, +4 instructions per cell, frees 7) or a recolour of 6; not decided here.
3. Palette is loaded only at a show with SHOWN != 2. So **whoever may call the first show must have written all of its entries before it**: `ov_tick` writes 4 and 6 on every pass where SHOWN != 2, before returning in any branch (it returns 0 when the marks body will do the first show); the marks body writes 2, 3, 5, 7 in its own `first:`. A change of the PEAKING colour hides first, as `sa.S` already does.
4. #52 (screenshot) maps plane index p to BMP palette entry 240 + p and reads RGB from 0x6025D1CC + 4p at capture: unchanged, covers 1-7.
5. Face task: uses index 1 only (V). It never reads 2-7, so our entries do not disturb it.

### 3.2 Bit allocation (`ov_user`, `ov_eff`)

`ov_user` and `ov_eff` become **u16** (decision D1; the u8 of #49 s3.1 is full: bits 0-4, 5 (#46), 6, 7 taken, and #47, #74, #48, #45, #116 each want an independent switch). The **low byte keeps #49's meaning and address**, so #50 (bits 2-4, setting 265) and #51 (`ov_user ^= 0x80`) are unchanged.

| Bit | Name | Meaning | Source | Writer | Spec | Default `OV_DEFAULT` |
|---|---|---|---|---|---|---|
| 0 | PEAK | peaking marks wanted | **derived**: `fw_get(0x9A21)` in 1..3 and MF flag 0x601F79A5 == 1 and LV flag | `ov_eff` only | #10 / #49 | n/a |
| 1 | ZEBRA | zebra (and #45 shadow) marks wanted | **derived**: `fw_get(0x81F1)` in 1..3 | `ov_eff` only | #49 / #45 | n/a |
| 2 | BATT | battery percentage | user | `ov_set` | #42 | 0 |
| 3 | METER | focus meter (MF only). Also makes the marks body run (producer) | user and MF flag | `ov_set` | #41 | 0 |
| 4 | LABEL | film name (stage-0 "2.6" until #17) | user | `ov_set` | #17 | diag build 1, release 0 (D5 of #49) |
| 5 | DIST | focus distance row | user | `ov_set` | #46 | 0 |
| 6 | PROBE | diagnostic widgets (all probes, API canary) | user, diag builds only | `ov_set` | #49, #51, #46, #117, #82, #34, #32 | diag 1, release: row removed |
| 7 | CLEAN | clean live view: `ov_eff` = 0, plane hidden | user | `ov_set` | #51 | 0 |
| 8 | DOF | depth-of-field row | user | `ov_set` | #47, #73 | 0 |
| 9 | HYP | hyperfocal row | user | `ov_set` | #74 | 0 |
| 10 | LEVEL | level readout | **derived**: stock LEVEL GAUGE row, `fw_info(398) != 0` (getter 0x6F34CA1E, V in #53) | `ov_eff` only | #53 | n/a |
| 11 | SHADE | shadow marks switch, **reserved**: only if #45 D1 option (c) is chosen; default #45 option (a) pairs shadow with ZEBRA and uses no bit | user | `ov_set` | #45 | 0 |
| 12 | EV | EV text in ART (fallback 1 of #116 only) | user | `ov_set` | #116 | 0 |
| 13 | PIP | loupe in the live-view frame (#48; the stub reads byte 0xAF339E05 bit 5 of `ov_eff`) | user | `ov_set` | #48 | 0 |
| 14-15 | - | free; do not use without editing this table | | | | |

- User-writable mask `OV_USER_MASK` = bits 2-9, 11-13 (and 6 in diag builds). Derived bits (0, 1, 10) are recomputed every pass and **cannot be set by `ov_set`**.
- No bit for: the toast / status line (STATUS, shown while its text slot is non-empty), #52 (triggered by an Fn value, not a display), #53 (derived, bit 10).
- Effective mask each pass: `ov_eff = CLEAN ? 0 : (derived | (ov_user & OV_USER_MASK))`, then METER counts only with the MF flag. The marks body is wanted when `ov_eff & (PEAK | ZEBRA | METER)`.
- #47 / #74 / #73 recommended "no new bit, follow DIST (bit 5)". With u16 they get their own bits; to keep one-press behaviour the #50 ring entry for the distance group is the **mask** `DIST | DOF | HYP` (0x0320), see D8.

### 3.3 Layout map of the 320 x 240 plane

Plane pixels. Text rows are on a **16 px pitch** (scale-2 glyphs are 14 px tall, plus 1 px outline, plus slack), starting at y = 8. A scale-2 character is 12 px wide (10 px glyph + 2). Rects are half-open: a rect ends at x+w, y+h. All rects below are disjoint (checked by script, 2026-12-08; the host test repeats it).

| Row y | Rect id | x | y | w | h | Chars (scale 2) | Bit | Widget (spec) | Context |
|---|---|---|---|---|---|---|---|---|---|
| 8 | LABEL | 8 | 8 | 228 | 16 | 19 | 4 | film name (#17) | film looks only |
| 8 | BATT | 240 | 8 | 72 | 16 | 6 (`~87%`, `100%`, `--%`) | 2 | battery (#42) | LV |
| 24 | EV | 8 | 24 | 96 | 16 | 8 (`EV +1.0`) | 12 | EV text (#116 fallback) | ART |
| 24 | STATUS | 112 | 24 | 200 | 16 | 16 | - | toast and persistent status (#50 / #71 / #72 / #26 `ov_toast`; #81 progress `ov_status`) | LV |
| 40-168 | PROBE | 8 | 40 | 200 | 128 | scale 1: 33 x 16 lines | 6 | all diagnostic probes (one at a time) | diag builds |
| 168 | LEVEL | 8 | 168 | 160 | 16 | 13 (`R+01.2 P-00.4`) | 10 | level readout (#53) | LV, stock gauge on |
| 184 | HYP | 8 | 184 | 196 | 16 | 16 (`~H7.39M 3.70-INF`) | 9 | hyperfocal (#74) | LV |
| 180-200 | METER | 256 | 180 | 48 | 20 | graphic: caption `REL` scale 1 at dy 0, bar box 42 x 8 at dy 9 | 3 | focus meter (#41) | MF |
| 200 | DIST | 8 | 200 | 88 | 16 | 7 | 5 | distance (#46) | LV |
| 200 | DOF | 96 | 200 | 196 | 16 | 16 (`~DOF 2.84M-3.91M`, `EST ...`) | 8 | DoF (#47, #73) | LV |
| 216-240 | held clear | | | | | | | stock bottom info row is probably here (U) | |

Not in the plane, same screen: **PIP** (#48 loupe, written into the live-view frame, not an overlay) output rect **x 224, y 100, 96 x 72** (was x 8, y 136, which overlapped DIST, HYP and LEVEL). x is even, so word alignment holds (V, #48 3.2). Disjoint from every rect above and from the assumed AF-frame zone x 100..220, y 80..160 (U) by 4 px.

```
x:  0        100          220      256 312 320
y0   +--------------------------------------+
8    | LABEL (8..236)        BATT (240..312)|
24   | EV (8..104)  STATUS (112..312)       |
40   | PROBE (diag only, 8..208 x 40..168)  |      PIP 224..320 x 100..172
100  |                      [ AF zone ?  ]  |      (frame, not plane)
168  | LEVEL (8..168)                       |
180  |                              METER   |
184  | HYP (8..204)                  (256..)|
200  | DIST(8..96) DOF (96..292)            |
216  | held clear (stock bottom row, U)     |
240  +--------------------------------------+
```

Rules: every rect is a `const` row in `ov_layout.h` (3.5); the host test fails on overlap, bounds, text that cannot fit (`chars x 12 - 2 + outline > w`), bit shared by two rows, or a row whose bit is not in 3.2. The map is **I** until camera steps C7 / C8 find which stock items touch which rect (then edit the numbers, not the structure; the 16 px row grid makes a swap mechanical). The stage-0 position (8, 108) is camera-passed for a 34-px "2.6" but its row reaches the AF-frame zone (x 100..220) with a long name, so LABEL moves to the top row; keep (8, 108) as the fallback row in `ov_layout.h` behind `OV_LABEL_LOW` (D6).

### 3.4 Functions (the API)

All in `src/ov.c` of the #49 link, `research_notes/E-P1 overlay compositor/`. At most two arguments (d0, d1), result in d0. Header `ov.h`:

```c
#define OV_W 320
#define OV_H 240
struct ov_box { unsigned short x, y, w, h; unsigned char col, scale, flags, pad; };   /* 12 B */
#define OVF_OUTLINE 1                         /* draw an index-4 copy at (+1,+1) first */
void     ov_clear(const struct ov_box *b);    /* fill b with index 0 */
void     ov_fill (const struct ov_box *b);    /* fill b with b->col  */
int      ov_text (const struct ov_box *b, const char *s);   /* glyphs drawn; b = text origin and clip box */
void     ov_set   (unsigned bit, unsigned on);
void     ov_toggle(unsigned bit);
unsigned ov_get(void);                        /* ov_user */
unsigned ov_eff(void);                        /* effective mask of the last pass (read only) */
void     ov_toast (const char *s, unsigned passes);
void     ov_status(const char *s);            /* persistent line in STATUS; 0 or "" clears */
```

Validation, applied **before any write** (a rejected call changes nothing):

| Function | Rejects (no write, returns 0 / void) | Otherwise |
|---|---|---|
| `ov_clear`, `ov_fill`, `ov_text` | `b` NULL; `w` or `h` 0; `x + w > 320`; `y + h > 240`; `scale` not 1..3 (text only) | writes only inside the box |
| `ov_fill`, `ov_text` | colour not in {0 (fill only), 1, 4, 6}: **not rejected, remapped to 1** (marks indices are never written by this layer) | |
| `ov_text` | glyph that does not fit whole inside the box is **not drawn** (no partial glyph); drawing stops at the first one; unknown char -> `?`; `a`-`z` folded to `A`-`Z` | returns glyph count |
| `ov_set` | `bit` >= 16; bit in derived mask (0, 1, 10) or outside `OV_USER_MASK`; `on` is normalised to 0 / 1 | the only writer of `ov_user`; also marks the plane dirty |
| `ov_toast` | `s` NULL or empty | copies 16 chars max (folded), `passes` clamped 1..255; a toast replaces the previous toast; counted only in owned passes, so one set while not in live view shows on return |
| `ov_status` | none | copies 16 chars max; `ov_toast` has priority while its counter runs |

Fixed-address thunk table (so code in other runs calls the API without link coupling, the way #46 does with 0x6F336800): **0x6F334300-0x6F33437F** (block-0 0x1A2EE0, 128 B = 16 x 8 B, each `jmp ov_x` + 3 `nop` 0xCB; unused slots `jmp ov_nop`). `s0_lv` must end before 0x6F334300 (assert).

| Slot | Address | Entry |
|---|---|---|
| 0 | 0x6F334300 | `ov_set` |
| 1 | 0x6F334308 | `ov_toggle` |
| 2 | 0x6F334310 | `ov_get` |
| 3 | 0x6F334318 | `ov_eff` |
| 4 | 0x6F334320 | `ov_toast` |
| 5 | 0x6F334328 | `ov_status` |
| 6 | 0x6F334330 | `ov_text` |
| 7 | 0x6F334338 | `ov_fill` |
| 8 | 0x6F334340 | `ov_clear` |
| 9-15 | 0x6F334348-0x6F33437F | `ov_nop` (reserved) |

Internal (not public): `ov_context_ok`, `ov_effective`, `ov_tick`, `ov_post`, `ov_hide`, `ov_palette`, `ov_glyph`.

### 3.5 Widget registration (build time, no runtime registration)

A widget is **one row** in `src/ov_layout.h`, an X-macro table that expands into the `.rodata` array `ov_rows[]` in table order (= draw order, later rows on top; the layout map makes overlap impossible anyway):

```c
/*       id      bit       kind  colour box x  y   w    h  scale  fn                */
OV_ROW(LABEL,  OVB_LABEL, TEXT,  1,  8,  8, 228, 16, 2, fmt_label)
OV_ROW(BATT,   OVB_BATT,  TEXT,  1, 240, 8,  72, 16, 2, fmt_batt)
OV_ROW(EV,     OVB_EV,    TEXT,  1,  8, 24,  96, 16, 2, fmt_ev)
OV_ROW(STATUS, 0,         TEXT,  1, 112,24, 200, 16, 2, fmt_status)
OV_ROW(LEVEL,  OVB_LEVEL, TEXT,  1,  8,168, 160, 16, 2, fmt_level)
OV_ROW(HYP,    OVB_HYP,   TEXT,  1,  8,184, 196, 16, 2, OV_EXT(0x6F337000))
OV_ROW(METER,  OVB_METER, GFX,   1, 256,180, 48, 20, 1, gfx_meter)
OV_ROW(DIST,   OVB_DIST,  TEXT,  1,  8,200,  88, 16, 2, OV_EXT(0x6F33680A))
OV_ROW(DOF,    OVB_DOF,   TEXT,  1, 96,200, 196, 16, 2, fmt_dof)
OV_ROW(PROBE,  OVB_PROBE, GFX,   1,  8, 40, 200,128, 1, gfx_probe)   /* diag builds only */
```

Two kinds, one signature each:

| Kind | Function | Contract |
|---|---|---|
| TEXT | `int fmt(char *buf)` (buf 20 B) | writes the line, returns length (0 = hidden). Bits 8-11 of the result may carry a colour override (1 or 6; anything else = row colour). The compositor draws it, so a widget never touches pixels |
| GFX | `unsigned gfx(const struct ov_box *r)` | draws with `ov_fill` / `ov_text` using boxes **inside** `r` only; returns a 32-bit content key (0 = hidden) |

`fn` may be a function in the same link or an absolute entry address (`OV_EXT`) in a feature's own fixed run (#46 0x6F33680A, #74 0x6F337000): the row is the whole registration. The compositor keeps one u32 content key per row (RAM, 3.9): a TEXT key is a hash of text and colour. **Text-only passes** (the marks body is not running, the plane keeps its pixels) redraw a row only when its key changed, the plane was lost, or its bit just rose; a falling bit or a key to 0 **clears the row's rect** (`ov_clear`): this is "releases the region". **Marks passes** (the body rewrote the plane) restamp every enabled row each pass (stage 1 of #49 s3.5).

Widget rules (host-checked where possible): read-only access to the camera (getters only; no setter, no post, no lens command); no blocking, no stack above 128 B; no pixel write outside its rect; no state outside its own RAM block; `fmt` must not depend on the draw order.

Registry of every drawing spec (what each one becomes):

| Spec | Row / piece | Kind | Bit | Notes |
|---|---|---|---|---|
| #10 low-light peaking, #45 shadow | marks only (inside `sa_body`) | marks | 0 / 1 (11) | no rect; indices 2, 3, 5, 7 |
| #17 film name | LABEL | TEXT | 4 | `fmt_label`: art code from the route-A stub, 69-74 only (stub returns art codes for Picture Mode 7-36 too, V README "PICTURE MODE codes up to 36"), name from the text table, truncated to 19 chars |
| #41 focus meter | METER | GFX | 3 | **producer** `meter_len` (u8) is computed inside `sa_body` (needs the cell loop); the bar is drawn by `gfx_meter` after `ov_post`, so the old "draw after the cell loop before the show" is gone |
| #42 battery | BATT | TEXT | 2 | `~` now exists: `~87%` is allowed (open question 6 of #42) |
| #46 distance | DIST | TEXT | 5 | keeps the fixed entries 0x6F336800 `dist_mm`, 0x6F336805 `dist_fmt`; the entry at 0x6F33680A changes meaning from "draw" to `fmt` |
| #47 / #73 DoF | DOF | TEXT | 8 | calls `dist_fmt`, `dof_calc` 0x6F33E200; `EST` / `~` prefixes now drawable |
| #74 hyperfocal | HYP | TEXT | 9 | fixed entry 0x6F337000 is `fmt` |
| #53 level | LEVEL | TEXT | 10 derived | colour override 6 when within the band (#53 D3) |
| #116 EV text (fallback only) | EV | TEXT | 12 | not built unless the brightness hook fails |
| #50 toggles | no row | - | writes 2-5, 8, 9 via `ov_set` | `ov_fn_release` calls `ov_toggle` / `ov_set`, feedback via `ov_toast` |
| #51 clean view | no row | - | 7 | `ov_set(7, on)` |
| #71 / #72 / #26 feedback | `ov_toast` | - | - | STATUS row |
| #81 progress | `ov_status` | - | - | STATUS row, low priority |
| #48 loupe | not the plane (frame) | - | 13 | stub reads `ov_eff` high byte; output rect fixed in 3.3 |
| #52 screenshot | reads the plane | - | - | `shot_tick` after `ov_post` |
| probes (#46, #117, #82, #34, #32, #51, #49) | PROBE | GFX | 6 | one probe per build (each replaces the PROBE row's `fn`; they were already alternatives) |

### 3.6 Lifecycle and context validity (one owner: `ov_tick`)

1. **Context**: `ov_context_ok()` = the five guards of 2. Any refusal: `owned = 0`, all row keys cleared, return 0 (the v25 off path hides the plane if it is shown). A pass that hits a refusal never writes a pixel.
2. **Enter live view / first owned pass**: write palette entries 4, 6 (and read-only the rest), `fw_plane_clear`, draw every enabled row, `show(2, 0x1F01)`, `owned = 1`.
3. **While owned**: if the marks body is wanted (`ov_eff & (PEAK|ZEBRA|METER)`), `ov_tick` returns 0, the body runs, `ov_post` restamps rows. Otherwise `ov_tick` returns 1 and redraws changed rows only (3.5).
4. **Bit change**: bit rising: row drawn next pass. Bit falling: rect cleared next pass (marks passes: the body wipes it anyway). CLEAN: plane hidden by kind 4 only when SHOWN == 2 and the face task does not hold the plane.
5. **Leave live view / menu / playback / face task / HDMI-EVF**: refusal (1); the stock OSD planes are never written by us (V), so stock warnings stay by construction.
6. **Return to live view**: `owned` is 0, so step 2 repeats: nothing stale survives a context change.
7. **Toast**: counter decrements once per owned pass; at 0 the STATUS key goes to 0 (rect cleared). **U**: the pass period (about the frame time, at least every 60 ms), so "2 s" is a count calibrated on the camera (D7).
8. **No writes to capture buffers** (FR1): the plane is a display layer; saved JPEG / RAW are checked in step C11.

### 3.7 Font (one shared `font5x7.h`)

Stage 0 font: `FONT_CHARS " %+-./0123456789:ABCDEFGHIJKLMNOPQRSTUVWXYZ"`, 43 glyphs, no `~`, no `&`, no `?`, no lowercase (V, `font5x7.h`; `~` missing is stated in #42, #47, #73, #74). New string, **new glyphs appended at the end** so existing glyph indices do not move:

`FONT_CHARS " %+-./0123456789:ABCDEFGHIJKLMNOPQRSTUVWXYZ~&?_'(),!"` = 52 glyphs, 364 B (+63 B). One byte per row, bit 4 = leftmost pixel:

| Glyph | Rows |
|---|---|
| `~` | 0x00,0x00,0x08,0x15,0x02,0x00,0x00 |
| `&` | 0x0C,0x12,0x14,0x08,0x15,0x12,0x0D |
| `?` | 0x0E,0x11,0x01,0x02,0x04,0x00,0x04 |
| `_` | 0x00,0x00,0x00,0x00,0x00,0x00,0x1F |
| `'` | 0x0C,0x04,0x08,0x00,0x00,0x00,0x00 |
| `(` | 0x02,0x04,0x08,0x08,0x08,0x04,0x02 |
| `)` | 0x08,0x04,0x02,0x02,0x02,0x04,0x08 |
| `,` | 0x00,0x00,0x00,0x00,0x0C,0x04,0x08 |
| `!` | 0x04,0x04,0x04,0x04,0x04,0x00,0x04 |

Rules: `ov_text` folds `a`-`z` to upper case; a char not in the string prints `?`; the stage-0 `text()` skipped unknown chars (V), this one does not. #46's own 13-glyph table (91 B) and #41's 21 B "REL" table are **dropped** (all their glyphs are in the shared font). #17 D7 asked for `& ? _ ' ( ) , !`: all added. Shapes are standard 5x7 forms (I); the camera step C5 looks at each once (U).

### 3.8 Order of calls in `s0_lv` (one dispatcher, README "wait hook" clash)

```
s0_lv:
  1 services that feed widgets or the plane:   SD_BODY (0x6F1B300C), #119/#26/#27 loader, #59 aspect load, #67 lens_tick,
                                                #81 rel_tick / #82 fb_tick, #117 ring_tick, #36 profile tick (each one `call`, 6 B)
  2 call ov_tick            ; 1 = compositor drew or hid this pass
  3 if 0: call PEAK_BODY    ; sa_body 0x6F1B1F35 -> 0x6F1B5F00 (marks, #10, #41 producer, #45)
  4 call ov_post            ; restamp rows after the marks body (only when the plane is shown)
  5 call shot_tick          ; #52 (reads the finished plane)
  6 replay the 9 hook bytes ; jmp 0x6F52FB57
```
A probe (#46, #117, #82, #34, #32) is the PROBE row, not a call before `ov_tick`; the "call before `_s0_tick`" form in those specs becomes "set `gfx_probe`'s fn". `s0_lv` size assert <= 0x100 B (ends before the thunk table).

### 3.9 Memory map

Code (all inside the one link, no sub-ranges per spec; README clash "s0 free run 0x6F334200: #17, #42, #49 each need a sub-range" is settled by one link and one assert):

| Range | Size | Content |
|---|---|---|
| 0x6F334200-0x6F3342FF | 256 B | `s0_lv` and start-up glue (assert) |
| 0x6F334300-0x6F33437F | 128 B | API thunk table (3.4) |
| 0x6F334380-0x6F335FFF | 7,296 B | `ov.c` core (about 1.2 KB incl. glyph loop), font 364 B + `FONT_CHARS`, `ov_rows[]` (about 160 B), widgets #17 (about 1.2 KB), #42 (1.3 KB), #50 / #51 (0.5 KB), #53 (0.5 KB), #47 (0.3 KB), #116 (0.12 KB), probes |
| link assert | `SIZEOF(.text) <= 0x1E00` (ends 0x6F335FFF) | replaces #49's 0x1000, #51's 0x1200 and #53's 0x1400 |

Estimated total about 6.5 KB (I); #46 / #47 / #74 / #82 / #48 keep their own fixed runs (README rows), so the window has about 0.8 KB spare; if the build exceeds it the first thing to move out is #17's name logic or the probes into 0x6F336200-0x6F3367FF (named by no spec, V grep) by agreement.

RAM, 0xAF339E00-0xAF33A000 (512 B; every claim in the specs, checked 2026-12-08):

| Range | Owner | Content |
|---|---|---|
| 0xAF339E00-0xAF339E0F | #49 core | `owned` (E00), stage-0 `probe` byte (E01), `ov_user` u16 (E02), `ov_eff` u16 (E04), `ov_last` u16 (E06), `front` / flags (E08), toast counter (E09), spare |
| 0xAF339E10-0xAF339E5F | #42 | state (E10-13, filter E20-5F) |
| 0xAF339E60-0xAF339E7F | #52 | state |
| 0xAF339E80-0xAF339E8F | #53 | 16 B record |
| 0xAF339E90-0xAF339EBF | #51 diag | probe state (44 B; address was not given, assigned here) |
| **0xAF339EC0-0xAF339EFF** | **#86 / #49** | STATUS block: toast text 17 B, status text 17 B, toast counter, spare (64 B) |
| **0xAF339F00-0xAF339F3F** | **#86 / #49** | row keys: 10 rows x u32 (40 B) + spare |
| 0xAF339F40-0xAF339FBF | held | free (128 B) for widget growth, no claim |
| 0xAF339FC0-0xAF339FFF | #46 optional | |

Two false alarms in the specs: #53 reports "#42 and #48 overlap at E20-5F"; #48 uses **no** RAM (V, #48 section 5: "No menu, text, setting, RAM or .data in v1"), so nothing overlaps. #41's state stays in the screen-aids RAM 0xAF1B1F10-1F (+ one byte `meter_len` there, address chosen with #10's bytes 1C, 1E-1F, decide before build).

## 4. Clash resolutions (README "Cross-spec clashes", drawing only)

| README clash | Resolution here |
|---|---|
| Screen-aids body 0x6F1B5F00 (#10, #41, #45, #49) | One merged `sa.S` (about 1,134 B, ends about 0x6F1B6366, below the #10 ring 0xAF1B6B00 and the run end 0x6F1B6CF0). #41's "meter code starts at 0x6F1B6132" disappears: meter *producer* is inside the merged body, meter *drawing* is the METER row. Assert end <= 0x6F1B6380 |
| #45 palette indices 5 and 7 vs #49 4-7 vs #17 entry 4 | 3.1: 4 outline, 5 shadow, 6 green, 7 peaking copy. #49's red / yellow withdrawn |
| s0 free run 0x6F334200 (#17, #42, #49) | One link 0x6F334200-0x6F335FFF, one assert 0x1E00, no sub-ranges (3.9) |
| Wait hook 0x6F52FB4E (s0, #17, #42, #49, #67) | One dispatcher `s0_lv`, order in 3.8 |
| PICTURE MODE codes up to 36 (#17, #65, #49) | LABEL reads art codes from the route-A stub (0x6F1B2200), which returns 69-74 for Picture Mode 7-36 (table 0x6F1B2260, 6 -> 30 B written by #27's loader); no `ov_*` code reads Picture Mode directly |
| #52 adds one call to `s0_lv` | slot 5 of 3.8 |
| #53: raises the shared assert, RAM E80-8F, no bit | bit 10 derived; assert 0x1E00; RAM kept |
| #47 / #73 / #74 share bit 5 (DIST) | own bits 8, 9 (D1, D8) |
| #46 vs #53 both at (8, 200) | LEVEL moved to (8, 168) |
| #47 DOF w 180 can not hold `~` (16 chars = 192) | DOF and HYP w 196 |
| #48 loupe output (8, 136) overlaps DIST / HYP / LEVEL | (224, 100) |
| #41 METER {100, 216, 120, 14} (#49) vs real bar at y 207-223 vs DOF row y 200-214 | METER (256, 180, 48 x 20) |
| `ov_user` u8 full | u16, low byte unchanged |
| Probes of #46 / #117 / #82 / #34 / #32 / #51 each edit `s0_lv` | one PROBE row, alternatives |

Not drawing, not touched: Fn lists (#28), key hook 0x6F1C201F, element ids, aspect tables, SD write path (`sd_put`), lens EXIF.

## 5. Patch sites

#86 adds **no stock byte** and no hook of its own; all stock-byte ops are #49's (hook 0x6F52FB4E, start-up stub 0x205E0, `sa_body`). New build bytes, all in 0xFF runs of 2:

| # | Address | Block-0 offset | Stock -> new | Size |
|---|---|---|---|---|
| 1 | 0x6F334200-0x6F335FFF `.text` | 0x1A2DE0 | 0xFF -> link of `ov.c`, `ov_layout.h`, widgets, font | <= 7,680 B (assert 0x1E00) |
| 2 | 0x6F334300-0x6F33437F | 0x1A2EE0 | thunk table (3.4), inside row 1 | 128 B |
| 3 | 0xAF339E00-0xAF339F3F `.data` | 0x1A89E0 | 0xFF -> initial values (`.bss` stays forbidden) | <= 320 B |
| 4 | link script | - | `code` LENGTH 0x1E00 (was 0x5C00), `.text.api` placed at ORIGIN+0x100, ASSERTs 0x1E00 and `s0_lv` <= 0x100 | - |

Everything else = ops of `builds/e-p1-v26-ov.json` (#49), which = ops of `builds/e-p1-v26-sa-both2.json` + `builds/e-p1-v26-s0.json` with s0's start-up op taken (#49 s4). Never edit an existing spec.

## 6. Build

- Base: `e-p1-v26-ov` (#49, not yet built). Canary build for AT1 (new spec only): **`builds/e-p1-v26-ovapi.json`** = `e-p1-v26-ov` + the PROBE row bound to `gfx_apitest` (3.5), `OV_DEFAULT = LABEL | PROBE`.
- Files (new folder `research_notes/E-P1 overlay compositor/`, shared with #49): `src/ov.h`, `src/ov.c`, `src/ov_layout.h`, `src/font5x7.h` (extended copy; the stage-0 folder is not edited), `src/api_thunks.S`, `src/s0.ld` (copy, changed), `build_ov.py`, `test/`.
- `build_ov.py` asserts: every `expect` stock byte; all new bytes in the 0xFF runs of 2 and outside the ranges reserved by other specs (README table); no overlap with the claimed ranges 0x6F336000+, RAM 0xAF339E10-0xAF339E8F, 0xAF339FC0+; `SIZEOF(.text) <= 0x1E00`; thunk table at 0x6F334300; `make.py apply` + `verify`.
- Spec file `builds/e-p1-v26-ovapi.json` is written by the coordinator, not by this research.

## 7. Tests (before the camera)

1. **Host (Python, `test/test_layout.py`)**: parse `ov_layout.h`. Rects inside 320 x 240; pairwise disjoint (including PIP); `chars x 12 - 2 + 1 <= w`; `h >= 7 x scale + 2`; bit unique per row, in the bit table, user bits only for non-derived rows; colours in {1, 6}; `OV_EXT` addresses inside claimed runs; `FONT_CHARS` length equals glyph rows, no duplicate char, each row < 0x20; fixed-address table slots; RAM ranges disjoint from the README claims.
2. **Simulator (`test/run.sh`, `mn10300-elf-run`, as stage 0)**: real `ov.c` against a plane array. Sweep boxes (x, y, w, h around 0, 1, 319, 320, 321, 239, 240, 241, 0xFFFF), scale 0-4, colour 0-7, NULL, strings with unknown / lower-case / very long text. Assert: pixels written only inside box intersect plane; a rejected call writes 0 bytes; colour map ({2,3,5,7} -> 1, 0 only for fill); no partial glyph; glyph pixels equal a reference render of the font; outline writes index 4 only; returned count; `ov_set` on derived or out-of-range bits changes nothing; `ov_toast` bounds; `ov_tick` / `ov_post` call sequence against a C model (refusal clears `owned` and keys; falling bit clears rect; marks pass restamps all; text pass redraws changed rows only); d2, d3, a2, a3, sp preserved.
3. **Mutation**: no tool for MN10300 C. Reuse the stage-0 text mutator (operators, constants, branch senses) on `ov.c` against test 2; `mutmut` on `build_ov.py` helpers and the host test parser. Required: no survivor on the clip and validation comparisons (`>` vs `>=` at 320 / 240, `scale`, colour map). Triage each survivor as missing test (write it) or equivalent (say why). Report the score and survivors in the build commit message.
4. **CRAP** (threshold 30): split so that `ov_text`, `ov_tick` are each <= 10 (`ov_clip_ok`, `ov_glyph`, `ov_put_glyph`, `ov_context_ok`, `ov_effective`, `ov_draw_row`, `ov_hide`). `lizard` for complexity, simulator branch coverage for C (not a standard tool: say so in the report); `coverage.py` branch + `radon` for `build_ov.py`.
5. `tools/make.py apply` + `verify` clean; stock-byte diff lists only #49's sites.

## 8. Camera test (first flash is stock or v25, as always; build `e-p1-v26-ovapi`)

| # | Do | Pass if |
|---|---|---|
| C1 | Flash, MENU > Setup > FIRMWARE | BODY 2.6, start-up time as v25 |
| C2 | P, AF, face detection off, all rows OFF | PROBE (bit 6) shows the API self-test: (a) 7 swatches 16 x 16 of indices 1-7 each labelled with its digit; (b) a row of 5 boxes touching x 8 / x 207 / y 40 / y 167 edges, then 4 malformed calls per pass (x + w = 321, w = 0, scale 4, colour 2) that must draw nothing; (c) `LABEL` text "2.6" at its rect |
| C3 | Look at (a) | swatch 1 white; 2 PEAKING colour or black-or-transparent (no marks body, I: may be black); **4 visible and not transparent (D4)**; 5 cyan, 6 green, 7 peaking copy; note any index shown as black or transparent. Photograph the screen |
| C4 | Look at (b) | edge boxes complete, none cut, **nothing outside the PROBE rect** (compare with the layout outlines); malformed calls draw nothing; no hang over 1 minute |
| C5 | `~ & ? _ ' ( ) , !` test string in PROBE | every glyph readable at scale 2; list any that is not |
| C6 | Toggle bits with the probe's key or `OV_DEFAULT` rebuild: raise / lower bit 4, bit 2 (test string) | a falling bit clears its rect, no stale pixels; others unchanged; `ov_toast("API OK", 60)` shows in STATUS and disappears (measure the real seconds: calibrates D7) |
| C7 | All rows on with their worst-case string (diag `OV_TEST`: `W` x capacity), INFO through every display mode, P and ART | list every stock item that touches a rect (histogram, level, shooting info, battery icon, warnings, AF frame): this fixes 3.3. Stock items stay intact |
| C8 | ZEBRA NORMAL with a bright lamp, then MF + PEAKING red / yellow / white, PEAKING LVL LOW / HIGH, all rows on | marks as in v25; rows restamped; note any blink of the text (decides #49 stage 2); colours correct |
| C9 | OK (Live Control), MENU, playback, half-press AF, burst, sleep and wake, face detection on (iAUTO), magnify x7 / x10, movie button, HDMI if available | no overlay over menus, no stale pixels after return, face frames stock, no hang, HDMI shows none |
| C10 | Set bit 7 (CLEAN) then clear | plane hidden then the same rows back |
| C11 | Shoot RAW+JPEG with all rows on, 5 photos and a burst; `cd tools && uv run --no-project --with pillow --with rawpy python -I photo_check.py "/Volumes/NO NAME/DCIM"`; open the JPEGs | 0 errors; no overlay pixel in any image |
| C12 | Cadence: phone slow-motion recording against `e-p1-v26-sa-both2` and pinned 2.3 | not slower than sa-both2 with the same rows (the #49 step 12 measurement) |
| C13 | ALL RESET, power cycle; hold OK at power-on with the card | settings as stock reset (PEAKING LVL LOW is stock); the updater runs |

Regression: `docs/camera-checklist.md` rows 1-13 (BODY digit 2.6), v26-s0, sa-zebra and sa-sens passes repeated, `tools/photo_check.py` 0 errors.

## 9. Edits each spec takes when merged (so the contract and the specs agree)

| Spec | Edit |
|---|---|
| #17 | rect LABEL {8, 8, 228, 16}; `fmt_label`; drop its font additions (D7 done here); (8, 108) only as `OV_LABEL_LOW`; D4 (MF + peaking) is solved by restamp |
| #41 | METER row, producer / drawing split (3.5); drop the REL table; state byte `meter_len` |
| #42 | BATT {240, 8, 72, 16}; `~` allowed; (272, 4) dropped |
| #45 | palette 5 cyan, 7 peaking copy confirmed; D4 closed |
| #46 | DIST {8, 200, 88, 16}; own glyph table dropped; entry 0x6F33680A becomes `fmt` |
| #47 / #73 | DOF {96, 200, 196, 16}, own bit 8; D2 of #47 / D6 of #73 answered by D8 here |
| #74 | HYP {8, 184, 196, 16}, own bit 9; entry 0x6F337000 is `fmt` |
| #48 | output rect {224, 100}; enable = `ov_eff` bit 13 |
| #50 | ring entries are masks; feedback `ov_toast`; calls `ov_set` / `ov_toggle` through the thunk table |
| #51 | bit 7; probe RAM 0xAF339E90-0xAF339EBF; probe text uses the PROBE rect |
| #52 | call after `ov_post`; palette read for entries 1-7 |
| #53 | LEVEL {8, 168, 160, 16}, derived bit 10, colour override 6 |
| #71, #72, #26, #81 | `ov_toast` / `ov_status` |
| #116 | EV row, bit 12, fallback only |
| #46, #117, #82, #34, #32 probes | PROBE row instead of a call before `_s0_tick` |

## 10. Decide before build

| ID | Decision | Options |
|---|---|---|
| D1 | `ov_user` / `ov_eff` width | u16 (recommended, 3.2) or keep u8 and share bits as the specs now assume (#47 / #74 / #73 follow DIST, no #48 / #45 / #116 bit) |
| D2 | #45 palette method | OR trick, indices 5 and 7 reserved (recommended; as #45) or priority mask (+4 instructions per cell), which frees 7 for a red warning |
| D3 | Index 6 colour | green (only consumer #53 D3) or yellow; one entry, one colour |
| D4 | Index 4 (16,16,16) visible and `OVF_OUTLINE` default | after C3; default OFF until then |
| D5 | LABEL row | top row (default) or the camera-passed (8, 108) behind `OV_LABEL_LOW`; decided by C7 |
| D6 | Final rects | after C7 (the map is I until then); PIP x 224 or 216 |
| D7 | Toast duration | a pass count calibrated by C6 |
| D8 | #50 ring groups | masks: one entry `DIST | DOF | HYP` (0x0320) so one press shows the whole distance block, plus BATT, METER, LABEL; owner decides with #50 |
| D9 | Bottom strip y 216-240 | kept clear (assumed stock info row, U) |
| D10 | `.text` window | 0x1E00 (this spec); if the estimate in 3.9 is exceeded, move probes to 0x6F336200-0x6F3367FF (named by no spec) |
| D11 | #45 option (c): bit 11 SHADE | only if the owner wants shadow marks independent of ZEBRA |

## 11. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| Index 4 (or 5-7) shows black or transparent | outline missing; swatch test C3 decides | U |
| Stock OSD touches a rect | text over stock rows; C7 moves rects | U |
| Text blinks when marks are on | cosmetic; leads to #49 stage 2 (ping-pong) | U |
| Restamp every pass slows live view | cadence; C12 | U |
| u16 `ov_user`: a reader still treats it as u8 | wrong bit; low byte kept, host test greps users | I |
| 7.3 KB window too small | move probes (D10) | I |
| `ov_toast` set from another task while the compositor reads it | torn string; copy into a staging buffer, then a one-byte `len` store last | I |

Rollback: power off, hold OK at power-on with the previous firmware file on the card. The updater runs before segment B is loaded; the changed bytes are 0xFF runs and the segment-B hook (V: stage 0 README s3, `overlay.md`). Pinned v26-s0, sa-sens, sa-zebra stay untouched.

## 12. Rows to add to `docs/specs/README.md` (the coordinator adds them; this research writes only this file)

Clash line:
`- **Overlay API (#86, `issue-86-overlay-api.md`):** one contract for every drawing spec: palette (text {1, 4, 6}, marks {2, 3, 5, 7}), u16 `ov_user` (bits in section 3.2), layout map (3.3), one font, one link 0x6F334200-0x6F335FFF (assert 0x1E00), API thunk table 0x6F334300-0x6F33437F, call order of `s0_lv` (3.8). #49's palette 4-7 and the rects of #41 / #46 / #47 / #48 / #53 / #74 are superseded by it.`

Claimed free space:
`| 0x6F334200-0x6F335FFF (7,680 B, one link; thunk table 0x6F334300-0x6F33437F), RAM 0xAF339EC0-0xAF339F3F (STATUS block, row keys); u16 ov_user at 0xAF339E02 | #86 overlay API (with #49; build spec e-p1-v26-ovapi) |`
