# E-P1 firmware 2.6 rc3: camera test plan

Build spec: `builds/e-p1-v26-rc3.json` (not pinned), built from the official E-P1 1.4 firmware:
`python3 -I tools/make.py builds/e-p1-v26-rc3.json` gives `build/e-p1-v26-rc3/card/DCOLYMP/E0689999.BIN`.
Result sha256: `26e28be9836ca4d20307b64c1b7a8147ecffc81a8c82ba74a3ba132386da6001`

2.6 ships lean (owner decision 2026-12-08): film looks (name in EXIF) + screen aids + aspect ratios, plus two fixes from the sa-both2 camera test (2026-12-08): **#120 face detection off in MF** (`e-p1-v26-fdmf`, cdc1cccf...) and **#121 peaking/zebra rows in ART** (`e-p1-v26-artmenu`, 3e92459c...). rc3 = rc2 + those two; neither fix has run on a camera alone. sa-both2 itself passed its own camera test on 2026-12-08 (menus, PEAKING LVL, zebra in AF and MF, power cycle, updater) apart from ART (#121) and face detection (#120). rc2 is rc1 **without
stage 0 (s0)**: rc1 (`builds/e-p1-v26-rc1.json`, kept as a record) made ZEBRA run only in MF with PEAKING on, because s0's
"2.6" overlay owned the overlay plane elsewhere; the overlays moved to 2.7. rc2 is a merge of three specs on top of 2.5
(`builds/e-p1-v25.json`, 840790c4...). fl08 and ar6bx were camera-tested alone. **sa-both2 was not**: it is not a byte sum of
sa-sens2 + sa-zebra (Opus check 2026-12-08: 156 bytes differ from both, 391 bytes are in neither, a shared live-view body at
0x6F1B5F00 and a text rewrite), so about 391 bytes of rc2 come from no tested build. **The merge has never run on a camera**,
and rc2 is also the first flash of sa-both2's combined code: this plan is that test.

| Part | Spec | sha256 of the part's own build |
|---|---|---|
| Film name in EXIF (#16) | `e-p1-v26-fl08` | `c8049bdc0d465909ed8c11c498b3a991fcc609e5829c483c5a1e85642ce650a6` |
| Screen aids: PEAKING LVL + ZEBRA | `e-p1-v26-sa-both2` (unpinned, **not camera-tested**; combines sa-sens2 `a4f8ebd9...` and sa-zebra `1248d60b...` with a shared live-view body) | `37d75adc322575727b9ac03313d81ca604c4776e3fbb0422ad14c6ca0e68632f` |
| Aspect ratios 21:9, XPAN, 5:4 (#54-#63) | `e-p1-v26-ar6bx` | `a7aee05d9a72ef6477ea49ca829e7746279084f17aa971cecfbf8e70440c6e80` |
| Face detection off in MF (#120) | `e-p1-v26-fdmf` (unpinned, not camera-tested) | `cdc1cccfce069c31bc654b7003e38125348c2208b032ba45d4501f0cadebde3e` |
| Peaking/zebra rows in ART (#121) | `e-p1-v26-artmenu` (unpinned, not camera-tested) | `3e92459cb1987e1813647ae7b1d791d3ae9da3784aa4f152c2a77f391befc192` |

How the parts were merged: `tools/merge_specs.py` (three-way against 2.5). No two parts write the same bytes differently. The start-up
op at block 0 `0x205E0` (minor digit 6, so FIRMWARE shows BODY 2.6) is byte-identical in all three and kept once. v25's mov-task hook
(`0x39E72E`) is v25's own, as in pinned sa-zebra; the screen aids replace v25's peaking stub, menu and text ops, as in their own specs.

## Read first

- ZEBRA is expected in AF live view and in MF with PEAKING on or off (it was not in rc1). PEAKING LVL only changes the peaking threshold (MF with PEAKING on).
- A camera that was ever reset may start PEAKING LVL at LOW: set NORMAL first.
- There is no "2.6" overlay in rc3: its absence is correct.

## Set up

Computer first (about a minute per build for the full gate; the gate skips rc3 because it is unpinned, so rc3's own check is the build):

1. `python3 -I tools/make.py builds/e-p1-v26-rc3.json` prints the sha256 above (any other: stop).
2. `python3 -I tools/release_check.py`: every pinned build OK, last line `0 failed, 0 skipped`.

Camera: language English, image quality **RAW+JPEG**, an empty card, the look files you ship in `LOOKS/` at the top of the
card (`ART1.LUT` to `ART6.LUT`, upper case, with distinct names, e.g. KODAK 200). **Set Image Aspect to 4:3, Picture Mode to
Natural, Fn FUNCTION to a stock value** before flashing, and never power off with XPAN or 21:9 selected until test 14 has passed.
Flash the unmodified stock file first if the card updater has not been used on this body (README, Flashing). Never switch off or
open the card door while the card lamp blinks. Recovery: take the battery out.

## A. Regression (2.5 and earlier behaviour)

Run `docs/camera-checklist.md` rows 1 to 13 in full, with these changes: row 1 passes on **BODY 2.6** (that is test 1 below);
row 3 and 12 as written; row 9 is the PEAKING row (colours), tested again in B. Then:

| # | Do this | Pass if |
|---|---|---|
| A1 | Custom Menu B > Fn FUNCTION > PICTURE MODE; in P, A, S, M press Fn; ◀ ▶; leave with OK | The one-row picture-mode/film-look menu works as in 2.5; Live Control (OK) is stock, no PICTURE MODE row |
| A2 | Set IS OFF, restart; then set IS to I.S. 1, then back to OFF | No blinking IS icon with IS OFF; blinking after IS 1 until restart is as in 2.5 |
| A3 | SD looks: change a look file's name, restart, open the ART menu | The ART slot shows the new name |

## B. New in 2.6

| # | Do this | Pass if |
|---|---|---|
| 1 | MENU > Setup (spanner) > FIRMWARE | BODY shows **2.6** (2.5 = the start-up op did not run: stop, flash 2.5) |
| 2 | Live view in AF (P mode, lens on) | Stock live view; **no** "2.6" text anywhere (that was stage 0) |
| 3 | MF, PEAKING OFF, then R, Ye, W | With PEAKING on, edges show in the chosen colour; with OFF no edges |
| 4 | MENU > Custom Menu A | Rows PEAKING, **PEAKING LVL** (label fully visible, ends left of its value) and **ZEBRA**; MENU > Custom Menu B > DIAL FUNCTION titles read PEAKING LVL / DIAL A / W and ZEBRA (not DIAL P), no garbled text |
| 5 | PEAKING LVL: set NORMAL; MF on a textured subject, PEAKING Ye; then LOW, NORMAL, HIGH | Edge marks: fewest at LOW, more at HIGH. NORMAL looks like 2.5's peaking |
| 6 | ZEBRA OFF / LOW / NORMAL / HIGH on a bright area (white card, sky), MF with PEAKING on | OFF none; magenta marks on the bright parts, the area grows LOW (luma 250) < NORMAL (235) < HIGH (220); a pixel that is both peaking and zebra shows magenta |
| 7 | ZEBRA NORMAL, then LOW and HIGH, **in AF live view**, and in MF with PEAKING OFF | Magenta marks show on the bright area in AF live view and in MF with PEAKING OFF, as with ZEBRA set in MF with PEAKING on (test 6); OFF shows none. Live view stays smooth in all states (cadence close to 2.5 with peaking on) |
| 8 | Power off and on | PEAKING LVL, ZEBRA, PEAKING and aspect keep their values |
| 8a | Power off. Hold **OK** and power on | The firmware updater starts (recovery path intact). Cancel it / power off; normal start-up after |
| 8b | ZEBRA NORMAL and PEAKING Ye (MF), at **21:9, XPAN and 5:4** | Marks sit on the right parts of the picture inside the letterbox / pillars, none on the bars, no diagonal or shifted marks, live view keeps moving |
| 8c | ZEBRA NORMAL and PEAKING Ye (MF) in **ART 5, ART 2**, then ART 1, 3, 4, 6 (4:3) | Marks show and line up with the subject in each slot; live view keeps moving; no freeze. If a slot freezes: stop, set 4:3 and Natural before power-off |

### Film name in EXIF (#16)

On the computer: `exiftool -ImageDescription -ArtFilter -PictureMode -Software *.JPG *.ORF` (run in the card's DCIM folders).

| # | Do this | Pass if |
|---|---|---|
| 9 | RAW+JPEG in ART 1 to ART 6, one shot each | Each JPEG's ImageDescription is the look's menu name (the names from the SD look files; built-in names where no file); ArtFilter shows the matching art filter. The ORF also carries the name (its maker note may say ArtFilter Off: expected) |
| 10 | P, A, S, M with each of the six film looks (Picture Mode 7 to 12), one shot each | ImageDescription is the film look's name |
| 11 | A shot with a stock Picture Mode (Natural) straight after an ART shot | ImageDescription `OLYMPUS DIGITAL CAMERA` again, no stale name; exposure and lens tags normal |
| 12 | `tools/photo_check.py` on the card (command in the checklist) | `0 errors`, no missing-decoder warning; ORFs open in LibRaw / Lightroom |

### Aspect ratios (#54-#63)

Select from MENU > Image Aspect and, separately, from Live Control (OK). Labels read **21:9**, **XPAN**, **5:4**. Each ratio below: P mode,
AF live view, then a shot at L and at S in RAW+JPEG. Photo sizes: `exiftool -ImageSize` or a viewer.

| # | Do this | Pass if |
|---|---|---|
| 13 | Open the Image Aspect menu and the Live Control strip | 7 entries (4:3 16:9 3:2 6:6 5:4 21:9 XPAN); the cursor moves over all; the icon column follows; the label shows |
| 14 | Select 21:9, then XPAN, then 5:4: live view | Live view keeps moving (hand in front of the lens); 21:9 and XPAN are centred letterboxes (XPAN a little wider bars than 21:9), 5:4 pillars; no diagonals or shear on 5:4. **If it freezes: stop, set 4:3 before power-off** |
| 15 | Half-press AF and switch face detection on at each ratio | AF frame and face boxes stay inside the visible picture, not on the bars |
| 16 | Shoot L: 21:9, XPAN, 5:4 | JPEG **4032x1728**, **4032x1488**, **3776x3024**; centred crop, no stretch (a circle stays round), no stripes; rec-view ends, live view continues, a second shot works |
| 17 | Shoot S: 21:9, XPAN, 5:4 | 21:9 about 640x272, XPAN 640x240; 5:4 as the stock S size for code 5 (write it down, expect a 5:4 shape) |
| 18 | `exiftool -a -G1 -s -AspectRatio -AspectFrame` on each ORF | ORF stays 4032x3024; AspectRatio code 8 (21:9), 9 (XPAN), 5 (5:4); AspectFrame `0 648 4031 2375` (21:9), `0 768 4031 2255` (XPAN), 5:4 about `128 0 3903 3023` |
| 19 | Playback: single, index, zoom and scroll, info pages, histogram, delete, on one file per ratio and on the ORF | No "cannot play", right crop, the info page shows the text 21:9 / XPAN / 5:4 where the aspect icon was |
| 20 | Regression: 4:3, 3:2, 16:9, 6:6 | 4032x3024, 4032x2688, 4032x2272, 3024x3024; shots remaining larger at 21:9 than at 4:3 |
| 21 | Burst and a power cycle on 21:9 and 5:4, then set 4:3 | No hang; the ratio is kept after the cycle |

### Fixes in rc3: face detection in MF (#120), ART menu (#121)

| # | Do this | Pass if |
|---|---|---|
| F1 | FACE DETECT ON, S-AF, P mode, a face in frame, half-press | Face boxes and face-priority AF as 2.5 |
| F2 | Same, then switch to MF, face still in frame | Face boxes **vanish** (write down: at once, or only after leaving the menu / a half-press) |
| F3 | From MF back to S-AF, then C-AF | Face boxes return (note after which action) |
| F4 | FACE DETECT ON, MF: PEAKING Ye with PEAKING LVL LOW / NORMAL / HIGH, then ZEBRA NORMAL on a bright area | Peaking shows **continuously** at each level and zebra shows, the same as with FACE DETECT OFF; no face boxes |
| F5 | MF + FACE DETECT ON: half-press, 5 shots, a burst | No hang, no stray boxes |
| F6 | MENU > FACE DETECT after F2-F5 and after a power cycle in MF | Still **ON** (unchanged) |
| F7 | S-AF+MF with FACE DETECT ON; iAUTO | Face boxes as stock (S-AF+MF); iAUTO as 2.5 |
| F8 | Dial on **ART** → MENU → Custom Menu | The P/A/S/M Custom Menu: PEAKING, PEAKING LVL, ZEBRA rows present and settable. Note what BULB FOCUSING and BRACKETING do in ART (greyed, or settable: then try one bracketed shot in ART and note the result) |
| F9 | ART 5, ART 2, then ART 1, 3, 4, 6: MF (AF MODE row), PEAKING Ye, ZEBRA NORMAL, FACE DETECT OFF, then ON | Peaking and zebra show in each slot (with FACE DETECT ON too, in MF); live view keeps moving. If no marks in ART with FACE DETECT OFF: record which slots (a live-view gate in ART, separate fix) |
| F10 | Dial on SCN → MENU → Custom Menu; dial on P | SCN menu as 2.5 (no change); P/A/S/M menu as in test 4 |
| F11 | MF, a face against a bright window (or a dark background): one shot with FACE DETECT ON, one with OFF | Same exposure both times (no face-weighted metering in MF) |
| F12 | Custom Menu: AEL/AFL set to give AF in MF (mode 3 / AF on the button), MF, FACE DETECT ON, press AEL/AFL with a face in frame | AF runs, no hang; note whether a face box appears (stock reads face results on this path) |
| F13 | MF + FACE DETECT ON: movie (record 5 s), magnify x7 / x10, playback of a face shot | As 2.5, no freeze |
| F14 | Fn button set to FACE DETECT; press it in S-AF, then in MF | Toggles as stock in S-AF; in MF the setting toggles (check in the menu) but no boxes show |
| F15 | Set PEAKING LVL to HIGH in ART, then turn the dial to P and look at PEAKING LVL | Write down the value in P (expected: P keeps its own value, the level is stored per mode group) |
| F16 | Leave the Custom Menu cursor on PEAKING LVL, then on ZEBRA, then on BULB FOCUSING in ART; turn the dial to SCN, to movie ART (expect the stock ART menu without the screen aids), and back to ART and P, opening the menu each time | Menus open without a hang, garbled rows or a cursor off the list |

### #65: film looks in the new ratios

For each look and ratio, in the ART dial position (ART 1 to 6, shoot in the order **ART 5, ART 2, ART 6, ART 1, ART 3, ART 4**
as in the checklist): live view, then one RAW+JPEG shot. Tick each cell only if **all** of these hold: live view moves and shows the
look; the JPEG has the ratio's size (L: XPAN 4032x1488, 21:9 4032x1728, 5:4 3776x3024); the look is visible in the JPEG (ART 1 in
colour, ART 5 black and white); no stripes, tearing, diagonals or green rows; rec-view ends and a second shot works; ImageDescription
is the look's name.

| Look | XPAN | 21:9 | 5:4 |
|---|---|---|---|
| ART 1 (LEICA M) | | | |
| ART 2 (PRO-MIST) | | | |
| ART 3 (ORANGE & TEAL) | | | |
| ART 4 (EVERYTHING) | | | |
| ART 5 (TRI-X 400) | | | |
| ART 6 (CINE 800) | | | |

ART 2 and ART 5 (the slots with their own live-view path) are the likeliest to fail: do them first, and if one fails at a ratio, try the
same slot at 4:3 to tell a ratio problem from a look problem. Then a spot check in P with two film looks (Picture Mode 7 to 12) at each ratio.
Bursts stay blocked while a film look is active (checklist rows 6 and 7).

## Result

Any failed row or tick = no pin. Record per row: pass, fail, or what was seen (especially tests 7, 8a-8c, F2, F4, F8, F9, 14, 17, 18 and the #65 table).
If a part fails only in the merge (works in its own spec), the cause is an interaction: the first suspect is the shared free space
and the shared live-view body (peaking, zebra). Before flashing other firmware: Picture Mode to Natural, IS to OFF, Fn FUNCTION stock, Image Aspect 4:3.
