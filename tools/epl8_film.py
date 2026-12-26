"""E126 first-variant film processing trial, using E-P1 beta 1 recipe bytes."""
from hashlib import sha256
import json
from pathlib import Path
from struct import pack, unpack_from
from subprocess import check_output
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from epl8_crops import BASE, DIGEST, STOCK
from make import apply
from oe import unpack

REFERENCE = '3a094e03a33f792db6f49fc38936274cda3867f1:builds/e-p1-v27-beta1.json'
BANK = 0xe5a30
# E-P1 Y, E-P1 wheel, E126 Y dispatch record, E126 wheel record, English labels.
SLOTS = [
    (0x16d154, 0x171900, 0x5d43b4, 0x5d3e28, 0x541106, 0x546848, 'LEICA M'),
    (0x16cf54, 0x1718e8, 0x5d43c4, 0x5d3e30, 0x541116, 0x546864, 'PRO-MIST'),
    (0x16d354, 0x171918, 0x5d43cc, 0x5d3e38, 0x5410e4, 0x546886, 'ORANGE & TEAL'),
    (0x16d554, 0x171930, 0x5d43e4, 0x5d3e40, 0x5410ce, 0x5468b4, 'EVERYTHING'),
    (0x16d954, None, 0x5d43f4, None, 0x5410b6, 0x5468d6, 'TRI-X 400'),
    (0x16d754, 0x171948, 0x5d43ec, 0x5d3e58, 0x54112c, 0x5468fa, 'CINE 800'),
]


def jump(site, target):
    return pack('<Bi', 0xdc, target-site)


def recipes():
    spec = json.loads(check_output(['git', 'show', REFERENCE]))
    return {int(o['offset'], 0): bytes.fromhex(o['new']) for o in spec['ops']
            if o['block'] == 0 and 'new' in o}


def film_ops(main, resources, ref):
    ops = []

    def put(offset, data, block=0):
        old = (main, resources)[block][offset:offset+len(data)]
        ops.append(dict(block=block, offset=hex(offset), expect_sha256=sha256(old).hexdigest(),
                        new=data.hex()))

    if main[BANK:BANK+4096] != b'\xff'*4096:
        raise ValueError('occupied film bank')
    for i, (y, wheel, curve_row, colour_row, plain, icon, name) in enumerate(SLOTS):
        curve = BANK + 512*i
        stub = BANK + 0xd00 + 32*i
        if unpack_from('<I', main, curve_row)[0] != i+1:
            raise ValueError('unexpected curve selector')
        put(curve, ref[y])
        if wheel is None:
            # Keep the native Grainy Film pass and context tests.
            put(0x47706c, pack('<I', BASE+curve))
            put(0x4772e3, pack('<I', BASE+curve))
        else:
            # Private return blocks avoid changing shared stock curves.
            put(curve_row+4, pack('<I', BASE+stub))
            put(stub, b'\xfc\xdc'+pack('<I', BASE+curve)+b'\xdf\xf0\x18')
            pair = BANK + 0xc00 + 24*i
            put(pair, ref[wheel]+ref[wheel+12])
            put(colour_row+4, pack('<I', BASE+stub+10))
            put(stub+10, b'\xfc\xdd'+pack('<I', BASE+pair)+b'\xfc\xcc'+
                pack('<I', BASE+pair+12)+jump(stub+22, 0x475487))
        for offset in (plain, icon):
            put(offset, (name+'\0').encode('utf-16le'), 1)

    # Only 0x01010064 uses the monochrome matrix. Replay the displaced
    # comparison and leave Pop Art II's original selection intact.
    stub = BANK+0xe00
    put(stub+32, ref[0x171696])
    put(0x4741ef, jump(0x4741ef, stub))
    put(stub, main[0x4741ef:0x4741f5]+b'\xc8\x07'+jump(stub+8, 0x4741f7)+
        b'\x9c\xfc\xdd'+pack('<I', BASE+stub+32)+jump(stub+20, 0x47424d))
    return ops


if __name__ == '__main__':
    stock = (Path('firmware') / STOCK).read_bytes()
    if sha256(stock).hexdigest() != DIGEST:
        raise ValueError('expected E-PL8 stock 1.1')
    blocks, _ = unpack(stock)
    ops = film_ops(blocks[0].code, blocks[1].code, recipes())
    image, _ = apply(stock, ops)
    spec = dict(name='e-pl8-v27-film', description='#195, #197: E126 first-variant film trial',
                stock=STOCK, stock_sha256=DIGEST, ops=ops, sha256=sha256(image).hexdigest())
    Path('builds/e-pl8-v27-film.json').write_text(json.dumps(spec, indent=2)+'\n')
    print(spec['sha256'])
