# E-P5 emulator checks on stock 1.8

[Emulator parity](https://github.com/Ilia/pen-ep-mods/issues/181) uses
`OLY_E_108_1800_0000_0000.BIN`, SHA-256
`cc59a4e13b3bf6c46405bd396975cb9c93a7634b7a4a36822259b1fc498b5cfd`.
The decoded MAIN starts at `0x7E101020`, length `0xEFFFC0`, SHA-256
`dfe255e4d5a43329712c1fdfd6861ee1f3ef54a268b6096628bf045d8cc590df`.
The [block table](../../bodies/e-p5/NOTES.md) gives the flash addresses.

## Reset

The reset routine starts at `0x7E101115`. The first-stage loader is
outside the update file. The lab must supply the MAIN header and code
below `0x7E110000`, then let the firmware request the following reads
through `0x7E10187B`. Compare each copy immediately on return: later
initialisation can overwrite RAM. Do not assume that the unused bytes
at the end of MAIN are resident.

| Call | Flash | Destination | Bytes |
|---|---|---|---|
| `0x7E1011D7` | `0x402CF000` | `0xBE110000` | `0xB1800` |
| `0x7E1011FC` | `0x4074E000` | `0xA02A9B40` | `0x1C3E4` |
| `0x7E101221` | `0x410EC000` | `0x7EF2D000` | `0x18CC0` |
| `0x7E10123D` | `0x4110A000` | `0xBEF4B000` | `0x820` |

The CPU 0 and CPU 1 vector pages at `0x7E110000` and `0x7E130000`
branch to `0x7E134B80` and `0x7E134BA0`. The reset code writes CPU 1's
entry at `0x7E101340` and releases it at `0x7E101355`. A clean boot
requires both cores to run and no refused device accesses.

The GIO read at `0x7E14B5C7` returns a leading-zero count: the caller
preserves 32 for zero and otherwise subtracts the result from 31.

The instruction matcher paired 2,890,268 instructions, with 803 conflicts.
It proposed 84 of 88 E101 addresses. Its `0x7E128000` CPU 1 vector page
is wrong (zeros followed by `FF`); use `0x7E130000`. The polling loop
at `0x7E13837D` reads `0x8FF00090`, not E101's `0x8FF0008C`. The OK
test calls `0x7E14FDFA` with pin `0x35` and returns to `0x7E1439CC`.
The proposed `0x7E1439FE` compares a different value with 99.

### Boot lab and recovery

`emulator/gen_e108.py` checks both E101 source hashes before generating
the E108 files under `build/`. It removes the E101 division workaround,
IMG bypass, battery override and synthetic API replies. The lab supplies the first-stage
copy and the MAIN header. The four later reads must start with zeroed
destinations, use the original arguments and callers and reproduce every
byte, including the end of the last segment. The unused byte changed in
the no-op build at `0x7EF4C63F` is outside those reads.

Three hardware details made a difference after reset:

- I²C and SIO use the physical channel at `0x7E1BF8A0 + 20*n`.
  `0x7E151D99` reads the receive length at `sp+40`; the receive
  completion uses `0x60440616`.
- `0x7E153F6D` saves the timer duration at `sp+8` and passes `sp+4`.
  `0x7E150E0A` loads the second word. Reading the first left the
  native display task waiting forever at `0x7E3882EF`. With the correct
  duration, the four pending display commands received successful replies.
- `0x7E1386ED` through `0x7E138705` select byte locks at `0x8FE00000`
  plus 0, 2, 4 or 6. A stride of eight caused a fault on the fourth lock.

The Alex device replies to five-byte serial transactions from the
transmitted command, data registers and DMA bytes. The lab sums
big-endian words independently of the firmware's comparison buffers.
The three uploads were:

| Source | Bytes | Word sum |
|---|---:|---|
| `0xBEF2D000` | 97,472 | `52C5ACB8` |
| `0xBEF454C0` | 2,048 | `6CECE1AB` |
| `0xBEF44CC0` | 2,048 | `047CC2A7` |

Both kernels ran. The stock application mounted the in-memory FAT16
card, processed event 7015 and reached `Usr4` and `:-)`. Those signs
alone also appeared on a temperature warning. `0x7E14BF5E` and
`0x7E14BFA0` select logical channels 34 and 41 (physical inputs 6
and 7). The guest takes five samples each and averages the last four.
`0x7E14C143` compares the first average with the reference plus
24, 27 and 37. Equal midpoint inputs (512/512) and the boundary
560/536 select thermal state 4. `getTemperatureState` at `0x7EA03456`
returns 3, selecting service 6. Both runs showed the same Japanese
warning to wait until the body cools down on the 896-stride plane at
`0xBDF57600`. With 560/512, the guest selects state 0, returns 1
and submits command 0 to queue 113. The lab changes only ADC inputs.

The H8 request has a 16-bit command at +12, not +8. `0x7E203089`
installs the additional callback at `0x7E20311F` only for command 5.
It reads the function at +8 and the completion at `0x7E203111` uses
the first word. The additional callback at `0x7E2064EB` starts a 70 ms
timer. The guest then acknowledges bit `0x80` at `0x7E263880`. Without
that callback the body task waits indefinitely at `0x7E20631E`.
The lab models controller callbacks, not a physical H8. The original
initialisation fixture declines quick start at the early OK read. The
touch controller still times out.

With OK held, the updater found `DCOLYMP/E1089999.BIN` on the virtual
card. Each installed block had its final data byte changed before boot.
Damage near the end of the card file produced `00003211` before any
firmware write. The intact file restored FRAME, ARTFIL, OSD and USR,
in that order. Every header and data byte matched stock. Both runs
reached 6,000 ms without a core fault, refused I/O or an instruction
limit. With OK held and no update, `00000E0C` preceded `exit` and
`Usr4`, without a firmware write. These checks use emulated flash and
a stock updater.

The nine reset, peripheral and recovery tests passed without skips.
The generator checks caught 74/74 mutations. The Alex, health, thermal,
reset, controller and input checks caught 30, 20, 5, 21, 10 and 9
respectively, with no survivors. Maximum CRAP was 2 in the generator
and 9 in JavaScript. These tests demonstrate initialisation and recovery.
The ordinary fixture still waits for the lens worker, so it does not
prove a usable shooting screen.

```sh
python3 -I emulator/gen_e108.py
../.pen-heavy-tools/heavy.sh build/node/bin/node --test --test-concurrency=1 --test-reporter=tap emulator/e108/alex.test.mjs emulator/e108/boot.test.mjs
```

## Key scanner

UI_IN's 12-byte group descriptors start at `0x7E4237B0`. Group 6 has
the key records at `0x7E4235FC`. The ADC decoder at `0x7E1CE1CB` reads
thresholds at `0x7E423684`. The lower bounds 0, 19, 63, 110, 161,
215, 273 and 332 select MENU, LEFT, ERASE, DOWN, PLAY, RIGHT, UP and
INFO. The ninth interval (392–636) sets bit 8, outside the one byte
sent by `0x7E1CE0F5`. At 637 and above the result is zero. Group 7
starts at `0x7E42347C`; bit 4 is OK, active low.

`emulator/e108/keys.mjs` runs the decoder at both ends of each interval.
For each key it runs the guest comparison at `0x7E1CCE00` with a new and
previous sample, as called at `0x7E1CC9A1`. Each edge must reach the
emitter `0x7E1CCF76` with the correct key and direction. An unchanged
sample must return without emitting anything. This stops before the
application consumes the event. It does not test switch debounce or a
physical key.

The input table at `0x7E4236AC` gives the key ladder logical ADC `0x16`,
GIO `0x7B`, two matching samples and a 10 ms poll. `0x7E1CDCD4` registers
`0x7E1CDE3B` with the table entry as its argument. The ADC record at
`0x7E1BB3EC` maps logical `0x16` to mask 8, physical input 3.
The delivery routine at `0x7E1CE0F5` sends one byte in group 6, then
wakes the key task with flag 1. The neighbouring input `0x15` uses
mask `0x10` and serves the mode dial.

Group 1 bit 1 is HALF (`0x100` at `0x7E423400`), on system port 1.
Group 2 bit 0 is FULL (`0x101` at `0x7E42345C`), on GIO `0xA0`.
At `0x7E1CE867` the driver registers the edge callback `0x7E1CE8C3`.
The records for press and release are `0x7E423464` and `0x7E423470`.
Release goes through the guest's debounce timer.

## Live view entry points

Task `0x1F` at `0x7E119988` enters `0x7E39F476`. Its wait wrapper
`0x7E39FAD4` reads the timeout at `0x605E8AAC`; the caller tests bit
0 of the result after `0x7E39F486`. The API posts a message from
`sp+24` at `0x7E3548CC`. Its reply handler at `0x7E354985` reads
the status from `a0` and event ID at `a0+4`.

### First live-view traces

With GIO `0x22` low, worker `0x1E` waited for the lens and the mask at
`0x60545A30` stayed at 1. Raising the pin cleared the mask. With port 4
low as well, the native lens check for key `0x121C` returned zero at
`0x7E1DFE0F` and the absent-device path at `0x7E1DFE51` ran. Both
configurations reached the stream submission at `0x7E26692A`.

The first stream returned a successful start even though two one-second
image jobs timed out, then CPU 0 faulted writing `0x99600000`. The
face driver registers IRQ 110 at `0x7E3DA176` and acknowledges it at
`0x7E3D5FB6`. The image driver registers IRQ 107 at `0x7E208420`.
The ISR masks status `0x9C000048` with `0x9C000070` and reads the
secondary status and enable at `0x9C004424` and `0x9C004420`.
An experimental model of those interrupts reached 192 MOV wakes and
384 image completions by 3,500 ms, but only 33 DISPLAY stores. The
focus task logged `0x0F802001` at 3,331 ms. This run fails live view.

The generator now omits the E101 battery override. The E108 classifier
at `0x7E1422F5` never returns the forced `0x100` for a ten-bit sample.
With the override removed, ADC input 0 at 745 gave class `0x200` and
level 50. At 512 the guest reported level 1, error `0x1D001009` and
no MOV wakes. With OK released and input 745, the native fast path
submitted the stream at 139 ms without the ordinary queue 113 start.

The fast path checks the halfword at `sp+20` after two kernel receives
at `0x7E144711` and `0x7E14458D`. Failure stores the status at
`0x6043DA34`. Success reaches `ThroughComp!!` at `0x7E143D2E`.
The handoff at `0x7E143627` passes the live flag in `d0` and the status
in `d1`. The slower path uses queue 113 and the reply record instead.

At `0x9C000040`, command `0x04000000` starts the live paint job.
Command `0x01000000` starts the menu job, using IRQ 105, mask
`0x9C000050`, local enable/status `0x9C004020/24` and ISR `0x7E2113B7`.
The model completes either job after 1 ms, latches bit
0 in the local status and raises the corresponding IRQ subject to both masks.
The firmware clears each status by writing ones. The lab refuses
unknown jobs and overlapping starts on the same output. Recording
and MOV can use separate outputs concurrently. The face search also takes 1 ms
and returns zero detections; reset cancels a pending search. These
delays are lab inputs. The model does not render sensor pixels.

The commit at `0x7E392BCE` writes `d2` to `0x9A900030`. The guest
sets bit 5 for the video buffer at `+0x38` and bits 2, 1 and 0 for the
overlay planes at `+0x44`, `+0x48` and `+0x4C`. It tests for a nonzero
address and a width of at least 16 before enabling each layer. An OSD
commit without bit 5 is not evidence of live video.

The focus driver submits command 7 with callbacks `0x7E2B3E30` and
`0x7E2B397E` and mask `0xC00`. The lab sends events `0x400` and
`0x800` to this packet. The first handler submits a separate command 8
through `0x7E2B2DB0`. Its return address at `sp+32` is `0x7E2B3BEA`.
Three synchronous getters return to `0x7E2B2C44`, `0x7E2B2C5D` and
`0x7E2B2C77` through the same function. Treating these reads as
requests for more frames caused a false failure before the shutter test.
State 1 stops resubmission. At `0x7E2B3C6E` the guest has recognised
the stop on `0x800`; the lab then posts the original completion.

`live.mjs` enables the normal pin reader on both paths. For ordinary
start it holds OK low through the 4.5 ms check and releases it at 6 ms,
before the recovery check. Pulling system port 3 low instead faulted
at `0x7EE949F1` without starting a stream.

### Stock shooting screen and controls

At 3,500 ms both starts had cleared the five pending bits, passed their
own reply checks and rotated three video buffers. The gate requires at
least two different video addresses on combined video and OSD commits
in the last 100 ms, plus a recent MOV wake. The lab supplies frame
interrupts and a flat scene. It does not supply a successful API reply.

| OK at 4.5 ms | MOV wakes | Completed paints | Combined DISPLAY commits | Last wake / commit (ms) |
|---|---:|---:|---:|---|
| Released | 201 | 402 | 356 | 3486.75 / 3490.54 |
| Held | 192 | 384 | 365 | 3486.75 / 3489.45 |

With the lens reply withheld, fast start still delivered 201 frames,
but bit 0 of the pending mask remained set, the prompt
never appeared and DISPLAY enabled only video (`0x20`). Low battery
instead reached the prompt with warning layers (`0x07`) and no stream.
Neither run qualifies as startup.

### Menu replay and flash-only restart

`menu.test.mjs` compares 720×480 RGB images from enabled indexed
planes with inspected stock frames. Each key is held for 100 ms in a
700 ms window. Both native edges must arrive exactly once. MENU, INFO
twice, DOWN, RIGHT, UP, LEFT and OK exercised help, both shooting menu
tabs, item selection, wrap and re-entry. The starting screen showed P,
S-AF, ISO-A 1600 and 4:3.

From a fresh start, MENU, RIGHT, UP, UP, RIGHT, DOWN and OK selected
16:9. The test compares the aspect choices, size readout and changed
row. One boot with the settings RAM allows the native bank writer to
commit. A new machine given only the flash pages must display the
16:9 icon and the corresponding menu. This tests persistence across
reset, not a power-off save.

The updater lacks the background pictures. The guest rejects the
erased length `0xFFFFFFFF` at `0x7E34A827`. Each rejection must account
for exactly one `0x1F000004` from `0x7E34A843`; the test compares all
error counts, including repetitions omitted from the text log. The
compositor uses the last written 128-colour bank and a grey underlay.
The inspected panels used indices below 128 and clear byte `0xFF`.
This does not verify the hardware palette selection or photo pixels.

Returning from MENU originally logged `0x14010001` at `0x7E1FAC3B`.
The first sync request was still busy. The guest sets `0x60533ADE`,
saves the callback at `0x60533AC8` and queues `SYNC`. The callback
`0x7E37AB3C` signals its waiting task but does not clear busy. The
sequencer normally calls `0x7E1FAE88` for event 57 at `0x7E311D83`.
The lab schedules that call after 1 ms, checking the original caller,
pending byte and callback. The firmware clears the byte itself.

Both replays now exit on the first MENU press. They match the 4:3 or
16:9 shooting panel, see the second stream start and require 5–7 MOV
wakes and at least two video buffers on combined DISPLAY commits over
the next 100 ms. A static shooting panel alone cannot pass. The seven
frame, live and menu tests passed; the three menu tests also passed
after adding the post-return window. Targeted mutation runs caught
61/61 frame and 24/24 return-check mutations. No survivors. Maximum
CRAP in the changed files was 7.

### Still capture investigation

The stock shutter experiment delivered HALF and FULL down and up,
paused live view and received the queue 113 command `0x1B` reply.
Command `0x90` already runs through the native sequencer at
`0x7E2F95D3`, returning via `0x7E2F964E` to `0x7E263383`. It does
not need a substitute callback.

The preparation packet (`0x7E26F5F6`, `0x7E26F5D3`, mask `0x440000`)
needs events `0x400000` and `0x40000`. The exposure reuses the packet
with `0x7E26F795`, `0x7E26F7A3` and mask `0x214480C4`. Its first
`0x8000` interrupt posts event 29 and changes the handler at
`0x60547188`. The second posts event 28, clearing bit 2 of the wait
mask at `0x6054567C`. Without it the shot stalled in state 15.
With both, the firmware resumed the stream and returned success for
queue 109 command `0xB`. A subsequent division at `0x7E23995A`
faulted on the sum of eight zero halfwords.

### Still statistics and exposure interrupts

The denominator comes from the saturation histogram. A passive watch
on the first halfword at `0xBDA60BFE` found the initial clear at
`0x7E3E6E1A`, then the copy at `0x7E271C46` from `0x605470B4`.
The firmware sets packet +16 to `0x60546C30` at `0x7E26F41F`.
The `0x80` handler copies eight halfwords from that descriptor +96
to `0x605470B4` at `0x7E26F915`. The recording task reads them from
the shot record +17406 at `0x7E3EC9E7` for `REC APICAL SET ImgSatInfo`.

`emulator/e108/still.mjs` supplies a synthetic unsaturated scene:
4,096 samples in the first bin and zero in the other seven. It checks
the descriptor, enable and bin count before writing those 16 bytes.
The stock thresholds are 24, 47, 71, 94, 118, 141 and 165. The guest
copied the samples through to the division, then reached JPEG setup
at `0x7E21B33B`. The lab supplies register storage at `0x99400000`.
It does not encode pixels.

The two additional soft-float exponent extractions (`0x7E1C5B41`
and `0x7E1C5B49`) mark only carry defined, after checking the exact
`rol d3; lsr 24,d3` instructions that discard the incoming bit.
The model sends secondary events at 1 ms, then every 2 ms. These
times are lab inputs. End packets at `0x7E26FA8C` and `0x7E26FAD7`
receive no extra secondary events. The ordinary sequencer model
still delivers the primary callback after 16.683 ms.

The three `emulator/e108/still.test.mjs` tests passed. The first
mutation run exposed missing alignment checks on the event pads.
After adding them and targeting each event literal separately, 67/67
mutations were caught, with no survivors. Maximum CRAP was 3 for
the model and 4 for its tests.

### Recording and the return from review

The firmware starts the main image (`0x41000200`, or `0x01000240`
for portrait 3:4) and thumbnail
(`0x01000240`) at `0x7E211B93`. Both require JPEG mode 203 and control
17 at `0x99404000/04`. The model completes the enabled image output
through IRQ 105. It does not supply an encoded length or a JPEG interrupt.
At 14,080.4495 ms the 16:9 replay started an output on IRQ 105 and
at 14,080.682304 ms started a MOV paint on IRQ 107. One global busy
flag incorrectly rejected this pair. Each output now owns its busy bit.

The first file reached FAT16 but the body then displayed `D: 8261`.
The H8 command 5 entry `0x7E432A28` selects `0x7E2031A7`, which copies
response byte 1 to request +14. Without this write the reused request
at `0x60026980` still held `0xB8`. The guest read it at `0x7E20632F`,
retried twice and returned `0x8261` for bit 3 at `0x7E206040`. The
model now supplies zero for that response byte on command 5 alone.
The controller test poisons the slot and checks both neighbours.

The shutter replay drives HALF through system port 1 and FULL through
GIO `0xA0` and `0x7E1CE8C3`. It checks the actual edges, ordered
requests and replies on queues 109 and 113, recording commands `0x10`
and `0x13` on queue 88, APICAL input, entry into
the EXIF serialiser, main and thumbnail dimensions, SD writes, file
contents and live view after review. At 18,101.055 ms the run ended
exactly on VSync. Both pads `0x11900` and `0x11910` were still in the
guest's deferred-call ring. The check subtracts a pending frame only
when both pads name the same packet at that exact boundary. A stale,
partial or mismatched pair fails.

Two longer replays exposed different faults:

- Without a MENU visit, shot two already had the final handler
  `0x7E26F88F` at `0x60547188`. Sending two `0x8000` interrupts
  delivered event 28 too early and the guest logged `0x25002003`.
  Only the two-stage handler `0x7E26F89D` gets the first interrupt
  at 15 ms. Both paths get the final interrupt at 17 ms. The model
  checks the handler again before posting either interrupt. Shots
  1, 3 and 6 took the two-stage path; 2, 4 and 5 took the single stage.
- With aspect changes, shot three failed with `0x1418`. The block
  callback `0x7E29C6E3` checks responses at +44 and +48. The card
  supplies only the first. The second still held `0x7E27F61A` at
  `0x600BC0C0 + 48`. Initialise it before issuing that callback's
  transfers, preserving any new card error and return status.

Both sequences saved `PB140001.JPG` through `PB140006.JPG`, each
4,023,296 bytes, with unchanged SHA-256 for every earlier file after
each shot. The first replay stayed at 4:3. The second used the first
MENU press after each shot, then RIGHT UP UP RIGHT DOWN OK MENU,
through all five choices and back to 4:3. These are actual caller
dimensions, not the 640×480 routine fixtures:

| Setting | Live origin | Primary review | Secondary review | JPEG registers and EXIF |
|---|---|---|---|---|
| 4:3 | 0,0 | 640×480 | 640×480 | 4608×3456 |
| 16:9 | 0,60 | 720×405 | 720×303 | 4608×2592 |
| 3:2 | 0,27 | 720×480 | 720×426 | 4608×3072 |
| 1:1 | 80,0 | 480×480 | 360×480 | 3456×3456 |
| 3:4 | 140,0 | 360×480 | 202×480 | 2592×3456 |

The guest wrote the files, including EXIF, through its own filesystem.
Their lengths reflect buffer allocation. They do not establish sensor
content, decodable JPEG pixels, playback framing or RAW capture.

```sh
python3 -I emulator/gen_e108.py
../.pen-heavy-tools/heavy.sh build/node/bin/node --test --test-concurrency=1 --test-reporter=tap emulator/e108/*.test.mjs
```

With the two six-shot replays the full suite passed 30/30, with no
failures, cancellations, skips or TODOs. Targeted mutation checks
caught 77 generator, 15 controller, 9 other device, 63 IMG, 89 still,
60 shutter observer, 100 capture gate and 15 file mutations (428/428).
No survivors. Maximum CRAP was 15 in JavaScript and 2 in Python.

At `9bbe99b` the full stock suite passed 20/20 with no failures, cancellations, skips
or TODOs. The targeted controls caught 74 generator, 30 Alex, 20 health,
5 thermal, 4 battery, 21 reset, 10 controller, 14 input, 48 frame,
50 image, 55 live and 41 menu mutations (372/372). The live controls
now isolate late commits and too few samples; the menu control requires
the disabled-layer failure itself. No survivors. Maximum CRAP was 13
in JavaScript and 2 in the generator.

## EXIF

`0x7E3E7F13` sets the description pointer to object +1448. It passes
32 bytes, a terminator flag and `0x7E54FD12` to `0x7E3EA182`. The helper
fills with spaces, copies up to the first NUL, then zeroes byte 31.
The text immediately following the stock string belongs to Software.
The directory entry at `0x7E54D04C` specifies ASCII tag `0x010E`,
count 32 and offset 1448. Four callers of the serializer at `0x7E3E6E29`
use `[d2,d3,a2,a3],40`, matching its return at `0x7E3E749D`.

The native initializer wrote `OLYMPUS DIGITAL CAMERA` with space padding
and a final NUL, preserving both neighbouring bytes. The serializer
returned with the original stack pointer. Comparing the whole 128 KiB
output area with a second run using a marker found no differences
outside the single 32-byte description. This is an in-memory fixture.

## Reproduce the routine checks

With `third_party/om-emu` at the submodule commit and the local Node
runtime in `build/node`, run:

```sh
python3 -I tools/fetch.py e-p5
python3 -I tools/oe.py unpack firmware/OLY_E_108_1800_0000_0000.BIN
../.pen-heavy-tools/heavy.sh build/node/bin/node --test --test-reporter=tap --test-name-pattern='E108:' emulator/check_pen.test.mjs
```

All four tests passed with no skips. Nine damaged EXIF controls changed
the default string, destination, width, termination, padding loop or one
of the four directory fields. Changing the loop to write one extra space
left the TIFF intact but damaged the guard byte. Ten damaged key controls
changed the dispatch target, release value, thresholds, key records,
polarity or group width. Each failed on the damaged image.

The first mutation run missed the neighbour check, a skipped ADC result
initialisation and a stop one instruction into the key emitter. The
overrun control, nonzero initial register and dispatch target check caught
all three. The rerun caught 16/16 EXIF and 28/28 key mutations. No
function scored above 30 on CRAP (maximum 15.55, `serialize`).

## Stills integration: BODY 1.L

This emulator probe combines [1.C aspects](issue-156-e-p5-aspects.md),
[1.K films and Drive](issue-153-e-p5-film-looks.md) and
[1.E recorded names](issue-154-e-p5-film-name-exif.md).
It is an intermediate check, not the full E-P5 2.7 release.

The three parents share the BODY string and format pointer. The
builder keeps one copy and assigns `1.L`. The remaining operations
include the full 1.K Drive bank and the relocated 1.E writer. The
builder checks all three JSON hashes, then rejects overlapping writes
and writes into the original bytes used by any multipart copy, even
across blocks. The earlier proposed EXIF site is a negative control.

An independent reconstruction checked all 224 operations against
stock, including 32,211 distinct destinations and 15,272 distinct
copy-source bytes. The sets are disjoint. The 30,759 changed bytes
give these decoded digests:

| Region | SHA-256 |
|---|---|
| MAIN | `b8d8891520559804ab1fa7dc4a4af79a87c3892f8b468a0653c7dcc4e79e1405` |
| Resources | `002b6dfc29ad2ef541e5939c08820eb9d7e21092d0856cbff5745d3cc5a40f2d` |
| MAIN, `0x7E128010` to `0x7E130000` exclusive | `cd4345895c291dae0d29f4e7ca09fad6e074b874f8148c8883efc7f408c9c520` |

## Builds: reproduce and rebuild

| Build spec | Firmware SHA-256 | Pinned | State |
|---|---|---|---|
| `builds/e-p5-v27-stills.json` | `80dec64cca6321f70bc6b09e57f85d2e5d90797aee385d640150b5195b77e0d1` | no | built; emulator only |

The 16 packed routine tests passed with no skips. The first restart
trial selected ART 5 variant 1 and 65:24, then committed settings and
restarted from flash alone. The first live origin was `(0,122)`, but
Picture Mode was Natural. The 4,608×1,704 JPEG used Natural processing
and the stock description. The trial failed its TRI-X 400 expectation.

The emulator inherited a 64 KiB MODE snapshot from the E-PM2.
On the E-P5, `0x7E140EB8` sets a 64 KiB EEROM extent starting at
`0x6040D764`, while `0x7E140F26` sets **128 KiB** for MODE at
`0x6041D764`. The shorter snapshot omitted Picture Mode at
`0x6042E294` but retained the variant at `0x6041D7DF`. The corrected
generator uses both native lengths and rejects wrong-sized snapshots.
The guest still commits the settings itself. The subsequent two boots
receive only the flash pages, with no RAM injection.

On both fast and ordinary starts the unchanged 1.L image restored
ART 5 variant 1 and 65:24. The first JPEG selected mode 74 and
the 512-byte TRI-X curve at `0x7E12DC00` and saved `TRI-X 400`.
With RAW selected before ART 5 the first shot after each restart
saved an ORF and JPEG with that same description. The ORF stored
`07 01` and `(0,876,4607,2579)`, the JPEG `07 07` and
`(0,0,4607,1703)`. The two boots produced byte-identical ORFs
and byte-identical JPEGs. The guest returned review rectangles
720 × 265 twice and 720 × 130 once. These are intermediate scaler
outputs. A separate Natural JPEG trace found that the guest passes
720 × 264 to review. ART uses a different path. Neither measurement
shows encoded pixels.

For ART 5, `0x7E737593` returns the 720 × 265 rectangle to both
callers (`0x7E77DA0F` and `0x7E77DA35`). Only the second call
calculates 720 × 130. `0x7E7393B9` writes two horizontal segments
from x=0 to 719 at y=175 and 304 at context +288, and reads aspect
7 from `0x1112`. With 4:3 it clears the segments. No guest CPU read
of these 32 bytes through either alias was observed before live view
resumed. These segments do not establish the displayed ART crop.

Stock 1.8 restored ART 5 variant 1 and portrait 3:4 from flash alone.
The stock filter changes the video buffer every four VSyncs. On the
ordinary path the last change was 61 ms before the deadline, so the
last 100 ms showed only one address. The stock ART 5 check requires
the measured counts below, agreement between guest waits and IMG
completions, three buffers in the last four changes and intervals of
66.732 ± 3 ms. A repeated OSD commit does not count as a change.
Other modes and modified images still require full-speed preview.

| Stock ART 5 | MOV wakes | IMG completions | Combined commits | Video runs |
|---|---:|---:|---:|---:|
| Fast | 201 | 102 | 112 | 44 |
| Ordinary | 192 | 96 | 102 | 46 |

The first five packed groups passed 35 named checks: update 2,
routines 16, panels 4, crops 6 and shots 7. There were no failures,
cancellations, skips or TODOs. With the installed firmware intact, the
stock updater accepted 1.L and the 1.L updater restored stock. The
damaged card failed without a firmware write. All nine JPEG choices
and wrap kept earlier files intact. The six English labels, faster
previews and Drive restriction passed together with the name hook.
This is still a subset of 2.7.

### First paired shot after restart

The expanded gate initially passed 43 of 44 checks. Its first-shot
test incorrectly required the TRI-X curve at every luminance lookup.
After the correction below, the packed gate passed **44 of 44**:
update 2, routines 16, panels 4, crops 6, shots 7, RAW 6 and banks 3.
There were no failures, cancellations, skips or TODOs. The 1.L image
hash was unchanged throughout. The first-shot check caught 41 of 41
mutations, including every omitted, duplicated, substituted or swapped
processing step and a changed final byte in either curve. No changed
function scores above CRAP 30 (`raw-capture.mjs` `checkFile` 9.02,
`recording.mjs` 6.32, `banks.test.mjs` `restart` 5).
I selected RAW before ART 5 variant 1, then the last aspect (3:4 on
stock, 65:24 on 1.L). After committing MODE and discarding RAM, I
traced both startup paths on each image. All four traces had the same
sequence at the return from the Y selector (`0x7E232C1C`):

| Stage | Caller return | Mode | Stock pointer | 1.L pointer |
|---|---|---:|---|---|
| Before RAW start | `0x7E22F7E6` | 3 | `0x7E448AC0` | `0x7E448AC0` |
| Between RAW start and strip lengths | `0x7E22F7AD` | 3 | `0x7E448AC0` | `0x7E448AC0` |
| Between ORF and JPEG serialisation | `0x7E22F7AD` | 74 | `0x7E448AC0` | `0x7E12DC00` |

The replay checks the exact interleaving with the RAW driver, strip
length collector and both TIFF writers, including their record types.
It hashes all 512 bytes at every selection. Natural must match
`76f69fe0a6600ea815a48595f8f970a08ea06a1933cc63870c0ed2e4b7d8a8e7`;
the last pass on 1.L must match the E-P1 TRI-X curve
`ebaef70b61490c66117cdfc2117ac4bbc80f55637c4c813d26d399a4b080d158`.
Both 1.L source records contained the film white balance, monochrome
matrix, 120 wheel bytes and ten gain words. The 1.L ORFs matched
byte for byte across startup paths, as did the two JPEGs.

The separate stock 3:4 control passed the file checks on both paths
but did **not** produce byte-identical files. Nine bytes at offset
16,404 in the ORF and 15,888 in the JPEG matched a difference at
source record +11,232: all zero on fast startup and
`44 9e 04 60 c4 9c 04 60 01` on ordinary startup. These bytes precede
CMIO. Their purpose is unknown. The 1.L test compares the complete
files without masking those bytes.

The builder needs Python 3 and the three reviewed JSON files under
`builds/`. No assembly step is needed after rebuilding the parents.
The emulator requires the pinned `third_party/om-emu` and local
`build/node/bin/node`. The integration JSON has SHA-256
`57c96863d24605a04dcc23c5d0dfdc5f8fff22929bc12d3853a7378d3db9024d`.

```sh
python3 -I tools/fetch.py e-p5
python3 -I "research_notes/E-P5 integration/build_stills.py" builds/e-p5-v27-stills.json
python3 -I "research_notes/E-P5 integration/test_stills.py"
python3 -I emulator/gen_e108.py
../.pen-heavy-tools/heavy.sh python3 -I tools/make.py builds/e-p5-v27-stills.json
python3 -I emulator/test_e108.py
../.pen-heavy-tools/heavy.sh python3 -I emulator/check_e108.py build/e-p5-v27-stills/card/DCOLYMP/E1089999.BIN
```
