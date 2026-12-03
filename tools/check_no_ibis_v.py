"""Check 2 for Disable IBIS on the TruePic V bodies (E-P1, E-P2): edit 1 alone, because they have no request 30.

    python3 -I tools/check_no_ibis_v.py          exit 0 when every fact holds on both stock files

Facts (bodies/e-p2/NOTES.md): (1) edit 1, the stabiliser-type setter, found by the E-PM2 fingerprint; (2) the
updater's two type tests branch, for type != 1, straight to the code that prints NON_STAB and BURE_FUZAI, so a
patched body still takes card updates; (3) the BC sync-request entry accepts only codes 2, 7, 10 and 20: request 30,
which edit 2 blocks on the E-PM2 and E-P3, does not exist.
"""
import re, struct, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from no_ibis_sites import find
from oe import ROOT, unpack

BASES = {"OLY_E_070_1302_0000_0000.BIN": 0x6F181420, "OLY_E_068_1402_0000_0000.BIN": 0x6F191420}   # block-0 runtime
SYNC = re.compile(rb"\xf0\x62\xa0\x02\xc8.\xa0\x07\xc8.\xa0\x0a\xc8.\xa0\x14\xc8.\xca", re.S)       # cmp 2/7/10/20, bra


def calls_to(code: bytes, target: int) -> list[int]:
    """Offsets of every `call d16` (CD) and `call d32` (DD) to block offset `target`."""
    out = []
    for i in range(len(code) - 4):                   # a DD's 4-byte offset needs i + 5 <= len(code)
        if code[i] == 0xCD and i + struct.unpack_from("<h", code, i + 1)[0] == target:
            out.append(i)
        elif code[i] == 0xDD and i + struct.unpack_from("<i", code, i + 1)[0] == target:
            out.append(i)
    return out


def check(code: bytes, base: int) -> list[str]:
    """The facts above for one main block; returns the ones that fail."""
    sites = find(code)["edit1"]
    if len(sites) != 1:
        return [f"edit 1 (stabiliser-type setter) found {len(sites)} times, not once"]
    edit1, bad = sites[0], []
    getter = edit1 + 10                               # setter: mov 1,d0 (the edited byte); movhu d0,(var); retf
    branches = set()
    for c in calls_to(code, getter):                  # call getter; exthu d0; cmp 1,d0; bne T
        n = 5 if code[c] == 0xCD else 7               # call d16 / call d32, each with its register byte and stack
        if code[c + n:c + n + 4] == b"\x1c\xa0\x01\xc9":
            branches.add(c + n + 3 + struct.unpack_from("<b", code, c + n + 4)[0])
    for name in (b"NON_STAB", b"BURE_FUZAI"):
        m = re.search(rb"\[firmup\]:?(?:\.\.\.)?" + name + rb"\n", code)
        loads = [x.start() - 2 for x in re.finditer(re.escape(struct.pack("<I", base + m.start())), code)] if m else []
        if not m or not any(l in branches for l in loads):
            bad.append(f"type != 1 does not branch to the {name.decode()} message")
    if len(SYNC.findall(code)) != 1:
        bad.append("BC sync-request entry accepting only 2, 7, 10, 20 not found exactly once")
    return bad


def main() -> int:
    failed = []
    for name, base in BASES.items():
        code = unpack((ROOT / "firmware" / name).read_bytes())[0][0].code
        bad = check(code, base)
        failed += bad
        print(f"{name}: " + (f"edit 1 at {find(code)['edit1'][0]:#x}: PASS" if not bad else "FAIL\n  " + "\n  ".join(bad)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
