# E-P3 (E085, fw 1.6, TruePic VI)

Stock: `OLY_E_085_1600_0000_0000.BIN`, 46,596,160 bytes, sha256 `1fb43cbd…2a1e13`. Model bytes `08 50`.
Closest relative: E-PL3 (E086), same release; [fenykl](https://github.com/atx/fenykl) is now an E-M10 Mark II mod loader; its repository has no E-PL3 branch any more
(checked 2026-12-04: master, staging, feat-dsp), so its earlier E-PL3 work can no longer be checked.

## Container (2026-12-02)

| # | Kind | Addr | Length |
|---|---|---|---|
| 0 | 0x100 main code | 0x402C0000 | 14,155,712 |
| 1 | 0x101 languages | 0x42700000 | 23,068,608 |
| 2 | 0x106 ARTFIL | 0x43D00000 | 2,490,304 |
| 3 | 0x104 FRAME | 0x43F60000 | 6,815,680 |
| tail | `OM` stabiliser controller | | 65,600 |

Round trip through `tools/oe.py` is byte-identical. Updater pattern table lists only `?085????BIN` names.

## Disable IBIS: both edits found (static analysis, not flashed)

| Edit | Block-0 offset | Stock → new | Evidence |
|---|---|---|---|
| 1, stabiliser type | `0x10ADEE` | `01` → `00` | Only setter with the E-PM2 fingerprint: called once, its getter called 8 times (5 in the BC module, 2 in the updater, 1 far off), same as E-PM2 |
| 2, request 30 | `0x137BB9` | `C9 16` → `CB CB` | Same instruction run as E-PM2 0x11CCBE: damage-byte load, `cmp 2`, `bne`, then reply 0x8202 |

## Check 1: the built file (2026-12-03)

`tools/make.py builds/e-p3-no-ibis.json` → `build/e-p3-no-ibis/card/DCOLYMP/E0859999.BIN`, sha256 `5791cff00e68c693dde3241930b5296aa20aed8e480bccf56920ad6067902e61`.

**Spec removed 2026-12-04**: `builds/e-p3-no-ibis.json` is no longer in the repository; `e-p3-no-ibis-v17` carries its ops unchanged (git history has the file).
6 raw bytes differ from stock (3 edit bytes + 3 of block 0's checksum word); model `0850`, size, headers, trailers,
blocks 1–3 and the tail equal stock; every checksum valid. EPM2Mod's own container code (`epm2mod.container`) with the
same edits gives the same bytes; with EPM2Mod's `no-ibis.json` on E-PM2 stock it gives the same bytes as our tool.

## Check 2: disassembly against the E-PM2 (2026-12-03)

Block 0 runtime base **0x6E601420** (E-PM2 0x7E421020): the base under which 32-bit words hit string starts
(35,224 hits; next best 1,885; the same vote gives E-PM2's known base). `tools/compare_dis.py`, GNU objdump
`mn10300-elf`, `-m am33-2`, addresses masked:

| Site | E-PM2 | E-P3 | Result |
|---|---|---|---|
| Setter + getter | 0x7E506FE2 | 0x6E70C20D | identical (`mov 1,d0; movhu d0,(var); retf` / `movhu (var),d0; retf`) |
| Start-up call to the setter (Usr0) | 0x7E503FA0 | 0x6E709194 | identical; only call, boot marks `0_d`/`1_d` differ |
| Getter callers 1–3, 5, 8 (stabiliser module) | | | identical, incl. `cmp 1`/`cmp 0` and error codes 33297/33298 |
| Getter caller 4 (`return type == 1`) | | | identical to its `ret` |
| Updater caller 6 → type ≠ 1 | 0x7E543CA9 | 0x6E73F6AC | same branch; prints `[firmup]NON_STAB` (the string's only reference in each) and continues; print call frame differs |
| Updater caller 7 → type ≠ 1 | 0x7E5443DC | 0x6E73FCF5 | same branch; prints `[firmup]...BURE_FUZAI` (stabiliser absent), then `TYPE_FIRMUP_WRITE_LANG`: it skips the stabiliser's firmware and goes on |
| Request 30 | 0x7E53DCD3 | 0x6E738FCE | identical decision: damage byte, `cmp 2`, `bne` (edit 2), reply 33282 = 0x8202. After the branch, the command (37) is stored `movhu` on E-PM2, `movbu` on E-P3: on the path edit 2 skips |

Conclusion: both edits mean on the E-P3 what they mean on the E-PM2, and the updater has the same "no stabiliser"
branch, so a no-ibis body should still accept a card update. Static reading only: check 3 runs it.

## Check 3: the firmware run in om-emu's boot lab (2026-12-03)

`emulator/`: om-emu's E-PM2 boot lab (`third_party/om-emu`, branch e101, commit 291b4ab, unchanged) driven on the
E-P3's firmware from its reset vector. `python3 -I emulator/check_e085.py` runs every check below (3 min).

**The port.** `emulator/gen_e085.py` makes `emulator/e085/*.mjs` from om-emu's `e101*.mjs`, every address
translated: 77 of 88 by om-emu's own cross-build matcher (`emulator/xlate.mjs`: 2,357,710 instruction pairs), 4 by
hand with evidence (`MANUAL` in the generator). Off, with no E085 address: the three DMA stand-ins (the E-P3's
start-up DMA code differs and runs natively), S-DIV0 (not reached), the quick-start decline (the E-P3 has no
OK-pin read there). Found on the E-P3 alone:

| What | E-P3 | How |
|---|---|---|
| Block 0 runtime base | 0x6E601420 | check 2 |
| CPU 0 / CPU 1 vector page | 0x6E610000 / 0x6E620000 | om-emu `facts.mjs vectorPage` (gives E-PM2's 0x7E430000 too) / page of CPU 1's IRQ 124 handler 0x6E6278BA |
| MMIO blocks the E-PM2 does not use | 0x98A00000, 0x99100000, 0x9A800000, 0x9AC00000 | each found by a refused access (`emulator/find-blocks.sh`), plain storage |
| Key inputs | GIO pins 0x2, 0x3, read every 10 ms | 0x3 held at power-on → `[usr]firmup`: **pin 0x3 is OK**; 0x2 another key |
| End of start-up | `Usr1_3`, `:-)` | E-PM2: `Usr4`, `:-)` |

**Results** (stock = `OLY_E_085_1600_0000_0000.BIN`, patched = the check-1 file):

| # | Run | Result |
|---|---|---|
| 1 | Boot, stock | PASS: both kernels, `Usr1`…`Usr1_3`, `:-)`, 410 application events, no fault, no refused access. The stabiliser stand-in answers like a dead unit: `[damage info] … 823c` (E-PM2: `8228`), i.e. a body like the owner's |
| 1 | Boot, patched | PASS, same |
| 2 | Patched vs stock | differs only in: the `823c` damage lines gone, stabiliser controller transactions 7 → 0, one settings save fewer. The same set EPM2Mod declares for its E-PM2 no-ibis (`8228` gone, 9 → 0, one save fewer) |
| 3 | **Way back**: patched installed, OK held, stock file on the card | `Binary file Hakken` → all sections unpacked → `BURE_FUZAI` (stabiliser step skipped) → FRAME, ARTFIL, OSD, USR written → `TYPE_FIRMUP_WRITE_OK`, `Seikou`, `Owariyade`. **The flash then holds every block of the stock file, byte for byte** |
| 4 | Control: the same flash against the patched file | 3 bytes differ, all in block 0: the comparison can fail |
| 5 | Stock installed, patched file on the card | found, checksums pass, all 5 sections unpacked as with the stock file, up to `TYPE_FIRMUP_WRITE_BURE` |
| 6 | Patched installed, the patched file with 1 byte flipped | `usr_checksum_error` → `Shippai` (failed); no firmware block written |

**What the emulator cannot show.** (a) Installing the patch from stock firmware past `TYPE_FIRMUP_WRITE_BURE`: the
stock updater first reprograms the stabiliser's controller (BC FUP), and no stabiliser controller is modelled
(error 8306, retried; E-PM2 stops at the same step). It writes no firmware block before that step, so a failure
there leaves the old firmware. EPM2Mod's owner installed no-ibis this way on an E-PM2 with a broken stabiliser.
(b) Whether the noise and blinking icon go: hardware. (c) Live view, shooting, the mechanism: not modelled.

## Film: Cross Process I as Portra 400 (2026-12-03)

Build `builds/e-p3-film-portra-xp.json` (stills; separate from `e-p3-no-ibis`, which it does not contain): the E-P3
version of EPM2Mod's `film-portra-xp`, the first film build camera-tested on the E-PM2 (its NOTES §14.4, §15, §17.1:
RAW Data Edit and live shots behave as modelled; against the Portra target on real colours ΔE 6.8 → 5.2). Data only.

**Where the slot's data is.** Each colour stage of the E-P3 was found from its own code (`emulator/xdata.py` placed the
stage functions; their table loads read straight from the disassembly). The E-P3 selects by art code like the E-PM2
but often with compare chains or hashes where the E-PM2 has jump tables:

| Stage | E-PM2 | E-P3 selector | Cross Process I (codes 85/87) on the E-P3 |
|---|---|---|---|
| Base gamma (tone) | hash 0x7E78C154 | compare chain at 0x6E7632A4 (71, 80, 72, 81, 85, 87, 102, 103) | records R 0x6E967814, G 0x6E967834, B 0x6E967854 (E-PM2 0x7E78B41C/3C/5C), 8 tables each, every table referenced only by its record |
| Look curve | jump table 0x7E78C8E4 (code − 8) | jump table 0x6E967F6C (code − 8), 9..146 | stub 0x6E76574D → 0x6E949864; stock bytes equal E-PM2 0x7E75F2F0; one reference |
| Saturation | jump table 0x7E78C514 (code − 69) | 32-slot hash 0x6E967DEC (key code − 68) | stub 0x6E764F5B → pair 0x6E950D48 = 281/281 (E-PM2 0x7E7696B4); second reader 0x6E757E14 copies the whole table, as E-PM2 0x7E55D737 |
| Six-axis | jump table 0x7E78C254 | jump table 0x6E967BEC, 9..146 | not changed by this build |
| 12-region | hash 0x7E78C6E4 | hash 0x6E967EEC | not changed by this build |

**How the tables were made** (`tools/port_film_xp.py`). On the E-PM2 each of the 24 film tables is one per-channel
curve G_c applied to the same column of the default record (checked: 506 default values per channel, no two film
values more than 1 apart). Half the E-P3's default tables equal the E-PM2's; the other half are different curves from
the same library (the E-P3's default column-1 curve is the E-PM2's column-5 curve). So each E-P3 film table = G_c
(read back from EPM2Mod's build) applied to the E-P3's own default table of that column, linear between known values:
where the defaults are equal the bytes equal EPM2Mod's exactly (`test_tools.py` checks it). Look curve and saturation
(281 → 245): EPM2Mod's bytes. 26 ops, 7,885 bytes, block 0 only.

| Check | Result |
|---|---|
| 1, the file (`tools/make.py`) | sha256 `8bc635d810864231013eba03b31c563d79b112684a527d6d3fa1c51a9542d1f6`; differs from stock only in the 26 ranges and block 0's checksum; 24 curves monotone, 0..1023 |
| 2, the route | above: each target reached only through codes 85/87 (or, for the saturation pair, a whole-table copy present on the E-PM2 too) |
| 3, emulator (`emulator/check_e085.py BIN`) | 10/10. Boot report equal to stock's (same 7 stabiliser transactions). Way back (film installed, stock on the card): stops at `TYPE_FIRMUP_WRITE_BURE` (8306) with the same updater lines as stock installed, before any block is written: the emulator cannot model the stabiliser controller step any build that keeps the stabiliser runs. Accepted by the stock updater; a damaged copy is refused with the firmware untouched. no-ibis rerun with the generalised script: 10/10 |

**What this cannot show without the camera.** Whether the look lands where it does on the E-PM2: the E-P3's sensor and
default curves differ, and the fit was made on E-PM2 shots. Expect "Portra-like" (lower contrast, lifted blacks, less
saturated reds), not a match. The build keeps the stabiliser (it is the stock E-P3 plus a look): on the owner's body
the stabiliser fault shows as on stock firmware. Side effects as on the E-PM2: the menu still says Cross Process;
art filters make RAW-only shots RAW+JPEG and lock sRGB. (Corrected 2026-12-04: the E-P3 has one Cross Process, codes
85/87, no II; the I/II naming is the E-PM2's. So the whole filter becomes the Portra look.)
The E-P3 has 10 art filters (camera-checked), so each further film look would take the place of one of them.

**Spec removed 2026-12-04**: `builds/e-p3-film-portra-xp.json` is replaced by `e-p3-no-ibis-portra-v18` (below), which
carries these 26 ops unchanged.

**Film test** (in v18): flash the build as for no-ibis. Mode dial ART → Portra 400 (was Cross Process). Shoot the same scene in Natural and in Cross Process I, and RAW
Data Edit one ORF both ways. Expected: the filter is no longer green/yellow cross-processed but a soft, neutral,
lower-contrast colour image. Going back: flash stock or `e-p3-no-ibis-v17`.

## Build `e-p3-no-ibis-v17` (2026-12-04): the one to flash

`builds/e-p3-no-ibis-v17.json`: the two ops of `e-p3-no-ibis`, unchanged, plus a BODY 1.7 marker on the FIRMWARE
screen. Pinned to the camera-tested sha256 `f704fd5e9f262d8bc9a305f8e71205030f99892a11fefd77b02da8ecb5dfe464`.

**The marker.** The E-P1 marker (a digit load in `app_dataosd_program_version_indicator`) has no counterpart here: the
E-P3 draws the screen as the E-PM2 does (EPM2Mod `experiments/2026-11-19-build-label/NOTES.md`). Panel 99 is the same
code at a different base (V, disassembly): per line, `mov <format>,d0; mov d0,(4,sp); jmp 0x6F0584B4`, and there
`swprintf(obj+928, fmt, v>>12 & 15, v>>8 & 15)`. The four lines share L"%X.%X" at 0x6F188808 (references at
0x6F058326 Body, 0x6F0583A6, 0x6F05842A, 0x6F0584AE). Two data edits, no code:

| Offset | Address | Stock → new | What |
|---|---|---|---|
| `0x8FEDA0` | 0x6EF001C0 | `$Id: ntos.` → L"%X.7" (10 bytes) | An RCS stamp, `$Id: ntos.cpp 1.83 2006/02/20 ...`: no 4-byte word in any block, at any alignment, points within 16 bytes of it (V, scan). E-PM2 counterpart 0x7EC91BBC is in segment 2, loaded by Usr1 before the GUI |
| `0xA56F06` | 0x6F058326 | `0x6F188808` → `0x6EF001C0` | The Body line's format pointer only; Lens, Flash and Acc keep L"%X.%X". E-PM2: 0x7ED78BD6, the pointer EPM2Mod's build label changes |

"1.7" is as long as "1.6", so the 4-character value buffer is enough (EPM2Mod had to widen it for its longer label).
The second argument is no longer printed. The version number itself (container header, prm 0xC082, Exif "Version
1.6") is unchanged. Not used: the Bluetooth debug text EPM2Mod overwrites on the E-PM2 (0x6EE26FCC here): on the E-P3
four words point into it (block 0, 0x6EE26F99..0x6EE26FFF).

| Check | Result |
|---|---|
| 1, the file | 17 decoded bytes in block 0, nothing else; differs from `e-p3-no-ibis` in the 14 marker bytes only; `make.verify` passes |
| 2, disassembly | 0x6F058324 `mov 0x6EF001C0,d0`; the text decodes as L"%X.7" |
| 3, emulator | 10/10 (`check_e085.py`), the same results as `e-p3-no-ibis`: 7 → 0 stabiliser transactions, way back writes the stock file. The emulator does not open the FIRMWARE screen: the marker was checked on the camera |

## Build `e-p3-no-ibis-portra-v18` (2026-12-04): no-IBIS + Portra, replaces `e-p3-film-portra-xp`

`builds/e-p3-no-ibis-portra-v18.json`, written by `tools/port_film_xp.py`: the four ops of the camera-tested
`e-p3-no-ibis-v17` (Disable IBIS, the BODY marker) with the marker text L"%X.7" → L"%X.8", then the 26 film ops of the
section above, unchanged, then 20 menu-name ops in block 1. `builds/e-p3-film-portra-xp.json` (film only) is removed;
git history has it. sha256 `8a89e5b232f7de0e714e52399157a92bfe99ffb2140efa63a2056177158dc229`, not pinned until
camera-tested.

**Menu name.** Block 1 (kind 0x101, the menu texts, 34 languages, UTF-16) holds "Cross Process" as a whole text 20
times: alone and after its icon code ("@A047@Cross Process"), in the 10 languages that use the English name (Danish,
Greek, English, Slovenian, Italian, Norwegian, Polish, Romanian, Swedish, Turkish; V, scan). Each becomes "Portra 400",
the icon code kept, padded with NULs to the old length: shorter, so in place, no pointer moves, as EPM2Mod's camera-tested
'Pop Art' -> 'Portra' (`seven-labels.json`) and its '@A040@Portra' names. The other 24 languages keep their own
translation. The E-P3 has one Cross Process (no II, camera-checked 2026-12-04), so the name and the look cover the whole
filter. `port_film_xp.py` refuses unless it finds exactly 20.

| Check | Result |
|---|---|
| 1, the file | 7,902 decoded bytes in block 0 = the film build's 7,885 + v17's 17 (no overlap), and 260 in block 1 (the 20 names; each following text unchanged), nothing else; the film bytes equal those of the old film build (sha256 `8bc635d8…`); against v17 the only non-film difference is the marker digit '7' → '8' (0x6EF001C6) |
| 2, disassembly | as v17 and the film section; the marker text decodes as L"%X.8" |
| 3, emulator | 10/10 (`check_e085.py`, now per block): boot differs from stock only in the stabiliser fault lines, 7 → 0 stabiliser transactions, the way back writes the stock file (both changed blocks), control 7,902 + 260 bytes, damaged file refused. The emulator does not draw menus: the name is checked on the camera |
| Tests | `port_film_xp.py` refuses a v17 spec without exactly one marker op writing L"%X.7" |

**Camera test.** From v17 (or stock): flash `build/e-p3-no-ibis-portra-v18/card/DCOLYMP/E0859999.BIN` as before.
FIRMWARE shows BODY 1.8; the IS icon stays steady; ART menu: Portra 400 where Cross Process was; then the film test above (Natural vs Cross Process I, and RAW Data
Edit of one ORF both ways).

## Build `e-p3-no-ibis-portra-v19` (2026-12-04): v18 + the Image Stabilizer row grayed

`builds/e-p3-no-ibis-portra-v19.json`, written by `tools/port_film_xp.py` with v18: v18's ops, the marker text L"%X.9"
(BODY 1.9), and one byte of menu data. sha256 `770c8ac44c19f8e418531aa3a9a38415924e4b3d0c8228ff3541c8f78a53ec2a`.

**How the E-P3 grays a menu row** (as the E-PM2, EPM2Mod `experiments/2026-11-27-no-ibis/NOTES.md` "no-ibis-2"): each
setting has a record (12 bytes at 0x6EE88DF0, 410 records: u16 setting, +4 its check list, +8 the list length); the
menus run the checks of the list through the function table 0x6EE882A4 (readers 0x6EC0ADA7, 0x6EC0AE41, 0x6EC0B326,
0x6EC0C3E8); a check that returns not 0 grays the row (V, disassembly; the E-PM2's records 0x7EC1D098 and table
0x7EC1C368).

| Fact | Where | Label |
|---|---|---|
| "Image Stabilizer" is text id 147 in English, as on the E-PM2 | block 1, English pointer array (1,341 ids, blob at block-1 offset 0x58F3E0, runtime base 0xAFF7D000) | V |
| Shooting Menu 2's row: `{0, label 147, help 399, kind 2, param 425}` in the top menu table, between Drive (label 340, param 2073) and Bracketing (76) | 0x6F1E01EE | V |
| Setting 425's list is [2, 79] at 0x6EE886BD, its own: no other record points into it (scan of all blocks) | records | V |
| Check 79 = the E-PM2's check 84 (the same code, call targets aside) | 0x6EC0BE06 | V |
| Check 98 = `mov 1,d0; retf [],0`, already in setting 2217's list (the E-PM2 has the same function as its check 103) | 0x6EC0C2C7 | V |

So the E-P3 needs no table change (EPM2Mod repointed an unused table entry on the E-PM2): `0x88729E` (0x6EE886BE)
`4f` → `62`, the list becomes [2, 98]. The E-P3 has one stabilizer setting in the menus (the English texts have no
Still-I.S./Movie-I.S.); whether Live Control's IS item follows the same setting is for the camera test (U).

| Check | Result |
|---|---|
| 1, the file | v18's bytes + 2: the list byte and the marker digit (0x6EF001C6); `make.verify` passes |
| 3, emulator | 10/10: 7,903 bytes in block 0 and 260 in block 1, the way back writes the stock file. The emulator does not draw menus |
| Tests | `v19()` refuses a v18 without exactly one L"%X.8" marker op |

**Camera test.** FIRMWARE: BODY 1.9. MENU → Shooting Menu 2: Image Stabilizer gray, the cursor skips it. Live Control
(OK in shooting): note whether the IS item is gray or still changes.

## Build `e-p3-no-ibis-films-v110` (2026-12-04): v19 + Tri-X in Light Tone, Velvia in Pale & Light Color

`builds/e-p3-no-ibis-films-v110.json`, written by `tools/port_film_xp.py` with v18 and v19 (`slot_ops`, `v110`): v19's
ops, the label L"%X.10" (BODY 1.10), and two art filters turned into films. sha256
`5828f18a6067a5396cdf3d429652b3293dd572f880d0d413cb469b58dbffe820`.

**Correction from the E085 emulator (26 December 2026).** The original notes and the 1.10 builder placed both
Y curves one slot too far along. The firmware's selector at `0x6E76564C` returns the addresses below, for both
still and live codes. The archived 1.10 image leaves Pale & Light's Y curve stock, replaces Light Tone's as
intended and also replaces **Pin Hole's** (`73/82`, `0x6E949264`). Both intended replacements have identical
bytes. The RGB tables, saturation and six-axis dispatches are separate and pass their checks. The effect on
photos is untested. See the [strict film check](../../docs/specs/issue-180-e-p3-interactive-emulator.md#film-tables).

**The slots** (V, disassembly and emulator replay):

| Stage | Pale & Light Color (codes 71/80) | Light Tone (72/81) | Reader, lookup |
|---|---|---|---|
| Tone | record 0x6E9677D4: **one** record for all three channels (Cross Process has three) | record 0x6E9677F4, one record | compare chain 0x6E7632A4; each of the 16 tables referenced only by its record |
| Look curve | 0x6E948E64 | 0x6E949064 | jump table 0x6E967F6C (code − 8), stubs 0x6E7656FF / 0x6E765708; one reference each |
| Saturation | pair 0x6E950D38 = 256 | pair 0x6E950D3C = 281 | 32-slot hash 0x6E967DEC, key code − 68; stubs 0x6E764F38 / 0x6E764F41, only these codes |
| Six-axis | own entry, stub 0x6E764AC2 (sat 0, 25, 0, 15, −5, 5; hue 0, 2, 0, 0, 2, −2) | own entry, stub 0x6E764AD1 | 64-slot hash 0x6E967BEC, key code − 8 (reader 0x6E764882); empty → 0x6E764C4B, Natural's |
| 12-region | default | default | 16-slot hash 0x6E967EEC, key code − 20 |

Cross Process (85/87) also has its own six-axis entry (stub 0x6E764AFE), which v18 left as it is, as EPM2Mod's
film-portra-xp did on the E-PM2 (V).

**The films.** EPM2Mod's fits (`data/films/fits/*.npz`) hold three 1,024-point curves G (default value → film value),
the curve each tone table is made from: G applied to EPM2Mod's camera-tested Portra tables gives back G within 3–5
levels on average (V). A single-record slot takes one curve, the mean of the three:

| Slot | Film, fit | Curves | Saturation | Left out |
|---|---|---|---|---|
| Light Tone → **Tri-X** | Kodak Tri-X Reversal 7266, `trix.npz` (model2-bw-colour) | identical (spread 0) | **0**: black and white, as EPM2Mod's camera-tested Double-X colour look | the art matrix (only the grey mix) |
| Pale & Light Color → **Velvia** | Fujifilm Velvia 100, `velvia100-n2.npz` | mean spread 2.5, max 5.8 of 1,023 | 295 | the art matrix and six-axis S/H: expect Velvia's contrast and saturation, less of its colour |

Per slot (`slot_ops`): the 8 tables := G(the default record's table of the column), clamped to 0..1023 and refused if
not rising; the look curve := film-portra-xp's identity curve; the saturation pair := the gain; the two six-axis
entries (71: slots 0x6E967DE4, 0x6E967C2C; 72: 0x6E967BEC, 0x6E967C34) → 0x6E764C4B, checked against their stock
key and stub first; the English menu name ("Light Tone", "@A043@Light Tone" → "Tri-X"; "Pale&Light Color",
"@A042@Pale&Light Color" → "Velvia"), the only language that uses these names verbatim.

**BODY 1.10.** "1.10" needs 5 UTF-16 characters with the end mark; the value buffer is the last 8 bytes of a 936-byte
object. `0xA0138C` (0x6F0027AC) `mov 936,d0` → `mov 1024,d0`, before the call of the screen's constructor 0x6F05802F,
as EPM2Mod's build-label (E-PM2 0x7ED1936E, camera-tested); the label text becomes L"%X.10" (12 bytes of the RCS stamp).

| Check | Result |
|---|---|
| 1, the file | v19 + 5,258 bytes in block 0 (16 tables, one look curve, 2 saturation pairs, 4 six-axis entries, label, object size) and 50 in block 1 (names); read back: Tri-X saturation (0, 0), Velvia (295, 295), all four six-axis entries 0x6E764C4B, no "Light Tone" or "Pale&Light Color" left |
| 3, emulator | 10/10: boot differs from stock only in the stabiliser fault lines, 7 → 0 stabiliser transactions, the way back writes the stock file (13,159 bytes in block 0 and 310 in block 1 changed), damaged file refused. The emulator does not take photos or draw menus |
| Tests | `fit` (stdlib .npy reader), `slot_ops` (tables, clamping, refusals), `v110` (label, object op, refusal), and the generated spec byte for byte |

**Camera test.** FIRMWARE: BODY 1.10 (the box is wide enough for 4 characters: U until seen). ART menu: Tri-X where
Light Tone was, Velvia where Pale & Light Color was. Shoot one scene in Natural, Tri-X and Velvia: Tri-X black and
white with a reversal-film shoulder, Velvia more saturated and contrasty than Natural.

## Next

1. Done 2026-12-04 (test log). Flash the **unmodified** stock file first (`firmware/OLY_E_085_1600_0000_0000.BIN` as `DCOLYMP/E0859999.BIN`,
   alone in the folder; hold OK at power-on): confirms the card updater and the lamp sequence on this body.
2. Done 2026-12-04 as `e-p3-no-ibis-v17` (test log). Flash `build/e-p3-no-ibis/card/DCOLYMP/E0859999.BIN` (sha256 `5791cff0…902e61`), then EPM2Mod's camera test
   (`third_party/EPM2Mod/experiments/2026-11-27-no-ibis/NOTES.md`, "Camera test").
3. Camera test of `e-p3-no-ibis-portra-v18` (its section above).
4. Done as `e-p3-no-ibis-portra-v19` (one byte on the E-P3); camera test pending.

## Test log

| Date | Build | Result |
|---|---|---|
| 2026-12-04 | stock `OLY_E_085_1600_0000_0000.BIN` | Camera on BODY 1.2, broken stabiliser (red IS icon blinking), no lens, full battery. 128 GB exFAT card, file alone in `DCOLYMP`, OK held at power-on: the update ran to the end; FIRMWARE shows BODY 1.6. So the 1.2 card updater takes the 1.6 file, from exFAT |
| 2026-12-04 | `e-p3-no-ibis-v17`, sha256 `f704fd5e…5dfe464`, checked on the card (read uncached) before flashing | From stock 1.6, same card and steps: the update ran to the end. FIRMWARE: BODY 1.7. The red IS icon no longer blinks. Photos sharp. No sound at start-up any more (I: the stabiliser unit is no longer started). **Pass.** Not yet done: going back to stock |
| 2026-12-04 | `e-p3-no-ibis-portra-v18`, sha256 `8a89e5b2…158dc229`, checked on the card (read uncached) before flashing | From v17, same card and steps: the update ran to the end (the first flash of a block-1 change on this body). FIRMWARE: BODY 1.8. The red IS icon no longer blinks. The ART menu shows Portra 400 where Cross Process was. Still to record: the look (Natural vs Portra 400, RAW Data Edit), going back to stock |
| 2026-12-28 | `e-p3-v27-loadprobe`, SHA-256 `16cdbe38…6f4b60c`, checked on the card (read uncached) | **Pass.** The owner confirmed BODY 1.P and live view after a power cycle. The formatter read the marker at `0x6EA7F000`. This build added no executable code. |
| 2026-12-28 | `e-p3-v27-ibis`, SHA-256 `9c3bf1b4…2ff03ca`, checked on the card (read uncached) | **Pass for the IS OFF trial.** The owner reported “1.I is good”. No physical I.S. 1–3 result. |
| 2026-12-28 | `e-p3-v27-vignette`, SHA-256 `56f4469a…e2af`, checked on the card (read uncached) | **Partial.** Startup and aspect behaviour passed. The Live Control font differs from stock on the bottom strip and right-hand badge. |
