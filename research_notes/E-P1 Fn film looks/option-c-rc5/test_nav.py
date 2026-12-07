"""Option C checks on the candidate-3 block 0 (b0_rc5.bin) against stock (stock_b0.bin). python3 -I test_nav.py
1. Stock Live Control (screen 39 descriptor, template, group, items, flags, state table, state map, p3) is byte-identical to stock.
2. The Fn menu (swapped in by SUB only): engine model of the open event, up/down/left/right, and the p3 lookups the OK-open path 0x6F3E3A28 and
   the stock open handler 0x6F3E33C1 do with the remembered item (0x6F3928D3 model), with the three remembered settings = 174.
3. The after-session state: stock p3 rejects 174 (so a stray remembered 174 cannot select a row), and every stock item still finds its row."""
import struct, os
HERE = os.path.dirname(os.path.abspath(__file__))
B = 0x6F191420
new = open(os.path.join(HERE, 'b0_rc5o.bin'), 'rb').read(); stock = open(os.path.join(HERE, 'stock_b0.bin'), 'rb').read()
u32 = lambda a, s: struct.unpack_from('<I', s, a - B)[0]
u16 = lambda a, s: struct.unpack_from('<H', s, a - B)[0]
SD = 0x6F4778AC + 24 * 39
# 1
for a, n in ((SD, 24), (0x6F4775AC, 16), (0x6F47757C, 24), (0x6F477594, 24), (0x6F4775BC, 52), (0x6F4772A4, 13 * 52), (0x6F477548, 52), (0x6F4775EC, 4), (0x6F4775F0, 60)):
    assert new[a - B:a + n - B] == stock[a - B:a + n - B], hex(a)
print('stock Live Control data: identical to stock')
def lookup(s, p3, item):                                  # 0x6F3928D3
    a = p3
    if u16(a, s) == 2000: return 65535
    while True:
        if u16(a, s) == item: return u16(a + 2, s)
        a += 4
        if u16(a, s) == 2000: return 65535
stock_p3 = u32(SD + 12, stock); assert stock_p3 == 0x6F4775F0
for it in (35, 12, 2053, 429, 396, 14, 24, 9, 2, 36, 362, 122): assert lookup(stock, stock_p3, it) == STOCK_ROW if False else lookup(stock, stock_p3, it) != 65535
assert lookup(new, stock_p3, 174) == 65535 and lookup(stock, stock_p3, 174) == 65535
print('after the session the stock p3 rejects a remembered 174 (a leftover cannot select a row) and finds every stock item')
# 2: the Fn descriptor words that SUB writes (read from the SUB code's immediates)
import re, subprocess
dis = subprocess.run(['/Users/ilia/Source/firmware/camera/code/firmware/build/toolchain/bin/mn10300-elf-objdump', '-D', '-b', 'binary', '-m', 'am33-2', '--adjust-vma=0x6F191420',
                      '--start-address=0x6F332BE0', '--stop-address=0x6F332C0D', os.path.join(HERE, 'b0_rc5o.bin')], capture_output=True, text=True).stdout
vals = [int(m.group(1)) for m in re.finditer(r'mov\s+(\d+),d0', dis)]
fn_n, fn_tmpl, fn_states, fn_p3 = vals
assert fn_n == 2
tmpl = struct.unpack_from('<12I', new, fn_tmpl - B)
group = struct.unpack_from('<4I', new, tmpl[0] - B); items_p, count, flags_p = group[1], group[2], group[3]
assert group[0] == 0x851 and count == 1 and u16(items_p, new) == 174 and u16(flags_p, new) == 1 and tmpl[9] == 1
smap = struct.unpack_from('<2I', new, tmpl[10] - B); assert smap == (0x10000, 0x10100)
states = [struct.unpack_from('<13I', new, fn_states - B + 52 * i) for i in range(fn_n)]
p3 = fn_p3
# engine model: event pair index 0 up, 1 down, 2 left, 3 right (pairs (target,handler) at s[2k], s[2k+1]); target 0xFFFF = stay; 0x200000|r or plain r = row r
def key(state, k):
    t, h = states[state][2 * k] & 0xFFFF, states[state][2 * k + 1]
    return (state if t == 0xFFFF else t), h
def item_of(state): v = smap[state]; return u16(items_p + 2 * (((v >> 8) & 255) - 1), new)
# open event = state 0 pair 3
st, h = key(0, 3); assert st == 1 and h == 0x6F3E33C1
for remembered in (174,):                                    # all three settings = 174 (SUB), whichever class the open path reads
    row = lookup(new, p3, remembered); assert row == 1
    assert item_of(row) == 174
# the stock handler 0x6F3E33C1 with remembered = 174 reaches row 1 whatever 0x6F3E33EA does (it returns 174 unchanged)
for k, name in ((0, 'up'), (1, 'down')): assert key(1, k) == (1, 0), name
assert key(1, 2) == (1, 0x6F3E355D) and key(1, 3) == (1, 0x6F3E34E8)
assert states[1][8] & 0xFFFF == 0xFFFF and states[1][9] == 0x6F3E36B2
# the stock rows keep the same OK/back/other pairs as stock row 2 (WB), the template group is the stock group id and p3 is well-formed
st2 = struct.unpack_from('<13I', stock, 0x6F4772A4 - B + 52 * 2)
assert states[1][8:] == st2[8:]
assert lookup(new, p3, 12) == 65535                          # a stray stock item never selects a row in the Fn menu
print('Fn menu: open -> row 1 (item 174), up/down no transition, left/right the stock handlers; items %#x count %d' % (items_p, count))
print('PASS')
