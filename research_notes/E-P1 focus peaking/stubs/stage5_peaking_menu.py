# Stage 5 (menu-driven colour): stage4_peaking_yy.py + a per-pass read of prm 0x9A21 (setting 264). Scratch builder, not a build.
# Builds the stage-4 edge-peaking stub (trampoline + body) and the hook bytes; self-checks against stock.
# Same frame as the camera-tested stage-3 stub (stub3.py); only DRAW differs. Reuses the stage-2 Asm class.
import sys, struct
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stage2_overlay import Asm, a32
B0   = 0x6F191420
T    = 0x6F1B1F20          # stage 5: after the diag stub (..0x6F1B1EA2) and its counter 0x6F1B1F00
LAST = 0x6F1B1F10          # last menu value seen (0xFF at boot), through the uncached alias
TAG  = 0x9A21              # prm tag of setting 264 (Custom Menu A 'PEAKING'): 0 Off, 1 Red, 2 Yellow, 3 White
CNT  = 0x6F1B1F11          # 1-byte pass counter (0xFF at boot), used through the uncached alias 0xAF..
HOOK = 0x6F52FB4E
TH   = 40                  # edge threshold: mark if |Y(x,y)-Y(x+1,y)| + |Y(x,y)-Y(x,y+1)| >= TH  (1..128)
MASK = 1                   # redraw every (MASK+1)th pass once shown
assert 1 <= TH <= 128
a = Asm(T)
a.call(0, 0, 0)                                             # placeholder: call S,[d2,d3,a2,a3],12
a.raw(0x3e, 0x52, 0x98); a.raw(0xfc, 0xcc); a.b += a32(0x0AD7D861)   # replay 0x6F52FB4E..56
a.jmp(0x6F52FB57)
S = a.pc
a.b[0:7] = b'\xdd' + a32(S - T) + bytes([0xF0, 12])
def ldb(adr): a.raw(0xfc, 0xa8); a.b += a32(adr)            # movbu (adr),d0
def stb(adr): a.raw(0xfc, 0x82); a.b += a32(adr)            # movbu d0,(adr)
cnt = 0xAF000000 | (CNT & 0xFFFFFF)
last = 0xAF000000 | (LAST & 0xFFFFFF)
a.raw(0xfc, 0xcc); a.b += a32(TAG)                          # mov TAG,d0
a.raw(0x90, 0x00); a.raw(0x04)                              # mov 0,a0; clr d1
a.call(0x6F1C0401, 0xC0, 12)                                # prm get, frame of 0x6F34CEEE
a.raw(0x14)                                                 # extbu d0
a.raw(0xa0, 0); a.br(0xc8, 'OFF0')                          # 0 = Off: hide
a.raw(0xa0, 4); a.br(0xc6, 'OFF0')                          # >= 4: treat as Off
a.raw(0xfc, 0xa9); a.b += a32(last)                         # movbu (last),d1
a.raw(0xa1); a.br(0xc8, 'SAME')                             # cmp d0,d1
stb(last)                                                   # changed: remember, hide; next pass shows with the new colour
a.L('OFF0')                                                 # copy of the OFF path, within short-branch range
ldb(0x6025B909); a.raw(0xa0, 2); a.br(0xc9, 'DONE0')
ldb(0x60266769); a.raw(0xa0, 0); a.br(0xc8, 'DONE0')
a.raw(0x80, 4); a.raw(0x04); a.call(0x6F520F17, 0xE0, 16)   # hide + restore
a.L('DONE0'); a.raw(0xdf, 0xf0, 12)                         # ret [d2,d3,a2,a3],12
a.L('SAME')
ldb(0x601F79A5); a.raw(0xa0, 1); a.br(0xc9, 'OFF0')          # MF
ldb(0x601F79AD); a.raw(0xa0, 1); a.br(0xc9, 'OFF0')          # focus task: live view
a.raw(0xfc, 0xa4); a.b += a32(0x6025D328); a.raw(0xa0, 60); a.br(0xc9, 'OFF0')  # through running
a.call(0x6F5342AD, 0x00, 0); a.raw(0xa0, 0); a.br(0xc9, 'OFF0')          # display size index 0 = 960x240
ldb(0x60266769); a.raw(0xa0, 0); a.br(0xc8, 'DONE')         # face task holds the plane
ldb(0x6025B909); a.raw(0xa0, 2); a.br(0xc9, 'FIRST')        # not shown yet
ldb(cnt); a.raw(0x40); stb(cnt)
a.raw(0xf8, 0xe0, MASK); a.br(0xc9, 'DONE')                 # shown: only every (MASK+1)th pass
a.br(0xca, 'DRAW')
a.L('FIRST')
a.call(0x6F5220CB, 0x80, 8); a.raw(0x14); a.raw(0xa0, 0); a.br(0xc9, 'DONE')  # gate
a.raw(0x2c, 0xff, 0x00); stb(0x6025D1D4)                  # R = 255
ldb(last); a.raw(0x04)                                      # d0 = value 1..3; clr d1
a.raw(0xa0, 2); a.br(0xc4, 'G0'); a.raw(0x2d, 0xff, 0x00)   # value >= 2: G = 255
a.L('G0'); a.raw(0xfc, 0x86); a.b += a32(0x6025D1D5); a.raw(0x04)
a.raw(0xa0, 3); a.br(0xc9, 'B0'); a.raw(0x2d, 0xff, 0x00)   # value 3: B = 255
a.L('B0'); a.raw(0xfc, 0x86); a.b += a32(0x6025D1D6)       # palette 2 = red / yellow / white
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
a.L('L1'); a.raw(0x54); a.raw(0xfc, 0xdc); a.b += a32(0x6F595BE0); a.raw(0xf3, 0x80)  # a0 = Y(0,0)
a.raw(0xfc, 0xdd); a.b += a32(0xAEE20000)                   # a1 = plane 0x1F01
a.raw(0xfc, 0xde); a.b += struct.pack('<i', -120)           # a2 = -120 cell rows
a.L('ROW'); a.raw(0x2d); a.b += struct.pack('<h', -160)     # d1 = -160 cells
a.raw(0xdb)                                                 # setlb
a.raw(0xf0, 0x40)                                           # movbu (a0),d0          Y(x,y)
a.raw(0xf8, 0x4c, 5)                                        # movbu (5,a0),d3        Y(x+1,y): Y0 Y1 Cb Cr layout (diag-channels camera test), luma of sample 3x+3 = byte 4*(3x+3)//2 + 1
a.raw(0xf1, 0x03)                                           # sub d0,d3
a.raw(0x8e); a.raw(0xf8, 0xca, 31); a.raw(0xf2, 0x2b); a.raw(0xf1, 0x0b)  # d3 = |d3|
a.raw(0xfa, 0x48); a.b += struct.pack('<h', 3840)           # movbu (3840,a0),d2     Y(x,y+1)
a.raw(0xf1, 0x02)                                           # sub d0,d2
a.raw(0x88); a.raw(0xf8, 0xc8, 31); a.raw(0xf2, 0x22); a.raw(0xf1, 0x02)  # d2 = |d2|
a.raw(0xee)                                                 # add d3,d2              d
a.raw(0x2a, (-TH) & 0xFF)                                   # add -TH,d2
a.raw(0xf8, 0xca, 31); a.raw(0xf2, 0x32)                    # asr 31,d2; not d2     -1 if d >= TH
a.raw(0xfa, 0xe2, 0x02, 0x02)                               # and 0x0202,d2         two pixels of index 2
a.raw(0xf0, 0x79)                                           # movhu d2,(a1)         (2bx..2bx+1, 2by)
a.raw(0xfa, 0x79); a.b += struct.pack('<h', 320)            # movhu d2,(320,a1)     (.., 2by+1)
a.raw(0x20, 12); a.raw(0x21, 2); a.raw(0x44); a.raw(0xd9)   # add 12,a0; add 2,a1; inc d1; lne
a.raw(0xfa, 0xd0); a.b += struct.pack('<h', 2 * 3840 - 160 * 12)   # add 5760,a0: down 2 lines
a.raw(0xfa, 0xd1); a.b += struct.pack('<h', 320)            # add 320,a1: down 1 plane line
a.raw(0x22, 1); a.raw(0xba, 0); a.br(0xc9, 'ROW')           # add 1,a2; cmp 0,a2; bne ROW
ldb(0x6025B909); a.raw(0xa0, 2); a.br(0xc8, 'DONE2')        # already shown: done
a.raw(0x80, 2); a.raw(0x2d, 0x01, 0x1f)
a.call(0x6F520F17, 0xE0, 16)                                # show 0x1F01 (palette load on first show)
a.L('DONE2'); a.raw(0xdf, 0xf0, 12)                         # ret [d2,d3,a2,a3],12 (second exit, branch range)
stub = a.done()
hook = b'\xdc' + a32(T - HOOK) + b'\xcb' * 4
TH_AT, MASK_AT = T + stub.index(bytes([0x2a, (-TH) & 0xFF])) + 1, T + stub.index(bytes([0xf8, 0xe0, MASK])) + 2
if __name__ == '__main__':
    b0 = open(sys.argv[1], 'rb').read()
    o = T - B0
    assert LAST < CNT < T and T + len(stub) < 0x6F1B6CF0
    assert b0[LAST - B0:T - B0 + len(stub)] == b'\xff' * (T + len(stub) - LAST)   # LAST, counter and stub are 0xFF in stock
    assert b0[HOOK - B0:HOOK - B0 + 9].hex() == '3e5298fccc61d8d70a'
    # reads: max offset = Y(319,239) = 3840*239 + 6*319 (x = 2*159 + 1, y = 2*119 + 1), inside the 960x240 image
    assert 3840 * (2 * 119) + 3840 + 6 * (2 * 159) + 6 == 3840 * 239 + 6 * 319 < 0x3F4800
    # writes: last halfword at 640*119 + 2*159 + 320 .. +1 = 76,799 = end of the 76,800-byte plane
    assert 640 * 119 + 2 * 159 + 320 + 1 == 0x12C00 - 1
    assert stub[TH_AT - T] == (-TH) & 0xFF and stub[MASK_AT - T] == MASK
    p = bytearray(b0); p[o:o + len(stub)] = stub; p[HOOK - B0:HOOK - B0 + 9] = hook
    open('b0s8.bin', 'wb').write(p); open('stub8.bin', 'wb').write(stub); open('hook8.bin', 'wb').write(hook)
    print('stub %d B at %08X..%08X, block offset 0x%X; counter %08X (offset 0x%X)' % (len(stub), T, T + len(stub) - 1, o, CNT, CNT - B0))
    print('TH byte %08X (offset 0x%X) = 0x%02X; MASK byte %08X (offset 0x%X) = %d' % (TH_AT, TH_AT - B0, (-TH) & 0xFF, MASK_AT, MASK_AT - B0, MASK))
    print('hook offset 0x%X new %s' % (HOOK - B0, hook.hex()))
    print(stub.hex())
