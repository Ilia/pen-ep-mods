# Builds the stage-2 overlay stub bytes (T trampoline + S body) and the hook bytes; self-checks.
import struct
T=0x6F1B1A20
def a32(v): return struct.pack('<I', v & 0xFFFFFFFF)
class Asm:
    def __init__(s,base): s.base=base; s.b=bytearray(); s.lab={}; s.fix=[]
    @property
    def pc(s): return s.base+len(s.b)
    def L(s,n): s.lab[n]=s.pc
    def raw(s,*x): s.b+=bytes(x)
    def br(s,op,n): s.fix.append((len(s.b),n)); s.raw(op,0)
    def call(s,t,regs,fr): s.b+=b'\xdd'+a32(t-s.pc)+bytes([regs,fr])
    def jmp(s,t): s.b+=b'\xdc'+a32(t-s.pc)
    def done(s):
        for off,n in s.fix:
            r=s.lab[n]-(s.base+off); assert -128<=r<128; s.b[off+1]=r&0xFF
        return bytes(s.b)
R0,RD2,RD2D3A2=0x00,0x80,0xE0
a=Asm(T)
# --- T: entered by jmp from 0x6F52FB4E (frame of call 0x6F52FB4E,[a2],12 already built)
a.L('T'); a.call(0,0,0)  # placeholder, patched below once S is known
a.raw(0x3e); a.raw(0x52); a.raw(0x98)                       # replay: mov sp,a2; inc4 a2; mov a2,a0
a.raw(0xfc,0xcc); a.b+=a32(0x0AD7D861)                       # replay: mov 0x0AD7D861,d0
a.jmp(0x6F52FB57)                                            # back into 0x6F52FB4E
S=a.pc
a.b[0:7]=b'\xdd'+a32(S-T)+bytes([0x00,12])                   # call S,[],12
# --- S
a.raw(0xfc,0xa8); a.b+=a32(0x601F79A5); a.raw(0xa0,1); a.br(0xc9,'OFF')   # MF copy == 1
a.raw(0xfc,0xa8); a.b+=a32(0x601F79AD); a.raw(0xa0,1); a.br(0xc9,'OFF')   # focus_lv == 1
a.raw(0xfc,0xa4); a.b+=a32(0x6025D328); a.raw(0xa0,60); a.br(0xc9,'OFF')  # mov wait time-out == 60 (through running)
a.raw(0xfc,0xa8); a.b+=a32(0x60266769); a.raw(0xa0,0); a.br(0xc8,'DONE')  # face task owns plane -> leave
a.raw(0xfc,0xa8); a.b+=a32(0x6025B909); a.raw(0xa0,2); a.br(0xc8,'DONE')  # already shown
a.call(0x6F5220CB,RD2,8); a.raw(0x14); a.raw(0xa0,0); a.br(0xc9,'DONE')  # gate == 0
a.raw(0x80,100); a.raw(0xf8,0x93,4)                          # x=100
a.raw(0x80,80);  a.raw(0xf8,0x93,6)                          # y=80
a.raw(0x80,120); a.raw(0xf8,0x93,8)                          # w=120
a.raw(0x80,80);  a.raw(0xf8,0x93,10)                         # h=80
a.raw(0x2c,0x01,0x1f); a.raw(0x85,1); a.raw(0x3c); a.raw(0x20,4); a.raw(0x95,1)  # id 0x1F01, n=1, a0=sp+4, a1=palette 1
a.call(0x6F52F2C5,0xF0,68)                                   # draw (clears buffer, then box)
a.raw(0x80,2); a.raw(0x2d,0x01,0x1f)                         # kind 2, id 0x1F01
a.call(0x6F520F17,RD2D3A2,16)                                # show
a.br(0xca,'DONE')
a.L('OFF')
a.raw(0xfc,0xa8); a.b+=a32(0x6025B909); a.raw(0xa0,2); a.br(0xc9,'DONE')  # not shown -> nothing
a.raw(0xfc,0xa8); a.b+=a32(0x60266769); a.raw(0xa0,0); a.br(0xc8,'DONE')  # face task owns it -> leave
a.raw(0x80,4); a.raw(0x04)                                   # kind 4, d1=0
a.call(0x6F520F17,RD2D3A2,16)                                # hide + restore
a.L('DONE'); a.raw(0xdf,0x00,12)                             # ret [],12
stub=a.done()
hook=b'\xdc'+a32(T-0x6F52FB4E)+b'\xcb'*4
if __name__=='__main__':
    assert len(hook)==9 and stub[7:10]==b'\x3e\x52\x98'
    assert T+len(stub) <= 0x6F1B6CF0
    open('stub.bin','wb').write(stub); open('hook.bin','wb').write(hook)
    print('stub %d bytes at %08X..%08X'%(len(stub),T,T+len(stub)-1)); print(stub.hex()); print('hook', hook.hex())
