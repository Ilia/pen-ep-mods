"""Port EPM2Mod's camera-tested film-portra-xp (E-PM2) to the E-P3, on top of the camera-tested e-p3-no-ibis-v17,
as builds/e-p3-no-ibis-portra-v18.json.

    python3 -I tools/port_film_xp.py

film-portra-xp rebuilds Cross Process I (art codes 85/87) as a Portra 400 look, data only: each of the slot's 24
per-channel base-gamma tables := a fitted curve G_c applied to the same column of the default record, the look curve,
and the saturation pair. G_c is read back from the E-PM2 build (default value -> film value, per channel) and applied
to the E-P3's own default tables, so every column keeps the E-P3's stock behaviour, as EPM2Mod did on the E-PM2.
The spec starts with v17's ops (Disable IBIS, BODY marker), the marker text changed to L"%X.8": FIRMWARE shows BODY 1.8.
It ends with the menu name: in block 1 (the menu texts), "Cross Process" -> "Portra 400" wherever it is a whole text, alone
or after its icon code ("@A047@Cross Process"), in the 10 languages that use the English name; shorter, so in place.
Addresses: bodies/e-p3/NOTES.md, "Film: Cross Process I".
"""
import bisect, copy, hashlib, json, re, struct, sys, zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from oe import ROOT, unpack

E101, E085 = 0x7E421020, 0x6E601420                     # block-0 runtime bases
DEFAULT = {E101: 0x7E78B39C, E085: 0x6E967794}            # default base-gamma record (8 table pointers)
CROSS = {E101: (0x7E78B41C, 0x7E78B43C, 0x7E78B45C),      # Cross Process I records, R G B
         E085: (0x6E967814, 0x6E967834, 0x6E967854)}
LOOK = {0x7E75F2F0: 0x6E949864}                           # Cross Process I look curve (stock bytes identical)
SAT = {0x7E7696B4: 0x6E950D48}                            # Cross Process I saturation pair
QUOTE = 16                                                # longest stock run quoted in a spec
SPEC = ROOT / "third_party/EPM2Mod/data/specs/film-portra-xp.json"
BASE = ROOT / "builds/e-p3-no-ibis-v17.json"              # camera-tested: Disable IBIS + BODY 1.7
LABEL = "0x8FEDA0", "250058002e0037000000", "250058002e0038000000"   # its marker text: L"%X.7" -> L"%X.8"
OLD, NEW, ICON = "Cross Process", "Portra 400", "@A047@"                # menu name, block 1 (UTF-16)
FITS = ROOT / "third_party/EPM2Mod/data/films/fits"
SIX_DEFAULT = 0x6E764C4B                                  # six-axis stub of codes without an entry, Natural's
SLOTS = (  # v1.10: art filter -> film; tone record, look curve, saturation pair, six-axis hash slots (codes, key code-8)
    {"filter": "Light Tone", "icon": "@A043@", "film": "Tri-X", "fit": "trix.npz", "codes": (72, 81),
     "record": 0x6E9677F4, "look": 0x6E949264, "sat": 0x6E950D3C, "six": (0x6E967BEC, 0x6E967C34), "six_stock": 0x6E764AD1},
    {"filter": "Pale&Light Color", "icon": "@A042@", "film": "Velvia", "fit": "velvia100-n2.npz", "codes": (71, 80),
     "record": 0x6E9677D4, "look": 0x6E949064, "sat": 0x6E950D38, "six": (0x6E967DE4, 0x6E967C2C), "six_stock": 0x6E764AC2},
)
LABEL110 = "2449643a206e746f732e6370", "250058002e00310030000000"   # '$Id: ntos.cp' -> L"%X.10"
OBJECT = {"block": 0, "offset": "0xA0138C", "expect": "2ca803", "new": "2c0004",
          "note": "0x6F0027AC: mov 936,d0 -> mov 1024,d0, the FIRMWARE screen's object (constructor 0x6F05802F): its last "
                  "field, the value text at +928, grows from 4 to 48 UTF-16 characters so '1.10' fits. As EPM2Mod's "
                  "build-label (E-PM2 0x7ED1936E)"}
MENU = {"block": 0, "offset": "0x88729E", "expect": "4f", "new": "62",  # v19: setting 425's check list [2, 79] -> [2, 98]
        "note": "0x6EE886BE: check list of setting 425 (Shooting Menu 2 -> Image Stabilizer, label 147, top-menu row "
                "0x6F1E01EE), [2, 79] at 0x6EE886BD, used by no other setting: 79 (E-PM2 check 84) -> 98, the existing "
                "check 0x6EC0C2C7 `mov 1,d0; retf` (as setting 2217 uses it): the row is grayed. E-PM2: no-ibis-menu"}


def curve_map(defaults: list[tuple[int, ...]], films: list[tuple[int, ...]]) -> dict[int, int]:
    """G_c as {default value: film value}. Refuses two film values more than 1 apart for one default value."""
    m: dict[int, int] = {}
    for d, f in zip(defaults, films):
        for dv, fv in zip(d, f):
            if abs(m.setdefault(dv, fv) - fv) > 1:
                raise SystemExit(f"refusing: default {dv} maps to {m[dv]} and {fv}: not one curve")
    return m


def apply_map(m: dict[int, int], curve: tuple[int, ...]) -> list[int]:
    """G_c(curve), linear between the nearest known default values, held flat past the ends."""
    keys = sorted(m)
    out = []
    for v in curve:
        i = bisect.bisect_left(keys, v)
        if i < len(keys) and keys[i] == v:
            out.append(m[v])
        elif i == 0 or i == len(keys):
            out.append(m[keys[min(i, len(keys) - 1)]])
        else:
            lo, hi = keys[i - 1], keys[i]
            out.append(round(m[lo] + (m[hi] - m[lo]) * (v - lo) / (hi - lo)))
    return out


def ops(a: bytes, b: bytes, new: dict[int, bytes]) -> list[dict]:
    """The E-P3 ops, from E-PM2 block 0 `a`, E-P3 block 0 `b` and the E-PM2 build's {block-0 offset: new bytes}."""
    words = lambda d, base, x, n: struct.unpack_from(f"<{n}I", d, x - base)
    curve = lambda d, base, x: struct.unpack_from("<256H", d, x - base)
    dA, dB = words(a, E101, DEFAULT[E101], 8), words(b, E085, DEFAULT[E085], 8)
    out = []
    for ch, ra, rb in zip("RGB", CROSS[E101], CROSS[E085]):
        ta, tb = words(a, E101, ra, 8), words(b, E085, rb, 8)
        m = curve_map([curve(a, E101, x) for x in dA], [struct.unpack("<256H", new[x - E101]) for x in ta])
        for k, x in enumerate(tb):
            out.append(op(b, x, struct.pack("<256H", *apply_map(m, curve(b, E085, dB[k]))),
                          f"Cross Process I {ch} column {k}: G_{ch}(default {dB[k]:#x})"))
    for src, dst in {**LOOK, **SAT}.items():
        out.append(op(b, dst, new[src - E101], f"Cross Process I {'look curve' if src in LOOK else 'saturation'} "
                                               f"(E-PM2 {src:#x}), film-portra-xp's bytes"))
    return out


def op(b: bytes, addr: int, new: bytes, note: str, block: int = 0, base: int = E085) -> dict:
    """One op; a run longer than QUOTE bytes is checked by its sha256, so the public spec does not quote Olympus data."""
    o = addr - base
    stock = b[o:o + len(new)]
    expect = {"expect": stock.hex()} if len(new) <= QUOTE else {"expect_sha256": hashlib.sha256(stock).hexdigest()}
    return {"block": block, "offset": f"{o:#X}".replace("0X", "0x"), **expect, "new": new.hex(), "note": note}


def names(t: bytes, old_s: str = OLD, new_s: str = NEW, icon_s: str = ICON, count: int = 20) -> list[dict]:
    """Block 1 ops: each whole UTF-16 text old_s, alone or after icon_s, becomes new_s padded with NULs to its length."""
    old, prefix = old_s.encode("utf-16-le"), icon_s.encode("utf-16-le")
    new = new_s.encode("utf-16-le").ljust(len(old), b"\0")
    out = []
    for m in re.finditer(re.escape(old + b"\0\0"), t):
        s = m.start()
        if s % 2 == 0 and (t[s - 2:s] == b"\0\0" or t[s - len(prefix):s] == prefix and t[s - len(prefix) - 2:s - len(prefix)] == b"\0\0"):
            icon = icon_s if t[s - 2:s] != b"\0\0" else ""
            out.append(op(t, s, new, f"menu text '{icon}{old_s}' -> '{icon}{new_s}', in place", 1, 0))
    if len(out) != count:
        raise SystemExit(f"refusing: {len(out)} whole '{old_s}' texts in block 1, not {count}")
    return out


def fit(path: Path) -> tuple[list[float], int]:
    """An EPM2Mod fit (.npz): the mean of its three tone curves G (3 x 1,024, default value -> film value), and its
    saturation gain. Read with the standard library: each .npy member is a header and raw little-endian values."""
    z = zipfile.ZipFile(path)
    def npy(name: str, descr: str, shape: str) -> bytes:
        d = z.read(name)
        n = int.from_bytes(d[8:10], "little")
        if d[:6] != b"\x93NUMPY" or f"'descr': '{descr}'" not in d[10:10 + n].decode() or f"'shape': {shape}" not in d[10:10 + n].decode():
            raise SystemExit(f"refusing: {path.name} {name} is not {descr} {shape}")
        return d[10 + n:]
    g = struct.unpack("<3072d", npy("G.npy", "<f8", "(3, 1024)"))
    return [(g[i] + g[1024 + i] + g[2048 + i]) / 3 for i in range(1024)], struct.unpack("<q", npy("gain.npy", "<i8", "()"))[0]


def slot_ops(b: bytes, t: bytes, slot: dict, curve: list[float], gain: int, identity: bytes) -> list[dict]:
    """One art filter becomes a film (bodies/e-p3/NOTES.md, v1.10): its 8 tone tables := curve(the default record's
    table of that column), the identity look curve, saturation gain, the neutral six-axis of Natural, its menu name."""
    out = []
    for k, (x, d) in enumerate(zip(struct.unpack_from("<8I", b, slot["record"] - E085),
                                   struct.unpack_from("<8I", b, DEFAULT[E085] - E085))):
        vals = [min(1023, max(0, round(curve[v]))) for v in struct.unpack_from("<256H", b, d - E085)]
        if any(y < x0 for x0, y in zip(vals, vals[1:])):
            raise SystemExit(f"refusing: {slot['film']} column {k} does not rise")
        out.append(op(b, x, struct.pack("<256H", *vals), f"{slot['filter']} tone column {k}: {slot['film']}(default {d:#x})"))
    out.append(op(b, slot["look"], identity, f"{slot['filter']} look curve: the identity curve of EPM2Mod's film-portra-xp"))
    out.append(op(b, slot["sat"], struct.pack("<2H", gain, gain), f"{slot['filter']} saturation pair: {slot['film']}'s gain {gain}"))
    for code, s in zip(slot["codes"], slot["six"]):
        if struct.unpack_from("<II", b, s - E085) != (code - 8, slot["six_stock"]):
            raise SystemExit(f"refusing: six-axis slot {s:#x} is not code {code}'s entry {slot['six_stock']:#x}")
        out.append(op(b, s + 4, struct.pack("<I", SIX_DEFAULT), f"six-axis entry of code {code} (key {code - 8}): "
                                                                  f"{slot['six_stock']:#x} -> {SIX_DEFAULT:#x}, Natural's neutral default"))
    return out + names(t, slot["filter"], slot["film"], slot["icon"], 2)


def v110(v19: dict, b: bytes, t: bytes, curves: dict, identity: bytes) -> dict:
    """v19 plus Tri-X in Light Tone and Velvia in Pale&Light Color, FIRMWARE shows BODY 1.10."""
    spec = copy.deepcopy(v19)
    marker = [o for o in spec["ops"] if o["offset"] == LABEL[0]]
    if [o["new"] for o in marker] != [LABEL[2][:-8] + "39" + LABEL[2][-6:]]:
        raise SystemExit('refusing: v19 does not have one marker op writing L"%X.9"')
    marker[0]["expect"], marker[0]["new"] = LABEL110
    for o in spec["ops"]:
        o["note"] = (o["note"].replace("%X.9", "%X.10").replace("'1.9', same length as '1.6'", "'1.10', which the "
                     "object-size op makes room for").replace("'1.9'", "'1.10'"))
    spec["name"] = "e-p3-no-ibis-films-v110"
    spec["description"] = ("e-p3-no-ibis-portra-v19 with two more film looks, ported as Portra was (tone tables from the "
                           "film's curve, saturation gain; neutral six-axis): Light Tone -> Tri-X (Kodak Tri-X Reversal "
                           "7266, black and white: gain 0), Pale&Light Color -> Velvia (Fujifilm Velvia 100, no colour "
                           "matrix), named so in the English menu; FIRMWARE shows BODY 1.10.")
    spec["ops"].append(dict(OBJECT))
    for slot in SLOTS:
        spec["ops"] += slot_ops(b, t, slot, *curves[slot["fit"]], identity)
    return spec


def v19(v18: dict) -> dict:
    """v18 plus the grayed Image Stabilizer row (MENU), FIRMWARE shows BODY 1.9."""
    spec = copy.deepcopy(v18)
    marker = [o for o in spec["ops"] if o["offset"] == LABEL[0]]
    if [o["new"] for o in marker] != [LABEL[2]]:
        raise SystemExit('refusing: v18 does not have one marker op writing L"%X.8"')
    marker[0]["new"] = LABEL[2][:-8] + "39" + LABEL[2][-6:]
    for o in spec["ops"]:
        o["note"] = o["note"].replace("%X.8", "%X.9").replace("'1.8'", "'1.9'")
    spec["name"] = "e-p3-no-ibis-portra-v19"
    spec["description"] = ("e-p3-no-ibis-portra-v18 with the Image Stabilizer row of Shooting Menu 2 grayed (one byte of menu "
                           "data, as EPM2Mod's no-ibis-menu) and a BODY 1.9 marker. " + v18["description"].split(" Film part")[0]
                           .replace("BODY 1.8 marker", "BODY marker").replace('L\"%X.8\"', 'L\"%X.9\"'))
    spec["ops"].append(dict(MENU))
    return spec


def main() -> None:
    src = json.loads(SPEC.read_text())
    a = unpack((ROOT / "firmware/OLY_E_101_1600_0000_0000.BIN").read_bytes())[0][0].code
    blocks = unpack((ROOT / "firmware/OLY_E_085_1600_0000_0000.BIN").read_bytes())[0]
    b = blocks[0].code
    new = {int(o["offset"], 16): bytes.fromhex(o["new"]) for o in src["ops"]}
    base = json.loads(BASE.read_text())["ops"]
    marker = [o for o in base if o["offset"] == LABEL[0]]
    if [o["new"] for o in marker] != [LABEL[1]]:
        raise SystemExit(f"refusing: {BASE.name} does not have one marker op writing L\"%X.7\"")
    marker[0]["new"] = LABEL[2]
    for o in base:
        o["note"] = o["note"].replace("%X.7", "%X.8").replace("'1.7'", "'1.8'")
    spec = {"name": "e-p3-no-ibis-portra-v18",
            "description": "E-P3 1.6 with Disable IBIS and a BODY 1.8 marker (the ops of the camera-tested e-p3-no-ibis-v17, "
                           "the marker text L\"%X.8\"), and Cross Process (the E-P3 has one; E-PM2: Cross Process I) rebuilt as EPM2Mod's Portra 400 look "
                           "(film-portra-xp, camera-tested on the E-PM2): 24 per-channel base-gamma tables, look curve, "
                           "saturation 281 -> 245; its menu name 'Cross Process' -> 'Portra 400' (block 1, the 10 languages "
                           "that use the English name). Film part data only.",
            "stock": "OLY_E_085_1600_0000_0000.BIN",
            "stock_sha256": "1fb43cbd58ba5d16672bcf304546c4787c279a29f6eb5c5e7626351a5a2a1e13",
            "ops": base + ops(a, b, new) + names(blocks[1].code)}
    s19 = v19(spec)
    curves = {slot["fit"]: fit(FITS / slot["fit"]) for slot in SLOTS}
    for s in (spec, s19, v110(s19, b, blocks[1].code, curves, new[0x7E75F2F0 - E101])):
        out = ROOT / f"builds/{s['name']}.json"
        out.write_text(json.dumps(s, indent=1) + "\n")
        print(f"{out}: {len(s['ops'])} ops")


if __name__ == "__main__":
    main()
