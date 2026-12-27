# E-P5 2.7: nine aspect ratios

Setting 271 keeps 4:3, 16:9, 3:2, 1:1 and portrait 3:4 in native order.
The new choices are 5:4, 2:1, 21:9 and 65:24. The complete value list
is `1,3,2,4,9,5,6,8,7`. The stock list at `0x7E54795A` stays intact.
Changing only the setting produced a 4320×3456 file but left the popup
on 3:4 and the menu row blank. The popup, size labels, menu row and
shooting display use separate lookups.

## BODY 1.A observations

The first packed trial used 144 operations. MENU, RIGHT, UP, UP, RIGHT,
then four UP presses, OK and MENU selected 5:4. One DOWN instead of
four UP on subsequent visits stepped through the other additions and
wrapped to 4:3. The popup and row showed the new labels. RAW still read
4608×3456. The shooting badge was blank.

| Choice | Live origin | First review | Second review | JPEG and EXIF |
|---|---|---|---|---|
| 5:4 | 16,0 | 600×480 | 563×480 | 4320×3456 |
| 2:1 | 0,80 | 720×360 | 720×240 | 4608×2304 |
| 21:9 | 0,103 | 720×308 | 720×175 | 4608×1976 |
| 65:24 | 0,122 | 720×265 | 720×130 | 4608×1704 |
| 4:3 | 0,0 | 640×480 | 640×480 | 4608×3456 |

The second review operation receives the first rectangle. These are
native scaler results, not measurements of encoded pixels. The lab
supplies synthetic statistics and models JPEG registers without encoding
an image. Playback, optical framing and physical operation remain unverified.

## Builds: reproduce and rebuild

| Build spec | Firmware SHA-256 | Pinned | State |
|---|---|---|---|
| `builds/e-p5-v27-aspects.json` (BODY 1.A) | `ae1e108d403b60f3fb76404f614fc7b546032a3d79b0ca23096f8358e2f139f4` | no | built, emulator only |

From the repository root with Python 3, the pinned om-emu submodule and
Node under `build/node/bin`:

```sh
python3 -I tools/fetch.py e-p5
python3 -I tools/make.py builds/e-p5-v27-aspects.json
```

To regenerate the spec from the local stock file after fetching it:

```sh
python3 -I tools/oe.py unpack firmware/OLY_E_108_1800_0000_0000.BIN
python3 -I 'research_notes/E-P5 aspects/build_aspects.py' builds/e-p5-v27-aspects.json
python3 -I 'research_notes/E-P5 aspects/test_aspects.py'
```

The builder checks the decoded 1.8 MAIN digest and emits guarded edits.
The packer checks the stock file, repacks it and runs the guest routines,
including the choice list, both live windows and both review scalers.
The local card copy is for the emulator only.
