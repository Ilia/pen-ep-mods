# E-P1 firmware 2.6 rc4: camera test plan

Build spec: `builds/e-p1-v26-rc4.json` (not pinned), built from the official E-P1 1.4 firmware:
`python3 -I tools/make.py builds/e-p1-v26-rc4.json` gives `build/e-p1-v26-rc4/card/DCOLYMP/E0689999.BIN`.
Result sha256: `772f95cddabbc1875fbc87313cdcab21aec2bb925c0035cdca3d0bbe8a7e1f1d`

2.6 ships lean (owner decision 2026-12-08): film looks (name in EXIF) + screen aids + aspect ratios, plus two fixes required by the owner before 2.6: **#122 FACE DETECT greyed and off in MF, untouched in AF** (`e-p1-v26-fdmf2`, e0e2ba8f...) and **#123 peaking/zebra rows in ART** (`e-p1-v26-artmenu2`, eb1720d3...). rc4 = rc2 + those two (rc3 had the first attempts, fdmf and artmenu: in rc3 FACE DETECT still showed ON in MF and the ART menu had no screen-aid rows); neither fix has run on a camera alone. sa-both2 itself passed its own camera test on 2026-12-08 (menus, PEAKING LVL, zebra in AF and MF, power cycle, updater) apart from ART (#121) and face detection (#120). rc2 is rc1 **without
stage 0 (s0)**: rc1 (`builds/e-p1-v26-rc1.json`, kept as a record) made ZEBRA run only in MF with PEAKING on, because s0's
"2.6" overlay owned the overlay plane elsewhere; the overlays moved to 2.7. rc2 is a merge of three specs on top of 2.5
(`builds/e-p1-v25.json`, 840790c4...). fl08 and ar6bx were camera-tested alone; sa-both2 was camera-tested alone on 2026-12-08
(passed apart from the ART and face-detection behaviour that #122/#123 fix). rc4 adds fdmf2 and artmenu2, which have **not** run
on a camera alone. **The rc4 merge has never run on a camera**: this plan is that test.

| Part | Spec | sha256 of the part's own build |
|---|---|---|
| Film name in EXIF (#16) | `e-p1-v26-fl08` | `c8049bdc0d465909ed8c11c498b3a991fcc609e5829c483c5a1e85642ce650a6` |
| Screen aids: PEAKING LVL + ZEBRA | `e-p1-v26-sa-both2` (unpinned, **not camera-tested**; combines sa-sens2 `a4f8ebd9...` and sa-zebra `1248d60b...` with a shared live-view body) | `37d75adc322575727b9ac03313d81ca604c4776e3fbb0422ad14c6ca0e68632f` |
| Aspect ratios 21:9, XPAN, 5:4 (#54-#63) | `e-p1-v26-ar6bx` | `a7aee05d9a72ef6477ea49ca829e7746279084f17aa971cecfbf8e70440c6e80` |
| FACE DETECT greyed and off in MF (#122, replaces #120's fdmf) | `e-p1-v26-fdmf2` (unpinned, not camera-tested) | `e0e2ba8f5a8e5da0b2bcd29f809e0b41651b7a993466cadfd3c93d2eaf316065` |
| Screen-aid rows in ART (#123, replaces #121's artmenu) | `e-p1-v26-artmenu2` (unpinned, not camera-tested) | `eb1720d35e286ed051cb8a2f4b271e559e0ef87544263c06a7c2f2e74d287290` |

How the parts were merged: `tools/merge_specs.py` (five parts, three-way against 2.5; Opus union check 2026-12-08: 4146 bytes vs 2.5 = fl08 132 + sa-both2 3029 + ar6bx 879 + fdmf2 91 + artmenu2 19, 1 shared digit byte, 0 missing / extra / conflicts). No two parts write the same bytes differently. The start-up
op at block 0 `0x205E0` (minor digit 6, so FIRMWARE shows BODY 2.6) is byte-identical in all five parts and kept once. v25's mov-task hook
(`0x39E72E`) is v25's own, as in pinned sa-zebra; the screen aids replace v25's peaking stub, menu and text ops, as in their own specs.

## Read first

- ZEBRA is expected in AF live view and in MF with PEAKING on or off (it was not in rc1). PEAKING LVL only changes the peaking threshold (MF with PEAKING on).
- A camera that was ever reset may start PEAKING LVL at LOW: set NORMAL first.
- There is no "2.6" overlay in rc4: its absence is correct.

## Set up

Computer first (about a minute per build for the full gate; the gate skips rc4 because it is unpinned, so rc4's own check is the build):

1. `python3 -I tools/make.py builds/e-p1-v26-rc4.json` prints the sha256 above (any other: stop).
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
| 7 | FACE DETECT **OFF**. ZEBRA NORMAL, then LOW and HIGH, **in AF live view**, and in MF with PEAKING OFF | Magenta marks show on the bright area in AF live view and in MF with PEAKING OFF, as with ZEBRA set in MF with PEAKING on (test 6); OFF shows none. Live view stays smooth in all states (cadence close to 2.5 with peaking on) |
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

### Fixes in rc4: FACE DETECT in MF (#122), ART menu (#123)

| # | Do this | Pass if |
|---|---|---|
| F1 | S-AF, P mode: MENU FACE DETECT ON, a face in frame, half-press | Face boxes and face-priority AF as 2.5; the row is changeable (ON/OFF) |
| F2 | Switch to MF (face still in frame) | FACE DETECT shows **OFF and greyed** in the Custom Menu, Live Control and the info display; face boxes gone (write down: at once, or after a half-press / leaving the menu) |
| F3 | In MF try to turn FACE DETECT on: Custom Menu row, Live Control, Fn button set to FACE DETECT | Not possible (row greyed / skipped; note whether Fn opens a greyed choice or nothing) |
| F4 | MF: PEAKING Ye at PEAKING LVL LOW / NORMAL / HIGH, then ZEBRA NORMAL on a bright area, face in frame | Peaking **continuous** at each level, zebra shows; no boxes |
| F5 | Back to S-AF, then C-AF, then S-AF+MF | FACE DETECT shows the value set in AF again (ON), changeable; boxes return (note after which action) |
| F6 | Set FACE DETECT OFF in S-AF, go MF, back to S-AF | Still OFF (the MF period never writes the value) |
| F7 | Power cycle in MF, then in S-AF | MF: greyed OFF; S-AF: the user's value |
| F8 | MF exposure: face against a bright window, one shot; same in S-AF with FACE DETECT OFF | Same exposure (no face-weighted metering in MF) |
| F9 | MF: movie (5 s), magnify x7 / x10, playback of a face shot; iAUTO | As 2.5, no freeze |
| F10 | Dial on **ART** → MENU → Custom Menu | PEAKING, PEAKING LVL and ZEBRA rows present and **settable** (not greyed); BULB FOCUSING and BRACKETING present but greyed |
| F11 | ART 5, ART 2, then ART 1, 3, 4, 6: MF, PEAKING Ye, ZEBRA NORMAL | Peaking and zebra show in each slot, live view keeps moving (note any slot without marks or with stutter) |
| F12 | PEAKING LVL HIGH in ART, then dial to P and look at PEAKING LVL | Write down the value in P (it may be stored per mode group) |
| F13 | Dial on SCN, movie ART, iAUTO, P → Custom Menu each | SCN / movie ART / iAUTO menus as 2.5; P menu as test 4 |
| F14 | Leave the cursor on PEAKING LVL, ZEBRA, BULB FOCUSING in ART; dial to SCN, movie ART, P and back, opening the menu each time | No hang, no garbled rows, cursor on the list |
| F15 | iAUTO with focus set to MF before entering (if iAUTO allows it), then leave iAUTO back to P in MF, then S-AF | FACE DETECT in S-AF is the value it had before iAUTO (note any change; stock forces face detection in iAUTO) |
| F16 | In MF: MENU > RESET (basic), then a custom reset bank: save in MF, switch to S-AF, recall | FACE DETECT after recall in S-AF matches what was set in AF before saving (note the value) |
| F17 | ART: press OK on the greyed BULB FOCUSING and BRACKETING rows | Nothing happens (no submenu, no hang) |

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

Any failed row or tick = no pin. Record per row: pass, fail, or what was seen (especially tests 7, 8a-8c, F2, F3, F5, F10, F11, 14, 17, 18 and the #65 table).
If a part fails only in the merge (works in its own spec), the cause is an interaction: the first suspect is the shared free space
and the shared live-view body (peaking, zebra). Before flashing other firmware: Picture Mode to Natural, IS to OFF, Fn FUNCTION stock, Image Aspect 4:3.
