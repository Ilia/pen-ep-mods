# E-PL8 2.7 · Fn Picture Mode selector (#200)

[Acceptance](https://github.com/Ilia/pen-ep-mods/issues/200) · E126 1.1. **Direct selector withdrawn.** The owner reports a blank screen and apparent shutdown on Fn regardless of assignment. The emulator opened the choices. MENU retained the highlighted change during guest testing.

## Reproduce

```sh
python3 -I tools/fetch.py e-pl8
python3 -I tools/oe.py unpack firmware/OLY_E_126_1100_0000_0000.BIN
d=build/OLY_E_126_1100_0000_0000
shasum -a 256 "$d"/b[01].bin
node emulator/check_pen.mjs 126 < "$d/b0.bin"
build/toolchain/bin/mn10300-elf-objdump -D -b binary -m am33-2 --start-address=0x90145c --stop-address=0x9015bd "$d/b0.bin"
```

Decoded b0 SHA-256 `14c68eba790445f4b33692a80eafd10b1265eb6633c1e180b6089c8c225fedbd`, b1 `a15bd6e4284dc90f8157c42237792f9eb533322f45fe8428c20bf18977044566`. Hex locations are file offsets; add `0x7d971020` for b0 guest PCs. The runner passed its peaking smoke check. Separate guest tests below exercised the actual branches.

## Stock evidence and collisions

- [Manual pp. 98–99](https://download.omsystem.com/pages/inst/epl8/manual_epl8_ENU.pdf#page=98) documents button-dependent options, including Live Guide, RAW, Magnify, BKT and HDR, but no Picture Mode shortcut. Check the stock Fn list and both Live Control and enabled Live SCP before allocating. English UTF-16LE b1 `0x5414a0` Button Function, `0x541e4e` Picture Mode, `0x541e68` Picture Mode Settings (different row), `0x54113e` Image Aspect.
- **Verified:** b0 `0xb448c4` starts ID/name pairs for custom press/release/long/repeat `0x0100002e..31`. At `0xb3aa60` the release record's +12 pointer is `0x7e23917c` (`0x8c815c`, `releaseCustomKeyShooting`); long press points to `0x8c81a3`. `0xb3ac50` and `0xb3ae20` point at +12 to magnified release `0x8c8120`. Both release paths can call `0x8c35f9`. Scope the change to the proven normal shooting state and physical Fn. Do not hijack all custom keys or global OK.
- **Likely assignment lists:** little-endian records `0x33b114/128/13c` (47/48/49) each have a pointer at +4 to identical but separate 25×u16 lists `0x3397b8/7ea/81c` (byte length 50 at +12, width 2 at +14). Indexed words at `0x327bcc + 4×id` are 15132, 44, 2268. Determine Fn by changing one assignment at a time; list equality is insufficient. Coordinate one picker, saved-value validation and release handler with [Fn aspect](https://github.com/Ilia/pen-ep-mods/issues/184). E-P1's 174 is unsafe: E126 `0x33bcf4` ID 174 references a 40-word shutter-like list at `0x339e34`.
- **Verified display clues:** `0xb46af8` pairs `0x6f` with `STS_CHG_INFO_SUB_TOUCH_SCP_CSR_MODE_COLORTONE` (`0xb46381`); adjacent `0x6e` is aspect. `0xca2b6b` `[GUI FUNC-SCP] PicmodeArt` has pointer at `0x993132`. `0xb579a8` and `0xb579d4` log GUI picmode colour tone/flag and result (`0x901462`, `0x9015a9`). `0x90145c` takes D0/D1, dispatches through `0xb57fd0` for zero flag and `0xb5802c` otherwise, returns D3 via D0. These outputs are candidate display IDs, not proven names or valid writable settings. `0xa767f3` and `0xa7680d` name Vivid and Natural. Conversely `PICTURE_MODE_RAW` at `0xa76b34` starts a file-quality family. Do not change RAW/JPEG quality to change the look.
- [E-P1 option C](../../research_notes/E-P1%20Fn%20film%20looks/option-c.md) records how a temporary extra row left an invalid remembered cursor and blank column. [Combined Fn trial](../../research_notes/E-P1%20Fn%20aspect/README.md) separates the Picture Mode request from direct aspect stepping. Reuse the behaviour, not those row numbers or RAM.

## Development and repeatable checks

1. **Executed guest mapping:** use [check_pen.mjs](../../emulator/check_pen.mjs) E126 setup. For each flag 0/1 and tone −1 through 24 enter `base + 0x901473` with frame 28, D2=tone, A2=flag, D3=0, stop before logging at `base + 0x9015a7`. Of 52 cases, −1, 0, 24 returned D3=0 for both flags; tones 1/2/3/23 gave 1762/1763/613/1466 for flag 0 and 562/563/564/1915 for flag 1. Trace callers and actual rendered text in each language before using either mapping. Never expose all 23 merely because the switch accepts them.
2. **Executed stock dispatch:** `enter(base + 0x8c8186,36)` immediately after classification; set D0 to 0, 23 or one of 1/18/24. Break at offsets `0x8c81a0`, `0x8c7f32`, `0x8c35f9` respectively. Starting at `0x8c814a` (magnification), 0 and 23 hit `0x8c8159`, others `0x8c35f9`. This does not identify physical Fn. Trace the six words copied from A1, classifier `0x8c8b87`, real assignment reads, held/repeated events and mode transitions before routing.
3. Follow ordinary Picture Mode open → highlight → preview → confirm/cancel. Record selector arguments, allowed list including Picture Mode Settings visibility, per-mode restrictions, name refresh, processing notifications, persistence and remembered cursor. Prefer the native direct selector. If it requires a parent, use an isolated single-row context with balanced push/pop and explicit return target. Preserve the normal OK screen and cursor. Only expose installed, verified looks; custom film names depend on their rendering profiles and resources being present.
4. Replay actual key fixtures in guest memory against stock and candidate. Require one open per press, no repeat re-entry, no aspect step, no save on cancellation, one effective commit on confirmation. Inject failed open, grey item, unsupported tone, queued release, mode exit and sleep. Assert cleared pending state, restored preview and cursor, balanced stack, unchanged quality and stock callback paths for all other assignments. Compare next OK and dial actions with stock.

## Camera sign-off

For **each** P/A/S/M, start with a known look and non-Picture Mode Live Control row. Open via Fn, navigate both ways, cancel and shoot; compare with the starting JPEG. Reopen, confirm a visibly different look, shoot immediately and again after power cycling. Compare selector name, live preview, menu, Live Control, SCP, saved JPEG rendering and available maker notes to a stock menu-selected reference. Check RAW+JPEG retention, film-specific adjustments and hidden looks. Repeat after switching to Image Aspect and back; test Myset, reset, rapid/held Fn, half-press, recording, playback, magnification and busy states. Recheck Live Guide, RAW, REC, BKT/HDR dial and normal OK. Fail on stale name, wrong processing, lost settings, trapped dial, blank panel, double action or delayed opening. Restore stock Fn before rollback.

## Builds: reproduce and rebuild

| Spec | SHA-256 | State |
|---|---|---|
| `builds/e-pl8-v27-crops-fn-film.json` | `7c6ede3b24741da73b37b05f69067d2681b5183eb1a639e4eb129fba7a0594e9` | Withdrawn: camera switched off on Fn press |
| `builds/e-pl8-v27-crops-fn-2.json` | `9333590200e3074a83ec9986f1e8bf18ebee47eba06b839e1f317663e8f1721f` | Suspended: same direct path, emulator only |
| `builds/e-pl8-v27-crops-fn.json` | `059aaf0e782eee5c1c161d8ec0c456efefa7105019a0f2bf55252216339de8ca` | On camera: stopped at the correct SCP tile in A, one OK short |
| `builds/e-pl8-v27-fn.json` | `c562ac2b94b49ecb101f09f4ad343557a69304158202409c7bc716d35a4a6b8d` | Built, emulator trial only |
| `builds/e-pl8-v27-fn.json` | `53c58a847a85e897f595730084b3b24b04c449bd98a0af140271b2221f09246a` | Superseded local experiment, see [aspect notes](issue-184-epl8.md) |

Direct trials: `python3 -I tools/fetch.py e-pl8`, optionally regenerate
with `python3 -I tools/epl8_fn_direct.py` and the [film composition
command](issue-207-epl8.md#builds-reproduce-and-rebuild), then
`python3 -I tools/make.py builds/e-pl8-v27-crops-fn-2.json` or
`python3 -I tools/make.py builds/e-pl8-v27-crops-fn-film.json`.
The generator checks the parent spec, stock 1.1, code size and padding.
It uses `build/toolchain/bin/mn10300-elf-{as,ld,objcopy}`.

The direct trial changes 169 MAIN bytes. `+37cf20` queues a single OK
pair tagged `464e006f` instead of writing cursors 294 and 262. On the
initial `EVT_REQ_SCP_SHIFT` layout decision (`+9da5e5`), `+e9cf00` reads
the newest event only, using the same index and stride as `+298b60`.
Only a tagged OK edge in layout 2 or 5 with item 111 available selects
state 7 (`ID_ST_MENU_FUNC_DIRECT`) via `+9da6ed`. This is the transition
observed after OK on the SCP tile. An intervening event can leave the
ordinary panel open. No persistent request or second OK is queued.

**Shutdown investigation.** The owner confirmed normal power-on after
the screen went blank. In native M with a blank virtual card,
saved Picture Mode assignment, SCP, XPN and Flat, the combined build
reached the Flat selector on Fn. The previous camera-tested build reached
the panel on Fn and the same selector on OK (`59f72d231882…`). Both
processed 183 frames by the end of `MENU MENU HALF FN WAIT OK WAIT`.
That run did not reproduce the shutdown. The assignment menu alone
does not exercise the tagged OK pair or the direct transition.

The load table at `+59d4` puts the Fn arm at `7dcedf40` (192 bytes before
the segment end), the layout jump at `7e34b605`, and its 116-byte target
at `7e80df20` (224 bytes before the segment end). All three fit their
listed ranges. This does not verify execution on the body. The direct
path bypasses the usual SCP creation and teardown; its calls and input
parameters differ from the working build. Film edits also changed, so
the camera reports alone cannot isolate the cause.

Comparing the two decoded images across all 18 original Fn edits found
54 changed bytes, all at `+37cf20..+37cf57` in the Picture Mode arm.
The classifier, aspect code, shared return, availability and picker data
match the previous image. This comparison excludes the new GUI jump,
its target and the film edits. In a separate ART6/XPN guest run, restoring
only the previous Fn arm and removing the new GUI jump and target in RAM
retained the six looks and reached the same selector after one extra OK.
Neither path reproduced the reported blank screen.

On the withdrawn combined image, `--native --card blank` with `MENU MENU
HALF FN WAIT WAIT FN WAIT` reached 207 processed frames both with Image
Aspect assigned (XPN → 4:3 → 16:9 in both banks) and with default settings.
Both runs hit `+37cec0` and `+37cf58` twice. Neither entered `+37cf20`,
`+9da5e5` or `+e9cf00`. The direct transition alone therefore does not
explain the wider report under the guest's execution model.

For rollback, stock 1.1 and crop display Trial 4 each booted with both
saved guest fixtures (Picture Mode or Image Aspect assigned). All four
`--native --card blank` runs reached 120 processed frames after `MENU
MENU HALF WAIT` without using Fn. This checks guest startup with saved
settings, not how the physical updater migrates them. The owner then
reinstalled [Trial 4](../releases/e-pl8-v27-crops-test.md) on the body
and confirmed normal operation. That image contains no Fn changes.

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

Skip the generator to use the pinned spec. It assembles `tools/epl8_fn.S`
with `build/toolchain/bin/mn10300-elf-{as,ld,objcopy}` against verified
stock 1.1 and checks padding and code length. Make verifies expected ranges
and replays the guest. [Shared test and limitations](../releases/e-pl8-v27-fn-test.md).
