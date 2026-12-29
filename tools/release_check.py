"""Release gate: rebuild every pinned spec in builds/ and confirm it still gives the pinned hash.

    python3 -I tools/release_check.py [--archive DIR]

Specs whose stock file is missing from firmware/ are listed as skipped (not a failure), but a run that checks
nothing fails. Prints one row per spec
(changed bytes per block) and exits 1 on any FAIL. --archive DIR writes DIR/<name>.txt per pinned spec: the changed
address ranges of each block (offset, and runtime address for block 0). Runs no pytest.
"""
import hashlib, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import make
import oe

BASE = {"068": 0x6F191420, "070": 0x6F181420, "085": 0x6E601420}   # runtime address of block 0 offset 0


def runs(offsets) -> list[tuple[int, int]]:
    """Sorted offsets -> [(first, last)] contiguous runs."""
    out: list[list[int]] = []
    for o in sorted(offsets):
        if out and o == out[-1][1] + 1:
            out[-1][1] = o
        else:
            out.append([o, o])
    return [(a, b) for a, b in out]


def check(spec_path: Path) -> tuple[str, dict]:
    """('OK' | 'FAIL: why', {block: [offsets]}) for one spec; builds in memory, writes nothing."""
    spec = json.loads(spec_path.read_text())
    stock = (oe.ROOT / "firmware" / spec["stock"]).read_bytes()
    try:
        if hashlib.sha256(stock).hexdigest() != spec["stock_sha256"]:
            return "FAIL: stock hash", {}
        patched, edits = make.apply(stock, spec["ops"])
        bad = make.verify(stock, patched, edits)   # unpack raises ValueError on a bad checksum
        make.check_version(spec["name"], spec["stock"].split("_")[2], patched)   # #179: a final release shows its own version
    except (SystemExit, Exception) as e:          # a malformed spec is one FAIL row, not a crash mid-table
        return f"FAIL: {e}", {}
    if bad:
        return "FAIL: " + "; ".join(bad), {}
    if hashlib.sha256(patched).hexdigest() != spec["sha256"]:
        return "FAIL: hash differs from pin", {}
    blocks: dict[int, list[int]] = {}
    for k, o in edits:
        blocks.setdefault(k, []).append(o)
    return "OK", blocks


def report(spec: dict, blocks: dict) -> str:
    base = BASE.get(spec["stock"].split("_")[2])
    lines = []
    for k in sorted(blocks):
        lines.append(f"block {k}")
        for a, b in runs(blocks[k]):
            addr = f"  addr {a + base:#x}-{b + base:#x}" if k == 0 and base else ""
            lines.append(f"  {a:#x}-{b:#x} ({b - a + 1} bytes){addr}")
    return "\n".join(lines) + "\n"


def main(argv: list[str]) -> int:
    archive = Path(argv[argv.index("--archive") + 1]) if "--archive" in argv else None
    failed, checked, skipped = 0, False, []
    for path in sorted((oe.ROOT / "builds").glob("*.json")):
        spec = json.loads(path.read_text())
        if not spec.get("sha256"):
            continue
        if not (oe.ROOT / "firmware" / spec["stock"]).exists():
            skipped.append(spec["name"])
            continue
        status, blocks = check(path)
        checked = True
        failed += status != "OK"
        print(f"{spec['name']:<45} {status:<8} " + " ".join(f"b{k}:{len(v)}" for k, v in sorted(blocks.items())))
        if archive and status == "OK":
            archive.mkdir(parents=True, exist_ok=True)
            (archive / f"{spec['name']}.txt").write_text(report(spec, blocks))
    for n in skipped:
        print(f"{n:<45} skipped (stock file missing)")
    print(f"{failed} failed, {len(skipped)} skipped")
    if not checked:
        print("nothing checked: run tools/fetch.py first")   # an empty gate must not pass
    return 1 if failed or not checked else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
