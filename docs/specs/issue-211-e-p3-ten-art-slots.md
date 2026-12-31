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
| `builds/e-p3-v27-ten-count.json` | `7d67e18a563ea34c76b31ba8ac91b9e1862cf8886ff085699b1bc4a8b1dbdec8` | On camera without LOOKS. ART stability and peaking position after aspect changes block release. |
| `builds/e-p3-v27-ten.json` | `60adc1fca9e1afd7a30f9878a135e52b275365c2108cdb55d73353b547790ad0` | Emulator passed. Superseded (`89776df`), 1.H controls. |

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
