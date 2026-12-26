"""Generate E126 1.1 aspect candidates. Run from the repository root."""
from hashlib import sha256
from pathlib import Path
from struct import pack, unpack_from
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make import apply
from oe import unpack

BASE = 0x7d971020
STOCK = 'OLY_E_126_1100_0000_0000.BIN'
DIGEST = '923aab3d8e761c3b4a3108bcc6059b10ff6a9055a0630e0aea8a4707c59daeeb'
RATIOS = {5: (5, 4), 6: (2, 1), 8: (21, 9), 7: (65, 24)}
ISSUES = {5: 191, 6: 190, 8: 192, 7: 193}
NAMES = {5: '54', 6: '21', 8: '219', 7: 'xpn'}
# Column in the two 22-entry tables, then the corresponding halfword and
# word record arrays. The movie row (1920x1080) is independent of aspect.
MIRRORS = {
    0: (0xab95c8, 0xb1cbcc), 3: (0xab9398, 0xb1ccbc),
    4: (0xab9668, 0xb1cd34), 5: (0xab9740, 0xb1ce3c),
    6: (0xab9790, 0xb1ceb4), 7: (0xab92f8, 0xb1c794),
    8: (0xab9348, 0xb1c80c), 11: (0xab9438, 0xb1c974),
    13: (0xab94d8, 0xb1ca64), 17: (0xab92a8, 0xb1c71c),
}


def sizes(main, slot):
    offset = 44 * (slot - 1)
    return list(zip(*(unpack_from('<22H', main, table + offset)
                      for table in (0x5e1650, 0x5e17dc))))


def dimensions(main, slot):
    if slot == 5:
        return sizes(main, slot)
    n, d = RATIOS[slot]
    row = sizes(main, slot)
    for col in [*MIRRORS, 2, 19]:
        width = sizes(main, 1)[col][0]
        unit = 2 if col == 2 else 8
        row[col] = width, unit * round(width * d / (unit * n))
    return row


def wide(main, slot, put):
    row = dimensions(main, slot)
    n, d = RATIOS[slot]
    put(0x19fa10 + 2*(slot-1), bytes([n, d]))
    put(0x5ec39c + 4*slot, pack('<HH', n, d))
    put(0x5a9250 + 6*slot, pack('<HHBB', *row[0], n, d))
    for table, values in zip((0x5e1650, 0x5e17dc), zip(*row)):
        put(table + 44*(slot-1), pack('<22H', *values))
    for col, tables in MIRRORS.items():
        for table, stride, fmt in zip(tables, (8, 12), ('<IHH', '<III')):
            addr = table + stride*(slot-1)
            if unpack_from(fmt, main, addr) != (slot, *sizes(main, slot)[col]):
                raise ValueError(f'unexpected size record at {addr:#x}')
            put(addr + 4, pack(fmt, slot, *row[col])[4:])


def geometry(slots):
    # MAIN +4e10c4: a2 still points to the ID. Keep stock wide IDs 2,3,8.
    # Branch to the original height path with a0 pointing at denominator.
    code = bytearray.fromhex('f042')  # movbu (a2),d0
    for slot in sorted({2, 3, 8, *slots} - {5}):
        code.extend([0xa0, slot, 0xc8, 0x2c - len(code) - 2])
    code.extend([0xca, 0x6f - len(code)])  # bra +4e1133 (width path)
    return code.ljust(44, b'\xff') + bytes.fromhex('9006f17c')


def live_control(main, slots, put):
    # Two icon states, each shared by the sidebar and scrolling strip.
    count = 5 + len(slots)
    put(0xcc4832, bytes([count]))
    put(0xcbd4a0, bytes([count]))
    for i, addr in enumerate((0xd20070, 0xd20728)):
        records = bytearray()
        text = bytearray()
        for slot in slots:
            records.extend(pack('<III', slot, 5, BASE + addr + 12*count + len(text)))
            value = 'XPN' if slot == 7 else label(main, slot, None)
            text.extend(value.encode() + b'\0')
        put(addr, records + text, 0xcc39f0 + 60*i)
        for pointer in (0xcc4834, 0xcbd498):
            put(pointer + 4*i, pack('<I', BASE + addr))

    # Live Control reads eight rows of [size ID, widths..., heights...].
    # Preserve the five original columns exactly, including portrait.
    addr = 0x37cd50
    data = bytearray(pack('<5H', 1, 3, 2, 4, 9))
    data.extend(pack(f'<{len(slots)}H', *slots))
    for offset in range(0xcf9d2e, 0xcf9dde, 22):
        col, *values = unpack_from('<11H', main, offset)
        data.extend(pack('<H', col))
        for axis in (0, 1):
            row = values[5*axis:5*axis+5] + [dimensions(main, s)[col][axis] for s in slots]
            data.extend(pack(f'<{count}H', *row))
    put(addr, data)
    put(0xa16cfb, pack('<I', BASE + addr))
    put(0xa16cec, pack('<I', BASE + addr + 2*count))
    put(0xa16d0c, bytes([2 + 2*count]))
    put(0xa16d1b, bytes([count]))
    put(0xa16d21, bytes([2 + 4*count]))


def menu(main, slots, put):
    # The selector and string records live in separate loaded segments.
    put(0x37cd40, bytes([1, 3, 2, 4, 9, *slots]))
    put(0x33c0f4, pack('<I', BASE + 0x37cd40))
    put(0x33c0fc, bytes([5 + len(slots)]))
    put(0xce5772, bytes([5 + len(slots)]))
    put(0xcc71ea, bytes([5 + len(slots)]))
    # (pointer to five records, size column). None means label; -1 is RAW.
    tables = [(0xcc71ec, None), (0xce5788, None), (0xce578c, -1), (0xce5790, 0)]
    for addr in range(0xce5738, 0xce5770, 8):
        tables.append((addr + 4, unpack_from('<H', main, addr)[0]))
    cursor = 0xd20100
    for pointer, column in tables:
        src = unpack_from('<I', main, pointer)[0] - BASE
        text = bytearray()
        records = bytearray()
        for slot in slots:
            value = label(main, slot, column)
            addr = cursor + 60 + 12*len(slots) + len(text)
            records.extend(pack('<III', slot, 5, BASE + addr))
            text.extend(value.encode('ascii') + b'\0')
        put(pointer, pack('<I', BASE + cursor))
        put(cursor, records + text, src)
        cursor = (cursor + 60 + len(records) + len(text) + 3) & ~3
    if cursor > 0xd20728:
        raise ValueError('menu exceeds loaded padding')


def label(main, slot, column):
    if column is None:
        return '%d:%d' % RATIOS[slot]
    if column == -1:
        return '4608x3456'
    return '%dx%d' % dimensions(main, slot)[column]


def candidate(stock, slots):
    if sha256(stock).hexdigest() != DIGEST:
        raise ValueError('expected E-PL8 stock 1.1')
    main = unpack(stock)[0][0].code
    ops = []

    def put(addr, data, copy=None):
        length = len(data) + (60 if copy else 0)
        old = main[addr:addr+length]
        if copy and old != b'\xff' * length:
            raise ValueError('occupied menu space')
        op = dict(block=0, offset=hex(addr), expect_sha256=sha256(old).hexdigest())
        if copy:
            op['parts'] = [dict(copy=hex(copy), length=60), dict(hex=data.hex())]
        else:
            op['new'] = data.hex()
        ops.append(op)

    menu(main, slots, put)
    live_control(main, slots, put)
    for slot in slots:
        if slot != 5:
            wide(main, slot, put)
    if slots != [5]:
        put(0x4e10c4, geometry(slots))
    name = 'e-pl8-v27-' + (NAMES[slots[0]] if len(slots) == 1 else 'crops')
    issues = ', '.join(f'#{ISSUES[i]}' for i in slots)
    image, _ = apply(stock, ops)
    return dict(name=name, description=f'{issues}: E126 shooting aspect trial, camera untested',
                stock=STOCK, stock_sha256=DIGEST, ops=ops, sha256=sha256(image).hexdigest())


if __name__ == '__main__':
    stock = (Path('firmware') / STOCK).read_bytes()
    for slots in [[i] for i in RATIOS] + [list(RATIOS)]:
        spec = candidate(stock, slots)
        path = Path('builds') / (spec['name'] + '.json')
        path.write_text(json.dumps(spec, indent=2) + '\n')
        print(path, spec['sha256'])
