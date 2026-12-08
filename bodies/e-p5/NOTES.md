# E-P5 (E108, fw 1.8, TruePic VI)

Stock: `OLY_E_108_1800_0000_0000.BIN`, 44,826,624 bytes, sha256 `cc59a4e1…8b5cfd` (full `cc59a4e13b3bf6c46405bd396975cb9c93a7634b7a4a36822259b1fc498b5cfd`; equals the pin in `firmware/SHA256SUMS` and `tools/fetch.py`, and the ep5-fw-reverse value). Model bytes `10 80`; card name `DCOLYMP/E1089999.BIN`.
Labels: **V** read from bytes here (2026-12-09, static only; nothing flashed or run); **I** inferred; **U** needs a camera or more work.
Spec: `docs/specs/issue-149-ep5-feasibility.md`. Owner update 2026-12-09: the test body has a healthy stabiliser, so #150 is last.

## Container (V)

`python3 -I tools/oe.py check|unpack` needed no change. 4 blocks, no tail (the E-P1/E-P3 `OM` stabiliser tail of 65,600 B is absent: 44,826,368 + 256 = file size).

| # | Kind | Addr | Length | File offset |
|---|---|---|---|---|
| 0 | 0x100 main code | 0x402C0000 | 15,728,576 | 0 |
| 1 | 0x101 languages | 0x427C0000 | 22,937,536 | 0xF00000 |
| 2 | 0x106 ARTFIL | 0x43DA0000 | 2,490,304 | 0x24E0000 |
| 3 | 0x104 FRAME | 0x44000000 | 3,669,952 | 0x2740000 |

All header checksums and trailers verify. Round trip: `repack(unpack(f))` sha256 = stock sha256 (`oe.py check`: "round-trip OK"). Matches the spec's fact 6 in every number.

## Main block base (V)

Block 0 payload byte 0 runs at **0x7E101020** (end 0x7F000FE0).
- Pointer vote: of 212,665 words with top byte 0x7E, 212,578 (99.96%) fall inside the block under this base; the lowest is 0x7E101115. 15,377 words hit the start of a string (NUL-preceded printable run of 8+); a random 800-word sample voting against every string start gives 0x7E101020 first (43 hits) with the next candidate at 27 (an unaligned 0x7DD285F3, not a plausible base). Neighbouring bases 0x7E101000 / 0x7E101420 score 927 / 762 on the full test; the E-PM2 and E-P3 bases score 395 and 6.
- Absolute pointers into strings, exact: `mov 0x7E4331C9,d0` at 0x7E2070CD (pointer word at 0x7E2070CF) points at `DCOLYMP` (the spec's fact-12 address is that load); `Seikou` is pointed at from 0x7E585B51, `Shippai` from 0x7E585CAA.
- Vector page: payload offset 0xEFE0 (0x7E110000) holds the vector table (jump to 0x7E134B80 first) and 0x7E110020 the exception stub. Flash 0x402CF000 → 0x7E110000 is the base minus 0x20 header: the spec's fact 10 arithmetic holds. 0x7E101115 starts a function (`movm [d2,a2],(sp)` after an `rets`): the spec's reset head jump target is plausible code.
Verdict: spec value **confirmed**, no correction. (E-P3 comparison: 0x6E601420; E-PM2 0x7E421020; the E108 is 0x7E101020.)

## CPU / ISA (V)

`build/toolchain/bin/mn10300-elf-objdump -m am33-2` (GNU binutils 2.43.1) disassembles block 0 as coherent MN103 / AM33 code: prologue `movm [d2,a2],(sp)` / epilogue `ret [..],N`, `calls`/`call` with register lists, `mov imm32,a0` string loads, vtable calls `mov (92,a1),a1; calls (a1)`, `cmp`/`beq`. Same ISA and dialect as E-PM2 / E-P3. Use `tools/compare_dis.py` with a new `BODIES` row `"E-P5": ("OLY_E_108_1800_0000_0000", 0x7E101020)` (not added yet; no code changed).

## Build specs

| Spec | Ops | sha256 |
|---|---|---|
| `builds/e-p5-v28-base.json` | none | `cc59a4e1…8b5cfd` = stock exactly (`cmp` equal; make.py output byte-identical) |
| `builds/e-p5-v28-noop.json` | block 0 `0xE4B61F` `ff`→`fe` (runtime 0x7EF4C63F, 4 KiB into the 743,841-byte FF run 0x7EF4B63F-0x7F000FE0) | `b207e93a35b264039192408a9d3510b4476d4f85ac613efad36f1531cfbaa745`; 2 file bytes differ (the byte and the last checksum byte) |

Both are pinned (`sha256` field) so the card copy can be checked; they are not camera-tested yet. The no-op shows flashing, not that the byte survives boot.

Opus review 2026-12-09 (FLASH WITH CHANGES, procedure only): the boot copy at 0x7E1011C5 copies four segments; the last is flash 0x4110A000 -> 0xBEF4B000, 0x820 B (to 0x7EF4B820). So the first 481 B of the FF run (0x7EF4B63F-0x7EF4B820) are part of a copied segment, and nothing past 0x7EF4B820 is copied by this routine: the run is **not** free resident code space (D4). No pointer, checksum or partition touches 0xE4B61F. Updater: u32 sum over the whole file = 0, per-block magic `OE`/0x1080/type, all blocks checked before any erase, no signature, no version or downgrade check (stock reflashes over a same-version build). Card pattern `E108????BIN`, max 0x5000000 B.

## First site list (static; none changed or tested)

Strings are NUL-delimited in block 0; reference = the 4-byte pointer word's address.

| Issue | Site | Evidence | Label | Next |
|---|---|---|---|---|
| #154 EXIF ImageDescription | `OLYMPUS DIGITAL CAMERA` template string at 0x7E54FD12 (inside the Exif default set `0230`, `0100`, `R98`, ..., `Version x.x`, `0112`, `PrintIM`, `0300`, `R03`), loaded by `mov 0x7E54FD12,a1` at 0x7E3E7F1A (pointer word 0x7E3E7F1C), with `mov 32,d0` then `call 0x7E3EA182` (copy of 32 bytes into the object at +1448) | disassembly of 0x7E3E7EF0-0x7E3E7F3D | V (site); I (that this struct is the ImageDescription written to files) | camera: shoot, read ImageDescription; then patch the string in place (22 chars + NUL, 32-byte slot) |
| | other copies of the same text: 0x7E1A7178 (no pointer, table entry), 0x7E4F93F5 (log string next to `ArtFilterMode:`, ref 0x7E3B2C28), 0x7E4FD5DC (ref 0x7E3BFE84), 0x7E50463C, 0x7E504912, 0x7E5058F9 | grep | V (exist); U (roles) | check the ones not referenced before patching only one |
| #151 stock peaking | `setPeakingInfo()` object method at 0x7E796D0F: receives colour mask (tests `240`/0xF0), operation 1 or 2, calls vtable slots +212 / +208 of the peaking controller; log strings `setPeakingInfo() nop COLOR_NONE` (0x7E953262, ref 0x7E796D25), `...already restrict` (0x7E953282), `startPeaking() nop COLOR_NONE` (ref 0x7E796E50), `OPERATION_FN`, `stopPeaking() nop now restricted`; `not Start Seq under Peaking` | disassembly 0x7E796D0F-0x7E796D9D | V (function); I (it is the menu-driven colour/level entry); the stored option values: U | find the peaking setting property and its default; read the menu text in block 1 |
| | `PEAK` strings at 0x7E4920C9, 0x7E49823C-0x7E4984E6 are the AF contrast-peak debug lines, not focus peaking | text | V | ignore |
| #156 Image Aspect | enum names `ASPECT_RATIO_4_3(0)`, `16_9(1)`, `3_2(2)`, `6_6(3)` at 0x7E8F09C5 (refs 0x7E67C4AA...); `Disp_Get_Aspect_Size` 0x7E4B82CE (ref 0x7E34F8CC); `Start_PhotoSession param->Aspect` 0x7E4BB4CA; `aspect_ratio` in the playback/record structures; `CBC_EDIT_ASPECT` (RAW edit) 0x7E8BC1E0 | grep + pointer refs | V (names); the numeric ratio table: U (no (4,3),(16,9),(3,2),(1,1),(3,4) pair run in u8, u16 or u32 form: the ratios are code or computed) | follow 0x7E34F8CC and the 0x7E67C4AA print, find the width/height selector |
| #157 FACE DETECT | no menu-setting string found: only task names (`FACE_FD`, `FACE_MAIN`, `FACE_PT0/1`), the result struct (`pFdFaceResult->...`, 0x7E5088AB, ref 0x7E3D8C1A), `Get_AF_Frame_Rect face_num` (0x7E4CB2F0, ref 0x7E3635A1), the AF status field `face` (0x7E48F1C8, ref 0x7E2B264D) | grep | U (leads only) | the setting lives in properties: find the AF-area/face property, and its MF gate; owner C8 first |
| #153 ART chroma | selector jump table 0x7E478E90 (mode 69..168): first entries 0x7E22A01F, 0x7E22A063, 0x7E22A0A7, 0x7E22A0EB, 0x7E22A12F, then 0x7E22A491 x3: all inside the spec's selector function 0x7E229FF0 / CMIO dispatch 0x7E22A023; chroma tables from 0x7E438A28: 16-bit values, 65535-saturated nodes | read table, disassemble not yet | V (jump table, targets); I (0x7E438A28 as chroma tables, not decoded) | decode 13x2 tables of 16 nodes; RC2 proved the route on a body |
| #150 stabiliser | not searched (owner: stabiliser healthy, lowest priority); strings `IS OFF`, `IBIS`, `IMAGE_STAB` do not occur in block 0 | grep | U | only if a need appears |

Spec facts re-checked against the bytes: 12 (card strings and the load at 0x7E2070CD), 6, 7, 10, 20 (jump table). Not re-checked: 13/14 (camera), 16, 21-25.

## Not done

Emulator (E108 not modelled); the camera steps C1-C8 of the spec (owner). No code in `tools/` changed, so no mutation or CRAP run applies; `make.py` and `oe.py` are exercised unchanged on the E108 file.
