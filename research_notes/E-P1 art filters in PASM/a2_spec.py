# Usage (repo root): python3 -I "research_notes/E-P1 art filters in PASM/a2_spec.py"
# Writes builds/e-p1-no-ibis-peaking-films-pasm-a2.json: e-p1-no-ibis-peaking-films-v22 plus route A (README.md here):
# the getter stub (Picture Mode 7-12 -> art codes 70/69/71/72/74/73 for the shooting-mode reads in P/A/S/M; 7-12 read
# as NATURAL by the picture-mode reads), 14 redirected getter calls, and the shooting-menu PICTURE MODE list grown
# from 6 to 12 entries (the six film looks, named as in the ART menu). FIRMWARE shows BODY 2.4.
# New data is written as "parts": stock copies where 8+ bytes match block 0, hex for new bytes.
import hashlib, json, struct, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from make import part
from oe import unpack

B, G, T, D = 0x6F191420, 0x6F1C0401, 0x6F1B2200, 0x6F330600   # base, getter, stub, new menu data
EL = 0x6F45AA0C                                                  # element pointer table
c = unpack((ROOT / "firmware/OLY_E_068_1402_0000_0000.BIN").read_bytes())[0][0].code
rd = lambda a, n: c[a - B:a - B + n]
u32 = lambda a: struct.unpack_from("<I", c, a - B)[0]
hx = lambda o: f"{o:#x}"

# --- stub (assembled from stub.s: see README.md, Part 1); branch targets checked by disassembly below ------------------
call = lambda at: b"\xdd" + struct.pack("<i", G - at) + b"\xc0\x0c"
stub = bytes.fromhex("82") + call(T + 1) + bytes.fromhex(
    "14fcca81940000c90aa007c4378002ca33fcca11c00000c92b8328fda004c623fccc81940000900004") + call(T + 0x31) + bytes.fromhex(
    "1428f9a006c60cfcdc60221b6ff400ca038cdfc00c")
ART = bytes([70, 69, 71, 72, 74, 73])     # Picture Mode 7..12 -> POP ART, SOFT FOCUS, PALE&LIGHT, LIGHT TONE, GRAINY, PIN HOLE
stub = stub + b"\xff" * (0x60 - len(stub)) + ART
assert len(stub) == 102 and rd(T, 102) == b"\xff" * 102

SITES = {0x6F21819C: 0xC011, 0x6F5531D7: 0xC011, 0x6F530E13: 0xC011, 0x6F531CD5: 0xC011, 0x6F53D15B: 0xC011,
         0x6F1FEE3E: 0xC011, 0x6F20682D: 0xC011, 0x6F206B96: 0xC011, 0x6F206E4B: 0xC011,
         0x6F2182BE: 0x9481, 0x6F553274: 0x9481, 0x6F530EA4: 0x9481, 0x6F530FF2: 0x9481, 0x6F5692D7: 0x9481}

# --- menu data -----------------------------------------------------------------------------------------------------
NAMES = [117, 114, 116, 118, 119, 115]          # GUI: LEICA M, PRO-MIST, ORANGE & TEAL, EVERYTHING, TRI-X 400, CINE 800
NEW_EL = [1241, 1242, 1243, 1244, 536, 537]     # free element ids (all point at the empty list 0x6F45A2F0)
EMPTY = 0x6F45A2F0
VREC = 0x6F4A4328                               # {174|0x80<<16, values, codes, n|width<<16, ...}
OP52 = 0x6F461040                               # {174, list, count, key fn}
assert [u32(VREC + 4 * i) for i in range(4)] == [0x8000AE, 0x6F4A2AA4, 0x6F4A3ED4, 0x400180]
assert [u32(OP52 + 4 * i) for i in range(3)] == [174, 0x6F45FEB8, 10]
assert all(u32(EL + 4 * e) == EMPTY for e in NEW_EL)
values = rd(0x6F4A2AA4, 6 * 64) + b"".join(struct.pack("<I", v) + bytes(60) for v in range(7, 13))
codes = struct.pack("<12I", 0, 1, 2, 5, 3, 6, *range(7, 13))
assert rd(0x6F4A3ED4, 24) == codes[:24]
stock52 = rd(0x6F45FEB8, 120)
op52 = stock52[:72] + b"".join(struct.pack("<HHII", 1, 0, 7 + i, e) for i, e in enumerate(NEW_EL)) + stock52[72:]
e365 = rd(u32(EL + 4 * 365), 48)
assert struct.unpack_from("<5H", e365) == (8, 45, 220, 16, 972) and e365[24:] == bytes(24)
velems = []
for g in NAMES:
    x = bytearray(e365); struct.pack_into("<H", x, 8, g); velems.append(bytes(x))
P363 = u32(EL + 4 * 363)
r = [bytearray(rd(P363 + 24 * k, 24)) for k in range(28)]
assert struct.unpack_from("<2H", r[0]) == (21, 62) and struct.unpack_from("<2H", r[26]) == (21, 52) and r[27] == bytes(24)
H = lambda rec: struct.unpack_from("<12H", rec)
def slot(rec, idx, y, yfield=3, ifield=4):
    x = bytearray(rec); struct.pack_into("<H", x, 2 * yfield, y); struct.pack_into("<H", x, 2 * ifield, idx); return bytes(x)
slots = [bytes(r[2 + i]) for i in range(6)] + [slot(r[2], i, 38 + 32 * (i % 5)) for i in range(6, 12)]
pairs = [bytes(x) for x in r[8:20]]                         # 6 x ({8,43,...,8376}, arrow {8,45,280,...,1011})
assert all(H(r[8 + 2 * i])[10] == 8376 and H(r[9 + 2 * i])[4] == 1011 for i in range(6))
extra = [slot(r[8], i, 38 + 32 * (i % 5)) for i in range(6, 12)]     # no arrow: the art entries have no sub-settings
def name(i, g):
    x = bytearray(r[20]); struct.pack_into("<H", x, 6, 54 + 32 * (i % 5)); struct.pack_into("<H", x, 8, g)
    struct.pack_into("<H", x, 12, i); return bytes(x)
assert H(r[20])[:7] == (8, 45, 216, 54, 692, 5, 0)
names = [bytes(x) for x in r[20:26]] + [name(6 + i, g) for i, g in enumerate(NAMES)]
popup = bytes(r[0]) + bytes(r[1]) + b"".join(slots + pairs + extra + names) + bytes(r[26]) + bytes(24)
assert len(popup) == 46 * 24

blobs, at = {}, D
for nm, data in (("values", values), ("codes", codes), ("op52", op52), ("popup", popup)):
    blobs[nm] = (at, data); at += (len(data) + 15) // 16 * 16
for i, data in enumerate(velems):
    blobs[f"elem{NEW_EL[i]}"] = (at, data); at += 48
assert at <= 0x6F3324B8 and rd(D, at - D) == b"\xff" * (at - D)


def parts(d, MIN=8):
    out, i, lit = [], 0, bytearray()
    while i < len(d):
        src = c.find(bytes(d[i:i + MIN])) if len(d) - i >= MIN and any(d[i:i + MIN]) else -1
        if src < 0:
            lit.append(d[i]); i += 1; continue
        n = MIN
        while i + n < len(d) and src + n < len(c) and d[i + n] == c[src + n]:
            n += 1
        if lit: out.append({"hex": lit.hex()}); lit = bytearray()
        out.append({"copy": hx(src), "length": n}); i += n
    if lit: out.append({"hex": lit.hex()})
    assert b"".join(part(c, p) for p in out) == d
    return out


ops = []
def new(addr, data, note):
    ops.append({"block": 0, "offset": hx(addr - B), "expect_sha256": hashlib.sha256(rd(addr, len(data))).hexdigest(),
                "parts": parts(data), "note": note})
def edit(addr, old, newb, note):
    assert rd(addr, len(old)) == old, hex(addr)
    ops.append({"block": 0, "offset": hx(addr - B), "expect": old.hex(), "new": newb.hex(), "note": note})

ops.append({"block": 0, "offset": hx(T - B), "expect": "ff" * 102, "new": stub.hex(),
            "note": "route A getter stub (README.md Part 1): prm 0x9481 value >= 7 -> 2 (NATURAL); prm 0xC011 in modes 3-6 with Picture Mode 7-12 -> art code from the table at +0x60 (70,69,71,72,74,73); else the stored value. Entered by the caller's call ...,[d2,d3],12"})
for a, tag in SITES.items():
    old = rd(a, 7); assert old[0] == 0xDD and old[5:] == b"\xc0\x0c" and a + struct.unpack("<i", old[1:5])[0] == G, hex(a)
    edit(a, old, b"\xdd" + struct.pack("<i", T - a) + b"\xc0\x0c", f"route A: getter call reading prm {tag:#x} -> the stub")
for nm, (a, data) in blobs.items():
    new(a, data, f"route A menu data: {nm} ({len(data)} B) in free space")
P = lambda a: struct.pack("<I", a)
edit(VREC + 4, P(0x6F4A2AA4), P(blobs["values"][0]), "PICTURE MODE value list -> 12 values (stock 6 + 7..12)")
edit(VREC + 8, P(0x6F4A3ED4), P(blobs["codes"][0]), "PICTURE MODE display codes -> 12")
edit(VREC + 12, struct.pack("<H", 0x180), struct.pack("<H", 0x300), "PICTURE MODE value list size 384 -> 768 B")
edit(OP52 + 4, P(0x6F45FEB8), P(blobs["op52"][0]), "op-52 current-value list of setting 174 -> 16 records")
edit(OP52 + 8, P(10), P(16), "op-52 count 10 -> 16")
edit(EL + 4 * 363, P(P363), P(blobs["popup"][0]), "element 363 (PICTURE MODE pop-up) -> 12 entries, 5 per page")
for e in NEW_EL:
    edit(EL + 4 * e, P(EMPTY), P(blobs[f"elem{e}"][0]), f"free element {e} -> the row's value text of a film look")

base = json.loads((ROOT / "builds/e-p1-no-ibis-peaking-films-v22.json").read_text())
mine = [dict(o) for o in base["ops"]]
d = next(o for o in mine if o["offset"] == "0x205E0"); assert d["new"].startswith("8032")
d["new"] = "8034" + d["new"][4:]; d["note"] = "start-up stub: mov 0x34,d0 (minor digit '4': FIRMWARE shows BODY 2.4)"
spec = {"name": "e-p1-no-ibis-peaking-films-pasm-a2",
        "description": "E-P1 1.4, art filters in P/A/S/M (route A): e-p1-no-ibis-peaking-films-v22 plus the six film looks as "
                       "Picture Mode entries 7-12 (LEICA M, PRO-MIST, ORANGE & TEAL, EVERYTHING, TRI-X 400, CINE 800) in the "
                       "shooting menu's PICTURE MODE list; in P/A/S/M they process as the matching ART slot with P/A/S/M "
                       "exposure. Set a stock picture mode before flashing any other firmware. FIRMWARE shows BODY 2.4. "
                       "research_notes/E-P1 art filters in PASM/. Separate from v22.",
        "stock": base["stock"], "stock_sha256": base["stock_sha256"], "ops": mine + ops}
(ROOT / "builds" / f"{spec['name']}.json").write_text(json.dumps(spec, indent=1) + "\n")
print(spec["name"], len(spec["ops"]), "ops; new data", at - D, "B at", hx(D))
