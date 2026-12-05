# E-P1 look files (`LOOKS/ART1.LUT` … `ART6.LUT`)

Firmware 2.3 (`e-p1-v23`) reads up to six look files from the card at start-up and applies each to the ART slot its
name gives. The same six slots are the film looks in the P/A/S/M Picture Mode list and in Live Control. A slot
without a file, or with an invalid one, keeps its built-in look. Nothing is written to the camera: remove the files
and restart to get the built-in looks back.

| Slot | Built-in look | Processing kept from the slot | Tables a file can set |
|---|---|---|---|
| ART 1 | LEICA M | — | curve, colour wheel, **colour matrix**, vignette |
| ART 2 | PRO-MIST | glow | curve, colour wheel (vignette ignored) |
| ART 3 | ORANGE & TEAL | — | curve, colour wheel, **WB tint**, vignette |
| ART 4 | EVERYTHING | — | curve, colour wheel, vignette |
| ART 5 | TRI-X 400 | grain, always black and white | curve (vignette ignored) |
| ART 6 | CINE 800 | — | curve, colour wheel, **WB tint**, vignette |

Every slot also takes sharpness, saturation, noise filter and a menu name.

## Format (little endian, at most 1024 bytes)

| Offset | Size | Content | Flag (u16 at +6) |
|---|---|---|---|
| 0 | 4 | `LUT1` | |
| 4 | 2 | reserved (0) | |
| 6 | 2 | flags | |
| 8 | 8 | reserved (0) | |
| 16 | 512 | tone curve: 256 × u16, 0–1023, never falling (input luma 0–255 → output) | required |
| 528 | 24 | colour wheel: 6 × s16 saturation then 6 × s16 hue, −128…127, order R Y B G C M | bit 0 |
| 552 | 18 | colour matrix: 9 × s16, Q8 (256 = 1.0), rows of an identity are 256 0 0 / 0 256 0 / 0 0 256 | bit 1 |
| 570 | 4 | white-balance gains R, B: 2 × u16, Q8, 64–1023 | bit 2 |
| 574 | 128 | vignette: 64 × u16 gains, Q10 (1024 = none), centre first, entry 24 ≈ the corner | bit 3 |
| 702 | 3 | sharpness −4…4, saturation −5…4, noise filter −2…1 (s8; −128 = keep the camera setting) | bit 4 |
| 705 | 1 | reserved (0) | |
| 706 | 16 | menu name: 1–15 printable ASCII characters, then NUL | bit 5 |

The file must be long enough for every section its flags announce. Sections left out become neutral (colour wheel 0,
identity matrix, gains 256/256, no vignette, camera settings for sharpness/saturation/noise), so a file always gives
the same look in any slot.

## Making one (Python 3, standard library)

```python
import struct
def look(curve, wheel=None, matrix=None, wb=None, vignette=None, settings=None, name=None):
    flags = (1 if wheel else 0) | (2 if matrix else 0) | (4 if wb else 0) | (8 if vignette else 0) | (16 if settings else 0) | (32 if name else 0)
    b = b'LUT1' + struct.pack('<HH', 0, flags) + bytes(8) + struct.pack('<256H', *curve)
    b += struct.pack('<12h', *(wheel or [0] * 12)) + struct.pack('<9h', *(matrix or [0] * 9)) + struct.pack('<2H', *(wb or [0, 0]))
    b += struct.pack('<64H', *(vignette or [0] * 64)) + struct.pack('<3b', *(settings or [0, 0, 0])) + b'\0'
    n = (name or '').encode('ascii'); return b + n + bytes(16 - len(n))

linear = [round(i * 1023 / 255) for i in range(256)]
open('ART3.LUT', 'wb').write(look(linear, wheel=[-128] * 6 + [0] * 6, settings=[1, -128, -128], name='MONO'))
```

Copy the files to `LOOKS/` at the top of the card (8.3 names, upper case) and restart the camera.

## From EPM2Mod's film fits

`python3 -I tools/epm2mod_luts.py OUT_DIR [ART1=portra-400 ART3=velvia ...]` writes `ART1.LUT`…`ART6.LUT` from the
film fits of [EPM2Mod](https://github.com/cfu288/EPM2Mod) (`git submodule update --init third_party/EPM2Mod`; film ids
from its `data/films/catalogue.json`). Defaults: Portra 400, Portra 160, Velvia, Kodachrome, Tri-X, Vision3 500T.
This is an approximation: each look gets the film's tone curve (the mean of the fit's three curves) and its overall
saturation; the fits' per-colour values and matrix, made for the E-PM2, are left out, so colour casts are weaker than
the film's. Black-and-white films get full desaturation. The fit data is CC BY-SA 4.0 (spektrafilm, via EPM2Mod), and
so are the look files made from it.

