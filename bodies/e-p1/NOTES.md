# E-P1 (E068, fw 1.4, TruePic V)

Stock: `OLY_E_068_1402_0000_0000.BIN`, 24,182,848 bytes, sha256 `5d132d84…cbe654`. Model bytes `06 80`.
Closest relative: E-P2 (E070). Work on the E-P2 should mostly transfer.

## Container (2026-12-02)

| # | Kind | Addr | Length |
|---|---|---|---|
| 0 | 0x100 main code | 0x40060000 | 5,373,888 |
| 1 | 0x101 languages | 0x40700000 | 14,680,000 |
| 2 | 0x106 ARTFIL | 0x41500000 | 2,490,304 |
| 3 | 0x102 (unknown) | 0x40580000 | 1,572,800 |
| tail | `OM` stabiliser controller | | 65,600 |

Round trip through `tools/oe.py` is byte-identical.

## Disable IBIS: edit 1 only (2026-12-04)

Same as the E-P2 (its notes give the evidence); the E-P1's addresses (block-0 runtime base 0x6F191420):

| What | E-P1 | E-P2 |
|---|---|---|
| Edit 1, setter | 0x6F1BCD1D, block-0 `0x2B8FE` `01` → `00`, called once at 0x6F1BACD9 | 0x6F1BD178, `0x3BD59` |
| Getter, 8 callers | 0x6F1BCD28: `0x6F1E5E22`…`0x6F1E63BA` (BC), `0x6F1EC133`, `0x6F1EC63B` (updater), `0x6F65193A` | 0x6F1BD183 |
| Updater, type ≠ 1 | → `[firmup]:NON_STAB` (0x6F1EC182), `[firmup]:BURE_FUZAI` (0x6F1EC681) | same, without the colon |
| BC sync-request entry | 0x6F1E5AF8: codes 2, 7, 10, 20 only, no request 30 | 0x6F1E6B79 |
| Damage report | one reference per `[damage info]` string | same |
| Card file | updater accepts `E068????BIN` → `DCOLYMP/E0689999.BIN` | `E0709999.BIN` |

## Independent camera test: MrJoshMurray/ep1-no-ibis-mod (checked 2026-12-04)

[ep1-no-ibis-mod](https://github.com/MrJoshMurray/ep1-no-ibis-mod) (MIT, commit e495778, 2026-12-02; container
code from EPM2Mod) builds an E-P1 1.4 file with two edits:

| Edit | Block-0 offset | Stock → new | Ours? |
|---|---|---|---|
| Stabiliser type setter | `0x2B8FE` | `01` → `00` | **the same byte as `e-p1-no-ibis`** |
| Firmware screen shows BODY 1.5 | `0x1DC652` (0x6F36DA72) | `f8b825` → `2c3500` | not in ours. The version text is built digit by digit; `movbu (37,sp),d0` (the minor digit) becomes `mov 0x35,d0` ('5'). Display only |

`tools/make.py` with those two ops gives their pinned, camera-tested file byte for byte: sha256
`285a498496943da9da52ca28312931e65fb08af7d6474d667c680a61c5a44626` (V). Their code was read, not run.

Their result (one E-P1 with a broken stabiliser, their report): the card update ran with OK held at power-on (the lamp
steady a few minutes, then blinking about twice a second); FIRMWARE showed BODY 1.5; at start-up "IS OFF" showed
briefly, then the red icon no longer blinked. Not tested by them: shooting, the stabiliser menu, going back to stock.

So on the E-P1: the stabiliser edit of `e-p1-no-ibis` has been flashed and booted on a camera (in a file that also
carries the marker), and the TruePic V card updater accepts a modified, checksum-repaired file.

## Build `e-p1-no-ibis-v15` (2026-12-04): the one to flash

`builds/e-p1-no-ibis-v15.json`: the two edits above, pinned to the camera-tested sha256 `285a4984…a5c44626`.
`tools/make.py` refuses to produce anything else from it. The marker edit is in
`app_dataosd_program_version_indicator` (the OSD version text, body branch; the function's own strings say so), so it
changes the screen only (V, disassembly). `check_no_ibis_v.py` covers the stabiliser edit, as for `e-p1-no-ibis`.

**Camera test.** 1. Full battery; `build/e-p1-no-ibis-v15/card/DCOLYMP/E0689999.BIN` alone in `DCOLYMP`; hold OK,
switch on, release; wait for the lamp to blink (a few minutes); off and on. 2. FIRMWARE shows BODY 1.5; no blinking
red IS icon; photos of a flat target at 1/60 and 1/250, edges sharp; off and on twice. 3. **Way back** (untested
anywhere): the stock file as `DCOLYMP/E0689999.BIN`, same steps; FIRMWARE must show BODY 1.4. The patched updater
takes the type ≠ 1 branch (`[firmup]:NON_STAB`, skip the stabiliser step), as on the E-P3, where the emulator ran it to
the end. 4. Flash v15 again. Record each result in the test log.

## Build `e-p1-no-ibis-peaking-menu` (2026-12-05): the PEAKING row drives peaking (stage C)

`builds/e-p1-no-ibis-peaking-menu.json`: stage B with the start-up digit 'H' (**BODY 1.H**), the hook moved to a
400-byte stub at 0x6F1B1F20 (`stubs/stage5_peaking_menu.py`). Each pass it reads setting 264 with the settings getter
(frame `[d2,d3],12` as all 1,398 stock calls): **OFF** hides the marks; a **changed** value is stored (LAST,
0x6F1B1F10) and hides once, so the next pass shows it in the new colour; **R:RED / Ye:YELLOW / WHITE** set palette
entry 2 to (255,0,0) / (255,255,0) / (255,255,255). The peaking itself is the camera-tested yy code. Checked (V): every
branch on an instruction, calls and frames as the tested stages plus the getter, memory as stage 4 plus LAST and the
counter (0xFF in stock); the build differs from stage B only in the stub, the hook target and the digit.

**Texts (2026-12-05).** Stage B showed "Ye:YELLOW" clipped to "Ye:YELLOV" in the row's value box. The popup draws its
own texts (cmd 8 sub-op 45) and the row's value comes from the op-52 value elements, so they can differ (V). Final:
popup **OFF / R:RED / Ye:YELLOW / W:WHITE**; row value **OFF / R / Ye / W** (the owner's choice). R and Ye are the
Monochrome filter's short labels (texts 665, 663); there is no W, so the DIAL family gives two English texts:
422 "DIAL MENU" → "W:WHITE" (20 of 24 B) and 421 "DIAL S" → "W" (8 of 18 B); both are used by single elements of the
DIAL P/M/A/S/MENU set (2899–2903, I: a hidden dial test screen). Stock texts "Ye:YELLOW" and "R:RED" are unchanged
(an earlier draft shortened Ye:YELLOW, which also changed the Monochrome filter list). No other English text is
safely free (the unreferenced candidates Y/M/D, ISO 1000–6400, VIVID, NATURAL, BODY belong to indexed lists).
sha256 `82747c926873f151dfdc39c24957f38661a38e6710850ad334c8870f57e9808a`.

**Camera test** (after stage B passes): PEAKING = OFF: no marks in MF; R:RED / Ye:YELLOW / WHITE: marks in that colour,
changing within a second of leaving the menu; off and on: the colour kept.

## Builds `e-p1-no-ibis-peaking-films-pasm-a1` and `-a2` (2026-12-05): art filters in P/A/S/M

Study: [research_notes/E-P1 art filters in PASM](../../research_notes/E-P1%20art%20filters%20in%20PASM/README.md).
The art filter is a shooting-mode code (prm 0xC011 / setting 37), not a Picture Mode value, so both builds wrap the
settings getter 0x6F1C0401 with a stub at 0x6F1B2200 and redirect the pipeline's reads to it.

- **A1** (BODY 2.3): 9 shooting-mode reads redirected; in P/A/S/M, Picture Mode PORTRAIT returns art code 70
  (LEICA M). Camera: works for single shots (test log).
- **A2** (BODY 2.4): the study's full stub (Picture Mode 7–12 → art 70, 69, 71, 72, 74, 73; reads of Picture Mode
  itself see 7–12 as NATURAL), all 14 reads redirected, and the shooting-menu PICTURE MODE list grown to 12 entries
  (values, display codes, current-value list, 6 value elements 1241–1244/536/537, a 46-record pop-up at 5 per
  page). 2,400 B of new data at 0x6F330600. Generator: `research_notes/E-P1 art filters in PASM/a2_spec.py`.
  sha256 `1f051ccd1445cd9f5092503b073e7d90b14939f9421aab72b89e1a066b2b205d`. Super Control Panel and Live Control
  are not changed (what they show for 7–12 is unknown). Set a stock picture mode before flashing other firmware.

## Build `e-p1-no-ibis-peaking-films-v22` (2026-12-05): smooth ART 6 preview

v21 stuttered in the ART 6 (CINE 800, Pin Hole processing) preview, independent of peaking. Cause
([pin-hole.md](../../research_notes/E-P1%20art%20filter%20live%20view/pin-hole.md)): the live-view art dispatcher
(jump table 0x6F595A98, one reference 0x6F531DA5, index code − 69) sends Pin Hole (73, 82) to 0x6F531DEA, which sets
a frame cap of 180 / 230 / 470 ms (0x6F531E84) and leads to a CPU vignette pass over the whole frame per frame
(0x6F1ED781 via 0x6F534C59); Pop Art, Pale&Light and Light Tone go to 0x6F531DAD, no cap (V). v22 points entries 73
and 82 at 0x6F531DAD (2 bytes, `ea` → `ad`). Expected: a smooth preview without the vignette; photos keep it (the
still path 0x6F56F8C2 has its own art code and map, V per the study). Camera: the preview is smooth (2026-12-05). BODY 2.2, sha256
`2402130083c97c54c92771789570ced4192980009f47a59759c4ffcfac49b921`; against v21 only those 2 bytes and the digit.

## Build `e-p1-no-ibis-peaking-films-v21` (2026-12-05): peaking + six film looks

`e-p1-no-ibis-peaking-v20` plus the 35 film edits of [ep1-film-mod](https://github.com/MrJoshMurray/ep1-film-mod)
BODY 1.9 (camera-tested by its author on an E-P1, 2026-12-04). Its no-IBIS byte (0x2B8FE, the same as ours) and its
version marker are left out. FIRMWARE shows BODY 2.1 (start-up digit 0x31).

| ART slot | Stock | Becomes |
|---|---|---|
| 1 | POP ART | LEICA M (monochrome, yellow-orange filter) |
| 2 | SOFT FOCUS | PRO-MIST (diffusion 41.4 % → 14.8 %, warm tone) |
| 3 | PALE&LIGHT COLOR | ORANGE & TEAL |
| 4 | LIGHT TONE | EVERYTHING |
| 5 | GRAINY FILM | TRI-X 400 |
| 6 | PIN HOLE | CINE 800 (vignette about −0.6 stop) |

- `tools/port_ep1_film_mod.py` converts its `build.json` (commit 1d2e765) to make.py ops and first rebuilds its own
  file: sha256 `ae427ef7…b96f3`, its published result, byte for byte (V). Then it refuses any film edit on a byte a v20
  edit covers; there is none (V).
- Where the edits are: film tables 0x6F2F7B60–0x6F302D80 (block 0 0x166740–0x171960), the PRO-MIST blend immediates
  at 0x6F534A54/5A and 0x6F56F879/7F, and English ART labels in block 1 0x21C09C–0x21C13C. The peaking code, the
  hook at 0x6F52FB4E, the menu tables and our three texts are elsewhere. Against v20: block 0 3,401 bytes, block 1
  59 bytes differ; blocks 2–3 none.
- Camera result (2026-12-05): looks work; ART 6 preview staggers, independent of peaking (test log). Things checked: each ART slot's name and look; peaking in MF with an ART filter active (the
  live view is what the filter makes, so PRO-MIST's blur or CINE 800's vignette may change where marks appear); the
  PEAKING row still works.
- sha256 `c8f5d81171cd6727eacd807d61a1ff28c8fca07bf323788c54ac5d5234d49011`.

## Build `e-p1-no-ibis-peaking-menu-row` (2026-12-05): the PEAKING menu row (stage B)

`builds/e-p1-no-ibis-peaking-menu-row.json`, written by `research_notes/E-P1 focus peaking/stubs/stageB_spec.py` from
the study's edit list (`stageB_menu_row.py`, design in `menu.md`, "Stage 0"): the working red peaking
(`e-p1-no-ibis-peaking-yy`, its stub unchanged and not reading the row yet) plus **Custom Menu A row "PEAKING" with
OFF / R:RED / Ye:YELLOW / WHITE**, made from the dormant setting **264** (prm 0x9A21) and its hidden row element 587.
Start-up digit 'G' (**BODY 1.G**). sha256 `cfe61146929d2d462703fa603c6b4bb6a81e48246811c36c43d7a9f69c564032`.

- 8,376 B of new data at 0x6F32E400–0x6F3304B8 (free, unreferenced): a copy of the Custom Menu state table with 2 new
  states, the state map, group A's items and flags (7 → 8 rows), the row/list item lists, setting 264's value list
  (2 → 4 values), the value → element list, a 4-entry pop-up, elements for YELLOW and WHITE. In the spec as `parts`:
  copies of stock ranges (make.py's copy op) and 160 B of new hex, so the public spec quotes no Olympus table.
- 17 in-place edits in segment A (62 B): screen 5's state count and table pointers, the template's state map, group A,
  264's value list and count, the op-52 list, element 588's pop-up, free elements 1239/1240, row 587's label
  (blank → text 451) and element 591 (ON → R:RED).
- Block 1, English only: text 451 "EYEPIECE SHUTTER" → "PEAKING", text 422 "DIAL MENU" → "WHITE", in place. **Both are
  also the text of a plain text element (type 3: elements 3801 and 2903), so if any screen shows those elements it
  will read PEAKING / WHITE** (I: E-P1 has no eyepiece; not verified). Other languages keep their words.
- Recovery (V, study): the menu data is segment A or used only by segment A, and the language block is loaded by
  segment B code, both after the card-update decision 0x6F1BB018.
- Checked here (V): the built file equals the study's bytes for every new blob and edit; block 0 differs from
  `e-p1-no-ibis-peaking-yy` only in those ranges and the digit, block 1 only in the two records, blocks 2–3 not at all.

**Camera test.** FIRMWARE: BODY 1.G. MENU → Custom Menu A: a row PEAKING after MF ASSIST; open it: OFF / R:RED /
Ye:YELLOW / WHITE; pick one, leave the menu, switch off and on, check it kept the value. Peaking stays red whatever is
chosen (stage C wires it). Also: every other menu still opens and moves normally. A hang or wrong navigation in the
menu: switch off, card update with v15 or the yellow/white build.

## Builds `e-p1-no-ibis-peaking-yellow` and `-white` (2026-12-05): the mark colour

The working `e-p1-no-ibis-peaking-yy` with only the palette set-up changed (V, disassembled): the stub writes palette
entry 2 at 0x6025D1D4..D6 as `mov 255,d0; R ← d0; clr d0; G ← d0; B ← d0` (red). **Yellow** (BODY 1.E): `clr d0`
moved after the green store, (255,255,0), 7 bytes reordered at 0x6F1B1C7B; sha256 `40152a5d…ad75f55b9`. **White**
(BODY 1.F): `clr d0` → `nop`, (255,255,255), 1 byte; sha256 `83d595e4…8bdabd5a`. No branch lands in those bytes. These
are the colours the planned PEAKING menu row will choose between; until then, one build per colour.

## Build `e-p1-no-ibis-peaking-yy` (2026-12-04): peaking on luma only

`builds/e-p1-no-ibis-peaking-yy.json`: v19 with two bytes changed: the start-up digit 'D' (**BODY 1.D**) and the
stage-4 stub's right-neighbour read `movbu (6,a0)` → `movbu (5,a0)` at 0x6F1B1CDA (builder
`research_notes/E-P1 focus peaking/stubs/stage4_peaking_yy.py`). In the measured Y0 Y1 Cb Cr layout, LCD pixel x is
sample 3x, whose luma is byte 4·⌊3x/2⌋ + (3x mod 2): a cell x = 2bx reads +12bx (Y0), its right neighbour +12bx+5
(Y1 of the next pair) and the pixel below +3840. All three reads are now luma. T = 40.
sha256 `617437997f3272984834896466e9244c981f15f8b885bc63d1622ac8cd78fc97`.

## Build `e-p1-no-ibis-diag-channels` (2026-12-04): which byte is luma

`builds/e-p1-no-ibis-diag-channels.json`: v19 with the start-up digit 'C' (**BODY 1.C**) and the hook moved to a
322-byte diagnostic at 0x6F1B1D60 (`research_notes/E-P1 focus peaking/stubs/diag_channels.py`; design in
frame-format.md, "Byte-channel diagnostic"). Each screen quadrant marks red where one byte position of the buffer's
4-byte pairs is ≥ 160, read at the same position in every pair: **top left byte 0, top right byte 1, bottom left
byte 2, bottom right byte 3**. Re-checked (V): branches on instructions, calls and frames as the tested stages, memory as
stage 4 plus its own counter 0x6F1B1F00. sha256 `13932d0f767d9171cd5c1781dd5f5c339fc80a8e21ed0efa67b8b29d258163ec`.

**Camera test.** Point each quadrant in turn at the white bowl (or a lamp), the navy book and the wooden cabinet. A
luma byte marks bright things; Cb marks blue things; Cr marks warm/red things (frame-format.md has the full table).

## Build `e-p1-no-ibis-peaking-y1` (2026-12-04): luma read one byte later

`builds/e-p1-no-ibis-peaking-y1.json`: v19 with the start-up digit 'B' (**BODY 1.B**) and the stage-4 stub rebuilt
with one `inc a0` after the buffer address is loaded (`research_notes/E-P1 focus peaking/stubs/stage4_peaking_y1.py`,
`YOFF = 1`), so every read (here, right, below) takes the byte after: luma in a **Cb Y0 Cr Y1** layout. T back to 40
(0x6F1B1CF6, offset 0x208D6, 0xD8). 307 bytes, same address and hook; the builder's bounds check includes the +1.
sha256 `4a81a741f005470bff3520290409d0f511ac3d0ebea1fa6065f2ba6c28c70b65`.

**Correction.** Stage 3 was read as "luma at +0, verified"; the T = 80 test shows +0/+2 are Cb/Cr. What stage 3 did
prove still holds: the on-screen buffer, the stride 3840 and the 960×240 geometry (the marks landed in place and to
scale). The frame-format study's colour word `Y | Cb<<8 | Y<<16 | Cr<<24` (0x6F5365B5) is then not the layout of these
buffers as the display reads them (U: byte order on the bus, or another format for the fill).

**Camera test.** Expected: neutral and coloured flat areas clean; edges marked in focus, fading out of focus. If dark
areas still mark, the next step is a smoothed difference or skipping very dark cells.

## Build `e-p1-no-ibis-peaking-t80` (2026-12-04): v19 with the threshold raised to 80

`builds/e-p1-no-ibis-peaking-t80.json`: v19 with two bytes changed: the start-up digit 'A' (**BODY 1.A**) and T at
0x6F1B1CF5 0xD8 → 0xB0 (40 → 80). sha256 `1d0d0254740a4cfe1b82562fadeaea114c9386288f7fe8a38706c48bf8752164`.
Tests the noise reading of the v19 result: if the solid dark and clipped areas go and the in-focus edges stay, it is
noise and T (or a smoothed difference, or skipping very dark and clipped cells) is the tuning; if they stay, the
differences are systematic (dither or the way the camera renders the LCD image) and need another look.

## Build `e-p1-no-ibis-peaking-v19` (2026-12-04): stage 4, focus peaking

`builds/e-p1-no-ibis-peaking-v19.json`: stage 3 with the start-up digit '9' (**BODY 1.9**) and the live-view hook moved
to a 306-byte edge-peaking stub at 0x6F1B1C00 (the stage-2 and stage-3 stubs stay, unused). Design:
`research_notes/E-P1 focus peaking/frame-format.md`, "Stage 4: edge peaking". sha256
`2d64edc69933377fee946afe7eecfcb2af971b0721a6ef39166776f45b265d15`.

In MF live view (the stage-3 conditions), every 2nd pass of the mov task: on a 160×120 grid over the on-screen frame,
d = |Y(x,y) − Y(x+1,y)| + |Y(x,y) − Y(x,y+1)|; d ≥ T marks the 2×2 block red. Re-checked by the coordinating session
(V): every internal branch lands on an instruction; the external calls and their frames are those of the
camera-tested stages; memory touched is stage 3's plus the new counter byte 0x6F1B1D40 (0xFF in stock); the build
differs from stage 3 only in the digit, the hook target and the stub.

**Tunable bytes** (the next build changes one byte, nothing else):

| Byte | Offset | Now | Meaning |
|---|---|---|---|
| 0x6F1B1CF5 | `0x208D5` | 0xD8 (−40) | threshold T as −T: 0xC4 = 60, 0xB0 = 80 (fewer marks); 0xE7 = 25 (more) |
| 0x6F1B1C61 | `0x20841` | 1 | redraw every 2nd pass; 0 = every pass (less lag, more CPU) |

**Camera test** (face detection off, MF): turn the focus ring through focus on a subject with edges (text, a fence,
branches). Expected: red outlines on edges that thicken at best focus and fade out of focus. Speckle everywhere that
does not change with focus: T too low. Hardly any marks in focus: T too high. Lag or stutter: report it.

## Build `e-p1-no-ibis-zebra-v18` (2026-12-04): stage 3, the live image read by new code

`builds/e-p1-no-ibis-zebra-v18.json`: stage 2 with the start-up digit '8' (**BODY 1.8**) and the live-view hook moved to
a 257-byte zebra stub at 0x6F1B1AE0 (the stage-2 stub stays, unused). Design and evidence:
`research_notes/E-P1 focus peaking/frame-format.md`. sha256 `2d5c4171953eec85767d14bce5bf6d6398d8648710b635b7c9721f0934c3bd58`.

In MF live view (the stage-2 conditions, plus the LCD display size), every 4th pass of the mov task it reads the
on-screen live-view buffer (table[(idx+2) mod 3]) as Y0 Cb Y1 Cr, stride 3840, 960×240, and marks in **red** (palette
entry 2, set to (255,0,0)) every LCD pixel whose luma is 235 or more.

Re-checked by the coordinating session (V): the stub's calls use the frames of their stock callers (0x6F5342AD [],0 as
all 6 stock calls; 0x6F5220CB, 0x6F520F17 as stage 2); the palette RGB table starts at 0x6025D1CC (entry 1 white at
0x6025D1D0), so entry 2 is 0x6025D1D4, which no stock code addresses directly; the build differs from stage 2 only in
the digit, the hook target and the stub.

**Camera test** (face detection off). What the marks look like tells us what is right:

| Seen in MF live view | Means |
|---|---|
| Red on the brightest areas (sky, lamps, white walls), in the right places | address, layout, stride and luma byte right: stage 4 can follow |
| Red on saturated colours (deep blue or red) instead of bright areas | the luma byte is the next one (Cb Y Cr Y order): change the Y offset |
| Marks stretched sideways, about 1.5× | the image is 640 wide, not 960 |
| The picture squashed into the top half | the stride is 1920 bytes |
| No marks at all, even on a lamp | palette entry 2 not opaque, or the read finds nothing: fall back to white |
| Live view jerky in MF | redraws too costly: redraw less often |

## Build `e-p1-no-ibis-overlay-v17` (2026-12-04): stage 2, a box over live view in MF

`builds/e-p1-no-ibis-overlay-v17.json`: `e-p1-no-ibis-canary` with its start-up stub writing '7' (FIRMWARE shows
**BODY 1.7** when the new code runs), plus a 167-byte stub at 0x6F1B1A20 and a 9-byte hook at 0x6F52FB4E. Design and
evidence: `research_notes/E-P1 focus peaking/overlay.md`. sha256 `7694c683f05d129afae6a54aba488fa6a7047b7e353ecf48a58297bb4e543782`.

Re-checked by the coordinating session before building (V): the hook site's 9 bytes are 4 whole instructions of the
mov task's wait wrapper, which reads no incoming register and has one caller (0x6F52F9AE) and no pointer; it is in
segment B (loaded only on a normal start); the stub's 3 calls use the same register lists and frames as every stock
call of those functions (0x6F5220CB [d2],8; 0x6F52F2C5 [d2,d3,a2,a3],68; 0x6F520F17 [d2,d3,a2],16); TakeFcs mode_start
0x6F20C836–0x6F20C84F stores get(0xC021) at struct +1 = 0x601F79A5; the build differs from the canary in 177 bytes
(digit, stub, hook), blocks 1–3 unchanged.

**Camera test** (face detection **off**; each item checks an assumption in overlay.md):
1. FIRMWARE: BODY 1.7.
2. MF, live view: a white hollow box 120×80 with 2 px edges at the centre, live view visible inside and around it.
3. S-AF or C-AF: no box; back to MF: the box returns.
4. MENU, playback, sleep, in MF: the box goes and does not stay over them.
5. Magnify ×7/×10 and a photo in MF: no hang.
6. If live view hangs or the screen goes black in MF: switch off, hold OK at power-on with v15 or the canary on the card.

## Build `e-p1-no-ibis-canary` (2026-12-04): the first new code on this body

`builds/e-p1-no-ibis-canary.json`: the two ops of the camera-tested `e-p1-no-ibis-v15`, unchanged, plus an 18-byte stub
and a 7-byte call. Stage 1 of the focus-peaking plan (`research_notes/E-P1 focus peaking/README.md`): it proves that
new code runs on the E-P1, and nothing else. sha256 `ec695a4fd1afcdc1ab8e757f35f0c63798bc2b8396ff741ee72c97af0708f396`.

| Item | Fact | Label |
|---|---|---|
| Stub, 0x6F1B1A00 (offset `0x205E0`) | `mov 0x36,d0` · `movbu d0,(0xAF36DA73)` · `call 0x6F52072E,[],4` · `ret [],4`; 18 bytes of 0xFF before, with no reference on 0x6F or its uncached alias 0xAF | V (disassembled in the built file) |
| What it writes | the digit byte of v15's marker `mov 0x35,d0` at 0x6F36DA72 (FIRMWARE screen, body line): '5' → '6', through the uncached alias, as the segment copies at 0x6F1BB0D0/0x6F1BB0E5 write (destinations 0xAF34A000, 0xAF50C000) | V bytes; that the instruction cache holds no older copy is I (the FIRMWARE code has not run yet) |
| Hook, 0x6F1BB0EA (offset `0x29CCA`) | `call 0x6F52072E,[],4` → `call 0x6F1B1A00,[],4`. 0x6F52072E takes no arguments (it sets d0 itself) and returns `ret [],4` | V |
| Only on a normal start | 0x6F1BB018 decides: card update → creates the updater task 0x6F1EB9A7 ("[usr]firmup") and returns; otherwise creates task uS2_2 (entry 0x6F1BB092), which holds the hook | V |
| The file | v15 + 22 decoded bytes in block 0; the marker in the file still says '5'; `make.verify` and `check_no_ibis_v.py` pass | V |

**Camera test.** Flash as v15 (OK held at power-on). Then:
1. FIRMWARE: **BODY 1.6** = the new code ran. **BODY 1.5** = the camera works but the stub did not run or its write did
   not land (instruction cache or an alias assumption wrong): report it, nothing else changes.
2. Start-up, the IS icon, shooting: as on v15.
3. If the camera does not start: hold OK at power-on with v15's file (or stock) on the card. The updater decision runs
   before the hook can (V), so the way back is unaffected.

## Build `e-p1-no-ibis` (2026-12-04), superseded by v15 for flashing

**Spec removed 2026-12-04**: `builds/e-p1-no-ibis.json` is no longer in the repository; `e-p1-no-ibis-v15` carries its ops unchanged (git history has the file).

`builds/e-p1-no-ibis.json`: one op, block 0 `0x2B8FE` `01` → `00`.

| Check | Result |
|---|---|
| 1, the file | sha256 `3bc4fb1a4fcc67ae60b90ecdee60f21650b80146d9647c7fddd2df983e761d1c`; 1 decoded byte, 2 file bytes; model `0680`; the rest equal stock. EPM2Mod's container code gives the same file |
| 2, disassembly (`tools/check_no_ibis_v.py`) | PASS, the same facts as the E-P2 |
| 3, emulator | not run for this historical build; see the later [E068 host checks](../../emulator/ep1-nostalgia-om.md) for the 2.6 layout |

Not shown, and the camera test: as for the E-P2 (stock first: `firmware/OLY_E_068_1402_0000_0000.BIN` as
`DCOLYMP/E0689999.BIN`; then `build/e-p1-no-ibis/card/DCOLYMP/E0689999.BIN`, sha256 `3bc4fb1a…761d1c`).
Do the E-P2 first if both bodies are to be patched: their code is the same here.

## Test log

| Date | Build | Result |
|---|---|---|
| 2026-12-04 | `e-p1-no-ibis-v15`, sha256 `285a4984…a5c44626`, card file checked on the card before flashing | Camera on stock BODY 1.4, no lens, full battery. Card update with OK held at power-on ran to the end. FIRMWARE: BODY 1.5. The red IS icon no longer blinks. Start-up is faster than before. Photos sharp. The stabilizer menu still lists its settings; they have no effect. **Pass.** Not yet done: going back to stock |
| 2026-12-04 | `e-p1-no-ibis-canary`, sha256 `ec695a4f…0708f396`, checked on the card (read uncached) before flashing | From v15, same card and steps: the update ran to the end and the camera started. FIRMWARE: **BODY 1.6**, so the 18-byte stub ran on the normal start and its write through the uncached alias reached the code that draws the screen. **Pass**: the first new code run on this body |
| 2026-12-04 | `e-p1-no-ibis-overlay-v17`, sha256 `7694c683…4e543782`, checked on the card (read uncached) before flashing | From the canary, same card and steps; face detection off. FIRMWARE: **BODY 1.7**. AF works. **MF: a white box over live view, the image visible around and inside it** (palette index 0 transparent, plane full screen); back to AF: the box goes, MF again: it returns. MENU and playback in MF: no box over them. Magnify ×7/×10 in MF: the box stays, nothing hangs. A photo in MF is taken and stored. Off and on in MF: starts normally, the box returns. **Pass**: new code draws over live view (stage 2). Not checked: whether the box is absent from the saved photo |
| 2026-12-04 | `e-p1-no-ibis-zebra-v18`, sha256 `2d5c4171…34c3bd58`, checked on the card (read uncached) before flashing | From stage 2, same card and steps; face detection off; MF, aperture priority, a lit chandelier. **Red marks exactly on the brightest areas (the crystals), in place and to scale**, fewer as the lens is focused away (highlights spread below the threshold). So the on-screen buffer (table[(idx+2) mod 3]), the layout Y0 Cb Y1 Cr, stride 3840 and 960×240, and palette entry 2 are right (V on the camera). The red shows as fine vertical stripes (I: how the plane maps onto the LCD). **Pass** (stage 3). Live-view smoothness in MF: not yet reported |
| 2026-12-04 | `e-p1-no-ibis-peaking-v19`, sha256 `2d64edc6…5b265d15`, checked on the card before flashing | Runs; dim room at night, MF, 25 mm f/1.7 manual lens, a plate on a blue tablecloth. **In focus: the plate rim and the cloth texture are marked; out of focus: the plate interior is clean**, so the edge test follows focus. **But the darkest areas (background, shadowed table) are solid red in and out of focus, and so are clipped highlights out of focus.** The cell arithmetic re-read (V: three loads, abs by sign mask, sum − T, sign → mark, 2×2 writes) is right, so these are real neighbour differences in the live-view image: most likely live-view noise in dim light (I). The red shows as vertical stripes: a red overlay lights only the LCD's red sub-pixels (I). **Partial**: next `e-p1-no-ibis-peaking-t80` (T = 80) |
| 2026-12-04 | `e-p1-no-ibis-peaking-t80`, sha256 `1d0d0254…f8752164` | Same room and light, kitchen counter with a clear bowl, a navy book, a paper bag, a wooden cabinet. **Still solid red, in and out of focus, on the strongly coloured areas** (navy book, brown cabinet, paper bag, the dark window reflecting the warm room); the white bowl and neutral counter stay clean; in focus a few marks on the bowl rim. Not noise: **the bytes read are chroma**, Cb at +0 and Cr at +2, so the layout is **Cb Y0 Cr Y1** and luma is at +1/+3 (I, strong: marks follow colour, not brightness or focus). This also re-reads stage 3: its marks on the chandelier were Cr ≥ 235 (warm, saturated light), and its vertical stripes were the alternate Cb/Cr columns. Next: `e-p1-no-ibis-peaking-y1` |
| 2026-12-04 | `e-p1-no-ibis-peaking-y1`, sha256 `4a81a741…6c28c70b65`, checked on the card before flashing | Same scene. In focus: the bowl rim marked; **the brown wooden cabinet and dark areas still solid red in and out of focus**. So reading +1 is not clean luma either, and the "chroma at 0/2" reading of the t80 result was a guess the camera did not confirm. Next: a diagnostic that shows, per screen quadrant, where each byte position 0–3 of a 4-byte pair is ≥ 160, to measure the layout instead of inferring it |
| 2026-12-04 | `e-p1-no-ibis-diag-channels`, sha256 `13932d0f…258163ec` | Same counter scene. **Byte 0** (top left): the light paper bag, bright counter specks, bowl and jug highlights = **luma**. **Byte 1** (top right): out of focus, only the brightest highlight (a neutral white spot, so not chroma) = **luma**. **Byte 3** (bottom right): the dark wooden cabinet (dark, warm) = **Cr**. **Byte 2** (bottom left): nothing on the counter = **Cb** by elimination. **Layout: Y0 Y1 Cb Cr** (V on the camera). It explains every earlier result: the zebra read byte 0 and byte 2 in alternate columns (luma, Cb: the stripes); v19/t80 compared Y with Cb (right neighbour at +6 = byte 2), y1 compared Y1 with Cr (+7 = byte 3). Next: `e-p1-no-ibis-peaking-yy`, right neighbour at +5 |
| 2026-12-05 | `e-p1-no-ibis-peaking-yy`, sha256 `61743799…cd78fc97`, checked on the card (read uncached) before flashing | Daylight, the same counter scene (clear bowl, navy book, paper bag, glass jug, dark speckled counter), MF, manual lens. **Out of focus: no marks at all. In focus: clean red outlines on the bowl rim and its inner edges, the book's edges, the jug and the paper bag; the dark counter has only a few marks on its real texture; the navy book, the wood and the dark areas are no longer solid.** **Pass: focus peaking works on the E-P1.** A night test in the earlier dim light is still to do |
| 2026-12-05 | `e-p1-no-ibis-peaking-yellow`, sha256 `40152a5d…ad75f55b9`, checked on the card before flashing (new 16 GB card, `DCOLYMP` added beside the owner's photos) | BODY 1.E; **yellow peaking works**. **Pass** |
| 2026-12-05 | `e-p1-no-ibis-peaking-white`, sha256 `83d595e4…8bdabd5a`, checked on the card before flashing | BODY 1.F; **white peaking works**. **Pass**: all three colours (red, yellow, white) camera-tested |
| 2026-12-05 | `e-p1-no-ibis-peaking-menu-row`, sha256 `cfe61146…9c564032`, checked on the card before flashing | BODY 1.G. **Custom Menu A shows PEAKING right after MF ASSIST; its pop-up lists OFF / R:RED / Ye:YELLOW / WHITE; the row shows the chosen value (Ye:YELLOW); the choice persists across power-off; the other menus work.** **Pass** (stage B): the dormant setting 264 is saved, and the menu edits are sound One issue: the row's value box clips "Ye:YELLOW" to "Ye:YELLOV" (9 characters too wide; WHITE and R:RED fit) |
| 2026-12-05 | `e-p1-no-ibis-peaking-menu` as of commit 0f58978, sha256 `c6f657b3…f58b01af` (the draft with "Ye:YELLOW" shortened to "YELLOW"), checked on the card before flashing | BODY 1.H. **The PEAKING row controls peaking: OFF hides the marks; R:RED, YELLOW and WHITE each give marks in that colour.** **Pass** (stage C behaviour). The final text scheme (popup W:WHITE, row value Ye, Ye:YELLOW back to stock; sha256 `5427f304…a8c66f0b`) differs from it only in block-1 texts and one value element's text id; not yet flashed |
| 2026-12-05 | `e-p1-no-ibis-peaking-menu`, final, sha256 `82747c92…a8c66f0b`, checked on the card before flashing | BODY 1.H. **Row value R / Ye / W, pop-up OFF / R:RED / Ye:YELLOW / W:WHITE, peaking follows the row, Monochrome filter list stock.** **Pass**; pinned. Released as `e-p1-no-ibis-peaking-v20` (BODY 2.0), which differs only in the version label: major digit `movbu (36,sp),d0` at 0x6F36DA66 → `mov 0x32,d0`, start-up digit `0x30`; sha256 `e17965ef…2d4cbca0` |
| 2026-12-05 | `e-p1-no-ibis-peaking-films-v21`, sha256 `c8f5d811…d49011`, checked on the card before flashing | **The film looks work. ART 6 (CINE 800, the Pin Hole processing) staggers in the preview; the other slots do not; PEAKING OFF makes no difference.** Partial pass: not pinned while the ART 6 preview is studied (`research_notes/E-P1 art filter live view/`). Whether stock PIN HOLE previews the same way is untested |
| 2026-12-05 | `e-p1-no-ibis-peaking-films-v22`, sha256 `24021300…ac49b921`, checked on the card before flashing | **ART 6 (CINE 800) preview no longer staggers.** Pass for the preview. **The owner sees ART 6 photos keep the vignette** ("I think it does", by eye, not a measured comparison). Pinned |
| 2026-12-05 | `e-p1-no-ibis-peaking-films-pasm-a1`, sha256 `11c12839…8ad8e0fe`, checked on the card before flashing | BODY 2.3. **In P/A/S/M, Picture Mode PORTRAIT gives the LEICA M look** (owner: "portrait is whie", read as black and white); other picture modes, ART, peaking: "the rest look ok". Bursts, RAW+JPEG and playback not tried. Pass for the basic case: a P/A/S/M exposure with art processing works |
| 2026-12-05 | `e-p1-no-ibis-peaking-films-sd-canary`, sha256 `071258b2…a2ed7be912`, card with `LOOKS/TEST.TXT` = "7", checked on the card before flashing | **FIRMWARE shows BODY 2.7: the new code read a file from the SD card.** Start-up normal. With the file deleted and a restart: BODY 2.5 (the built-in digit). **Pass** (SD loader stage 1). Also the first run of the peaking trampoline with frame 20 |
| 2026-12-05 | `e-p1-no-ibis-peaking-films-sd-loader2`, sha256 `60377777…6c083e37`, card with `LOOKS/ART6.LUT` = `ART6-bw.LUT` (neutral curve, saturation −128), checked on the card before flashing | **Working (owner): the look loaded from the card takes effect; ART 6 photos come out black and white.** Tables written in RAM after boot (uncached + cached) are used by the next shot. **Pass** (SD loader stage 2) |
| 2026-12-05 | `e-p1-no-ibis-peaking-films-sd-loader3`, sha256 `ac2f1d32…54e58bfb`, card with `LOOKS/ART1.LUT` = FADE, `ART3.LUT` = BW, `ART6.LUT` = VIVID, checked on the card before flashing | **All working as expected (owner)**: each slot shows the file's look, independent of its built-in look (ART 1 colour after LEICA M, ART 3 black and white, ART 6 vivid); unloaded slots unchanged. ART 6 photos show a busy bar while saving: the Pin Hole still path applies its vignette on the CPU (I: not caused by the file). **Pass** (SD loader stage 3); pinned |
| 2026-12-05 | `e-p1-no-ibis-peaking-films-sd-loader4`, sha256 `256a2688…88d385bb`, card with ART1 = SOFT-MUTED (sharpness −4, saturation −5, noise +1), ART3 = BW, ART4 = CRISP-VIVID (sharpness +4, saturation +4), all with the same neutral curve; verified on the card after a physical reinsert | Same desk scene in ART 1 and ART 4 (PC050665/666): **Laplacian variance on the in-focus lens barrel 6.3 vs 71.4 (11x), mean HSV saturation 22 vs 74, JPEG 3.1 vs 5.9 MB.** The per-slot sharpness and saturation overrides reach the photo. **Pass** (SD loader stage 4); pinned. Noise filter not separately measured |
| 2026-12-05 | `e-p1-no-ibis-peaking-films-sd-loader5`, sha256 `e4f73ebc…4481f4791`, card with ART1 = VIG-ART1 (neutral, vignette, name VIGNETTE TEST), ART3 = MONO-ART3, ART6 = PLAIN-ART6 (neutral, name NO VIG SIX), verified after a physical reinsert | **Names work** (owner). Photos PC050668–671: ART5 (wall) corners/centre 0.34, ART2 (wall) 0.64, ART6 (desk) colour, no vignette, 1.00; **ART1 came out black and white** (HSV saturation 0) although its file is a neutral colour look; its vignette is not measurable on that scene. I: the buffered post-pass the vignette routes ART1 through develops from settings that miss the loader (the image's LEICA M mono matrix). **Partial**: not pinned; study `research_notes/E-P1 SD loader/buffered-path.md` |
| 2026-12-05 | same build and card, wall test ART1..ART6 in order (PC050672–677) | Corner/centre luma: ART1 (file vignette) **0.38**; ART2 0.69, ART3 0.70, ART4 0.75, ART6 0.71 (no vignette: lens + light ≈ 0.70); ART5 0.56 (TRI-X curve steepens the same falloff). **The per-look vignette works** (≈ 0.54× extra at the corners, matching the file's 0.40 corner gain on luma) and **is off in ART6** (Pin Hole) and the other slots. Chroma: ART3 and ART5 exactly 0 (mono looks); **ART1 has chroma (std Cb/Cr 0.6/1.0, max 7) like the colour slots: colour this time.** The earlier black-and-white ART1 shot came after ART5 → ART2 → ART6; this one was the first of the session (I: order-dependent parameters in the buffered path) |
| 2026-12-05 | `e-p1-v23-rc1`, sha256 `228a7465…404e6fe8`, LOOKS as stage 5, verified after a remount | **FIRMWARE shows BODY 2.3** (loader leaves the version alone). **MENU → PICTURE MODE lists the stock entries and all six film looks** (with the loaded names); **picking one in P gives that look in the photo and playback; the choice is kept** across power-off (owner). First camera test of A2 (film looks in P/A/S/M): **pass**. A/S/M, OK panel, bursts not reported |
| 2026-12-05 | `e-p1-v23-rc2`, sha256 `6df00d34…403366db0`, same LOOKS, verified after a remount | Order test ART5 → ART2 → ART6 → ART1 on the same desk scene (PC050680–683): ART5 mono (chroma 0), ART2 and ART6 colour (HSV sat 51, 49), **ART1 in colour (sat 64, chroma max 115) with its vignette** (corners/centre 0.98 against 1.96–2.11 in the other slots on this scene, ≈ 0.5×). **The cache clear fixes the black-and-white ART1.** Pass for test 2. **S mode with a film look picked in Picture Mode: shutter speed changes and gives a darker image** (owner; exposure stays P/A/S/M). **Burst with TRI-X 400 picked in P: works, slow to write** (Grainy always takes the buffered post-pass: grain + mono + second encode per frame, as in its ART slot). **Pass**; pinned |
| 2026-12-05 | `e-p1-v23-rc2`, bursts | **TRI-X (ART5, no vignette) burst hangs**: 5–6 frames RAW+JPEG, lamp blinking for minutes, screen black after a shutter press; after a battery pull, a 2-frame TRI-X burst hung again. **ART1 with vignette, 2-frame burst: finished quickly.** I: the vignette "off" exit of TS/TG (jmp into Pin Hole's tail 0x6F56F9FD) breaks Grainy (and likely Soft Focus) in sequential shooting; the full Pin Hole path is fine. Fix in rc4: S and G sites back to stock (vignette in ART1/3/4/6 only). rc2 stays pinned as tested for single frames |
| 2026-12-05 | `e-p1-v23-rc2`, burst files on the card | **The second (and later) RAW of every burst is truncated at exactly 1,449,472 B**: PC050687/688 (TRI-X, after 686 complete), PC050690 (TRI-X), PC050692 (ART1 vignette, after 691 complete, 12.4 MB); their JPEGs have normal sizes. I: the buffered post-pass work area (0xA1C0D260…) overlaps the burst RAW pool (vignette.md "open"); in P/A/S/M the UI guard U2 (drive-mode restriction, keyed on setting 37) does not see the look. rc4 (S/G stock) fixes the TRI-X hang only. Comparison on v22 (TRI-X from the ART dial) next |
| 2026-12-05 | `e-p1-no-ibis-peaking-films-v22` (stock behaviour), ART dial | **Burst (sequential) cannot be selected in ART mode.** The stock firmware blocks bursts for art filters; the 2.3 bursts were taken in A mode with a film look from the Picture Mode list, which bypasses that block (the block is keyed on the mode dial). Fix: apply the same block in P/A/S/M while Picture Mode is 7–12 |
| 2026-12-05 | `e-p1-v23-rc4`, sha256 `d25a02f6…f94574dcf1`, verified after a remount | **Live Control PICTURE MODE item works in P, A, S and M** (owner) |
| 2026-12-05 | `e-p1-v23-rc5`, sha256 `b6dcb7cf…0ca759f5`, verified after a remount | **Bursts are blocked with film looks** (owner: "it looks like that's how it's working now"). Released as **`e-p1-v23` (BODY 2.3)**, the same file; pinned |
| 2026-12-07 | `e-p1-v24-rc2`, sha256 `798e6c24…d5d83`, verified after a remount | **Confirmed by the owner**: BODY 2.4, Live Control stock, film looks in MENU > Picture Mode. Released as **`e-p1-v24` (BODY 2.4)**, the same file; pinned |
| 2026-12-07 | `e-p1-v25-ibis`, sha256 `2703c2aa…b4f50d3c`, verified on the card | **Stabiliser follows the IS setting: working as expected (owner)** — IS OFF: no blinking; the blink on IS ON / back to OFF needs a restart. Pass for #3 (restart-based switching) |
| 2026-12-07 | `e-p1-v25-rc2`, sha256 `af9c4bad…d5ff42904e`, verified after a remount | IS blink mask works (owner); with IS OFF at start-up, switching IS on showed no blinking (expected: blink). Fn → Live Control on PICTURE MODE worked, but the full Live Control flashed first and **the next OK-opened Live Control was broken** (empty column, PICTURE MODE strip): setting 430 left at 174 |
| 2026-12-07 | `e-p1-v25-rc3`, sha256 `1f664fa7…e4cc92a4`, verified after a remount | One-row Fn menu, ◀ ▶ looks, every exit back to stock Live Control, gating in A/S/M/iAUTO/ART/SCN, IS blinking when switched on after an IS-OFF start: **pass** (owner). A split-second full Live Control flash on Fn; **power off with the Fn menu open hangs** (screen on, no buttons; battery pull recovers) |
| 2026-12-07 | `e-p1-v25-rc6`, sha256 `840790c4…28951b0a`, read back uncached from the card | **"that works" (owner)**: Fn menu via a posted OK, no flash, power-off with the Fn menu open, Fn picker ART 1 icon + help text, Custom Menu B row icon. Released as **`e-p1-v25` (BODY 2.5)**, the same file; pinned |
| 2026-12-07 | `e-p1-v26-fl08`, sha256 `c8049bdc…5ce650a6`, verified after a remount | **Film name in Exif ImageDescription works** (PC070747–752, RAW+JPEG): ART1 `PORTRA 400`, ART2 `PORTRA 160`, P Natural `OLYMPUS DIGITAL CAMERA`, P with TRI-X look `TRI-X`, ART5 `TRI-X`, P Natural `OLYMPUS DIGITAL CAMERA` (no stale name after an ART shot); same text in JPEG and ORF. photo_check: all new pairs OK (the 9 errors are the known 2026-12-05 burst RAWs). **Pass** (#16); pinned |
| 2026-12-07 | `e-p1-v26-s0`, sha256 `ed100c41…5aa7601f`, verified after a remount | **Stage 0 overlay works**: "2.6" drawn on the left edge, mid-height; FIRMWARE BODY 2.6; MF peaking on/off, face detection/iAUTO, A/S/M/ART, photo, burst, movie checked on the camera by the user. No s0 files on the card yet to check for overlay text in saved images. **Pass**; pinned |
| 2026-12-07 | `e-p1-v26-ar2`, sha256 `cc0c04ca…e649d684`, verified after a remount | Files right (PC070753–764): JPEG 21:9 4032x1728, 65:24 4032x1488, 5:4 3776x3024, centred, clean; ORF tag 0x1112 `08 01`/`09 01`/`05 01`. 21:9 live view and rec-view normal. **65:24** live view looked like 21:9 and the rec-view picture stayed on screen after a shot (camera still shoots). **5:4** live view: two dotted diagonal lines (line-pitch shear), not in the file. **Fail**; not pinned |
| 2026-12-07 | `e-p1-v26-ar3`, sha256 `7d85846a…0d83afb45c`, verified after a remount | 65:24 LV on the 21:9 window, 5:4 LV width 76 cells. Files right (PC070765–776): all 7 ratios at L with the expected sizes, AspectFrame ORF 5:4 (128,0,3903,3023), 21:9 (0,648,4031,2375), 65:24 (0,768,4031,2255), 3:2/16:9/6:6 stock; photo_check OK. **65:24 live view still does not work** (photo can be taken). **Fail**; not pinned |
| 2026-12-07 | `e-p1-v26-sa-sens`, sha256 `16d2cdcb…2493dae9`, verified after a remount | PK LVL row in Custom A works (LOW/NORMAL/HIGH, peaking threshold changes as expected, no regressions seen). User asks for the label "PEAKING LVL" instead of "PK LVL" (needs a longer text record: follow-up build). **Pass** (#40); pinned |
| 2026-12-07 | `e-p1-v26-sa-zebra`, sha256 `1248d60b…8f4a5d`, verified after a remount | ZEBRA row in Custom A works: magenta on clipped areas (plane index 3 usable), LOW/NORMAL/HIGH, with peaking. Marks follow exposure compensation once LIVE VIEW BOOST is OFF (with boost on, live view ignores EV, so zebra does too: expected). **Pass**; pinned |
| 2026-12-07 | `e-p1-v26-ar4a`, sha256 `899ff014…2e759e559d`, verified after a remount | 65:24 live view still freezes the moment 65:24 is selected (Natural, L and S); MENU still draws; photos fine. LV-time code-9 values equal to code 8 did not help. **Fail**; not pinned |
| 2026-12-08 | `e-p1-v26-ar5i`, sha256 `0b459e47…5485e06`, verified uncached (unmount blocked by loginwindow) | **65:24 live view works**: smooth, no freeze, same look as 21:9 (expected: code 9 uses LV index 7); photos keep their own aspect. Confirms the 4-record LCD rect table 0x6F595288 (index 8 = 0x0) as the freeze cause. **Pass**; pinned |
| 2026-12-08 | `e-p1-v26-ar5p`, sha256 `d5bc22c8…43395958`, verified uncached after copy | 9-record copy of the LCD rect table (0x6F33A230), index 8 kept for 65:24 (record 8 = record 7). 65:24 live view works, same look as 21:9; user reports no issues. Table cause proven; ar5p is the base for a 65:24-shaped live view (ar6). **Pass**; pinned |
| 2026-12-08 | `e-p1-v26-sa-sens2`, sha256 `a4f8ebd9…8c6322eee`, verified uncached after copy | Row label PEAKING LVL (texts 419-421 relocated in place); user reports good. **Pass** (#40); pinned |
| 2026-12-08 | `e-p1-v26-ar6`, sha256 `3af1039a…5dde5fdbd`, verified uncached after copy | 65:24 has its own live-view window (320x118, bars 61/179; ar5p + 21 bytes, Opus-confirmed). User confirms it works and took 65:24 shots. **Pass**; pinned. User asks to rename the 65:24 label to XPAN (ar6x) |
| 2026-12-08 | `e-p1-v26-ar6x`, sha256 `132d0e59…f6ed187a`, verified uncached after copy | ar6 + 65:24 label renamed XPAN (English). User confirms. **Pass**; pinned |
| 2026-12-08 | `e-p1-v26-ar6bx`, sha256 `a7aee05d…40c6e80`, verified uncached after copy | ar6b (proper LCD rect records 4 = 5:4, 7 = 21:9; face-task code now matches) + XPAN label. User confirms. Shots PC080788-798 at S, all sizes right: 4:3 1280x960, 16:9 1280x720, 3:2 1296x864, 6:6 960x960, 5:4 1200x960, 21:9 1280x552, XPAN 1280x472. **Pass**; pinned. Aspect candidate for 2.6 |
| 2026-12-08 | `e-p1-v26-sa-both2`, sha256 `37d75adc…0e68632f`, read back uncached | PEAKING LVL menu row and levels, zebra in AF and MF (LOW/NORMAL/HIGH), settings kept over a power cycle, hold-OK updater: **pass** (owner). With FACE DETECT on, peaking only flashes on a half-press (face task owns the plane: expected). ART dial: no PEAKING / ZEBRA rows and no marks (stock ART menu: #121, #123) |
| 2026-12-08 | `e-p1-v26-rc3`, sha256 `26e28be9…2386da6001`, read back uncached | fdmf: FACE DETECT still shown ON in MF (owner wants it greyed: #122). artmenu: ART menu still without the screen-aid rows (chooser byte is not the screen selector: #123) |
| 2026-12-08 | `e-p1-v26-rc4`, sha256 `772f95cd…aec2bb1f1d`, read back uncached | **Face detection: working as expected** (greyed and off in MF, AF value kept). ART dial: PEAKING / PEAKING LVL / ZEBRA rows present; peaking (colour and level) in every ART slot; zebra HIGH good in ART 1 and 6, slight in ART 2-4, none in ART 5 (zebra reads the finished look; the card's look curves end below 220: research_notes/E-P1 ART zebra/). Owner: **ship as is, document**. Released as **`e-p1-v26` (BODY 2.6)**, the same file; pinned |
| 2026-12-09 | `e-p1-v27-probe1`, sha256 `5159187d…e426`, read back uncached | Part 1 (#89 memory): seg A tail loaded. **Pass**. Ring part: in S-AF GT=0 and C6 only follows AF drive; in MF GT=1 and C6 follows the ring. Lens reports the ring only after ring-on (stock sends it in MF only): probe 2 needed (#117) |
| 2026-12-09 | `e-p1-v27-ringprobe2`, sha256 `eb02cf20…9fcc`, read back uncached (after a re-insert; force unmount had dropped the reader) | **Ring in S-AF works**: ring turn CHG +32 / +61 with NBUSY +0; every AF change NBUSY +1. Ring-on re-sent after half-presses, menu and playback (ON 03→09); C-AF and P off as expected; no freeze. Bug: no re-send on A→S (done flag kept). E72 (MF-assist) set on ring turns. Real shot and power cycle fine (owner, no photos). **GO for #117**; probe only, not a release |
| 2026-12-09 | `e-p1-v27-ringprobe3`, sha256 `4ff3385f…3132`, read back uncached | mf_flg values A `02`, S `80`, M `FF` all accepted (`GT 0001`, `ER 0`); ring turn in A: CHG +34 / +66, NBUSY 0. **Focus moved with the ring in every mode** (owner). Shots, power cycle, MF / S-AF after it fine. Lens ID 0x110A. Record +8 (0x601E75AC) FFFFFFFF until a ring turn, then 0000010E / 00000CB8 (follows ring or focus: not separable). **R1 answer: no report-only mode via the direction byte** |
| 2026-12-09 | `e-p1-v26-sdk0` (#84), sha256 `6027e513…d04653`, built, not yet on a camera | Stage 0 rebuilt through `sdk/` (generated stock thunks, pre-tick registry, 3-window canary). Reproduction gate: the SDK rebuilds `e-p1-v26-s0` byte for byte (195 ops, `ed100c41…7601f`). SDK 0.1, gcc 16.2.0, binutils 2.43.1, API table 43c7d684…, 22 rows / 14 thunks; `.text` 1184 B, `.data` 4 B. Host: simulator suites abi, rt, tick, tick0, tickdef, sdk0 and host (gcov) suites pass; pytest 188 pass. Camera plan `docs/releases/e-p1-v2.7-sdk0-test.md` (C1-C7) |
| 2026-12-09 | `e-p1-v26-ov` (#49), sha256 `9827bd6d…01c5e`, built, not yet on a camera | Overlay compositor stage 1, diagnostic (LABEL + PROBE outlines), merged over `e-p1-v26-sa-both2`; 235 ops; `.text` 1764 B, `.data` 6 B. Simulator suite ov (exhaustive enable-bit sweep, refusals, hide rules, marks hand-over, stamp after marks, palette, chain) and host suite pass. Camera plan `docs/releases/e-p1-v2.7-ov-test.md` (spec 5.2 steps 1-13); needs sdk0 proven first |
| 2026-12-09 | `e-p1-v26-cfg0` f445236c, `cfg` 6f04b6e5, `cfgr` 0be44ae0 (#92) | Built and pinned, simulator-tested, **not yet on a camera**. Test plans `docs/releases/e-p1-v2.7-cfg0-test.md`, `cfg`, `cfgr`. Question for the camera: does our RAM write into the spare settings indices 4936-4999 survive power-off with no menu action (cfg0 shows 1, 2, 5, 1) |
| 2026-12-09 | `e-p1-v26-menu0` 33bb5df0, `menu1` 94b2bcd5, `menu` 468490ae (#89) | Built and pinned, unit- and build-tested, **not yet on a camera**. Test plans `docs/releases/e-p1-v2.7-menu0-test.md`, `menu1`, `menu`. menu0: relocated element table + canary element 4708; menu1: PEAKING LVL row moves A -> F; menu: SLOW LIMIT (273) moves F -> E (11 rows) |
