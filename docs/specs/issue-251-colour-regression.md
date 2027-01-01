# A colour regression gate alongside settings checks

[Issue #251](https://github.com/Ilia/pen-ep-mods/issues/251) · P1 · Host and emulator test specification, 30 December 2026. No new build. Apply to E-P1, E-P2, E-P3, E-P5 and E-PL8 as each evidence source becomes available.

## Why separate gates

[Settings reports](issue-212-pen-camera.md) contain complete setting rows, not rendered colours. The [E-P3 record study](https://github.com/Ilia/pen-ep-mods/blob/89776dfb31513f498d7e9184edba33d6140c065d/docs/specs/issue-202-e-p3-sd-looks.md) found card names alongside stale colour tables. [E-PL8 camera results](issue-209-epl8.md) show why a different ART slot is not a neutral control. Preserve all three checks: settings, actual table routing and physical pixels. A passing earlier check cannot satisfy a later one.

## Run contract

Freeze a reviewed control manifest from the accepted build before testing a candidate. It identifies the exact permitted build pair, intended changes, required cases, exclusions, per-group tolerances, evidence types and tool revisions. Candidate output cannot update it. Store original reports and captures privately under `build/` and export a separate sanitised JSON summary per run.

Proposed `pen-colour/1` interchange, UTF-8 JSON. Required fields:

| Field | Meaning and validation |
|---|---|
| `schema`, `runId`, `kind`, `path` | Exact schema name; unique opaque ID; `fixture`, `emulator` or `camera`; `capture`, `raw-edit` or `live`. Fixtures may exercise validation but never establish device evidence. |
| `body`, `firmwareSha256`, `slot`, `variant`, `source`, `lookSha256` | [Profile ID](../../camera/profiles.json), exact image digest, ART slot or Natural, explicit variant, `stock`, `built-in` or `sd`; hash actual file bytes for SD, otherwise null. Hashes are 64 lower-case hex digits. |
| `chartSha256`, `settingsSha256`, `referenceId`, `sceneId`, `repeat`, `tools` | Hash the exact chart manifest and reviewed settings input bytes. Record reference version, anonymous scene ID, positive repeat index and generator, reader and decoder revisions. Use a distinct reference for a new colour domain. |
| `colourSpace`, `patches`, `exclusions` | Scored output is `sRGB-D65`. Each patch has unique `id`, `group`, `split` (`train`, `validation`, `test`), `rgb` (three finite 0–255 values), `spread`, `pixels` and `clipped`. Each exclusion has ID and reason from the frozen manifest. An emulator routing-only record has no pixel samples and cannot enter colour scoring. |
| `evidence` | Digest references to settings, original image and routing trace where available; record explicit gaps. No personal identifiers, paths, serial numbers, embedded files or private EXIF. |

Validate exact field types, duplicate JSON keys, finite ranges, known bodies, expected patch membership and consistent dimensions. Require positive pixel counts and non-negative finite spread. Join on immutable case and patch IDs, never array position. Missing, duplicate or unexpectedly excluded patches invalidate the comparison. A profile with unknown primaries or transfer function cannot be scored.

## Single-repeat host check, 31 December 2026

Run from `camera/colour`:

```sh
uv run --no-project --python 3.12 --with numpy --with scikit-image --with jsonschema --with pillow python regression.py gate/control.json gate/reading.json
```

The [control](../../camera/colour/gate/control.json) freezes the reference run,
candidate ID and file digests, exclusions and maximum ΔE00 per group. The
[reading](../../camera/colour/gate/reading.json) deliberately changes red to
green and one grey channel by one code. Expected maxima: 86.60823745 and
0.96930336. The demonstration limits are for the fixture only. The chart
and gate now use the same D65 matrix, including for RAW edit comparisons.

The [schema](../../camera/colour/gate/run.schema.json) covers pixel comparisons.
Only held-out patches enter this check. Ties report the lexically last ID.
Camera inputs require settings and distinct image digests. The checker validates
the declarations, not the private files. Routing-only traces cannot enter this
scorer. The release check still needs independent evidence verification, repeat
envelopes, route comparisons and expected-direction checks.

Settings expectation: no changes, no new firmware. Compared the archived E085
stock report (`d18369e762f83074821cfe71d6e34902409a37e8a65479205d6be2110e213b8c`)
through the snapshot and check commands below on main `efc5a6a` and this branch:
`[]`. That checks the host reader only. No new device state, cancel or restart
was observed.

## Execution

1. Select stock or last accepted build. Reproduce camera state, card contents, controls, ISO, WB and lighting. Use the same inputs on the candidate. Take boot, selection, cancel, capture, bad-file fallback and restart checkpoints. Exercise the target, a neighbour and an unrelated mode.
2. Run `python3 -I camera/pen_camera.py snapshot e-p3 before.txt > before.json` and the corresponding after snapshot, substituting the actual body ID. Run `python3 -I camera/pen_camera.py check before.json after.json --expect expected.json` or omit `--expect` for identity. Check every column. With no formatter use actual current and stored getter/bank assertions and list the unobserved rows.
3. Read actual selected tables and the saved shot record separately. Compare mode, variant, accepted mask, channel order, lengths, pointers where stable and byte digests. Allow relocation only if declared. Report first differing sample and all changed slots. Verify existing image, startup, capture completion, live-view timing and recovery checks.
4. Use #245 patch measurements with #246 domain definitions. Keep capture, RAW edit and live separate. Require a verified #244 route before substitution. Capture at least three independent baseline repeats; collect more if the envelope is unstable. Predeclare the allowed signal for the target and the maximum noise for unrelated groups. No default threshold copied from another body.
5. Convert encoded sRGB through its inverse transfer to XYZ and Lab D65, then CIEDE2000 with unit weights. Use equal patch weights within each group. Report count, mean, sorted zero-based index `min(n−1, floor(0.95n))`, maximum and worst patch ID. Compare unrounded values. Report clipping and exclusions alongside errors. Do not pool repeats as independent colours.

## Failure semantics and release evidence

The proposed offline checker returns `0` for complete success within the requested scope, `1` for a measured regression and `2` for invalid or missing required evidence. Optional missing layers display **unobserved**. A host-only success must identify itself as such. A release requiring camera evidence cannot pass on fixtures or the emulator. Preserve the raw output and a compact comparison by body, build, path, case and group.

Test unchanged, intended and wrong-direction cases. Seed swapped hue axes, exchanged R/B, a one-sample table mutation, a changed neighbour, a stale bank after removal, a missing patch, duplicated ID, NaN, wrong firmware, wrong colour space and fixture labelled as a camera run without image provenance. All must be detected at the correct layer. Confirm shuffled patch order gives identical results. Cross-check CIEDE2000 against published pairs including `(50,2.6772,−79.7751)` versus `(50,0,−82.7485)` ≈ 2.0425.

Record baseline, candidate, commands, frozen expectations, observed differences, open hardware checks and explicit approval for baseline changes in the feature spec. Before staging or merging, resolve unexpected differences. The new host entry point and its test commands must be documented when implemented; only the settings commands above exist today.
