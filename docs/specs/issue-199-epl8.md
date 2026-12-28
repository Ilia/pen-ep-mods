# E-PL8 2.7 · Active film name in EXIF (#199)

### Takeaway

E126 has a 32-byte ASCII ImageDescription at **context +1448** and a three-way TIFF/ORF serialiser. The trial edits the output copy only. [Acceptance](https://github.com/Ilia/pen-ep-mods/issues/199) · [E-P1 study](../../research_notes/E-P1%20film%20name%20EXIF/README.md).

The [SD name replay](../releases/e-pl8-v27-sd-exif-test.md#sd-names-in-jpeg-and-orf)
checks all three output types against the selected look bank, including
late fallback. Run `node --test emulator/epl8/sd-bank.test.mjs` with the
local ORF revision and MN10300 toolchain. [Camera captures](../releases/e-pl8-v27-sd-bank-test.md#revision-4-all-six-captures)
confirm exact card names in both formats for ART1, 3, 5 and 6. ART2
and ART4 retained stock text with [both XPN and 4:3](../releases/e-pl8-v27-sd-bank-test.md#revision-4-mixed-fallback-result).
The 15-character ART3 name passed in both formats. [SD DARK 4](../releases/e-pl8-v27-sd-bank-test.md#revision-4-art4-control)
rendered at 0.502 of the control at matched raw brightness, but both
`PC280270` descriptions remained stock. Both affected slots therefore
use their card curves despite the missing names. Stock MAIN `+4a6235` and `+4a62db`
write their effect pairs without inspecting the shot variant at `+18889`.
Revision 4 requires that byte to equal 1. The captures do not expose
its value. Stock `+49ca6d` maps zero to I in guest replay. The
[fourteen-slot trial](issue-209-epl8.md) accepts zero for ART2/4/9
with matching effect details. The camera saved **SD DARK** in `PC280272`
and **SD DARK 4** in `PC280274`, in both JPEG and ORF. All 13 tested
first variants matched the exact padded names. `PC280283` and `PC280291`
both retained stock text for Vintage II (effect 37) with the file
present. [Revision 2](issue-209-epl8.md#revision-2-result) saved
`SD DARK 13` in both formats for `PC280297` (Vintage I). `PC280296/298/299`
retained stock text for II/II/III. All 14 first variants passed on camera.
The SD override for alternate variants is tracked in the fourteen-slot issue.

## Builds: reproduce and rebuild

For the fourteen-slot trial use `python3 -I tools/fetch.py e-pl8`,
`python3 -I tools/epl8_sd_bank.py --art14` to regenerate the spec and
`python3 -I tools/make.py builds/e-pl8-v27-crops-sd-14.json` to pack it.
For revision 2 use `python3 -I tools/epl8_sd_bank.py --art14-passes` and
`python3 -I tools/make.py builds/e-pl8-v27-crops-sd-14-2.json` with
the [same tools and checks](issue-209-epl8.md#builds-reproduce-and-rebuild).

| Spec | SHA-256 | State |
|---|---|---|
| `builds/e-pl8-v27-crops-sd-14-2.json` | `66db8ec6837e4261e0d31a66d7939c7a62ba316a81bdf246fb59028761a5eb52` | Passed: ART11/12/13 I saved the exact card names in both formats. |
| `builds/e-pl8-v27-crops-sd-14.json` | `3f4bf3600fb56269c3e556056062b2ceb0b12809faa18130be46a2c20cf23b6a` | On camera: [ART2/4 and 11 other first variants named in both formats](issue-209-epl8.md#first-ordered-set). Vintage I pending. |
| `builds/e-pl8-v27-crops-sd-bank-4.json` | `81158031a0054f1dd7f1b8f2c5747aeb0b74ceab5cffbecb1fa7dbcbc85b4593` | On camera, [ART1/3/5/6 named in both formats; ART2/4 retained stock text](../releases/e-pl8-v27-sd-bank-test.md#revision-4-all-six-captures). |
| `builds/e-pl8-v27-crops-sd-bank-3.json` | `3c3361ac2b02b9edccc24cad0106b46b32e003d5792a20b6a184ef5a84a3b446` | On camera, [PC280253–254 retained TRI-X 400 in JPEG and ORF](../releases/e-pl8-v27-sd-bank-test.md#revision-3-art5-only). ART2 description still open. |
| `builds/e-pl8-v27-crops-sd-bank-2.json` | `74e01f44aef695afe5a19e0a82dd8a38b7c7847730b7a53f2945ae5cc5655e81` | On camera, [ART2 kept stock text a third time with PRO-MIST confirmed in the menu](../releases/e-pl8-v27-sd-bank-test.md#camera-result-with-six-files). ART1 and ART5 kept built-in names. |
| `builds/e-pl8-v27-crops-exif-2.json` | `c560da58907b56ec20bd0fd3046343fa972dc324294c9863ed130f1426596326` | On camera, [TRI-X 400, LEICA M and Natural passed in JPEG and ORF](../releases/e-pl8-v27-crops-exif-test.md#orf-revision-camera-result) |
| `builds/e-pl8-v27-crops-exif.json` | `c30735abbe80b573add83479fcd22bd6e9e6998a6e145ccaaf997dfad0f5fd5d` | On camera, [JPEG names passed, ORFs kept stock](../releases/e-pl8-v27-crops-exif-test.md#first-camera-result) |
| `builds/e-pl8-v27-crops-sd-exif.json` | `f302eb94ba621fb56d5240fd05e51639f666481e4f60a08c0103b8a925c5d12f` | Withdrawn: [camera boot loop](../releases/e-pl8-v27-sd-exif-test.md). Local replay only. |
| `builds/e-pl8-v27-exif-1.json` | `56fc29863fe68ca3179416379a20b9d1afaa900773aff5cab4be542f93114d81` | Built, guest serialiser only |
| `builds/e-pl8-v27-integration-3.json` | `03670e36ada50a1a420a3234345f4aa561aeadf940959a02243ab03f028ecb1c` | Built, [integration and jq command](issue-207-epl8.md) |

Private bank revision 4: `python3 -I tools/fetch.py e-pl8`, optionally
`python3 -I tools/epl8_sd_bank.py` with the pinned ORF spec and
[toolchain and checks](issue-207-epl8.md#private-sd-bank), then
`python3 -I tools/make.py builds/e-pl8-v27-crops-sd-bank-4.json`.
For revision 3 use `f6cad01`, the same fetch and generator commands and
`python3 -I tools/make.py builds/e-pl8-v27-crops-sd-bank-3.json`.
For revision 2 use `03f2ac9`, the same fetch and generator commands and
`python3 -I tools/make.py builds/e-pl8-v27-crops-sd-bank-2.json`.

ORF revision: `python3 -I tools/fetch.py e-pl8`, optionally
`python3 -I tools/epl8_exif.py --orf`, then
`python3 -I tools/make.py builds/e-pl8-v27-crops-exif-2.json`.
The generator needs the pinned first built-in EXIF spec, `tools/epl8_exif.{S,c}`
and the MN10300 toolchain below. It checks stock, the parent spec digest,
the original hook and padding, then relinks with `ORF_EFFECT`.
[Regression commands](issue-207-epl8.md#orf-description-revision).

First built-in names: `python3 -I tools/fetch.py e-pl8`, optionally [regenerate
with jq from the badge and EXIF specs](issue-207-epl8.md#isolated-startup-controls),
then `python3 -I tools/make.py builds/e-pl8-v27-crops-exif.json`.

Withdrawn trial (lab only): `python3 -I tools/fetch.py e-pl8`, optionally [regenerate
with jq from the pinned badge, film and EXIF specs](issue-207-epl8.md#sd-looks-and-exif-with-stock-fn),
then `python3 -I tools/make.py builds/e-pl8-v27-crops-sd-exif.json`.

```sh
python3 -I tools/fetch.py e-pl8
python3 -I tools/epl8_exif.py
python3 -I tools/make.py builds/e-pl8-v27-exif-1.json
python3 -I tools/make.py builds/e-pl8-v27-integration-3.json
node --test --test-name-pattern=integration-3 emulator/epl8/sd.test.mjs
```

Skip the generator for pinned builds. It uses `build/toolchain/bin/mn10300-elf-{gcc,as,ld,objcopy}`,
checks the stock and SD stage 2 digests, the eight displaced bytes and
padding at MAIN +`3d600`. Make verifies the result and runs guest replay.

At MAIN +`4a620e` the metadata writer reads colour byte +18187. For
100…105 with variant +18889 = 1 the guest wrote IDs 2,1,3,4,6,5 at both
+3554 and +3754. The hook at +`4c4922` runs after the stock copy into
`a3 + [sp+20]`. The first build requires matching IDs, first variant, type 0–2 and
the exact padded stock description. Labels come from the private boot
bank at +`3d400`, independent of the language pack (see the
[E-P1 language fault](https://github.com/Ilia/pen-ep-mods/issues/178)).

Replay exercised 144 serialisations: six slots × three types × eight
inputs. Built-in and 15-character card fixtures differed only in the
description. Mismatched IDs, alternate variants, unrelated tones and
user descriptions retained their input. Each run checked the original
context description and walked the IFD. The card label is injected in
routine replay; the separate FAT16 test boots the real loader.

The stock ORF path clears +3554/+3556 at `+4a75ba`. The revision allows
that zero pair only for type 2 with the correct full effect pair and
first variant. The [camera result](../releases/e-pl8-v27-crops-exif-test.md#orf-revision-camera-result)
confirms two built-in names and Natural fallback in paired captures.
Long names, alternate variants, non-English menus and SD names remain open.

### Cited findings

Reproduce with [fetch](../../tools/fetch.py), [unpack](../../tools/oe.py) and [MAIN profile](../../emulator/check_pen.mjs):

```sh
python3 -I tools/fetch.py e-pl8
python3 -I tools/oe.py unpack firmware/OLY_E_126_1100_0000_0000.BIN
cd build/OLY_E_126_1100_0000_0000
shasum -a 256 b0.bin b1.bin
xxd -s 0x5e6acc -l 36 b0.bin
../toolchain/bin/mn10300-elf-objdump -D -b binary -m am33-2 --adjust-vma=0x7d971020 --start-address=0x7de352fa --stop-address=0x7de35340 b0.bin
```

[MAIN](../../build/OLY_E_126_1100_0000_0000/b0.bin) SHA256 `14c68eba790445f4b33692a80eafd10b1265eb6633c1e180b6089c8c225fedbd`. High confidence from bytes; subtract `0x7d971020` from PCs. Repeat disassembly at the ranges below.

| Location | Stock evidence |
|---|---|
| File `0x5e6acc` | `0e010200 20000000 a8050000` little-endian tag `010e`, type 2, count 32, offset `05a8` (1448). Next entries Make +1480 (24), Model +1504 (17). Absolute pointer to this descriptor at file `5e8110`, `5e814c`, `5e8858`, `5e88b8`, `5e8e70`. |
| `0x7de363e7–0x7de36419` | a0=d3+1448, d0=32, a1 points to file `0x5e986e` (`OLYMPUS DIGITAL CAMERA`, operand `0x4c53d0`), d1=1; calls `0x7de38847`, followed by Make and Model at matching offsets. Other copies at `0xc7798` and `0x5a0349` make a literal search alone unsafe. |
| `0x7de38847–0x7de3887e` | Fills spaces, copies up to count or NUL, forces final NUL when d1 nonzero. The same helper also fills unrelated strings. Do not patch it globally. |
| `0x7de352fa` (file `0x4c42da`, `43 0c 2c 49 49`) | Saves a0 at sp+12, writes `II` through a1, reads u16 at a0+18084. 0/1 write 42 and branch to `0x7de3533f/0x7de35596`; 2 writes 20306 (`0x4f52`, bytes `RO`) and branches to `0x7de35700`. Unknown values bypass normal dispatch. The three branches reference descriptor lists above (operands `7de353db/7de353a9`, `7de35628/7de355f7`, `7de35761`). |
| `0x7dd2e171`, `0x7de1f635`, `0x7de24682` | Three direct long calls to the entry, all ending `f0 28`: save d2,d3,a2,a3, frame **40**, not E-P1's 36. Trace each caller; not proof all are original still captures. |

[b1](../../build/OLY_E_126_1100_0000_0000/b1.bin) SHA256 `a15bd6e4284dc90f8157c42237792f9eb533322f45fe8428c20bf18977044566`: UTF-16LE `Pop Art` at `0x541106` and `0x51dd60`, `English` at `0x540e6a`, `OlympusLanguage` at `0x47aa82` and `0x47aad0`. [E-P1 language fault](https://github.com/Ilia/pen-ep-mods/issues/178) reports 10/12 Japanese EXIF faults and 12/12 Simplified Chinese faults from a fixed English pointer. A language-table read in a capture path is unnecessary.

### Inferences · development and tests

1. First establish the data path. Type 2 strongly suggests ORF; distinguish 0 and 1 with real files and caller traces. Trace default template creation, copies and output lifetime. Break at the three calls and log shot handle, context, type and destination for JPEG, ORF, paired, burst, playback edit and movie. Determine which context fields survive reuse. Do not infer that the default filler runs per exposure.
2. Trace the [applied look resolver](https://github.com/Ilia/pen-ep-mods/issues/188) at exposure, not serialisation. MAIN `0x7e986028/38` diagnostics read ART u8 +83 and picture mode u16 +84 in a different object; `0x7e98728b` reads +182. They are leads, **not** offsets to add to a0 here. Snapshot validated name bytes and recipe generation by shot, retaining through both outputs and retries. Prevent stale handle reuse on cancel, error or burst. Never read the current menu, card, overlay switch or language RAM at write time.
3. Prefer a proven per-shot copy after defaults and before serialisation. If shared, identify an isolated final output field and validate its bounds before writing. Preserve any non-default user description. For verified custom looks only, use 1–31 printable ASCII bytes, pad with spaces and NUL at 31. Keep original bytes on unsupported encoding, overlength, missing or ambiguous snapshot, stock mode, unknown type or non-capture. No changes to counts, offsets, MakerNotes, preview, copyright or card data. Prove instruction boundaries, incoming branches, stack and live registers before considering an entry trampoline.
4. Emulator: adapt [checkExif](../../emulator/check_pen.mjs#L39-L62) with entry `0x7de352fa`, frame 40, a0=ctx, a1=out and guarded buffers. Set u16 +18084 to 0, 1 and 2 separately. Place a distinct 31-byte marker plus NUL at +1448. Verify return/SP and independently walk the IFD at output + `u32le(out+4)` after checking `II 2a 00` or `II 52 4f`. Require one `010e`, ASCII/32, in-bounds marker at its encoded offset. Derive other required lengths from caller traces; do not assume the other body's +48 fixture. Compare stock and candidate outputs for identical inputs, allowing only the field; compare context writes against stock too. Exercise unknown types at the gate, lengths 0/1/15/31/32, bad pointers, pack changes, alternating slots and reversed paired-output order. An off-by-one into Make must fail. Existing E126 runner tests peaking only.
5. Camera: take matched stock and candidate JPEG-only, ORF-only and JPEG+ORF, built-in/card looks across ART and PASM, stock modes, long and malformed names, burst then change look while saving, card absent at startup, low space on a test card and restart. Repeat English → Japanese → Simplified/Traditional Chinese → English, including display disabled. Check `exiftool -a -G1 -s -ImageDescription -Make -Model -Software -ArtFilter -PictureMode -Artist -Copyright -Warning -Error *.JPG *.ORF`, inspect raw IFD count/padding, decode JPEG, open ORF with a RAW decoder and verify camera playback. Require both outputs to name the captured recipe or preserve the matching stock description. Reject cross-shot leakage, unexpected metadata differences, corrupt previews, hangs or write errors. Retain hashes, metadata dumps and shot order.

### Gaps

Per-shot ownership, exact caller roles, variant-specific output layouts and capture-time look identity need dynamic confirmation. Until then the serialiser is a **test entry**, not an approved hook.
