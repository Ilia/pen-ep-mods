# E-PL8 2.7 — film looks in PASM Picture Mode (#197)

**Research only.** E126 already has Picture Mode mappings for the six ART families. First check which are selectable in P, A, S and M on stock. Reuse those selections wherever available. The mappings alone do not prove menu reachability, capture behaviour or RAW retention. [Acceptance](https://github.com/Ilia/pen-ep-mods/issues/197).

## Reproduction and evidence

Run `python3 -I tools/fetch.py e-pl8` and `python3 -I tools/oe.py unpack firmware/OLY_E_126_1100_0000_0000.BIN`. Hex offsets refer to `build/OLY_E_126_1100_0000_0000/b0.bin` (SHA-256 `14c68eba790445f4b33692a80eafd10b1265eb6633c1e180b6089c8c225fedbd`), runtime base `7d971020`. Use `build/toolchain/bin/mn10300-elf-objdump -D -b binary -m mn10300 --start-address=0x90145c --stop-address=0x9015a7 build/OLY_E_126_1100_0000_0000/b0.bin`, varying bounds.

**Verified lookup, inferred use.** `90145c` saves d0 colour tone and d1 flag, logs via `b579a8` and selects one of two bounded dispatches. The following d3 results were observed in guest execution. Names come from `689f73` → LE pointer table `a8501c` → `COLORTONE_*` labels. The last column is a separate namespace: `10124b3` dispatches byte minus 100 via `1022fdc`, not the GUI index.

|Film / original|d0|flag 0 / 1 result|colour byte by name|
|---|---:|---|---:|
|LEICA M / Pop Art|7|1781 / 568|100|
|PRO-MIST / Soft Focus|9|1782 / 569|101|
|ORANGE & TEAL / Daydream|10|1783 / 570|102|
|EVERYTHING / Light Tone|12|1784 / 571|103|
|TRI-X 400 / Grainy|11|1785 / 572|104|
|CINE 800 / Toy Photo|8|1786 / 573|105|

* `2a4336` → `358b18` converts inputs 1…6 to **9,7,10,12,8,11** in `[a0+380]`, not slot order. Input 16 also maps to 7. The `l_convert_art_filter_info` log at `357916` and nearby MakerNote references make this a useful cross-check, not evidence that changing it controls capture. Preserve variant identity upstream.
* `993115–99313b` tests `[sp+16]` against 17 LE words at `ca2700` (`8,9,10,11,12,15,13,14,17,16,18,19,20,28,21,26,27`), sets `[a3+64]` on match and logs `PicmodeArt` (`ca2b6b`). **7 is absent.** Do not use this list as the COLORTONE enum. `a76b34` onward labels `PICTURE_MODE_RAW`, LSF etc.; these are quality labels, not film choices.
* `21bda3` calls `55bf8` with `9481` hex, stores low byte to `[a3+18904]`, and for 6 fetches `9d11` into the next byte. `21bddc` compares the first byte with 100 before copying effect state. Trace these reads, including Custom, rather than assigning new persistent codes. Diagnostic `TransSrc` at `10139fd–1013aae` reads group/type/mode at +136/+137/+138 (u8/u8/u16), effect enable/mode +144/+145, colour +148 from its own source object. Confirm which producers reach preview and recording.
* b1 UTF-16LE `Picture Mode` at `541e4e`, separate plain labels near `5410b6` and icon names around `546864`. b2 directory begins `42900400/007ffc00`, `43100000/00100000`; no case-folded UTF-16LE `Picture Mode` or `Soft Focus` there. Resolve both result families to actual resources before editing text.

## Order and limits

1. Record stock menu, control panel, hidden/filter options, default variant, Custom, exposure and drive for each dial position. Trace selection → saved setting → request on both ART and PASM, correlating the table above with the actual `mode_color_tone` byte at context+18187 (`1008c57`). If unavailable, locate the failing availability predicate first. Do not globally change the exposure dial or quality setting.
2. Share the allowlisted family **and variant** resolver, rendering and capture guard from built-ins (#195). Use the same descriptor and names for startup files (#196), and apply vignette (#198) to the same still request. Snapshot at shutter; ensure a mode change during save cannot retarget it. Leave unrelated ART, stock Picture Modes and Custom intact.
3. Trace drive recomputation on selection, dial, recall, wake and exit. Mask incompatible burst requests at scheduling as well as UI; restore prior eligible drive on exit, respecting manual changes and other restrictions. E-P1 `research_notes/E-P1 art filters in PASM/README.md` and `burst-block.md` describe synthetic values 7–12, redirected getters and dependency rules. `git show e-p1-v2.7-beta1:builds/e-p1-v27-beta1.json` has the actual drive rules at E068 `1a23e0`. None establishes E126 drive offsets. E126 already assigns those colour IDs in a different order.

## Repeatable checks

**Ran stock:** using `emulator/check_pen.mjs` profile 126 helpers, add base to PCs. For each flag 0/1 and i=0…24, `enter(901473,32)` with a2=flag, d2=i, d3=0; `until(9015a7)` and read d3. Assert the table, 0/24 → 0, Natural 2 → 1763/563, Diorama 13 → 1787/574. Independently enter `2a4336` frame 8, a0=ctx, `[ctx+380]=77`, d0=input, stop `2a438a`. Verify mappings above and d2=1; 0,7,42 and −1 leave 77 and d2=0. These are bounded slices, not the stock CLI peaking test.

**Candidate:** replay all 24 PASM/film pairs, ART equivalents, cancellation, exit, recall, Custom and unsupported variants. Assert matching descriptor IDs and no writes to exposure, RAW dimensions or stock setting ranges. Exercise H/L before and after selection, held shutter and pending save. Reject a second scheduled shot, stale descriptor, altered ordinary mode or unbounded service loop.

**Camera:** record matched-WB/exposure chart preview and saved JPEG for each pair against ART. Verify P shift, A aperture, S time and both M controls and actual EXIF. Shoot RAW+JPEG and test RAW-only behaviour against stock. Decode the entire ORF mosaic, compare dimensions and uncropped area to stock including a non-native aspect, not just its embedded JPEG. Record any forced quality change. Check other picture modes, additional ART variants, playback and restored sequential capture. Stop on mismatch, partial file, stuck drive or busy state.

## Builds: reproduce and rebuild

| Spec | SHA-256 | State |
|---|---|---|
| `builds/e-pl8-v27-crops-film.json` | `f7e765afbc381a1116b2f17e56bae3188c93ede93ba1057243b09cd0ace34534` | [Camera: six ART pairs decoded](../releases/e-pl8-v27-film-test.md). ExposureProgram 5 does not establish PASM coverage. |
| `builds/e-pl8-v27-crops-fn-film.json` | `7c6ede3b24741da73b37b05f69067d2681b5183eb1a639e4eb129fba7a0594e9` | [Withdrawn: camera switched off on Fn press](../releases/e-pl8-v27-fn-test.md). PASM checks outstanding. |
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
variants, rendered photos and camera behaviour remain unverified.
