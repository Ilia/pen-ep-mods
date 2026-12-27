"""Extend the E126 aspect badge shown after OK on the Super Control Panel tile."""
from hashlib import sha256
import json
from pathlib import Path
from struct import pack
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from epl8_crops import BASE, DIGEST, STOCK
from make import apply

NAME = 'e-pl8-v27-crops-film-2'
PARENT = Path('builds/e-pl8-v27-crops-film.json')
SPEC_HASH = 'fe9ebf57bcc4426aa7f5668fdbf1a8820031a623028af1276f8158c84dafdb34'


def candidate(stock, parent):
    if sha256(stock).hexdigest() != DIGEST or sha256(parent).hexdigest() != SPEC_HASH:
        raise ValueError('expected E126 1.1 and the pinned stock-Fn film trial')
    spec = json.loads(parent)
    # +9b274f maps a setting value to a one-based image number. Keep both
    # stock arrays in their original order, which differs from shooting.
    mapping, icons = 0xe7e00, 0xe7e90
    rows = b''.join(pack('<4I', slot, index, 0, 0)
                    for index, slot in enumerate((5, 6, 8, 7), 6))
    badges = b''.join(pack('<4I', 65535, 7, 7, i) for i in range(0xf02, 0xf06))
    spec['ops'].extend([
        dict(block=0, offset=hex(mapping), expect='ff'*144,
             parts=[dict(copy='0xcc2670', length=80), dict(hex=rows.hex())]),
        dict(block=0, offset=hex(icons), expect='ff'*162,
             parts=[dict(copy='0xc5ecd8', length=80), dict(hex=(badges + bytes(18)).hex())]),
        dict(block=0, offset='0xcc2ca0', expect='050000009036637e',
             new=pack('<II', 9, BASE+mapping).hex()),
        dict(block=0, offset='0xc5fb79', expect='05', new='09'),
        dict(block=0, offset='0xc5fb7c', expect='f8fc5c7e48fd5c7e',
             new=pack('<II', BASE+icons, BASE+icons+144).hex()),
    ])
    image, _ = apply(stock, spec['ops'])
    spec.update(name=NAME, sha256=sha256(image).hexdigest(),
                description='#190, #191, #192, #193: direct aspect badges on the stock-Fn film trial for #207')
    return spec


if __name__ == '__main__':
    trial = candidate((Path('firmware') / STOCK).read_bytes(), PARENT.read_bytes())
    Path(f'builds/{NAME}.json').write_text(json.dumps(trial, indent=2)+'\n')
    print(NAME, trial['sha256'])
