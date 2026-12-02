# E-P3 (E085, fw 1.6, TruePic VI)

Stock: `OLY_E_085_1600_0000_0000.BIN`, 46,596,160 bytes, sha256 `1fb43cbd…2a1e13`. Model bytes `08 50`.
Closest relative: E-PL3 (E086), same release; [fenykl](https://github.com/atx/fenykl) runs on the E-PL3.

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

## Next

1. Flash the **unmodified** stock file first (`firmware/OLY_E_085_1600_0000_0000.BIN` as `DCOLYMP/E0859999.BIN`,
   alone in the folder; hold OK at power-on): confirms the card updater and the lamp sequence on this body.
2. Flash `build/e-p3-no-ibis/card/DCOLYMP/E0859999.BIN` (sha256 `5791cff0…902e61`), then EPM2Mod's camera test
   (`third_party/EPM2Mod/experiments/2026-11-27-no-ibis/NOTES.md`, "Camera test").
3. Optional: the 7-byte menu graying (`no-ibis-menu.json`) needs the menu check tables found.

## Test log

| Date | Build | Result |
|---|---|---|
