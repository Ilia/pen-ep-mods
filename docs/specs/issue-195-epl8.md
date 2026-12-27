# E-PL8 2.7 — six built-in film simulations (#195)

**Research only, E126 1.1.** Reuse the first six stock ART families, with an explicit variant allowlist. There is a strong Pop Art matrix lead and a verified way to observe effect selection. Neither proves that preview and still development use the same tables. Prove one neutral-to-monochrome change in both before porting the other five. [Acceptance](https://github.com/Ilia/pen-ep-mods/issues/195).

## Reproduce and identify the slots

Run `python3 -I tools/fetch.py e-pl8`, then `python3 -I tools/oe.py unpack firmware/OLY_E_126_1100_0000_0000.BIN`. Below, hex numbers are file offsets under `build/OLY_E_126_1100_0000_0000/`, b0 unless specified. MAIN SHA-256 `14c68eba790445f4b33692a80eafd10b1265eb6633c1e180b6089c8c225fedbd`, runtime = offset + `0x7d971020`. Reproduce with `build/toolchain/bin/mn10300-elf-objdump -D -b binary -m mn10300 --start-address=0x4741ef --stop-address=0x474255 build/OLY_E_126_1100_0000_0000/b0.bin`, varying the range below.

High confidence **within each column**. Read LE `{u32 code, pointer to ASCII}` pairs at `e7e784`; follow 22 LE pointers at `a8501c` to string loads at target+2 (`689f73` dispatch), and 23 at `1022fdc` (`10124b3` subtracts 100). Subtract MAIN base from pointers. The crosswalk is by name, not a proven runtime conversion. Last column: E-P1 b0 only, `git show e-p1-v2.7-beta1:builds/e-p1-v27-beta1.json`, `ep1-film-mod` operations.

|Slot / target|b1 UTF-16LE stock name|code|COLORTONE|colour byte diagnostic|E-P1 Y curve / additional inputs|
|---|---|---:|---:|---:|---|
|1 LEICA M|541106 Pop Art|70|7|100|16d154; matrix 171696, wheel 171900|
|2 PRO-MIST|541116 Soft Focus|69|9|101|16cf54; wheel 1718e8; blend 3a3634/3a363a and 3de459/3de45f|
|3 ORANGE & TEAL|5410e4 Pale&Light Color|71|10|102|16d354; wheel 171918; WB 171568|
|4 EVERYTHING|5410ce Light Tone|72|12|103|16d554; wheel 171930|
|5 TRI-X 400|5410b6 Grainy Film|74|11|104|16d954 still, 16df54 preview; keep grain and mono|
|6 CINE 800|54112c Pin Hole|73|8|105|16d754; wheel 171948; WB 17156c|

E-P1 also copies Natural stage-one curves for 3/4 at two ISOs. Compare final applied operations, including the later vignette gates, rather than copying individual patches. b1 has a second icon-prefixed list near `546864` (`@A036@Soft Focus`); preserve tokens and relocate longer names, never overwrite the following string. b2 directory begins with `42900400/007ffc00` (address/length), then `43100000/00100000`; case-folded UTF-16LE searches for the six labels found none there. That does not exclude image data.

## Processing evidence and order

1. **Verified bytes:** the 18 bytes of E068 stock b0 `171696` occur once in E126 MAIN at `5c1182`: signed LE rows `(273,-14,-3),(-7,266,-3),(-7,-14,277)`. Each sums to 256. At `4741ef` d3 = `01010064` or `01020064` selects that matrix in a1 at `474212`, then calls `473ec6` at `47424f`; `0200008f` and `020003e8` select identity `5c11a6`. Low byte 100 suggests Pop Art; **trace both packed values** before assigning variants. At `475438–475487`, bytes +8/+1051 select paired pointers `5c11b8/5c11c4`, `5c11d0/5c11dc`, `5c11e8/5c11f4` or `5c1200/5c120c`. Six signed halfwords each make these wheel candidates, not proven channel order. None of the seven stock E068 512-byte curve spans above matched b0 verbatim.
2. Trace the writer at `3bcfca` (input[0] → context+18187, named `mode_color_tone` at `1008c57`), its reader at `493660` and each matrix consumer for preview, shutter and return to preview. Identify which call owns the final curve and whether a second pass resets it. Log stock baseline and perturb one channel or midtone at a time on a private per-request copy. Determine scale, order, clipping, ISO banks, WB and neutralisation of native Pin Hole before enabling a recipe. Do not edit diagnostic tables. Keep unmatched types, variants, movie, bracketing and playback on stock paths.
3. Share a slot descriptor and per-shot snapshot with PASM (#197), then allow validated startup replacements (#196) and saved-only vignette (#198). Require a proven single-shot guard before capture: re-evaluate on look and drive changes, including a previously selected burst; mask incompatible sequential modes at UI and capture, restore prior eligible drive on exit. E-P1's rule/dependency example is `research_notes/E-P1 art filters in PASM/burst-block.md`; E126 rule addresses and buffer concurrency remain unknown.

## Checks

**Ran on stock** with the `126` memory map and `enter`/`until` helpers of `emulator/check_pen.mjs` (the normal CLI checks peaking only). Add base to both PCs. For each byte 100…106, enter `493660`, synthetic frame 48, set `[sp+28]=ctx`, a2=out, set ctx+18187 to the byte and bytes +18879…18881 to 1. Stop at `49367d`: out[0…4] = `[byte,1,0,1,1]` in all seven zeroed fixtures. This copies data; 106 must **not** select a film. Next break at `47424f` for the four d3 cases above; assert the two expected pointers. On a candidate check guard bytes, untouched requests, all six descriptors, variant negatives, repeated slot switches and no second encode on held shutter. Fail on any unexpected write, fault or timeout.

**Camera required:** first record stock variant IDs, drive availability and timings. Shoot a grey ramp, colour chart, specular edge and textured shadows with matched framing, fixed WB, exposure and ISO on E-P1 beta 1 and E-PL8. Save preview captures separately from decoded JPEGs; compare patch means relative to each body's Natural control, highlight roll-off, LEICA M neutrality, glow, warm/cool separation, matte blacks, TRI-X grain and CINE tint. Record owner judgement on differences; no calibrated cross-sensor tolerance yet. Check six names, no default vignette, unaffected Diorama through Partial Color and unselected variants, held shutter in each slot and restored H/L afterwards. Stop on wrong slot, stuck drive, freeze, incomplete ORF/JPEG or playback failure.

## Builds: reproduce and rebuild

| Spec | SHA-256 | State |
|---|---|---|
| `builds/e-pl8-v27-crops-film.json` | `f7e765afbc381a1116b2f17e56bae3188c93ede93ba1057243b09cd0ace34534` | [Camera: Natural and six ART pairs decoded](../releases/e-pl8-v27-film-test.md). CINE corners, reference comparison and drive checks open. |
| `builds/e-pl8-v27-crops-fn-film.json` | `7c6ede3b24741da73b37b05f69067d2681b5183eb1a639e4eb129fba7a0594e9` | [Withdrawn: camera switched off on Fn press](../releases/e-pl8-v27-fn-test.md). Film rendering unverified. |
| `builds/e-pl8-v27-film.json` | `d353fa6d2b50d5ca10f30889b9fbe8a86674ed941d2f86d2cee4880fb0fc7294` | Built, emulator only |
| `builds/e-pl8-v27-integration-1.json` | `e08696648d4d71d48733386871b84058e68ba80099fbcfa24b7cae6cc5b4a0eb` | Built, [partial integration and exact jq command](issue-207-epl8.md) |

```sh
python3 -I tools/fetch.py e-pl8
python3 -I tools/epl8_film.py
python3 -I tools/make.py builds/e-pl8-v27-film.json
python3 -I tools/make.py builds/e-pl8-v27-crops-film.json
python3 -I tools/make.py builds/e-pl8-v27-crops-fn-film.json
python3 -I tools/make.py builds/e-pl8-v27-integration-1.json
node --test emulator/epl8/boot.test.mjs
```

For the stock Fn trial, [combine display-4 and film with jq](issue-207-epl8.md#crop-display-trial-4-with-six-looks-and-stock-fn).
For the withdrawn direct Fn build, [regenerate from the pinned Fn and film specs
with jq](issue-207-epl8.md#builds-reproduce-and-rebuild). Skip the
generators to use the committed specs. The film generator needs Git history at
`3a094e03a33f792db6f49fc38936274cda3867f1:builds/e-p1-v27-beta1.json`,
checks stock 1.1, free space and selector keys, and emits expected hashes.
Make checks the output pin and runs the MN10300 guest with om-emu.

The packed keys `01010064` through `01010069` enter the Y dispatch at
MAIN +`476f55`. Private return blocks in the `e5a30` bank avoid changing
shared stock curves. Guest replay compared all six curves and five pairs
of saturation/hue tables with E-P1, checked both Grainy Film second-pass
pointers and checked the LEICA M matrix against Pop Art II and identity
controls. These are synthetic requests, not proof of the capture path.

In M, English Live Control displayed LEICA M, PRO-MIST, ORANGE & TEAL,
EVERYTHING, TRI-X 400 and CINE 800 in order. Fn in the integrated trial
produced the same six frames. The CINE slot survived restart; the lab
returned to Japanese stock names. Only English labels are patched.
P/A/S, stage-one curves, WB adjustments, drive restrictions, alternate
variants and matched reference rendering remain unverified.
