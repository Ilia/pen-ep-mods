# #132 [E-P2][2.7] Film look name in EXIF: spec (research, 2026-12-24)

Labels: **V** verified, **I** inferred (reason), **U** unknown (what settles it). E-P2 (E070) fw 1.3, block 0 base 0x6F181420.
Porter: `research_notes/E-P2 port/` (`area_base.ports_exif`, module `area_exif`), board/127.

## 1. E-P1 reference

E-P1 #16 / FL-08 (2.6): the active film look's name goes into ImageDescription (IFD0 tag 0x010E) of the JPEG and the ORF. E-P1 2.7 ops
171 (5-B hook at the Exif serializer entry 0x6F567151) and 172 (152-B stub 0x6F33A000-0x6F33A066 + a table of six RAM text-table entry
addresses at 0x6F33A080); xpn21 ops 428 / 429. Research: `research_notes/E-P1 film name EXIF/` (desc.s), `docs/specs/issue-91-shared-exif-api.md`.

## 2. E-P2 addresses

| Item | E-P1 | E-P2 | Label / evidence |
|---|---|---|---|
| Exif serializer entry (hooked, 5 B) | 0x6F567151 `43 0c 2c 49 49` | **0x6F59364C** `43 0c 2c 49 49` = `mov a0,(12,sp); mov 0x4949,d0` | V: fovea-port + #127 (entry bytes, 4 callers each); #166 emulator entry point on the E-P2 is this address |
| Resume after the replay | 0x6F567156 | **0x6F593651** | V (entry + 5) |
| ctx art code (u16) | ctx + 28216 | ctx + **28416** | V: both route A writers `movhu d0,(28416,a0)` (seg A 0x6F2181A5 / 0x6F21F00F) and seg B `mov 28416,d3` (0x6F5531DE / 0x6F57F4DD); the serializer's type field moves the same +200 (add 28144 / 28344) |
| ImageDescription buffer | ctx + 1384, 32 B (IFD0 template `0e01 0200 2000 0000 6805 0000`) | ctx + **1384**, the same template entry at 0x6F5DEE78 | V (E-P1 0x6F5A733C); #166 checks a marker at record +1384 on the E-P2 |
| Art codes of the six slots | 69-74 (LV), 78-83 (still) | the same 16 codes (the ART LV jump table's shared codes match; Diorama 86 / 88 fall outside the stub's range and are left alone) | V |
| Look names | RAM text-table entries of texts 58-63 (0xAFE8F234 + 16 t) | texts **59-64**, RAM table **0xAFEBF29C** + 16 t (block 1 0x2CAC3C + load 0xAFBF4660) | V (text alignment, equal strings) |
| Stub placement | 0x6F33A000 (E-P1 pocket B) | **0x6F33DD00-0x6F33DD97** (E-P2 pocket B, 0xFF in stock) | V free (`check_free`), #127 s6.3 film-name EXIF slot |

## 3. Patch design

Reused unchanged: the stub's logic (code - 69, minus 9 for the still codes, range 0-5, text record length 1-31, printable ASCII else '?',
pad with spaces to 31, NUL, then the replay `mov 0x4949,d0` and `jmp 0x6F593651`). Changed: the ctx offset 28216 -> 28416 (one `Fix`,
asserted by the porter: the E-P1 text must read `movhu (28216,a0),d2`), the table words (E-P2 RAM entries of texts 59, 62, 61, 63, 60, 64 in
the stub's slot order), the jump back. The relocated stub decodes as (from the porter output, 2026-12-24):
`mov a0,(12,sp); movhu (28416,a0),d2; add -69,d2; cmp 15,d2; bcc out; cmp 9,d2; bcs +; add -9,d2; cmp 6,d2; bcc out; asl2 d2;
mov 0x6F33DD80,a2; ...; out: mov 0x4949,d0; jmp 0x6F593651`.
Depends on #131 (the looks and their ART codes); built over the film build. No conflict with the other issues (the serializer entry is
hooked by this feature only; #91's shared EXIF API would own it later).

## 4. Build recipe

```sh
python3 -I "research_notes/E-P2 port/port_ep2.py" --areas area_base,area_film,area_filmhook,area_exif --name e-p2-v27-exif \
  --out builds/e-p2-v27-exif.json
python3 -I tools/make.py builds/e-p2-v27-exif.json
```
Pinned (test_port_ep2.py): **121 ops, 11,893 bytes, image sha256 `2e80fb490eb87e0370484631428e2b755e139a6a4b2228fb9b3bc88fce2f645d`**
(the film build, which includes the looks' vignette, + 2 ops; do not name `area_vig` in `--areas`, `area_film` contains it). `make.py` runs the #166 E-P2 gate, whose EXIF case enters 0x6F59364C, i.e. it already runs this stub.

## 5. Emulator checks and camera test

Existing (#166 `check_pen.mjs`): entry 0x6F59364C writes a little-endian TIFF with exactly one IFD0 ImageDescription, ASCII count 32 and the
marker. With the stub in place that case runs the stub first; whether the fixture's ctx + 28416 holds a non-look code (stub passes through,
the marker survives) is **I** (the fixture's synthetic RAM is not read here): `make.py` on the candidate settles it, and a failure there
means the fixture must set ctx + 28416 to 0 (an emulator change for #174, not a firmware change). To add (#174): the same entry with ctx + 28416 = 70 (ART 1) -> ImageDescription = "LEICA M" padded to 31 + NUL; 78 + k
(still codes) -> the same names; 86 (Diorama) -> the stock text; a record of length 0 or > 31 -> stock text. Stack restored in each case.

Camera: shoot JPEG+RAW in ART 1-6 and in P with each look and with a stock Picture Mode; `exiftool -ImageDescription` (or
`tools/photo_check.py`) shows the look name on look shots and the stock "OLYMPUS DIGITAL CAMERA" otherwise, on both files. Open camera-only:
whether the ORF path reads the same ctx (I: the E-P1 behaviour, same serializer callers).

## 6. Tests

The EXIF build is pinned by sha256; `TestBaseIs.test_exif_stub_ctx_offset` checks 28416 and the absence of 28216. Coverage of
`area_base.py` 100 %; CRAP under 30. Mutation testing not run: owner decision (2026-12-23); not needed (2 ops, byte-pinned, emulator-checked).

## Builds: reproduce and rebuild

**2.7 beta 1:** All six ART JPEGs from the first combined candidate had the expected English names.
See the [pinned build and commands](issue-136-e-p2-sdk-port.md#builds-reproduce-and-rebuild).
The component results below predate the strip corrections (`f1facbc`).

| Build | Build spec | sha256 | Pinned | State |
|---|---|---|---|---|
| `e-p2-v27-exif` | `builds/e-p2-v27-exif.json` (121 ops) | `2e80fb490eb87e0370484631428e2b755e139a6a4b2228fb9b3bc88fce2f645d` | not pinned | built; E070 gate 162 / 162, Japanese pack printed as KNOWN (#178) (2026-12-25); not on a camera |
| `e-p2-v27-classic` | `builds/e-p2-v27-classic.json` (413 ops) | `405080e2f09453887ccc57aa1125c542a02af9004edcad8ebc6e47886d84609c` | not pinned | built; E070 gate 164 / 164, vignette run 26 / 26, Japanese KNOWN line (2026-12-25); not on a camera |

`e-p2-v27-classic` is this issue's part merged with the other five classic parts (#128 #131 #132 #133 #134 #135) by `tools/merge_specs.py`
(0 conflicts); it is the input of the final E-P2 2.7 combine with the SDK half. Neither build is staged for a card.

1. Firmware from the build spec: `python3 -I tools/fetch.py e-p2` then `python3 -I tools/make.py builds/e-p2-v27-exif.json` (unpinned, so
   `make.py` runs the E070 gate: `check_pen.mjs`, `check_e070.mjs`, `check_e070_live.mjs`, and `artvig-run.mjs` for specs with the vignette;
   through `.pen-heavy-tools/heavy.sh`). Output `build/e-p2-v27-exif/card/DCOLYMP/E0709999.BIN`.
2. The build spec from its sources: `sh "research_notes/E-P2 port/make_parts.sh" builds exif classic` (through `calm.sh`), run and checked on
   2026-12-25: it regenerates both specs byte for byte. The builder is `research_notes/E-P2 port/port_ep2.py` with the areas in `make_parts.sh` (needs the #127 s0 links: `firmware/*.BIN`, `build/toolchain`, `build/OLY_E_0{68,70}_*`, `build/xmap-e068-e070.i32`; checks every E-P2 site's stock bytes, new bytes only over 0xFF inside the allowed ranges, no stock reference into them, `make.apply` + `make.verify`).
