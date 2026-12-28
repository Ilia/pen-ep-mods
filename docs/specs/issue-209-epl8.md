# E-PL8 2.7 — fourteen SD looks

[Scope](https://github.com/Ilia/pen-ep-mods/issues/209): extend the
[six-slot camera pass](issue-196-epl8.md) to the first variant of all
14 ART families. Keep stock Fn and the nine ratios. Use **OK → Picture
Mode**. No live reload: restart after changing the files.

## Builds: reproduce and rebuild

| Spec | Updater SHA-256 | State |
|---|---|---|
| `builds/e-pl8-v27-crops-sd-14.json` | `3f4bf3600fb56269c3e556056062b2ceb0b12809faa18130be46a2c20cf23b6a` | On camera: [ART7–14 menu names confirmed](#camera-result). Rendering and photo descriptions pending. |

Local read-only copy: `build/epl8-stages/e-pl8-v27-crops-sd-14/3f4bf3600fb5/`.
The updater is in `card/DCOLYMP/`, the fourteen inputs in `fixtures/LOOKS/`.
The spec SHA-256 is `babaeaa86230572a464eb3bdc602e8ce3a4ef9fdcb4b72cb59c8f0c1d1a29a26`.

From the repo root with the pinned `third_party/om-emu` checkout, Node
on the path and the build gate's `build/node/bin/node`:

```sh
python3 -I tools/fetch.py e-pl8
python3 -I tools/make.py builds/e-pl8-v27-crops-sd-14.json
```

To regenerate the spec, use the MN10300 cross tools in `build/toolchain/bin`
and `builds/e-pl8-v27-crops-exif-2.json`. The builder checks stock and
parent hashes, links the guest into empty MAIN padding and compares all
three decoded blocks against the independently linked result.

```sh
python3 -I tools/epl8_sd_bank.py --art14
python3 -I tools/test_epl8_crops.py CropTrials.test_art14 CropTrials.test_sd_bank CropTrials.test_orf_description
```

For guest tests build the parent updater first. The bounded test starts
from that parent. Native replay checks the packed candidate against the
linked parent before executing the packed image.

```sh
python3 -I tools/make.py builds/e-pl8-v27-crops-exif-2.json
node --test emulator/epl8/sd-bank.test.mjs
node --test --test-concurrency=1 --test-name-pattern='E126 native fourteen|E126 Picture Mode: all fourteen' emulator/epl8/sd.test.mjs
```

## Verification

The packed MAIN digest is `7a488dd167f85b523c04fbc657616132b2e3abdefaf748f74f735f5d56575ceb`.
The build gate checked the reset prefix, peaking, crops, release, tone
and description serialisation. The three builder tests reproduced this
spec, revision 4 and the earlier ORF correction.

The bounded guest suite passed 21 tests. It exercised all files, no
valid files, alternating masks and each file alone. It checked the
14 first variants, 28 alternate requests, original fallback destinations,
English labels and icons, unrelated English IDs, other language tables,
short reads, failed closes, masked ORF and JPEG outputs, user text,
loss of ownership and an unnamed 528-byte file after a longer file.
These tests inspect addresses and serialised bytes, not rendered photos.

Nine native starts of the packed updater passed on virtual FAT16 cards.
The three Picture Mode runs compared the firmware-rendered screens
with no files, all files and alternating files. Each of the 14 screens
changed with its file and matched the corresponding control without it.

| Startup case | Delay per queued read | Reads | Guest completion |
|---|---:|---:|---:|
| All 14 | 1 ms | 56 | 167.06 ms |
| All 14 | 150 ms | 56 | 8514.67 ms |
| ART14 only | 5 ms | 30 | 286.55 ms |
| Mixed, mask `2555` hex | 1 ms | 54 | 164.82 ms |
| Original ART5 only | 1 ms | 30 | 138.23 ms |
| Empty LOOKS | 0 ms | 28 | 108.19 ms |

The first ART5 run exceeded the host timeout during a load-related
pause. The isolated rerun passed. The slow case shows why an early shot
may precede selection. The test waits for completion before opening the
menu. These times are simulated, not measurements of the physical card.

Separately, the packed guest selected all fourteen local camera fixtures
and serialised their names for all three output types with initial pool
words `4` and `104` hex. The latter models the observed exFAT allocation,
not a full exFAT boot.

Scoped source mutations: 47 guest, linker and replay changes, six
builder changes, three boot-selection changes and four packed-gate
changes were caught. No survivors. Maximum production CRAP was 25
for the two new dispatch paths (90/90 and 108/108 guest instructions).

## Routing and fallback

The loader tries `LOOKS/ART1.LUT` through `LOOKS/ART14.LUT` in numerical
order with no leading zeros. It still uses one 16 KiB reservation, the
revision 4 buffered reader and the same lock and publication rules. Each
read closes before the next file reuses the staging buffer. Offsets in
slot 42: curves `+0000`, wheels `+1c00`, ART1 matrix `+1e20`, 16-bit
acceptance mask `+1ff4`, labels `+2000`, path `+2300`, input `+2400`.
The status messages on the ART5 row are gone.

| ART | Family | Colour ID | Effect | English plain / icon ID |
|---|---|---:|---:|---|
| 7 | Diorama | 106 | 9 | 61 / 603 |
| 8 | Cross Process | 107 | 10 | 60 / 582 |
| 9 | Gentle Sepia | 108 | 14 | 63 / 650 |
| 10 | Dramatic Tone | 109 | 20 | 62 / 583 |
| 11 | Key Line | 119 | 25 | 1584 / 1585 |
| 12 | Watercolor | 120 | 33 | 1849 / 1850 |
| 13 | Vintage | 121 | 36 | 1161 / 1163 |
| 14 | Partial Color | 122 | 39 | 1162 / 1164 |

MAIN `+476f6b` and `+4751d8` select private curves and colour wheels
only for the eight exact first-variant requests with a published file.
Every miss replays the displaced stock instructions. ART1–6 retain their
existing built-ins and ART5's two grain passes. A missing or rejected
ART7–14 file leaves Olympus processing and names in place. An accepted
unnamed file changes rendering but retains the original name. Only
English plain and icon rows change. Other effects, including selective
colour, blur, grain and outlines, may still affect the result. This is
the 2.7 LUT1 format, with the same limits on matrix, white balance,
radial gain and adjustment fields as the six-slot loader.

`+21aa62` reads parameter `44c1` into shot byte `+18889`. `+49ca6d`
normalises zero to I for processing. In the MakerNote writer at
`+4a620e`, Soft Focus, Light Tone and Gentle Sepia have fixed effects.
Accept zero as well as one for those three only. Require the matching
effect pair and ART ID, or the exact cleared ART pair on ORF type 2.
Keep user descriptions. Hardware still needs to confirm the
[ART2 and ART4 correction](issue-199-epl8.md).

## Camera result

The updater and all fourteen test files matched the archive after
remounting the card. The owner confirmed **OK → Picture Mode** showed
`SD DARK 7` through `SD DARK 14` in ART7–14. This confirms the eight
new English menu names on the camera. The next check is the ordered
4:3 RAW+JPEG set from ART1 through ART14.

## Camera test

The local test set is `build/e-pl8-v27-crops-sd-14/fixtures/LOOKS/`.
ART1–6 reproduce the returned `PC280270` card, including **SD DARK**
and **SD DARK 4**. For each new slot copy the archived revision 4
ART3 file, halve each unsigned 16-bit curve entry at offset 16 (round
down), and replace the 16 bytes at offset 706 with the zero-padded
ASCII string `SD DARK n` for n = 7…14. These intentionally use the same
half-strength curve and colour wheels, so differences between them
help identify remaining native effects.

1. Keep the previous six-slot revision 4 and stock 1.1 recovery images
   available. Check normal startup and restart. Stop if the camera hangs,
   restarts unexpectedly or cannot save.
2. Use English, 4:3, RAW+JPEG and constant light. In **OK → Picture Mode**
   choose variant I where available. Check the 14 card names in order.
   Photograph the same scene once per slot, keeping exposure and white
   balance fixed where possible. Include colour, a neutral area and detail.
3. Check review and playback. Return the card for decoding the pairs.
   Check ART2 and ART4 names in both formats and the new eight curves
   against matched RAW levels. Record any extra Olympus effects.
4. Without reflashing, remove the additional eight files and restart.
   Compare the same eight shots with the stock names and rendering.
   Check one alternate variant, saved selection, and that the first six
   files still load. Check a mixed card including an invalid new file
   and a valid ART14 file.
