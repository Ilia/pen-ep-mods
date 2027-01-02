"""Build E126 shot-local descriptions for the SD or built-in ORF trial."""
from hashlib import sha256
import json
from pathlib import Path
from struct import pack
from subprocess import run
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
from epl8_sd import BASE, DIGEST, STOCK, LABELS, PREFIX
from make import apply
from oe import unpack

ENTRY = 0x3d600
HOOK = 0x4c4922
PARENT_HASH = 'ce1b8506b8d9c35fcb4b66261565a7c9bc3cc668745fa38fc17f7d91dcb5358c'


def link(orf=False):
    with TemporaryDirectory() as tmp:
        src = Path(__file__)
        glue, obj, elf, raw = [Path(tmp)/s for s in ('glue.o','desc.o','desc.elf','desc.bin')]
        run([PREFIX+'as','-o',glue,src.with_suffix('.S')],check=True)
        run([PREFIX+'gcc','-Os','-ffreestanding','-fno-builtin',*(['-DORF_EFFECT'] if orf else []),'-c',
             src.with_suffix('.c'),'-o',obj],check=True)
        run([PREFIX+'ld','-Ttext='+hex(BASE+ENTRY),'-e','entry',
             '--defsym=resume='+hex(BASE+HOOK+8),'--defsym=_labels='+hex(BASE+LABELS),
             glue,obj,'-o',elf],check=True)
        run([PREFIX+'objcopy','-O','binary','-j','.text','-j','.rodata',elf,raw],check=True)
        return raw.read_bytes()


def operations(main, code):
    if main[HOOK:HOOK+8].hex() != '5c0c5810fad0580a':
        raise ValueError('unexpected EXIF copy site')
    if not code or len(code)>0xa00 or main[ENTRY:ENTRY+len(code)] != b'\xff'*len(code):
        raise ValueError('EXIF code does not fit')
    return [dict(block=0,offset=hex(HOOK),expect='5c0c5810fa',new=pack('<Bi',0xdc,ENTRY-HOOK).hex()),
            dict(block=0,offset=hex(ENTRY),expect_sha256=sha256(b'\xff'*len(code)).hexdigest(),
                 new=code.hex())]


def orf_candidate(stock, parent):
    if sha256(stock).hexdigest() != DIGEST or sha256(parent).hexdigest() != PARENT_HASH:
        raise ValueError('expected E126 1.1 and the pinned built-in EXIF spec')
    spec = json.loads(parent)
    main = unpack(stock)[0][0].code
    if spec['ops'][-2:] != operations(main, link()):
        raise ValueError('original EXIF hook did not reproduce')
    spec['ops'][-2:] = operations(main, link(orf=True))
    image, _ = apply(stock, spec['ops'])
    spec.update(name='e-pl8-v27-crops-exif-2',
                description='#199, #207: recognise the cleared ORF ART pair with a matching built-in effect',
                sha256=sha256(image).hexdigest())
    return spec


if __name__ == '__main__' and sys.argv[1:] == ['--orf']:
    trial = orf_candidate((Path('firmware')/STOCK).read_bytes(),
                          Path('builds/e-pl8-v27-crops-exif.json').read_bytes())
    Path('builds/e-pl8-v27-crops-exif-2.json').write_text(json.dumps(trial,indent=2)+'\n')
    print(trial['sha256'])
elif __name__ == '__main__':
    if sys.argv[1:]:
        raise SystemExit('usage: python3 -I tools/epl8_exif.py [--orf]')
    stock = (Path('firmware')/STOCK).read_bytes()
    spec = json.loads(Path('builds/e-pl8-v27-sd-2.json').read_text())
    if sha256(stock).hexdigest()!=DIGEST or sha256(apply(stock,spec['ops'])[0]).hexdigest()!=spec['sha256']:
        raise ValueError('expected pinned stock and SD build')
    spec['ops'].extend(operations(unpack(stock)[0][0].code,link()))
    spec.update(name='e-pl8-v27-exif-1',description='#199: shot-local ART name in ImageDescription',
                sha256=sha256(apply(stock,spec['ops'])[0]).hexdigest())
    Path('builds/e-pl8-v27-exif-1.json').write_text(json.dumps(spec,indent=2)+'\n')
    print(spec['sha256'])
