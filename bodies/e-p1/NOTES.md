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

## Disable IBIS: half found

| Edit | Block-0 offset | Stock → new | Status |
|---|---|---|---|
| 1, stabiliser type | `0x2B8FE` | `01` → `00` | Found: same fingerprint as E-PM2 |
| 2, request 30 | — | — | As on the E-P2: no sync-request dispatcher (pattern search, 2026-12-04); see the E-P2 notes |

Getter callers: `0x54A02`–`0x5B21B` (BC module), `0x4C051A`. Damage report 0x6F1E1F9F-area, same as the E-P2's (one reference per `[damage info]` string). Same open question as the E-P2.

## Next

Do the E-P2 first; repeat here with its result.

## Test log

| Date | Build | Result |
|---|---|---|
