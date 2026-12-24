"""#42 evidence: every call, jump and pointer that reaches an address in E-P1 block 0.  python3 -I refs.py <b0.bin> 0x6F461F98 ..."""
import struct,sys
b0=open(sys.argv.pop(1),'rb').read(); B=0x6F191420
def calls(t):
    """every call / jmp / calls form and u32 pointer that reaches t"""
    out=[]
    for i in range(len(b0)-6):
        c=b0[i]
        if c in(0xdd,0xdc) and (struct.unpack_from('<i',b0,i+1)[0]+B+i)&0xffffffff==t: out.append((hex(B+i),'call32' if c==0xdd else 'jmp32'))
        elif c in(0xcd,0xcc) and struct.unpack_from('<h',b0,i+1)[0]+B+i==t: out.append((hex(B+i),'call16' if c==0xcd else 'jmp16'))
        elif c in(0xfa,0xfc) and b0[i+1]==0xff and c==0xfa and struct.unpack_from('<h',b0,i+2)[0]+B+i==t: out.append((hex(B+i),'calls16'))
        elif c==0xfc and b0[i+1]==0xff and (struct.unpack_from('<i',b0,i+2)[0]+B+i)&0xffffffff==t: out.append((hex(B+i),'calls32'))
    p=struct.pack('<I',t); at=-1
    while (at:=b0.find(p,at+1))>=0: out.append((hex(B+at),'ptr'))
    return out
if __name__=='__main__':
    for a in sys.argv[1:]:
        print(a,calls(int(a,16)))
