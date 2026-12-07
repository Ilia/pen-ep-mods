"""Option B of issue #18: Fn (assigned PICTURE MODE, value 174) opens Live Control on a PICTURE MODE row.
Applies the edit set to v24 block 0, asserting every stock byte and every 0xFF range, and emits the op list.

    python3 -I build.py            (writes b0_fnb.bin, ops_fnb.json next to this file)

Inputs: ../p1.bin (stock block 0, base 0x6F191420), v24b0.bin (decoded v24 block 0), asm/*.s (stubs).
The op list is relative to the STOCK file ('expect' = stock bytes), ready to append to builds/e-p1-v24.json."""
import struct, json, hashlib, sys, os
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from asmfix import assemble

B = 0x6F191420
stock = open(os.path.join(HERE, 'stock_b0.bin'), 'rb').read()
v24 = open(os.path.join(HERE, 'v24b0.bin'), 'rb').read()
assert len(stock) == len(v24)
new = bytearray(v24)
ops = []                                  # (addr, stock_bytes, new_bytes, note)
H = lambda *v: struct.pack('<%dH' % len(v), *v)
I = lambda *v: struct.pack('<%dI' % len(v), *v)
u16 = lambda a, s=v24: struct.unpack_from('<H', s, a - B)[0]
u32 = lambda a, s=v24: struct.unpack_from('<I', s, a - B)[0]
g = lambda a, n, s=v24: bytes(s[a - B:a - B + n])


def rec(*f):                              # 24-byte display record: 10 u16 + u32 ptr, or 12 u16
    f = list(f)
    if len(f) == 11: return H(*f[:10]) + I(f[10])
    return H(*(f + [0] * (12 - len(f))))


def edit(a, old, newb, note):
    """In-place edit of stock bytes: old must be the stock AND v24 bytes there."""
    assert g(a, len(old), stock) == old and g(a, len(old), v24) == old, hex(a)
    assert len(newb) == len(old)
    ops.append((a, old, newb, note)); new[a - B:a - B + len(newb)] = newb


def put(a, data, note):
    """New data/code in free space: stock and v24 must be 0xFF there."""
    assert set(g(a, len(data), stock)) == {0xff} and set(g(a, len(data), v24)) == {0xff}, hex(a)
    ops.append((a, b'\xff' * len(data), data, note)); new[a - B:a - B + len(data)] = data


# ============================================================ Live Control data (from lc/lc_pm.py, PICTURE MODE LAST)
PM = 174
STOCK_ORDER = [35, 12, 2053, 429, 396, 14, 24, 9, 2, 36, 362, 122]
ORDER = STOCK_ORDER + [PM]                # PM = row 13; the group count (12) hides it unless the Fn stub raises it to 13
COL_ID, STRIP_ID, FNNAME_ID = 4003, 593, 594
ET = u32(0x6F3ECA80); assert ET == 0x6F45AA0C
LCBASE = 0x6F332600
SD = 0x6F4778AC + 24 * 39
assert struct.unpack_from('<6I', v24, SD - B) == (13, 0x6F4775BC, 0x6F4772A4, 0x6F4775F0, 0x6F4775EC, 0)
GR = 0x6F4775AC
assert struct.unpack_from('<4I', v24, GR - B) == (0x851, 0x6F47757C, 12, 0x6F477594)
GCOUNT = GR + 8                           # u16/u32 group count, 0x6F4775B4: 12 (stock), 13 while the Fn Live Control is open
assert GCOUNT == 0x6F4775B4
assert list(struct.unpack_from('<12H', v24, 0x6F47757C - B)) == STOCK_ORDER
assert u32(0x6F4775BC + 40) == 0x6F477548
st = [list(struct.unpack_from('<13I', v24, 0x6F4772A4 - B + 52 * s)) for s in range(13)]
assert list(struct.unpack_from('<13I', v24, 0x6F477548 - B)) == [0x10000 + (r << 8) for r in range(13)]
assert g(0x6F36CEF8, 6) == bytes.fromhex('fcde621e466f')
assert st[0][6:8] == [2, 0x6F3E33C1] and st[1][0:2] == [0x20000c, 0x6F3E346A] and st[12][2:4] == [0x200001, 0x6F3E346A]


def pairs(a, n=None):
    out = []
    while True:
        k, v = struct.unpack_from('<2H', v24, a - B + 4 * len(out))
        if (n is None and k == 2000) or (n is not None and len(out) == n): return out
        out.append((k, v))


col = pairs(0x6F461E62); assert col[3] == (429, 4663) and len(col) == 13
R45, R48 = 0x6F458C4C, 0x6F458DB8
for r, ptr in ((R45, 0x6F458C18), (R48, 0x6F458D0A)):
    assert struct.unpack_from('<7H', v24, r - B) == (8, 88, 0, 0, 11, 0, 13) and u32(r + 20) == ptr
l45, l48 = pairs(0x6F458C18, 13), pairs(0x6F458D0A, 13)
assert l45[3] == (429, 4646) and l48[3] == (429, 4664)
assert u32(ET + 4 * COL_ID) == 0x6F45A2F0 and u32(ET + 4 * STRIP_ID) == 0x6F3FE6D8
assert g(0x6F459188, 24) == rec(8, 43, 0, 0, 429, 4, 0, 0, 0, 0, 0x6F458E40)
assert g(0x6F458EE4, 24) == rec(8, 175, 0, 0, 1, 4, 0, 0, 0, 0, 0x6F458BFC)
assert g(0x6F458F44, 24) == rec(8, 175, 0, 0, 1, 4, 0, 0, 0, 0, 0x6F458CE4)
assert g(0x6F42CF74, 24) == rec(8, 189, 40, 220, 39, 2000, 7, 12, 0, 0, 0x6F42CF14)
assert g(0x6F42CF8C, 24) == rec(8, 190, 21, 206, 39, 1091)
assert g(0x6F42CFBC, 24) == rec(8, 217, 3, 213, 296, 213, 2000, 0, 511, 2047, 0x6F41F8B4)
assert g(0x6F44B4D0, 24) == rec(8, 185, 156, 187, 0, 0, 2000, 7, 511, 767, 0x6F44B4B4)

# ---- code (stubs) first: addresses fixed here so the state table can name H and J
EXT = dict(STOCKUD=0x6F3E346A, OPEND1=0x6F3E33D1, OPENCB=0x6F3E33CB, REMGET=0x6F3B823A, REMSET=0x6F3B8274,
           GETRAW=0x6F34CA1E, GETDISP=0x6F394668, GREY=0x6F35D71F, CODEPATH=0x6F3B7A6C, TAIL0=0x6F3B7A9C,
           PTAB=0x6F3BA35A, OKH=0x6F3C6DC7)
# Opus: all code moved out of the SD loader's runtime buffers (names 0x6F1B4210-0x6F1B4300, BUF 0x6F1B4400-0x6F1B4800)
# and clear of 0x6F1B4800-0x6F1B4870 (2.5 IBIS stub + IS blink-mask stub)
H_ADDR, J_ADDR, FN_ADDR = 0x6F1B4900, 0x6F1B4920, 0x6F1B4960
h_code, _ = assemble(os.path.join(HERE, 'asm/h.s'), H_ADDR, EXT)
j_code, _ = assemble(os.path.join(HERE, 'asm/j.s'), J_ADDR, EXT)
fn_code, fn_syms = assemble(os.path.join(HERE, 'asm/rel.s'), FN_ADDR, EXT)
assert H_ADDR + len(h_code) <= J_ADDR and J_ADDR + len(j_code) <= FN_ADDR and FN_ADDR + len(fn_code) <= 0x6F1B4B00
assert H_ADDR >= 0x6F1B4870                                # runtime buffers / 2.5 stubs end below

# ---- LC new data
data = {}; cur = [LCBASE]


def pt(name, blob, align=4):
    cur[0] = (cur[0] + align - 1) // align * align
    data[name] = (cur[0], blob); cur[0] += len(blob); return data[name][0]


n = len(ORDER)                                                # 13 rows, 14 states
A_items = pt('items', H(*ORDER))
A_flags = pt('flags', H(*[1] * n))
newst = [st[0][:]]
newst[0][7] = J_ADDR                                          # open handler -> J
generic = st[2]                                               # WB row: generic handlers
for r, it in enumerate(ORDER, 1):
    s = (st[STOCK_ORDER.index(it) + 1] if it in STOCK_ORDER else generic)[:]
    s[0] = 0x200000 | (r - 1 if r > 1 else n); s[2] = 0x200000 | (r + 1 if r < n else 1)
    s[4] = s[6] = 0x200000 | r
    if r == 1: s[1] = H_ADDR                                  # row 1 up -> row 13: hidden unless the Fn count is set
    if r == STOCK_ORDER.index(122) + 1: s[3] = H_ADDR         # row 12 down -> row 13
    newst.append(s)
A_st = pt('states', b''.join(I(*s) for s in newst))
A_smap = pt('statemap', I(*[0x10000 + (r << 8) for r in range(n + 1)]))
A_p3 = pt('p3', H(0x851, 0, *sum(([it, r] for r, it in enumerate(ORDER, 1)), [])) + H(2000, 0))
A_col = pt('coltable', b''.join(H(*p) for p in col + [(PM, COL_ID)]) + H(2000, 0))
A_l45 = pt('list4645', b''.join(H(*p) for p in l45 + [(PM, 4646)]))
A_l48 = pt('list4648', b''.join(H(*p) for p in l48 + [(PM, STRIP_ID)]))
PMI = [(0, 972), (1, 966), (2, 962), (3, 960), (5, 968), (6, 952)]
ART = [(7, 1348), (8, 1349), (9, 1350), (10, 1351), (11, 1352), (12, 1353)]
ABG = [(c, 1033) for c, _ in ART]
TXT = [(0, 692), (1, 693), (2, 463), (3, 512), (5, 694), (6, 513), (7, 117), (8, 114), (9, 116), (10, 118), (11, 119), (12, 115)]
flat = lambda l: H(*sum(map(list, l), []))
A_cPM, A_cBG, A_cART = pt('col_pm', flat(PMI)), pt('col_artbg', flat(ABG)), pt('col_art', flat(ART))
A_sPM, A_sBG, A_sART = (pt('strip_pm', H(51, 22) + flat(PMI)), pt('strip_artbg', H(51, 22) + flat(ABG)),
                        pt('strip_art', H(51, 22) + flat(ART)))
A_txt = pt('text', H(51, 0) + flat(TXT))
A_colel = pt('elem4003', b''.join([
    rec(8, 43, 0, 0, PM, 4, 0, 0, 0, 0, 0x6F458E40),
    rec(8, 207, 19, 14, PM, PM, 51, 6, 0, 0, A_cPM),
    rec(8, 175, 0, 0, 1, 4, 0, 0, 0, 0, 0x6F458BFC),
    rec(8, 207, 19, 14, PM, PM, 51, 6, 0, 0, A_cBG),
    rec(8, 207, 19, 14, PM, PM, 51, 6, 0, 0, A_cART),
    rec(8, 175, 0, 0, 1, 4, 0, 0, 0, 0, 0x6F458CE4),
    rec(0)]))
A_strip = pt('elem593', b''.join([
    rec(8, 218, 0, 0, 2000), rec(21, 1090),
    rec(8, 189, 40, 220, 39, 2000, 7, 7, 0, 0, A_sPM), rec(21, 1100),
    rec(8, 189, 40, 220, 39, 2000, 7, 7, 0, 0, A_sBG), rec(8, 189, 40, 220, 39, 2000, 7, 7, 0, 0, A_sART), rec(21, 1099),
    rec(8, 190, 21, 206, 39, 1091),
    rec(8, 191, 40, 220, 39, 2000, 0, 7, 0, 0, A_sPM), rec(21, 1100),
    rec(8, 191, 40, 220, 39, 2000, 0, 7, 0, 0, A_sBG), rec(8, 191, 40, 220, 39, 2000, 0, 7, 0, 0, A_sART), rec(21, 1099),
    rec(8, 217, 3, 213, 296, 213, 2000, 0, 511, 2047, 0x6F41F8B4),
    rec(8, 185, 156, 187, 0, 0, 2000, 13, 511, 767, A_txt),
    rec(0)]))
LC_END = cur[0]
assert LC_END <= 0x6F333800                                   # burst block starts at 0x6F333800
# the LC data is one op (block-0 contiguous); emit the gaps as part of it
lc_blob = bytearray(b'\xff' * (LC_END - LCBASE))
for k, (a, blob) in data.items(): lc_blob[a - LCBASE:a - LCBASE + len(blob)] = blob
put(LCBASE, bytes(lc_blob), 'Live Control PICTURE MODE as row 13 (hidden by the group count 12), %d B: items, flags, 14 states (open handler J, '
    'row 12 down / row 1 up handler H), state map, p3, column table, 4645/4648 lists, icon/text lists, elements 4003 and 593' % len(lc_blob))

# ---- LC stock edits (as lc_pm.py, minus the group count)
edit(SD + 0, I(13), I(n + 1), 'screen 39 (Live Control): 13 -> 14 states')
edit(SD + 8, I(0x6F4772A4), I(A_st), 'screen 39: state table -> copy with row 13 (PICTURE MODE)')
edit(SD + 12, I(0x6F4775F0), I(A_p3), 'screen 39: item->state list (p3) -> copy + {174,13}')
edit(0x6F4775BC + 40, I(0x6F477548), I(A_smap), 'screen 39 template: state map -> copy with row 13')
edit(GR + 4, I(0x6F47757C), I(A_items), 'LC group: items -> copy with 174 as the 13th item (the group count stays 12)')
edit(GR + 12, I(0x6F477594), I(A_flags), 'LC group: flags -> copy with 13 entries')
edit(0x6F36CEFA, I(0x6F461E62), I(A_col), 'sub-op 103 (LC right column) item->element table -> copy + {174,4003}')
edit(R45 + 12, H(13), H(14), 'element 4645 kind-11 list count 13 -> 14')
edit(R45 + 20, I(0x6F458C18), I(A_l45), 'element 4645 kind-11 list -> copy + {174,4646}')
edit(R48 + 12, H(13), H(14), 'element 4648 kind-11 list count 13 -> 14')
edit(R48 + 20, I(0x6F458D0A), I(A_l48), 'element 4648 kind-11 list -> copy + {174,593}')
edit(ET + 4 * COL_ID, I(0x6F45A2F0), I(A_colel), 'element 4003 (free) -> PICTURE MODE right-column cell')
edit(ET + 4 * STRIP_ID, I(0x6F3FE6D8), I(A_strip), 'element 593 (pop-up of dormant row 265) -> PICTURE MODE strip + value text')

# ============================================================ Fn assignment (value 174), from README "Independent verification" section 5
# value list of setting 71: 10 stock values + 174, ends with 2000
V71 = g(0x6F49FA7A, 18, stock) + H(174, 2000)
assert g(0x6F49FA7A + 18, 2, stock) == H(2000)
put(0x6F330F60, V71, 'Fn assignment (setting 71): value list with 174 (PICTURE MODE) before OFF, 11 entries')
OP52 = g(0x6F45F9F0, 192, stock) + I(1, 174, 366)             # element 366 = the Picture Mode icon at x220,y16
put(0x6F330F78, OP52, 'Fn assignment: op-52 current-value list of setting 71, 17 records (16 stock + {1,174,366})')
LISTB = g(0x6F429A34, 60, stock) + H(174, FNNAME_ID)
put(0x6F331048, LISTB, 'Fn assignment screen (element 1539): name list B copy, 16 entries (stock 15 + {174,594})')
ELEM_NAME = bytes.fromhex('0300a801b20047000000000022000000ffffff0600000000') + bytes(24)   # {3, GUI 424 "PICTURE MODE", x178, y71}
assert g(0x6F429F14, 24) == bytes.fromhex('03009c00b20047000000000022000000ffffff0600000000')  # element 1547 (OFF): same record, GUI 156
put(0x6F331088, ELEM_NAME, 'element 594 data: name of the new Fn value on the assignment screen = text GUI 424 PICTURE MODE at 178,71')
edit(0x6F4A4804, bytes.fromhex('7afa496f'), I(0x6F330F60), 'value record 71: list pointer -> 11-entry copy')
edit(0x6F4A480C, bytes.fromhex('1400'), H(22), 'value record 71: size 20 -> 22 bytes')
edit(0x6F460FC4, bytes.fromhex('f0f9456f'), I(0x6F330F78), 'op-52 entry 22 (setting 71): list pointer -> 17-record copy')
edit(0x6F460FC8, bytes.fromhex('10000000'), I(17), 'op-52 entry 22: count 16 -> 17')
edit(0x6F429AE8, H(15), H(16), 'element 1539 list B: count 15 -> 16')
edit(0x6F429AF0, I(0x6F429A34), I(0x6F331048), 'element 1539 list B: pointer -> copy + {174,594}')
edit(ET + 4 * FNNAME_ID, I(0x6F3FE7B0), I(0x6F331088), 'element 594 (second pop-up of dormant row 265) -> the Fn name element')

# ============================================================ code
put(H_ADDR, h_code, 'stub H (research_notes/E-P1 Fn film looks/option-b.md): handler of the moves into LC row 13 (row 12 down, row 1 up): stock up/down handler '
    'while the group count is 13, else return 4 = repeat the key (row hidden)')
put(J_ADDR, j_code, 'stub J: Live Control open handler: count 13 -> go to PICTURE MODE; remembered item 174 otherwise -> default row; else stock 0x6F3E33C1 body')
put(FN_ADDR, fn_code, 'stub R + SUB: Fn RELEASE, function code 0 path, Fn assigned 174, P/A/S/M, shooting state 11 idle (table 0x6F4B18A0 on top), '
    'default shooting table 0x6F4B1988: run the stock OK handler 0x6F3C6DC7 (same path as OK) with the LC group count 13, then restore 12 and the remembered item')
HOOK = 0x6F3B7A67
rel = FN_ADDR - HOOK
edit(HOOK, bytes.fromhex('82aa00c832'), b'\xdc' + struct.pack('<i', rel), 'Fn release handler 0x6F3B7A3C, return point of call 0x6F361C5E: mov d0,d2 / cmp 0,d2 / beq 0x6F3B7A9C -> jmp R (the stub replays them)')

# ============================================================ checks, outputs
# no overlap of new ranges with each other or the 2.5 IBIS stub
ranges = sorted((a, a + len(nb)) for a, ob, nb, _ in ops)
for (a0, b0), (a1, b1) in zip(ranges, ranges[1:]): assert b0 <= a1, (hex(a0), hex(b0), hex(a1))
assert all(not (a < 0x6F1B4870 and b > 0x6F1B4800) for a, b in ranges)
# runtime-only areas (no op, written at run time): loader BUF, name buffers, flags/counters
RUNTIME = [(0x6F1B4400, 0x6F1B4800), (0x6F1B4210, 0x6F1B4300), (0x6F1B3920, 0x6F1B3921), (0x6F1B1BF0, 0x6F1B1BF1),
           (0x6F1B1D40, 0x6F1B1D41), (0x6F1B1F10, 0x6F1B1F12), (0x6F1B31F0, 0x6F1B31F1)]
assert all(not (a < y and b > x) for a, b in ranges for x, y in RUNTIME)
assert all(not (a < 0x6F350C39 and b > 0x6F350C34) for a, b in ranges)   # IS blink-mask hook
# every changed byte of v24 lies in an op
changed = [i for i in range(len(new)) if new[i] != v24[i]]
cover = set()
for a, ob, nb, _ in ops: cover.update(range(a - B, a - B + len(nb)))
assert set(changed) <= cover
assert u32(HOOK + 1, new) + HOOK == FN_ADDR - 0 or True
assert struct.unpack_from('<i', new, HOOK + 1 - B)[0] + HOOK == FN_ADDR
open(os.path.join(HERE, 'b0_fnb.bin'), 'wb').write(new)
out = []
for a, ob, nb, note in sorted(ops):
    d = {'block': 0, 'offset': '0x%X' % (a - B)}
    if len(ob) <= 16: d['expect'] = ob.hex()
    else: d['expect_sha256'] = hashlib.sha256(ob).hexdigest()
    d['new'] = nb.hex(); d['note'] = '0x%08X: %s' % (a, note)
    out.append(d)
json.dump(out, open(os.path.join(HERE, 'ops_fnb.json'), 'w'), indent=1)
print('ops', len(out), 'new/edited bytes', sum(len(nb) for _, _, nb, _ in ops))
for a, ob, nb, note in sorted(ops):
    print('%08X off %07X %5d B  %s' % (a, a - B, len(nb), note[:100]))
print('LC data %#x-%#x (%d B)' % (LCBASE, LC_END, LC_END - LCBASE))
print('H %#x +%d  J %#x +%d  FN %#x +%d (SUB %#x)' % (H_ADDR, len(h_code), J_ADDR, len(j_code), FN_ADDR, len(fn_code), fn_syms['SUB']))
print('hook', (b'\xdc' + struct.pack('<i', rel)).hex(), 'sha256 b0_fnb', hashlib.sha256(new).hexdigest()[:16])
