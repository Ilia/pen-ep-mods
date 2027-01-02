# E-P3: SD looks for all ten ART slots

[Extend SD looks to all ten ART slots](https://github.com/Ilia/pen-ep-mods/issues/211)
uses the [existing LUT1 format](issue-202-e-p3-sd-looks.md#e085-16-implementation).
The file name selects the slot, from `LOOKS/ART1.LUT` to `LOOKS/ART10.LUT`.
Power off before changing the files. The controls-only BODY 1.H does
not read these files.

## Slot selection

The first six slots retain their existing tables and optional colour
sections. For the last four slots, the reader applies luminance, optional
vignette, sharpness, saturation, noise filter and name. It validates the
wheel, matrix and white balance sections but leaves those native colour
stages alone. A LUT does not remove the camera's ART processing.

| File | Built-in choice | Recorded mode | Still/live codes | Plain/icon IDs | RAW effect, strength |
|---|---|---:|---|---|---|
| ART7.LUT | Diorama | 106 | 86/88 | 61/603 | 9, 2304 |
| ART8.LUT | Portra 400 | 107 | 85/87 | 60/582 | 10, 1280 |
| ART9.LUT | Gentle Sepia | 108 | 91/93 | 63/650 | 14, 2304 |
| ART10.LUT | Dramatic Tone | 109 | 96/97 | 62/583 | 20, 2304 |

The E085 switch at `0x6E967F6C` leads to five extra table loads. Three
serve only the first three pairs above. Dramatic Tone chooses between
`0x6E946064` and `0x6E945E64`. Other modes use the same data, so the
reader changes both Dramatic Tone pointers only in its private directory.
A missing or invalid file preserves both original choices.

The English resolver checks both original pointers before returning
either replacement. The output hook uses the recorded mode and, for
RAW, the full effect and strength. It changes only the stock 32-byte
description in the output. A name omitted from a valid file keeps
Portra 400 in ART8 and the stock description in ART7, ART9 and ART10.

## Memory and startup

Task 82 tries each file once. Its private rows stay invisible until MOV
selects a directory at the first through-start. A missed deadline or
lost mount discards the attempt. A late completion cannot switch the
active directory. The ready mask for all ten files is `0x3FF`.

| Address | Purpose |
|---|---|
| `0xAEA71A00`, `0xAEA71B00`, `0xAEA71C00` | Initial, private and final fallback directories, 32 pointers each |
| `0x6EA71C80` | Ten default vignette pointers. The six original pointers abut the gain data. |
| `0x6EA71CA8` | Ten RAW effect pairs. The eight original pairs abut the description guard. |
| `0xAEA73200`, `0xAEA73300`, `0xAEA73340`, `0xAEA73400` | Private names, vignette pointers, settings and English labels |
| `0xAEA76200` | Four additional 736-byte rows, ending before the MOV return |
| `0x6EA78A28` | Four additional default settings rows, all bytes `0x80` (keep) |

## Builds: reproduce and rebuild

| Spec | Firmware SHA-256 | State |
|---|---|---|
| `builds/e-p3-v27-ten-retest.json` | `e18ed4b3e71f4a2f5c56c19ee15aebcf347623a82182d95b5ffe4e7f182ef576` | Built and staged locally for [camera retest](../releases/e-p3-v2.7-test.md#retest-e18ed4b3). Emulator passed. |
| `builds/e-p3-v27-ten-scan.json` | `a9c09a3355ba18ce641e05c7f85cbdb6ac2cb988972f60557dd2f1a760c972ea` | On camera. Emulator passed. [Camera retest](#combined-camera-retest) failed: ART10 still says Dramatic Tone and Movie still lags after a repeat flash. |
| `builds/e-p3-v27-ten-movie.json` | `f0931799c6a8b9988e679347a96f236d61711cff0f58a2b169882759594724aa` | Built and emulator checked. Superseded by the slow-scan trial before camera testing (`dbfec54`). |
| `builds/e-p3-v27-ten-mount.json` | `a3c038a5423c2d66fe930fdfc62c2c9ee58030c90ba149bef1c7b0b1aed59c64` | Built and emulator checked. Superseded before camera testing (`dbfec54`): misses ART10 on a slow scan and retains the Movie delay. |
| `builds/e-p3-v27-ten-native.json` | `10f901fb9b2edca8d1f2b6241813828c6c08a90494fab751891d4c088692972b` | Previous camera trial. Display checks passed without `LOOKS`. ART10-only trial failed. Movie standby slow on TRI-X 400, framing unexpected. Min shutter untested. |
| `builds/e-p3-v27-ten-native.json` at `b9d46e0` | `9f615516c8f720e74eac2f66eb1eafc786cbac49ef155b4230b3763bcf289f0f` | Superseded on-camera trial without `LOOKS`. Both labels absent despite both switches being on. |
| `builds/e-p3-v27-ten-native.json` at `c3c846c` | `e8cd7464036b393ec98955e6a94c0114cb7cd8ad5f21881c66827fecaa7827d3` | Superseded. Failed the post-shot and controlled 21:9 checks. |
| `builds/e-p3-v27-ten-native.json` at `3d85524` | `cdeb06eb79930c5d50f46834a751115594af7be117a0297db1b9627a1945c5c1` | Superseded. Rejected by the M-mode timing check. |
| `builds/e-p3-v27-ten-position.json` | `42ff492d3be0972fc2f0197577e4c8514d05f18df945f0d035b89ce0e8cd3683` | Camera stable. Focus meter, peaking alignment and Face Priority passed. Film name blinks at 21:9 and both labels remain after the shooting icons fade. SD looks pending. |
| `builds/e-p3-v27-ten-count.json` | `7d67e18a563ea34c76b31ba8ac91b9e1862cf8886ff085699b1bc4a8b1dbdec8` | Earlier camera trial without LOOKS: ART instability and displaced peaking after aspect changes. |
| `builds/e-p3-v27-ten.json` | `60adc1fca9e1afd7a30f9878a135e52b275365c2108cdb55d73353b547790ad0` | Emulator passed. Superseded (`89776df`), 1.H controls. |

### First live-view request and both Movie paths

The two new packed-image tests failed on the camera trial `a9c09a33`.
On the returned SDXC layout with +0.925 ms per read, seven opens ran
before the reader gave up. Switching from A with ART10 to Movie gave
five display changes in two seconds, with a 483.81 ms gap. With IS OFF,
Natural and inherited TRI-X 400 each gave 120 changes. Explicit ART1–4
gave five or six. ART1, 3 and 4 used the second timer caller
(`0x6E89D28F`); the other seven used `0x6E89D1CF`. The earlier ART5
guard missed the second caller and nine effects.

The new timer hook at `0x6E8A18B9` checks both return addresses, GUI
2/15, recording byte zero and effect 78–83, 87, 88, 93 or 97. It
returns zero before the secondary table can force 470 ms. Otherwise
it replays the displaced instructions and uses the original tables,
including the original effect 83 pointer. This changes standby only.

On `e18ed4b3` the inherited ART10 comparison went from five to 120
display buffer changes over two seconds. Explicit Movie ART1–10 gave
120, 120, 120, 120, 119, 120, 120, 120, 120 and 119. The longest
observed gap was 16.97 ms or less. The seven effects using the job
path retained the selected effect and returned success with zero
timer delay. This measures the guest display path, not camera fps.
The isolated timer replay compared 3,348 calls with a copy using the
native prologue: both Movie paths and a control caller, six GUI and
recording combinations, three qualities, two secondary settings and
effects 68–98. All recording and unrelated cases matched.

The sender at `0x6E78998A` can yield up to 16 times for five ticks
before queuing the first through-start. It stops when task 82 signals
completion at `0xAEA7190C`, even for an empty directory. The worker
keeps its initial 90 ticks and now allows 30 ten-tick mount retries
and 240,000 counter ticks for collection. MOV never waits or opens
files. The first through-start still selects the entire bank once.
Delays are requested ticks, not a bound on the hardware scheduler.

All six boots with the updater and 140 placeholder photos reached
shooting. ART10 alone gave `0x200`, all ten files gave `0x3FF` and
every boot reported `224`. The timings below are simulated milliseconds
from reset. Each pair shows final close / first through-start.

| Added read delay | ART10 alone | All ten |
|---|---:|---:|
| 0.925 ms per read | 274.79 / 274.89 | 308.76 / 311.81 |
| 185 ms on first read | 282.32 / 284.81 | 276.82 / 280.81 |
| 205 ms on first read | 299.11 / 299.81 | 300.90 / 306.29 |

**Trial diagnostic.** Highlight Film name in Custom Menu D and press
INFO. The three digits in the help text are independent observations.
They do not control selection or write to the card.

| Digit | Meaning |
|---|---|
| First | 0: sender not observed; 1: wait expired or delay failed; 2: sender saw the reader finish |
| Second | 0: no ART10 open result; 1: open returned no stream; 2: opened |
| Third | 0: worker exit not observed; 1: no collection attempt; 2: attempted, no ready mask; 3: other slots ready; 4: ART10 ready |

`224` means the reader finished and included ART10. Check the picker
and saved files too: a ready mask alone cannot prove publication.
`212` is expected on a mounted card without looks. An open failure
does not distinguish a missing file from a file-service error.
I inspected the English 720×480 LCD composite with ART10 alone.
Custom D, row 25 showed the complete help text `Show film name. SD 224`.

The isolated reader replay passed 55 look routes, 63 interrupted
reads and all 30 mount retries. The sender replay covered immediate
completion, every delay count up to the limit, failed delay and
an already published directory. Late ART1 and ART10 payloads closed
without replacing the built-ins. The guest tests caught 79/79 targeted
instruction mutations with no survivors. Instruction coverage and
CRAP were 29/29 and 5 for the sender, 13/13 and 4 for the open result,
29/29 and 11 for the timer and 59/59 and 14 for the worker.

Rebuild with the pinned scan spec, stock E085 1.6 and the MN10300
toolchain in `build/toolchain/bin`. The builder links `bank.S` with
`bank.ld` and `ten_retest.S`, verifies the parent digest, stock sites
and free ranges, checks for overlaps and verifies the packed image
and its SHA-256. The decoded MAIN pin is
`43fc6ae58ebd3eb12f2ccd2428d780e83330fda68df5d4ed5cd3d8ac254a4f60`.
The spec SHA-256 is
`722ba8a16e92da5be437b8b6eb92c75e10f0661299874a7145e08330feeeac6f`.
Restoring the sender and timer sites, old ART5 pointer and guard,
completion flag, open hook, counter, linked hooks, worker and Film
name help reproduced the entire previous MAIN. The other three
decoded blocks already matched.

Virtual installation `a9c09a33` → `e18ed4b3` and rollback to
`a9c09a33` both reported `BURE_FUZAI` and `TYPE_FIRMUP_WRITE_OK`.
All four flash blocks matched the target in each direction. The
no-card boot matched the verified IS-off schedule, with zero
stabiliser transactions against seven on stock.

The first staging attempt stopped at `E085 menu code or tables`.
The new help entry changes the menu digest from `f08fee66` to
`dd516de4`. The gate now requires that full digest and both new
branches for the status reader. The updater bytes did not change.

The next run passed the help LCD and slow-card cases but stopped at
the M-mode Fn opening. The final HALF release and all 40 samples
followed the existing early-blink pattern, not the +1.75 ms pattern
of the previous image. The exact `e18ed4b3` pin now requires the
entire +3 ms stock replay, including the 14 key screens. An altered
screen or exposure at each of the 54 positions failed comparison.

The final run matched that entire stock replay, passed 54 firmware
replays, 10/10 boot and updater checks and 77/77 live-view checks.
The staged 46,596,160-byte file matched the tested repack byte for
byte. Camera confirmation is still required.

Scoped quality checks on the final selectors caught 166/166 targeted
mutations: 79 guest, 18 builder, six Python gate, 22 reader/timer/reset
test, 29 cadence/card/bank, nine menu and three M-mode selector
mutations. No survivors. The 54 trace corruptions above are separate.
Maximum measured CRAP was 14 for the worker, 17 for the Python gate
and 16.03 for the JavaScript reset-copy check. None exceeded 30.

```sh
python3 -I tools/fetch.py e-p3
../.pen-heavy-tools/heavy.sh python3 -I "research_notes/E-P3 live view/ten_retest.py" builds/e-p3-v27-ten-retest.json
../.pen-heavy-tools/heavy.sh python3 -I tools/make.py builds/e-p3-v27-ten-retest.json
```

#### Settings: first request and Movie

The camera trial `a9c09a33` and retest `e18ed4b3` matched at 46
paired checkpoints: 92 complete 616-row reports plus private getters
7040–7045. The [same still checks](#settings-bounded-mount-wait) covered
16 points without looks, 14 with all ten files and two with committed
ART10 present and removed. The remaining 14 compared 3:2 and 21:9
through Natural, explicit Movie ART5, reversal, return and flash-only
restart. Full HD used the 16:9 index and A recovered the selected
still crop on dial return. These settings tests start with blank
emulator settings (IS 1). Keep IS OFF on the camera.

An additional 16 pairs used IS OFF, English and identical sparse
SDXC layouts with the previous updater, 140 photo placeholders,
ART10 alone and +0.925 ms per read during startup. The previous
image gave mask zero and the new image gave `0x200`. All 32 complete
reports matched across builds, including all five columns, and the
six private getters stayed off. The checkpoints were A, 3:2, ART10,
inherited Movie, explicit Movie ART1–10, LEFT then RIGHT reversal
and return to A. Reversal also matched within each build.

```sh
../.pen-heavy-tools/heavy.sh env PEN_CAMERA=../firmware/camera/pen_camera.py \
  E085_SETTINGS_BASELINE=build/ten-scan-trial.bin E085_MENU_IMAGE=build/ten-retest-trial.bin \
  E085_TEN_IMAGE=build/ten-retest-trial.bin E085_TEN_BASELINE=1 \
  E085_MOVIE_SETTINGS=build/ten-retest-trial.bin build/node/bin/node \
  --test --test-concurrency=1 --test-reporter=tap \
  --test-name-pattern='Zebra settings match|all ten SD looks preserve|Movie ART5 preserves' \
  emulator/e085/custom-menu.test.mjs emulator/e085/mist-settings.test.mjs
```

### Combined camera retest

The owner saw **Dramatic Tone** instead of **CUSTOM 10** and severe
Movie lag. After a second flash from the verified `a9c09a33` card,
the owner confirmed both faults persisted. The original Movie report
was TRI-X 400 before recording. The repeat test did not establish the
programme, quality, Natural comparison or visible framing.

Before the repeat flash, uncached checks matched the updater and the
sole `LOOKS/ART10.LUT`. All 136 earlier DCIM files kept their hashes.
P1020951 and P1020952 each added a complete RAW + JPEG pair. All four
files had ART10 `(20, 2304)` at `0x052F` and the stock description
`OLYMPUS DIGITAL CAMERA`. Both JPEGs were 4032×2688. Both ORFs had
the centred crop (0, 168)–(4031, 2855) and complete strips. These files
show the name failure extends beyond the picker. They do not establish
the curve, the installed build or whether the camera restarted between
shots. The card was verified again and ejected without any edits.

In two English emulator boots of `a9c09a33`, the same ART10 file on
virtual FAT16 gave mask `0x200`, and an empty `LOOKS` gave zero.
I inspected both A-mode Live Control and the ART dial after nine DOWN
presses. Both showed CUSTOM 10 with the file and Dramatic Tone without
it. The rendered ART dial screens for slots 1–9 matched across boots.
This rules out an unconditional stock name on the simulated ART dial.
It does not explain why the camera missed the file.

I also replayed the packed `a9c09a33` with the updater, the ART10
file and 140 placeholder photo files on the sparse SDXC volume.
All seven boots reached shooting. With extra read delays of 0, 0.5,
0.75 and 0.875 ms, ART10 loaded. At 0.925 ms per read, only seven
opens ran before the deadline, leaving the built-ins active. Delaying
only the first read by 185 ms allowed four opens before live view
chose the built-ins. At 205 ms the reader never attempted an open.
These are simulated failure cases, not measurements of the card.
The existing +0.5 ms check misses all three. A longer collection
deadline alone cannot help when the reader never starts or the
live-view task has already chosen the built-ins.

**Movie entry from ART10.** On both `10f901fb` and `a9c09a33` I
selected IS OFF, English, A, 3:2 and ART10 with the single test LUT
active. Turning the dial to Movie selected programme 76 (Program Auto)
but retained Picture Mode 109 and used effect 97. In GUI 2/15 at
quality 5 it requested 470 ms and displayed five buffers over 120
wakes in two seconds. Program Auto alone does not establish Natural.
Selecting Movie ART5 explicitly gave effect 83: `a9c09a33` showed
120 changes, longest gap 16.89 ms, whereas `10f901fb` showed five.
Movie ART6–10 (effects 82, 88, 87, 93 and 97) all gave five on both
images. This reproduces a slowdown on the trial, but does not establish
which effect the owner saw.

### ART10-only card trial

The authorised first trial added only `LOOKS/ART10.LUT` (`CUSTOM 10`).
Uncached readback matched all 722 bytes, SHA-256
`45b6164e86ceb5297dd096bd4f995c17800be70e546cfc121a4c2ed568707ea1`.
The `10f901fb` updater and all 132 DCIM files retained their hashes,
including the 112 files in the earlier manifest. The card was ejected.
Local manifest: `build/e085-pre-art10-f022670a02ac7404.json`.

**Camera failure.** The owner did not see CUSTOM 10. On return, uncached
readback of the exFAT card matched the updater and the trial LUT above.
`LOOKS` contained only `ART10.LUT`, with flags `0x38` and the name
`CUSTOM 10` at byte 706. All 132 earlier files retained their hashes.

P1020949 and P1020950 each saved a 4032×2688 JPEG and a complete ORF
with a centred 3:2 crop (0, 168)–(4031, 2855). All four Olympus
CameraSettings entries `0x052F` start with (20, 2304), confirming ART10.
All four TIFF ImageDescription fields say `OLYMPUS DIGITAL CAMERA`.
The name also failed outside the display path. These files cannot tell
us when the reader ran, or whether it applied the tone curve.

**Late mount reproduction.** On a virtual FAT16 card, delaying just
the first sector completion by 60 ms let the firmware mount at 112.25 ms,
read ART10 and select mask `0x200`. With an 80 ms delay, task 82 exited
at 121.81 ms, before the card mounted at 132.27 ms. It opened no files.
MOV selected the built-ins at 268.85 ms. Both boots passed startup.
This reproduces a missed load, not the timing of the physical SDXC card.

The expected settings difference from `10f901fb` is zero, with and
without SD files, including cancellation, reversal and restart.
Only the active look should change when the card mounts late but its
files can still be read before MOV chooses the bank.

With the 80 ms delay, `10f901fb` selected the built-ins on both boots
and `a3c038a5` selected ART10 (`0x200`) on both. The four paired checks
were Natural in A, ART10, LEFT then RIGHT and OK, and a flash-only
restart in A. Both images reported Picture Mode 2, 109, 109 and 2.
All eight reports had 616 settings. The guest formatter at `0x6E8568E5`
made no card writes. `pen_camera.py snapshot e-p3` and `check` found no
differences between images or across reversal. Getters 7040–7045 all
returned zero. These were virtual boots, not hardware power cycles.

The new check `E085_MOUNT_IMAGE` in `emulator/e085/late-look.test.mjs`
reconstructs the 722 bytes and checks their hash. It failed on `10f901fb`
with `ART10 missed after late mount`. The card task sets the mount word;
the test delays only the reply to the first sector read.
Both the FAT16 and populated exFAT cases failed on the installed image
and passed on `a3c038a5`. A mutation that delayed the wrong sector
initially survived. Checking the card's read count at injection caught
it on both filesystems. All 14 targeted mutations were caught. V8
coverage of the two late-mount paths gave `lateMount` CRAP 22.21
and its reply handler 5. The scan paths were measured separately.

**SDXC replay.** An initial SDXC model omitted SD_SPEC3. E085 rejected
the card with `0x140D` before reading the volume. With that bit supplied,
both images mounted a 96 MiB exFAT partition with 4 KiB clusters. At
+80 ms only `a3c038a5` opened the file, closing it at 155.83 ms.

`E085_SDXC_IMAGE` repeats the check on a sparse exFAT volume matching
the returned volume's length (127,764,398,080 bytes) and 128 KiB clusters.
It uses 66 placeholder JPG/ORF pairs, not the owner's photos or actual
allocation. The guest owns mounting, scanning and all file operations.
The independent volume reader checks both boot regions, allocation,
photo count and the exact ART10 file. PercentInUse starts at `0xFF`
(unknown), the value the guest writes to the primary boot region.

| Added latency | Installed `10f901fb` | SD trial `a3c038a5` |
|---|---|---|
| None | ART10 closed at 123.31 ms | Same |
| First sector +80 ms | Task exited at 121.81 ms, mount at 135.07 ms, no opens | Mount 135.08 ms, first open 154.79 ms, close 156.23 ms, mask `0x200` before live view at 268.69 ms |
| Every read +0.25 ms | ART10 closed at 200.76 ms | Same |
| Every read +0.375 ms | ART10 closed at 212.76 ms | Same |
| Every read +0.5 ms | Only eight opens before the collector abandoned the attempt | Same |
| Every read +1 ms | First open still pending at publication, built-ins selected | Same |

At +1 ms the native live-start assertion failed even after eight
seconds. Stock, installed and trial firmware all started the stream
and had 463 wakes, but stayed in GUI 1/5 instead of reaching shooting.
At +0.5 ms all three reached shooting. This second missed load occurs
during the directory scan after a timely mount. Neither delay measures
the physical card. A late file cannot replace a bank already in use.

**Matching the saved files.** With +0.5 ms per read during startup
only, the installed `10f901fb` chose mask zero on the populated SDXC
fixture. Selecting 3:2 and ART10 gave no CUSTOM 10 label. Both
`P1010949.ORF` and `P1010949.JPG` retained the stock description
despite MakerNote effect 20 and strength 2304. The 4032×2688 JPEG,
centred RAW crop, allocation and original LUT checked out. This
reproduces the observed symptoms through the guest file writer. The
virtual encoder supplies lengths and interrupts, not sensor pixels.

### Directory scan budget

In an in-memory timing experiment on `f0931799`, changing the single
comparison operand at `0x6EA73C0B` from 99,999 to 139,999 allowed
collection for another 40,000 counter ticks. Task 82 checks elapsed
time between file operations. This cannot interrupt a blocked call.
MOV still decides once at through-start without waiting.

| Extra delay per read | Budget | ART10 alone | Ten files |
|---|---:|---|---|
| 0.5 ms | 100,000 | Eight opens, no load | Four closes, no load |
| 0.5 ms | 140,000 | Closed 229.76 ms, mask `0x200` | Last close 252.76 ms, mask `0x3FF` |
| 0.625 ms | 140,000 | Closed 232.76 ms, mask `0x200` | Last close 257.79 ms, mask `0x3FF` |
| 0.75 ms | 140,000 | Closed 242.76 ms, mask `0x200` | Ninth close 269.70 ms, mask zero |

All eight boots reached shooting and passed allocation checks. At
+0.75 ms with ten files the reader discarded the whole attempt before
through-start at 269.95 ms. There was no partial set of nine looks.
`E085_SCAN_IMAGE` exercises both layouts at +0.5 ms and checks the
ART10-only label and RAW + JPEG output after restoring normal timing.
On `10f901fb` this test failed with `ART10 missed after native scan`:
ATTEMPT was 1 but READY was 0. In contrast, ATTEMPT was 0 in the
late-mount failure. Both left the built-ins active.

The packed `a9c09a33` passed the late FAT16 and SDXC mounts and the
slow SDXC scan with ART10 alone and all ten files. The ART10-only
replay checked CUSTOM 10 on the LCD and in both saved descriptions,
effect 20, strength 2304, the centred 3:2 RAW crop, the 4032×2688
JPEG, the LUT bytes and exFAT allocation. MAIN SHA-256:
`335cdd5e7dd6e79449652fe9bde8cb6cec1af1625c07cdf0e1c7e05e4fa5f79f`.
Restoring the old counter operand reproduced the entire decoded MAIN
of `f0931799`. All other decoded blocks matched without edits.

The virtual updater installed `a9c09a33` from the installed `10f901fb`
and restored `10f901fb` from `a9c09a33`. Both runs reported `BURE_FUZAI`
and `TYPE_FIRMUP_WRITE_OK`. All four flash blocks were identical to
the requested image in both directions.

**Authorised transfer.** Replaced the `10f901fb` updater on the
verified E-P3 card with `a9c09a33` using `cp -X` and a checked
temporary file. Uncached readback matched the full pin. The only
look remained `LOOKS/ART10.LUT` with its original 722 bytes.
All 136 DCIM hashes matched before and after the transfer (local
manifest `build/e085-pre-27-a9c09a33-c3cab996547071a1.json`).
No `._*` files remained. After macOS declined the first eject request,
a fresh uncached read confirmed the updater, CUSTOM 10 and all 136
DCIM hashes. The card ejected successfully. See the
[combined camera retest](#combined-camera-retest) for the results.

Use the [Movie builder](#combined-standby-trial) with the same stock,
toolchain and pinned mount spec. `--scan` also checks the reader offset,
comparison and branch bytes before replacing the counter operand.

```sh
python3 -I tools/fetch.py e-p3
python3 -I "research_notes/E-P3 live view/ten_movie.py" --scan builds/e-p3-v27-ten-scan.json
../.pen-heavy-tools/heavy.sh python3 -I tools/make.py builds/e-p3-v27-ten-scan.json
```

### Bounded mount wait

`a3c038a5` changes only operation 656 of 678. The first 90 ticks and
the mounted path are unchanged. If the mount word is still zero, task
82 yields for up to twelve ten-tick intervals. After a late mount it
yields for another ten ticks for native scanning and checks again.
An error, a lost mount or a bank already chosen by MOV prevents loading.
MOV never waits for task 82. The original collector and all consumers
are unchanged. Decoded MAIN SHA-256:
`f8c9b35bfa06afa06e9e5a6cd95b7bfd95af62e8bccafaf59507913ef92289db`.

The delayed-mount replay passed on `a3c038a5`, including the name
and both Dramatic Tone curve pointers. With the first FAT16 read
delayed 80 ms, Natural kept its stock RAW description on both images.
The ART10 RAW and JPEG both said `CUSTOM 10` on `a3c038a5` and
`OLYMPUS DIGITAL CAMERA` on `10f901fb`. Both pairs retained the
ART10 MakerNote values. The packed worker check covers
all twelve possible wake intervals, no card, delay errors, removal and
publication during the wait. All 55 look routes, 63 interruptions and
both delayed payload controls passed. The worker executed all 43
instructions (CRAP 11) and the checks caught 26/26 guest mutations.
The full `tools/make.py` run passed 10/10 boot and updater checks and
77/77 live-view checks. Its local `card/DCOLYMP/E0859999.BIN` matched
the tested `build/ten-mount-trial.bin` byte for byte. A separate
virtual install from `10f901fb` to `a3c038a5` and back gave
`BURE_FUZAI`, `TYPE_FIRMUP_WRITE_OK` and exact flash contents in both
directions. This intermediate build still misses ART10 during a slow
scan and retains the Movie delay.

Use stock E085 1.6, the pinned `builds/e-p3-v27-ten-native.json` and
the MN10300 tools under `build/toolchain/bin`. The builder links just the
worker in `research_notes/E-P3 SD looks/bank.S` with `WAIT_MOUNT`.
It checks the parent, linked bytes, stock gap, overlap, repack and pin.

```sh
python3 -I tools/fetch.py e-p3
python3 -I "research_notes/E-P3 live view/ten_mount.py" builds/e-p3-v27-ten-mount.json
../.pen-heavy-tools/heavy.sh python3 -I tools/make.py builds/e-p3-v27-ten-mount.json
../.pen-heavy-tools/heavy.sh env E085_MOUNT_IMAGE=build/ten-mount-trial.bin \
  E085_SDXC_IMAGE=build/ten-mount-trial.bin build/node/bin/node \
  --test --test-concurrency=1 --test-reporter=tap emulator/e085/late-look.test.mjs
```

#### Settings: bounded mount wait

The installed reference `build/ramlcd.bin` is `10f901fb`. The local
repack `build/ten-mount-trial.bin` is `a3c038a5`. Run the reports
separately from the timing checks. The formatter changes the timing.

```sh
../.pen-heavy-tools/heavy.sh env PEN_CAMERA=../firmware/camera/pen_camera.py \
  E085_SETTINGS_BASELINE=build/ramlcd.bin E085_MENU_IMAGE=build/ten-mount-trial.bin \
  E085_TEN_IMAGE=build/ten-mount-trial.bin E085_TEN_BASELINE=1 \
  build/node/bin/node --test --test-concurrency=1 --test-reporter=tap \
  --test-name-pattern='Zebra settings match|all ten SD looks preserve' \
  emulator/e085/custom-menu.test.mjs emulator/e085/mist-settings.test.mjs
```

Both replays passed. Without `LOOKS`, 16 paired checkpoints covered
the six aid getters, MENU cancellation, committed values and restart.
With ten files, 14 paired checkpoints covered Natural, an idle repeat,
ART1–10, reversal and restart from flash without the RAM save. All
60 reports had 616 rows. `pen_camera.py check` found no differences
between builds, including unrelated settings. Within each build it
checked the reviewed setup changes (410, 413, 580, 1012), Picture Mode
(169), cursor rows (383, 426), variant (512), Diorama (153) and the
English language reset (1012). Reversal and cancellation each had
zero unexpected changes. The six private rows are outside the report.

For the additional fallback check, leave the dial at its boot position.
Changing from A to the default dial position on restart had restored
Natural, so that run could not test a saved ART10 selection. Select
ART10, take a shot, boot with the saved RAM banks to commit them, then
boot twice from identical flash only. Remove just ART10 from the second
virtual card. Both `10f901fb` and `a3c038a5` retained Picture Mode 109,
aspect 1 and the emulator default IS 1. Across four full reports no
setting changed in any column. The mask dropped from `0x3FF` to `0x1FF`
and the two curve pointers reverted to `0x6E946064` and `0x6E945E64`.
Keep IS OFF for camera checks.

### Movie standby on TRI-X 400

On `10f901fb` without `LOOKS`, the owner reported a large drop in
preview frame rate before recording and unexpected Movie framing on
TRI-X 400. The exact aspect, Movie quality, measured rate and behaviour
on Natural are unknown. The owner confirmed the other tested items in
the [grouped checks](../releases/e-p3-v2.7-test.md#grouped-camera-trials)
worked. Min shutter remains untested. The SD results are recorded above.
The prior ART cadence checks exercised A mode. A Movie standby check
must establish the selected Movie effect and displayed geometry before
counting updates. An encoder stall after starting a recording is a
separate observation.

The first dial replay selected ART5 in A, then used group 5 bit 1.
The emulator called this Movie, but the captured LCD showed **iAUTO**
and OK opened Live Guide. On both stock 1.6 and `10f901fb`, Picture
Mode changed from 104 to 7 and returned to 104 in A. Discard this
sample as Movie evidence. Both images logged `0x25000B06` at
`0x6E78B4E4` on this path. This is the empty queue path in the routine
at `0x6E78B4B1`. In A, over two seconds, stock completed 30 effect
jobs with a 50 ms timer and `10f901fb` completed 120 with a zero
timer. These counts do not establish the Movie preview rate.

The LCD replay on `10f901fb` confirmed group 5 bit 4 opens the Movie
screen (GUI 2/15, setting 36 = 76, movie camera symbol, Full HD).
OK then UP showed Program Auto followed by A, S, M and the ART slots.
Bits 2 and 3 opened the ART and Scene pickers. `dialSample` now maps
Movie to bit 4 and iAUTO to bit 1.

From a fresh Movie session, OK, UP, eight RIGHTs and OK selected
Picture Mode 104, programme 83 and MOV effect 83. On stock 1.6,
`10f901fb` and `a3c038a5`, the timer requested 470 ms. In two seconds
MOV woke 120 times but the display buffer changed only five times.
Natural showed 119–120 updates both before and after ART5. The
`E085_MOVIE_IMAGE` replay in `emulator/e085/movie-standby.test.mjs`
failed with `Movie standby frame loss` on `10f901fb` (483.88 ms
longest gap). These are simulated buffer changes, not measured LCD fps.

On Natural, the still aspect setting and its stored value survived entering Movie
and returning to A at 3:2 and 21:9 on both modified images. Stock also
preserved 3:2. The display register box stayed 640×480 in all three
modes and cannot prove the crop. The live-view index routine at
`0x6E89F620` selects index 2 (16:9) for Movie qualities 3 and 5, and
index 0 (4:3) for 4, before consulting the still setting. Full HD
ART5 returned 2. The physical framing still needs checking.

#### Settings contract for Movie and the directory scan

Compare against the installed `10f901fb`, from the same blank emulator
settings and with identical inputs. Expect **no differences** between
the two reports at any checkpoint, including the bank columns. On a
slow scan only the active look, its output and the ready mask should
change. Repeat the no-file MENU cancellation, all ten selections,
reversal, restart and committed ART10 removal checks above.

Confirm 21:9 (8) and 3:2 (2) in A through Live Control. Expect
programme 4 and Picture Mode 2, then Movie programme 76 with Natural
(2), 83 with ART5 (104), 83 after RIGHT then LEFT and OK, and 76
after returning to Natural. The stored still aspect should survive
every change, including the return to A. Full HD (quality 5) should
select preview index 2 in both Movie programmes. A should return to
index 7 or 1 respectively. Restart from the original flash pages
without importing RAM should give the default aspect (1). This last
step does not simulate a physical power-off save. IS should remain
at the emulator default of 1 and the six private aid getters at zero.

Before staging, run the paired checks on the verified local repack:

```sh
../.pen-heavy-tools/heavy.sh env PEN_CAMERA=../firmware/camera/pen_camera.py \
  E085_SETTINGS_BASELINE=build/ramlcd.bin E085_MENU_IMAGE=build/ten-scan-trial.bin \
  E085_TEN_IMAGE=build/ten-scan-trial.bin E085_TEN_BASELINE=1 \
  E085_MOVIE_SETTINGS=build/ten-scan-trial.bin \
  build/node/bin/node --test --test-concurrency=1 --test-reporter=tap \
  --test-name-pattern='Zebra settings match|all ten SD looks preserve|Movie ART5 preserves' \
  emulator/e085/custom-menu.test.mjs emulator/e085/mist-settings.test.mjs
```

All three checks passed on `a9c09a33` before staging. There were
46 paired checkpoints (92 complete 616-row reports): 16 without
`LOOKS`, 14 with ten files, two with a committed ART10 selection and
14 in the two Movie sequences. All five columns matched `10f901fb`
at every checkpoint. The expected menu transitions, MENU cancellation,
reversal, fallback and restart checks passed. The six private getters
were checked outside the reports. Full HD selected index 2 for both
Natural and TRI-X 400. The previous 3:2 or 21:9 crop returned in A.

Four more pairs used the populated SDXC fixture with ART10 alone
and +0.5 ms per read during startup. The first run assumed the
installed image would miss the load again after restarting from
flash. It did not. Tracing the second boot showed the first open
finished earlier. ART10 closed at 213.67 ms on both images, within
the original budget. On a fresh boot only `a9c09a33` loaded ART10,
closing at 229.76 ms. Its ready mask was `0x200` on both boots.
All eight full reports matched across Natural, ART10, LEFT then
RIGHT and OK, and flash-only restart. Reporting made no SD writes.
Together the two runs covered 50 paired checkpoints, 100 reports.

**Preview table check.** The first staging run stopped after 45
passing replays. The PRO-MIST replay checked the previous digest of
the full 29-entry timer table. Reconstructing the two tables from stock
and the declared edits showed that only entry 14 (effect 83) differed.
`checkPreviewTable` verifies the full 42-byte guard, substitutes the
old pointer in a private copy and checks the whole original digest.
The separate Movie replays require the new timer behaviour. The
firmware and the settings comparison inputs did not change.

The rerun passed 51 firmware replays, 10/10 boot and updater checks
and 77/77 live-view checks. The 46,596,160-byte staged updater matched
`build/ten-scan-trial.bin` byte for byte. Both PRO-MIST and the ten-slot
preview check passed in A. In Movie standby the display changed 120,
120 and 119 times in separate two-second samples on Natural,
TRI-X 400 and Natural. All 120 TRI-X 400 jobs completed, with a longest
display gap of 16.91 ms.

#### Targeted quality checks

The guest checks caught all 50 targeted mutations: 26 in the mount
worker, eight in the collection limit and 16 in the Movie timer guard.
The deadline test sets elapsed time to 139,999 ticks at the last close
and expects all ten slots. At 140,000 ticks it expects complete
fallback. It exercises each interruption at open, read and close
across seven slot positions. The tests caught changes of one tick in
either direction, including across the 30-bit counter wrap.

The builder checks caught 12 mount, 12 Movie, nine deadline and five
pin-selection mutations. The final camera-fault gate checks caught
eight mutations, and the full-bank selector caught nine. All 20 Python
gate tests passed. No survivors in these runs. The largest measured
CRAP scores here were 11 for the guest worker, 7.18 for the Movie
builder, 16 for the camera-fault gate and 7.01 (rounded up) for the
reader interruption checks. The three SDXC host checks passed,
including byte identity against the prepared files. They caught
30 fixture and 17 trial-file mutations, with no survivors.

Additional host checks caught all eight dial mapping mutations,
14 late-mount observer mutations,
eight slow-scan delay mutations, eight interruption mutations, 16
Movie observer mutations, 15 timer-control mutations, nine Movie
settings mutations, 15 fallback mutations, six M-mode reference
mutations and 12 mutations in the slow-card capture check.
`checkScanShot` had full V8 range coverage (CRAP 3).
The Movie timing and settings observers were exercised
with controlled inputs as well as the independent guest runs.

`checkPreviewTable` caught 13/13 mutations with full V8 range
coverage (CRAP 4). It also rejected separate bit flips in each
of the 116 table bytes and 42 guard bytes. Counting the final
mutation runs above gives 276/276 caught (100%), zero survivors:
50 guest, 38 builder, 17 gate and bank selector, 47 fixture and
124 observer mutations. No measured function exceeded CRAP 30.

The builder suite passed all four tests, including reconstructing
both specs from the pinned mount parent, checking the table and
guard, and verifying the exact four-byte change to operation 655.

```sh
../.pen-heavy-tools/heavy.sh python3 -I "research_notes/E-P3 live view/test_ten_movie.py"
```

#### Combined standby trial

Use the stock 1.6 archive, the MN10300 toolchain under `build/toolchain/bin`
and the pinned `builds/e-p3-v27-ten-mount.json` (spec SHA-256
`d21c14475fedd84c7c72d1ea53205cf5ef62cabe62a28666c53363466f50a659`).
The builder checks the parent, stock, assembly digest, original table
entry, free space, overlaps, repack and updater pin.

```sh
python3 -I tools/fetch.py e-p3
python3 -I "research_notes/E-P3 live view/ten_movie.py" builds/e-p3-v27-ten-movie.json
../.pen-heavy-tools/heavy.sh python3 -I tools/make.py builds/e-p3-v27-ten-movie.json
```

Decoded MAIN SHA-256:
`76a2d0caeaa893ff71734ed1712bf8810deab3121158df90331cf55709d78268`.
Compared with `a3c038a5`, only the 4-byte effect 83 table entry at
`0x6E9E370C` and the 42-byte guard at `0x6EA77700` differ. The guard
requires the MOV return address `0x6E89D1D4`, GUI 2/15 and zero at
`0x60605DE8`. Other calls use the original `0x6E8A18ED` branch.
Only standby takes the zero-delay return, bypassing the second delay
table. The image processing job still runs.

On `f0931799`, the same two-second replay saw 120 updates on Natural,
120 on ART5 and 119 back on Natural. All 120 ART5 jobs returned zero.
The longest ART5 gap was 16.91 ms. The isolated `movie-timer.test.mjs`
exercises the real timer with three quality values and both setting
values, alternate callers, neighbouring GUI states and nonzero flags.
It substitutes the setting read, so it does not establish the state
during real recording. All 11 guard instructions ran (CRAP 4). A
mutant skipped the stock quality halfword conversion. Adding an input
with nonzero upper bits caught it. Final result: 16/16 caught.

In a separate record-button diagnostic with `liveMechanism`, both
`10f901fb` and `f0931799` emitted the press and release events
`0x02001209` and `0x02011209`. Both stopped at the same
[division by zero](issue-144-e-p3-fn-film-looks.md) at `0x6E78AE99`,
before the observed GUI or flag changed. Supplying storage for the
CPU 1 window, encoder and range registers did not prevent this.
This run did not test a recording or prove when the camera leaves
the standby branch.

A further check using `boot` without `liveMechanism` stopped at the
same instruction on `10f901fb` and `a9c09a33`. The caller at
`0x6E78A709` loads a pointer from offset 28, then a halfword from
offset 256 of that record. Both runs copied zero to the stack slot
at `0x4700077C` and attempted to divide 120 by it. Neither reached
the encoder. The isolated timer checks do not rely on that input.

In a diagnostic only, supplying 30 for the missing input at
`0x6057635C` let both images process the record button. The guest
changed `0x60605DE8` from 0 to 1 while the GUI remained 2/15.
The candidate took the zero-delay branch 42 times before that
transition. After it, all 66 observed calls on each image reached
the stock effect 83 routine at `0x6E8A18ED`. Both then stopped on
CPU 1 at `0x6EB7774C` writing `0x98100444`, before encoder start.
This checks the branch transition with synthetic input. The actual
sensor value, saved clip, framing, sound and playback need a camera.

The three virtual card layouts used the [exact trial files](#files-prepared-for-the-combined-camera-trial).
The manifest and all ten file hashes matched. With the first read
delayed by 80 ms and just ART10 present, the label and both saved
descriptions were CUSTOM 10. All ten files gave the same result for
ART10. Removing ART10 cleared the label and restored both original
curve pointers and the stock descriptions. The reader selected masks
`0x200`, `0x3FF` and `0x1FF` respectively. The loaded names, parameters,
curves and flagged vignette tables matched their files. The three
RAW + JPEG pairs passed the file, MakerNote and description checks.

`f0931799` matched the installed `10f901fb` at 32 paired settings
checkpoints: 16 without `LOOKS`, 14 with ten slots and two with ART10
committed to flash (ten files versus nine). All 64 reports had 616 rows.
The six private getters, reviewed transitions, MENU cancellation,
reversal, restart and fallback checks passed. Run the [bounded mount
settings command](#settings-bounded-mount-wait) with both trial paths
set to `build/ten-movie-trial.bin`. This comparison covers still
settings. The Movie programme comparison runs separately.

The separate `E085_MOVIE_SETTINGS=build/ten-movie-trial.bin` replay
against `build/ramlcd.bin` passed 14 paired checkpoints (28 full
reports) across 21:9 and 3:2. The Movie cursor is row 426, not the
still cursor 383. With each still crop confirmed in Live Control,
Natural and ART5 both used Full HD index 2. Returning to A restored
the original preview index and still setting. Selecting the next
programme and reversing it before OK kept ART5. This is a reversal,
not MENU cancellation: MENU on the Movie row entered the menu with
the new programme already selected on the installed image. The
separate shooting-aid checks exercise actual MENU cancellation.
Virtual installation between `10f901fb` and `f0931799` passed in each
direction. Both cold starts reached stage 2 on both cores with no
refused device accesses and no stabiliser controller transactions.
The full Movie trial build passed 10/10 boot and updater checks and
77/77 live-view checks. The staged local updater matched the verified
repack byte for byte. The camera trial used `a9c09a33` because it
also covered the slow directory scan.

### Both enabled labels absent

On `10f901fb` the owner confirmed all three requested display checks:
both labels were visible and smooth on LEICA M, ORANGE & TEAL stayed
steady at 21:9 with and without the histogram, and both labels cleared
with the shooting icons after a shot and returned on half-press.
The [remaining camera checks](../releases/e-p3-v2.7-test.md#grouped-camera-trials)
use the same firmware.

The authorised E-P3 card transfer replaced `9f615516` with `10f901fb`.
Uncached readback matched the full 46,596,160-byte updater pin.
All 112 DCIM files matched the previous manifest and kept their hashes
after the transfer. The card was ejected without `LOOKS` or updater
sidecars. Local manifest: `build/e085-pre-27-10f901fb-06f4a0b9f8bf2daf.json`.

On `9f615516` the owner could see neither label, so the blink and
timeout checks could not be completed. With normal emulator readback
both appeared. Two new checks reproduce their disappearance:

* `E085_WRITE_ONLY_PALETTE` in `emulator/e085/native-labels.test.mjs`
  returns zero for CPU reads of the P8 palette only. LCD composition
  still sees the actual writes. On `9f615516` the 100% and LEICA M
  crops each had one tone, the scene alone.
* `E085_POSITION_MAIN` in `emulator/e085/overlay-abi.test.mjs` runs
  the decoded MOV and DISPLAY code with a valid stock upload record
  and stale palette registers. `9f615516` drew zero pixels for both
  ORANGE & TEAL and 100%.

This is a controlled reproduction. The physical readback is unknown.
Stock DISPLAY saves the record pointer at `(sp)` at `0x6E890479`.
When an upload is due, `0x6E89066F` copies 256 words from offset 1124
to `0x9A900400`. The new hook takes the same pointer from `(16,sp)`
after allocating its frame. It checks entries 248–253 in that record
and uses its counter shades, even on flips with no upload. It only
writes the six LCD entries. The stock record stays intact.

The expected settings difference from `42ff492d` is zero at every
paired checkpoint below, including cancellation, restart and all ten
slots. No settings should change on the 21:9 shot, timeout or wake.

Use the [full-resolution build commands](#full-resolution-battery--and-film-name)
here for `10f901fb` or at `b9d46e0` for the camera trial. The new
spec SHA-256 is `12f8a71fe380a8a1b3946057ddaf2ca380efcbfc3a2bae29a744fcc307a99dd9`.
Decoded MAIN is `afa7a5cc2d1c16d34b6cda9de08b1138bd71b80b81877cab1f125f1cb60c584e`.
Only operations 517 and 676 of 678 changed. The 3,993-byte MOV overlay
differs by one byte at `0x6EA6D7F2`, the displacement of the call to
`prepare_labels`. The DISPLAY code is 1,663 bytes. All other MAIN
bytes outside these two regions matched the camera trial.

For the isolated reproduction, `E085_POSITION_MAIN` takes decoded
block zero. `E085_WRITE_ONLY_PALETTE` takes the complete updater.
Both are mandatory in `tools/make.py` for new combined builds.

```sh
E085_POSITION_MAIN=build/ramlcd-main.bin build/node/bin/node --test \
  --test-name-pattern='E085 native OSD: both labels' emulator/e085/overlay-abi.test.mjs
E085_WRITE_ONLY_PALETTE=build/ramlcd.bin build/node/bin/node --test \
  emulator/e085/native-labels.test.mjs
```

On `10f901fb` the decoded check found 3,015 film pixels and 1,337
battery pixels on each buffer. It checked all six shades against the
stock record, changed the last source shade between flips and verified
withdrawal on timeout. An occupied final entry prevented all six writes.
The stock palette record remained byte-identical after both draws.

The complete updater passed the write-only palette test, the normal
LCD comparison, the 21:9 redraw and post-shot timeout checks. The
M-mode test matched all 14 key screens and 40 LCD and exposure
samples of the zero-delay opening to one stock run at +1.75 ms.
With five aids enabled the emulator counted 1,679 frame
changes and 4,716 commands over 28 sampled seconds. The longest gap
was 20.67 ms. `tools/make.py` passed 46 distinct firmware replays
without skips, 10/10 boot and updater checks and 77/77 live-view
checks. The staged 46,596,160-byte updater matched the settings-tested
repack byte for byte.

The virtual updater installed `10f901fb` over `9f615516` and restored
`9f615516` over `10f901fb`. Both directions reported `BURE_FUZAI`
and `TYPE_FIRMUP_WRITE_OK`. All four flash blocks matched the
destination file in each direction.

The [ten trial files](#files-prepared-for-the-combined-camera-trial)
matched their pinned manifest. On `10f901fb` the virtual reader
selected the expected curves, gains, parameters and names with ART10
alone (`0x200`), all ten files (`0x3FF`) and ART1–9 (`0x1FF`).
After each boot, with CPU palette reads forced to zero, CUSTOM 10
appeared on normal and histogram INFO, disappeared on clean INFO
and returned on normal INFO when its file was present. Without
ART10 there was no label on any of those screens.

The builder and font checks caught 28/28 targeted mutations, LCD and
integrity checks 28/28, replay selection 20/20 and timing 10/10. All
20 Python gate tests passed. One initial substitution of `record + 1124`
only changed a comment, so it could not affect execution. The corrected
mutation targets the address calculation and checks that the linked
image changes. All 58 executable guest mutations were caught. Maximum
guest CRAP was 24.02 in `publish_labels` at 96.6% instruction coverage.
`colours` had full instruction coverage and CRAP 6.

The readback simulation initially missed a debug read being logged as
a CPU access. The test now checks the access log as well as the returned
colour. Both controls passed and it caught all six mutations on rerun.
Total: 150/150 targeted mutations, no survivors. Maximum CRAP was 24.02
in firmware, 22.48 in Python and 16.13 in JavaScript, all below 30.

### ORANGE & TEAL at 21:9 and post-shot idle

On 2 January 2027 the authorised transfer replaced the `42ff492d`
updater on the E-P3 card with `9f615516`. Uncached readback matched
the full pin. All 112 DCIM files retained their hashes, including
the 90 in the previous manifest. The card was ejected without `LOOKS`
or updater sidecars. The local pre-transfer manifest is
`build/e085-pre-27-9f615516-06f4a0b9f8bf2daf.json`.

The camera report is for `42ff492d`, without custom files. The
`E085_LABEL_TRIAL` replay in `emulator/e085/actions.test.mjs` selects
ORANGE & TEAL (102) at 21:9 (8) in A, takes a photo, checks the
review replies and returns to shooting. It samples the label areas at
the end of DISPLAY, after publication, and checks normal and histogram
INFO. It checks the mode tile separately so a delay alone cannot count
as evidence of automatic icon withdrawal.

The first uninterrupted replay did not show the blink. Both builds
still showed the mode tile and shooting icons eight seconds after
returning from review. In a separate controlled replay with the 21:9
origin, a stock pixel on row 364 hid the name even though it did not
overlap a single letter. The installed build went from 935 to zero
film pixels on img3, and `e8cd7464` from 3,015 to zero on the full-size
OSD. `overlay-abi.test.mjs` checks this condition on each overlay layer.
That test supplies the interfering pixel. The exact trigger on the
physical LCD is unknown.

With a longer observation in A and M, the stock icons disappeared
about nine seconds after review. The LCD kept showing live video.
The shooting GUI stayed at 2/3, but the mode tile cleared, the
aspect item at `0x60681AAD` changed from 10 to zero and the stock
idle word at `0x6067CA54` changed from zero to one. The stock getter
at `0x6EFC1E14` reads that word. `startInfoOffSubAppModuleInfoOff`
sets it at `0x6EFC1EF5`. `startInfoOffTimerSubAppModuleInfoOff`
clears it at `0x6EFC1E96` when restarting the timer. The adjacent
word at `0x6067CA50` indicates a running timer, not hidden icons.
The aspect item alone is insufficient: on the separate default Fn
replay it cleared at sample 24 while the mode tile stayed visible.
The stock and installed LCDs matched at all eight sampled points
across that shorter fade.

The installed build failed the timeout check with 935 film pixels
and 312 battery pixels on img3. On `e8cd7464` all 4,352 label pixels
remained alongside the 38,400 border pixels. HALF restored the icons
and cleared the idle word. Both labels stayed behind again at the
next timeout.

DISPLAY now reads the idle word at publication, even if MOV has not
prepared a fresh frame. It withdraws the labels and restores the
palette while the icons are hidden. It can reuse the prepared tiles
on wake. For a single line it checks and writes only rows 377–404.
Wrapped names use rows 364–417. Each OSD buffer records whether its
previous name used two lines so that switching to one clears both
margins without erasing new stock pixels.

The replay samples 4.5 seconds across the transition. It requires
live video and the OSD to stay enabled, checks the six palette
entries against the counter while the labels are present and requires
both labels to clear on the same update. It allows six DISPLAY
updates between the stock and custom transitions. After HALF the
two ink counts must match their pre-shot values.

`9f615516` passed the timeout, HALF wake, normal INFO and histogram
checks. All three GUI layers passed the controlled obstruction test
on rows 364, 376, 377, 380, 404, 405 and 417, including both edges
of the one-line area. The test switches from a wrapped SD name to
ORANGE & TEAL on both buffers. The isolated timeout test also checks
withdrawal and palette restoration without a MOV update.

The LCD replay saw 135 DISPLAY updates in the 4.5-second timeout
window. Both custom labels cleared at index 21, three updates before
the mode tile at 24 (about 100 ms). The normal, HALF wake and
histogram crops were byte-identical for both labels. Each had seven
tones over neutral video. Both idle crops contained only the scene.

The 1,699-byte DISPLAY routine ends at `0x6EA776C2`. Only the call
displacement at `0x6EA6D7F2` changed in the 3,993-byte MOV overlay.
These two edits account for all changes to the 678 operations from
`c3c846c`. The spec SHA-256 is `7f6ab9d9c459411c405181cd1e3f5be8dbdd89d0a7cce1cedb4ef05af7f617a4`.
The decoded MAIN SHA-256 is `ddb431f354976f9118b137f12ea59d71f131f40841b8af4ac1b91c8161b20c97`.
The zero-delay M-mode run again matched the full stock +1.75 ms
trace: all 14 key screens and all 40 LCD and exposure samples.
Only the exact `9f615516` image selects that reference in this revision.

`tools/make.py` passed 44 distinct firmware replays without skips,
10/10 boot and updater checks and 77/77 live-view checks. The
all-five-aid replay recorded 1,679 frame changes and 4,714 commands
in 14 two-second windows. The longest gap was 18.29 ms. The gate
also checked 652 parameter stores, 28 whole TIFFs, 18 brackets and
72 RAW Data Edit selections. The 46,596,160-byte updater under
`build/e-p3-v27-ten-native/card/DCOLYMP/` matched the independently
packed and tested image byte for byte.

The virtual updater installed `9f615516` over `42ff492d` and then
restored `42ff492d` over `9f615516`. Both runs reported `BURE_FUZAI`
and `TYPE_FIRMUP_WRITE_OK`. All four flash blocks matched their
destination files in both directions. Both builds display BODY 2.7.

The [prepared camera files](#files-prepared-for-the-combined-camera-trial)
matched their manifest. On `9f615516` three independent virtual boots
loaded ART10 alone (`0x200`), all ten (`0x3FF`) and ART1–9 (`0x1FF`).
The guest selected the expected curves, vignette gains, settings and
names. The replay compared ART6 with the file's darkened corners
rather than the flat gain in the generic test fixture. CUSTOM 10
appeared on normal and histogram INFO, cleared on clean INFO and
returned on normal INFO. Without ART10 there was no stale label.

The linked guest checks caught 48/48 targeted changes, including
redirecting the timeout read to the adjacent timer word, moving the
one-line limits and losing the per-buffer wrap state. Maximum guest
CRAP was 24.02 in `publish_labels` (96.6% instruction coverage).
The display observer caught 26/26 changes, the replay selector 14/14
and the stock timing comparison 10/10. An earlier change from “both
absent” to “either absent” was equivalent: the subsequent frame
comparison rejected every partial withdrawal in either case. The
observer now finds the first missing name and independently checks
that the battery disappears on that same frame.

Builder and font checks caught 28/28 mutations; LCD and integrity
checks caught another 28/28. The final targeted runs caught 154/154
with no survivors. Maximum CRAP was 22.48 for Python and 16.13 for
JavaScript. No function exceeded 30. All 20 Python gate tests passed.

### Full-resolution Battery % and Film name

The owner saw jagged text on `42ff492d`. `emulator/e085/native-labels.test.mjs`
reproduced it: 100% and LEICA M each had only three tones over neutral
video. The same LCD crops now have seven, including the scene. The
[camera sheet](../releases/e-p3-v2.7-test.md#grouped-camera-trials)
covers the real LCD colours, shape and timing.

Use stock E085 1.6, the MN10300 toolchain under `build/toolchain`, the
installed `e-p3-v27-ten-position.json` spec and the local emulator:

```sh
python3 -I tools/fetch.py e-p3
python3 -I "research_notes/E-P3 live view/ten_native.py" builds/e-p3-v27-ten-native.json
../.pen-heavy-tools/heavy.sh python3 -I tools/make.py builds/e-p3-v27-ten-native.json
```

The builder checks stock, the parent spec, the language block and the
font headers. It checks the unused bytes and the displaced instruction,
rejects overlap, verifies the repack and checks the image hash. The
same commands at `c3c846c` reproduce the previous trial. Its
spec SHA-256 was `7196c1c5aca911f8df25bf9b02c5d3df0e2a9feaadc396aa49d1e45a34921ec5`.
Its decoded MAIN SHA-256 was `25e323d3f58b023f5c24f3cc704c2ec54932e4f1e93c4e0b4090bd2b86fdf377`.

`native_font.py` reads the unscaled 17 × 28 counter images 700–707,
726 and 728 and the English format-9 font in resource 42. It fits
the letters and percent sign to the counter height and adds a narrow
outline. It packs three bits per pixel into three words per column.
The index occupies `0x6EA6CD80`, digits and % start at `0x6EA74700`
after the reader and letters at `0x6EA7C800` after the Fn directory.
All ten picker names fit beside the histogram. Diorama, Gentle Sepia
and Dramatic Tone still have no shooting label unless a file supplies
one. Wider names split after eight characters. The SD name limit is
still 15.

MOV prepares a pair of tiles per marks buffer in `0x6EAB4800–0x6EABA04F`.
Each pair holds 72 × 28 pixels for the percentage and 172 × 54 for
the film name. The tiles take 22,608 bytes in total.
Peaking, Zebra and the meter stay on img3. At `0x6E89068D` DISPLAY
runs the label hook at `0x6EA77020` after uploading the native palette
and before releasing its hold. It replays the load of `0x6034CBE8`
and resumes at `0x6E890693`. The displayed img3 buffer selects the
matching tiles. The hook checks both lower GUI layers and the full-size
896-byte-pitch OSD. The counter's entries 4–6 and 16–18 are mirrored
in normally transparent entries 248–253 so it can erase its own ink
without clearing a new stock icon. Only the two known OSD buffers are
eligible. The emulator cannot establish hardware palette readback,
cache behaviour or the time available before scan-out.

#### First trial: idle DISPLAY timing

Use the same commands at `3d85524` to reproduce the first trial.
Its spec SHA-256 was `69fde7555be75b751048ba074e5e855e1762d460c894fd1ae2826b2c87d990e8`.
The decoded MAIN SHA-256 was `e0f37ff455ada82b8926f822ab43decb094d7dc1d1e2b0d209bc78928fca0edd`.

On `cdeb06eb` the all-aid test followed ten ART slots, three saves
and the return to Natural. It saw 1,679 frame changes in 14 two-second
windows. The longest interval was 18.49 ms. The staging run then
stopped on default Fn assignments in M, with both labels off. At zero
delay all 14 key screens and all 40 exposure readings matched stock.
The icons faded at sample 26 instead of 24 (100 ms intervals, counting
from zero). Stock at +17 ms matched those later samples but differed
on the seventh key screen. No whole-millisecond stock replay at 0–17 ms matched
the complete sequence. The check rejected this build. It did not go
to the camera.

#### Previous trial: idle DISPLAY path

The first trial entered the compositor even with a blank display
plane and no previous labels. The new `overlay-abi.test.mjs` check
filled the unused stack below the DISPLAY caller with a known pattern.
`cdeb06eb` changed it. The revised entry skips the call when no
private plane is active and both dirty flags and palette ownership
are clear. It preserves the pattern, the return address and the
displaced load. One byte in the MOV hook changes to point to the
relocated tile preparation routine.

On stock, delaying the first key by 1.75 ms reproduced the whole
zero-delay sequence of `e8cd7464`. The native-label comparison runs
stock again with this delay and checks all 14 key screens and all
40 samples together, including the exposure reading. The other three
delays use the existing tests. At `c3c846c` only the exact `e8cd7464`
image selected this reference.

`tools/make.py` passed all 41 distinct replays without skips, 10/10
boot and updater checks and 77/77 live-view checks. With all five aids
enabled the emulator saw 1,679 frame changes over 28 sampled seconds
and a longest gap of 18.49 ms. The checks included all ten ART previews,
ART10 fallback, RAW + JPEG pairs and 72 RAW Data Edit selections.
The load-control wrapper returned 145 after pausing and resuming the job.
The builder itself returned zero. The staged 46,596,160-byte updater
matched the independently packed image byte for byte and had the pinned
SHA-256 above.

The isolated guest tests compare all 100 percentages in order, both
full-size buffers, both lower layers, AF priority, stock obstructions
and palette withdrawal. They check seven default labels, three empty
defaults, ten SD names and a 15-character name wrapped across two
lines. They supply the settings and execute the firmware getters;
the full settings reports come from the separate booted tests below.

The tests caught 36/36 guest mutations. Moving the second line one
pixel initially escaped the width check. Comparing the entire wrapped
tile caught it on the rerun. Maximum C source CRAP was 25.21 in
`prepare` (40 of 43 mapped lines). All mapped lines in the new
label routines executed.

The host checks caught 28/28 builder and font changes, 28/28 LCD and
integrity changes, 10/10 timing changes and 7/7 replay selection
changes. A synthetic 64-pixel run exercises the sixth length bit that
the stock capitals never use. The builder test now exercises the
mutated linker rather than its original imported reference. The timing
test rejects a mixed sequence even when the stock reference is also
changed. Across guest and host checks, 109/109 targeted mutations were
caught on the final runs. Maximum CRAP was 22.48 for Python and 16.13
for JavaScript. No function exceeded 30.

#### Settings: full-resolution labels versus the installed build

`10f901fb`, `9f615516`, `e8cd7464` and `cdeb06eb` each matched `42ff492d` at all 30 paired
checkpoints. For each comparison the reader checked all five values
in 616 rows on 60 reports. Getters 7040–7045
also matched. Without `LOOKS` the 16 pairs covered switching the aids
individually, cancellation and a flash-only restart. With all ten files
the 14 pairs covered every slot, reversing a selection and restarting
from flash. Each build selected mask `0x3FF` on both boots. The
[expected changes within each run](#settings-1q-versus-the-combined-build)
remained the same. The LCD tests run separately because printing a
report changes emulator timing.

For `10f901fb` and `9f615516` separate runs of the 21:9 ORANGE & TEAL sequence
added three pairs: before the shot, after the InfoOff timeout and
after HALF wake. Each used the guest formatter at `0x6E8568E5` and
`pen_camera.py snapshot e-p3`. All 616 rows matched across builds
and stayed unchanged across those three points within each build.
Picture Mode was 102 and Image Aspect was 8. Getters 7040–7045
returned `1, 0, 1, 0, 0, 0` throughout. Together the runs compared
66 complete reports at 33 paired checkpoints per candidate.

```sh
export PEN_CAMERA=../firmware/camera/pen_camera.py
export E085_SETTINGS_BASELINE=build/e-p3-v27-ten-position/card/DCOLYMP/E0859999.BIN
candidate=build/ramlcd.bin  # local repack matching the 10f901fb firmware hash above
E085_MENU_IMAGE="$candidate" E085_TEN_BASELINE=1 E085_TEN_IMAGE="$candidate" \
  build/node/bin/node --test --test-concurrency=1 --test-reporter=tap \
  --test-name-pattern='Zebra settings match|all ten SD looks preserve' \
  emulator/e085/custom-menu.test.mjs emulator/e085/mist-settings.test.mjs
```

### Positioned aids and ART timer

The authorised card transfer replaced `7d67e18a` with `42ff492d`
without `LOOKS`. Uncached readback matched the pin and all 90 DCIM
files retained their hashes. The owner confirmed the peaking alignment
fault is fixed after changing Image Aspect. The individual ratios and
lens were not reported. The owner also confirmed that Focus meter works.
The owner confirmed that face detection switches off in MF and the
Face Priority check passed on return to AF. Battery % and Film name
still look jagged. ORANGE & TEAL blinks at 21:9. After a capture and
review, both labels stay visible when the shooting icons fade.
The owner confirmed the camera is now stable. The test duration and
slots used were not reported. The [camera sheet](../releases/e-p3-v2.7-test.md)
tracks the remaining checks.

Use the same stock E085 1.6 and MN10300 toolchain as below. The builder
checks the installed `e-p3-v27-ten-count.json` spec, the linked code,
the stock bytes at every edit, overlap, the repack and the image pin.
All three commands were checked. The last ran after the
[settings comparison](#settings-contract-for-the-camera-corrections).

```sh
python3 -I tools/fetch.py e-p3
python3 -I "research_notes/E-P3 live view/ten_position.py" builds/e-p3-v27-ten-position.json
python3 -I tools/make.py builds/e-p3-v27-ten-position.json
```

Of 673 operations, 670 are identical to the installed image. The
overlay uses the DISPLAY origin for peaking, Zebra and the meter.
The glyphs now sit at `0x6EA6CD80`, between the Fn selector and MOV.
The last edit reorders 23 bytes at `0x6E89D232`. MOV sets the busy
byte before arming the timer, so a callback that already cleared it
cannot be overwritten. Disassembly of the decoded candidate shows
the calls at `0x6E89D238` and `0x6E89D240` still reach `0x6E64006D`
and `0x6E623B40`. The dispatch at `0x6E89D24D` is unchanged.

The [camera sheet](../releases/e-p3-v2.7-test.md) covers the reported
faults. The new `preview-timer.test.mjs` reproduces a lost expiry on
the installed image. The positioned TFT, portrait padding and late
flip checks in `overlay-abi.test.mjs` exercise the sampling correction.

The independently applied spec (SHA-256
`d0f3d2e10a8cb98ef749ba0edd964d56fe8c9652a4b449b386c596486be724f1`)
matched the pin. Decoded MAIN
`0529a995e32476d840b2fd022c40120cbc737693ce6e2e4b00f2868c288bedc1`
matched the installed MAIN with only the linked overlay and timer
bytes substituted. The linked span at `0x6EA6CD80` is 4,684 bytes,
including 640 bytes of glyphs and alignment. The original 1.Q/ten
overlay still rebuilds to `9faf220e`. The builder tests passed on
both revisions, as did 20 gate tests.

The virtual updater installed `7d67e18a` → `42ff492d` and then
`42ff492d` → `7d67e18a`. Both images display BODY 2.7. Both directions
reported `TYPE_FIRMUP_WRITE_OK` and every flash block matched the
destination image. This checks the guest updater with IS off, not a
physical update.

The all-five-aid replay passed on `42ff492d`: 1,678 frame changes in
14 two-second samples, 4,716 command 7 requests and a maximum gap
of 18.28 ms or less. PRO-MIST, Diorama and Dramatic Tone saved,
reviewed and returned to shooting. The separate MAIN checks passed
on both images, including 652 parameter stores, 28 full TIFF comparisons,
18 brackets and 72 RAW Data Edit selections.

The first packed run stopped on the default Fn test in M. The final
HALF screen and the 40 samples followed the [stock +3 ms sequence](issue-201-e-p3-min-shutter.md)
used for 1.D and 1.Q. All readings stayed at −3.0. Only the exact
`42ff492d` pin joins that group. The test requires the full stock
sequence, including all 14 key screens. The installed `7d67e18a`
and unknown builds still require the zero-delay reference.

The dedicated Fn replay passed at 0, 3, 17 and 101 ms. The complete
rerun passed all 38 distinct replays with no skips, 10/10 boot and
updater checks and 77/77 live-view checks. The load wrapper returned
145 after a pause and resume. The inner runner checked the build's
successful exit and image hash before printing its summary. The
saved `build/e-p3-v27-ten-position/validation.log` independently
confirmed the results. The local updater
`build/e-p3-v27-ten-position/card/DCOLYMP/E0859999.BIN`, repacked file
and private candidate all matched the pin. The [camera sheet](../releases/e-p3-v2.7-test.md)
covers the remaining physical checks.

#### ART timer expiry

ART2 and ART5–10 still submit native processing jobs. These effects
request zero delay, which the firmware schedules for **one** 10 ms
tick. ART1, ART3 and ART4 do not use this timer. With `7d67e18a`,
MOV registered its callback, restored interrupts, then wrote 1 to
`0x60605FAE`. If the callback ran at the return from the restore,
it cleared that byte before the write. There was then no timer left
to clear it. MOV skipped dispatch until the byte at `0x60605FB4`
wrapped, losing 255 updates.

The test runs the guest timer service at `0x6E640428` with its own
stack, once immediately on return from interrupt restore and, in a
separate run, just before dispatch. It exercises the native counter
and two timer ticks per skipped wake. The 50 and 85 ms controls
skipped three and four wakes respectively with either ordering, on
both images. With zero delay and early expiry the installed code
skipped 255 and `42ff492d` skipped zero. With later expiry neither
skipped a wake.

In a separate live A-mode PRO-MIST replay, the same early tick on
`7d67e18a` left only one dispatch in 60 wakes. Command 7 still ran
172 times. The video gap spanned the end of that one-second sample
(955 ms) and the start of the next (3,303 ms). Stock 1.6 kept its
usual roughly 100 ms refresh. `42ff492d` dispatched, returned and
changed the displayed buffer on all 60 wakes and on all 239 in the
next four seconds. Its longest gap was 17.14 ms or less. No new error
was logged. This reproduces a temporary freeze, not a confirmed cause
of any longer lock-up, reboot or other instability on hardware.

Two Live Control cycles through all ten slots and Natural changed
the displayed buffer on 5,755/5,755 wakes over 96 sampled seconds.
The longest gap was 17.38 ms or less. The longest single sample was
eight seconds. Separately, at 0, 3, 10, 19, 32 and then 0 ms of
simulated latency per IMG job, PRO-MIST's longest gaps were 17.07,
17.11, 42.55, 78.12, 130.47 and 16.97 ms. All six samples kept
Picture Mode 101 and GUI 2/3, without new errors or outstanding jobs.

#### Positioned images

The [positioning evidence](#which-rectangle-does-peaking-sample)
distinguishes two legitimate layouts. With zero offsets keep the
old sampling grid. For nonzero offsets, match the two DISPLAY
halfwords to the selected aspect before translating an address.
Invalidate cached marks on layout change and recheck placement at
DISPLAY, including HALF. The 4:3 left edge starts at cell 11 on a
positioned image: cell 10 would sample one column before the frame.

Both peaking and Zebra missed the two targets or lit padding at all
eight nonzero placements on `7d67e18a`. The meter reached 96/96 with
a flat 3:4 subject and textured unused columns. On `42ff492d` each
aid found both targets without marking padding through nine ratios
and the return to 4:3. The meter stayed at zero on padding alone.
The stale-placement check, three focus checks and five lettering
checks passed. Image processing and timing on a real lens remain
camera checks.

For each ratio and each of the three video buffers, instruction
probes recorded the addresses read by the meter (`0x6EA6D51B`,
`0x6EA6D51D`, `0x6EA6D52B`) and marks (`0x6EA6D8DD`, `0x6EA6D8EE`,
`0x6EA6D900`). All 1,540,512 luma reads, including right and lower
neighbours, stayed inside the scaler output. The test used a flat
scene so Zebra did not short-circuit the peaking comparisons.

On the simulated lens path, the same centred 16×16 target produced
80 peaking pixels with mean LCD position **(362, 240)** at every
one of the ten Fn2 stops, including the return to 4:3. This matched
the 3:2 control within one four-pixel cell of the target centre.
On the installed image the mean moved to (186, 240) at 3:4 and
(362, 132) at 65:24.

To repeat the regressions, set `main` to MAIN decoded from the
verified updater. The gate supplies the decoded bytes itself. The
HALF check uses the native DISPLAY branch with no AF buffer and
rejects the old marks plane if DISPLAY changes origin before commit.

```sh
E085_POSITION_MAIN="$main" build/node/bin/node --test --test-concurrency=1 --test-reporter=tap \
  --test-name-pattern='positioned TFT image|portrait padding|discard stale marks|null native frame|cannot lose expiry' \
  emulator/e085/overlay-abi.test.mjs emulator/e085/preview-timer.test.mjs
python3 -I "research_notes/E-P3 live view/test_ten_position.py"
python3 -I emulator/test_e085.py
```

#### Correction test quality

The targeted runs caught 29/29 changes to the overlay C code, 6/6
to glyph placement and linking, and 41/41 to the Python builders and
gate. None survived. The C tests ran each changed binary in the guest
against the positioned targets, portrait padding, late flips and HALF.
The glyph checks used both link layouts. Maximum CRAP was 27.25 for C
(`prepare`, 40 of 43 mapped source lines executed) and 20 for Python
(`link`). Both were below 30.

The JavaScript checks caught 153/153 targeted changes: 44 in the
five-aid replay, 45 in the positioned-target fixture, 40 in the
firmware checks, reader and timer replays, 18 in reset and revision
recognition and six in stock timing selection. The timing fixture
also rejected a mixed trace, an unknown build using the early blink
and the installed build using the candidate's reference.
Maximum JavaScript CRAP was 26 (`checkRevision`). Overall, 229/229
targeted mutations were caught, with zero survivors and no measured
function above 30.

### Combined 1.Q controls and ten-slot reader

Use stock E085 1.6, the MN10300 toolchain under `build/toolchain/` and
the pinned `e-p3-v27-ten.json` and `e-p3-v27-controls-count.json` specs.
Omit the middle command when building from the checked-in spec.

```sh
python3 -I tools/fetch.py e-p3
python3 -I "research_notes/E-P3 live view/ten_count.py" builds/e-p3-v27-ten-count.json
python3 -I tools/make.py builds/e-p3-v27-ten-count.json
```

The 671 operations retain the ten-slot reader, replace the overlay and
its 44-byte state, and add 1.Q's Fn selector, preview timers and two
focus hooks. The first link overran the fixed bracket entry by 72 bytes.
Disabling branch prediction guesses and dominator optimisations only
for the banked count overlay keeps that entry at `0x6EA6DE00`. The
4,030-byte overlay ends before the badges at `0x6EA6E000`. Its SHA-256
is `9faf220e12aaf38caa1cf27f2899a8500e3d49f7d148ce1d7149ccca0a7bc006`.
The builder checks both input specs, stock, the overlay, operation
ranges, repack and image hash. Decoded MAIN
`3134d938abf79db354df4e73e5876bf8b0157ef5534ce8a3f909ee413b882665`
passed the routine checks including 652 parameter stores, 28 whole
TIFF comparisons, 18 bracket and 72 RAW Data Edit selections.
The virtual updater installed this candidate over the last camera build
(1.D, `b854ef9a`) and then installed that same 1.D over the candidate.
Both directions reported `BURE_FUZAI` and `TYPE_FIRMUP_WRITE_OK`, and
every flash block matched the expected image.

#### Combined validation

The regenerated spec matched SHA-256
`5815aa9ef2b5e649a320b44792a863618ef5b88f8f18f204aaa479be44e08b5c`.
The independently assembled image, rebuilt file and staged updater
`build/e-p3-v27-ten-count/card/DCOLYMP/E0859999.BIN` matched byte for
byte. The [camera test](../releases/e-p3-v2.7-test.md#grouped-camera-trials)
uses that updater.

The first authorised transfer replaced the 1.D updater on the E-P3
card. The uncached readback matched the pin, all 72 DCIM file hashes
matched before and after, and the card was ejected without `LOOKS`.

On this build the owner confirmed both Fn buttons, Zebra, peaking
levels, peaking colours, Battery % and Film name. The owner reported
instability over time with ART filters and misplaced peaking after
changing Image Aspect. These observations precede the custom file trials.

`tools/make.py` passed 32 distinct firmware replays with no skips,
10/10 boot and updater checks and 77/77 live-view checks. The local
log is `build/e-p3-v27-ten-count/7d67e18a-validation.log`.

- All ten ART previews refreshed on every display tick. The 22 burst
  sequences produced 115 matching files. The separate RAW test checked
  one Natural ORF and all ten named ART ORF/JPEG pairs.
- The reader passed 55 routes, 63 interrupted reads, ART10 alone, late
  completions and per-slot fallback. The default Fn replay matched stock
  without a new timing exception.
- With all five aids enabled, 113 half-press updates kept the focus
  corners and colours, including six without a native buffer. Zebra
  remained visible through all 150 display updates.

Three builder tests and 19 gate tests passed. The 23 linked and host
checks below cover the version, reset copy, focus, percentages, name
publication without changing Picture Mode, histogram and clean INFO.
The wrap and switch tests also passed on 1.Q and the published SD
directory separately.

```sh
python3 -I "research_notes/E-P3 live view/test_ten_count.py"
python3 -I emulator/test_e085.py
E085_FOCUS_REFERENCE=ten-count E085_COUNT_REFERENCE=ten-count \
build/node/bin/node --test --test-concurrency=1 --test-reporter=tap \
  --test-name-pattern='E085 ten-slot labels|E085 count labels|E085 focus:|extended BODY label|menu reset permits' \
  emulator/e085/overlay-abi.test.mjs emulator/e085/aspect-hooks.test.mjs emulator/e085/session.test.mjs
```

The integration tests caught 110/110 targeted mutations, with no
survivors. These included 18 builder changes, four compiler changes,
nine replay-selection changes and 79 JavaScript changes. The last
group covers image recognition, reset, settings, card selection and
each custom label's pixel count and digest. The first mutation run
reused the unmodified JavaScript module for the first change in three
files. Giving each change a distinct module URL and checking it actually
loaded caught all three. The Python replay checks used the real module
namespace so the test doubles intercepted guest launches.

Maximum CRAP was 20.05 for Python (`link`) and 21.08 for JavaScript
(`checkOverlay`). No measured function exceeded 30. The separate V8
coverage run on the staged updater also passed both RAW checks, including
all 21 virtual files. The highest CRAP in that capture path was 12.89
(`captureSeries`). Physical files still need checking after the trial.

#### Camera follow-up: ART and Image Aspect

On the installed `7d67e18a` build, the following replay uses a blank
virtual card, A, MF and all five shooting aids. Fn1 selects ART1–10
in turn and returns to Natural. Fn2 cycles all nine aspects and returns
to 4:3. The replay half-presses after each selection. It takes single
shots in PRO-MIST at 16:9, Diorama at 2:1 and Dramatic Tone at 4:3.

```sh
E085_ART_TRIAL_IMAGE=build/e-p3-v27-ten-count/card/DCOLYMP/E0859999.BIN \
  build/node/bin/node --test --test-reporter=tap \
  --test-name-pattern='ART, Image Aspect' emulator/e085/actions.test.mjs
```

For the control, repeat with `E085_ART_TRIAL_IMAGE` set to
`../firmware-201/build/e-p3-v27-controls-count/card/DCOLYMP/E0859999.BIN`.
Both builds produced three files with the expected dimensions and
descriptions. Each exposure and review finished and the shooting
controls returned. The following figures cover 14 two-second samples
per image: 11 selections and three returns from review.

| Image | Video buffer changes | Longest gap | Command 7 requests |
|---|---:|---:|---:|
| 1.Q (`650530d3`) | 1,680 | 20.52 ms | 4,712 |
| 2.7 (`7d67e18a`) | 1,679 | 18.07 ms | 4,716 |

Node reported one pass per image with no failures or skips. The load
wrapper returned 145 after pausing and resuming the 2.7 run.

In a separate Live Control comparison at 4:3 with the aids off, each
image cycled twice through ART1–10 and Natural. Each cycle sampled
PRO-MIST, Diorama and Dramatic Tone for eight seconds each and the
other modes for three seconds each. HALF and MENU worked between
cycles. Across 96 sampled seconds per image, the displayed buffer
changed on all 5,755 MOV wakes on each build, with no mismatched
video address or new error. The longest gaps were 17.32 ms on 1.Q
and 17.27 ms on 2.7. Neither run spent more than eight seconds
continuously measuring one effect.

The five-aid replay checks Picture Mode, Image Aspect, focus mode, all six
private aid getters, the displayed marks and the two Fn assignments.
It does not compare a full settings report or measure continuous
uptime. The emulator normally completes image processing immediately
and does not render the sensor image. This run did not reproduce the
camera instability. Seeing both peaking and Zebra in the overlay
does not establish alignment with the scene.

#### PRO-MIST with delayed image processing

A separate probe compared stock 1.6 (`1fb43cbd`) and `7d67e18a`
in A, Picture Mode 101, no look files and no aids. For each nonzero
delay the probe let the native wait at `0x6E740BBD` run. It supplied
result zero at request +104 and posted completion bit 2 through
`0x6E62105F` after the stated delay **per IMG job**. At zero delay
it used the lab's normal immediate completion. Each row covers
1.5 seconds of preview, followed by 0.5 seconds to drain the jobs
and a half-press between samples.

| Delay per job | Stock buffer changes | Stock longest gap | 2.7 buffer changes | 2.7 longest gap |
|---:|---:|---:|---:|---:|
| 0 ms | 15 | 100.15 ms | 90 | 17.05 ms |
| 3 ms | 15 | 100.10 ms | 90 | 17.06 ms |
| 10 ms | 15 | 116.78 ms | 36 | 42.47 ms |
| 19 ms | 16 | 150.15 ms | 20 | 78.55 ms |
| 32 ms | 11 | 325.96 ms | 12 | 130.12 ms |
| 0 ms again | 15 | 100.10 ms | 90 | 17.02 ms |

With immediate completion the 2.7 guest entered the wait 360 times
for 90 preview changes (270 type 0 and 90 type 5), compared with 60
waits for 15 changes on stock. Both slowed under delay and recovered
when it was removed. No injected completion remained after the drain,
no new error was logged and both stayed in shooting with mode 101.
This checks recovery from short, uniform delays. It does not measure
the camera's processing time or exclude a longer-term stall.

#### Which rectangle does peaking sample?

The no-lens chart replay matched 1.Q at all ten stops (nine aspects
and the return to 4:3): the same sampled registers, working windows,
mark positions and pixel counts. Texture outside the rectangles at
`0x6E9E1E78` lit peaking in five wide aspects on both builds. Those
rectangles were the wrong reference for the LCD. For instance, 3:2
has a 640×426 working window at (0, 27), but
its output fills the 640×480 TFT grid. Some of that texture would
be visible on the LCD.

In the live trace, MOV at `0x6E8AD020` calculated the following sizes
at job offsets 156 and 158. The two preceding halfwords were zero.
At `0x6E8AD1D1` MOV passed the offsets separately to the flip setter.

| Image Aspect | Scaler output | Flip x, y |
|---|---:|---:|
| 4:3 | 568×480 | 36, 0 |
| 3:2 | 640×480 | 0, 0 |
| 16:9 | 640×404 | 0, 38 |
| 6:6 | 426×480 | 106, 0 |
| 5:4 | 540×480 | 50, 0 |
| 2:1 | 640×360 | 0, 60 |
| 65:24 | 640×264 | 0, 108 |
| 21:9 | 640×308 | 0, 86 |
| 3:4 | 320×480 | 160, 0 |

The no-lens replay also reached `0x6E89E18F`, which submitted zero
offsets. At `0x6E888A5D` the trace saw only zero offsets. The scaler
calculation alone therefore cannot establish the position of the
image on the owner's camera.

To exercise the other path on `7d67e18a`, a diagnostic probe at
`0x6E89DD02` substituted 1 for the lens service result byte at
`sp + 264` only when that byte and `sp + 221` were both zero.
This selected processing at `0x6E89E130` instead of the zero-offset
fallback. The probe did not set any dimensions, flip entries or
LCD registers. The firmware passed the offsets above to DISPLAY for
all nine ratios and returned to (36, 0) at 4:3.

For every stop, `0x6034CB7C/7E` held x and y. The high half of
`0x9A9000A4` was 122 + x, both halves of `0x9A9000A8` were 38 + y,
and the scan dimensions were 640 − x by 480 − y. The offsets move
the image on screen; they do not move its first sample in memory.
Ignoring them predicts marks **above** the subject by 38 rows at
16:9 or 108 at 65:24, and **left** by 180 LCD pixels at 3:4.
3:2 is the zero-offset control. The lens result was simulated. These
are predictions for that path, not measurements of the owner's LCD.

On the same path a 16×16 synthetic target centred at LCD (360, 240)
gave mean peaking coordinates (362, 240) at 3:2, (362, 204) at 16:9,
(362, 132) at 65:24 and (186, 240) at 3:4. At 3:4 only 48 of the
usual 80 overlay pixels remained inside the mask. At 4:3 the mean
was (322, 240), both before and after cycling through the other ratios.
This reproduces displacement with the installed code. The test supplied
the image pixels because the lab does not implement the image engine.

#### Settings contract for the camera corrections

Compare the exact candidate with the installed `7d67e18a` from identical
flash and card inputs. Expect **no differences between builds** in any
of the five columns of the 616 report rows or in getters 7040–7045.
Repeat the two comparisons below with the installed image as baseline.
Both builds must select all ten files on both boots in the SD case.
Keep the reviewed menu and ART transitions, including cancellation,
reversal and flash-only restart. Run the reports separately from the
timing measurements. The positioned-target fixture runs isolated guest
routines with supplied settings; it cannot export a settings report.

**Result:** `42ff492d` matched `7d67e18a` at all 30 paired checkpoints.
The two replays produced 60 complete reports with no unexpected
differences in the 616 rows or six private getters. Without look files
all 16 pairs passed, including cancellation and restart. With ten files
the reader published mask `0x3ff` on both boots of both images. All
14 pairs and 26 within-build transitions passed, including reversing
the last selection and restarting from saved flash. The expected
changes are listed in the [earlier comparison](#settings-1q-versus-the-combined-build).

```sh
export PEN_CAMERA=../firmware/camera/pen_camera.py
export E085_SETTINGS_BASELINE=build/e-p3-v27-ten-count/card/DCOLYMP/E0859999.BIN
E085_MENU_IMAGE="$candidate" build/node/bin/node --test --test-reporter=tap \
  --test-name-pattern='Zebra settings match' emulator/e085/custom-menu.test.mjs
E085_TEN_BASELINE=1 E085_TEN_IMAGE="$candidate" build/node/bin/node --test --test-reporter=tap \
  --test-name-pattern='all ten SD looks preserve' emulator/e085/mist-settings.test.mjs
```

Here `candidate` is the private copy of `42ff492d` from applying the
verified spec before staging. For the additional Fn2 comparison use A,
Natural, MF, Peaking on, the other private settings off and no look
files. Check 4:3 → 16:9 → 3:2 → 6:6 → 3:4 → 5:4 → 2:1 → 21:9 →
65:24 → 4:3. The installed baseline changed only Image Aspect (392)
on each of its nine transitions. The five values changed from
`[old, old, 1, 1, 0]` to `[new, new, 1, 1, 0]` in the code sequence
`1, 3, 2, 4, 9, 5, 6, 8, 7, 1`. The candidate matched all nine
transitions and all ten paired reports byte for byte. The SHA-256 of
the ten concatenated `pen_camera.py snapshot` outputs in that order
was `29953461e78df2ec70c4caa0e52c2d53c7b36d7987861c81fad169e972a85c35`
on each build. The six private getters stayed `0,0,0,1,0,0`.
Together the three scenarios covered 40 pairs and 80 complete reports.

#### Settings: 1.Q versus the combined build

With no look files, `7d67e18a` matched the [1.Q baseline](issue-201-e-p3-min-shutter.md#group-2-body-1q)
at 16 checkpoints. The reader compared all five values in each of 616
rows on 32 reports. Focus meter, Film name and Battery % each had
separate off, cancel and on checks. Zebra had off, cancel and High.
Both builds matched at idle twice, in live view and after a restart
from flash alone. The only expected setup changes were 410, 413, 580
and 1012. The six private getters (7040–7045) returned `1,1,1,3,2,3`
after restart. Real power-off persistence still needs the camera.

```sh
PEN_CAMERA=../firmware/camera/pen_camera.py \
E085_SETTINGS_BASELINE=../firmware-201/build/e-p3-v27-controls-count/card/DCOLYMP/E0859999.BIN \
E085_MENU_IMAGE=build/e-p3-v27-ten-count/card/DCOLYMP/E0859999.BIN \
build/node/bin/node --test --test-reporter=tap --test-name-pattern='Zebra settings match' emulator/e085/custom-menu.test.mjs
```

With ten valid LUT1 files on identical virtual cards, the same pins
matched at 14 further checkpoints: idle twice, ART1–10, reversing the
last selection and restarting from flash. Both boots of 2.7 selected
the private directory with mask `0x3ff`. The 1.Q control kept its
reader flags clear. The 28 complete reports passed the 26 within-build
transition checks and 14 cross-build comparisons. Only Picture Mode,
its cursors, the variant, the Diorama row and the restart flag changed
as [previously measured](issue-201-e-p3-min-shutter.md#compare-settings-on-1r-and-1u).
All six private settings stayed off. The load wrapper returned 145 after
a pause and resume. Node reported one pass, no failures or skips. V8
coverage independently recorded all 28 snapshots and 68 reader calls.

```sh
PEN_CAMERA=../firmware/camera/pen_camera.py \
E085_SETTINGS_BASELINE=../firmware-201/build/e-p3-v27-controls-count/card/DCOLYMP/E0859999.BIN \
E085_TEN_IMAGE=build/e-p3-v27-ten-count/card/DCOLYMP/E0859999.BIN \
build/node/bin/node --test --test-reporter=tap emulator/e085/mist-settings.test.mjs
```

#### Files prepared for the combined camera trial

The local `build/e-p3-v27-ten-count/test-looks/LOOKS/` contains ten
722-byte LUT1 files. Verify them from `test-looks` with
`shasum -a 256 -c SHA256SUMS`. The manifest SHA-256 is
`0574130b7b68f2bf57cc77e43bf52a31fef6d994f62ed1c2fb8be00e8ef4eaaa`.
For slot `i` (1–10) the name is `CUSTOM i`, flags `0x38`, luminance
sample `j` is `round(1023 * (j/255)**(0.70 + 0.06*i))` and the signed
settings are `i%7-3, 3-i%7, -1`. Centre-first gain `k` is
`1024 - round(512 * (k/63)**2)` in slots 2, 5 and 6, and 1024 elsewhere.

The exact files passed three virtual boots: ART10 alone (`0x200`), all
ten (`0x3ff`) and ART1–9 (`0x1ff`). Every loaded slot's selected curve,
gains, parameters and name matched the corresponding file. CUSTOM 10
appeared in normal and histogram views, cleared on clean INFO and
returned on the next INFO. With ART10 absent there was no stale name.

### Archived ten-slot build with 1.H controls

The older six-slot 2.7 reference is recorded in the
[controls spec](issue-201-e-p3-min-shutter.md#builds-reproduce-and-rebuild).
Both display 2.7. Identify the file by its hash.

Rebuild the candidate from the spec:

```sh
python3 -I tools/fetch.py e-p3
python3 -I tools/make.py builds/e-p3-v27-ten.json
```

Recreate the spec using the stock E085 1.6 file, decoded MAIN, the
1.Z build spec, the controls and badge sources, and the MN10300
toolchain under `build/toolchain/`. From the repository root:

```sh
python3 -I "research_notes/E-P3 live view/build_ten.py" builds/e-p3-v27-ten.json
python3 -I "research_notes/E-P3 live view/test_ten_slots.py"
python3 -I "research_notes/E-P3 live view/test_v27.py"
```

`build_ten.py` starts before the six-slot installation. It applies the
corrected badge directory and 1.H revisions, then links the overlay with
both the live-state check and the private name directory. The 3,092-byte
overlay has SHA-256 `e9afa1ac61880b35fce7d94087263dee49a347003319621683dc617f4dbf70f0`.
The builder checks source bytes, free space, linked hashes, disjoint
operations, the repack and the firmware pin. The 660 operations produce
MAIN `ddf028349b0a66ea0baea3e379fe9209ad5d8431f7c16e13ff2a7be0b7b2b998`.
The language block edits and the Fn and aspect operations match 1.H.

The packed checks recognise the archived six-slot 2.7 by its full
firmware hash. Every other 2.7 must pass five named ten-slot replays:
Live Control and restart, buffered reads, guest table routes and
interruptions, RAW + JPEG capture, and delayed reads. The build and
gate suites passed 25/25 tests. They caught all 11 targeted builder
mutations and 15 replay-selection mutations, with maximum CRAP 21.

The regenerated spec matched SHA-256
`2090dee409418e209692a2885f6e338134cec82e3ff509c3a537f8a2a5ccf5c6`.
The independent repack, local image and staged `card/DCOLYMP/E0859999.BIN`
matched byte for byte (46,596,160 bytes). `tools/make.py` passed 25
distinct named replays, 10/10 boot and updater checks and 77/77 live
checks. These include the three 1.G camera regressions, Auto ISO,
all nine aspects, all five reader replays and the BODY 2.7 display.
The combined RAW replay saved one Natural ORF and ten named ORF/JPEG
pairs, checking effect, strength, colour data and earlier files.

The physical card, lens, sensor, power-off sequence and hardware cache
remain untested on the combined image.

The virtual updater installed the ten-slot image over 1.H, then ran
the reverse update from the ten-slot image to 1.H. Both runs reported
`BURE_FUZAI` and `TYPE_FIRMUP_WRITE_OK`. All four flash blocks matched
the target file byte for byte in each direction. This checks the update
path, not the physical camera's startup with an SD card.

### Combined image: Live Control and restart

With ten valid files on the virtual FAT16 card, task 82 entered at
31.03 ms and returned from the last close at 124.12 ms. MOV reached
through-start at 268.32 ms. The emulator recorded one live request,
one reply, one stream start and 283 frame wakes. These are guest
times, not an SDXC speed guarantee.

With the RAW replay's card, write watchpoints covered both aliases of
task 82's stack (`0x6049C460` to `0x6049CC60`, upper bound excluded).
The lowest write was `0x6049C934`: 812 of 2,048 bytes used across
startup, the same as the six-slot reference. Writes during the worker
reached 332 bytes below the top. All ten closes returned zero and the
worker exited at 124.05 ms, before through-start at 268.29 ms. This
measures writes on one successful path, not worst-case stack use.

Live Control showed CUSTOM 1 through CUSTOM 10 with the matching ART
icon highlighted. Each selection applied the expected settings to live
view and the next shot, saved a 4032×3024 JPEG with the correct name,
and left the stored settings unchanged. The reader did not run again.

After committing the settings banks, the emulator booted from flash
pages alone with a different card. Only ART4 was valid. ART10 was one
byte short (721 bytes). Mode 109 stayed selected, the custom label
disappeared and the next shot used the camera's stored settings and
the stock `OLYMPUS DIGITAL CAMERA` description. This checks a fresh
boot from saved settings, not the physical power-off sequence.

The checks initially missed two mutations: reading a seventh built-in
gain table and using a different valid English directory entry for ART10.
They now check the six-table boundary and the original English pointers.
The rerun caught 41/41 mutations: 17 slot checks, four LCD strip
substitutions, 11 restart checks and nine card and capture checks.
Maximum CRAP was 17.06 for the capture test.

### Installer and reader probe

The tests check the new directories, the old gain and EXIF boundaries,
the five additional loads, and refusal of damaged code or occupied space.
Both suites passed, including the byte-for-byte rebuild of the archived
six-slot spec and its original firmware pin.

The packed ten-slot probe passed the guest routine replay with 55
table routes and 63 interruptions. The six-slot control passed 50
routes and 27 interruptions. This replay intercepts open, read and
close to interrupt them at known points. It does not measure the
camera's card latency.

The installer tests caught 29/29 mutations. Two guest mutations initially
escaped: a jump into the operand just before the vignette return and a
name lookup one slot past ART10. The replay now checks the exact return
boundary and the stock description for mode 110. It caught both on
retest, bringing the guest result to 28/28. Maximum CRAP was 13.26
for the installer, 16 for the replay and 27 for the reader. All six
instructions of the assembly slot guard ran.

The first packed reader probe saved one Natural ORF followed by ten
ORF/JPEG pairs on a virtual card. All 21 files passed the checks for
recorded names, effects, colour data and unchanged earlier files.
This probe predates the revised controls. It tests file structure and
metadata with simulated RAW data, not sensor output.

### Virtual card reads

Four separate boots ran the firmware's own buffered file services
against FAT16 images. Each checked all ten paths including the final
NUL, stream handles, read lengths, both memory aliases, successful
closes, sector coverage and the original files after startup.

| Files present | Expected slots loaded | Observed mask |
|---|---|---|
| Ten different 722-byte LUTs | All ten | `0x3FF` |
| ART10 alone, 1,024 bytes | ART10 | `0x200` |
| Mixed sizes, with ART2 missing and ART10 one byte too long | ART1, ART3, ART7, ART9 | `0x145` |
| ART10 alone, 2,048 bytes | None | `0x000` |

The selected curves matched all 512 bytes for each slot, including
both Dramatic Tone paths. The built-in tables stayed intact. The
six-slot control also passed. The read checks caught 13/13 targeted
mutations, with no survivors and maximum CRAP 9.21.

### Late card reads

The lab delayed the data reply by 250 ms, first for ART1 alone and
then for ART10 alone. In the latter case the reader made nine unsuccessful
opens before reaching the file. In both cases live view started with
the built-ins selected. The read then returned, the file closed and
task 82 exited. The ready mask stayed zero. Opening and closing MENU
and half-pressing the shutter did not change the directory or private
rows. The six-slot ART1 control also passed. The delayed-read tests
caught 10/10 targeted mutations, with no survivors and maximum CRAP 7.
