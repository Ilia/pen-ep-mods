"""Build the E126 Fn assignment trial from verified stock."""
from hashlib import sha256
import json
from pathlib import Path
from struct import pack, unpack_from
from subprocess import run
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
from epl8_crops import BASE, STOCK, DIGEST
from make import apply
from oe import unpack

ENTRY = 0x37cec0
HOOK = 0x8c348d
CHOICES = 0x37cfa0


def assemble():
    symbols = dict(resume=0x8c3495, get_value=0x26ea32, set_value=0x8bbcab,
                   queue=0x210b5, check_value=0x6de41e)
    prefix = 'build/toolchain/bin/mn10300-elf-'
    with TemporaryDirectory() as directory:
        obj, elf, raw = (Path(directory) / name for name in ('fn.o', 'fn.elf', 'fn.bin'))
        run([prefix+'as', '-o', obj, Path(__file__).with_suffix('.S')], check=True)
        run([prefix+'ld', f'-Ttext={ENTRY:#x}', '-e', 'entry',
             *(f'--defsym={k}={v:#x}' for k, v in symbols.items()), '-o', elf, obj], check=True)
        run([prefix+'objcopy', '-O', 'binary', '-j', '.text', elf, raw], check=True)
        return raw.read_bytes()


def operations(main, code):
    ops = []

    def put(offset, data, copy=0, length=0):
        old = main[offset:offset+length+len(data)]
        if offset in (ENTRY, CHOICES) or copy:
            if old != b'\xff' * len(old):
                raise ValueError('occupied Fn padding')
        op = dict(block=0, offset=hex(offset), expect_sha256=sha256(old).hexdigest())
        if copy:
            op['parts'] = [dict(copy=hex(copy), length=length), dict(hex=data.hex())]
        else:
            op['new'] = data.hex()
        ops.append(op)

    if ENTRY + len(code) > CHOICES:
        raise ValueError('Fn code overlaps choices')
    put(HOOK, pack('<Bi', 0xdc, ENTRY-HOOK))
    put(0x6b55f9, pack('<i', ENTRY+0xc0-0x6b55f8))
    put(ENTRY, code)
    put(CHOICES, pack('<HH', 270, 111), 0x3397b8, 50)
    put(0x33b118, pack('<I', BASE+CHOICES))
    put(0x33b120, b'\x36')
    # Fn row summary, picker, icon and help. Other button descriptors stay stock.
    for pointer, count, dest, labels in [
        (0xce0350, 0xce0354, 0x623480, ('Image Aspect', 'Picture Mode')),
        (0xce8d84, 0xce8d7a, 0x623630, ('Image Aspect', 'Picture Mode')),
        (0xce8d88, 0xce8d7c, 0xe9cc70, ('', '')),
        (0xce8d8c, 0xce8d7e, 0xe9cd50, ('Cycle image aspect', 'Open Picture Mode')),
    ]:
        src = unpack_from('<I', main, pointer)[0] - BASE
        n = unpack_from('<H', main, count)[0]
        records, text = bytearray(), bytearray()
        for value, label in zip((270, 111), labels):
            records.extend(pack('<III', value, 5, BASE+dest+12*(n+2)+len(text)))
            text.extend(label.encode('ascii') + b'\0')
        put(dest, records+text, src, 12*n)
        put(pointer, pack('<I', BASE+dest))
        put(count, pack('<H', n+2))
    return ops


if __name__ == '__main__':
    stock = (Path('firmware') / STOCK).read_bytes()
    if sha256(stock).hexdigest() != DIGEST:
        raise ValueError('expected E-PL8 stock 1.1')
    ops = operations(unpack(stock)[0][0].code, assemble())
    image, _ = apply(stock, ops)
    spec = dict(name='e-pl8-v27-fn', description='#184, #200: E126 Fn assignment trial',
                stock=STOCK, stock_sha256=DIGEST, ops=ops, sha256=sha256(image).hexdigest())
    Path('builds/e-pl8-v27-fn.json').write_text(json.dumps(spec, indent=2)+'\n')
    print(spec['sha256'])
