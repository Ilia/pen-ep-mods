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

ENTRY = 0x7400  # Historical builds only. This lies inside the assumed reset preload.
APP_HUD = 0x3d800  # After EXIF, inside the first guest-requested flash read.
SAMPLE = ENTRY + 0xff4
SWITCHES = ENTRY + 0xff8
PENDING = ENTRY + 0xffc
MODE = 0x9c7c7e
PLANE = 0x2c4ac1


def link(diag=False, *, entry=ENTRY):
    with TemporaryDirectory() as tmp:
        src = Path(__file__)
        glue, obj, elf, raw = [Path(tmp)/s for s in ('glue.o','hud.o','hud.elf','hud.bin')]
        aflags = ['--defsym',f'sample={BASE+SAMPLE}'] if diag else []
        cflags = ['-DBATTERY_DIAG'] if diag else []
        run([PREFIX+'as',*aflags,'-o',glue,src.with_suffix('.S')],check=True)
        run([PREFIX+'gcc','-Os','-ffreestanding','-fno-builtin','-Isdk/rt',*cflags,'-c',
             src.with_suffix('.c'),'-o',obj],check=True)
        syms = dict(resume_mode=MODE+5,resume_plane=PLANE+6,_labels=LABELS,_pending=entry+0xffc)
        if diag:
            syms.update(resume_start=0x5650d,resume_tick=0x56a13,get_source=0x576b3,
                        _sample=SAMPLE,_switches=SWITCHES)
        run([PREFIX+'ld','-Ttext='+hex(BASE+entry),'-e','entry',
             *(f'--defsym={k}={BASE+v:#x}' for k,v in syms.items()),
             glue,obj,'-o',elf],check=True)
        run([PREFIX+'objcopy','-O','binary','-j','.text','-j','.rodata',elf,raw],check=True)
        return raw.read_bytes()


def operations(main, code, *, entry=ENTRY):
    if not code or len(code)>0xff4 or main[entry:entry+4096]!=b'\xff'*4096:
        raise ValueError('HUD padding not available')
    ops = []
    for site, old, dest in [(MODE,'58149d4204',entry),(PLANE,'fc814c00009c',entry+64)]:
        if main[site:site+len(old)//2].hex()!=old:
            raise ValueError('unexpected HUD hook')
        ops.append(dict(block=0,offset=hex(site),expect=old[:10],new=pack('<Bi',0xdc,dest-site).hex()))
    ops.append(dict(block=0,offset=hex(entry),expect_sha256=sha256(b'\xff'*len(code)).hexdigest(),
                    new=code.hex()))
    ops.append(dict(block=0,offset=hex(entry+0xffc),expect='ffffffff',new='00000000'))
    return ops


def build(integrated):
    parent, entry = ('integration-3', APP_HUD) if integrated else ('exif-1', ENTRY)
    stock = (Path('firmware')/STOCK).read_bytes()
    spec = json.loads(Path(f'builds/e-pl8-v27-{parent}.json').read_text())
    if sha256(stock).hexdigest()!=DIGEST or sha256(apply(stock,spec['ops'])[0]).hexdigest()!=spec['sha256']:
        raise ValueError('expected pinned stock and parent build')
    main = unpack(stock)[0][0].code
    spec['ops'].extend(operations(main,link(entry=entry),entry=entry))
    image = apply(stock,spec['ops'])[0]
    candidate = unpack(image)[0][0].code
    if integrated:
        for start,end in [(0,0xefe0),(0x56508,0x5650d),(0x56a0d,0x56a13)]:
            if candidate[start:end]!=main[start:end]:
                raise ValueError('modified reset prefix or battery caller')
        spec.update(name='e-pl8-v27-integration-6',
                    description='#207: Integration 3 plus relocated film name, no battery hooks')
    else:
        spec.update(name='e-pl8-v27-hud-1',description='#188, #189: LCD film name and INFO gate trial')
    spec['sha256']=sha256(image).hexdigest()
    Path(f"builds/{spec['name']}.json").write_text(json.dumps(spec,indent=2)+'\n')
    print(spec['sha256'], 'MAIN', sha256(candidate).hexdigest())


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--integration-6',action='store_true')
    build(parser.parse_args().integration_6)
