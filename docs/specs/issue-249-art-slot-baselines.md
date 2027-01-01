# Separate custom look controls from inherited ART processing

[Issue #249](https://github.com/Ilia/pen-ep-mods/issues/249) · P1 · Research specification, 30 December 2026. Deliver a per-slot response table. Do not change a stock filter on the strength of a cross-slot comparison.

## Evidence that determines the controls

The [E-PL8 measurements](issue-209-epl8.md) found ART 11 and 12 at 0.563 and 0.960 times ART 3, yet 0.508 and 0.504 against their **own** no-file references over 84 common bins. Both applied the half curve. The apparent difference against ART 3 cannot diagnose a loader failure. ART 13 I selected the file while II and III retained native output. ART 14 hue is another independent input.

The [E-P3 ten-slot reader](https://github.com/Ilia/pen-ep-mods/blob/89776dfb31513f498d7e9184edba33d6140c065d/docs/specs/issue-211-e-p3-ten-art-slots.md) validates wheel, matrix and WB data for ART 7–10 but does not apply them. It does apply luminance and other supported fields. On E-P1, [glow and monochrome grain](../look-files.md) are intrinsic to ART 2 and 5. Missing, neutral and invalid files are different inputs even if two results coincide.

## Paired experiment

Freeze the firmware digest, chart, WB, exposure, focal length, aspect, ISO, picture settings, filter type and saved effect controls. Use a fixed chart plus textured edges, a bright point on dark ground and a neutral field. Record matched RAW levels; use #244 playback only where direct equivalence was shown. Repeat the neutral control before and after each series.

| Case | Input in the same slot | Compare with | Evidence sought |
|---|---|---|---|
| A | No file, clean restart | Original accepted build | Stock or built-in baseline and its display name |
| B | Valid unnamed identity curve only | A | Whether loading a file changes other default processing |
| C | Identity with explicit neutral optional sections | B | Absent versus neutral fields, fallback and retained state |
| D | Half curve only, then isolated wheel, matrix and gain probes | B, one change at a time | Which legal controls alter the image, including sections accepted but ignored |
| E | Invalid or truncated file, then removal | A after restart | A previous bank must not persist; adjacent slots still work |
| F | Same D on the next variant and back | Its own A–C | Variant bypass, stored effects and restoration |

Start with E-PL8 ART 11–14, then 7–10 and 1–6. Include two saved hues for Partial Color and all available I/II/III selections. Repeat E-P3 7–10 on the correct build. Cover 1–6 on E-P1, E-P2, E-P3 and E-P5, separating built-ins from SD. Where no loader is qualified, mark B–F unobserved rather than simulating successful loading.

## Host comparison, 31 December 2026

From `camera/colour` run:

```sh
uv run --no-project --python 3.12 --with pytest --with numpy --with scikit-image --with jsonschema --with pillow python -m pytest -q test_art.py
```

`art.response(control, reading, before_bins, after_bins, floor)` uses the
[frozen case](issue-251-colour-regression.md) with one build, slot, source,
variant and settings digest. Use B against D (SD) or A against the restored
no-file state. Each bin map assigns one independently measured RAW exposure
bin to each patch ID. Supply the predeclared common set: a mismatch invalidates
the pair. Ratios use encoded Rec.709 luma in 8-bit units and omit clipped
patches and controls at or below the floor. An empty ratio map gives no
brightness result. Signed Lab shifts and group ΔE00 retain every patch.

Use `classify(outsideNoise, accepted, routed)` only with a deliberately visible
probe, reviewed repeat limits and independent loader and table evidence.
Contradictory or absent evidence stays unknown. A failed restoration is a
regression to investigate, not proof of its cause. Synthetic tests cover
different starting brightness, ignored controls, stale output after removal
and wrong variants. Spatial effects and the physical matrix are unobserved.

Settings expectation: no change. The archived E085 report and `snapshot` /
`check` commands in the linked frozen case produced `[]` here against main
`efc5a6a`. This is a host check only. No build, guest restart or camera test.

## Interpretation

- Capture the input hash, accepted-file mask if observable, selected mode, effect code, variant, resolved table bytes, output attributes and actual JPEG measurements independently. A menu name or EXIF label proves neither acceptance of a specific section nor colour rendering.
- Register on the chart. Report Y ratios only where the same RAW exposure bins overlap and the denominator is above the noise floor. Report signed colour shifts and ΔE00 on matched interiors. Record clipping and coverage. Use #246 repeat envelopes, not 0.5 as a universal acceptance threshold.
- Measure edge spread, local variation and highlight halos separately. A spatial effect cannot be represented by a pixel colour matrix. Repeat patches on the second background to detect scene dependence. Compare full-size stills and live view independently.
- Classify each result as `applied`, `accepted but ignored`, `unsupported`, `fallback` or `unknown`. Record fixed or adaptive residuals separately. Allow a proposed neutralisation only if it is isolated to accepted custom files, reversible, and preserves stock, built-ins, absent files, variants and unrelated slots. Intentional effects require an explicit product decision before removal.

Deliver the full matrix with evidence IDs to #114 and #251. Demonstrate detection of an ignored wheel, stale bank and wrong variant using controlled fixtures. Follow [settings checks](issue-212-pen-camera.md) before staging or merging: freeze selection, hue and variant changes, check cancel, startup, restart and restore against the accepted build, and identify missing bank coverage. Keep the existing image and recovery tests. No build was made for this research.
