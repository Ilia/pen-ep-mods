"""Live Control + PICTURE MODE (setting 174) as a 13th item: edit list, every stock byte asserted.
Run: python3 -I lc_pm.py [p1.bin]   -> prints ops; self-checks run on import of the stock image."""
import struct, sys, json
P = sys.argv[1] if len(sys.argv) > 1 else '/private/tmp/claude-501/-Users-ilia-Source-shuttertime-marketing/5869423d-1ecb-4f20-98bf-3f8149e0a18a/scratchpad/p1.bin'
b = open(P, 'rb').read(); B = 0x6F191420
u16 = lambda a: struct.unpack_from('<H', b, a - B)[0]
u32 = lambda a: struct.unpack_from('<I', b, a - B)[0]
H = lambda *v: struct.pack('<%dH' % len(v), *v)
I = lambda *v: struct.pack('<%dI' % len(v), *v)
def rec(*f):                      # 24-byte display record: 10 u16 + u32 ptr (or 12 u16)
    f = list(f)
    if len(f) == 11: return H(*f[:10]) + I(f[10])
    return H(*(f + [0] * (12 - len(f))))

PM = 174
ORDER = [35, 12, PM, 2053, 429, 396, 14, 24, 9, 2, 36, 362, 122]   # PM after WB (row 3)
STOCK_ORDER = [35, 12, 2053, 429, 396, 14, 24, 9, 2, 36, 362, 122]
COL_ID, STRIP_ID = 4003, 593      # free element 4003; 593 = pop-up of dormant row 265
ET = u32(0x6F3ECA80)
BASE = 0x6F332600                 # region B, 0xFF, no refs (code-space-hooks.md)

# ---- stock structures (asserted) ----
SD = 0x6F4778AC + 24 * 39          # screen 39 descriptor
assert struct.unpack_from('<6I', b, SD - B) == (13, 0x6F4775BC, 0x6F4772A4, 0x6F4775F0, 0x6F4775EC, 0)
GR = 0x6F4775AC
assert struct.unpack_from('<4I', b, GR - B) == (0x851, 0x6F47757C, 12, 0x6F477594)
assert list(struct.unpack_from('<12H', b, 0x6F47757C - B)) == STOCK_ORDER
assert u32(0x6F4775BC + 40) == 0x6F477548
st = [list(struct.unpack_from('<13I', b, 0x6F4772A4 - B + 52 * s)) for s in range(13)]
smap = struct.unpack_from('<13I', b, 0x6F477548 - B)
assert list(smap) == [0x10000 + (r << 8) for r in range(13)]
assert b[0x6F36CEF8 - B:0x6F36CEFE - B] == bytes.fromhex('fcde621e466f')     # mov 0x6F461E62,a2
def pairs(a, n=None):
    out = []
    while True:
        k, v = struct.unpack_from('<2H', b, a - B + 4 * len(out))
        if (n is None and k == 2000) or (n is not None and len(out) == n): return out
        out.append((k, v))
col = pairs(0x6F461E62)
assert col[3] == (429, 4663) and len(col) == 13
R45, R48 = 0x6F458C4C, 0x6F458DB8                 # {8,88,kind 11} records of 4645 / 4648
for r, ptr in ((R45, 0x6F458C18), (R48, 0x6F458D0A)):
    assert struct.unpack_from('<7H', b, r - B) == (8, 88, 0, 0, 11, 0, 13) and u32(r + 20) == ptr
l45, l48 = pairs(0x6F458C18, 13), pairs(0x6F458D0A, 13)
assert l45[3] == (429, 4646) and l48[3] == (429, 4664)
assert u32(ET + 4 * COL_ID) == 0x6F45A2F0 and u32(ET + 4 * STRIP_ID) == 0x6F3FE6D8
# stock records copied below
assert b[0x6F459188 - B:0x6F4591A0 - B] == rec(8, 43, 0, 0, 429, 4, 0, 0, 0, 0, 0x6F458E40)
assert b[0x6F458EE4 - B:0x6F458EFC - B] == rec(8, 175, 0, 0, 1, 4, 0, 0, 0, 0, 0x6F458BFC)
assert b[0x6F458F44 - B:0x6F458F5C - B] == rec(8, 175, 0, 0, 1, 4, 0, 0, 0, 0, 0x6F458CE4)
assert b[0x6F42CF74 - B:0x6F42CF8C - B] == rec(8, 189, 40, 220, 39, 2000, 7, 12, 0, 0, 0x6F42CF14)
assert b[0x6F42CF8C - B:0x6F42CFA4 - B] == rec(8, 190, 21, 206, 39, 1091)
assert b[0x6F42CFBC - B:0x6F42CFD4 - B] == rec(8, 217, 3, 213, 296, 213, 2000, 0, 511, 2047, 0x6F41F8B4)
assert b[0x6F44B4D0 - B:0x6F44B4E8 - B] == rec(8, 185, 156, 187, 0, 0, 2000, 7, 511, 767, 0x6F44B4B4)

# ---- new data ----
data = {}; cur = [BASE]
def put(name, blob, align=4):
    cur[0] = (cur[0] + align - 1) // align * align
    data[name] = (cur[0], blob); cur[0] += len(blob); return data[name][0]
A_items = put('items', H(*ORDER))
A_flags = put('flags', H(*[1] * len(ORDER)))
# states: s0 = stock header; row r -> copy of the stock state of that item, links rebuilt
n = len(ORDER); newst = [st[0][:]]
generic = st[2]                                    # WB row: generic handlers
for r, it in enumerate(ORDER, 1):
    s = (st[STOCK_ORDER.index(it) + 1] if it in STOCK_ORDER else generic)[:]
    s[0] = 0x200000 | (r - 1 if r > 1 else n)       # up (wraps)
    s[2] = 0x200000 | (r + 1 if r < n else 1)       # down (wraps)
    s[4] = s[6] = 0x200000 | r                      # left/right stay
    newst.append(s)
A_st = put('states', b''.join(I(*s) for s in newst))
A_smap = put('statemap', I(*[0x10000 + (r << 8) for r in range(n + 1)]))
A_p3 = put('p3', H(0x851, 0, *sum(([it, r] for r, it in enumerate(ORDER, 1)), [])) + H(2000, 0))
A_col = put('coltable', b''.join(H(*p) for p in col[:2] + [(PM, COL_ID)] + col[2:]) + H(2000, 0))
A_l45 = put('list4645', b''.join(H(*p) for p in l45 + [(PM, 4646)]))
A_l48 = put('list4648', b''.join(H(*p) for p in l48 + [(PM, STRIP_ID)]))
# icon/text lists, keyed by Picture Mode CODE (0x6F394668 returns codes: [0,1,2,5,3,6,7..12])
PMI = [(0, 972), (1, 966), (2, 962), (3, 960), (5, 968), (6, 952)]        # VIVID NATURAL MUTED MONOTONE PORTRAIT CUSTOM
ART = [(7, 1348), (8, 1349), (9, 1350), (10, 1351), (11, 1352), (12, 1353)]  # POP SOFT PALE LIGHT GRAINY PINHOLE icons
ABG = [(c, 1033) for c, _ in ART]
TXT = [(0, 692), (1, 693), (2, 463), (3, 512), (5, 694), (6, 513),
       (7, 117), (8, 114), (9, 116), (10, 118), (11, 119), (12, 115)]
flat = lambda l: H(*sum(map(list, l), []))
A_cPM, A_cBG, A_cART = put('col_pm', flat(PMI)), put('col_artbg', flat(ABG)), put('col_art', flat(ART))
A_sPM, A_sBG, A_sART = (put('strip_pm', H(51, 22) + flat(PMI)), put('strip_artbg', H(51, 22) + flat(ABG)),
                        put('strip_art', H(51, 22) + flat(ART)))
A_txt = put('text', H(51, 0) + flat(TXT))
colel = b''.join([
    rec(8, 43, 0, 0, PM, 4, 0, 0, 0, 0, 0x6F458E40),
    rec(8, 207, 19, 14, PM, PM, 51, 6, 0, 0, A_cPM),
    rec(8, 175, 0, 0, 1, 4, 0, 0, 0, 0, 0x6F458BFC),
    rec(8, 207, 19, 14, PM, PM, 51, 6, 0, 0, A_cBG),
    rec(8, 207, 19, 14, PM, PM, 51, 6, 0, 0, A_cART),
    rec(8, 175, 0, 0, 1, 4, 0, 0, 0, 0, 0x6F458CE4),
    rec(0)])
A_colel = put('elem4003', colel)
strip = b''.join([
    rec(8, 218, 0, 0, 2000),
    rec(21, 1090),
    rec(8, 189, 40, 220, 39, 2000, 7, 7, 0, 0, A_sPM),
    rec(21, 1100),
    rec(8, 189, 40, 220, 39, 2000, 7, 7, 0, 0, A_sBG),
    rec(8, 189, 40, 220, 39, 2000, 7, 7, 0, 0, A_sART),
    rec(21, 1099),
    rec(8, 190, 21, 206, 39, 1091),
    rec(8, 191, 40, 220, 39, 2000, 0, 7, 0, 0, A_sPM),
    rec(21, 1100),
    rec(8, 191, 40, 220, 39, 2000, 0, 7, 0, 0, A_sBG),
    rec(8, 191, 40, 220, 39, 2000, 0, 7, 0, 0, A_sART),
    rec(21, 1099),
    rec(8, 217, 3, 213, 296, 213, 2000, 0, 511, 2047, 0x6F41F8B4),
    rec(8, 185, 156, 187, 0, 0, 2000, 13, 511, 767, A_txt),
    rec(0)])
A_strip = put('elem593', strip)
END = cur[0]
assert END <= 0x6F33C800 and all(x == 0xFF for x in b[BASE - B:END - B])

# ---- stock edits ----
edits = [
    (SD + 0, I(13), I(n + 1), 'screen 39: 13 -> 14 states'),
    (SD + 8, I(0x6F4772A4), I(A_st), 'screen 39: state table'),
    (SD + 12, I(0x6F4775F0), I(A_p3), 'screen 39: item->state list (p3)'),
    (0x6F4775BC + 40, I(0x6F477548), I(A_smap), 'screen 39 template: state map'),
    (GR + 4, I(0x6F47757C), I(A_items), 'LC group: items'),
    (GR + 8, I(12), I(n), 'LC group: 12 -> 13 items'),
    (GR + 12, I(0x6F477594), I(A_flags), 'LC group: flags'),
    (0x6F36CEFA, I(0x6F461E62), I(A_col), 'sub-op 103 table 43 (LC right column) -> copy + 174'),
    (R45 + 12, H(13), H(14), 'element 4645 kind-11 list count'),
    (R45 + 20, I(0x6F458C18), I(A_l45), 'element 4645 kind-11 list -> copy + (174,4646)'),
    (R48 + 12, H(13), H(14), 'element 4648 kind-11 list count'),
    (R48 + 20, I(0x6F458D0A), I(A_l48), 'element 4648 kind-11 list -> copy + (174,593)'),
    (ET + 4 * COL_ID, I(0x6F45A2F0), I(A_colel), 'element 4003 (free) -> PICTURE MODE right-column icon'),
    (ET + 4 * STRIP_ID, I(0x6F3FE6D8), I(A_strip), 'element 593 (pop-up of dormant row 265) -> PICTURE MODE strip + value text'),
]
for a, old, new, _ in edits: assert b[a - B:a - B + len(old)] == old, hex(a)

if __name__ == '__main__':
    print('new data %#x-%#x (%d B)' % (BASE, END, END - BASE))
    for k, (a, blob) in data.items(): print('  %-12s %#x off %#x %4d B  %s' % (k, a, a - B, len(blob), blob.hex() if len(blob) <= 64 else blob[:32].hex() + '...'))
    for a, old, new, note in edits: print('%#x off %#08x  %s -> %s  %s' % (a, a - B, old.hex(), new.hex(), note))
