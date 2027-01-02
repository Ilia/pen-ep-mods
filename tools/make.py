"""Build one firmware from a build spec, and prove it differs from stock only where the spec says.

    python3 -I tools/make.py builds/e-p3-no-ibis-v17.json

A spec (builds/*.json): {"name", "stock" (file in firmware/), "stock_sha256", "ops": [{"block", "offset", "expect" or
"expect_sha256", "new", "note"}], "sha256"}. Each op replaces the stock bytes at `offset` of a decoded block with `new`
(hex). `expect` quotes those stock bytes; `expect_sha256` (for long runs, so a public spec need not quote Olympus data)
is the sha256 of the len(new) stock bytes there. Instead of "new", an op may give "parts": a list of {"hex": ...} and
{"copy": "0x<offset>", "length": n} pieces, joined in order. A copy reads the same stock block unless `source_block` is set,
so a spec can move or extend Olympus tables without quoting them. "sha256", once a build is tested, pins the result:
the build then refuses to produce anything else.

Each build writes its BIN and card/DCOLYMP/E<code>9999.BIN under build/<name>/.
E-P1 v26/v27 also write local emulator traces before staging the card file.
E070, E085, E108 and E126 run candidate MAIN routines; E085 also runs boot and updater tests.
"""
import hashlib, json, subprocess, sys, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from oe import LANES, ROOT, repack, unpack


def apply(stock: bytes, ops: list[dict]) -> tuple[bytes, dict[tuple[int, int], int]]:
    """Return (patched file, {(block, offset): new byte}). Refuses an op whose expect is not the stock bytes, or two
    ops that touch the same byte."""
    blocks, tail = unpack(stock)
    codes = [bytearray(b.code) for b in blocks]
    stock_codes = [b.code for b in blocks]
    edits: dict[tuple[int, int], int] = {}
    for op in ops:
        k, off = op["block"], int(op["offset"], 16)
        new = bytes.fromhex(op["new"]) if "new" in op else b"".join(stock_part(stock_codes, k, p) for p in op["parts"])
        exp = bytes(codes[k][off:off + len(new)])
        if "expect" in op:
            if len(op["expect"]) != 2 * len(new):
                raise SystemExit(f"refusing: op at block {k} {off:#x} changes length")
            if exp.hex() != op["expect"].lower():
                raise SystemExit(f"refusing: block {k} {off:#x} holds {exp.hex()}, not {op['expect']}")
        elif hashlib.sha256(exp).hexdigest() != op["expect_sha256"] or len(exp) != len(new):
            raise SystemExit(f"refusing: block {k} {off:#x}: the {len(new)} stock bytes there do not have the expected sha256")
        for i, v in enumerate(new):
            if (k, off + i) in edits:
                raise SystemExit(f"refusing: two ops touch block {k} {off + i:#x}")
            if v != exp[i]:
                edits[(k, off + i)] = v
        codes[k][off:off + len(new)] = new
    for b, c in zip(blocks, codes):
        b.code = bytes(c)
    return repack(blocks, tail), edits


def verify(stock: bytes, patched: bytes, edits: dict[tuple[int, int], int]) -> list[str]:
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
    allowed, start = set(), 0
    for i, (s, p) in enumerate(zip(sb, pb)):
        if p.header != s.header:
            bad.append(f"block {i} header differs")
        if p.trailer[:28] != s.trailer[:28]:
            bad.append(f"block {i} trailer differs")
        mine = {o: v for (k, o), v in edits.items() if k == i}
        diff = {o for o, (a, b) in enumerate(zip(s.code, p.code)) if a != b}
        if diff != set(mine) or any(p.code[o] != v for o, v in mine.items()):
            bad.append(f"block {i} changes {sorted(map(hex, diff))[:8]} != intended {sorted(map(hex, mine))[:8]}")
        # in the file, only the scrambled places of the edits and the block's checksum word may change
        allowed |= {start + 32 + o - o % 16 + LANES[o % 16] for o in mine}
        if mine:
            allowed |= set(range(start + 60 + len(s.code), start + 64 + len(s.code)))
        start += 64 + len(s.code)
    raw = {i for i, (a, b) in enumerate(zip(stock, patched)) if a != b}
    if raw - allowed:
        bad.append(f"file bytes changed outside the edits and the checksums: {sorted(map(hex, raw - allowed))[:8]}")
    if patched[:4] != stock[:4]:
        bad.append("model bytes differ")
    return bad


def stock_part(stock_codes: list[bytes], destination: int, p: dict) -> bytes:
    """Relocated resource tables may live in a different block from their source."""
    source = p.get("source_block", destination)
    if not 0 <= source < len(stock_codes):
        raise SystemExit(f"refusing: no stock block {source}")
    return part(stock_codes[source], p)


def part(code: bytes, p: dict) -> bytes:
    """One piece of an op's "parts": its hex, or `length` bytes copied from `copy` in the stock block."""
    if "hex" in p:
        return bytes.fromhex(p["hex"])
    src = int(p["copy"], 16)
    if p["length"] <= 0 or src + p["length"] > len(code):
        raise SystemExit(f"refusing: copy of {p['length']} bytes from {src:#x} is outside the block")
    return code[src:src + p["length"]]


def check_ep1(name: str, digest: str, edits: dict, card: Path) -> None:
    """Check the exact candidate before staging it, even for an unpinned development spec."""
    # A failed rerun must not leave an earlier image in the generated card folder.
    card.unlink(missing_ok=True)
    cmd = ["nice", "-n", "15", "node", str(ROOT / "emulator/check_e068.mjs"),
           "--build", name, "--expect", digest]
    # Pre-FL-08 probes lack both the serializer hook and the film-name stub.
    # Never retry a failing full check with fewer tests.
    if (0, 0x3D5D31) not in edits and (0, 0x1A8BE0) not in edits:
        cmd.append("--menu-only")
    try:
        subprocess.run(cmd, check=True)
    except (OSError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"refusing to stage {name}: E-P1 emulator check failed; "
                         "see emulator/ep1-nostalgia-om.md") from exc


def check_pen(code: str, patched: bytes, card: Path) -> None:
    """Run against the bytes we will stage, never a pre-existing extracted block or card."""
    card.unlink(missing_ok=True)
    nice = ["nice", "-n", "15"]
    try:
        subprocess.run([*nice, ROOT / "build/node/bin/node", ROOT / "emulator/check_pen.mjs", code],
                       input=unpack(patched)[0][0].code, check=True)
        # The body checks read the whole candidate container from a private snapshot, one after the other (E085: #166 boot and
        # updater, #175 start-up to live polling and the live-view services). Same form as #174's table for E070.
        body = {"085": [[sys.executable, "-I", ROOT / "emulator/check_e085.py"],
                        [ROOT / "build/node/bin/node", ROOT / "emulator/check_e085_lv.mjs"]]}.get(code, [])
        if body:
            with tempfile.NamedTemporaryFile(dir=ROOT / "build", suffix=".BIN") as candidate:
                candidate.write(patched)
                candidate.flush()
                for cmd in body:
                    subprocess.run([*nice, *cmd, candidate.name], check=True)
    except (OSError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"refusing to stage E{code}: emulator check failed: {exc}") from exc


def build(spec_path: Path) -> tuple[Path, str]:
    spec = json.loads(spec_path.read_text())
    stock = (ROOT / "firmware" / spec["stock"]).read_bytes()
    if hashlib.sha256(stock).hexdigest() != spec["stock_sha256"]:
        raise SystemExit(f"refusing: firmware/{spec['stock']} is not the stock file the spec names")
    patched, edits = apply(stock, spec["ops"])
    failures = verify(stock, patched, edits)
    if failures:
        raise SystemExit("refusing:\n  " + "\n  ".join(failures))
    digest = hashlib.sha256(patched).hexdigest()
    if spec.get("sha256") and digest != spec["sha256"]:
        raise SystemExit(f"refusing: result {digest} is not the pinned {spec['sha256']} (a tested build must not change)")
    out = ROOT / "build" / spec["name"]
    code = spec["stock"].split("_")[2]
    card = out / "card" / "DCOLYMP" / f"E{code}9999.BIN"
    out.mkdir(parents=True, exist_ok=True)
    (out / spec["stock"]).write_bytes(patched)
    if code == "068" and spec["name"].startswith(("e-p1-v26", "e-p1-v27")):
        check_ep1(spec["name"], digest, edits, card)
    elif code in ("070", "085", "108", "126"):
        check_pen(code, patched, card)
    card.parent.mkdir(parents=True, exist_ok=True)
    card.write_bytes(patched)
    print(f"{spec['name']}: {len(edits)} bytes in {len({k for k, _ in edits})} block(s), "
          f"{sum(a != b for a, b in zip(stock, patched))} file bytes changed, model {patched[2:4].hex()}")
    print(f"  {card}\n  sha256 {digest}{' (pinned)' if spec.get('sha256') else ' (not pinned: untested)'}")
    return card, digest


if __name__ == "__main__":
    for p in sys.argv[1:]:
        build(Path(p))
