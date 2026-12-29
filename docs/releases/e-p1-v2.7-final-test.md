# E-P1 2.7 final candidate: camera test (one flash)

Card file: `build/e-p1-v27/card/DCOLYMP/E0689999.BIN` · **BODY 2.7**

SHA-256 `e551666f77e17f23034a88f779837bd18e373b76e0fb8c0a132a7afdae701a7b` (not camera-tested yet)

This is 2.7 beta 1 with **one byte changed**: the camera now shows BODY 2.7 instead of BODY 2.6. Part A checks that and the main
features. Parts B and C check what was never reported from a camera (listed in the beta 1 notes). Plan about 20 minutes, plus copying files.

If a step fails, write down its number and what you saw, and go on. If the camera freezes: battery out, battery in, next step.

## Before you start

1. **Camera language: English** (MENU > Setup). Other languages can crash with film looks (#178).
2. In the firmware you are leaving: Picture Mode Natural, Image Aspect 4:3, Fn FUNCTION on a stock value, IS OFF. Fully charged battery.
3. Copy your own `LOOKS` folder from the card to the computer. **Do not format the card if it holds photos you want to keep:**
   formatting erases them, and the earlier flashes of this camera worked without it.
4. On the computer, copy to the card:
   - `E0689999.BIN` into the folder `DCOLYMP` (the only file in it);
   - the three test looks `ART2.LUT`, `ART5.LUT` and `ART6.LUT` from `research_notes/E-P1 art vignette/looks/vig/` into `LOOKS`,
     over your own. Your ART 1, 3 and 4 can stay.
5. Flash: camera off, hold OK, switch on, release OK. Wait until the card lamp blinks. Switch off, then on.
6. Set RAW+JPEG, size L, 4:3, single frame.

## A. Version and main features (about 5 minutes)

| # | Do this | Pass if |
|---|---|---|
| A1 | MENU > Setup > FIRMWARE | **BODY 2.7**. (2.? = the self-check failed; 2.5 = it did not run; 2.6 = wrong file. Stop and report any of these) |
| A2 | Mode dial on P. Custom Menu D > BATTERY % ON and FILM NAME ON. Custom Menu A > FOCUS METER ON and PEAKING a colour. Picture Mode: any film look. MF, live view | Top left the name of the look, top right a percentage, near the bottom the REL bar and four corner marks; coloured edges on sharp detail. The bar grows as you focus |
| A3 | Mode dial on ART, slot 2. Take one photo | FILM NAME says VIG PRO-MIST. The photo is saved and plays back. Its name is checked on the computer (D2) |
| A4 | Mode dial on P, Picture Mode Natural. Custom Menu B > Fn FUNCTION > IMAGE ASPECT. In live view press Fn eight times | 16:9, 3:2, 6:6, 5:4, 2:1, 21:9, XPN, 4:3: one step per press |

## B. Never reported from a camera: battery and Fn (about 5 minutes)

| # | Do this | Pass if |
|---|---|---|
| B1 | BATTERY % OFF, power off and on. While the stock battery icon shows top right (on a full battery it goes after about 30 s): MENU > Custom Menu D > BATTERY % ON, back to live view | The number shows, and no part of the old icon is left behind |
| B2 | BATTERY % ON: press INFO round all live-view screens, open and close Live Control (OK), open MENU, play back a photo and press INFO there | No battery icon and no stray dots; everything else is there as usual. The number shows in live view only |
| B3 | Fn is still on IMAGE ASPECT, frame 4:3. Press Fn once in each of these: iAUTO, ART, SCN, movie, with a menu open, in playback, in magnified live view. Go back to P after each | The aspect is still 4:3 every time, and nothing freezes |
| B4 | Only if the battery happens to run low during the test | The stock blinking battery icon replaces the number. Otherwise write "not seen" |

## C. Vignette in ART 2 and ART 5 (about 10 minutes)

The test looks have strong dark corners. Point the camera at an evenly lit wall that fills the frame, on a tripod if you have one.
"Save time" = from pressing the shutter until the card lamp goes off.

| # | Do this | Pass if |
|---|---|---|
| C1 | Live view in ART 2, then ART 5 | FILM NAME says VIG PRO-MIST, then VIG TRI-X. Live view is smooth and has **no** dark corners (they are in photos only) |
| C2 | One photo each in ART 6, ART 2, ART 5. Time each save | All three have the same strong dark corners. Write the times down |
| C3 | Sequential drive: hold the shutter down in ART 2, then in ART 5. Then back to single frame | One photo per press |
| C4 | Size M, then size S: one photo each in ART 2 and ART 5. Back to L | Dark corners at both sizes |
| C5 | 20 photos in a row, changing slot each time: ART 2, ART 5, ART 6, ART 2, ART 5, ART 6 ... | No freeze. ART 5 always black and white, the others in colour; no blotches or patterns |
| C6 | Power off and on. Play back a few of these photos and zoom into a corner. Then live view in ART 2 | Photos and zoom are normal; the name is still VIG PRO-MIST |

## D. On the computer, and tidy up

| # | Do this | Pass if |
|---|---|---|
| D1 | The two checks below | `photo_check.py` ends with `0 errors`. `vig_measure.py`: at each size, ART 2 and ART 5 are within 0.05 of ART 6 at L |
| D2 | `exiftool -ImageDescription "/Volumes/NO NAME/DCIM/100OLYMP"` | The A3 photo says VIG PRO-MIST, in the JPEG and in the ORF |
| D3 | Put your own `LOOKS` files back, card in the camera, power on | Your own names show in the ART menu |
| D4 | One photo in ART 2 and one in ART 5 with your own looks, which have no vignette. Time each save | ART 2 glows, ART 5 is grainy black and white; no dark corners beyond the lens's own. Faster than C2 is expected |

```sh
cd tools && uv run --no-project --python cpython-3.12-macos-aarch64-none --with pillow --with rawpy python -I photo_check.py "/Volumes/NO NAME/DCIM"
cd tools && uv run --no-project --python cpython-3.12-macos-aarch64-none --with pillow python -I "../research_notes/E-P1 art vignette/vig_measure.py" "/Volumes/NO NAME/DCIM/100OLYMP/"*.JPG
```

(Each line starts from the repository folder. The test looks can be made again with `python3 -I make_looks.py OUT_DIR` in
`research_notes/E-P1 art vignette/`.)

**Before flashing other firmware later:** Picture Mode Natural, Image Aspect 4:3, Fn FUNCTION on a stock value, IS OFF.

## Checked on the computer, not on a camera

13 of 13 emulator checks pass on this exact card file (`python3 -I tools/make.py builds/e-p1-v27.json`), the same 13 as for beta 1. After the
emulated start-up the version digit is 7, and the camera's own FIRMWARE screen code writes "2.7" ("2.?" when the self-check fails, "2.5" when it
does not run). A byte-by-byte comparison with beta 1 shows one changed code byte, plus the checksum that covers it.

Not modelled, so these camera steps stay: how the LCD looks (A2), the menu round trip with the icon showing (B1), other screens (B2),
the camera modes other than P (B3), save times (C2, D4), the burst machinery (C3), the data cache over many shots (C5), and settings
and looks after a power cycle (C6). Details: `docs/specs/issue-179-firmware-version.md`.
