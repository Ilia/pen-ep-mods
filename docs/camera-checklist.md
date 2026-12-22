# Camera checklist before a release tag

Run this on the camera with the exact build that will be tagged. Tick each row; one failure means no tag.

Before flashing, on the computer: `python3 -I tools/release_check.py` (about a minute per build). Every row must say
OK and the last line must be `0 failed, 0 skipped`.

For E-P1 v26/v27, run `python3 -I tools/make.py builds/<name>.json` on the
exact candidate. It runs the [E-P1 emulator checks](../emulator/ep1-nostalgia-om.md)
before staging the card file. Confirm the printed hash matches the candidate.
`release_check.py` alone checks reproducibility, not the emulator or the camera.

Set up first: camera language English, image quality **RAW+JPEG**, an empty card, and the look files you ship in
`LOOKS/` at the top of the card (`ART1.LUT` to `ART6.LUT`, upper case).

| # | Do this | Pass if |
|---|---|---|
| 1 | Flash the build, restart, open MENU > Setup (spanner) > FIRMWARE | BODY shows the version of this release (2.4) |
| 2 | Shoot in P, A, S and M | Each takes a normal photo |
| 3 | In P, A, S and M, press ▲ and ▼ to change exposure compensation | The value changes and the preview brightens or darkens (in ART it has no effect: known open issue, see TODO.md) |
| 4 | Turn the dial to ART and shoot the slots **in this order: ART 5, ART 2, ART 6, ART 1**, then ART 3 and ART 4 | Every slot takes one photo with its own look; **ART 1 is in colour** (black and white there means stale colour settings); ART 5 is always black and white |
| 5 | In P, A, S and M, choose a film look in MENU > Picture Mode | The look is applied and the photo shows it |
| 6 | With a film look on (one ART slot, and a film look in P), select burst and hold the shutter down | Only one photo is taken each time |
| 7 | Set Picture Mode to Natural, select burst again, hold the shutter for 5 or more shots | Burst works as on stock firmware |
| 8 | Open Live Control (press OK in live view) in P and in ART | Live Control looks like stock (no PICTURE MODE row) |
| 9 | Switch to MF, set MENU > Custom Menu A > PEAKING to OFF, R, Ye, W one by one | Edges show in red, yellow, white (nothing for OFF) |
| 10 | Look at the ART slot names in the ART menu | They show the names from the look files on the card |
| 11 | Play back a RAW+JPEG photo and a burst photo | Each shows and zoom works |
| 12 | Switch the camera off and on | Mode, look, peaking and other settings are kept |
| 13 | Copy the card to the computer and run the photo check (below) | Last line says `0 errors`, and no warning says a decoder is missing |

Photo check (needs [uv](https://docs.astral.sh/uv/); replace the card path with yours):

```sh
cd tools && uv run --no-project --with pillow --with rawpy python -I photo_check.py "/Volumes/NO NAME/DCIM"
```

Before flashing any other firmware, set Picture Mode back to Natural. Never switch off or open the card door while the
card lamp blinks. More on film looks, bursts and the vignette: README, "Notes for 2.3 and 2.4".
