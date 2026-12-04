# Scratch: file-canary stub bytes for E-P1 1.4 (research only, not a build). Verifies against stock block 0.
import sys, struct
sys.path.insert(0, '/Users/ilia/Source/firmware/camera/code/firmware/research_notes/E-P1 focus peaking/stubs')
from stage2_overlay import Asm, a32
B0 = 0x6F191420
HOOK = 0x6F52FB4E                 # mov task wait wrapper (v22 already jumps from here to 0x6F1B1F20)
PEAK = 0x6F1B1F20                 # v22 stage-C peaking trampoline (call S; replay 9 B; jmp 0x6F52FB57)
T2   = 0x6F1B3000                 # canary trampoline + body
DIR  = 0x6F1B3180                 # "LOOKS      " + NUL  (one 11-char component, [11] = NUL ends the walk)
NAME = 0x6F1B3190                 # "TEST    TXT" + NUL
FLAG = 0x6F1B31F0                 # 0xFF at boot -> 0 once tried; used through 0xAF..
BUF  = 0x6F1B3200                 # 512-byte sector buffer, used through 0xAF.. (DMA target)
RPC, FSQ, CMD_READ = 0x6F1BC9E7, 0x22660EA5, 114
MOUNTED = 0x602090CC              # u16 per device; device 0 = the card
DIGIT = 0xAF36DA73                # imm byte of 'mov 0x3X,d0' at 0x6F36DA72 (v22)
U = lambda a: 0xAF000000 | (a & 0x00FFFFFF)
a = Asm(T2)
a.call(0, 0, 0)                                   # placeholder: call C,[d2,d3,a2,a3],20
a.jmp(PEAK)                                       # then the existing peaking trampoline, unchanged
C = a.pc
a.b[0:7] = b'\xdd' + a32(C - T2) + bytes([0xF0, 20])
a.raw(0xfc, 0xa8); a.b += a32(U(FLAG))            # movbu (flag),d0
a.raw(0xa0, 0); a.br(0xc8, 'RET')                 # 0 = done before
a.raw(0xfc, 0xac); a.b += a32(MOUNTED)            # movhu (0x602090CC),d0
a.raw(0xa0, 0); a.br(0xc8, 'RET')                 # card not mounted (yet): try next pass
a.raw(0x00)                                       # clr d0
a.raw(0xfc, 0x82); a.b += a32(U(FLAG))            # flag = 0 before the call: never twice
a.raw(0xf8, 0xfe, (-52) & 0xFF)                   # add -52,sp: (0,sp) free for the nested return address
a.raw(0x3c); a.raw(0x20, 4)                       # mov sp,a0; add 4,a0  -> request R at sp+4
a.raw(0x85, 12); a.raw(0xdb); a.raw(0x60); a.raw(0x50); a.raw(0x29, 0xff); a.raw(0xd9)  # R[0..47] = 0
a.raw(0x80, 1); a.raw(0xf8, 0x93, 4 + 4)          # R+4  op = 1 (read; the server sets it too)
a.raw(0x80, 0xff); a.raw(0x42, 4 + 8)             # R+8  start dir = -1 (device cwd = root)
a.raw(0xfc, 0xcc); a.b += a32(DIR);  a.raw(0x42, 4 + 12)   # R+12 dir path
a.raw(0xfc, 0xcc); a.b += a32(NAME); a.raw(0x42, 4 + 16)   # R+16 8.3 name
a.raw(0xfc, 0xcc); a.b += a32(U(BUF)); a.raw(0x42, 4 + 20) # R+20 buffer (uncached)
a.raw(0x80, 1); a.raw(0x42, 4 + 24)               # R+24 max sectors = 1
a.raw(0x2c, 0x00, 0x02); a.raw(0x42, 4 + 28)      # R+28 512 (capacity; out: file size)
a.raw(0x3c); a.raw(0x20, 4)                       # a0 = R
a.raw(0x85, CMD_READ)                             # mov 114,d1
a.raw(0xfc, 0xcc); a.b += a32(FSQ)                # mov 0x22660EA5,d0
a.call(RPC, 0xF0, 76)                             # call 0x6F1BC9E7,[d2,d3,a2,a3],76 -> d0 = status
a.raw(0x1c); a.raw(0xa0, 0); a.br(0xc9, 'OUT')    # exthu d0; status != 0 -> keep digit
a.raw(0x58, 4 + 28); a.raw(0xa0, 0); a.br(0xc8, 'OUT')     # size 0 -> keep digit
a.raw(0xfc, 0xa8); a.b += a32(U(BUF))             # movbu (buf),d0
a.raw(0x28, (-0x30) & 0xFF); a.raw(0xa0, 10); a.br(0xc6, 'OUT')  # not '0'..'9' -> keep digit
a.raw(0x28, 0x30)
a.raw(0xfc, 0x82); a.b += a32(DIGIT)              # movbu d0,(0xAF36DA73)
a.L('OUT'); a.raw(0xf8, 0xfe, 52)                 # add 52,sp
a.L('RET'); a.raw(0xdf, 0xf0, 20)                 # ret [d2,d3,a2,a3],20
stub = a.done()
hook = b'\xdc' + a32(T2 - HOOK) + b'\xcb' * 4
strs = {DIR: b'LOOKS      \0', NAME: b'TEST    TXT\0'}
if __name__ == '__main__':
    b0 = open(sys.argv[1], 'rb').read()
    assert T2 + len(stub) <= DIR and b0[T2 - B0:BUF + 512 - B0] == b'\xff' * (BUF + 512 - T2)
    assert b0[HOOK - B0:HOOK - B0 + 9].hex() == '3e5298fccc61d8d70a'
    for k, v in strs.items(): assert len(v) == 12
    open('canary_stub.bin', 'wb').write(stub)
    p = bytearray(b0); p[T2 - B0:T2 - B0 + len(stub)] = stub
    for k, v in strs.items(): p[k - B0:k - B0 + 12] = v
    open('canary_b0.bin', 'wb').write(p)
    print('stub %d B %08X..%08X; hook %s' % (len(stub), T2, T2 + len(stub) - 1, hook.hex()))
    print(stub.hex())
