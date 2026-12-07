"""E-P1 2.6 aspect ratios, stage 5: single-factor tests for the 65:24 live-view freeze (2026-12-07).

    python3 -I build_ar5.py <out-dir> [ar4a-spec.json]        (default: builds/e-p1-v26-ar4a.json, 349 ops)

ar4a on the camera: live view freezes the moment 65:24 (code 9) is selected, in every INFO mode; the 4-tile multi live view
(index 0, message 0x820000C1) still moves; MENU and shooting work and the files are right.  Every LV-time value read by code 9 is
already code 8's, so the build tests the three things left (each one op list, on top of ar4a):

 ar5t  label test    text 534 (GUI 590) "65:24" -> "XPAN" (4 chars like 21:9 / 5:4).  Nothing else.
 ar5s  routing test  code 9 goes exactly where code 8 goes in every still / preview branch and table: the four crop chains send 9
                     to code 8's block (`beq` displacement), the cap chain re-enters code 8's test (mov 8,d0; jmp), the five stubs
                     and their hooks are dropped, and every code-9 table value (W/H rows, size lists, size sets, A-H, T1/T2, pairs,
                     area %) := code 8's.  Files at 65:24 are then 21:9 (test only).  The label stays "65:24".
 ar5i  index test    LV index of code 9: 8 -> 7 (code->index jump table 0x6F595B4C entry 9 -> code 8's block 0x6F533E07).  One 4-byte
                     op.  65:24 then runs the LV display path with exactly 21:9's index; JPEG, label, bars unchanged.
 ar5x  all three     ar5t + ar5s + ar5i.

Writes e-p1-<name>-oplist.json (spec, no sha256 pin) and p0-<name>.bin (patched block 0) for each.
"""
import hashlib, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import build_ar4 as b4
import make
from oe import unpack

BASE = b4.BASE
AR4A = b4.ROOT / "builds" / "e-p1-v26-ar4a.json"
STOCK_SHA = "899ff014b2428ecb4a7032f6a086173c631648a3c633728137c644ca759e559d"   # ar4a patched firmware

LABEL = "XPAN"
LABEL_OFF = 0x21EFE6                       # block 1, English text 534 (GUI 590), ar4a op
INDEX_JT = 0x6F595B6C                      # code->index jump table 0x6F595B4C, entry of code 9 (stock 0x6F533E0B: mov 8,d2)
INDEX_7 = 0x6F533E07                       # entry of code 8 (mov 7,d2)

STUBS = [0x6F1B4B00, 0x6F1B4B0C, 0x6F1B4B1C, 0x6F1B4B2C, 0x6F1B4B38]
HOOKS = [0x6F5567F3, 0x6F56ECF4, 0x6F56F062, 0x6F56F9C9]                      # code-9 blocks of the four crop chains
BEQ9 = {0x6F5567B2: 0x6F556817, 0x6F56ECA7: 0x6F56ECC4, 0x6F56F011: 0x6F56F027, 0x6F56F989: 0x6F56F99D}   # `beq` of code 9 -> code 8's block
CAP_HOOK, CAP_TEST8 = 0x6F54FF1F, 0x6F54FF05                                  # cap chain: 11 B hook, `cmp 8,d0`

# code-9 table ops of ar4a: (address of the op, distance back to code 8's value); the new value is code 8's bytes in the ar4a image
STRIDE = {0x6F5ADDD0: 36, 0x6F5ADF14: 36}                                     # W / H rows
STRIDE.update({a: 8 for a in (0x6F3EE6C8, 0x6F3EEB30, 0x6F3EEAE0, 0x6F3EEA90, 0x6F3EEA40, 0x6F3EE9F0, 0x6F3EE900, 0x6F3EE860, 0x6F3EE720)})
STRIDE.update({a: 4 for a in b4.SETS9 + [b4.PAIR9]})
STRIDE.update({a: 2 for a in (0x6F5AE07A, 0x6F5AE08C, 0x6F5AE09E, 0x6F5AE0B0, 0x6F5AE0C2, 0x6F5AE0E6, 0x6F5AE15C, 0x6F5AE16E)})   # A B C D E F G H
STRIDE.update({0x6F5AD8F4: 1, 0x6F5AD8FD: 1})                                 # T1, T2
AREA = b4.AREA                                                                # 2 B {code 8, code 9}: both := code 8


def off(a): return f"{a - BASE:#x}"


def find(ops, block, offset):
    k = [i for i, o in enumerate(ops) if o["block"] == block and int(o["offset"], 16) == offset]
    assert len(k) == 1, (block, hex(offset))
    return k[0]


def fx(ops, a): return find(ops, 0, a - BASE)


def op(a, expect, new, note):
    assert len(expect) == len(new) and expect != new, hex(a)
    return {"block": 0, "offset": off(a), "expect": expect.hex(), "new": new.hex(), "note": note}


def label(ops):
    """ar5t: the 65:24 text shortened to 4 chars (header len 4, flag 1, chars, 0 terminator), zero padded to the ar4a op's length"""
    i = find(ops, 1, LABEL_OFF)
    o = ops[i]
    n = len(bytes.fromhex(o["new"]))
    new = b"".join(c.to_bytes(2, "little") for c in [len(LABEL), 1, *map(ord, LABEL), 0]).ljust(n, b"\0")
    assert len(new) == n
    ops[i] = dict(o, new=new.hex(), note=f"English text 534 (GUI 590) -> '{LABEL}' (4 chars like 21:9 / 5:4), in place (ar5t)")


def route(ops, img, s0):
    """ar5s: code 9 := code 8 in every still / preview branch and table.  `img` = ar4a block 0, `s0` = stock block 0"""
    out = [o for o in ops if not (o["block"] == 0 and int(o["offset"], 16) + BASE in STUBS + HOOKS + [CAP_HOOK])]
    assert len(ops) - len(out) == len(STUBS) + len(HOOKS) + 1
    at = lambda a, n=1: img[a - BASE:a - BASE + n]
    for a, v in STRIDE.items():
        i = fx(out, a)
        n = len(bytes.fromhex(out[i]["new"]))
        out[i] = dict(out[i], new=at(a - v, n).hex(), note=out[i]["note"] + " | := code 8 (ar5s)")
    for a in AREA:
        i = fx(out, a)
        out[i] = dict(out[i], new=(at(a) * 2).hex(), note=out[i]["note"] + " | code 9 := code 8 (ar5s)")
    for a, t in BEQ9.items():
        old = s0[a + 1 - BASE:a + 2 - BASE]
        assert s0[a - BASE] == 0xC8, hex(a)
        out.append(op(a + 1, old, bytes([t - a]), f"crop chain `beq` of code 9 at {a:#x} -> code 8's block {t:#x} (ar5s)"))
    rel = (CAP_TEST8 - (CAP_HOOK + 2)) & 0xFFFFFFFF
    out.append(op(CAP_HOOK, s0[CAP_HOOK - BASE:CAP_HOOK - BASE + 11], bytes([0x80, 0x08, 0xDC]) + rel.to_bytes(4, "little") + b"\xcb" * 4,
                  "playback cap chain, code 9: mov 8,d0; jmp 0x6F54FF05 (re-enters code 8's test and block) (ar5s)"))
    return out


def index(ops, s0):
    """ar5i: LV index of code 9 = 7"""
    new = INDEX_7.to_bytes(4, "little")
    ops.append(op(INDEX_JT, s0[INDEX_JT - BASE:INDEX_JT - BASE + 4], new, "code->LV index table 0x6F595B4C entry 9: index 8 -> index 7 (code 8's block, ar5i)"))


DESC = {"ar5t": "ar4a + the 65:24 label shortened to 'XPAN' (4 chars). Test: if live view unfreezes, the label draw is the cause.",
        "ar5s": "ar4a + code 9 routed exactly like code 8 in every still/preview branch and table (files at 65:24 are 21:9). Test only.",
        "ar5i": "ar4a + LV index of code 9 = 7 (21:9's). One 4-byte op. If live view unfreezes, LV index 8 is the cause.",
        "ar5x": "ar4a + ar5t + ar5s + ar5i."}


def build(spec, s0, img, name):
    ops = [dict(o) for o in spec["ops"]]
    if name in ("ar5t", "ar5x"): label(ops)
    if name in ("ar5s", "ar5x"): ops = route(ops, img, s0)
    if name in ("ar5i", "ar5x"): index(ops, s0)
    return ops


def main(out, ar4a=AR4A):
    spec = json.loads(Path(ar4a).read_text())
    assert len(spec["ops"]) == 349
    stock = (b4.ROOT / "firmware" / spec["stock"]).read_bytes()
    s0 = unpack(stock)[0][0].code
    base_p, edits = make.apply(stock, spec["ops"])
    assert hashlib.sha256(base_p).hexdigest() == STOCK_SHA, "not the ar4a build"
    img = unpack(base_p)[0][0].code
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    res = {}
    for name in ("ar5t", "ar5s", "ar5i", "ar5x"):
        sp, patched = b4.finish(spec, stock, build(spec, s0, img, name), f"e-p1-v26-{name}")
        sp["description"] = f"E-P1 1.4, 2.6 aspect ratios stage 5, 65:24 freeze test. {DESC[name]} research_notes/E-P1 aspect ratios/"
        (out / f"e-p1-{name}-oplist.json").write_text(json.dumps(sp, indent=1))
        (out / f"p0-{name}.bin").write_bytes(unpack(patched)[0][0].code)
        res[name] = (len(sp["ops"]), hashlib.sha256(patched).hexdigest())
        print(f"{name}: ops {res[name][0]}; apply+verify OK; sha256 {res[name][1]}")
    return res


if __name__ == "__main__":
    main(*sys.argv[1:])
