# Olympus E-P3 1.6 vs E-P1 2.7: what to keep and what to port

Research only, 2026-12-26. **Keep the E-P3’s five selectable ratios, full-frame RAW path, ART entries in
P/A/S/M, INFO screens and exposure calculation.** The biggest shortcuts are already in the camera: it can
select art filters as Picture Modes, calculate a 5:4 crop and use Slow Limit in the still exposure program.
Only the first of those three is already exposed exactly where 2.7 needs it.

**English only for film looks and FILM NAME.** In the E-P1 emulator, shooting with a look or displaying its
name crashed in Japanese and Chinese. Other languages can also show incorrect menu labels. This is the 2.7
support limit, not a finding about unmodified E085. Neither the language fix nor lens-ring aperture is a 2.7 goal.

## Basis and confidence

- Target: [E-P1 final notes][final], [final spec][ops] (`e-p1-v27`, 577 operations, zero-based indices below)
  and [final checks][checks]. The notes still have pending camera results. Use the final behaviour, including
  the battery icon at start-up and ART 2/5 vignette, over earlier overlay research. [E-P2 beta 1][ep2] is a
  second interpretation of parity, not evidence about E085.
- Stock: [Olympus E-P3 English Instruction Manual][manual], printed EN pages below. The cover says firmware
  1.0. The [official update history][updates] through 1.6 (18 December 2018) lists lens AF, touch, EVF/button,
  focal-length display, card and AF-target changes. It documents no additions equivalent to the mods.
- [E085 body notes](../../bodies/e-p3/NOTES.md): TruePic VI, `OLY_E_085_1600_0000_0000.BIN`, 46,596,160 bytes,
  stock SHA-256 `1fb43cbd58ba5d16672bcf304546c4787c279a29f6eb5c5e7626351a5a2a1e13`.
  I read selected tables and instruction ranges in the existing unpacked stock blocks. Addresses are block 0
  runtime addresses (subtract `0x6E601420` for file offsets within that block); English IDs use block 1’s
  pointer array at `0x59CD54`. The no-IBIS, Portra and films builds are **modifications**, not stock evidence.
- **EXACT** = retain the named behaviour; **PARTIAL** = keep the stated part, add the difference;
  **MISSING** = no stock equivalent for the requested behaviour; **UNKNOWN** = evidence still needed.
  A table entry proves neither a selectable option nor the result of a real exposure. No new build, emulator
  run or camera test forms part of this comparison.

## Framing and files

**EXACT — stock Image Aspect and RAW behaviour.** “Setting the image aspect” (p. 48), record modes
(pp. 47, 106), Shooting Menu 1 (p. 107), Live Control (p. 20) and Super Control Panel (SCP, p. 91).
Setting 392 / `0x3081` offers **4:3 → 16:9 → 3:2 → 6:6 → 3:4**. Both the five bytes at `0x6EA1578B`
(record `0x6EA170A0`) and the five words at `0x6F1E3C7C` say `1,3,2,4,9`. Keep portrait **3:4**:
E-P1’s XPN code 9 would overwrite it. The first four match 2.7; the fifth is an E-P3 advantage.

| Ratio | Stock E085 | Required result, large JPEG | What changes |
|---|---|---|---|
| 4:3, 16:9, 3:2, 6:6, 3:4 | EXACT, selectable | 4032×3024, 4032×2272, 4032×2688, 3024×3024, 2272×3024 respectively | None. Keep existing frames, menu order and files. |
| 5:4 | PARTIAL, hidden code 5 | 3776×3024 | Keep still sizes and crop maths. Expose it, label it and check live alignment. |
| 2:1 | MISSING; code 6 currently 7:6 | 4032×2016 | New height crop, not SCN Panorama. |
| 21:9 | MISSING; code 8 currently 7:5 | 4032×1728 | Different height crop. |
| XPN (65:24) | MISSING; code 7 currently 6:5 | 4032×1488 | New height crop. Use the 2.7 short label. |

The last three codes are [proposed E085 assignments][aspect], not Olympus definitions. The ratio bytes
at `0x6E9E1E5C`, width/height rows at `0x6E9FB1F4` / `0x6E9FB338` and rectangles at `0x6E9E1E78` confirm
the distinction. Code 5 already has a centred 600×480 window on a 640×480 grid. The proposed 608×480
workaround for E-P1 dotted lines is **unproven on E085**; check before changing it. SCN Panorama guides
overlapping shots for computer stitching (p. 54); Digital Tele-converter enlarges the centre about 2×
(p. 58); JPEG Edit → Aspect trims an existing 4:3 image (p. 67). None provides a wide shooting ratio.

- **Keep:** stock crops the JPEG, saves the full 4:3 ORF with aspect metadata and frames RAW playback.
  [Aspect research §§2.3–2.7][aspect] supersedes the four-value scan. RAW jobs use size row 1; writers
  `0x6E8E4C72` / `0x6E8E9CA9` store `AspectRatio` and `AspectFrame`. No RAW pixel crop is needed.
- **Extend:** all selectable JPEG sizes, preview/thumbnail, playback and info label, live frame, focus/face
  and touch coordinates, crop-edge exclusions and centred maker-note frames. Expected inclusive L frames
  for 2:1, 21:9, XPN: `(0,504,4031,2519)`, `(0,648,4031,2375)`, `(0,768,4031,2255)`. Check the rectangle
  independently of software’s label for a reused code. Keep E085’s own M/S choices, including 1600 and 1920.
- **Parity conflict:** the earlier proposal aliases new ratios to 4:3 or 16:9 in much of the GUI. That fails
  final ops 224–225 and the 2.7 Live Control contract. Menu, strip, Fn, frame and playback must agree;
  opening and leaving the SCP or strip must not change the crop. Use the real setting for marks. A stored
  code 5–8 is outside the stock selector, including in recalled settings.

## Buttons, screens and focus

| Behaviour | Verdict and evidence | Difference from 2.7 |
|---|---|---|
| Configurable controls | **EXACT** infrastructure. Fn1, Fn2, movie R, right/down and dial functions, pp. 8–9, 82, 88–89, 108. | Keep per-button restrictions, AEL/AFL, MF toggle, preview, Mysets, Live Guide, IS Mode, movie, playback index/protect and ordinary OK. Right/down offer compensation, flash, drive/timer, ISO, WB or lock. |
| Fn → IMAGE ASPECT | **MISSING**. Neither the assignment list (pp. 82, 89) nor [button research §4.1][fn] offers it. | Assignable single-step cycle in normal P/A/S/M live view, wrap through all nine including 3:4, immediate redraw. Keep other modes, magnification, menus and playback out of the cycle. |
| Fn → PICTURE MODE | **MISSING** shortcut; **EXACT** underlying Picture Mode selection. | Open the dedicated one-row look picker, change with left/right, leave with OK, half-press or MENU. Quick Myset temporarily recalls a preset (p. 35). Sending OK alone can reopen WB, the SCP or another control; it is not the picker. |
| INFO screens | **EXACT**. Shooting INFO: information/grid, histogram, Highlight & Shadow, level gauge, Image only, Multi View (pp. 32, 83). Separate playback INFO (p. 33); OK then INFO switches controls (pp. 32, 91). | Retain the cycle, user-enabled screens and per-mode controls. Info Off is a timeout; Backlit LCD turns the display off (pp. 84, 89). Neither is Image only. |
| Clean view with mods | **PARTIAL**. Stock supplies Image only. | Hide **all** added marks and widgets there, restore on exit. Live Control and Fn picker hide name, percentage and meter/marks, not peaking or zebra ([final compositor][ov], `ov_rows` vs `ov_effective`). Check SCP separately. |
| Clipping | **PARTIAL**. Stock has a **live** Highlight & Shadow INFO view, not just playback. Red above and blue below adjustable Histogram Settings bounds (pp. 32–33, 83, 109; texts 842, 1120). | Preserve it. [2.7 zebra][zebra] is independently switchable magenta bright-area marking over normal live view, AF and MF, OFF/LOW/NORMAL/HIGH, also in ART. It wins over peaking and measures displayed, processed brightness, not RAW clipping. Verify E085 luma range before transferring 250/235/220. |
| Focus aids | **EXACT** native zoom, **MISSING** peaking and meter. MF Assist enlarges on ring movement; zoom frame/AF offers 5×/7×/10×/14×; touch focus, AF confirmation and the level gauge are distinct (pp. 22, 24, 36–38, 82). | [MF peaking][peak] OFF/red/yellow/white, LOW/NORMAL/HIGH sensitivity, usable in dim light; exclude crop borders and widget areas. Add MF-only FOCUS METER: four central corners and a REL bar against a fading recent sharpness maximum. Keep peaking, level and zebra settings accessible in still ART (ops 477–481). |

**Button mapping is still UNKNOWN.** E085 settings 72/73/74 have 16/16/11 choices at
`0x6EA151BE/DE/FE` respectively; none lists 392 or 169. The manual confirms the missing functions,
but assignment IDs and event codes are different things. Identify both physical keys and their press,
release and mode rules before choosing bindings. The E-PL3 event `0x000B` does not establish either E-P3
key. Keep independent assignments; do not intercept both as one Fn or take over the movie button. English
texts 1334–1339 also mention another button, movie MF and AF Stop. Text alone does not prove a further
assignable E-P3 control. Both the proposed Fn hook and card loader name the same start-up entry
`0x6F1E9284`; they cannot independently replace it.

**Face/eye priority in MF — MISSING automatic suppression.** Olympus explicitly allows face detection
with white frames in MF (p. 39); Off is a manual choice. Face, nearest eye, right eye and left eye affect
AF; Digital ESP can use faces (pp. 39, 41). There is no separate “EF” feature in the final notes.
E085 setting 358 (`0x9121`) is composite: five raw records at `0x6EA14DD8` start `(0,0), (1,0),
(1,1), (1,2), (1,3)` with GUI values 0–4. Preserve the exact stored choice. In pure MF only, stop face
work, check face-dependent exposure reads, grey the row and show effective OFF in menu, Live Control
and icon; restore on leaving MF. Keep S-AF+MF, tracking, eye selection and MF AEL/AFL behaviour.
[Face research §§2–3][face] identifies **two** predicates and a cached UI getter. Its grey-but-still-ON
proposal is short of final ops 470–476. In AF, stock face/AF boxes take precedence.

## Exposure and stabilisation

### MIN SHUTTER — PARTIAL: keep the exposure program

Pages 48–49, 84–85, 105 and 109 document ISO-Auto Set (High Limit and Default), ISO-Auto (modes)
and flash Slow Limit (30 s–1/180 s, default 1/60). No separate ISO minimum-speed row. **The flash label
does not describe every reader.** Final ops 521–522, 545 and 559 move and rename the E-P1 setting, not
the exposure algorithm. The following E085 reads revise the assumption in [baseline §14.3(f)][base]
that a new automatic-exposure hook is necessary:

1. Custom F row 45 at `0x6F1DAD7C` → setting 269, node 146, text 136/help 458, tag `0x9ABA`.
   The record at `0x6EA16CA4` contains setting 269. Its pointer at `0x6EA16CA8` leads to
   39 signed 16-bit values at `0x6EA15690` (1920 down to −1280).
   Keep that range and saved value; E-P1’s list is shorter.
2. `0x6E77A281` calls the mode-block fill `0x6E77A303`; `0x6E77A535/574/589/59E` read X-Sync,
   ISO high, ISO default and Slow Limit into +16/+20/+22/+24. `0x6E77A2D0` calls still exposure
   `0x6E873E06`. It calls `0x6E8740E9` at `0x6E873E59` **before** the flash-specific branches
   and saves the result at +46.
3. **EXACT threshold calculation:** the 61 bytes at `0x6E8740E9` differ from stock E-P1 `0x6F55E75A`
   only at offsets 5–7 in the helper call displacement. In shutter-speed units it computes
   `min(X-Sync, max(focal term, 1/30, Slow Limit))`. The A/P 42-byte records `0x6E9C25C4/25EE`
   differ from E-P1 `0x6F5A4EA4/4ECE` only at byte 25 (ISO field). Both use shutter marker `0x6300`
   at +32. Even with flash flag +6 clear, `0x6E874380–0x6E8743A7` resolves that marker through
   `0x6E874583` using +46. Compare [E-P1 minimum shutter §§2, 8](issue-76-min-shutter-auto-iso.md).

Keep the shared flash effect and X-Sync cap. Move the existing control beside ISO in Custom E with an
accurate help label. **UNKNOWN:** actual P/A transition for each lens and ISO ceiling. First compare stock
exposure outputs with flash off, short focal length, X-Sync 1/180 and Slow Limit 1/30 vs 1/180 across a
brightness sweep, below and at the ISO ceiling. The threshold is not a hard shutter lock. No evidence here
justifies changing metering or extending speeds.

**Follow-up:** the [E-P3 control tests](https://github.com/Ilia/pen-ep-mods/blob/199e16e8bfaab56fe23f97a24f93b17d5251c9ee/docs/specs/issue-201-e-p3-min-shutter.md)
record later exposure and menu replays. The comparison above describes stock firmware.

### IBIS follows IS — PARTIAL

**Keep** OFF / I.S. 1–3, panning and manual focal-length input (8–1000 mm), menu, Live Control and SCP
(pp. 42, 91, 107; setting 425 / `0x3151`). OFF disables correction; stock still sets stabiliser type 1
at boot (`0x6E70C20D`) and calls initialisation (`0x6E7094A5`). [IBIS research §§1–3][ibis] also finds
request 30 can reach the unit. **Missing:** no start or mechanism request with OFF at power-on, immediate
damage-blink suppression on switching OFF, normal stock startup when enabled. Final op 150 also signals
unavailable if re-enabled after an OFF boot until restart, except on overheat. Check that case explicitly.
The earlier permanent bypass and greyed IS row conflict with this. A broken unit cannot prove working IS.

## Film looks and overlays

**EXACT — ART filters already in P/A/S/M Picture Mode.** See “Using art filters” (p. 16), Live Control
(p. 20), “Processing options” (pp. 45–46), Picture Mode Settings (p. 83) and SCP (p. 91). Setting 169 /
`0x9481` already has 17 choices (`0x6EA15C50`, raw `0x6EA13158`, GUI `0x6EA0E740`). Retain
i-Enhance, Vivid, Natural, Muted, Portrait, Monotone, Custom and the user’s visibility settings.
**Do not add E-P1 Picture Modes 7–12:** raw 7 is i-Enhance. The ten ART values are 100–109, GUI 8–17.

| ART | Original Olympus filter | Stored / still code | 2.7 look, if replacing that slot |
|---|---|---|---|
| 1 | Pop Art | 100 / 70 | LEICA M |
| 2 | Soft Focus | 101 / 69 | PRO-MIST, tuned glow |
| 3 | Pale & Light Color | 102 / 71 | ORANGE & TEAL |
| 4 | Light Tone | 103 / 72 | EVERYTHING |
| 5 | Grainy Film | 104 / 74 | TRI-X 400, grain and monochrome |
| 6 | Pin Hole | 105 / 73 | CINE 800, gentle still vignette |
| 7–10 | Diorama, Cross Process, Gentle Sepia, Dramatic Tone | 106 / 86, 107 / 85, 108 / 91, 109 / 96 | Keep all four stock. |

Order: pp. 16, 45; code bytes `0x6EA15360`; [film research §§2–3][film]. Confirm the name-to-code
mapping for each output path. Reusing 1–6 **displaces six Olympus filters**, including where used in
bracketing; it does not give six extra slots. Portra on Cross Process, Velvia on Pale & Light and Tri-X
on Light Tone belong to older mods. None is an original filter or an extra 2.7 requirement.

| Feature | Stock verdict | Required difference |
|---|---|---|
| Six looks | **MISSING** | Match tone, colour, glow and grain in ART and P/A/S/M. Shared tone records, unmapped matrix/WB stages, Soft Focus weights and colour-axis order make a rename or first-pass table substitution insufficient. |
| Card looks | **MISSING** | Read `LOOKS/ART1.LUT`…`ART6.LUT` at startup; absent/invalid file retains that built-in look. Honour [LUT1][lut] curve, wheel, supported matrix (1), WB (3/6), settings, name and vignette. The older E085 outline omits matrix/WB and does not account for all per-slot settings. No ten-file expansion required. |
| Vignette | **PARTIAL** | Keep the native pin-hole stage, 64-gain table format and hardware map (`0x6E93BBA4`, [film §2.6][film]). Available menu effects vary by filter (p. 16); Shading Comp. corrects lens fall-off (p. 85). Neither selects a look’s table. Apply it to **photos only in all six**, including 2 and 5 (ops 574–576 supersede the old LUT guide). Keep 5 monochrome. Stock 105 forces the stage; sharing its live table as proposed would leak the vignette into ART 6 preview. |
| Smooth preview | **PARTIAL** | ART LV Mode 1 shows the effect; mode 2 removes it on half-press for speed (p. 83). This is not the E-P1 direct Pin Hole preview (ops 62–63). Retain user choices; actual cadence is UNKNOWN. Check Live View Boost and half-press before judging zebra or look colour. |
| Burst guard | **MISSING** as a uniform look rule; per-filter restrictions **UNKNOWN** | One photo per held press with any look in either route (ops 132–137). Leaving stock drive rules wherever bursts work is a difference. Preserve normal sequential/timer use elsewhere (p. 49). ART BKT makes different versions of one exposure (p. 58), not a burst. |
| EXIF name | **MISSING** | [EXIF research §2][exif]: stock `ImageDescription` is `OLYMPUS DIGITAL CAMERA` (`0x6E9F9F72`; IFD0 `0x010E`, ASCII 32 at `0x6E9F7900`). Write the actual built-in/card name in JPEG **and ORF** only for looks. Preserve the maker-note filter and other tags. Copyright Info (p. 87) is unrelated. |
| FILM NAME | **MISSING** | The ART/Picture Mode icon (p. 24) and picker label are not an optional persistent top-left stills name. Show the active name, including card names, beside the mode icon; E-P1 uses capitals and `+` for `&`. Hide outside looks and in movies. |
| BATTERY % | **PARTIAL** source, **MISSING** number | Ready icon (~10 s), low and blinking red, adjustable warning level (pp. 6, 24, 88). `0x6EBC88C3` returns icon indices 1–4 or 0, not percent. Keep the warning; replace the normal icon from power-on when enabled, number in battery-powered live view only. |

Preserve stock ART RAW-only → RAW+JPEG with the effect on the JPEG (p. 16), and RAW Data Edit using
current settings (p. 67). Check which look each **output** used, especially ART BKT and edits: the current
global Picture Mode need not identify every saved variant. Keep the stock user-added pin-hole effect
independent of look tables. Check the still buffer plan, thumbnail and repeated slot changes together.

For battery, use E085’s raw readings, not its icon steps or E-P1 calibration. The [2.7 estimate][pct]
shows the first sample immediately, then the median of three, never rising in one power cycle. The stock
blinking warning takes over. Check every icon path, including menus and playback (normal icon suppressed
there with the option on; no number there). OFF restores stock. **UNKNOWN:** E085 full/low endpoints,
sample timing and effect of Warning Level.

## Evidence still needed, without separate feature flashes

1. **Already demonstrated off-camera:** [E085 emulator §§3–7][emu] ran stock reset through native live
   polling, wait-hook replay, getters and 40 battery icon cases. [Per-body SDK §§3, 6][sdk] reports 75/75
   for the E085 stub, 13 hooked waits and the extended segment copy in RAM. These are not feature or
   screen passes. The stock copy ends at `0x6EA6C974`; the extended copy is not hardware-proven. Keep
   the SDK’s reserved vignette and aspect ranges separate. The BODY string alone is not a self-check:
   stock shares the format across four lines (p. 80; body pointer `0x6F058326`). Final 2.7 needs a
   verified pass/fail/not-run indication (E-P1: 2.7 / 2.? / 2.5) without relabelling accessories.
2. **Settle in stock reads or the emulator first:** button dispatch and menu rules; enabled/disabled
   controls, cursor restoration and crop wrap; JPEG sizes and ORF frame writers; exposure sweep;
   both MF predicates, UI readback and Myset; IBIS startup timing, requests and status; serialiser,
   card fallback, per-shot effect flags, burst rules and synthetic frames for overlay priority. The
   [emulator’s §§5.2–5.7][emu] describe many of these as **specified**, not implemented. Its key/touch
   model and display composition are incomplete; this does not by itself justify a camera probe.
3. **E085 display and storage conflicts:** [overlay research §§2, 6][overlay] and [SDK §6][sdk] distinguish
   the 360×240, 448-byte-pitch AF/face layer from the live image. Keep stock green/orange; yield to AF.
   The lab saw GUI super/state `2/1`; the assumed plain-view list excludes 1 and assumes Image only is
   `0x09`. Verify transitions before relying on either. [Baseline §14.4][base] corrects earlier menu
   assumptions: native table-driven rows exist. Preserve stock settings; new switches start OFF,
   PEAKING LVL defaults NORMAL. Check persistence and the 2.7 exception that FILM NAME, FOCUS METER
   and BATTERY % survive resets and are outside Myset. The proposed storage tail is not proven spare.
4. **Hardware evidence only where the model stops:** use existing stock observations/files first. At
   an already planned camera check, group the remaining physical key/touch mapping, real display
   alignment/ownership, luma format and range, focus response, flicker, AF/eye and metering behaviour,
   battery discharge, stabiliser sound and action, actual ISP colour/vignette and saved JPEG+ORF pairs.
   Verify physical persistence and safe startup of any extended load region on hardware; a lab pass
   cannot establish those. The lab has no sensor picture, real image processing, pack calibration or
   working stabiliser. No separate flash follows from this comparison.

[final]: https://github.com/Ilia/pen-ep-mods/blob/b6c12deac9c9c3dab7fa75f50760c84f022f2f79/docs/releases/e-p1-v2.7.md
[ops]: https://github.com/Ilia/pen-ep-mods/blob/b6c12deac9c9c3dab7fa75f50760c84f022f2f79/builds/e-p1-v27.json
[checks]: https://github.com/Ilia/pen-ep-mods/blob/b6c12deac9c9c3dab7fa75f50760c84f022f2f79/docs/releases/e-p1-v2.7-final-test.md
[ov]: https://github.com/Ilia/pen-ep-mods/blob/b6c12deac9c9c3dab7fa75f50760c84f022f2f79/sdk/features/ov/ov.c
[pct]: https://github.com/Ilia/pen-ep-mods/blob/b6c12deac9c9c3dab7fa75f50760c84f022f2f79/sdk/features/batt/pct.c
[lut]: https://github.com/Ilia/pen-ep-mods/blob/b6c12deac9c9c3dab7fa75f50760c84f022f2f79/docs/look-files.md
[ep2]: https://github.com/Ilia/pen-ep-mods/blob/bdf96ca3e0a55be641e23757530b389c91d70876/docs/releases/e-p2-v2.7-beta1.md
[manual]: https://download.omsystem.com/pages/inst/ep3/manual_ep3_ENU.pdf
[updates]: https://dl01.om-digitalsolutions.net/ww/ud2/ENU/0001/0850/index06a.html
[base]: https://github.com/Ilia/pen-ep-mods/blob/d4b42840d29bacf15ab258420bace4272a6c213b/docs/specs/issue-138-e-p3-baseline-site-map.md
[ibis]: https://github.com/Ilia/pen-ep-mods/blob/d4b42840d29bacf15ab258420bace4272a6c213b/docs/specs/issue-139-e-p3-ibis-follows-is.md
[film]: https://github.com/Ilia/pen-ep-mods/blob/d4b42840d29bacf15ab258420bace4272a6c213b/docs/specs/issue-142-e-p3-film-looks-art.md
[exif]: https://github.com/Ilia/pen-ep-mods/blob/d4b42840d29bacf15ab258420bace4272a6c213b/docs/specs/issue-143-e-p3-film-name-exif.md
[fn]: https://github.com/Ilia/pen-ep-mods/blob/d4b42840d29bacf15ab258420bace4272a6c213b/docs/specs/issue-144-e-p3-fn-film-looks.md
[aspect]: https://github.com/Ilia/pen-ep-mods/blob/d4b42840d29bacf15ab258420bace4272a6c213b/docs/specs/issue-145-e-p3-aspect-ratios.md
[peak]: https://github.com/Ilia/pen-ep-mods/blob/087a2ac6ae98dacbb04d026110ddb8004431e0ea/docs/specs/issue-140-e-p3-focus-peaking.md
[zebra]: https://github.com/Ilia/pen-ep-mods/blob/087a2ac6ae98dacbb04d026110ddb8004431e0ea/docs/specs/issue-141-e-p3-zebra.md
[face]: https://github.com/Ilia/pen-ep-mods/blob/087a2ac6ae98dacbb04d026110ddb8004431e0ea/docs/specs/issue-146-e-p3-face-detect-mf.md
[overlay]: https://github.com/Ilia/pen-ep-mods/blob/087a2ac6ae98dacbb04d026110ddb8004431e0ea/docs/specs/issue-147-e-p3-sdk-port.md
[emu]: https://github.com/Ilia/pen-ep-mods/blob/efcc8a7f2da6740529a5e75d747ba508b235c5e1/docs/specs/issue-175-e-p3-emulator-parity.md
[sdk]: https://github.com/Ilia/pen-ep-mods/blob/29b9d766f68275ded69470438975895742864a41/docs/specs/issue-177-sdk-per-body.md
