# Spec: issue #51, clean live-view display (SA-14): `e-p1-v26-clean`, probe `e-p1-v26-cleanp`

Issue: https://github.com/Ilia/pen-ep-mods/issues/51 (SA-14). Prerequisite in the issue: #49 (SA-12, `docs/specs/issue-49-overlay-compositor.md`).
Related: #50 (`docs/specs/issue-50-overlay-toggles.md`, owns the Fn value 175), #41 meter, #42 battery, #17 film name, #28 (CT-01, Fn list).
Date 2026-12-08. Static research, nothing built, nothing flashed.
Labels: **V** read from the bytes (address given) or from a verified note, **I** inferred, **U** needs a camera measurement.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Stock = `firmware/OLY_E_068_1402_0000_0000.BIN`, unpacked block 0.

**Built 2026-12-23 as mode A (`e-p1-v27-overlays8`).** The probe `e-p1-v27-cleanp` on the owner's camera (photos, P mode, MF and S-AF):

| Screen | K | P | T | S | M (info 40) | I | J |
|---|---|---|---|---|---|---|---|
| Picture only | 0083 or 0100 | 0082 | 0006 | 0002 | **0000** | 0500 | 0000 |
| Information, histogram, grid | 0083 | 0082 | 0005 | 0002 | 0001 | 0500 | 0000 |
| Zoom frame (seen in S-AF) | 0083 | 0082 | 0005 | 0002 | 0008 | 0500 | 0000 |
| Level gauge | 0083 | 0082 | 0006 | 0002 | 000B | 0500 | 0000 |
| Live Control | 0004 (OK) | 0140 | 0008 | 0002 | 0001 | 0500 | 0000 |

D, E and F were 0 throughout. Keys: INFO 0083, Fn 000D. `ov_effective` returns 0 while info 40 is 0: everything of ours goes, peaking and zebra
included (section 3.1), nothing is stored, no key hook. The state is the camera's own, so D2, D3 and D5 fall away. The name and the meter
also go while T (0x60240464) is 8. Not separable with these rows: histogram, information and grid (the MF meter lies on the histogram).
Not tried on the camera: A / S / M, ART, iAUTO, SCN, INFO SETTING changes.

## 1. Goal and acceptance (from the issue)

Clean live view: hide the optional overlays, keep the essential safety warnings, restore the previous display on exit. Reuse the native INFO mode if that is enough.
Rules of the issue: no new persistent setting unless needed (FR2); unsupported input gives a safe fallback, never a partial change (FR3); overlay data never reaches still files.

| ID | Criterion (SA-14-AT) | Pass if |
|---|---|---|
| C1 | Cycle INFO / clean state, half-press, playback, mode change | optional labels clear; stock battery warning and AF/INFO content remain exactly as stock; after clean is left, the previous overlays are back, same colours, same rows |
| C2 | Negative / fallback | clean toggled in menu, playback, Live Control, face detection, magnify, HDMI: no hang, no unrelated setting change, no stale pixels; with clean off the build equals `e-p1-v26-ov` |
| C3 | Regression | `docs/camera-checklist.md` rows 1-13; `tools/photo_check.py` 0 errors; no overlay pixel in any JPEG/RAW |
| C4 | Evidence | sha256 of stock and builds, readings, open items in `research_notes/E-P1 clean live view/README.md` |

Non-goals: hiding stock OSD that the camera draws (stock INFO styles stay the camera's), movie changes, a new menu row, a card config file.

## 2. Facts the design stands on

### 2.1 Our side (from #49, all V unless marked)

| Fact | Address / source | Label |
|---|---|---|
| All custom overlays live in one plane: 320x240, 1 B/pixel, id 0x1F01 = 0xAEE20000, index 0 transparent; show state byte 0x6025B909; hide = `fw_plane_show(4, 0)` | #49 s2; overlay.md | V |
| Hook: mov task wait wrapper 0x6F52FB4E (offset 0x39E72E), once per pass; `s0_lv` at 0x6F334200 runs SD body, compositor tick, marks body, replay | stage 0 README | V |
| #49 design: `ov_user` byte at 0xAF339E02, bit 7 = CLEAN, `ov_effective()` returns 0 while bit 7 is set, `ov_tick` then owns the plane and hides it; `ov_set(bit, on)` is the one writer. **Not built yet** | #49 s3.1, s3.4 | V (design) |
| Hide rule: kind 4 only when 0x6025B909 == 2 and the face task does not hold the plane (0x60266769 != 0). Every refusal clears `owned` so the next owned pass redraws | #49 s3.4 | V |
| First show reloads the palette when 0x6025B909 != 2, so a hide then a show restores colours | overlay.md Q2 | V |
| Safe context to touch the plane: `0x6025D328 == 60`, `0x601F79AD == 1`, `0x60266769 != 0`, `fw_display_lcd() == 0`, gate 0x6F5220CB == 0 | `s0_tick` | V |
| Stock OSD (shooting info, battery icon, warnings, AF frame, Live Control, level gauge, histogram) is drawn in other planes by stock code; our code never writes them. Hiding our plane therefore cannot remove a stock warning | stage 0 README s4; live-view-display.md s3 | V (not written), I (z-order U) |

### 2.2 Stock INFO side (new in this research)

| Fact | Address / source | Label |
|---|---|---|
| Menu item 2174 "INFO SETTING" (text 486, GUI 542) is in Custom/Setup menu screens 5, 6, 7. Row element 795 (op 43 binds item 2174), pop-up element 796 with two rows: "INFO" (GUI 548, param 0) and "LV-INFO" (GUI 705, param 1) | element table 0x6F45AA0C: 795 @0x6F4023C4, 796 @0x6F40248C; menus.txt | V |
| No instruction loads 2174 as an immediate (`mov 2174,d0` and the 32-bit forms: 0 hits in block 0). The item is handled only through data: the composite-item table at 0x6F3E85F8 has the record `{id 0x87E (2174), list 0x6F3E7C0A, n 2}`, list bytes `04 0B` = infos 4 and 11 | scan of block 0; table read | V (records), I (that infos 4 and 11 are the two INFO enable masks) |
| Info 4: tag 0x80CA, default 1280 (0x0500). Info 11: tag 0x82A9, default 0 | `ep1-menu/info.txt` | V |
| Info 154 is "g_mode_super_control_panel" (default 2, tag 0x8A81); info 40 is "g_mode_simple_disp" (default 1, tag 0x8321); info 41 is "g_mode_through". The names come from the mode dump 0x6F3E0100, the ids from the snapshot function 0x6F3DB400-0x6F3DB4C0 (e.g. `mov 40,d0; call 0x6F394668; movbu d0,(0x6024485d)`) | 0x6F3DB472, 0x6F3E0124 | V |
| Current OSD screen id: u16 at 0x602435F2, written by 0x6F39D9BE(d0) (about 100 call sites in 0x6F3549F2-0x6F3DF2B8 and the draw code 0x6F39D9C5-0x6F39DD4E); `apposd::draw_osd` 0x6F39DFCB runs the element interpreter over the element table pointed to by (0x6F3ECA80) = 0x6F45AA0C | disassembly | V (writes), I (meaning) |
| Info-layout type: u16 at 0x60240464, set by 0x6F37C7A9(d0) (callers pass 1, 8 or 9; 8 is the Fn picker screen). 0x6F37C7A9 also reads infos 154, 41, 65, 40 | 0x6F37C7CD | V (write), I (meaning) |
| Display-page words 0x60243E48 / 0x60243E4A, and 0x60243E4C (== 1: OK opens Live Control, else Super Control Panel) | Fn film looks option-b.md; 0x6F3B72C7 | V |
| **Correction**: `option-b.md` calls setting 34 the "display style". Item 34 is "CARD SETUP" in menu screen 1 (`menus.txt`) and the code at 0x6F3CE096-0x6F3CE0AC compares it with 0x3000, 0x3001, 0x1001, 0x2001, 0x2000 (card slots). Setting 34 is not the INFO state | 0x6F3CE013-0x6F3CE08E | V (text, values), I (meaning) |
| The variable the INFO key changes and the INFO key code: **not found**. The key post function is 0x6F1C201F (below); the assignable-key table 0x6F3E9470 lists only 0x0D (Fn), 4, 5-8, 0x112, so INFO is a hard-wired key whose code is not in it | see 2.3 | U |
| Whether the E-P1's live-view INFO cycle contains an image-only style | manual knowledge, not bytes | U |

### 2.3 Key post (for a key filter or a key log)

| Fact | Address | Label |
|---|---|---|
| `ui_key` posts every key event through 0x6F1C201F (d0 = event). 4 call sites, each `call 0x6F1C201F,[d2,a2],44` (7 B): 0x6F1C16E4, 0x6F1C1B3B, 0x6F1C1BAB, 0x6F1C1F59 | scan of block 0 | V |
| Event word: low 16 bits key code, high half 0x0200 press, 0x0201 release, 0x0202 repeat | 0x6F1C2043-0x6F1C205C (tests `and -65536 == 0x02000000` for keys 5-8) | V for 5-8 press, I for the rest |
| Entry bytes: `82 aa 00 c9 05` = `mov d0,d2; cmp 0,d2; bne 0x6F1C2027`; the fall-through at 0x6F1C2024 is `df a0 2c` = `ret [d2,a2],44`. Block-0 offset of the entry 0x30BFF | stock bytes read | V |
| No build in `builds/*.json` (all 70, 7,149 block-0 ops) writes 0x30BFF-0x30C5F | interval compare, 2026-12-08 | V |
| ABI: `call` stores the return address at (0,sp) without moving sp. A stub that calls C must `add -12,sp` first (stage 0 rule) | stage 0 README s1, Opus note 4 | V |
| The function may run on the update path (U): the stub must touch only its own RAM bytes and never the plane | fovea README line 168 | I |

## 3. Design

### 3.1 What "clean" is

`CLEAN` is bit 7 of `ov_user` (#49). While set, `ov_effective()` is 0, so `ov_tick` draws nothing, hides the plane, and the marks body (peaking, zebra) is not run (saves the cell loop too). Nothing else changes: no setting is written (FR2), the PEAKING / ZEBRA / PK LVL rows keep their values, `ov_user` bits 2-4 keep theirs. "Restore on exit" = clear bit 7: the next owned pass redraws everything from the unchanged preferences (V: the `LAST` key of sa.S differs from 0, so it re-shows and reloads the palette).
Essential warnings: none of ours is essential (battery % of #42 is informational; the stock battery icon and warnings are stock planes). The stock OSD is never touched.

### 3.2 How CLEAN is set (three modes, decide D1)

| Mode | What | Needs | Cost |
|---|---|---|---|
| A. Follow the native INFO style | `ov_clean_sync()` each pass: bit 7 = (native word == IMAGE_ONLY value). Read-only; no key hook; no stored change | the probe result (3.3): a RAM word that identifies the image-only style | about 40 B C, plus one thunk if the word is an info id (getter 0x6F34CA1E: `call ...,[d2,d3],12`, d0 = id, result d0) |
| B. Key filter | stub at 0x6F1C201F toggles bit 7 on a chosen press event (e.g. INFO). The event always passes on to stock (never swallowed) | the key code from the probe | 5 B hook + about 50 B stub + 40 B C |
| C. Fn value | new Fn FUNCTION value "CLEAN VIEW" built by the same builder as #50's 175 and #28's 174 | #50/#28 builder; 13 entries do not fit the 24 B list at 0x6F330F60 (12 do): new run | M, 12-entry layout is already U in #50 |

Recommended: probe first, then A if a word identifies the style, else B, with C as the Fn-based second trigger. A and B can coexist (B toggles a manual state; A forces on).

### 3.3 Probe build `e-p1-v26-cleanp` (camera step 1; answers the open U facts)

Start from `builds/e-p1-v26-s0.json` (the "2.6" text demo). New code in the s0 run, no new menu, no stored change:
- `s0_tick`'s text becomes up to 10 lines of 5x7 glyphs (scale 1, 8 px pitch) at plane x 8, y 40: label letter + 4 hex digits. The font has 0-9, A-Z and ':' already (stage 0, 43 glyphs).
- Rows: `K` last key event (low 16 bits of a u32 written by the key stub), `P` u16 0x602435F2, `T` u16 0x60240464, `D` u16 0x60243E4C, `E` u16 0x60243E48, `F` u16 0x60243E4A, `S` info 154, `M` info 40, `I` info 4, `J` info 11 (info ids through the getter thunk).
- Key stub at 0x6F1C201F (3.5 without the toggle): store d0 (event) into a 4 B `.data` cell; pass through.
- Redraw only when a value changes (compare with the last drawn copy, 40 B of `.data`).
Size: about 260 B text, 40 B data, 60 B stub. Everything is read-only apart from the plane and our own bytes.

### 3.4 Mode A: the sync function

```
void ov_clean_sync(void) {            /* called from ov_tick before ov_effective */
    if (!SYNC_ENABLED) return;        /* build constant, 0 in the probe build */
    int v = read_word();              /* u16 load or info getter, fixed by the probe */
    ov_set(7, v == IMAGE_ONLY);       /* a manual CLEAN from mode B stays on if set: OR, not overwrite (D3) */
}
```
`SYNC_ENABLED`, `read_word`, `IMAGE_ONLY` are filled in after the probe. If two styles share the same value for every candidate word, mode A is NO-GO and B/C apply.

### 3.5 Mode B: the key stub

```
; entry: jmp from 0x6F1C201F, d0 = event; d1, d2, a0, a1, a2 free; d3, a3 must survive; (0,sp) = return address
ov_key:  add  -12,sp
         mov  d0,d2
         call ov_key_c            ; d0 = event, C: void ov_key_c(unsigned ev)
         add  12,sp
         mov  d2,d0               ; replay of the 5 displaced bytes
         cmp  0,d2
         beq  .ret0
         jmp  0x6F1C2027
.ret0:   jmp  0x6F1C2024          ; ret [d2,a2],44
```
```
void ov_key_c(unsigned ev) {
    last_event = ev;                                   /* probe only */
    if ((ev >> 16) != 0x0200 || (ev & 0xFFFF) != CLEAN_KEY) return;   /* press only */
    if (*(volatile u32*)0x6025D328 != 60 || *(volatile u8*)0x601F79AD != 1) return;   /* live view only, never on the update path */
    ov_user ^= 0x80;
}
```
`CLEAN_KEY` = 0 (never matches) until the probe gives the code. The toggle is a single byte XOR in our own RAM (0xAF339E02): no plane, no stock call, safe on any path.

## 4. Patch sites (build spec `e-p1-v26-clean`; probe `e-p1-v26-cleanp`)

Start: ops of `builds/e-p1-v26-ov.json` (#49: sa-both2 + s0 + compositor). If #49 is not built yet, #51 cannot be built; the probe only needs `builds/e-p1-v26-s0.json`. Never edit an existing spec.

| # | Address / block-0 offset | Stock -> new | Size | Build |
|---|---|---|---|---|
| 1 | 0x6F1C201F / 0x30BFF | `82 aa 00 c9 05` -> `dc <rel32>` = `jmp ov_key`; rel32 = target - 0x6F1C201F (little endian). Assert `expect` = the 5 stock bytes | 5 B | probe, B, C |
| 2 | `ov_key` + `ov_key_c` in the `.text` of the #49/s0 link (0x6F334200 run, fixed link, no new address range); raise #49's `SIZEOF(.text)` assert from 0x1000 to 0x1200 | 0xFF -> code | about 110 B | probe, B |
| 3 | `.data` of the same link (0xAF339E00 run, uncached alias): `last_event` (4 B), `last_drawn` (40 B, probe only) | 0xFF -> init | 44 B | probe |
| 4 | `ov_clean_sync` + info getter thunk (`fw.S`: `add -4,sp; call 0x6F34CA1E,[d2,d3],12; add 4,sp; rets`, same pattern as the five existing thunks) | code | about 60 B | A |
| 5 | probe text rows replace the "2.6" demo widget | code | about 260 B | probe |
| 6 | start-up stub op 0x205E0 and digit op 0x1DC646: as #49 row 2 (take s0's `.startup`) | | | all |
| 7 | menus, settings, texts | **none** | 0 | all |

Free-run proof (to be asserted by the builder, V today): 0x6F334200-0x6F339E00 is 0xFF in stock and in every build (stage 0 README s2); the reserved ranges of #49 s2 stay untouched. The hook site 0x6F1C201F is outside every range changed by any pinned or candidate build (row above).

## 5. Build, unit tests, mutation, CRAP

1. New folder `research_notes/E-P1 clean live view/`: `build_clean.py` (imports `build_s0.py` / `build_ov.py` helpers and `tools/elf_ops.py`), `src/clean.c`, `test/`. Spec JSON written to `builds/e-p1-v26-cleanp.json` and `builds/e-p1-v26-clean.json` by the coordinator.
2. Builder asserts: `expect` of the 5 hook bytes; rel32 resolves into the link's `.text`; replay bytes in the stub equal `82 aa 00 c9 05` semantics (mov d0,d2; cmp 0,d2; beq; jmp 0x6F1C2027); no overlap with reserved ranges or other ops except the documented start-up stub; `make.py apply` + `verify` pass.
3. pytest `test/test_build_clean.py`: list = base ops + exactly rows 1-6; jump targets; byte-exact stub; no op in 0x30BFF-0x30C5F other than ours; probe build has `CLEAN_KEY = 0` and `SYNC_ENABLED = 0`.
4. Simulator (`mn10300-elf-run`, harness of stage 0, fakes entered the stock way): `ov_key_c` against a C model. Sweep events: every key code class (5-8, 0x0D, 0x112, 0x13F, 0x109, INFO candidate) x press / release / repeat x contexts (`0x6025D328` = 60 / -1 / 0, `0x601F79AD` = 0 / 1). Check: bit 7 flips only on press of `CLEAN_KEY` in live view; nothing else in `ov_user` changes; d3 / a3 / sp preserved; (0,sp) intact; the stub ends at 0x6F1C2024 for event 0 and at 0x6F1C2027 otherwise; d0 is the original event on exit. `ov_clean_sync`: every value of the word x enabled / disabled x manual CLEAN set / clear.
5. Mutation: no tool for MN10300 C. Use the stage 0 text mutator (operators, constants, branch senses) on `clean.c` and the stub; target: no survivor in `ov_key_c`, `ov_clean_sync`, the compare of the event halves, the context guard. Each survivor is a missing test (write it) or an equivalent mutant (say why). `build_clean.py`: mutmut or the AST mutator.
6. CRAP (threshold 30): `ov_key_c` and `ov_clean_sync` complexity under 8 (guard in its own function); report simulator branch coverage or say it is not measured. `build_clean.py`: coverage.py branch + radon.
7. Evidence in the README: sha256 of stock and of each build, test inputs, expected versus actual.

## 6. Camera test checklist (first flash is stock or v25; one build at a time)

### 6.1 Probe `e-p1-v26-cleanp`

| # | Do | Pass if |
|---|---|---|
| P1 | Flash, FIRMWARE > BODY | 2.6, normal start-up |
| P2 | P mode, AF, face detection off | the 10 rows show, values steady, no flicker, picture visible |
| P3 | Press each button once: INFO, Fn, OK, 4 arrows, playback, MENU, delete, shutter half, shutter full | row K changes per button; write down the code of each. INFO code found = pass (else note "not seen") |
| P4 | Press INFO repeatedly through the whole cycle, 3 times round | for every style write down all rows P, T, D, E, F, S, M, I, J. Pass if at least one row separates every pair of styles, repeatably |
| P5 | Repeat P4 in A, S, M, ART 1-6, iAUTO, MF, AF, with PEAKING on | same values per style in every mode; list the differences |
| P6 | MENU > INFO SETTING: change which styles are in the LV-INFO cycle; repeat P4 | rows I and J change; the style values do not |
| P7 | Write down by eye what the stock OSD shows in each INFO style (histogram, grid, level, shooting info, battery icon) and whether any style shows no OSD at all | answers 2.2 last row; fixes IMAGE_ONLY |
| P8 | Hold OK at power-on with the card | updater runs (the key hook did not break it) |

### 6.2 Final `e-p1-v26-clean` (after #49 is built and camera-passed)

| # | Do | Pass if |
|---|---|---|
| F1 | Flash, BODY 2.6; rows PEAKING red, ZEBRA NORMAL, PK LVL NORMAL; MF live view | overlays as `e-p1-v26-ov` |
| F2 | Trigger CLEAN (mode A: INFO to the image-only style; mode B: the key) | all our marks and text gone within 2 frames; stock OSD identical to what stock shows in that INFO style; no stale pixel |
| F3 | Leave CLEAN | the same overlays back, same colours; rows in MENU unchanged (screenshot or note values) |
| F4 | CLEAN on, then half-press AF, shoot, burst, rec view | no overlay, no hang, photos saved |
| F5 | CLEAN on, MENU, playback, Live Control (OK), back | no overlay over menus; state after return as D2 says; no stale pixel |
| F6 | CLEAN on, turn the mode dial P, A, S, M, ART, iAUTO | no hang; face detection: stock face frames still show |
| F7 | CLEAN on, magnify x7 / x10, movie, HDMI if available | no hang, nothing of ours on HDMI |
| F8 | Low battery warning (if a nearly flat battery is at hand) | stock warning and icon behave as in stock in the same INFO style |
| F9 | Power off and on | CLEAN state = the choice of D2; rows kept |
| F10 | Shoot 10 JPEG+RAW with overlays on and with CLEAN on; `cd tools && uv run --no-project --with pillow --with rawpy python -I photo_check.py "<card>/DCIM"` | 0 errors; no overlay in any image |
| F11 | Key hook only: every other button still works (Fn picture mode, arrows, OK, playback, menu); Fn FACE DETECT as stock | exactly as v25 |
| F12 | Cadence: phone slow-motion recording with a moving subject, v26-ov versus this build, CLEAN off and on | CLEAN off: same as v26-ov; CLEAN on: not slower |
| F13 | Regression `docs/camera-checklist.md` rows 1-13; hold OK at power-on with the card | all pass; updater runs |

## 7. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| The native INFO style cannot be told apart from our side (no word differs, or the cycle has no image-only style) | mode A impossible; B or C only | U (probe P4, P7) |
| The probe words are not what they seem (0x602435F2 etc.) | wrong decision | U (probe P5, P6 check they are stable) |
| Key stub on the update path crashes | OK-held updater fails | I: stub only touches our own RAM, guarded by `0x6025D328 == 60`; P8 and F13 test it. If P8 fails the hook is NO-GO |
| Key stub clobbers d3, a3 or (0,sp) | hang on the first key | I (simulator test; same frame rule as stage 0) |
| CLEAN hides our plane but a stale pixel stays | cosmetic | I (hide path of #49; F2) |
| Plane z-order over stock OSD | text over stock | U (from #49 layout probe) |
| The INFO key code is also used by another handler we do not see | double action | U (B never swallows the event; the stock cycle still happens) |

Rollback: power off, flash the previous file; hold OK at power-on with the card: the updater runs before segment B is loaded; the changed bytes are the key function entry (kernel range, restored from flash at every reset: V stage 0 README s2), and unreferenced 0xFF runs.

## 8. Decide before build

| ID | Decision | Options |
|---|---|---|
| D1 | Trigger | A (follow native INFO, needs probe), B (key filter), C (Fn value), A + B |
| D2 | Lifetime of CLEAN | stays across menu / playback round trips and resets at power-on (recommended, RAM byte); or auto-clears when live view ends; or baked `OV_DEFAULT` bit 7 |
| D3 | A and B together | OR (manual CLEAN stays on even if the style changes) or A overwrites |
| D4 | Does CLEAN hide our own low-battery text (#42) | yes (recommended; stock warning remains) or keep it when the level is below a threshold |
| D5 | Key to use for B | the code found in P3 (INFO is the natural choice because the stock cycle still runs) |
| D6 | Probe rows and word list | as 3.3; add rows if P4 finds no separating word |

## 9. Dependencies

- Needs #49 (`ov_user`, `ov_set`, `ov_effective`, the merged s0 + sa-both2 base). The probe does not.
- Shares the Fn-value method with #50 (175) and #28 (174) for mode C; do one builder.
- The key log of the probe also answers the open "Fn key code" and "INFO key code" unknowns of the fovea and screen-aids notes, so it may be built first and independently.
- Effort: probe S; clean bit and mode B after #49 S; mode A S once the word is known; Fn value M. Overall **M**.

## Builds: reproduce and rebuild

| Spec | SHA-256 | State |
|---|---|---|
| `builds/e-p1-v27-cleanp.json` | `163a0cee9bc4bf8fab9903f1d31dd59bf25c1d6da74e2a252e7295c88f080cd4` | Diagnostic probe built, 4/4 host checks; camera pending. No final CLEAN build. |

The probe starts from pinned `e-p1-v26-s0` (SHA-256 `ed100c41…601f`),
not the in-progress compositor. `CLEAN_KEY=0`, `SYNC_ENABLED=0`; it only
logs the event and draws the ten rows. `clean_key_event` writes our RAM
on every path and the stub returns the original event through both stock
exits. The data layout is explicit: owned/probe at `0xAF339E00/01`, event
at `0xAF339E04`, ten previous values at `0xAF339E08`.

```sh
python3 -I tools/fetch.py e-p1
python3 -I tools/make.py builds/e-p1-v27-cleanp.json
```

Regenerate the spec with GCC 16.2.0 and binutils 2.43.1 from
`build/toolchain/bin`, the pinned stage-0 spec and `src/`:

```sh
python3 -I "research_notes/E-P1 clean live view/build_clean.py" build/e-p1-v27-cleanp.json
cmp build/e-p1-v27-cleanp.json builds/e-p1-v27-cleanp.json
python3 -I "research_notes/E-P1 clean live view/test_build_clean.py"
sh "research_notes/E-P1 clean live view/test/run.sh" build/clean-test
```

The builder checks the base digest, five allocated sections, code/data
bounds, the stock key-hook bytes and target, live-view replay, erased
space and `make.verify`. The GNU simulator executes the real C/assembly
against stock-call fakes, checks the full plane and all key/register
paths. `emulator/ep1/clean.mjs` executes the candidate bytes before
staging. Camera steps: `docs/releases/e-p1-v2.7-cleanp-test.md`.
No native INFO identifier or final trigger is known until that test.

| Build spec | SHA-256 | State |
|---|---|---|
| `builds/e-p1-v27-overlays8.json` | `d74c5a3d61587d81549fc7c8dee8adb0b8b908c99691b31927e17c2e06e7664d` | Clean view; 10/10 host checks, **passed on a camera 2026-12-23** (owner: "pass"); plan `docs/releases/e-p1-v2.7-overlays8-test.md`; rebuild commands in `issue-50-overlay-toggles.md` |
| `builds/e-p1-v27-cleanp.json` | `163a0cee9bc4bf8fab9903f1d31dd59bf25c1d6da74e2a252e7295c88f080cd4` | Probe; done its job on the camera 2026-12-23 |
