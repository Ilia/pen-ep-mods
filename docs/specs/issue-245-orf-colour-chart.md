# Reproducible ORF charts and JPEG patch measurements

[Issue #245](https://github.com/Ilia/pen-ep-mods/issues/245) · P0 · Host tooling specification, 30 December 2026. No firmware build. No synthetic ORF has been accepted on these cameras as part of this study.

**Deliverable:** an offline generator, independent validator and JPEG reader. Start with E068, then qualify E070, E085, E108 and E126 separately. A successful decoder round trip qualifies only the fixture. Camera use requires #105 or #244 and a physical comparison with a direct capture.

## First host build: sensor samples and registered patches

From `camera/colour` run:

```sh
uv run --no-project --python 3.12 --with numpy --with pillow --with scikit-image --with pytest python -m pytest -q test_chart.py test_probes.py
```

`probes.targets(64, 4064)` gives a deterministic 16 × 16 grid of absolute 12-bit test codes. The first four rows are grey, red, green and blue ramps. Pass `sky=True` to replace the remaining rows with a blue field while keeping those same patches. `chart.mosaic(grid, "RGGB", 32)` expands each patch to 32 × 32 samples. The phase and levels here are fixture inputs, **not** measured E-P1 settings.

`chart.sample(path, {"patch-id": (x, y, side)})` reads a registered, axis-aligned RGB JPEG using stored pixel coordinates, not EXIF display orientation. Supply integer bounds and a side divisible by four. `chart.errors(reference, reading)` compares corresponding sRGB patch medians by ID. Convert inputs to sRGB D65 first. This initial API expects trusted, pre-registered measurements, not arbitrary external reports.

Tests cover all four Bayer phases, odd pitch, non-square layouts, black/white limits, JPEG interiors, clipping bounds, mismatched IDs and known ΔE00 values. Do not put the bare mosaic on a card.

## Reference strip round trip, 31 December 2026

`orf_strip.assemble` requires a reviewed donor digest and two verified TIFF entry positions.
It accepts one final little-endian strip, preserves its seven-byte prefix and replaces the byte count.
`verify` decodes the completed ORF with LibRaw and checks every sample against the intended mosaic.
Run from `camera/colour` with the local EPM2Mod checkout at `1a491e2a341a667bee605d041252389e422f36c3`:

```sh
EPM2MOD=/path/to/EPM2Mod uv run --no-project --python 3.12 --with rawpy --with numpy --with numba --with scikit-image --with opencv-python-headless --with pillow --with pytest python -B -m pytest -q test_reference_orf.py test_orf_strip.py
```

On Apple silicon use native `cpython-3.12-macos-aarch64-none` for the Numba wheels.
With rawpy 0.28.0, Numba 0.68.1 and NumPy 2.5.5, both E-PM2 reference charts
matched all 16,110,080 samples. No image was saved or sent to a camera.

| Fixture | Bytes | SHA-256 |
|---|---:|---|
| A, both runs | 13,584,444 | `07a7c5958850539ef4527c8db60caab99f7490702a7ccf34ba6be4285ed35adb` |
| B, blue field | 13,583,583 | `002a171eba3b542cc8c34621cc18a75bc0d62510ec776f629b2ce56b65a0bc48` |

The test uses the reference project's encoder and original file. Its tag positions and levels are
fixture-specific. Verify the E-P1 donor layout separately before encoding. Physical playback, chart
acceptance and the full interchange report remain open.

## Inspect the private donor before choosing a chart

From `camera/colour`:

```sh
uv run --no-project --python 3.12 --with rawpy python -c 'import json,sys; from pathlib import Path; from donor import inspect_donor; print(json.dumps(inspect_donor(Path(sys.argv[1]).read_bytes(), sys.argv[2])))' /private/source.ORF E-P1
```

`inspect_donor` reads a single unchained IIRO directory and requires one
final strip. It checks the Olympus make, explicit model, declared dimensions
against the decoded mosaic and the 12-bit range. It reports the directory
and strip entry positions, byte extent, declared bits and compression,
LibRaw version, phase, black codes in Bayer order, white code, visible
rectangle and crop (left, top, width, height). Keep the hash and report
private. Review the origin, masked borders, codec and metadata references
before using `assemble`. A successful read alone cannot establish packing,
the seven-byte prefix or acceptance by the camera.

The pinned E-PM2 donor reports TIFF bits 16 and compression 1, yet LibRaw
0.22.2 decodes RGGB with four black codes of 255 and white 4095. Its visible
rectangle is `[0,0,4640,3472]`, crop `[8,8,4608,3456]`. The reader found
offset/count entries 106/154 and a 12,174,324-byte strip at 1,458,176.
These values are fixture observations only. The E-P1 pair is still needed.

Expected settings changes: none. With the donor reader the archived E085
report again gave `[]` against `efc5a6a` using the snapshot/check commands
below. This only checks the host reader. No camera, boot or save was involved.

## Bracket and registered reader, 31 December 2026

`targets(black, white, sky=False, ev=0)` accepts −2 through +2 whole stops.
Each stop doubles the signal above black, clips at white and rounds only once.
Leave `ev` at zero for the reference test above. These are sensor-domain
probes, not predictions of the JPEG brightness.

`registration.measure(path, chart_id, observed_id, manifest, markers)` expects
encoded sRGB JPEG pixels, an expected and observed chart ID, a frozen mapping
of patch IDs to `(group, split)` and observed markers keyed by those IDs.
Use stored pixel coordinates after crop. For each patch supply four corners
clockwise from the **chart's** top left, plus an independent observed centre.
This step requires labelled points. It does not locate or decode markers.

The reader maps the central half of each patch with bilinear interpolation
and rasterises it without resampling the JPEG. It rejects non-convex or
mirrored cells, overlapping interiors and centre error of at least 1/8 of
the shortest edge. It returns `pen-colour/1` patch rows and separate
diagnostics. `spread` is the largest population standard deviation among
the three channels. `clipped` flags any interior sample at 0 or 255.

```sh
uv run --no-project --python 3.12 --with numpy --with pillow --with scikit-image --with pytest python -m pytest -q test_registration.py test_probes.py
```

Expected settings changes: none. The archived E085 report
`d18369e762f83074821cfe71d6e34902409a37e8a65479205d6be2110e213b8c` produced
`[]` comparing `python3 -I camera/pen_camera.py snapshot e-p3 REPORT` on
`efc5a6a` and this branch with `python3 -I camera/pen_camera.py check BEFORE AFTER`.
Host reader only; no camera state, restart, capture or recovery observed.

## Automatic registration trial

From `camera/colour`, run:

```sh
uv run --no-project --python 3.12 --with numpy --with pillow --with scikit-image --with opencv-python-headless --with pytest python -m pytest -q test_markers.py
```

`markers.marked_targets(black, white, sky=False, ev=0)` returns the version 1
grid of 397 × 397 absolute RGB triples. For a sensor tile pass that grid
to `chart.mosaic` with a measured phase and even pitch. Six samples per
bit gives a 2,382-square tile. Eight gives 3,176, too tall for the E-P1's
3,024-pixel output. Verify that the chosen tile fits the active
area with room for crop and optical correction. This optional grid changes
the scene, so use it for both arms of a comparison. The earlier reference
ORFs have no markers.

`markers.read_chart(path, expected, manifest)` expects a stored sRGB JPEG,
a scene and exposure label (`A:-2` through `A:+2` or `B:-2` through `B:+2`,
including `A:+0` and `B:+0`) and all 256 entries `r00c00` through `r15c15`
mapped to `(group, split)`. The label identifies the probe and exposure,
not a body, build, donor or run. Check those separately.

The 5×5 ArUco dictionary with 1,000 entries supplies 561 grid markers
in row order and one scene/exposure marker on the left edge. The even
columns are patch corners. Odd columns check the top and bottom edges
independently; their midpoint estimates the centre without using the
corner fit. It is not a direct observation of the centre pixel. The
colour sample stays clear of the markers. Missing, duplicate or unknown
markers, a different exposure or scene, or an edge error of at least
one eighth of its length invalidate the chart. The usual geometry and
interior checks still apply. Review the diagnostics before using results.

In the host tests, both a rotated, cropped, perspective-warped A at −2 EV
and B at +2 EV returned 256 patches. The largest centre residual was below
2.5% of the shortest edge. All medians were within three JPEG codes of the
synthetic reference. The separate 3,176-square tile on the pinned E-PM2
fixture passed the full LibRaw sample comparison after ORF assembly.
These are reader and codec checks. No target camera has accepted this chart.

Expected settings changes: none. The archived E085 report above again
gave `[]` against `efc5a6a` with the marker changes. No guest or camera
settings were exercised by these host-only tests.

## What transfers

The pinned E-PM2 [generator](https://github.com/cfu288/EPM2Mod/blob/1a491e2a341a667bee605d041252389e422f36c3/experiments/2026-11-09-film-portra/make_mock2.py) uses a donor header, one final strip, seven donor prefix bytes and an explicit Bayer layout. It verifies its codec before replacing the prefix. Its [reader](https://github.com/cfu288/EPM2Mod/blob/1a491e2a341a667bee605d041252389e422f36c3/experiments/2026-11-09-film-portra/read_mock.py) registers distorted coordinates, samples medians and reads applied WB and matrix from EXIF. Reuse the experiment, not the assumed offsets, dimensions, gains or colour space.

[photo_check.py](../../tools/photo_check.py) checks E-P1 identity, size and sensor dimensions. Its strip-end check catches cuts LibRaw may decode. Multi-strip files currently only warn. Do not relax those checks globally or interpret this as support for other bodies.

## Proposed host interface and data flow

| Operation | Inputs | Output or rejection |
|---|---|---|
| Inspect | Explicit body, private unmodified donor, decoder version | Report raw IFD, endian, format, compression, CFA origin and phase, active area, black/white levels, padding and every strip extent. Reject unknown or mismatched layouts. |
| Generate | Verified layout, donor, versioned patch manifest, seed and scene A/B | Fresh local ORF and sidecar; refuse existing destination or donor alias. No device or card writes. |
| Validate | Final file, independent decoder, intended sensor samples | Compare the final decoded mosaic including border and last rows. Check all offsets, byte counts, metadata references, unchanged regions and donor hash. Unsupported encodings stop here. |
| Measure | Camera JPEG, chart manifest, explicit output profile, run metadata | Registration diagnostics, per-patch observations and exclusions. Never silently guess a layout or WB. |
| Score | Observations and independent reference with matching patch IDs and domain | Group counts, mean, p95 and maximum ΔE00. No score without a defined target. |

Keep donor bytes, serials, thumbnails, paths and images private. A copied thumbnail may still show the donor. Use a private working directory. Keep firmware binaries out of fixtures.

## Chart design

1. Version the seed, generator, patch definitions and separate train/validation/test assignments **before** fitting. Use stable IDs for colour, exposure and replicate. Replicates of a colour belong to the same split. Reserve a test set untouched by fitting, ordering decisions or threshold selection.
2. Fit whole CFA cells inside the measured active area. Include asymmetric orientation marks, distributed registration points, black/white references, grey ramps through clipping, near-neutrals, skin, natural colours, saturated boundaries and a chart at −2, −1, 0, +1, +2 EV. Keep scored patches away from crop margins. Make chart B repeat identifiable A patches on a dominant sky/sea background to test scene dependence.
3. Store requested reference colour, actual quantised sensor values, exposure, clipping flags and the transform used. Sensor codes are not sRGB. For each body validate the conversion from a common scene reference before comparing across cameras. If unknown, restrict the result to within-body response.
4. Implement only an independently confirmed packing scheme. Preserve masked pixels and metadata; update length/offset references consistently. Reject truncation, overlap, out-of-range counts, wrong CFA phase, unsupported multiple strips and sensor overflows. Independently decode the **finished** ORF, not just a pre-assembly buffer.

## Reading and scoring

Register fiducials after accounting for orientation and crop. Fit lens correction on some markers and validate on reserved ones. Require correct orientation, unique chart ID, no foldover and maximum held-out centre error below one eighth of patch width. Sample the central half in each dimension, report per-channel median, spread, pixel count and clipping. Exclude borders and report missing patches explicitly. Reject ambiguous registration or a missing required patch. Test those proposed bounds on synthetic warps before camera use.

Keep raw sensor, rendered reference and JPEG values distinct. Require a documented conversion to sRGB/D65. Read applied WB and matrix where available, preserving raw tags and scale; absent values are unknown. Retain colour errors from saturated outputs rather than filtering a candidate's worst patches. Match the summary contract in #251; compare the implementation with independent CIEDE2000 reference pairs.

## Acceptance

- Two runs on the same inputs give identical bytes and manifests. The donor is unchanged. A mismatched body, one altered final row and a shifted mosaic each fail validation.
- A generated, cropped, distorted and rotated chart recovers known patch identities and colours within the declared fixture tolerance. A mirrored ID, clipped marker or wrong scene fails explicitly.
- On each supported body compare a real chart direct capture, its redevelopment and a synthetic chart through the verified route. Record disagreement separately; no automatic claim for other slots, sharpening, noise, movie or live view.
- Keep exact commands, hashes, versions and failure diagnostics with the report. Follow [settings regression](issue-212-pen-camera.md) for camera test phases: predeclare selection changes, compare boot, cancel, save and restart with actual snapshots or bank reads. Baseline and candidate must preserve unrelated values, source images, startup and recovery.
