# E-P5 BODY 1.Y · SD recipe camera check

**Camera result, 31 December 2026:** the owner saw the SD prefixes.
The three new RAW+JPEG pairs confirmed warm colour in ART 1 and
monochrome in ART 2 and ART 12 in Manual. The raw mosaics retained
colour. [Photo measurements](../specs/issue-205-e-p5-sd.md#camera-results).

**Restart passed for names and saved photos.** With SD Gold moved to
ART 12 and both other files set aside, the owner confirmed Leica M,
Pro-Mist and SD Gold in ART 1, 2 and 12. Four RAW+JPEG pairs confirmed
monochrome, colour with diffusion (twice) and warm colour respectively.
No firmware update was needed.

**Mixed-file check passed.** The owner saw Pro-Mist for the truncated
ART 2. PC310189–PC310191 confirmed warm SD Gold in ART 1, colour with
Pro-Mist diffusion in ART 2 and monochrome SD TRI-X in ART 12. Only
the broken recipe fell back. The full SD Leica M file is in `ART2.BAK`.

## Prepare

1. Before updating, note your settings and check live view, autofocus
   and playback. Select Natural, single shot, RAW+JPEG and 4:3. Charge
   the battery. Keep the original Olympus 1.8 recovery image available.
2. Only with the owner's authorisation, copy the updater from
   `build/e-p5-v27-sd/card/DCOLYMP/E1089999.BIN` to `DCOLYMP/E1089999.BIN`
   and the three sample files from `build/e-p5-v27-sd/samples/LOOKS/`
   to `LOOKS/` at the card root. Check existing files before replacing
   anything. Verify bytes after a read-only remount and eject.

| File | SHA-256 |
|---|---|
| 1.Y updater | `daeaeae72051ed1db70b1316d066f516790484a2a547d695a7f6bccb8db10717` |
| ART1.LUT | `42509a6d179a800633935254212ae0ee4da9a577bf026f5097058dbcff20d162` |
| ART2.LUT | `aef4c890172852d54fdf1ad7805d7453b8bc900c391aa2a393449ae8a8457543` |
| ART12.LUT | `c36f640e218151bffcc6bcafe193ebf85df3e5d3e14301434e921faaf2a521ed` |
| Stock 1.8 updater | `cc59a4e13b3bf6c46405bd396975cb9c93a7634b7a4a36822259b1fc498b5cfd` |

## Install once

Insert the card with power off. Hold OK and switch on. Wait for the
steady front lamp followed by the regular completion blink. A rapid
error blink is different. If completion is uncertain, keep power
connected and report the pattern. After completion switch off, wait
five seconds and release OK. Start normally **without holding OK**.

Confirm BODY **1.Y**, retained settings, autofocus, live view, capture
and playback. Stop if the camera freezes, loops, powers off unexpectedly
or produces damaged files. If normal startup fails, try a shooting card
without `LOOKS` after powering off. A rollback needs separate approval.

## One colourful subject, Manual dial

Use the English Picture Mode picker and shooting menu. Include fine
detail and a bright edge. For each row compare the live view with
the JPEG in playback and check that the ORF and JPEG both save.

| Picture Mode | Expected |
|---|---|
| Natural | Colour reference |
| ART 1 · SD Gold | Warm colour instead of monochrome Leica M |
| ART 2 · SD Leica M | Monochrome without Pro-Mist diffusion |
| ART 3 · Orange & Teal | Built-in colour; no file in this slot |
| ART 12 · SD TRI-X | Monochrome instead of Metropolis |
| Natural | Original colour returns |

Select ART 2 again. Note the variant and aspect. Highlight a different
choice, cancel, then power off and start normally. Check that ART 2
and its SD name, variant, aspect and monochrome rendering return.

## Check fallback without reflashing

With power off, use a second shooting card without recipe files, or
remove the test files with the owner's permission. On normal startup
expect ART 1 Leica M, ART 2 Pro-Mist and ART 12 Metropolis. Confirm
Pro-Mist is in colour again. For the mixed-file check, use the samples
with only ART 2 truncated below 528 bytes. Expect Pro-Mist between
working SD Gold and SD TRI-X. Restore a valid file and power-cycle
again. Record the names, any startup delay or errors and the photo
numbers for each case.

For regular use put E-P1 2.7 LUT1 files in `LOOKS/ART1.LUT` through
`LOOKS/ART12.LUT`. Names are optional, up to 15 printable ASCII
characters. This trial uses the tone curve, colour wheel, matrix and
white balance. It does not apply vignette or picture settings.

[Build, emulator evidence and limitations](../specs/issue-205-e-p5-sd.md)
