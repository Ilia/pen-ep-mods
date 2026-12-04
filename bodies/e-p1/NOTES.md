# E-P1 (E068, fw 1.4, TruePic V)

Stock: `OLY_E_068_1402_0000_0000.BIN`, 24,182,848 bytes, sha256 `5d132d84…cbe654`. Model bytes `06 80`.
Closest relative: E-P2 (E070). Work on the E-P2 should mostly transfer.

## Container (2026-12-02)

| # | Kind | Addr | Length |
|---|---|---|---|
| 0 | 0x100 main code | 0x40060000 | 5,373,888 |
| 1 | 0x101 languages | 0x40700000 | 14,680,000 |
| 2 | 0x106 ARTFIL | 0x41500000 | 2,490,304 |
| 3 | 0x102 (unknown) | 0x40580000 | 1,572,800 |
| tail | `OM` stabiliser controller | | 65,600 |

Round trip through `tools/oe.py` is byte-identical.

## Disable IBIS: edit 1 only (2026-12-04)

Same as the E-P2 (its notes give the evidence); the E-P1's addresses (block-0 runtime base 0x6F191420):

| What | E-P1 | E-P2 |
|---|---|---|
| Edit 1, setter | 0x6F1BCD1D, block-0 `0x2B8FE` `01` → `00`, called once at 0x6F1BACD9 | 0x6F1BD178, `0x3BD59` |
| Getter, 8 callers | 0x6F1BCD28: `0x6F1E5E22`…`0x6F1E63BA` (BC), `0x6F1EC133`, `0x6F1EC63B` (updater), `0x6F65193A` | 0x6F1BD183 |
| Updater, type ≠ 1 | → `[firmup]:NON_STAB` (0x6F1EC182), `[firmup]:BURE_FUZAI` (0x6F1EC681) | same, without the colon |
| BC sync-request entry | 0x6F1E5AF8: codes 2, 7, 10, 20 only, no request 30 | 0x6F1E6B79 |
| Damage report | one reference per `[damage info]` string | same |
| Card file | updater accepts `E068????BIN` → `DCOLYMP/E0689999.BIN` | `E0709999.BIN` |

## Independent camera test: MrJoshMurray/ep1-no-ibis-mod (checked 2026-12-04)

[ep1-no-ibis-mod](https://github.com/MrJoshMurray/ep1-no-ibis-mod) (MIT, commit e495778, 2026-12-02; container
code from EPM2Mod) builds an E-P1 1.4 file with two edits:

| Edit | Block-0 offset | Stock → new | Ours? |
|---|---|---|---|
| Stabiliser type setter | `0x2B8FE` | `01` → `00` | **the same byte as `e-p1-no-ibis`** |
| Firmware screen shows BODY 1.5 | `0x1DC652` (0x6F36DA72) | `f8b825` → `2c3500` | not in ours. The version text is built digit by digit; `movbu (37,sp),d0` (the minor digit) becomes `mov 0x35,d0` ('5'). Display only |

`tools/make.py` with those two ops gives their pinned, camera-tested file byte for byte: sha256
`285a498496943da9da52ca28312931e65fb08af7d6474d667c680a61c5a44626` (V). Their code was read, not run.

Their result (one E-P1 with a broken stabiliser, their report): the card update ran with OK held at power-on (the lamp
steady a few minutes, then blinking about twice a second); FIRMWARE showed BODY 1.5; at start-up "IS OFF" showed
briefly, then the red icon no longer blinked. Not tested by them: shooting, the stabiliser menu, going back to stock.

So on the E-P1: the stabiliser edit of `e-p1-no-ibis` has been flashed and booted on a camera (in a file that also
carries the marker), and the TruePic V card updater accepts a modified, checksum-repaired file.

## Build `e-p1-no-ibis-v15` (2026-12-04): the one to flash

`builds/e-p1-no-ibis-v15.json`: the two edits above, pinned to the camera-tested sha256 `285a4984…a5c44626`.
`tools/make.py` refuses to produce anything else from it. The marker edit is in
`app_dataosd_program_version_indicator` (the OSD version text, body branch; the function's own strings say so), so it
changes the screen only (V, disassembly). `check_no_ibis_v.py` covers the stabiliser edit, as for `e-p1-no-ibis`.

**Camera test.** 1. Full battery; `build/e-p1-no-ibis-v15/card/DCOLYMP/E0689999.BIN` alone in `DCOLYMP`; hold OK,
switch on, release; wait for the lamp to blink (a few minutes); off and on. 2. FIRMWARE shows BODY 1.5; no blinking
red IS icon; photos of a flat target at 1/60 and 1/250, edges sharp; off and on twice. 3. **Way back** (untested
anywhere): the stock file as `DCOLYMP/E0689999.BIN`, same steps; FIRMWARE must show BODY 1.4. The patched updater
takes the type ≠ 1 branch (`[firmup]:NON_STAB`, skip the stabiliser step), as on the E-P3, where the emulator ran it to
the end. 4. Flash v15 again. Record each result in the test log.

## Build `e-p1-no-ibis` (2026-12-04), superseded by v15 for flashing

**Spec removed 2026-12-04**: `builds/e-p1-no-ibis.json` is no longer in the repository; `e-p1-no-ibis-v15` carries its ops unchanged (git history has the file).

`builds/e-p1-no-ibis.json`: one op, block 0 `0x2B8FE` `01` → `00`.

| Check | Result |
|---|---|
| 1, the file | sha256 `3bc4fb1a4fcc67ae60b90ecdee60f21650b80146d9647c7fddd2df983e761d1c`; 1 decoded byte, 2 file bytes; model `0680`; the rest equal stock. EPM2Mod's container code gives the same file |
| 2, disassembly (`tools/check_no_ibis_v.py`) | PASS, the same facts as the E-P2 |
| 3, emulator | none (no emulator for this generation) |

Not shown, and the camera test: as for the E-P2 (stock first: `firmware/OLY_E_068_1402_0000_0000.BIN` as
`DCOLYMP/E0689999.BIN`; then `build/e-p1-no-ibis/card/DCOLYMP/E0689999.BIN`, sha256 `3bc4fb1a…761d1c`).
Do the E-P2 first if both bodies are to be patched: their code is the same here.

## Test log

| Date | Build | Result |
|---|---|---|
| 2026-12-04 | `e-p1-no-ibis-v15`, sha256 `285a4984…a5c44626`, card file checked on the card before flashing | Camera on stock BODY 1.4, no lens, full battery. Card update with OK held at power-on ran to the end. FIRMWARE: BODY 1.5. The red IS icon no longer blinks. Start-up is faster than before. Photos sharp. The stabilizer menu still lists its settings; they have no effect. **Pass.** Not yet done: going back to stock |
