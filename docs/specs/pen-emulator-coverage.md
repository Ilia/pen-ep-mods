# PEN emulator checks: evidence by body

Green means the named check ran and passed. Yellow means the firmware ran through a
verified part of the check; the limits are below. Red means missing, untested or failed.
These results describe the emulator, not camera approval.

| Check | E-P1 | E-P2 | E-P3 | E-P5 | E-PL8 |
|---|---|---|---|---|---|
| Reset to application | Green | Green | Green | Green | Yellow |
| Live-view polling and display updates | Green | Green | Green | Green | Yellow |
| Menu navigation | Yellow | Yellow | Green | Green | Green |
| Rendered menu pixels | Yellow | Yellow | Green | Yellow | Green |
| Button replay | Yellow | Yellow | Yellow | Yellow | Yellow |
| Focus peaking | Yellow | Yellow | Yellow | Yellow | Yellow |
| Aspect ratios | Yellow | Yellow | Yellow | Yellow | Yellow |
| Film looks | Yellow | Yellow | Yellow | Yellow | Yellow |
| EXIF | Yellow | Yellow | Yellow | Yellow | Yellow |
| Combined 2.7 regression | Green | Yellow | Green | Red | Red |

## What the checks cover

- **E-P1** — `board/49`, `emulator/check_e068.mjs`, 13 checks on the 2.7 candidate.
  The strict start reaches live polling. The menu run starts separately with an assisted
  Fn selection. Tests run the overlay code on supplied frames, step eight aspect choices,
  check the crop mask and exercise the serializer and valid and invalid virtual look
  files. This does not verify a continuous session from power-on to a saved photo.
- **E-P2** — `board/ep2-27`, `emulator/check_e070_live.mjs`, 173 checks on 2.7 beta 1,
  plus 23 vignette checks. Live Control uses the guest's key and drawing paths. Its
  pixel comparison infers whether extra choices exist from the output itself. This can
  accept an entirely stock strip even when extra entries are required. The English
  EXIF check exercises the serializer. The blackout during a vignette save remains
  unmodelled.
- **E-P3** — [interactive session](issue-180-e-p3-interactive-emulator.md) and
  [parity checks](issue-175-e-p3-emulator-parity.md) on 1.6. The real menu and
  shooting overlays run over substitute video. The scanner receives switch samples.
  [BODY 1.W](issue-145-e-p3-aspect-ratios.md#body-1w) refreshed the icon after
  Fn changes and kept both button assignments, Muted and 5:4 through a
  flash-only reboot. Physical positions are unverified. The [1.Z shooting aids](issue-140-e-p3-focus-peaking.md)
  passed 12/12 packed replays, 10/10 boot and updater checks and 77/77
  live checks at `39d1b3a`. Synthetic video produced magenta zebra in S-AF, MF
  and C-AF, red peaking only in MF and no marks in clean INFO. The linked
  hooks also passed all nine crop masks and yielded to native AF. Both
  marks buffers reached the LCD after High was selected in Custom Menu.
  Both MakerNote writers ran with five stock and
  nine research choices. The extended replay saved all nine sets of EXIF dimensions
  in one boot, preserving the four extra codes across Live Control entry and exit.
  The nine-choice strip matched the selected RGB pages in both directions
  and after reopening in virtual flash. A stale invalid-frame flag blocked
  the third restart in the first BODY 1.W replay. With a fresh response
  per frame, the packed image passed all nine captures and reopened
  Image Aspect on the first MENU press after each one.
  Stock completed six consecutive exposures. [BODY 1.E](issue-143-e-p3-film-name-exif.md)
  wrote seven film names and two stock descriptions to nine virtual-card JPEGs.
  The installed hook passed 28 whole-TIFF comparisons across two core IDs.
  [BODY 1.L](issue-142-e-p3-film-looks-art.md) passed the decoded MAIN checks
  for still and live film tables. All 375 other luminance selections matched stock.
  Its packed replay matched ten inspected English ART screens and nine virtual-card
  descriptions. With the corrected frame model it also passed all nine
  captures, committed IS, 10/10 boot and updater and 77/77 live checks.
  Separate stock and 1.L runs selected sequential and single Drive in all ten
  ART slots and Natural. The displayed buffer changed every one, four or six
  ticks depending on the effect. Neither run measured burst capture.
  Packed BODY 1.C also passed the six replays, boot, updater and live checks,
  with 156 WB, 768 matrix and 512 blend cases and the native CMIO shot record.
  The still dispatcher accepted mode 101 or an explicit Soft Focus request;
  the modified blend applies only to mode 101 on that path.
  A later six-slot sequential replay saved 32 files on stock and 33 on
  1.C. Each exposure had a matching file and earlier files stayed identical.
  [BODY 1.V](issue-203-e-p3-vignette.md) passed the same six packed replays,
  boot, updater and live checks. Native vignette processing produced the
  reference 128×96 maps for stock and CINE 800, accepted separate gain
  tables in six slots and passed 24 bracketing cases. A separate sequential
  replay on 1.V matched stock: 32 files and the same pause/resume counts.
  [BODY 1.O](issue-147-e-p3-sdk-port.md#15-body-1o-film-name-and-af-priority)
  matched the final LCD rasters for seven built-in and six SD labels.
  A native AF box displaced the label with 832 green pixels; clearing the
  box restored the label. All eight packed replays, 10 boot and updater
  checks and 77 live checks passed.
  [BODY 1.M](issue-147-e-p3-sdk-port.md#17-body-1m-relative-focus-meter)
  passed nine packed replays, 10 boot and updater checks and 77 live checks.
  Selecting MF in Live Control displayed a relative contrast bar and four
  corners on the LCD. The input was a synthetic chart, not a lens.
  The virtual flash probe and [packed 1.B](issue-147-e-p3-sdk-port.md#19-body-1b-packed-custom-menu-and-battery-percentage)
  retained six new Custom Menu settings and stock MF Assist after a
  restart from flash alone. Film name and meter shared the LCD. Simulated
  battery readings 745 and 649 displayed 100% and 50% through INFO and
  MENU; 512 stopped startup as on stock. Physical calibration is open.
  Packed 1.B passed all 11 replays, 10/10 boot and updater checks and
  77/77 live checks. Its sequential replay saved 48 matching files across
  ten bursts, including both ART 6 release paths. Peaking and zebra are
  settings only in 1.B.
  These checks do not measure colour fidelity, encode pixels or exercise ORF output.
  PLAY distinguishes no images from an unreadable image. A host-supplied JPEG scan
  reached the playback metadata screens, with grey video.
  [BODY 1.T](issue-202-e-p3-sd-looks.md) loaded six custom looks from the
  virtual card and saved six named photos without altering stored settings.
  On a flash-only restart, a truncated ART 6 file restored CINE 800. The
  packed image passed seven replays, 10/10 boot and updater checks and
  77/77 live checks. **Expanded sequential replay:** stock, 1.S, 1.T and
  1.M each saved 48 matching files in ten bursts. All four passed both
  ART 6 release paths. At 850 ms only stock still saw HALF held at the
  decision. Each run completed the native review and returned to shooting.
  The [P1 probe](issue-138-e-p3-baseline-site-map.md#8-new-build-spec-probe-tests)
  verified all 79,500 extended bytes at reset and live view, then reached
  the BODY 1.P draw. It passed 10/10 boot and updater checks and 77/77
  live checks. The physical extended reset copy still needs verification.
  The [combined 2.7 image](issue-201-e-p3-min-shutter.md#combined-image-checks)
  at `eed3722` passed the Fn replay but failed three MF checks: no
  peaking or zebra, no standalone meter and no meter alongside the film
  label. The replacement uses the native video-driven frame task. It
  passed 16/16 named packed replays, including moving marks after an MF
  restart from flash alone, 10/10 boot and updater checks and 77/77 live
  checks. Ten bursts produced 48 matching files. The independent pack and
  local staging copy matched. A separate default-button replay checked
  the M-mode exposure and full LCD at four timings after correcting
  stale sensor statistics. The first expanded run caught an obsolete
  stock MIN SHUTTER expectation. Disabling the refresh reproduced
  the old 1/15 s exposure. With fresh readings stock and candidate
  saved 10/20 s on all four P/A shots. The updated regression passed
  17/17 replays, 48 matching files, 10/10 boot and updater checks and
  77/77 live checks. Some private FocusInfo bytes differ from stock.
  A [write trace](issue-201-e-p3-min-shutter.md) found a previous shot's
  callback in reused memory. Both images copied a test marker from
  the same field into the JPEG in separate diagnostic runs.
  That 17-replay result was superseded. The later E-P3 image on
  `board/201` corrected stale SD colour data and bracket names, but
  its first packed run failed the metering count and default Fn LCD
  comparisons. After checking those timings against stock, the
  [ordered boot comparison](https://github.com/Ilia/pen-ep-mods/blob/e5175c4/docs/specs/issue-175-e-p3-emulator-parity.md#cold-boot-comparison-2026-12-28)
  caught inconsistent card and switch inputs. With those corrected,
  `15818364…` passed all 21 replays, 48 files in ten bursts, 10/10
  boot and updater checks and 77/77 live checks in one run.
  Physical boot and Fn behaviour remain unverified.
  **Separate failure:** archived
  BODY 1.10 fails the strict Y curve check for modes 71, 80, 73 and 82.
- **E-P5** — [stock 1.8 interactive tests](issue-181-e-p5-emulator-parity.md#stock-shooting-screen-and-controls)
  reached the shooting screen on fast and ordinary reset, with
  201 and 192 MOV wakes and 356 and 365 combined DISPLAY commits.
  Both rotated three video buffers. A missing lens reply produced video
  alone and failed startup. MENU, INFO, arrows and OK reached the
  application. The inspected panels and a flash-only restart confirmed
  the switch from 4:3 to 16:9. Background pictures, touch and physical
  controls are unverified. After modelling the lens sync completion,
  returning from both menus restored the shooting panel, MOV wakes
  and rotating video buffers. [Two six-shot replays](issue-181-e-p5-emulator-parity.md#recording-and-the-return-from-review)
  saved files on FAT16 and preserved every earlier file. One kept 4:3;
  the other matched live origins, both review areas, JPEG dimensions
  and saved EXIF through all five native aspects and back to 4:3.
  The lab supplies synthetic statistics and no JPEG pixel encoder.
  The [routine tests](issue-166-pen-emulator-gates.md) also replay press,
  hold and release for eight ladder keys and OK up to the event emitter.
  The guest initialises the stock description and serialises two TIFF
  buffers which differ only in tag `0x010E`'s payload.
  The firmware builds 19 ART page selections, chooses two chroma tables and
  dispatches two peaking operations. The page check stops before rendering, and
  selections come from a fixture rather than key presses. On decoded stock MAIN,
  `live-window.mjs` runs the dimension lookup and both origin writers for nine
  table entries. `review-area.mjs` runs both immediate-review scalers, including
  portrait 3:4, fallback IDs 0 and 10 and the primary mode override. Five damaged
  controls failed at the intended path. These are routine checks with supplied
  settings and display dimensions. They do not establish that the extra entries
  are selectable or that the camera renders the right frame.
  The separate [BODY 1.C replay](issue-156-e-p5-aspects.md#body-1c-full-frame-crop-dispatch)
  passed nine tests. MENU, Live Control, the shooting badge and a flash-only
  restart agreed. All nine choices and wrap produced the expected live
  origins, review areas, JPEG dimensions and cropped MakerNotes. Both
  full-frame writers now centre 2:1 and 65:24, which failed in BODY 1.B.
  The first live origin after a flash-only restart was `(0,122)` for
  65:24 before video on both startup paths. This checks the crop
  calculation, not sensor pixels. Playback and SCP remain unverified.
  The [1.K film build](issue-153-e-p5-film-looks.md) passed 17 checks
  including six English labels, all six tone curves, preview buffer
  rotation and both Drive speeds. Three key sequences on that build
  also committed single drive, saved one PRO-MIST shot each and resumed
  moving video. The [1.E description build](issue-154-e-p5-film-name-exif.md)
  and stock saved nine JPEGs each. Only the six intended slots on 1.E
  received film names. Both also saved one Natural ORF and eight
  ORF/JPEG pairs. The ORFs cleared the first ART pair but preserved
  the full effect. The [1.L stills integration](issue-181-e-p5-emulator-parity.md#stills-integration-body-1l)
  restored 65:24 and ART 5 on both startup paths. The first ORF and
  JPEG had matching film names and different, correct crop frames.
  The lab models RAW strip lengths, not compression. The combined 2.7
  row needs the complete feature set in a single image.
- **E-PL8** — local `emulator/epl8/boot.test.mjs` and E126 cases in
  `emulator/check_pen.test.mjs` on 1.1. The three processors start, but the lab
  supplies two sensor replies and grey video. Five frames cover MENU, DOWN, OK and
  return. Events enter at the UI routine. Separate fixtures check peaking dispatch,
  nine crop IDs, tone lookup and EXIF serialization. The original combined
  crop trial failed 320×240 framing for IDs 6, 7 and 8. The pinned
  display trials 3 and 4 (`docs/releases/e-pl8-v27-crops-test.md` on local main at `7a5d002`)
  both passed the strict framing check. Trial 3 corrected live framing
  but both immediate review calculations still returned 576×480 for XPN.
  In trial 4 both returned 640×236. The camera confirmed the preview
  correction, without a list of every ratio tested. The emulator supplies
  the display aspect and settings and does not complete an exposure.
  [Integration 5 and 6](https://github.com/Ilia/pen-ep-mods/blob/068b4d1/docs/specs/issue-207-epl8.md)
  failed to start on camera. Both recovered with stock 1.1. The lab did
  not reproduce the resets and does not model watchdog expiry. **Do not
  flash either build.** These tests are in the main checkout.

The combined regression row requires an actual 2.7 candidate. Passing an older
image or individual feature probes cannot clear that row.
