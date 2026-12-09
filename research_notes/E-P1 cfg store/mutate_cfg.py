"""Throwaway text mutation testing of the #92 C files with the simulator scenarios (test/run.sh) as the oracle.

    python3 -I mutate_cfg.py <scratch-dir> [jobs] [cfg|main|cfg0]       (default cfg: src/cfg.c, scenarios of variant 1)

main = src/cfg_main.c (variant 2: self-test and the hook entry), cfg0 = src/cfg0.c (variant 3: the C0 probe). Same operators as
research_notes/E-P1 lens ring/mutate_ring.py (imported): comparison, logic and arithmetic operators, shifts, numeric constants
(+1 and ^1), deleted assignment statements; comments, strings and #include lines are left alone. A mutant is killed when run.sh
fails (a failed check or a hang), invalid when it does not compile. Prints the survivors.
"""
import importlib.util, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
RING = HERE.parent / "E-P1 lens ring" / "mutate_ring.py"
spec = importlib.util.spec_from_file_location("mutate_ring", RING)
mr = importlib.util.module_from_spec(spec)
sys.modules["mutate_ring"] = mr
spec.loader.exec_module(mr)

sys.path.insert(0, str(HERE))
import cfg_model

TARGETS = {"cfg": ("cfg.c", 1), "main": ("cfg_main.c", 2), "cfg0": ("cfg0.c", 3)}


def run_one(args):
    i, (a, b, rep, what), src, scratch, target = args
    name, variant = TARGETS[target]
    d = scratch / f"m{i}"
    d.mkdir(parents=True, exist_ok=True)
    (d / name).write_text(src[:a] + rep + src[b:])
    comp = subprocess.run([str(HERE / "test/run.sh"), str(d), str(variant), str(d / name), str(scratch / "vectors.bin")],
                          capture_output=True, text=True, env={"PATH": "/usr/bin:/bin", "CYCLES": "600000000"})
    out = comp.stdout + comp.stderr
    line = src[:a].count("\n") + 1
    status = "invalid" if "test exit code" not in out else "killed" if comp.returncode else "SURVIVED"
    subprocess.run(["rm", "-rf", str(d)])
    return status, line, what, src.splitlines()[line - 1].strip()


def main(scratch: Path, jobs: int = 4, target: str = "cfg") -> int:
    scratch.mkdir(parents=True, exist_ok=True)
    (scratch / "vectors.bin").write_bytes(cfg_model.pack(cfg_model.vectors(2000)))
    name, _ = TARGETS[target]
    src = (HERE / "src" / name).read_text()
    todo = [(i, m, src, scratch, target) for i, m in enumerate(mr.mutants(src))]
    with ThreadPoolExecutor(jobs) as ex:
        res = list(ex.map(run_one, todo))
    valid = [r for r in res if r[0] != "invalid"]
    dead = [r for r in valid if r[0] == "killed"]
    print(f"{name}: {len(res)} mutants, {len(res) - len(valid)} invalid, {len(valid)} valid, {len(dead)} killed "
          f"({100 * len(dead) / len(valid):.1f}%)")
    for st, line, what, text in res:
        if st == "SURVIVED":
            print(f"  survivor line {line}: {what}    | {text}")
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 4, sys.argv[3] if len(sys.argv) > 3 else "cfg"))
