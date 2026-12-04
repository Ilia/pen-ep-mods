# Stub builders

The byte builders for the E-P1 focus-peaking stages. Each assembles its stub at its runtime address, checks its own
output (stock bytes 0xFF, hook bytes, read and write bounds) and writes `stub*.bin` / `hook*.bin` into the current
folder. The input is the decoded E-P1 1.4 block 0:

```sh
python3 -I -c "import sys; sys.path.insert(0,'tools'); from oe import unpack; open('/tmp/p1.bin','wb').write(unpack(open('firmware/OLY_E_068_1402_0000_0000.BIN','rb').read())[0][0].code)"
cd "$(mktemp -d)" && python3 -I "<repo>/research_notes/E-P1 focus peaking/stubs/stage4_peaking_y1.py" /tmp/p1.bin
```

| Builder | Build spec | Stub |
|---|---|---|
| `stage2_overlay.py` | `e-p1-no-ibis-overlay-v17` | 0x6F1B1A20, the box |
| `stage3_zebra.py` | `e-p1-no-ibis-zebra-v18` | 0x6F1B1AE0, threshold marks |
| `stage4_peaking.py` | `e-p1-no-ibis-peaking-v19`, `-t80` (T changed in the spec) | 0x6F1B1C00, edge marks, luma read at +0 |
| `stage4_peaking_y1.py` | `e-p1-no-ibis-peaking-y1` | 0x6F1B1C00, edge marks, luma read at +1 (`YOFF = 1`) |
| `stage4_peaking_yy.py` | `e-p1-no-ibis-peaking-yy` | 0x6F1B1C00, edge marks on luma only (right neighbour at +5) |
| `diag_channels.py` | `e-p1-no-ibis-diag-channels` | 0x6F1B1D60, byte position 0–3 of each pair ≥ 160, one per screen quadrant |
