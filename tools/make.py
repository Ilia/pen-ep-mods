"""Build one firmware from a build spec, and prove it differs from stock only where the spec says.

    python3 -I tools/make.py builds/e-p3-no-ibis-v17.json
    python3 -I tools/make.py --check builds/e-p1-v27-overlays16.json   # also run the emulator checks on a pinned build

A spec (builds/*.json): {"name", "stock" (file in firmware/), "stock_sha256", "ops": [{"block", "offset", "expect" or
"expect_sha256", "new", "note"}], "sha256"}. Each op replaces the stock bytes at `offset` of a decoded block with `new`
(hex). `expect` quotes those stock bytes; `expect_sha256` (for long runs, so a public spec need not quote Olympus data)
is the sha256 of the len(new) stock bytes there. Instead of "new", an op may give "parts": a list of {"hex": ...} and
{"copy": "0x<offset>", "length": n} pieces, joined in order, where a copy takes n bytes of the same block of the STOCK file,
so a spec can move or extend Olympus tables without quoting them. "sha256", once a build is tested, pins the result:
the build then refuses to produce anything else.

Each build writes its BIN and card/DCOLYMP/E<code>9999.BIN under build/<name>/.
A final release (e-p1-vNM, from 2.7 on) is refused unless its FIRMWARE screen shows its own version (#179).
Before staging an unpinned candidate, E-P1 v26 and later write local emulator traces, E070, E085 and E108 run candidate MAIN
routines, and E085 also runs boot and updater tests. A pinned build skips them: the result is refused unless it is the
camera-tested file byte for byte, a stronger proof than any emulator run, so a user needs only Python (#164). --check
runs them on a pinned build too.
"""
import hashlib, json, re, subprocess, sys, tempfile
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
        new = bytes.fromhex(op["new"]) if "new" in op else b"".join(part(stock_codes[k], p) for p in op["parts"])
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


def part(code: bytes, p: dict) -> bytes:
    """One piece of an op's "parts": its hex, or `length` bytes copied from `copy` in the stock block."""
    if "hex" in p:
        return bytes.fromhex(p["hex"])
    src = int(p["copy"], 16)
    if p["length"] <= 0 or src + p["length"] > len(code):
        raise SystemExit(f"refusing: copy of {p['length']} bytes from {src:#x} is outside the block")
    return code[src:src + p["length"]]


FINAL = re.compile(r"e-p\d-v(\d)(\d)")          # a final release: no suffix (betas, candidates and test builds have one)
# The E-P2 beta is the final candidate under a second name. Check the same digits even after pinning.
VERSION_ALIASES = {"e-p2-v27-beta1": "e-p2-v27"}
# Where each body's FIRMWARE screen gets its digits (#179), as block-0 offsets: the major-digit op (`mov imm8,d0` over stock's movbu), the
# start-up stub that writes the minor digit, its `movbu d0,(VERSION_DIGIT)`, and the SDK's code region (the self-check's table is there).
# E-P1: sdk/bodies/e068; E-P2: sdk/bodies/e070 (major 0x6F395BCC op body_major, minor 0x6F395BD8 = e-p2-no-ibis-v14's camera-tested site).
VERSION_SITES = {
    "068": dict(major=0x1DC646, stub=0x205E0, write=bytes.fromhex("fc8273da36af"), core=(0x1A2DE0, 0x1A4BE0)),
    "070": dict(major=0x2147AC, stub=0x305E0, write=bytes.fromhex("fc82d95b39af"), core=(0x1BEFE0, 0x1C0DE0)),
}
DIGIT_WRITE = VERSION_SITES["068"]["write"]      # movbu d0,(0xAF36DA73): the E-P1 start-up stub writes the minor digit


def shown_version(main: bytes, code: str = "068") -> str:
    """The two digits an image shows on the FIRMWARE screen, read from its bytes (#179): the major is the immediate of the body's major-digit
    op, the minor what the start-up stub writes: a constant (2.6 and older, #127 area_base) or the SDK self-check's sum over its table."""
    s = VERSION_SITES[code]
    if main[s["major"]:s["major"] + 3:2] != b"\x2c\x00":
        raise SystemExit(f"refusing: the FIRMWARE major digit is not set by this build (op {s['major']:#x})")
    major, stub, write = chr(main[s["major"] + 1]), main[s["stub"]:s["stub"] + 0x17], s["write"]
    if stub[0] == 0x80 and stub[2:8] == write:                            # mov imm8,d0
        return major + chr(stub[1])
    core = main[slice(*s["core"])]                                        # the SDK's code region, sdk/bodies/<code>/layout.toml
    at = core.find(b"\x01\x01\x40")                                        # weights {w, 1, 1, 0x40} of features/canary/canary.c
    if stub[0] != 0xDD or stub[7:13] != write or at < 1 or core.count(b"\x01\x01\x40") != 1:
        raise SystemExit("refusing: cannot read the FIRMWARE minor digit from this image")
    return major + str((core[at - 1] + 2 + 3) % 10)


def gate_version(name: str, code: str, patched: bytes) -> str | None:
    """The version the E070 gate must see on the FIRMWARE screen (#179): a final release its own, a 2.7 test build 2.6 when it sets the major
    digit at all (the #177 stubs do not), anything else none."""
    m = FINAL.fullmatch(VERSION_ALIASES.get(name, name))
    if m and int(m[1] + m[2]) >= 27:
        return f"{m[1]}.{m[2]}"
    s = VERSION_SITES.get(code)
    if s and name.startswith("e-p2-v27") and unpack(patched)[0][0].code[s["major"]:s["major"] + 3:2] == b"\x2c\x00":
        return "2.6"
    return None


def check_version(name: str, code: str, patched: bytes) -> None:
    """A final release from 2.7 on shows its own version on the FIRMWARE screen (owner, 2026-12-25). The gate's emulator run proves the
    digit after start-up; this reads it from the bytes, so a pinned build and release_check.py are held to it too."""
    m = FINAL.fullmatch(VERSION_ALIASES.get(name, name))
    if not m or int(m[1] + m[2]) < 27:
        return
    if code not in VERSION_SITES:
        raise SystemExit(f"refusing: {name} is a final release and no rule reads the FIRMWARE digits of E{code} yet (#179)")
    shown = shown_version(unpack(patched)[0][0].code, code)
    if shown != m[1] + m[2]:
        raise SystemExit(f"refusing: {name} would show BODY {shown[0]}.{shown[1]} on the FIRMWARE screen, not {m[1]}.{m[2]}")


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


def check_pen(code: str, patched: bytes, card: Path, spec_path: Path | None = None, spec: dict | None = None, version: str | None = None) -> None:
    """Run against the bytes we will stage, never a pre-existing extracted block or card."""
    card.unlink(missing_ok=True)
    nice = ["nice", "-n", "15"]
    try:
        subprocess.run([*nice, ROOT / "build/node/bin/node", ROOT / "emulator/check_pen.mjs", code],
                       input=unpack(patched)[0][0].code, check=True)
        # The body checks read the whole candidate container from a private snapshot, one after the other (E070: #174 start-up
        # stage 1 and the live-view skeleton, #176 start-up to live polling and the full replay; E085: #166 boot and updater,
        # #175 start-up to live polling and the live-view services). Union of the #174 and #175 tables. E070 specs with the #131 vignette
        # module also run its loader-to-photo check on the spec itself (#176).
        node = ROOT / "build/node/bin/node"
        live = ["--version", version] if version else []          # #179: the FIRMWARE screen of a 2.7 build
        body = {"070": [([node, ROOT / "emulator/check_e070.mjs"], []), ([node, ROOT / "emulator/check_e070_live.mjs"], live)],
                "085": [([sys.executable, "-I", ROOT / "emulator/check_e085.py"], []),
                        ([node, ROOT / "emulator/check_e085_lv.mjs"], [])]}.get(code, [])
        if body:
            with tempfile.NamedTemporaryFile(dir=ROOT / "build", suffix=".BIN") as candidate:
                candidate.write(patched)
                candidate.flush()
                for cmd, extra in body:
                    subprocess.run([*nice, *cmd, candidate.name, *extra], check=True)
        if code == "070" and spec_path is not None and any("src/vig_ep2.S" in (o.get("note") or "") for o in (spec or {}).get("ops", [])):
            subprocess.run([*nice, node, ROOT / "emulator/ep2/artvig-run.mjs", spec_path], check=True)
    except (OSError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"refusing to stage E{code}: emulator check failed: {exc}") from exc


def build(spec_path: Path, check: bool = False) -> tuple[Path, str]:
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
    code = spec["stock"].split("_")[2]
    check_version(spec["name"], code, patched)
    out = ROOT / "build" / spec["name"]
    card = out / "card" / "DCOLYMP" / f"E{code}9999.BIN"
    out.mkdir(parents=True, exist_ok=True)
    (out / spec["stock"]).write_bytes(patched)
    pinned = bool(spec.get("sha256"))
    emulated = code == "068" and re.match(r"e-p1-v(2[6-9]|[3-9]\d)", spec["name"]) or code in ("070", "085", "108")
    if emulated and pinned and not check:
        print(f"{spec['name']}: emulator checks skipped: the result is the pinned, camera-tested file (--check runs them)")
    elif code == "068" and emulated:
        check_ep1(spec["name"], digest, edits, card)
    elif emulated:
        check_pen(code, patched, card, spec_path=spec_path, spec=spec, version=gate_version(spec["name"], code, patched))
    card.parent.mkdir(parents=True, exist_ok=True)
    card.write_bytes(patched)
    print(f"{spec['name']}: {len(edits)} bytes in {len({k for k, _ in edits})} block(s), "
          f"{sum(a != b for a, b in zip(stock, patched))} file bytes changed, model {patched[2:4].hex()}")
    print(f"  {card}\n  sha256 {digest}{' (pinned)' if spec.get('sha256') else ' (not pinned: untested)'}")
    return card, digest


def main(argv: list[str]) -> None:
    check = "--check" in argv
    for p in argv:
        if p != "--check":
            build(Path(p), check)


if __name__ == "__main__":
    main(sys.argv[1:])
