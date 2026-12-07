"""Simulate LC up/down with the engine's 'handler returns 4 = repeat the key' rule on the NEW state table vs the stock one.
Run: python3 -I test_nav.py   (reads b0_fnb.bin and v24b0.bin)"""
import struct
B = 0x6F191420
def load(f):
    v = open(f, 'rb').read()
    u32 = lambda a: struct.unpack_from('<I', v, a - B)[0]
    sd = 0x6F4778AC + 24 * 39
    n, tmpl, sta, p3, p4, _ = struct.unpack_from('<6I', v, sd - B)
    sts = [struct.unpack_from('<13I', v, sta - B + 52 * s) for s in range(n)]
    gr = 0x6F4775AC
    items_p, cnt, flags_p = u32(gr + 4), u32(gr + 8), u32(gr + 12)
    nitems = {0x6F47757C: 12}.get(items_p, 13)
    items = list(struct.unpack_from('<%dH' % nitems, v, items_p - B))
    smap = list(struct.unpack_from('<%dI' % n, v, u32(tmpl + 40) - B))
    return v, sts, items, smap, cnt, n
H = 0x6F1B4900
def walk(f, count, key, start, steps, hide35=True):
    v, sts, items, smap, cnt0, n = load(f)
    handlers_hide = {}
    row = start; seq = []
    for _ in range(steps):
        pending = key
        guard = 0
        while pending:
            guard += 1; assert guard < 40
            s = sts[row]
            tgt, h = (s[0], s[1]) if key == 'up' else (s[2], s[3])
            row = tgt & 0xFFFF
            item = items[((smap[row] >> 8) & 0xFF) - 1]
            if h == H: ret = 0 if count == 13 else 4          # H: stock handler (returns 0 for a shown item) or 4
            elif h == 0x6F3E346A: ret = 4 if (item == 35 and hide35) else 0 # stock: item 35 hidden in P/A/S/M, shown in ART/SCN
            else: raise SystemExit('unexpected handler %x' % h)
            pending = (ret == 4)
        seq.append(items[((smap[row] >> 8) & 0xFF) - 1])
    return seq
for key in ('down', 'up'):
    stock = walk('v24b0.bin', 12, key, 2, 14)
    new12 = walk('b0_fnb.bin', 12, key, 2, 14)
    new13 = walk('b0_fnb.bin', 13, key, 2, 14)
    print(key, 'stock ', stock); print(key, 'new 12', new12, 'SAME' if new12 == stock else 'DIFF'); print(key, 'new 13', new13)
    assert new12 == stock and 174 in new13 and new13.count(174) >= 1
    for st0 in range(1, 13):                                  # every start row, ART/SCN (35 shown) and P/A/S/M
        for h35 in (True, False):
            if h35 and st0 == 1: continue
            assert walk('b0_fnb.bin', 12, key, st0, 30, h35) == walk('v24b0.bin', 12, key, st0, 30, h35), (key, st0, h35)
# row/state invariants
v, sts, items, smap, cnt, n = load('b0_fnb.bin')
assert n == 14 and len(items) == 13 and cnt == 12 and items[12] == 174
assert [(s >> 8) & 255 for s in smap][:14] == list(range(14))
for r in range(1, 14):
    s = sts[r]; assert all((s[i] & 0xFFFF) in range(1, 14) for i in (0, 2, 4, 6)), r
print('state table ok; open handler', hex(sts[0][7]))
