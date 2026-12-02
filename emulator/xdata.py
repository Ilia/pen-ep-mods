"""Place E101 code and data addresses in E085 with the saved instruction pairs (build/xmap-e101-e085.i32).
Code: the pair itself. Data: every E101 instruction that holds the address as a 32-bit immediate and is paired votes
for the immediate its E085 pair holds.   python3 -I emulator/xdata.py NAME=0xADDR ..."""
import array, struct, sys
from collections import Counter
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
A, B = 0x7E421020, 0x6E601420
p = array.array("i"); p.frombytes((ROOT / "build/xmap-e101-e085.i32").read_bytes())
a = (ROOT / "build/OLY_E_101_1600_0000_0000/b0.bin").read_bytes()
b = (ROOT / "build/OLY_E_085_1600_0000_0000/b0.bin").read_bytes()
for arg in sys.argv[1:]:
    name, v = arg.split("="); v = int(v, 16); o = v - A
    if 0 <= o < len(a) and p[o] >= 0:
        print(f"{name:28} {v:#x} -> {B + p[o]:#x}  (code pair)"); continue
    pat = struct.pack("<I", v); votes = Counter(); refs = 0
    i = a.find(pat)
    while i >= 0:
        refs += 1
        for back in (2, 1, 3):                       # the immediate follows a 1-3 byte opcode prefix
            s = i - back
            if s >= 0 and p[s] >= 0:
                votes[struct.unpack_from("<I", b, p[s] + back)[0]] += 1; break
        i = a.find(pat, i + 1)
    best = votes.most_common(2)
    print(f"{name:28} {v:#x} -> " + (f"{best[0][0]:#x}  ({best[0][1]} of {refs} refs" + (f"; next {best[1][0]:#x} x{best[1][1]})" if len(best) > 1 else ")") if best else f"?  ({refs} refs, none paired)"))
