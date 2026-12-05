import struct,sys
B=0x6F191420
b=open('/private/tmp/claude-501/-Users-ilia-Source-shuttertime-marketing/5869423d-1ecb-4f20-98bf-3f8149e0a18a/scratchpad/p1.bin','rb').read()
u32=lambda a:struct.unpack_from('<I',b,a-B)[0]
u16=lambda a:struct.unpack_from('<H',b,a-B)[0]
T=0x6F48F7E0
want=set(int(x) for x in sys.argv[1:])
for i in range(52):
  e=T+20*i
  it,alt,rp,nr,x,g,s=struct.unpack_from('<HHIHHII',b,e-B)
  if want and it not in want and alt not in want: continue
  print('entry %d @%#x item %d alt %d rules %#x n %d x %d get %#x set %#x'%(i,e,it,alt,rp,nr,x,g,s))
  for r in range(nr):
    ra=rp+16*r
    cp,nc,c2,mp,nm,m2=struct.unpack_from('<IHHIHH',b,ra-B)
    conds=[]
    for k in range(nc):
      ci,cv,cg=struct.unpack_from('<HHI',b,cp-B+8*k)
      conds.append('%d==%d%s'%(ci,cv,(' g%#x'%cg) if cg else ''))
    maps=[struct.unpack_from('<HH',b,mp-B+4*k) for k in range(nm)]
    print('  rule %d @%#x [%s] map %s %s'%(r,ra,', '.join(conds),' '.join('%d>%d'%m for m in maps),(c2,m2)))
