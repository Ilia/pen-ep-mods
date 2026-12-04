# Usage: python3 -I stageB_menu_row.py DECODED_BLOCK0.bin  (prints the edit list; asserts every stock byte)
# Stage B (row only) data + edit list for the E-P1 1.4: re-enable dormant row info 264 (prm 0x9A21) as
# Custom Menu A row 8 "PEAKING" OFF/RED/YELLOW/WHITE. Prints the edit list; self-checks stock bytes.
import struct,sys
B=0x6F191420
b=open(sys.argv[1] if len(sys.argv)>1 else 'b0.bin','rb').read()
def rd(a,n): return b[a-B:a-B+n]
def u32(a): return struct.unpack_from('<I',b,a-B)[0]
P=lambda *v: struct.pack('<'+'I'*len(v),*v)
F0=0x6F32E400                          # free (0xFF, unreferenced) up to 0x6F33C800
assert rd(F0,0x2600)==b'\xff'*0x2600
INFO=264; NS=129                        # screen 5: 129 states
ST,SM,P3,P4=0x6F46CC44,0x6F46E678,0x6F46EB00,0x6F46EA3C
GA=0x6F46E898                            # group A record {hdr, items, n, flags}
assert u32(0x6F477924)==NS and u32(0x6F47792C)==ST and u32(0x6F477930)==P3 and u32(0x6F477934)==P4 and u32(0x6F46EA34)==SM
assert u32(GA+4)==0x6F46E87C and u32(GA+8)==7 and u32(GA+12)==0x6F46E88A
# --- layout in free space
a=F0; out={}
def put(name,data,al=4):
    global a
    a=(a+al-1)//al*al; out[name]=(a,data); a+=len(data); return out[name][0]
# state table: copy, rows 15 (MF ASSIST) -> new 129, list 78 -> new 130
st=bytearray(rd(ST,52*NS))
def S(i): return list(struct.unpack_from('<13I',st,52*i))
s15,s16,s78=S(15),S(16),S(78)
assert s15[2]==16 and s16[0]==15 and s15[6]==78 and s78[0]==0x200000|78
s15[2]=129; s16[0]=129
row=list(s15); row[0]=15; row[2]=16; row[6]=130; row[8]=130
lst=list(s78); lst[0]=lst[2]=0x200000|130; lst[4]=lst[8]=lst[10]=129
struct.pack_into('<13I',st,52*15,*s15); struct.pack_into('<13I',st,52*16,*s16)
st+=struct.pack('<13I',*row)+struct.pack('<13I',*lst)
nST=put('states',bytes(st))
sm=rd(SM,4*NS)+P(0x10800,0x10801); nSM=put('statemap',sm)
items=rd(0x6F46E87C,14)+struct.pack('<H',INFO); nIT=put('items',items,2)
flags=rd(0x6F46E88A,14)+struct.pack('<H',1); nFL=put('flags',flags,2)
def lst2000(addr):
    w=[];k=0
    while True:
        v=u32(addr+4*k); w.append(v); k+=1
        if v==2000: return w
p3=lst2000(P3); p4=lst2000(P4)
nP3=put('p3',P(*(p3[:-1]+[129<<16|INFO,2000])))
nP4=put('p4',P(*(p4[:-1]+[130<<16|INFO,2000])))
nVL=put('values',bytes([0,1,2,3]))
# texts (GUI id = text index + 56): OFF 156, R:RED 429, Ye:YELLOW 427, label/WHITE: overwritten ids
LABEL=451+56; WHITE=422+56; RED=373+56; YEL=371+56; OFF=156
# current-value list for op 52 (entry 0x6F4612A0): {key 1, 0, value, element, 0}
EL_OFF,EL_RED,EL_YEL,EL_WHT=590,591,1239,1240
nOP=put('op52',b''.join(struct.pack('<HHIHH',1,0,v,e,0) for v,e in ((0,EL_OFF),(1,EL_RED),(2,EL_YEL),(3,EL_WHT))))
# value elements: copy of element 590 with the text changed
e590=rd(0x6F3FE5E8,48)
def velem(t): x=bytearray(e590); struct.pack_into('<H',x,8,t); return bytes(x)
nEY=put('elemYellow',velem(YEL)); nEW=put('elemWhite',velem(WHITE))
# popup: 4 entries in the layout of element 603 ({444} SET UP, 3 entries, field 0), one more row at y+32
E603=0x6F3FEB28
R=lambda k: bytearray(rd(E603+24*k,24))
assert struct.unpack_from('<2H',R(1),0)==(3,525) and struct.unpack_from('<2H',R(2),0)==(21,64)
assert struct.unpack_from('<4H',R(5),0)==(8,43,150,38) and struct.unpack_from('<5H',R(8),0)==(8,45,216,54,156)
pop=bytearray(R(0)); t=R(1); struct.pack_into('<H',t,2,LABEL); pop+=t
for k in range(4):
    r=R(2); struct.pack_into('<H',r,6,38+32*k); pop+=r
for k in range(4):
    r=R(5); struct.pack_into('<H',r,6,38+32*k); struct.pack_into('<H',r,8,k); pop+=r
for k,tx in enumerate((OFF,RED,YEL,WHITE)):
    r=R(8); struct.pack_into('<H',r,6,54+32*k); struct.pack_into('<H',r,8,tx); struct.pack_into('<H',r,12,k); pop+=r
pop+=bytes(24)
nPOP=put('popup',bytes(pop))
end=a
# --- edits of stock bytes: (address, stock, new, note)
E=[(0x6F477924,P(NS),P(NS+2),'screen 5: number of states 129 -> 131'),
   (0x6F47792C,P(ST),P(nST),'screen 5: state table -> copy with rows 129/130'),
   (0x6F477930,P(P3),P(nP3),'screen 5: row-state->item list'),
   (0x6F477934,P(P4),P(nP4),'screen 5: list-state->item list'),
   (0x6F46EA34,P(SM),P(nSM),'Custom Menu template: state map'),
   (GA+4,P(0x6F46E87C),P(nIT),'group A items'),(GA+8,P(7),P(8),'group A rows 7 -> 8'),(GA+12,P(0x6F46E88A),P(nFL),'group A flags'),
   (0x6F4A5074,P(0x6F49FE6A),P(nVL),'value list of info 264: [0,1] -> [0,1,2,3]'),(0x6F4A507C,struct.pack('<H',2),struct.pack('<H',4),'value count 2 -> 4'),
   (0x6F4612A4,P(0x6F4604B8),P(nOP),'op-52 value->element list of 264'),(0x6F4612A8,P(2),P(4),'op-52 count 2 -> 4'),
   (0x6F45AA0C+4*588,P(0x6F3FE4B0),P(nPOP),'element 588 (popup of 264) -> 4-entry popup'),
   (0x6F45AA0C+4*1239,P(0x6F45A2F0),P(nEY),'free element 1239 -> YELLOW'),
   (0x6F45AA0C+4*1240,P(0x6F45A2F0),P(nEW),'free element 1240 -> WHITE'),
   (0x6F3FE440,struct.pack('<H',730),struct.pack('<H',LABEL),'row element 587: label 730 (blank) -> text 451'),
   (0x6F3FE620,struct.pack('<H',154),struct.pack('<H',RED),'element 591: ON -> R:RED')]
for ad,s,n,why in E:
    assert rd(ad,len(s))==s,(hex(ad),rd(ad,len(s)).hex(),s.hex())
if __name__=='__main__':
    print('new data %d B at %08X..%08X'%(end-F0,F0,end))
    for k,(ad,d) in out.items(): print('  %-10s %08X %5d B (block-0 0x%X)'%(k,ad,len(d),ad-B))
    for ad,s,n,why in E: print('  %08X (0x%X) %s -> %s  %s'%(ad,ad-B,s.hex(),n.hex(),why))
    print('block 1 (English): 0x21E8C0 text 451 EYEPIECE SHUTTER -> PEAKING; 0x21E664 text 422 DIAL MENU -> WHITE')
    for t,o,old in (('PEAKING',0x21E8C0,16),('WHITE',0x21E664,9)):
        rec=struct.pack('<2H',len(t),1)+t.encode('utf-16-le')+b'\0\0'
        print('   %s %s (fits in %d B)'%(hex(o),rec.hex(),4+2*old+2)); assert len(rec)<=4+2*old+2
