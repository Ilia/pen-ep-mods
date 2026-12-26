# PEN E-PL8 view: stock software and development candidates

[Project view](https://github.com/users/Ilia/projects/5/views/10). Numbers are draft ranks, not issue numbers.
Keep the target on the card: only 04–07 target E-PL8 1.1. The other 34 use it as a reference for E-P5 1.8.
Ready means a scoped first change and acceptance check, not confirmation that the feature can ship.
Check the stock menu and button list before implementing anything. If the behaviour already exists,
record the steps instead. A shared string does not establish a reachable command, and missing text does not exclude one.

## Reproduce the baseline

From the repository root, with the om-emu submodule present:

```sh
python3 -I tools/fetch.py e-pl8 e-p5
python3 -I tools/oe.py unpack firmware/OLY_E_126_1100_0000_0000.BIN
python3 -I tools/oe.py unpack firmware/OLY_E_108_1800_0000_0000.BIN
node emulator/check_pen.mjs 126 < build/OLY_E_126_1100_0000_0000/b0.bin
node emulator/check_pen.mjs 108 < build/OLY_E_108_1800_0000_0000/b0.bin
```

E126 MAIN is 18,874,304 bytes at runtime base `0x7d971020`. The reference to
`setPeakingInfo() nop COLOR_NONE` at `0x7e10afb9` leads to entry `0x7e10afa3`.
The controller pointer is at object +632. With colour 1 and mask 2, operation 1
sets the mask to 0x12 and operation 2 independently clears the colour. Both return 1.
These are real guest writes to a synthetic object. This is a routine emulator,
not a booted GUI, a sensor simulation or a test of any feature below.

For each row search decoded b1 for the UTF-16LE phrase, ignoring ASCII case;
`MAIN:` denotes ASCII in b0. The drafts record the first file offsets on both bodies.
Compare [E-PL8 menu directory](https://download.omsystem.com/pages/inst/epl8/manual_epl8_ENU.pdf#page=138)
and [E-P5 menu directory](https://download.omsystem.com/pages/inst/ep5/manual_ep5_ENU.pdf#page=126).

## Candidate versions

Use body-specific versions, independent of the stock version. E-PL8 2.7 is the first
shortcut trial; 2.8 covers power policy after wake and storage tests. E-P5 2.8 is
the existing baseline milestone. Consider 2.9 for controls, 3.0 for shooting and
sharing, 3.1 for effects, 3.2 for collages. Hold pipeline work for feasibility tests
before scheduling it. These are proposals, not assigned milestones. Require a
camera pass for release; use a patch version for corrections within a release.

Rank | Size | Candidate | Search lead | Development spec and first check
---|---|---|---|---
01 | S | 2.9 | AF Area Pointer | Trace the AF confirmation overlay separately from AF target selection. Suppress only the confirmation rectangle; compare focus lock and face priority with both settings.
02 | S | 2.9 | field preview is maintained even | Latch the existing aperture preview command on a press edge. Release on mode change, playback or sleep. Check repeated key events do not toggle twice.
03 | S | 2.9 | Touch Screen Settings | Route a long press to the existing touch enable setting. Keep the physical unlock path available and preserve the short press action.
04 | M | 2.8 | Auto Power Off | Both bodies carry this label and CameraCommon::setSleepTimer. Separate the post-sleep shutdown timer from sleep itself. Test wake, USB and pending card writes before exposing timeout choices.
05 | S | 2.7 | AE BKT | Start with the general BKT command on E-PL8 p. 99. Select the saved AE sequence without changing the other bracket presets. Check single and continuous drive, then toggle off.
06 | S | 2.7 | ART BKT | Reuse the shortcut dispatch from 05, selecting the saved filter mask. Verify output count and RAW retention with two filters, and reject an empty mask.
07 | M | 2.7 | HDR BKT | Trace the HDR command and restrict recall to bracket-only presets. Test 3F 2 EV and 5F 3 EV, with no HDR1 or HDR2 merge, then restore the previous drive mode.
08 | S | 2.9 | Close Up Mode | Separate playback zoom from LV Close Up. Compare the first magnification step and focus centre on portrait and landscape images, then restore the index position.
09 | S | 3.0 | e-Portrait | Invoke the existing portrait processing mode from a touch action. Gate on the portrait panel in 16 and restore the previous picture mode after leaving it.
10 | S | 3.0 | Self-Timer | Bind the existing custom timer to the panel in 16. Honour the saved interval and frame count; cancelling mid-series must stop the remaining shots.
11 | M | 3.0 | Electronic Zoom | Trace power zoom capability and the existing remote zoom action. Map press and release to motion and stop. Restore directional navigation on menu entry or lens removal.
12 | M | 3.0 | Electronic Zoom Speed | Build on 11. Check which speed commands the lens accepts. Store separate still and movie preferences and fall back to normal speed for unsupported lenses.
13 | M | 2.9 | Bracketing | Extend the E-P5 direct bracket actions with hold-and-turn selection. A detent must consume the dial event without changing exposure. Preserve tap behaviour.
14 | M | 3.0 | Share Order | Feed index multi-selection into existing share marking. Check the 200-frame limit, RAW and Motion JPEG exclusions, cancellation and persistence after reconnecting.
15 | L | Hold | compensation | Locate the metering request independently of the displayed EV range. Compare EXIF and measured brightness at ±3, ±4 and ±5 in P/A/S. Keep movie and display limits at ±3. Stop if the exposure service clamps.
16 | M | 3.0 | MAIN:CHECK_IS_NOT_MOVIE_SELFIE | Use a manually invoked panel rather than depending on screen position. Prove touch coordinates, delayed shutter, compensation and exit before adding 09 and 10. Gate clip controls on 29.
17 | L | 3.1 | Blur Effect: Left and Right | Check whether a directional blur stage exists beyond background blur. Try horizontal and vertical masks on a resolution chart; compare preview, JPEG and unaffected RAW.
18 | L | 3.1 | Shade Effect: Left and Right | Check for a spatial gain stage rather than a global tone curve. Use a flat field to compare both orientations and verify centre brightness and edge falloff.
19 | L | 3.1 | Vintage | Start from the E108 ART page and chroma tests. Identify three distinct tone and colour profiles. Check the selector, thumbnail, JPEG and RAW metadata for each; a renamed preset is insufficient.
20 | L | Hold | Volume Limiter | Establish that the audio path exposes gain control during recording. Compare peak clipping and recovery on a stepped signal, with wind reduction both ways. Reject a static gain cut as a substitute.
21 | L | 3.2 | MAIN:Photo Story | Trace the existing collage capture loop and add timed frame advancement. Compare frame order, cancellation and final composition without affecting Standard.
22 | L | 3.2 | Zoom In/Out | Compare source crops and frame geometry against a reference grid. Determine whether the effect uses a crop or lens changes before extending the collage renderer.
23 | L | 3.2 | Layout | Map the Standard layout descriptor and test one alternative frame geometry. Verify hit testing, retake and final JPEG positions before adding per-frame settings.
24 | L | 3.2 | Picture Mode | Depends on 23. Snapshot the picture mode for each slot. Retaking one slot must not reprocess other slots or change the global mode after exit.
25 | L | 3.2 | Works in Progress | Persist a draft only on explicit save. Reopen after restart, check missing sources and card-full handling, and preserve the last valid draft if a save is interrupted.
26 | L | 3.1 | Partial Color | E126 MAIN also contains disp_set_part_color_param. Prove a selective hue stage with fixed colours and three variants before building 27. Compare retained hue and neutral background.
27 | M | 3.1 | MAIN:disp_set_part_color_param | Depends on 26. Map dial and touch position to the hue parameter. Test wraparound, cancellation and matching preview and saved output.
28 | XL | Hold | MAIN:isPanning_status | Distinguish stabiliser panning detection from automatic exposure. Log motion and selected shutter speeds for static, slow and fast pans. Require a usable motion signal before changing shutter policy.
29 | L | Hold | Clip Recording Time | Check that movie start and stop can close short files reliably. Record back-to-back segments, verify durations and audio sync, and handle early stop and a full card.
30 | M | Hold | See all My Clips | Depends on 29. Index clips by collection without changing source files. Test paging, deleted clips and return to the same thumbnail after playback.
31 | XL | Hold | Movie+Photo Mode | Separate extracting a video frame from pausing for a full still. Measure frame gaps and audio timestamps in both modes. Check the Motion JPEG restriction before enabling either path.
32 | XL | Hold | Play My Clips | Depends on 29 and 30. Build a non-destructive ordered list and preview two consecutive segments. Check transitions, mismatched formats and missing sources before export.
33 | M | Hold | Move a clip within a My Clips folder. | Depends on 32. Reorder list entries without renaming sources. Check first-to-last, cancellation, reopening and duplicate entries.
34 | L | Hold | Add to My Clips | Depends on 32. Convert a still into a timed segment. Check orientation, crop, duration and sound continuity at both boundaries.
35 | XL | Hold | Export My Clips | Depends on 32. Establish encoder and audio synchronisation support. Validate Full HD playback externally, 15-minute and 4 GB limits, and cleanup after interruption without losing originals.
36 | XL | Hold | MAIN:CHECK_IS_NOT_HDR1_HDR2 | E108 carries HDR1 text despite only documenting brackets. Trace merge eligibility separately from exposure sequencing. Prove four-frame alignment and tone mapping on moving and static subjects before exposing two strengths.
37 | XL | Hold | Composite Settings | Distinguish Live Time from a persistent bright-pixel accumulator. Compare a fixed background and moving light over repeated exposures. Bound memory and test cancellation, dark frames and final save.
38 | XL | Hold | Hand-Held Starlight | Both bodies contain the label and api_rec_Get_Night_Shot_Combine_Progress. Trace the scene selector before assuming a new pipeline is needed. Test alignment, ghosting and noise against a single handheld exposure.
