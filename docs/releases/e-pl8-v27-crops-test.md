# E-PL8 2.7 crop trials

**Combined trial failed the camera framing check.** The owner's Live
Control photos show the correct Large labels but no corresponding wide
letterbox. Do not use the size strings as evidence of the preview or file.
The earlier 5:4-only build produced a centred 5:4 JPEG/ORF pair.

### Additional 320×240 path

The native lab stops the initial stream at frame 59. In the stock lab run
`OK DOWN DOWN RIGHT OK MENU MENU HALF` restarted the stream with ID 3.
CPU reads from MAIN +`5ec3c4 + 10*id` at +`4cc38f/4cc39c` and
+`4cc25b/4cc269/4cc276` supplied 320×180 at (0,30). Replacing RIGHT
with LEFT on the combined trial selected XPN but returned 288×240 at
(16,0), the original 6:5 framing. The separate 448×288 routine wasn't
observed during the selection trace. The grey lab compositor cannot
establish whether the LCD uses this rectangle directly.

Changing only the three rows in emulated RAM after boot made the running
guest read 320×118 at (0,61) for XPN, 320×138 at (0,51) for 21:9 and
320×160 at (0,40) for 2:1. The last two used `OK DOWN DOWN LEFT LEFT OK
MENU MENU HALF OK LEFT OK` from startup. This confirms which rows the guest
uses. The experiment did not generate firmware or test saved photos.

`node emulator/check_pen.mjs 126 --check-framing < decoded-main.bin`
executes both 320×240 lookups for all nine IDs. Stock and the single
5:4 trial pass. The combined trial fails on ID 6 (280×240), 7 (288×240)
and 8 (320×228). Without the flag the runner reports mismatches on
stderr so historical builds remain reproducible. `--json` includes
`framing` separately from the original `crops` size and window fixture.

**Development images only.** Test the [label probe](../specs/issue-208-epl8-flash-test.md)
first. The crop trials are separate from that probe and contain no other
2.7 features. The menu numbers below are not measurements of captured files.

| Trial | Image Aspect | Large | Emulated window (448×288 canvas) |
|---|---|---|---|
| `54` | 5:4 | 4320×3456 | 420×288 at 14,0 |
| `21` | 2:1 | 4608×2304 | 448×192 at 0,48 |
| `219` | 21:9 | 4608×1976 | 448×164 at 0,62 |
| `xpn` | 65:24 | 4608×1704 | 448×141 at 0,73 |
| `crops` | All four, following the five stock choices | As above | As above |

## What changed

Setting 270 now points to an extended byte list at MAIN +0x37cd40.
The summary and picker have separate counts and label records. Their
extended tables at +0xd20100 copy the stock entries and add ASCII labels,
full RAW dimensions and eight size strings. The guest uses these strings
in Shooting Menu 1. Editing settings 511/512 are unchanged.

Live Control uses a separate size lookup at +0xa16d02. The first trials
at `6ef5a9d` left its outputs unset for the new IDs. XPN displayed
19712×24595. Do not use those images. The revised lookup reads eight
extended rows at +0x37cd50 after the ID list. The sidebar and bottom
strip share the extended label tables. `OK DOWN DOWN LEFT` now shows
XPN and 4608×1704 on the combined trial.

5:4 uses the original slot 5. The wide trials change slots 6, 8 and 7.
At +0x4e10c4 the code reads the aspect ID from a2 and selects the native
height path for stock wide IDs 2, 3, 8 and the added wide slots. The size
tables use the 4:3 widths and nearest eight lines (two for the thumbnail).
Unused sizes, including column 21, remain zero. The movie row stays stock.
The shooting HUD outside Live Control, playback, actual masks and file
writers still need separate checks.

## Reproduce in the emulator

After building the images, run:

```sh
python3 -I tools/test_epl8_crops.py
node --test emulator/check_pen.test.mjs
node --test emulator/epl8/boot.test.mjs
node emulator/epl8/boot.mjs build/aspect.png --candidate e-pl8-v27-crops --card blank MENU RIGHT DOWN DOWN DOWN DOWN RIGHT UP
```

The picker opens at 4:3. UP wraps to 65:24, then 21:9, 2:1, 5:4 and
stock 3:4. The regression compares pixels including the displayed sizes.
For one trial, replace `crops` with its suffix. To check the saved value,
append `OK MENU --save-settings build/aspect.banks` using a new filename,
then restart with the same candidate, `--card blank --settings build/aspect.banks MENU`.
The 65:24 selection survived this restart with ID 7 in both settings banks.

## Camera checks still required

1. After a successful flash probe and a confirmed stock return path, start
   with an individual trial, the camera on 4:3 and a fully charged battery.
   Confirm the file on the card matches the pin in the issue spec.
2. Check all five original options and the new ratio in Shooting Menu 1
   and Live Control. Confirm, power cycle and check both surfaces. Stop on
   missing labels, lockup, errors or a wrong selection.
3. On a fixed grid compare preview, AF points, peaking borders, saved JPEG
   and playback. Check all eight sizes. Keep a paired ORF and check its
   full sensor area and crop metadata. Repeat in portrait and with ART.
4. Return to 4:3 before changing firmware. Repeat on the combined trial
   only after individual results. Record the body, hash, files and failures.
