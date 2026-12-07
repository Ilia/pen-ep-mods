"""Icons + help text for Fn FUNCTION = PICTURE MODE, on top of builds/e-p1-v25-rc3.json. Writes ops_icons.json (new ops only),
checks them against rc3 (no byte touched twice, every stock byte asserted) and with tools/make.apply/verify."""
import sys, json, struct, hashlib
sys.path.insert(0, '/Users/ilia/Source/firmware/camera/code/firmware/tools'); sys.path.insert(0, '.')
from pathlib import Path
import make
from oe import unpack
from asmfix import assemble
R = Path('/Users/ilia/Source/firmware/camera/code/firmware'); BASE = 0x6F191420
spec = json.load(open(R / 'builds/e-p1-v25-rc3.json'))
stock = (R / 'firmware' / spec['stock']).read_bytes()
SB = [b.code for b in unpack(stock)[0]]
B0, B1 = SB[0], SB[1]
def a2o(a): return a - BASE
def rd0(a, n): return B0[a2o(a):a2o(a) + n]
def u16(a): return struct.unpack('<H', rd0(a, 2))[0]
def u32(a): return struct.unpack('<I', rd0(a, 4))[0]
P = lambda v: struct.pack('<I', v)
ICON = 1348                # GUI id of the ART 1 (POP ART, mode code 70) icon (owner's choice); 966 = NATURAL's Picture Mode icon; swap here to change it
EL = 0x6F45AA0C            # element pointer table, 4 B per id
ops = []
def put(block, off, new, note, src=None):
    code = SB[block]
    op = {'block': block, 'offset': hex(off)}
    if isinstance(new, list):                    # parts: bytes = literal, (srcoff, length) = copy of stock block
        parts = [{'hex': x.hex()} if isinstance(x, bytes) else {'copy': hex(x[0]), 'length': x[1]} for x in new]
        n = sum(len(x) if isinstance(x, bytes) else x[1] for x in new)
        ex = bytes(code[off:off + n]); op['parts'] = parts
    else:
        ex = bytes(code[off:off + len(new)]); op['new'] = new.hex()
    if len(ex) <= 32: op['expect'] = ex.hex()
    else: op['expect_sha256'] = hashlib.sha256(ex).hexdigest()
    op['note'] = note
    ops.append(op); return op
def put0(addr, new, note): return put(0, a2o(addr), new, note)
def edit0(addr, old, new, note):
    assert rd0(addr, len(old)) == old, (hex(addr), rd0(addr, len(old)).hex(), old.hex())
    put0(addr, new, note)
def ffcheck(addr, n): assert rd0(addr, n) == b'\xff' * n, hex(addr)

# ---- new data in the free region 0x6F334098-0x6F33C800 (all 0xFF in stock and rc3, nothing refers to it), low end only
D_ICON, D_DESC, D_LA, D_LC, D_KEY = 0x6F334100, 0x6F334130, 0x6F334160, 0x6F334190, 0x6F3341D0
e1574, e1561 = rd0(u32(EL + 4 * 1574), 24), rd0(u32(EL + 4 * 1561), 24)
icon = bytearray(e1574); struct.pack_into('<H', icon, 2, ICON)               # {3, GUI, 58, 71}: the picker's left icon
desc = bytearray(e1561); struct.pack_into('<H', desc, 2, 406)                # {3, GUI 406 = text 350, 44, 108}: the help text
assert struct.unpack('<4H', bytes(icon[:8])) == (3, ICON, 58, 71) and struct.unpack('<4H', bytes(desc[:8])) == (3, 406, 44, 108)
for a, n in ((D_ICON, 48), (D_DESC, 48), (D_LA, 44), (D_LC, 64)): ffcheck(a, n)
put0(D_ICON, bytes(icon) + bytes(24), 'element 596 (new Fn-picker element, was a dormant value element of setting 265): {3, GUI %d ART 1 icon, x58, y71} = the left icon of stock 1574, then the end record' % ICON)
put0(D_DESC, bytes(desc) + bytes(24), 'element 595 (new Fn-picker element, was a dormant value element of setting 265): {3, GUI 406 = text 350, x44, y108} = the help text of stock 1561, then the end record')
LA, LC = 0x6F429A0C, 0x6F429A70
put0(D_LA, [(a2o(LA), 40), struct.pack('<HH', 174, 596)], 'Fn picker list A (icons, element 1539): stock 10 entries + {174,596}')
put0(D_LC, [(a2o(LC), 60), struct.pack('<HH', 174, 595)], 'Fn picker list C (help texts, element 1539): stock 15 entries + {174,595}')
E1539 = u32(EL + 4 * 1539); RA, RC_ = E1539 + 24, E1539 + 72
assert u32(RA + 20) == LA and u32(RC_ + 20) == LC and u16(RA + 12) == 10 and u16(RC_ + 12) == 15
edit0(RA + 12, struct.pack('<H', 10), struct.pack('<H', 11), 'element 1539 list A: count 10 -> 11')
edit0(RA + 20, P(LA), P(D_LA), 'element 1539 list A: pointer -> copy + {174,596}')
edit0(RC_ + 12, struct.pack('<H', 15), struct.pack('<H', 16), 'element 1539 list C: count 15 -> 16')
edit0(RC_ + 20, P(LC), P(D_LC), 'element 1539 list C: pointer -> copy + {174,595}')
for i, a in ((595, D_DESC), (596, D_ICON)):
    old = u32(EL + 4 * i); assert old == {595: 0x6F3FE810, 596: 0x6F3FE840}[i] and struct.unpack('<8H', rd0(old, 16))[:2] == (8, 45) and struct.unpack('<H', rd0(old + 12, 2))[0] == 265
    edit0(EL + 4 * i, P(old), P(a), 'element table slot %d (dormant row 265 value element, referenced only by the op-52 list of setting 265) -> new Fn-picker element' % i)
# ---- menu row: icon for key 35 -> element 711, and the key function that maps Fn = 174 to key 35
e711 = u32(EL + 4 * 711); assert struct.unpack('<8H', rd0(e711, 16)) == (8, 45, 220, 16, 730, 0xFF00, 71, 1)
edit0(e711 + 8, struct.pack('<H', 730), struct.pack('<H', ICON), 'element 711 ({8,45,x220,y16, GUI, 0xFF00, item 71, 1}, key 35 of the Fn op-52 list, stock blank): GUI 730 -> %d ART 1 icon, bound to item 71 like every stock value icon' % ICON)
code, _ = assemble('asm/keyfn.s', D_KEY, dict(GETRAW=0x6F34CA1E))
ffcheck(D_KEY, len(code)); assert D_KEY + len(code) <= 0x6F334200
put0(D_KEY, code, 'key function for the op-52 entry of setting 71: Fn FUNCTION == 174 -> key 35 (list record {1,35,711}), else 65535 = stock default; frame as stock 0x6F363327')
ENT22 = 0x6F460E60 + 16 * 22
assert u16(ENT22) == 71 and u32(ENT22 + 12) == 0x6F36331E
edit0(ENT22 + 12, P(0x6F36331E), P(D_KEY), 'op-52 table entry 22 (setting 71): key function 0x6F36331E -> new key function')
# ---- help text: English text 350 (GUI 406), a duplicate of 349 that no element or code refers to, rewritten in place (100 B record)
T350 = 0x21DBE8
old = B1[T350:T350 + 100]; assert old[:4] == bytes.fromhex('14000100') and old[-2:] == b'\0\0'
L1, L2 = 'Fn opens PICTURE MODE:\r', 'pick mode or film look'
rec = b''.join(struct.pack('<HH', len(s), 1) + s.encode('utf-16-le') for s in (L1, L2)) + b'\0\0'
assert len(rec) == 100 and all(ord(c) < 128 for c in L1 + L2)
put(1, T350, rec, 'English text 350 (GUI 406; a duplicate of 349 with no user): "Fn opens PICTURE MODE:" / "pick mode or film look", in place, 100 of 100 B (help text of the new Fn FUNCTION value)')

json.dump(ops, open('ops_icons.json', 'w'), indent=1)
# ---- checks
base = json.loads(json.dumps(spec['ops']))
out, edits = make.apply(stock, base + ops)       # refuses a wrong expect or a byte touched twice
bad = make.verify(stock, out, edits)
out0, e0 = make.apply(stock, base)
print('verify failures:', bad); print('ops', len(ops), 'new bytes changed', len(edits) - len(e0))
nb = unpack(out)[0]; rb = unpack(out0)[0]
print('block0 diff vs rc3 (bytes):', sum(a != b for a, b in zip(nb[0].code, rb[0].code)), 'block1:', sum(a != b for a, b in zip(nb[1].code, rb[1].code)), 'block2/3:', sum(a != b for a, b in zip(nb[2].code, rb[2].code)), sum(a != b for a, b in zip(nb[3].code, rb[3].code)))
open('b0_icons.bin', 'wb').write(nb[0].code); open('b1_icons.bin', 'wb').write(nb[1].code)
print('sha256 file', hashlib.sha256(out).hexdigest())
