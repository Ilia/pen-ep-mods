# RAW Data Edit as a colour reference on four PEN bodies

[Issue #244](https://github.com/Ilia/pen-ep-mods/issues/244) · P0 · Research, 30 December 2026. No new build or camera result.

**Decision to make:** can a JPEG developed in playback substitute for a fresh capture when measuring a custom look? Decide separately for each body, build, slot, variant and source (built-in or SD). A menu selection, changed file name or matching description does not answer this.

## First host build: file integrity and patch comparison

From `camera/colour` run `uv run --no-project --python 3.12 --with numpy --with pillow --with scikit-image --with pytest python -m pytest -q test_raw_edit.py`. Requires the chart reader from #245.

Call `raw_edit.originals(orf, jpeg)` with the original paths before playback and after every save. Retain the two SHA-256 digests in order. Use the same accepted source and registered sRGB D65 patches for the sequence below. Pass the before/after fingerprints, direct A and B patch dictionaries, the three edit dictionaries in A/B/A order and the independently frozen ΔE00 repeat limit to `raw_edit.compare_edits`.

The routine rejects a changed original and invalid or mismatched samples. It reports the maximum error for each direct/edit pair and between the A repeats. A separation no greater than twice the error limit is inconclusive. A result within tolerance applies to these patches only; it does not verify metadata, source selection, camera settings or the playback path. Those checks and all four physical trials remain open.

## JPEG metadata gate

Before comparing patches, call `raw_edit.inspect_series(model, direct_a,
direct_b, first_a, edit_b, last_a)` with the expected EXIF model and five
distinct local `Path` objects. The reader decodes each main JPEG and checks
Olympus make, exact model, RGB pixels, EXIF sRGB and manual WB mode. It
requires matching stored dimensions, orientation, ISO, exposure time and
aperture. Unknown values stop the comparison. A changed output path alone
does not prove that development ran.

The report contains only the expected model, shared controls and SHA-256
per role. Keep it private with the source fingerprints. Match the measured
JPEG digests to the report. These checks cannot determine actual WB gains,
the active file or variant, or whether the JPEG came from the intended RAW.
Check those independently. This gate does not qualify a route by itself.

Expected settings changes: none. The archived E085 stock report
`d18369e762f83074821cfe71d6e34902409a37e8a65479205d6be2110e213b8c` gave
`[]` for `python3 -I camera/pen_camera.py snapshot e-p3 REPORT` on `efc5a6a`
and the metadata branch followed by `python3 -I camera/pen_camera.py check BEFORE AFTER`.
Host reader only; playback, capture, restart and recovery remain unobserved.

## Evidence and test order

Use the existing [E-P1 procedure](issue-105-raw-redevelopment.md) for that body. It identifies the shared context builder, but the actual playback path needs testing. Start the other bodies with an ordinary RAW from the same camera. Synthetic ORFs belong to #245 and are not a prerequisite.

| Body | Evidence | First comparison and particular risk |
|---|---|---|
| E-P2 E070 | [Beta film spec, V9](https://github.com/Ilia/pen-ep-mods/blob/eb807b7ae2b43fda403ffa74c569662c9f95abe3/docs/specs/issue-131-e-p2-film-looks.md) lists vignette redevelopment as a test. | Use a plain colour slot before a vignette look. Record save completion, playback and progress display separately. A black screen during saving is already tracked in #137. |
| E-P3 E085 | [SD record tests](https://github.com/Ilia/pen-ep-mods/blob/89776dfb31513f498d7e9184edba33d6140c065d/docs/specs/issue-202-e-p3-sd-looks.md) compared 768 records. Both edit callers retained source data while the still caller used the selected bank. | Compare ART 1 matrix and ART 3 gains separately. Change the **file in the same slot** between recording and development. This distinguishes stale source tables from current settings. Repeat with a later slot on the ten-slot build. |
| E-P5 E108 | [Description tests](https://github.com/Ilia/pen-ep-mods/blob/06f7ba8908b91ff85e997a0575091fb0a2b32682/docs/specs/issue-154-e-p5-film-name-exif.md) cover 18 edit selections. The fixture stops after variant storage, before playback and rendering. | Compare direct Picture Mode and Custom where supported. Confirm the particular image actually contains looks. A label diagnostic does not qualify. Test SD only once #205 has a tested loader. |
| E-PL8 E126 | [Fourteen-slot results](issue-209-epl8.md) show that ART 13 I and II can have different sources. | Test a first variant with a file, another variant of the same family without one, then the first again. Record Filter Type, Add Effects and Partial Color hue wherever relevant. |

## Controlled run

1. Record the body, firmware spec and image digest, language, lens, fixed light, manual exposure, ISO, fixed WB, aspect, JPEG size/quality, colour space, gradation and noise settings. Use a tripod and a chart with neutral steps, colour and detail. Keep RAW+JPEG originals privately and hash them before opening playback.
2. Establish a stock or accepted-build Natural control. Photograph the chart three times. Redevelop one source three times with the current settings option if available. Record actual menu text. If absent, record the available modes and stop that route. Do not treat an embedded preview as a developed JPEG.
3. Choose A (neutral file) and B (same slot, clearly different monotone luminance curve). Where files are unsupported, use two distinct built-ins and label the evidence accordingly. For each, obtain a matching direct RAW+JPEG and redevelop its own RAW before changing anything.
4. Redevelop **one unchanged source** A → B → A. For SD changes restart normally and verify the active file by digest and effect. Repeat with a RAW originally shot in B. Test the same scene with no file. A changed source description must not dominate the current selection.
5. Cancel once before confirmation: no extra output or persistent change. Complete a save, check playback, return to live view, restart and repeat A. Record elapsed time, file count, dimensions, decode success, EXIF, MakerNote selections and hashes of every previous source and JPEG. Stop on corruption, a failed save or inability to return to playback.

## Acceptance and handoff

Register common patch interiors, exclude clipped patches by a rule fixed before the trial and record exclusions. Compare direct versus edit for matching sources, A versus B, and both A results. Freeze a repeatability envelope from the independent control runs before examining the candidate. Require separable A/B changes in the intended patches and both A results within that envelope. Report ΔE00 by group and residual spatial differences. If the controls cannot separate A and B, the test is inconclusive.

Record one row per route with inputs, output hashes, patches, menu path, settings differences and verdict: **capture-equivalent**, **different processing**, **unavailable**, or **unobserved**. A changed output alone does not establish equivalence. Only verified routes may substitute for capture in #245 and #246. Otherwise retain paired captures. Do not infer live-view parity.

Follow [settings checks](issue-212-pen-camera.md) before staging or merging any follow-up. Compare identical actions on baseline and candidate at boot, selection, cancel, successful save and restart. Picture Mode IDs are 175/169/111/111 respectively; predeclare complete expected rows and any variant changes. Edit alone must not change saved settings. Use actual bank/getter assertions where full reports are unavailable and name the coverage gap. Keep startup, image and recovery checks. A failed route needs a separate diagnosis before a build is proposed.
