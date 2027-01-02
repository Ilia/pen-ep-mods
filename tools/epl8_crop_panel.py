"""E126 crop display 3: Super Control Panel and live through-image dimensions."""
from hashlib import sha256
import json
from pathlib import Path
from struct import pack
from subprocess import check_output
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from epl8_crops import BASE, DIGEST, STOCK
from make import apply
from oe import unpack

NAME = 'e-pl8-v27-crops-display-3'
PARENT = Path('builds/e-pl8-v27-crops-display-2.json')
SPEC_HASH = '91fb6d88ba765fb2c1a9f6bbd568a4c718c5b894dcd38a6503e849d74c8f528f'
UNCACHED = BASE + 0x40000000

# The grid uses the same digit shapes as Live Control, but the text is a
# cut-out. The guest supplies the colour for focused and unfocused tiles.
PANEL = """
import {readFileSync} from 'node:fs';
import {decode_bitmap,encode_bitmap} from './third_party/om-emu/emu/refs/osdfmt.mjs';
const data = readFileSync(0);
const offset = pos => data.readUInt32LE(pos) - (0xbd971020 + 0xebc08);
const images = [];
for (let i=0; i<4; i++) {
  const [w,h,fmt,px] = decode_bitmap(data.subarray(offset(offset(4*i)+16)));
  const tile = new Uint8Array(w*h);
  for (let y=6; y<32; y++) {
    for (let x=4; x<46; x++) {
      const p = y*w+x;
      tile[p] = ({4:22,5:23,6:24,16:0})[px[p]];
    }
  }
  images.push(Buffer.from(encode_bitmap(w,h,fmt,tile)).toString('hex'));
}
console.log(JSON.stringify(images));
"""


def panel_data(badges):
    images = json.loads(check_output(['node', '--input-type=module', '-e', PANEL], input=badges))
    pointers = bytearray()
    data = bytearray()
    for image in images:
        raw = bytes.fromhex(image)
        address = UNCACHED + 0xe7000 + len(data)
        data.extend(raw)
        data.extend(bytes(-len(raw) % 4))
        pointers.extend(pack('<I', UNCACHED + 0xe7000 + len(data)))
        data.extend(pack('<4H4I', 14, 50, 38, 8, 0, len(raw), address, 0))
    return data, pointers


def through_image():
    # +7243d2 has already checked 0..9 and multiplied by four. Read a
    # (width,height) pair instead of jumping to a pair of immediate loads.
    # Preserve the stock invalid-ID branch at +724418 and store at +724420.
    code = b'\xfc\xdc' + pack('<I', BASE + 0x7243e4)  # mov table,a0
    code += bytes.fromhex('f160 f060 4220 f86002 ca3e')  # add; load/store width; load height; bra
    pairs = [(640,480), (640,480), (624,416), (640,360), (480,480),
             (640,512), (640,320), (650,240), (672,288), (384,512)]
    return code + b''.join(pack('<HH', *pair) for pair in pairs)


def candidate(stock, parent):
    if sha256(stock).hexdigest() != DIGEST or sha256(parent).hexdigest() != SPEC_HASH:
        raise ValueError('expected E126 1.1 and the pinned display-2 spec')
    spec = json.loads(parent)
    ops = spec['ops']
    by_offset = {op['offset']: op for op in ops}
    main = unpack(stock)[0][0].code

    def put(offset, data):
        old = main[offset:offset+len(data)]
        ops.append(dict(block=0, offset=hex(offset), expect_sha256=sha256(old).hexdigest(), new=data.hex()))

    # Move just the pointer array back four words. Existing badges, maps
    # and their absolute addresses stay where they were in display 2.
    badges = by_offset['0xebc08']
    original = bytes.fromhex(badges['new'])
    data, pointers = panel_data(original)
    if len(data) > 0xf40 or main[0xe7000:0xebc08] != b'\xff' * 0x4c08:
        raise ValueError('insufficient panel space')
    put(0xe7000, data)
    by_offset['0x7f0']['new'] = pack('<I', UNCACHED + 0xe7ff0).hex()
    by_offset['0xe8000']['offset'] = '0xe7ff0'
    badges.update(offset='0xebbf8', new=(original[:32] + pointers + original[32:]).hex(),
                  expect_sha256=sha256(main[0xebbf8:0xee232]).hexdigest())

    # The grid subtracts two from the shooting display code. Its stock
    # order is 4:3, 16:9, 3:2, square, 3:4, unlike the shooting descriptor.
    put(0x9b7c25, pack('<I', BASE + 0xee100) + b'\x85\x09')
    put(0xc29b81, b'\x09')
    put(0xc29b84, pack('<II', BASE + 0xe7f40, BASE + 0xe7fd0))
    records = b''.join(pack('<4I', 65535, 7, 7, i) for i in range(0xf0a, 0xf0e))
    ops.append(dict(block=0, offset='0xe7f40', expect_sha256=sha256(bytes([255])*162).hexdigest(),
                    parts=[dict(copy='0xc26ef4', length=80), dict(hex=(records + bytes(18)).hex())]))
    put(0x7243d3, through_image())
    for slot, height in [(6,320), (7,236), (8,274)]:
        y = (480-height)//2
        put(0x5e1bfc + 16*slot, pack('<8H', 0,y,640,height, 0,y,639,479-y))
    image, _ = apply(stock, ops)
    spec.update(name=NAME, sha256=sha256(image).hexdigest(),
                description='#190, #191, #192, #193: Super Control Panel badges, live image and face bounds')
    return spec


if __name__ == '__main__':
    spec = candidate((Path('firmware') / STOCK).read_bytes(), PARENT.read_bytes())
    Path(f'builds/{NAME}.json').write_text(json.dumps(spec, indent=2) + '\n')
    print(NAME, spec['sha256'])
