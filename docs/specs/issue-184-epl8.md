# E-PL8 2.7 · Cycle Image Aspect on Fn (#184)

[Acceptance](https://github.com/Ilia/pen-ep-mods/issues/184) · E126 1.1. The trial uses setting 270 for Image Aspect and setting 47 for Fn. Picture Mode is the alternative assignment.

## Reproduce the stock evidence

From the repository root with om-emu present:

```sh
python3 -I tools/fetch.py e-pl8
python3 -I tools/oe.py unpack firmware/OLY_E_126_1100_0000_0000.BIN
d=build/OLY_E_126_1100_0000_0000
shasum -a 256 "$d"/b[01].bin
node emulator/check_pen.mjs 126 < "$d/b0.bin"
build/toolchain/bin/mn10300-elf-objdump -D -b binary -m am33-2 --start-address=0x8c815c --stop-address=0x8c81a3 "$d/b0.bin"
```

Decoded b0 SHA-256 `14c68eba790445f4b33692a80eafd10b1265eb6633c1e180b6089c8c225fedbd`, b1 `a15bd6e4284dc90f8157c42237792f9eb533322f45fe8428c20bf18977044566`. All hex locations below are file offsets; add `0x7d971020` for b0 guest addresses only. The stock runner passed two peaking writes; the separate branch experiment below tests dispatch.

## What is usable

- **Documented:** [E-PL8 manual pp. 98–99](https://download.omsystem.com/pages/inst/epl8/manual_epl8_ENU.pdf#page=98) lists per-button functions including Magnify, BKT and HDR, but no Image Aspect. Photograph Custom B → Button Function → Fn on stock before extending it. English UTF-16LE b1 `0x5414a0` Button Function, `0x54113e` Image Aspect. Text alone cannot prove assignability.
- **Verified b0:** event-name pairs at `0xb448c4` onwards associate `0x0100002e..31` with press, release, long press and repeat of **custom keys**. Four 16-byte records starting `0xb3aa50` have callback pointers at +12: null, `0x7e23917c`, `0x7e2391c3`, null. Release `0x8c815c` loads `releaseCustomKeyShooting` (`0xb2c0ee`), copies six words from A1, calls `0x8ba68c` then `0x8c8b87`. The latter normally returns `0x8b9ce2`'s result, except 18 can become 23 via `0x8b9de9`. These are classifier outputs, not proven Fn assignment IDs.
- **Verified distinction:** tables `0xb3ac40`, `0xb3ae10` use press `0x8c80d9` and release `0x8c8120` (`releaseCustomKeyShootingLvMagnify` at `0xb2c0cc`). Magnified and ordinary release share `0x8c35f9`. Avoid a global intercept there. `EVT_KEY_FN_ON/OFF` strings `0xcf356b/79` have preceding IDs `0x9057/58` at `0xcf5320/28`; establish the translation to the custom event and physical key separately.
- **Verified data, inferred roles:** read 20-byte records as little-endian `u16 id, u16 flags, u32 pointer, u32 extra, u16 byte count, u16 width, u32 tail`. `0x33b114/128/13c` (IDs 47/48/49) point to separate identical 25-word lists at `0x3397b8/7ea/81c` ending `6,9,568,2000`. The indexed table `0x327bcc + 4×id` (reference `0x279d10`) gives 15132, 44, 2268 respectively. Candidates for button assignments, not proof that 47 is Fn. `0x33c0f0` (270) points to `0x339f32`; `0x33cde8/dfc` (511/512) share `0x33a344`. All contain bytes **1,3,2,4,9**, all indexed values 1. `0xb46af0` pairs `0x6e` with `STS_CHG_INFO_SUB_TOUCH_SCP_CSR_MODE_ASPECT_RATIO` (`0xb46350`), a cursor clue, not a setter.
- [E-P1 trial](../../research_notes/E-P1%20Fn%20aspect/README.md) and [aspect spec](issue-66-aspect-fn.md) establish the design precedent: guard release, step through the native list, test wrap before adding a fallback. E-P1 used assignment 396 and eight values. Neither the numbers nor the extra crops transfer.

## Development and emulator gates

1. Trace stock Fn and another physical key with the same function from key event to A1 payload and assignment lookup. Record how a long hold ends. Change only Fn in Custom B and diff reads, writes, reset and Myset recall against IDs 47–49. Check the picker, current value, help, bounds and saved representation. Allocate distinct unused values with [Fn Picture Mode](https://github.com/Ilia/pen-ep-mods/issues/200) in one list and dispatcher; preserve every existing value, ordering and other key's list.
2. Trace one forward change from both Live Control and Shooting Menu. Watch 270/511/512, determine the producer versus cached or context copies, match each code to the visible ratio and captured file. Record the native validator, stepper, notification and save calls. Do not write all three. Gate on eligible PASM still live view, no overlay, zoom frame, magnification, busy capture or grey item. Use a matched press/release if stock can deliver stale releases; discard on mode change or sleep. Forward all stock actions untouched.
3. **Executed stock microtest:** use `enter` and `until` in [check_pen.mjs](../../emulator/check_pen.mjs), E126 mapping, prefix all PCs with the base by addition. For each row enter with frame 36, inject D0 at the comparison after classification, break at the three possible destinations. Observed offsets:

   | Start | D0=0 | D0=23 | D0=1,18,24 |
   |---|---|---|---|
   | `0x8c8186` | `0x8c81a0` | `0x8c7f32` | `0x8c35f9` |
   | `0x8c814a` | `0x8c8159` | `0x8c8159` | `0x8c35f9` |
   | `0x8c8103` | `0x8c811d` | `0x8c7ef7` | `0x8c3531` |

   This skips key decoding. For the candidate replay real six-word fixtures through the table callbacks. Compare stock call targets, saved registers, stack and writes for every old assignment. Require one native transition per tap or held press including last→first, two for two taps, none for repeat alone, orphan release, invalid values, blocked states or Picture Mode. Inject setter refusal: no extra write or false redraw.

## Camera sign-off

In each P/A/S/M start on every stock choice, tap through a full cycle plus one, hold, double tap, then change via menu and resume via Fn. Compare mask, Live Control, enabled SCP, menu and JPEG dimensions against stock menu captures; compare RAW+JPEG crop metadata and retained RAW extent. Verify after restart and Myset recall. Try playback zoom, still magnification, movie standby/record, menu, half-press, busy burst and crossing modes while held. No unintended step, dropped stock key or exposure dial movement. Retest Live Guide, Magnify, BKT/HDR hold-and-turn and Picture Mode. Stop on stale UI, double step, file mismatch or persistent invalid assignment. Restore a stock assignment before reverting.

## Builds: reproduce and rebuild

The Image Aspect pass applies to the original crop + Fn trial only.
The later [combined direct-selector build](../releases/e-pl8-v27-fn-test.md)
is withdrawn: the owner reports a blank screen and apparent shutdown
on Fn regardless of assignment. Do not retry on that build.

| Spec | SHA-256 | State |
|---|---|---|
| `builds/e-pl8-v27-crops-fn.json` | `059aaf0e782eee5c1c161d8ec0c456efefa7105019a0f2bf55252216339de8ca` | On camera: owner confirms Image Aspect works. Full PASM and restricted-state checks outstanding. |
| `builds/e-pl8-v27-fn.json` | `c562ac2b94b49ecb101f09f4ad343557a69304158202409c7bc716d35a4a6b8d` | Built, emulator trial only |
| `builds/e-pl8-v27-fn.json` | `53c58a847a85e897f595730084b3b24b04c449bd98a0af140271b2221f09246a` | Superseded local experiment; stock availability check hid both choices. Recreate from `a4f7f4d` by omitting the availability hook and its assembly and setting CHOICES to `0x37cf60`. |

Trial 4 plus Fn: `python3 -I tools/fetch.py e-pl8`, then
`python3 -I tools/make.py builds/e-pl8-v27-crops-fn.json`.
To regenerate the spec first, `python3 -I tools/epl8_crop_fn.py` verifies
stock and the complete display-4 and Fn specs. No compiler needed.
[Test plan](../releases/e-pl8-v27-fn-test.md).

Original Fn trial:

```sh
python3 -I tools/fetch.py e-pl8
python3 -I tools/epl8_fn.py
python3 -I tools/make.py builds/e-pl8-v27-fn.json
node --test --test-name-pattern=Fn: emulator/epl8/boot.test.mjs
```

Skip the generator to use the pinned spec. It needs stock 1.1 and
`build/toolchain/bin/mn10300-elf-{as,ld,objcopy}`. It checks the stock
digest, padding and code size. Make checks each original byte range and
runs guest replay. See [shared test and limitations](../releases/e-pl8-v27-fn-test.md).
