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
IMG bypass and synthetic API replies. The lab supplies the first-stage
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
The lab models controller callbacks, not a physical H8. It also assumes
external power and declines quick start at the early OK read. The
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

The E101 battery override also needs replacing. The E108 classifier
at `0x7E1422F5` never returns the forced `0x100` for a ten-bit sample.
With the override removed, ADC input 0 at 745 gave class `0x200` and
level 50. At 512 the guest reported level 1, error `0x1D001009` and
no MOV wakes. With OK released and input 745, the native fast path
submitted the stream at 139 ms without the ordinary queue 113 start.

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
