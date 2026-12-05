# Applies the "hide PICTURE MODE outside P/A/S/M" delta to a v23 block 0 (asserting every old byte), for checking only.
import struct,sys
B=0x6F191420
img=bytearray(open(sys.argv[1],'rb').read())
def put(a,old,new):
    o=a-B; cur=bytes(img[o:o+len(old)])
    assert cur==old,(hex(a),cur.hex(),old.hex()); img[o:o+len(new)]=new
code=open('lcm_fixed.bin','rb').read()
put(0x6F1B4300,b'\xff'*len(code),code)
R=struct.pack('<6HHHII',8,193,0,0,0,3,3,0,0,0x6F332D70)[:24]
R=struct.pack('<HHHHHHHHII',8,193,0,0,0,3,3,0,0,0x6F332D70)
L=struct.pack('<9H',0,0,0,65,168,0, 0,0,594)
put(0x6F332D40,b'\xff'*48,R+b'\0'*24)
put(0x6F332D70,b'\xff'*len(L),L)
put(0x6F332654,bytes.fromhex('c1333e6f'),struct.pack('<I',0x6F1B4335))   # s0 open -> J
put(0x6F3326AC,bytes.fromhex('6a343e6f'),struct.pack('<I',0x6F1B431C))   # row 2 (WB) down -> H
put(0x6F33270C,bytes.fromhex('6a343e6f'),struct.pack('<I',0x6F1B431C))   # row 4 (2053) up -> H
put(0x6F45E898,bytes.fromhex('002b336f'),struct.pack('<I',0x6F332D40))   # element 4003 -> op-193 gate
put(0x6F45B354,bytes.fromhex('b0e73f6f'),struct.pack('<I',0x6F332B00))   # element 594 -> the column cell
assert img[0x6F3326A8-B:0x6F3326AA-B]==b'\x03\x00' and img[0x6F332708-B:0x6F33270A-B]==b'\x03\x00'
open(sys.argv[2],'wb').write(img); print('R',R.hex()); print('L',L.hex()); print('code',code.hex())
