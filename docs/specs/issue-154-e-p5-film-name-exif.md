# E-P5 recorded film names in ImageDescription

BODY 1.E is a standalone emulator probe on the E108 1.8 residency
base. It uses the six English film names in ART order. On this probe
the camera still offers the original ART names and processing.

## Where the name comes from

The E-PL8 camera saved ORFs with a zero first ART pair (`0x0529`)
and a meaningful full pair (`0x052F`). E108 has its own way of
producing this result. `0x7E3ECD83` constructs the two pairs in the
record at +3554 and +3722. `0x7E3EF4D4` selects the output format.
Its helper `0x7E3EFC7B` clears the first pair. For RAW, job +112
is 3 and record +17376 is 2. The helper can return without rebuilding
the first pair. A JPEG takes a separate path.

Use the recorded Picture Mode at +17471. The stock Natural and ART 1–8
JPEG series had 3 at +17448 for every shot. That field cannot select
the name. For modes 100, 102, 104 and 105 require variant 1 at +18147.
The other two modes have no variant requirement. Require the full
effect pair below and the same first pair for JPEG, or a cleared first
pair for RAW.

| Mode | Name | Effect | Strength |
|---:|---|---:|---:|
| 100 | LEICA M | 2 | 1280 |
| 101 | PRO-MIST | 1 | 2304 |
| 102 | ORANGE & TEAL | 3 | 1280 |
| 103 | EVERYTHING | 4 | 1280 |
| 104 | TRI-X 400 | 6 | 1280 |
| 105 | CINE 800 | 5 | 2304 |

## Where the name is written

All four direct callers of `0x7E3E6E29` use a 40-byte frame saving
`d2,d3,a2,a3`. The first data copy ends at `0x7E3E7471` with `a2`
2,644 bytes beyond its start. The description at +1448 is therefore
1,196 bytes behind `a2`. Compare all 32 bytes against the stock
template, including nine spaces and the final NUL. Only an exact match
can be replaced. Leave the source intact for the next file. Replay
the displaced eight bytes and rejoin at `0x7E3E7479`.

The linked code and strings occupy `[0x7E12F480,0x7E12F62A)`. The
1.K Drive directory ends at `0x7E12F440`. The initial proposed site
`0x7E12F400` would have overwritten its last 64 bytes. An audit of
the 1.C, 1.K and revised 1.E specifications, including multipart copies,
found 12 shared BODY bytes and no other shared destinations. Only
the version letter differs. No destination intersects a copy source.
This is a layout check, not a combined boot.

## Replays

`emulator/e108/description.mjs` compares the source and complete
TIFF buffer with the stock writer on the same input. The fixture
sets the diagnostic level to 1: the level-2 logger otherwise queries
the RTOS task outside this routine lab. The firmware supplies the
description template, effect fields and output type. Controls change
every template byte separately, contradict either effect pair and
exercise alternate variants and reused source records.

The bracket selector at `0x7E3EFD11` walks 20-byte entries from
+18162 and resolves Custom through the following byte. The RAW Data
Edit block at `0x7E6107CF` reads Picture Mode and, for Custom, `0x9D11`.
The routine fixture supplies getter replies and stops after the guest
stores the variant at `0x7E6109A9`. This covers the selection block,
not the complete playback interface.

The revised routine run compared 179 writer calls with the original
instructions restored for each reference. These include 18 bracket
and 18 RAW Data Edit selections, each covering nine modes directly
and through Custom. Restoring the stock branch while retaining BODY
1.E, or damaging the code, pair table, template or names, failed the
installed-code check.

`emulator/e108/description.test.mjs` uses Live Control and the shutter
in a running guest. It checks recording replies, return to moving
video, APP1 dimensions, the actual description tag and the hashes of
all earlier files. Stock and 1.E each saved nine consecutive
4,023,296-byte JPEGs. Only 1.E ART 1–6 had film descriptions. Natural
and ART 7–8 retained the default. The emulator does not establish
sensor image quality.

### RAW recording boundary

E108 installs `0x7E5C390F` on IRQ 100 at `0x7E5C3800`. Setup
`0x7E5C39AF` saves the descriptor at `0x605FC678`. Registers at
`0x9A000000` receive the input and output addresses at +0x84 and
+0x8C, capacity in 32-byte units at +0x94, direction at +0xC0,
geometry at +0x104 and strip height at +0x108. The last write is
1 to +0x48 after releasing reset. The interrupt handler at
`0x7E5C3B59` masks status with +8 and acknowledges at +4.

For encoding, status 4 sends `0x7E5C3C52` through `0x7E5C3CB8`
to sum the strip sizes from +0x140, writing the individual sizes
through descriptor +12. If the sum fits, it replaces descriptor +8
and clears +54. Overflow or status 8 sets +54 to 35344. The routine
at `0x7E5C392A` waits for the guest event and reads that result.

### Saved ORFs and paired JPEGs

On stock and BODY 1.E, `OK DOWN DOWN DOWN LEFT LEFT OK` selected
quality `(4,1)` and Natural produced one ORF. Selecting ART 1 changed
the tuple to `(1,1)` without another quality selection. Each ART 1–8
release wrote an ORF followed by its JPEG. Both runs finished with
17 files on a 240 MiB RAM card. Each step checked the paths and hashes
of every earlier file, both recording and review replies, the resumed
stream and recent DISPLAY buffers.

The guest supplied descriptor `0x604B8740`, input `0xA0A1C200`,
output `0xB63A6240`, capacity 25,776,128 and strip directory
`0xBDA5CA98`. The model returns one synthetic byte per pixel after
5 ms, raising IRQ 100 through the programmed mask. The guest
acknowledged it, stored 16,110,080 bytes and produced a 17,568,256-byte
ORF (4,640 × 3,472, 12 bits) and, for ART, a 4,023,296-byte JPEG.
This exercises the recording path and metadata, not RAW compression
or sensor pixels.

The ORFs cleared `0x0529` and retained the effect in `0x052F`. The
JPEGs retained both. On 1.E both files received the same film name
for ART 1–6. Stock, Natural and ART 7–8 retained the default description.
The checks compare all 32 description and Software bytes, the recorded
mode and variant, both ART pairs, crop tags and all 5,764 bytes of the
ORF `0x0635` CMIO against the record at +11,412. Each serialisation
left its 20,000-byte input unchanged.

An error interrupt (status 8) produced **a file despite error 35344**.
Its strip claimed the full capacity and the file was 27,234,304 bytes.
The success check rejects it. In a separate guest replay, the handler
accepted exact capacity, rejected one byte over and `0xFFFFFFFF`, and
gave the error bit priority when both bits were set.

The damaged-file controls change the strip length, both ART pairs,
the bottom crop edge, the last CMIO byte and the description terminator.
The recording controls require two writers before the matching reply,
reject interleaved or failed replies and reject a frozen video buffer.
RAW Data Edit also checks the target and save mask of the guest call
before answering the setting getter. The first instruction at the
getter copies `d1` into `d3`, so the argument values alone cannot
detect a breakpoint placed one instruction late.

## Builds: reproduce and rebuild

| Build spec | Firmware SHA-256 | Pinned | State |
|---|---|---|---|
| `builds/e-p5-v27-description.json` | `ef3186e7665d5c378bf86072a2a6ddaa6fc89cee16775d06aa04a1b2024cfdb0` | no | built; emulator only |

The builder requires the decoded E108 1.8 MAIN, the 1.R residency spec
and `build/toolchain/bin/mn10300-elf-{as,ld,objcopy}`. It verifies all
three hashes (MAIN, parent JSON and linked bytes), displaced instructions
and the empty destination. The four-operation JSON has SHA-256
`be3934302c6ccd9e27406274e54b78522f57c0f47c79dc058903ee8e1341f23f`.

```sh
python3 -I tools/fetch.py e-p5
python3 -I tools/oe.py unpack firmware/OLY_E_108_1800_0000_0000.BIN
python3 -I "research_notes/E-P5 film name EXIF/build_desc.py" builds/e-p5-v27-description.json
python3 -I "research_notes/E-P5 film name EXIF/test_desc.py"
../.pen-heavy-tools/heavy.sh python3 -I tools/make.py builds/e-p5-v27-description.json
python3 -I emulator/gen_e108.py
E108_DESCRIPTION_IMAGE=build/e-p5-v27-description/card/DCOLYMP/E1089999.BIN \
  ../.pen-heavy-tools/heavy.sh build/node/bin/node --test --test-concurrency=1 --test-reporter=tap \
  emulator/e108/description.test.mjs emulator/e108/raw-engine.test.mjs \
  emulator/e108/raw-result.test.mjs emulator/e108/raw-capture.test.mjs \
  emulator/e108/recording.test.mjs
```
