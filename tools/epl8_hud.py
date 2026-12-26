"""Build an E126 shooting HUD trial on top of the EXIF image."""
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

ENTRY = 0x7400
SAMPLE = ENTRY + 0xff4
SWITCHES = ENTRY + 0xff8
PENDING = ENTRY + 0xffc
MODE = 0x9c7c7e
PLANE = 0x2c4ac1


def link(diag=False):
    with TemporaryDirectory() as tmp:
        src = Path(__file__)
        glue, obj, elf, raw = [Path(tmp)/s for s in ('glue.o','hud.o','hud.elf','hud.bin')]
        aflags = ['--defsym',f'sample={BASE+SAMPLE}'] if diag else []
        cflags = ['-DBATTERY_DIAG'] if diag else []
        run([PREFIX+'as',*aflags,'-o',glue,src.with_suffix('.S')],check=True)
        run([PREFIX+'gcc','-Os','-ffreestanding','-fno-builtin','-Isdk/rt',*cflags,'-c',
             src.with_suffix('.c'),'-o',obj],check=True)
        syms = dict(resume_mode=MODE+5,resume_plane=PLANE+6,_labels=LABELS,_pending=PENDING)
        if diag:
            syms.update(resume_start=0x5650d,resume_tick=0x56a13,get_source=0x576b3,
                        _sample=SAMPLE,_switches=SWITCHES)
        run([PREFIX+'ld','-Ttext='+hex(BASE+ENTRY),'-e','entry',
             *(f'--defsym={k}={BASE+v:#x}' for k,v in syms.items()),
             glue,obj,'-o',elf],check=True)
        run([PREFIX+'objcopy','-O','binary','-j','.text','-j','.rodata',elf,raw],check=True)
        return raw.read_bytes()


def operations(main, code):
    if not code or ENTRY+len(code)>SAMPLE or main[ENTRY:PENDING+4]!=b'\xff'*4096:
        raise ValueError('HUD padding not available')
    ops = []
    for site, old, dest in [(MODE,'58149d4204',ENTRY),(PLANE,'fc814c00009c',ENTRY+64)]:
        if main[site:site+len(old)//2].hex()!=old:
            raise ValueError('unexpected HUD hook')
        ops.append(dict(block=0,offset=hex(site),expect=old[:10],new=pack('<Bi',0xdc,dest-site).hex()))
    ops.append(dict(block=0,offset=hex(ENTRY),expect_sha256=sha256(b'\xff'*len(code)).hexdigest(),
                    new=code.hex()))
    ops.append(dict(block=0,offset=hex(PENDING),expect='ffffffff',new='00000000'))
    return ops


if __name__ == '__main__':
    stock = (Path('firmware')/STOCK).read_bytes()
    spec = json.loads(Path('builds/e-pl8-v27-exif-1.json').read_text())
    if sha256(stock).hexdigest()!=DIGEST or sha256(apply(stock,spec['ops'])[0]).hexdigest()!=spec['sha256']:
        raise ValueError('expected pinned stock and EXIF build')
    spec['ops'].extend(operations(unpack(stock)[0][0].code,link()))
    spec.update(name='e-pl8-v27-hud-1',description='#188, #189: LCD film name and INFO gate trial',
                sha256=sha256(apply(stock,spec['ops'])[0]).hexdigest())
    Path('builds/e-pl8-v27-hud-1.json').write_text(json.dumps(spec,indent=2)+'\n')
    print(spec['sha256'])
