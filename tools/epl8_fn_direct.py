"""Open the E126 Picture Mode choices directly from the crop + Fn trial."""
from hashlib import sha256
import json
from pathlib import Path
from struct import pack
from subprocess import run
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
from epl8_crops import DIGEST, STOCK
from make import apply

NAME = 'e-pl8-v27-crops-fn-2'
PARENT = Path('builds/e-pl8-v27-crops-fn.json')
SPEC_HASH = 'c846b5d16464318aa4c6aa9dfda79ddfb169f8b2723494439348cc68767be959'
HOOK = 0x9da5e5
PANEL = 0xe9cf00  # after the Fn help strings, before the segment boundary
PICTURE = 0x37cf20


def assemble():
    prefix = 'build/toolchain/bin/mn10300-elf-'
    symbols = dict(queue=0x210b5, availability=0x67be07, transition=0x9da6ed,
                   strip=0x9da601, panels=0x9da5eb)
    with TemporaryDirectory() as directory:
        obj, elf, raw = (Path(directory) / name for name in ('direct.o', 'direct.elf', 'code'))
        run([prefix+'as', '-o', obj, Path(__file__).with_suffix('.S')], check=True)
        run([prefix+'ld', f'-Ttext={PICTURE:#x}', f'--section-start=.panel={PANEL:#x}',
             '-e', 'entry', *(f'--defsym={k}={v:#x}' for k, v in symbols.items()),
             '-o', elf, obj], check=True)
        chunks = []
        for section in ['.text', '.panel']:
            run([prefix+'objcopy', '-O', 'binary', '-j', section, elf, raw], check=True)
            chunks.append(raw.read_bytes())
        return chunks


def candidate(stock, parent):
    if sha256(stock).hexdigest() != DIGEST or sha256(parent).hexdigest() != SPEC_HASH:
        raise ValueError('expected E126 1.1 and the pinned crop + Fn spec')
    spec = json.loads(parent)
    picture, panel = assemble()
    if len(picture) != 0x3b or not 0 < len(panel) <= 0xe0:
        raise ValueError('direct selector exceeds Fn space or moves the shared return')
    fn = next(op for op in spec['ops'] if op['offset'] == '0x37cec0')
    code = bytearray.fromhex(fn['new'])
    code[0x60:0x9b] = picture
    fn['new'] = code.hex()
    spec['ops'].extend([
        dict(block=0, offset=hex(PANEL), expect='ff'*len(panel), new=panel.hex(),
             note='Fn-only direct selector; preserve ordinary OK layout'),
        dict(block=0, offset=hex(HOOK), expect='5814a005c818',
             new=pack('<BiB', 0xdc, PANEL-HOOK, 0xcb).hex(),
             note='EVT_REQ_SCP_SHIFT layout decision'),
    ])
    image, _ = apply(stock, spec['ops'])
    spec.update(name=NAME, sha256=sha256(image).hexdigest(),
                description='#200, #207: direct Fn Picture Mode on camera-tested crops + Fn')
    return spec


if __name__ == '__main__':
    trial = candidate((Path('firmware') / STOCK).read_bytes(), PARENT.read_bytes())
    Path(f'builds/{NAME}.json').write_text(json.dumps(trial, indent=2) + '\n')
    print(NAME, trial['sha256'])
