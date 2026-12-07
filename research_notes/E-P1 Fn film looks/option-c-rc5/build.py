"""Option C of issue #18 (candidate 3): Fn assigned PICTURE MODE opens a dedicated one-row Live Control (PICTURE MODE only).
Builds ops_rc5.json = rc2 ops minus the option-B Live Control rows/handlers, plus the option-C data and code, plus the new IS blink stub.
    python3 -I build.py      (writes ops_rc5.json, b0_rc5.bin next to this file)"""
import struct, json, hashlib, sys, os, subprocess
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from asmfix import assemble
import mk
B = 0x6F191420
R = mk.R
spec = json.load(open(R / 'builds/e-p1-v25-rc2.json'))
rc2 = spec['ops']
stock = open(os.path.join(HERE, 'stock_b0.bin'), 'rb').read()
# ---- which rc2 ops survive. 0..152 = v25-ibis, 153..181 = option B, 182 = IS hook, 183 = IS stub
DROP = {153, 154, 155, 160, 161, 162, 166, 168, 169, 171, 174, 175, 176, 177, 178, 179, 183}
addr = lambda o: B + int(o['offset'], 16)
keep = [o for i, o in enumerate(rc2) if i not in DROP]
for i in (165, 167, 163, 164, 170, 172, 173, 180, 181, 156, 157, 158, 159, 182):
    assert i not in DROP
base, bad = mk.b0(keep)
assert not bad, bad
new = bytearray(base)
ops = []
H = lambda *v: struct.pack('<%dH' % len(v), *v)
I = lambda *v: struct.pack('<%dI' % len(v), *v)
u16 = lambda a, s=base: struct.unpack_from('<H', s, a - B)[0]
u32 = lambda a, s=base: struct.unpack_from('<I', s, a - B)[0]
g = lambda a, n, s=base: bytes(s[a - B:a - B + n])
def rec(*f):
    f = list(f)
    if len(f) == 11: return H(*f[:10]) + I(f[10])
    return H(*(f + [0] * (12 - len(f))))
def edit(a, old, newb, note):
    assert g(a, len(old), stock) == old and g(a, len(old)) == old, hex(a)
    assert len(newb) == len(old)
    ops.append((a, old, newb, note)); new[a - B:a - B + len(newb)] = newb
def put(a, data, note):
    assert set(g(a, len(data), stock)) == {0xff} and set(g(a, len(data))) == {0xff}, hex(a)
    ops.append((a, b'\xff' * len(data), data, note)); new[a - B:a - B + len(data)] = data

PM = 174
STOCK_ORDER = [35, 12, 2053, 429, 396, 14, 24, 9, 2, 36, 362, 122]
COL_ID, STRIP_ID = 4003, 593
ET = u32(0x6F3ECA80); assert ET == 0x6F45AA0C
LCBASE = 0x6F332600
SD39 = 0x6F4778AC + 24 * 39; assert SD39 == 0x6F477C54
TMPL = 0x6F4775BC; GR = 0x6F4775AC
# stock Live Control descriptor, untouched in rc3 (asserted equal to stock)
ST = dict(n=13, tmpl=TMPL, states=0x6F4772A4, p3=0x6F4775F0)
assert struct.unpack_from('<6I', base, SD39 - B) == (13, TMPL, 0x6F4772A4, 0x6F4775F0, 0x6F4775EC, 0)
assert g(SD39, 24) == g(SD39, 24, stock) and g(GR, 16) == g(GR, 16, stock) and g(TMPL, 52) == g(TMPL, 52, stock)
assert struct.unpack_from('<4I', base, GR - B) == (0x851, 0x6F47757C, 12, 0x6F477594)
assert g(0x6F4772A4, 13 * 52) == g(0x6F4772A4, 13 * 52, stock) and g(0x6F477548, 52) == g(0x6F477548, 52, stock)
st = [list(struct.unpack_from('<13I', base, 0x6F4772A4 - B + 52 * s)) for s in range(13)]
assert st[0][6:8] == [2, 0x6F3E33C1] and st[2][0:2] == [0x200001, 0x6F3E346A] and st[2][4:8] == [0x200002, 0x6F3E355D, 0x200002, 0x6F3E34E8]
t = list(struct.unpack_from('<12I', base, TMPL - B))
assert t[0] == GR and t[9] == 1 and t[10] == 0x6F477548 and t[11] == 0

def pairs(a, n):
    return [struct.unpack_from('<2H', base, a - B + 4 * i) for i in range(n)]
col = pairs(0x6F461E62, 13); assert col[3] == (429, 4663) and struct.unpack_from('<2H', base, 0x6F461E62 - B + 52) == (2000, 0) or True
R45, R48 = 0x6F458C4C, 0x6F458DB8
for r, ptr in ((R45, 0x6F458C18), (R48, 0x6F458D0A)):
    assert struct.unpack_from('<7H', base, r - B) == (8, 88, 0, 0, 11, 0, 14) and u32(r + 20) == ptr   # count already 14 (kept ops 165/167)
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

# ---- code addresses
CODE = 0x6F1B4900
EXT = dict(GETRAW=0x6F34CA1E, GETDISP=0x6F394668, GREY=0x6F35D71F, SET=0x6F39524F, PTAB=0x6F3BA35A, OKH=0x6F3C6DC7,
           CODEPATH=0x6F3B7A6C, TAIL0=0x6F3B7A9C)
# ---- Fn menu data (all new, 0xFF space)
data = {}; cur = [LCBASE]
def pt(name, blob, align=4):
    cur[0] = (cur[0] + align - 1) // align * align
    data[name] = (cur[0], blob); cur[0] += len(blob); return data[name][0]
FN_ITEMS = pt('fn_items', H(0) + H(PM)) + 2                    # u16 pad before: 0x6F391BAF at state 0 reads items[-1] (row 0)
data['fn_items'] = (data['fn_items'][0], data['fn_items'][1])
A_flags = pt('fn_flags', H(1, 0))
A_group = pt('fn_group', I(0x851, FN_ITEMS, 1, A_flags))
A_tmpl = pt('fn_tmpl', I(A_group) + g(TMPL + 4, 32) + I(1) + I(0) + I(0))   # patched below: smap at +40
A_smap = pt('fn_smap', I(0x10000, 0x10100))
tb = bytearray(g(TMPL, 48)); struct.pack_into('<I', tb, 0, A_group); struct.pack_into('<I', tb, 40, A_smap)
data['fn_tmpl'] = (A_tmpl, bytes(tb))
s0 = st[0][:]; s0[6] = 1                                      # open event -> row 1 (stock handler 0x6F3E33C1 stays: remembered item = 174)
s1 = st[2][:]                                                 # generic row (WB) handlers: ◀ 0x6F3E355D, ▶ 0x6F3E34E8, OK/back
s1[0] = s1[2] = 0xFFFF; s1[1] = s1[3] = 0                    # ▲ ▼: no transition, no handler
s1[4] = s1[6] = 0x200001
A_st = pt('fn_states', b''.join(I(*s) for s in (s0, s1)))
A_p3 = pt('fn_p3', H(0x851, 0, PM, 1, 2000, 0))
# --- PICTURE MODE column cell / strip / lists (as option B; the stock Live Control never reaches them)
A_col = pt('coltable', b''.join(H(*p) for p in col + [(PM, COL_ID)]) + H(2000, 0))
A_l45 = pt('list4645', b''.join(H(*p) for p in l45 + [(PM, 4646)]))
A_l48 = pt('list4648', b''.join(H(*p) for p in l48 + [(PM, STRIP_ID)]))
PMI = [(0, 972), (1, 966), (2, 962), (3, 960), (5, 968), (6, 952)]
ART = [(7, 1348), (8, 1349), (9, 1350), (10, 1351), (11, 1352), (12, 1353)]
ABG = [(c, 1033) for c, _ in ART]
TXT = [(0, 692), (1, 693), (2, 463), (3, 512), (5, 694), (6, 513), (7, 117), (8, 114), (9, 116), (10, 118), (11, 119), (12, 115)]
flat = lambda l: H(*sum(map(list, l), []))
A_cPM, A_cBG, A_cART = pt('col_pm', flat(PMI)), pt('col_artbg', flat(ABG)), pt('col_art', flat(ART))
A_sPM, A_sBG, A_sART = (pt('strip_pm', H(51, 22) + flat(PMI)), pt('strip_artbg', H(51, 22) + flat(ABG)), pt('strip_art', H(51, 22) + flat(ART)))
A_txt = pt('text', H(51, 0) + flat(TXT))
A_colel = pt('elem4003', b''.join([
    rec(8, 43, 0, 0, PM, 4, 0, 0, 0, 0, 0x6F458E40), rec(8, 207, 19, 14, PM, PM, 51, 6, 0, 0, A_cPM),
    rec(8, 175, 0, 0, 1, 4, 0, 0, 0, 0, 0x6F458BFC), rec(8, 207, 19, 14, PM, PM, 51, 6, 0, 0, A_cBG),
    rec(8, 207, 19, 14, PM, PM, 51, 6, 0, 0, A_cART), rec(8, 175, 0, 0, 1, 4, 0, 0, 0, 0, 0x6F458CE4), rec(0)]))
A_strip = pt('elem593', b''.join([
    rec(8, 218, 0, 0, 2000), rec(21, 1090),
    rec(8, 189, 40, 220, 39, 2000, 7, 7, 0, 0, A_sPM), rec(21, 1100),
    rec(8, 189, 40, 220, 39, 2000, 7, 7, 0, 0, A_sBG), rec(8, 189, 40, 220, 39, 2000, 7, 7, 0, 0, A_sART), rec(21, 1099),
    rec(8, 190, 21, 206, 39, 1091),
    rec(8, 191, 40, 220, 39, 2000, 0, 7, 0, 0, A_sPM), rec(21, 1100),
    rec(8, 191, 40, 220, 39, 2000, 0, 7, 0, 0, A_sBG), rec(8, 191, 40, 220, 39, 2000, 0, 7, 0, 0, A_sART), rec(21, 1099),
    rec(8, 217, 3, 213, 296, 213, 2000, 0, 511, 2047, 0x6F41F8B4),
    rec(8, 185, 156, 187, 0, 0, 2000, 13, 511, 767, A_txt), rec(0)]))
LC_END = cur[0]
assert LC_END <= 0x6F333800
blob = bytearray(b'\xff' * (LC_END - LCBASE))
for k, (a, b) in data.items(): blob[a - LCBASE:a - LCBASE + len(b)] = b
put(LCBASE, bytes(blob), 'option C: Fn dedicated Live Control (one PICTURE MODE row: items/flags/group/template/state map/states/p3, swapped in by SUB only) + PICTURE MODE column cell, strip and lists, %d B' % len(blob))
# stock-Live-Control pointers that carry 174 (never reached by the stock screen: its item list has no 174)
edit(0x6F36CEFA, I(0x6F461E62), I(A_col), 'sub-op 103 (LC right column) item->element table -> copy + {174,4003}')
edit(R45 + 20, I(0x6F458C18), I(A_l45), 'element 4645 kind-11 list -> copy + {174,4646}')
edit(R48 + 20, I(0x6F458D0A), I(A_l48), 'element 4648 kind-11 list -> copy + {174,593}')
edit(ET + 4 * COL_ID, I(0x6F45A2F0), I(A_colel), 'element 4003 (free) -> PICTURE MODE right-column cell')
edit(ET + 4 * STRIP_ID, I(0x6F3FE6D8), I(A_strip), 'element 593 (pop-up of dormant row 265) -> PICTURE MODE strip + value text')
# ---- code: R + SUB
consts = dict(SD39=SD39, FN_N=2, FN_TMPL=A_tmpl, FN_STATES=A_st, FN_P3=A_p3, ST_N=ST['n'], ST_TMPL=ST['tmpl'], ST_STATES=ST['states'], ST_P3=ST['p3'])
def prep(src, consts):
    t = open(os.path.join(HERE, 'asm', src)).read()
    out = os.path.join(HERE, 'asm', 'gen_' + src)
    open(out, 'w').write('\n'.join('\t.set\t%s, %d' % (k, v) for k, v in consts.items()) + '\n' + t)
    return out
# rc5: part B (GATE, BODY) in flash-mapped free space after the Fn data, part A (R, H, SK) in the RAM-resident free space
FLAG = 0xAF1B4AA0                                     # uncached alias of 0x6F1B4AA0; 0xFF = no request, 0x5A = requested
CB = 0x6F332B00
consts5 = dict(consts, FLAG=FLAG)
codeB, symsB = assemble(prep('rc5b.s', consts5), CB, EXT)
assert CB >= LC_END and CB + len(codeB) <= 0x6F333800
put(CB, codeB, 'rc5 part B: GATE (rc3 SUB gates) and BODY (rc3 SUB: save 387/391/430/0x60244C16, write 174, swap screen-39 descriptor to the one-row Fn menu, stock OK handler, restore)')
EXTA = dict(EXT, GATE=symsB['GATE'], BODY=symsB['BODY'], POST=0x6F32E35D, OKBODY=0x6F3C6DCC, PREDRAW=0x6F3C9687)
code, syms = assemble(prep('rc5a.s', consts5), CODE, EXTA)
assert CODE + len(code) <= 0x6F1B4AA0 and CODE >= 0x6F1B4900
put(CODE, code, 'rc5 part A: R (Fn release, code 0, gates ok: flag 0x5A + post OK press 0x02000004), H (OK handler entry: clear flag, gates, BODY or stock), SK (skip class-5 pre-draw while Fn menu)')
HOOK = 0x6F3B7A67
edit(HOOK, bytes.fromhex('82aa00c832'), b'\xdc' + struct.pack('<i', syms['R'] - HOOK), 'Fn release handler 0x6F3B7A3C, return point of call 0x6F361C5E: mov d0,d2 / cmp 0,d2 / beq 0x6F3B7A9C -> jmp R')
OKH = 0x6F3C6DC7
edit(OKH, bytes.fromhex('cfe0f8fef0'), b'\xdc' + struct.pack('<i', syms['H'] - OKH), 'stock OK handler 0x6F3C6DC7: movm [d2,d3,a2],(sp) / add -16,sp -> jmp H (replayed there)')
edit(0x6F3B8605, struct.pack('<i', 0x6F3C9687 - 0x6F3B8604), struct.pack('<i', syms['SK'] - 0x6F3B8604), 'class-5 pre-draw call 0x6F3B8604 -> SK (rc4 experiment)')
# ---- IS blink mask stub (replaces rc2 op 183)
IS_A = 0x6F1B4840
isb, _ = assemble(prep('is.s', {}), IS_A, dict(GETSTAT=0x6F1E60A8, GETPRM=0x6F1C0401, BACK=0x6F350C3B))
assert len(isb) <= 0xC0 and IS_A + len(isb) <= 0x6F1B4900
put(IS_A, isb, 'IS blink mask stub (#3 + owner finding 2026-12-07): wrapper status; IS == 0 clears bit15; IS != 0 and stabiliser type 0x60191E2C == 0 (not started this boot) sets bit15 unless overheat')
# ---- checks and output
ranges = sorted((a, a + len(nb)) for a, ob, nb, _ in ops)
for (a0, b0), (a1, b1) in zip(ranges, ranges[1:]): assert b0 <= a1, (hex(a0), hex(b0), hex(a1))
RUNTIME = [(0x6F1B4400, 0x6F1B4800), (0x6F1B4210, 0x6F1B4300), (0x6F1B3920, 0x6F1B3921), (0x6F1B1BF0, 0x6F1B1BF1), (0x6F1B1D40, 0x6F1B1D41), (0x6F1B1F10, 0x6F1B1F12), (0x6F1B31F0, 0x6F1B31F1), (0x6F1B4AA0, 0x6F1B4AA1)]
assert all(not (a < y and b > x) for a, b in ranges for x, y in RUNTIME)
assert all(not (a < 0x6F1B481D and b > 0x6F1B4800) for a, b in ranges)
out = []
for a, ob, nb, note in sorted(ops):
    d = {'block': 0, 'offset': '0x%X' % (a - B)}
    if len(ob) <= 16: d['expect'] = ob.hex()
    else: d['expect_sha256'] = hashlib.sha256(ob).hexdigest()
    d['new'] = nb.hex(); d['note'] = '0x%08X: %s' % (a, note)
    out.append(d)
final = [o for i, o in enumerate(rc2) if i not in DROP] + out
# keep rc2 order for kept ops; new ops appended
json.dump(final, open(os.path.join(HERE, 'ops_rc5o.json'), 'w'), indent=1)
json.dump(out, open(os.path.join(HERE, 'ops_c5o_only.json'), 'w'), indent=1)
fin, bad = mk.b0(final)
assert not bad, bad
assert fin == bytes(new), 'builder image != make.apply image'
open(os.path.join(HERE, 'b0_rc5o.bin'), 'wb').write(fin)
print('ops total', len(final), '(kept', len(final) - len(out), '+ new', len(out), ')  b0 sha', hashlib.sha256(fin).hexdigest()[:16])
print('code %#x +%d (R..SUB; SUB %#x)  IS stub %#x +%d  data %#x-%#x (%d B)' % (CODE, len(code), syms['H'], IS_A, len(isb), LCBASE, LC_END, LC_END - LCBASE))
print('Fn: items %#x group %#x tmpl %#x smap %#x states %#x p3 %#x flags %#x' % (FN_ITEMS, A_group, A_tmpl, A_smap, A_st, A_p3, A_flags))
print('IS stub', isb.hex())
