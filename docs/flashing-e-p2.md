# Flashing the E-P2: install, check, go back

> **Experimental, unofficial firmware. It can brick your camera.** Not made or checked by Olympus or OM Digital
> Solutions. Tested on one E-P2, whose stabiliser is broken. You flash it at your own risk.

No firmware file is published: you build it on your own computer from the official E-P2 1.3 file and the build spec of the
release. For a pinned release the build refuses to produce anything but the file with the published hash.

## 1. What you need

- An Olympus PEN **E-P2**. MENU → Setup → FIRMWARE shows its version.
- A **fully charged** battery. A flash that stops half-way can brick the camera.
- An SD card and a card reader. Copy your photos off the card first.
- A Mac or Linux computer with **Python 3.10 or newer**.

## 2. Build the firmware file

```sh
git clone https://github.com/Ilia/pen-ep-mods && cd pen-ep-mods
git checkout e-p2-v2.7-beta1
python3 -I tools/fetch.py e-p2              # the official E-P2 1.3 file from OM's update server, sha256 checked
python3 -I tools/make.py builds/e-p2-v27-beta1.json
```

`make.py` prints the path of the card file and its sha256. **Check that the sha256 equals the one in the [beta 1 release notes](releases/e-p2-v2.7-beta1.md)** and
that the line ends in `(pinned)`.

## 3. Flash the official 1.3 file first

If this camera has never been updated from a card like this, start with the **unmodified** file. That checks the updater on
your camera before any custom code is involved. Copy `firmware/OLY_E_070_1302_0000_0000.BIN` to the card as
`DCOLYMP/E0709999.BIN` and follow sections 4 and 5. FIRMWARE should then show BODY 1.3.

## 4. Before you flash

1. Set the camera language to **English** before installing 2.7. Other languages can cause a crash with film looks.
   If the stabiliser is broken, set **Image Stabilizer OFF** before installing 2.7. Before leaving 2.7, set **Image Stabilizer OFF**,
   Picture Mode Natural, Image Aspect 4:3 and Fn FUNCTION to a stock value.
2. Put the file in a folder `DCOLYMP` at the top of the card, named `E0709999.BIN`. **It must be the only file in that
   folder.** On a Mac, copy with `cp -X`, or delete any `._E0709999.BIN` afterwards.
3. Your own film looks go into a folder `LOOKS` on the same card ([look-files.md](look-files.md)).
4. Eject the card properly.

## 5. Flash

1. Card in, camera **off**.
2. **Hold OK**, switch the camera on, then release OK.
3. The screen stays black and the card lamp comes on. **Do not switch off, open a cover or remove the battery.** It takes a
   few minutes.
4. When the lamp **blinks**, the update is done. Switch off, then on.
5. **MENU → Setup → FIRMWARE** shows the version: 2.7 shows **BODY 2.7**, release 1.4 shows BODY 1.4, stock shows BODY 1.3.
   **2.?** means the start-up self-check failed: flash the official file and open an issue.
6. Set the camera language to **English**.

Then take a photo in P and one in an ART mode, and check live view and the menus.

## 6. Going back to stock

Use the official file, as in section 3, with the settings of section 4 first. **This has not been tried on an E-P2 yet.** It
worked on an E-P1 with the same steps. If you try it, please report the result.

## 7. Troubleshooting

| What you see | What to do |
|---|---|
| Holding OK at power-on starts the camera normally | The camera did not find the file. Check the folder `DCOLYMP`, the name `E0709999.BIN`, and that it is the only file there. |
| The lamp never blinks | Do not switch off. Leave it at least 30 minutes. If it still does not blink, open an issue before you do anything: no recovery from a stopped flash has been tested. |
| The camera freezes in normal use | Take the battery out and put it back. Never during a flash. |
| `make.py` says `refusing: firmware/... is not the stock file` | Delete that file and run `fetch.py e-p2` again. |
| `make.py` says `refusing: result ... is not the pinned ...` | The checkout does not match the release. Check out `e-p2-v2.7-beta1` again, with no local changes. |
| `fetch.py` says the catalog no longer offers the file | OM's server has changed. Open an issue. The right file has sha256 `c2b0adb18a84a8e45d1c8b646d1b59b0a59479bd6202477a89ab7effc6c51df7`. |

There is no signature on these files, so the camera would also accept a damaged or wrong one. Only use a file that `make.py`
made on your own computer.
