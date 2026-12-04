# Usage: python3 -I stageB_spec.py DECODED_BLOCK0.bin REPO
# Writes REPO/builds/e-p1-no-ibis-peaking-menu-row.json: e-p1-no-ibis-peaking-yy (red peaking, unchanged) + the stage-B
# menu row of stageB_menu_row.py (Custom Menu A row "PEAKING", OFF / R:RED / Ye:YELLOW / WHITE, dormant setting 264),
# start-up digit 'G' (BODY 1.G). New data is written as "parts": stock copies wherever 16+ bytes match block 0, hex only
# for new bytes, so the public spec carries addresses, not Olympus tables.
import hashlib, json, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stageB_menu_row as m                     # computes m.out (new data) and m.E (in-place edits) from sys.argv[1]

B, MIN = 0x6F191420, 16
stock = m.b
repo = sys.argv[2]


def parts(data: bytes) -> list[dict]:
    out, i, lit = [], 0, bytearray()
    while i < len(data):
        src = stock.find(data[i:i + MIN]) if len(data) - i >= MIN else -1
        if src < 0:
            lit.append(data[i]); i += 1; continue
        n = MIN
        while i + n < len(data) and src + n < len(stock) and data[i + n] == stock[src + n]:
            n += 1
        if lit: out.append({"hex": lit.hex()}); lit = bytearray()
        out.append({"copy": f"{src:#X}".replace("0X", "0x"), "length": n}); i += n
    if lit: out.append({"hex": lit.hex()})
    assert b"".join(bytes.fromhex(p["hex"]) if "hex" in p else stock[int(p["copy"], 16):int(p["copy"], 16) + p["length"]]
                    for p in out) == data
    return out


def hx(o): return f"{o:#X}".replace("0X", "0x")


base = json.load(open(os.path.join(repo, 'builds/e-p1-no-ibis-peaking-yy.json')))
ops = [dict(o) for o in base['ops']]
d = [o for o in ops if o['offset'] == '0x205E0'][0]; assert d['new'].startswith('8044')
d['new'] = '8047' + d['new'][4:]; d['note'] = d['note'].replace("mov 0x44,d0 ('D': this build)", "mov 0x47,d0 ('G': this build)")
lit = 0
for name, (ad, data) in m.out.items():
    ps = parts(data); lit += sum(len(p['hex']) // 2 for p in ps if 'hex' in p)
    ops.append({"block": 0, "offset": hx(ad - B), "expect_sha256": hashlib.sha256(stock[ad - B:ad - B + len(data)]).hexdigest(),
                "parts": ps, "note": f"stage-B menu row: new {name} ({len(data)} B) in free space (research_notes/E-P1 focus peaking/menu.md)"})
for ad, s, n, why in m.E:
    assert stock[ad - B:ad - B + len(s)] == s
    ops.append({"block": 0, "offset": hx(ad - B), "expect": s.hex(), "new": n.hex(), "note": f"stage-B menu row: {why}"})
blk1 = None
for t, o, old in (('PEAKING', 0x21E8C0, 16), ('WHITE', 0x21E664, 9)):
    rec = struct.pack('<2H', len(t), 1) + t.encode('utf-16-le') + b'\0\0'
    ops.append({"block": 1, "offset": hx(o), "expect_sha256": None, "new": rec.hex(),
                "note": f"English text {451 if t == 'PEAKING' else 422} ({'EYEPIECE SHUTTER' if t == 'PEAKING' else 'DIAL MENU'}) -> {t}, in place ({4 + 2 * old + 2} B record)"})
spec = {"name": "e-p1-no-ibis-peaking-menu-row",
        "description": "E-P1 1.4, focus peaking stage B: e-p1-no-ibis-peaking-yy (red peaking, unchanged) plus a Custom Menu A row "
                       "'PEAKING' with OFF / R:RED / Ye:YELLOW / WHITE, made from the dormant setting 264 (prm 0x9A21) and its hidden row; "
                       "the peaking code does not read it yet. Tests that the row appears, changes and persists. Two English texts "
                       "are overwritten (EYEPIECE SHUTTER -> PEAKING, DIAL MENU -> WHITE). FIRMWARE shows BODY 1.G. "
                       "research_notes/E-P1 focus peaking/menu.md. Separate from e-p1-no-ibis-peaking-yy.",
        "stock": base['stock'], "stock_sha256": base['stock_sha256'], "ops": ops}
out = os.path.join(repo, 'builds', spec['name'] + '.json')
# block-1 expects are filled by the caller (needs the decoded block 1)
json.dump(spec, open(out, 'w'), indent=1); open(out, 'a').write('\n')
print(out, len(ops), 'ops;', sum(len(d) for _, (a, d) in m.out.items()), 'B new data,', lit, 'B of it as hex')
