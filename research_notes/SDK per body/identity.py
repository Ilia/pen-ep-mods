"""#177: every E-P1 build the SDK makes, rebuilt from this tree and compared with its pin.

    python3 -I "research_notes/SDK per body/identity.py" <ABSOLUTE scratch dir>

Rebuilds the recipes of sdk/specs/ whose output is pinned (s0-repro, sdk0, ov, battdiag) and the 2.7 alpha line
(research_notes/E-P1 overlay toggles/build_rows.py, which builds overlays.toml), each compared op for op and by sha256 with
builds/<name>.json. One line per build, exit 1 when one differs. A heavy job: .pen-heavy-tools/heavy.sh.
"""
import contextlib, importlib.util, io, json, sys
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "tools/make.py").exists())
sys.path[:0] = [str(ROOT / "sdk"), str(ROOT / "tools")]
PINNED = {"s0-repro": "e-p1-v26-s0", "sdk0": "e-p1-v26-sdk0", "ov": "e-p1-v26-ov", "battdiag": "e-p1-v26-batt-diag"}


def compare(name: str, sha: str, ops: list[dict]) -> bool:
    pin = json.loads((ROOT / "builds" / f"{name}.json").read_text())
    same = sha == pin["sha256"] and ops == pin["ops"]
    print(f"{'same' if same else 'DIFFERS'}  {name}  {sha}  {len(ops)} ops")
    return same


def main(scratch: Path) -> int:
    import build
    ok = True
    for recipe, name in PINNED.items():
        out = scratch / recipe
        with contextlib.redirect_stdout(io.StringIO()):
            rep = build.build(ROOT / f"sdk/specs/{recipe}.toml", out)
        made, = [p for p in out.glob("*.json")]
        ok &= compare(name, rep["sha256"], json.loads(made.read_text())["ops"])
    spec = importlib.util.spec_from_file_location("build_rows", ROOT / "research_notes/E-P1 overlay toggles/build_rows.py")
    rows = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rows)
    with contextlib.redirect_stdout(io.StringIO()):
        _, made = rows.main(scratch / "rows", False)
    return 0 if compare(made["name"], made["sha256"], made["ops"]) and ok else 1


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
