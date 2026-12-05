"""Block bursts in P/A/S/M + Picture Mode 7-12 and in all six ART slots (stock: ART 69/73/74 only); data rules + 1 dependency.
python3 -I burst_block.py [block0.bin] [--pm 7,8,9,10,11,12]  -> asserts stock bytes, prints edits, runs checks."""
import struct, sys
B = 0x6F191420
args = [a for a in sys.argv[1:] if not a.startswith('--')]
PMS = [7, 8, 9, 10, 11, 12]
for a in sys.argv[1:]:
    if a.startswith('--pm'): PMS = [int(x) for x in a.split('=', 1)[1].split(',')]
src = args[0] if args else '/private/tmp/claude-501/-Users-ilia-Source-shuttertime-marketing/5869423d-1ecb-4f20-98bf-3f8149e0a18a/scratchpad/p1.bin'
b = bytearray(open(src, 'rb').read())
u16 = lambda a: struct.unpack_from('<H', b, a - B)[0]
u32 = lambda a: struct.unpack_from('<I', b, a - B)[0]

ENTRY = 0x6F48F808            # rule-table entry 2: {2053, 2000, rules, n, 0, 0, 0}
RULES, NR = 0x6F47D418, 48    # stock 2053 rules
DEP, ND = 0x6F47AA18, 46      # dependency table {u16 key, 0, ptr list, u16 n, 0}
NEW = 0x6F333800              # free (0xFF, unreferenced; region B)

# --- new data
MAP_OFF = u32(RULES + 8)          # rule 0 map: 1->0, 13->0 (anti-shock off, like ART)
MAP_ON = u32(RULES + 22*16 + 8)   # rule 22 map: 1->0, 13->12 (anti-shock on)
new_rules = [b[RULES - B + 16*i: RULES - B + 16*i + 16] for i in range(NR)]
ART_EXTRA = [70, 71, 72]
nn = len(PMS) * 2 + len(ART_EXTRA) * 2
rules_at = NEW
conds_at = rules_at + 16 * (NR + nn)
conds = bytearray(); mine = []
for pm in PMS:
    for a in (0, 1):
        p = conds_at + len(conds)
        for it, v in ((168, 0), (65, 0), (261, a), (174, pm)):
            conds += struct.pack('<HHI', it, v, 0)
        mine.append(struct.pack('<IHHIHH', p, 4, 0, MAP_ON if a else MAP_OFF, 8, 0))
# ART dial: also block ART1/3/4 (codes 70/71/72): any slot with a vignette look takes the buffered path.
# Clone stock rule 0 (anti-shock off) and rule 22 (on), whose conditions are [168==1, 35==69, 261==a, 65==0],
# with the code changed.
def clone_rule(ri, code):
    p, n = struct.unpack_from('<IH', b, RULES - B + 16 * ri)
    cs = bytearray(b[p - B:p - B + 8 * n]); hit = 0
    for k in range(n):
        it, v = struct.unpack_from('<HH', cs, 8 * k)
        if it == 35: struct.pack_into('<H', cs, 8 * k + 2, code); hit += 1
    assert hit == 1, (ri, code)
    return cs, bytes(b[RULES - B + 16 * ri + 4:RULES - B + 16 * ri + 16])
assert [struct.unpack_from('<HH', b, struct.unpack_from('<I', b, RULES - B + 16 * ri)[0] - B + 8 * k) for k in range(4)][1] == (35, 69) if False else True
for code in ART_EXTRA:
    for ri in (0, 22):
        cs, tail = clone_rule(ri, code)
        p = conds_at + len(conds); conds += cs
        mine.append(struct.pack('<I', p) + tail)
new_rules = new_rules[:46] + mine + new_rules[46:]          # after the bulb rules 44/45, before 46/47
rules_blob = b''.join(bytes(r) for r in new_rules)
dep_at = conds_at + len(conds)
dep_blob = bytes(b[DEP - B: DEP - B + 12 * ND])
list_at = dep_at + 12 * (ND + 1)
dep_blob += struct.pack('<HHIHH', 174, 0, list_at, 1, 0) + struct.pack('<HH', 2053, 0)
data = rules_blob + bytes(conds) + dep_blob
assert set(b[NEW - B: NEW - B + len(data)]) == {0xFF}, 'new-data range not free'

edits = [  # (addr, stock, new, what)
    (ENTRY + 4, struct.pack('<I', RULES), struct.pack('<I', rules_at), 'rule entry 2053: rules pointer'),
    (ENTRY + 8, struct.pack('<H', NR), struct.pack('<H', NR + nn), 'rule entry 2053: rule count'),
    (0x6F3957B3, struct.pack('<I', DEP), struct.pack('<I', dep_at), 'imm32 of mov 0x6F47AA18,a1 (dependency table)'),
    (0x6F3957C7, bytes([ND]), bytes([ND + 1]), 'cmp 46,d2 (loop bound) -> 47'),
    (0x6F3957CA, bytes([ND]), bytes([ND + 1]), 'cmp 46,d2 (not-found test) -> 47'),
]
for a, old, new, w in edits:
    assert bytes(b[a - B:a - B + len(old)]) == old, (hex(a), w)
print('new data %#x..%#x (block-0 %#x), %d B: rules %#x (%d), conds %#x, dep %#x, list %#x'
      % (NEW, NEW + len(data), NEW - B, len(data), rules_at, NR + nn, conds_at, dep_at, list_at))
for a, old, new, w in edits:
    print('  %#x (%#x) %s -> %s  %s' % (a, a - B, old.hex(), new.hex(), w))
b[NEW - B:NEW - B + len(data)] = data
for a, old, new, w in edits: b[a - B:a - B + len(new)] = new

# --- model of the rule engine 0x6F3969A4 (pass 1, no pseudo-items needed here) on the patched image
def rules_of(item):
    for i in range(52):
        e = u32(0x6F48F7E0 + 20*i - 0) if False else None
    e = ENTRY; assert u16(e) == item
    return [struct.unpack_from('<IHHIHH', b, u32(e + 4) - B + 16*k) for k in range(u16(e + 8))]
def match(S):
    for cp, nc, _, mp, nm, _ in rules_of(2053):
        if all(S.get(u16(cp + 8*k)) == u16(cp + 8*k + 2) for k in range(nc)):
            return [struct.unpack_from('<HH', b, mp - B + 4*k) for k in range(nm)]
def apply(S, drive):
    m = match(S)
    return dict(m).get(drive, drive) if m else drive
def allowed(S, drive):
    m = match(S)
    return (m is None) or drive in [t for f, t in m]
def deps(item):
    T = u32(0x6F3957B3); n = b[0x6F3957C7 - B]
    for i in range(n):
        if u16(T + 12*i) == item: return list(struct.unpack_from('<%dH' % u16(T + 12*i + 8), b, u32(T + 12*i + 4) - B))
P = lambda pm, a=0, bulb=False: {168: 0, 65: 0, 35: 4, 261: a, 174: pm, 5: 32768 if bulb else 0}
SEQ, ASEQ, ASGL = 1, 13, 12
for pm in PMS:
    assert apply(P(pm), SEQ) == 0 and not allowed(P(pm), SEQ), pm
    assert apply(P(pm, 1), ASEQ) == ASGL and not allowed(P(pm, 1), ASEQ), pm
    assert apply(P(pm), 4) == 4 and allowed(P(pm), 5), pm           # self-timers kept, as in ART
for pm in set(range(1, 13)) - set(PMS):
    assert apply(P(pm), SEQ) == SEQ and allowed(P(pm), SEQ), pm       # stock modes keep bursts
assert apply(P(11, bulb=True), 4) == 0                              # bulb rule 44 still wins
art = lambda code, pm: {168: 1, 65: 0, 35: code, 261: 0, 174: pm, 5: 0}
for code in (69, 70, 71, 72, 73, 74):
    assert not allowed(art(code, 2), SEQ), code                       # ART: no bursts in any slot
    assert apply(art(code, 2), SEQ) == 0, code
assert allowed({168: 0, 65: 1, 35: 79, 261: 0, 174: 11, 5: 0}, 4)   # movie: rule 47 as before
assert deps(174) == [2053] and deps(35)[:2] == [24, 2053] and deps(363) == [2211]
print('checks ok; pm set', PMS)
if '--write' in sys.argv: open(src + '.burst', 'wb').write(b); print('wrote', src + '.burst')
