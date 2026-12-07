"""rc2 vs rc3: element 4003 / 593 records and the three 174-lists, with pointers followed. python3 -I cmp_elems.py"""
import struct
B = 0x6F191420
F = '/private/tmp/claude-501/-Users-ilia-Source-shuttertime-marketing/5869423d-1ecb-4f20-98bf-3f8149e0a18a/scratchpad/fnc/'
r2 = open(F + 'rc2_b0.bin', 'rb').read(); r3 = open(F + 'b0_rc3.bin', 'rb').read(); st = open(F + 'stock_b0.bin', 'rb').read()
u32 = lambda d, a: struct.unpack_from('<I', d, a - B)[0]
ET = 0x6F45AA0C
def recs(d, a):
    out = []
    while True:
        r = d[a - B:a - B + 24]; out.append(r); a += 24
        if struct.unpack_from('<H', r)[0] == 0: return out
def norm(d, a):
    res = []
    for r in recs(d, a):
        f = list(struct.unpack_from('<10HI', r))
        p = f[10]
        if 0x6F191420 < p < 0x6F700000 and f[0] == 8:
            n = f[7] if f[1] in (189, 191, 185, 207) else 8
            f[10] = ('->', d[p - B:p - B + 4 + 4 * 14].hex())
        res.append(f)
    return res
for el in (4003, 593):
    a2, a3 = u32(r2, ET + 4 * el), u32(r3, ET + 4 * el)
    n2, n3 = norm(r2, a2), norm(r3, a3)
    print(el, hex(a2), hex(a3), 'same' if n2 == n3 else 'DIFF')
    if n2 != n3:
        for x, y in zip(n2, n3):
            if x != y: print('  rc2', x, '\n  rc3', y)
def pairs(d, a, n): return [struct.unpack_from('<2H', d, a - B + 4 * i) for i in range(n)]
c3 = u32(r3, 0x6F36CEFA); cs = u32(st, 0x6F36CEFA)
print('col', pairs(r3, c3, 15) == pairs(st, cs, 13) + [(174, 4003), (2000, 0)])
for rec, cnt in ((0x6F458C4C, 13), (0x6F458DB8, 13)):
    l3, ls = u32(r3, rec + 20), u32(st, rec + 20)
    print(hex(rec), 'count', struct.unpack_from('<H', r3, rec + 12 - B)[0], pairs(r3, l3, 14) == pairs(st, ls, 13) + [pairs(r3, l3, 14)[-1]], pairs(r3, l3, 14)[-1])
