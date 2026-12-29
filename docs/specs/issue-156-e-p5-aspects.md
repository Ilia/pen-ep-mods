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

### What reaches immediate review on BODY 1.L

The Natural JPEG path passes the first rectangle to `0x7E73875A`.
The second calculation takes that rectangle as input and sends its
result to `0x7E7393B9`. Back at `0x7E7391AB`, the caller clears the
low bits of the **first** width and height and passes that rectangle
to `0x7E7389A1`. The destination centre is `(360,240)`. The table
below records the arguments in a running shutter replay.

| Image and setting | Primary | Secondary | Review argument |
|---|---|---|---|
| Stock 4:3 | 640×480 | 640×480 | 640×480 |
| Stock 16:9 | 720×405 | 720×303 | 720×404 |
| 1.L 65:24 | 720×265 | 720×130 | 720×264 |

The packed 1.L shutter suite passed all six tests. For each Natural
capture it checked the LCD size, centre, both scaler results, review
argument and successful return at `0x7E7391FB`. This covers all five
stock and nine modified choices, wrap and cancellation. Reproduce with:

```sh
E108_ASPECT_IMAGE=build/e-p5-v27-stills/card/DCOLYMP/E1089999.BIN \
  ../.pen-heavy-tools/heavy.sh build/node/bin/node --test --test-reporter=tap emulator/e108/shutter.test.mjs
```

ART 5 with 65:24 on 1.L took a separate path through `0x7E737593`.
It returned `720×265` twice and computed `720×130` once without
entering `0x7E7389A1`. The Natural trace does not establish the
final ART rectangle. No CPU reads of either alias of the 72 bytes
at `0x7E55323C` were observed during these four captures. That does
not exclude their use during startup, playback or other operations.

### Full-frame controls on BODY 1.C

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

## Builds: reproduce and rebuild

| Build spec | Firmware SHA-256 | Pinned | State |
|---|---|---|---|
| `builds/e-p5-v27-aspects.json` (BODY 1.A) | `ae1e108d403b60f3fb76404f614fc7b546032a3d79b0ca23096f8358e2f139f4` | no | superseded, `942951c` |
| `builds/e-p5-v27-aspects.json` (BODY 1.B) | `1570c55d9702744059f4ba63880da5a033e32fc6f0d5910de23a192e7283333c` | no | superseded, `16bc145`, full-frame failure |
| `builds/e-p5-v27-aspects.json` (BODY 1.C) | `b7cd789f8aff870b848c15f5abbe8ca914dbb2e917ae938e6afb19e5b9754d21` | no | built, emulator only, no camera test |

From the repository root with Python 3, the pinned om-emu submodule and
Node under `build/node/bin`:

```sh
python3 -I tools/fetch.py e-p5
python3 -I tools/make.py builds/e-p5-v27-aspects.json
```

To regenerate the spec from the local stock file after fetching it:

```sh
python3 -I tools/oe.py unpack firmware/OLY_E_108_1800_0000_0000.BIN
python3 -I 'research_notes/E-P5 aspects/build_aspects.py' builds/e-p5-v27-aspects.json
python3 -I 'research_notes/E-P5 aspects/test_aspects.py'
```

The builder checks the decoded 1.8 MAIN digest and emits guarded edits.
The packer checks the stock file, repacks it and runs the guest routines,
including the choice list, both live windows and both review scalers.
The local card copy is for the emulator only.

For the packed screens, shooting and full-frame metadata checks:

```sh
python3 -I emulator/gen_e108.py
E108_ASPECT_IMAGE=build/e-p5-v27-aspects/card/DCOLYMP/E1089999.BIN \
  build/node/bin/node --test --test-concurrency=1 --test-reporter=tap \
  emulator/e108/aspects.test.mjs emulator/e108/shutter.test.mjs emulator/e108/full-frame.test.mjs
```
