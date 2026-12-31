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

## Stock guest replay, 31 December 2026

Run `PEN_STOCK=/path/to/stock OM_EMU=/path/to/om-emu node --test emulator/colour-selectors.test.mjs`
with the pinned `291b4ab` emulator. The [replay](../../emulator/colour-selectors.test.mjs)
checks the stock file hashes, loads MAIN and a scratch stack, and steps the
MN10300 instructions. The arguments are controlled inputs. Their register
names here do not assign them camera menu meanings.

**E-P3:** from `0x6E765367`, A0 takes the mode. At `0x6E765384` the guest
subtracts 20 before indexing the 16-entry hash. For 256 modes × all eight
binary A1/D0/D1 combinations, A0 immediately before return matched the
following index into `0x6E9511CC + 3028 × index`:

| Mode | Index |
|---|---|
| 21, 25, 29, 32, 37 | respectively 8, 10, 12, 14, 20 plus D1 |
| 36, 45, 50, 63 | 22 plus D1 |
| 91, 93 | 24 |
| 96, 97 | 0 |
| Other | D0 set: 0; otherwise `2 × A1 + D1` |

The 17 returned addresses contain **three** distinct 3,028-byte payloads.
The final word at offset 3,024 is `0x41` for index 24 and `0x38F` elsewhere.
Some adjacent records carry `0x387` but none of these calls selected them.
The 25-record span hashes to `8c97d446d9ceba14a976b447f0bb5b872c4029956ce23cc213a8aae659a9949a`.
The stride and final words are consistent with a regional table. The test
does not establish which fields the image processor uses or the mask semantics.

**E-P5:** start at `0x7E229FF0`, mode at SP+40. The 16 dedicated branches
write six pointers via A0, A1 and SP+8/12/16/20. Stop at `0x7E22A528`
after the sixth write. Each branch covers two modes. For the other 224
inputs the check stops at the alternative branch (`0x7E22A45F` for
96/97/165/166) or default (`0x7E22A491`), before later processing.

The six offsets are **0, 16, 32, 49, 65, 81** from `0x7E438A28 + 98 × index`.
This contradicts the earlier 16-bit-node interpretation. Each pair has two
identical 49-byte halves. Only four distinct payloads occur. Modes 70/79,
71/80 and 102/103 each have their own pattern; the other 13 pairs share
the first pattern. In 71/80, the first two byte arrays have pairs including
`0 → 37`, `128 → 128`, `255 → 218`. This suggests nonlinear compression;
channel order, interpolation and final output still need a consumer trace.

**Cross-body search:** in decoded stock block zero, search for the first
49 bytes of E108 record 2. Two identical matches occur on each body.
Offsets below are relative to block zero, not runtime addresses. The final
column counts exact matches for the first eight bytes of E085 record 0,
`48 2f 55 15 05 00 70 02`.

| Body | Chroma candidate offsets | Spacing | Regional prefix matches |
|---|---|---:|---:|
| E-P1 | `170CF4`, `170D25` | 49 | 0 |
| E-P2 | `18E248`, `18E279` | 49 | 0 |
| E-P3 | `33A0FC`, `33A12D` | 49 | 25 |
| E-P5 | `337ACC`, `337AFD` | 49 | 29 |
| E-PL8 | `5A94AD`, `5A94DF` | 50 | 4 |

The E-PL8 has an extra zero byte in both halves. Do not assume the E-P5
stride or an active path. An absent prefix does not rule out another layout.
Retain native processing on all five bodies until the consumer and a safe
per-mode scope are known.

Negative controls in guest memory change a candidate mask, swap pointers
whose bytes are identical, and redirect the neighbouring mode. Each failed
the corresponding assertion. After restoration both MAIN images matched
stock. Expected settings changes: none. The archived E085 report
`d18369e762f83074821cfe71d6e34902409a37e8a65479205d6be2110e213b8c`
gave `[]` for `python3 -I camera/pen_camera.py snapshot e-p3 REPORT` on
`efc5a6a` and this branch followed by `python3 -I camera/pen_camera.py check BEFORE AFTER`.
Only the host reader is covered. The selector fragments do not boot the
camera or exercise any settings bank, capture, cancel, restart or recovery.

## Proof sequence

1. Trace Natural, one custom colour look, monochrome and a native effect. Record mode, variant, colour space, ISO, still/edit/live path, cache state, table identity, length, enable bits, slopes and final consumer. Compare cold boot and a warm mode switch. Check whether the startup copy is actually used.
2. Resolve structure before proposing a probe: count, signedness, scale, bounds, masks, weights, ownership, bypass and all shared readers. If a descriptor cannot be isolated, stop with a trace report. Do not import the E-PM2 layout as a PEN file format.
3. For a confirmed region path compare untouched, disabled and identity controls, then change only one component in one region. Sweep just inside/outside hue wrap, chroma and luminance edges. Check a disabled record with nonzero fields and overlapping regions. Measure sign and range separately for H, S and L.
4. For chroma curves, sweep Cb with Cr fixed and reverse. Measure both directions around neutral at multiple luminances. Distinguish constant gain from piecewise changes and a clamp. Combine one well-measured adjustment with an asymmetric tone or gain probe to test order as in #246.
5. Repeat on accepted and absent files, unrelated stock modes and supported colour spaces. An unavailable ART/Adobe RGB combination stays untested. Compare the same probes on live view and a JPEG; a still-only result cannot support a live-view claim.

## Exit tests

Supply a mode/consumer map and an evidence grade for each path. Require independent detection of a swapped chroma channel, incorrect sign, mask leak and neighbouring-mode change. For any proposed bypass compare held-out residuals against #249 and retain stock processing if the benefit is within repeat variation or harms other modes. No new section in #114 until ranges, identity, fallback and camera output are established.

Before any candidate, freeze expected settings transitions and compare matched reports using [the regression protocol](issue-212-pen-camera.md). Include cancel, restart, stored values, image integrity, timing and recovery. Identify unobserved paths explicitly. No firmware was built or staged.
