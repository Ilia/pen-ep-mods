"""Link the E126 SD look trial into the pinned film build."""
from hashlib import sha256
import json
from pathlib import Path
from struct import pack
from subprocess import run
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
from epl8_film import BANK, BASE, STOCK, DIGEST, SLOTS
from make import apply
from oe import unpack

ENTRY = 0x3a400
STATE = ENTRY + 0xffc
FILES = ENTRY + 0x1000
LABELS = ENTRY + 0x3000
PREFIX = 'build/toolchain/bin/mn10300-elf-'


def link(switches=None):
    symbols = dict(fw_open=0x510c65, fw_read=0x510df7, fw_close=0x510c6e,
                   _started=STATE, _accepted=STATE+1, _files=FILES, _labels=LABELS,
                   _curves=BANK, _wheels=BANK+0xc00, _matrix=BANK+0xe20)
    flags = []
    if switches is not None:
        symbols.update(_switches=switches,_config=FILES+6*1028)
        flags.append('-DHUD_CONFIG')
    with TemporaryDirectory() as tmp:
        src = Path(__file__)
        glue, obj, elf, raw, ld = [Path(tmp)/s for s in ('glue.o','sd.o','sd.elf','sd.bin','sd.ld')]
        ld.write_text('SECTIONS { . = ' + hex(BASE+ENTRY) +
                      '; .loader : { *(.text*) *(.rodata*) *(.data*) } }')
        run([PREFIX+'as','-o',glue,src.with_suffix('.S')],check=True)
        run([PREFIX+'gcc','-Os','-ffreestanding','-fno-builtin',*flags,'-c',
             src.with_suffix('.c'),'-o',obj],check=True)
        run([PREFIX+'ld','-T',ld,'-e','entry',
             *(f'--defsym={k}={BASE+v:#x}' for k,v in symbols.items()),
             glue,obj,'-o',elf],check=True)
        run([PREFIX+'objcopy','-O','binary','-j','.loader',elf,raw],check=True)
        return raw.read_bytes()


def operations(main, code):
    end = LABELS + 6*44
    if not code or ENTRY+len(code)>STATE or main[ENTRY:end] != b'\xff'*(end-ENTRY):
        raise ValueError('SD loader does not fit in free MAIN padding')
    ops = []
    for site in (0xe0bdc8,0xe0d658):
        original = pack('<BiBB',0xdd,0x510c65-site,0,4)
        if main[site:site+7] != original:
            raise ValueError('unexpected album open')
        ops.append(dict(block=0,offset=hex(site+1),expect=original[1:5].hex(),
                        new=pack('<i',ENTRY-site).hex()))
    ops.append(dict(block=0,offset=hex(ENTRY),expect_sha256=sha256(b'\xff'*len(code)).hexdigest(),
                    new=code.hex()))
    ops.append(dict(block=0,offset=hex(STATE),expect='ffff',new='0000'))
    return ops


def label_ops(resources):
    # English pointer records only. Each private string has a six-character
    # icon prefix, then room for the maximum LUT1 name and a terminator.
    ops = []
    plain = [0x55db54,0x55db58,0x55db50,0x55db4c,0x55db48,0x55db5c]
    for i, (*_, text, icon, name) in enumerate(SLOTS):
        dest = LABELS + 44*i
        label = resources[icon-12:icon] + name.encode('utf-16le')
        ops.append(dict(block=0,offset=hex(dest),expect='ff'*44,new=label.ljust(44,b'\0').hex()))
        for site, source, skip in [(plain[i],text,12),(0x55e39c+4*i,icon-12,0)]:
            old = pack('<I',0xbfd09820+source-0x540600)
            if resources[site:site+4] != old:
                raise ValueError('unexpected English label pointer')
            ops.append(dict(block=1,offset=hex(site),expect=old.hex(),
                            new=pack('<I',BASE+dest+skip).hex()))
    return ops


if __name__ == '__main__':
    stock = (Path('firmware')/STOCK).read_bytes()
    spec = json.loads(Path('builds/e-pl8-v27-film.json').read_text())
    if sha256(stock).hexdigest()!=DIGEST or sha256(apply(stock,spec['ops'])[0]).hexdigest()!=spec['sha256']:
        raise ValueError('expected pinned stock and film build')
    blocks, _ = unpack(stock)
    spec['ops'].extend(operations(blocks[0].code,link()))
    spec['ops'].extend(label_ops(blocks[1].code))
    spec.update(name='e-pl8-v27-sd-2',description='#196: startup LUT1 processing and English names trial',
                sha256=sha256(apply(stock,spec['ops'])[0]).hexdigest())
    Path('builds/e-pl8-v27-sd-2.json').write_text(json.dumps(spec,indent=2)+'\n')
    print(spec['sha256'])
