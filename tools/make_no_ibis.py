"""Build a Disable IBIS firmware from a stock BIN, then prove it differs from stock only where intended.

    python3 -I tools/make_no_ibis.py firmware/OLY_E_085_1600_0000_0000.BIN

Writes build/no-ibis-<stock name> and build/card-E<code>/DCOLYMP/E<code>9999.BIN: one card folder per body, since a
card's DCOLYMP must hold that body's file alone.
Refuses unless both edits are found exactly once.
"""
import hashlib, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from oe import LANES, ROOT, repack, unpack
from no_ibis_sites import find


def patch(stock: bytes) -> tuple[bytes, dict[int, int]]:
    """Return (patched file, {block-0 offset: new byte})."""
    blocks, tail = unpack(stock)
    code = bytearray(blocks[0].code)
    sites = find(bytes(code))
    if len(sites["edit1"]) != 1 or len(sites["edit2"]) != 1:
        raise SystemExit(f"refusing: edits found {sites}, need exactly one of each")
    (e1,), (e2,) = sites["edit1"], sites["edit2"]
    if code[e1] != 0x01 or code[e2] != 0xC9:
        raise SystemExit("refusing: stock bytes at the sites are not 01 / C9")
    edits = {e1: 0x00, e2: 0xCB, e2 + 1: 0xCB}
    for off, val in edits.items():
        code[off] = val
    blocks[0].code = bytes(code)
    return repack(blocks, tail), edits


def verify(stock: bytes, patched: bytes, edits: dict[int, int]) -> list[str]:
    """Every check a flash depends on. Returns the failures (empty = good)."""
    bad = []
    if len(patched) != len(stock):
        bad.append(f"size {len(patched)} != stock {len(stock)}")
    sb, st = unpack(stock)
    pb, pt = unpack(patched)              # raises on a bad checksum or trailer
    if len(pb) != len(sb):
        bad.append("block count differs")
    if pt != st:
        bad.append("tail differs")
    for i, (s, p) in enumerate(zip(sb, pb)):
        if p.header != s.header:
            bad.append(f"block {i} header differs")
        if p.trailer[:28] != s.trailer[:28]:
            bad.append(f"block {i} trailer differs")
        if i and p.code != s.code:
            bad.append(f"block {i} code differs")
    diff = {o for o, (a, b) in enumerate(zip(sb[0].code, pb[0].code)) if a != b}
    if diff != set(edits) or any(pb[0].code[o] != v for o, v in edits.items()):
        bad.append(f"block 0 changes {sorted(map(hex, diff))} != intended {sorted(map(hex, edits))}")
    # in the file itself, only the scrambled places of the edits and block 0's checksum word may change
    allowed = {32 + o - o % 16 + LANES[o % 16] for o in edits} | set(range(60 + len(sb[0].code), 64 + len(sb[0].code)))
    raw = {i for i, (a, b) in enumerate(zip(stock, patched)) if a != b}
    if raw - allowed:
        bad.append(f"file bytes changed outside the edits and the checksum: {sorted(map(hex, raw - allowed))[:8]}")
    if patched[:4] != stock[:4]:
        bad.append("model bytes differ")
    return bad


if __name__ == "__main__":
    src = Path(sys.argv[1])
    stock = src.read_bytes()
    patched, edits = patch(stock)
    failures = verify(stock, patched, edits)
    for f in failures:
        print("FAIL", f)
    if failures:
        sys.exit(1)
    out = ROOT / "build" / f"no-ibis-{src.name}"
    code = src.name.split("_")[2]
    card = ROOT / "build" / f"card-E{code}" / "DCOLYMP" / f"E{code}9999.BIN"
    card.parent.mkdir(parents=True, exist_ok=True)
    for p in (out, card):
        p.write_bytes(patched)
    print(f"edits (block 0): {', '.join(f'{o:#x}->{v:02x}' for o, v in edits.items())}")
    print(f"file bytes changed: {sum(a != b for a, b in zip(stock, patched))}, model {patched[2:4].hex()}, size {len(patched)}")
    print(f"{out}\n{card}\nsha256 {hashlib.sha256(patched).hexdigest()}")
