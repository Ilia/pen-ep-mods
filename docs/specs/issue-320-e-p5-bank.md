# E-P5 · Twelve firmware film recipes

The standalone BODY 1.W and 1.X trials use the camera-tested 1.V processing
route, the five stock ratios and the stock Fn buttons. The SD loader
is a separate trial. The English menu order is LEICA M, PRO-MIST,
ORANGE & TEAL, EVERYTHING, TRI-X 400, CINE 800, PORTRA 400, GOLD 200,
PRO 400H, KODACHROME 64, VELVIA 50, METROPOLIS.

[Camera check and shooting order](../releases/e-p5-v27-bank-test.md).

## Camera evidence · 1.X

The owner confirmed that Leica M is monochrome in Manual in live
view and playback on BODY 1.X. This passes the specific check that
failed on 1.W. The authorised updater matched the pinned image byte
for byte after a read-only remount. The full 1.X chart series is
still needed to measure all twelve saved looks against Natural.

## Camera evidence · 1.W

On 31 December 2026 the owner confirmed that all twelve film names
appeared on the E-P5 after the 1.W update and that live view visibly
changed while scrolling through the looks. Uppercase is a label choice;
the stock English resources use mixed case. **Saved rendering failed
in Manual.** The two monochrome looks saved in colour.
The owner confirmed the dial was on M for the chart series and
reported that Leica M looked black and white after switching to P.
This supports the dial diagnosis. No Program JPEG was supplied.

The owner supplied `PC310167`–`PC310181` on 31 December 2026. The
read-only card matched the pinned 1.W updater. All 15 JPEGs (4608×3072),
ORF mosaics (4640×3472) and embedded previews (3200×2400) decoded.
Capture times paired correctly. Both files in each pair had the same
private selector (Olympus `2050/0212` +2160). The extra frame was a
second Natural before ART 1. Public Picture Mode was `[2,2]` throughout.
All frames used 1/15 s, f/2.8, ISO 100, 20 mm, sRGB, 3:2 and Auto WB.
EXIF ExposureProgram was Manual except on PRO-MIST (creative programme).

All four PEN-84 markers registered independently in the JPEG, RAW
green plane and embedded preview of each pair. Sample the central
9 mm of A01–G12, excluding the four lighting references. The table
shows mean RGB channel span on E01–E12 relative to the three Natural
controls, and the median change in red minus blue from the **same
exposure's embedded preview** to the JPEG on A04–A11 (8-bit codes).
These are comparisons of one printed sheet, not absolute colour scores.

| PC31… | Look | Selector | Span (%) | Δ(R−B) |
|---|---|---:|---:|---:|
| 0167 | Natural | 6 | 99.9 | −0.11 |
| 0168 | Natural | 6 | 100.2 | +0.03 |
| 0169 | LEICA M | 70 | 100.2 | −0.04 |
| 0170 | PRO-MIST | 69 | 85.2 | +0.03 |
| 0171 | ORANGE & TEAL | 71 | 100.3 | +16.68 |
| 0172 | EVERYTHING | 72 | 99.9 | −0.03 |
| 0173 | TRI-X 400 | 74 | 100.2 | −0.04 |
| 0174 | CINE 800 | 73 | 98.3 | −25.12 |
| 0175 | PORTRA 400 | 86 | 99.7 | +8.95 |
| 0176 | GOLD 200 | 85 | 100.0 | +20.50 |
| 0177 | PRO 400H | 91 | 98.7 | −4.19 |
| 0178 | KODACHROME 64 | 96 | 99.7 | +5.50 |
| 0179 | VELVIA 50 | 163 | 99.9 | −3.19 |
| 0180 | METROPOLIS | 181 | 99.8 | −0.03 |
| 0181 | Natural | 6 | 99.9 | +0.01 |

The grey shift tracks the recipe red minus blue WB gains (r = 0.9987).
Both monochromes instead reproduced red E01 as `[153,23,32]`. The
median RAW green ratio to the median control stayed within 1.15%.
As a cross-check, subtract the mean Natural JPEG and half that mean
times the log ratio of WB-scaled, black-subtracted RAW to mean Natural
RAW per channel on A02–F12. Median absolute residuals for ART 1, 4,
5 and 12 were 0.20, 0.13, 0.14 and 0.16 codes, inside the controls'
0.16–0.28 range or lower. PRO-MIST alone showed a clear spread into
dark patches: relative JPEG/RAW gutter contrast 0.949 and excess
shoulder 0.026 across 14 edges. This does not verify the blend weights.

The four ORF CMIO colour slices matched stock Natural throughout.
Only offsets 30 and 32 varied in the 5,764-byte record. These slices
contain the camera's shared tables. They do not measure which per-job
overrides reached the image processor.

## Expected results before replay

Use the same key sequences and initial flash as stock 1.8. Require
identical complete reports at idle, twelve confirmed choices, cancel,
portrait aspect, restored aspect, both flash-only starts and Pop Art II
with Soft Focus enabled. Compare every field, including unknown rows.
The stock changes from idle are in `settings.test.mjs`: Picture Mode,
variant, rows 262 and 295, current field of row 102 for Diorama and
Image Aspect when changed. Only fast startup restores the third column.
Changing a menu highlight then cancelling must preserve the confirmed state.

In separate Drive runs, selecting a film after either ordinary burst
must select single. Selecting Drive afterwards must skip both bursts
to the 12-second timer. Keep the stock HDR-forced rows. No other
Picture Mode, variant or aspect changes are expected.

Natural must match the stock job trace. Only PRO-MIST should call the
blend stage (218 sharp, 38 soft); other variants and added components
must not change any recipe. Each Y, wheel, chroma, matrix and WB input
must belong to the current preview job or the original exposure,
including across a slot switch. The lab does not render pixels.

For the next trial keep the same settings expectations. Exercise the
real dial input before capture. Require all four P/A/S/M selectors
(3/4/5/6) to accept the tagged recipes for live and saved processing.
Untagged Natural must retain its own selector, including in Manual.
Compare the complete stock and candidate reports again, including
the same Manual selections and return to Natural.

## Builds: reproduce and rebuild

| Spec | SHA-256 | State |
|---|---|---|
| `builds/e-p5-v27-neutral-effects.json` | `47b494cab25c412b7139b85d1b9c1b0dd50a87ba7364db00b476c966787f40f1` | 1.V passed on camera for stills |
| `builds/e-p5-v27-bank.json` at `d9e0355` | not pinned (`028fc830ef1ef4ae34a4cb83868230acc598013ec8a0b9142571f96c63ca56a4`) | Superseded, emulator only. The bypass branches at `7e2304dc` and `7e2304e4` target the interior of the matrix patch. |
| `builds/e-p5-v27-bank.json` at `977cfe5` | `9c42f8116534b2a4b9a9d549da50e19ff2a881d60dd6a0237ca9a12513cc0047` | Failed on camera in Manual. Leica M looked monochrome in Program. All twelve names present. Live view changes with selection. Matrix entry moved to `7e2304cf`. |
| `builds/e-p5-v27-bank-pasm.json` | `798e318249f90d8ca4b9451668fc7bc1eff17fa119a8de2a0537efc2afb6a5a2` | BODY 1.X on camera. Leica M passed in Manual in live view and playback. Full chart comparison pending. Added Manual paired-capture regression and P/A/S/M selector checks. Mixed-case English labels. |

Run from the repository root with Python 3 and `build/toolchain/bin/mn10300-elf-{as,ld,nm,objcopy}`.
The builder checks both decoded blocks, the two source manifests and the
six CC0 PENluts records. The packer checks the original file, individual
edits and the packed result.

```sh
python3 -I tools/fetch.py e-p5
python3 -I tools/oe.py unpack firmware/OLY_E_108_1800_0000_0000.BIN
python3 -I 'research_notes/E-P5 rendering/build_bank.py'
python3 -I tools/make.py builds/e-p5-v27-bank-pasm.json
```

For a manifest-only rebuild the fetch and make commands suffice. For
1.W run the same sequence at `977cfe5` with `builds/e-p5-v27-bank.json`.
The standalone 1.V control builds with `python3 -I tools/make.py
builds/e-p5-v27-neutral-effects.json`; its original builder and tests
are at `3a996cd`. No shared emulator or camera tool is changed.

### Why Manual lost the recipes

The test originally started in Program. It never moved the dial.
`0x7e2718e3` reads shooting programme `c011` into the shot at +17448.
The native processing job copies this into byte +87, for example at
`7e3f585a`. Translating Picture Mode to Natural does **not** turn the
dial to Program. The private selector on a Natural control read 6 on
camera but 3 in the original replay.

The new regression sends ADC input 4 through `7e1cde3b` with descriptor
`7e4236b4`. Samples 512, 40, 8 and 80 give P, A, S and M respectively:
the native dial indices are 8, 1, 0 and 2, the shooting programmes are
3, 4, 5 and 6. In Manual, 1.W selects Leica M on the first preparation
pass (3) but loses it on selector 6. The wheel goes to `7e456f22`
instead of `7e121200`, gain to `7e457612`, and Y to `7e448ac0`.
The WB hook reads the shot tag directly and still uses `7e12121c`.
The same split occurs on TRI-X 400. The supplementary Manual preview
also fails on the first wheel address. The processing selector, not the
private ART byte, is the missing test input.

1.X accepts 3–6 and the existing 69 in the shared lookup. The exposure
or live tag, mode bounds and native bypass guards still apply. The
twelve recipe records are byte-identical to 1.W. The English menu now
uses mixed case. No shared fixture changes are required.

## What travels with a photograph

`research_notes/E-P5 rendering/bank.S` tags the exposure before the
secondary packet copy. Bytes 18145 and 18146 hold the original mode
and `b5`. The first follows the six cleared effect bytes. The next
byte, 18147, is the processing variant. A reused shot loses the tag
before a new selection is tested. These fields survived both native
file writers in the replay. Their use outside the tested paths is
unverified. The private maker selector at 9080 alone is ambiguous
for some variants. No still hook reads the live mode to select a recipe.

The live context is 112 bytes. Its last two bytes carry the same tag
to the second core. The WB hook distinguishes the live caller from
three exposure callers. Only Picture Modes 100–109, 119 and 120 qualify.
All use Natural with the processing variant cleared except PRO-MIST,
which needs the native Soft Focus two-input job for the 218:38 mix.
The live and saved menu choices stay intact. Both native matrix
bypasses remain executable. Cache comparisons for Y, wheel and gain
miss on film jobs; the native invalid selector 255 forces Natural
to reload when leaving a film.

| Address | Data |
|---|---|
| `7e120100` | 980 bytes of routing code (976 in 1.W) |
| `7e121000` | Twelve 576-byte records in menu order |
| `7e123000` | 7,380 bytes of Drive maps, rules and dependencies |
| `7e12fe00` | Camera-tested 1.V control routines |

The record is little-endian: 256 ten-bit Y samples in halfwords,
six signed saturation and six hue values, Cb/Cr gains, red/blue WB
gains, a signed 3×3 matrix and 14 reserved bytes. Gains and matrix use
256 for unity. The first six come from `e-p1-no-ibis-peaking-films-v21`
in row order 1,0,2,3,5,4. Both monochromes suppress chroma. LEICA M
also uses its E-P1 matrix. The last six match the CC0 defaults from
PENluts `33bec3cbfaa528377dc52713201a3f5c7f302eba`, revisions
3,2,2,3,3,2. For each slug in `penluts.json` load
`resources/looks/defaults/<slug>.json` and call `bake({...neutralLook(),
...look})` from `resources/js/core/{bake,look}.ts`. Compared every
integer with this output. Preview-only grain, glow, halation and
separate sharpness settings are outside the table.

To reproduce the checked-in `penluts.json` input with the sibling
checkout at that revision, redirect the following Node output to a
scratch file instead of piping it to `shasum`. The verified digest
is `70f2b0c58417c4c056ca2c5f1c1ac32c6334793cb155600c3340612e23483e7f`.

```sh
build/node/bin/node --input-type=module <<'JS' | shasum -a 256
import {registerHooks} from 'node:module';
import {readFileSync} from 'node:fs';
registerHooks({
  resolve(s,c,next) { return next(s.startsWith('.') && !/\.(json|ts)$/.test(s) ? s+'.ts' : s,c); },
  load(u,c,next) { return next(u,u.endsWith('.json') ? {...c,importAttributes:{type:'json'}} : c); }
});
const {bake}=await import('../penluts/resources/js/core/bake.ts');
const {neutralLook}=await import('../penluts/resources/js/core/look.ts');
const slugs=['portra-400','gold-200','pro-400h','kodachrome-64','velvia-50','lomochrome-metropolis'];
const rows=slugs.map(slug=>{
  const {revision,licence,look}=JSON.parse(readFileSync(`../penluts/resources/looks/defaults/${slug}.json`));
  return '  '+JSON.stringify({slug,revision,licence,...bake({...neutralLook(),...look})});
});
console.log('[\n'+rows.join(',\n')+'\n]');
JS
```

The English directory reuses the original ART string groups. Both
plain and icon-prefixed labels changed. All other 2,293 directory
entries decoded identically. Other languages keep their stock names.

## Replay

Use Node 26 with `third_party/om-emu` at
`291b4ab96180655dbcd89f1fb5f1491a1bc18c8e`. Export the isolated
fixtures into an empty lab. `build/node` and `build/toolchain` are
local links to the existing tool installations.

```sh
mkdir -p build/lab/{third_party,build}
git archive 06f7ba8908b91ff85e997a0575091fb0a2b32682 emulator tools | tar -xf - -C build/lab
ln -s "$PWD/third_party/om-emu" build/lab/third_party/om-emu
ln -s "$PWD/firmware" build/lab/firmware
(cd build/lab && python3 -I emulator/gen_e108.py)
notes='research_notes/E-P5 rendering'
image=build/e-p5-v27-bank-pasm/card/DCOLYMP/E1089999.BIN
python3 -I tools/oe.py unpack "$image"
build/node/bin/node build/lab/emulator/check_pen.mjs 108 < build/E1089999/b0.bin
E108_STILLS_IMAGE="$image" nice build/node/bin/node --test --test-name-pattern='stock installs' build/lab/emulator/e108/boot.test.mjs
nice build/node/bin/node "$notes/control.test.mjs"
nice build/node/bin/node "$notes/capture.test.mjs"
E108_DIAL=M nice build/node/bin/node "$notes/capture.test.mjs"
E108_NEUTRAL="$image" nice build/node/bin/node "$notes/routes.test.mjs"
E108_NEUTRAL="$image" nice build/node/bin/node "$notes/drive.test.mjs"
E108_NEUTRAL="$image" nice build/node/bin/node "$notes/preview.test.mjs"
E108_NEUTRAL="$image" nice build/node/bin/node "$notes/control.test.mjs"
E108_NEUTRAL="$image" nice build/node/bin/node "$notes/capture.test.mjs"
E108_DIAL=M E108_NEUTRAL="$image" nice build/node/bin/node --test --test-name-pattern='stock Natural' "$notes/capture.test.mjs"
```

From the parent `code` directory, use the shared reader in `firmware`
to compare genuine `getmodeinfo` reports. The replay calls the body
formatter at `7e34ce45`, then `python3 -I firmware/camera/pen_camera.py
snapshot e-p5` and `check` for each stock/candidate pair.

```sh
t='firmware-320/research_notes/E-P5 rendering/settings.test.mjs'
image=firmware-320/build/e-p5-v27-bank-pasm/card/DCOLYMP/E1089999.BIN
nice firmware/build/node/bin/node "$t"
nice firmware/build/node/bin/node "$t" --soft
nice firmware/build/node/bin/node "$t" --drive
nice firmware/build/node/bin/node "$t" --explicit
nice firmware/build/node/bin/node "$t" --manual
E108_NEUTRAL="$image" nice firmware/build/node/bin/node "$t"
E108_NEUTRAL="$image" nice firmware/build/node/bin/node "$t" --soft
E108_NEUTRAL="$image" nice firmware/build/node/bin/node "$t" --drive
E108_NEUTRAL="$image" nice firmware/build/node/bin/node "$t" --manual
```

### 1.W results in Program

The pinned image changed 16,094 bytes in two blocks and 16,102
container bytes. The packer, frozen MAIN checks, install over stock,
rejection of a damaged update before writes and four-block rollback
passed. The packed routing replay compared all 256 mode bytes and
variants 0,1,2,3,255. A different live selection after the shot tag
did not change the shot's processing. The special Pop Art II case
retained its two effect settings but called no blend and selected
the LEICA M curve three times.

All 28 report pairs contained 821 rows of five fields. The 19 standard
checks and six Drive checkpoints were identical to stock. Three Drive
checkpoints differed as follows:

* High then film: only the first fields of rows 35, 644, 650 and 717
  changed. Low then film: the same except 650 was already zero. The
  original expectation incorrectly assumed that forcing single would
  erase the saved burst. The effective setting changes and the saved
  choice persists. Both returns to Natural exactly matched stock.
* Film then one step right: stock chose high, 1.W chose the 12-second
  timer. Rows 0, 35, 87, 644, 650, 684 and 717 changed. The initially
  unexpected first-field change on 684 also occurred on an independent
  stock selection of the 12-second timer. That complete stock report
  matched 1.W. Returning to single matched the stock return report.
* The rule replay checked 55 native rules and fallback across 24 modes,
  four variants and all twelve Drive codes per image. Both forced HDR
  maps stayed stock. There is no variant dependency: all variants of a
  film have the same restriction.

The menu replay observed all twelve plain label reads and all twelve
icon-prefixed reads. The single-JPEG control saw the twelve original
selectors on stock. On 1.W all twelve selected their own Y data, with
three selections per exposure except two on PRO-MIST. Natural used
`7e448ac0`. The no-lens lab exercises display changes, not sensor pixels.

Four cold paired-capture runs each started and finished with Natural
and took two consecutive RAW+JPEG pairs in each of three film slots.
All 32 pairs passed. Both writers retained each film tag. Each film
used its own Y, saturation, hue, gain, matrix and WB addresses. The
two captures agreed on processing events and saved colour fields.
Only PRO-MIST blended, once per still. Its live matrix events were
checked separately because the number of frames around review varies.
Natural after each group matched the **first** stock trace, including
the fresh Y load. An immediate stock repeat can skip that load.

Normal no-lens replay checked the display interval, WB, tags, job
counts, PRO-MIST weights and return from review. It does not provide
the sensor payload. In a separate, explicitly forced exercise,
`preview.test.mjs` clears the no-payload flag at `602adcc0` for a
single job and observes the native processing calls. All twelve
selected their own curve, wheel, gain and matrix and invalidated the
cache. Eleven used the CPU 1 copy at `a087ac8c`; PRO-MIST used
`605e8c18` and the following local blend. This test ends at submission
or blend. It proves routing only. Preview agreement with JPEGs,
AF accuracy, playback, sleep/wake and actual restart remain camera
checks. No hardware settings report was available for 1.W.

### 1.X results

The pinned rebuild changes 16,089 decoded bytes across two blocks
and 16,097 container bytes from stock. The frozen MAIN checks,
installation over stock, damaged-image rejection before writes and
four-block rollback passed. The frozen `boot.test.mjs` helper
`updateFromCard` also verified a direct 1.W to 1.X update with the
two local updater paths and `damaged=false`. All four flash blocks
matched. All 24 English ART strings changed and the
other 2,293 entries decoded identically. The live picker and scrolling
menu both read the expected mixed-case names. In Program the single
JPEG run reached the twelve original recipe addresses in order.

The Manual replay failed on 1.W at the first Leica M wheel read.
All 64 paired captures passed on 1.X: 32 in Manual and 32 in Program.
Each dial position included first and repeated exposures for all
twelve films and eight Natural controls. The Program trace digests
matched the original 1.W Program run for every slot. The
test now distinguishes preparation from the interval **between** the
ORF and JPEG writers. For the eleven single-pass recipes it requires
both the dial-specific matrix job and the matching Y load in this
interval. Pro-Mist retains its distinct two-input job.

`capture.test.mjs` also tests the actual combined Cb/Cr word at
`7e231d62`, after scaling and clamping. On 1.W Leica M started with
zero but Manual reloaded Natural's `00c8009e` (158, 200) before the
ORF writer and reused it for the JPEG. On 1.X the seven-pair sequence
gave the following last writes before the JPEG writer:

| Dial | Picture Mode | Cb, Cr | Last write |
|---|---|---|---|
| M | Natural | 158, 200 | Before ORF |
| M | Leica M | 0, 0 | Between writers |
| A | Leica M | 0, 0 | Between writers |
| S | TRI-X 400 | 0, 0 | Between writers |
| P | TRI-X 400 | 0, 0 | Between writers |
| M | TRI-X 400 | 0, 0 | Between writers |
| M | Natural | 158, 200 | Before ORF |

These are firmware outputs to the image processor. The owner confirmed
the Leica M result visually in Manual. The values above are not pixel
measurements from the camera.

All 15 supplementary sensor jobs passed: the twelve films in M,
Leica M in A, TRI-X 400 in S and Metropolis in P. Each used its own
wheel, gain, matrix and Y addresses. The Pro-Mist fixture initially
stopped during a blend already running when the picker returned. It
now checks those weights but only stops on a blend after requesting
the sensor job. The 1.W control fails the same Manual Leica M test
at the wheel. The submission and no-lens limits above still apply.

The shared offline reader checked **42** complete stock/candidate
reports, each 821 rows of five fields. **39** were byte-identical.
These included all 14 new Manual checkpoints (Natural, the twelve
films and Natural again), the two flash-only restarts, cancel, the
aspect changes and the added Soft Focus case. In Manual the dial
changed the current and saved values of rows 24, 26, 43 and 108 from
3 to 6 on both builds. Returning to Natural restored Picture Mode 2,
variant 0 and kept aspect 1; rows 262 and 295 retained the Picture
Mode cursor on both. The three differences were the same high, low
and timer changes reviewed above. The independent stock timer report
again matched the candidate. These are emulator reports only.

The initial stock Manual run reached ART 10 without the stock IMG
fixture and stopped in the empty-scene histogram calculation. The
completed stock replay uses the same `stockJobs` fixture as Program.
The candidate runs without it. The picker needs the dial overlay to
expire before the first OK. Check the actual Picture Mode before
crediting a sensor job to a slot.

### 1.X mutation and coverage

```sh
python3 -I "$notes/test_bank.py"
build/node/bin/node --test --experimental-test-coverage --test-coverage-include='**/stock-jobs.mjs' "$notes/stock-jobs.test.mjs"
cd "$notes"
nice uv run --no-project --python cpython-3.12-macos-aarch64-none --with mutmut --with pytest mutmut run --max-children 2
nice uv run --no-project --python cpython-3.12-macos-aarch64-none --with coverage --with radon coverage run --branch --source=build_bank -m unittest test_bank
```

* Builder: 780/795 killed (98.1%), no timeout. Fifteen equivalent
  survivors: `recipes` 23/41/125 and `drive` 25/45/60/91/106/123/143/
  161/186/195 swap signed and unsigned formats. The pinned values
  fit both formats and produce identical bytes. `labels` 51 and
  `spec` 110 change only the case of the UTF-16LE codec name. Tests
  caught the filename-case and source-stride mutations after checking
  the actual directory entries and native rule alignment.
* The packed test killed 81/81 changes to mode bounds, caller checks,
  table addresses, selection, blending and cache decisions. The stock
  IMG fixture killed 13/13 and had full Node line, branch and function
  coverage. Five additional Drive corruptions failed as expected.
* CRAP threshold 30. Using Radon complexity and coverage.py function
  and branch coverage, the builder peaked at 8 (all nine functions
  covered). For the assembly, count conditional branches plus one in
  each linked routine, grouping the shared lookup and its local labels.
  Execution probes on the unmutated routing cases gave a maximum of
  16 for the lookup (48/48 instructions). The Y return fixture starts
  after the native call (22/23 instructions); actual captures exercise
  the call. No routine exceeded 30.
