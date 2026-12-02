"""Place an E101 function in E085 by its callers: every E101 call to it whose call instruction is paired
(build/xmap-e101-e085.i32) votes for the target of the paired E085 call.   python3 -I emulator/bycallers.py 0x7E426045 ..."""
import array, struct, sys
from collections import Counter
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
A_BASE, B_BASE = 0x7E421020, 0x6E601420
pairs = array.array("i"); pairs.frombytes((ROOT / "build/xmap-e101-e085.i32").read_bytes())
a = (ROOT / "build/OLY_E_101_1600_0000_0000/b0.bin").read_bytes()
b = (ROOT / "build/OLY_E_085_1600_0000_0000/b0.bin").read_bytes()

def target(img, o):
    if img[o] == 0xCD: return o + struct.unpack_from("<h", img, o + 1)[0]
    if img[o] == 0xDD: return o + struct.unpack_from("<i", img, o + 1)[0]
    return None

for arg in sys.argv[1:]:
    t = int(arg, 16) - A_BASE
    sites = [o for o in range(len(a) - 7) if a[o] in (0xCD, 0xDD) and target(a, o) == t]
    votes = Counter(B_BASE + target(b, pairs[o]) for o in sites if pairs[o] >= 0 and target(b, pairs[o]) is not None)
    print(f"{arg}: {len(sites)} callers, {sum(votes.values())} paired ->", ", ".join(f"{k:#x} x{v}" for k, v in votes.most_common(3)))
