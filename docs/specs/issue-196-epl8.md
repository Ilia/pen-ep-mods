# E-PL8 2.7 — six startup LUT files (#196)

**[Revision 4 passed on camera](../releases/e-pl8-v27-sd-bank-test.md#revision-4-art4-control).**
[Scope](https://github.com/Ilia/pen-ep-mods/issues/196): `LOOKS/ART1.LUT` through `ART6.LUT`, no PENluts or live reload.
All six slots selected card data across restarts. Invalid and missing
files fell back independently. ART2/4 rendered the card curves but
retained [stock photo descriptions](issue-199-epl8.md).

## Builds: reproduce and rebuild

| Spec | SHA-256 | State |
|---|---|---|
| `builds/e-pl8-v27-crops-sd-bank-4.json` | `81158031a0054f1dd7f1b8f2c5747aeb0b74ceab5cffbecb1fa7dbcbc85b4593` | Passed: [six slots, restart, mixed fallback and 15-character name](../releases/e-pl8-v27-sd-bank-test.md#revision-4-art4-control). |
| `builds/e-pl8-v27-crops-sd-bank-3.json` | `3c3361ac2b02b9edccc24cad0106b46b32e003d5792a20b6a184ef5a84a3b446` | On camera, [ART5 accepted but both pairs kept TRI-X 400](../releases/e-pl8-v27-sd-bank-test.md#revision-3-art5-only). |
| `builds/e-pl8-v27-crops-sd-bank-2.json` | `74e01f44aef695afe5a19e0a82dd8a38b7c7847730b7a53f2945ae5cc5655e81` | On camera, ART5 boot and playback passed. [SD name and dark curve failed](../releases/e-pl8-v27-sd-bank-test.md#camera-result-with-six-files). |
| `builds/e-pl8-v27-crops-sd-bank.json` | `4288c5d397e2b98dbf108b9540c4302374f6ef64d38c39eedcf7cc09d2783bc1` | Superseded (`330d05e`): [no reads on exFAT](../releases/e-pl8-v27-sd-bank-test.md#sdxc-and-exfat). Lab only. |
| `builds/e-pl8-v27-crops-sd-probe.json` | `530380c4e413e91e8e0079db21e52df69b5242d18e30202df8d8974a8ebd84ba` | Built, [read and discard, emulator only](../releases/e-pl8-v27-sd-exif-test.md#read-and-discard-control) |
| `builds/e-pl8-v27-crops-sd-exif.json` | `f302eb94ba621fb56d5240fd05e51639f666481e4f60a08c0103b8a925c5d12f` | Withdrawn: [camera boot loop](../releases/e-pl8-v27-sd-exif-test.md). Local replay only. |
| `builds/e-pl8-v27-sd-1.json` | `919d1b929309191553595194af6c39a6948b9f937971b4daa4417f8772de8a77` | Built, retained processing-only control, generator `32c73bd` |
| `builds/e-pl8-v27-sd-2.json` | `b1f5ba5040aa198ed8ce729aeb39d1c111a63382c43cb4323e18028416b38865` | Built with English labels, generator `aee1d53` |
| `builds/e-pl8-v27-integration-2.json` | `36b2e8933bed915b11a64a02a3715de0d17adf96e3cdd5cc28bb216e4006df89` | Built, [combined trial and jq command](issue-207-epl8.md) |

Private bank revision 4: from the root, run `python3 -I tools/fetch.py e-pl8`,
then `python3 -I tools/make.py builds/e-pl8-v27-crops-sd-bank-4.json`.
To regenerate the spec, run `python3 -I tools/epl8_sd_bank.py` between
those commands. It requires the pinned `builds/e-pl8-v27-crops-exif-2.json`,
Node and `build/toolchain/bin/mn10300-elf-{as,gcc,ld,nm,objcopy}`.
It checks both input hashes, the baseline MAIN, padding, redirect targets
and the three decoded blocks against the linked MAIN and original resources.
[Build checks and replay](issue-207-epl8.md#private-sd-bank).
For revision 3 use `f6cad01`, the same fetch and generator commands and
`python3 -I tools/make.py builds/e-pl8-v27-crops-sd-bank-3.json`.
For revision 2 use `03f2ac9`, the same fetch and generator commands and
`python3 -I tools/make.py builds/e-pl8-v27-crops-sd-bank-2.json`.
For the superseded first bank use `330d05e`, the same fetch and generator
commands and `python3 -I tools/make.py builds/e-pl8-v27-crops-sd-bank.json`.

Read control: `python3 -I tools/fetch.py e-pl8`, optionally
`python3 -I tools/epl8_sd_probe.py` with the pinned badge spec and
MN10300 assembler, linker and objcopy, then
`python3 -I tools/make.py builds/e-pl8-v27-crops-sd-probe.json`.
[Checks and tests](issue-207-epl8.md#isolated-startup-controls).

Withdrawn trial (lab only): `python3 -I tools/fetch.py e-pl8`, optionally [regenerate
with jq from the pinned badge, film and EXIF specs](issue-207-epl8.md#sd-looks-and-exif-with-stock-fn),
then `python3 -I tools/make.py builds/e-pl8-v27-crops-sd-exif.json`.

For the original trials, from the root with `build/toolchain/bin/mn10300-elf-{gcc,as,ld,objcopy}`,
the pinned film spec, Node and om-emu. Skip the generator for pinned builds.
To regenerate stage 1 use the three `tools/epl8_sd.*` sources from `32c73bd`
instead of stage 2. The generator checks stock, the film image digest, free
space and both album calls. Stage 2 also verifies the English pointers.

```sh
python3 -I tools/fetch.py e-pl8
python3 -I tools/epl8_sd.py
python3 -I tools/make.py builds/e-pl8-v27-sd-1.json
python3 -I tools/make.py builds/e-pl8-v27-sd-2.json
python3 -I tools/make.py builds/e-pl8-v27-integration-2.json
node --test emulator/epl8/sd.test.mjs
```

### Trial results

The [original private bank replay](../releases/e-pl8-v27-sd-exif-test.md#guest-side-bank-selection)
uses the camera-tested `e-pl8-v27-crops-exif-2` image in memory. The
guest stages buffered reads, makes one selection at first stream start
and returns the selected pointers from the image routines. File and OS
lock replies are supplied in this test. The state byte and the pool
reservation are experimental. The packed trial above adds ownership
and pool pressure checks to this design. Revision 3 permits an album
open or read to finish after first live view. The next stream start
selects a ready bank. The loader does not reread files on restart.

```sh
node --test emulator/epl8/sd-bank.test.mjs
node --test --test-name-pattern='E126 native SD bank' emulator/epl8/sd.test.mjs
```

The [expanded regression](../releases/e-pl8-v27-sd-exif-test.md#native-bank-results)
passed all eight native tests across twelve boots with menu routing,
file-length validation, early cancellation and guard watchpoints enabled.

The [native reservation check](../releases/e-pl8-v27-sd-exif-test.md#native-reservation-check)
found slot 34 in use before the album open. The original experiment
skipped every file. The revised test checks that the guest actually
submits reads, including on the archived ART5 input and slow cards.

The [cancellation retest](../releases/e-pl8-v27-sd-exif-test.md#stop-unnecessary-opens-after-fallback)
passed nine native boots, including a periodic watchdog call and stream
restart on each. With 150 ms read delays the guest stopped after two
queued reads and returned to built-ins. This is an emulator result only.

The [English lookup](../releases/e-pl8-v27-sd-exif-test.md#english-names-from-the-selected-bank)
now returns selected plain and icon-prefixed names without changing
the resource block. Bounded replay checks the original pointers while
loading and after fallback, all 2,536 English entries after selection,
and the twelve affected IDs in each of the other 33 languages.

The [experimental file reader](../releases/e-pl8-v27-sd-exif-test.md#check-the-complete-file-before-accepting-a-look)
uses the E126 length and position fields to reject incomplete reads,
including a valid LUT prefix of a larger file. The pinned historical
loaders below use the original 1025-byte request.

The [direct and buffered read comparison](../releases/e-pl8-v27-sd-exif-test.md#direct-and-buffered-reads)
found card transfers directly into MAIN with `rd`. The `r` control uses
a filesystem buffer and still copies into MAIN. Run with the withdrawn
image locally in the emulator only:

```sh
node --test --test-name-pattern='SD transfer trace|[Bb]uffered LUT' emulator/epl8/sd.test.mjs
```

The separate [allocator experiment](../releases/e-pl8-v27-sd-exif-test.md#temporary-buffer-ownership)
verified temporary input ownership, not permanent table storage. At
5 ms per queued read the guest already finished after the first frame.

The album task opens `C:\ALBM\ALB67ZZ5.BIN` for reading at MAIN +`e0bdc8`
on an existing card and for writing at +`e0d658` on both tested cards.
The wrapper runs once before that first open, then restores the arguments.
The guest reads at most 1025 bytes per slot through +`510df7` and closes
each opened handle. The six buffers start at +`3b400`. A mixed FAT16 image
gave mask `0x31`: slots 1, 5 and 6 loaded, while bad WB, short and oversized
files kept defaults. The combined regression checks a different mix, a
fresh empty card, six valid files and a 15-character English label via Fn.
Stage 2 redirects plain and icon-prefixed English records to +`3d400`.

The loader applies Y curves, five wheels and the slot 1 matrix. It validates
but does not apply WB, radial gains or camera adjustments. Revision 4
uses buffered reads into a private bank and selects it on completion.
Physical timing, removal, write protection, late insertion and cache
behaviour were not measured in the startup tests.

## E126 1.1 evidence

Run `python3 -I tools/fetch.py e-pl8` then `python3 -I tools/oe.py unpack firmware/OLY_E_126_1100_0000_0000.BIN`. Offsets below are hex in `build/OLY_E_126_1100_0000_0000/b0.bin` unless marked. SHA-256 `14c68eba790445f4b33692a80eafd10b1265eb6633c1e180b6089c8c225fedbd`; add `7d971020` for runtime. Inspect with `build/toolchain/bin/mn10300-elf-objdump -D -b binary -m mn10300 --start-address=0x5120d0 --stop-address=0x51213c build/OLY_E_126_1100_0000_0000/b0.bin`.

* **High confidence event IDs, unknown scheduling:** LE pairs at `a43af4` and `b42cac` name `c3` media mount end and `c4` unmount end. `b4555c` maps `0900001d` to `SUB_EVENT_MOUNT_END_FOR_SHOOTING` (`b4447c`). `8d00b4` compares that ID, branches to `8d0118` also for another event. `8d0566–8d05a4` checks `8bbb36` then `8bbc1e` before logging `Mount Not End` or `Mount End`. Trace both predicates and successful normal cold boot; the separate `4c1496` string reference is firmware update, not the target.
* **High confidence calling pattern, diagnostic caller:** `5120d0` sets a1 to `"r"` (`5f47c7`), a0 to path; `5120d7` calls `510c65` (empty save list, frame 4; returns a0, zero fails). The test seeks at `5120f3` via `510ef0`. For a fresh file use offset zero. `5120ff–512105` calls `510df7` (d2,d3,a2,a3; frame 24) with a0 buffer, d0=1, d1=count, a1 handle, d0 result. `512137` calls apparent close `510c6e` with a0 handle (d2,a2,a3; frame 16). `510dfc` calls `51c205`: zero calls `51e1d4`, 1/2 allocate a message. Verify task eligibility, path prefix, binary transparency, EOF/error convention and close result in a production reader before use. Do not do blocking I/O in a mount callback.
* **Names:** b1 UTF-16LE names in slot order `541106,541116,5410e4,5410ce,5410b6,54112c`; icon-prefixed copies around `546864`. b2 starts with LE `42900400/007ffc00` and `43100000/00100000` directory entries; no case-folded UTF-16LE `LOOKS` or `Soft Focus` there. Locate the English resolver for both views; leave icon tokens and other languages intact. Lengthen via owned buffers, not in-place writes.

## Compatibility and order

Reference `git show e-p1-v2.7-beta1:builds/e-p1-v27-beta1.json` (E068 b0 loader `21be0`, descriptors `22ce0`, six disabled vignette records `225e0`), `research_notes/E-P1 SD loader/release-2.3/loader6.s` lines 126–203 and `docs/look-files.md` for fixtures. **LE `LUT1`**, 528–1024 bytes, reserved +4 and +8…15 zero in writer, flags u16 +6. At +16 require 256 non-decreasing u16 ≤1023. Validate every flagged section **before** changing even the name:

|Bit|Offset / minimum length|Payload|
|---|---|---|
|0|528 / 552|6 saturation then 6 hue s16 −128…127, R Y B G C M|
|1|552 / 570|9 s16 Q8 −1024…1023|
|2|570 / 574|R,B u16 Q8 64…1023|
|3|574 / 702|64 u16 Q10 0…1024 centre first|
|4|702 / 705|s8 sharpness −4…4, saturation −5…4, noise −2…1; −128 keeps camera setting|
|5|706 / 722|1–15 printable ASCII bytes then NUL in 16 bytes|

The reference checks known flags, not reserved bytes or unknown bits in that validation block. Keep reader behaviour for those bits; do not interpret extensions. Enforce the documented size cap with a length check or 1025-byte probe; the reference requests only 1024, so oversized-prefix acceptance is not established. Read exactly the file length or fail that slot, including removal or short I/O. Close each opened handle once on all exits.

1. Start with immutable built-ins; wait for ready or finish with defaults on no card/error. Confirm an existing filesystem worker and bound startup latency against watchdog and first preview. Suppress duplicate events, including remount and wake. Never persist file contents to settings.
2. Stage privately in proven RAM with bounded reads. A valid file replaces, rather than overlays, a recipe: omitted wheel zero, matrix identity, WB unity, vignette disabled, settings inherit, default label. Keep slot-specific glow and mono/grain. E-P1 matrix is for 1, WB for 3/6, colour wheel except 5; store bit 3 for **all** slots (#198). Convert only to proven E126 scales. Publish the completed bank before first use by ART and PASM (#197); keep names and tables alive through encode. RAM ownership, cache aliases and first-use timing remain open.

## Checks

**Ran stock guest slice** with `emulator/check_pen.mjs` profile 126, `enter(base+0x51211a,40)`, a3=ctx, d2=n, byte ctx+n=99, `until(base+0x51212d)`. For n=0 marker stayed 99 and `[sp+4]=7df6581d` (read error string); n=1,528,1024 zeroed marker and selected ctx. The diagnostic appends a terminator at **buffer+n**; do not copy that into a full binary buffer. This tests result handling, not SD. CLI alone tests peaking.

**Candidate emulator:** intercept open/read/close and mount predicates; record paths, counts, guards, ownership and publication count. Replay six distinct files, missing 2, bad 4, valid 6; corrupt each range, descending curve, magic, minimum−1 per bit, empty/control/unterminated names, exact bounds, 1025 bytes, read failure after header, duplicate mount and second cold boot. Assert no partial replacement, leaked handles, retry loop or writes outside bank; bad neighbours never suppress 6. 

**Camera:** baseline no card then empty card; boot with distinct names/curves, mixed failures and 15-character label. Check English ART and PASM names, preview and saved output per slot, no hang or card writes by loader. Replace files while powered down, verify next boot; removing files and restarting restores defaults. Check wake and remount do not reload. Record boot times, first-shot consistency and playback.
