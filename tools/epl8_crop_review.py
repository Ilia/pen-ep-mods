"""Build the E126 immediate photo review trial from the camera-tested display-3 spec."""
from hashlib import sha256
import json
from pathlib import Path
from struct import pack
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from epl8_crops import BASE, DIGEST, STOCK
from make import apply

NAME = 'e-pl8-v27-crops-display-4'
PARENT = Path('builds/e-pl8-v27-crops-display-3.json')
SPEC_HASH = 'c720e842a136b8ce9f94ca64d3b4db37bbd49287a43d8effc88db7268649eeaf'


def candidate(stock, parent):
    if sha256(stock).hexdigest() != DIGEST or sha256(parent).hexdigest() != SPEC_HASH:
        raise ValueError('expected E126 1.1 and the pinned display-3 spec')
    spec = json.loads(parent)
    # Both callers have already checked 0..9 and shifted the ID left twice.
    # Read display-3's live (width,height) halfwords. The second routine
    # reverses d2 and d3. Rejoin before the mode override and native scaling.
    lookup = 'fcdc' + pack('<I', BASE + 0x7243e4).hex() + 'f160'
    spec['ops'].extend([
        dict(block=0, offset='0x73fa75', expect='fcdcac05437ef380f0f4ca342e7002',
             new=lookup + 'f068f86c02ca37', note='RecView display area: width d2, height d3'),
        dict(block=0, offset='0x73fb48', expect='fcdcd405437ef380f0f4ca342f7002',
             new=lookup + 'f06cf86802ca37', note='RecView 4:3 area: width d3, height d2'),
    ])
    image, _ = apply(stock, spec['ops'])
    spec.update(name=NAME, sha256=sha256(image).hexdigest(),
                description='#190, #191, #192, #193: match immediate photo review to live aspect')
    return spec


if __name__ == '__main__':
    trial = candidate((Path('firmware') / STOCK).read_bytes(), PARENT.read_bytes())
    Path(f'builds/{NAME}.json').write_text(json.dumps(trial, indent=2) + '\n')
    print(NAME, trial['sha256'])
