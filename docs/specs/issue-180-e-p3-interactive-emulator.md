# E-P3 emulator: keyboard sessions and screen captures

The [E085 boot lab](issue-175-e-p3-emulator-parity.md) runs both processors from reset using the camera's firmware.
`emulator/ep3.mjs` adds a terminal session. Each run starts fresh. No image is written to a camera or SD card.

## Run

From the repository root, with Node as `build/node/bin/node` and the `third_party/om-emu` submodule present:

```sh
python3 -I tools/fetch.py e-p3
build/node/bin/node emulator/ep3.mjs --help
build/node/bin/node emulator/ep3.mjs MENU DOWN MENU
build/node/bin/node emulator/ep3.mjs -i
```

On the shared build machine, run scripted emulator sessions through `../.pen-heavy-tools/heavy.sh`.
`-i` reads a line of space-separated keys at a time, then `quit` to stop. Use `--bin PATH` for a local E085 image.
`--out DIR` selects the output directory; the default is `build/ep3-session`. Use a new directory to keep a previous run.
Screens are numbered from `000-BOOT`. Each step prints the GUI state, Image Aspect and Picture Mode codes,
draw count and SHA-256 of the visible bytes of the 8-bit overlay plane.

The PNG is the lab's approximation of the display. The PGM preserves the underlying 8-bit palette indices
without interpreting colours or alpha. A blank composite need not mean the firmware drew nothing. The lab does
not simulate light entering the lens, real photos, touch input, write timing or persistent power-off settings.

## What runs

- `session.mjs` requires the existing live-view start checks before sending any input.
- The host posts both edges of each key through the deferred-call ring to UI_IN `0x6E7108F9` (four matched callers in
  `emulator/xlate.json`, return `ret [d2,d3,a2,a3],20`). It does not write menu selections. This tests event handling,
  not the physical pin wiring. `CUSTOM` denotes event `0x0B`, not a verified Fn1/Fn2 mapping.
- At idle, read Image Aspect through setting 392 and compare it with parameter `0x3081`. Read Picture Mode through 169.
- Read the option list via the pointer and count in the mode-controller record at `0x6EA170A0`. For each code,
  run E085's width and height routines (`0x6E8E97A2`, `0x6E8E97B6`, class 0). The five stock choices must keep
  their order and dimensions, including **code 9 = portrait 3:4, 2272×3024**. This checks JPEG size selection,
  not encoded output. New choices must have distinct codes.

## Tests

```sh
build/node/bin/node --test emulator/e085/session.test.mjs
E085_LV_INTEGRATION=1 ../.pen-heavy-tools/heavy.sh build/node/bin/node --test emulator/e085/session.test.mjs
```

The first command tests the event encoding, error handling, visible plane bounds and aspect checks.
The second also boots the official 1.6 image, runs the native size functions and checks menu transitions.
