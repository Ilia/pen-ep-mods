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

## Build `e-p1-no-ibis` (2026-12-04)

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
