# E-P3: load six film looks from the card at startup

[Load six custom looks](https://github.com/Ilia/pen-ep-mods/issues/202)
uses the E-P1 2.7 `LUT1` format. The filename selects the slot:
`LOOKS/ART1.LUT` to `LOOKS/ART6.LUT` in the card root. Turn the camera
off before changing the card. A missing or invalid file leaves that
slot's built-in look. There is no live reload.

## E085 1.6 implementation

BODY 1.S adds the loader to [BODY 1.V](issue-203-e-p3-vignette.md).
It does not use the constructor already occupied by the Fn assignments.
MOV calls the wait wrapper at `0x6E89AF67` with `[],12`. When the mount
word at `0x6059C92C` first reads 1, the hook sets the run-once byte and
tries all six paths. It replays the three displaced instructions with
the original stack pointer and resumes at `0x6E89AF70`.

| Address | Use |
|---|---|
| `0x6E7B7518`, `0x6E7B75D8`, `0x6E7B7540` | Native open, read and close. The read requests 1,025 bytes to detect oversized files. |
| `0x6EA77000` | Linked code, constants and path: 1,474 bytes in 1.S, 1,530 in 1.T |
| `0x6EA77800` | BODY 1.T only: two per-image settings hooks, 156 bytes |
| `0x6EA78A10` | BODY 1.T only: six four-byte rows, initially all `0x80` |
| `0xAEA78400` | Uncached alias of the 1,028-byte file buffer |
| `0x6EA78810` | Started byte and two masks: accepted slots, slots with names |
| `0x6EA78900` | Six 44-byte English labels, each with a six-character icon prefix |
| `0xAFF8A974` | Active English pointer directory. Both original pointers must match before redirecting either label. |
| `0x6E87A780` | EXIF name rows, 16 bytes each, cleared through the end after the first NUL |

The loader checks the entire file before copying any section. The
length must be 528–1,024 bytes, the magic `LUT1`, and only flag bits
0–5 are accepted. The 256 little-endian tone samples must be
non-decreasing and at most 1,023. Each flagged section needs its full
length and valid values, even in a slot without that processing stage.

| Offset | Section | E-P3 destinations |
|---|---|---|
| 16 | Luminance | All six, including the private TRI-X table. Stored modes 100–105 select ISP codes 70, 69, 71, 72, 74, 73. |
| 528 | Six saturation and six hue values, −128…127 | ART 1–4 and 6. Missing wheel is neutral. Set both chroma gains to 256 for those slots. |
| 552 | Nine matrix coefficients, −1,024…1,023 | ART 1, otherwise no private matrix. Default identity. |
| 570 | Red and blue gains, 64…1,023 | ART 3 and 6, primary WB pairs only. Default 256. |
| 574 | 64 centre-first vignette gains, 0…1,024 | Six private tables. Without this section, ART 6 uses a flat table and ART 1–5 leave the extra stage off. |
| 702 | Sharpness −4…4, saturation −5…4, noise filter −2…1, or −128 to keep | 1.S validates only. 1.T copies the three signed bytes when flag `0x10` is set. |
| 706 | 1–15 printable ASCII characters followed by NUL | English plain and icon labels, EXIF ImageDescription. Missing name keeps the built-in name. |

## Combined image: saved colour and card timing

The [combined image review](issue-201-e-p3-min-shutter.md#startup-crop-and-sd-colour-data)
found a separate copy of the colour tables in the shot record. In the
six-file trial, E085 built that copy before mounting the card. The names
in the guest's JPEGs matched the card, but white balance and matrix in
the shot record still matched the built-in tables. Changing the source
tables in isolation identified four ranges totalling 166 bytes in the
5,120-byte RAW field `ImageProcessing/0x0635`.

The updater call at `0x6E8D9927` is **shared with RAW Data Edit**. The
still wrapper at `0x6E794786` and both edit calls at `0x6EB5B571` and
`0x6EB5BB62` enter `0x6E8D7B55`, which calls `0x6E8D8C48`. A fourth
path calls `0x6E8D8C48` directly at `0x6E8E4B63` for job `0x100D`.
Refreshing every record at the shared updater could replace colour
data from an earlier file. Trace the still wrapper separately and
compare the complete saved field, including the bytes outside the four
ranges, before accepting a change.

The [delayed reads](issue-201-e-p3-min-shutter.md#combined-image-checks)
also show why checking elapsed time between synchronous file calls
cannot protect MOV. The image at `8f77c03` had no separate reader or
private bank. These findings apply to E085; they do not establish
the cause of the E-PL8 camera failures.

### Separating native card scans from look reads

The virtual-flash trial used the end of task 82 (`0x6E709ADE`) as a
reader and the first through-start in MOV as the only point allowed to
select a bank. Task 18 mounted at 51.361 ms. Stock then continued card
work through 58.875 ms. An open from task 82 at 54.880 ms overlapped
that work. Delaying every read callback from 55 ms by 250 ms also
prevented through-start within five seconds **with the reader disabled**.
There were 20 delayed callbacks and 19 replies by the deadline, with
task 82 already dormant. The test does not isolate the cost of a look.

Delaying only the two ART1 data reads by 250 ms gave a different result.
MOV chose built-ins at 268.296 ms. The file closed at 559.793 ms.
With a native 90-tick delay before collection, the first open occurred
at 121.808 ms after 123 native reads. Four delayed callbacks then held
the reader until 1,125.811 ms. MOV chose built-ins at 268.322 ms.
Without the delays all six files closed by 123.169 ms and MOV chose the
private bank at 268.322 ms. Each of these three runs recorded 283 frame
wakes, the last 13 ms before the deadline, and passed MENU, return and
HALF without changing the selected bank.

The trial measured 808 bytes of stack writes below the entry stack
pointer on the early reader path. This is not a worst-case bound. Neither
90 ticks nor a mount flag proves the native scan has finished. The
experimental bank also occupies part of the SDK text reservation. These
results do not establish exclusive ownership or physical cache visibility.

### Combined reader and publication

In the [revised 2.7 spec](issue-201-e-p3-min-shutter.md#builds-reproduce-and-rebuild)
the original task termination call at `0x6E70A0B3` enters the 49-byte
worker at `0x6EA74600`. It delays 90 ticks, checks the delay result and
mount, and tries the six read-only paths once. It restores the caller's
return address and jumps to the same native termination service.
`0x6EA77000` now resumes MOV without opening a file.

The worker stages complete files privately. Missing, invalid, oversized
or failed files keep that slot's built-in defaults. The worker checks
mount, the active directory and elapsed counter ticks around each file.
If it runs out of time or loses the mount, it discards the attempt.
These checks do not interrupt a blocked system call. The first through-start
at `0x6E89B153` selects either the completed private directory or the
final built-ins. Later through-starts cannot change that decision.

| Uncached address | Contents |
|---|---|
| `0xAEA71900` | Active directory pointer, attempted flag and ready mask |
| `0xAEA71A00`, `0xAEA71B00`, `0xAEA71C00` | Initial, private and final built-in directories, 27 pointers each |
| `0xAEA72000` | Six 736-byte rows |
| `0xAEA73200`, `0xAEA73300`, `0xAEA73340`, `0xAEA73400` | Names, vignette pointers, settings and English labels |

The 50 redirected table loads preserve their original destination
registers. The language getter checks both English pointers before
returning a private label. It never rewrites the directory. The still
hook at `0x6E794786` refreshes only the 166 bytes identified above,
then enters the stock routine. The shared updater and both edit calls
retain their original targets.

The packed ABI replay interrupted the reader at 27 service boundaries
and at the final cancellation check (`0x6EA74037`) and ready store
(`0x6EA74046`). Through-start chose the built-ins in both final races.
In the second race the reader still wrote `0x3F` to the ready mask,
but all 50 routes continued to use the built-ins after a second
through-start. The mask alone does not identify the active bank.
The guest trace covered all 12 branches in `collect` and 42 in `stage`.

On the packed `15818364…` image, the native task setup at `0x6E68B064`
gave task 82 the interval `[0x6049C460, 0x6049CC60)`. Task 83 owns the
earlier context store at `0x6049C444`. Watching CPU writes through both
aliases gave a low address of `0x6049C934` (812 of 2,048 bytes) both
without a card and with all six files. Between worker entry and the
native termination call, the deepest observed writes were 108 and 328
bytes below the end respectively. The bottom 128 bytes were untouched.
These are observations for those runs, not a worst-case stack bound.

A separate packed restart used only committed flash with ART 1 selected.
With a fresh `ART1.LUT`, the last close was at 119.870 ms and MOV chose
the private bank at 256.798 ms. With both payload callbacks delayed by
250 ms each, MOV chose built-ins at 256.798 ms and the close returned
at 620.087 ms. Both runs reached 284 frame wakes. The first video used
the selected bank. On the first shot the native six-axis output and
the corresponding 24 bytes in the shot record agreed with the selected
wheel. The JPEG names were `FRESH` and `LEICA M` respectively. Neither
run changed the built-in wheel or the file on the virtual card.

With only the archived E-PL8 `ART5.LUT` (722 bytes, SHA-256
`de665479a08a8c16001300c50daedcbd6a4c3d02cf3c29c399a15952529bff63`),
the packed image closed the file at 122.441 ms and selected mask
`0x10` at through-start (268.323 ms). Both the ORF and JPEG said
`SD TRI-X`. With a 250 ms delay on each of the two payload replies,
through-start selected built-ins at 268.322 ms and close returned at
622.874 ms. Both files said `TRI-X 400`. Both runs reached 283 wakes,
returned to shooting after MENU and HALF and preserved the fixture,
built-in curve, names and selected bank.

Separate routine checks on the same decoded MAIN exercised 12 gain maps
and 12 live/still parameter stores for each of masks `0x3F`, `0x11`
and zero. No bank bytes changed. The buffered-read tests caught 42/42
mutations, including a null stream used consistently for read and close.

The packed reader accepted the exact minimum length for each of the
64 combinations of section flags and rejected each file one byte short.
With either all sections or just the curve present, all 64 combinations
of valid and invalid slots selected the expected tables. Across the
256 trials, the three native callers produced 768 matching records:
the still record reflected the selected bank, both RAW Data Edit
records retained their source data and no caller changed the bank.

### Card removal

In three further packed trials the virtual card held one 722-byte
`ART1.LUT`. Removal lowered system-controller port bit 2 and subsequent
card commands returned `0x1405`. The firmware itself cleared the mount
flag at `0x6E7A9B39`. The trial did not write the mount flag or force
the reader to return.

| Removal point | Removed (ms) | Unmounted (ms) | First through-start (ms) | Ready mask | Active at five seconds |
|---|---:|---:|---:|---:|---|
| First data sector | 121.998 | 123.043 | 267.982 | 0 | Built-ins |
| After reader exit | 140.721 | 141.777 | 267.979 | 1 | Built-ins |
| After selection | 400.392 | 468.491 | 268.322 | 1 | Private |

The interrupted read returned zero bytes at 122.766 ms. Close returned
zero at 123.359 ms and task 82 reached termination without a second
open. In the other two trials the read returned 722 bytes and the task
finished at 122.579 ms. Each trace contained one active-pointer store.
The three stock controls removed the card at 122.721, 140.721 and
400.392 ms. All six boots passed the five-second startup checks, with
283 frame wakes, no refused accesses and the file intact. These trials
do not test physical card detection or reinsertion.

The linked reader checks caught 237/237 targeted mutations. The byte
after the six plain English IDs is also the first icon's `@`. The test
checks the index at the resolver's load (`0x6EA740A7`) so it detects a
seventh iteration without rejecting a legitimate icon copy.

These allocations share the [SDK reservation](issue-147-e-p3-sdk-port.md).
In this spec the overlay ends at `0x6EA6DC10`, the menu code ends at
`0x6EA7172A` and the bank starts at `0x6EA71900`. The code at
`0x6EA73800` ends at `0x6EA7426E` and the worker ends at `0x6EA74631`.
The SDK text reservation extends to `0x6EA75000`. An independently
linked SDK image cannot treat that whole interval as free. The spec
checks the linked bytes and disjoint edits, not the camera's runtime
use of the memory.

`bank-abi.test.mjs` interrupts open, read and close on slots 1, 3 and
6 with publication, unmount or counter expiry. `late-look.test.mjs`
delays only the data sectors of ART 1 and tracks CPU stores separately
from host writes. `raw-capture.test.mjs` checks the saved colour record
against the individual card sections, including wheel order and gains.

## BODY 1.T: per-image settings

The hooks edit the current parameter block. They never call a settings
setter. For each field `0x80` leaves the value already read by the guest.
The fourth row byte is padding, not file data. Only Picture Mode 100–105
indexes these rows.

- Still: `0x6E793CD4` replays the Picture Mode store, then writes sharpness
  and saturation as signed halfwords at shot offsets 14918 and 14944, and
  noise filter as one byte at 14936. Return at `0x6E793CDD`.
- Live: `0x6E89C7F0` replays the saturation store, reads Picture Mode
  (`0x9481`) before MOV substitutes Natural and uses byte offsets 76, 80
  and 81. Return at `0x6E89C7F7`.

The isolated probe checked both paths for all 256 modes and the seven
additional keep masks for each of six slots: 596 cases. The packed
replay also checks what the firmware wrote after selecting each slot.
RAW redevelopment, ART bracketing of these settings and the effect on
encoded image pixels have not been verified.

The packed 1.T persistence replay passed. After each of six custom
captures it read sharpness, saturation and noise filter through the
native getters (`0x8119`, `0x8889`, `0x9719`). All three kept their
original values. The replay committed the settings banks and restarted
with flash pages only. ART 6 remained selected but its 721-byte file
was rejected. The next capture used the stored settings and wrote
CINE 800 in the guest's JPEG. The getter and restart checks killed
20/20 targeted mutations; maximum CRAP for `looks.test.mjs` was 12.

## Emulator checks

The isolated guest checks supply only the three file services. They
exercise delayed mounting, a failed close, a missing file, short and
oversized files, bad section values, equal tone samples, neutral
defaults, translated pointers and the original wait-wrapper ABI.

```sh
python3 -I "research_notes/E-P3 SD looks/link_loader.py" build/sd.bin
E085_SD=build/sd.bin build/node/bin/node --test --test-reporter=tap emulator/e085/looks-abi.test.mjs
python3 -I "research_notes/E-P3 SD looks/test_sd.py"
```

The initial live probe used the hook on BODY 1.C. The firmware made
six open/read/close sequences. The six English Live Control frames
showed CUSTOM 1 through CUSTOM 6 with the corresponding ART icons.
The first guest-written JPEG contained CUSTOM 1. The packed replay
adds six captures, compares the label and icon pixels and checks a
fresh boot with one valid file, one missing file and four malformed
files. The emulator supplies JPEG register storage, not encoded pixels.

The first staging pass used continuous-scroll references after closing
and reopening the panel. The first selection matched. In the next five
frames the labels matched exactly, but the icon strip shifted one cell
left (changed pixels confined to rows 425–467). Inspection confirmed
the highlighted ART number matched the label each time. The replay now
uses the corresponding reopened frame for each of those five checks.

For a separate 1.S cache check, save ART 1, commit the settings and
restart from flash alone with a fresh ART1.LUT (wheel flag, 12 signed
halfwords from 25 down to 3 in steps of two). The first close completed
at 257.98 ms. No six-axis dispatch preceded it. On the first shutter
press, mode 70 passed the cache check at `0x6E76480E` twice. Both passes
reached `0x6E76486D` and the stores, with no hit bypass at `0x6E764E19`.
The first completed output at `0x6E764E0B` matched all 24 file bytes.
This case needs no forced invalidation. It does not establish how an
already active preview reacts to a card that mounts late.

After correcting the reopened strip references and the reset check,
BODY 1.S and 1.T each passed seven packed replays with no skips: Fn assignments,
film EXIF, Drive selection, six custom looks and fallback on restart,
MakerNotes, nine aspects and committed IS. The fallback replay used
fresh settings on 1.S and committed flash only on 1.T. Both passed 10/10 boot
and updater checks and 77/77 live checks. Each firmware file matched
its staged card copy. Drive selection does not establish burst capture.

The first run compared the reset copy after startup, when the loader
had already changed its filename and started flag. The replay now
checks all 79,500 bytes immediately after the flash read and checks the
two permitted changes separately on an empty card. The reset check
rejected 19/19 mutations, settings publication 10/10 and persistence
20/20. With matching source maps, `checkE085Art` scored 21.86 CRAP,
`bootAspects` 19.94 and `filmBody` 13. No checked function exceeded 30.

## Sequential replay added after the original staging run

The stricter gate on `board/202` at `6415e5f` failed on packed 1.T.
The nine descriptions, ten Drive choices and six LUT1 captures with
restart passed. The sequential run reported 7, 4, 7, 6 and 4 matching
files for ART 1–5. ART 6 reached the release packet but sent only one
`0x1B`/`0x1C` pair. Stock sent two for the same key sequence. The
assertion stopped the replay before it checked the last files. The
original staging result below predates this check. Keep 1.T off camera.

The same 850 ms assertion also failed on 1.S, before the per-image
settings hooks were added. A separate ART 5 → 6 trace on stock and
1.T checked the eight files before the assertion. Both saved four
per slot, kept the earlier files intact and ended at GUI 2/3, TAKE_MAIN
idle and dispatcher `0x5100`. The first ART 6 pause began at 492.194 ms
on stock and 525.552 ms on 1.T. This put the release of HALF on opposite
sides of the firmware's end-of-burst decision.

| ART 6 HALF up | Stock 1.6 | 1.T |
|---|---|---|
| 770 ms | Quick release, one pair | Quick release, one pair |
| 850 ms | HALF at 843.228 ms, two pairs | Quick release at 850.139 ms, one pair |
| 1,050 ms | HALF, two pairs | HALF, two pairs |

The full contact was down from 400 to 700 ms throughout. Each run used
a fresh card and the same ART 5 lead-in. Both paths reached review
start, view, timeout and standby. At 850 ms the view-to-timeout intervals
were 5,009.486 ms on stock and 5,042.818 ms on 1.T. Quick release kept
live view paused through review. This explains the different command
count, not the source of the initial 33 ms shift or camera behaviour.

The expanded replay at `58dedd3` passed on stock and the same packed
1.S, 1.T and 1.M files. Each run checked ten bursts and 48 files
(7, 4, 7, 6, 4, 4, 4, 4, 4, 4). All four issued two ART 6 pause/resume
pairs at 1,050 ms and one at 770 ms. At 850 ms stock issued two pairs
and all three modified images issued one. The test samples HALF before
the guest branches and requires the corresponding event sequence, reply
order, five-second review and return to shooting. Each TAP report had
one named pass, no failures, cancellations, skips or TODOs. This reran
the sequential check only.

```sh
E085_LV_INTEGRATION=1 build/node/bin/node --test --test-reporter=tap --test-name-pattern='^E085: sequential capture saves each exposure in the six film slots$' emulator/e085/session.test.mjs
E085_EXIF_IMAGE=build/e-p3-v27-sd/OLY_E_085_1600_0000_0000.BIN build/node/bin/node --test --test-reporter=tap --test-name-pattern='^E085: sequential capture saves each exposure in the six film slots$' emulator/e085/session.test.mjs
E085_EXIF_IMAGE=build/e-p3-v27-params/OLY_E_085_1600_0000_0000.BIN build/node/bin/node --test --test-reporter=tap --test-name-pattern='^E085: sequential capture saves each exposure in the six film slots$' emulator/e085/session.test.mjs
```

## Builds: reproduce and rebuild

| Build | Spec | Firmware SHA-256 | State |
|---|---|---|---|
| BODY 1.S | `builds/e-p3-v27-sd.json` | `33ef38af92dc0bb202e8b2088febfce31378fa335d6fa6a7959312f26430e32d` | built, not pinned; original gate and expanded sequential replay passed |
| BODY 1.T | `builds/e-p3-v27-params.json` | `f3496acaa3814f69d5b7cc1f37c7035e5c590fee4f6d150c35b5b0255e0c4252` | built, not pinned; original gate and expanded sequential replay passed |
| Combined BODY 2.7 | `builds/e-p3-v27.json` | `15818364612284a2136d85222a24190acfde8838e0779fabbe89f1c5042c2790` | built, pinned; isolated reader, [combined staging passed](issue-175-e-p3-emulator-parity.md#cold-boot-comparison-2026-12-28), held for the last [grouped trial](../releases/e-p3-v2.7-test.md) |

For 2.7 use the [combined toolchain, base and checks](issue-201-e-p3-min-shutter.md#builds-reproduce-and-rebuild).
The builder checks the original table loads and verifies the linked bank,
task 82 worker and overlay before applying the redirects.

```sh
python3 -I tools/fetch.py e-p3
python3 -I "research_notes/E-P3 live view/build_v27.py" builds/e-p3-v27.json
python3 -I tools/make.py builds/e-p3-v27.json
```

For the earlier builds, from the repository root with om-emu and `build/node/bin/node`:

```sh
python3 -I tools/fetch.py e-p3
python3 -I tools/make.py builds/e-p3-v27-sd.json
python3 -I tools/make.py builds/e-p3-v27-params.json
```

Regenerate with MN10300 GCC and binutils in `build/toolchain`. The
builder checks the stock E085 digest, the BODY 1.V spec digest, linked
loader, original wait entry, blank space, operation overlaps and
repacked image. The 512-operation spec has SHA-256
`b7d854598569feb877bb0be62eb4a3c0b792a5aaf94eae5946b2e14c0e0104f6`.
With `--settings` it also checks both original parameter stores, linked
hooks and space for the rows. The 516-operation spec has SHA-256
`792963e738c52ea80b729c3b20dbeec86806348e449989b518dc98f1447dfd8e`.

```sh
python3 -I "research_notes/E-P3 SD looks/build_sd.py" build/rebuild-sd.json
cmp build/rebuild-sd.json builds/e-p3-v27-sd.json
python3 -I "research_notes/E-P3 SD looks/build_sd.py" --settings build/rebuild-params.json
cmp build/rebuild-params.json builds/e-p3-v27-params.json
```

## Camera evidence needed

After the extended reset copy is verified, check startup on slow and
fast cards, boot with no card, and restart with a different set of
files. In English, confirm each name in Live Control and Picture Mode,
review the six saved photographs and inspect their EXIF. Compare
vignettes on a flat field, including ART 2 and 5. Check the original
files on the card and confirm that removing them restores the defaults.
