# Identify the colour transform from measurements

[Issue #246](https://github.com/Ilia/pen-ep-mods/issues/246) · P0 · Research specification, 30 December 2026. No firmware change. The output is an evidence table, including unresolved comparisons, for the [recipe contract](issue-114-recipe-contract.md).

## First host build: paired scene comparison

From `camera/colour` run `uv run --no-project --python 3.12 --with scipy --with scikit-image --with pillow --with pytest python -m pytest -q test_stage_order.py`.

`stage_order.compare(left, right, repeat_noise)` takes two dictionaries keyed by independent scene ID. Each value is a dictionary of patch ID to ΔE00 against the same measured output, as returned by `chart.errors` in #245. Aggregate repeats within each scene first. Freeze a non-negative repeat noise threshold from controls, independently of either model.

The comparison weights each scene equally, regardless of its patch count. It computes right minus left mean error for each scene and a two-sided paired Student t interval at 95% confidence. It requires three or more matching scenes and identical patch membership within a scene. Only a complete interval outside the repeat noise band selects a model. Zero variance gives a point interval. This first diagnostic assumes independent, approximately normal scene differences; three scenes are a mechanical minimum, not proof of a camera order. Confirm with the independent resampling and untouched test scenes below before adopting a transform.

The tests exercise unequal patch counts, reference t intervals, direction, ties, noise boundaries and incomplete or invalid measurements. No PEN camera has been assigned a stage order.

### Automatic decision for a frozen pair

`select_order(observed, xy, yx, repeat_noise)` accepts three matching maps
of scene → patch → sRGB triple on the selection split. X and Y must be
defined before the run. `xy` predicts X followed by Y; `yx` reverses them.
For example, use predictions for a curve followed by the wheel and the
wheel followed by the curve. Keep training and final test scenes separate.

The routine computes ΔE00 and resamples the paired scene differences
10,000 times with replacement (NumPy seed 246). It returns both the paired
t result and the 2.5th and 97.5th percentiles of resampled means. The
decision is `XY` or `YX` only when both intervals clear the independently
chosen repeat threshold in the same direction. Otherwise `order` is null.
Check `order`, not the t result alone. Use one predeclared pair per
experiment; these intervals do not adjust for searching many hypotheses.

The synthetic control swaps red and blue and halves red. The two orders
agree when the stage is disabled; the test also exercises the opposite
case, where applying the gain before the swap changes blue instead of red.
The supplied predictions and scene independence still need external review.

Expected settings changes: none. The archived E085 stock report
`d18369e762f83074821cfe71d6e34902409a37e8a65479205d6be2110e213b8c` gave
`[]` for `python3 -I camera/pen_camera.py snapshot e-p3 REPORT` on `efc5a6a`
and the stage comparison branch followed by `python3 -I camera/pen_camera.py check BEFORE AFTER`.
Host reader only; no guest or camera paths were exercised.

## Why measurement is necessary

The E-PM2 [stage list and regional experiments](https://github.com/cfu288/EPM2Mod/blob/1a491e2a341a667bee605d041252389e422f36c3/docs/dev/colour-pipeline.md) distinguish RGB base tone from a later Y curve. Despite the numbered list, its regional probe places the region test **after tone and before the look curve**; ordering relative to saturation is uncertain. Its film route disables the regions. Neither a table's position in memory nor list order establishes the PEN processing order.

The [LUT1 layout](../look-files.md) stores the six axes in R Y B G C M order, not circular hue order. A single curve occupies 512 bytes. An E-P1 matrix is available in ART 1, tint in ART 3/6. A matrix–tint interaction therefore cannot be measured in one current E-P1 slot. Keep native processing distinct from the chosen [software effects order](issue-90-image-pipeline-api.md).

## Experiment matrix

Use E-P1 as the pilot. Repeat on E-P2, E-P3, E-P5 and E-PL8 with each body's supported controls. Run #245 on verified RAW routes (#105/#244), or use locked-light paired captures. For each run pin build, slot, variant, still/edit/preview path, ISO, exposure, WB, JPEG controls, active look bytes and decoder. Never mix a preview screenshot with a still JPEG.

| Question | Probe and independent control | What distinguishes hypotheses |
|---|---|---|
| Is the slot neutral? | No file, identity file, explicit neutral sections, then no file again | Fixed offsets and regional residuals identify a slot baseline. A missing file can select a built-in look. |
| Where does tone act? | Neutral ramp plus equal-Y patches of different hue; identity and a monotone S curve | Compare a common RGB transfer to Y-only with retained chroma. Use midtones away from clipping; greys alone cannot separate these. |
| Matrix orientation and gain domain | Change one off-diagonal Q8 element by ±32, then its transpose separately. In a gain slot vary R or B from 256 to 224/288. | Record which output channel changes with which input. Compare linear-light and encoded hypotheses at several luminances, including highlight clipping. Do not apply measured camera WB twice. |
| Wheel geometry | Each of six axes alone: saturation ±32 and hue ±16, then double the magnitude where legal. Sweep between axes, both sides of the wrap and near grey. | Estimate signed slope, centre, interpolation width, quantisation and saturation response. Test equal 60° spacing against measured chroma-plane primaries. |
| Which stage comes first? | Neutral, X, Y, X+Y, neutral in one slot. Pair wheel with matrix, wheel with curve, and gains with curve on suitable slots. | Predict both orders from single-stage fits before scoring the combined file. Use an asymmetric matrix and strong bends to create a measurable difference. If the operations commute on the sample, record no conclusion. |
| Scene or variant dependence? | Same patches on two backgrounds, first and alternate variants, two ISO settings, then restart | Separate adaptive effects, column changes and stale selection. Route discrepancies to #249 or #250. |

## Inference and acceptance

1. Freeze patch membership and registration exclusions before fitting. Separate training, model-selection and untouched test scenes. Capture at least three neutral repeats at start and end. Record drift and repeat variation by group. If light or settings move beyond the control envelope, repeat the run.
2. Model the actual integer inputs and clamp points. Compare ranked candidates on the selection split by paired ΔE00 differences, with a confidence interval resampled by scene or independent capture, not by neighbouring pixels. Select an order only if its advantage exceeds repeat variation and the interval excludes zero. With insufficient independent scenes, retain competing explanations.
3. Freeze the chosen order and parameters. Evaluate once on unseen colours and real scenes, separately for skin, greys, near-neutrals, high chroma and clipping. Report mean, p95, worst, count, failures and uncertainty. If two hypotheses remain indistinguishable, publish a bounded empirical transform, not an asserted hardware order.
4. Record each result as `body / build digest / slot / variant / path / input domain / stage / units / response / evidence / uncertainty / fixture IDs`. Distinguish firmware bytes, observed dispatch, measured JPEG and inferred model. Include negative results and the exact commands. Export anonymised measurements under #251.

**Controls:** seed a swapped B/G axis, transposed matrix, reversed hue sign and wrongly ordered transform into reference fixtures. Verify that informative cases fail and uninformative grey-only comparisons remain inconclusive. Test a colour-disabled slot as a negative control.

Apply the [settings protocol](issue-212-pen-camera.md) at boot, selection, cancellation, restart and return to baseline. Compare identical inputs and independently reviewed full transitions; use actual current/stored reads where the formatter is unavailable. A table-only change must not silently change unrelated settings. Preserve image, startup and recovery checks before staging or merge.
