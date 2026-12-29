# E-P5 built-in film looks

These standalone E108 1.8 probes build on the verified reset copy.
BODY 1.F changes the six plain and six icon-prefixed English names
and selected processing tables. BODY 1.G adds RGB selection and 1.H
adds PRO-MIST blending. BODY 1.J changes the preview interval and
1.K adds the sequential-drive restriction. All five are emulator only.

| ART | English name | ISP selector pair |
|---|---|---|
| 1 | LEICA M | 70 / 79 |
| 2 | PRO-MIST | 69 / 78 |
| 3 | ORANGE & TEAL | 71 / 80 |
| 4 | EVERYTHING | 72 / 81 |
| 5 | TRI-X 400 | 74 / 83 |
| 6 | CINE 800 | 73 / 82 |

The native luminance selector at `0x7E23267B` shares Light Tone data
with modes 147 and 150. Only entries 72 and 81 now point to the new
selector at `0x7E232789`. It follows the shortened TRI-X selector at
`0x7E232780`. The two private curves occupy `[0x7E12DA00,0x7E12DE00)`.

Stock and packed replays passed. For each of 256 mode bytes the test
executes three flag and variant combinations. The twelve film modes
return the E-P1 curve bytes; the other 244 keep their stock addresses
and bytes. It also exercises the colour wheel, gain, white balance,
matrix and native CMIO shot record. This is routine-level evidence.
The pair is the set of modes tested at the selector, not a prediction
that live view uses the second code. ART 2 uses 69 for both observed jobs.

The wheel and gain switches are independent of the luminance and RGB
switches. In stock MAIN, the 176 wheel entries at `0x7E47A240` and
116 gain entries at `0x7E47A500` each route only 69/78, 70/79, 71/80,
72/81 and 73/82 to the five edited rows. In particular, 147 and 150
do not share the 72/81 rows in these switches. Grainy Film uses the
native default branches. The two white balance edits are separate
from the alternate-variant getters at `0x7E214636`, `0x7E21463F` and
`0x7E214648`.

### English names

The English directory at `0xBFF44784` has 2,317 entries. Comparing the
decoded resources in their own language windows found changes only in
English, IDs 64–69 and 597–602. The inspected 1.F Live Control panels
showed the names in ART order, using plain IDs 67, 68, 66, 65, 64 and 69.
The Picture Mode list drew all six icon-prefixed names together. The
directory reads at `0x7EA238F3` distinguish these from the plain names.
These are indexed panels on a flat video background.
The packed 1.F replay also matched all seven inspected frames and
their lookup IDs. Independent PNG decoding gave the same RGB digests
for those seven frames and the seven stock controls.

### RGB tone selection

The two callers at `0x7E22ED8D` and `0x7E2342B0` use a 20-byte call
frame. The selector at `0x7E22F5D4` checks the bypass byte first, then
looks up the mode minus 70 in a 32-entry hash table. Modes 72, 81, 147
and 150 all enter the Light Tone branch at `0x7E22F634`. Changing that
branch or the curves would also change the two unrelated modes.

BODY 1.G redirects only the four target words at `0x7E47A14C`,
`0x7E47A154`, `0x7E47A194` and `0x7E47A19C` to the Natural branch at
`0x7E22F6B0`. The corresponding modes are 71, 72, 80 and 81. The other
28 entries, all 96 curves and the bypass path must remain stock.

The packed 1.G replay passed both tests. Stock and 1.G each ran
6,144 calls (256 modes × eight columns × three alternate/bypass
combinations). Each call checked three pointers and the 512 bytes at
each pointer. Restoring any one of the four old targets or redirecting
either unrelated mode failed the check. Each repaired route then passed.
All four routine groups and both Python builder tests passed. Rebuilding
the JSON produced identical bytes, and the local card copy matched the
canonical firmware.

### Soft Focus investigation

At `0x7E40B6FD` the guest copies five effect switches from input +8.
Mode 69 at +6 also enables Soft Focus. Type 3 can add a second set
from +26 and a second mode at +24. At `0x7E40B80E` the guest queues
`0x7E4024D0`, whose table selects pass four at `0x7E402889`. Its call
at `0x7E402924` reads 150 from `0x7E214718` and stores 150 and 106 in
the job at +32 and +34. A blanket change to that getter would also
affect an explicit Soft Focus request on another mode.

On stock and packed 1.G, `OK UP RIGHT RIGHT RIGHT RIGHT RIGHT RIGHT OK`
selected ART 2. At pass four, the saved input at `sp+16` started with
the halfwords `2,8,0,69` in live view and `1,3,0,69` for the still.
Both used 150/106. The guest serialised Picture Mode 101 and saved
`/DCIM/100OLYMP/PB140001.JPG` (4,023,296 bytes). Recording queue 88
issued command `0x10` and received a successful reply after EXIF.
Neither run issued Natural's additional `0x13`. Review called
`0x7E73900E` twice and `0x7E7390B0` once, each with 640 × 480.
These are intermediate sizes, not evidence of the displayed pixels.

The packed 1.G film, panel and Soft Focus group passed 5/5 and the
expanded group with MOV cadence passed 7/7. Checking direct return
branches, saved registers and bypass cases caught 66/66 firmware and
59/59 JavaScript mutations in the film selector tests. The
strengthened Soft Focus replay also checks the actual indirect call
target and prerequisite mask before dispatch. The queue and dispatch
checks caught 30/30 firmware and 28/28 JavaScript mutations. The panel
checks caught 110/110 data and 18/18 JavaScript mutations. The 1.F
builder caught 65/65 mutations (maximum CRAP 8), and the 1.G builder
caught 21/21 (maximum CRAP 3). The RGB tests caught 62/62 firmware and
33/34 JavaScript mutations. The survivor substitutes `0x81` for `0x80`:
neither low three-bit value is 4, 5 or 7, and the mask at `0x7E22F5AA`
reduces both to `0x80`. Both select the same row in every call.

### PRO-MIST: BODY 1.H

Only the call at `0x7E402924` changes. The new routine at `0x7E12DE00`
checks the full 16-bit type and mode. For types 1 and 2 with mode 69
it returns 218. Other requests tail-call the native getter, including
explicit Soft Focus on another mode and composite jobs. Pass four still
stores the complementary weight and reloads its input. The 30-byte
routine ends before `0x7E12DE20`.

The packed probe passed the four routine groups and both blend tests.
An ART 2 shutter trace on 1.H saw 59 live jobs and one still job,
each at 218/38, and one 4,023,296-byte JPEG. This tests the guest's
instructions and job parameters. The lab does not apply the filter
to pixels. The builder passed both tests and caught 16/16 mutations
with maximum CRAP 4.

### Preview timing

During one second of ART 2 on 1.G, MOV woke 60 times but the video
address changed only every six ticks. There were ten live blend jobs
and 20 submissions each of IMG commands `0x01000000` and `0x04000000`.
The call from `0x7E39F856` to `0x7E3A8A7A` used kind 6, mode 69 and
returned 85. The branch at `0x7E39F970` treats values up to 30 as zero
delay. Additional effect switches can affect the interval before then.

The other route at `0x7E39F8B7` reads two 330-byte tables copied at
reset to `0x602ADCEA` and `0x602ADE34`. The stock and 1.G replays
passed 2/2 including eleven mode rows, four kinds, effect priority,
counter wrap and two damaged entries. They check both continuing with
the incremented counter and resetting it and the enable byte through
`0x7E3AA51D`. The tests caught 44/44 firmware and 27/27 JavaScript
mutations. This separate path does not establish the ART 2 refresh rate.

The one-second stock trials saw 60 MOV wakes in every slot. Sampling
the video address at those wakes gave 60 runs for Natural, then 60,
11, 60, 60, 15, 16, 11 and 16 for ART 1–8. In a diagnostic on 1.G,
substituting 30 at the interval return for kind 6, modes 69, 74 and
73, gave 56, 57 and 58 runs for ART 2, 5 and 6. ART 7 and 8 retained
11 and 16. ART 2 started 223 IMG operations and completed 222 within
the window. This experiment changed a register in the lab. The packed
test must instead see the guest choose the interval and the video
address change at combined DISPLAY commits.

The switch at `0x7E4F3BC0` has 121 entries. The three original target
addresses lead directly to 85 for 69 and 55 for 73 and 74. The caller
at `0x7E39F856` saves 20 bytes, so its extra-effect byte at `sp+24`
is at `sp+44` inside the selector. The trial also checks kind 6, the
Picture Mode at `0x605EA1E3`, the override at `0x605EA208`, all ten
effect bytes at `0x605E9524` and the flags at `0xA087D1AD`.

Do not use `0x605EA1E4` to identify variants. At `0x7E3CA135` the
firmware writes tag `0x6201` there. The next read uses tag `0x44C1`
and writes `0x605EA1E5`. In the recorded settings, the corresponding
variant is at +18147. The conversion at `0x7E3FCB10` selects ISP 73
for Pin Hole I, 106 for II and 108 for III. Soft Focus uses 69 without
a variant test. The guard for Grainy Film and Pin Hole requires I.

At combined DISPLAY commits the packed 1.J replay measured the
following runs of video addresses in a one-second window. A run ends
when the displayed buffer changes. Each active slot used three buffers.

| Input | Stock runs | 1.J runs | 1.J jobs | 1.J IMG completions |
|---|---:|---:|---:|---:|
| Natural | 60 | 60 | 60 | 120 |
| ART 1 | 60 | 60 | 60 | 120 |
| ART 2 | 11 | 60 | 60 | 239 |
| ART 3 | 60 | 60 | 60 | 120 |
| ART 4 | 61 | 61 | 60 | 120 |
| ART 5 | 16 | 61 | 60 | 120 |
| ART 6 | 16 | 61 | 60 | 120 |
| ART 7 | 11 | 11 | 10 | 50 |
| ART 8 | 16 | 16 | 15 | 30 |

The window can cut across one IMG operation. The separate ART 2
exposure replay also checked fast preview after review. These results
measure the firmware's scheduling in the lab. Actual sensor latency,
recorded colour and the LCD refresh rate still need a camera.

### Drive and bracketing

On stock, `OK DOWN RIGHT OK` selected sequential drive. Selecting
ART 2 next kept the sequential setting. The held shutter produced
multiple `109/c` requests, two errors `0x25000E06` from `0x7E247696`
and only one JPEG. The live stream did not recover normally. Seeing
one file alone is therefore not a pass.

Drive item 2075 uses seven settings, listed at `0x7E50E418`. In the
12 native tuples at `0x7E53C8D8`, only codes 1, 11, 23 and 13 set
the first field (item 644) to 1. Codes 1 and 11 differ in item 650;
13 and 23 are their anti-shock equivalents. The film trial converts
the **result** of the native map to 0 or 12 respectively. This keeps
the stock restrictions on anti-shock, both timers and custom timers.
For instance, if stock first converts 23 to 11, the result must be
0, not 12.

The first matching condition wins. The trial inserts film rules before
rows 42–44 and 49–53 of `0x7E512240`, plus a fallback after row 54.
The 55 original rows remain in order. Rows 47 and 48 are a special
case: they force sequential shooting for item 651 = 4. The three
bracket tables at `0x7E547ED0`, `0x7E547EE4` and `0x7E547EF8`
associate 4 with codes 25–29: 3/5/7 frames at 2 EV or 3/5 at 3 EV.
The ordinary AE brackets use 1. The native bracket counter at
`0x7E795337` identifies the HDR path separately. The film trial leaves
these forced sequences intact. Physical HDR operation is unverified.

Picture Mode item 111 has 14 dependencies on stock and none is Drive.
The trial appends 2075 and adds a one-entry list for variant item 363.
Both the enumeration at `0x7E3DE964` and the search at `0x7E3DE9EF`
must see the new directory and count. The rule replay uses the guest's
shadow-setting getter, availability checks, grey-row check and mapping
loop. A separate key replay is needed to establish that the normal
setting writer runs in both selection orders.

The replay checks the guest's match flag, row index at `sp+8` and
pointer at `sp+12` before checking the mapped values. For example,
rules 43 and 44 both return the same results once sequential codes
are removed, so checking the output alone would miss a skipped rule.

The packed 1.K rule test passed 2,688 combinations per image: 55
rules and fallback, 12 Picture Modes and four variants. Each checks all
12 codes. The test also looks up the original 99 dependency lists and
the new variant entry. A damaged table pointer, count, map, variant
condition or dependency length failed its check. In Live Control both
sequential speeds changed to single when ART 2 was selected. In the
opposite order RIGHT skipped both speeds and reached the 12-second
timer, then the two-second and custom timers, then single.

In the first instrumented low-speed replay, the release reply arrived
after the review pause reply. The original ART 2 test required it
before the pause request. The stock nine-JPEG series contains both
orders, as does the stock aspect replay. Require the whole pause
request/reply pair on one side of the release reply, and require
both successful replies before the resume request. Missing, failed
and interleaved replies still fail.

The revised shutter suite passed all six named replays with no skips.
These covered stock, 1.H, 1.J and three stock/1.K comparisons: high
then film, low then film and film then Drive. Each 1.K comparison
checked all seven committed Drive values, one still job, a single
4,023,296-byte JPEG with both ART pairs, then moving video and fast
PRO-MIST preview after review. The three controls verify stock
selection only; the failed stock burst above is a separate diagnostic.

All 17 routine, label and DISPLAY checks passed against the same packed
1.K image and stock, with no skips. Across Natural and ART 1–8, the
one-second video buffer runs were `60,60,11,60,61,16,16,11,16` on
stock and `60,60,60,60,61,61,61,11,16` on 1.K. ART 2, 5 and 6 had
60 preview jobs each, with 239, 120 and 120 completed IMG operations.
One operation can still be in flight at the boundary. The strengthened
preview replay caught 185/185 guest and 38/38 JavaScript mutations.

A separate nine-shot comparison checked every 512-byte Y selection
at `0x7E232C1C`. All six film modes used the corresponding E-P1
curve. ART 6 also selected Natural first, as on stock; requiring the
film curve for that earlier call would reject native behaviour.
Natural and ART 7–8 matched stock throughout. The blend, preview and
recorded-name assembly checks reached 12/12, 53/53 and 70/70
instructions respectively (CRAP 4, 18 and 14).

## Builds: reproduce and rebuild

| Build spec | Firmware SHA-256 | Pinned | State |
|---|---|---|---|
| `builds/e-p5-v27-films.json` | `41353f37cf937378043223ee81354b20965462385264543f4af8195445cb5883` | no | built; emulator only |
| `builds/e-p5-v27-tones.json` | `5fe05b5fe224618e2e99ca73b86ed148c322244781ca929cce3cf8a07257e72f` | no | built; emulator only |
| `builds/e-p5-v27-blend.json` | `51a7bfb8c01d9b629b0b17a4af7fb2075a56e80064ece6e22e53654ee71f5819` | no | built; emulator only |
| `builds/e-p5-v27-preview.json` | `bd9444de92f6452a7c126cd20ac5a18b4e245c3c4cf42a8d7f0b6761d429ab7d` | no | built; emulator only |
| `builds/e-p5-v27-drive.json` | `9cb4472e9f6b8d6c29c7fffca15feecdb9b6bbaea2819526164ea6b6234b186c` | no | built; emulator only |

From the repository root, use Python 3 with the decoded stock blocks,
`builds/e-p5-v27-residency.json` and `builds/e-p1-no-ibis-peaking-films-v21.json`.
The Python builder checks the two decoded stock hashes, both source
spec hashes, the English directory entries and their name capacities.
It emits the two instruction sequences directly, without an assembler.
The 36-operation spec has SHA-256
`207d2878bebeba5559c646f607d7ddd346b5354b227db6de1e53727ab13c4833`.

```sh
python3 -I tools/fetch.py e-p5
python3 -I tools/oe.py unpack firmware/OLY_E_108_1800_0000_0000.BIN
python3 -I "research_notes/E-P5 film looks/build_films.py" builds/e-p5-v27-films.json
../.pen-heavy-tools/heavy.sh python3 -I tools/make.py builds/e-p5-v27-films.json
E108_FILM_IMAGE=build/e-p5-v27-films/card/DCOLYMP/E1089999.BIN \
  ../.pen-heavy-tools/heavy.sh build/node/bin/node --test --test-reporter=tap emulator/e108/films.test.mjs
E108_FILM_IMAGE=build/e-p5-v27-films/card/DCOLYMP/E1089999.BIN \
  ../.pen-heavy-tools/heavy.sh build/node/bin/node --test --test-reporter=tap emulator/e108/film-panels.test.mjs
E108_SOFT_IMAGE=build/e-p5-v27-films/card/DCOLYMP/E1089999.BIN \
  ../.pen-heavy-tools/heavy.sh build/node/bin/node --test --test-reporter=tap emulator/e108/soft-focus.test.mjs
```

The 1.G builder requires the 1.F JSON above and the decoded stock MAIN.
It checks both digests and each original hash key and destination.
The 40-operation JSON has SHA-256
`db6404baaed7ab35e9059deab642ffc952553735a2b255ae0a4fa5a8af03e465`.

```sh
python3 -I tools/fetch.py e-p5
python3 -I tools/oe.py unpack firmware/OLY_E_108_1800_0000_0000.BIN
python3 -I "research_notes/E-P5 film looks/build_tones.py" builds/e-p5-v27-tones.json
python3 -I "research_notes/E-P5 film looks/test_tones.py"
../.pen-heavy-tools/heavy.sh python3 -I tools/make.py builds/e-p5-v27-tones.json
E108_TONE_IMAGE=build/e-p5-v27-tones/card/DCOLYMP/E1089999.BIN \
  ../.pen-heavy-tools/heavy.sh build/node/bin/node --test --test-reporter=tap emulator/e108/tones.test.mjs
E108_FILM_IMAGE=build/e-p5-v27-tones/card/DCOLYMP/E1089999.BIN \
E108_SOFT_IMAGE=build/e-p5-v27-tones/card/DCOLYMP/E1089999.BIN \
  ../.pen-heavy-tools/heavy.sh build/node/bin/node --test --test-concurrency=1 --test-reporter=tap \
  emulator/e108/films.test.mjs emulator/e108/film-panels.test.mjs \
  emulator/e108/soft-focus.test.mjs emulator/e108/film-cadence.test.mjs
```

The 1.H builder needs 1.G, the decoded stock MAIN and the local
`build/toolchain/bin/mn10300-elf-{as,ld,objcopy}` tools. It checks
the parent spec, MAIN and linked `blend.S` hashes. The 42-operation
spec has SHA-256 `f9e40c147da7b53b3eb95598910d73af4bcce337bacd413ab3ab5f68eaa32039`.
Rebuilding gave identical JSON. All 3,573 destination bytes were
disjoint and guarded against stock. Of these, 2,643 changed. The
canonical firmware and local card copy matched byte for byte.

```sh
python3 -I tools/fetch.py e-p5
python3 -I tools/oe.py unpack firmware/OLY_E_108_1800_0000_0000.BIN
python3 -I "research_notes/E-P5 film looks/build_blend.py" builds/e-p5-v27-blend.json
python3 -I "research_notes/E-P5 film looks/test_blend.py"
../.pen-heavy-tools/heavy.sh python3 -I tools/make.py builds/e-p5-v27-blend.json
E108_BLEND_IMAGE=build/e-p5-v27-blend/card/DCOLYMP/E1089999.BIN \
  ../.pen-heavy-tools/heavy.sh build/node/bin/node --test --test-reporter=tap emulator/e108/blend.test.mjs
```

1.J uses the same tools, the 1.H spec and `preview.S`. It checks
MAIN, the parent and the linked 166 bytes. The 46-operation spec
has SHA-256 `eaa70bfaf79ba249e4aafa42586e1d207367b78912301cd8a031305aa0642086`.

```sh
python3 -I tools/fetch.py e-p5
python3 -I "research_notes/E-P5 film looks/build_preview.py" builds/e-p5-v27-preview.json
python3 -I "research_notes/E-P5 film looks/test_preview.py"
../.pen-heavy-tools/heavy.sh python3 -I tools/make.py builds/e-p5-v27-preview.json
E108_PREVIEW_IMAGE=build/e-p5-v27-preview/card/DCOLYMP/E1089999.BIN \
  ../.pen-heavy-tools/heavy.sh build/node/bin/node --test --test-concurrency=1 --test-reporter=tap \
  emulator/e108/film-preview.test.mjs emulator/e108/film-display.test.mjs emulator/e108/film-shot.test.mjs
```

1.K requires the decoded MAIN and 1.J spec. The builder checks both
digests and space in the reset copy. The 5,184-byte bank occupies
`[0x7E12E000,0x7E12F440)`. Its 109 rules start at `0x7E12E8A0`
and the 100-entry dependency directory at `0x7E12EF90`. The
52-operation spec has SHA-256
`4ec3669b9351b36ccbefbe146a5287a30e5f6b60692f4970458449d6dc751c7a`.
The bank, both pointers and both counts matched a separately generated
trial. The packed file and local card copy matched byte for byte.

```sh
python3 -I tools/fetch.py e-p5
python3 -I "research_notes/E-P5 film looks/build_drive.py" builds/e-p5-v27-drive.json
python3 -I "research_notes/E-P5 film looks/test_drive.py"
../.pen-heavy-tools/heavy.sh python3 -I tools/make.py builds/e-p5-v27-drive.json
E108_DRIVE_IMAGE=build/e-p5-v27-drive/card/DCOLYMP/E1089999.BIN \
  ../.pen-heavy-tools/heavy.sh build/node/bin/node --test --test-concurrency=1 --test-reporter=tap \
  emulator/e108/film-drive.test.mjs emulator/e108/film-shot.test.mjs
```
