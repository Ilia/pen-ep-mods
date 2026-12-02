"""Find EPM2Mod's two "Disable IBIS" edits (data/specs/no-ibis.json) in another body's firmware.

    python3 -I tools/no_ibis_sites.py firmware/*.BIN

Edit 1, stabiliser type: the setter `mov 1,d0; movhu d0,(abs32); retf` followed by its getter
`movhu (same abs32),d0; retf`. Accepted only with the E-PM2 fingerprint: setter called once, getter 8 times.
Patch: the `01` -> `00`.
Edit 2, BC sync request 30: `movbu (damage),d0; ...; cmp 2,d0; bne` before `mov 0x8202,d0` (reply "unavailable").
Patch: `bne d8` -> `nop; nop` (CB CB).
Offsets are in the decoded main code block (block 0).
"""
import re, struct, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from oe import unpack

SETTER = re.compile(rb"\x80\x01\xfc\x83(....)\xde\x00\x00\xfc\xac\1\xde", re.S)
REQ30 = re.compile(rb"\xfc\xa8....\xf8\x24\x0c\xa0\x02(\xc9.)\x91\x51\x71\xa0\x00\xc8.\xf0\x05\xfc\xcc\x02\x82\x00\x00", re.S)


def call_counts(code: bytes, targets: set[int]) -> dict[int, int]:
    """Count MN103 `call d16` (CD) and `call d32` (DD) instructions that land on each target."""
    counts = dict.fromkeys(targets, 0)
    for i in range(len(code) - 2):
        op = code[i]
        if op == 0xCD:
            t = i + struct.unpack_from("<h", code, i + 1)[0]
        elif op == 0xDD and i + 5 <= len(code):
            t = i + struct.unpack_from("<i", code, i + 1)[0]
        else:
            continue
        if t in counts:
            counts[t] += 1
    return counts


def find(code: bytes) -> dict:
    setters = [m.start() for m in SETTER.finditer(code)]
    counts = call_counts(code, {s for s in setters} | {s + 11 for s in setters})
    edit1 = [s + 1 for s in setters if counts[s] == 1 and counts[s + 11] == 8]
    edit2 = [m.start(1) for m in REQ30.finditer(code)]
    return {"edit1": edit1, "edit2": edit2}


if __name__ == "__main__":
    for f in map(Path, sys.argv[1:]):
        code = unpack(f.read_bytes())[0][0].code
        r = find(code)
        e1 = ", ".join(f"{o:#x} ({code[o]:02x}->00)" for o in r["edit1"]) or "NOT FOUND"
        e2 = ", ".join(f"{o:#x} ({code[o:o+2].hex()}->cbcb)" for o in r["edit2"]) or "NOT FOUND"
        print(f"{f.name}: edit1 {e1} | edit2 {e2}")
