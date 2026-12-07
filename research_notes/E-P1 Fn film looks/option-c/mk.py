import sys, json, hashlib
sys.path.insert(0,'/Users/ilia/Source/firmware/camera/code/firmware/tools')
from pathlib import Path
import make
from oe import unpack
R=Path('/Users/ilia/Source/firmware/camera/code/firmware')
def b0(ops, stockname=None):
    spec=json.load(open(R/'builds/e-p1-v25-rc2.json'))
    stock=(R/'firmware'/spec['stock']).read_bytes()
    out,edits=make.apply(stock,ops)
    bad=make.verify(stock,out,edits)
    return unpack(out)[0][0].code, bad
if __name__=='__main__':
    spec=json.load(open(R/'builds/e-p1-v25-rc2.json'))
    c,bad=b0(spec['ops']); print(len(c),bad); open(sys.argv[1],'wb').write(c)
    stock=(R/'firmware'/spec['stock']).read_bytes(); open(sys.argv[2],'wb').write(unpack(stock)[0][0].code)
