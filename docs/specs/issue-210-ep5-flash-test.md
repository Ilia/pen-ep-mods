# E-P5 first card test: one English label

**Camera test pending.** On the E-P5, Shooting Menu 1 should read
**Image Aspect → TEST! Aspect → Image Aspect** across stock, the test
and the stock restore. BODY stays at **1.8**. This tests a visible
resource change and rollback from a working camera. It does not prove
recovery after an interrupted write or a failed boot.

## Camera test

1. Confirm the camera says **E-P5** and check Setup → Firmware → BODY.
   If it is not 1.8, stop and record the version. Set English, photograph
   Shooting Menu 1 and note the ratio. Record settings and take one
   RAW+JPEG reference. Use a fully charged genuine battery and a spare
   card formatted in the camera after backing it up.
2. **Stock first.** Use the verified original 1.8 in the table below.
   For every update, put just one file in `DCOLYMP` at the card root:
   `E1089999.BIN`. Eject and remount the card, check its directory
   and hash the file on the card against the intended row. Eject it.
   Keep a verified copy of stock separately.
3. Follow the [E-P5 card procedure](issue-149-ep5-feasibility.md#6-test-plan).
   Hold OK while powering on and keep holding it. The expected indication
   is a black screen and steady front AF-assist lamp, then a regular
   completion blink (about twice per second). Never interrupt a write.
   Only on the confirmed completion pattern, switch off, wait five
   seconds, release OK and restart normally without the update card.
   If the signal is unclear, leave power connected, record the lamp
   and stop the test sequence. A fast error blink is not success.
4. Confirm the stock update completed and the body boots normally.
   The 1.8 reading alone cannot prove that an update ran. If uncertain,
   do not advance. Otherwise repeat with the label test. Photograph
   **TEST! Aspect**, check the ratio is unchanged, then use a normal
   shooting card to check live view, AF, one RAW+JPEG and playback.
5. Reinstall the verified stock file by the same method. Confirm the
   original label returns after a cold start and check a shot and playback.
   Record the lamp patterns, both labels and any failures on the issue.

## Builds: reproduce and rebuild

| Image | SHA-256 of `DCOLYMP/E1089999.BIN` | State |
|---|---|---|
| `builds/e-p5-v28-base.json` | `cc59a4e13b3bf6c46405bd396975cb9c93a7634b7a4a36822259b1fc498b5cfd` | Pinned, byte-identical to Olympus 1.8, verified locally for stock and rollback |
| `builds/e-p5-v27-flash-test.json` | `43e3ee3f9d7d7c71d0e2384faa2ed163dc1b35b0e8607fcd2b1de0911f128f2c` | Pinned, emulator passed, awaiting first camera test |

From the worktree root with Python 3, Node at `build/node/bin/node`
and the pinned om-emu submodule (`291b4ab9`):

```sh
python3 -I tools/fetch.py e-p5
../.pen-heavy-tools/heavy.sh python3 -I tools/make.py builds/e-p5-v27-flash-test.json
python3 -I tools/oe.py check build/e-p5-v27-flash-test/card/DCOLYMP/E1089999.BIN
```

The JSON is hand-authored. No compiler or generator is needed. Encode
`TEST! Aspect` in UTF-16LE without a BOM or terminator. Replace the
24 bytes of the unique `Image Aspect` at decoded block 1 offset
`0x34ed14`. The SHA-256 of the original slice is `expect_sha256`.
The terminator and pointers stay in place. The stock build has no
operations; see the [foundation spec](issue-149-ep5-feasibility.md).

## Checked on the computer, not on a camera

Apply the [E-P5 settings checks](../../bodies/e-p5/SETTINGS.md) to this
test and later E-P5 builds. The label test must behave like stock at
every matching checkpoint.

The four-block round trip passed. Five text bytes and two checksum
bytes differ. MAIN, blocks 2 and 3, all headers and the model ID match
stock. The builder passed the E108 routine checks. Four deliberate
spec changes were detected: offsets ±2 and block 0 failed the slice
check; an altered first letter failed the output pin. No survivors.
No executable functions changed.

The E108 lab came from `06f7ba8908b91ff85e997a0575091fb0a2b32682`
(`emulator/gen_e108.py`). In `e108/boot.test.mjs`, the routine
`updateFromCard` was replayed in memory with the two full file hashes
above and `next.stock` required true for **both** files: that flag
identifies MAIN, which is identical. The damaged input caused no
firmware writes. Stock installed the test and the test restored stock.
All four emulated flash regions matched their expected contents.

For each packed file, `start({file})` and `checkLive(lab, true)` ran
before `press` replayed `MENU UP RIGHT DOWN RIGHT DOWN OK MENU MENU`.
Initial shooting and Japanese screens matched. The English 720×480
panels differed in 1,614 pixels, all within x=128–299, y=279–302 on
the label. Both displayed 4:3. Exiting the menu restored matching
shooting screens. The emulator cannot establish actual lamp timing,
physical card writes, battery health or real sensor and lens behaviour.
