"""Independent check of fnc/ops_rc3.json: make.apply + make.verify on the stock file, image == fnc/b0_rc3.bin,
rc2->rc3 block-0 diff limited to the option-B/C areas. python3 -I verify_ops.py"""
import sys, json, hashlib, struct
R = '/Users/ilia/Source/firmware/camera/code/firmware'
sys.path.insert(0, R + '/tools')
import make
from oe import unpack
from pathlib import Path
HERE = Path(__file__).parent
spec = json.load(open(R + '/builds/e-p1-v25-rc2.json'))
stock = (Path(R) / 'firmware' / spec['stock']).read_bytes()
assert hashlib.sha256(stock).hexdigest() == spec['stock_sha256']
ops = json.load(open(HERE.parent / 'fnc' / 'ops_rc3.json'))
out, edits = make.apply(stock, ops)
bad = make.verify(stock, out, edits)
assert not bad, bad
b0 = unpack(out)[0][0].code
assert b0 == (HERE.parent / 'fnc' / 'b0_rc3.bin').read_bytes()
print('ops', len(ops), 'edits', len(edits), 'file sha256', hashlib.sha256(out).hexdigest())
rc2, e2 = make.apply(stock, spec['ops']); r2 = unpack(rc2)[0][0].code
B = 0x6F191420
diff = [i for i in range(len(b0)) if b0[i] != r2[i]]
runs = []
for i in diff:
    if runs and i - runs[-1][1] <= 16: runs[-1][1] = i
    else: runs.append([i, i])
for a, b in runs: print('rc2->rc3 diff %#x-%#x (%d B)' % (B + a, B + b, b - a + 1))
