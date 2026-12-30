# E-PL8 2.7 — fourteen SD looks

[Scope](https://github.com/Ilia/pen-ep-mods/issues/209): extend the
[six-slot camera pass](issue-196-epl8.md) to all 14 ART families. From
revision 3, a valid file should override saved variants and secondary
effects for its slot without changing the saved settings. Keep stock Fn
and the nine ratios. Use **OK → Picture
Mode**. No live reload: restart after changing the files.

## Builds: reproduce and rebuild

| Spec | Updater SHA-256 | State |
|---|---|---|
| `builds/e-pl8-v27-crops-sd-14-4.json` | `dba50ebab97b06988f271a1d9bf2adf0fe9b3467739f5b20901bfb5926c4d29f` | On camera: [11 pairs, 22 matching descriptions](#revision-4-camera-result). [Owner confirmed fallback](#revision-4-hue-and-fallback). [Rendering differences remain](#revision-4-rendering). |
| `builds/e-pl8-v27-crops-sd-14-3.json` | `964d7394b2d64414911217f581962937b78d466da003a52a6722371aa12fb37c` | Superseded (`a249330`): direct Picture Mode jobs bypass both shot builders. Lab only. |
| `builds/e-pl8-v27-crops-sd-14-2.json` | `66db8ec6837e4261e0d31a66d7939c7a62ba316a81bdf246fb59028761a5eb52` | On camera: [ART11/12 recovered, Vintage I passed](#revision-2-result). II and III stayed stock. |
| `builds/e-pl8-v27-crops-sd-14.json` | `3f4bf3600fb56269c3e556056062b2ceb0b12809faa18130be46a2c20cf23b6a` | On camera: [ART11/12 JPEG rendering failed](#camera-result). ART13 I pending. Do not use the ART11/12 files for shooting. |

Local read-only copy: `build/epl8-stages/e-pl8-v27-crops-sd-14/3f4bf3600fb5/`.
The updater is in `card/DCOLYMP/`, the fourteen inputs in `fixtures/LOOKS/`.
The spec SHA-256 is `babaeaa86230572a464eb3bdc602e8ce3a4ef9fdcb4b72cb59c8f0c1d1a29a26`.
Revision 2 uses `build/epl8-stages/e-pl8-v27-crops-sd-14-2/66db8ec6837e/`
with the same layout and identical LUTs.
Revision 3 uses `build/epl8-stages/e-pl8-v27-crops-sd-14-3/964d7394b2d6/`
and revision 4 uses `build/epl8-stages/e-pl8-v27-crops-sd-14-4/dba50ebab97b/`
with the same inputs. Keep revision 2 as the camera-tested rollback.

From the repo root with the pinned `third_party/om-emu` checkout, Node
on the path and the build gate's `build/node/bin/node`:

```sh
python3 -I tools/fetch.py e-pl8
python3 -I tools/make.py builds/e-pl8-v27-crops-sd-14-4.json
python3 -I tools/make.py builds/e-pl8-v27-crops-sd-14-3.json
python3 -I tools/make.py builds/e-pl8-v27-crops-sd-14-2.json
python3 -I tools/make.py builds/e-pl8-v27-crops-sd-14.json
```

To regenerate the spec, use the MN10300 cross tools in `build/toolchain/bin`
and `builds/e-pl8-v27-crops-exif-2.json`. The builder checks stock and
parent hashes, links the guest into empty MAIN padding and compares all
three decoded blocks against the independently linked result.

```sh
python3 -I tools/epl8_sd_bank.py --art14-live
python3 -I tools/test_epl8_crops.py CropTrials.test_art14_live CropTrials.test_art14_single CropTrials.test_art14_passes CropTrials.test_art14 CropTrials.test_sd_bank
python3 -I tools/epl8_sd_bank.py --art14-single
python3 -I tools/test_epl8_crops.py CropTrials.test_art14_single CropTrials.test_art14_passes CropTrials.test_art14 CropTrials.test_sd_bank
python3 -I tools/epl8_sd_bank.py --art14-passes
python3 -I tools/epl8_sd_bank.py --art14
python3 -I tools/test_epl8_crops.py CropTrials.test_art14_passes CropTrials.test_art14 CropTrials.test_sd_bank
python3 -I tools/test_epl8_crops.py CropTrials.test_art14 CropTrials.test_sd_bank CropTrials.test_orf_description
```

For guest tests build the parent updater first. The bounded test starts
from that parent. Native replay checks the packed candidate against the
linked parent before executing the packed image.

```sh
python3 -I tools/make.py builds/e-pl8-v27-crops-exif-2.json
node --test emulator/epl8/sd-bank.test.mjs
E126_ART_LIVE=1 node --test --test-concurrency=1 --test-name-pattern='E126 native fourteen ART: (full|mixed|empty|slow)|E126 Picture Mode: all fourteen' emulator/epl8/sd.test.mjs
E126_ART_SINGLE=1 node --test --test-concurrency=1 --test-name-pattern='E126 native fourteen ART: (full|mixed|empty|slow)|E126 Picture Mode: all fourteen' emulator/epl8/sd.test.mjs
E126_ART_PASSES=1 node --test --test-concurrency=1 --test-name-pattern='E126 native fourteen ART: (full|mixed|empty|slow)' emulator/epl8/sd.test.mjs
node --test --test-concurrency=1 --test-name-pattern='E126 native fourteen|E126 Picture Mode: all fourteen' emulator/epl8/sd.test.mjs
```

## Verification

### Revision 4

Spec SHA-256 `361ae42177cc6b3ad15d8baa26ab8376c5083a66a7dfec479dc8d8f5a41bd162`.
MAIN SHA-256 `1417e1caf5719a48c2d2649fb0ad64efdde86f714c9bbb80ce7a1aa888ad06d5`.
With the physical card fixtures on a virtual FAT16 card, revision 3
reached `+44e38a` once for every ART family while cycling Picture Mode.
Neither shot builder ran. Revision 4 adds five instructions at `+3b34e`
to set variant I in both the private job's byte at `+13` and its packed
key at `+11952`. The original colour ID stays intact. This runs after
the ART class, ownership and accepted-file checks. The other changes
are relocations.

The packed gate and all 30 bounded tests passed. The direct-job test
checks 4,080 combinations of ownership, mask, class, ID and variant.
Using all 14 archived inputs, the guest returned the expected image
curves for 42 selections (I/II/III) and all 126 descriptions matched.
All five builder checks passed. Native full, slow, mixed and empty
cards completed in 167.06, 8514.67, 164.82 and 108.19 simulated ms.
The first three-card Picture Mode check hit the host `maxMs` limit
without a guest fault. The isolated rerun through `heavy.sh` passed
all 14 independent label comparisons with the same limits.

For a further native run, the emulator injected III and effect bits
`0xbfc0` into each copied ART job at `+44e2e6`. At `+44e4c5` all 14
jobs had the original ID, variant I in both copies and the tested
effects cleared. The bank mask was `0x3fff` and 641 frames ran. These
were synthetic inputs to the real guest path, not camera captures.

The revision 4 increment caught 35/35 targeted mutations: six guest,
ten linker, ten builder/CLI, six selection and three replay changes.
All five added instructions ran. The linker had 100% line and 96.97%
branch coverage. The highest measured CRAP was 13.48 for the Python
builder on the new mode alone, below 30.

### Revision 4 settings regression

Stock E126 1.1 and pinned `e-pl8-v27-crops-sd-14-4` matched at **14/14
checkpoints** on 14 native boots in total. The emulator called MAIN
`+291007` at idle and captured the guest's formatted text at `+1eb9`.
All 28 reports passed `snapshot e-pl8`: IDs 0–851 and 1000–1016, five
values each. The shared reader at `53700a4` passed all 40 `check`
comparisons, including the 14 direct stock/candidate comparisons.

Run from this worktree with the [shared reader](../../emulator/epl8/README.md#compare-settings-before-staging-or-merging)
in the main checkout, the stock container, packed revision 4 and its
`e-pl8-v27-crops-exif-2` parent available:

```sh
../.pen-heavy-tools/heavy.sh env PEN_CAMERA=../firmware/camera/pen_camera.py E126_ART_LIVE=1 UV_THREADPOOL_SIZE=1 node --test --test-concurrency=1 --test-name-pattern='E126 settings:' emulator/epl8/sd.test.mjs
```

The test uses the same Japanese M-mode starting state, menu contacts
and FAT16 fixtures on each build. The following transitions were reviewed
on stock before testing the candidate. Each change below affected **both
current and user values**. All other rows and the remaining three values
of each changed row stayed identical. Unnamed settings are listed by ID.

| Checkpoint | Expected and observed |
|---|---|
| Idle twice, highlight ART14 II, MENU out of Filter Type | No change |
| Confirm ART14 II and the first Add Effect | Picture Mode 2→122, 362 0→2, 394 and 397 0→1, Filter Type 1→2, Add Effects 0→1 |
| OK → UP → INFO → RIGHT | 262 6→111, 294 9→111, ART14 hue 0→1 |
| OK, then restart with all looks | No further change |
| Confirm ART13 III and the first Add Effect | Picture Mode 122→121, 362 2→3, ART13 Filter Type 1→3, Add Effects 0→1; ART14 choices retained |
| Restart on ART13 with all looks | No change |
| Restart separately on ART13 and ART14 with both files absent | No change; mask `0x0fff` |
| Restart on ART13 with bad magic, or ART14 with a truncated file | No change; masks `0x2fff` and `0x1fff` respectively |

The full mask was `0x3fff`. Restarts used the emulator's saved 192 KiB
RAM banks. This checks settings independently of the effective job
variant. It cannot establish a physical power-off save, full rendering
parity or the [four fallback JPEG/ORF pairs](#revision-4-hue-and-fallback).

The first coverage run hit the host's 180 s session timeout. Allowing
45 s per extra `REPORT` let the instrumented run finish. The settings,
remount, shooting display and native TAKE regressions all passed.
Targeted mutation testing caught 12/12 emulator and 6/6 regression
changes, with no survivors. Maximum CRAP was 7 from V8 line coverage.

### Revision 3

Spec SHA-256 `058467a554ddbef788624d604267ea5292c7cea881f369883a08afa31e525694`.
MAIN SHA-256 `b03e9474c485600df447e56990792b3be1aa8805e7c2f8cc1ee64f37c55325e8`.
The revision 2 loader and white-pass handlers remain in place. The
builder appends 619 bytes and installs eight five-byte jumps. Each
decision requires the active ownership word and the corresponding bit in
the accepted mask. A valid file need not have a label.

* The request builders at `+49ca65` and `+4aceda` send variant I
  with the original colour ID. Neither writes the source shot. Stock
  output-mode exceptions still take priority.
* The processing job at `+44e38a` has already cleared bits 17 and 18.
  Clear bits 6–13, 15 and 19 in its private copy, skip the implicit
  focus, toy, miniature and Vintage assignments, and rejoin stock
  pass cleanup. ART5 still uses the stock monochrome assignment.
* `+469e77` skips the Partial Color hue table for I/II/III. `+475e7d`
  skips a separate type II filter. `+4742bf` clears the Vintage matrix
  flag and `+475d48` uses the ordinary tone branch.
* `+4a620e` sets variant I and clears the Add Effects enable and nine
  switches in the shot before Olympus builds the MakerNotes. This keeps
  the existing family, effect-detail and ORF checks in the description
  writer. MakerNotes report the effective first variant, not the saved
  setting. These hooks do not edit menu availability or write preferences.

The packed build gate, four builder checks and 26 bounded tests passed.
Replay compared both request builders, the resulting job flags and
MakerNotes against revision 2 with full, alternating, rejected, empty
and stale banks. It exercised all 14 IDs, the ID gap and variants
0–3, checked names in all three output paths and repeated the 224
white-pass comparisons. Seven packed native starts passed. Full, slow,
mixed and empty cards completed in 167.06, 8514.67, 164.82 and 108.19
simulated ms (56, 56, 54 and 28 reads). The other three starts compared
all 14 Picture Mode screens on empty, full and alternating cards.
The archived input files passed 42 variant requests and image curve
checks and 126 descriptions. Scoped mutation checks caught 86/86
changes: 59 guest, eight linker, ten builder/CLI, six selection and
three replay. All 170 added instructions ran. No changed function
exceeded CRAP 30.

The emulator does not develop a photograph. The test covers specific
branches, not every possible native processing stage. In particular,
Key Line and Watercolor still run their white passes. Check for residual
processing on the camera and compare live view with the saved JPEG.

### Revision 2

Spec SHA-256 `43092758df3972489d8411da288c33e0969d33f401ce7148db7c5d79be47aa48`.
MAIN SHA-256 `d1f9cbffabbb0e260c22994550f90a3ad88b587ae76762a4235b8d5239f1289d`.
Only the operation at `+3a400` changes. Two nine-byte return blocks
at `+3a879` and `+3a8aa` jump to 62 bytes at `+3b250`–`+3b28d`.
That keeps the loader, all other slots, wheels, menu and EXIF in place.

The stock routine at `+476dff` packs the request. `+476e2e` points
`a1` at the pass code at `+12`, distinct from attributes at `+14`.
Key Line uses the stock constant-white table and caller flag for pass
`0x501`. Watercolor uses the custom curve for `0x601`, attribute bits
`11:8` equal to 1 or bits `7:4` equal to 4. It uses the stock white
path for all other cases reaching the hook. Both white paths jump to
`+47713f` for the original flag store and return. Missing and alternate
requests still enter the stock lookup.

The bounded replay compares 224 requests with and without the files:
two families, seven pass codes, eight attribute words and two variants.
It checks the returned pointer, the caller's byte and adjacent guards,
and the stack. The camera must establish which passes it actually uses
and whether the LUT changes the saved image.

All 23 bounded tests and three builder checks passed. The packed
image passed reset, peaking, crop, release, tone and EXIF replay.
Native full, slow, mixed and empty starts matched the original trial's
read counts and completion times below. A native virtual card with the
actual fourteen fixtures selected `0x3fff` and showed `SD DARK 13`.
In that live control panel INFO did not expose the variant. Separate
menu replay with an empty card showed the **Filter Type** selector
and confirmed that three OK presses return to Shooting Menu 1.

Targeted mutation checks caught 25 guest, 9 builder/CLI, 7 linker,
4 boot selection and 3 packed replay changes. All 21 new executable
instruction sites ran. The linker module had 100% line and 96.49%
branch coverage. The pass selectors have complexity 2 and 4.

### Original fourteen-slot build

The packed MAIN digest is `7a488dd167f85b523c04fbc657616132b2e3abdefaf748f74f735f5d56575ceb`.
The build gate checked the reset prefix, peaking, crops, release, tone
and description serialisation. The three builder tests reproduced this
spec, revision 4 and the earlier ORF correction.

The bounded guest suite passed 21 tests. It exercised all files, no
valid files, alternating masks and each file alone. It checked the
14 first variants, 28 alternate requests, original fallback destinations,
English labels and icons, unrelated English IDs, other language tables,
short reads, failed closes, masked ORF and JPEG outputs, user text,
loss of ownership and an unnamed 528-byte file after a longer file.
These tests inspect addresses and serialised bytes, not rendered photos.

Nine native starts of the packed updater passed on virtual FAT16 cards.
The three Picture Mode runs compared the firmware-rendered screens
with no files, all files and alternating files. Each of the 14 screens
changed with its file and matched the corresponding control without it.

| Startup case | Delay per queued read | Reads | Guest completion |
|---|---:|---:|---:|
| All 14 | 1 ms | 56 | 167.06 ms |
| All 14 | 150 ms | 56 | 8514.67 ms |
| ART14 only | 5 ms | 30 | 286.55 ms |
| Mixed, mask `2555` hex | 1 ms | 54 | 164.82 ms |
| Original ART5 only | 1 ms | 30 | 138.23 ms |
| Empty LOOKS | 0 ms | 28 | 108.19 ms |

The first ART5 run exceeded the host timeout during a load-related
pause. The isolated rerun passed. The slow case shows why an early shot
may precede selection. The test waits for completion before opening the
menu. These times are simulated, not measurements of the physical card.

Separately, the packed guest selected all fourteen local camera fixtures
and serialised their names for all three output types with initial pool
words `4` and `104` hex. The latter models the observed exFAT allocation,
not a full exFAT boot.

Scoped source mutations: 47 guest, linker and replay changes, six
builder changes, three boot-selection changes and four packed-gate
changes were caught. No survivors. Maximum production CRAP was 25
for the two new dispatch paths (90/90 and 108/108 guest instructions).

## Routing and fallback

The loader tries `LOOKS/ART1.LUT` through `LOOKS/ART14.LUT` in numerical
order with no leading zeros. It still uses one 16 KiB reservation, the
revision 4 buffered reader and the same lock and publication rules. Each
read closes before the next file reuses the staging buffer. Offsets in
slot 42: curves `+0000`, wheels `+1c00`, ART1 matrix `+1e20`, 16-bit
acceptance mask `+1ff4`, labels `+2000`, path `+2300`, input `+2400`.
The status messages on the ART5 row are gone.

| ART | Family | Colour ID | Effect | English plain / icon ID |
|---|---|---:|---:|---|
| 7 | Diorama | 106 | 9 | 61 / 603 |
| 8 | Cross Process | 107 | 10 | 60 / 582 |
| 9 | Gentle Sepia | 108 | 14 | 63 / 650 |
| 10 | Dramatic Tone | 109 | 20 | 62 / 583 |
| 11 | Key Line | 119 | 25 | 1584 / 1585 |
| 12 | Watercolor | 120 | 33 | 1849 / 1850 |
| 13 | Vintage | 121 | 36 | 1161 / 1163 |
| 14 | Partial Color | 122 | 39 | 1162 / 1164 |

MAIN `+476f6b` and `+4751d8` select private curves and colour wheels
only for the eight exact first-variant requests with a published file.
Every miss replays the displaced stock instructions. ART1–6 retain their
existing built-ins and ART5's two grain passes. A missing or rejected
ART7–14 file leaves Olympus processing and names in place. An accepted
unnamed file changes rendering but retains the original name. Only
English plain and icon rows change. Other effects, including selective
colour, blur, grain and outlines, may still affect the result. This is
the 2.7 LUT1 format, with the same limits on matrix, white balance,
radial gain and adjustment fields as the six-slot loader.

`+21aa62` reads parameter `44c1` into shot byte `+18889`. `+49ca6d`
normalises zero to I for processing. In the MakerNote writer at
`+4a620e`, Soft Focus, Light Tone and Gentle Sepia have fixed effects.
Accept zero as well as one for those three only. Require the matching
effect pair and ART ID, or the exact cleared ART pair on ORF type 2.
Keep user descriptions. The [ART2 and ART4 correction](issue-199-epl8.md)
passed in both formats on camera.

## Camera result

The updater and all fourteen test files matched the archive after
remounting the card. The owner confirmed **OK → Picture Mode** showed
`SD DARK 7` through `SD DARK 14` in ART7–14. This confirms the eight
new English menu names on the camera. On return the updater and all
fourteen fixtures still matched their pins.

### First ordered set

`PC280271`–`PC280284`: 1/45 s, ISO 1600, 4608×3456 JPEG, 4640×3472
RAW and crop `(0,0,4607,3455)` throughout. Both 32-byte descriptions
matched the padded card name exactly for all 13 first variants tested.
The other pair used Vintage II. The ORFs retained the JPEG's effect
pair at `0x052f` with the first ART pair cleared.

| ART | Pair | Description in both | Mean JPEG luma | JPEG / ORF SHA-256 prefixes |
|---|---|---|---:|---|
| 1 | PC280271 | SD LEICA M | 115.38 | `084ed5bd40b2` / `0e01793600df` |
| 2 | PC280272 | SD DARK | 55.95 | `4817cb5f59e2` / `c2c5d19fdc12` |
| 3 | PC280273 | SD ORANGE TEAL | 112.59 | `53a7f3bb69c7` / `dec91090be63` |
| 4 | PC280274 | SD DARK 4 | 71.78 | `06a152dbc6cb` / `88d3994637b0` |
| 5 | PC280275 | SD TRI-X | 141.31 | `accb602baf5c` / `6bea96efcdae` |
| 6 | PC280276 | SD CINE 800 | 92.10 | `e4b267fe3ad3` / `13c88f940d58` |
| 7 | PC280277 | SD DARK 7 | 56.65 | `57c31ed9a668` / `5db793c9c659` |
| 8 | PC280278 | SD DARK 8 | 57.29 | `c581d1b3bf72` / `014db4cd198d` |
| 9 | PC280279 | SD DARK 9 | 56.18 | `e245f2f570a5` / `ce12ec09c4ab` |
| 10 | PC280280 | SD DARK 10 | 63.34 | `a5ae84008b8b` / `4c8b7ea9bc65` |
| 11 | PC280281 | SD DARK 11 | **0.00** | `d0f3d72bb544` / `19b3c35ab471` |
| 12 | PC280282 | SD DARK 12 | **6.07** | `071f50eaf769` / `f731701baa9f` |
| 13 | PC280283 | OLYMPUS DIGITAL CAMERA | 148.79 | `410aa753a3bd` / `286b1bad1b45` |
| 14 | PC280284 | SD DARK 14 | 56.93 | `25d2f1f13589` / `c2faa5646829` |

Using the [RAW matching method](../releases/e-pl8-v27-sd-bank-test.md#revision-4-art4-control)
over the full frame, ART2 and ART4 gave 0.498 and 0.500 against
`PC280265` and `PC280267` (83 bins). Against the full-strength ART3
control `PC280273`, ART7/8/9/10/14 gave 0.502/0.511/0.502/0.584/0.502
(88 bins). ART10 has a different tonal response. ART14 retained very
little colour. A half-brightness result alone does not prove colour parity.

**ART11 and ART12 failed.** Every decoded ART11 JPEG channel was zero.
ART12 gave 0.039 of ART3 at matched RAW brightness. Both ORFs developed
normally in rawpy, with half-size RGB percentiles 1/50/99 of 8/57/248
and 7/57/248 respectively. Their embedded previews were also normal.
In bounded packed replay starting at `+476f55` with `[a1]=0x501`,
both stock paths set the byte pointed to by `[sp+4]` to 1 and return
the constant 1023 table at `+5d3740` via `+47713f`. With the LUTs
selected, the hook bypasses that write and returns a 6–504 curve.
This is a lead; the actual camera pass sequence is unknown.

ART13 recorded family 36 and effect 37. Stock `+4a6541` and guest
replay map Vintage I/II/III to effects 36/37/38. Preserving the stock
description and processing for II is expected.

### No-flash control

Removed the verified updater and ART7–12/14 test files. Kept ART1–6
and ART13, mask `0x103f`. Verified the seven files after remounting;
all 507 DCIM files retained their sizes and timestamps. Ejected the card.
The returned card held the same seven files, no updater and 523 DCIM
files. All eight new pairs had `OLYMPUS DIGITAL CAMERA` in JPEG and ORF.

| ART | Pair | Effect | Mean JPEG luma | JPEG / ORF SHA-256 prefixes |
|---|---|---:|---:|---|
| 7 | PC280285 | 9 | 112.45 | `7891e55cb54d` / `9f595ecff9b8` |
| 8 | PC280286 | 10 | 111.16 | `f62e28bd61fa` / `919caa7d513b` |
| 9 | PC280287 | 14 | 85.97 | `7add9c9cbcf8` / `1fa593b4a6d5` |
| 10 | PC280288 | 20 | 125.25 | `876197c4ba50` / `af74a4cd53f1` |
| 11 | PC280289 | 25 | 138.81 | `ec6ff8263cf3` / `e5c59887e7ab` |
| 12 | PC280290 | 33 | 240.25 | `3f48040e2381` / `d3ed68336cda` |
| 13 | PC280291 | 37 | 148.98 | `f340b2ca96fb` / `9a7ae9b25766` |
| 14 | PC280292 | 39 | 115.17 | `473cd91f22c1` / `2c282b912004` |

Both failed JPEGs recovered with their files removed on the same
firmware. ART13 again recorded Vintage II, with 1.003 times the JPEG
luma of `PC280283` at matched RAW brightness. This checks alternate
fallback with the file present. It does not test Vintage I.

## Revision 2 camera test

Use the same fourteen fixtures as the first set. Keep revision 4 and
official 1.1 available for recovery. Follow the [update procedure](../releases/e-pl8-v27-sd-bank-test.md#update-procedure)
with a charged battery. After a normal restart, check Picture Mode.
Stop on a reset, hang, write error or failed playback.

1. In 4:3 RAW+JPEG, keep the lighting, framing and exposure fixed.
   Shoot ART3 as the full-strength reference, then ART11 I and ART12 I.
   Check for visible detail in both saved JPEGs.
2. Shoot all three ART13 variants in order, I, II and III. Use
   **MENU → Shooting Menu 1 → Picture Mode → ART13 → RIGHT →
   Filter Type → RIGHT**. Choose with UP/DOWN, then press OK three
   times. The shared menu label alone does not identify the variant. Check effects
   36/37/38 and expect `SD DARK 13` only for 36.
3. Return the card. Compare ART11/12 against the [no-flash controls](#no-flash-control)
   and the ART3 reference at matched RAW brightness. Require evidence of
   the custom curve as well as a usable JPEG and correct descriptions.
   If the native effects obscure the result, compare a second curve in
   the same slots after a normal restart.

## Revision 2 result

All seven pairs decoded at 4608×3456 JPEG and 4640×3472 RAW, 1/60 s,
ISO 1600. Both descriptions matched in every pair. Stock means
`OLYMPUS DIGITAL CAMERA`. The ratio compares median JPEG luma at matched
RAW levels against `PC280293` over 91 shared bins.

| Capture | Selection | JPEG and ORF description | Mean luma | Ratio |
|---|---|---|---:|---:|
| PC280293 | ART3 | SD ORANGE TEAL | 114.93 | 1 |
| PC280294 | ART11 | SD DARK 11 | 68.59 | 0.563 |
| PC280295 | ART12 | SD DARK 12 | 122.91 | 0.960 |
| PC280296 | ART13 as found: II (37) | Stock | 150.15 | 1.371 |
| PC280297 | ART13 I (36) | SD DARK 13 | 69.93 | 0.677 |
| PC280298 | ART13 II (37) | Stock | 150.52 | 1.371 |
| PC280299 | ART13 III (38) | Stock | 118.65 | 1.010 |

Against their own no-file controls `PC280289/290`, ART11/12 measured
0.508/0.504 over 84 shared bins. Both saved detail and applied the
half curve. Their different ratios against ART3 show that identical
files alone do not guarantee identical rendering. All fourteen first
variants have now saved their names in both formats across the two
builds. This set did not include ART14.

## Stock controls for accepted files

Revision 4 leaves the controls visible. The following is a reference
for disabling controls, not a change to that build. [Asclepius
v0.1](https://github.com/ClockworkIdiot/Asclepius_E-PL8/tree/a41b22cd624216a4f09e9182839d4c7565d1650e)
uses the same E126 1.1 MAIN (`14c68eba…`). Its [Picture Mode
tables](https://github.com/ClockworkIdiot/Asclepius_E-PL8/blob/a41b22cd624216a4f09e9182839d4c7565d1650e/FW_Builder/lib/epl8_plumbing.py#L219-L251)
add separate entries based on ordinary modes. Its [tone
hook](https://github.com/ClockworkIdiot/Asclepius_E-PL8/blob/a41b22cd624216a4f09e9182839d4c7565d1650e/FW_Builder/tools/look_engine.py#L50-L56)
explicitly skips ART words. Its [camera test](https://github.com/ClockworkIdiot/Asclepius_E-PL8/blob/a41b22cd624216a4f09e9182839d4c7565d1650e/docs/TESTING.md)
therefore does not establish SD loading or suppression in these slots.
The two builds also use MAIN `+3a400` for different purposes:
Asclepius `LUI` starts where our 4,358-byte SD code starts.

Checked against decoded stock `b0.bin` (offsets below are relative to
`0x7d971020`). The service descriptor at `+33a868` has 23 rows. Pair
the first word of each 64-byte row at `+3331b0` with the corresponding
32-bit GUI value at `+32adac`. Do not index the mask by GUI value or
by colour ID directly.

For **Shooting Menu 1 → Picture Mode**, controller page 3 at `+be67a8`
points to 21 RIGHT transitions at `+be2eb4`. For each ART row, match
its argument (`+16`) to the first word of the 24-byte records starting
at `+cb0498`. These give controller pages 11–24 and view pages 39–52.
Read each controller's RIGHT list (pointer/count at `+20/+24` in
36-byte records) and cross-check the item IDs against the view rows
at `+ce0df4` onwards. The high halfword at row `+4` identifies the
English label: 760 and 763 resolve to Filter Type and Add Effects at
`b1 +547ec0` and `+547f24`. IDs below are decimal.

| ART | GUI | Colour | Filter Type | Add Effects |
|---|---:|---:|---:|---:|
| 1 | 8 | 100 | 363 | 370 |
| 2 | 9 | 101 | — | 374 |
| 3 | 10 | 102 | 366 | 375 |
| 4 | 11 | 103 | — | 378 |
| 5 | 12 | 104 | 364 | 371 |
| 6 | 13 | 105 | 365 | 372 |
| 7 | 14 | 106 | 595 | 379 |
| 8 | 15 | 107 | 367 | 376 |
| 9 | 16 | 108 | — | 377 |
| 10 | 17 | 109 | 368 | 373 |
| 11 | 18 | 119 | 369 | 380 |
| 12 | 19 | 120 | 468 | 467 |
| 13 | 26 | 121 | 658 | 659 |
| 14 | 27 | 122 | 660 | 661 |

ART5 and ART10 also have Color Filter and Monochrome Color
(461/463 and 462/464). ART14 has a separate hue control: the [two
INFO paths](https://github.com/ClockworkIdiot/Asclepius_E-PL8/blob/a41b22cd624216a4f09e9182839d4c7565d1650e/FW_Builder/tools/gen_caves_v43a.py#L1299-L1303)
at `+9db4f8` and `+9db9d5` both compare GUI value 27 and check item
662. Disabling the two menu rows alone would miss those paths.

The [menu matcher](https://github.com/ClockworkIdiot/Asclepius_E-PL8/blob/a41b22cd624216a4f09e9182839d4c7565d1650e/FW_Builder/tools/gen_caves_v27e.py#L4-L13)
at `+947eb1` stores the highlighted value, which can differ from the
active Picture Mode. Check the row's own slot against the accepted
mask and ownership. The [row availability example](https://github.com/ClockworkIdiot/Asclepius_E-PL8/blob/a41b22cd624216a4f09e9182839d4c7565d1650e/FW_Builder/tools/gen_caves_v35v.py#L9-L25)
uses a mode 2 query, separate from mode 1 which writes settings.
Stock `+26eb88` calls `+273d24`; the evaluator at `+27381b` saves the
mode at `sp+32` before looking up the item. None of the 29 detail
items above or item 662 appears as a primary key in the 155 stock
rules at `+307b48`. Picture Mode itself (111) does have a rule.

**Stock emulator result:** the Asclepius mode 2 rule alone would miss
both ART pages in this trace. With `--card blank` in menu boot, press
`MENU RIGHT DOWN DOWN RIGHT UP UP UP UP`, then `RIGHT RIGHT MENU DOWN
RIGHT MENU MENU DOWN RIGHT RIGHT MENU DOWN RIGHT`. No OK is needed.
At `+947eb1`, read the controller page (`u16` at `[sp+16]+72`) and
highlighted value (`d0`). The pairs were `3:26 → 23:658, 23:659` and
`3:27 → 24:660, 24:661`. This identifies the highlighted slot before
opening either detail page, without selecting the mode.

The same run traced `+26eb88`, `+273d24`, `+27381b` and `+273dd6`.
All four saw mode 2 for Picture Mode (111), but none saw mode 2 for
658–661. Opening Filter Type reached mode 0 for 658 and 660; opening
Add Effects did not query 659 or 661 at these sites. For a loaded
slot, test gating the RIGHT transition separately from selection by
OK. This result does not establish how to grey out a row.

Before changing the UI, check navigation when every row would be
disabled, MENU cancellation, both INFO paths and restoration after a
restart with missing or invalid files.

### Other rendering checks

* Stock calls `+476ce1` (colour) and `+477427` (tone) back to back
  at `+477cd9` and `+477ce0`. The [colour stage
  notes](https://github.com/ClockworkIdiot/Asclepius_E-PL8/blob/a41b22cd624216a4f09e9182839d4c7565d1650e/FW_Builder/tools/gen_caves_v41a.py#L18-L28)
  describe a separate upload flag. If changing a look leaves stale
  colours, compare the final job and upload flags across transitions,
  in addition to checking the curve returned by our lookup.
* The [lens correction
  check](https://github.com/ClockworkIdiot/Asclepius_E-PL8/blob/a41b22cd624216a4f09e9182839d4c7565d1650e/FW_Builder/tools/gen_caves_v40c.py#L6-L11)
  at stock `+4501f4` reads `job+11952` independently of Add Effects.
  Its ART allowlist is I for ART1–4 and II for ART1/3. Clearing effects
  does not make all ART jobs identical to Natural. This is not evidence
  that lens correction caused the observed brightness differences.
* [RAW Data Edit](https://github.com/ClockworkIdiot/Asclepius_E-PL8/blob/a41b22cd624216a4f09e9182839d4c7565d1650e/FW_Builder/tools/gen_caves_v38c.py#L4-L15)
  uses separate preview and save requests. Check the resulting file
  as well as the preview if testing that path. The current capture
  results cover the original JPEG/ORF pair.

## Revision 4 camera test

Use the archived 14 fixtures and the [update procedure](../releases/e-pl8-v27-sd-bank-test.md#update-procedure).
Use a charged battery. Stop on a reset, hang, write error or failed
playback. Keep 4:3 RAW+JPEG, exposure, framing, lighting and white
balance fixed. Include red, green and blue objects and fine detail.

1. Shoot ART3, then ART11 and ART12. Check for detail in both JPEGs.
2. In **MENU → Shooting Menu 1 → Picture Mode → ART13 → RIGHT →
   Filter Type → RIGHT**, choose I, II, III in turn. Confirm with OK
   three times and shoot each. Repeat on ART14, changing the selected
   hue between shots. The menu may still offer the controls. Expect a
   consistent result within each group, full colour for ART14, and
   `SD DARK 13` / `SD DARK 14` in both formats. Leave III selected.
3. Shoot one other loaded slot with Add Effects off, then with a
   conspicuous effect enabled. Record the slot and effect. Compare
   live view, review and playback. Return the card for RAW matching.
4. Without reflashing, remove just the tested files and restart. Verify
   the saved variants and effects work again and an adjacent valid
   file still loads. Repeat with a malformed file. Restore the originals
   from the archive and restart.

## Revision 4 camera result

`PC290300`–`PC290310`: all 14 files and the updater on the returned
card matched the archive. All 22 ImageDescription fields matched the
corresponding SD name, including padding. Every pair had crop
`(0,0,4607,3455)` and identical 20-word `0x052f` values in both
formats, with zeroes after the first two words. JPEG `0x0529` matched
the first four words and ORF `0x0529` was clear as expected.

| Pair(s) | Test order | Description | `0x052f` first two words |
|---|---|---|---|
| PC290300 | ART3 | SD ORANGE TEAL | 3, 1280 |
| PC290301 | ART11 | SD DARK 11 | 25, 4352 |
| PC290302 | ART12 | SD DARK 12 | 33, 4352 |
| PC290303–305 | ART13 I/II/III | SD DARK 13 | 36, 4352 |
| PC290306–308 | ART14 I/II/III | SD DARK 14 | 39, 4352 |
| PC290309–310 | ART1 Add Effects off/on | SD LEICA M | 2, 1280 |

The order describes the requested selections. The recorded effect is
the effective variant, so it cannot independently prove the original
menu choices. No deliberate hue change was reported. All shots were
f/2.8, ISO 1600 and Auto WB. `PC290304` and `PC290310` used 1/10 s;
the rest used 1/15 s.

### Revision 4 rendering

All 16 pairs `PC290300`–`PC290315` decoded: 4608×3456 JPEG and
4640×3472 Bayer array. Used the [RAW matching method](../releases/e-pl8-v27-sd-bank-test.md#revision-4-art4-control)
over the whole 4:3 JPEG, starting at the ORF crop origin `(8,8)`.
The ratio is the median of the JPEG luma ratios at matched RAW levels.

| Comparison in test order | Pair suffixes | Shared bins | Ratio |
|---|---|---:|---:|
| ART13 II / I | 304 / 303 | 79 | 1.00034 |
| ART13 III / I | 305 / 303 | 78 | 0.99745 |
| ART14 II / I | 307 / 306 | 78 | 0.99426 |
| ART14 III / I | 308 / 306 | 77 | 0.99795 |
| ART1 on / off | 310 / 309 | 80 | 0.99875 |

Within each group, the results support one effective look. Both ART1
JPEGs were monochrome. The files do not identify which Add Effect was
selected. For a separate colour check, grouped the same blocks by
RAW brightness (bin index divided by three, rounded down) and both
white-balanced R/Y and B/Y in steps of 0.1. For groups with at least
15 blocks per image, compared median JPEG `(R-Y,G-Y,B-Y)` by the largest
absolute channel difference. The median difference for the four variant
comparisons was 0.57, 0.62, 0.37 and 0.30 levels respectively out of 255.

**The same LUT still renders differently across families.** ART11–14
have identical half-strength curves and wheels. Their first shots gave
0.595, 1.461, 0.716 and 0.480 times ART3 at matched RAW brightness.
ART11 retained pronounced outlines and ART12 was very flat (1st/50th/99th
JPEG luma percentiles 109/123/126). ART13 had strong blue shadows;
ART14 retained mainly warm colours. ART14 / ART13 measured 0.622 over
79 bins, with a median colour difference of 23.85 levels across 147
groups. Variant consistency does not establish neutral rendering.

### Revision 4 hue and fallback

`PC290311`–`PC290314` recorded `SD LEICA M` in both formats.
`PC290315` recorded `SD DARK 14` and effect 39 in both. The fourth
word of `0x052f` changed from 0 on `PC290306`–`308` to 5 on `PC290315`.
Stock `+4a6577` reads shot byte `+18192` and copies it to `+6` in
the ART record. The owner saw no effect from changing the hue. The
files confirm the selection changed. `315 / 306` measured 1.027 over
82 bins and a median colour difference of 0.94 across 104 groups, but
the scenes and exposure differed. This does not prove full colour.

With the owner's permission, renamed just `ART13.LUT` and `ART14.LUT`
to `.OFF` for a normal restart. After a read-only remount, all 14
files matched the archived bytes, 12 retained `.LUT` names (expected
mask `0x0fff`), and the updater matched its pin. All 569 DCIM files
retained their names, sizes and modification times.

Start normally without holding OK. Shoot ART12, ART13 and ART14
without changing their settings, then a second ART14 with a different
hue. In **OK → Picture Mode**, highlight Partial Color in the live
strip, press **INFO** and turn the control dial. Check for `SD DARK 12`,
stock Vintage and Partial Color, the saved variants and a visible
change in the selected colour. Keep both colours in the frame.

The owner confirmed the stock effects returned. The four fallback
pairs still need checking for the saved variants, hue and neighbouring
ART12 name. This test covered absent files, not malformed ones.

## Camera test

The local test set is `build/e-pl8-v27-crops-sd-14/fixtures/LOOKS/`.
ART1–6 reproduce the returned `PC280270` card, including **SD DARK**
and **SD DARK 4**. For each new slot copy the archived revision 4
ART3 file, halve each unsigned 16-bit curve entry at offset 16 (round
down), and replace the 16 bytes at offset 706 with the zero-padded
ASCII string `SD DARK n` for n = 7…14. These intentionally use the same
half-strength curve and colour wheels, so differences between them
help identify remaining native effects.

1. Keep the previous six-slot revision 4 and stock 1.1 recovery images
   available. Check normal startup and restart. Stop if the camera hangs,
   restarts unexpectedly or cannot save.
2. Use English, 4:3, RAW+JPEG and constant light. In **OK → Picture Mode**
   choose variant I where available. Check the 14 card names in order.
   Photograph the same scene once per slot, keeping exposure and white
   balance fixed where possible. Include colour, a neutral area and detail.
3. Check review and playback. Return the card for decoding the pairs.
   Check ART2 and ART4 names in both formats and the new eight curves
   against matched RAW levels. Record any extra Olympus effects.
4. Without reflashing, remove the additional eight files and restart.
   Compare the same eight shots with the stock names and rendering.
   Check one alternate variant, saved selection, and that the first six
   files still load. Check a mixed card including an invalid new file
   and a valid ART14 file.
