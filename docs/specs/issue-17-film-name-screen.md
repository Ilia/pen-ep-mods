# Spec: issue #17 (FL-09) active film name on screen, build `e-p1-v26-filmname`

Written 2026-12-08 from static research. Nothing here is built or camera-tested. Labels: **V** read from the bytes or from a
camera-passed / Opus-verified research note (cited), **I** inferred, **U** needs a camera measurement. "Decide before build" items are
open choices, not guesses: settle each one with the owner before writing code.

## 1. Goal and acceptance (from the issue, FL-09)

Show the name of the active film look in live view, drawn on the CPU overlay plane. Respect INFO / clean view. Do not cover exposure or AF
information. Clear old pixels on mode or slot change. The issue says "when enabled" but also "do not add a persistent setting unless
necessary": see D2.

| Id | Criterion | Pass if |
|---|---|---|
| AT1 | Cycle all six names, incl. the longest SD name (15 chars), in ART 1-6 and in P/A/S/M via Picture Mode / Fn menu; then go to a stock Picture Mode, playback, menu, clean view | Name shown matches the menu name of the active look every time; nothing stale after a change; no clipping at the right edge; no mark in any saved JPEG or RAW |
| AT2 | Negative | Stock Picture Mode, iAUTO, SCN, movie, face detection on, HDMI: no label, no hang, no setting changed. SD name with 1 / 15 chars, non-ASCII, '&' prints sanely |
| AT3 | Regression | `docs/camera-checklist.md` rows 1-13; stage 0 camera checks (README "2.6 stage 0", section 5); peaking as v25 |
| AT4 | Evidence | sha256 of stock and build, photos of the screen per case, `tools/photo_check.py` result, written to `research_notes/E-P1 film name on screen/README.md` and `bodies/e-p1/NOTES.md` test log |

Non-goals: a toggle row (D2), INFO-linked clean view if D3 cannot be found, label in movie mode, labels on the playback screen.

## 2. How stock works (facts to reuse, do not re-derive)

### 2.1 Which film is active

| Fact | Value | Label |
|---|---|---|
| Shooting-mode code setting | prm 0xC011 (runtime copy of 0x85C1). ART 1-6 = codes 70, 69, 71, 72, 74, 73 (movie 79, 78, 80, 81, 83, 82). P/A/S/M = 3..6 | V (`E-P1 art filters in PASM/README.md` Q1, Q2) |
| Picture Mode setting | prm 0x9481; 1-6 stock; v25 adds 7-12 = the six looks | V (same note; v25 camera-passed) |
| **Route A getter stub (v25)** | 0x6F1B2200 (block-0 offset 0x20DE0), 102 B, v25 op "route A getter stub" (also in `builds/e-p1-v26-s0.json`). Entered `call 0x6F1B2200,[d2,d3],12` with d0 = tag, a0 = 0, d1 = 0; returns d0 = `extbu` value; leaves `ret [d2,d3],12` | V (disassembled in the s0 image 2026-12-08: `mov d0,d2; call 0x6F1C0401,[d2,d3],12`, ... `ret [d2,d3],12` at 0x6F1B224A) |
| Its result for tag 0xC011 | in ART: the art code 69-74. In P/A/S/M (mode 3-6) with Picture Mode 7-12: 70,69,71,72,74,73 from the table at 0x6F1B2260. Otherwise the mode code unchanged (3-6, scene codes, 58, ...) | V (stub disassembly; table bytes `46 45 47 48 4A 49`) |
| This is the same value the live-view pipeline and FL-08 use | 14 stock getter calls redirect to the stub (list in the PASM note), incl. LV colour context 0x6F530E13 and still ctx 0x6F21819C | V |

So "active film" = `code = stub(0xC011)`, film if 69 <= code <= 74. No new state, no new setting.

### 2.2 Where the name text is

| Fact | Value | Label |
|---|---|---|
| Name for a code | live RAM text-table entry `0xAFE8F234 + 16 * text_id` (block 1 offset 0x21F914); word 0 = pointer to a record `{u16 n, u16 1, n x UTF-16, u16 0}` | V (`E-P1 film name EXIF/README.md`, Opus-verified; camera-passed as `e-p1-v26-fl08`) |
| text ids by `code - 69` | 58, 61, 60, 62, 59, 63 (codes 69, 70, 71, 72, 73, 74) | V (same note; re-read from the s0 image 2026-12-08) |
| Built-in names in v25 | 69 PRO-MIST (8), 70 LEICA M (7), 71 ORANGE & TEAL (13), 72 EVERYTHING (10), 73 CINE 800 (8), 74 TRI-X 400 (9) | V (read from block 1 of `e-p1-v26-s0`) |
| SD names | the loader repoints the entry when it still holds the English pointer: 1-15 printable ASCII | V (FL-08 note, `docs/look-files.md` tag 706) |
| Other camera language | entry holds that language's built-in name (non-ASCII possible), never the SD name | V (FL-08 note, Opus correction 4) |

### 2.3 Where to draw (the camera-passed overlay)

| Fact | Value | Label |
|---|---|---|
| Plane | 0xAEE20000, 320x240, 1 B/pixel, index 0 transparent, 1 white; buffer id 0x1F01; palette 0x6025D1CC | V (s0 README sect. 4; camera-passed: "2.6" drawn at (8,108), scale 2, no mark seen over menus/playback) |
| Hook | mov task wait wrapper 0x6F52FB4E (block-0 offset 0x39E72E, 9 B) -> `jmp 0x6F334200` (`s0_lv`) -> `s0_tick()`; returns 1 = we own the plane and v25 peaking body is skipped | V (s0, camera-passed) |
| Existing refusals in `s0_tick` (hide the plane by returning 0): mov time-out 0x6025D328 != 60, live-view flag 0x601F79AD != 1, face plane byte 0x60266769 == 0, display size != 0 (HDMI/EVF), gate 0x6F5220CB != 0 | all V, camera-passed (face detection, iAUTO, MF peaking, menu) | V |
| Peaking in MF with a PEAKING colour: tick yields (returns 0), peaking redraws the **whole** plane each redraw | V | V |
| Saved files | the plane is a display layer, not part of the JPEG/RAW pipeline | I. Not yet checked on the camera for s0 ("No s0 files on the card yet", NOTES): AT1 checks it |
| Stock info rows / AF frame positions on the 320x240 plane | not measured. The only placed item is "2.6" at (8,108), which was clear of the info rows | U (D1) |
| Stock INFO display state variable (INFO key cycle, item 2174, `apposd::draw_osd` 0x6F39DFCB) | not traced. No instruction uses 2174 as an immediate (grep of the full stock disassembly, 2026-12-08) | U (D3) |
| Font | `src/font5x7.h`: `" %+-./0123456789:ABCDEFGHIJKLMNOPQRSTUVWXYZ"`, **no '&', no lowercase, no '?'** | V (file read) |

## 3. Design

### 3.1 Behaviour (C, replaces the demo text in `s0_tick`; everything else in s0 unchanged)

```
film_index():  c = fw_mode(0xC011) & 0xFF;  return (c >= 69 && c <= 74) ? c - 69 : -1     // stills only (D6)
name_of(i):    e = *(u32*)(0xAFE8F234 + 16*TEXT[i]);  rec = (u16*)e;  n = rec[0];  valid if 1 <= n <= 31 (the FL-08 bound)
draw_name(i):  chars rec[2..2+min(n,24)): c = rec[k]; if c<0x20||c>0x7E -> '?'; fold a-z to A-Z; glyph or '?' if missing; scale 2 (12 px/char)

s0_tick():
  existing refusals (time-out, LV flag, face, LCD)      -> owned = 0; return 0
  MF && PEAKING colour on                                -> owned = 0; return 0        (peaking draws, name yields: D4)
  fw_plane_gate() != 0                                   -> owned = 0; return 0
  i = film_index(); if (i < 0 || name invalid)           -> owned = 0; return 0        (v25 peaking off-path hides the plane)
  if (!owned || SHOWN_KIND != 2)      { clear; draw_name(i); show(2, 0x1F01); owned = 1; shown = i; }
  else if (i != shown)                { clear; draw_name(i); shown = i; }                // plane already shown: no second show
  return 1
```

Notes: the name is re-read from RAM every redraw (SD names are fixed after boot, built-ins are fixed), so a code change is the only trigger.
`clear` = `fw_plane_clear` (76,800 B, one frame blank at worst, same as stage 0). Cost per pass when nothing changes: one stub call, two
byte compares (I: negligible; U: measure LV cadence by eye against s0).

### 3.2 Patch sites (new spec starts from `builds/e-p1-v26-s0.json`, 195 ops)

| # | What | Address | Block-0 offset | Stock -> new | Label |
|---|---|---|---|---|---|
| 1 | start-up canary stub | 0x6F1B1A00 | 0x205E0 | unchanged from s0 (23 B) | V |
| 2 | mov wait wrapper hook | 0x6F52FB4E | 0x39E72E | unchanged from s0 (9 B, replayed bytes asserted) | V |
| 3 | `.text` (C + thunks + font + rodata) | 0x6F334200-0x6F339E00 (23,552 B budget) | 0x1A2DE0 | s0 has 843 B. Expect about 1.8-2.2 KB (name logic about 600 B, 6 extra glyphs + 'A-Z' reuse, `fw_mode` thunk 20 B). Budget check in `ld` | V (range), I (size) |
| 4 | `.data` | 0xAF339E00-0xAF33A000 (512 B, uncached alias of the same RAM) | 0x1A89E0 | s0 has `owned`, `probe` (2 B). Add `shown` (1 B, init 0xFF). Explicit `.data` init (no `.bss`) | V |
| 5 | new thunk `_fw_mode` in `fw.S` | calls `FW_MODE = 0x6F1B2200` with `[d2,d3],12`, a0 = 0, d1 = 0 (copy of `_fw_get`) | n/a | add `FW_MODE` to `s0.ld`; assert with the build that the 14 bytes at 0x6F1B2200 equal the v25 stub bytes | V |

No other stock byte changes. Nothing in the Exif path (FL-08 is not required and is not included; see 3.4). No menu, settings or text-table changes.
Free space: all inside s0's already-proven run (0xFF in stock and v25, unreferenced; s0 README sect. 2); FL-08 (0x6F33A000+), aspect
(0x6F33A100+), screen aids (0x6F33B800+, 0x6F1B5F00+) are outside it (V, Opus-checked in the s0 note).

### 3.3 Settings, menu, text

None. Names come from existing text records. The FIRMWARE digit stays 2.6 from the s0 canary (name still `BODY 2.6`; 2.? = the `.data` write failed).

### 3.4 Dependencies and merging

| With | What | Label |
|---|---|---|
| FL-02 (Picture Mode 7-12 / route A) | needed: provides the stub 0x6F1B2200. Camera-passed in v25 | V |
| s0 (stage 0 overlay, pinned) | the base. FL-09 only edits s0's C | V |
| SD loader (v25) | gives the SD names through the text entry | V |
| FL-08 (`e-p1-v26-fl08`) | independent (Exif). Merge conflict only on the start-up stub op 0x205E0 (FL-08 writes digit '6'); take s0's op (Opus note: 197 ops, clean) | V |
| SA-12 / zebra / PK LVL (`e-p1-v26-sa-*`) | **conflict by design**: while `s0_tick` returns 1 the peaking / zebra body is skipped, so zebra shows only on passes where the name is not up (never, in a film mode). Combining needs SA-12's compositor (the screen aids note, "coordination") | V (screen aids README Part B) |
| #49 / #50 / #51 (overlay toggles, clean view) | would give the "when enabled" toggle and INFO-linked clean view (D2, D3) | I |

## 4. Decide before build

| # | Decision | Options and what decides it |
|---|---|---|
| D1 | Position and scale | Default `x = 8, y = 108, scale 2` (camera-proven spot). 15 chars at scale 2 = 180 px wide (x 8-188): this reaches the centre AF frame (U where it sits). Options: scale 2 at the left with names clipped to 9 chars; scale 1 (90 px, 7 px tall: probably too small); top or bottom strip clear of the info rows. **Measure first** (step C1 below). Make `NAME_X/NAME_Y/NAME_SCALE` constants |
| D2 | "When enabled" | No spare persistent setting exists once zebra and PK LVL are in (settings 30 and 399 are the last two with no reader, V screen aids README). v1 proposal: always on while a film look is active, off for stock modes (the owner "disables" it by choosing a stock Picture Mode). A real toggle waits for #49's single SCREEN AIDS row, or a non-persistent key toggle (needs the key canary, U) |
| D3 | INFO / clean view | Not traceable from the static data: variable for the INFO cycle is unknown (U). Plan: step C4 below (does the stock info disappear when INFO cycles? does our label stay?). Fix options after the measurement: find the INFO display-mode variable (readers of `apposd::draw_osd` 0x6F39DFCB's state), or the key-post canary 0x6F1C201F from the screen aids note. v1 may ship without it only if the owner accepts the label staying in clean view |
| D4 | MF with peaking on | v1 = no name (s0 behaviour, camera-passed). Option: stamp the name after the peaking body returns each redraw (flicker U), or skip a rectangle in the peaking loop (needs SA-12) |
| D5 | Face detection on | The face task owns the plane, so no name (s0 behaviour). Hook for later: the face task's show call 0x6F56BA0F (s0 README, "M3b", U) |
| D6 | Movie codes 78-83 | Stills only (rules): show 69-74 only. Say so in the issue |
| D7 | Glyphs | Add '&' (needed by the built-in ORANGE & TEAL), '?' (needed by the non-ASCII fallback), and '_', '\'', '(', ')', ',' and '!' (printable ASCII an SD name may use). Fold a-z to A-Z. Anything else prints '?' |
| D8 | Outline for legibility | Palette entries 2-7: entry 2 = peaking colour, 3 = zebra magenta (only with the sa build), 4-7 are (0,0,0). Whether black index 4 shows black or transparent is U (s0 note, camera check 5). Plan: v1 white only, test index 4 as a drop shadow in step C2 and add only if it shows |

## 5. Test plan before the camera

1. Builder: copy `research_notes/E-P1 2.6 stage 0/build_s0.py` to `research_notes/E-P1 film name on screen/build_fl09.py` (same `elf_ops`, free-run, reference-scan, replay-byte and `make.apply`/`verify` checks), point it at the new `src/`. Writes `builds/e-p1-v26-filmname.json` (name, description, `ops`, no pin). Never edit `e-p1-v26-s0.json`.
2. `src/` = copy of the s0 `src/` with `s0.c` changed per 3.1, `font5x7.h` extended (D7), `fw.S` + `s0.ld` + `fw.h` gain `fw_mode` / `FW_MODE`. Keep `s0_canary` as is.
3. Simulator tests: extend `test/harness.c` and `fake.S` (the fakes enter the stock way and clobber every register their caller saved). Cases:
   - code 0, 3-6, 58, 68, 75, 78-83, 0xFF: no film, return 0, plane untouched;
   - codes 69-74 each pick the right text id (58, 61, 60, 62, 59, 63) and draw that record; pixel compare against a reference render of each of the six built-in names;
   - n = 0, 32, 0xFFFF refuse; n = 1, 15, 24, 31 draw and stay inside the 320 px plane (no write outside `PLANE`, last column <= 319);
   - chars 0x1F, 0x7F, 0x20, 'a', '&', '?', 0x3042 (non-ASCII) map as D7;
   - change of code while owned: old pixels gone, no second `show`; plane not shown (`SHOWN_KIND != 2`): clear + draw + show; leaving film mode: return 0 and `owned = 0`;
   - every s0 refusal and the MF-peaking yield still behave as in s0 (re-run all s0 checks, 43+);
   - d2/d3/a2/a3, sp and the replayed hook bytes preserved.
4. Mutation: no C mutation tool is wired; reuse the s0 throwaway text mutator (operators and constants, per s0 README) on the new `s0.c` against the simulator test. Triage every survivor as an equivalent mutant (say why) or a missing test (write it). Builder script: `mutmut` as in `tools/pyproject.toml`, plus a pytest for the allowed-places / free-run checks. Report real numbers.
5. CRAP: threshold 30. `s0_tick` is already about 18 in s0; with the new branches it will pass 30 unless split. Plan: split into `film_index`, `name_of`, `draw_name`, `s0_tick` (refusals only), each at most about 10. Compute complexity with `lizard` (or by hand from the branch list) and coverage from the simulator checks (each branch has a case above); report per function.
6. `python3 -I tools/make.py builds/e-p1-v26-filmname.json` must produce a file that differs from stock only at the listed sites (s0 ops + the new ones); no pin until the camera passes.

## 6. Camera test checklist (owner; flash as always: stock or v25 first, OK-held updater)

Set up: language English, RAW+JPEG, an empty card, `LOOKS/ART1..6.LUT` with names of 1, 7, 15 chars and one with '&' and a lowercase letter.

| # | Do | Pass if |
|---|---|---|
| C0 | Flash, restart, MENU > Setup > FIRMWARE | BODY 2.6 (2.? or 2.5 = fail, flash back) |
| C1 | **Layout**: ART 1 with the longest name, AF live view, face detection off. Photograph the screen. Then INFO through every stock display style | Note where the stock rows, AF frame and the label sit; decide D1 from this. No overlap with exposure or AF info is the pass criterion |
| C2 | Legibility over a bright and a dark scene; (D8) try the black index 4 shadow in a second build only if white alone is poor | Readable at arm's length |
| C3 | ART 1 to ART 6 in turn (also without the SD files: the six built-in names) | Name matches the ART menu name each time; no leftover pixels from the previous, longer name |
| C4 | **INFO / clean view (D3)**: INFO in P and in ART, every style | Record whether the label stays when stock info is hidden. Pass for v1 only if the owner accepts it |
| C5 | P/A/S/M with Picture Mode set to each of the six looks (menu and Fn menu), then a stock Picture Mode | Name appears with the look and disappears with a stock mode. With the Fn menu open: no garbage, no hang |
| C6 | MF with PEAKING on, then OFF; AF/MF switch; face detection on; iAUTO; SCN; movie dial | Peaking marks as v25; label absent with peaking on and in face / iAUTO / SCN / movie; back in AF it returns within a pass or two |
| C7 | MENU, playback, Live Control, half-press, a photo, rec view, a burst (stock Natural), sleep/wake, magnify x7 / x10, movie button, HDMI | No label over menus or playback, no hang, burst block still on for looks |
| C8 | Copy the card, run `tools/photo_check.py`, open JPEG and ORF by eye | 0 new errors; **no label pixels in any image** |
| C9 | Power off/on with a look active | Label returns in live view; settings kept |
| C10 | Hold OK at power-on with the card | Updater still runs (recovery path) |
| C11 | Set the camera language to another one, ART 1 | Built-in name of that language or '?' in place of non-ASCII; no hang |

Regression: `docs/camera-checklist.md` rows 1-13 on this build (row 12: mode, look and peaking kept), stage 0 camera checks 2-7 (README "2.6 stage 0"), live-view cadence by eye against s0.

## 7. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| Label overlaps the AF frame or stock info | cosmetic | U (D1, C1) |
| Label stays in clean view | requirement FR1 not met | U (D3) |
| Repeated `show` / `clear` while shown disturbs the display | flicker | I: avoided by the `SHOWN_KIND` test and no second show |
| The stub or the text table is not what 3.2 / 2.2 say on a body with different language data | wrong or no name | V for the E-P1 1.4 image only (build asserts the stub bytes) |
| Plane colours: index 4 shadow shows as transparent or opaque black | cosmetic | U (D8) |
| Stack: the new calls add about 30 B on the mov task path (s0 headroom is large) | hang on entering live view | I (s0 note: about 390 B used of 2,368 B) |
| Label colour contaminates JPEG | bad photos | I (display layer); checked by C8 |

Rollback: hold OK at power-on with the stock (or any earlier pinned) file alone in `DCOLYMP`; the code sits after the update decision (V, s0 README: "OK-held card update still runs"). Before flashing any other firmware set Picture Mode to a stock entry (README).

## 8. Effort

M: C and tests are small (about 150 lines new, builder copied); the unknown part is layout and INFO behaviour (camera measurement C1, C4). Any later toggle, MF-peaking coexistence and zebra coexistence belong to SA-12.

## Built 2026-12-23 (supersedes sections 3-5 where they differ)

`sdk/features/film/film.c` on the #49 compositor, not a copy of stage 0. The active look is worked out with the stock settings
getter by the rule of the stub 0x6F1B2200 (ART code, else Picture Mode 7-12), so no new thunk is needed. D1: scale 2 at
(8,170), 180 x 14. The stock screen's bottom row (shutter at 94,213, aperture at 147,213) and its right column (from x 279), seen
in the emulator's draw commands, are clear of it; INFO styles are a camera check. D4: the name is stamped over peaking and
zebra. D7: & ? ' ( ) , ! _ added, lower case folded, anything else is '?'. D2: a menu row (#50) in the next build.

## Builds: reproduce and rebuild

| Spec | SHA-256 | State |
|---|---|---|
| `builds/e-p1-v27-overlays11.json` | `5807c8d66020f19b9fd7ad789b4dfdf39499d018cccedeae958b9ff272fbe57f` | the name's outline at x 42, 5 pixels after the mode icon (M ends at x 36; it touched in overlays10), box x 40..193, y 6..17 with two clear columns; plan `docs/releases/e-p1-v2.7-overlays11-test.md` |
| `builds/e-p1-v27-overlays10.json` | `60444195d7fd64283e613ebfeceedf9cccda8c4df49e9d640317f4dd6120cb47` | the name moves top left, right of the mode icon, in font 9 with ink spacing (owner, 2026-12-23: "VELVI A" had a gap after the I in font 7 at a fixed 10); small letters as capitals; row FILM NAME in Custom D since overlays9; plan `docs/releases/e-p1-v2.7-overlays10-test.md` |
| `builds/e-p1-v27-overlays8.json` | `d74c5a3d61587d81549fc7c8dee8adb0b8b908c99691b31927e17c2e06e7664d | `overlays7` plus clean view (#51) and no name or meter in Live Control; 10/10 host checks, **passed on a camera 2026-12-23** (owner: "pass"); plan `docs/releases/e-p1-v2.7-overlays8-test.md` |
| `builds/e-p1-v27-overlays7.json` | `dae74bd1cfb485c2b1e72c4be5de21ee3ec2fc390935dc43e18d6d110be9130f | no flicker with peaking (#49), clean crop edges (#163), PEAKING LVL back under PEAKING; 10/10 host checks; sources in commit 98817c4; **passed on a camera 2026-12-23** (owner: every changed step passes); plan `docs/releases/e-p1-v2.7-overlays7-test.md` |
| `builds/e-p1-v27-overlays6.json` | `b335918a06469e50fa9bc121c27e6c4846393da6fcec93ec944d129b86f1bd70 | superseded by overlays7 before any flash; sources in commit ccb72de |
| `builds/e-p1-v27-overlays5.json` | `bac62345850126d3c4b7f101d68ed64eaae9b01588d149554a35bc6885373324 | **passed on a camera 2026-12-23** (owner: ok; rows switch and are saved, marks gone in AF; live view shudders a little when moving, accepted); superseded by overlays6 (name position); sources in commit 070d2ef |
| `builds/e-p1-v27-overlays4.json` | `b7dfea9b18b5efce501f3b2e03a34b72715c6f6c2c9a749d29681dc46b0953f2 | superseded by overlays5 (corner marks for the meter) before any flash; sources in commit 3c82d2d |
| `builds/e-p1-v27-overlays8.json` | `fc79de94decf9cb2b879df1d6dfb733806bd7f60f08f81ae7b1882c3671f1541 | camera 2026-12-23: both rows switch, name and meter show; superseded by overlays4 (the owner wanted the camera's own font); sources in commit 5b46a19 |
| `builds/e-p1-v27-overlays2.json` | `6c5cce61580f38edc355a422c727e978b1d03ce59d14207326897345f872354f | superseded: on the camera (2026-12-23) the pop-up did not move off OFF (no working copy for ids outside stock's ranges); sources in commit f2926e8 |
| `builds/e-p1-v27-overlays.json` | `313918901afb21151db76b02ca9a63f6cead936701984a10dcc6e4ee66ad4da9 | superseded: on the camera (2026-12-23) the rows did not move off OFF, so neither overlay showed (value records in the raised section A tail, not yet loaded when the camera builds its lookup at start-up). Sources changed in place in the next commit; commit 53d7b6c holds them |
| `builds/e-p1-v27-widgets2.json` | `00844779783f9b954bec46207ad37f3008785f1e40f4810deabe87d110dd4f70` | Trial with the film name and focus meter always on, over `e-p1-v27-fnar`; 9/9 host checks, camera pending |
| `builds/e-p1-v27-widgets.json` | `5ffebb5347298d7d7373764fbc61e1265d40be0d0d485a68be4f3d11dc73354b` | Superseded before any camera result: the meter redrew a steady full bar and both widgets blanked their rect before drawing (possible flicker). Its sources were changed in place, so only the spec rebuilds it |

```sh
python3 -I tools/fetch.py e-p1
python3 -I tools/make.py builds/e-p1-v27-widgets2.json                                  # firmware from the spec
git checkout 070d2ef^ -- sdk && python3 -I sdk/build.py sdk/specs/widgets.toml <ABSOLUTE scratch dir>  # recipe removed since                    # the spec from its sources: same sha256
python3 -I sdk/test/run_all.py <ABSOLUTE scratch dir>                                    # simulator and host suites
```

Needs the C toolchain of `sdk/VERSIONS`; the base is `builds/e-p1-v27-fnar.json`. The builder checks the toolchain, the stock
bytes, the free regions and the hook. Camera steps: `docs/releases/e-p1-v2.7-widgets-test.md`.

Checks, 2026-12-23: as #41. Mutation: `film.c` 104 of 110 killed; the six left are two array sizes, a buffer one byte longer, two
bounds that agree when equal, and a shift that only moves characters the font does not have.

**Camera font (2026-12-23, `e-p1-v27-overlays4`).** Owner: the 5 x 7 plane font looks blocky; use the camera's own, the name under MF.
`sdk/rt/osd.c` reads the camera's fixed live-view fonts where the camera itself draws from them (table 0xAFC9AD5C in the common bank,
11 x {LCD, large} descriptors: u16 crop width, u16 height, 96 glyph addresses for 0x20..0x7F; glyphs are 2-bit run coded, value 1 outline,
3 fill). No Olympus bitmap is in the sources. The name uses font 7 (12 x 20, one glyph every 10 pixels, the font of most live-view text),
box {11, 168, 180, 20}: its fill starts at x 12, MF's left edge as measured on the camera photo (the emulator never draws MF: no lens).
REL uses font 9 (12 x 12, 8 apart). The fonts have no '&': the name shows '+'. Every pixel of a box is written once (a row buffer
in `data_b`). Cost with peaking and both widgets: about 870k instructions per redraw (overlays3: 779k; the camera-passed crop build 617k).
Research scripts: `build/font-research/` (not in git). Mutation: `osd.c` 142 of 154 (survivors: the font-table address the tests replace,
initial values always overwritten, a space already blank, an edge that clamps the same, a deleted statement whose uninitialised value
the compiler fills the same way, a hand-made version of which check 74 kills, and widths of glyphs that do not exist), `film.c` 91 of 97,
`meter.c` 94 of 106 (survivors as before, plus two bounds the rect never reaches). CRAP at most 10. `sdk/specs/widgets.toml` gained
`rt/osd.c`, so it no longer rebuilds the pinned `e-p1-v27-widgets2`; commit 5b46a19 holds the sources that do.

**Place (2026-12-23, `e-p1-v27-overlays6`).** The first estimate of MF's left edge (x 12) was 2 pixels short. Measured on the owner's photo of
`overlays5` through the four corner marks (known plane positions): MF's white starts at x 14, the name's at x 12. Box now {13, 168, 180, 20}. The
emulator never draws MF (no lens), so `emulator/ep1/widgets.mjs` holds the measured value and checks that LEICA M's L starts there.
