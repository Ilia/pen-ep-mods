# E-P3 emulator: keyboard sessions and screen captures

The [E085 boot lab](issue-175-e-p3-emulator-parity.md) runs both processors from reset using the camera's firmware.
`emulator/ep3.mjs` adds a terminal session. Each run starts fresh. No image is written to a camera or SD card.

## Run

From the repository root, with Node as `build/node/bin/node` and the `third_party/om-emu` submodule present:

```sh
python3 -I tools/fetch.py e-p3
build/node/bin/node emulator/ep3.mjs --help
build/node/bin/node emulator/ep3.mjs MENU DOWN OK MENU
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

## What runs

- `frames.mjs` supplies the missing mechanism notifications. Command 7 registers a secondary callback at
  packet +44. Each display tick posts bits `0x2000` and `0x8000` separately; `0x6E78BA9F` stops them before
  the packet is released. The firmware wakes MOV_TASK and replies to TAKE_FUNC `0x19` itself. `takeFake: []`
  stays in force. The observer matches the queue 113 request to a successful reply with the same event ID.
- The lab supplies empty-scene completions on face IRQ 110, no-lens sync completion, stationary lens readings
  for the AF command 8 query and AF statistics events `0x400` / `0x800`. These are timing and input models;
  the lab cannot judge actual focus or face detection accuracy.
- `session.mjs` requires the shooting display (GUI `2/3`), image buffer, frame wakes, SD reads and the
  firmware's mount flag at `0x6059C92C`. With restored settings, the stock INFO cycle can also start on the
  histogram (`2/4`) or image-only (`2/9`) display. GUI `1/5` is a warning, not proof of live view. On return from
  MENU the small card can trigger an AVCHD warning. Allow the firmware time to clear it and restart AF.
- The host posts switch samples to `0x6E710BA8`, wakes the key task and observes both edges at `0x6E7108F9`.
  OK shares group 7 with other switches: change bit 0 only, active low. Other keys use group 6.
  `CUSTOM` denotes event `0x0B`, not a verified Fn1/Fn2 mapping.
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

## Tests

```sh
build/node/bin/node --test emulator/e085/screen.test.mjs emulator/e085/session.test.mjs
E085_LV_INTEGRATION=1 ../.pen-heavy-tools/heavy.sh build/node/bin/node --test --test-concurrency=1 emulator/e085/session.test.mjs emulator/check_e085_lv.test.mjs
../.pen-heavy-tools/heavy.sh build/node/bin/node --test --test-name-pattern=E085 emulator/check_pen.test.mjs
```

The first command tests the event encoding, error handling, visible plane bounds and aspect checks.
The second also boots 1.6, checks that SD writes create `PRIVATE/AVCHD/BDMV/INDEX.BDM` while preserving
a fixture, cycles all five stock choices in both wrap directions and reloads portrait 3:4 in a fresh process.
It also tests `-i` across three fresh processes: basic → histogram → image only → basic.
The third requires decoded stock MAIN at `build/OLY_E_085_1600_0000_0000/b0.bin`.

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
E085_ASPECT_OPS=build/aspect-ops.json ../.pen-heavy-tools/heavy.sh build/node/bin/node --test --test-name-pattern='nine E085' emulator/e085/session.test.mjs

prefix=build/toolchain/bin/mn10300-elf
"$prefix-as" "$research/E-P3 film name EXIF/desc.S" -o build/desc.o
"$prefix-ld" -T "$research/E-P3 film name EXIF/desc.ld" build/desc.o -o build/desc.elf
"$prefix-objcopy" -O binary build/desc.elf build/desc.bin
E085_EXIF_STUB=build/desc.bin ../.pen-heavy-tools/heavy.sh build/node/bin/node --test --test-name-pattern='E085: EXIF' emulator/check_pen.test.mjs
```

The nine-choice replay applies the 333 operations to virtual flash. It extends the reset copy at
`0x6E60190C` to `0x6EA80000`, verifies all 79,500 additional bytes in RAM, wraps in both directions,
selects each new code, returns to shooting and reopens the menu on that choice. The hardware loader,
encoded photos and playback are unverified.

The EXIF example runs the guest serializer with a supplied Picture Mode getter result and core ID.
It compares the full output buffer with stock for 14 modes on each core ID. Only the 32-byte description
may change, and only for CPU 0 modes 102, 103 and 107. The names are the research example's Velvia,
Tri-X and Portra 400. This does not exercise the camera's capture path.
