"""E126 lab control: read and discard ART5 on an existing album."""
from hashlib import sha256
import json
from pathlib import Path
from subprocess import run
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
from epl8_sd import BASE, DIGEST, ENTRY, PREFIX, STOCK, operations
from make import apply
from oe import unpack

NAME = 'e-pl8-v27-crops-sd-probe'
PARENT = Path('builds/e-pl8-v27-crops-film-2.json')
SPEC_HASH = '122a234b6b33e7cc96648c7ff091f951b7472f77bfe4c45c68ef758d67104e3e'


def assemble():
    with TemporaryDirectory() as directory:
        obj, elf, raw = (Path(directory) / name for name in ('probe.o', 'probe.elf', 'code'))
        run([PREFIX+'as', '-o', obj, Path(__file__).with_suffix('.S')], check=True)
        symbols = dict(fw_open=0x510c65, fw_read=0x510df7, fw_close=0x510c6e)
        run([PREFIX+'ld', f'-Ttext={BASE+ENTRY:#x}', '-e', 'entry',
             *(f'--defsym={k}={BASE+v:#x}' for k, v in symbols.items()), '-o', elf, obj], check=True)
        run([PREFIX+'objcopy', '-O', 'binary', '-j', '.text', elf, raw], check=True)
        return raw.read_bytes()


def candidate(stock, parent):
    if sha256(stock).hexdigest() != DIGEST or sha256(parent).hexdigest() != SPEC_HASH:
        raise ValueError('expected E126 1.1 and the pinned badge build')
    spec = json.loads(parent)
    read, _, code, _ = operations(unpack(stock)[0][0].code, assemble())
    spec['ops'].extend([read, code])
    image, _ = apply(stock, spec['ops'])
    spec.update(name=NAME, sha256=sha256(image).hexdigest(),
                description='#196, #207: emulator only, read and discard ART5 on album read open')
    return spec


if __name__ == '__main__':
    trial = candidate((Path('firmware') / STOCK).read_bytes(), PARENT.read_bytes())
    Path(f'builds/{NAME}.json').write_text(json.dumps(trial, indent=2)+'\n')
    print(NAME, trial['sha256'])
