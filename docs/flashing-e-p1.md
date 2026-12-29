# Flashing the E-P1: install, check, go back

> **Experimental, unofficial firmware. It can brick your camera.** Not made or checked by Olympus or OM Digital
> Solutions. Tested on one E-P1. You flash it at your own risk.

This page covers the E-P1 (stock firmware 1.4) and the releases in [docs/releases/](releases/). No firmware file is
published: you build it on your own computer from the official OM file and the build spec of the release. The build
refuses to produce anything but the exact file that was tested on a camera.

## 1. What you need

- An Olympus PEN **E-P1** on stock firmware 1.4 or an earlier release of this project (MENU → Setup → FIRMWARE shows
  BODY 1.4, or BODY 2.x for a build of this project).
- A **fully charged** battery. A flash that stops half-way can brick the camera.
- An SD card you can **format in the camera** (everything on it is erased).
- A Mac or Linux computer with **Python 3.9 or newer** and an SD card reader. Nothing else is needed to build a
  released version.

## 2. Build the firmware file

```sh
git clone https://github.com/Ilia/pen-ep-mods && cd pen-ep-mods
git checkout <release tag>                  # e.g. e-p1-v2.6; the tag is in the release notes
python3 -I tools/fetch.py e-p1              # the official E-P1 1.4 file from OM's update server, sha256 checked
python3 -I tools/make.py builds/<spec>.json # the build spec named in the release notes
```

`make.py` prints the path of the card file and its sha256, for example:

```
e-p1-v26: emulator checks skipped: the result is the pinned, camera-tested file (--check runs them)
e-p1-v26: ... model 0680
  build/e-p1-v26/card/DCOLYMP/E0689999.BIN
  sha256 772f95cddabbc1875fbc87313cdcab21aec2bb925c0035cdca3d0bbe8a7e1f1d (pinned)
```

- **Check that the sha256 equals the one in the release notes** and that the line ends in `(pinned)`. A released build
  can only produce that file: `make.py` refuses anything else.
- The emulator checks are for development builds; a released (pinned) build skips them, because matching the tested
  file byte for byte is the stronger proof. To run them anyway (Node 24 and the
  [emulator setup](../emulator/ep1-nostalgia-om.md#one-time-setup) needed): `python3 -I tools/make.py --check builds/<spec>.json`.
- If `fetch.py` says the catalog no longer offers the file, OM's server has changed; see [Troubleshooting](#6-troubleshooting).

## 3. Before you flash

Settings that other firmware does not know must be put back to stock values first. In the firmware you are
**leaving**:

1. **Picture Mode → a stock entry** (e.g. Natural), not a film look in Picture Mode 7–12.
2. **Image Aspect → 4:3** if it is set to 2:1, 5:4, 21:9 or XPAN (XPN).
3. **Custom Menu B → Fn FUNCTION → a stock value**, not IMAGE ASPECT (2.7) or PICTURE MODE (2.5 on).
4. **IS → OFF**, as in the tested sequence.

Then:

5. Format the card **in the camera** (Shooting Menu 1 → CARD SETUP → FORMAT).
6. On the computer, make a folder `DCOLYMP` at the top of the card and copy the built `E0689999.BIN` into it.
   **It must be the only file in `DCOLYMP`.** On a Mac, copy with `cp -X` (or delete any `._E0689999.BIN` file
   afterwards) so no hidden extra file lands next to it.
7. Eject the card properly.

To use your own film looks, also put the `LOOKS` folder on the card (see [look-files.md](look-files.md)); it can stay
on the card while you flash.

## 4. Flash

1. Card in, camera **off**.
2. **Hold OK**, switch the camera on, then release OK.
3. The screen stays black and the card lamp comes on. **Do not switch off, open the battery or card door, or remove
   the lens** while this happens. It takes a few minutes.
4. When the lamp **blinks** (about twice a second), the update is done. Switch off, then on.
5. **MENU → Setup → FIRMWARE** shows the version: 2.7 shows **BODY 2.7**, 2.6 and 2.7 beta 1 show **BODY 2.6**, stock
   shows **BODY 1.4**. In 2.7 a start-up self-check writes the last digit: **2.?** means the check failed and **2.5**
   that it did not run. If you see either, flash stock (section 5) and open an issue.

Take a photo in P and one in an ART mode, and check that live view and the menus work. The release notes list what
to check for each version.

## 5. Going back to stock

Flash the official file the same way: `firmware/OLY_E_068_1402_0000_0000.BIN` (downloaded by `fetch.py` in step 2),
copied to the card as `DCOLYMP/E0689999.BIN`, alone. Do the settings of section 3 first (Picture Mode, Image Aspect,
Fn FUNCTION, IS). Afterwards FIRMWARE shows BODY 1.4.

Tested on one E-P1 on 2026-12-24: from the 2.7 beta back to stock 1.4, and from stock 1.4 to the 2.7 beta again.
Your photos and the `LOOKS` folder on the card are not touched by a flash.

## 6. Troubleshooting

| What you see | What to do |
|---|---|
| Holding OK at power-on starts the camera normally | The camera did not find the file. Check the folder name `DCOLYMP`, the file name `E0689999.BIN`, that it is the only file in the folder, and that the card was formatted in the camera. |
| The lamp never blinks | Do not switch off. A flash takes a few minutes; leave it at least 30. If it still does not blink, open an issue before you do anything: no recovery from a stopped flash has been tested. |
| `make.py` says `refusing: firmware/... is not the stock file the spec names` | The file in `firmware/` is not the official 1.4 file. Delete it and run `fetch.py e-p1` again. |
| `make.py` says `refusing: result ... is not the pinned ...` | The checkout does not match the release. `git checkout <release tag>` again, with no local changes. |
| `fetch.py` says the catalog no longer offers the file | OM's server has changed. Open an issue; do not use a firmware file from elsewhere unless its sha256 is `5d132d8482714294a8157f3dc857a93550fdd9a3c3e2cb42714daf4c2dcbe654`. |
| Something is wrong after flashing | Flash stock (section 5), then open an issue with the release, what you did and what you saw. |

The camera checks only a checksum per block; the build recomputes it. There is no signature, so the camera would also
accept a damaged or wrong file: that is why the build refuses anything but the tested file, and why the file must
come from `make.py`, never from someone else.
