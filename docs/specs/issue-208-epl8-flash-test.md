# E-PL8 1.1 card update probe (#208)

Use Shooting Menu 1 to tell a modified installation from stock. English
shows **Aspect TEST!** instead of Image Aspect. Japanese shows **比率 TEST!**
instead of アスペクト比設定. The version number stays at 1.1. Other languages
have no marker. This probe contains no 2.7 features.

## Builds: reproduce and rebuild

| Spec | SHA-256 | State |
|---|---|---|
| `builds/e-pl8-v27-flash-test.json` | `bde9642bc317f2fc5cfe4949ef1ba312684cbe9220b46437931afe8ea98b5891` | Passed on camera, stock 1.1 restored |

From the repo root with Python 3, the pinned om-emu submodule and Node
at `build/node/bin/node`:

```sh
python3 -I tools/fetch.py e-pl8
python3 -I tools/make.py builds/e-pl8-v27-flash-test.json
python3 -I tools/oe.py check build/e-pl8-v27-flash-test/card/DCOLYMP/E1269999.BIN
```

The JSON is the hand-authored source. No code generator, base spec or
compiler is needed. To reconstruct its two ops, encode the replacement
labels above as UTF-16LE without a BOM or terminator. Use block 1 offsets
`0x54113e` (24 bytes) and `0x668888` (16 bytes) respectively. Hash the
equal-length stock slices for `expect_sha256`. The builder checks stock,
both slices, exact edit locations, checksums, headers, tail and output pin.
Moving either edit by two bytes failed the slice check. Changing either
replacement's first character failed the pin.

## Emulator evidence

28 decoded bytes changed in block 1, 32 bytes in the container including
the checksum. MAIN and block 2 match stock byte for byte. The E126 reset,
peaking, crop, release, tone and EXIF checks passed. To boot the actual
card file without replacing the local stock file, substitute only the
input path in the session runner. Its stock MAIN assertion still applies.

```sh
cd emulator/epl8
sed 's@../../firmware/${MODELS.E126.bin}@../../build/e-pl8-v27-flash-test/card/DCOLYMP/E1269999.BIN@' boot.mjs |
  nice node --input-type=module - ../../build/epl8-flash-test.png --card blank MENU
```

Repeat with `MENU UP RIGHT DOWN RIGHT DOWN OK LEFT DOWN` for English.
Compare with `node boot.mjs ../../build/epl8-flash-stock.png --card blank MENU`
using the same key sequence. The initial shooting RGB matched stock.
Japanese changed 2,808 pixels within x=92–312, y=274–300. English changed
1,764 within x=92–263, y=279–302. Only the label changed. With
`--native --card blank FULL MENU MENU HALF`, the guest processed 98 frame
ends and restarted the stream. These checks boot the decoded firmware;
they do not exercise card installation, recovery or photo capture.

## Camera test

On 27 December 2026 the owner reported a successful stock 1.0 → 1.1
card update, then saw `Aspect TEST!` after installing the modified 1.1
image. Both files matched their pins on the card. This confirms a
same-version resource update. The owner then confirmed the rollback check:
after reinstalling official 1.1 and restarting, the stock label returned.
This verifies rollback from a working camera. Recovery from a failed boot,
aspect selection, capture and playback were not tested separately.

1. Confirm the body is an E-PL8. Record its firmware version and photograph
   Shooting Menu 1 in English or Japanese before testing. Back up the card
   and fully charge the battery.
2. If card updating is unproven, test the unmodified official 1.1 file
   first. MAIN contains `E126????BIN` at `0x5e5614`. The expected card
    path is `DCOLYMP/E1269999.BIN`. Stop if stock installation cannot be
   confirmed. Do not interrupt an update.
3. For the probe, copy only the staged `DCOLYMP` folder to the card root.
   Check the hash of the file **on the card** against the table. Use the
   same confirmed update procedure. Remove the update card after completion.
4. After a cold restart, photograph the marker, open the aspect list and
   confirm the current ratio is unchanged. Check a normal shot and playback
   on a separate card. Record any errors and the result of reinstalling
   stock if attempted. Report the result on the card update issue.
