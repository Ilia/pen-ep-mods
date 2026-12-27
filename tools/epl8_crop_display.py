"""Rebuild the E126 display trial from the camera-tested combined crop spec."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from struct import pack
from subprocess import check_output
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from epl8_crops import BASE, STOCK, DIGEST
from make import apply
from oe import unpack

NAME = 'e-pl8-v27-crops-display'
PARENT = '92f00c3caff19313db431164a5386dc791ea72f3c04ae27148b4330692373af3'

# Use exactly the lab's bitmap codec and descriptor edits. Pass only the two
# decoded blocks, and compare the full result against the rebuilt spec below.
ICONS = """
import {readFileSync} from 'node:fs';
import {trialIcons} from './emulator/epl8/crop-icons.mjs';
const data = new Uint8Array(readFileSync(0));
const rom = data.subarray(0,0x11fffc0);
trialIcons({rom,blocks:[null,{data:data.subarray(rom.length)}],candidateDigest:process.argv[1]});
process.stdout.write(data);
"""


def display_ops(ops, original, main, resources):
    # Replace only the added Live Control records in the two parent ops.
    for op in ops:
        if op['offset'] in ('0xd20070', '0xd20728'):
            start = int(op['offset'], 16) + 60
            length = len(op['parts'][1]['hex']) // 2
            op['parts'][1]['hex'] = main[start:start+length].hex()

    def add(offset, length, source=None, block=0):
        data = (main, resources)[block][offset:offset+length]
        old = original[block].code[offset:offset+length]
        op = dict(block=block, offset=hex(offset), expect_sha256=sha256(old).hexdigest())
        if source:
            op['parts'] = [dict(copy=hex(source), source_block=1, length=length)]
        else:
            op['new'] = data.hex()
        ops.append(op)

    add(0x7f0, 4, block=1)
    add(0xe8000, 0x3c08, source=0x453514)
    add(0xebc08, 0xee232 - 0xebc08)
    add(0x961a7d, 0x24)
    add(0x9c8195, 4)
    add(0x9c819c, 1)
    add(0x9c81a0, 4)
    add(0xc1a145, 1)
    add(0xc1a148, 8)
    add(0x5ec3c4 + 60, 30)


def candidate(stock, parent):
    if sha256(stock).hexdigest() != DIGEST:
        raise ValueError('expected E-PL8 stock 1.1')
    ops = deepcopy(parent['ops'])
    image, _ = apply(stock, ops)
    digest = sha256(image).hexdigest()
    if digest != PARENT or parent['sha256'] != digest:
        raise ValueError('expected pinned combined crops')
    blocks, _ = unpack(image)
    before = blocks[0].code + blocks[1].code
    edited = bytearray(check_output(['node', '--input-type=module', '-e', ICONS, digest], input=before))
    for slot, height in [(6, 160), (7, 118), (8, 138)]:
        start = 0x5ec3c4 + 10*slot
        edited[start:start+10] = pack('<5H', slot, 320, height, 0, (240-height)//2)
    split = len(blocks[0].code)
    display_ops(ops, unpack(stock)[0], edited[:split], edited[split:])
    result, _ = apply(stock, ops)
    rebuilt, _ = unpack(result)
    if rebuilt[0].code + rebuilt[1].code != edited:
        raise ValueError('spec differs from the lab edits')
    return dict(name=NAME, description='#190, #191, #192, #193: combined crops with boxed icons and 320x240 framing',
                stock=STOCK, stock_sha256=DIGEST, ops=ops, sha256=sha256(result).hexdigest())


def restart_candidate(stock, first):
    """The second shooting layout omits 4:3, the first pair in each map."""
    if first['sha256'] != '264eb1e49aa8ec44ed634ccb0c18f7530699a3ea853019d5a3bc098337219566':
        raise ValueError('expected the first display trial')
    spec = deepcopy(first)
    spec['ops'].extend([
        dict(block=0, offset='0x9c81c6', expect='00a3637e', new=pack('<I', BASE+0xee108).hex()),
        dict(block=0, offset='0x9c81cd', expect='04', new='08'),
        dict(block=0, offset='0x9c81d1', expect='28a3637e', new=pack('<I', BASE+0xee150).hex()),
    ])
    result, _ = apply(stock, spec['ops'])
    spec.update(name=NAME+'-2', sha256=sha256(result).hexdigest(),
                description=first['description']+'; include the alternate shooting layout on restart')
    return spec


if __name__ == '__main__':
    stock = (Path('firmware') / STOCK).read_bytes()
    first = candidate(stock, json.loads(Path('builds/e-pl8-v27-crops.json').read_text()))
    for spec in [first, restart_candidate(stock, first)]:
        Path(f"builds/{spec['name']}.json").write_text(json.dumps(spec, indent=2) + '\n')
        print(spec['name'], spec['sha256'])
