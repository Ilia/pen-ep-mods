# E-P5 · Twelve firmware film recipes

The standalone BODY 1.W trial uses the camera-tested 1.V processing
route, the five stock ratios and the stock Fn buttons. The SD loader
is a separate trial. The English menu order is LEICA M, PRO-MIST,
ORANGE & TEAL, EVERYTHING, TRI-X 400, CINE 800, PORTRA 400, GOLD 200,
PRO 400H, KODACHROME 64, VELVIA 50, METROPOLIS.

## Expected results before replay

Use the same key sequences and initial flash as stock 1.8. Require
identical complete reports at idle, twelve confirmed choices, cancel,
portrait aspect, restored aspect, both flash-only starts and Pop Art II
with Soft Focus enabled. Compare every field, including unknown rows.
The stock changes from idle are in `settings.test.mjs`: Picture Mode,
variant, rows 262 and 295, current field of row 102 for Diorama and
Image Aspect when changed. Only fast startup restores the third column.
Changing a menu highlight then cancelling must preserve the confirmed state.

In separate Drive runs, selecting a film after either ordinary burst
must select single. Selecting Drive afterwards must skip both bursts
to the 12-second timer. Keep the stock HDR-forced rows. No other
Picture Mode, variant or aspect changes are expected.

Natural must match the stock job trace. Only PRO-MIST should call the
blend stage (218 sharp, 38 soft); other variants and added components
must not change any recipe. Each Y, wheel, chroma, matrix and WB input
must belong to the current preview job or the original exposure,
including across a slot switch. The lab does not render pixels.

## Builds: reproduce and rebuild

| Spec | SHA-256 | State |
|---|---|---|
| `builds/e-p5-v27-neutral-effects.json` | `47b494cab25c412b7139b85d1b9c1b0dd50a87ba7364db00b476c966787f40f1` | 1.V passed on camera for stills |
| `builds/e-p5-v27-bank.json` | not pinned (`028fc830ef1ef4ae34a4cb83868230acc598013ec8a0b9142571f96c63ca56a4`) | First 1.W, emulator only. Reject: the bypass branches at `7e2304dc` and `7e2304e4` target the interior of the matrix patch. |

Run from the repository root with Python 3 and `build/toolchain/bin/mn10300-elf-{as,ld,nm,objcopy}`.
The builder checks both decoded blocks, the two source manifests and the
six CC0 PENluts records. The packer checks the original file, individual
edits and the packed result.

```sh
python3 -I tools/fetch.py e-p5
python3 -I tools/oe.py unpack firmware/OLY_E_108_1800_0000_0000.BIN
python3 -I 'research_notes/E-P5 rendering/build_bank.py'
python3 -I tools/make.py builds/e-p5-v27-bank.json
```
