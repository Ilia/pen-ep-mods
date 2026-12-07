"""Extra option-C checks (independent of fnc/test_nav.py) on fnc/b0_rc3.bin vs stock. python3 -I test_nav_opus.py"""
import struct, re, subprocess
F = '/private/tmp/claude-501/-Users-ilia-Source-shuttertime-marketing/5869423d-1ecb-4f20-98bf-3f8149e0a18a/scratchpad/fnc/'
OBJ = '/Users/ilia/Source/firmware/camera/code/firmware/build/toolchain/bin/mn10300-elf-objdump'
B = 0x6F191420
new = open(F + 'b0_rc3.bin', 'rb').read(); stock = open(F + 'stock_b0.bin', 'rb').read()
u16 = lambda d, a: struct.unpack_from('<H', d, a - B)[0]
u32 = lambda d, a: struct.unpack_from('<I', d, a - B)[0]
def dis(d, a, b):
    open('/tmp/x', 'wb') if False else None
    p = F + ('b0_rc3.bin' if d is new else 'stock_b0.bin')
    out = subprocess.run([OBJ, '-D', '-b', 'binary', '-m', 'am33-2', '--adjust-vma=%#x' % B, '--start-address=%#x' % a,
                          '--stop-address=%#x' % b, p], capture_output=True, text=True).stdout
    return [l.split('\t') for l in out.splitlines() if re.match(r'\s*[0-9a-f]{8}:\t', l) and len(l.split('\t')) > 2]
SD = 0x6F4778AC + 24 * 39
# 1. screen table 0x6F4BDF30: group 0x851 key 0 -> descriptor 39, key 1 (setting 65 != 0, 0x6F3E1F60 bit 16) -> 40; SUB gates on 65 == 0
e42 = struct.unpack_from('<HHI', stock, 0x6F4BDF30 - B + 24 * 42); e43 = struct.unpack_from('<HHI', stock, 0x6F4BDF30 - B + 24 * 43)
assert e42 == (39, 0x851, 0) and e43 == (40, 0x851, 1)
assert new[0x6F4778AC + 24 * 40 - B:0x6F4778AC + 24 * 41 - B] == stock[0x6F4778AC + 24 * 40 - B:0x6F4778AC + 24 * 41 - B]
# 2. SUB: straight line from the first descriptor store to the last restore (no branch), constants = stock words, save/restore pairs match
L = dis(new, 0x6F1B4918, 0x6F1B4A8D)
txt = [(int(l[0].strip()[:-1], 16), ' '.join(x.strip() for x in l[2:])) for l in L]
i0 = next(i for i, (a, t) in enumerate(txt) if '(0x6f477c54)' in t)
i1 = max(i for i, (a, t) in enumerate(txt) if '(0x60244c16)' in t)
seg = [t for a, t in txt[i0 - 1:i1 + 1]]
assert not any(re.match(r'(b[a-z]+|jmp|ret|retf|l[a-z]+)\s', t) for t in seg), seg
st_words = struct.unpack_from('<4I', stock, SD - B)
stores = [(t) for t in seg if re.search(r'\(0x6f477c(54|58|5c|60)\)', t)]
movs = [int(m.group(1)) for t in seg for m in [re.match(r'mov\s+(\d+),d0$', t)] if m]
assert len(stores) == 8
restore_vals = movs[4:8]
assert tuple(restore_vals) == st_words, (restore_vals, st_words)
fn_n, fn_t, fn_s, fn_p = movs[0:4]
sv = re.findall(r'mov\s+(\d+),d0\n\s*call\s+0x6f34ca1e.*\n\s*exthu\s+d0\n\s*mov\s+d0,\((\d+),sp\)', '\n'.join(t for a, t in txt))
rs = re.findall(r'mov\s+(\d+),d0\n\s*mov\s+\((\d+),sp\),d1\n\s*call\s+0x6f39524f', '\n'.join(t for a, t in txt))
assert sorted(sv) == sorted(rs) == sorted([('387', '4'), ('391', '8'), ('430', '12')]), (sv, rs)
assert all(int(o) + 4 <= 40 - 16 for _, o in sv) and 16 + 4 <= 40 - 16
# 3. Fn menu: p3 states < state count (grey-flag array 0x6F392314 is indexed by p3 state, allocated with the state count)
def p3(d, a):
    out = []
    while u16(d, a) != 2000: out.append((u16(d, a), u16(d, a + 2))); a += 4
    return out
fp = p3(new, fn_p); assert fp == [(0x851, 0), (174, 1)] and all(s < fn_n for _, s in fp)
# 4. engine pair semantics used by the Fn row: target u16 0xFFFF = no state change (0x6F3912C0 cmp 65535), handler 0 = not called (0x6F3912D7)
eng = ' | '.join(' '.join(x.strip() for x in l[2:]) for l in dis(stock, 0x6F3912AF, 0x6F3912E0))
assert 'cmp 65535,d1' in eng and 'beq 0x6f3912d5' in eng and 'cmp a2,a1' in eng and 'beq 0x6f3912e0' in eng, eng
st = [struct.unpack_from('<13I', new, fn_s - B + 52 * i) for i in range(fn_n)]
assert st[1][0] & 0xFFFF == 0xFFFF and st[1][1] == 0 and st[1][2] & 0xFFFF == 0xFFFF and st[1][3] == 0
# 5. dial walk (0x6F39275C/0x6F392665 with setting 268/269 customised): from row 1 the walk over the Fn p3 stays on row 1
smap = struct.unpack_from('<2I', new, u32(new, fn_t + 40) - B)
cat = lambda s: 0xFF if smap[s] & 0xFF else 0xFF00 if smap[s] & 0xFF00 else 0xFF0000 if smap[s] & 0xFF0000 else 0
def prev_row(cur):                                    # model of 0x6F39275C
    L = fp; i = next(k for k, (_, s) in enumerate(L) if s == cur); j = i
    while j < len(L) and cat(L[j][1]) == 0xFF00: j += 1
    last = L[j - 1][1] if j > 0 else cur
    return L[i - 1][1] if i > 0 and cat(L[i - 1][1]) == 0xFF00 else last
assert prev_row(1) == 1 and cat(0) == 0xFF0000 and cat(1) == 0xFF00
# 6. after the session (stock descriptor back): remembered 174 in any of 387/391/430
sp3 = p3(stock, u32(stock, SD + 12)); assert 174 not in [i for i, _ in sp3]
#   phase-1 open (0x6F3E33C1): 0x6F39229F(174) finds nothing -> state stays at the open target (stock state 0 pair 3 = 2 = WB) -> REMSET(12) heals
s0 = struct.unpack_from('<13I', stock, u32(stock, SD + 8) - B)
assert s0[6] == 2 and s0[7] == 0x6F3E33C1
items = [u16(stock, 0x6F47757C + 2 * k) for k in range(12)]; assert items[(0x10200 >> 8 & 255) - 1] == 12
#   0x6F3E3A28 / 0x6F3E3B91: p3 miss -> default (0x6F39B6D2) ; SCP (desc 23, group 412 key 2) does hold 174: a stray 387 = 174 puts the SCP cursor on PICTURE MODE
d23 = struct.unpack_from('<6I', stock, 0x6F4778AC + 24 * 23 - B); assert 174 in [i for i, _ in p3(stock, d23[3])]
# 7. state 0 item read (0x6F391BAF): (0 - 1) is exthu'd -> items + 0x1FFFE, not items[-1] (the u16 pad before the Fn item is unused)
assert [' '.join(x.strip() for x in l[2:]) for l in dis(stock, 0x6F391BE8, 0x6F391BEC)] == ['sub d2,d0', 'exthu d0', 'add d0,d0']
# 8. IS stub bytes and the hook
assert new[0x6F1B4840 - B:0x6F1B487C - B].hex() == 'dd681803008008822c5131900004ddb3bb0000c00ca000c90afce2ff7fffffca17fcac2c1e1960a000c90d88fae00040c906fae6008088dcc4c31900'
assert set(new[0x6F1B487C - B:0x6F1B4900 - B]) == {0xFF} and new[0x6F350C34 - B] == 0xDC
assert B + 0x6F350C34 - B + struct.unpack_from('<i', new, 0x6F350C35 - B)[0] == 0x6F1B4840
print('PASS: table->desc 39 only with 65 == 0; SUB swap/restore straight-line, restore = stock words, 387/391/430/0x60244C16 paired;',
      'Fn p3 states < count; up/down ignored; dial walk stays on row 1; stray 174 rejected by LC p3 (SCP p3 accepts it); IS stub bytes')
