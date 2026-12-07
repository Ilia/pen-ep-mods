# Spec: issue #45 (SA-08) highlight and shadow warnings, build `e-p1-v26-sa-shadow`

Issue: https://github.com/Ilia/pen-ep-mods/issues/45 (SA-08, P2). Prerequisites named by the issue: #43 (SA-06 zebra, done and camera-passed as
`e-p1-v26-sa-zebra`) and #49 (SA-12 overlay compositor, spec only). Written 2026-12-08 from static research. Nothing here is built or camera-tested.
Labels: **V** read from the bytes or a cited note, **I** inferred, **U** needs a camera measurement. Block-0 offset = address - 0x6F191420.
"Decide before build" items are open choices for the owner, not guesses.

## 1. Goal and acceptance (from the issue)

Keep the native highlight/shadow display. Add an optional live-view warning for bright **and dark** preview regions, in distinguishable colours.
Disabled or unavailable = stock behaviour, no new persistent setting unless needed (FR2). Bad input or context = fall back, no partial state (FR3).

| Id | Criterion | Pass if |
|---|---|---|
| AT1 | Grayscale ramp or a grey card with both extremes in view; change EV compensation (LIVE VIEW BOOST OFF) from -3 to +3 | Magenta (highlight) area grows with +EV and shrinks with -EV. Cyan (shadow) area grows with -EV and shrinks with +EV. At ZEBRA OFF nothing is drawn. Saved JPEG/ORF are clean |
| AT2 | Negative and fallback | Face detection on, menu, Live Control, playback, magnify x7/x10, movie button, HDMI: no marks, no hang, no setting changed. ZEBRA OFF restores the exact 2.6 `sa-zebra` picture (no cyan, no magenta) |
| AT3 | Regression | `docs/camera-checklist.md` rows 1-13; PEAKING and PEAKING LVL still work; `tools/photo_check.py` 0 errors on every new file |
| AT4 | Evidence | sha256 of stock and build, scenes, the measured black level, cadence result, written to `bodies/e-p1/NOTES.md` and `research_notes/E-P1 screen aids/` |

Non-goals: movie, other bodies, RAW (sensor) clipping, a histogram, any change to the stock playback or INFO display.

## 2. What exists (do not redo)

| Fact | Where | Label |
|---|---|---|
| Zebra: ZEBRA row (setting 30, prm tag 0x81F1, values 0..3 = OFF / LOW / NORMAL / HIGH), marks Y >= 250 / 235 / 220 with plane index 3 (magenta, palette entry at 0x6025D1D8). Camera-passed 2026-12-07: marks follow EV once LIVE VIEW BOOST is OFF | `builds/e-p1-v26-sa-zebra.json` (sha256 `1248d60b...8f4a5d`, pinned); NOTES.md test log | V |
| Body `sa_body`: 561 B at 0x6F1B5F00-0x6F1B612F (block-0 offset 0x24AE0), one op in the zebra list with `expect` = 561 x 0xFF. Source `research_notes/E-P1 screen aids/src/sa.S` | read back from the list | V |
| Hook: v25 body entry 0x6F1B1F35 (offset 0x20B15) = `jmp 0x6F1B5F00` (`dc cb 3f 00 00`); the body is entered inside `call S,[d2,d3,a2,a3],20` and leaves with `ret [d2,d3,a2,a3],20` | sa.S header | V |
| Plane 0xAEE20000, 320x240, 1 B per pixel, id 0x1F01. Index 0 transparent, 1 white (stage 0). Palette is 8 entries read from RGB bytes at 0x6025D1CC + 4 x index, loaded only on a show while 0x6025B909 != 2. Entries 2 and 3 are written directly by sa.S (0x6025D1D4, 0x6025D1D8) and the camera shows them | `overlay.md` Q2; sa.S `first:`; sa-zebra pass | V |
| Entries 4-7 hold RGB (0,0,0) at start-up. Whether (0,0,0) at 4-7 shows black or transparent is not known; we write real colours, so it does not matter for this feature | `overlay.md` Q2 | V / U |
| Cell loop: 160 x 120 cells; the sample Y(x,y) is at `a0`; zebra bias in `a2`, threshold in `a3`; every cell writes 2 plane bytes twice (2x2 px) | sa.S `draw:` | V |
| The plane is hidden and the body does nothing when `0x6025D328 != 60` (through-run off: menu, playback, capture), the face task holds the plane, the display is not the LCD, or the gate is set | sa.S `same:` | V |
| **Stock playback** has INFO displays named IMAGE ONLY / INFO / OVERALL / **HIGHLIGHT&SHADOW** (texts in block 1 at 0x21ECBE-0x21ED00; the list `IMAGE ONLY|INFO|OVERALL|HIGHLIGHT&SHADOW|Fn FACE DETECT`). The "INFO SETTING" row is element 795 (record 0x6F4023C4, item 2174, GUI 542) | block 1 bytes; element record read | V for the strings and the row, I that the list is the INFO-cycle choice |
| The display driver has a highlight and a shadow mode: VSC registers HILIGHT1-4 (0x9BE001EC-0x9BE001F8, shadow copies 0x60256C38-0x60256C44), setter functions 0x6F519D00 and 0x6F519EC6 (entries 21 and 22 of the display command table, ROM image 0x6F3439E4 / 0x6F3439E8), strings "[disp]hilight mode error" 0x6F58C34C and "[disp]shadow mode error" 0x6F58C365 (referenced by 0x6F515AB8 and 0x6F515AE9 inside 0x6F515A8D, which validates and copies a 19-byte highlight colour record to 0x60256654 and a shadow record to 0x60256667) | disassembly of b0.bin | V |
| Which stock screens turn that hardware on (playback only, or also live view), and its colours, were **not traced** | - | U |
| Spot metering modes "SPOT HILIGHT" / "SPOT SHADOW" (block 1 near 0x21C5C0) are metering texts, not warnings | block 1 | V |
| No setting is free for a new row: 30, 399 and 264 are all used; 73 and 74 are not usable | screen aids README, Part B | V |

## 3. What #45 adds beyond zebra and the stock playback display

| Feature | Zebra (#43, built) | Stock playback HIGHLIGHT&SHADOW | #45 |
|---|---|---|---|
| Highlight marks in live view | yes, magenta, 3 levels | not in live view (I; U see step 6) | already done by zebra, reused unchanged |
| **Shadow marks in live view** | no | no | **new**: cyan, Y <= 5 / 20 / 35 (levels paired with ZEBRA LOW / NORMAL / HIGH) |
| Colours distinct | one colour | stock colours (U) | magenta (bright) and cyan (dark); peaking colour can overlap shadows (index rule 4.3) |
| Playback | untouched | stock | untouched (the body refuses outside live view, V) |

The highlight half of SA-08-FR1 is the zebra. The new work is the shadow half and the rule that both appear together.

## 4. Design

### 4.1 Shadow mark in the existing cell loop

Same sample, one more test per cell. After the zebra block, reload Y and compare with a threshold held in a **stack local** (no free register: d0-d3 and a0-a3 are all used; no new RAM; no state byte, so no clash with #10 and #41 state bytes):

```
movbu (a0),d0        ; Y  (zebra block clobbered d0)
mov   (0,sp),d3      ; shadow limit T (-1 = off)
sub   d0,d3          ; T - Y
asr   31,d3          ; -1 where Y > T
not   d3             ; -1 where Y <= T
and   0x0505,d3      ; two pixels of index 5
or    d3,d2          ; merge with edge (2) and zebra (3)
```

About 18 B and 7 instructions per cell (I: +22 % of the loop; cadence **U**). Setup in `draw:` after the idx check: `add -4,sp`, compute T from ZB (ZB 1 -> 5, 2 -> 20, 3 -> 35, else -1), `mov d0,(0,sp)`. The one matching `add 4,sp` goes right after the row loop ends, before the `SHOWN` test, so both exits (`beq done` and the final `ret`) are balanced; the earlier `bcc done` (bad buffer index) sits before the push. About 40 B. Palette: at `first:` write entry 5 (0x6025D1E0) = cyan (0,255,255) and entry 7 (0x6025D1E8) = a copy of entry 2's three bytes. About 50 B.

Size budget: **+144 B maximum, body <= 705 B, ends <= 0x6F1B61BF** (offset 0x24D9F). In a merged build the three deltas add (see 7).

### 4.2 Levels (decide, section 8 D2)

| ZEBRA value | Highlight (as now) | Shadow limit T (Y <=) |
|---|---|---|
| 0 OFF | none | -1 (none) |
| 1 LOW | Y >= 250 | 5 |
| 2 NORMAL | Y >= 235 | 20 |
| 3 HIGH | Y >= 220 | 35 |

Symmetric about the ends (255-Y = 5/20/35 vs Y = 5/20/35). The live-view black level is **U** (full range 0-255 is I, since 250 reaches clipped white; if the buffer is limited range, black sits near 16 and LOW never marks).

### 4.3 Palette index rule (OR trick, no per-cell branch)

Index 5 = shadow colour; index 7 = 5 | 2 = peaking colour copy, so a cell that is both edge and shadow shows the peaking colour. Zebra 3 and shadow 5 never meet (T < zebra threshold). The merge with #49 / #17 needs two indices from them (section 7, D4); the alternative is a priority mask (4 more instructions per cell, one index).

### 4.4 Menu

**No new row, no new value, no new text** in the first build (option (a) of D1): ZEBRA ON = highlight and shadow marks. Option (b) (extend the ZEBRA list with SHADOW-only and BOTH values) needs two new value elements and two labels; labels can only overwrite existing text in place; element ids are not free (see README clash list). Decide after the first camera pass.

## 5. Patch sites (build `e-p1-v26-sa-shadow`)

Start from `builds/e-p1-v26-sa-zebra.json` (215 ops, never modified). The new list is that list with **one op changed**.

| # | Address | Block-0 offset | Stock -> new | Size |
|---|---|---|---|---|
| 1 | 0x6F1B5F00 | 0x24AE0 | 0xFF x 561 (sa-zebra: `sa_body`) -> new body from `src/sa_shadow.S`; `expect` = 0xFF x len | <= 705 B (ends <= 0x6F1B61BF) |
| 2 | 0x6F1B1F35 | 0x20B15 | `jmp 0x6F1B5F00` | unchanged |
| 3 | state 0xAF1B1F10-15 | 0x20AF0-0x20AF5 | used by sa | unchanged; **no new state byte** |
| 4 | menu, texts, settings, version digits | - | - | none (version op already in sa-zebra: BODY 2.6) |

Everything else equals sa-zebra. Free-run assert: bytes 0x24AE0-0x24D9F are 0xFF in stock and in sa-zebra (V: checked on stock 0x24AE0-0x24DDF) and no 32-bit word in v25's code aliases into them (as `build_sa.py`).

## 6. Builder and tests

- New `research_notes/E-P1 screen aids/build_shadow.py` (about 40 lines, as `build_pkdim.py` in #10): read `builds/e-p1-v26-sa-zebra.json`, assemble `src/sa_shadow.S` (a copy of `sa.S` with the lines of 4.1; do not edit `sa.S` or `build_sa.py`), replace op 1, `make.apply` + `make.verify`, write `builds/e-p1-v26-sa-shadow.json` (the coordinator writes it, not research).
- Simulator test (`test/run.sh` pattern, `mn10300-elf-run`): a copy of `harness.c` whose C model gains the shadow rule. Sweep PEAKING x ZEBRA x PK LVL x Y values around every limit (Y = T-1, T, T+1, 0, 255) x flags. Assert: plane bytes (0, 2, 3, 5, 7), palette entries 5 and 7, show/hide call sequence, sp balanced on every exit (the new `add -4,sp`), d2/d3/a2/a3 preserved, every refusal unchanged.
- **Differential test**: with ZEBRA 0 the plane equals `sa.S`'s on 100 random frames x 3 levels; with ZEBRA 1-3 the non-shadow cells equal `sa.S`'s.
- pytest `test/test_build_shadow.py`: list = sa-zebra in all ops but op 1; body inside 0x6F1B5F00-0x6F1B61BF; `expect` all 0xFF; entry `jmp` bytes unchanged; `make.verify` clean; sha256 recorded.
- Mutation (CLAUDE.md rule): the text mutator used for `sa.S` over the new lines (constants +/-1, branch senses, add/sub, `not`, mask 0x0505, `asr` count), report killed and survived with each survivor triaged (missing test or equivalent mutant, say why). Python: AST mutator on `build_shadow.py`. Expect no survivor in the threshold ladder and the sp balance.
- CRAP: `build_shadow.py` functions <= 10 complexity, branch coverage reported, threshold 30. Assembly has no CRAP tool: say so.

## 7. Cross-spec points

| Point | Clash | Resolution |
|---|---|---|
| `sa_body` 0x6F1B5F00 | #10 (+79 B stage A), #41 (+350 B), #45 (+144 B) all grow it | separate builds do not clash; a merged build has one `sa.S` (about 1,134 B, ends about 0x6F1B6366, below the #10 ring 0xAF1B6B00 and the 0x6F1B6CF0 run end). #41's start 0x6F1B6132 must move up if #45 ships with it |
| Palette indices | #49 gives 4 = outline, 5 = warning red, 6 = green, 7 = yellow; #17 plans entry 4 as outline | #45 needs 5 and 7 (OR trick) or one index (priority mask). Decide in the #49 merge; the standalone build is free to use 5 and 7 |
| Zebra index 3 | unchanged | - |
| State bytes 0xAF1B1F10-1F | #10 (1C, 1E-1F), #41 (16-1F) | #45 uses none |
| RAM | - | none new (stack local) |

## 8. Decide before build

| Id | Decision | Options |
|---|---|---|
| D1 | How the owner switches shadow marks | (a) paired with ZEBRA (this spec, no menu change; ZEBRA users get cyan too); (b) extend the ZEBRA list with SHADOW-only and BOTH (needs two value elements and labels, first check the element pool in `issue-28-fn-builder.md`); (c) an `ov_user` bit from #49 / #50, not persistent. Recommend (a) for the first camera build |
| D2 | Shadow limits 5 / 20 / 35 and the black level | decide after camera step 2 (lens cap) |
| D3 | Shadow colour | cyan (recommended, visible on black) or pure blue (as the Olympus style, dim on dark) |
| D4 | Palette indices in a merged build | see section 7 |
| D5 | Row label | "ZEBRA" stays (18 B text record 418); a longer label would need the in-place overwrite rule |
| D6 | Cadence | `MASK` (1 = every second pass) or a longer pass interval if the camera test shows lag (+22 % per cell) |

## 9. Camera test checklist (first flash is the stock or a pinned build, as always)

| # | Do | Pass if |
|---|---|---|
| 1 | Flash `e-p1-v26-sa-shadow`. MENU > Setup > FIRMWARE | BODY 2.6; ZEBRA row present as before |
| 2 | Lens cap on, MF, ZEBRA LOW / NORMAL / HIGH, face detection OFF | note whether cyan appears at each level (the black level); LOW may stay clear. Record the result for D2 |
| 3 | Grey card or a grayscale ramp on a screen. LIVE VIEW BOOST OFF. EV -3 .. +3 in 1-stop steps, level NORMAL | AT1: magenta grows with +EV, cyan with -EV, neither in mid-grey. Photograph the LCD at each step |
| 4 | ZEBRA OFF | no marks of either colour |
| 5 | ZEBRA + PEAKING red/yellow/white, MF, on a scene with dark detail | edges over dark areas show the peaking colour (index 7 copy), not a third colour |
| 6 | Cycle INFO in live view (every display), then play back a photo and cycle INFO there | write down whether stock live view has a HIGHLIGHT&SHADOW display (decides "preserve native", spec 2) and how it looks in playback; stock behaviour unchanged |
| 7 | Regression: face detection ON, Live Control, MENU, playback, magnify x7/x10, movie button, ART filters, half-press AF, burst, sleep and wake | no marks outside live view, no hang |
| 8 | RAW+JPEG with ZEBRA on, 5 shots and a burst; `cd tools && uv run --no-project --with pillow --with rawpy python -I photo_check.py "/Volumes/NO NAME/DCIM"` | 0 errors; no cyan or magenta in any file |
| 9 | Cadence: 60 fps video of a moving subject, `sa-zebra` vs `sa-shadow`, same scene | no worse than sa-zebra by eye; else D6 |
| 10 | Hold OK at power-on with the card | the updater runs |

Regression list: `docs/camera-checklist.md` rows 1-13 plus the sa-zebra and sa-sens passes repeated.

## 10. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| Loop is 22 % longer | live-view lag | U (step 9) |
| Black level is not 0 | shadow marks never or always appear | U (step 2) |
| sp unbalanced on an exit | crash on the first live view | host-tested (section 6) |
| Palette 5 / 7 clash in a merge | wrong colour | section 7 |
| Cyan marks on a dark scene fill the screen | cosmetic | I |

Rollback: power off, hold OK at power-on with the previous firmware file (`e-p1-v26-sa-zebra` or the stock file) on the card. The body only runs in live view after the card-update decision (V, focus-peaking README), so a faulty body cannot affect start-up.
