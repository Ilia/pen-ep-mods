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

### Settings regression — 30 December 2026

**Passed in the emulator.** The two pinned files above produced byte-identical
reports at all eight matching checkpoints. Each of the 16 native reports
passed `snapshot` (821 rows, five fields per ID). All eight `check` calls
returned `[]` and exit 0 without exceptions or ignored rows. This is an
exact equality requirement for the label change, including unmapped IDs.

The lab above started each image with the same blank virtual card, fixed
clock and default settings. The [capture procedure](../../bodies/e-p5/SETTINGS.md)
ran the guest formatter at idle without additional virtual card writes.
The English menu hashes matched the earlier stock and test images
respectively. Both popups changed on DOWN and returned to their original
menu row on cancellation.

| Checkpoint | Input or start state | Changes from previous stock checkpoint, reproduced by the candidate |
|---|---|---|
| `idle` | Fast start, Natural, 4:3 | Baseline |
| `repeat` | No input | None |
| `english` | `MENU UP RIGHT DOWN RIGHT DOWN OK MENU MENU MENU` | 1009, first field 0 → 1 |
| `art5` | `OK UP`, nine RIGHT presses, `OK` | First two fields: 111 Natural 2 → ART 5 104, 262 6 → 111, 295 9 → 111, 363 0 → 1 |
| `cancel` | `MENU RIGHT UP UP RIGHT DOWN MENU MENU` | None across all 821 rows |
| `confirm` | `MENU RIGHT UP UP RIGHT DOWN OK MENU` | Only 271: `[1,1,1,1,0]` → `[3,3,1,1,0]` (16:9) |
| `fast` | Flash only, fast start, compared with `confirm` | Third field only: 111 2 → 104, 271 1 → 3 |
| `ordinary` | Same flash pages, ordinary start, compared with `confirm` | None |

After `confirm`, a writer boot received both complete banks once. Each
restart used a new machine with a separate copy of the resulting flash
pages and no RAM input. Compare like startup paths: the third-field
difference is present on stock too. No assumption about its physical
persistence is needed.

Saved and live (Picture Mode, variant) were both `(2,0)` through
`english` and `(104,1)` from `art5` through both restarts. The aspect
byte stayed 1 through cancel and was 3 after confirmation and both
restarts. Read the variant directly: row 363 alone does not establish
which variant is active. ISO (6), 110/112, 270/272, 364–370, 472,
602, Peaking Settings (570, White) and MF Assist Peaking (571, Off)
never changed.

From the code directory, use `reader=firmware/camera/pen_camera.py`
(`53700a4`) and `d=firmware-210/build/settings-e108-1.8`. Reports and
reviewed stock differences stay local. For each checkpoint `s` and
transition `a` → `b`, the commands were:

```sh
python3 -I "$reader" snapshot e-p5 "$d/stock-$s.txt" > "$d/stock-$s.json"
python3 -I "$reader" snapshot e-p5 "$d/label-$s.txt" > "$d/label-$s.json"
python3 -I "$reader" check "$d/stock-$s.json" "$d/label-$s.json"
python3 -I "$reader" diff "$d/stock-$a.json" "$d/stock-$b.json" > "$d/stock-$a-$b.diff.json"
```

After reviewing each stock diff, run `check` on `label-$a.json` and
`label-$b.json` with `--expect "$d/stock-$a-$b.diff.json"` for changes,
or without `--expect` for equality. All seven transitions passed. As a
negative control, `check` without an expectation rejected `cancel` →
`confirm` (exit 1). The camera checks above are still pending.
