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
| `builds/e-p3-v27-ten-native.json` | `10f901fb9b2edca8d1f2b6241813828c6c08a90494fab751891d4c088692972b` | On camera. Display checks passed without `LOOKS`. ART10-only trial failed. Movie standby slow on TRI-X 400, framing unexpected. Min shutter untested. |
| `builds/e-p3-v27-ten-native.json` at `b9d46e0` | `9f615516c8f720e74eac2f66eb1eafc786cbac49ef155b4230b3763bcf289f0f` | Superseded on-camera trial without `LOOKS`. Both labels absent despite both switches being on. |
| `builds/e-p3-v27-ten-native.json` at `c3c846c` | `e8cd7464036b393ec98955e6a94c0114cb7cd8ad5f21881c66827fecaa7827d3` | Superseded. Failed the post-shot and controlled 21:9 checks. |
| `builds/e-p3-v27-ten-native.json` at `3d85524` | `cdeb06eb79930c5d50f46834a751115594af7be117a0297db1b9627a1945c5c1` | Superseded. Rejected by the M-mode timing check. |
| `builds/e-p3-v27-ten-position.json` | `42ff492d3be0972fc2f0197577e4c8514d05f18df945f0d035b89ce0e8cd3683` | Camera stable. Focus meter, peaking alignment and Face Priority passed. Film name blinks at 21:9 and both labels remain after the shooting icons fade. SD looks pending. |
| `builds/e-p3-v27-ten-count.json` | `7d67e18a563ea34c76b31ba8ac91b9e1862cf8886ff085699b1bc4a8b1dbdec8` | Earlier camera trial without LOOKS: ART instability and displaced peaking after aspect changes. |
| `builds/e-p3-v27-ten.json` | `60adc1fca9e1afd7a30f9878a135e52b275365c2108cdb55d73353b547790ad0` | Emulator passed. Superseded (`89776df`), 1.H controls. |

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

A first dial replay selected ART5 in A, then turned the dial to
Movie. On both stock 1.6 and `10f901fb`, Picture Mode changed from
104 to 7 and returned to 104 in A. The Movie sample therefore did
not exercise TRI-X 400. Both images logged `0x25000B06` at
`0x6E78B4E4` in Movie. This is the empty queue path in the routine
at `0x6E78B4B1`. In A, over two seconds, stock completed 30 effect
jobs with a 50 ms timer and `10f901fb` completed 120 with a zero
timer. These counts do not establish the Movie preview rate.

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
