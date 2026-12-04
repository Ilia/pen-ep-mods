# Builds the byte-channel diagnostic stub (trampoline + body) and the hook bytes; self-checks against stock.
# Same frame as stage 3/4 (guards, red palette entry 2, show/hide, counter); only DRAW differs.
# Plane pixel (x,y) shows buf[3840*y + 12*(x>>1) + 4*(x&1) + o] >= V, with o = (x >= 160) + 2*(y >= 120):
# each quadrant shows one byte position (0 TL, 1 TR, 2 BL, 3 BR) of the 4-byte groups, in the 960-sample geometry.
import sys, struct
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stage2_overlay import Asm, a32
B0   = 0x6F191420
T    = 0x6F1B1D60          # after stage 4 (stub ..0x6F1B1D31, counter 0x6F1B1D40)
CNT  = 0x6F1B1F00          # new 1-byte pass counter (0xFF at boot), used through the uncached alias 0xAF..
HOOK = 0x6F52FB4E
V    = 160                 # mark if byte >= V (1..255)
MASK = 1                   # redraw every (MASK+1)th pass once shown
K = 256 - V; assert 1 <= K <= 255
a = Asm(T)
a.call(0, 0, 0)                                             # placeholder: call S,[d2,d3,a2,a3],12
a.raw(0x3e, 0x52, 0x98); a.raw(0xfc, 0xcc); a.b += a32(0x0AD7D861)   # replay 0x6F52FB4E..56
a.jmp(0x6F52FB57)
S = a.pc
a.b[0:7] = b'\xdd' + a32(S - T) + bytes([0xF0, 12])
def ldb(adr): a.raw(0xfc, 0xa8); a.b += a32(adr)            # movbu (adr),d0
def stb(adr): a.raw(0xfc, 0x82); a.b += a32(adr)            # movbu d0,(adr)
cnt = 0xAF000000 | (CNT & 0xFFFFFF)
ldb(0x601F79A5); a.raw(0xa0, 1); a.br(0xc9, 'OFF')          # MF
ldb(0x601F79AD); a.raw(0xa0, 1); a.br(0xc9, 'OFF')          # focus task: live view
a.raw(0xfc, 0xa4); a.b += a32(0x6025D328); a.raw(0xa0, 60); a.br(0xc9, 'OFF')  # through running
a.call(0x6F5342AD, 0x00, 0); a.raw(0xa0, 0); a.br(0xc9, 'OFF')          # display size index 0 = 960x240
ldb(0x60266769); a.raw(0xa0, 0); a.br(0xc8, 'DONE')         # face task holds the plane
ldb(0x6025B909); a.raw(0xa0, 2); a.br(0xc9, 'FIRST')        # not shown yet
ldb(cnt); a.raw(0x40); stb(cnt)
a.raw(0xf8, 0xe0, MASK); a.br(0xc9, 'DONE')                 # shown: only every (MASK+1)th pass
a.br(0xca, 'DRAW')
a.L('FIRST')
a.call(0x6F5220CB, 0x80, 8); a.raw(0x14); a.raw(0xa0, 0); a.br(0xc9, 'DONE')  # gate
a.raw(0x2c, 0xff, 0x00); stb(0x6025D1D4); a.raw(0x00); stb(0x6025D1D5); stb(0x6025D1D6)  # palette 2 = red
a.br(0xca, 'DRAW')
a.L('OFF')
ldb(0x6025B909); a.raw(0xa0, 2); a.br(0xc9, 'DONE')
ldb(0x60266769); a.raw(0xa0, 0); a.br(0xc8, 'DONE')
a.raw(0x80, 4); a.raw(0x04); a.call(0x6F520F17, 0xE0, 16)   # hide + restore
a.L('DONE'); a.raw(0xdf, 0xf0, 12)                          # ret [d2,d3,a2,a3],12
a.L('DRAW')
a.raw(0xfc, 0xa4); a.b += a32(0x6025D664)                   # mov (idx),d0
a.raw(0xa0, 3); a.br(0xc6, 'DONE')                          # idx >= 3: skip
a.raw(0x28, 2); a.raw(0xa0, 3); a.br(0xc4, 'L1'); a.raw(0x28, 0xfd)    # (idx+2) mod 3 = on screen
a.L('L1'); a.raw(0x54); a.raw(0xfc, 0xdc); a.b += a32(0x6F595BE0); a.raw(0xf3, 0x80)  # a0 = buffer, o = 0
a.raw(0xfc, 0xdd); a.b += a32(0xAEE20000)                   # a1 = plane 0x1F01
a.raw(0x2f, K, 0x00)                                        # mov K,d3 (imm16; low byte = 256 - V)
a.raw(0xfc, 0xdf); a.b += struct.pack('<i', -2)             # a3 = -2 row blocks (o_y = 0, then 2)
a.L('BLK'); a.raw(0xfc, 0xde); a.b += struct.pack('<i', -120)   # a2 = -120 rows
def half():                                                 # 80 pairs = 160 plane pixels at the current o
    a.raw(0x85, 0xb0)                                       # mov -80,d1
    a.raw(0xdb)                                             # setlb
    a.raw(0xf0, 0x40); a.raw(0xec); a.raw(0xf8, 0xc4, 8); a.raw(0xe0)        # d0 = 2 if (12k+o) >= V
    a.raw(0xf8, 0x48, 4); a.raw(0xee); a.raw(0xf8, 0xc6, 8); a.raw(0xea)     # d2 = 2 if (12k+4+o) >= V
    a.raw(0xf0, 0x51); a.raw(0xf8, 0x59, 1)                 # movbu d0,(a1); movbu d2,(1,a1)
    a.raw(0x20, 12); a.raw(0x21, 2); a.raw(0x44); a.raw(0xd9)   # add 12,a0; add 2,a1; inc d1; lne
a.L('ROW')
half()                                                      # x 0..159
a.raw(0x20, 1)                                              # add 1,a0: o_x = 1
half()                                                      # x 160..319
a.raw(0xfa, 0xd0); a.b += struct.pack('<h', 3840 - 1920 - 1)   # add 1919,a0: next line, o_x = 0
a.raw(0x22, 1); a.raw(0xba, 0); a.br(0xc9, 'ROW')           # add 1,a2; cmp 0,a2; bne ROW
a.raw(0x20, 2)                                              # add 2,a0: o_y = 2 (unused after the last block)
a.raw(0x23, 1); a.raw(0xbf, 0); a.br(0xc9, 'BLK')           # add 1,a3; cmp 0,a3 (bf 00, as gas); bne BLK
ldb(0x6025B909); a.raw(0xa0, 2); a.br(0xc8, 'DONE2')        # already shown: done
a.raw(0x80, 2); a.raw(0x2d, 0x01, 0x1f)
a.call(0x6F520F17, 0xE0, 16)                                # show 0x1F01 (palette load on first show)
a.L('DONE2'); a.raw(0xdf, 0xf0, 12)                         # ret [d2,d3,a2,a3],12
stub = a.done()
hook = b'\xdc' + a32(T - HOOK) + b'\xcb' * 4
V_AT = T + stub.index(bytes([0x2f, K, 0x00])) + 1
MASK_AT = T + stub.index(bytes([0xf8, 0xe0, MASK])) + 2
def model():
    """Replays the loop's pointer arithmetic: returns {plane index: buffer offset} for all 76,800 pixels."""
    m = {}; src = 0; dst = 0
    for blk in range(2):
        for row in range(120):
            for half_ in range(2):
                for k in range(80):
                    m[dst] = src; m[dst + 1] = src + 4; src += 12; dst += 2
                src += 1 if half_ == 0 else 1919
        src += 2
    return m
if __name__ == '__main__':
    b0 = open(sys.argv[1], 'rb').read()
    o = T - B0
    assert T + len(stub) <= CNT < 0x6F1B6CF0
    assert b0[o:CNT - B0 + 1] == b'\xff' * (CNT - T + 1)            # stub range and counter are 0xFF in stock
    assert b0[HOOK - B0:HOOK - B0 + 9].hex() == '3e5298fccc61d8d70a'
    m = model()
    assert sorted(m) == list(range(0x12C00))                         # writes: exactly the 76,800-byte plane
    for i, off in m.items():                                         # reads: the specified byte for every pixel
        x, y = i % 320, i // 320
        assert off == 3840 * y + 12 * (x >> 1) + 4 * (x & 1) + (x >= 160) + 2 * (y >= 120)
    assert max(m.values()) == 3840 * 239 + 12 * 159 + 4 + 3 < 0x3F4800
    assert stub[V_AT - T] == K and stub[V_AT - T + 1] == 0 and stub[MASK_AT - T] == MASK
    p = bytearray(b0); p[o:o + len(stub)] = stub; p[HOOK - B0:HOOK - B0 + 9] = hook
    open('b0s6.bin', 'wb').write(p); open('stub6.bin', 'wb').write(stub); open('hook6.bin', 'wb').write(hook)
    print('stub %d B at %08X..%08X, block offset 0x%X; counter %08X (offset 0x%X)' % (len(stub), T, T + len(stub) - 1, o, CNT, CNT - B0))
    print('V byte %08X (offset 0x%X) = 0x%02X (256 - %d); MASK byte %08X (offset 0x%X) = %d' % (V_AT, V_AT - B0, K, V, MASK_AT, MASK_AT - B0, MASK))
    print('hook offset 0x%X new %s' % (HOOK - B0, hook.hex()))
    print(stub.hex())
