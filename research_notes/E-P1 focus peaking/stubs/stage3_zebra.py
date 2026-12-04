# Builds the stage-3 zebra stub (trampoline + body) and the hook bytes; self-checks against stock.
# Reuses the Asm class of the camera-tested stage-2 builder.
import sys, struct
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stage2_overlay import Asm, a32
B0  = 0x6F191420
T   = 0x6F1B1AE0          # stub start (stage 2 ends 0x6F1B1AC6)
CNT = 0x6F1B1BF0          # 1-byte pass counter (0xFF at boot), used through the uncached alias 0xAF..
HOOK = 0x6F52FB4E
# --- calibration knobs (one byte each in the code)
THR   = 235               # luma threshold: mark Y >= THR
YOFF  = 0                 # 0 = Y at even bytes (Y Cb Y Cr); 1 = Y at odd bytes (Cb Y Cr Y)
MASK  = 3                 # redraw every (MASK+1)th pass once shown
MARK2 = True              # True: mark with palette index 2 recoloured red; False: index 1 (white)
K = 256 - THR; assert 0 < K < 128
a = Asm(T)
a.call(0, 0, 0)                                             # placeholder: call S,[d2,d3,a2,a3],12
a.raw(0x3e, 0x52, 0x98); a.raw(0xfc, 0xcc); a.b += a32(0x0AD7D861)   # replay 0x6F52FB4E..56
a.jmp(0x6F52FB57)
S = a.pc
a.b[0:7] = b'\xdd' + a32(S - T) + bytes([0xF0, 12])
def ldb(adr): a.raw(0xfc, 0xa8); a.b += a32(adr)            # movbu (adr),d0
def stb(adr): a.raw(0xfc, 0x82); a.b += a32(adr)            # movbu d0,(adr)
ldb(0x601F79A5); a.raw(0xa0, 1); a.br(0xc9, 'OFF')          # MF
ldb(0x601F79AD); a.raw(0xa0, 1); a.br(0xc9, 'OFF')          # focus task: live view
a.raw(0xfc, 0xa4); a.b += a32(0x6025D328); a.raw(0xa0, 60); a.br(0xc9, 'OFF')  # through running
a.call(0x6F5342AD, 0x00, 0); a.raw(0xa0, 0); a.br(0xc9, 'OFF')          # display buffer size index 0 = 960x240
ldb(0x60266769); a.raw(0xa0, 0); a.br(0xc8, 'DONE')         # face task holds the plane
ldb(0x6025B909); a.raw(0xa0, 2); a.br(0xc9, 'FIRST')        # not shown yet
ldb(0xAF000000 | (CNT & 0xFFFFFF)); a.raw(0x40); stb(0xAF000000 | (CNT & 0xFFFFFF))
a.raw(0xf8, 0xe0, MASK); a.br(0xc9, 'DONE')                 # shown: only every (MASK+1)th pass
a.br(0xca, 'DRAW')
a.L('FIRST')
a.call(0x6F5220CB, 0x80, 8); a.raw(0x14); a.raw(0xa0, 0); a.br(0xc9, 'DONE')  # gate
if MARK2:                                                   # palette RGB entry 2 = (255,0,0)
    a.raw(0x2c, 0xff, 0x00); stb(0x6025D1D4); a.raw(0x00); stb(0x6025D1D5); stb(0x6025D1D6)
a.br(0xca, 'DRAW')
a.L('OFF')
ldb(0x6025B909); a.raw(0xa0, 2); a.br(0xc9, 'DONE')
ldb(0x60266769); a.raw(0xa0, 0); a.br(0xc8, 'DONE')
a.raw(0x80, 4); a.raw(0x04); a.call(0x6F520F17, 0xE0, 16)   # hide + restore
a.L('DONE'); a.raw(0xdf, 0xf0, 12)                          # ret [d2,d3,a2,a3],12
a.L('DRAW')
a.raw(0xfc, 0xa4); a.b += a32(0x6025D664)                   # mov (idx),d0
a.raw(0xa0, 3); a.br(0xc6, 'DONE')                          # idx >= 3: not sane
a.raw(0x28, 2); a.raw(0xa0, 3); a.br(0xc4, 'L1'); a.raw(0x28, 0xfd)    # (idx+2) mod 3 = on screen
a.L('L1'); a.raw(0x54); a.raw(0xfc, 0xdc); a.b += a32(0x6F595BE0); a.raw(0xf3, 0x80)  # a0 = table[..]
if YOFF: a.raw(0x20, YOFF)                                  # add YOFF,a0
a.raw(0xfc, 0xdd); a.b += a32(0xAEE20000)                   # a1 = face plane buffer 0x1F01
a.raw(0x2e) ; a.b += struct.pack('<h', -240)                # d2 = -240 rows
a.L('ROW'); a.raw(0x2d); a.b += struct.pack('<h', -320)     # d1 = -320 columns
a.raw(0xdb)                                                 # setlb
a.raw(0xf0, 0x40)                                           # movbu (a0),d0     Y sample
a.raw(0x28, K)                                              # add K,d0
a.raw(0xf8, 0xc4, 8)                                        # lsr 8,d0          0/1
a.raw(0xe0 if MARK2 else 0xcb)                              # add d0,d0 (0/2)  | nop
a.raw(0xf0, 0x51)                                           # movbu d0,(a1)
a.raw(0x20, 6); a.raw(0x45); a.raw(0x44); a.raw(0xd9)       # add 6,a0; inc a1; inc d1; lne
a.raw(0xfa, 0xd0); a.b += struct.pack('<h', 3840 - 6 * 320) # next line: +1920
a.raw(0x48); a.br(0xc9, 'ROW')                              # inc d2; bne ROW
ldb(0x6025B909); a.raw(0xa0, 2); a.br(0xc8, 'DONE')         # already shown: done
a.raw(0x80, 2); a.raw(0x2d, 0x01, 0x1f)
a.call(0x6F520F17, 0xE0, 16); a.br(0xca, 'DONE')            # show 0x1F01 (palette load on first show)
stub = a.done()
hook = b'\xdc' + a32(T - HOOK) + b'\xcb' * 4
if __name__ == '__main__':
    b0 = open(sys.argv[1], 'rb').read()
    o = T - B0
    assert T + len(stub) <= CNT < 0x6F1B6CF0
    assert 239 * 3840 + 319 * 6 + YOFF < 0x3F4800 and 240 * 320 == 0x12C00   # reads stay in the frame buffer, writes fill exactly 0x1F01
    assert b0[o:o + len(stub)] == b'\xff' * len(stub) and b0[CNT - B0] == 0xFF
    assert b0[HOOK - B0:HOOK - B0 + 9].hex() == '3e5298fccc61d8d70a'
    p = bytearray(b0); p[o:o + len(stub)] = stub; p[HOOK - B0:HOOK - B0 + 9] = hook
    open('b0s3.bin', 'wb').write(p); open('stub3.bin', 'wb').write(stub)
    print('stub %d B at %08X..%08X, block offset 0x%X; counter %08X (offset 0x%X)' % (len(stub), T, T + len(stub) - 1, o, CNT, CNT - B0))
    print('stub', stub.hex()); print('hook offset 0x%X new %s' % (HOOK - B0, hook.hex()))
