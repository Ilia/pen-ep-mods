"""Isolate the two Fn assignments on the camera-tested E126 display-4 base."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from epl8_crops import DIGEST, STOCK
from make import apply

NAME = 'e-pl8-v27-crops-fn'
CROPS = Path('builds/e-pl8-v27-crops-display-4.json')
FN = Path('builds/e-pl8-v27-fn.json')


def candidate(stock, crops, fn):
    # Bind every operation, including the original-byte checks, to the two
    # reviewed specs. A firmware pin alone does not authenticate the op list.
    for data, digest in [
        (stock, DIGEST),
        (crops, '27044acab4c8c90a095a9a9009c780464015fea7240c8767bf2191158ce7f879'),
        (fn, '1a4c51a5523e6eb099c7df148c2a5eaf84586fe40cb6fa9ff2a84bbcf8c5d056'),
    ]:
        if sha256(data).hexdigest() != digest:
            raise ValueError('expected stock E126 1.1 and pinned display-4 and Fn specs')
    spec = json.loads(crops)
    spec['ops'].extend(json.loads(fn)['ops'])
    image, _ = apply(stock, spec['ops'])
    spec.update(name=NAME, sha256=sha256(image).hexdigest(),
                description='#184, #200, #207: display-4 plus Fn Image Aspect and Picture Mode')
    return spec


if __name__ == '__main__':
    trial = candidate((Path('firmware') / STOCK).read_bytes(), CROPS.read_bytes(), FN.read_bytes())
    Path(f'builds/{NAME}.json').write_text(json.dumps(trial, indent=2) + '\n')
    print(NAME, trial['sha256'])
