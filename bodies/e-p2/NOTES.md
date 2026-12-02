# E-P2 (E070, fw 1.3, TruePic V)

Stock: `OLY_E_070_1302_0000_0000.BIN`, 24,576,064 bytes, sha256 `c2b0adb1…c51df7`. Model bytes `07 00`.
Closest relative: E-P1 (E068), whose code it largely shares.

## Container (2026-12-02)

| # | Kind | Addr | Length |
|---|---|---|---|
| 0 | 0x100 main code | 0x40060000 | 5,373,888 |
| 1 | 0x101 languages | 0x40760000 | 14,680,000 |
| 2 | 0x106 ARTFIL | 0x41560000 | 2,490,304 |
| 3 | 0x102 (unknown; E-PM2 has no 0x102) | 0x40580000 | 1,966,016 |
| tail | `OM` stabiliser controller | | 65,600 |

Round trip through `tools/oe.py` is byte-identical. Only ~4 % of E-PM2 code appears verbatim: a different code base.

## Disable IBIS: half found

| Edit | Block-0 offset | Stock → new | Status |
|---|---|---|---|
| 1, stabiliser type | `0x3BD59` | `01` → `00` | Found: same fingerprint as E-PM2 (setter called once, getter 8 callers) |
| 2, request 30 | — | — | Missing: no `mov 0x8202,d0` anywhere; the stabiliser protocol is older |

Open question: does edit 1 alone stop the unit starting? Needs disassembly of the BC module around the getter
callers (`0x65A83`–`0x6C251`) to find what else talks to the unit at start-up.

## Next

1. Disassemble the BC module (MN103; EPM2Mod builds an MN103 binutils in `third_party/EPM2Mod/tools/toolchain.py`).
2. Flash the unmodified stock file first to confirm card flashing on this body.

## Test log

| Date | Build | Result |
|---|---|---|
