"""Build the E126 channel 4 calibration image with startup display switches."""
from hashlib import sha256
import json
from pathlib import Path
from struct import pack
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import epl8_sd as sd
import epl8_hud as hud
from make import apply
from oe import unpack


def operations(main):
    ops = hud.operations(main,hud.link(diag=True))
    for site, old, delta in [(0x56508,'f1e3f8b80c',0x80),(0x56a0d,'83cda50c0000',0xa0)]:
        if main[site:site+len(old)//2].hex()!=old:
            raise ValueError('unexpected channel 4 caller')
        ops.append(dict(block=0,offset=hex(site),expect=old[:10],
                        new=pack('<Bi',0xdc,hud.ENTRY+delta-site).hex()))
    ops.append(dict(block=0,offset=hex(hud.SAMPLE),expect='ffffffffff',new='0000000003'))
    return ops


if __name__ == '__main__':
    stock = (Path('firmware')/sd.STOCK).read_bytes()
    spec = json.loads(Path('builds/e-pl8-v27-exif-1.json').read_text())
    if sha256(stock).hexdigest()!=sd.DIGEST or sha256(apply(stock,spec['ops'])[0]).hexdigest()!=spec['sha256']:
        raise ValueError('expected pinned stock and EXIF build')
    main = unpack(stock)[0][0].code
    # Replace just the loader with the configuration-aware version.
    index, = [i for i,op in enumerate(spec['ops']) if op['block']==0 and int(op['offset'],0)==sd.ENTRY]
    spec['ops'][index] = sd.operations(main,sd.link(hud.SWITCHES))[2]
    spec['ops'].extend(operations(main))
    spec.update(name='e-pl8-v27-adc-1',description='#186, #189: raw channel 4 and HUD.CFG calibration trial',
                sha256=sha256(apply(stock,spec['ops'])[0]).hexdigest())
    Path('builds/e-pl8-v27-adc-1.json').write_text(json.dumps(spec,indent=2)+'\n')
    print(spec['sha256'])
