# E-P5 2.7: nine aspect ratios

Setting 271 keeps 4:3, 16:9, 3:2, 1:1 and portrait 3:4 in native order.
The new choices are 5:4, 2:1, 21:9 and 65:24. The complete value list
is `1,3,2,4,9,5,6,8,7`. The stock list at `0x7E54795A` stays intact.
Changing only the setting produced a 4320×3456 file but left the popup
on 3:4 and the menu row blank. The popup, size labels, menu row and
shooting display use separate lookups.

## BODY 1.A observations

The first packed trial used 144 operations. MENU, RIGHT, UP, UP, RIGHT,
then four UP presses, OK and MENU selected 5:4. One DOWN instead of
four UP on subsequent visits stepped through the other additions and
wrapped to 4:3. The popup and row showed the new labels. RAW still read
4608×3456. The shooting badge was blank.

| Choice | Live origin | First review | Second review | JPEG and EXIF |
|---|---|---|---|---|
| 5:4 | 16,0 | 600×480 | 563×480 | 4320×3456 |
| 2:1 | 0,80 | 720×360 | 720×240 | 4608×2304 |
| 21:9 | 0,103 | 720×308 | 720×175 | 4608×1976 |
| 65:24 | 0,122 | 720×265 | 720×130 | 4608×1704 |
| 4:3 | 0,0 | 640×480 | 640×480 | 4608×3456 |

The second review operation receives the first rectangle. These are
native scaler results, not measurements of encoded pixels. The lab
supplies synthetic statistics and models JPEG registers without encoding
an image. Playback, optical framing and physical operation remain unverified.

## BODY 1.B: separate display paths

The native MENU exit publishes a 34-byte message (group 43). The
aspect byte at +15 comes from the first lookup at `0x7EADF56D`.
Both searches use the same count; keep the second field zero for new
values. The alternate lists still omit 4:3. Live Control has its own
producer at `0x7EA37CA9`. The three badge switches use the display
code, not the setting ID. The new bitmap directory keeps all 3,328
original entries, including the null entry, then adds four normal and
highlighted pairs in the E108 palette.

Extending only the sidebar let `OK DOWN DOWN` reach a null object at
`0x7EACC2D2`. The scrolling strip has its own count and two tables
at `0x7EDABB40`. Its native square and portrait rows are in the
opposite order to the sidebar. After extending both, all nine inspected
Live Control screens matched through wrap in both directions. The
65:24 badge and full shooting panel matched after starting from saved
RAM once to commit the settings, then restarting from flash alone.

The packed trial saved ten JPEG records in one boot: all nine choices
and 4:3 again. The guest used the expected live origins, review areas
and recording sizes, and earlier files stayed byte-identical. The
TIFF reader followed `0x927C` and the Olympus `0x2040` IFD. Each
JPEG had the chosen ID twice in `0x1112` and the complete cropped
image in `0x1113`. A separate Live Control selection saved 5:4.

**Failure:** on a full-frame job the first MakerNote writer still
used full height for 2:1 and 65:24. The new guest check caught
`(64384,0,5759,3455)` for 2:1 instead of `(0,576,4607,2879)`.
The cropped JPEG path never takes that branch. This is why the
JPEG checks alone cannot clear full-frame metadata.

## BODY 1.C: full-frame crop dispatch

The first writer selects an algorithm by aspect ID. In the table at
`0x7E552858`, entries 6 and 7 now use `0x7E3F2BA3` (full width) instead
of `0x7E3F2BCC` (full height). The second writer computes the bounds
from the recorded dimensions. It needs no patch. The expected 65:24
frame is `(0,876,4607,2579)` with aspect bytes `07 01`, as opposed to
`07 07` and `(0,0,4607,1703)` in a cropped JPEG.

An independent application of the 172 operations checked 151 literal
and 21 SHA-256 guards and 22,836 non-overlapping destinations. Compared
with 1.B, just three decoded bytes change: the BODY letter and the low
byte of each target. The resource block is identical to 1.B. The first
MAIN edit is at `+0x26FF0`, inside the first guest flash transfer. The
emulator now refuses any change to the host-supplied prefix
`[0,0xEFE0)` in both the routine checks and the boot lab.
Both entry points refused a change at MAIN `+0x7400` even with a
valid container checksum.

`full-frame.test.mjs` runs the two firmware writers with the aspect
enabled, disabled and overridden. It also restores each faulty entry
independently. These are full-size job records, not ORF files.

The packed 1.C run passed all nine tests below, with zero failures,
cancellations, skips or TODOs. Both writers passed all 54 candidate
cases and the 30 stock controls. Reinstating either faulty entry
failed the corresponding crop. The replay also passed the Live Control
commit and cancellation, the flash-only restart, twelve stock captures
and ten candidate captures through all choices and wrap. Earlier files
retained their hashes. The canonical and local card files matched.
The spec SHA-256 is `122f873f319c4f00b16573ef061ee7df1b0dd418b3446bb5f6faecf7dc11c159`.

The full-frame replay now saves and checks each original jump, restores
it in `finally` and reruns both writers. The two replay tests passed.
They caught 82/84 mutations, including omitted and incorrect restoration.
Both survivors are equivalent: extending either fixture fill or read
from 12 to 13 bytes touches only one extra byte of mapped scratch RAM.
The two guards and ten output bytes are still at indices 0–11. Neither
writer consumes the extra byte. Maximum JavaScript CRAP was 15 and
maximum builder CRAP was 12.

### First frame after restoring 65:24

BODY 1.C with blank settings sampled OK at 4.52 ms. With restored 1.C
settings the initial read returned at `0x7E1439CC` at 9.28 ms. A
fixed 6 ms release had already let go, so that trial took the fast
path. Holding OK until 10 ms on the restored image selected ordinary
startup and released the pin before the next read at 12.27 ms.
The replay now releases the physical input immediately after the
initial sample and checks its value and both native reply paths.

In the timing trial, flash alone gave ID 7 and origin `(0,122)` on
the first calculation for both paths. E108 enables video before the
shooting overlay. The replay therefore checks the origin before any
video enable, including video-only commits.

| Startup | First origin | First video | Video and OSD |
|---|---:|---:|---:|
| Fresh 4:3, fast | 151.45 ms | 402.54 ms | 650.64 ms |
| Restored 65:24, fast | 151.97 ms | 403.20 ms | 650.65 ms |
| Restored 65:24, ordinary | 302.20 ms | 386.20 ms | 483.81 ms |

The first-video checks caught 26/26 mutations. Seven builder tests
passed and caught 145/148 mutations. The three survivors were equivalent
for the generated tables: replacing 640 with 641 or 480 with 481 leaves
all eight rounded live rectangles unchanged. Using 3457 instead of 3456
as the recording-grid divisor still gives 42, 31 and 36 for heights
2304, 1704 and 1976. The resulting spec bytes were identical.

## BODY 1.S: both Super Control Panel displays

The [E-PL8 trials](../releases/e-pl8-v27-crops-test.md) exposed two
different faults after the shooting badge and Live Control worked.
`panel.test.mjs` reproduced both on the packed E-P5 1.C. All four new
ratios showed 4:3 on the grid, focused or unfocused. Pressing OK
showed an empty black badge despite the correct size and highlight.
The three regions yielded only 5, 5 and 6 distinct images for 9 choices.
The sixth direct image was the same empty rectangle for all four additions.

CPU read watchpoints located the two paths:

* The tile reads setting 271 at `0x7EACE773`. It searched five pairs
  at `0x7EDAD76C`. Its icon descriptor at `0x7ED2F37C` takes display
  code minus two. Extend both lists, with codes 7–10 and four masks
  with transparent digits so the guest can apply the focus colour.
* OK uses the mapping at `0x7EDB15FC` and reads the one-based icon
  index at `0x7EACA063`. Extend this separate 16-byte record list and
  its descriptor at `0x7ED60DA0`. Reuse the four normal badges. Preserve
  the different native order of each table.

The similar lookup at `0x7EAD2CFE` did not run in the tested Live SCP
sequence. Its consumer is unknown. Do not assume a second layout uses
the same icon descriptor. This is a standalone build: `0x7E12DA00`
through `0x7E12E22F` overlaps the film curves and other changes on the
stills integration. Relocate before combining and rerun the panel tests.

There are 181 guarded operations (155 literal, 26 SHA-256) and 24,948
non-overlapping destinations. Only MAIN and the resource directory
pointer change. The separate replay checks the live windows, AF
geometry, both review scalers, the Natural JPEG handoff and both
full-frame writers. The ART 5 paired replay checks the guest ORF and
JPEG files, both aspect fields, centred inclusive bounds, unchanged
descriptions and resumed video. The hardware sheet retains the check
for final ART framing. A 5:4 live window uses 608×480 with x=16;
the primary immediate review is 600×480. Check real framing against
the grid rather than inferring it from either rectangle.

### Settings: stock 1.8 and the exact standalone image

Use the `getmodeinfo` formatter at `0x7E34CE45` (mask `0xF0`, frame
64), at CPU 0 idle, with a private stack, normal return and unchanged
virtual card write count. Save the actual console segment. The shared
reader must accept every report and check all 821 rows, five fields
each. Expectations below use the stock control and the menu order;
no candidate values supply expectations.

* Identical idle and repeat. English changes only field one of 1009
  from 0 to 1. ART 5 variant 1 changes the first two fields of 111
  (2→104), 262 (6→111), 295 (9→111) and 363 (0→1). Check both live
  and stored mode and variant, and the actual aspect byte.
* From 4:3, four successive UP steps in Shooting Menu 1 select stock
  IDs 9, 4, 2, 3 versus 7, 8, 6, 5 on the trial. Before each commit
  move the highlight and cancel; require the previous setting. Only
  271 changes on confirmation: `[id,id,1,1,0]`. Four DOWN steps from
  the fourth selection restore 4:3 on both images.
* For each selection and the return, let the guest write complete
  MODE and EEROM once, then start two fresh machines from flash alone.
  Ordinary startup matches the commit. Fast startup also has 104 and
  the chosen ID in the third fields of 111 and 271 respectively.
  Compare like paths. Require the right origin before first video.
* Natural and Live SCP use a fresh machine. Relative to English, the
  first two fields of 251, 262, 295 and 332 change to 1, 271, 271
  and 2 on stock. Require the same on the trial. Four LEFT commits
  change only 271. On stock, MENU from the direct picker **keeps**
  the next choice and opens Shooting Menu 1. It is not the cancellation
  used above. The fifth LEFT gives 4:3 on stock and 3:4 on the trial.
* No other changes allowed, including 570 White (1), 571 Off (0),
  adjacent settings and all other variants.

The frozen `checkLive` assumes every non-stock MAIN accelerates ART 5.
It raises `missing image jobs` here. `settings.test.mjs` requires
that exact failure and independently checks stock cadence, rotation,
intervals, freshness and the remaining OSD/error assertions. The writer
and fast starts produced 201 MOV wakes, 102 IMG completions, 112 display
commits and 44 changes; ordinary starts produced 192, 96, 102 and 46.
The generic check is unchanged.

### Results, 31 December 2026

The stock and 1.S replays produced 29 complete reports each: 4 setup,
8 cancel/commit, 1 return, 10 flash-only starts and 6 Live SCP. All
29 corresponding comparisons and all within-image expectations above
passed, including both fifth LEFT destinations. No unexpected rows or
fields changed. The emulator displayed BODY 1.S in Setup. Stock installed
1.S, a damaged update was refused before firmware writes, and the stock
rollback restored all four regions. Natural shooting passed for all
nine choices and wrap. The four new ART 5 pairs passed against four
native controls. See the subsequent camera results below.

Eight Python tests passed. A two-worker AST mutation run on the builder
changed integer constants, truncated literals and flipped comparisons.
The rebuild and guard test caught 451/457 (98.7%). All six survivors
generated identical specs: native packing on this little-endian host,
the unused final highlight colour, a slice past the end of a size row,
two one-pixel changes removed by integer centring and the unchanged
three recording heights with divisor 3457. The endian result is host
specific. Coverage.py branch and line data with Radon complexity gave
maximum function CRAP 12 (`recording`), 5 for `panel`, none over 30.

### BODY 1.S on the E-P5, 31 December 2026

The updater on the read-only card matched the 1.S digest below. The
owner's Live Control photograph shows 21:9 and 4608×1976, but thin,
angular digits on the new badges. The JPEG software tag still says
Version 1.8. It does not identify the trial.

Five pairs had matching capture times. Pillow decoded all five JPEGs;
LibRaw via rawpy unpacked every ORF at 4640×3472 with a 4608×3456
active area. The Olympus aspect fields and inclusive rectangles agreed
with the expected crops. JPEG coordinates start at (0,0).

| Pair | Ratio | JPEG | ORF bounds relative to active area |
|---|---|---|---|
| `_C310140` | 3:2 | 4608×3072 | 0,192,4607,3263 |
| `_C310141` | 5:4 | 4320×3456 | 144,0,4463,3455 |
| `_C310142` | 2:1 | 4608×2304 | 0,576,4607,2879 |
| `_C310143` | 21:9 | 4608×1976 | 0,740,4607,2715 |
| `_C310144` | 65:24 | 4608×1704 | 0,876,4607,2579 |

Half-resolution SIFT matches and a robust affine fit placed the JPEG
centres within 2.64 pixels horizontally and 1.98 vertically of the
active RAW centre at full scale. Inliers covered 50–63% of frame width;
this does not prove corner geometry or what appeared during review.

## BODY 1.T: Live Control lettering

Only four of the 181 operations differ from 1.S: the version marker,
the bitmap pointers and two bitmap areas. The 30,920 guarded destinations
do not overlap. The last area now ends at `0x7E12FDD8` (exclusive).
Relocate before combining with film changes. The standalone builder
checks the exact 1.S spec and stock resource block, then recomposes
the normal and highlighted images from their respective 4:3, 16:9 and
3:2 artwork. The 5 uses the lower curve of the 3 with a new stem and top.
65:24 retains full height with narrower characters. The grid uses
transparent digits. [Comparison and camera checks](../releases/e-p5-v27-aspects-scp-test.md).

Both native 21:9 stroke tests failed on 1.S and passed on 1.T. Setup
showed 1.T. Checked the shooting display, all nine Live Control choices
and wrap, both grid states, the direct OK badge and a flash-only restart.
The frozen shutter test expects old 5:4 screens. Compared both replays:
after OK and after cancellation the only changed pixels were inside the
45×29 badge at (654,261). The intervening menus were identical. Use the
two reviewed hashes below in a disposable copy of that test.

The packed image passed the four-block round-trip, expanded routine
checks, damaged-update rejection, stock installation and rollback, both
full-frame writers, all nine JPEG choices and wrap, and the four ART 5
pairs. With the same stock baseline, inputs and expectations as above,
all 87 settings comparisons passed, including English and ART 5 on
both images. All 58 complete snapshots matched their corresponding
1.S-run snapshots byte for byte. There was no new setting, variant,
cancel or restart difference.

### BODY 1.T camera result, 31 December 2026

The owner confirmed the crop test passed after the 1.T update card was
verified byte for byte on a read-only remount. The five decoded pairs
above came from 1.S. The owner did not report separate 1.T results for
lettering, first-frame behaviour, immediate review, ART 5 or sleep/wake.

Two niced workers mutated numbers and operators in the JavaScript
builder. Tests caught 166/180 (92.2%), including both allocation checks
after adding exact-fit and overflow cases. All 14 survivors produced
the same spec with the pinned inputs: three extra blank rows, one
extra blank column on the highlighted 9, two equivalent nonzero ink
values, one pixel already inked, one out-of-range sample with no ink,
four extensions into the transparent mask border and two one-byte
increases to limits with spare capacity. Istanbul statement and branch
coverage with decision counts gave maximum function CRAP 6 (`badge`),
none over 30. The mutation scope excludes the CLI wrapper.

## Builds: reproduce and rebuild

| Build spec | Firmware SHA-256 | Pinned | State |
|---|---|---|---|
| `builds/e-p5-v27-aspects.json` (BODY 1.A) | `ae1e108d403b60f3fb76404f614fc7b546032a3d79b0ca23096f8358e2f139f4` | no | superseded, `942951c` |
| `builds/e-p5-v27-aspects.json` (BODY 1.B) | `1570c55d9702744059f4ba63880da5a033e32fc6f0d5910de23a192e7283333c` | no | superseded, `16bc145`, full-frame failure |
| `builds/e-p5-v27-aspects.json` (BODY 1.C) | `b7cd789f8aff870b848c15f5abbe8ca914dbb2e917ae938e6afb19e5b9754d21` | no | superseded, `baee561`; SCP showed 4:3 and OK badge was blank |
| `builds/e-p5-v27-aspects-scp.json` (BODY 1.S) | `c1bc69098ee828fe6bba322624dc7d73cdc8c6272ae5cafc181bf2bcc19aa983` | yes | on camera, five pairs checked; lettering superseded, `a190caf` |
| `builds/e-p5-v27-aspects-type.json` (BODY 1.T) | `ad95ba7c8449eb7dd59d7bb25ff1abe4d322093076543785f36c2b67f795267b` | yes | owner confirmed crops on camera, [test sheet](../releases/e-p5-v27-aspects-scp-test.md) |

From the repository root with Python 3, the pinned om-emu submodule and
Node under `build/node/bin`:

```sh
python3 -I tools/fetch.py e-p5
python3 -I tools/make.py builds/e-p5-v27-aspects-scp.json
python3 -I tools/oe.py check build/e-p5-v27-aspects-scp/card/DCOLYMP/E1089999.BIN
```

To regenerate the spec from the local stock file after fetching it:

```sh
python3 -I tools/oe.py unpack firmware/OLY_E_108_1800_0000_0000.BIN
python3 -I 'research_notes/E-P5 aspects/build_aspects.py' builds/e-p5-v27-aspects-scp.json
python3 -I 'research_notes/E-P5 aspects/test_aspects.py'
```

The builder checks the decoded 1.8 MAIN digest and emits guarded edits.
The packer checks the stock file, repacks it and runs the main branch's
routine checks. The pinned spec SHA-256 is
`252ad39bf6ab0d0e64609509a263b5a3a1521b9cb742c8900926c5bba2edce48`.
The more extensive E108 replay is an isolated export, with om-emu
`291b4ab96180655dbcd89f1fb5f1491a1bc18c8e`. Use a fresh `build/lab`.

```sh
mkdir -p build/lab/{third_party,build}
git archive 1f0949a671ce0e2047337358d1ecd4f8ceb39665 emulator tools | tar -xf - -C build/lab
ln -s "$PWD/third_party/om-emu" build/lab/third_party/om-emu
ln -s "$PWD/firmware" build/lab/firmware
(cd build/lab && python3 -I emulator/gen_e108.py)
image="$PWD/build/e-p5-v27-aspects-scp/card/DCOLYMP/E1089999.BIN"
python3 -I tools/oe.py unpack "$image"
build/node/bin/node build/lab/emulator/check_pen.mjs 108 < build/E1089999/b0.bin
notes='research_notes/E-P5 aspects'
build/node/bin/node --test --test-concurrency=1 "$notes"/{panel,pairs}.test.mjs
E108_ASPECT_IMAGE="$image" E108_STILLS_IMAGE="$image" \
  build/node/bin/node --test --test-concurrency=1 --test-reporter=tap \
  build/lab/emulator/e108/{aspects,boot,shutter,full-frame}.test.mjs "$notes"/{panel,pairs}.test.mjs
```

Run the settings replay from the code directory, stock first, with
`firmware/camera/pen_camera.py` on main. The raw text, JSON and expected
diffs stay under `firmware-156-display/build/settings-scp/`.

```sh
testfile='firmware-156-display/research_notes/E-P5 aspects/settings.test.mjs'
firmware/build/node/bin/node "$testfile"
E108_ASPECT_IMAGE=firmware-156-display/build/e-p5-v27-aspects-scp/card/DCOLYMP/E1089999.BIN \
  firmware/build/node/bin/node "$testfile"
```

### BODY 1.T

Use Node 26 and the same pinned submodule and isolated lab as above.
The spec SHA-256 is `6020758ac345639636a2708e94c024c0794a77cd55d6186717f36fe4cea318b3`.
To pack the checked-in spec, only fetch and make are required. To
regenerate it, include the unpack and builder commands:

```sh
python3 -I tools/fetch.py e-p5
python3 -I tools/oe.py unpack firmware/OLY_E_108_1800_0000_0000.BIN
notes='research_notes/E-P5 aspects'
build/node/bin/node "$notes/build_badges.mjs" builds/e-p5-v27-aspects-type.json
python3 -I tools/make.py builds/e-p5-v27-aspects-type.json
image="$PWD/build/e-p5-v27-aspects-type/card/DCOLYMP/E1089999.BIN"
python3 -I tools/oe.py check "$image"
python3 -I tools/oe.py unpack "$image"
build/node/bin/node build/lab/emulator/check_pen.mjs 108 < build/E1089999/b0.bin
E108_TYPE_TEST=1 E108_ASPECT_IMAGE="$image" build/node/bin/node --test --test-concurrency=1 \
  "$notes"/{build_badges,badges,panel,lettering}.test.mjs
E108_STILLS_IMAGE="$image" E108_ASPECT_IMAGE="$image" build/node/bin/node --test --test-concurrency=1 \
  --test-name-pattern='stock installs the candidate|nine packed choices|centre all nine packed crops|ART 5 pairs save' \
  build/lab/emulator/e108/{boot,full-frame,shutter}.test.mjs "$notes/pairs.test.mjs"
sed -e 's/4d60457a2bf65898803c248d52a76701e425b2793eae49e6aee5a62b9456d26a/f39d835de9834dbc6026d5b73b2819af05073ebc55ad1e58e8b8824a5fa3c0c7/' \
    -e 's/4f50495e968bb0f13cab2a1f0fea0d9643a7e752c56a1534e3d8ba51273bee07/7c1020ad03be0cfda4d1099066df1370ccb3a05f172e1f5a9826020f8a5df1e8/' \
    build/lab/emulator/e108/shutter.test.mjs > build/lab/emulator/e108/shutter-type.test.mjs
E108_ASPECT_IMAGE="$image" build/node/bin/node --test --test-name-pattern='Live Control commits' \
  build/lab/emulator/e108/shutter-type.test.mjs
```

From the code directory, write separate evidence to `build/settings-type/`:

```sh
testfile='firmware-156-display/research_notes/E-P5 aspects/settings.test.mjs'
E108_TYPE_TEST=1 firmware/build/node/bin/node "$testfile"
E108_TYPE_TEST=1 E108_ASPECT_IMAGE="$PWD/firmware-156-display/build/e-p5-v27-aspects-type/card/DCOLYMP/E1089999.BIN" \
  firmware/build/node/bin/node "$testfile"
```
