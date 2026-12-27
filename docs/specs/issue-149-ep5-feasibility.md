# Issue 149: E-P5 feasibility (firmware, CPU, card flashing, recovery)

The initial survey below was written on 2026-12-09. We have since
[verified the stock file](../../bodies/e-p5/NOTES.md) and run
[the firmware in the emulator](issue-181-e-p5-emulator-parity.md).
No owner camera test of these files has been recorded.
Labels: **V** read from bytes by us (or from a page we read); **V\*** reported by
[ep5-fw-reverse](https://github.com/thrains0220-byte/ep5-fw-reverse) (branch `work/ep5-film`, commit state of 2026-12-02), read as text, bytes not re-checked by us;
**I** inferred; **U** needs a camera or a download. Issue comment: https://github.com/Ilia/pen-ep-mods/issues/149

## 1. Goal and acceptance criteria (from the issue)
Get the E-P5 stock firmware (latest) and sha256; container, CPU / ISA, toolchain; whether a modified file flashes from the card and how stock recovery works; what other projects cover; whether the om-emu approach applies; **go / no-go per E-P1 2.x feature area**. No builds before this is answered.

Done when:
1. `firmware/OLY_E_108_1800_0000_0000.BIN` is on disk, sha256 matches the pin in `SHA256SUMS` and `tools/fetch.py`.
2. `python3 -I tools/oe.py` round-trips it byte-identical; block table recorded in `bodies/e-p5/NOTES.md`.
3. Main-block runtime base re-derived by us (not copied) and the stabiliser / card-update fingerprints located.
4. The owner has flashed stock, the checksum-only repack and a one-byte no-op build, and rolled back (section 6).
5. The go / no-go table in section 3 is updated with what 1-4 showed, and #150-#159 are unblocked or closed.

## 2. Facts
| # | Fact | Value | Label |
|---|---|---|---|
| 1 | Latest firmware | 1.8, 2018-12-18; 1.7 2016-01-28; 1.6 2014-11-13; 1.5 2014-05-23 | V (OM page `https://dl01.om-digitalsolutions.net/ww/ud2/ENU/0001/1080/index08a.html`) |
| 2 | OM landing page | `https://support.jp.omsystem.com/en/support/imsg/digicamera/download/software/firm/e1/` says "use OM Workspace"; it names no file and no card method | V |
| 3 | Stock file | `OLY_E_108_1800_0000_0000.BIN`, 44,826,624 B, sha256 `cc59a4e13b3bf6c46405bd396975cb9c93a7634b7a4a36822259b1fc498b5cfd` | V\* (ep5-fw-reverse README + docs/FINDINGS.md; OM-C dbv0.4.0 review quotes the same size and hash) |
| 4 | Decoded main block sha256 | `dfe255e4d5a43329712c1fdfd6861ee1f3ef54a268b6096628bf045d8cc590df` | V\* |
| 5 | Download | Catalog POST to `https://fw01.om-digitalsolutions.net/ww_inform/fcache.do` (model id 1080, hard code `OLYE108000000000`); reply holds a signed temporary URL on `dl01.om-digitalsolutions.net`, path `/OMDS/FIRMWARES/0001/1080/OLY_E_108_1800_0000_0000.BIN` (or `/dslr/1080/v1.8/...`). The file may arrive lzma-packed (starts `5d 00 00`) | V (our `tools/fetch.py`; `oly_fw_analysis/tools/om_firmware_catalog.py`) |
| 6 | Blocks | 0: kind 0x100 @0x402C0000, 15,728,576 B. 1: 0x101 @0x427C0000, 22,937,536 B (offset 0xF00000). 2: 0x106 @0x43DA0000, 2,490,304 B (offset 0x24E0000). 3: 0x104 @0x44000000, 3,669,952 B (offset 0x2740000) | V\* (om-emu unpack, ep5 docs/OM_EMU_EP5_PORT.md) |
| 7 | File size check | 44,826,368 (sum of blocks) + 256 = 44,826,624. E-P1 and E-P3 files have 65,600 B more (the `OM` stabiliser controller tail). So the E-P5 file has no tail | I |
| 8 | Model bytes, card name | `10 80`; `DCOLYMP/E1089999.BIN` | I (pattern); name V\* |
| 9 | CPU | Panasonic MN103 / AM33, two cores (om-emu `kernelCpus 2`); GNU `mn10300-elf` GCC 14.3.0 builds and runs test code in an instruction model | V\* |
| 10 | Main runtime base | 0x7E101020 (reset head jump 0x7E101115, vector page 0x7E110000, flash source 0x402CF000 -> RAM 0xBE110000 uncached alias of 0x7E110000) | V\* |
| 11 | ISP | TruePic VI. Not TruePic VIII: Caduceus (E-P7) and fishcu (PEN-F) patches do not apply; no COLOR Profile system, no `combiner` / `worklist` strings | V\* (ep5 docs/UPSTREAM_PORTABILITY_EP5.md) |
| 12 | Card update | FAT dir `DCOLYMP` string at 0x7E2070CD; found-file log 0x7E206F22; mode-1 request 0x7E206F86; success `Seikou` via 0x7E207011 -> 0x7E585B40 (LED mode 2, slow blink, then waits on bit 31 of 0x98E00058, no timeout); failure `Shippai` via 0x7E206FD1 / 0x7E206FE2 -> 0x7E585C99 (LED mode 3, faster blink) | V\* |
| 13 | On camera: modified file | RC2 (48 changed main bytes, 30 language bytes, 4 checksum bytes in each of two blocks) flashed from card with OK held at power-on; lamp steady, then even blink about twice a second for minutes; normal power-off then on booted it; RAW+JPEG 4608x3456 shot | V\* (one body, 2026-11-13; docs/rc2-first-trial.json) |
| 14 | On camera: rollback | Stock 1.8 flashed the same way over RC2; re-development of the same ORF equals the pre-flash decode byte for byte | V\* (docs/rc2-recovery-verification.json; no flash dump taken) |
| 15 | Not shown | Recovery after power loss or with a dead updater; flashing from a body not on 1.8; the stabiliser | U |
| 16 | Free space | OM-C dbv0.4.0 candidate 0x7E128010-0x7E12FFFF (32,752 B of FF); ep5 holds 31,886 B of its own module there. Largest FF hole about 743 KB at 0x7EF4B63F. Run-time residency unproven | V\* ; U |
| 17 | Stock features | Peaking: Custom menu > AF/MF > MF Assist > Peaking Settings, colour selectable (manual p. 55; page 79 not read: white/black per a search snippet, intensity not confirmed) | V (partial) / U |
| 18 | | Aspect: 4:3, 16:9, 3:2, 1:1, 3:4; JPEG cropped, ORF whole with the ratio recorded and a frame in RAW playback | V\* (manual p. 55) |
| 19 | | No zebra in the pages read; highlight / shadow histogram only | U |
| 20 | ART colour | 26 chroma tables (13 modes x 2 axes, 16 nodes), from 0x7E438A28; selector 0x7E229FF0, jump table 0x7E478E90 (mode 69..168), pairs of modes share tables; Pin Hole I/II/III = modes 73/106/108 (shared with 82/107/109); CMIO dispatch 0x7E22A023 | V\* |
| 21 | ART-to-JPEG path | `rec_art_make_prim` 0x7E3ED85C -> JPEG 0x7E3F4884 (call site 0x7E3ED8D1); BAYER2YC 0x7E3F4D7B; 40-byte input; buffer 0x605F455C, geometry 0x605F4560 | V\* |
| 22 | GUI | Old framework; guiTask 0x7EAB78E8, guiTake 0x7EAB7B0A, display queue word 0x7E11FA30, broker init 0x7E5860F0, prop store init 0x7E355CD2 (objects 0x605DBBA8); ART menu dial / ring / exit handlers 0x7EAF1FA3 / 0x7EAF2FB3 / 0x7EAF46E8 (lead only) | V\* |
| 23 | Display API | 0x7E34DEAC, 0x7E34E5EE, 0x7E34EFA9, 0x7E34F0D0, 0x7E34F220; frames not recovered, not safe to call | V\* |
| 24 | SD param import | `PARAMDT/CP??????CSV`: 0x7E27C3FD loader, 0x7E13FFA0 row parser, 0x7E140C16 override index, RAM 0x603B9F28 / 0x603C1F28, 8,188 B of records | V\* |
| 25 | File API | `FILECLBK`, `fileif_fopen/fread/fseek/filesize_get` strings exist; E-M10 notes warn a GUI callback that reads the card can deadlock | V\* ; I |
| 26 | Emulator | om-emu (flatpanda) has no E108 model; survey: E108 in the group without the 0x9C100000 OSD engine, with E100 / E101 / E106 / E107 / E110 / E111 / E112; E108 vs E143 pairing found 0.42 M instructions, 188 lab addresses unplaceable | V\* |
| 27 | Licences | ep5-fw-reverse: none in the API (`license: null`). oly_fw_analysis: Apache-2.0. Read-only use; copy nothing | V |

## 3. Go / no-go per area (first build, none verified on camera)
| Area | Issue | Verdict | Deciding evidence | Next measurement |
|---|---|---|---|---|
| Container, card flash, recovery | #149 | **GO** | facts 3, 6, 12-14 | steps in section 6 |
| Stabiliser follows IS, menu greyed | #150 | UNKNOWN | real 5-axis IBIS (I); stock IS OFF may already behave | owner: IS OFF noise and icon; if wrong, re-run the E-P3 setter fingerprint (bodies/e-p3/NOTES.md) |
| Peaking colour + level | #151 | **GO** (conditional) | stock peaking engine exists; no pixel code to write | list the stock option values and where each is stored |
| Exposure zebra | #152 | UNKNOWN | no stock zebra; no live-view buffer located | find the live-view YC / OSD plane writer |
| Film looks in ART slots + Picture Mode, bursts blocked | #153 | **PARTLY** | chroma-curve looks proven (RC2); no matrix / tone / WB per slot | find a per-mode tone and matrix input; read the Picture Mode list and burst gate |
| PENluts card + 2.8 look parameters | #159, E-P1 #119 | UNKNOWN, leaning no-go for LUT-grade | no running card loader; 3D LUT path has no pixel buffer (fact 21) | run a card read in the camera (needs file task, not the GUI callback) |
| Film name in EXIF | #154 | UNKNOWN (likely go) | stock EXIF writer exists | find the EXIF serialiser and the ImageDescription slot |
| Fn opens film looks | #155 | UNKNOWN (likely go) | Fn buttons and menu exist; new one-row menu is new GUI work | read the Fn assignment table and a menu draw path |
| Aspect 5:4, 21:9, XPAN | #156 | UNKNOWN (likely go) | stock crop + RAW frame mechanism for five ratios | find the ratio tables, LV frame, crop, RAW marker |
| Face detect off in MF | #157 | UNKNOWN (likely go) | small getter patch if stock leaves it on | owner: what the menu shows in MF |
| 2.7 overlays, focus ring, level, 2:1 | #158 | UNKNOWN | needs safe OSD layer calls | recover the display API frames |

## 4. Patch sites
None yet. This issue builds nothing. The only code change is one row in `tools/fetch.py` and its pin in `firmware/SHA256SUMS`:
```
"e-p5": ("E108", "OLY_E_108_1800_0000_0000.BIN", "cc59a4e13b3bf6c46405bd396975cb9c93a7634b7a4a36822259b1fc498b5cfd"),
```
The pin is **decide before build D1**: it comes from ep5-fw-reverse; after our own download, pin the hash we got and compare with this one. Do not pin a hash we did not see.

## 5. Build specs (base and noop created 2026-12-09; see "Builds: reproduce and rebuild" at the end)
| Name | Content | Starts from |
|---|---|---|
| `e-p5-v28-base` | stock blocks, only block 0 checksum word recomputed by `oe.py` (expect 0 payload bytes changed); proves the repack | stock |
| `e-p5-v28-noop` | one byte of an unused FF run changed | `e-p5-v28-base` |
| `e-p5-v28-<feature>` | one per #150-#159, new spec each; never edit an E-P1 spec; none start before D2 is answered | `e-p5-v28-base` |

Use the E-P3 notes (bodies/e-p3/NOTES.md) as the method: container table, block-0 base vote, fingerprint comparison against E-PM2 with `tools/compare_dis.py` (GNU objdump `mn10300-elf -m am33-2`), then the emulator.

## 6. Test plan
Host side (before the camera):
1. `python3 -I tools/fetch.py e-p5` writes the file; hash must equal the pin. If the catalog no longer offers `OLY_E_108_1800_0000_0000.BIN`, stop (**D3**).
2. `python3 -I tools/oe.py firmware/OLY_E_108_1800_0000_0000.BIN`: 4 blocks, kinds 0x100 / 0x101 / 0x106 / 0x104, addresses and sizes as fact 6, round trip OK, header bytes 2-3 = `10 80`. Any other result: record and stop.
3. Base vote on block 0 (string-pointer votes, as for the E-P3): expect 0x7E101020; check the reset jump 0x7E101115.
4. `tools/make.py` on `e-p5-v28-base`: output differs from stock only in block 0's checksum word; sha256 recorded in `bodies/e-p5/NOTES.md`.
5. Unit tests: add the E-P5 row to `test_tools.py` (size, hash, block table); no new builder code, so mutation / CRAP numbers are reported for the touched `tools/fetch.py` row only (expect 100 % of reachable lines covered; if the tooling is absent for Python, say so and offer mutmut).
6. Emulator (optional, M): port `emulator/gen_e085.py` approach with E101 (E-PM2) as the reference, since E108 is in the same OSD-engine group; E143 pairing failed (fact 26).

Camera (owner, one body). Revised after the Opus review of 2026-12-09 (verdict FLASH WITH CHANGES; no byte changes).

**Before any flash:** fully charged genuine battery (no USB or dummy power); write down menu and custom settings; small card formatted in the camera. Coordinator copies the file, then after remount checks `ls -la DCOLYMP` shows only `E1089999.BIN` and its uncached sha256 equals the pin: stock / base `cc59a4e1…5cfd`, no-op `b207e93a…a745`. Stock card file = `build/e-p5-v28-base/card/DCOLYMP/E1089999.BIN` (byte-identical to stock).

**Flash sequence (E-P5):** the lamp is the **front AF-assist lamp**; the screen stays black. Hold OK, switch on, **keep holding OK**. Steady lamp = writing: do not switch off, open a door or pull the card. When the even blink (about 2/s) starts: switch OFF, wait 5 s, release OK, switch on normally. (Differs from the E-P1 README step "release OK".)
**If it fails:** a faster blink (about 2.5x; film the lamp to count) = checksum failure, which happens before any erase: switch off, boot normally without OK, then reflash stock. A steady lamp that never ends: keep power on for at least 30 min before doing anything; pulling power mid-write likely kills the card updater (section 7).

| # | Step | Pass |
|---|---|---|
| C1 | Setup > firmware shows 1.8 | 1.8 (owner: assume 1.8, check before flashing) |
| C2 | Shoot RAW+JPEG of a fixed scene (reference) | files exist |
| C3 | Flash stock (card file verified as above) | steady lamp, then even blink; boots normally; firmware 1.8 |
| C4 | (dropped: `e-p5-v28-base` is byte-identical to stock, so it repeats C3) | |
| C5 | Shoot the C2 scene; `tools/photo_check.py` JPEG and ORF against C2 | identical settings, 4608x3456, ORF decodes; JPEG colours equal within noise |
| C6 | Flash `e-p5-v28-noop` (card file verified) | boots; C5 again |
| C7 | Flash stock back (card file verified) | firmware 1.8, C5 again |
| C8 | Peaking menu, MF face detect, aspect list: write down what the menu shows | notes for #151, #156, #157 (#150 closed) |
Regression after each flash: boot time, live view, AF, shutter, card write, playback, menus, Wi-Fi off.

## 7. Rollback
Flash the verified stock `E1089999.BIN` the same way (fact 14). Keep that card copy and the file's sha256 with the camera. OM Workspace over USB is the only official path and probably refuses 1.8 over 1.8 (I); it is not a tested way back. If the updater does not start, nothing documented helps (U).

## 8. Decide before build
- **D1** Pin the sha256 only after our own download matches ep5-fw-reverse's.
- **D2** Which first feature, given ART chroma tables are the only proven look route and no 3D LUT path exists? (#151 peaking is the cheapest.)
- **D3** If the OM catalog stops serving E108: the owner fetches with OM Workspace and hashes the result.
- **D4** Free space for code: no address is claimed. The E-P1 claims in docs/specs (0x6F1B5F00, 0x6F334200) are E-P1 addresses and do not apply. Candidate for E-P5: 0x7E128010-0x7E12FFFF (shared with any ep5-fw-reverse module; we do not use theirs). Residency U: prove with a one-byte write that survives boot before relying on it.
- **D5** Owner's body: firmware really 1.8, ever modified, IBIS healthy?
- **D6** Whether to read ep5-fw-reverse's tools (`oly_container.py`, `native_probe.py`) or only ours; copy nothing (no licence).

## BODY 1.R: reset-copy check for 2.7

The old no-op byte is outside the reset transfers. For a visible test
of the first transfer, use the eight bytes at `0x7E128010` for UTF-16LE
`1.R` and a terminator. The guest reads `0xB1800` bytes from flash
`0x402CF000` to `0xBE110000`, the uncached alias of `0x7E110000`.
This includes the marker. No change to the transfer length is needed.

At `0x7EAC86E4` the GUI asks for component 1. The formatter at
`0x7EAC871C` receives the first format pointer (`0x7EAC86FE`), then
the high two nibbles of `0x1800`. Only this pointer changes. The other
three point to `%X.%X` at `0x7ED9D326`. The native buffer is eight
bytes, including the terminator. The update identity stays at 1.8.
The probe is for the emulator. Reading this string would not establish
that a camera can execute extension code or that the entire gap is safe.

`emulator/e108/residency.test.mjs` passed on the packed probe and stock.
Both reached shooting, kept the expected 32,752 bytes through Setup
and returned from Firmware on OK. The inspected 720×480 panels read
`Body : 1.8` on stock and `Body : 1.R` on the probe. Tracing the formatter
separately showed the underlying component word was `0x1800` both times
and the destination at `0x601D7AFC` held the respective terminated text.
The controls caught 27/27 targeted mutations, none survived, maximum CRAP 3.

## Builds: reproduce and rebuild

Checked 2026-12-09 on the Mac mini: the `make.py` and builder commands below were run and gave the sha256 in the table (the stock
files and the toolchain were already in place). The firmware files stay on that machine in `build/<name>/` (git-ignored, never published); the build spec is all that is needed to make one again.

| Build | Build spec | sha256 of `DCOLYMP/E1089999.BIN` | Pinned | State |
|---|---|---|---|---|
| `e-p5-v28-base` | `builds/e-p5-v28-base.json` | `cc59a4e13b3bf6c46405bd396975cb9c93a7634b7a4a36822259b1fc498b5cfd` | yes | built, never flashed; equals the stock file byte for byte (so test step C4 was dropped) |
| `e-p5-v28-noop` | `builds/e-p5-v28-noop.json` | `b207e93a35b264039192408a9d3510b4476d4f85ac613efad36f1531cfbaa745` | yes | built, never flashed; test step C6 |
| `e-p5-v27-residency` | `builds/e-p5-v27-residency.json` | `c393800615473b4b5802650812455a772efef807e12f33f01260383b44dc82f3` | no | built on `board/149`, emulator only |

### 1. Firmware from the build spec

Python 3.9+, macOS or Linux; no compiler.

```sh
python3 -I tools/fetch.py e-p5            # the stock file OLY_E_108_1800_0000_0000.BIN into firmware/, sha256 checked
python3 -I tools/make.py builds/e-p5-v28-base.json builds/e-p5-v28-noop.json
python3 -I tools/make.py builds/e-p5-v27-residency.json
```

`tools/make.py` checks the stock file's sha256 and every `expect` byte, writes `build/<name>/card/DCOLYMP/E1089999.BIN` and prints its
sha256, which must equal the table. For a pinned spec it refuses to write anything else.

### 2. The build spec from its sources

There is no builder script. `e-p5-v28-base` has no ops (the stock file through the container
round trip); `e-p5-v28-noop` has one op, block 0 offset `0xE4B61F`, `ff` -> `fe`, inside the unused FF run. `bodies/e-p5/NOTES.md`
has the container facts they rest on.

The residency spec is also hand-written. From stock, replace the eight
`ff` bytes at MAIN offset `0x26FF0` with `31002e0052000000` and the
pointer `26d3d97e` at `0x9C76DE` with `1080127e`. `make.py` verified
the stock guards, 11 changed payload bytes and 14 changed container
bytes, then ran the E108 routine checks. Use `third_party/om-emu` at
the pinned submodule revision and a Node runtime at `build/node/bin/node`.

```sh
python3 -I emulator/gen_e108.py
E108_RESIDENCY_IMAGE=build/e-p5-v27-residency/card/DCOLYMP/E1089999.BIN \
  build/node/bin/node --test --test-reporter=tap emulator/e108/residency.test.mjs
```
