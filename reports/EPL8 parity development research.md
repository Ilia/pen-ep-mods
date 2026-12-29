# Three shared checks unlock E-PL8 parity

Start E-PL8 2.7 with three parallel checks: expose **5:4**, trace **Pop Art** from preview to capture, and prove that **clean INFO** can remove an overlay without disturbing stock warnings. These checks establish which setting controls shooting, which look reaches the file and who owns the display. Start battery calibration and no-flash Auto ISO measurements alongside them. **None of the 19 changes has a documented E-PL8 camera pass** in this research. Stock below means E126 1.1 firmware evidence, including isolated emulator runs; the [E-P1 beta](https://github.com/Ilia/pen-ep-mods/releases/tag/e-p1-v2.7-beta1) supplies comparison behaviour only. The order and difficulty are estimates: **medium** means adapting an identified path, **high** means tracing several interacting paths, and **very high** means a new processing path could be necessary.

## One native crop can prove the selector before three wider crops

Follow the rows in order within each workstream. **Changing ratio data alone fails**: an emulator trial produced widths of 672, 784 and 910 on a 448-unit canvas. Correct the height calculation once, then check all 22 size columns, hidden slot uses and stock choices. On camera, compare the mask, autofocus, JPEG and full RAW framing against a fixed grid ([crop experiments](../research_notes/EPL8%20parity%20development%20research/crops.md), [Olympus manual](https://download.omsystem.com/pages/inst/epl8/manual_epl8_ENU.pdf#page=56)).

| Issue | Difficulty | Stock evidence | Inferred next step and unresolved test |
|---|---|---|---|
| [5:4 #191](https://github.com/Ilia/pen-ep-mods/issues/191) | Medium | ID 5 returns 4320×3456 and seven smaller sizes. | Distinguish shooting from editing lists before exposing 5. Verify selection persists and the scaler honours it. |
| [2:1 #190](https://github.com/Ilia/pen-ep-mods/issues/190) | High | ID 6 is 7:6, 4032×3456. | After 5:4, trial the shared geometry change at 4608×2304. Verify encoding and film looks. |
| [21:9 #192](https://github.com/Ilia/pen-ep-mods/issues/192) | High | ID 8 is 7:5, 4608×3288. | Reuse the corrected branch. Test rounding to 4608×1976 and false peaking along mask edges. |
| [XPN #193](https://github.com/Ilia/pen-ep-mods/issues/193) | High | ID 7 is 6:5; ID 9 already serves portrait 3:4. | Preserve 9. Trial 7 at 4608×1704 only after checking other consumers. Verify extreme framing with peaking and looks. |

## Two Fn actions share a release path; Auto ISO needs a stock trial

Trace physical Fn once during the selector work. The two actions need distinct confirmation and cancellation behaviour. Run the exposure trial independently because the manual documents Slow Limit for flash, while its ambient effect comes from an **E-P1 measurement** ([control traces](../research_notes/EPL8%20parity%20development%20research/controls.md), [flash table](https://download.omsystem.com/pages/inst/epl8/manual_epl8_ENU.pdf#page=106), [E-P1 test](../docs/specs/issue-76-min-shutter-auto-iso.md)).

| Issue | Difficulty | Stock evidence | Inferred next step and unresolved test |
|---|---|---|---|
| [Auto ISO minimum shutter #185](https://github.com/Ilia/pen-ep-mods/issues/185) | Medium if shared, high otherwise | Diagnostics separate the flash shutter limit from another shutter threshold. | Vary Slow Limit without flash across focal lengths. Add a menu alias only if exposure follows it; verify range, sync limits and fired flash. |
| [Fn aspect #184](https://github.com/Ilia/pen-ep-mods/issues/184) | Medium | Normal and magnified releases converge; records 270/511/512 list the same five choices. | Identify Fn among 47–49 and the active record with 5:4. Test one native step, wrap and menu/mask/JPEG agreement. |
| [Fn Picture Mode #200](https://github.com/Ilia/pen-ep-mods/issues/200) | High | 52 emulator cases show two colour-tone output families; ID 174 is shutter data. | Once Fn and PASM looks work, trace the native picker. Verify cursor, cancel, saved choice, refreshed names and output in all four modes. |

## Prove the applied look before naming or extending it

The matching Pop Art matrix is a promising starting point, but **none of seven E-P1 tone curves matched** E126 MAIN byte for byte. Establish a per-shot record of the applied recipe and name. PASM and card loading can then proceed independently; EXIF can use that record before the display works ([look experiments](../research_notes/EPL8%20parity%20development%20research/looks.md), [metadata traces](../research_notes/EPL8%20parity%20development%20research/overlays.md)).

| Issue | Difficulty | Stock evidence | Inferred next step and unresolved test |
|---|---|---|---|
| [Six built-in looks #195](https://github.com/Ilia/pen-ep-mods/issues/195) | Very high | Pop Art shares an 18-byte matrix with E-P1. Request copying works in emulation, but three ID sequences differ. | Trace variants through preview and final processing. Guard burst shooting before capture, then compare chart results for all six slots. |
| [PASM looks #197](https://github.com/Ilia/pen-ep-mods/issues/197) | High | Native lookups distinguish six families; some inputs alias. | Check existing Picture Mode access first. Compare all 24 mode/slot pairs with ART, including exposure, quality, decoded RAW size and burst restoration. |
| [Startup LUTs #196](https://github.com/Ilia/pen-ep-mods/issues/196) | High | A media event and file calls exist; a full diagnostic read writes a terminator at byte offset 1024. | After built-ins, verify task, path, binary reads and close errors. Validate each slot before publishing once; test bad files, cardless boot and first-frame timing. |
| [EXIF film name #199](https://github.com/Ilia/pen-ep-mods/issues/199) | High | ImageDescription has a 32-byte ASCII field and three serialisation paths. | Snapshot the applied name at exposure. Verify all paths, paired JPEG/ORF lifetime, rapid slot changes and stock fallback. |
| [Card vignette #198](https://github.com/Ilia/pen-ep-mods/issues/198) | Very high | Pin Hole has an enable bit; a synthetic combined request retained only Soft Focus. | After guarded capture and LUT loading, find adjustable gains or a writable surface after glow/grain and before encoding. Compare off, unity and strong settings across alternating slots and playback. |

## Clean INFO gates overlays, while native peaking can advance independently

**Two stock emulator checks passed**: one changed a controller mask and one cleared colour. Neither established pixel ownership or reversible cleanup. Trace native colour and level together while locating the INFO page and testing erase on transitions. Require LCD evidence, persistent settings, AF/MF and ART transitions, and clean JPEG/ORF files ([fixture](../emulator/check_pen.mjs#L151-L168), [display traces](../research_notes/EPL8%20parity%20development%20research/overlays.md), [focus experiments](../research_notes/EPL8%20parity%20development%20research/focus.md)).

| Issue | Difficulty | Stock evidence | Inferred next step and unresolved test |
|---|---|---|---|
| [Overlay switches and clean INFO #189](https://github.com/Ilia/pen-ep-mods/issues/189) | High | Controller writes work; no private display layer or spare setting is confirmed. | Prove bounded erase before page changes and one persistent, initially off switch. Preserve warnings and native peaking restrictions. |
| [Peaking colours #182](https://github.com/Ilia/pen-ep-mods/issues/182) | High | Two assist paths check 0/1/2; help names white and black. | Trace both checks to displayed pixels. Determine whether extra hues have native encodings or require the overlay layer. |
| [Peaking sensitivity #183](https://github.com/Ilia/pen-ep-mods/issues/183) | High | Diagnostics read PeakingLevel at byte +87. | Find the live writer and range alongside colour. Confirm distinct edge responses on dim and bright charts. |
| [Battery percentage #186](https://github.com/Ilia/pen-ep-mods/issues/186) | High | Channel 4 is sampled; the cached level is quantised. | Calibrate raw readings under load and flash recharge, validate on another discharge, then replace the ordinary icon only when drawing succeeds. |
| [Active film name #188](https://github.com/Ilia/pen-ep-mods/issues/188) | Medium | ART and Picture Mode diagnostics expose fields, not an applied slot map. | Combine clean INFO with the applied recipe. Draw a bounded name copy; test card overrides, language changes and interrupted transitions. |
| [Relative focus meter #187](https://github.com/Ilia/pen-ep-mods/issues/187) | Very high | Diagnostics expose two display addresses and clip geometry. | Prove a clean read-only frame, MF detection, zoom mapping and cadence before adapting the [E-P1 central sample meter](https://github.com/Ilia/pen-ep-mods/blob/e-p1-v2.7-beta1/sdk/features/meter/meter.c). Check crop borders. |
| [Striped zebra #194](https://github.com/Ilia/pen-ep-mods/issues/194) | High native, very high software | Highlight thresholds accept 192–255; two paths call the same highlight functions. | Probe native stripes early. If absent, reuse the meter’s frame and overlay layer; verify stripe alignment and clipping thresholds. E-P1 fills cells instead. |

## Conclusion

Use the first camera session to decide which changes can stay native. If Slow Limit already controls ambient exposure or PASM already exposes the six families, the corresponding work shrinks to access and verification. If the display cannot supply a clean frame, defer software zebra and the meter together while continuing native peaking and capture work.
