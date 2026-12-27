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
