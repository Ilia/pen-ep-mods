import struct
B=0x6F191420
VH,TA,P,TS,TG,VPTR,RECTAB,REC=0x6F1B3EC0,0x6F1B3EFA,0x6F1B3F0E,0x6F1B3F7E,0x6F1B3F88,0x6F1B3E80,0x6F1B3E84,0x6F1B3A00
def rel32(op,site,t): return bytes([op])+struct.pack('<i',t-site)
def b8(site,t): v=t-site; assert -128<=v<128; return v&0xff
def chain(site,n,notheavy):
    c=rel32(0xdd,site,VH)+b'\x20\x04'+b'\xa0\x00'
    if -128<=notheavy-(site+len(c))<128: c+=bytes([0xc8,b8(site+len(c),notheavy)])
    else:
        heavy=site+n; c+=bytes([0xc9,b8(site+len(c),heavy)]); c+=b'\xcc'+struct.pack('<h',notheavy-(site+len(c)))
    return c+b'\xcb'*(n-len(c))
S=[]
S.append(('A dispatcher',0x6F56EB80,'a549c817a552c813a54ac816a553c812ca15',
  bytes([0xa5,0x4a,0xc8,b8(0x6F56EB82,0x6F56EBA0),0xa5,0x53,0xc8,b8(0x6F56EB86,0x6F56EBA0)])+rel32(0xdc,0x6F56EB88,TA)+b'\xcb'*5))
for name,a,old,nh in [('B main JPEG',0x6F57212E,'a045c816a049c812a04ac80ea04ec80aa052c806a053c92b',0x6F57216F),
                      ('C 2nd encode',0x6F5725BD,'a045c816a049c812a04ac80ea04ec80aa052c806a053c90e',0x6F5725E1),
                      ('D rec view',0x6F576647,'a045c816a049c812a04ac80ea04ec80aa052c806a053c909',0x6F576666),
                      ('UI1',0x6F3D2650,'a045c816a049c812a04ac80ea04ec80aa052c806a053c975',0x6F3D26DB),
                      ('UI2',0x6F3DFB16,'a045c80aa049c806a04ac926',0x6F3DFB46)]:
    S.append((name,a,old,chain(a,len(old)//2,nh)))
S.append(('P key test',0x6F56F8C2,'a049c806a0',rel32(0xdc,0x6F56F8C2,P)))
S.append(('Soft tail',0x6F56F89A,'cde8fdf03c',rel32(0xdc,0x6F56F89A,TS)))
S.append(('Grainy tail',0x6F56FB15,'cd6dfbf03c',rel32(0xdc,0x6F56FB15,TG)))
S.append(('getter',0x6F1ED575,'fcdc607b2f6f',bytes.fromhex('fca0')+struct.pack('<I',VPTR)))
d=bytearray(open('../../p1.bin','rb').read())
for name,a,old,new in S:
    o=a-B; assert d[o:o+len(old)//2].hex()==old,(name,d[o:o+len(old)//2].hex()); assert len(new)==len(old)//2,name
    d[o:o+len(new)]=new
    print(f'{name:14s} {hex(a)} off {hex(o)} {old} -> {new.hex()}')
stub=open('vig.bin','rb').read(); d[0x6F1B3EC0-B:0x6F1B3EC0-B+len(stub)]=stub
codeslot={69:1,70:0,71:2,72:3,73:5,74:4}
tab=b''.join(struct.pack('<I',REC+codeslot[69+(i if i<6 else i-9)]*192) if (i<6 or 9<=i<15) else b'\0\0\0\0' for i in range(15))
d[VPTR-B:VPTR-B+4]=struct.pack('<I',0x6F2F7B60); d[RECTAB-B:RECTAB-B+60]=tab
d[REC-B:REC-B+6*192]=b'\0'*(6*192)
print('RECTAB',tab.hex())
open('t.bin','wb').write(d)
