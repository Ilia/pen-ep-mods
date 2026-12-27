# E-PL8 2.7 · SD looks and EXIF with stock Fn

**Withdrawn. Do not flash.** The owner reported a boot loop on the
physical camera. The cause is unknown. No camera result is available
for the loader, photographs or EXIF. Use official E126 1.1 for recovery.

`builds/e-pl8-v27-crops-sd-exif.json` · SHA-256
`f302eb94ba621fb56d5240fd05e51639f666481e4f60a08c0103b8a925c5d12f`.
[Rebuild instructions](../specs/issue-207-epl8.md#sd-looks-and-exif-with-stock-fn).
This trial keeps the corrected badges and original Fn button. The
[brief distortion at power-on](e-pl8-v27-crops-test.md#brief-distortion-on-power-up)
remains under investigation.

The LUMIX card had the badge updater and no LOOKS folder. The replacement
updater and `LOOKS/ART5.LUT` both matched their SHA-256 pins on read-back
before ejection. Both still matched when the card returned after the
boot loop. The card now holds the official 1.1 updater (verified SHA-256
`923aab3d8e761c3b4a3108bcc6059b10ff6a9055a0630e0aea8a4707c59daeeb`).
The test LUT was removed and the card ejected. The camera result without
the card and recovery outcome are not yet known.

## Archived test procedure (cancelled)

1. Start with only the test `LOOKS/ART5.LUT` in the card's LOOKS folder.
   Keep existing files separately. The local fixture is in
   `build/epl8-stages/e-pl8-v27-crops-sd-exif/f302eb94ba62/fixtures/LOOKS/`.
   It uses the built-in TRI-X curve with the name **SD TRI-X**. The
   visible change should be the name, not the contrast.
2. Confirm normal startup. Use English, A or M, single shot and RAW+JPEG.
   Open **OK → Picture Mode**. Use the first variant of each ART family.
   Check that ART5 says **SD TRI-X**, ART1 still says **LEICA M** and
   ART7–14 are available. Restart with the same card and check ART5 again.
3. Take three pictures in order: **SD TRI-X**, **LEICA M**, **Natural**.
   Check review and playback. Keep the pairs for inspection. Stop on a
   blank screen, write error or failed playback. The last working build
   is `e-pl8-v27-crops-film-2`. Official 1.1 hold-OK recovery worked
   after the earlier startup failures.
4. With the camera off, remove the test file from the card. On restart
   ART5 should revert to **TRI-X 400** without another firmware update.

## File inspection

Check `ImageDescription` in both files of each pair. The intended names
are `SD TRI-X`, `LEICA M` and the stock description, in order. Inspect
the 32-byte ASCII field, padding and terminator. Decode both files,
check MakerNotes and compare metadata with the [first film trial](e-pl8-v27-film-test.md).
The previous ORFs had zero in CameraSettings `0x0529` but retained the
family in `0x052f`. If an ORF keeps the default description, record it
separately: the hook requires two matching internal IDs, and the raw
capture context has not been observed.

## Emulator evidence

The guest read six named LUT1 files from a virtual FAT16 card and drew
all six English labels through OK in M. Missing, short, oversized and
unterminated records fell back independently. The loader applies curves,
five colour wheels and the slot 1 matrix. It validates but does not apply
white balance, radial gains or camera settings.

Native boot accepted just slot 5 with the test file, no slots with a
blank card and did not run the loader without a card. All three reached
59 processed frames by 7.3 seconds and 229 after
`MENU MENU HALF FN WAIT FN WAIT OK WAIT`.

Replay verified nine crop records and 144 EXIF serialisations, including
alternate variants, mismatched IDs and user text. Replay supplies the
shot fields and custom labels separately from the SD boot test. Neither
test writes a physical photograph or verifies an exFAT card.

The test file is 722 bytes, initially zero. Set bytes 0–3 to `LUT1`,
byte 6 to `0x20`, bytes 16–527 to the 512 bytes from the build operation
at MAIN `+e6230`, and bytes 706–713 to ASCII `SD TRI-X`. SHA-256:
`de665479a08a8c16001300c50daedcbd6a4c3d02cf3c29c399a15952529bff63`.
