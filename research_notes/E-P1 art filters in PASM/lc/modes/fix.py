import struct,sys
b=bytearray(open('lcm.bin','rb').read())
for line in open('rel.txt'):
    off,typ,val,name,add=line.split(); off=int(off,16); v=int(val,16)+int(add)-off
    n={'R_MN10300_PCREL32':4,'R_MN10300_PCREL16':2,'R_MN10300_PCREL8':1}[typ]
    b[off:off+n]=(v & ((1<<(8*n))-1)).to_bytes(n,'little')
    assert -(1<<(8*n-1))<=v<(1<<(8*n-1)), line
open('lcm_fixed.bin','wb').write(b); print(b.hex(), len(b))
# splice into copy of release for disassembly check
B=0x6F191420; img=bytearray(open(sys.argv[1],'rb').read()); A=0x6F1B4300
img[A-B:A-B+len(b)]=b; open('img.bin','wb').write(img)
