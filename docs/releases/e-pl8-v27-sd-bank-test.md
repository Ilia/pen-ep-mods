# E-PL8 2.7 · private SD bank camera test

**Startup loader passed on camera: revision 4 (`81158031a005…`).**
Normal startup passed. The [six-file camera check](#revision-4-six-file-result)
showed **SD DARK** and **SD TRI-X** in Picture Mode. The camera applied
the dark curve. After restart [all six pairs](#revision-4-all-six-captures)
decoded. The [4:3 test](#revision-4-mixed-fallback-result) confirmed
independent fallback. ART2 and ART4 retained stock text in both
formats with both 4:3 and XPN. The [ART4 control](#revision-4-art4-control)
confirmed the card curve independently of its missing EXIF name.

Revision 3 showed **SD READY** with [only ART5](#revision-3-art5-only),
but neither capture had the custom name. Revision 4 selects the bank at
load completion instead of waiting for another stream start.

**Previous camera result: revision 2 (`74e01f44aef6…`).** The original ART5 file
[no longer triggered a boot loop in this test](#camera-result-with-art5-only),
but the camera kept the built-in name. With [all six files](#camera-result-with-six-files)
ART2 showed PRO-MIST and did not produce the SD DARK result.
Revision 2 passed 21 native
guest starts: 12 FAT16 regression boots, a saved-XPN FAT16 remount,
four SDXC/exFAT boots and four card-fault scenarios.
Do not flash the first bank (`4288c5d397e2…`):
it skipped every file on the virtual exFAT card.

**One firmware update, then change only the files on the card.** This
trial starts from the camera-tested crops, films and ORF descriptions.
It keeps stock Fn and HUD. The previous [SD trial](e-pl8-v27-sd-exif-test.md)
boot-looped on the camera even though it started in the emulator. The
physical cause is still unknown.

## Files on the Mac mini

Revision 4: `build/epl8-stages/e-pl8-v27-crops-sd-bank-4/81158031a005/`.
Revision 3: `build/epl8-stages/e-pl8-v27-crops-sd-bank-3/3c3361ac2b02/`.
Revision 2: `build/epl8-stages/e-pl8-v27-crops-sd-bank-2/74e01f44aef6/`.
Each `card/` contains just `DCOLYMP/E1269999.BIN`. The separate
`fixtures/LOOKS/` contains the same six LUTs for each trial.

| Image | SHA-256 |
|---|---|
| [Revision 4](../specs/issue-207-epl8.md#private-sd-bank), activate on completion | `81158031a0054f1dd7f1b8f2c5747aeb0b74ceab5cffbecb1fa7dbcbc85b4593` |
| [Revision 3](../specs/issue-207-epl8.md#private-sd-bank), diagnostic | `3c3361ac2b02b9edccc24cad0106b46b32e003d5792a20b6a184ef5a84a3b446` |
| [Revision 2](../specs/issue-207-epl8.md#private-sd-bank), six-file check failed | `74e01f44aef695afe5a19e0a82dd8a38b7c7847730b7a53f2945ae5cc5655e81` |
| Superseded first bank, lab only | `4288c5d397e2b98dbf108b9540c4302374f6ef64d38c39eedcf7cc09d2783bc1` |
| Official 1.1 recovery: `build/epl8-recovery/stock-1.1/923aab3d8e76/card/` | `923aab3d8e761c3b4a3108bcc6059b10ff6a9055a0630e0aea8a4707c59daeeb` |
| Working ORF revision: `build/epl8-stages/e-pl8-v27-crops-exif-2/c560da58907b/card/` | `c560da58907b56ec20bd0fd3046343fa972dc324294c9863ed130f1426596326` |

## Update procedure

Use a charged battery, back up the card and keep the official 1.1
recovery image available. Check the SHA-256 of `DCOLYMP/E1269999.BIN`
on the update card. Use the same hold-OK update procedure that worked
for the ORF revision. **Do not interrupt the update.** Once complete,
power off and remove the update card. Use normal power-on for every test.
Only change cards or files while the camera is off.

**Stop at the first reset, black screen, hang, write error or failed
playback.** Record the step, whether live view appeared, the time to
failure and any LED pattern. For a startup failure use the previously
successful official 1.1 recovery procedure with no LOOKS folder.

## Revision 4 camera test

1. Follow the [update procedure](#update-procedure) with no LOOKS folder.
   Check normal startup without a card. Power off.
2. Use all six verified LUTs and no updater. Start normally in A or M,
   wait ten seconds, then check English **OK → Picture Mode** without
   opening MENU or playback first. Expect **SD TRI-X** for ART5 and
   **SD DARK** for ART2. Record any different text verbatim. **SD READY**
   is no longer a normal state.
3. If selected, take Natural, ART2 and ART5 first-variant RAW+JPEG pairs
   in the same light with exposure, ISO and white balance fixed. Compare
   preview, immediate review and playback. Check the names on a cold
   restart. Return the pairs for independent description and luma checks.
4. If selection fails, record the other four names and take one ART5
   pair. For a later test with no files, expect **SD NO FILE** on the
   English ART5 row and **TRI-X 400** in the photograph.

## Revision 4 initial startup

The owner reported normal startup after the update. The returned LUMIX
card had no LOOKS folder and the updater matched the revision 4 pin.
The updater was removed, all six archived LUTs matched on read-back
and the card was safely ejected. All 447 DCIM files retained their sizes
and modification times.

## Revision 4 six-file result

The owner reported **SD DARK** for ART2 and **SD TRI-X** for ART5 on
the direct Picture Mode check. Both names match their card files.
Revision 3 showed PRO-MIST and SD READY in the same test. This confirms
the menu selected the loaded bank for these two slots.

All six files still matched the archive and there was no updater.
All three pairs decoded at 1/30 s and ISO 1600 with 4608×1704 JPEGs
and full 4640×3472 ORFs, crop `(0,876,4607,2579)`.

| Pair | Effect `0x052f` | Description in both formats | SHA-256 prefixes, JPEG / ORF |
|---|---|---|---|
| `_C280255` | 0, 0 | OLYMPUS DIGITAL CAMERA | `3df0c90ec9f5` / `93574caccdd7` |
| `PC280256` | 1, 4352 | OLYMPUS DIGITAL CAMERA | `a8010fc51863` / `5a284ac6968c` |
| `PC280257` | 6, 1280 | SD TRI-X | `8622ee92ff2a` / `39c31f6ee522` |

Natural and ART2 mean JPEG luma were 88.44 and 42.60 out of 255.
The corresponding median raw signals were 111.70 and 111.85. Using the
[same raw matching method](#camera-result-with-six-files), ART2's median
luma ratio was 0.487 against Natural and 0.502 against `PC280251`
(PRO-MIST), each across 78 bins covering 13,436 ART2 blocks. Ratios
against `PC280248` and `PC280245` were 0.504 and 0.498. This matches
the half-value curve. ART2's missing description therefore persists
even when the card look is active. ART5 was monochrome as expected.

The card was safely ejected unchanged for a cold restart, checking
the remaining four names and capturing their first variants. Missing
and malformed inputs still need a physical fallback check.

## Revision 4 all six captures

The owner completed the restart test and photographed ART1 through
ART6 in order. All six files in LOOKS matched their archives. All 12
photos decoded at 1/30 s, ISO 1600, with the same recorded white
balance. All JPEGs were 4608×1704 and all 4640×3472 ORFs had the
centred crop `(0,876,4607,2579)`. Each JPEG's `0x0529` matched
`0x052f`; each ORF's `0x0529` was zero. ART1 and ART5 were monochrome.

| ART | Pair | `0x052f` | Description in both formats | JPEG mean luma | SHA-256 prefixes, JPEG / ORF |
|---|---|---|---|---:|---|
| 1 | `PC280258` | 2, 1280 | SD LEICA M | 84.62 | `fea26a79732d` / `440afaa6e88d` |
| 2 | `PC280259` | 1, 4352 | OLYMPUS DIGITAL CAMERA | 41.14 | `ee694fd7e87e` / `2148c2473951` |
| 3 | `PC280260` | 3, 1280 | SD ORANGE TEAL | 84.05 | `d6857ee3214e` / `9e66d5cd68e3` |
| 4 | `PC280261` | 4, 1280 | OLYMPUS DIGITAL CAMERA | 117.70 | `f702c078ddbd` / `0dcaa46a7e55` |
| 5 | `PC280262` | 6, 1280 | SD TRI-X | 110.05 | `9c8f4ce9e04f` / `29854eff7456` |
| 6 | `PC280263` | 5, 4352 | SD CINE 800 | 70.99 | `7e30e8108d58` / `49eb1ee89a2d` |

At matched RAW signal ART2's median luma ratio was 0.498 against
PRO-MIST `PC280251` (80 bins) and 0.993 against the earlier SD DARK
`PC280256` (78 bins). This confirms the dark curve after restart. The
other five test curves match built-ins. ART4's pixels alone cannot
establish that the card supplied its look. Check the menu separately.

### Revision 4 mixed fallback test

Both archives retain the originals. Only the card copies changed.
ART1 byte 0 is now `X` (`XUT1`, SHA-256 starts `26c01aad538e`),
ART2 is absent and ART3 byte 720 is `!` (15-character name,
`791e4c100770`). ART4–6 still match. Verified on read-back, no updater,
465 DCIM files unchanged in size and modification time, safely ejected.

On a cold start expect **LEICA M**, **PRO-MIST**, **SD ORANGE TEAL!**,
**SD EVERYTHING**, **SD TRI-X**, **SD CINE 800**. Capture ART1–4 in
order to check independent fallback, restored brightness and the full
name. Check playback and the names again after wake.

### Revision 4 mixed fallback result

All six 4:3 pairs decoded at 1/30 s, ISO 1600. The JPEGs measured
4608×3456 and the full 4640×3472 ORFs specified `(0,0,4607,3455)`.
The returned files matched the mixed test inputs. Both ART2 and ART4
still retained stock text, so this symptom does not require XPN.

| ART | Pair | `0x052f` | Description in both formats | SHA-256 prefixes, JPEG / ORF |
|---|---|---|---|---|
| 1 | `PC280264` | 2, 1280 | LEICA M | `0e6c206ffc10` / `b5125fa0178a` |
| 2 | `PC280265` | 1, 4352 | OLYMPUS DIGITAL CAMERA | `e864ab010a35` / `d01a1981325d` |
| 3 | `PC280266` | 3, 1280 | SD ORANGE TEAL! | `b9de32525d6c` / `94891b07dd38` |
| 4 | `PC280267` | 4, 1280 | OLYMPUS DIGITAL CAMERA | `e225bba966ce` / `7b4891c8b2a6` |
| 5 | `PC280268` | 6, 1280 | SD TRI-X | `abdf352ffb28` / `493771d4c025` |
| 6 | `PC280269` | 5, 4352 | SD CINE 800 | `36d3b459bbbc` / `73b9696f8049` |

ART1 ignored the invalid header. ART2 reverted to normal brightness
when its file was absent. Comparing the central 4608×1704 area at
matched RAW signal, `PC280265` had median luma ratios of 1.009 against
PRO-MIST `PC280251` and 2.013 against SD DARK `PC280259` (76 bins,
12,580 blocks each). ART3 retained the full 15-character name,
including the exclamation mark. Valid later slots still loaded.

### Revision 4 ART4 control

Restored the five other archived fixtures. For ART4, halve each of
the original 256 unsigned little-endian curve values at offset 16,
round down, and replace the 16 bytes at offset 706 with `SD DARK 4`
padded with zeros. Maximum 502, 722 bytes, SHA-256
`efefd1183c0df4584f3d8ece00e315aca406b35f580e183c655b7d611a95d304`.
All six files matched on read-back. No updater; 477 DCIM files retained
sizes and timestamps. Card safely ejected.

The owner saw **SD DARK 4**. The returned file matched the hash above
and all 256 curve values matched the intended halving. `PC280270`
decoded as a 4608×3456 JPEG (`0c68faa38d82…`) and full 4640×3472 ORF
(`631d9945a3a1…`) with crop `(0,0,4607,3455)`. Both recorded ART4
`(4,1280)` and **OLYMPUS DIGITAL CAMERA**.

Exposure changed from 1/30 s to 1/45 s at ISO 1600. Using the same
RAW matching method over the full 4:3 frame, the median JPEG luma
ratio against `PC280267` was **0.502** (81 bins, 26,039 blocks).
The centre-only comparison gave 0.503 and the earlier XPN control
`PC280261` gave 0.504. This confirms that ART4 used the card curve.

Across the tests all six slots have physical evidence of card selection:
ART1/3/5/6 saved their card names, while ART2/4 showed the names in
Picture Mode and rendered the test curves. Restart and independent
fallback passed. [ART2/4 descriptions](../specs/issue-199-epl8.md) remain
open. The card was ejected unchanged with both dark test curves.

## Revision 4 verification

Compared with revision 3 the only decoded byte change is MAIN `+3a46a`,
`02` to `03` in `complete`. After all six attempts and under the stock
pool lock, the guest checks ownership and a nonzero accepted mask before
writing the selected phase. No table is copied during that transition.
The stream hook remains byte-identical. MAIN SHA-256:
`92b490ec5a59ab3c29a84c1e415c22569e254216c0c476479d43b8b9e2e4c3b3`.

The build gate and spec reproduction passed. All 20 bounded tests
passed, including the original ART5-only input with bitmap `0x104`
and no second stream start. All 64 subsets of the archived fixtures
matched the expected tables, English names and JPEG/ORF descriptions
before any restart. All 14 instructions in `complete` ran (CRAP 3).
All 14 instruction deletions and 10 replacement phase values were caught.

The packed updater passed 12 native boots on virtual FAT16. With six
files and 1/5/50/150 ms completion delays, all 24 reads finished at
131.79/253.87/1,323.10/3,709.55 ms respectively. The last three loads
finished after live view began. All six looks were active before MENU
in every case. A separate 50 ms ART5-only run matched the SD TRI-X
screen. Camera timing, real processing and a shot spanning the phase
change remain untested.

## Revision 3 camera test

1. Use the [update procedure](#update-procedure) with revision 3 and
   no LOOKS folder. Check normal startup without a card. Power off.
2. Use the six verified files and **no updater**. Start normally in
   A or M with English menus. In **OK → Picture Mode**, note the
   exact ART5 and ART2 names. Use the first variant where offered.
3. Return to live view, wait ten seconds and press **MENU** twice
   to open and close the main menu. Check ART5 and ART2 again.
   Report both readings even if the names did not change.
4. If ART5 shows **SD TRI-X** and ART2 shows **SD DARK**, take Natural,
   ART2 and ART5 RAW+JPEG pairs of the same scene at fixed exposure,
   ISO and white balance. Check playback, then repeat the name check
   after a cold start. If the names did not load, report the status
   first. There is no need to repeat the comparison photographs.

| English ART5 before selection | Meaning |
|---|---|
| SD NO ALBUM | No album attempt recorded yet. This can also happen if the state was cleared. |
| SD READING | Loading is still in progress. |
| SD READY | At least one file passed. Waiting for live view to start again. |
| SD NO FILE | No file opened successfully. This also covers path and open errors. |
| SD BUSY | The initial memory reservation failed. |
| SD LOST | The ownership or state check failed. |
| SD READ ERR | A file opened but failed the size, position, read or close checks. |
| SD INVALID | A complete read reached validation but no file passed. |
| SD LOW MEM | The loader skipped an open or read because there was too little free memory. |

When any file passes, the selected bank supplies normal names for
all slots. Missing or rejected slots retain built-in names. A plain
**TRI-X 400** with the six files therefore needs the other names too.
The diagnostic text never substitutes for a photograph's description.
ART2's separate stock description remains under investigation.

## Revision 3 initial startup

The owner reported normal startup after the no-card test step.
The returned LUMIX card had no LOOKS folder and the updater matched
the revision 3 SHA-256. The updater was removed and all six archived
LUTs matched on read-back. All 441 DCIM files retained their sizes
and modification times. The card was safely ejected.

## Revision 3 six-file result

The owner reached Picture Mode with the six files and reported
**SD READY** for ART5 and **PRO-MIST** for ART2. Both names were the
same on recheck. The report did not distinguish MENU return from
playback return.

`complete` sets phase 2 only after the ownership check passes and
at least one file is accepted. This does not identify the accepted
slots. `seal` at `Start_Through` must subsequently see a ready,
owned bank to change phase 2 to 3. The displayed names do not prove
whether that path ran or whether the menu reused an earlier lookup.

The returned card had all six verified LUTs, no updater and one new
ART5 pair, `PC280252` (1/45 s, ISO 1600). Both files decoded. Both
had effect `(6,1280)` at `0x052f` and the same padded **TRI-X 400**
description as the earlier `PC280246` control, not **SD TRI-X**.
The monochrome JPEG was 4608×1704 (`288a47da0bec…`); the 4640×3472
ORF (`e684dc530ba0…`) had centred crop `(0,876,4607,2579)`.

The independent description lookup also returned the built-in name.
This could be an inactive bank or an active bank missing ART5. The
fixture uses the built-in curve so the pixels cannot distinguish them.
After checking both archives, the other five test files were removed
and the card safely ejected. Only `LOOKS/ART5.LUT` (`de665479a08a…`)
remains in LOOKS. On a cold start **SD READY** now implies ART5 itself
passed. Record the English ART5 name before and after returning from
playback and take one ART5 first-variant RAW+JPEG pair.

## Revision 3 ART5 only

The owner reported **SD READY** with only the original verified ART5
input. The returned card had no updater. Both new pairs decoded with
effect `(6,1280)`, ISO 1600, monochrome 4608×1704 JPEGs and 4640×3472
ORFs with centred XPN crops. All four descriptions retained **TRI-X 400**.

| Pair | Exposure | SHA-256 prefixes, JPEG / ORF |
|---|---|---|
| `PC280253` | 1/45 s | `2f46aea6b722` / `6acf2e076c21` |
| `PC280254` | 1/90 s | `f8d38dd5caea` / `b4cc0b9a4778` |

Only ART5 could have set an accepted bit. This isolates the failure to
the path after validation. It does not establish why the later stream
hook failed to select the bank on hardware.

## Revision 3 verification

The builder reproduced the pinned spec and checked all three decoded
blocks. The loader occupies 2,496 bytes at MAIN `+3a400`. Revision 3
changes 2,522 decoded MAIN bytes against the ORF revision. MAIN SHA-256:
`a261cb494571c70044a5e46f311f7a1648c42ca4283b9e26004ce6a1fb736d0d`.

In bounded replay the packed MAIN matched the separately linked image.
The guest started live view before the album open with allocation word
`0x104`. Another stream start during each read left built-ins selected.
After completion the next stream start selected exactly the valid files
in all 64 subsets of the six camera fixtures. All 384 table selections,
768 English name lookups and 1,152 serialisations matched. The slot
guard remained intact. The harness supplied file replies and first-variant
shot fields. This does not verify physical SD timing or the camera's
ART2 variant field.

All 20 bounded tests passed. The seven checked loader routines ran
204/204 instructions, with maximum CRAP 16 in the reader. The suite
caught 178/179 instruction deletions and 11/11 targeted host mutations
(189/190, 99.47%). The surviving deletion of `cmp 0,d0` at `+3a423`
is equivalent: the preceding `and` already sets the zero flag tested
by `bne`. Replaying all 2,048 allocation maps with and without the
comparison returned identical addresses and allocator words.

The packed updater passed the reset, peaking, crop, release, tone and
EXIF gate. All eight native tests passed across twelve starts. The
original ART5 file loaded on creation and remount. The English screen
changed only for ART5 when comparing an empty LOOKS folder with ART5
alone. No card, blank media, malformed files and the six size boundaries
gave the expected selections. Each run reached the periodic watchdog
call, processed more than 59 frames and restarted live view. No watched
fault, CPU store to MAIN or the slot guard, or card transfer into MAIN
was observed.

| Six synthetic files on FAT16, delay per queued read | Reads | First stream | Load finished | Selected all six |
|---|---:|---:|---:|---|
| 1 ms | 24 | 221.73 ms | 131.79 ms | First stream |
| 5 ms | 24 | 222.19 ms | 253.87 ms | After MENU return |
| 50 ms | 24 | 221.92 ms | 1,323.10 ms | After MENU return |
| 150 ms | 24 | 221.80 ms | 3,709.55 ms | After MENU return |

The lab delayed completion interrupts after copying the data. In the
three late cases the guest used built-ins during loading and while
ready, then selected the complete bank at the next stream start.
Revision 2 kept built-ins in all three. The owner's SDXC card and
physical startup timing still need checking on revision 3.

## Revision 2 camera sequence

1. **No card.** Cold start and wait ten seconds. A no-card warning is
   expected. Check that live view stays up and MENU opens and closes.
2. **Writable card, no LOOKS folder or updater.** Restart. Use English,
   A or M, single shot and RAW+JPEG. Check **OK → Picture Mode**:
   ART5 first variant should be **TRI-X 400**. Take a photo and check
   immediate review and playback. Use fixed exposure and lighting for
   a comparison shot with ART2 **PRO-MIST**.
3. **Only `LOOKS/ART5.LUT`.** Copy the 722-byte file from `fixtures/LOOKS/`.
   Its SHA-256 is `de665479a08a8c16001300c50daedcbd6a4c3d02cf3c29c399a15952529bff63`.
   This is the original failure input. Expect **SD TRI-X**, with the same
   monochrome curve. Check ART1 still says **LEICA M**. Take SD TRI-X
   and Natural pairs. Check playback, restart and check ART5 again.
4. **All six files.** Copy `fixtures/LOOKS/` to the card root. Check the
   first variants in order: **SD LEICA M**, **SD DARK**, **SD ORANGE TEAL**,
   **SD EVERYTHING**, **SD TRI-X**, **SD CINE 800**. ART2 uses half of
   each built-in curve value, rounded down. Compare a shot against the
   PRO-MIST control with exposure locked. The remaining files use the
   original curves. Check an alternate variant and ART7–14. Let the
   camera sleep, wake with a half-press and check the labels and a shot.
5. **Remove LOOKS and restart.** Expect built-in names and rendering.
   Return the JPEG/ORF pairs in order for description and crop checks.

If all names stay built-in at a step with files, report that separately.
It may mean the files arrived after first live view. There is no live
reload. A stable boot alone does not prove the loader ran.

## Camera result without LOOKS

On 28 December the owner reported completing the initial startup and
shooting steps. The returned LUMIX card had no LOOKS folder. The
updater still matched revision 2. Playback and the no-card display
were not separately described.

| Pair | Effect `0x052f` in both | JPEG and ORF `ImageDescription` | SHA-256 prefixes, JPEG / ORF |
|---|---|---|---|
| `PC280244` | 6, 1280 | TRI-X 400 | `a8e73051febd` / `585fa626312f` |
| `PC280245` | 1, 4352 | OLYMPUS DIGITAL CAMERA | `61c4f484131b` / `b1ddbf9b136d` |

Both shots recorded 1/45 s at ISO 1600. Pillow decoded both 4608×1704
JPEGs, monochrome then colour. LibRaw unpacked and rendered both
4640×3472 ORFs with the centred XPN crop `(0,876,4607,2579)`.
The second pair matches the effect ID of the earlier PRO-MIST shot
`PC270232` but lacks the name. The effect alone does not establish the
selected variant. Repeat ART2 I with the displayed name confirmed.

After checking the files, the lab removed the verified updater and
staged only the original `LOOKS/ART5.LUT`. Its 722 bytes matched the
SHA-256 in step 3 on read-back. The card was safely ejected.

## Camera result with ART5 only

The owner reported no boot loop, normal playback and **TRI-X 400**
instead of **SD TRI-X**. The returned card contained only the verified
722-byte ART5 fixture in LOOKS and no updater.

| Pair | Effect `0x052f` in both | JPEG and ORF `ImageDescription` | SHA-256 prefixes, JPEG / ORF |
|---|---|---|---|
| `PC280246` | 6, 1280 | TRI-X 400 | `15a1fac23900` / `dfbd08679481` |
| `PC280247` | 2, 1280 | LEICA M | `676ed8b6e035` / `6bf5f2537c64` |
| `PC280248` | 1, 4352 | OLYMPUS DIGITAL CAMERA | `04946f4505a9` / `842aa8845482` |

All six files decoded at the same XPN dimensions and crop as the
no-LOOKS controls. ART5 and ART1 JPEGs were monochrome; ART2 was in
colour. ART2 retained the stock description for a second time. Stock
MAIN `+4a6235` writes its effect ID without the `+18889` variant check
seen for ART1 at `+4a6285`. The effect alone cannot verify that guard.

ART5 uses the built-in curve, so these images cannot distinguish a
failed read, a late or skipped load, or a name-selection problem.
The other five archived fixtures were added, all six hashes verified
and the card safely ejected without an updater.

## Camera result with six files

The owner saw **PRO-MIST**, not **SD DARK**, for ART2. The returned
card had no updater. All six LUTs matched their archived hashes.
All 256 ART2 curve entries equalled the built-in values divided by two,
rounded down (maximum 502 instead of 1004).

| Pair | Effect `0x052f` in both | JPEG and ORF `ImageDescription` | SHA-256 prefixes, JPEG / ORF |
|---|---|---|---|
| `PC280249` | 2, 1280 | LEICA M | `e83d4a72fd08` / `1eeb61e11b2b` |
| `_C280250` | 0, 0 | OLYMPUS DIGITAL CAMERA | `b9334aee7967` / `3cdda9b9b9df` |
| `PC280251` | 1, 4352 | OLYMPUS DIGITAL CAMERA | `d3492d168e35` / `ee589f22547f` |

All three pairs decoded with 4608×1704 JPEGs and 4640×3472 ORFs
with the centred XPN crop. Exposure was 1/30 s, ISO 1600, with the
same recorded white balance. Natural and ART2 had mean JPEG luma
96.37 and 93.63 out of 255. Their mean raw brightness estimates
were 381.27 and 378.78 in sensor units.

To compare against ART2 without its card file, sample 24×24 JPEG
blocks and corresponding Bayer blocks starting at raw `(8,884)`,
omitting the last 24 rows. Subtract per-channel black levels, apply
camera white balance and weight RGB by 0.299/0.587/0.114, splitting
green equally. Group blocks by mean raw signal using 100 logarithmic
edges from 20 to 3400. For each bin with at least 15 blocks in both
shots, divide the new median JPEG luma by the control median.
The median ratio was 1.002 against `PC280248` (77 bins, ART5 only)
and 0.981 against `PC280245` (74 bins, no LOOKS).

This is consistent with the earlier ART2 rendering, not the intended
dark curve. It does not prove whether the loader opened the files.
The next diagnostic needs to distinguish a skipped reservation,
file rejection, late completion and loss of the selected bank.
ART2's stock description also occurred without its LUT. Track that
separately. The card was ejected unchanged with all six fixtures.

## SDXC and exFAT

The temporary SDXC model reported 249,704,448 sectors, block addressing
and an SD 3.0 SCR. The synthetic exFAT partition started at sector
32,768 with 128 KiB clusters. The lab backed 64 MiB and rejected
out-of-range transfers. This matches the card geometry, not its contents.

At 109.19 ms the first trial saw `0x104` in the allocation word: slots
34 **and 40** were busy. Its claim rejected any word greater than 7.
It did zero LUT reads, selected built-ins and reached 98 frames. The
FAT16 tests alone missed the failure.

The revised claim checks that slot 42 and the state bits are clear,
then counts occupied bits in slots 32–41. It requires at least seven
free blocks there. Before each optional open and read it checks that
the guest is still loading, owns the bank and has at least two free
blocks there. Bounded tests cover all 1,024 arrangements at each check.

### Revision 2 on the virtual SDXC card

All four native boots ran the packed updater with the same `0x104`
allocation at first album open. The delay applies to each queued read
completion during loading, not to the data copy.

| Files and settings | Delay | Queued reads | Load finished | First stream | Selection |
|---|---:|---:|---:|---:|---|
| Original ART5, fresh album | 1 ms | 14 | 124.65 ms | 223.83 ms | ART5 |
| Same card remounted, saved XPN | 1 ms | 14 | 122.17 ms | 198.91 ms | ART5 |
| All six fixtures, saved XPN | 1 ms | 25 | 136.72 ms | 197.91 ms | All six |
| All six fixtures, saved XPN | 150 ms | 2 | 416.62 ms | 197.86 ms | Built-ins |

The second album open on remount issued no further LUT reads. All six
curves and names matched the files in the timely run. The late run
released slot 42, leaving `0x04000104` through stream restart. Each
boot reached the 3-second watchdog call and 98 or 99 processed frames
after `MENU MENU HALF`, without a transfer into MAIN. All three saved
XPN runs reported `[7,320,218,640,214]` at the first frame comparison.
This checks the guest's rectangle, not the brief distortion on the LCD.

## Revision 2: build and bounded checks

The 1,944-byte loader starts at MAIN `+3a400`. Revision 2 changes
1,977 decoded MAIN bytes against the camera-tested ORF revision. Both
other blocks match. The builder reproduced the pinned spec and rejected
changed inputs and missing redirects. MAIN SHA-256:
`177c544e8de8cd710d86e773e510e569f51df03ef23d5ca8af03b0dfa52d0c18`.

All 17 bounded tests passed. All 84 instructions in the claim and file
reader ran. Tests caught 83 deletions. Removing `cmp 0,d0` at `+3a41d`
is equivalent: the preceding `and` already sets the zero flag used by
the branch. All 2,048 allocation bitmaps gave identical pointers and
reservation words with and without the comparison. Tests caught all
16 targeted builder, replay and candidate-selection mutations. Maximum
CRAP was 13 for the reader. The three historical loaders linked unchanged.

With `0x104` at album open, a separate bounded replay used the archived
updater and all 64 subsets of the six camera files. The guest received
an open failure for each missing file. All 384 selections matched the
expected curves, applicable wheels and matrix. All 768 English plain
and icon-prefixed names and 1,152 description serialisations matched.
The guard stayed intact. With no files the guest released slot 42;
with any valid files it retained the block and used built-ins for the
missing slots. Both paths preserved slots 34 and 40.

## Revision 2: packed FAT16 regression

All eight [native tests](../specs/issue-207-epl8.md#private-sd-bank)
passed across twelve boots. The original ART5 file loaded on creation
and remount. Only ART5 changed on the English Picture Mode screen
between timely and late reads. No card, blank media, malformed inputs
and the six file-size boundaries all gave the expected selections.
Every boot reached a periodic watchdog call and restarted live view.

| Six synthetic files: delay per read | Queued reads | Load finished | First stream | Result |
|---|---:|---:|---:|---|
| 1 ms | 24 | 131.79 ms | 221.73 ms | All six |
| 5 ms | 20 | 231.60 ms | 222.19 ms | Built-ins |
| 50 ms | 4 | 321.19 ms | 221.92 ms | Built-ins |
| 150 ms | 2 | 406.35 ms | 221.80 ms | Built-ins |

All three late runs released the bank. The lab observed no MAIN
transfers, CPU stores into MAIN or the bank guard, or watched faults.

On a separate FAT16 remount with XPN saved in both settings banks,
the guest accepted the original ART5 file in 14 queued reads by
118.85 ms. The second album open added no reads. First stream start
at 195.75 ms selected ART5 only. The first and last rectangles were
both `[7,320,218,640,214]` across 100 processed frames and a menu
restart. No watched look-processing entry ran, so this checks table
selection and geometry, not the rendered look.

### Revision 2: card faults during ART5

The packed updater read all six camera fixtures on FAT16 with 1 ms
completions. The lab intercepted ART5's first sector (256) before the
copy. Removal used the [E126 interrupt](#card-detect-interrupt-control).

| Injection | Failed commands | Queued reads | Accepted files |
|---|---:|---:|---|
| `0x1404` once | 1 | 25 | All six after retry (`0x3f`) |
| `0x1404` every time sector 256 was read | 4 | 26 | All except ART5 (`0x2f`) |
| Removal with IRQ 117 and persistent `0x1405` | 6 | 19 | ART1–4 (`0x0f`) |

All three finished the loader, reached both periodic watchdog calls
at 3 and 6 seconds, and processed 138 frames after `FULL MENU MENU HALF
FULL`. No card transfer targeted MAIN. The contacts do not simulate
successful photo capture.

### Revision 2: stalled completion

The lab withheld ART5's first data completion from 125.28 ms until
6,501.70 ms, after the card model had copied the sector. At 221.72 ms
the guest selected all built-ins. It processed 40 frames by 900 ms
and called the watchdog service at 3 and 6 seconds while the read was
pending. The loader finished at 6,502.82 ms and released slot 42,
leaving `0x04000004`. After `MENU MENU HALF` it still used built-ins,
had processed 98 frames and had reached the 9-second watchdog call.
This checks delayed notification, not a stuck hardware transfer.

## First bank trial: lab evidence

The trial changes 1,922 decoded MAIN bytes relative to the ORF revision.
Both other blocks match. The 1,884-byte loader and selection code starts
at `+3a400`. It uses buffered reads into a reserved 16 KiB block instead
of transferring sectors into MAIN. At first stream start it selects a
completed bank or the built-ins. A late result cannot switch the selection.
The guest checks slot 42 and the selection word together for the image
tables, English names and EXIF. It checks for space before each open and
read, closing a pending handle if slots 40 or 41 became busy.

The [earlier native traces](e-pl8-v27-sd-exif-test.md#pool-and-stack-during-restart)
are workload measurements. A free-space check cannot reserve a future
filesystem allocation. The allocator's high byte, interrupt stack margin,
physical cache visibility and watchdog expiry still need hardware evidence.
The emulator has no sensor output and cannot demonstrate a saved photo.

## Bounded checks on the packed design

The builder reproduced the pinned spec and rejected a changed stock
image, changed parent and missing redirects. The native test compares
the decoded updater MAIN (`279ed53b6880ee0fbffb5cedfa46ec8b7ff7915dfaf8663ade6e15c369e89e5d`)
against a separate link before running the updater. The build replay
maps the allocator bitmap page but no private table memory, so the
pre-selection test must return the original pointers.

* All 16 bounded tests passed, including a handle returned after slots
  40 or 41 became busy, no free blocks after open and a missing slot 42
  bit. The reader skips the optional read and closes the handle under
  pressure. The three historical loaders still linked byte for byte.
* A separate sweep called stock allocation `+245d` and release `+266d`
  for all 43 cursor positions and each possible last free block in
  phases 0–4. Slot 42 was excluded as a free block in phases 1–3.
  All 9,116 pairs returned the expected pointer and restored both words.
  All 215 full-pool cases reached `+1eb9`, the stock diagnostic. Replay
  stopped there. This confirms the cost of exhausting the pool.
* All six archived files matched their selected curves, names and
  applicable wheels and matrix. All 18 description checks passed.
  In 36 additional malformed ART1 cases, ART6 still loaded, ART1 stayed
  built-in and the guard was intact. The cases covered short flagged
  sections, invalid ranges, magic, curve ordering and names. The
  ART7–14 EXIF bounds check also passed with the packed trial's stub.
* The ownership checks must ignore the ten lower allocation bits.
  Two deletion mutations originally escaped detection for English and
  EXIF lookup. Testing with every normal block busy caught both. All
  220 scoped instructions ran and all 220 deletion mutations were
  detected. The largest CRAP score was 11 for the file reader.

## Packed updater startup regression

The packed test command at `330d05e`
passed all eight tests across twelve native guest boots. Each session
reached a periodic watchdog call and restarted live view. No watched
CPU stores into MAIN or the bank guard, card transfers into MAIN or
watched faults were observed.

* The archived ART5 file loaded on both album creation and remount.
  At 1 ms per queued read only the English ART5 screen differed from
  the 150 ms run. Its hash matched the SD name at 1 ms and the built-in
  name at 150 ms.
* No card and a blank card kept built-ins. Mixed files selected only
  ART1 and ART6. The size test accepted 528, 722 and 1024 bytes and
  rejected 527, 1025 and 2048 in 18 queued reads.
* With six synthetic files, 1 ms completions selected all six. At
  5, 50 and 150 ms the loader finished after first stream start,
  retained built-ins and freed slot 42. The four runs used 24, 20,
  4 and 2 queued reads respectively.

## Native card faults

These runs used the packed updater, six archived LUTs on a fresh virtual
FAT16 card and a 1 ms delay per queued read. The first ART5 data sector
was sector 256 at 125.28 ms. Faults were injected before the card model
copied that sector.

| Card response | Queued reads | Completion | First stream | Accepted slots |
|---|---:|---:|---:|---|
| Normal | 24 | 131.76 ms | 221.73 ms | All six (`0x3f`) |
| `0x1404` on every read of sector 256 | 26 | 133.90 ms | 221.72 ms | All except ART5 (`0x2f`) |

The sector fault triggered four failed commands. ART6 still loaded.
Both runs reached 138 processed frames after `FULL MENU MENU HALF FULL`
and serviced the watchdog at 3 and 6 seconds, with no observed MAIN
transfers or watched faults. The normal run ended with all six names
and curves matching the archived files. `FULL` here exercises the
shutter contacts, not an exposure or file write.

In a separate run the lab set the card-absent input and returned
`0x1405` for **every** subsequent card command from sector 256 onwards.
This failed the normal shooting-display check at 900 ms. The serial
trace reported `53031405` and `err_occurred`. This is a controller
error simulation. Changing the level alone did not signal a removal
interrupt.

### Card-detect interrupt control

The borrowed E101 controller uses IRQ 120. E126 registers IRQ 117 at
`+5da5c` for `+5de81`, which reads and acknowledges the pending bits
at `0x98e00050`. `+5dc06` reads bit 31 of `0x98e00060` as port 2.
In a temporary replay, the lab routed the controller's interrupt to
117 and raised port 2 with `setPorts`, still returning `0x1405` on
all subsequent card commands. The guest ran the handler once per boot.

The packed trial lost the card during ART5 at 125.28 ms. The ORF
baseline has no LUT read, so the control lost it on an album read at
105.72 ms. Each had six failed commands. The trial logged `53031405`,
finished the loader at 127.07 ms and retained only the four completed
files (`0x0f`). Neither image reset. The four LCD hashes matched between
images at 900 ms, 6.9 s, after MENU and after returning to live view
and half-pressing. Both reached the 3 and 6 second watchdog calls and
98 processed frames. There were no observed MAIN transfers. The test
does not establish the physical interrupt timing or a response to a
controller that never completes a command.

## Sleep remains a camera check

In the linked guest a diagnostic sleep request (`+67897b`) reached
the timer setter (`+6db780`) with 10 at 900.59 ms. The guest reset it
to zero at 901.83 ms. No sleep/wake completion was observed. The
selection word stayed `0x03000404` through the request, shutter
contacts and menu restart, but that does not demonstrate retention
during sleep. Check the six names again after an actual wake.
