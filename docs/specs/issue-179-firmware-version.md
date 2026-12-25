# #179 The FIRMWARE screen shows the release's own version (E-P1 2.7: BODY 2.7)

Issue: https://github.com/Ilia/pen-ep-mods/issues/179. Branch `board/179` (from board/49 at 1069a46). Labels: **V** verified (disassembly or an
emulator run), **I** inferred, **U** unknown.

## State

- **Built, not camera-tested:** `builds/e-p1-v27.json`, the 2.7 final candidate, BODY 2.7. Test sheet: `docs/releases/e-p1-v2.7-final-test.md`.
- It is `e-p1-v27-overlays16` (= the published 2.7 beta 1, camera-passed 2026-12-24) with **one code byte changed**.
- The emulator gate now runs the full set on release names, checks the digit, and refuses 2.7+ names it does not know.

## How the version gets on the screen

| What | Address (block 0 offset) | Label |
|---|---|---|
| Screen routine `app_dataosd_program_version_indicator`, entered with d0 = page, a0 = record (+12 = line: 1 is the body, +20 = position) | 0x6F36D979 | V |
| **Major digit**: `mov 0x32,d0` ('2'), op over stock's `movbu (36,sp),d0` | 0x6F36DA66 (0x1DC646), immediate 0x6F36DA67 | V |
| **Minor digit**: `mov 0x35,d0` ('5'), op over stock's `movbu (37,sp),d0` | 0x6F36DA72 (0x1DC652), immediate **0x6F36DA73** | V |
| Text output, called with a0 = the text ("2.7") | 0x6F39FBD9 | V |
| Start-up stub: `call sdk_init`, `movbu d0,(0xAF36DA73)`, then the stock call it replaced | 0x6F1B1A00 (0x205E0) | V |
| Self-check table `weights` {w, 1, 1, 0x40} in overlays16 and e-p1-v27 | **0x6F33506C** (0x1A3C4C) | V |

`VERSION_DIGIT` is 0xAF36DA73, the uncached name of the minor digit's immediate, so the stub patches the instruction the screen runs.

## The digit is a value of the build, still computed by the self-check

- **Recipe key `digit`** (0-9) in `sdk/specs/*.toml`, or the `digit` argument of `sdk/build.py` `build()`. It becomes `SDK_DIGIT`; without one
  nothing is defined and `canary.c` uses 6. Anything else is refused by `build.py`, and by an `#error` in the C.
- **Only the first weight depends on it:** `(SDK_DIGIT + 5) % 10`, so 6 gives 1 and 7 gives 2. The code still adds weight x position over
  `.rodata`: 1x1 + 1x2 + 1x3 = 6, 2x1 + 1x2 + 1x3 = 7.
- **Meaning, unchanged:** the right digit = the self-check passed; `?` = the written-back byte, a RAM window or the registry failed; `5` = the
  stub did not run. If `.rodata` or the multiply is wrong, the sum is wrong and another digit shows, as before (not `?`).

### For 3.0 (not built)

- **Major digit:** op 0x1DC646 (`2c 32 00`) must become `2c 33 00`. It comes from the base specs, from v15/v20 on.
- **A minor digit of 0 is a weaker sign:** if `.rodata` read as zeros, the sum would be 0 too, so 3.0 would look right. Decide in 3.0 whether to
  return `?` for a zero sum (that changes the code, not one byte).
- `tools/make.py` already refuses an `e-p1-v30` whose screen would not say 3.0.

### Other bodies

- **E-P2:** same table and stub; `make.py` has no rule that reads the digits of E070 yet, so it refuses a final name (`e-p2-v27`) until one is added.
- **E-P3:** no start-up hook. The digit stays in `sdk_digit` and is not written to the screen; it needs its own write for E-P3 2.7 (issue #179, Open).

## What differs from e-p1-v27-overlays16

Checked by `test_the_final_release_is_the_alpha_with_one_byte_changed_and_no_pin` (`research_notes/E-P1 overlay toggles/test/test_rows.py`),
which compares every byte of all blocks, and by a direct comparison of the two card files:

| Where | overlays16 | e-p1-v27 | Why |
|---|---|---|---|
| Block 0 offset 0x1A3C4C, address **0x6F33506C** (V) | `01` | `02` | First weight of the self-check table: 1x1 + 1x2 + 1x3 = 6 becomes 2x1 + 1x2 + 1x3 = 7 |
| File offset 0x1A3C6D | | | The same byte in the file (32-byte header, scrambled byte order) |
| File offset 0x51FFFC (one byte of the four) | | | Block 0's checksum word, which `make.py` recomputes |

No other byte differs: the blocks, file length, headers and tail are the same. In the build spec, only the `.text` op at
0x1A2DE0 (4204 bytes, one byte changed), `name` and `description` differ. The spec also has no `sha256` (not pinned).
577 ops in both.

## The gate

`emulator/check_e068.mjs` chose its checks by name patterns that only knew `e-p1-v27-overlaysN`. `make.py --check builds/e-p1-v27-beta1.json`
therefore skipped the Fn, widget, battery icon, row, vignette and crop checks without saying so.

- **`emulator/ep1/select.mjs`: one table by build name.** `e-p1-v27-beta1` and `e-p1-v27` have the row of overlays16. A name from 2.7 on that is not in
  the table is refused. A release refuses `--menu-only`. The runner prints its plan and fails if a planned check did not run.
- **A new build line needs a row there** (overlays17 used to match a pattern; now it needs its row).
- `select.test.mjs` holds the old patterns and shows every historic spec in `builds/` keeps its checks and settings.
- **`make.py` now sends every E-P1 build from 2.6 on to the gate**, not only names that start with `e-p1-v26` or `e-p1-v27`.

New checks of the digit:

| Where | What it proves |
|---|---|
| Strict start-up (existing check) | After the emulated start-up to live polling, the byte at 0xAF36DA73 is the build's digit |
| `version` (new, `emulator/ep1/version.mjs`) | The image's stub and then the camera's own screen routine produce the text "2.7" (overlays16, beta 1 and 2.6: "2.6"). Without the stub "2.5"; after a second run of the self-check "2.?"; with a wrong weight another digit |
| `make.py` `check_version`, also in `release_check.py` | From the bytes: a final release (`e-pN-vNM` without a suffix, from 27 on) shows its own version. 2.6 and older are exempt; the `version` check confirms that 2.6 shows 2.6 |

The 2.7 test builds must show 2.6. Old `e-p1-v26-*` test builds are not asked.

Results:

| Build | Checks | Digit after start-up | Screen text |
|---|---|---|---|
| `e-p1-v27-beta1` (`make.py --check`) | 13 of 13 pass | 6 | 2.6 |
| `e-p1-v27` (`make.py`) | 13 of 13 pass | 7 | 2.7 |

The 13 are the 12 that overlays16 had plus `version`. Run 2026-12-25 through `heavy.sh`, about 3 minutes each. `release_check.py`: 0 failed,
0 skipped, so every pinned build is still byte-identical. `version.mjs` was also run over every `e-p1-v26*` and `e-p1-v27*` spec: all 2.7 test builds
show 2.6; only the three `e-p1-v26-cfg*` builds show another version (2.0).

## E-P2 (2026-12-25, for #136)

| What | E070 | Label |
|---|---|---|
| Screen routine | 0x6F395ADF (twin of 0x6F36D979 over 0x1C0 B; text output 0x6F3C88BD) | V (twin) |
| Major digit op | 0x6F395BCC (block-0 0x2147AC) `f8b824` -> `2c3200`, layout op `body_major` | I (same shape as the E-P1, 12 B before the minor) |
| Minor digit | 0x6F395BD8 (0x2147B8), immediate **0xAF395BD9** = `VERSION_DIGIT`; the site `e-p2-no-ibis-v14` changed to '4' (camera-tested 2026-12-04) | V |
| Start-up stub | 0x6F1B1A00 (0x305E0), `movbu d0,(0xAF395BD9)` = `fc82d95b39af` | V |
| Self-check table | in the E070 core 0x6F340400-0x6F3421FF (0x1BEFE0-0x1C0DE0) | V |

- `tools/make.py`: `VERSION_SITES` per body (068, 070); `shown_version(main, code)`; `check_version` reads E070 (E085 still refused); `gate_version` tells the E070 gate
  what to see: a final name its own digits, an `e-p2-v27*` test build with the major op 2.6, else nothing (#177 stubs).
- Gate (`check_e070_live.mjs --version N.M`): `emulator/ep2/version.mjs` (stub, then the screen routine: 2.5 / build / `2.?` / another digit with a wrong weight) and the
  digit at 0xAF395BD9 after the emulated start-up. Broken images refused: wrong weight, stub writing beside the digit, major 3, start-up call left stock.
- The E-P2 final candidate `e-p2-v27` gets `digit = 7` from the builder (`--digit=7`); `make.py` refuses the name if the bytes would show anything but 2.7.
- 3.0 on the E-P2: `body_major` must become `2c3300`, as on the E-P1.

## Builds: reproduce and rebuild

| Build spec | sha256 of the card file | State |
|---|---|---|
| `builds/e-p1-v27.json` | `e551666f77e17f23034a88f779837bd18e373b76e0fb8c0a132a7afdae701a7b` | not pinned: not camera-tested yet. 2.7 final candidate, BODY 2.7 |
| `builds/e-p1-v27-beta1.json` = `builds/e-p1-v27-overlays16.json` | `077f4fb76c294f6d5c7253949c814b5660d8842c16b425cb24a26d150c5da157` | pinned, camera-passed 2026-12-24, BODY 2.6 |
| `builds/e-p2-v27-sdk.json` (E-P2 SDK half, test build) | `da41628abba174f3cde249f84f95735fedbd48374582e46c476fcc6125d0972f` (rebuilt 2026-12-25, BATTERY % RAW redraw fix; before: `6e4a049a8cd23997070aeadbdf0478b31430413f94d2e1174b30615f5420703a` | not pinned; shows BODY 2.6 (gate) |

```sh
python3 -I tools/fetch.py e-p1
python3 -I tools/make.py builds/e-p1-v26.json          # the emulator's 2.6 reference image, once
python3 -I tools/make.py builds/e-p1-v27.json          # firmware from the spec; runs the full gate while the spec is not pinned
python3 -I "research_notes/E-P1 overlay toggles/build_rows.py" <ABSOLUTE scratch dir> --final --write     # the spec from its sources
python3 -I tools/make.py builds/e-p2-v27-sdk.json      # E-P2: the gate checks BODY 2.6; the final e-p2-v27 is built with --digit=7 (#136 14.5)
```
