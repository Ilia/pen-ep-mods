# E-P5 · Twelve startup recipes

The owner chose to move on after confirming Manual Leica M on BODY
1.X. The other eleven looks have no 1.X chart comparison. The baseline
is `builds/e-p5-v27-bank-pasm.json` from `9a2b828`, SHA-256
`798e318249f90d8ca4b9451668fc7bc1eff17fa119a8de2a0537efc2afb6a5a2`.

## Expectations before replay

Repeat the same inputs on 1.X and the SD build. Every setting in each
complete getmodeinfo report must match across images. Check all twelve
Picture Modes, variant, aspect, cancel, return, fast and ordinary
flash-only restart. Check the Manual series and Natural restoration.
Use the same reviewed transition rows as the firmware bank: 111, 262,
295, optional 363, current 102 for ART 7 and 271 on aspect changes.
At restart check the restored fields too. The SD filenames, English
labels and processing copies are not persistent settings. With valid
ART 2 its processing selector should be Natural rather than 69.

Absent or invalid files must keep their original recipes, names and
effects. A valid LUT1 file replaces one complete recipe. Omitted wheel,
matrix and WB use neutral defaults. If ART 2 is replaced, suppress its
built-in diffusion. A cold restart without files must restore all
built-ins. Never update the card during loading.

## E108 sites

Stock fast startup looked up `C:\IMGSHARE\RESERVE` at `7e41ad07`
at 41.2 ms, before the second 7015 media event. The caller uses
`7e291b00` even without a reserve file. The file task check at
`7e291798` returned 1. The adjacent reader uses `7e291515`,
`7e2915ea` and `7e291557`. Buffered reads use handle +268 (length),
+308 (position) and clear bit 16 at +312 (mask `0x10`).

## Builds: reproduce and rebuild

| Spec | SHA-256 | State |
|---|---|---|
| `builds/e-p5-v27-bank-pasm.json` | `798e318249f90d8ca4b9451668fc7bc1eff17fa119a8de2a0537efc2afb6a5a2` | 1.X on camera. Manual Leica M confirmed. Parent manifest copied verbatim from `9a2b828`. |
| `builds/e-p5-v27-sd.json` | `daeaeae72051ed1db70b1316d066f516790484a2a547d695a7f6bccb8db10717` | 1.Y camera pass: ten RAW+JPEG pairs across three card layouts. Custom names, restart, replacement and independent fallback for missing and truncated files. [Camera checks](../releases/e-p5-v27-sd-test.md). |

From the repo root, build the updater from the committed manifest:

```sh
python3 -I tools/fetch.py e-p5
python3 -I tools/make.py builds/e-p5-v27-sd.json
```

To regenerate the manifest, after fetching stock, run:

```sh
python3 -I tools/oe.py unpack firmware/OLY_E_108_1800_0000_0000.BIN
python3 -I 'research_notes/E-P5 SD/build_sd.py'
python3 -I 'research_notes/E-P5 SD/test_sd.py'
python3 -I tools/make.py builds/e-p5-v27-sd.json
```

The builder checks the SHA-256 of the parent manifest and stock MAIN,
assembles `bank.S` and `load.S`, compiles `recipe.c` and links the three
objects using `build/toolchain/bin/mn10300-elf-{as,gcc,ld,nm,objcopy}`.
The 3,302 bytes at `7e120100` fit before `7e121000`. It refreshes the
fourteen branch destinations, changes BODY, hooks the file task and
the English resolver at `7ea238f3`. The packer verifies each input
range and the complete output. Only MAIN and the English resource
block differ from stock. The twelve ROM records and Drive rules are
identical to 1.X. The separate crops and Fn changes are not included.

## Loading and rendering

The existing IMGSHARE check always runs with its original argument and
frame. Before it runs, the loader uses the allocator lock at `7e1c8de4`
to claim bit 26 in the pool word at `605238ec`. It requires that slot
and at least eight other blocks free. Bits 27–31 track the attempt:
loading (1), active (2), skipped (3). A later call cannot start another
load. A failed claim leaves other allocations alone. File reads happen
outside the lock. Publication under the lock requires loading state and
ownership, preserves other current allocations and releases the slot
if no file passed. The 16 KiB slot starts at `a01a35c0`; offsets `1b00`,
`1e00`, `1f00` and `2000` hold labels, flags, any-valid and scratch.
Its 64-byte guard stays `deb4001a` repeated. Reservation across all
camera workloads and physical cache behaviour still need hardware evidence.

Each `C:\LOOKS\ARTn.LUT` is independent. Only buffered `r` with initial
position zero and length 528–1024 qualifies. Check returned bytes, final
position, unchanged length and close status. Reject a bad magic, decreasing
or out-of-range ten-bit curve, truncated flagged section, out-of-range
values or invalid name. Follow the E-P1 2.7 LUT1 low six flags; later
extensions have no effect. A supplied English name is 1–15 printable
ASCII bytes followed by NUL. No name flag keeps the original label.
The decoder replaces curve, wheel, matrix and WB. Six saturation values
of −128 select zero chroma. Vignette and picture settings are checked
for validity but are **not applied**. Restart to change files.

CPU 0 stamps the mode and `b5` (ROM) or `b6` (SD) at live +110 and
shot +18145. The second core receives the live tag with the job. A
recording uses its exposure tag even if a later live selection differs.
Only built-in ART 2 uses the 218:38 blend. The translated processing
copy preserves P/A/S/M selectors; the menu and saved settings retain
the original ART choice and variant.

## Replaying the tests

Use Node 26 at `build/node/bin/node` and `third_party/om-emu` at
`291b4ab96180655dbcd89f1fb5f1491a1bc18c8e`. Export the frozen E108
fixtures to an empty lab; `06f7ba8` is reachable from `origin/board/151`.

```sh
git submodule update --init third_party/om-emu
mkdir -p build/lab/{third_party,build}
git archive 06f7ba8908b91ff85e997a0575091fb0a2b32682 emulator tools | tar -xf - -C build/lab
ln -s "$PWD/third_party/om-emu" build/lab/third_party/om-emu
ln -s "$PWD/firmware" build/lab/firmware
(cd build/lab && python3 -I emulator/gen_e108.py)
python3 -I tools/make.py builds/e-p5-v27-bank-pasm.json
image=build/e-p5-v27-sd/card/DCOLYMP/E1089999.BIN
python3 -I tools/oe.py unpack "$image"
build/node/bin/node build/lab/emulator/check_pen.mjs 108 < build/E1089999/b0.bin
t='./research_notes/E-P5 SD'
nice build/node/bin/node "$t/routes.test.mjs"
nice build/node/bin/node "$t/guest.test.mjs"
nice build/node/bin/node --import "$t/card.mjs" "$t/startup.test.mjs"
E108_SAMPLES=1 nice build/node/bin/node --import "$t/card.mjs" --import "$t/sdxc.mjs" "$t/startup.test.mjs"
nice build/node/bin/node --import "$t/card.mjs" "$t/preview.test.mjs"
nice build/node/bin/node --import "$t/card.mjs" "$t/capture.test.mjs"
nice build/node/bin/node --import "$t/upgrade.mjs" --test --test-name-pattern='BODY 1.X' build/lab/emulator/e108/boot.test.mjs
E108_STILLS_IMAGE="$image" nice build/node/bin/node --test --test-name-pattern='stock installs' build/lab/emulator/e108/boot.test.mjs
```

From the parent `code` directory:

```sh
t='./firmware-205/research_notes/E-P5 SD'
nice firmware/build/node/bin/node --import "$t/card.mjs" "$t/settings.test.mjs" --baseline
nice firmware/build/node/bin/node --import "$t/card.mjs" "$t/settings.test.mjs" --baseline --manual
nice firmware/build/node/bin/node --import "$t/card.mjs" "$t/settings.test.mjs"
nice firmware/build/node/bin/node --import "$t/card.mjs" "$t/settings.test.mjs" --manual
```

The test invokes the E108 formatter at `7e34ce45` and the shared
`python3 -I firmware/camera/pen_camera.py snapshot e-p5` and `check`
on each report. Both images get identical initial state, files and
inputs. Compare each selection against reviewed transitions from idle
or Manual, and each 1.Y report against its 1.X counterpart.

## Results

- **34 pairs of native reports, 821 rows each, byte-identical.** The
  20 Program checks cover idle, all slots, cancel, aspect 1→9→1 and four
  flash-only starts at ART 5, variant 1, aspect 9. Fast and ordinary
  starts with the original card, fast with a replacement ART 5, and
  ordinary with no files all retained the choice. The last two used the
  new record and ROM tag respectively. The 14 Manual checks cover
  Natural, all slots and Natural again. No unexpected row changed.
- The FAT16 and synthetic SDXC/exFAT cards loaded all twelve records.
  Both passed 5 ms deferred block callbacks, ordinary mixed startup
  (only ART 1, 11 and 12 accepted), absent files and invalid-only startup.
  The loader did no card writes. The exFAT fixture advertises 249,737,216
  sectors, 128 KiB clusters and a 64 MiB backing store. The independent
  volume reader checks every fixture file. Initial exFAT replay failed
  on the eighth file: a recycled command had `7e27f61a` at +48. Apply
  the same pre-submission initialisation as frozen `e108/still.mjs` for
  callback `7e29c6e3` only. Responses from the card still reach the guest.
- Isolated guest calls covered allocation thresholds, repeat claims,
  ownership loss before publication, invalid handle states, short reads,
  size changes, failed close, unnamed and non-English fallback and shot
  isolation. Seven routing sites matched their reference continuations
  for every mode byte, five variants and four states.
- Both English menus consumed all twelve labels. Fifteen supplementary
  sensor jobs reached submission or the built-in blend. The standard
  no-lens run lacks a sensor payload, so this fixture requests one and
  stops before unsupported CPU 1 completion.
- **21 RAW+JPEG pairs**: all twelve SD records in Manual, two built-in
  fallbacks then a valid neighbour, and six dial controls. The genuine
  E-P1 `MONO-ART3.LUT` in ART 2 gave zero final JPEG chroma between
  writers in M/A/S/P with no blend. Natural returned to (158,200).
  The lab checks arguments, metadata and file writers, not rendered pixels.
- Frozen MAIN, direct 1.X upgrade, stock install, damaged update rejection
  and stock rollback passed. All four installed blocks matched.

## Camera results

On 31 December 2026 the owner saw the SD prefixes on the E-P5. The
returned exFAT card, mounted read-only, matched the pinned updater
and all three sample file hashes. It contained **three new exposures
in total**, one per SD slot. Each JPEG and ORF had the same capture
time and Olympus private selector (`2050/0212` byte +2160). All three
used Manual, 1/15 s, f/2.8, 20 mm, Auto WB and 3:2. Standard EXIF
reports the base Version 1.8 and Picture Mode `[2,2]`, so the slot
identification uses the private selector and the card's recipe names.

| Pair | Selector | Recipe | ISO | Saved result |
|---|---:|---|---:|---|
| PC310182 | 70 | ART 1 · SD Gold | 500 | Warm colour in place of built-in monochrome Leica M |
| PC310183 | 69 | ART 2 · SD Leica M | 160 | Monochrome in place of colour Pro-Mist |
| PC310184 | 181 | ART 12 · SD TRI-X | 200 | Monochrome in place of colour Metropolis |

Pillow decoded every 4608×3072 JPEG and 3200×2400 embedded ORF preview.
In both monochrome pairs every pixel had equal red, green and blue
channels in both images. For SD Gold the JPEG's mean per-pixel RGB
range was 12.79 codes. Crop the preview to rows 133–2266 and box-resize
both images to 576×384. For the 4,999 preview samples with RGB range
below 10 and luma 96–191, the median increase in red minus blue in the
JPEG was 20 codes. That is consistent with the recipe's red/blue gains
of 281/234. LibRaw via rawpy decoded all three 4640×3472 visible mosaics;
half-size camera-WB development produced colour in all three.

This verifies colour versus monochrome switching, not an exact match
to each tone curve, absence of subtle diffusion or the live display.

### Restart with one replacement

On the same card, `ART12.LUT` and `ART2.LUT` became `ART12.BAK` and
`ART2.BAK`. The original `ART1.LUT` became `ART12.LUT`. A read-only
remount confirmed all three contents. After normal startup without
reflashing, the owner confirmed ART 1 Leica M and ART 2 Pro-Mist, and
rechecked ART 12 as **SD Gold**. This confirms two missing-file
fallbacks and a replacement in the menu. The initial report of
Metropolis was corrected by the owner.

Fast and ordinary synthetic exFAT replays with those filenames and
contents, in opposite directory orders, enabled only slot 12. Both
matched the Gold 200 record byte for byte, consumed the SD Gold label
in the English picker and stamped live mode 120 with tag `b678`.

The returned card still matched the updater, Gold and both backup
hashes. All four new RAW+JPEG pairs decoded, including their embedded
previews. Each pair agreed on time and private selector. All used
1/15 s, f/2.8, ISO 250, 20 mm, Auto WB and 3:2. All four RAW mosaics
developed in colour.

| Pair | Selector | Recipe | Saved result |
|---|---:|---|---|
| PC310185 | 69 | ART 2 · Pro-Mist | Colour with diffusion |
| PC310186 | 70 | ART 1 · Leica M | Equal RGB at every JPEG and embedded preview pixel |
| PC310187 | 69 | ART 2 · Pro-Mist | Colour with diffusion |
| PC310188 | 181 | ART 12 · SD Gold | Warm colour, median red minus blue shift +22 over 10,925 samples, compared with +20 in ART 1 |

To check diffusion, use the same cropped, resized preview and JPEG
as above. Subtract preview luma from JPEG luma, then subtract the
median difference at each preview luma to account for tone changes.
At preview luma 20–235, compare pixels whose surroundings (Gaussian
blur radius 4) are at least 40 codes brighter or darker than the pixel.
Both Pro-Mist exposures showed median residuals of +10 on the dark
side and −7 on the light side. All five other pairs, including SD
Leica M in ART 2 before the restart, measured 0 on both sides. This
supports restored diffusion without measuring the exact blend weights.

### Truncated ART 2

The third layout restores SD Gold in ART 1 and SD TRI-X in ART 12.
`ART2.LUT` is the first 527 bytes of SD Leica M, one byte below the
minimum length (SHA-256 `189b5d6fdc3d788f1cf4f1d566ffa69d36c58aa156a14781e1ad21e5a814438a`).
The full recipe remains in `ART2.BAK`. A read-only remount confirmed
all four files. The owner saw **Pro-Mist** in ART 2 as expected.

On return the same four files and the pinned updater matched their
hashes. The three new pairs agreed on capture time and private selector
within each pair. All used 1/15 s, f/2.8, ISO 800, 20 mm, Auto WB and
3:2. All three RAW mosaics developed in colour.

| Pair | Selector | Recipe | Saved result |
|---|---:|---|---|
| PC310189 | 70 | ART 1 · SD Gold | Warm colour, median red minus blue shift +22 over 12,297 samples |
| PC310190 | 69 | ART 2 · Pro-Mist | Colour and diffusion, median dark/light edge residuals +9/−7 |
| PC310191 | 181 | ART 12 · SD TRI-X | Equal RGB at every pixel in the JPEG and embedded preview |

The two valid slots had edge residuals of 0/0. Their colour and
monochrome results are opposite to their built-in defaults. This
confirms that rejecting ART 2 did not disable the other overrides.
The preceding layout change verified restart; no separate repeat
of the third layout's menu check was reported. Physical captures
cover ART 1, 2 and 12. All twelve slots were exercised in the emulator.

## Quality

Run `python3 -I 'research_notes/E-P5 SD/quality.py'` for host Clang
coverage and predicate mutation, and `guest.test.mjs` and `routes.test.mjs`
above for packed instruction checks. In `research_notes/E-P5 SD` use
the niced two-worker command in `pyproject.toml` and run `coverage run
--branch --source=build_sd -m unittest test_sd` with Radon complexity.

| Scope | Killed | Survivors | Maximum CRAP |
|---|---:|---|---:|
| Python builder | 339/340 | UTF-16LE codec name case is equivalent | 6 |
| C decoder | 38/38 | None | 15 |
| Packed routing and loader | 47/49 | Two equivalent low-bit changes to temporary WB tags: only bit 1 is tested before discarding that byte | 20 |
| Inherited neutral branches | 30/30 | None | Covered separately by the routing replay |

CRAP uses coverage.py function coverage for Python, LLVM branch coverage
for C and a conservative isolated-call instruction count for assembly.
No changed function exceeded 30.
