# E-P3 emulator: keyboard sessions and screen captures

The [E085 boot lab](issue-175-e-p3-emulator-parity.md) runs both processors from reset using the camera's firmware.
`emulator/ep3.mjs` adds a terminal session. Each run starts fresh. No image is written to a camera or SD card.

## Run

From the repository root, with Node as `build/node/bin/node` and the `third_party/om-emu` submodule present:

```sh
python3 -I tools/fetch.py e-p3
build/node/bin/node emulator/ep3.mjs --help
build/node/bin/node emulator/ep3.mjs MENU DOWN OK MENU
build/node/bin/node emulator/ep3.mjs MENU HALF CUSTOM INFO HALF INFO OK
build/node/bin/node emulator/ep3.mjs OK UP RIGHT OK OK LEFT
build/node/bin/node emulator/ep3.mjs SHUTTER
build/node/bin/node emulator/ep3.mjs --state build/ep3-settings.json MENU OK UP OK DOWN OK MENU
build/node/bin/node emulator/ep3.mjs --state build/ep3-settings.json
build/node/bin/node emulator/ep3.mjs -i
```

On the shared build machine, run scripted emulator sessions through `../.pen-heavy-tools/heavy.sh`.
`-i` reads a line of space-separated keys at a time, then `quit` to stop. Use `--bin PATH` for a local E085 image.
`--out DIR` selects the output directory; the default is `build/ep3-session`. Use a new directory to keep a previous run.
Screens are numbered from `000-BOOT`. Each step prints the GUI state, Image Aspect and Picture Mode codes,
draw count and SHA-256 of the visible bytes of the 8-bit overlay plane.

The PNG combines the firmware's overlays over a flat video substitute. The PGM preserves the 8-bit palette
indices. The stock update lacks the camera's menu backgrounds. The lab does not simulate light entering
the lens, real photos, touch input, card write timing or a complete power-off sequence.

The default card is a 64 MiB FAT16 image with an empty `DCIM` directory. `--card DIR` builds that image
from an 8.3 folder tree and adds `DCIM` to the copy if absent. All writes stay in memory. The card is
new on each boot. `--state FILE` separately preserves the flash writes and MODE/EEROM RAM banks using
om-emu's power-off substitute. With fresh settings the sequence above selects 16:9 (code 3) instead of
4:3 (code 1). The second process checks the result via the firmware's getters.

The RAM restore happens at the first bank save (`0x6E63112A`). In two stock boots this came
at 12.24 and 12.01 ms, **after** stabiliser initialisation (`0x6E738C37` at 7.91 and 10.20 ms).
Reading a setting back on the shooting screen cannot prove it was available to the boot-time
stabiliser hook. To test that path, let the guest save the restored banks once, then boot again
with only the resulting flash pages. The menu route for the Image Stabilizer row is
`MENU DOWN RIGHT DOWN RIGHT`. Omitting the second DOWN opens the drive and self-timer row.

`probes.test.mjs` redirects the call at `0x6E7094A5` through a parameter read in scratch RAM,
then jumps to the original controller initialiser without changing its type. These were the
five pairs of values at that call and on the shooting screen (setting 425, tag `0x3151`):

| Boot | Controller init | Shooting screen |
|---|---:|---:|
| Empty settings | 0 | 1 |
| After selecting OFF, with RAM restore | 1 | 0 |
| Saved flash only | 0 | 0 |
| After selecting I.S. 1, with RAM restore | 0 | 1 |
| Saved flash only | 1 | 1 |

The early getter can read a committed setting. The empty-bank default and the effect of a
physical power-off still need camera evidence.

## What runs

- `frames.mjs` supplies the missing mechanism notifications. Command 7 registers a secondary callback at
  packet +44. Each display tick posts bits `0x2000` and `0x8000` separately; `0x6E78BA9F` stops them before
  the packet is released. The firmware wakes MOV_TASK and replies to TAKE_FUNC `0x19` itself. `takeFake: []`
  stays in force. The observer matches the queue 113 request to a successful reply with the same event ID.
- For each stream frame, the lab supplies a valid sample by clearing bit 15
  of the 16-bit response at `*(packet + 28) + 258` before posting either
  callback. The guest sets this bit at `0x6E78A739` when `0x60576C78`
  is 1 (internal pause, `0x6E786B71`). Resetting the pause flag alone
  does not clear the previous sample. `0x6E78A74F` copies the word to
  frame offset +20; `0x6E8A8229` stores it in the MOV record. With
  bit 15 set, `0x6E89ADAA` skips the pending live-view start. The lab
  preserves all other bits and leaves the firmware's pause check in place.
- The lab supplies empty-scene completions on face IRQ 110, no-lens sync completion, stationary lens readings
  for the AF command 8 query and AF statistics events `0x400` / `0x800`. These are timing and input models;
  the lab cannot judge actual focus or face detection accuracy.
- `session.mjs` requires the shooting display (GUI `2/3`), image buffer, frame wakes, SD reads and the
  firmware's mount flag at `0x6059C92C`. With restored settings, the stock INFO cycle can also start on the
  histogram (`2/4`) or image-only (`2/9`) display. GUI `1/5` is a warning, not proof of live view. On return from
  MENU the small card can trigger an AVCHD warning. Allow the firmware time to clear it and restart AF.
- For group 6 (the key ladder) and OK the host posts switch samples to `0x6E710BA8`, wakes the key task
  and observes both edges at `0x6E7108F9`. OK shares group 7 with other switches: change bit 0 only, active low.
  With the lens interlock released, `CUSTOM` (event `0x0B`) opens the stock Live Guide panel. INFO shows its
  six icons, HALF returns to shooting and OK opens the Live Control panel. The physical Fn1/Fn2 mapping
  remains unverified.
- `PLAY` is group 6 bit 3 (`0x87`), `ERASE` bit 2 (`0x84`). The table at `0x6EE40440` maps
  the former to events `0x43/0x44`, and `0x6EE40460` maps the latter to `0x4B/0x4C`. The name table
  starting at `0x6EE461D8` for event `0x43` identifies them as PLAY and DEL respectively. Earlier
  replays had the two keys reversed.
- While Live Control opens, `4/9` shows the icons but ignores UP. Let it settle to `4/2` before the
  next key. From fresh settings, `OK UP RIGHT` selects Muted (3) instead of Natural (2). Both cursor
  parameters `0x3162` and `0x92B2` go from 11 (white balance) to 169 (Picture Mode). `OK OK` closes
  and reopens on Muted. LEFT restores Natural. Check the two cursor values, Picture Mode through both
  getters and the rendered RGB screens. On exit the 4-bit layer can still show a full-screen AVCHD
  warning when the GUI state is already `2/3`. Allow the firmware to repaint before recording the result.
  With the bounded wait, the two exits in `OK UP RIGHT OK OK LEFT RIGHT OK` gave byte-identical
  PGM and PNG files within each of stock and BODY 1.10. Between images only the IS icon differed:
  408 pixels in the strip (x 578–612, y 65–83), 716 on exit (x 577–614, y 64–85).
- At idle, read Image Aspect through setting 392 and compare it with parameter `0x3081`. Read Picture Mode through 169.
- Read the option list via the pointer and count in the mode-controller record at `0x6EA170A0`. For each code,
  run E085's width and height routines (`0x6E8E97A2`, `0x6E8E97B6`, class 0). The five stock choices must keep
  their order and dimensions, including **code 9 = portrait 3:4, 2272×3024**. This checks JPEG size selection,
  not encoded output. The check also exercises native medium and small classes, size labels, page pointers,
  wrap limits, three AF/face windows, five ratio tables and both LCD rectangles. If extended, the list must
  add all four choices in order: 5:4, 2:1, 21:9 and 65:24. Check the same geometry for all nine.
- All 256 palette registers at `0x9A900400` match the guest's table at `0x606056F8`. Masking indices
  to seven bits as on the E-PM2 loses the E-P3's colours. Screen checks hash the RGB result independently
  of the raw plane hash.
- `screen.mjs` reads the enable bits written by `0x6E890565` to `0x9A900030`. A disabled layer can retain
  a stale address. From bottom to top the model shows the AF/face plane (img3), two 4-bit overlays and
  the 8-bit overlay. The guest loads the eight img3 colours at `0x9A900380` via `0x6E8906F6`. The model
  treats index 0 as transparent and doubles 360×240 visible samples to 720×480, skipping the padding in
  each 448-byte row. Exact blending and placement on the physical display have not been checked.
- Stock 1.6 keeps img3 enabled even when all 107,520 bytes are zero. A nonzero shadow alone does not
  prove that an AF box is visible. At idle the test calls the guest rasteriser `0x6EFBDB76` with one
  32×24 target, checks 208 source samples (832 green display pixels), calls the native clear routine
  `0x6EFBDB5A` with the displayed buffer ID and verifies the original shooting screen hash.

## Shutter and camera switches

E085 does not use the E-PM2's two shutter pins. UI_IN reads the following inputs at boot:

| Input | Firmware path | Lab level |
|---|---|---|
| Half-press | System port 1, group 1 key `0x100`, IRQ 120 → `0x6E7126B2` | High until pressed |
| Full press | GIO `0xA0`, group 2 key `0x101`, callback `0x6E711D1B` | High until pressed |
| Card | System port 2, key `0x1506`, checked at `0x6E7BE0F8` | High with a card, low without |
| Lens | System port 4, key `0x121C`, and GIO `0xBE` | Both high for a body with no lens |
| Internal flash | GIO `0x05000011`, group 10 key `0x1215` | High (folded down) |

The inherited `attachCard` pulls GIO `0xBE` low. On E085 the lens driver reads this pin at `0x6E7308FB`.
Leaving port 4 low produces lens trouble `0x21` at `0x6E720E33` even with free card space. Leaving the
flash raised without charging it takes the `CHARGE_STATE_NG` branch at `0x6ECA5E24`. The lab sets switch levels
before boot and lets the firmware check these conditions.

`HALF` holds the first contact for 80 ms. `SHUTTER` holds it for 850 ms and closes the second from 400 to
700 ms. The host posts the GIO callback with the corresponding edge descriptor (`0x6E910378` or
`0x6E910384`). The guest samples the pin and debounces release. Both the key scanner and the application
event hook at `0x6E85BED5` must see `02000100 → 02000101 → 02010101 → 02010100`.

When the AF driver stops, the `0x400` callback changes state 3 to 1. The `0x800` callback then takes the
branch at `0x6E7D4ABE`. Post the main completion there: a timer can expire before the guest services
the two interrupts, leaving the stop wait at `0x6E7D44A4` to time out after two seconds.

Stock sends commands 0 and `0xB` to TAKE_MAIN (queue 109), pauses live view using TAKE_FUNC `0x1B`
(queue 113) and sends command 7 on release. With the flash raised and uncharged, the same replay must
reach the charge guard without submitting `0xB` or `0x1B` or creating any files in `DCIM`.

### Still capture and card writes

The lab supplies mechanism events for command 7. These timings and the order of secondary interrupts
are assumptions. The packet, callbacks and mask come from the firmware:

| Stage | Primary / secondary | Mask | Replay |
|---|---|---|---|
| StlRdy2 | `6E792DD7` / `6E792DB4` | `00440000` | Bits 22 and 18. Complete one frame after the matching successful pause reply. |
| StlTake | `6E792F12` / `6E792F2E` | `2144C080` | Bits 29, 7, 22, 18, 14, 24 and 15. S-CAM completes after one frame. |
| StlEnd2 | `6E7930DA` / `6E792F2E` | `2144C080` | Only the primary runs. The packet is reused; repeating the exposure interrupts caused `0x25000E06`. |

The secondary events start at 1 ms and are spaced 2 ms apart. The two `rol d3` instructions at
`0x6E8F54B9` and `0x6E8F54C1` use the same carry handling as `0x6E8F54CC`: the following 24-bit
right shift discards the incoming bit. `0x99400000` stores the guest's JPEG register writes.

The AE driver submits command 7 with callback `0x6E8787C1`. Its statistics
buffer may still contain `FFFFFFFF` after HALF. On stock, moving the first
Fn press by 3 ms exposed this as a swing between −3.0 and +3.0 in M.
Before the 16.683 ms callback the lab supplies a fresh dark scene in the
active 18×18 cells of plane five. The row stride is 32 words. The DMA
test starts with a full `FF` buffer and checks every byte, including the
padding and other planes. It also checks the null descriptor, reused
packets, wrong grid sizes and out-of-range addresses. It caught 24/24
mutations after checking for a second completion. Maximum CRAP was 18.

S-CAM normally completes commands 3–127. The E-P3 also submits command 134 at `0x6E877882`.
The allocator at `0x6E87861F` has two slots at `0x60601804` and `0x6060199C`. Without the completion
both stay busy and the third shutter press raises `0x0E000003`, even on unmodified stock. Post the
packet's callback `0x6E8787ED`; the firmware then clears byte 406 of its own slot at `0x6E87880E`.

The fourth exposure failed even on stock: the directory write returned success but the guest
retried it four times, returned `0x1418` and logged `0x1E001002`. The SD callback at `0x6E7BF223`
checks both response words at +44 and +48. The inherited card model only supplies the first.
On reuse, +48 held `0x6E7A44C4`, which the driver interpreted as error bits. The lab now zeroes
that second word before issuing a block transfer. The card can still write a fresh error there or
return a failure status. Six consecutive stock shots then returned to shooting with six files.

The test follows TAKE_MAIN through states 12–17 and back to idle with zero pending flags, matches
the capture, pause, recording (queue 88 command `0x10`), resume and release replies by event ID and
checks the return to shooting after review. It reads the FAT chain of `/DCIM/100OLYMP/P1010001.JPG`
and follows the APP1 TIFF pointers to ImageDescription and PixelXDimension/PixelYDimension.
**Only the container and metadata are verified.** The virtual card receives real guest writes, but
there is no sensor or JPEG engine. The stock 4:3 file had a 4032×3024 EXIF record and no encoded scan.

### Playback controls

On an empty card PLAY showed “No images recorded”. After a capture the guest entered the same GUI
state (`6/5`) but requested 130 sectors from the start of the new file and displayed “This image
cannot be played back”. The two screens have different RGB hashes. ERASE opened the single-image
confirmation with Cancel selected. MENU cancelled it and HALF returned to shooting. This exercises
file lookup and the error display, not successful decoding.

For a positive control, install `cjpeg` (libjpeg) and run:

```sh
E085_LV_INTEGRATION=1 E085_CJPEG=cjpeg ../.pen-heavy-tools/heavy.sh build/node/bin/node --test --test-name-pattern='stock E085: PLAY' emulator/e085/session.test.mjs
```

The test keeps the guest's APP1 segment and supplies a 4032×3024 JPEG scan of three coloured bars
in the space the guest allocated. PLAY then showed `4:3`, `LN` and `100-0001` (`6/8`). INFO showed
the shooting data including `Natural`, `ISO 200` and `4032x3024` (`6/11`). The display model still
shows grey instead of the bars. The diagnostic did not return to shooting on HALF from this INFO
screen. Only the two metadata overlays are verified in this case.

## Screen-aid probe

Run with the repository's MN10300 toolchain:

```sh
build/toolchain/bin/mn10300-elf-gcc -Os -ffreestanding -mno-mult-bug -nostdlib -Wall -Wextra -Werror -Wl,-Ttext=0x6ea6d000,-e,_marks,--oformat=binary emulator/e085/marks.c -o build/marks-raw.bin
E085_MARKS=build/marks-raw.bin ../.pen-heavy-tools/heavy.sh build/node/bin/node --test emulator/e085/marks.test.mjs
E085_MARKS=build/marks-raw.bin E085_LV_INTEGRATION=1 ../.pen-heavy-tools/heavy.sh build/node/bin/node --test --test-name-pattern='E085 marks yield' emulator/e085/session.test.mjs
```

The first test runs the probe in isolation. It uses the proposed 1600-byte YUYV pitch, the 448-byte
img3 pitch measured on stock and a private output plane. It checks a two-direction edge against
thresholds 24, 40 and 64, zebra at 220, 235 and 250, zebra priority and a two-cell guard on all
nine centred LCD rectangles. Each cell covers 2×2 samples on img3 and 4×4 pixels on the TFT.
An empty AF layer permits drawing. A mark in its last visible pixel prevents any output until
cleared. The probe must leave the AF bytes and the output padding intact.

The second test boots stock 1.6 or `E085_REPLAY_IMAGE` (also checked with BODY 1.10). At idle it puts an
edge and a highlight in the displayed img1 buffer and checks both sets of four output bytes. Use
the displayed shadow and register, not the flip index: on stock the index was 1 while slot 0 was
on screen. The guest draws a green AF frame on its own img3. The probe must leave both planes alone
until the guest clears that frame. The test restores the video and scratch memory after the calls.

This is partial coverage. The video and test palette are synthetic. The probe does not
change the live guest's display registers or select settings. The real video layout, buffer handoff
under concurrent AF updates, menu controls and integration into a 2.7 candidate still need verification.

## Tests

`tools/make.py` invokes `check_e085_lv.mjs` on its private snapshot before staging.
The interactive part runs on the stock control and on the candidate. It checks
geometry, navigates to Image Aspect, compares the native pages in RGB, wraps
both ways and selects portrait 3:4. The guest must return to shooting, write
`P1010001.JPG` with 2272×3024 in the EXIF directory and return from review
without changing the setting. This requires no external JPEG encoder.
`photo.mjs` checks the APP1 boundary, directory lengths, unique tags, types and
counts before reading the dimensions and primary description. A damaged control
changes the reverse wrap limit at `0x6F0F1ACA` to skip portrait.

The first combined run exposed a side effect in the older direct-call check.
It removed S-BATT and never restored it. Stock and BODY 1.10 both logged
`0x1d001009 from 6e733ed9` on the first MENU press at about 5089 ms.
The classifier still runs natively for both test inputs, but the emulator now
restores its power supply before resuming the guest. The replay still refuses
any new firmware error. The stock CLI test checks five fixed RGB hashes as
well as equality between control and candidate.

The focused staging run passed all six selected tests. For `check_e085_lv.mjs`,
`lv.mjs` and `replay.mjs`, Node reported 99.74% line, 92.17% branch and
100% function coverage. Maximum CRAP was 20 across 54 functions, with none
above 30. The tests detected 14/14 replay and 7/7 power-supply mutations.
The four booted tests in `probes.test.mjs` passed separately. Instrumenting
that test file directly gave a maximum CRAP of 6 across 16 functions;
the early IS checks detected all four targeted mutations.

```sh
build/node/bin/node --test emulator/e085/screen.test.mjs emulator/e085/session.test.mjs emulator/e085/photo.test.mjs
E085_LV_INTEGRATION=1 ../.pen-heavy-tools/heavy.sh build/node/bin/node --test --test-concurrency=1 emulator/e085/session.test.mjs emulator/check_e085_lv.test.mjs
../.pen-heavy-tools/heavy.sh build/node/bin/node --test --test-name-pattern=E085 emulator/check_pen.test.mjs
```

The first command tests the event encoding, error handling, visible plane bounds and aspect checks.
The second also boots 1.6, checks that SD writes create `PRIVATE/AVCHD/BDMV/INDEX.BDM` while preserving
a fixture, cycles all five stock choices in both wrap directions and reloads portrait 3:4 in a fresh process.
It also tests `-i` across three fresh processes: basic → histogram → image only → basic.
The third requires decoded stock MAIN at `build/OLY_E_085_1600_0000_0000/b0.bin`.

For a local image with the stock Picture Mode strip and capture defaults, repeat the two replays:

```sh
E085_REPLAY_IMAGE=/path/to/OLY_E_085_1600_0000_0000.BIN E085_LV_INTEGRATION=1 ../.pen-heavy-tools/heavy.sh build/node/bin/node --test --test-name-pattern='Live Control switches|half-press exits' emulator/e085/session.test.mjs
```

## Film tables

`check_pen.mjs 085` checks settings, TIFF ImageDescription serialisation,
14 still/live ART curve selections, 112 RGB tone selections, 14 saturation pairs and 14 six-axis dispatches.
Expected addresses come from the stock layout. Swapping two valid tone pointers must fail. The BODY format
string selects the 1.8, 1.9 and 1.10 colour expectations. Six-axis checks stop at dispatch.

Use `--verify-looks` to require the selected **contents** as well. The reference hashes cover each 512-byte
Y curve and each sequence of eight RGB triples in column order. They come from stock 1.6, the Portra tables
in 1.8 and the intended Velvia and Tri-X slots in 1.10. These references do not describe a future 2.7 build.

```sh
build/node/bin/node emulator/check_pen.mjs 085 --verify-looks < build/OLY_E_085_1600_0000_0000/b0.bin
```

**Known failure, BODY 1.10:** the selector returns `0x6E948E64` for Pale & Light (71/80), `0x6E949064`
for Light Tone (72/81) and `0x6E949264` for Pin Hole (73/82). The archived build writes the latter two
curves. The strict check rejects Y modes 71, 80, 73 and 82. The selector-only staging check reports
the discrepancy separately. `check_pen.test.mjs` reconstructs MAIN in memory from the spec, verifies the
failure, moves the misplaced edit from Pin Hole to Pale & Light and verifies that the corrected copy passes.

## Research fixtures

The following checks use the research sources at `board/138` (`d4b4284`) in a sibling checkout with
decoded stock blocks and `build/toolchain` installed. They do not create firmware files.

```sh
research=../firmware-138/research_notes
python3 -I "$research/E-P3 site map/aspect_ops.py" build/aspect-ops.json
E085_ASPECT_OPS=build/aspect-ops.json ../.pen-heavy-tools/heavy.sh build/node/bin/node --test emulator/e085/aspect.test.mjs
E085_ASPECT_OPS=build/aspect-ops.json ../.pen-heavy-tools/heavy.sh build/node/bin/node --test --test-name-pattern='nine E085' emulator/e085/session.test.mjs

prefix=build/toolchain/bin/mn10300-elf
"$prefix-as" "$research/E-P3 film name EXIF/desc.S" -o build/desc.o
"$prefix-ld" -T "$research/E-P3 film name EXIF/desc.ld" build/desc.o -o build/desc.elf
"$prefix-objcopy" -O binary build/desc.elf build/desc.bin
E085_EXIF_STUB=build/desc.bin ../.pen-heavy-tools/heavy.sh build/node/bin/node --test --test-name-pattern='E085: EXIF' emulator/check_pen.test.mjs
E085_EXIF_STUB=build/desc.bin E085_LV_INTEGRATION=1 ../.pen-heavy-tools/heavy.sh build/node/bin/node --test --test-name-pattern='on-card EXIF' emulator/e085/session.test.mjs
```

`aspect.test.mjs` runs two guest code ranges (`0x6E8E4C72` to `0x6E8E4DA0` and `0x6E8E9CA9` to
`0x6E8E9D42`) with synthetic full-frame jobs. It checks both aspect bytes, the four inclusive crop
coordinates and neighbouring guard bytes. Both writers passed all three flag combinations on stock
(5 choices) and the extended fixture (9 choices). Changing the stock 16:9 height or restoring the
wrong 2:1 crop branch failed the check. This tests RAW crop metadata calculations, not an ORF file.

The nine-choice replay applies the 333 operations to virtual flash. It extends the reset copy at
`0x6E60190C` to `0x6EA80000`, verifies all 79,500 additional bytes in RAM, wraps in both directions,
selects each code, returns to shooting and reopens the menu on that choice. It checks both mechanism
slots after each shot and compares the new file's EXIF dimensions with the large JPEG size.
One boot completed all nine shots in order `7, 8, 6, 5, 9, 4, 2, 3, 1`, with both slots free
after each exposure. For each of the four extra codes the test opened and closed Live Control
before shooting. The real setting stayed intact. This does not make those codes selectable
in the stock strip: the research fixture still displays a stock alias.
The preview size check calls `0x6EB55B54` with full-size inputs, at the width cap, one pixel
above it and on either side of the rounding boundary. Below the cap the guest rounds to 16×8,
rounding ties up. This tests the size calculation independently of the decoder.

The EXIF example runs the guest serializer with a supplied Picture Mode getter result and core ID.
It compares the full output buffer with stock for 14 modes on each core ID. Only the 32-byte description
may change, and only for CPU 0 modes 102, 103 and 107. The names are the research example's Velvia,
Tri-X and Portra 400. The separate on-card check installs that same example in the booted guest
and uses Live Control and the shutter switches to exercise the real getter and recording path.
All three files had the selected name in the primary TIFF directory and dimensions of 4032×3024.

### Constructor and card probes

```sh
build/toolchain/bin/mn10300-elf-gcc -nostdlib -Wl,-Ttext=0x6ea6d400,-e,init,--defsym=SET_HOOK=0x6e85bef9,--defsym=ENABLE=0x6e85beee,--defsym=STOCK_INIT=0x6f060562,--defsym=PRM_SET=0x6e630db8,--oformat=binary emulator/e085/fn.S -o build/ep3-cursor.bin
build/toolchain/bin/mn10300-elf-gcc -nostdlib -Wl,-Ttext=0x6ea6d800,-e,probe,--defsym=LV_BACK=0x6e89af70,--defsym=OPEN_FILE=0x6e7b7518,--defsym=READ_FILE=0x6e7b75d8,--defsym=CLOSE_FILE=0x6e7b7540,--oformat=binary emulator/e085/curve.S -o build/ep3-curve.bin
E085_FN=build/ep3-cursor.bin E085_CURVE=build/ep3-curve.bin ../.pen-heavy-tools/heavy.sh build/node/bin/node --test --test-concurrency=1 emulator/e085/probe-abi.test.mjs emulator/e085/probes.test.mjs
E085_LV_INTEGRATION=1 ../.pen-heavy-tools/heavy.sh build/node/bin/node --test --test-name-pattern='IS at controller init' emulator/e085/probes.test.mjs
```

`fn.S` replaces the constructor pointer at `0x6F1E9284` in virtual flash. After installing the
callback it restores the caller's return address in MDR before jumping to the original constructor.
Without this step `retf` jumps back into the probe. The callback sets both Live Control cursors to
Picture Mode and pairs a CUSTOM press from shooting with its release, even if the GUI has changed
by then. This checks an event path. The probe does not implement the assignable Fn menu or qualify
the physical Fn buttons.

`probe-abi.test.mjs` runs the two stubs with service breakpoints. It checks the return
address at the correct stack offset for each caller, the two cursor writes, releases arriving
in another GUI state and unrelated keys. For the card probe it checks absent media and files,
repeated calls, read lengths, close failure, magic, flags, range and monotonicity. Equal adjacent
samples are valid. A falling last sample must leave the entire original curve intact.

`curve.S` uses MOV_TASK's first wait after the card mounts to open `C:\LOOKS\ART2.LUT` in mode `r`
and call the firmware's read and close functions. The read requests one byte more than the fixture
to distinguish an exact-length read from a longer file. In a separate file-service trace the guest
read all 722 bytes of `PLAIN-ART6.LUT` and returned zero from close. The curve probe deliberately
accepts only a 528-byte test record with `LUT1`, flags zero and 256 non-decreasing 10-bit samples.
Both booted runs reached open, read and close exactly once. The good record replaced all 256
samples. A decreasing last sample left the original table intact. Both neighbouring tables stayed
unchanged, and the native selectors for modes 69 and 78 returned `0x6E948A64` in both runs.
The probe uses emulator scratch RAM. It does not implement the PENluts card format or a six-slot loader.
