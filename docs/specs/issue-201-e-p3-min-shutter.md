# E-P3 MIN SHUTTER beside Auto ISO

[MIN SHUTTER](https://github.com/Ilia/pen-ep-mods/issues/201), E085 1.6.
BODY 1.G failed the [controls and live display trial](../releases/e-p3-v2.7-test.md#body-1g-camera-sequence).
BODY 1.H [restored Fn activation but failed the display checks](../releases/e-p3-v2.7-test.md#body-1h-retest).
[BODY 1.J](#group-2-body-1j) shows the overlays but the owner reports
blinking, incomplete Zebra coverage and a pink strip.
On [BODY 1.K](#group-2-body-1k) the owner confirms Zebra and the level
work, but the overlay still blinks. [BODY 1.N](#group-2-body-1n)
stopped the blinking on camera. [BODY 1.R](#group-2-body-1r)
fixed the slow PRO-MIST preview on camera. The owner reports that
[BODY 1.U](#group-2-body-1u) works and confirmed Zebra. The owner saw
duplicate brackets and flicker on [1.X](#group-2-body-1x). On [1.D](#group-2-body-1d)
the owner requested lettering like the remaining-shot counter and a fixed
Film name position. Hold combined 2.7 for the [1.Q display check](#group-2-body-1q)
and remaining controls checks.

## Reference and scope

E-P1 2.7 beta 1 moves SLOW LIMIT from F to E and calls it MIN SHUTTER.
The tagged `builds/e-p1-v27-beta1.json` changes the English text at ID
477. It does not install the optional faster exposure program described
in [the earlier investigation](issue-76-min-shutter-auto-iso.md).
The E-P3 has more slow choices than the E-P1. Preserve its whole list,
value, availability checks and popup. Measure the Auto ISO link before
moving the row.

## Verified stock locations

Addresses are for decoded MAIN, base `0x6E601420`.

| Item | Evidence |
|---|---|
| ISO-AUTO | Stock row 41 in E, setting 356, tag `0x9FB4`. The owner chose this as the anchor. |
| SLOW LIMIT | Stock row 45 in F, setting 269, tag `0x9ABA`, label 136, help 458, value list 146. X-Sync is the preceding row, setting 172, tag `0x94BA`. |
| Value records | `0x6EA16CA4` points to 39 signed halfwords at `0x6EA15690` (1920 to −1280), all reached by key replay. `0x6EA167F4` points to six X-Sync choices at `0x6EA15514` (1920 to 1536). |
| Exposure inputs | `0x6E77A535` through `0x6E77A5B0` reads X-Sync, ISO high limit, default ISO and SLOW LIMIT into mode offsets 16, 20, 22 and 24 respectively. |
| Still exposure | `0x6E873E59` calls `0x6E8740E9` with the mode pointer in `a0` and the focal input in `d0`, saving the result at offset 46. With no lens, `0x6E873E3C` supplies 100. |
| Program records | A at `0x6E9C25C4` and P at `0x6E9C25EE` both have shutter corners `0x0C00, 0x6400, 0x6300, 0xFA00, 0x6300`. |

The 61-byte threshold routine matches the E-P1 routine apart from its
relative call to the fixed-point logarithm. In signed Q8 units the expected
threshold is `min(X-Sync, max(1280, log2(focal) × 256, SLOW LIMIT))`.
The 1280 floor corresponds to 1/30. A slower setting can still affect
flash behaviour. Do not remove those choices.

## Emulator check

```sh
python3 -I tools/fetch.py e-p3
python3 -I tools/oe.py unpack firmware/OLY_E_085_1600_0000_0000.BIN
E085_AUTO_ISO_MAIN=build/OLY_E_085_1600_0000_0000/b0.bin \
  build/node/bin/node --test --test-reporter=tap emulator/e085/auto-iso.test.mjs
```

The check exercises the threshold routine, not a complete metered exposure.
The logarithm uses the leading-bit helper at `0x6E6376CE`. It writes the
operand to `0x9A100110`, reads `0x9A100104`, preserves the zero-input
sentinel 32 and otherwise subtracts the result from 31. The lookup at
`0x6E90FDA8` contains the 64 rounded fractional logarithms.

### Register control and exposure programs

The imported E101 model returned the highest set bit index at `+0x104`.
That made E085 use the leading-zero count as the exponent in its logarithm
calculation. With focal input 35, X-Sync 1920, SLOW LIMIT 1280 and the
flash flag clear, the guest returned 1280 instead of 1313. Reinstating
the original register reproduced that failure. `gen_e085.py` now makes
the E085 leading-bit register return the count of leading zeroes.
The low-bit register and both empty-word results are unchanged.

The corrected model passed 7,488 native threshold calls: 16 focal inputs
with exactly representable mantissas, six sync speeds, 39 limits and both
flash states. The native resolver `0x6E874583` also resolved all five
corners of each P and A record for four thresholds and both flash flags
(80 results). Only marker `0x6300` took the supplied threshold. Twelve
manual-shutter cases checked clipping at X-Sync with the stock flash
conditions.

The full shutter-limit builder `0x6E8742C2` then ran 16 cases with the
real threshold result stored at +46. With the flash folded, the outer
limits were 3072 and −1536. With flash enabled, type 1 and no special
flash mode, those limits became X-Sync and SLOW LIMIT. The middle
threshold in both A and P was 1280 or 1536 at focal input 16, and 1701
or 1920 at focal input 100, depending on the selected speed. These
checks do not establish the brightness at which a
particular lens and ISO ceiling will make the camera use a slower speed.

### Shutter and file comparison

Stock and the packed candidate each saved four 4032×3024 files. For
each shot the dial sample selected P or A, the info setter selected
the speed and the scanner received HALF and FULL. The no-lens focal
input was 100. Both images used X-Sync 1920, Auto ISO high 2304 and
default 1536. The following results matched:

| Dial | Setting 269 | Threshold at +46 | EXIF program | ExposureTime | ISO |
|---|---:|---:|---:|---|---:|
| P | 1536 | 1701 | 2 | 10/20 | 1600 |
| P | 1920 | 1920 | 2 | 10/20 | 1600 |
| A | 1920 | 1920 | 3 | 10/20 | 1600 |
| A | 1280 | 1701 | 3 | 10/20 | 1600 |

The shutter limit is an Auto ISO threshold, not a guarantee about the
saved exposure time. The lab supplies a dark frame and the camera reaches
the ISO ceiling. Focal length and aperture in EXIF were both 0/10.
The replay checks the input at `0x6E873E59`, the stored threshold at
`0x6E873E65`, the program limits at `0x6E873E8A` and the exposure record
at `0x6E873F4C`. It checks the named file for each exposure, including
the original `Version 1.6` Software field.

The earlier second P result, 1/15 s, depended on stale metering data.
Disabling just the [sensor refresh](issue-175-e-p3-emulator-parity.md)
on stock reproduced it. In grids 1 and 4 all 1,296 bytes were nonzero.
The 124 events at the four exposure sites still matched, so checking
only the thresholds missed the error. With fresh data the stock and
packed images read 606, 606, 606 and 607 all-zero grids respectively
and saved the four times above. The replay checks each grid, all 31
calculations per shot and the exact EXIF fraction. The revised checks
caught 45/45 exposure and 13/13 EXIF mutations, including a stale file
control. No survivors. Maximum CRAP in `exposure.mjs` was 4. The menu
replay previously caught 28/28.

The comparison above covers the exposure fields. It is not a byte-for-byte
match of the private MakerNotes. In order, the four 41,986-byte APP1
prefixes differed from stock in 0, 7, 1 and 3 bytes. The FocusInfo
templates at `0x6E9F7DC8`, `0x6E9F8158` and `0x6E9F81A0` map tags
`0x0202`, `0x0328` and `0x1501` to record offsets `0x1578`, `0x2382`
and `0x24CC`. On the second P shot the first word of `0x1501` was
`0x6E865E78` on the candidate and zero on stock.

**Follow-up: recycled memory in the no-lens replay.** On both images
the firmware loads the pointer at request +52 (`0x6E794464`), reads
word +40 at `0x6E7945D4` and stores it at `0xADE26FCC` at `0x6E7945DA`.
The value is present before serialisation. Passive write watches on
the source and destination, including both RAM aliases, showed:

- On the candidate, the first shot's message constructor at `0x6EB963DD`
  stored the callback from `0x6EE15B3B` at `0x600D2468` at 10,872 ms.
  The pool slot at `0x600D2440` was reused for shorter messages. None
  overwrote that word before the second shot read it at 23,373 ms.
- Stock constructed the same message elsewhere (`0x600D2984`).
  Its second shot used `0x600D2768`, which `0x6EFBCD50` had cleared
  at 23,017 ms. An early test marker there was cleared too.
- In separate diagnostic runs, writing `0x5A7DB218` before the second
  shutter press on the candidate and at `0x6E795806` after the last
  clear on stock put that exact marker at JPEG offset `0x34A8` on
  both. The unmodified runs above did not supply a marker.

Stock delays of 0, 1, 3, 7, 17 and 101 ms varied the other two fields
but never reproduced the callback in `0x1501`. This explains the source
of the four bytes, not why the allocator picked different slots or
what a physical lens would supply. Keep the private difference visible.

```sh
E085_EXIF_IMAGE=build/e-p3-v27/OLY_E_085_1600_0000_0000.BIN \
  build/node/bin/node --test --test-concurrency=1 --test-reporter=tap \
  emulator/e085/min-shutter.test.mjs emulator/e085/photo.test.mjs
```

### Menu relocation

The builder moves the existing SLOW LIMIT item and its parallel child
from F to E, after ISO-Auto. With the six private rows installed, the
result is absolute index 48, E ordinal 7. E grows from nine to ten rows
and F shrinks from three to two. All 79 records and both sentinels were
compared with the original menu build. The two English strings occupy
their original allocations at `0x58FE28` and `0x592F2E` in block 1.

In the inspected virtual LCD images the stock and moved popups both
opened on 1/60. UP selected 1/50 and OK saved 1450. DOWN followed by
MENU cancelled the pending change. X-Sync remained 1/180. The English
help fit in three lines and the two remaining F rows were visible.

The English allocations are 36 bytes for the label and 136 for help,
including each terminator. The next strings start at `0x58FE4C` and
`0x592FB6`. The first test used the edit's own length, so it missed an
extra UTF-16 zero that erased the next string's first character. The
test now uses the two independent stock lengths. The revised tests caught
all 17 MIN SHUTTER mutations, 12 row mutations and two popup mutations.
The generator and device checks caught six and ten respectively. No
mutations survived. Maximum CRAP was 12.7 in `relocate`.

The first stock restart discarded the RAM banks before the native save
and read the default 1536. The lab does not finish power-off. As in the
stabiliser replay, the test now boots once with the pending banks, checks
the guest wrote flash and starts again from those pages alone.

With that sequence both stock and the moved virtual menu passed the
full 39-choice UP cycle, wrapped back to 1/50 and retained 1450 after
the flash-only restart. X-Sync and ISO-Auto stayed at 1920 and 1.
The replay checked the E/F boundary, both rows in F and the first row
of G. The single named test passed with no skips. It requires the exact
initial ISO-Auto value rather than learning it from the menu under test.
The original menu-only trial caught all 26 targeted replay mutations.
Maximum replay CRAP: 5.

The corrected bit-search device passed 77/77 live checks comparing stock
with BODY 1.B. The separate 10/10 boot and updater control used stock on
both sides. That run did not test the combined updater.

Run the virtual trial against the [BODY 1.B menu build](issue-147-e-p3-sdk-port.md)
after unpacking stock as above. The trial applies only the five menu and
text differences to the emulator's flash.

```sh
python3 -I "research_notes/E-P3 live view/test_min_shutter.py"
python3 -I "research_notes/E-P3 live view/min_shutter.py" build/min-probe.json
E085_MIN_IMAGE=build/e-p3-v27-menu/OLY_E_085_1600_0000_0000.BIN \
  E085_MIN_PROBE=build/min-probe.json \
  build/node/bin/node --test --test-reporter=tap emulator/e085/min-shutter.test.mjs
```

## Combined image checks

The combined builder starts from the 580 operations in
`builds/e-p3-v27-sa.json`. It replaces the BODY marker and the three
menu tables in place, and corrects six display heights in the
[review routines](issue-145-e-p3-aspect-ratios.md#45-live-and-immediate-review-checks).
Two English strings and eight
[Face Priority edits](issue-146-e-p3-face-detect-mf.md#5-virtual-flash-probe)
bring the first two candidates to 590. There is no separate MIN SHUTTER updater.

For `02299b6`, an independent application to the two decoded stock blocks checked all
60,706 destination bytes for overlaps and checked the 126 digest guards
and the remaining literal guards. It decoded the four face call targets
from their signed displacements. The two editing calls, the original
composite service, the cached save and restore calls, the still exposure
calculation, both program records and the three other version formats
matched stock. The resulting block digests are:

| Decoded block | SHA-256 |
|---|---|
| MAIN | `865e7ba733dc865b0db53083b3413fb3ca13772ba7b75c79ae374937a8761e97` |
| Resources | `f26c713c4d9393e82321228179f679c175e2f4819cce441acc59fe1ee3a85671` |

The independent pack passed the stock difference check. Unpacking it
gave both digests above. Of the 60,706 bytes covered by the edits,
48,499 changed. Compared with `38cae74`, only the low byte of each
of the six height loads changed. The original MAIN SHA-256 was
`89e03bade885b4e008b7642a96afa7ee04ffff53175400c41760c130301d7806`.
The original installation tests rejected damage to each face
redirect, the moved row, its child, both tab sizes, the marks pass,
the still exposure calculation and both program records. The two
builder tests, 16 staging tests and six marker, installation and reset
tests passed. Targeted mutations: builder 12/12, staging 14/14,
BODY detection 6/6, reset 5/5 and installation 29/29. No survivors.

After the six-byte correction, both builder tests and all 16 staging
driver tests passed. The builder caught 21/21 targeted mutations and
the staging driver caught 14/14. Maximum CRAP was 3 for the builder
and 24 for the staging driver. The independently packed image matched
the `02299b6` digest below.

### Direct Picture Mode and Super Control Panel

The next candidate replaces five operations: the Fn callback, bitmap data,
bitmap directory, nine source rows and aspect handlers. Two new redirects
bring the total to 592. The code uses the [native one-row selector](issue-144-e-p3-fn-film-looks.md#7-emulator-results-and-camera-questions)
and [separate grid bitmaps](issue-145-e-p3-aspect-ratios.md#super-control-panel).
An independent check applied all 126 digest guards and 466 literal guards
to stock. The 62,411 destination bytes did not overlap; 49,720 MAIN bytes
and 484 resource bytes changed. The independently packed file decoded to:

| Decoded block | SHA-256 |
|---|---|
| MAIN | `5cfbcf5e75d8b44bf48f8145f0705088c93ce46a69fd42e70bec407104b6b1a3` |
| Resources | `ffdfa3e19d92fed172b8ec92e0a069d85279cfd880699bfdcfda84a27b098c4e` |

Outside those seven ranges, all four decoded blocks matched `02299b6`.

### MF frame updates

The full run at `eed3722` passed Fn and 9 of the next 12 replays.
Peaking and zebra disappeared in MF, the Custom Menu replay lost its
meter and the standalone meter replay found no private plane on the LCD.
In MF the face correction stopped the native frame task. MOV published
the right pixels, but DISPLAY skipped the img3 store because its native
buffer address was zero. A trial that allowed that store still left
stale pixels. On a flash-only restart it also lacked a palette and width.

The replacement uses the [native video-driven frame task](issue-146-e-p3-face-detect-mf.md#frame-updates-without-face-detection).
The packed image passed the original 200 ms contrast changes and the
S-AF → MF → C-AF marks replay. The independent rebuild matched `eed3722`
outside two MAIN ranges: the five-byte selector jump at `0x6E788733`
and 135 bytes at `0x6EA6CC00`. All 127 digest guards and 467 literal
guards matched stock. The 62,551 destination bytes did not overlap.
49,851 MAIN bytes and 484 resource bytes differed from stock. MAIN SHA-256:
`3a984736ace7764e7625489b7ed0ae717e3facad796468b688d9d082fe6ebe3b`.

The initial 16 named replays passed (1 + 12 + 2 + 1) with no failures, skips,
cancellations or TODOs. Ten bursts saved 48 matching files. After
committing the settings and discarding RAM, the MF replay moved both
marks by +32, −32 and 0 pixels from the reference positions. Each LCD
check passed after 200 ms with mode 2, width 360 and img3 enabled.
Boot and updater passed 10/10, including exact rollback and rejection
of a damaged file without changing flash. Live checks passed 77/77:
stock and candidate each had one native start, 813 requests and 283
frame wakes, the last 13 ms before the deadline. The packed file and
local card copy matched the independent rebuild.

The [default Fn and M-mode check](issue-175-e-p3-emulator-parity.md)
also passed separately at four timings after correcting the lab's
metering samples. The first expanded run passed Fn and 12/13 replays
in the second group, including default Fn. It stopped on the stock
1/15 s expectation described above, before the final two groups.

The corrected rerun passed 17/17 named replays (1 + 13 + 2 + 1),
including both the dark P/A exposures and the initial M-meter blink
phase. Each TAP summary had zero failures, cancellations, skips and
TODOs. The bursts saved 7, 4, 7, 6, 4, 4, 4, 4, 4 and 4 matching
files. Boot and updater passed 10/10 and live checks passed 77/77.
Stock and candidate again had 813 requests and 283 wakes, the last
13 ms before the deadline. The back-off wrapper returned 145 after
suspending and resuming the job. The builder printed its final staging
record and all three files (independent pack, canonical image and local
card copy) matched the SHA-256 below. No firmware bytes changed.

### Separate slow-card experiment after the E-PL8 startup failure

The earlier E-P3 loader ran in MOV_TASK, unlike the E-PL8 album-open hook.
I used the packed combined candidate with a new FAT16 card containing
only `DCIM` and `LOOKS/ART5.LUT`. The 722-byte file from the E-PL8 trial
had SHA-256 `de665479a08a8c16001300c50daedcbd6a4c3d02cf3c29c399a15952529bff63`.
From the loader's first open until its return to `0x6E89AF70`, I
delayed the 14 queued read callbacks at `0x6E7BF223` without changing
the transferred data or status. I sampled GUI state every 100 ms.

| Delay per callback | Loader returned | MOV wakes by 5 s | GUI at 5 s | First shooting sample |
|---|---:|---:|---|---:|
| 0 ms | 277 ms | 283 | 2/3 | 3.5 s |
| 100 ms | 1,675 ms | 200 | 2/3 | 4.9 s |
| 150 ms | 2,375 ms | 158 | 1/5 | 5.6 s |
| 250 ms | 3,774 ms | 74 | 1/5 | 6.9 s |

All four accepted only slot 5, installed the exact curve and `SD TRI-X`
label, left the file intact and had a MOV wake 13 ms before the deadline.
The last two **failed** the normal five-second gate. Both left warning
state 1/5 without intervention and stayed in shooting through 8.1 s.
This demonstrates delayed startup, not a reproduced reset loop. The
experiment did not delay mounting or model physical watchdog expiry.
The separate BODY 1.P camera test passed on 28 December. It did not
exercise the SD reader.

#### Where the card bytes went

With the superseded `a4d07abc…` image and the same ART5 file, the native
segment reader copied `0x3E2000` bytes from `0x4035CC00` to `0xAE69E000`
at 0.789 ms. They matched the decoded image. This flash transfer is
separate from the filesystem reads below.

Through-start and the first open occurred at 268.294 ms. All six
opens used buffered `"r"` at `0x6E9735B8`. Only ART5 opened a stream.
Of 14 SD transfers, 12 read directories. The two data sectors at card
offsets `0x1D000` and `0x1D200` went to `0x60232500` and `0x60232700`.
The callbacks reported the uncached aliases `0xA0232500` and `0xA0232700`
and success. At close, all 722 bytes matched at both `0xAEA78400` and
`0x6EA78400`. The loader returned at 277.467 ms with only bit 4 set
in both masks. The original file was intact. This differs from the
E-PL8 direct-read trace. Aliases share backing memory in the emulator,
so agreement here does not demonstrate physical cache coherence.

An in-memory experiment checked the free-running counter between slot
reads and discarded the entire staged set after 100,000 ticks. With
six files and no delay, all six were accepted in 9,952 ticks. With
250 ms per block, the first open, read and close took 1,002,061 ticks
before the check could reject them. Delaying just the sixth file by
150 ms per block discarded the five earlier rows too. All five trials
reached shooting by five seconds, but this **does not bound a blocking
file call**. Also, the native CMIO builder had already read the built-in
WB, matrix, wheel and gain tables at 20.865 ms, before card mount.
The experiment is not in the build. Selecting a bank at through-start
alone cannot change values copied earlier.

### Reset prefix and EXIF review

The E085 lab supplies MAIN `[0,0xEBE0)` before the first guest read.
The routine, boot and live-view checks accept only the stock prefix
or that same prefix with the four-byte copy limit at `0x6E60190C`
changed from `0x6EA6C974` to `0x6EA80000`. The latter logs the
first-stage loader assumption. The updater does not contain this
loader. The owner confirmed that the camera displayed BODY 1.P from
the extension and returned to live view after a restart. Only the
emulator checked all 79,500 bytes. E-P5 has its own prefix and no such exception.
Changing MAIN `+0x7400` and recomputing the container checksum caused
the routine checker, boot driver and live-view lab to reject the image
at the prefix check, before guest execution.

The earlier name hook could overwrite a custom ImageDescription on
CPU 0. The builder at `8f77c03` linked `desc.S` with `KEEP_DESCRIPTION`
and checks its 122-byte result. It compares the record at +1448 with
the 32-byte template at `0x6E87A820`, immediately after the ten name
rows. Only the exact space-padded Olympus description ending in NUL
can be replaced. The original probe builds keep the 99-byte hook.

The routine check runs the native template copy at `0x6E8D8512`,
then varies each byte independently, including padding and the final
NUL, with TRI-X 400 selected. It checks the record and the entire
serialised TIFF.

The separate `exif-output.mjs` check runs the E085 ART constructor
(`0x6E8DD01A`) and output preparation (`0x6E8E2616`) before calling
the installed serialiser. The helper at `0x6E8E2CAE` clears the first
ART pair. JPEG rebuilds it; RAW keeps that pair clear and retains the
effect and strength in the full pair. The test follows EXIF, MakerNote
and CameraSettings directories in the output to tags `0x0529` and
`0x052F`. It checks Natural, ART 1–6, Diorama and Cross Process with
both the stock description and an owner description. The 18 unmodified
stock outputs, in test order, have aggregate SHA-256
`cde9b2998eb9b0d2349ce61e544060e70c2c85ed44043f28b4d80e0efcaba1a8`.
This checks prepared metadata, not a shutter-generated ORF. The getter
returns the same mode as the record. It does not establish what happens
if they differ or the user selects another ART variant.

### Startup crop and SD colour data

In a separate packed replay the first live origin was `(0,0)` at
283.72 ms on a fresh 4:3 boot. After saving 65:24 and restarting from
flash alone it was `(0,122)` at 267.03 ms. The first video commits were
417.11 and 400.43 ms respectively, after the first OSD at 116.78 ms.
The Fn replay checks the origin throughout startup, including the first
video commit, for both assignment orders (4:3 and restored 5:4).

**Failure at `8f77c03`:** in the six-file trial, E085 built the initial `CMIO`
record at 20.864 ms, mounted at 51.361 ms and did not open the first
look until 268.290 ms. On real guest shutter paths the JPEG names and
ART pairs were correct, but the in-memory shot still held the built-in
white balance and matrix. The update at `0x6E8D9927` did not refresh
them. Independently varying the four input tables in the guest
initialiser changed exactly these ranges in its 4,288-byte output:

| Table | Source | CMIO offset | Bytes |
|---|---|---:|---:|
| White balance | `0x6E95056C` | 44 | 8 |
| Pop Art matrix | `0x6E9506FA` | 898 | 18 |
| Colour wheels | `0x6E950BC2` | 1324 | 120 |
| Chroma gains | `0x6E950D30` | 1684 | 20 |

The RAW ImageProcessing directory references the enclosing 5,120-byte
field at shot offset 9532 (tag `0x0635`). A correct label alone cannot
establish that an SD look reached this field. That candidate
read files synchronously in MOV. A deadline checked between
reads cannot bound the first blocking call. Keep the candidate off
the camera.

An independent application of the 595 operations checked 467 literal
and 128 SHA-256 guards. The 61,816 MAIN and 790 resource destinations
do not overlap. Only operation 417 changed, and the builder appended
one operation for the template. The resulting MAIN SHA-256 is
`7ab1a02dc87b24812ab0fd6a404381a975030a652ee3a0473b09a57b748378bb`.

The first pack of `a4d07abc…` passed the previous 17 named replays,
including ten bursts with 48 matching files. It passed 10/10 boot and
updater checks and 77/77 live checks. Stock and candidate each recorded
813 requests and 283 frame wakes, the last 13 ms before the deadline.
The independent pack, canonical image and local staging copy matched.
This run began before the buffered-read replay and prepared JPEG/RAW
comparisons were added, so it does not clear the expanded regression.

The second pack of the same bytes passed all 18 distinct replays in
groups of 1, 14, 2 and 1, without failures, skips, cancellations or TODOs.
The ten burst counts were 7, 4, 7, 6, 4, 4, 4, 4, 4 and 4. All 48 files
matched. The run included the buffered card reads, both flash-only Fn
restart orders, 32 custom descriptions, 28 whole-TIFF comparisons and 36
prepared JPEG/RAW comparisons. Boot and updater passed 10/10 and live
view passed 77/77. The independent pack, canonical image and local card
copy were byte-identical. The tested sources did not change during staging.

**Two additional checks failed outside staging.** The six-file trial
above still has stale colour data. The [bracket trial](issue-143-e-p3-film-name-exif.md#combined-image-review)
also reproduced a wrong name when the current setting and the shot
disagreed. These failures invalidate the earlier pass.

### Isolated SD reader and recorded film names

The 651-operation revision moves the file calls out of MOV. The
[reader](issue-202-e-p3-sd-looks.md#combined-reader-and-publication)
can finish late without changing the active tables. It uses the
existing task 82 after the task's own work. The still caller refreshes
only the four ranges above. Both RAW Data Edit callers and the common
updater retain their original instructions.

The [output hook](issue-143-e-p3-film-name-exif.md#recorded-mode-hook)
uses the shot record rather than the current mode. The revised decoded
MAIN has SHA-256
`063bf7b186856b18f9da164aa1902d45e82843336b8c9735e97092337c507936`.
Its routine replay passed the 18 bracket and 72 RAW Data Edit selections,
32 owner-description controls and 36 prepared output comparisons. In a
virtual-flash replay, Natural produced an ORF and ART 1 and 5 each
produced an ORF and JPEG. Both pairs had the expected card names and
the RAW records contained all four refreshed ranges. With ART 1 data
delayed, the reader closed the file after through-start and left the
built-ins selected. These are separate from packed staging.

An independent application of the 651 operations checked 513 literal
guards and 138 SHA-256 guards against stock. The 68,675 MAIN and 790
resource destinations were disjoint. Of those bytes, 57,155 changed.
The independent pack matched the canonical image below. Rebuilding
the spec gave the same JSON. All three builder checks and the B, Z
and 2.7 menu-reset controls passed.

The first packed run of this revision stopped before the aspect, IS,
boot and live groups. The Fn assignment replay passed. The next group
passed 15 of 17, including the 17 RAW/JPEG files, late reader and all
48 burst files. The fresh MIN SHUTTER trial counted 608 dark grids
where the older image had 606. The default Fn trial differed in LCD
timing and included an unrecognised frame after the icons faded. These
are failures of this run. The earlier 18-replay pass does not cover it.

The timing trace repeated the four shots with fresh settings on each
image. Stock read 606, 606, 606 and 607 grids. The revision read 608,
607, 606 and 607. Every byte was zero. On the first P shot the two
additional grids arrived at 6.059 and 10.059 ms. On the second P shot
the additional grid arrived at 13.994 ms. The last A shot on **both**
images had an early grid at 10.059 ms. A newly submitted statistics
request takes at least 16.683 ms. In each trace five further grids
preceded the first still calculation, then 601 followed HALF release.
On the first P shot the first calculation moved from 116.577 to
134.577 ms. The next two ran at 510.427 and 562.028 ms on both images.
All 31 calculations per shot matched the expected inputs, thresholds
and limits. Each JPEG reported ISO 1600 and 10/20 s. The decoded
`0x6E870000..0x6E878FFF` range, including the callback and exposure
code, matched stock byte for byte.

Moving only the stock shutter timing by 3, 17 and 101 ms produced
grid counts `[608,606,607,607]`, `[607,608,606,606]` and
`[608,607,607,607]`. At +3 ms the first P shot had the same 1,213
command-7 callbacks as the revision. Both read grids after callbacks
1 and 3, then 8–12. The first two came from requests already in flight.
The replay now checks those separately, requires exactly five further
grids before each of the first three calculations and exactly 601 on
restart. An early reading cannot replace a missing later one.
The packed MIN SHUTTER replay then passed on its own. An independent
[stock redraw control](issue-175-e-p3-emulator-parity.md) also matched
the +101 ms candidate sequence when the first stock key moved by 1 ms.
The exposure checks caught 56/56 metering and 13/13 photo mutations.
The exact 16.683 ms boundary uses a zero time origin so floating-point
rounding from a previous shot cannot change which side it falls on.
The Fn checks caught 21/21 opening, 18/18 phase and 44/44 replay
mutations. Of the 16 functions in `stock-buttons.test.mjs`, `replay`
had the highest CRAP score (9). The watchdog checks caught 14/14.

The next packed run passed all **21 distinct replays** (1, 17, 2 and
1), with no failures, cancellations, skips or TODOs. The two timing
checks passed together. The ten bursts saved 7, 4, 7, 6, 4, 4, 4, 4,
4 and 4 matching files. Boot and updater checks passed **9/10**: both
images booted, but the reports differed after removing the expected
stabiliser messages. Stabiliser transactions went from seven to zero.
The stock updater accepted the candidate, rollback restored every
block and the corrupt image was refused without a write. Staging
stopped before the live group and left no card image.

**28 December: combined staging passed.** The emulator now sets the
same cold switch levels in both drivers and compares the [complete
event order](issue-175-e-p3-emulator-parity.md#cold-boot-comparison-2026-12-28)
for stock and selectable IS. With the firmware unchanged, the full
run passed all 21 named replays (1, 17, 2, 1), the same 48 burst files,
10/10 boot and updater checks and 77/77 live checks. No replay failed,
was cancelled, skipped or marked TODO. The source manifest stayed at
`b9a7f4906d47a1db0a49cd4cf47bddf668bacf23974f4af96f7ca09bb83c5819`.
The independent pack, canonical image and local `card/DCOLYMP/E0859999.BIN`
were byte-identical. No file was copied to a physical card.

All three builder tests and 16 staging-driver tests passed. The scoped
Python trials caught 56/56 mutations (18 staging, 2 combined builder,
9 recorded-name, 26 bank and 1 overlay link). Maximum CRAP was 24
in the staging driver. The linked overlay trial caught 29/29 mutations.
The guest branch trace gave a maximum C CRAP of 24 in `stage`.

The RAW model supplies a strip length and an interrupt. It does not
compress pixels. Execution in the extended range, physical cache
behaviour, stack headroom, card timing and exclusive use of the SDK
reservation remain unverified. Keep this revision off the camera.

## Builds: reproduce and rebuild

| Build spec | Firmware SHA-256 | Pinned | State |
|---|---|---|---|
| `builds/e-p3-v27.json` at `38cae74` | `6f1376fdb972376bf982c33379b9582fea697d1bb778b60bd7d2d64d86c16ab3` | no | superseded; JPEG rounding in immediate review |
| `builds/e-p3-v27.json` at `02299b6` | `69dccb0b5201cb91ce6881e52c1101bcd7876a541d455a35630221c6309f8ee4` | no | superseded; Fn reopened the cached row or tile |
| `builds/e-p3-v27.json` at `eed3722` | `2428db5f9eb7a573c78dc323bb58a29627d396f67c13f1f365885ac64b8ddb5e` | no | superseded; failed three MF replays |
| `builds/e-p3-v27.json` at `10c828c` | `66f1c9c63bc4176f13debe3147885ca46c21bd3ccfe744e1cc3a12adbfe12c43` | no | superseded; overwrites custom descriptions |
| `builds/e-p3-v27.json` at `8f77c03` | `a4d07abc029556f5e8c093eee0d9f9ae0a930e129860d288a1691f0527ddcd20` | no | superseded; 18 replays passed, failed SD colour and bracket checks |
| `builds/e-p3-v27.json` | `15818364612284a2136d85222a24190acfde8838e0779fabbe89f1c5042c2790` | yes | built, combined staging passed; six-slot emulator reference |
| `builds/e-p3-v27-controls.json` | `1d44fe69b74ecc91862f2f5ab81752907c7184f7f0549c130cc91fcd1bf37e57` | yes | on camera, BODY 1.G controls and live display failed, no LUT reader |
| `builds/e-p3-v27-controls-live.json` | `f519d5ec977fe12cc74347b56c9fcfd9bdec19a3bf9e10def6b83ffd74079aa4` | yes | on camera, BODY 1.H Fn actions work, display failed, no LUT reader |
| `builds/e-p3-v27-controls-display.json` | `464bbe790afae09b84916eeb2963107163f8d9a4413c6d44fbf4de3f1b080ac0` | yes | on camera, BODY 1.J overlays visible, blinking and Zebra faults, no LUT reader |
| `builds/e-p3-v27-controls-zebra.json` | `af0923bc6cba8d647deb0b954477a9f3d091ea4b1b9eef1e3fb09d27bd6514a8` | yes | on camera, BODY 1.K Zebra and level work, still blinks, no LUT reader |
| `builds/e-p3-v27-controls-steady.json` | `3bf5adf8480a843255f80d025d1306f60bac9cb3f6c0be559340150c91044e9a` | yes | on camera, BODY 1.N stopped blinking, PRO-MIST preview slow, no LUT reader |
| `builds/e-p3-v27-controls-mist.json` | `98798ac5781609182c1a940e6e132ec313787f0a2b7031082cc772c2189c95af` | yes | on camera, BODY 1.R, PRO-MIST preview passed, no LUT reader |
| `builds/e-p3-v27-controls-preview.json` | `d82eddbf45001f0dedefb47703a120d0000fd9324008dc5d9ad94c82e427e375` | yes | on camera, BODY 1.U, Zebra and peaking passed, meter responds, REL font and position need correction, no LUT reader |
| `builds/e-p3-v27-controls-compact.json` at `d04187b` | `055472920819854bea2c8134c1e466fff1390b7ad460ad644176d94b49b1b125` | yes | superseded, BODY 1.Y, compact REL bar, never on camera |
| `builds/e-p3-v27-controls-frame.json` at `7e97b08` | `06142b17f5f11f191e2a843873a773c3c294552b38c8e9b599b519e0c5dba3bb` | yes | superseded, BODY 1.X, frame only, never on camera |
| `builds/e-p3-v27-controls-frame.json` at `eab7ab0` | `b6c13c820873fbb686534f2ad4b10da01ac286ca516d7a9d87af349b3a0f7178` | yes | superseded, BODY 1.X, closing frame and transparent Battery %, never on camera |
| `builds/e-p3-v27-controls-frame.json` at `7ed5014` | `389779b82d123c055020903d1d1a7bbbb7b8fadf01f52ddfd1b4e99f0114f1de` | yes | superseded, BODY 1.X, first stacked layout, never on camera |
| `builds/e-p3-v27-controls-frame.json` at `d12d197` | `26ba988944b90f2156046d6259498540983a57ad2424688b6b9c1eb094b97b98` | yes | superseded, BODY 1.X, lower stacked name, never on camera |
| `builds/e-p3-v27-controls-frame.json` | `ef36071ae02b659c412d2c0b4f549979115862f66bc8c761185251d3847045dd` | yes | on camera, BODY 1.X: duplicate MF brackets and intermittent flicker |
| `builds/e-p3-v27-controls-smooth.json` at `d7aa9c9` | `7596ecbf70a83a8f5b37fb185ea69ab17435a847f5dbf42d3e1f01476132db2a` | yes | superseded, initial BODY 1.D, frame disappeared during HALF, never on camera |
| `builds/e-p3-v27-controls-smooth.json` at `970fae1` | `e460e2817000544847faa6f2729fc9224bec6060584cc63565d58985ab2db9d6` | yes | superseded, BODY 1.D retained the frame but lost peaking colour during HALF, never on camera |
| `builds/e-p3-v27-controls-smooth.json` | `b854ef9a87cf29c0072e5c41b24f481d76df88e6d8f5ee2027bf655e059efd03` | yes | on camera, BODY 1.D with HALF palette restoration; owner reported lettering and histogram placement issues |
| `builds/e-p3-v27-controls-count.json` | `650530d33ede5703eb5ea66a365c96527dd84ddac55506514e5ffe5983646fbc` | yes | built, BODY 1.Q, emulator passed, superseded for camera testing (`570c5c3`), built-in looks only |
| `builds/e-p3-v27-ten-count.json` | `7d67e18a563ea34c76b31ba8ac91b9e1862cf8886ff085699b1bc4a8b1dbdec8` | yes | built, BODY 2.7, emulator passed, ready for the combined camera test |

The [combined build instructions and results](issue-211-e-p3-ten-art-slots.md#combined-1q-controls-and-ten-slot-reader)
cover the 1.Q controls and ten SD slots together. Use one camera update
for both. The two builds matched at 30 settings checkpoints.

### Group 2: BODY 1.Q

On 1.D the owner saw Film name move from above A to below Battery %
on histogram INFO. The linked `E085 count labels` tests first failed on
1.D: even LEICA M moved, and the percentage ended at private row 38
instead of 40. The original check forced the upper position in GUI state
4, and its 300-pixel scan also intersected the histogram.

The native `21` on the 1.D LCD matched bitmaps 702 and 701 at (597,443)
and (614,443) including all seven grey levels. The counter uses individual
digit images. `count.h` adapts those shapes to the overlay's 2×2 samples,
with matching narrow capitals and a transparent surround. The white ink
is 24 LCD pixels high, against 23 for the native antialiased digits.
Battery % starts at (26,58); Film name starts at (14,380). All ten
English names fit one row including the outline, ending no later than
x=183. The linked test supplies names for all ten slots. The 1.Q
build uses the seven film names from 1.D; ART 7, 9 and 10 retain their
stock behaviour. The histogram starts at x=187. Wider custom names split after
eight characters. Both rows fit between the touch button and mode tile.
If a stock icon occupies this area or an enabled layer has an unknown
address, hide the name until the area clears. Never move it up to Battery %.

Rebuild using stock E085 1.6, the pinned 1.D JSON and the MN10300
toolchain in `build/toolchain/bin`. The builder checks the input hashes,
linked overlay, expected free bytes, edit ranges, repacked image and
output pin. Only the BODY marker and overlay change. The 4,049-byte
overlay ends before the aspect badges at `0x6EA6E000`.

```sh
python3 -I tools/fetch.py e-p3
python3 -I "research_notes/E-P3 live view/count_revision.py" builds/e-p3-v27-controls-count.json
python3 -I tools/make.py builds/e-p3-v27-controls-count.json
```

The [camera sheet](../releases/e-p3-v2.7-test.md#body-1q-counter-style-labels)
keeps the physical focus checks open. The owner's lettering report did
not confirm smooth motion or continuity during HALF.

#### Compare settings on 1.D and 1.Q

The two pins above matched at all 16 checkpoints. The reader compared
32 full reports (616 rows × five fields each): two idle reads,
off/cancel/on separately for Focus meter, Film name and Battery %,
off/cancel/high for Zebra, live view and restart from flash alone.
Only the reviewed setup changes to 410, 413, 580 and 1012 occurred.
The guest getters for 7040–7045 ended at `1, 1, 1, 3, 2, 3` on both
images. The first comparison stopped because the emulator still expected
the old position for Min shutter on 1.Q. Selecting the same menu layout
as 1.D allowed the full comparison to run.

```sh
PEN_CAMERA=../firmware/camera/pen_camera.py \
E085_SETTINGS_BASELINE=build/e-p3-v27-controls-smooth/card/DCOLYMP/E0859999.BIN \
E085_MENU_IMAGE=build/e-p3-v27-controls-count/card/DCOLYMP/E0859999.BIN \
build/node/bin/node --test --test-reporter=tap --test-name-pattern='Zebra settings match' emulator/e085/custom-menu.test.mjs
```

The first staging run passed 26 packed replays before the aspect test
rejected the startup writes. The test recognised 1.D's 44-byte state
but had no entry for 1.Q. Both versions must now show exactly five AC
samples and the same six menu links, with every other byte of the
reset copy intact. The menu reset test corrupts each state and link byte
individually to check that any additional write still fails.

The nine-aspect replay then passed, as did all 14 reset checks. The
full rerun on the same pin passed 28 distinct packed replays without
skips, boot and updater 10/10 and live view 77/77. The staged updater
matched the independent reconstruction from the 1.D image byte for byte.
The M-mode Fn opening matched the complete stock +3 ms trace, as on 1.D.
All ten ART previews passed; 22 bursts produced 115 matching files.
The five-aid test retained the white corners and both colours on all
113 HALF updates, including 14 without a native buffer. None of 150
Zebra display updates went blank.

Seven builder tests and 19 host gate tests passed. The overlay checks
accepted all 15 build specs and rejected a damaged copy of each. Targeted
mutation checks caught 170/170 changes (86 C, 22 Python, 53 JavaScript
and nine reset checks), with no survivors. The host C fixture exercised
all 60 branch outcomes in the four caption functions, including
unsupported characters, both buffers of each layer and the scan edges.
The maximum measured CRAP score was 17 (`link` and `check_descriptions`),
below 30. The 12 linked display and version tests passed, including
the 85/86-column wrap boundary, 15 wide letters, independent switches,
stock layer aliases, AF handoff and a withdrawn native frame during HALF.

With both labels on, the paired A-mode replay showed ORANGE & TEAL
moving under Battery % on 1.D. On 1.Q the same 172 × 28 crop above A
and 72 × 28 battery crop matched the independent rasters in normal view,
histogram INFO, 400 ms into HALF, 850 ms after release and normal view
again. Each composite had 4,988 overlay pixels. Clean INFO had zero.
All six 720 × 480 images matched 1.D outside the two label areas.
The local `1D-*.png` and `1Q-*.png` comparisons are in
`build/e-p3-v27-controls-count/`.

### Group 2: BODY 1.D

**Camera candidate `f5a5d78`:** `tools/make.py` passed 28 distinct
packed replays without skips, 10/10 startup and updater checks and
77/77 live checks. All ten ART previews refreshed on every display
tick. Across 22 bursts in the six film slots, 115 exposures produced
115 matching files. Zebra stayed visible for all 150 updates, including
five during redraw. The local updater matched the independent rebuild
in all 46,596,160 bytes. This trial uses built-in looks only.
The [camera checks](../releases/e-p3-v2.7-test.md#body-1d-smooth-focus-frame)
cover the remaining real lens, LCD and power-off behaviour.

**Palette revision:** `held_frame` now applies the published peaking
and Zebra colours after rechecking the private plane. This is the
same palette function that runs during a normal DISPLAY update. It
leaves the stock entries alone when no marks are active or need
clearing. Inlining keeps the MOV and normal DISPLAY code byte-identical
to `970fae1`. The first change is at overlay offset `0xEA0`.
Only operation 515 changed. The overlay occupies 3,998 of 4,096 bytes.
The JSON SHA-256 is `9a81ff6f2f4b2f0f343cb1cf79cbf3048dd683cd177d0a23926477d9d4aa7c5d`.
Applying only this overlay to the preceding image and adjusting its
MAIN checksum produced the same digest as the builder from stock.

The palette revision retained all four corners for 449/449 updates
across the twelve half-press timings, including all 58 with no native
buffer. In the separate settings-report replay all 37 updates stayed
enabled, including the eight without a native buffer. The held LCD
showed 1,200 frame pixels and no inner brackets with the meter on,
or just the 154 native pixels with it off. Both sets of seven LCD
composites matched `970fae1` byte for byte. The delayed sensor replay
also matched its twelve composites and kept the corners visible for
210 updates, including 21 during redraw. This replay uses a stationary
target during HALF; `heldWidgets` also moves it during the hold.
On the palette revision all 113 updates of `heldWidgets` kept the
four corners, red peaking and magenta Zebra, including the six updates
without a native buffer. All nine composites passed the checks for
the frame, battery, film name and moving targets. The linked tests
also passed the disabled-mark and native AF handoff cases.
With either meter setting, all 616 native rows matched 1.X in AF,
in MF and on returning to AF. Row 35 followed 0 → 1 → 2.

The first colour fixture missed a wrong HALF address because it
returned a corner pixel for an unrelated read. The revised fixture
rejects unexpected addresses and the replay checks both press and
release. It caught 20/20 mutations. The separate frame replay fixture
caught 25/25. `heldWidgets`, `halfPress` and `withdrawnTarget` each
scored 4 on CRAP. The packed checker rejected 20 damaged images,
including changes to both palette stores, and caught 11/11 checker
mutations plus two paired missing-guard cases.

For `f5a5d78`, all five builder tests, four linked and version checks
and 15 historical overlay versions passed. The final targeted run
caught **175/175 mutations**, with no survivors: 25 in `held_frame`,
34 in the linked HALF code, 17 in the bracket hook, 14 in overlay
recognition, 3 in Fn selection, 23 in the builder, 3 in the trial
gate, 11 in the packed checker and 45 in the two replay fixtures.
The image corruptions above are separate. The highest measured CRAP
in this set was 18.08 in `held_frame`, below 30.

**Earlier image, `970fae1`:** The full `tools/make.py` run passed all
28 distinct packed replays without skips, 10/10 boot and updater checks
and 77/77 live checks. The emulator rejected a damaged update and kept
the installed firmware intact. All ten ART previews refreshed at the
expected rate. Across 22 bursts in the six film slots, 115 exposures
produced 115 matching files. Zebra stayed visible on all 150 updates,
including five during redraw. The local updater matched the independent
image in all 46,596,160 bytes. This revision never went on camera.

**Why `970fae1` was superseded.** The original five-aid replay
checked a moving target and LCD aliases but did not hold HALF over the
change. With live AE, Battery %, Film name, Focus meter, red peaking and
Zebra enabled, the layer stayed on and the corners remained visible
but entry 5 read `0x808000` (black) instead of `0xFF544C` (red).
The first of three holds withdrew the native pointer at 161 ms on
the replay clock. At 245 ms the stock writer at `0x6E8906F6` reset
both entries 5 and 6 to black while the published configuration
remained `0x10D`. The moving peaking and Zebra targets at (432, 240)
and (332, 240) both rendered RGB (0, 0, 0) on updates 8–10. The
normal DISPLAY path restored both colours at 362 ms. In total, three
of 113 updates lost colour, all during the six without a native buffer.
`heldWidgets` now checks entries 5 and 6 on each DISPLAY update during
HALF and release. The linked test starts the two entries at black and
checks all three peaking colours, Zebra, disabled marks and AF handoff.

On 1.X the owner saw faint brackets inside the new frame and occasional
blinking. `meter.test.mjs` with `E085_SMOOTH_IMAGE` set to the 1.X file
failed on 154 pixels in the interior. The earlier test checked the
outline alone. The 4-bit OSD layer at `0x9A900048` contained 80 pixels
of index 5 and 74 of index 6. The guest submitted bitmap 1452 from
`0xAFCBB3E0` at (286, 203). It remained visible at half-press.

The new call at `0x6F013471` skips that directory entry only for the
three shooting layouts, focus mode MF and Focus meter on. The first draw
can precede MOV, so the GUI reads setting 7041 rather than checking for
a published plane. The target picker uses a separate layout. The hook
leaves the bitmaps, stock buffers and palettes intact. The linked test
checks 31 combinations of layout, graphic, focus mode and switch,
including corrupt values, a missing focus record and the native arguments.

On 1.X the linked `hold the closed frame` check failed when the chart
changed from 255 to 245. The four gaps appeared at 95/96 and disappeared
again at the next peak. 1.D takes the median of three readings before
updating the decaying peak. It ignores changes of up to two units except
when going to zero or full scale. Travel falls from 16 to 12 units per
sample. A sustained full-range change takes eight steps plus one sample
for the median, about 300 ms at 60 MOV wakes/s. Entering MF seeds both
previous readings from the new scene. This addresses movement at the
joins. The paired HALF replay below also reproduced whole-frame loss.
The host C fixture checked all 9,409 pairs of start and target levels
and 1,331 triples of contrast readings. It caught 26/26 mutations.
LLVM recorded both outcomes of every measured branch in `travel`,
`filtered`, `median` and `sample_meter`. Their CRAP scores were 7, 2,
4 and 10 respectively.

The MN10300 builder uses the pinned 1.X spec, checks stock, the linked
overlay, the displaced call, frame input and free space, checks ranges,
repacks and checks the output hash. The overlay at `970fae1` occupied
3,899 of 4,096 bytes, up from 3,666 on the first revision. The
two history values use four bytes at `0x6EA75028`. Independently applying
the overlay, that initial state, the call, BODY letter and checksum to
1.X reproduced the first revision's digest over all 46,596,160 bytes.
Repeating the reconstruction with the new overlay and five-byte frame
input jump reproduced the revised image byte for byte. Compared with the
first revision only the jump, overlay extension and MAIN checksum changed.
The JSON SHA-256 at `970fae1` was `6647ad0ee9d9dd806986e094e40d6c0acb7209f49025879caf1eed028607c0dc`.

The first staging attempt stopped at 65:24 immediate review. The
emulator did not recognise the new BODY letter and required the early
probe's 640 × 240 result. The firmware produced 640 × 236, as on 1.X.
`check_pen.mjs` now selects the controls checks for 1.D, including
the corrected review geometry, menus, selector and absence of an SD
reader. It also verifies the seven-byte draw call, 44 initial state
bytes and linked overlay digest. The image did not change.

The initial packed 1.D replay found no extra pixels inside the frame. Over
1.2 seconds the guest committed 36 displays. The white horizontal arms
grew from 12 to 63 plane pixels through 18, 24, 30, 37, 43, 49 and 55,
retraced those steps, then closed again. All four corners remained
visible. Histogram, clean INFO, MENU, return to shooting and the switch
out of MF passed in this replay.

The sweep samples `0x6E89056B`, after the layer-enable write, so a
disabled layer cannot pass on the strength of a valid buffer address.
All 36 commits had bit 3 set. A second boot with Focus meter off
confirmed 154 native pixels in normal and histogram views and zero in
clean view. The centre and sweep fixtures caught 18/18 mutations,
including a disabled layer and missing corners. The highest measured
CRAP in `meter.test.mjs` was 13.77 in `screen`.

The next staging attempt stopped at the default Fn replay. This test
uses the stock **exposure** meter in M with the focus frame off. At
zero delay, the last HALF screen and the 40 samples followed the
stock +3 ms sequence used for 1.G through 1.U. All 40 readings stayed
at −3.0. Only the pinned 1.D image joins that group. The comparison
requires a complete match to the stock replay, including all 14 key
screens. It still requires the zero-delay stock trace for 1.X.
The 1.D replay passed at 0, 3, 17 and 101 ms. Both images retained
their expected trace selection in the fixture, which caught 3/3
mutations. The replay callback executed all 10 V8 ranges (CRAP 7).

```sh
python3 -I tools/fetch.py e-p3
python3 -I "research_notes/E-P3 live view/smooth_revision.py" builds/e-p3-v27-controls-smooth.json
python3 -I "research_notes/E-P3 live view/test_frame_revision.py"
build/node/bin/node --test --test-reporter=tap --test-name-pattern='E085 focus:' emulator/e085/overlay-abi.test.mjs
python3 -I tools/make.py builds/e-p3-v27-controls-smooth.json
```

#### Compare settings on 1.X and 1.D

Each of the three 1.D revisions, including the palette revision, matched
1.X at all 16 paired checkpoints: two idle
reads, off/cancel/on for Focus meter, Film name and Battery % separately,
off/cancel/high for Zebra, live view and a flash-only restart. The
reader compared all five fields in each of 616 native rows across 32
reports per comparison. Only the expected setup changes to 410, 413, 580 and 1012
occurred. The guest info getter checked 7040–7045 separately. Cancelling
kept Focus meter off, confirming turned it on and restart retained it.
The final six values were `1, 1, 1, 3, 2, 3` on both images.

With Focus meter **off**, a separate paired Live Control replay on
1.X and the first 1.D changed
setting 35 from 0 to 1 (MF) to 2. All 616 native rows matched at each
of the three checkpoints. On the way into MF, rows 35, 62, 253, 383,
420 and 426 changed. On the way out, rows 35, 62, 99, 253 and 420
changed. The seven complete 720 × 480 composites also matched byte
for byte: normal, histogram, clean, normal again, 400 ms into HALF,
850 ms after release and back in AF. Both images showed 154 bracket
pixels in MF except in clean view.
The revised 1.D repeated the meter-off comparison against 1.X. All
seven composites and all 616 rows matched again at each applicable
checkpoint. The first two fields of row 35 both followed 0 → 1 → 2.

With Focus meter **on**, the same sequence on 1.X exposed a separate
loss of the white frame. Its 1,200 pixels in normal MF fell to zero
400 ms into HALF. The 154 native pixels remained. The first 1.D revision
removed those 154 pixels but also lost its frame. The 616 native rows
matched at all three checkpoints with either meter setting on both
images (12 reports). The failure was in the display path.

On each image, 8 of 37 DISPLAY commits had bit 3 of `0x9A900030`
clear. The first was 153 ms into HALF. The layer returned at 420 ms,
20 ms after release. Both images retained the same address in
`0x9A900040`, a published frame, MF, 360-pixel width, shooting state
2/3 and valid live video. The sweep without a half-press never entered
this state. `halfPress` now checks the layer enable and the held LCD.

The eight missing commits all read a zero `img3` shadow at
`0x6034CB18`. The branch at `0x6E8904C1` then skipped the store at
`0x6E8904C3` and the stock layer-enable decision. The size register
stayed at `0x007A0280`. The existing DISPLAY hook never ran. The linked
regression starts at `0x6E8904BE` to cover that branch. This occurred
after printing settings reports. A two-second hold without reports
passed 86 updates and a getter-only run passed 38. The high-contrast
sweep followed by HALF also passed 38. The owner has not confirmed
whether the on-camera blink happens during a half-press.

On `970fae1` the identical report sequence again withdrew the native
buffer for eight commits, but all 37 commits kept the frame enabled.
The LCD showed all 1,200 frame pixels at 400 ms and after release.
The three 616-row reports matched 1.X with Focus meter enabled.

Ordinary keys also reproduced the loss on the first 1.D without any
settings report. After the three INFO presses, delay HALF by 22 ms,
hold for 400 ms and allow 850 ms after release. The first missing
update was at 155 ms. Six updates were blank. Repeating the hold and
release with successive delays of 0, 4, 8, 12, 16, 20, 24, 28, 32,
100 and 350 ms gave nine affected holds out of twelve in total.
`withdrawnTarget` repeats the first delay and requires the camera to
withdraw the native buffer during HALF, so an unaffected phase cannot
pass as evidence for the correction.

On the same twelve timings each revision had 449 DISPLAY updates,
58 without a native buffer. The first 1.D lost the layer on all 58.
The revised 1.D kept the layer enabled and all four white corners
visible on **449/449** updates. The 22 ms case alone covered 37
updates, six without a native buffer.

The packed meter test at `970fae1` also passed. The contrast sweep
repeated all 36 updates and the same 12–63 pixel progression. The
high-contrast hold passed 38 updates with a native buffer. The
separate basic INFO hold passed 37, including six without one.
The default Fn replay matched the stock M-mode exposure meter and
full LCD sequence on the revised image.

The revised build redirects the five bytes at `0x6E8904BE` to
`0x6EA6DE60`. A nonzero pointer still takes the original path through
the AF priority check. For a null input, `held_frame` requires a null
shadow, HALF held, MF, an already selected private buffer, a published
meter key in 1–97, a valid shooting screen, known live video and a
360-pixel frame plane. It rechecks publication before returning. The
stock size check and layer-enable write still run. All other null
inputs follow the original skip. No native buffer or shadow is written.

The linked test failed on the first 1.D at `0x6E8904DA` (skip) instead
of `0x6E8904C9` (size check). It passed with the new branch, including
native AF priority, bus aliases, invalid inputs and register preservation.
All five builder tests passed. The checker accepted all 15 historical
overlay versions and rejected 18 damaged images, including a change
to any of the five jump bytes. Targeted mutations caught 22/22 in
`held_frame` and 22/22 in the linked half-press path. `held_frame`
scored 18.08 on CRAP. The builder scored 5 and the overlay checker
scored 15 across all 29 V8 ranges.

The first INFO press after seven seconds of deliberately delayed and
dropped sensor wakes left both images in basic view. Further presses
reached histogram, clean, normal and histogram in the same order on
both. With ART 1, peaking and Zebra, 1.X and initial 1.D each committed
210 planes without a missing corner, including 24 and 21 during MOV
redraw respectively. In this sequence, HALF was in histogram view.
The two clean composites matched exactly. Each of the ten other
composites differed only at the 154 bracket pixels.
On the revised 1.D the same stress replay checked the layer *after*
the enable write. All 210 updates passed, with 191 buffer selections
including the first one and 21 updates during redraw. The two clean
composites matched 1.X and all ten others differed at exactly the
same 154 bracket coordinates.

```sh
PEN_CAMERA=../firmware/camera/pen_camera.py \
E085_SETTINGS_BASELINE=build/e-p3-v27-controls-frame/card/DCOLYMP/E0859999.BIN \
E085_MENU_IMAGE=build/e-p3-v27-controls-smooth/OLY_E_085_1600_0000_0000.BIN \
  build/node/bin/node --test --test-reporter=tap \
  --test-name-pattern='Zebra settings match' emulator/e085/custom-menu.test.mjs
```

[Camera checks](../releases/e-p3-v2.7-test.md#body-1d-smooth-focus-frame)

### Group 2: BODY 1.X

**31 December 2026: [camera check](../releases/e-p3-v2.7-test.md#body-1x-closing-focus-frame) found duplicate brackets and flicker.**
The final run passed 28 distinct packed replays without skips, 10/10 boot
and updater checks and 77/77 live checks. All 22 bursts saved one file
per exposure (115 files). Zebra stayed visible through 150 DISPLAY stores,
including four during redraw. All 46,596,160 bytes in the locally staged
`build/e-p3-v27-controls-frame/card/DCOLYMP/E0859999.BIN` matched the
independently checked image used for the 1.U settings comparison.
The three targeted mutation runs below caught 175/175 executable changes
with no survivors. The highest measured CRAP was 21.008 in `prepare`.

The owner chose a frame that closes on all four sides instead of a
separate meter. On the camera-tested 1.U, running `meter.test.mjs`
with `E085_FRAME_IMAGE` failed at zero contrast: 11,280 LCD pixels,
not the 1,200 in the four corners. That check covers the final LCD
composite. `overlay-abi.test.mjs` also runs the linked MOV and DISPLAY
hooks with a changing contrast chart and checks the intervening steps.

The centre sample stays at (232, 144) through (487, 335). From each
corner the horizontal arm grows from 28 to 128 LCD pixels and the
vertical arm from 28 to 96. The black caps disappear only at 96/96,
so the white strokes meet at the four midpoints. Travel is limited
to 16 units per contrast sample in either direction. A full transition
takes six samples, about 200 ms at 60 MOV wakes/s. The reference is
the existing decaying peak, not an absolute focus measurement.

The MN10300 toolchain under `build/toolchain` links the overlay with
`FRAME_METER` and the 1.U display options. The builder checks the 1.U
spec digest, stock, overlay, free space, ranges, repack and final pin.
Of 603 operations only the overlay and BODY label change.

The first 1.X image passed the linked frame check and the seven-point
settings comparison with 1.U. The packed decay replay saw 3,360 pixels
instead of 3,456. At 200 ms the MOV sample was 56, the published key
was 54 and DISPLAY was scanning 52. Both buffers were occupied. The
replay now checks the published key separately and requires the exact
visible raster, allowing one step per stage during decay only. The
frame-only image passed the corrected replay.

The owner also requested smaller battery lettering without a black box.
The linked test rejected the old panel on the frame-only image. The
initial battery trial used ten rows of numerals based on the E085 format-9 font,
adjusted for the doubled pixels. White ink aligns with MF and ISO,
below the native icon. Its height drops from 28
to 20 pixels. Only the four neighbours of each stroke get black ink;
the remaining pixels retain the scene or shooting marks. The linked test
checked all 100 percentages. The five-widget LCD replay passed with a
1,088-pixel 100% reading, down from 3,744.

The owner then asked for Film name below Battery %. The second-row
check failed on `eab7ab0` because the old name still occupied the
top centre. The current `caption.h` shares the outlined type between
the two rows. The initial layout put the name at y=86–105. The owner
asked to move it five pixels lower. Each img3 row fills two LCD rows,
so the nearest positions are four and six pixels down. The stock AF
icon starts at y=111. Moving four pixels puts the white lettering at
y=90–109, above that icon. Both lines start at x=26 and have 20 pixels
of ink. Battery % stays at y=58–77. Either row can be hidden without
moving the other.

The first S-AF replay failed the neutral-background comparison. The
stock focus-area icon shares y=111 with the bottom black outline. On
LEICA M, all ten differing pixels were on that row. The LCD check accepts
only the doubled outline or its exact composite with the icon, including
the two shaded ends. Changing a single colour channel fails the check.

The linked checks cover all seven built-in labels, case conversion,
15-character names, both switches and the moving focus frame. The
packed five-widget LCD also passed with the bus address alias.

The last stacked overlay took 3,592 of 4,096 bytes. An independent comparison of all
46,596,160 bytes against 1.U found only the overlay, BODY letter and
MAIN checksum changed. Only two position bytes and the checksum differ
from `7ed5014`.

#### Menlo Bold above the shooting mode

The owner selected the Menlo Bold preview. Between the touch button and
the shooting mode, x=12–311, y=363–418 was clear in normal P, A, S and M
views and during an M half-press. The histogram starts at x=187, y=340
and extends through y=401 in the INFO replay. The 218-pixel Menlo Bold
preview of ORANGE & TEAL would overlap it by 43 pixels at x=12, y=378.
The [shooting display diagram](https://www.manualslib.com/manual/114050/Olympus-E-P3.html?page=24)
also places Myset and AE Lock in this area. Their exact bounds were
not measured. The previous build failed the new placement check with
`no name above mode`.

Both labels now use ten bitmap rows, adjusted for doubled pixels. The
percentage stays at the top. Film name starts at (12, 378), including
its outline. Fifteen wide letters take 300 × 24 pixels. During histogram
INFO or when a stock layer occupies the lower area, the name moves to
(24, 88), even with Battery % off. Clean INFO hides both.

MOV checks the enabled stock layers before reusing a plane. It accepts
only the two observed addresses per layer after LCD alias normalisation.
The two 4-bit layers use pitch 448 with clear nibbles 7 and 15; the
8-bit layer uses pitch 896 with clear byte 255. An unexpected address
selects the upper row without reading it. The placement bit in the
cache key forces a redraw even when the subject and look stay the same.
The linked test inserts and removes stock pixels near both ends and in
the middle of each buffer through three LCD aliases. It checks that the
name moves back and that stock bytes survive.

The Menlo overlay uses 3,372 of 4,096 bytes. The independent 46,596,160-byte
comparison with 1.U matched after replacing only the overlay, BODY letter
and MAIN checksum. All three builder tests passed.

On the packed image, the ORANGE & TEAL label occupied 3,532 LCD pixels
above M, moved to the upper row for histogram INFO, cleared in clean
view and returned above M. It matched the lower raster at 120 and
420 ms into HALF and after release. Battery % was off in this replay.

The first staging run stopped at the default Fn comparison after 22
bursts with 115 matching files. At zero delay the last HALF screen and
the blink timing differed from the stock +3 ms reference used for 1.G
through 1.U. All 14 key screens and 40 meter samples matched stock at
zero delay. Removing 1.X from the earlier builds' exception list makes
it require the exact same-delay stock trace. The firmware did not change.
The corrected Fn replay passed at 0, 3, 17 and 101 ms. The trace selection
and comparison checks caught 12/12 mutations with no survivors. The Node
coverage report excluded the test file, so the callback was measured
separately with replay fixtures: 11/11 V8 ranges executed, CRAP 7.

The second staging run reached ART 7 before reporting an outstanding
preview dispatch. With the same keys and timing, the last settling
wake occurred at 349.495 ms. The job started at 349.539 ms, the probe
started counting at 350.032 ms and the job returned successfully at
350.297 ms. The next wake was at 366.177 ms. This was one job across
the boundary. The trace recorded 21 submissions and 20 returns before
the boundary and 80 of each by the end, including 59 measured wakes.

`drive.test.mjs` now starts tracing from the idle readback, before
settling. It checks each wake separately, including the settling wakes.
ART 1, 3 and 4 must use the direct path. Every other slot must run a
zero-delay timer, dispatch the selected effect once and return success,
in order. The one-second LCD measurement and its limits are unchanged.
The fixture rejected missing, extra, overlapping and reordered jobs.
It caught 28/28 executable mutations after adding checks for forwarding
the wake arguments and result. One additional substitution changed only
a comment. With all V8 ranges covered on the fixture, CRAP was 3 for
`checkEffect`, 2 for the wake hook and 3 for the dispatch probe.

Both pinned images passed all ten ART previews and the return to
Natural in A mode. The longest interval between displayed buffers was
17.321 ms on 1.X and 17.129 ms on 1.U, below the 18.683 ms limit.
ART 7 on 1.X had 59 wakes and 172 requests in the one-second sample.
The other nine slots had 60 wakes each. For each image run:

```sh
E085_PREVIEW_IMAGE="$image" build/node/bin/node --test --test-reporter=tap \
  --test-name-pattern='all ten ART previews' emulator/e085/drive.test.mjs
```

All 11 linked checks passed. One deliberate fault went undetected when
only the first slot switched between normal and histogram views. Moving
the placement bit into the slot number could leave a cached name in the
wrong position. The regression now gives all ten slots the same test
name and switches views in each. The installed code passed and all four
overlapping bit positions failed, first at ART 2, 3, 5 and 9 respectively.
This exercises the display hook, not SD reads.

The targeted mutation score was 135/135 after that addition (74 C,
44 JavaScript, 17 Python), with no survivors. Maximum measured CRAP was
21.008 in `prepare`, below 30.

```sh
python3 -I tools/fetch.py e-p3
python3 -I "research_notes/E-P3 live view/frame_revision.py" builds/e-p3-v27-controls-frame.json
python3 -I "research_notes/E-P3 live view/test_frame_revision.py"
python3 -I tools/make.py builds/e-p3-v27-controls-frame.json
```

#### Compare settings on 1.U and 1.X

The Menlo revision matched 1.U at 16 paired checkpoints: idle twice,
off/cancel/on for Focus meter, Film name and Battery % separately,
off/cancel/high for Zebra, live view and flash-only restart.
`pen_camera.py` checked 32 complete 616-row reports with five values
per row. The guest getters checked 7040–7045 separately. MENU kept
each widget off, OK turned it on and all three stayed on at restart.
None changed a native row. The setup changes were limited to 410, 413,
580 and 1012 as on 1.U. The full reports run separately from
the timing checks. Use the pinned files from the table above:

```sh
PEN_CAMERA=../firmware/camera/pen_camera.py \
E085_SETTINGS_BASELINE=build/e-p3-v27-controls-preview/card/DCOLYMP/E0859999.BIN \
E085_MENU_IMAGE=build/e-p3-v27-controls-frame/OLY_E_085_1600_0000_0000.BIN \
build/node/bin/node --test --test-reporter=tap --test-name-pattern='Zebra settings match' emulator/e085/custom-menu.test.mjs
```

### Group 2: BODY 1.Y (superseded)

The 1.U camera photo showed large `REL` text beside the bar above
the brackets. `E085_COMPACT_IMAGE` rejected the 1.U meter (11,280 LCD
pixels instead of 7,344). The 1.Y test image passed the meter, stacked
film name, five-widget and 15-character label checks with 20-pixel
letters sampled from the E085 font. All 14 settings reports matched
across seven points on 1.U and 1.Y, including cancellation and restart.
The owner chose moving brackets instead. Stopped the full gate before
staging. Do not flash this trial.

The builder needs the pinned 1.U spec and `build/toolchain` MN10300
tools. It checks the overlay, stock, ranges, repacked image and pin.
The first three commands passed. The last was interrupted.

```sh
python3 -I tools/fetch.py e-p3
python3 -I "research_notes/E-P3 live view/compact_revision.py" builds/e-p3-v27-controls-compact.json
python3 -I "research_notes/E-P3 live view/test_compact_revision.py"
python3 -I tools/make.py builds/e-p3-v27-controls-compact.json
```

### Group 2: BODY 1.U

Camera result: the owner reports that 1.U works and explicitly
confirmed Zebra. The two new RAW+JPEG pairs (0916 and 0917) both
record ART 10, Dramatic Tone, at 3:2. In each pair, `0x052F` recorded
20/2304 in both files and `0x0529` recorded 20/2304 in JPEG and 0/0
in ORF. The 4032×2688 JPEG matches the centred RAW crop at y=168.
Both ORFs have a CMIO record and a strip ending at the file boundary.
Both shots were 1/13 s at ISO 1600. They do not establish first-shot
timing or Min shutter behaviour. Check AF restoration, the Picture
Mode selector, saved settings and Min shutter on this build.

The owner confirmed peaking, colours, level changes and meter response.
The remaining meter complaint concerns the font and position of `REL`.
`draw_meter` in `research_notes/E-P3 live view/meter.h` fixes the
280×36 LCD panel at (220, 100), just above the centre brackets.
`letter` in `overlay.c` enlarges a 5×7 bitmap. The existing checks
in `emulator/e085/meter.mjs` and `overlay-abi.test.mjs` pin this
appearance. They do not compare it with Olympus lettering or check
the owner's preferred position. The owner chose to replace the whole
bar with the [closing frame](#group-2-body-1x).

The [1.R timer comparison](#all-ten-art-previews-on-1r) isolated the
remaining preview delays. Redirect only the six main entries for ART
5–10 to `0x6E8A194B`, the same timer tail as ART 1–4. Keep the native
busy checks, callbacks, effect dispatch and all alternate entries.
The only other change from 1.R is the BODY letter. The controls trial
uses built-in looks. [Camera sheet](../releases/e-p3-v2.7-test.md#body-1u-all-ten-art-previews).

Use stock E085 1.6, the pinned 1.R spec, Python and the repository's
Node emulator. No assembly is needed. The builder verifies the parent
and stock digests, all six original timer words, non-overlap, the
decoded edits and the output pin. From the repository root:

```sh
python3 -I tools/fetch.py e-p3
python3 -I "research_notes/E-P3 live view/preview_revision.py" builds/e-p3-v27-controls-preview.json
python3 -I "research_notes/E-P3 live view/test_preview_revision.py"
python3 -I tools/make.py builds/e-p3-v27-controls-preview.json
```

The builder reproduced the independent image's SHA-256 from stock.
Spec SHA-256: `c15c7899e6546801d9b579e25d16facf8df345570e0aae5240f14c2e55a2b297`.
MAIN: `27ea6f33e13607344af914cad03b45cb389320b4074698542cfa3c045fa83234`.
All 29 timer entries: `875f8538f1aa87707b59a1457801c78ff09cecc5d966cf1019dc36db21d11b43`.
The packed replay checks the timer, selected effect, dispatch status
and actual display buffer changes for each slot, then returns to
Natural. The separate PRO-MIST replay checks the 218/38 blend and
return to ART 1. Only the exact 1.R pin retains the older timer table
in that replay.

The packed build passed 28 distinct replays without skips, 10/10
boot and updater checks and 77/77 live checks. All 22 bursts saved
one matching file per exposure (115 files). After a load pause the
outer wrapper returned 145. The complete test summaries and the
staged file were checked independently. The 46,596,160 bytes in
`build/e-p3-v27-controls-preview/card/DCOLYMP/E0859999.BIN` matched
the rebuilt image and the independent 1.U pin above.

All 23 Python builder and gate tests passed. The completed JavaScript
mutation run caught 60/60 changes after adding an overlapping dispatch
case. The owner cancelled the queued Python and additional burst
mutation runs before they started. Maximum measured CRAP was 17 for
Python and 26.16 for JavaScript (22.29 for the burst fixture). No
measured function exceeded 30.

The independent image made from the pinned 1.R file differs in exactly
nine payload bytes and the MAIN checksum. Eight bytes are in the six
timer entries. The ninth is the BODY letter at `0x6EA7F006`. All ten
main codes now use the ART 1 timer. All four blocks decoded correctly.
Virtual updates from 1.R to 1.U and back both reached `BURE_FUZAI`
and `TYPE_FIRMUP_WRITE_OK`. All four flash blocks matched the target
file in each direction. The other three decoded blocks and the tail
were identical across builds.

**ART dial, separate from A-mode Live Control.** In English, turn to
ART, wait five seconds and confirm GUI 3/7. Press OK for ART 1.
For each next slot press OK, wait one second, press DOWN, wait 500 ms
and press OK. After 1.8 s require shooting GUI 2/3 and Picture Mode
100–109 in order. Sample img1 and the LCD register on MOV wakes for
one second per slot. On 1.R, ART 5, 6, 8 and 9 updated every four
ticks at most, and ART 7 and 10 every six. On 1.U all ten changed
buffers every tick, with 60 wakes, 171–172 live requests and all
three buffers rotating in each window. The longest gap was 17.128 ms.
ART 1, 3 and 4 used the direct path on both builds. The other seven
slots made 420 native dispatches on 1.U, all with zero timer delay
and successful returns. No new errors or denied accesses appeared.

The first ART 5 probe read `0x606062A8`, a Soft Focus job field that
was zero on ART 5 and 8. Check the actual MOV effect at `0x60605FA0`,
loaded at `0x6E89D1C9`, and retain the job field check for PRO-MIST.

**A-mode Live Control.** The new `E085_PREVIEW_IMAGE` replay rejected
the exact 1.R file at ART 5 (`Picture Mode 104 timer`, 50 rather than
0 ms). The same check passed ART 1–10 and the return to Natural on
1.U. Each one-second window had 60 wakes and 171–172 requests. The
maximum gap across all slots was 17.129 ms, rounded up.

**Delayed timers.** In A, change the fourth timer and every ninth
thereafter to 55 ms at `0x6E89D232` for 1.5 seconds per slot. Each of
ART 5–10 had 90 wakes, eight delays, 23 skips and 67 successful jobs.
No overlap, new error or denied access occurred. All three buffers
rotated. A preliminary check sampled at the start of MOV, one tick
too early. On unmodified 1.R Diorama, all 50 jobs over five seconds
showed the same order: dispatch at wake N, publication at `0x6E89B987`
and changed img1 at `0x6E89D214` at N+1, then the next wake sample
sees the change at N+2. After the initial frame, every publication
and sampled buffer change followed that order on 1.U, including when
the next job was skipped.

**Capture and version.** With `E085_PREVIEW_TRIAL` set to the pinned
1.U image, `raw-capture.test.mjs` saved one Natural ORF and ten ART
ORF+JPEG pairs on a 256 MiB virtual card. All 21 files matched their
shot records, including effect and strength, crop and RAW colour data.
Earlier file hashes stayed intact. The camera made no `LOOKS` opens
and preserved the test LUT files. `version.test.mjs` checked the
native formatter, BODY text and full LCD against stock 1.6 and the
inspected 1.U reference. The updater identity remained `0x1600`.

#### ART 5 and 6 burst timing

The first packed run refused staging on ART 5. It expected HALF held
at 850 ms, as on 1.R, but sampled the contact released. To reproduce,
boot each image in English and use the same Live Control and Drive
getter sequence as `session.test.mjs`. Hold FULL from 400 to 700 ms
after HALF down. Shoot ART 5 then ART 6, starting each pair from a
fresh boot. At `0x6EDC028D` the firmware sampled HALF at these times
in milliseconds from HALF down:

| HALF up ART 5 / ART 6 | 1.R decisions | 1.U decisions |
|---|---|---|
| 770 / 850 | 811.337 released / 860.403 released | 878.334 released / 860.469 released |
| 850 / 850 | 811.077 held / 781.217 held | 878.336 released / 860.472 released |
| 1,050 / 850 | 811.077 held / 810.214 held | 878.077 held / 843.152 held |

On 1.U with ART 5 HALF up at 850 ms, ART 6 also took the released
path at 770 ms and the held path at 1,050 ms. All five pairs on 1.U
saved four files per burst. On 1.R with both releases at 850 ms,
ART 6 saved three; all other bursts saved four. All 63 exposures
matched their files across the eight pairs. Previous hashes, native
branches, pause/resume requests, ordered replies, review (4.958–5.043 s)
and return to shooting passed.

With both releases at 850 ms, the first ART 5 exposure request moved
from 77.870 to 144.413 ms after FULL. The first ART 6 request moved
from 176.006 to 126.006 ms. These are simulated requests. Compare
physical shutter response on the camera.

Changing only the ART 5 timer at `0x6E9E36E8` in emulator RAM
reproduced both results. The fast timer on 1.R gave 878.336 ms
and the original timer on 1.U gave 811.077 ms. Each saved four
files and returned to shooting after review.

The packed replay keeps the original 18 bursts and adds two ART 5/6
pairs with early and late ART 5 releases when its timer is fast. It
requires the exact HALF path for both slots and four matching files
per burst on 1.U. The earlier ART 6 boundary exception applies only
to modified builds with the original ART 5 timer.

#### Compare settings on 1.R and 1.U

In a separate `liveMechanism` replay use English, A, single drive and
4:3. Use `snapshot` and `aperture` from `emulator/e085/mist-settings.test.mjs`
with `PEN_CAMERA=../firmware/camera/pen_camera.py`. Record Natural twice,
then `OK UP RIGHT RIGHT RIGHT RIGHT RIGHT OK` to ART 1. Record each
selection after `OK RIGHT OK` through ART 10. Record `OK LEFT RIGHT OK`
and a fresh boot in A with only the committed flash. The reversal tests
returning to the same choice, not a MENU cancellation.

All 14 corresponding reports matched across the two builds, including
all five values in each of 616 rows. Private IDs 7040–7045 read zero
at every checkpoint. `pen_camera.py check --expect` verified all
26 within-build transitions against these reviewed changes:

- Picture Mode (169) went from 2 to 100–109. Cursor rows 383 and 426
  moved to 169 on the first selection. Row 512 was 1 for ART 1, 3, 5
  and 6, and 0 for the others, in the first two columns.
- Unnamed row 153 changed from `[1,1,1,1,0]` to `[0,1,1,1,0]` only
  on Diorama. It returned to the original value on ART 8 on both builds.
- Repeating idle and reversing on ART 10 changed nothing. Flash-only
  restart restored Natural, reset the two cursors and changed the first
  value of 1012 from 1 to 0. No other row changed. This does not test
  a normal camera power-off save.

### Group 2: BODY 1.R

**[Camera result](../releases/e-p3-v2.7-test.md#body-1r-pro-mist-preview):**
the owner confirmed that PRO-MIST is smooth on 1.R. This confirms the
preview only. The updater on the card matched the pin on uncached
read-back, and all 66 DCIM files retained their sizes and hashes.

The final packed run with the burst checks at `59aca69` passed 27
distinct replays with no skips, 10/10 boot and updater checks and
77/77 live checks. All 18 bursts saved one file per exposure (96
files). Zebra had no blanks across 150 updates, including four
interrupted redraws. The load wrapper returned 145 after a pause;
the complete test output and staged updater were verified separately.
The local `card/DCOLYMP/E0859999.BIN` matched the independently
repacked container byte for byte (46,596,160 bytes) and matched the
pin above.

The [1.N camera finding and failing replay](#group-2-body-1n) concern
ART 2. In A mode, MOV calls `0x6E8A18B9` at `0x6E89D1CF` with
`d0=5, d1=69` on each wake. Code 69 returns 85 ms. With that delay,
only ten of 60 wakes reached `0x6E89D24D` and the Soft Focus blend
in a one-second replay. ART 1 (70) returns zero. The alternate code
78 did not run in this case.

Change only the word at `0x6E9E36D4` from `0x6E8A18D8` to
`0x6E8A194B`, the native zero-delay entry. This keeps the common tail
and the timer callback. The timer service at `0x6E640381` schedules
`floor(delay / 10) + 1` ticks, so zero still schedules a callback.
The native check at `0x6E89D209` and the job submission path remain
in place. The in-memory replay kept code 69, rotated all three buffers
and completed 60 jobs with the 218/38 blend. The longest gap was
17.04 ms. The simulator cannot time the real blur and blend hardware.

`E085_MIST_IMAGE` checks the actual img1 gap against one display tick
plus 2 ms, native jobs at `0x6E8A1DD9` and their results at
`0x6E8A1DE0`, the complete 29-entry table and the return to ART 1.
The packed gate keeps the exact 1.N pin reproducible. The original
ten-slot Drive check still covers the other slots. The still blend
and live codes 69 and 78 have separate guest checks in `check_pen.mjs`.

Use stock E085 1.6, the pinned 1.N JSON, Python and the repository's
Node emulator. This revision needs no new assembly. From the repo root:

```sh
python3 -I tools/fetch.py e-p3
python3 -I "research_notes/E-P3 live view/mist_revision.py" builds/e-p3-v27-controls-mist.json
python3 -I "research_notes/E-P3 live view/test_mist_revision.py"
python3 -I tools/make.py builds/e-p3-v27-controls-mist.json
```

The builder checks the parent and stock digests, original table word,
non-overlap, decoded changes and final pin. Only the BODY label and
timer entry differ from 1.N. Spec SHA-256:
`ae87d3bf8c95cec17fa5bd231248755a554c36a59a5ad107c603afc0073140f3`.
MAIN: `c0ee94d749b9fc1e2a0d2d231f4f10d559106360b09dc557c069a155f2c313da`.

An independent repack from stock matched the local build byte for byte.
The four decoded blocks differed from 1.N in just three MAIN bytes:
`0x6E9E36D4–5` (`D8 18` → `4B 19`) and `0x6EA7F006` (`N` → `R`).
Virtual 1.N → 1.R and 1.R → 1.N updates both logged `BURE_FUZAI`
and `TYPE_FIRMUP_WRITE_OK`. All four blocks matched each target.

The first packed run stopped before staging. At 850 ms, the ART 2
burst took the released HALF path rather than the held path. The
default Fn comparison used the combined timing reference because the
controls list lacked the 1.R digest. The revised check uses the same
complete stock +3 ms trace as 1.N for the opening sequence.

The focused packed replay passed the default Fn comparison and the
new PRO-MIST check. The largest img1 gaps on ART 1 → ART 2 → ART 1
were 17.10 → 17.13 → 17.11 ms, with 60 wakes each and 172, 172 and
171 requests. On 1.N the corresponding ART 2 gap was 100.18 ms.

In a separate 1.5 s replay, set `d1` to 55 ms at `0x6E89D232`
on every ninth timer submission starting with the fourth. Across
90 wakes, eight delayed timers caused 23 skips. All 67 submissions
returned successfully without overlap or a new firmware error.
An initial diagnostic incorrectly expected no display change during
a pending timer. The display publishes the preceding blend **before**
testing the gate for new work. Probing `0x6E89B987` showed one initial
publication plus one on the wake after each completed blend. The LCD
address at `0x6E89D214` held after each skipped submission. This
exercises timer back-pressure, not a stalled physical image processor.

With the same ART 1 lead-in and FULL held from 400 to 700 ms, both
versions saved seven ART 1 and four ART 2 files per run. The ART 2
decision moved across the 850 ms HALF release:

| HALF up | 1.N decision | 1.R decision |
|---|---|---|
| 770 ms | 808.470 ms, released | 874.479 ms, released |
| 850 ms | 808.214 ms, held | 874.535 ms, released |
| 1,050 ms | 808.214 ms, held | 874.223 ms, held |

Both paths must preserve the previous files, save one file per
exposure, show five seconds of review and return to the shooting
dispatcher. The sampled HALF contact must agree with the native
branch, pause/resume requests and replies.

At 850 ms the first ART 2 exposure request also moved. Relative to
FULL down, preparation started at 0.535 ms on 1.N and 0.533 ms on
1.R. The firmware paused live view at 56.867 and 123.599 ms and
requested the first exposure at 74.006 and 141.006 ms respectively.
The four requests retained the same 34, 34 and 133 ms spacing.
ART 1 took 142.433 ms to the first request on both builds.
`frames.mjs` supplies the preparation callback one simulated display
tick after the pause reply. These are guest request times, not
measurements of the mechanical shutter.

In a separate sweep, select ART 1, shoot, select ART 2, wait 0, 17,
33, 50, 67 or 83 ms before HALF, then press FULL at 400 ms. Use a
fresh boot per offset and omit the Drive getter used in the packed
test. In single drive, 1.N requested the exposure after 106.09–156.92 ms
(mean 131.19); 1.R after 89.02–140.87 ms (mean 114.93). Each saved
one PRO-MIST JPEG per offset. The single-drive results do not show a
consistent extra delay.

In sequential drive the first PRO-MIST request was later on 1.R at
all six offsets. Times from FULL down, in milliseconds:

| Offset | 0 | 17 | 33 | 50 | 67 | 83 | Mean |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1.N | 74.94 | 74.02 | 75.02 | 74.02 | 74.02 | 75.02 | 74.51 |
| 1.R | 141.94 | 124.02 | 125.02 | 108.02 | 141.02 | 125.94 | 127.66 |

Each burst saved four files and preserved the seven ART 1 files.
The first script completed the 1.N burst sweep, then wrongly expected
seven ART 1 files in single drive. The corrected script required one
in single drive, checked both builds in that mode and completed the
1.R burst sweep. All 18 rows and three means were present despite
the load wrapper returning 145 after a pause.

At zero offset, both submitted preparation at +1.436 ms and stopped
the stream at +1.662 / +1.655 ms. On 1.R the last blend returned
8.733 ms **before** FULL and its timer ended 7.241 ms before FULL.
The difference was between stream stop and the pause reply
(+57.802 / +124.534 ms), not an outstanding blend. As a control,
after the first ART 1 burst, use OK, LEFT, RIGHT, OK to reselect
ART 1 without crossing ART 2. All exposure request times matched
between builds to 0.001 ms, with 8, 8, 7, 7, 6 and 6 files and a
mean of 133.86 ms to the first request. This distinguishes the
PRO-MIST change from a general burst slowdown. Only the camera can
establish whether the difference is perceptible.

The second packed run passed all three ART 2 trials and the default
Fn comparison. It stopped on ART 4 after ART 3, again at the 850 ms
release. The test stopped before checking the ART 4 files.

Scrolling to ART 3 passes through ART 2. A probe at `0x6E89D1CF`
saw 30 calls with code 69 during that selection. In guest RAM only,
swap the timer entry while selecting ART 3, then restore it before
either burst. With the slow entry on 1.R, ART 4 took six exposures
and sampled HALF held at 813.22 ms. With the fast entry on 1.N,
it took seven and sampled HALF released at 875.94 ms. Both runs
retained the seven ART 3 files and saved every ART 4 exposure.

The unmodified images gave the converse result at 850 ms: 1.N
sampled HALF held at 813.22 ms; 1.R sampled it released at 875.94 ms.
At 770 and 1,050 ms both took the released and held paths respectively.
At all three timings the first ART 4 request came 175 ms after FULL
on 1.N and 142 ms after FULL on 1.R. Each run saved six and seven
ART 4 files respectively and retained all seven ART 3 files.

The test now checks 770, 1,050 and 850 ms for each pair of slots.
ART 2 and ART 4 must take the released path at 770 ms and the held
path at 1,050 ms. At 850 ms both must take the held path with the
original timer and the released path with the fast timer. Only the
existing ART 6 boundary case can follow either sampled contact.

At 850 ms, going RIGHT through ART 2 to ART 5 then shooting ART 6
gave four ART 6 exposures on 1.N and three on 1.R. The first request
was 142.43 vs 176.01 ms after FULL; both saved every exposure.
Waiting 17, 33, 50, 67 or 83 ms before HALF gave four at every
offset on both builds. Approaching ART 5 with eight LEFT presses
instead, without crossing PRO-MIST, gave identical ART 5 and ART 6
packet times on both builds and four files per slot. This is a
timing difference in a fixed 300 ms press; it does not establish
the camera's continuous shooting rate.

The final targeted mutation runs caught 122/122 changes: 20 builder
and gate, 28 preview, 14 controls, one Fn pin, 26 settings, five
reset and aspect, ten RAW and BODY, and 18 burst schedule changes.
The initial invalid-plane mutant survived because a second address
assertion in the fixture also rejected that input. Letting the
fixture read from the supplied plane left only the production guard
to reject it. No survivors remained. Maximum measured CRAP was
22.93 (`checkMenuLayout`); none exceeded 30. These are focused
source and fixture checks, separate from the guest replays.

#### All ten ART previews on 1.R

The camera result above covers ART 2. To check the remaining slots,
compare the ten bytes at `0x6EA15360` and the 29 timer entries at
`0x6E9E36D4` in stock E085 1.6, 1.N and 1.R. All ten main codes
match. Stock and 1.N have identical timer tables; 1.R changes only
code 69. The six other delayed slots inherit the stock limits.

| ART | English label on 1.R | Code | Timer entry address | 1.R delay |
|---:|---|---:|---|---:|
| 1 | LEICA M | 70 | `0x6E9E36D8` | 0 ms |
| 2 | PRO-MIST | 69 | `0x6E9E36D4` | 0 ms |
| 3 | ORANGE & TEAL | 71 | `0x6E9E36DC` | 0 ms |
| 4 | EVERYTHING | 72 | `0x6E9E36E0` | 0 ms |
| 5 | TRI-X 400 | 74 | `0x6E9E36E8` | 50 ms |
| 6 | CINE 800 | 73 | `0x6E9E36E4` | 50 ms |
| 7 | Diorama | 86 | `0x6E9E3718` | 85 ms |
| 8 | Portra 400 | 85 | `0x6E9E3714` | 50 ms |
| 9 | Gentle Sepia | 91 | `0x6E9E372C` | 50 ms |
| 10 | Dramatic Tone | 96 | `0x6E9E3740` | 85 ms |

**Isolated timer check, emulator RAM only.** On 1.R in A, select each
slot through Live Control. With the same selection, measure the original
entry, redirect only its word to `0x6E8A194B`, then restore it. Check
all 116 table bytes after each restoration. Allow 350 ms to settle
before each one-second sample. Measure the gaps between successive
changes to the LCD img1 address at MOV wake, excluding the initial
address because it may be partway through a frame. Count calls and
returns at `0x6E89D24D` / `0x6E89D252`.

| ART | Longest gap, 1.R → zero delay → restored (ms) | Completed jobs per second |
|---|---|---|
| 5 | 66.921 → 16.954 → 66.837 | 15 → 60 → 15 |
| 6 | 66.811 → 17.033 → 66.743 | 15 → 60 → 15 |
| 7 | 100.277 → 17.123 → 100.111 | 10 → 60 → 10 |
| 8 | 66.735 → 17.069 → 67.038 | 15 → 60 → 15 |
| 9 | 66.735 → 16.870 → 66.755 | 15 → 60 → 15 |
| 10 | 100.101 → 17.107 → 100.100 | 10 → 60 → 10 |

All 18 windows had 60 wakes, 171–172 command 7 submissions, three
rotating buffers, the expected effect code and zero return status
for every dispatch. The original limits and job counts returned on
restoration. This tests the guest scheduler, not effect rendering or
the throughput of the camera's image processor.

#### Compare settings on 1.N and 1.R

```sh
../.pen-heavy-tools/heavy.sh env \
  E085_SETTINGS_BASELINE=build/e-p3-v27-controls-steady/card/DCOLYMP/E0859999.BIN \
  E085_MIST_TRIAL=build/e-p3-v27-controls-mist/OLY_E_085_1600_0000_0000.BIN \
  PEN_CAMERA=../firmware/camera/pen_camera.py \
  build/node/bin/node --test --test-reporter=tap emulator/e085/mist-settings.test.mjs
```

Reviewed on 1.N before comparing the candidate: idle twice in A, ART 1,
ART 2, RIGHT then LEFT and OK, then a flash-only restart. The first
selection changes 169, 383, 426 and 512. ART 2 changes only 169 and
512. Reversing the selection keeps the complete ART 2 report. Flash
alone returns 169 to Natural, resets 383 and 426 and changes the first
value of 1012 from 1 to 0. The emulator does not reproduce a normal
power-off save. `mist-settings.test.mjs` specifies all five columns
and separately reads private IDs 7040–7045.

**Result: passed** with the main reader at `53700a4`. Twelve complete
616-row reports matched at all six corresponding points. All ten
within-build comparisons matched the reviewed transitions, including
the return to Natural after flash-only restart on both builds. The six
private getters returned zero at every checkpoint. Aspect stayed 4:3.

See the [camera check](../releases/e-p3-v2.7-test.md#body-1r-pro-mist-preview).

### Group 2: BODY 1.N

**Camera result:** Zebra stays steady. Turning Zebra off did not help
the slow preview. The owner isolated that to PRO-MIST (ART 2); ART 1
is smooth.

With Zebra off, stock, 1.V and 1.N all showed the same pattern across
the ten ART slots. The longest gaps on 1.N were 16.71 ms for ART 1 and
100.10 ms for ART 2. Both had 60 MOV wakes and 171 requests in one
second. Only 10 changes of the video buffer followed the first sample
for ART 2, compared with 59 for ART 1.

The focused `E085_MIST_IMAGE` regression uses the A dial and OK to
select ART 1 and then ART 2. The exact camera updater fails the
single-tick test on ART 2 (100.18 ms versus ART 1's 17.10 ms,
60 wakes and 172 requests on each). Reproduce before making changes:

```sh
../.pen-heavy-tools/heavy.sh env \
  E085_MIST_IMAGE=build/e-p3-v27-controls-steady/card/DCOLYMP/E0859999.BIN \
  build/node/bin/node --test --test-reporter=tap emulator/e085/drive.test.mjs
```

**Separate Zebra diagnostic.** The previous preview test used Natural with Zebra off.
`drive.test.mjs` now applies the same limits with Zebra enabled on
grey and clipped scenes, including shifted sensor completion.

```sh
../.pen-heavy-tools/heavy.sh env \
  E085_CADENCE_IMAGE=build/e-p3-v27-controls-steady/card/DCOLYMP/E0859999.BIN \
  build/node/bin/node --test --test-reporter=tap emulator/e085/drive.test.mjs
```

The one-second diagnostic measured 172 command 7 requests on stock
and on 1.N with Zebra off, 168 on grey and 169 on clipped video with
Zebra on. All four windows had 60 MOV wakes with changing img1 buffers.
In a separate sweep with the sensor 1 and 5 ms late, the longest
clipped-scene img1 gaps reached 19.14 and 18.99 ms. The existing
limits are at least 170 requests and at most 18.683 ms between
Natural updates. This shows extra work and uneven timing. The lab
does not model physical memory contention or measure the LCD rate.

Use the MN10300 toolchain in `build/toolchain`, stock E085 1.6, the
pinned 1.K spec and the same emulator as 1.K. From the repository root:

```sh
python3 -I tools/fetch.py e-p3
python3 -I "research_notes/E-P3 live view/zebra_revision.py" --steady builds/e-p3-v27-controls-steady.json
python3 -I "research_notes/E-P3 live view/test_zebra_revision.py"
python3 -I tools/make.py builds/e-p3-v27-controls-steady.json
```

The builder checks the parent and stock hashes, linked overlay, free
space, ranges, decoded changes, repack and final pin. The only changes
among the 596 operations are the version (8) and overlay (515).
Spec SHA-256: `7045c4654533af115fc071c03ea39b4b09825b61194c014f800b08011a6abc06`.
MAIN: `5587381661748e01bf25095f2972dfa021e8aaa173c5592c6efefe7dc9a1abc6`.
Overlay: 3,016 bytes, `27ce977e9b99841a6362eb2404996b6ea0e7dfa898d8acd1d328a858612210ae`.

With `STEADY_MARKS`, MOV keeps the previous complete plane available
until the new one is ready. If the LCD is scanning one plane and the
other is awaiting DISPLAY, MOV leaves both alone and retries on its
next tick. A changed marks configuration invalidates the previous
plane. Native AF still takes priority. Older builds retain their
original handoff.

The original timing sweep below exposed the 1.K blink. With 1.N the
first sweep had no interruptions, so `E085_REFRESH_IMAGE` now adds
three 500 ms windows at 14, 15 and 16 ms, omitting every eleventh
sensor wake in each. The replay requires an actual interruption,
both buffers, complete 4:3 masks and the Zebra colour on every commit,
then a clear screen after switching to grey. The expanded replay
failed on 1.K with 43 blank commits out of 150. On 1.N the same
replay saw 150 commits, four during a redraw and none blank. Both
planes appeared and the grey scene cleared Zebra. This demonstrates
the handoff under the tested timing, not the camera's sensor phase.

The packed 1.N image passed 26 distinct named replays, 10/10 boot and
updater checks and 77/77 live checks. The staged updater, local output
and independent repack from stock matched byte for byte. Virtual
updates from 1.K to 1.N and back returned `BURE_FUZAI` and
`TYPE_FIRMUP_WRITE_OK`. All four flash blocks matched each target.
The E085 settings comparison runs separately before camera review.

The 19 gate tests, five builder tests and seven linked overlay tests
passed. The Python checks caught 34/34 targeted changes, including
incorrect pins, missing camera regressions and incorrect overlay code.
The highest Python CRAP score was 17 (threshold 30).
The refresh checks caught 17/17 targeted changes. Three initially
survived because an invalid address or blank frame also failed the
later two-buffer check. Requiring the specific error caught all three.
The revision checks rejected eight damaged MAIN images, recognised
ten overlay revisions and caught 19/19 mutations. Their highest CRAP
score was 22.93 for `checkMenuLayout`.

The linked overlay checks caught 17/17 compiled C mutations covering
plane ownership, publication, retry, crop changes and drawing on both
planes. `prepare` reached all 38 mapped source lines (CRAP 20).
One additional variant that indexed the crop table with a zero
configuration failed compilation and is excluded from the score.

The settings checks caught 16/16 probe and snapshot mutations and
10/10 comparison mutations. A change to the default instruction limit
initially survived. The battery probe test now checks that ordinary
calls still get two million instructions. Across all groups:
113/113 targeted mutation checks passed, no survivors and no measured
changed function above CRAP 30.
See the [camera check](../releases/e-p3-v2.7-test.md#body-1n-blinking).

#### Compare settings on 1.K and 1.N

Run the following separately from the timing replay. The extra time spent
printing settings would change the timing under test. Point `PEN_CAMERA`
at the shared offline reader in the main checkout.

```sh
../.pen-heavy-tools/heavy.sh env \
  PEN_CAMERA=../firmware/camera/pen_camera.py \
  E085_SETTINGS_BASELINE=build/e-p3-v27-controls-zebra/card/DCOLYMP/E0859999.BIN \
  E085_MENU_IMAGE=build/e-p3-v27-controls-steady/OLY_E_085_1600_0000_0000.BIN \
  build/node/bin/node --test --test-reporter=tap --test-name-pattern='Zebra settings match' emulator/e085/custom-menu.test.mjs
```

`custom-menu.test.mjs` runs E085's formatter at `0x6E8568E5` at idle,
with a five-million-instruction bound. It checks the guest returns
without writing to the virtual card. The shared reader validates each
report with `snapshot e-p3`. `check` requires no difference between
builds in any column at idle, repeat idle, Zebra off,
cancel, High, live view and flash-only restart. On each build it also
checks the setup transition against the 1.K reference, then requires
no change from off to cancel or High, High to live view, or live view
to restart. The six private settings have no
formatter rows, so the test calls the info getter for them, including
all four Zebra choices. A user value alone cannot prove a flash save.

**Result: passed on 1.K and 1.N with the main reader at `53700a4`.**
The change affects display timing only. All 14 reports contained 616
rows of five values. All seven matching checkpoints and twelve
within-build checks passed. On both images, setting up the Custom
Menu changed only IDs 410, 413, 580 and 1012.
`custom-menu.test.mjs` records all five fields before and after each
change; the rest of the report must stay identical.
Picture Mode stayed Natural (2) and Image Aspect stayed 4:3 (1).
MF Assist changed from 0 to 1 during setup on both builds.

The private Zebra getter (7045) stayed at 0 after cancelling High.
OK selected 3, and cycling returned 0, 1, 2, 3. The six private
getters (7040–7045) read `1, 1, 1, 3, 2, 3` in live view, after
committing MODE/EEROM and after booting from flash alone. Physical
power-off and LCD timing still need the camera check.

### Group 2: BODY 1.K

The owner confirms Zebra and the level work. Blinking continues.
The original checks sampled settled frames. With a fixed clipped
scene and the normal emulator timing, all 54 DISPLAY commits in
1.8 seconds selected a private plane. None interrupted a redraw.

`E085_REFRESH_IMAGE` offsets the sensor callback from the LCD interrupt
by 5, 10, 12, 13, 14, 15 and 16 ms for 500 ms each. The guest runs both
tasks. On the pinned 1.K updater, all 23 DISPLAY interruptions of MOV
out of 105 commits selected a blank native AF plane. MOV had set
`active` to zero before drawing. DISPLAY reset the palette and left
the screen without Zebra until a later commit. The test failed with
`blank DISPLAY commits during steady Zebra` (23 instead of zero).
These offsets are stress inputs, not a measurement of camera timing.

```sh
E085_REFRESH_IMAGE=build/e-p3-v27-controls-zebra/card/DCOLYMP/E0859999.BIN \
  build/node/bin/node --test --test-reporter=tap emulator/e085/aids.test.mjs
```

Use the MN10300 toolchain in `build/toolchain`, the pinned 1.J build
spec and the same E085 emulator as 1.J. From the repository root:

```sh
python3 -I tools/fetch.py e-p3
python3 -I "research_notes/E-P3 live view/zebra_revision.py" builds/e-p3-v27-controls-zebra.json
python3 -I "research_notes/E-P3 live view/test_zebra_revision.py"
python3 -I tools/make.py builds/e-p3-v27-controls-zebra.json
```

The builder checks the parent spec and stock hashes, linked overlay,
free space, ranges, decoded changes, repack and final pin. Of 596 edits,
only 8 (BODY) and 515 (overlay) changed. Build spec SHA-256:
`49f8ad1e2681ebf21de4c8f9578de7003f6da5de6e45a013399eaff013488889`.
Decoded MAIN: `021b7307f0b9b893a6cf836f67fff099576795f5b39fcfce6e27a3c73aad26e7`.
Overlay: 2,988 bytes, `3b51651a742a3e37964fc6b567d6a49d4f3a30afa53ae8e542aab7fbf74268e1`.

`LCD_MARKS` uses the tested insets below. Each four-pixel LCD cell
selects video column `floor(cell × 32 / 9)` using a fixed-point
multiply. The last cell reads column 636, with 637 as its right-hand
neighbour. Peaking and Zebra use the same sample, with Zebra taking
priority. The overlay does not change the display handoff or cadence.
The interpreter checked every column with alternating highlights on
the first and last cell rows, peaking edges, all nine complete masks,
thresholds, widget priority, address aliases, HSSC and native AF.

The two named regressions below are mandatory for new controls and
combined images. See the [camera check](../releases/e-p3-v2.7-test.md#body-1k-zebra-trial)
for physical alignment and the remaining blinking report.

Staging at `adeb0c2` passed 25 distinct named replays with no failures,
skips, cancellations or TODOs. Boot and updater passed 10/10, live
checks 77/77. The candidate reached through-start at 268.3 ms with
283 frame wakes. Compared with stock, 50,196 decoded bytes changed in
block `0x0100` and 484 in `0x0101`. The local output and staged updater
matched byte for byte. The English Setup screen showed BODY 1.K.

The three builder tests and 19 packed gate tests passed. A separate
repack from stock matched the 46,596,160-byte local output. Virtual
updates from 1.J to 1.K and back returned `BURE_FUZAI` and
`TYPE_FIRMUP_WRITE_OK`, with all four flash blocks matching the target
in both directions. Five linked overlay tests passed, reaching every
mapped instruction address for `video_x` and `draw_marks`. They caught
31/31 C mutations including a change to each of the 18 crop insets.
The two functions scored 1 and 8 respectively for CRAP.

Both 1.J failures passed on the packed image. A grey frame stayed
clear, highlights on both sides registered and clipping all video
samples gave 345,600 marked pixels at 3:2. The following LCD pixel
counts were identical with neutral and clipped padding, in code order:
307,200; 345,600; 288,000; 230,400; 288,000; 259,200; 190,080; 218,880;
172,800. The five-aid replay kept the same LCD coordinates with the
test features placed at the corresponding 640-column video positions.

### Group 2: BODY 1.J

Use the same stock file, base spec, toolchain and emulator as 1.H.
Run from the repository root under the heavy-job wrapper:

```sh
python3 -I tools/fetch.py e-p3
python3 -I "research_notes/E-P3 live view/display_revision.py" builds/e-p3-v27-controls-display.json
python3 -I "research_notes/E-P3 live view/test_display_revision.py"
python3 -I tools/make.py builds/e-p3-v27-controls-display.json
```

The builder regenerates 1.H, checks the Fn callback and linked overlay,
requires the displaced instructions and free space, then checks the two
new code hashes, edit ranges, repack and pin. Of the 596 operations,
only the BODY string and overlay replace existing edits. The other two
add the selector transition and its jump. Build spec SHA-256:
`043a5b2ea33902735c5deaaea68962c08ddc389a59d6ec2fd546ded44e642933`.
Decoded MAIN SHA-256:
`a7b7313af3806ebb29ee607bae66383a876c86c32d208282163fe0c3e9549179`.

**Picture Mode.** `E085_SELECTOR_IMAGE` runs `actions.test.mjs` in A
at 65:24. On 1.H it failed at LCD line zero. The shooting GUI requested
the Live Control transition before the Fn layout handler ran. Changing
the GUI update alone left the sidebar in place. The jump at `0x6F0703EF`
now selects the stock flash transition (3) for event `0x1006` only when
the original transition is 1, Fn has requested Picture Mode and the
stock predicate allows it. The pending byte remains for the existing
layout handler. On 1.J the top right matched Flash Auto, the bottom
choices matched Natural and Muted, and OK kept Muted and 65:24.

**Five missing aids.** `E085_WIDGETS_IMAGE` runs `aids.test.mjs` with
the guest battery classifier (ADC 745), HSSC, ART1 and MF. It enables
the five settings with keys and reads them back. The original model
returns all 32 bits of the last LCD address write. The stress case
returns the low 30 bits for img1 and img3, the same DRAM address used
by the LCD compositor. All guest stores and frame buffers remain intact.
On 1.H this one difference lost all 21,392 pixels. MOV compared the
register to the CPU pointer before drawing anything. DISPLAY repeated
the comparison at commit. The LCD also reports which private plane
must be left alone while drawing the next frame.

1.J compares both register values in the uncached address range.
Sampling still uses the original guest pointer and the three stock
buffers. The test passed on both readbacks, including exact 100% and
LEICA M rasters, the meter, moving peaking and zebra marks and the
return from clean INFO. The interpreter also rejected different
buffers, offsets and disabled video, preserved the scanned plane and
gave native AF priority. **The alias case is a hypothesis.** The
physical controller's readback, cache behaviour and scan timing have
not been measured.

A separate timing probe compared the previous img1 address with the
new one between the img1 and img3 stores. None of the 29 img3 commits
in the 950 ms stress window saw a different previous address. All 29
selected a private plane and the LCD showed 21,392 pixels. This is
inconclusive for a physical latch delay: the emulator never exercised
a different address at that point.

**Packed 1.J.** All 23 distinct named replays passed, with no skips,
cancellations or TODOs. The ten bursts saved 48 matching files. The
default Fn replay matched the full stock +3 ms trace at zero delay.
The boot and updater checks passed 10/10 and live checks passed 77/77.
Through-start at 268.3 ms had one request, one matching reply, one
stream and 283 frame wakes. The decoded changes were 50,243 bytes in
block `0x0100` and 484 in `0x0101`. The other two blocks matched stock.
The load wrapper paused and resumed the run and returned 145. The
complete TAP summaries, both gate totals and the final `make.py` pin
were present. An independent repack from stock using the 596 edits
matched both local and staged files byte for byte (46,596,160 bytes).
All three matched the pin above. The decoded checks rejected 21 damaged
copies covering the BODY marker, both selector sites, Fn callback,
overlay code and state, and menu table.

All four display builder tests and 19 packed gate tests passed.
Virtual updates from 1.H to 1.J and back returned `BURE_FUZAI` and
`TYPE_FIRMUP_WRITE_OK`. All four flash blocks matched the target in
both directions. The [camera trial](../releases/e-p3-v2.7-test.md#body-1j-display-trial)
shows 100%, PRO-MIST, the REL meter and yellow edge marks together.
The owner reports blinking, incomplete Zebra coverage and a pink
strip on the right. The still photo cannot establish display cadence.

**Zebra isolation on the installed image.** The original `zebraCrops`
test fills all 800 pixels per row with clipped luma. It checks the
destination mask but cannot detect a read from the end of a source row.
The E085 guest sets the low half of `0x9A9000A4` to 640 and `0x9A9000AC`
to 480 across all nine ratios. The 3:2 entry in the live window table
is 640×426 at (0, 27). The overlay uses a 720×480 coordinate grid.
It reads the luma at the LCD x coordinate without converting it.

With only Zebra Low enabled, the 3:2 mask starts at x=48, y=36 and
ends at x=671, y=443. For a 640-pixel active row, the last eight
four-pixel cells read beyond the image. Bright padding next to flat
grey reproduced a 32×408 pink strip, 13,056 LCD pixels, at the right.
The photo is consistent with this geometry. The physical aspect,
active row layout and luma range have not been measured.

The following opt-in regression failed on the exact 1.J pin at
`pink LCD pixels from row padding` (13,056 instead of zero). Only
the luma outside the proposed active width changed between the two
grey frames. Both had neutral chroma.

```sh
E085_ZEBRA_IMAGE=build/e-p3-v27-controls-display/card/DCOLYMP/E0859999.BIN \
  build/node/bin/node --test --test-reporter=tap emulator/e085/actions.test.mjs
```

In a temporary emulator run, mapping the Zebra sample at LCD column
`x` to video column `floor(x * 640 / 720)` removed all 13,056 false
pixels. Both 64-pixel highlights still registered and changing the
padding left the highlight mask identical. This only tested the source
mapping. The crop margins were unchanged, so the result does not
establish full coverage. No camera build contains this experiment.
The regression caught 15/15 source mutations and six damaged display
buffers. Maximum CRAP was 7. The next camera check is to turn only
Zebra off on 1.J and see whether the strip disappears.

**Zebra coverage on 1.J.** A separate replay in A selects all nine
aspects with Fn2. With only Zebra Low enabled, all three live buffers
have luma 255 in columns 0–639 and neutral chroma. The last 160 columns
alternate between luma 128 and 255. Counts are LCD pixels on the
displayed Zebra layer before stock icons cover it. They measure the
overlay, not the camera's actual video behind it.

```sh
E085_ZEBRA_COVERAGE_IMAGE=build/e-p3-v27-controls-display/card/DCOLYMP/E0859999.BIN \
  build/node/bin/node --test --test-reporter=tap emulator/e085/actions.test.mjs
```

| Aspect | Marked area, neutral padding | Marked area, bright padding |
|---|---|---|
| 4:3 | 592×464 | 624×464 |
| 16:9 | 592×344 | 624×344 |
| 3:2 | 592×408 | 624×408 |
| 6:6 | 464×464 | 464×464 |
| 3:4 | 344×464 | 344×464 |
| 5:4 | 576×464 | 592×464 |
| 2:1 | 592×304 | 624×304 |
| 21:9 | 592×256 | 624×256 |
| 65:24 | 592×216 | 624×216 |

The full 3:2 check failed: 241,536 and 254,592 pixels against 345,600.
With neutral padding the unmarked margins were 48 left, 80 right and
36 above and below. Bright padding added the same 13,056 pixels as
the pink strip. Even with every source sample clipped, `draw_marks`
centres the 640×426 table entry directly on the 720×480 LCD, rounds
inwards and excludes two more cells per edge. Changing the sample
coordinates alone cannot remove those margins. Other ratios should
cover the picture and leave any bars clear.

A temporary 3,064-byte overlay in virtual flash paired the horizontal
sample conversion with centred LCD bounds. With Zebra alone, both
replays passed. The 3:2 count rose to 345,600 with either padding value.
A grey scene stayed clear and both edge highlights registered. All
nine counts were independent of padding. The experiment used these
insets in four-pixel cells, in aspect code order 1–9:

- Left and right: `10, 0, 0, 30, 15, 0, 0, 0, 45`.
- Top and bottom: `0, 0, 10, 0, 0, 15, 27, 22, 0`.

The experiment establishes that the two changes can work together
for the supplied frames. It does not locate the edges of real camera
video, test peaking alongside Zebra or measure blinking. No updater
was built from this probe.

The selector test executed all 19 linked instructions across seven
transition types and four request/availability combinations. It caught
16/16 code mutations. The LCD address test caught 11/12 C mutations.
The survivor is equivalent: changing the mask to `0xBFFFFFFF` keeps
bit 31, but the following OR with `0x80000000` always sets that bit.
CRAP was 4 for the selector. Guest probes covered all mapped source
lines in `lcd_address`, `displayed`, `prepare` and `candidate` (CRAP
1, 5, 18 and 13 respectively).

The Python checks caught 29/29 mutations in the display builder,
overlay linker and packed replay selection. Maximum CRAP there was
17 in `check_descriptions`. The JavaScript checks caught 19/19
mutations in SCP references, menu layout, RAW and Firmware version
selection and the default button timing exception. They also caught
10/10 linked overlay identification, 4/4 menu reset and 12/12 decoded
MAIN gate mutations. The 1.J-only coverage run missed older overlay
branches. Running the gate across nine builds and all four marks tests
gave CRAP 9 for `checkOverlay` and 14 for the marks threshold test.
The two new LCD checks distinguished 5/5 selector and 10/10 widget
mutations on the staged image. These included changing the last colour
channel at the bottom-right corner of the photographed block.
All six battery setup mutations were caught with the expected ADC
value held fixed. The first mutation harness changed both the input
and its expectation for 745; the corrected run changed only the input.

Overall, the scoped checks caught **122/123 mutations (99.2%)**.
The sole equivalent mask mutation compiled to byte-identical overlay
code. Maximum CRAP across changed functions was 20 in the extended
BODY test, with none above 30.

### Group 2: BODY 1.H

Both Fn actions now work. The owner confirmed the five menu entries
are present but Focus meter, Peaking, Zebra, Battery % and Film name
do not work in shooting. The photo shows a grey block above the
Picture Mode icon. At 65:24 in A, the emulator reproduced a 90 × 103
block. Both Flash Auto and Picture Mode use GUI 4/5, but their 4-bit
backgrounds cover 63,538 and 72,808 pixels respectively. The original
LCD comparison started at y=360 and missed the entire block.

Use the stock E085 1.6 file, the 1.Z spec, MN10300 toolchain and
emulator dependencies used for 1.G. From the repository root:

```sh
python3 -I tools/fetch.py e-p3
python3 -I "research_notes/E-P3 live view/controls_revision.py" builds/e-p3-v27-controls-live.json
python3 -I "research_notes/E-P3 live view/test_controls_revision.py"
python3 -I tools/make.py builds/e-p3-v27-controls-live.json
```

The builder regenerates the pinned 1.G operations and verifies the
original callback, overlay and labels. It checks the two replacement
code hashes, occupied ranges, repacked differences and the new pin.
Only the version, Fn callback, shooting overlay and two English label
operations change. The native exposure routines and the MOV return
without a file call are identical to 1.G.
The build spec SHA-256 is
`28f2cb5f9a89dcebf83f19b94779cf49662aad3670020bdd8b578cac23a0bffb`.

Decoded MAIN SHA-256:
`c9584572cd1402237f3fc4625d20f402c9d01c12220941cf3ece04a279ba6d96`.
The emulator displayed **Body 1.H** in the English Firmware screen.
The routine checks passed on both 1.G and 1.H. On each image they
rejected damage to the callback, overlay, menu labels and stock task
82 exit. See the [live mechanism findings](#mechanism-state-during-live-view)
and [Auto ISO comparison](#metering-a-uniform-scene) below.

The updater accepted 1.H from 1.G and 1.G from 1.H on virtual cards.
Both runs reported `BURE_FUZAI` and `TYPE_FIRMUP_WRITE_OK`. All four
flash blocks matched the target file byte for byte in each direction.
The loader and menu checks also ran on stock, the SD, parameter, overlay,
meter, menu and shooting-aid images, both controls trials and six-slot 2.7.

The first full staging run refused 1.H on two LCD comparisons. The
zero-delay default-button replay differed from stock at the last HALF
screen and in the meter blink timing. It matched the 1.G sequence:
14 screens and 40 samples from the stock +3 ms replay. Both exact
controls pins now require that entire sequence at zero delay. No
individual frame may be substituted.

The second mismatch was the Custom A page. In all five visits to the
automatic, right-eye and disabled screens, the same 4,308 pixels changed
inside x=111–275, y=135–250: Peaking, Peaking level and Focus meter.
The Face Priority row and values matched 1.G. The replay selects three
new full-screen references by the linked overlay. On leaving Custom A,
only the blinking −3.0 readout differed, matching the existing reference.
The other eight frames were identical. Neither comparison required a
firmware change.

The repeat staging run passed all 21 distinct named replays, 10 boot
and updater checks and 77 live checks. This includes the three 1.G
regressions, all five Face Priority choices, the stock meter comparison
and the saved Auto ISO exposures. The emulator started one live stream
at 268.3 ms with one matching reply and 283 frame wakes. Ten bursts
produced 48 matching files. With valid LUTs present the camera firmware
still used built-in names in the RAW and JPEG files.

The independent repack, local output and staged `card/DCOLYMP/E0859999.BIN`
matched byte for byte (46,596,160 bytes). The 594 operations changed
50,166 decoded bytes in block `0x0100` and 484 in `0x0101`. The other
two blocks matched stock. The [physical retest](../releases/e-p3-v2.7-test.md#body-1h-retest)
confirmed Fn activation but failed the display checks.

The targeted builder and gate checks caught 40/40 Python mutations.
The JavaScript checks caught 137/137: 20 metering DMA, 15 review,
26 saved exposure, 13 menu, 16 routine gate, 11 trial selection,
10 BODY marker, six Firmware screen, nine default-button timing and
11 Face Priority screen mutations. An initial survivor
hard-coded 10/20 s in the dark-exposure assertion. A second expected
time and a mismatched-time control caught it. Maximum measured CRAP
was 21 in the extended BODY test. The loader check scored 64.77 with
only the two controls images; with its stock and reader paths exercised
it scored 9. No measured function remained above 30.

### Group 2: BODY 1.G

Use the same stock E085 1.6 file, 1.Z spec, MN10300 toolchain, Node
runtime and emulator as below. Run from the repository root:

```sh
python3 -I tools/fetch.py e-p3
python3 -I "research_notes/E-P3 live view/build_controls.py" builds/e-p3-v27-controls.json
python3 -I "research_notes/E-P3 live view/test_controls.py"
python3 -I tools/make.py builds/e-p3-v27-controls.json
```

The builder stops before the private bank installation. It replaces the
old synchronous loader with the 14-byte MOV return, removes the file
buffer and labels, and keeps the overlay's name mask zero. The task 82
exit, through-start and still colour call remain stock. The first eight
bitmaps match the camera-tested 1.V revision. Four additional masks
provide the SCP tiles. The builder checks stock and source digests,
occupied sites, overlaps, repacked differences and the firmware pin.
The JSON SHA-256 is `e3d00d2a678738bb5a3d45c84ad7cf2a6b58e2cf792f3b7899ddcd482d551d1c`.

The first staging run stopped at the default-button M-mode meter
comparison. In the zero-delay replay, the last HALF screen and blink
phase differed from stock. Starting the first key 3 ms later on stock
reproduced all 14 key screens and 40 following LCD samples from 1.G.
The meter stayed at −30 (−3.0 EV), with 11 blink transitions on each
trace. `stock-buttons.test.mjs` checks the full stock sequences and
requires the zero-delay 1.G replay to match the +3 ms stock trace.
Only the packed hash above selects this comparison. At +3, +17 and
+101 ms the two firmwares matched at the same delay.

The emulator updated from the camera-tested lettering revision of 1.V
to 1.G and back. All four flash blocks matched the expected file in
each direction. These runs used virtual cards.

The packed run passed 17 distinct replays (1, 11, 2, 2, 1), with no
failures, skips, cancellations or TODOs. Ten bursts saved 48 matching
files. With six valid LUTs present, no `LOOKS` file opened, the six
inputs stayed intact and the 17 Natural and ART outputs used built-in
descriptions. Boot and updater checks passed 10/10 and live checks
77/77. After four load pauses the wrapper returned 145. The build
itself printed its final staging result. Both local outputs and a
separate pack matched the pinned hash. Decoded MAIN SHA-256:
`b51b01fb8effc426a5a3d13283850b81371e98d1fceb18899a3db16a82b30def`.

The builder and gate suites passed 24 tests. The targeted checks
caught 29 Python and 57 JavaScript mutations, with no survivors.
Maximum CRAP was 27.80 in the Custom Menu startup replay. The packed
routine checks also passed on stock, 1.E, 1.S, 1.T, 1.Z and the
six-slot 2.7 reference.

[Camera sequence and result](../releases/e-p3-v2.7-test.md#body-1g-camera-sequence).
The owner confirmed startup, crops, SCP and Face Priority off in MF.
Both new Fn assignments failed despite working stock assignments.
Peaking, the focus meter and zebra were absent. The owner could see
Min shutter but reported no effect. The earlier dark-frame exposure
replay reaches ISO 1600 and saves 1/2 s at both speeds. It cannot
establish that the shutter changes before the ISO ceiling.

#### Stationary dial regression

Run `E085_COLD_IMAGE=build/e-p3-v27-controls/card/DCOLYMP/E0859999.BIN build/node/bin/node --test --test-reporter=tap emulator/e085/actions.test.mjs`
through the heavy-job wrapper. The new check, `E085: both Fn shortcuts
before the first dial change`, assigns both actions through Button
Function without a dial event. With the dial service returning 0 and
setting 36 reporting M (6), 1.G kept aspect 1 and GUI 2/3 instead of
aspect 3 and the Picture Mode choices at 4/5. Sending a P sample first
made both actions work. This reproduces the symptom in the lab. It
does not establish which dial value the physical camera returned.

The same test passed with `controls_revision.revise` applied to the
1.G operations in a temporary emulator image. The revised callback uses
setting 36 only when the dial service returns zero. It accepts programs
3 through 6 (P/A/S/M). The same probe replaces the six added overlay
labels and Min shutter with sentence case. It does not change the
original 1.G spec or pin. Run these commands from the repository root
under the heavy-job wrapper to repeat the probe:

```sh
python3 -I "research_notes/E-P3 live view/test_controls_revision.py"
python3 -I - <<'PY'
import json, os, subprocess, sys, tempfile
from pathlib import Path
sys.path.insert(0, "research_notes/E-P3 live view")
from build_controls import apply, verify
from controls_revision import revise

spec = json.loads(Path("builds/e-p3-v27-controls.json").read_bytes())
revise(spec["ops"])
spec["ops"][8]["new"] = "%X.H\0".encode("utf-16le").hex()
stock = (Path("firmware") / spec["stock"]).read_bytes()
image, edits = apply(stock, spec["ops"])
assert not verify(stock, image, edits)
with tempfile.TemporaryDirectory(dir="build") as folder:
    probe = Path(folder) / "probe.bin"
    probe.write_bytes(image)
    subprocess.run(["build/node/bin/node", "--test", "--test-concurrency=1",
                    "--test-reporter=tap", "emulator/e085/actions.test.mjs",
                    "emulator/e085/aids.test.mjs"],
                   env=dict(os.environ, E085_COLD_IMAGE=str(probe),
                            E085_LIVE_CONTROLS=str(probe)), check=True)
PY
```

The same cold start did not explain the display failure. With Peaking,
Focus meter and Zebra selected by menu keys, the synthetic chart produced
11,312 img3 pixels in MF, zero on image-only INFO and 11,312 again on
return. The result held after switching to P, A and M and when selecting
MF before enabling the aids. The lab uses simulated sensor buffers, a
folded flash and no lens.

#### Mechanism state during live view

The lab intercepts mechanism requests at `0x6E818246`. For command 7
the original handler at `0x6E8184C9` queues the packet at `0x6E818501`
when offsets 36 and 32 are zero. The queue drain at `0x6E818B0B` passes
the pointer at offset 8 to `0x6E818EAF`. This routine maps mode 1 to
state 4 (HSSC) and calls the state writer at `0x6E818F0D`. The firmware
names the states at `0x6E988B9A` and selects them via `0x6E988CA8`.
The live stream request has a null mode pointer. The repeating exposure
requests with callback `0x6E8787C1` carry mode 1. The old emulator
returned the exposure samples without running this state transition.

`emulator/e085/camtop.mjs` observes those requests, checks the pointed
mode is still current, then runs the guest routine at idle. It does not
write the state byte. Set `E085_LIVE_CONTROLS` to the original 1.G file
and run the two Node test files above. Both regressions fail on 1.G:

- `E085: both Fn actions with the native live mechanism state` sees
  aspect 1 and GUI 2/3 even after a dial change.
- `E085: menu-enabled MF meter, peaking and zebra with the native live
  mechanism state` reads back all three choices but sees zero of the
  expected 11,312 overlay pixels.

All three regressions passed on the temporary image. The two Fn keys
advanced the aspect and opened the actual Picture Mode choices. The
meter, red peaking and magenta zebra appeared together. The separate
interpreter checks exercised half-press priority, native AF handoff,
the clean INFO screen and withdrawal on leaving HSSC.

Targeted mutations caught 101/102: Python 34/34, JS 34/34, overlay
12/12, Fn 21/22. The one equivalent Fn mutation changes the branch
displacement at +0xC7 from 13 to 15. It skips `cmp 1` only for a
nonzero dial result. The preceding comparison with zero gives the
same signed less-than decision for every nonzero result. Both paths
still check the upper bound. The Fn interpreter covered 108/108
instructions and 50/50 branch outcomes. Maximum CRAP was 29.68 in
the Fn interpreter test's `check`; no changed function exceeded 30.

The probe accepts IDLE and HSSC only. It retains the half-press, GUI,
display and AF checks. The lab replays one live transition. It does not
measure how long the camera stays in HSSC or which modes a lens selects.

`emulator/check_e085.py` now requires all three named replays on new
controls and combined images. Only the exact archived 1.G and six-slot
2.7 SHA-256 values skip them. The revision cannot skip them by retaining
the same BODY text.

#### Min shutter remains open

With 1.G in A, fixed nonzero samples on the fifth statistics plane
changed the saved exposure. A uniform 256 gave 1/13 s at ISO 1600 and
512 gave 1/4000 s at ISO 200. Both settings (1/30 and 1/180) agreed at
those extremes. Fixed samples do not respond to the camera's chosen
exposure. They establish neither the brightness of a real scene nor
what happens between the ISO limits. The probe changes only this row's
label.

On 1.G the owner first reported a speed display of `13` at f/22 and
Auto ISO 3200. At f/4 both 1/30 and 1/180 gave a display of `60`
(1/60 s) at ISO 3200, the confirmed high limit. At that exposure,
holding 1/180 s would need roughly ISO 9600. This is consistent with
the ceiling, but cannot rule out a fault. The owner confirmed a 25 mm
lens. At a focal input of 50 (35 mm equivalent), the stock threshold
for 1/30 is about 1/50. The exact focal input, mode, X-Sync and saved
EXIF are unconfirmed. For a comparison below the ceiling, use the
same 25 mm lens, A, f/4 and folded flash,
with X-Sync at 1/180. Choose light that gives about 1/60 s at
ISO 400–800 with 1/30 selected, then change only the minimum to 1/180.

#### Metering a uniform scene

`emulator/e085/frames.mjs` normally clears the fifth statistics plane
for a dark frame. The new replay gives it a fixed scene brightness in
stops. The mechanism packet's pointer at +4 leads to three signed Q8
values at +2, +4 and +6, interpreted as Tv, Sv and Av. The lab uses
`round(400 × 2^(brightness + Sv − Tv − Av))`, capped at 8191, for each
of the 18 × 18 cells. It takes the scene brightness at submission and
writes the active cells before the existing callback. The reference
level and saturation point are test inputs. No shutter or ISO result
is written by the lab.

The test starts with blank settings for each speed, selects English
and enables the Custom Menu with keys. It sets Slow Limit in F on
stock or Min shutter in E on the trial, then uses the dial and shutter
inputs in A and P. Each mode sees the same scene and then one two
stops darker. The replay checks the two pause/resume pairs, matching
replies, return to shooting, EXIF and hashes of earlier files. It uses
the no-lens body with its default ISO 1600 ceiling. This cannot establish
how the owner's 25 mm lens meters at f/4 with an ISO 3200 ceiling.

Saved JPEG EXIF from the diagnostic replay, in seconds and ISO:

| Image | Mode | 1/30, brighter | 1/180, brighter | 1/30, dimmer | 1/180, dimmer |
|---|---|---|---|---|---|
| Stock | A | 1/125, 640 | 1/200, 1000 | 1/80, 1600 | 1/80, 1600 |
| Stock | P | 1/100, 640 | 1/200, 1250 | 1/80, 1600 | 1/80, 1600 |
| 1.G | A | 1/100, 640 | 1/200, 1000 | 1/80, 1600 | 1/80, 1600 |
| 1.G | P | 1/100, 640 | 1/200, 1000 | 1/80, 1600 | 1/60, 1600 |
| Revised probe | A | 1/125, 640 | 1/200, 1000 | 1/80, 1600 | 1/80, 1600 |
| Revised probe | P | 1/125, 640 | 1/200, 1000 | 1/60, 1600 | 1/80, 1600 |

The first assertion expected 1/125 in both programs and failed on
stock P. The diagnostic recorded all 24 results. Both Node runs
completed; the load wrapper returned 145 after a pause. The packed
check allows the observed pairs for each mode, setting and scene. No
bright-scene pair can pass at both settings. The original dark replay
still requires exactly 10/20 s at ISO 1600. Keep the native exposure
program: the brighter scene shows that the menu choice changes both
shutter speed and gain, including on the camera-tested 1.G image.

The final named replay passed on stock and pinned 1.G (16 JPEGs).
As a negative control, the lab changed `22 18` to `22 16` at
`0x6E87410B` in a temporary flash copy of 1.G. This reads the default
ISO field at +22 instead of the menu speed at +24. The menu still read
1/180, but the first A exposure saved 1/125 s at ISO 640. The replay
rejected it. To repeat the positive control:

```sh
E085_METERING_IMAGE=build/e-p3-v27-controls/card/DCOLYMP/E0859999.BIN \
  build/node/bin/node --test --test-reporter=tap emulator/e085/min-shutter.test.mjs
```

The revised controls also have separate LCD references for Custom A,
D and E. All seven labels fit with their picker values. The Custom
Menu replay passed cancellation, MF Assist, flash-only restart, the
film name, the meter and the native battery warning.

### Combined six-slot reference

To rebuild the spec, use the MN10300 toolchain in `build/toolchain`
and the [1.Z spec](issue-140-e-p3-focus-peaking.md#builds-reproduce-and-rebuild).
The builder verifies the stock and base digests, relinks the menu,
text, face, frame, Fn, description, bank and aspect hooks, checks their sites and space, rejects overlaps,
and checks the repacked differences. The pinned JSON has SHA-256
`afc28661e2d4f9157f093b89f2bbf66d646771a233c2f48413784c55be6e40f6`.
Only the description and firmware pin differ from the staged JSON
`58ff905f407cc6081f9351f444cd526edfaa514209956bcb71ae64cccbfeada0`.
The first seven operations match the IS changes tested on BODY 1.I.
The pin prevents build drift. It does not indicate a camera pass.
The superseded spec at `8f77c03` has SHA-256
`68623dba322eb5344bb261ab98d0edb5a8a300fb973361d338035c23fc90e66f`.
The superseded spec at `10c828c` has SHA-256
`8dabad2cb2edeb611ba2b967b62be9d2b46c675ad7ddfb28bfbd75ebe4d592ad`.
The superseded spec at `eed3722` has SHA-256
`d5d9f5991965348cecba1eb891a874c183887e304003abdc2977054bda446f34`.
The superseded spec at `02299b6` has SHA-256
`45889b65af1aba1d261d17495a0195d4817d62027042162aec9989ad204aae9d`.
The superseded spec at `38cae74` has SHA-256
`995fd80b3015213bdf4ace35a3b97f159e7969554255df7a46d66213a0a5918b`.

```sh
python3 -I tools/fetch.py e-p3
python3 -I "research_notes/E-P3 live view/build_v27.py" builds/e-p3-v27.json
python3 -I "research_notes/E-P3 live view/test_v27.py"
```

To pack and run the staging checks from the spec, use the local Node
runtime under `build/node` and the emulator submodule:

```sh
python3 -I tools/fetch.py e-p3
python3 -I tools/make.py builds/e-p3-v27.json
```

Staging requires 21 named replays, boot and updater checks and the
live-view checks. The [data-only prerequisite](issue-138-e-p3-baseline-site-map.md#8-new-build-spec-probe-tests)
for the combined [camera checks](../releases/e-p3-v2.7-test.md) passed.
The combined image has no camera result.

## Camera checks

With flash folded, use Auto ISO in A and P and record shutter speed,
aperture, ISO and focal length as light falls. Compare 1/30, 1/60 and
1/180 at a short focal length, then check the focal floor at a longer
one. Check manual ISO, S, M, raised flash and sync behaviour against
stock. Verify the stored speed after power-off and reset, and the
English label, help, selection and adjacent rows in E and F.
