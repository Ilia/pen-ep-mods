"""Combine MrJoshMurray/ep1-film-mod (six film looks for the E-P1 1.4, MIT) with a build spec of this project.

    python3 -I tools/port_ep1_film_mod.py PATH/TO/ep1-film-mod/build.json

Converts its patches to make.py ops, proves the conversion by rebuilding its own file (its result_sha256), then writes
builds/e-p1-no-ibis-peaking-films-v21.json: e-p1-no-ibis-peaking-v20 plus the film patches (its no-IBIS byte and
version marker are left out: v20 already has both). Refuses a film op on any byte a v20 op covers.
"""
import hashlib, json, struct, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from make import apply
from oe import ROOT, unpack

BASE, OUT = "e-p1-no-ibis-peaking-v20", "e-p1-no-ibis-peaking-films-v21"
SKIP = {"disable_ibis_startup", "firmware_version_marker_1_9"}
DIGIT = "0x205E0"                                     # start-up stub: mov <minor digit>,d0


def vignette(stock: bytes, depth: float, lo: int, hi: int) -> bytes:
    """ep1-film-mod's radial vignette: scale the 64 stock steps toward hi, clamp, keep it non-increasing."""
    v = [max(lo, min(hi, int(round(hi - depth * (hi - s))))) for s in struct.unpack("<64H", stock)]
    for i in range(1, 64):
        v[i] = min(v[i], v[i - 1])
    return struct.pack("<64H", *v)


def op(p: dict, codes: list[bytes]) -> dict:
    k, off, n = p["block"], int(p["offset"], 16), p["length"]
    o = {"block": k, "offset": f"{off:#x}", "expect_sha256": p["expect_sha256"]}
    if "copy_from_block0_offset" in p:
        o["parts"] = [{"copy": p["copy_from_block0_offset"], "length": n}]
    elif "scale_vignette_from_stock" in p:
        s = p["scale_vignette_from_stock"]
        o["new"] = vignette(codes[k][off:off + n], s["depth_scale"], s["min_gain"], s["max_gain"]).hex()
    else:
        o["new"] = p["new_hex"]
    if len(o.get("new", "")) not in (0, 2 * n):
        raise SystemExit(f"refusing: {p['id']} is not {n} bytes")
    o["note"] = f"ep1-film-mod {p['id']}: {p['note']}"
    return o


def span(o: dict) -> tuple[int, int, int]:
    n = len(o["new"]) // 2 if "new" in o else sum(p["length"] if "copy" in p else len(p["hex"]) // 2 for p in o["parts"])
    return o["block"], int(o["offset"], 16), n


def main(path: str) -> None:
    film = json.loads(Path(path).read_text())
    base = json.loads((ROOT / "builds" / f"{BASE}.json").read_text())
    stock = (ROOT / "firmware" / base["stock"]).read_bytes()
    if hashlib.sha256(stock).hexdigest() != film["base_sha256"]:
        raise SystemExit("refusing: ep1-film-mod is not built on this stock file")
    codes = [b.code for b in unpack(stock)[0]]
    ops = [op(p, codes) for p in film["patches"]]
    if hashlib.sha256(apply(stock, ops)[0]).hexdigest() != film["result_sha256"]:
        raise SystemExit("refusing: the converted patches do not rebuild ep1-film-mod's own file")
    mine = [dict(o) for o in base["ops"]]
    d = next(o for o in mine if o["offset"] == DIGIT)
    d["new"] = "8031" + d["new"][4:]
    d["note"] = "start-up stub: mov 0x31,d0 (minor digit '1': FIRMWARE shows BODY 2.1)"
    spec = {"name": OUT,
            "description": f"E-P1 1.4: {BASE} (Disable IBIS, focus peaking and its PEAKING menu row) plus the six film looks of "
                           "MrJoshMurray/ep1-film-mod BODY 1.9 in the ART slots: LEICA M, PRO-MIST, ORANGE & TEAL, EVERYTHING, "
                           "TRI-X 400, CINE 800. FIRMWARE shows BODY 2.1. Separate from both.",
            "stock": base["stock"], "stock_sha256": base["stock_sha256"],
            "ops": mine + [o for o, p in zip(ops, film["patches"]) if p["id"] not in SKIP]}
    taken = {(k, i) for k, a, n in map(span, mine) for i in range(a, a + n)}
    for o in spec["ops"][len(mine):]:
        k, a, n = span(o)
        if any((k, i) in taken for i in range(a, a + n)):
            raise SystemExit(f"refusing: {o['note'].split(':')[0]} overlaps this project's edits")
    (ROOT / "builds" / f"{OUT}.json").write_text(json.dumps(spec, indent=1) + "\n")
    print(f"{OUT}: {len(spec['ops'])} ops ({len(spec['ops']) - len(mine)} from ep1-film-mod)")


if __name__ == "__main__":
    main(sys.argv[1])
