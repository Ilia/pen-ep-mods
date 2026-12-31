# E-P5 stills and RAW replay review

Reviewed [the stills draft](https://github.com/Ilia/pen-ep-mods/pull/222)
at `06f7ba8908b91ff85e997a0575091fb0a2b32682` against `efc5a6a`.
The stills evidence is reproducible without the shortcut or peaking
drafts. It covers six looks and nine crops, not the later twelve-look
SD firmware.

## What belongs to this review

The three-dot diff has 396 paths. The following filter selects the 99
E-P5 paths: 12 manifests, six notes, 27 research files and 54 emulator
files. It excludes changes to other cameras and to shared tools.

```sh
git diff --stat efc5a6a...06f7ba8 -- emulator/e108 'emulator/*e108*' \
  'research_notes/E-P5*' 'builds/e-p5*' 'docs/specs/*e-p5*' 'docs/specs/*ep5*'
```

Those paths alone are **not a standalone port**. `gen_e108.py` imports
`bit_search` from `gen_e085.py`; E108 also uses the instruction helpers
in `e085/frames.mjs` and the file checker in `e085/photo.mjs`. The
shared `check_pen.mjs` mixes E108 checks with other bodies and imports
`review-area.mjs`, `live-window.mjs` and E085 helpers. The coordinator
needs to reconcile those dependencies on main. Use the frozen revision
for the run below. Do not take the entire branch as an E-P5-only diff.

## Builds: reproduce and rebuild

| Spec | SHA-256 of E1089999.BIN | State |
|---|---|---|
| `builds/e-p5-v27-stills.json` | `80dec64cca6321f70bc6b09e57f85d2e5d90797aee385d640150b5195b77e0d1` | BODY 1.L, emulator only, unpinned |

Use `om-emu` at `291b4ab96180655dbcd89f1fb5f1491a1bc18c8e`.
The builder checks the component manifests and their edit ranges.
The regenerated 224-operation spec matched the committed bytes
(`57c96863d24605a04dcc23c5d0dfdc5f8fff22929bc12d3853a7378d3db9024d`).

```sh
python3 -I tools/fetch.py e-p5
python3 -I emulator/gen_e108.py
python3 -I 'research_notes/E-P5 integration/build_stills.py' builds/e-p5-v27-stills.json
python3 -I tools/make.py builds/e-p5-v27-stills.json
python3 -I emulator/check_e108.py build/e-p5-v27-stills/card/DCOLYMP/E1089999.BIN
```

## Evidence

I checked the archived `stills-corrected-44.log` and the independent
30 December `stills.tap` against `check_e108.verify` from this revision.
Both reports have the correct image hash and all 44 named passes:
update 2, routines 16, panels 4, crops 6, shots 7, RAW 6, banks 3.
Neither report has a failure, cancellation, skip or TODO. The updater
checks include damaged input, installation and stock rollback.

The RAW series checks Natural RAW followed by eight ART pairs on stock
and 1.L. Six names change; the two neighbouring modes keep the stock
description. An encoder error can still create an ORF; the test rejects
the capacity-sized strip. The first pair after each restart requires
Natural, RAW start, Natural, strip lengths, ORF writer, TRI-X curve,
JPEG writer, in that order. The ORF retains the sensor frame, while
the 65:24 JPEG is 4608×1704. Both writers receive the checked matrix,
gains, wheels and white balance.

`banks.test.mjs` compares the snapshot with all 131,072 MODE bytes
at `0x6041D764` and 65,536 EEROM bytes at `0x6040D764`. It rejects
wrong lengths before copying either bank. Only the writer boot gets
RAM. Fresh fast and ordinary boots get its flash pages alone. They
must restore variant 1 at `0x6041D7DF` and mode 104 at `0x6042E294`,
on opposite sides of the old 64 KiB boundary, plus live mode/variant,
paired quality, framing and matching first-shot results.

I also repeated the paired branch of `banks.test.mjs` on the verified
1.L container. Both first exposures passed `restoredShot` and returned
identical ORF and JPEG hashes between starts. At live view the fast
boot matched all 131,072 bytes of the writer boot. Ordinary differed
from fast at `6042C8D4` (4→1), `6042C904` (1→0), `6042CA68` (104→2)
and `6042CCE8` (7→1). These are not the saved or live selectors.

To distinguish restore from later start-up changes, I replayed the
same keys on stock and 1.L. I compared the entire 128 KiB write from
`0x6041D764` to `0x400A0000`, the flash read into `0xBFFCA000` and
the MODE bytes on entry to `0x7E141AAF`, before its first save.
On each image the write, both reads and both restored banks matched
byte for byte. The write differed from the original menu snapshot
only in header bytes 2–4.

| Image | MODE SHA-256 before the first save, both starts |
|---|---|
| Olympus 1.8 | `b487e5a85627617ec2adb5b98b8de933fbded618079e4cd759541ecdfec4f50d` |
| BODY 1.L | `f37e9e1b4171c72b74b05f88b6b3d9b53ae289a7fc041b75e68d869cdbd1de12` |

Ordinary startup kept that bank intact. Fast startup then changed
the same four bytes on both images. The final Left press selects
the last ratio, 9 on stock and 7 on 1.L, explaining the different
aspect value in the fourth byte. No bank data was lost.

### Independent settings check

I verified the input hashes in `reports/E108-2026-12-30` and reran
the shared reader from the code directory on the archived native
`stock` and `stills` captures, using the seven pre-existing stock
expectations. For each checkpoint and transition use:

```sh
python3 -I firmware/camera/pen_camera.py snapshot e-p5 "$capture" > "$snapshot"
python3 -I firmware/camera/pen_camera.py check "$stock" "$candidate"
python3 -I firmware/camera/pen_camera.py check "$before" "$after" --expect "$expected"
```

Inputs: `firmware-210/build/settings-e108-suite/<image>-<checkpoint>.txt`
and `firmware-210/build/settings-e108-1.8/stock-<before>-<after>.diff.json`.
All eight pairs matched across 821 rows. All seven transitions on each
image matched: idle to repeat none, English 1009, ART 5 rows 111/262/295/363,
cancel none, 16:9 confirmation 271, fast restart third fields of 111
and 271, ordinary restart from confirmation none. Peaking stayed White
and Off. This shared 16:9 control is separate from the 65:24 paired shot.

On the eventual combined camera build, check the first real RAW+JPEG
after power-off, decode both files, check the crop and film rendering,
then confirm playback and live view resume. The emulator models encoder
completion and file layout, not compressed sensor pixels or power loss.
