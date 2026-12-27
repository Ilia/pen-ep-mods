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
boot loop. The recovery card used the official 1.1 updater (verified SHA-256
`923aab3d8e761c3b4a3108bcc6059b10ff6a9055a0630e0aea8a4707c59daeeb`).
The test LUT was removed and the card ejected. The owner confirmed normal
startup after recovery. There is no no-card camera result for the failed
build.

## Startup investigation

Compared with `e-pl8-v27-crops-film-2`, all 24 extra operations are also
in Integration 6. Integration 5 has 23 of them and a longer loader at the
same address. This narrows the common changes but does not establish
that all three camera failures had the same cause.

The closer control is the first `e-pl8-v27-crops-exif` updater, which
booted and took photographs on the camera. Comparing the three decoded
blocks of that updater and the failed stock-Fn trial gives **872 different
bytes**. MAIN accounts for 824: the two album call targets, loader and
two state bytes. The EXIF code and the six label records are identical.
The remaining 48 bytes are twelve pointers in block 1 (`+55db48` and
`+55e39c`, six each). The failed trial changes those English pointers
from `0xbfd0…` resource addresses to `0x7d9a…` MAIN addresses. The
private bank replay keeps the camera-tested resource pointers. This
removes a variable but does not establish which difference caused the reset.

A direct native comparison with the original ART5 bytes reached 59
frames at 3.3 seconds and 98 after `MENU MENU HALF` on both updaters.
Both entered `+725f9` at 3.76, 4.02 and 3004.70 ms. Counting just two
calls would therefore miss the periodic watchdog service. Neither run
entered `+5ccc1`, `+66fc1`, `+50f1f` or `+278c`.

Only the withdrawn updater wrote to MAIN. CPU stores began at 105.61 ms
with the started byte and path digit. The card model wrote 512 bytes
at `+3c410`. The CPU copied the tail, rewrote 512 curve bytes, wrote
nine UTF-16 code units and set the mask by 106.76 ms. No label reads
were observed. The two English pointer ranges were zero in this default
language session. It cannot exclude a failure with English selected.

With a remounted ART5 card and saved XPN settings, the withdrawn trial,
first EXIF control and private bank all reached 61 frames with first
comparison `[7,320,218,640,214]` and a periodic watchdog entry around
3,004.7 ms. In the bank run, the guest entered `claim` at 103.60 ms
with slot 34 held, finished after 14 queued reads at 118.84 ms and
selected ART5 alone at 195.75 ms. The subsequent album call did not
start another read. This checks the guest rectangle, not the physical
power-on distortion.

The menu session used English before saving, but the English pointer
locations were still zero on these native restarts. Block 1 record
`+80` names the English flash chunk (`0x41a40e00`, length `0x1f600`).
The resource loader at MAIN `+26d904` indexes 16-byte records, with
the default destination `0xbfd0a000` at `+26d944`. Check that the
chunk actually loaded before drawing conclusions from pointer watches
at `0xbfd26d68` and `0xbfd275bc`.

#### English pointer control

In a separate native replay with the original ART5 card, the lab
changed the resource index in `d2` from 17 to 8 at `+26d904` after
checking that record 8 at `0xa0b09190 + 8 × 16` named `0x41a40e00`.
This forces the English resource, not a persisted language choice.
Both the withdrawn trial and the first EXIF control requested the copy
to `0xbfd0a000` at about 90.75 ms. The table base read back as
`0xbfd26c68`. The first plain and icon entries under observation were
`0x7d9ae4dc` and `0x7d9ae420` on the withdrawn trial and `0xbfd0a2d6`
and `0xbfd0fa5c` on the control.

Neither guest read the twelve watched entries or the private MAIN
labels before the 3.3-second startup snapshot. Both reached 59 frames.
After `OK UP` and during eleven `RIGHT` presses, `+8ee46d` first read
`0xbfd26d74` at 5,977.64 ms on the trial and 5,977.65 ms on the
control. This is the stock indexed load `mov (d2,a0),a0`. Each run
read the watched pointers 36 times. Only the trial then read the MAIN
strings, first at `0x7d9ae42c`. Both entered the watchdog service at
3,004.70 and 6,005.70 ms. The menu activity confirms that the watches
were working. These observations make an early CPU lookup of the changed
English pointers less likely in this startup sequence. They do not
exclude other modes or hardware accesses.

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
start from the working badge build independently. The subsequent
[built-in EXIF revision](e-pl8-v27-crops-exif-test.md#orf-revision-camera-result)
passed three paired camera checks. The read control and its spec are archived under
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

A later trace with extra breakpoints measured `0x605c1420` (396 bytes
clear) on the withdrawn ART5 run and `0x605c1448` with six files. The
earlier value is not a guaranteed minimum.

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

### Direct and buffered reads

The 722-byte count with a missing header was a split transfer. The
`rd` handle has bit `0x10` set at +312. At MAIN `+51e20d` this selects
`+51e32c`. For an aligned file position, `+51e426` reads whole sectors
straight to the caller. `+51e458` reads the last partial sector into
the handle's buffer, then `+51e46b` copies the tail using the CPU.

| Requested destination | First 512 bytes in the lab | 210-byte CPU tail |
|---|---|---|
| Synthetic `0x2f000000` | `0x6f000000` | `0x2f000200` |
| Synthetic `0x6f000000` | `0x6f000000` | `0x6f000200` |
| Withdrawn ART5 `0x7d9ad430` | `0x7d9ad430` | `0x7d9ad630` |

The card model maps `(address & 0x3fffffff) | 0x40000000`. Its host
writes bypass CPU store watchpoints. In a separate stock routine replay,
the captured CMD17 descriptor at command +20, with read-ready bit 0 set
at `0x990022a8`, took `+522074` through `+522112`. The guest programmed
the original command +64 address into `0x99000018`, count 1 and size 512.
The replay used memory-backed registers. It does not establish what
the physical DMA controller accepts, translates or invalidates.

Changing only MAIN `+3a457` from `d` to zero in decoded memory selects
`r`. The handle flags became 1. The filesystem took `+51e22e`, allocated
16 KiB at `+51e287`, read the two sectors at `0xa02ce680` and `0xa02ce880`
in this run, copied all 722 bytes correctly and freed the buffer at
`+51e319`. The ART5 mask was `0x10`. Both modes reached 40 frames at
900 ms with 104 sectors read and 685 written. The camera-tested EXIF
baseline read 90 and wrote 685. All three LCD hashes began `68f3e27aed388a63`.

The [repeatable six-file comparison](../../emulator/epl8/README.md#trace-sd-reads-into-main)
logs transfers into MAIN after the model maps the address. `rd` sent six
512-byte transfers to `+3b400 + 1028 × slot` for zero-based slots 0–5.
`r` sent none into MAIN. Both produced mask `0x3f`, first samples 21–26,
the same LCD hash and the same number of sectors written. The buffered
path still copies into MAIN and changes live tables. This is
an emulator control, not a new updater or a demonstrated camera fix.

### Temporary buffer ownership

A separate temporary guest wrapper on the camera-tested EXIF revision
intercepted the album write open in decoded memory. It requested 1025
bytes from `+2183`, reused that one buffer for six `rd` opens, closed
each successful open, freed via `+21c2` and resumed the stock open.
`+2512` uses 21 blocks at `0xa047f800` with stride 2112. In these runs
the allocator returned block 15 (`0xa04873c0`). Bit 15 of `0xa0ab04f4`
was set during use and clear after release. Neither the address nor
the availability of a block is guaranteed. The failure branch at
`+2526` calls diagnostics before returning zero.

| Virtual FAT16 files | Bytes checked against input | Buffer released | Frames at release |
|---|---|---:|---:|
| None | No successful opens | 106.72 ms | 0 |
| ART5 only | 722 | 106.90 ms | 0 |
| Mixed, last file 2048 bytes | 528, 721, 1024, 1025, 722, 1025 | 107.82 ms | 0 |
| Six, 5 ms per queued read | 722 each | 254.93 ms | 1 |
| Six, 150 ms per queued read | 722 each | 3708.79 ms | 59 |

All returned bytes matched, including the two capped reads. The saved
album arguments, SP and callee-saved registers matched on return to the
original open. No CPU stores to either MAIN alias were observed during
the wrapper. The delayed reads again finished after `Start_Through`
at about 222 ms. A temporary input buffer solves neither ownership of
the active tables nor safe publication. The wrapper discarded the data.

### Guest-side bank selection

`node --test emulator/epl8/sd-bank.test.mjs` runs a bounded replay on the
decoded `e-pl8-v27-crops-exif-2` baseline. It needs the local updater
and MN10300 toolchain. The test links `emulator/epl8/sd-bank.S` with the
existing album wrapper and LUT validator, changes `rd` to `r` in the
test image and relocates the path, flags, inputs, labels and tables into
one block. Nothing is packed for the camera.

Stock MAIN `+5990` describes 43 blocks at `0xa02ba540`, each with 16 KiB
of data followed by 64 guard bytes. `+14019c` checks the guards. The
experiment reserves slot 42 (`0xa0362fc0`) only when the second bitmap
word at `0xa0ab04ac` is zero, leaving at least ten other slots free at
that instant. The test supplies the four OS lock service returns and
file replies. The guest executes the `+22c7` callback wrapper, not a
host-side table copy. No lock spans a file operation.

**Unproven assumption:** the top byte of the second bitmap word is
available and starts at zero every boot. The stock allocation indices
use only bits 0–10 in that word. The replay uses the high byte for
loading (1), ready (2), selected (3) or built-ins (4). This does not
establish that other firmware tasks leave it alone, that the pool can
spare a permanent block, or that another CPU sees all writes in order.
The stock buffered reader also allocates a separate temporary block
at `+51e287` and uses its result without a null check. The initial free
count does not guarantee availability later.

At the first `Start_Through` (`+2ae82e`), the guest selects a completed
bank with at least one accepted file or locks in the built-ins. A late
writer releases slot 42 through `+266d` after the last close. The native
packed-effect routines now return the selected pointers in the replay:
six curves, five wheel pairs, the second Grainy Film pass and the LEICA M
matrix. Grainy II, Pop Art II and the identity control keep their original
pointers. This checks dispatch with synthetic requests, not rendered images.

| Bounded input | Result |
|---|---|
| Exact 722-byte withdrawn ART5 fixture, checked by SHA-256 | Mask `0x10`; only the ART5 label changed to `SD TRI-X` in the private bank. |
| Six different curves | Built-ins during every read and before stream start, then samples 21–26. The allocator returned all 42 remaining slots without returning the held block. |
| Stream start during the third read | Built-ins through restart. Slot 32 stayed allocated to the other caller; the stock allocator could reuse slot 42. |
| Missing ART2, short ART3, oversized ART4 and failed ART6 close | Mask `0x11`; only ART1 and ART5 changed. |
| No usable files, no card or a busy second bitmap word | No private bank selected. |

The CPU watchpoint detected no MAIN writes. The six-file guard remained
intact. Six tests passed including the parent; deleting one guest
instruction at a time killed 169/169 mutants, with 169/169 instructions
covered and maximum CRAP 3.

#### SD names in JPEG and ORF

The same bounded test now routes the baseline's label lookup at `+3d6f6`
through the bank selection byte. The stock-name and shot checks run
before that lookup. The slot offset in `d0` is preserved. With the
withdrawn ART5 fixture the serialiser wrote `SD TRI-X` for ART5 and
kept `LEICA M` for ART1. With six custom names, including a 15-character
name, all 18 comparisons (six slots × three output types) matched the
built-in run byte for byte outside the 32-byte IFD0 description. The
test supplied the cleared first ART pair for ORF and the matching effect.

Before selection and after a late load, the serialiser still used built-in
names. Truncation and a failed close kept their slots' defaults. Alternate
variants, user text, Natural and the first and last unrelated ART IDs
kept their original descriptions. Seven tests passed including the
parent. All seven additional guest instructions ran, and all seven
instruction deletions were detected (CRAP 2). This is metadata replay,
not a saved photograph. Physical cache visibility and the camera reset
are still open.

#### English names from the selected bank

The [English pointer control](#english-pointer-control) identified the
last indexed load at MAIN `+8ee46d`. In the emulator the replacement
keeps block 1 intact and redirects that load and return. It checks the
table base `0xbfd26c68` before using the entry address. Only record 8
has that base. Until phase 3 the guest returns the original pointer.
After selection the plain names (IDs 64–69, in slot order 5, 4, 3, 1,
2, 6) and the icon-prefixed names (597–602, in slot order) come from
the same private records as the JPEG and ORF descriptions. Missing,
invalid or unnamed files retain the preloaded built-in text.

`node --test emulator/epl8/sd-bank.test.mjs` enters the firmware lookup
at `+8ee45b` with resource chunks from the pinned updater. The check
covers all 2,536 English IDs, the twelve IDs in each of the other 33
languages, and the original icon prefixes. Record 4 ID 50 and English
ID 64 both use `0xbfd26d68`. A test using only the same IDs in each
language missed deletion of the table check. The overlapping-address
case caught it. All 22 instructions ran, and all 22 deletions, 12
pointer corruptions and three redirect changes were detected. Maximum
CRAP was 5. These are guest pointer checks, not a camera display test.

#### Native English Picture Mode screens

With the original ART5 file, the guest selected English through the
setup menu and opened Picture Mode via `OK UP`. The six plain lookups
used table `0xbfd26c68` and IDs 67, 68, 66, 65, 64 and 69. At 1 ms per
queued read, 14 reads finished by 120.88 ms and the guest selected ART5
at 221.73 ms. At 150 ms it selected built-ins at 221.80 ms and finished
after two reads at 406.37 ms. Both runs reached the 3 and 6 second
watchdog calls.

The firmware-rendered LCD matched the six built-in reference screens
in the late run. Only ART5 differed in the timely run: the RGB SHA-256
changed from `69485a481506…` to `4973e8b40b4e…`. This exercises the
plain name in Live Control, not the icon-prefixed view or photo output.

```sh
node --test --test-name-pattern='E126 native SD bank: only ART5 changes' emulator/epl8/sd.test.mjs
```

In two additional traced boots, all six files had custom names,
including the 15-character `TEST 1234567890`. At 1 ms, all six LCD
hashes matched the custom-name references in `sd.test.mjs`. The guest
read private labels at `+8dcdea`, `+8dcdf3`, `+8dcdc9`, `+8dcdd0`
and `+8dcdd6`. At 150 ms, the six hashes matched the built-in references
in `boot.test.mjs` and no CPU reads of the private labels were observed.
Both runs reached the 6-second watchdog service.

Watching both aliases of the pool bitmap throughout these sessions
showed only the stock set and clear operations (`+2897`, `+28cf`) and
the guest claim, completion or discard, and stream selection stores
(`+3a410`, `+3a43a` or `+3a445`, `+3a468`). This narrows the observed
writers during menu use. It does not prove that the upper byte is free
during capture, sleep or other camera operations.

#### Native reservation check

The first native attempt with six files and 1 ms read delays reached
`claim` at 105.65 ms with the second allocation word **already `0x4`**.
That is slot 34, not the intended slot 42. The zero-word condition
skipped the loader. `Start_Through` selected built-ins at 221.72 ms.
The test failed on zero queued reads even though 40 frames ran. This
was a defect in the replacement experiment, which did not exist in
the failed updater.

The revised guest accepts unsigned words 0–7, preserving the three
low bits with OR. It requires slots 35–42 free and leaves at least
seven of them available at that instant. Bounded replay covers words
1, 4 and 7 and refuses 8 and an occupied slot 42. When the stream
starts mid-read, release leaves both the original slot 34 and a new
slot 32 intact. The reset code at `+48`–`+54` requests a clear of
`0x60a31a40` to `0xa0af8384`, including the allocation bitmap after
alias conversion at `+401`. The lab supplies that clear. This still
does not prove exclusive use of the high byte.

The [native replay](../../emulator/epl8/README.md#replay-sd-bank-selection-during-native-startup)
and bounded test now share one linker and all redirects. Only the
bounded test substitutes the OS lock and file service returns.

#### Native bank results

The expanded regression through `a9485b9` passed **eight tests across
twelve guest boots** using the command below. In addition to the nine
boots in the original table, it checks two [English Picture Mode
sessions](#native-english-picture-mode-screens) and a [file-size boundary
session](#check-the-complete-file-before-accepting-a-look). All twelve
reached the periodic watchdog service and restarted the stream. No
watched CPU stores into MAIN or the slot 42 guard, card transfers into
MAIN, or watched fault paths were observed.

With six files and 1 ms per completion, 24 queued reads finished at
131.79 ms, before stream start at 221.73 ms. The 5, 50 and 150 ms cases
kept built-ins and released slot 42 after 20, 4 and 2 reads respectively.
The withdrawn updater also boots in this lab. Passing this regression
does not show that the camera will start.

All six tests passed across nine fresh guest boots with the revised
reservation (`1c457f4`). Run from the repository root:

```sh
node --test --test-concurrency=1 --test-name-pattern='E126 native SD bank' emulator/epl8/sd.test.mjs
```

| Virtual card | Boots | Result at startup and after `MENU MENU HALF` |
|---|---:|---|
| Original ART5 bytes, 1 ms per queued read | 2 | Mask `0x10` both on album creation and remount. Slot 42 remained reserved. |
| No card | 1 | No claim. Built-ins. |
| Blank | 1 | Loader returned without selecting a bank. Slot 42 free. |
| Valid ART1/6, missing ART2, short ART3, oversized ART4 and unterminated ART5 name | 1 | Mask `0x21`; samples 21, 8, 12, 20, 4, 26. |
| Six files, 1 ms per queued read | 1 | Completed before first stream start. Mask `0x3f`; samples 21–26. |
| Six files, 5, 50 or 150 ms per queued read | 3 | Completed after first stream start. Built-ins throughout, slot 42 released. |

All four six-file runs counted at least twelve queued reads. The delay
applies to read completion callbacks while the loader runs. Each boot
reached at least two watchdog service entries and two stream decisions,
processed more than 59 frames, and finished outside the loader. No CPU
stores to either MAIN alias or card transfers into MAIN were observed.
The guest did not enter the watched allocator diagnostics, address-error,
NMI or inter-CPU reset handlers.

The lab supplies controller replies, shares cached and uncached memory
and does not model watchdog expiry. The tests measure table selection,
not the colour of rendered pixels. These results do not explain the
physical reset or qualify the experiment for a camera update.

#### Stop unnecessary opens after fallback

The first native revision still finished all six file requests after
the guest had committed to built-ins. The experimental assembler flag
`lut_phase` now checks the decision before each open and again before
starting a read. If the open finishes late, the wrapper closes the
handle and returns zero. A pending read can finish, but once the wrapper
sees fallback it requests no more files. This does not interrupt a
blocked firmware service. Only the emulator linker sets `lut_phase`.
Re-linking without it reproduced the 822-byte stock-Fn and Integration
6 loaders and the 946-byte Integration 5 loader exactly.

Bounded checks cover fallback during open and during the third read.
They verify the close, restored album arguments, release and preserved
allocations. Eleven tests passed including instrumentation and the
parent. The reader ran 28/28 instructions. All 28 instruction deletions
and a wrong phase address were detected, with maximum CRAP 5.

The native cancellation retest passed all eight tests: the same nine
bank boots, plus stock TAKE and the direct/buffered comparison. Each
bank boot reached the **periodic** watchdog entry at or after 3,000 ms
and restarted the stream. Times below are guest milliseconds from reset,
not physical camera measurements.

| Six files: delay per completion | Queued reads during loader | First stream | Loader completion callback | Selection through restart |
|---|---:|---:|---:|---|
| 1 ms | 24 | 221.73 | 131.78 | All six |
| 5 ms | 20 | 222.19 | 231.60 | Built-ins |
| 50 ms | 4 | 221.92 | 321.19 | Built-ins |
| 150 ms | 2 | 221.80 | 406.34 | Built-ins |

The longest delay left the guest finishing an outstanding operation for
184.54 ms after the decision. In all three late cases it released slot
42. No CPU or card writes into MAIN were observed in the nine bank boots.

```sh
node --test --test-concurrency=1 --test-name-pattern='E126 native SD bank|E126 native TAKE|E126 buffered LUT' emulator/epl8/sd.test.mjs emulator/epl8/boot.test.mjs
```

#### Pool and stack during restart

A separate trace sampled the two allocation words on writes, counting
only the 43 slot bits. With ART5 alone or all six files at 1 ms the
observed peak was ten occupied slots. With six files at 150 ms it was
nine. All three runs reached 98 processed frames after `MENU MENU HALF`.
The lowest observed album stack write left an estimated 424 bytes above
`0x605c1294`. These are observations for this workload, not limits.

The 64 bytes at `0xa0366fc0` read back as zero in each run, not the
`0xdeb4002a` words expected by the stock guard checker if initialised.
Zeroes alone cannot establish guard integrity. The native lab now traps
CPU stores to the guard through both aliases and entry to the stock
failure routine at `+1401d4`. The bounded test separately checks a
non-zero sentinel. Neither test measures physical interrupt stack use.

In bounded replay the lab also seeds all 4,626 guards from the six
pool descriptors at `+5960`. The stock checker at `+14016a` returns
normally before loading, after selection and after late release. Zeroing
either the first or last word of the slot 42 guard leads to `+1401d4`
with the exact damaged address in `a0`. Replay stops there, before the
fault handler requests a reset. This is a positive control for the
checker, not evidence of a guard fault on the camera.

#### Check the complete file before accepting a look

The buffered reader starts with `a0` at the handle and adds four at
`+51e232`. It uses the length at handle +268 and the position at +308
to clamp the request at `+51e241`–`+51e259`. It advances the position
by the returned byte count at `+51e320`–`+51e327`. In a native trace
with six files, the lengths at `+510df7` were 527, 528, 722, 1024,
1025 and 2048. Every position started at zero. With the old 1025-byte
request, positions at `+510c6e` were 527, 528, 722, 1024, 1025 and
1025. This run used 22 queued reads and selected slots 2, 3 and 4.

The experimental reader now closes without reading if the initial
position is non-zero or the size is outside 528–1024 bytes. It requests
exactly the opening size. The result, final position and final size must
all match it. A 722-byte valid prefix of a 1024-byte file therefore
cannot replace a look on a short read. The bounded test also changes
the position or size independently, checks a later valid file still
loads, and checks that all handles close. It executed all 44 reader
instructions and detected all 44 single-instruction deletions (CRAP 11).
The three historical loaders still link byte for byte without `lut_phase`.
This does not simulate physical removal or a blocked card controller.

Native retest (`9e959e2`): the same six sizes took 18 queued reads
including directory lookups, down from 22. Only 528, 722 and 1024 bytes
were accepted (mask `0x0e`, samples 0, 22, 23, 24, 4, 12). Selection
held through `MENU MENU HALF`. The guest reached the periodic watchdog
call without a MAIN or guard store trap.

```sh
node --test --test-name-pattern='E126 native SD bank: accept only complete' emulator/epl8/sd.test.mjs
```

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
