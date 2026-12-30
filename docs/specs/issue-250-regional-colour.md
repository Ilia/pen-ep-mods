# Identify regional HSL and nonlinear chroma processing

[Issue #250](https://github.com/Ilia/pen-ep-mods/issues/250) · P2 · Static research, 30 December 2026. The decision is independent for each stage and body: retain native processing, propose bypass for custom looks, expose measured controls, or leave unsupported.

## Evidence and its limits

The E-PM2 [regional table notes](https://github.com/cfu288/EPM2Mod/blob/1a491e2a341a667bee605d041252389e422f36c3/docs/dev/colour-pipeline.md#3-the-12-region-stage) describe 12 × 28-byte records, seven 16-point curves per region and a mask at offset 3024 in a 3028-byte table. A region depends on hue, chroma **and** luma. A Cb/Cr transfer, global saturation pair or six-axis wheel is not evidence of regional HSL. The measured position relative to saturation remained unresolved even there.

I checked the stock images against [fetch.py](../../tools/fetch.py) and read little-endian words from [unpacked](../../tools/oe.py) block zero. To reproduce, subtract the stated runtime base and count distinct entries, not just contiguous runs.

| Camera | Static finding | Next discriminator |
|---|---|---|
| E-P3 1.6, base `0x6E601420` | At `0x6E967EEC` the 16 key/target pairs have 13 non-zero keys and three zero keys pointing to `0x6E765448`. Several non-zero keys also share a destination with one another. | Test the [site map](issue-138-e-p3-baseline-site-map.md) hypothesis of a code-minus-20 lookup. Trace the selected descriptor through the builder; a dispatch table is not the regional payload. |
| E-P5 1.8, base `0x7E101020` | The 100 words at `0x7E478E90` have 18 distinct destinations. Entries 5–8 all point to `0x7E22A491`. | Compare the [chroma selector lead](https://github.com/Ilia/pen-ep-mods/blob/06f7ba8908b91ff85e997a0575091fb0a2b32682/bodies/e-p5/NOTES.md) with actual Cb/Cr payloads. Do not equate 18 destinations with 18 unique curves. |
| E-PL8 | [Variant results](issue-209-epl8.md) demonstrate selective colour and persisted hue. | Distinguish the Partial Color effect from a general regional builder; trace I/II/III and no-file fallback. |
| E-P1 / E-P2 | [E-P1 wheel research](issue-103-extended-wheel.md) accounts for six saturation values and six hues, without lightness there. | Check the two bodies independently for a separate upload. Report the searched scope on a negative finding. A software wheel is a different feature. |

## Proof sequence

1. Trace Natural, one custom colour look, monochrome and a native effect. Record mode, variant, colour space, ISO, still/edit/live path, cache state, table identity, length, enable bits, slopes and final consumer. Compare cold boot and a warm mode switch. Check whether the startup copy is actually used.
2. Resolve structure before proposing a probe: count, signedness, scale, bounds, masks, weights, ownership, bypass and all shared readers. If a descriptor cannot be isolated, stop with a trace report. Do not import the E-PM2 layout as a PEN file format.
3. For a confirmed region path compare untouched, disabled and identity controls, then change only one component in one region. Sweep just inside/outside hue wrap, chroma and luminance edges. Check a disabled record with nonzero fields and overlapping regions. Measure sign and range separately for H, S and L.
4. For chroma curves, sweep Cb with Cr fixed and reverse. Measure both directions around neutral at multiple luminances. Distinguish constant gain from piecewise changes and a clamp. Combine one well-measured adjustment with an asymmetric tone or gain probe to test order as in #246.
5. Repeat on accepted and absent files, unrelated stock modes and supported colour spaces. An unavailable ART/Adobe RGB combination stays untested. Compare the same probes on live view and a JPEG; a still-only result cannot support a live-view claim.

## Exit tests

Supply a mode/consumer map and an evidence grade for each path. Require independent detection of a swapped chroma channel, incorrect sign, mask leak and neighbouring-mode change. For any proposed bypass compare held-out residuals against #249 and retain stock processing if the benefit is within repeat variation or harms other modes. No new section in #114 until ranges, identity, fallback and camera output are established.

Before any candidate, freeze expected settings transitions and compare matched reports using [the regression protocol](issue-212-pen-camera.md). Include cancel, restart, stored values, image integrity, timing and recovery. Identify unobserved paths explicitly. No firmware was built or staged.
