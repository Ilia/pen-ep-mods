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
The test LUT was removed and the card ejected. The owner confirmed normal
startup after recovery. There is no no-card camera result for the failed
build.

## Startup investigation

Compared with `e-pl8-v27-crops-film-2`, all 24 extra operations are also
in Integration 6. Integration 5 has 23 of them and a longer loader at the
same address. This narrows the common changes but does not establish
that all three camera failures had the same cause.

On a native guest boot with no card, neither the loader nor the EXIF
hook ran. With a virtual FAT16 card and `ART5.LUT`, the first album
open called the loader before live view. The guest read 722 bytes,
closed the file with status zero and accepted slot 5. The stack pointer,
album arguments and preserved registers matched on entry at MAIN
`+3a400` and at the tail jump at `+3a415`. Neither `+4c4922` nor
`+3d600` ran before the 3-second watchdog refresh. These are emulator
observations, not a physical reset trace.

| FAT16 case | First album call | Extra sectors read | Time in loader |
|---|---|---:|---:|
| New album, ART5 | `+e0d658` write | 14 | 1.30 ms |
| Existing album, ART5 | `+e0bdc8` read | 14 | 1.32 ms |
| Subsequent write on same boot | `+e0d658` write | 0 | <0.01 ms |

In both ART5 runs the lowest observed stack write was 316 bytes below
the caller's SP during the loader versus 228 for the original open.
The 88-byte difference is not proof of overflow. The task's stack
limit, interrupt headroom and physical I/O delays are unknown.

### Card format and timing controls

In a temporary lab run, the SD model reported 249,704,448 sectors, block
addressing and an SD 3.0 SCR. MAIN `+525b63` checks that capability on
large cards. The partition started at sector 32,768 with 128 KiB exFAT
clusters, matching the physical card. The filesystem was new, with the
archived ART5 test file, not a copy of the owner's card. The lab backed
the first 64 MiB and rejected requests outside it. All accesses fit.
The checked-in lab still defaults to FAT16.

| Native exFAT boot | Sectors read / written | Result at 900 ms |
|---|---|---|
| Badge parent | 299 / 816 | 40 frames |
| Withdrawn build | 313 / 816 | 40 frames, ART5 accepted |
| Withdrawn build, remount | 854 / 547 | 40 frames, ART5 accepted |

All three returned the same LCD hash prefix `ce2c91c3ba2e6a15`.
The matching format did not reproduce the loop.

In a separate FAT16 experiment, delaying each of the 14 queued read
callbacks during loading by 5, 50 and 150 ms moved loader return to
177, 835 and 2,208 ms respectively. All three reached 40 frames by
900 ms and serviced the watchdog at about 3,005 ms. The lab does not
model watchdog expiry. In a saved ART5 run, the curve and name writes
moved from 119 ms (before any frames at 1 ms delay) to 1,915 ms (after
61 frames at 150 ms delay). This demonstrates that the loader can
publish after live view starts. It does not prove a concurrent read
or explain the physical reset.

### Read and discard control

**Emulator only.** The [two controls](../specs/issue-207-epl8.md#isolated-startup-controls)
start from the working badge build independently. Only the
[built-in EXIF control](e-pl8-v27-crops-exif-test.md) is awaiting camera
testing. The read control and its spec are archived under
`build/epl8-stages/e-pl8-v27-crops-sd-probe/530380c4e413/`.

The read control changes 107 decoded bytes. It redirects only the album
read open (`+e0bdc8`) to 105 bytes of code and constants at `+3a400`.
It opens `C:\LOOKS\ART5.LUT` in `rd` mode, discards at most 16 reads
of 64 bytes into a stack buffer, closes the handle and resumes the
original album open. It does not try to detect oversize files or
interpret LUTs. It runs per album read open, not on album creation.
The isolated opcode tests cover missing files and lengths 0, 63, 64,
722, 1024 and 2048, including the original arguments and return frame.

Native FAT16 with the archived `SD TRI-X` file:

| Session | LUT opens / reads / closes | Sectors read / written |
|---|---|---|
| Probe, new album | 0 / 0 / 0 | 90 / 685 |
| Badge parent, existing album | 0 / 0 / 0 | 631 / 547 |
| Probe, existing album | 1 / 12 / 1 | 645 / 547 |
| Same, 150 ms delay per queued SD read | 1 / 12 / 1 | 645 / 547 |

Both probe remounts returned the exact 722-byte fixture by SHA-256.
All four sessions reached 59 processed frames and the same LCD hash
prefix `9300aeadc8353f59`. Watchpoints on both MAIN aliases saw no
guest stores. In contrast, even on a blank card the withdrawn loader
wrote its started byte at `+3b3fc` and changed its path six times.
The lab does not establish that MAIN is writable or coherent across
cores on the camera.

### Album stack

In the guest, the task record at `0x606b7738` contains `0x605c1694`,
entry `0x7e77b0ca` (MAIN `+e0a0aa`) and size `0x400`. Adjacent records
are 120 bytes apart. Using `0x605c1294` as the estimated lower bound,
the lowest observed write from task entry was `0x605c145c` (456 bytes
clear) on the parent and built-in EXIF build, `0x605c1454` (448 bytes)
on probe remount, and `0x605c1448` (436 bytes) on the withdrawn trial
creating an album. The latter also held with 150 ms delays. This wider
measurement includes stock calls outside the album open measured above.
There is no observed overflow in these runs. Interrupt load, actual stack
limits and protection on hardware are still unverified.

### One decision before live view (simulation only)

In a temporary lab experiment, the E126 loader ran with its path, flags,
buffers, labels and tables linked to separate simulated RAM. The lab
initialised the private tables from the built-ins. Six 722-byte LUT1
files had distinct first curve samples 21–26 and names `TEST 1` through
`TEST 6`. At the first `Start_Through` (`+2ae82e`) the **host** copied
the completed bank only if the loader had returned. Otherwise it kept
the built-ins for the session. The guest did all file I/O and validation.

| Delay per queued read | Loader returned | First decision | Active first samples |
|---|---:|---:|---|
| 1 ms | 132 ms | 222 ms | 21, 22, 23, 24, 25, 26 |
| 5 ms | 255 ms | 222 ms | 0, 8, 12, 20, 4, 12 |
| 150 ms | 3,709 ms | 222 ms | 0, 8, 12, 20, 4, 12 |

All runs finished with private mask `0x3f`. Neither delayed run changed
the active bank after the decision, including a second stream start.
There were no observed reads of the watched tables before that first
decision in these sessions. This does not cover all saved modes.

Buffer location mattered: at lab-only `0x2f000000`, six reads returned
722 each but the destination header remained zero and validation rejected
all six. At `0x6f000000` the header was `LUT1`. Neither address is an
allocation for the camera. Before integrating, establish owned RAM,
address translation and cache visibility, and a firmware hand-off that
cannot expose partial data. A host copy while the guest is paused does
not establish that property. The physical reset remains unexplained.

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
